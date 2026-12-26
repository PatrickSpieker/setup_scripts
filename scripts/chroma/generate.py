"""Offline Chroma1-HD inference worker. One fresh process per seed."""

import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.update(
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
    HF_HUB_DISABLE_TELEMETRY="1",
    TOKENIZERS_PARALLELISM="false",
    HF_HOME=str(HERE / "hf"),
)
if "--verbose" not in sys.argv:
    os.environ["TRANSFORMERS_VERBOSITY"] = "error"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "port"))

import mlx.core as mx
import numpy as np
from mlx import nn
from mlx_chroma import vae
from mlx_chroma.pipeline import DEFAULT_VAE, ChromaMLXPipeline
from PIL import Image, ImageOps


class DownBlock(nn.Module):
    def __init__(self, cin, cout, downsample):
        super().__init__()
        self.resnets = [vae.ResnetBlock2D(cin, cout), vae.ResnetBlock2D(cout, cout)]
        if downsample:
            self.downsamplers = [{"conv": nn.Conv2d(cout, cout, kernel_size=3, stride=2)}]

    def __call__(self, x):
        for block in self.resnets:
            x = block(x)
        if hasattr(self, "downsamplers"):
            x = mx.pad(x, [(0, 0), (0, 1), (0, 1), (0, 0)])
            x = self.downsamplers[0]["conv"](x)
            mx.eval(x)
        return x


class Encoder(nn.Module):
    """The encoder half of the bundled Chroma VAE, using its existing MLX blocks."""

    def __init__(self):
        super().__init__()
        channels = vae.BLOCK_OUT_CHANNELS
        self.conv_in = vae.Conv2d(3, channels[0], kernel_size=3, padding=1)
        self.down_blocks = [
            DownBlock(channels[max(0, i - 1)], c, i < len(channels) - 1) for i, c in enumerate(channels)
        ]
        self.mid_block = vae.UNetMidBlock2D(channels[-1])
        self.conv_norm_out = vae.GroupNorm(channels[-1])
        self.conv_out = vae.Conv2d(channels[-1], vae.LATENT_CHANNELS * 2, kernel_size=3, padding=1)

    def __call__(self, x):
        x = self.conv_in(x)
        for block in self.down_blocks:
            x = block(x)
        x = vae.norm_conv(self.mid_block(x), self.conv_norm_out, self.conv_out)
        # Use the posterior mean so image encoding adds no extra random noise.
        z = x[..., : vae.LATENT_CHANNELS].transpose(0, 3, 1, 2)
        return (z - vae.SHIFT_FACTOR) * vae.SCALING_FACTOR


def encode_image(path, width, height):
    with Image.open(path) as image:
        rgb = (
            ImageOps.exif_transpose(image)
            .convert("RGB")
            .resize((width, height), Image.Resampling.LANCZOS)
        )
        array = np.asarray(rgb, dtype=np.float32)[None] / 127.5 - 1.0
    weights = mx.load(str(DEFAULT_VAE / "diffusion_pytorch_model.safetensors"))
    enc = Encoder()
    enc.load_weights(
        [
            (
                key.removeprefix("encoder."),
                (w.transpose(0, 2, 3, 1) if w.ndim == 4 else w).astype(mx.float32),
            )
            for key, w in weights.items()
            if key.startswith("encoder.")
        ],
        strict=True,
    )
    enc.eval()
    z = np.asarray(enc(mx.array(array)), dtype=np.float32).copy()
    if not np.isfinite(z).all():
        raise ValueError("VAE produced invalid image latents.")
    return z


class PhotoPipeline(ChromaMLXPipeline):
    def __init__(self, *, photo_weight=0.0, **kwargs):
        super().__init__(**kwargs)
        self.photo_weight = photo_weight

    def load_transformer(self):
        ready = self.backend.ready
        super().load_transformer()
        if self.photo_weight and not ready:
            from photo_lora import attach

            pairs, projections = attach(self.backend.model, self.photo_weight)
            print(
                f"Realistic Style LoRA · {self.photo_weight:g} · {pairs} pairs / {projections} projections",
                flush=True,
            )


class ImagePipeline(PhotoPipeline):
    """Keep the same trailing denoising steps as sd-cli at a given strength."""

    def __init__(self, strength, **kwargs):
        super().__init__(**kwargs)
        self.strength = strength

    def schedule(self, schedule, steps, shift):
        sig, ts, shift = super().schedule(schedule, steps, shift)
        keep = min(len(ts), int(len(ts) * self.strength) + 1)
        return sig[-(keep + 1) :], ts[-keep:], shift


def noise_for(seed, w, h):
    size = (1, vae.LATENT_CHANNELS, h // 8, w // 8)
    data = subprocess.check_output([str(HERE / "noise"), str(seed), str(np.prod(size))])
    return np.frombuffer(data, dtype=np.float32).copy().reshape(size)


def render(options, output, verbose):
    if mx.default_device() != mx.gpu:
        raise RuntimeError("MLX could not select Metal.")

    if options.get("upscale_only"):
        from upscale import upscale

        with Image.open(options["image"]) as source:
            upscale(source).save(output, format="PNG")
        return

    def log(msg):
        if options.get("image") and "duplicates dropped" in msg:
            msg = f"Image strength {options['strength']:g} uses the final {len(sigmas) - 1} of {steps} steps."
        if verbose or msg.lstrip().startswith(("step ", "warning:", "denoising ")):
            print(msg, flush=True)

    width, height = options["width"], options["height"]
    seed, steps = options["seed"], options["steps"]
    noise = noise_for(seed, width, height)
    if options.get("image"):
        pipe = ImagePipeline(
            options["strength"], transformer="q6", log=log, photo_weight=options.get("photo_weight", 0)
        )
        sigmas, _, _ = pipe.schedule("beta", steps, 1.0)
        print("Encoding input image…", flush=True)
        source = encode_image(options["image"], width, height)
        mx.clear_cache()
        # Flow matching interpolates linearly from clean latents to unit noise.
        noise = (1 - sigmas[0]) * source + sigmas[0] * noise
    else:
        pipe = PhotoPipeline(transformer="q6", log=log, photo_weight=options.get("photo_weight", 0))
    result = pipe.run(
        options["prompt"],
        negative=options["negative_prompt"],
        width=width,
        height=height,
        seed=seed,
        steps=steps,
        cfg=options["cfg_scale"],
        schedule="beta",
        shift=1.0,
        noise=noise,
    )
    if verbose:
        print(result.timings, flush=True)
    image = result.image
    if options.get("upscale"):
        from upscale import upscale

        del result, pipe
        mx.clear_cache()
        image = upscale(image)
    image.save(output, format="PNG")


if __name__ == "__main__":
    verbose = "--verbose" in sys.argv
    try:
        render(json.load(sys.stdin), sys.argv[1], verbose)
    except Exception as exc:
        if verbose:
            raise
        sys.exit(f"Chroma MLX error: {exc}")
