"""Tiled MLX inference for mlx-community/Real-ESRGAN-x2plus."""

from pathlib import Path

import mlx.core as mx
import numpy as np
from PIL import Image, ImageOps

WEIGHTS = Path(__file__).with_name("extras") / "esr.safetensors"


def forward(x, weights):
    """RRDBNet x2plus. Input and output layout is NHWC, RGB in [0,1]."""

    def conv(x, name, activate=False):
        x = mx.conv2d(x, weights[name + ".weight"], padding=1) + weights[name + ".bias"]
        return mx.maximum(x, 0.2 * x) if activate else x

    # Pixel-unshuffle must preserve channel, row, column order.
    batch, h, w, channels = x.shape
    x = x.reshape(batch, h // 2, 2, w // 2, 2, channels).transpose(0, 1, 3, 5, 2, 4)
    first = conv(x.reshape(batch, h // 2, w // 2, channels * 4), "conv_first")
    x = first
    for i in range(23):
        skip = x
        for rdb in range(1, 4):
            prefix = f"body.{i}.rdb{rdb}.conv"
            features = [x]
            for j in range(1, 5):
                inputs = features[0] if j == 1 else mx.concatenate(features, axis=-1)
                features.append(conv(inputs, prefix + str(j), True))
            x = x + 0.2 * conv(mx.concatenate(features, axis=-1), prefix + "5")
        x = skip + 0.2 * x
        if i % 4 == 3:
            mx.eval(x)
    x = first + conv(x, "conv_body")
    for name in ("conv_up1", "conv_up2"):
        x = mx.repeat(mx.repeat(x, 2, axis=1), 2, axis=2)
        x = conv(x, name, True)
    return conv(conv(x, "conv_hr", True), "conv_last")


def upscale(image, tile=320, overlap=32):
    """Use even boundaries with context on each edge. Crop padding at the end."""
    image = ImageOps.exif_transpose(image)
    alpha = image.convert("RGBA").getchannel("A") if image.has_transparency_data else None
    w, h = image.size
    rgb = np.asarray(image.convert("RGB"))
    pixels = np.pad(rgb, ((0, h % 2), (0, w % 2), (0, 0)), mode="edge")
    H, W = pixels.shape[:2]
    weights = mx.load(str(WEIGHTS))
    mx.eval(weights)
    result = np.empty((H * 2, W * 2, 3), dtype=np.uint8)
    total = ((H + tile - 1) // tile) * ((W + tile - 1) // tile)
    print(f"Real-ESRGAN 2× · {w} × {h} → {2 * w} × {2 * h}", flush=True)
    done = 0
    for y in range(0, H, tile):
        for x in range(0, W, tile):
            top, left = max(0, y - overlap), max(0, x - overlap)
            bottom, right = min(y + tile, H), min(x + tile, W)
            patch = pixels[top : bottom + overlap, left : right + overlap]
            tensor = mx.array(patch[None].astype(np.float32) / 255.0).astype(mx.float16)
            pred = forward(tensor, weights)
            sub = pred[0, (y - top) * 2 : (bottom - top) * 2, (x - left) * 2 : (right - left) * 2]
            arr = np.asarray(sub.astype(mx.float32))
            if not np.isfinite(arr).all():
                raise FloatingPointError("Non-finite Real-ESRGAN output")
            result[y * 2 : bottom * 2, x * 2 : right * 2] = np.rint(np.clip(arr, 0, 1) * 255).astype(
                np.uint8
            )
            done += 1
            if total > 1 and (done == total or done % 4 == 0):
                print(f"  tile {done}/{total}", flush=True)
    output = Image.fromarray(result[: h * 2, : w * 2])
    if alpha is not None:
        output.putalpha(alpha.resize(output.size, Image.Resampling.LANCZOS))
    return output
