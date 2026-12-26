"""Test Chroma setup and command behavior without MLX, weights or a GPU."""

import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import REPO_DIR

sys.path.insert(0, str(REPO_DIR / "scripts"))
from chroma import chroma, download


def test_installer_preserves_unrelated_command(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    command = tmp_path / ".local/bin/chroma"
    command.parent.mkdir(parents=True)
    command.write_text("existing command")
    result = subprocess.run(
        [REPO_DIR / "scripts/install-chroma.sh"], capture_output=True, text=True, check=False
    )
    assert result.returncode != 0
    assert "Refusing to replace" in result.stderr or "requires macOS" in result.stderr
    assert command.read_text() == "existing command"


def test_download_reuses_repairs_and_checks_before_replacing(tmp_path, monkeypatch):
    item = {
        "file": "port/file",
        "size": 4,
        "sha256": hashlib.sha256(b"good").hexdigest(),
        "url": "https://example.org/file",
    }
    calls = []
    payload = b"good"

    def fetch(cmd):
        calls.append(cmd)
        Path(cmd[cmd.index("-o") + 1]).write_bytes(payload)

    monkeypatch.setattr(subprocess, "check_call", fetch)
    download.fetch(tmp_path, item)
    download.fetch(tmp_path, item)
    assert len(calls) == 1
    target = tmp_path / item["file"]
    target.write_bytes(b"oops")
    payload = b"fail"
    with pytest.raises(SystemExit, match="Checksum mismatch"):
        download.fetch(tmp_path, item)
    assert target.read_bytes() == b"oops"
    payload = b"good"
    download.fetch(tmp_path, item)
    assert target.read_bytes() == b"good"
    assert len(calls) == 3


def test_flag_defaults_paths_and_collision(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    args, outputs = chroma.parse_args(["test", "--seed", "42", "--repeat", "2"])
    assert (args.width, args.height, args.steps, args.cfg_scale) == (1024, 1024, 20, 3.8)
    assert outputs == [tmp_path / "Desktop" / name for name in ("chroma-42.png", "chroma-42-2.png")]
    outputs[1].touch()
    with pytest.raises(SystemExit):
        chroma.parse_args(["test", "--seed", "42", "--repeat", "2"])
    assert not outputs[0].exists()
    Path("city.png").touch()
    args, outputs = chroma.parse_args(["test", "-i", "./city.png", "-o", "./night.png"])
    assert args.image.resolve() == tmp_path / "city.png"
    assert outputs[0].resolve() == tmp_path / "night.png"
    assert args.strength == 0.65
    with pytest.raises(SystemExit):
        chroma.parse_args(["test", "--strength", "0.5"])


def test_batch_image_input_reports_and_preview(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "city.png").touch()
    monkeypatch.setattr(chroma, "MLX", tmp_path)
    for name in (".venv/bin/python", "generate.py", "noise"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    (tmp_path / "assets.json").write_text("[]")
    requests, opened = [], []

    def run(cmd, **kwargs):
        if cmd[0] == "/usr/bin/open":
            assert cmd[1:3] == ["-b", "com.apple.Preview"]
            assert Path(cmd[3]).is_file()
            opened.append(Path(cmd[3]))
        else:
            req = json.loads(kwargs["input"])
            requests.append(req)
            header = b"\x89PNG\r\n\x1a\n" + struct.pack(
                ">I4sII", 13, b"IHDR", req["width"], req["height"]
            )
            Path(cmd[4]).write_bytes(header)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "chroma",
            "city at night",
            "-i",
            "city.png",
            "--strength",
            "0.5",
            "--seed",
            "7",
            "--repeat",
            "2",
            "-o",
            "night sky.png",
            "--report",
            "times.json",
        ],
    )
    chroma.main()
    report = json.loads(Path("times.json").read_text())
    assert (report["model"], report["mode"]) == ("Chroma1-HD-MLX-Q6", "img2img")
    assert [entry["seed"] for entry in report["runs"]] == [7, 8]
    assert [r["seed"] for r in requests] == [7, 8]
    assert all(r["image"] == str(desktop / "city.png") and r["strength"] == 0.5 for r in requests)
    assert opened == [desktop / "night sky.png", desktop / "night sky-2.png"]

    monkeypatch.setattr(sys, "argv", ["chroma", "lake", "--no-open", "--steps", "12", "-n", "fog"])
    chroma.main()
    assert len(opened) == 2
    assert requests[-1]["image"] is None
    assert (requests[-1]["steps"], requests[-1]["negative_prompt"]) == (12, "fog")
