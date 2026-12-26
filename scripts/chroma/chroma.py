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
        description="Generate a PNG offline with Chroma1-HD MLX Q6 on Metal. Defaults: Realistic Style LoRA (0.8) and 2× upscaling. Bare image filenames use the Desktop.",
    )
    p.add_argument(
        "prompt",
        nargs="?",
        help="describe the finished image, or omit with -i to upscale the original only",
    )
    p.add_argument(
        "--photo",
        action=argparse.BooleanOptionalAction,
        help="use the Realistic Style LoRA for prompted renders (default on)",
    )
    p.add_argument("--photo-weight", type=float, help="LoRA strength from 0 (off) to 1, default 0.8")
    p.add_argument(
        "--upscale",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="double each dimension with Real-ESRGAN (default on)",
    )
    p.add_argument("-i", "--image", type=image_path, help="starting image for image-to-image generation")
    p.add_argument(
        "-o",
        "--output",
        type=image_path,
        help="new PNG filename or explicit path (default chroma-<seed>.png or <input>-2x.png)",
    )
    p.add_argument("--seed", type=int, default=secrets.randbelow(2**31))
    p.add_argument("--width", type=int, default=1024, help="render pixels before upscaling, default 1024")
    p.add_argument(
        "--height", type=int, default=1024, help="render pixels before upscaling, default 1024"
    )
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
    args.upscale_only = args.prompt is None and args.upscale and args.image is not None
    if args.photo is False and args.photo_weight:
        p.error("Use either --no-photo or a positive --photo-weight.")
    if args.upscale_only and (
        args.photo or args.photo_weight or args.strength is not None or args.repeat != 1
    ):
        p.error("Add a prompt to use the LoRA, --strength or --repeat.")
    if args.photo_weight is None:
        args.photo_weight = 0.0 if args.upscale_only or args.photo is False else 0.8
    if not 0 <= args.photo_weight <= 1:
        p.error("--photo-weight must be between 0 and 1.")
    if not args.upscale_only and not (args.prompt or "").strip():
        p.error("Give a prompt, or use -i image.png with upscaling enabled.")
    if args.image and not args.image.is_file():
        p.error(f"Missing input file: {args.image}")
    if args.strength is not None and (not args.image or not 0 < args.strength <= 1):
        p.error("Use --strength with -i and a value above 0 and at most 1.")
    if args.image and not args.upscale_only and args.strength is None:
        args.strength = 0.65
    if args.repeat < 1 or args.steps < 1 or args.seed < 0 or not 0 < args.cfg_scale < float("inf"):
        p.error("Use a positive repeat count, steps and CFG scale, and a nonnegative seed.")
    if any(n < 16 or n % 16 for n in (args.width, args.height)):
        p.error("Use dimensions divisible by 16.")
    if args.strength is not None and int(args.steps * args.strength) < 1:
        p.error("Increase steps or strength to run at least one image-to-image step.")
    if args.seed + args.repeat > 2**64:
        p.error("Each seed must fit in an unsigned 64-bit integer.")
    name = f"{args.image.stem}-2x.png" if args.upscale_only else f"chroma-{args.seed}.png"
    out = args.output or image_path(name)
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
            "photo_weight": args.photo_weight,
            "upscale": args.upscale,
            "upscale_only": args.upscale_only,
            "negative_prompt": args.negative_prompt,
            "seed": seed,
            "steps": args.steps,
            "width": args.width,
            "height": args.height,
            "cfg_scale": args.cfg_scale,
            "strength": args.strength,
            "image": str(args.image) if args.image else None,
        }
        if not args.upscale_only:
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
            if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
                raise SystemExit("Unexpected output format.")
            output_size = struct.unpack(">II", header[16:24])
            scale = 2 if args.upscale else 1
            if not args.upscale_only and output_size != (args.width * scale, args.height * scale):
                raise SystemExit("Unexpected output dimensions.")
            src.seek(0)
            with target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        elapsed = perf_counter() - start
    print(f"{target}  ·  {elapsed:.2f}s", flush=True)
    return {
        "file": target.name,
        "seed": None if args.upscale_only else seed,
        "output_width": output_size[0],
        "output_height": output_size[1],
        "including_startup_and_png_s": round(elapsed, 3),
        "max_child_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
    }


def main():
    args, targets = parse_args()
    files = [".venv/bin/python", "generate.py"]
    if not args.upscale_only:
        files.append("noise")
    if args.upscale:
        files.append("upscale.py")
    if args.photo_weight:
        files.append("photo_lora.py")
    for name in files:
        path = MLX / name
        if not path.is_file():
            raise SystemExit(f"Incomplete MLX installation. Missing {path}")
    required = set()
    if args.upscale:
        required.add("extras/esr.safetensors")
    if args.photo_weight:
        required.add("extras/realism.safetensors")
    for asset in json.loads((MLX / "assets.json").read_text()):
        if asset["file"] in required:
            required.remove(asset["file"])
        elif args.upscale_only or not asset["file"].startswith("port/"):
            continue
        path = MLX / asset["file"]
        if not path.is_file() or path.stat().st_size != asset["size"]:
            raise SystemExit(f"Missing or incomplete MLX file: {path}")
    if required:
        raise SystemExit("Missing model entries. Rerun the Chroma installer.")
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
    if args.upscale_only:
        info = {"mode": "upscale", "backend": "Metal", "reference": args.image.name, "runs": []}
    if args.photo_weight:
        info.update(lora="Chroma Realistic Style", photo_weight=args.photo_weight)
    if args.upscale:
        info.update(upscaler="Real-ESRGAN-x2plus", scale=2)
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
