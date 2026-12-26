"""Fetch and verify the pinned BF16 checkpoint, reusing existing weights."""

import hashlib
from pathlib import Path

REPO = "mflux-community/flux2-klein-4b-mflux-bf16"
REVISION = "45572819c402470e3b675e075015512a324055c3"
MANIFEST = Path(__file__).with_name("model.sha256")


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def download(folder, fetch):
    for line in MANIFEST.read_text().splitlines():
        expected, name = line.split()
        path = folder / name
        if path.is_file() and sha256(path) == expected:
            continue
        print(f"Downloading {name}", flush=True)
        fetch(
            REPO,
            name,
            revision=REVISION,
            local_dir=folder,
            token=False,
            force_download=path.exists(),
        )
        if sha256(path) != expected:
            raise SystemExit(f"Checksum mismatch for {path}. Rerun the installer.")


if __name__ == "__main__":
    from huggingface_hub import hf_hub_download

    models = Path.home() / ".local/share/flux/models"
    download(models / REPO.split("/")[1], hf_hub_download)
