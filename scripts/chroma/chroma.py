"""Offline Chroma1-HD for Apple Silicon, using MLX Q6."""

import argparse
import json
import resource
import secrets
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

MLX = Path(__file__).resolve().parent


def image_path(name):
    if "/" not in name:
        return Path.home() / "Desktop" / name
    return Path(name).expanduser().absolute()


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="chroma",
        description="Generate a PNG offline with Chroma1-HD MLX Q6 on Metal. Bare image filenames use the Desktop.",
    )
    p.add_argument("prompt", help="describe the finished image")
    p.add_argument("-i", "--image", type=image_path, help="starting image for image-to-image generation")
    p.add_argument(
        "-o",
        "--output",
        type=image_path,
        help="new PNG filename or explicit path (default chroma-<seed>.png)",
    )
    p.add_argument("--seed", type=int, default=secrets.randbelow(2**31))
    p.add_argument("--width", type=int, default=1024, help="pixels, default 1024")
    p.add_argument("--height", type=int, default=1024, help="pixels, default 1024")
    p.add_argument("--repeat", type=int, default=1, help="generate variations using successive seeds")
    p.add_argument("--report", type=Path, help="write a new JSON timing report at this path")
    p.add_argument("--no-open", action="store_true", help="skip opening each saved image in Preview")
    p.add_argument("--steps", type=int, default=20, help="sampling steps (default 20)")
    p.add_argument("--strength", type=float, help="amount to redraw with -i, from 0 to 1 (default 0.65)")
    p.add_argument("--cfg-scale", type=float, default=3.8, help="prompt guidance (default 3.8)")
    p.add_argument(
        "-n",
        "--negative-prompt",
        default="blurry, low quality, bad proportions, watermark, distorted",
        help="describe what to avoid",
    )
    p.add_argument("--verbose", action="store_true", help="show detailed engine diagnostics")
    args = p.parse_args(argv)
    if not args.prompt.strip():
        p.error("Give a nonempty prompt.")
    if args.image and not args.image.is_file():
        p.error(f"Missing input file: {args.image}")
    if args.strength is not None and (not args.image or not 0 < args.strength <= 1):
        p.error("Use --strength with -i and a value above 0 and at most 1.")
    if args.image and args.strength is None:
        args.strength = 0.65
    if args.repeat < 1 or args.steps < 1 or args.seed < 0 or not 0 < args.cfg_scale < float("inf"):
        p.error("Use a positive repeat count, steps and CFG scale, and a nonnegative seed.")
    if any(n < 16 or n % 16 for n in (args.width, args.height)):
        p.error("Use dimensions divisible by 16.")
    if args.image and int(args.steps * args.strength) < 1:
        p.error("Increase steps or strength to run at least one image-to-image step.")
    if args.seed + args.repeat > 2**64:
        p.error("Each seed must fit in an unsigned 64-bit integer.")
    out = args.output or image_path(f"chroma-{args.seed}.png")
    if out.suffix.lower() != ".png":
        p.error("Choose a PNG output.")
    targets = [out] + [out.with_name(f"{out.stem}-{i}.png") for i in range(2, args.repeat + 1)]
    if args.report and args.report.suffix.lower() != ".json":
        p.error("Choose a .json report.")
    for path in targets + ([args.report] if args.report else []):
        if path.exists() or path.is_symlink():
            p.error(f"Already exists: {path}. Choose a new filename.")
        path.parent.mkdir(exist_ok=True, parents=True)
    return args, targets


def generate(args, target, seed):
    with TemporaryDirectory(prefix="chroma-") as folder:
        tmp = Path(folder) / "result.png"
        cmd = [str(MLX / ".venv/bin/python"), "-I", "-u", str(MLX / "generate.py"), str(tmp)]
        if args.verbose:
            cmd.append("--verbose")
        request = {
            "prompt": args.prompt,
            "negative_prompt": args.negative_prompt,
            "seed": seed,
            "steps": args.steps,
            "width": args.width,
            "height": args.height,
            "cfg_scale": args.cfg_scale,
            "strength": args.strength,
            "image": str(args.image) if args.image else None,
        }
        print(
            f"Chroma1-HD MLX Q6  ·  Metal  ·  {args.width} × {args.height}  ·  {args.steps} steps  ·  seed {seed}",
            flush=True,
        )
        start = perf_counter()
        status = subprocess.run(
            cmd, input=json.dumps(request).encode(), cwd=folder, check=False
        ).returncode
        if status or not tmp.is_file():
            raise SystemExit(f"Chroma generation failed (status {status}). Try --verbose for details.")
        with tmp.open("rb") as src:
            header = src.read(24)
            if header[:8] != b"\x89PNG\r\n\x1a\n" or header[16:24] != struct.pack(
                ">II", args.width, args.height
            ):
                raise SystemExit("Unexpected output format or dimensions.")
            src.seek(0)
            with target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        elapsed = perf_counter() - start
    print(f"{target}  ·  {elapsed:.2f}s", flush=True)
    return {
        "file": target.name,
        "seed": seed,
        "including_startup_and_png_s": round(elapsed, 3),
        "max_child_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
    }


def main():
    args, targets = parse_args()
    for path in [MLX / ".venv/bin/python", MLX / "generate.py", MLX / "noise"]:
        if not path.is_file():
            raise SystemExit(f"Incomplete MLX installation. Missing {path}")
    for asset in json.loads((MLX / "assets.json").read_text()):
        if not asset["file"].startswith("port/"):
            continue
        path = MLX / asset["file"]
        if not path.is_file() or path.stat().st_size != asset["size"]:
            raise SystemExit(f"Missing or incomplete MLX file: {path}")
    info = {
        "model": "Chroma1-HD-MLX-Q6",
        "backend": "Metal",
        "mode": "img2img" if args.image else "txt2img",
        "prompt": args.prompt,
        "negative_prompt": args.negative_prompt,
        "steps": args.steps,
        "scheduler": "beta",
        "sampler": "euler",
        "guidance": args.cfg_scale,
        "strength": args.strength,
        "width": args.width,
        "height": args.height,
        "reference": args.image.name if args.image else None,
        "runs": [],
    }
    for i, target in enumerate(targets):
        info["runs"].append(generate(args, target, args.seed + i))
        if args.report:
            with args.report.open("w" if i else "x") as report:
                json.dump(info, report, indent=2)
                report.write("\n")
        if not args.no_open:
            try:
                subprocess.run(["/usr/bin/open", "-b", "com.apple.Preview", str(target)], check=True)
            except (OSError, subprocess.CalledProcessError) as exc:
                print(f"Saved {target}, but Preview could not open it: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
