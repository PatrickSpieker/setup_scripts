# FLUX.2 Klein 4B on Apple Silicon

Run the standalone installer from the repo root. It needs Homebrew, a native
arm64 shell and about 20 GB free. Tested on an M2 Pro with 32 GB of memory.

```bash
brew install python@3.12  # already in the Brewfile
./scripts/install-flux.sh
flux --help
```

For a full laptop setup, use `INSTALL_FLUX=1 ./setup.sh` to include FLUX.
Plain `./setup.sh` skips the download. If your shell cannot find `flux`, add
`export PATH="$HOME/.local/bin:$PATH"` to your shell profile and reopen Terminal.

The installer creates an isolated environment in `~/.local/share/flux` and
links `~/.local/bin/flux`. It downloads the [16 GB BF16 checkpoint](https://huggingface.co/mflux-community/flux2-klein-4b-mflux-bf16/tree/45572819c402470e3b675e075015512a324055c3)
once. Rerun the installer to update the command or repair missing or corrupt
files. It verifies SHA-256 checksums and reuses intact weights. Inference runs
offline on Metal, independently of this checkout.

## Generate and edit

```bash
flux "A futuristic city at sunset" -o city.png
flux "Make it nighttime" -i city.png -o night.png
```

Both filenames refer to your Desktop. Use `./city.png` for the current folder
or supply a full path. Without `-o`, the name is `flux-<seed>.png`. Choose a
new name for each output. Preview opens each PNG unless you pass `--no-open`.

The default is 1024 × 1024 at four steps. For a faster batch with a timing
report in the current directory, run

```bash
flux "A red kettle" --width 512 --height 512 --seed 42 --repeat 4 --no-open --report timings.json
```

Dimensions must be multiples of 16. Each repeat increments the seed and
reuses the loaded model. Reports include the prompt, filenames, startup
time, per-image timings and peak MLX memory.
