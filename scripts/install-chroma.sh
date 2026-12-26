#!/bin/bash
set -euo pipefail

if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  echo 'Chroma requires macOS on Apple Silicon. Run from a native arm64 shell.' >&2
  exit 1
fi

src="$(cd "$(dirname "${BASH_SOURCE[0]}")/chroma" && pwd)"
root="$HOME/.local/share/chroma"
mlx="$root/mlx"
launcher="$root/bin/chroma"
command_path="$HOME/.local/bin/chroma"
if [[ -e "$command_path" || -L "$command_path" ]] && [[ "$(readlink "$command_path" || true)" != "$launcher" ]]; then
  echo "Refusing to replace another command at $command_path" >&2
  exit 1
fi

python_bin="$(brew --prefix python@3.12)/bin/python3.12"
[[ -x "$python_bin" ]] || { echo 'Run brew install python@3.12 first.' >&2; exit 1; }
xcrun --find clang++ >/dev/null
mkdir -p "$root/bin" "$mlx" "$HOME/.local/bin"
"$python_bin" -m venv "$mlx/.venv"
python="$mlx/.venv/bin/python"
"$python" -m pip install --only-binary=:all: --require-hashes -r "$src/requirements.lock"
echo 'Checking Chroma1-HD MLX Q6 files (14.1 GB on first install)...'
"$python" -I "$src/download.py" "$mlx"

# Match the CPU seed sequence of the original Chroma command.
stage="$(mktemp -d "$root/install.XXXXXXXX")"
trap 'rm -rf "$stage"' EXIT
/usr/bin/clang++ -O2 -std=c++17 -I"$mlx/sd/src" "$src/noise.cpp" -o "$stage/noise"
digest="$("$stage/noise" 142 262144 | shasum -a 256)"
if [[ "${digest%% *}" != 273cd368bcac943c507020999370adb0139240b1d6989e4de48554fb3bdac1ad ]]; then
  echo 'Chroma seed check failed.' >&2
  exit 1
fi

if [[ -f "$launcher" && ! -e "$root/bin/chroma-q8" ]] && grep -q 'runtime/sd-cli' "$launcher"; then
  cp -p "$launcher" "$root/bin/chroma-q8"
fi
install -m 644 "$src/chroma.py" "$src/generate.py" "$src/photo_lora.py" "$src/upscale.py" "$src/assets.json" "$mlx/"
mv "$stage/noise" "$mlx/noise"
install -m 755 "$src/chroma" "$stage/chroma"
mv "$stage/chroma" "$launcher"
if [[ ! -L "$command_path" ]]; then
  ln -s "$launcher" "$command_path"
fi
echo "Installed $command_path"
