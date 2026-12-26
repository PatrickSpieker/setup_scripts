#!/bin/bash
set -euo pipefail

if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  echo 'FLUX requires macOS on Apple Silicon. Run from a native arm64 shell.' >&2
  exit 1
fi

src="$(cd "$(dirname "${BASH_SOURCE[0]}")/flux" && pwd)"
root="$HOME/.local/share/flux"
command_path="$HOME/.local/bin/flux"
if [[ -e "$command_path" || -L "$command_path" ]] && [[ "$(readlink "$command_path" || true)" != "$root/bin/flux" ]]; then
  echo "Refusing to replace another command at $command_path" >&2
  exit 1
fi

python_bin="$(brew --prefix python@3.12)/bin/python3.12"
[[ -x "$python_bin" ]] || { echo 'Run brew install python@3.12 first.' >&2; exit 1; }
mkdir -p "$root/bin" "$HOME/.local/bin"
"$python_bin" -m venv "$root/.venv"
python="$root/.venv/bin/python"
"$python" -m pip install --only-binary=:all: --require-hashes -r "$src/requirements.lock"
echo 'Checking FLUX.2 Klein 4B weights (16 GB on first install)...'
"$python" -I "$src/download.py"

install -m 644 "$src/flux.py" "$src/model.sha256" "$root/"
install -m 755 "$src/flux" "$root/bin/flux"
if [[ ! -L "$command_path" ]]; then
  ln -s "$root/bin/flux" "$command_path"
fi
echo "Installed $command_path"
