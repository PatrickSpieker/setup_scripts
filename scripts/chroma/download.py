"""Fetch the pinned MLX port, model weights and CPU noise headers."""

import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path


def good(path, item):
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == item["sha256"]


def fetch(folder, item):
    dest = folder / item["file"]
    if not dest.resolve().is_relative_to(folder.resolve()):
        raise ValueError(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not good(dest, item):
        part = dest.with_name(dest.name + ".partial")
        if not good(part, item):
            if part.exists() and part.stat().st_size >= item["size"]:
                part.unlink()
            print("Downloading", item["file"], flush=True)
            subprocess.check_call(
                [
                    "/usr/bin/curl",
                    "-fLsS",
                    "--retry",
                    "4",
                    "--connect-timeout",
                    "25",
                    "--speed-limit",
                    "15000",
                    "--speed-time",
                    "75",
                    "-C",
                    "-",
                    "-o",
                    part,
                    item["url"],
                ]
            )
        if not good(part, item):
            part.unlink(missing_ok=True)
            raise SystemExit(f"Checksum mismatch for {dest}. Rerun the installer.")
        part.replace(dest)
    print("Verified", item["file"], flush=True)


if __name__ == "__main__":
    assets = json.loads(Path(__file__).with_name("assets.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(partial(fetch, Path(sys.argv[1])), assets))
