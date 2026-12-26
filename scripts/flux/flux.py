"""Offline FLUX.2 Klein 4B."""

import argparse
import json
import os
import resource
import secrets
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "flux2-klein-4b-mflux-bf16"


def image_path(filename: str) -> Path:
    if "/" not in filename:
        return Path.home() / "Desktop" / filename
    return Path(filename).expanduser()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="flux", description="Generate a PNG offline, or supply --image to edit a reference."
    )
    parser.add_argument("prompt")
    parser.add_argument(
        "-i",
        "--image",
        type=image_path,
        help="source image filename on Desktop, or an explicit path",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="PNG filename on Desktop (default flux-<seed>.png), or an explicit path",
    )
    parser.add_argument("--seed", type=int, default=secrets.randbelow(2**31))
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--repeat", type=int, default=1, help="use successive seeds in one process")
    parser.add_argument("--report", type=Path, help="save a new JSON timing report")
    parser.add_argument(
        "--no-open", action="store_true", help="skip opening each saved image in Preview"
    )
    args = parser.parse_args(argv)
    if args.image and not args.image.is_file():
        parser.error(f"Missing input file: {args.image}")
    if args.repeat < 1 or any(n < 16 or n % 16 for n in [args.width, args.height]):
        parser.error("Use a positive repeat count and dimensions divisible by 16.")
    out = image_path(args.output or f"flux-{args.seed}.png")
    if out.suffix.lower() != ".png":
        parser.error("Choose a PNG output.")
    targets = [out] + [out.with_name(f"{out.stem}-{i + 1}.png") for i in range(1, args.repeat)]
    if args.report and args.report.suffix.lower() != ".json":
        parser.error("Choose a .json report.")
    for p in targets + ([args.report] if args.report else []):
        if p.exists():
            parser.error(f"Already exists: {p}. Choose a new filename.")
        p.parent.mkdir(exist_ok=True, parents=True)
    return args, targets


def main():
    start = perf_counter()
    os.environ.update(
        HF_HUB_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        HF_HOME=str(ROOT / "work/hf"),
        MPLCONFIGDIR=str(ROOT / "work/matplotlib"),
    )

    args, targets = parse_args()
    manifest = ROOT / "model.sha256"
    if not manifest.is_file() or any(
        not (MODEL / line.split()[1]).is_file() for line in manifest.read_text().splitlines()
    ):
        raise SystemExit("Model files incomplete. Rerun scripts/install-flux.sh.")

    import mlx.core as mx
    from mflux.models.flux2.variants import Flux2Klein, Flux2KleinEdit

    if not mx.metal.is_available():
        raise SystemExit("Run in a macOS terminal with Metal GPU access.")
    mx.set_default_device(mx.gpu)
    mx.set_cache_limit(1024**3)
    pipeline = Flux2KleinEdit if args.image else Flux2Klein
    condition = {"image_paths": [args.image]} if args.image else {}
    info = {
        "model": MODEL.name,
        "pipeline": pipeline.__name__,
        "device": mx.device_info()["device_name"],
        "mflux": version("mflux"),
        "mlx": version("mlx"),
        "steps": 4,
        "guidance": 1.0,
        "width": args.width,
        "height": args.height,
        "prompt": args.prompt,
        "reference": args.image.name if args.image else None,
        "runs": [],
    }
    print(f"Loading {info['model']} on {info['device']}…")
    t = perf_counter()
    model = pipeline(model_path=str(MODEL))
    mx.synchronize()
    info["load_s"] = round(perf_counter() - t, 3)
    info["startup_s_including_load"] = round(perf_counter() - start, 3)
    info["load_mlx_peak_bytes"] = mx.get_peak_memory()
    print(f"Startup {info['startup_s_including_load']:.2f}s including model initialization")
    for i, target in enumerate(targets):
        seed = args.seed + i
        mx.reset_peak_memory()
        t = perf_counter()
        result = model.generate_image(
            seed=seed,
            prompt=args.prompt,
            width=args.width,
            height=args.height,
            num_inference_steps=4,
            guidance=1.0,
            **condition,
        )
        mx.synchronize()
        inference = perf_counter() - t
        if result.image.size != (args.width, args.height):
            raise RuntimeError(f"Unexpected dimensions: {result.image.size}")
        with target.open("xb") as f:
            result.image.save(f, format="PNG")
        elapsed = perf_counter() - t
        run = {
            "file": target.name,
            "seed": seed,
            "warm": i > 0,
            "inference_s": round(inference, 3),
            "including_png_s": round(elapsed, 3),
            "mlx_peak_bytes": mx.get_peak_memory(),
            "process_maxrss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        }
        info["runs"].append(run)
        print(
            f"{target}  {inference:.2f}s inference  {run['mlx_peak_bytes'] / 1e9:.2f} GB MLX peak  seed {seed}"
        )
        del result
        if args.report:
            args.report.write_text(json.dumps(info, indent=2) + "\n")
        if not args.no_open:
            try:
                subprocess.run(
                    ["/usr/bin/open", "-b", "com.apple.Preview", str(target.absolute())], check=True
                )
            except (OSError, subprocess.CalledProcessError) as exc:
                print(f"Saved {target}, but Preview could not open it: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
