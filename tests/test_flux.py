"""Exercise FLUX setup and file handling without a GPU or model download."""

import hashlib
import subprocess
import sys

import pytest
from conftest import REPO_DIR

sys.path.insert(0, str(REPO_DIR / "scripts"))
from flux import download, flux


def test_desktop_batch_and_explicit_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "city.png").touch()
    args, files = flux.parse_args(
        ["night", "-i", "city.png", "-o", "night sky.png", "--repeat", "2"]
    )
    assert args.image == desktop / "city.png"
    assert files == [desktop / "night sky.png", desktop / "night sky-2.png"]
    assert not args.no_open

    (tmp_path / "city.png").touch()
    args, files = flux.parse_args(["edit", "-i", "./city.png", "-o", "./edited.png", "--no-open"])
    assert args.image.resolve() == tmp_path / "city.png"
    assert files[0].resolve() == tmp_path / "edited.png"
    assert args.no_open


def test_reject_collision_before_loading_model(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    _, files = flux.parse_args(["city", "--seed", "42", "--repeat", "2"])
    assert files[0] == tmp_path / "Desktop/flux-42.png"
    files[1].touch()
    with pytest.raises(SystemExit):
        flux.parse_args(["city", "--seed", "42", "--repeat", "2"])
    assert "Already exists" in capsys.readouterr().err
    assert not files[0].exists()


def test_verified_download_reuse_and_repair(tmp_path, monkeypatch):
    manifest = tmp_path / "model.sha256"
    manifest.write_text(hashlib.sha256(b"weights").hexdigest() + "  model.bin\n")
    monkeypatch.setattr(download, "MANIFEST", manifest)
    calls = []

    def fetch(repo, name, *, revision, local_dir, token, force_download):
        calls.append(force_download)
        (local_dir / name).write_bytes(b"weights")

    download.download(tmp_path, fetch)
    download.download(tmp_path, fetch)
    (tmp_path / "model.bin").write_bytes(b"broken")
    with pytest.raises(SystemExit, match="Checksum mismatch"):
        download.download(tmp_path, lambda *args, **kwargs: None)
    download.download(tmp_path, fetch)
    assert calls == [False, True]


def test_installer_preserves_unrelated_command(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    command = tmp_path / ".local/bin/flux"
    command.parent.mkdir(parents=True)
    command.write_text("existing command")
    result = subprocess.run(
        [REPO_DIR / "scripts/install-flux.sh"], capture_output=True, text=True, check=False
    )
    assert result.returncode != 0
    assert "Refusing to replace" in result.stderr or "requires macOS" in result.stderr
    assert command.read_text() == "existing command"
