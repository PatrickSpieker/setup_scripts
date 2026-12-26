# Chroma1-HD on Apple Silicon

Run the standalone installer from the repo root in a native arm64 shell.
It needs Homebrew Python 3.12, Xcode Command Line Tools and about 16 GB free.
Tested on an M2 Pro with 32 GB of memory.

```bash
brew install python@3.12  # already in the Brewfile
./scripts/install-chroma.sh
chroma --help
```

To include Chroma during laptop setup, run `INSTALL_CHROMA=1 ./setup.sh`.
Plain `./setup.sh` skips the download. FLUX has a separate opt-in flag.
If your shell cannot find `chroma`, add `export PATH="$HOME/.local/bin:$PATH"`
to your shell profile and reopen Terminal.

The installer links `~/.local/bin/chroma` and installs an isolated environment
in `~/.local/share/chroma/mlx`. It verifies 13.9 GB of pinned files and reuses
intact downloads on subsequent runs. Inference runs offline, independently of
this checkout. Upgrading from the original Q8 command preserves it at
`~/.local/share/chroma/bin/chroma-q8`.

## Generate and vary

```bash
chroma "A sailboat on a turquoise lake at sunrise" -o lake.png
chroma "A watercolor of a sailboat on a lake at dusk" -i lake.png -o dusk.png --strength 0.55
```

Bare image filenames use the Desktop. Use `./lake.png` for the current folder.
Without `-o`, the name is `chroma-<seed>.png`. Existing files are protected.
Preview opens each PNG unless you pass `--no-open`.

The default is MLX Q6 at 1024 × 1024 with 20 Euler steps, beta scheduling
and CFG 3.8. With `-i`, describe the finished scene. Lower strength preserves
more of the source. The default strength is 0.65. Input images resize to the
output dimensions, so match the aspect ratio with `--width` and `--height`
in multiples of 16.

```bash
chroma "A red kettle" --width 512 --height 512 --steps 12 --seed 42 --repeat 2 --no-open --report timings.json
```

Each repeat starts a fresh process and increments the seed. Reports include
prompts and wall times including startup and saving. Use `-n` for a negative
prompt and `--verbose` for diagnostics.

## Components

The [MLX port](https://huggingface.co/tillknuesting/chroma1-hd-mlx) supplies
the Q6 transformer, Q8 T5 encoder and VAE. The local worker adds image-to-image
support with the bundled VAE encoder. A small helper uses the
[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) CPU
noise generator to keep starting noise consistent with the prior Q8 command.
