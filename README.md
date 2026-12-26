# setup_scripts

Personal dev environment setup: dotfiles, AI agent skills, and install scripts for macOS.

## Quick Start

```bash
# Full setup (Homebrew, bash, neovim, skills, SwiftBar, etc.)
./setup.sh

# Or just install Homebrew packages
brew bundle --file Brewfile
```

> **Note:** After cloning, mark the setup script as executable: `chmod 755 ./setup.sh`

## Repo Structure

```
setup_scripts/
├── setup.sh                 # Main install script (Homebrew, bash, vim, skills, SwiftBar)
├── Brewfile                 # Homebrew packages (git, gh, neovim, ripgrep, fzf, codex, etc.; claude-code uses native installer)
├── AGENTS.md                # Agent-facing instructions. Linked as user-scope global rules to ~/.claude/CLAUDE.md and ~/.codex/AGENTS.md on every shell start (bashrc_main) and inside Moat (bootstrap_agent_homes.sh). In-repo symlink: .claude/claude.md → ../AGENTS.md.
├── moat.yaml                # Moat runtime config (grants, hooks for skills + pre-push)
├── bashrc_main              # Bash config (aliases, git shortcuts, PATH, oh-my-bash, fzf)
├── bash_profile_main        # Bash profile (sources bashrc)
├── vimrc_main               # Neovim config (vim-plug, keymaps, plugins)
├── vscode_settings.json     # VS Code settings
├── obsidian_vimrc           # Obsidian vim keybindings
├── hammerspoon/             # Hammerspoon Lua config (symlinked to ~/.hammerspoon/)
│   └── init.lua             #   Minimal starter: hyper+R reloads, alert on load
├── defaults/
│   ├── settings.json        # Claude Code defaults on the host (symlinked to ~/.claude/settings.json)
│   ├── settings-moat.json   # Claude Code defaults inside Moat (linked by bootstrap_agent_homes.sh --moat; container settings; MCP wiring lives in moat.yaml)
│   └── codex-moat-config.toml # Codex defaults inside Moat (copied to ~/.codex/config.toml)
├── hooks/
│   └── pre-push             # Blocks Claude Code from pushing to main/master (generic)
├── scripts/
│   ├── bootstrap_agent_homes.sh # Links skills/, settings.json, AGENTS.md into ~/.claude and ~/.codex (used by moat.yaml pre_run)
│   ├── install-chroma.sh    # Optional local Chroma1-HD image generation and variations
│   ├── install-flux.sh      # Optional local FLUX.2 Klein image generation and editing
│   └── playwright-mcp.sh    # Launcher for @playwright/mcp inside Moat — uses installed Chrome, bridges HTTPS_PROXY auth, ignores TLS-intercept certs
├── templates/
│   ├── moat.yaml            # Template moat config for Claude Code projects (used by `mcl`)
│   └── moat-codex.yaml      # Template moat config for Codex projects (used by `mco`)
├── skills/                  # AI agent skills (Claude Code + Codex CLI) — see Skills table below
├── chrome-extensions/       # Tiny unpacked Chrome extensions
└── swiftbar_plugins/
    ├── ai_token_usage.1m.py # Menu bar token usage tracker (Claude + Codex, 1-min refresh)
    └── moat_orphans.5m.py   # Menu bar warning for stale Moat containers (5-min refresh)
```

## Skills

Skills are tool-agnostic workflows that work in both Claude Code (`/skill-name`) and Codex CLI (`$skill-name`).

| Skill | Description |
|-------|-------------|
| `draft-email` | Draft and revise every email in Patrick's direct, conversational voice |
| `convert-pdf-to-epub` | Configure and run deterministic PDF-to-EPUB conversion |
| `gh-commit` | Create small, logical commits with conventional commit messages |
| `gh-ship` | Commit, push, and create PR in one step |
| `gh-review-pr` | Review a GitHub PR focusing on correctness, tests, and risk |
| `gh-fix-ci` | Find the first failing CI check and fix it |
| `gh-address-pr-comments` | Resolve actionable PR review comments one-by-one |
| `pr-screenshots` | Capture Playwright web screenshots for each changed user journey and embed them in the PR description |
| `record-product-demo` | Record and edit Antaeus web/iOS demos, preview locally, and optionally upload to Drive |
| `pr-screenshots-ios` | Capture deterministic iOS Simulator screenshots through XcodeBuildMCP and embed them in the PR description |
| `make-tests` | Add tests for the change you're working on |
| `tdd` | Test-driven development with red-green-refactor loop |
| `de-slop` | Remove AI artifacts and cleanup noise before a PR |
| `explore-repo` | Structured codebase exploration before planning or building |
| `obo` | Focus a sprawling conversation down to the precise task by asking one question at a time |
| `zoom-out` | Get a higher-level map of an unfamiliar area of code, using the language in CONTEXT.md |
| `improve-codebase-architecture` | Find deepening refactoring opportunities informed by CONTEXT.md and docs/adr/ |
| `spec-it` | Grill the user one question at a time to extract a complete implementation plan into context, update CONTEXT.md / ADRs as terms and decisions resolve, then ship the plan as a `spec/<slug>` PR off main with the plan as the description |
| `ubiquitous-language` | Drill-sergeant for the domain language. Reads/writes `language.md`, asks one DDD-loaded question at a time — surfacing missing behavior, false cognates, duplicate concepts, weak definitions — until the user explicitly stops |
| `work-forever` | Run in highly autonomous mode for long-running tasks |
| `subagent` | Delegate exploration to a non-interactive Codex exec run |
| `new-skill` | Create a new skill from conversation history |
| `youtube-extractor` | Extract transcripts, titles, and thumbnails from YouTube videos |
| `pdf-viewing` | OCR PDFs with page tracking and rasterize to images |
| `perfume-notes-board` | Create Pinterest-first top/middle/base perfume notes boards from a visual corpus |
| `moat-llms-full` | Load context on Moat (container runtime for AI agents) from a bundled llms.txt reference |
| `firebase-basics` | Firebase CLI setup and project management (install check, login, active project, web SDK) |
| `firebase-auth-basics` | Set up and use Firebase Authentication (provisioning, sign-in flows, security rules) |

### How skills are installed

- **Claude Code:** `setup.sh` symlinks `skills/` to `~/.claude/skills/`
- **Codex CLI:** `sync-skills` in `bashrc_main` symlinks each skill to `~/.codex/skills/` on every shell startup
- **Repo-specific skills:** Check project-local skills into `<project>/.agents/skills/`.
  If Claude Code needs the same repo skills, keep `<project>/.claude/skills` as
  a symlink to `../.agents/skills`.

### Codex flame chart command

Run `codex-flamechart 'codex://threads/<thread-id>'` from any terminal directory to generate and open a report on Desktop. The shell command installs its isolated dependencies on first use; see [flame chart usage](scripts/codex_trace/README.md).

## Dotfiles

| File | Installs to | Notes |
|------|-------------|-------|
| `bashrc_main` | `~/.bashrc` | Aliases, git shortcuts, PATH, fzf config, oh-my-bash (purity theme) |
| `bash_profile_main` | `~/.bash_profile` | Sources bashrc |
| `vimrc_main` | `~/.config/nvim/init.vim` | vim-plug managed; run `:PlugInstall` after setup |
| `vscode_settings.json` | `~/Library/Application Support/Code/User/settings.json` | |
| `hammerspoon/` | `~/.hammerspoon/` | Lua automation config; hyper (cmd+alt+ctrl) + R reloads |
| `obsidian_vimrc` | (manual) | Vim keybindings for Obsidian |

## Moat

`moat.yaml` configures the [Moat](https://majorcontext.com/moat/llms.txt) sandbox runtime:

- **Grants:** `claude`, `github`, `ssh:github.com`
- **post_build hook:** Runs once at image-build time. Sets up isolated git config files, configures `http.proxyAuthMethod` for Moat's authenticated proxy, and warms the `@playwright/mcp` npx cache so the first MCP probe doesn't time out.
- **pre_run hook:** Runs on every container start. Clones this repo to `/tmp/setup-scripts`, runs `bootstrap_agent_homes.sh --moat` (which symlinks `skills/`, `AGENTS.md`, and the container settings file into `~/.claude` and `~/.codex`), copies `defaults/codex-moat-config.toml` to `~/.codex/config.toml`, and sets per-worktree `core.hooksPath` so the repo's hooks fire inside the container.
- **Env:** `IN_MOAT=1` flags the container so tooling (e.g., the `pr-screenshots` skill) can pick between headful and headless behavior.

Because the clone happens in `pre_run` (not `post_build`), every Moat session pulls the latest `main` of `setup_scripts` rather than whatever was current at image-build time — skill edits on the host show up in the next container start without rebuilding the image.

The `pre_run` hook also enables `extensions.worktreeConfig` before writing `core.hooksPath` with `git config --worktree`, so each Moat container's hook configuration is isolated and doesn't write to the shared git common directory across worktrees.

### Playwright: host-headful, container-headless

The Claude settings file is split so the Playwright MCP server behaves differently in each context:

- **Host** (Codex defaults and Claude user-scope registration in `setup.sh`): Playwright runs **headful** via `npx @playwright/mcp@latest --browser chrome --sandbox --isolated`, so you can watch the browser.
- **Container** (`moat.yaml` and templates): the root build hook installs stable Chrome with `playwright install --with-deps chrome`; the shared launcher runs it **headless**, isolated, with sandboxing enabled. Rebuild images for browser security updates. Linux Chrome installation requires a supported architecture (Linux ARM64 is not supported); use a supported image/runtime. If Chrome or its sandbox cannot start, report the blocker instead of falling back to bundled Chromium or `--no-sandbox`.

There is no CDP, WebSocket, or port forwarding between host and container — each runs its own browser, fully isolated.

`templates/moat.yaml` is a starter config for Claude Code projects (used by `mcl`); `templates/moat-codex.yaml` is the equivalent for Codex projects (used by `mco`). Both use the same `hooksPath` approach, which means all hooks in `hooks/` are active. The hooks here are generic (only `pre-push` currently), so they're safe to drop into any repo.

## Hooks

| Hook | Purpose | Scope |
|------|---------|-------|
| `hooks/pre-push` | Prevents Claude Code (`$CLAUDECODE=1`) from pushing to `main` or `master` | Generic — safe for all repos |

## SwiftBar Plugins

- `swiftbar_plugins/ai_token_usage.1m.py` — token usage leaderboard for Claude Code and Codex (1-minute refresh).
- `swiftbar_plugins/moat_orphans.5m.py` — warning indicator for stale Moat containers (5-minute refresh).

Both are installed by `setup.sh` via a single symlink of `swiftbar_plugins/` to `~/.swiftbar/plugins/`.

## Shell Highlights

- `nvim` aliased as `vim`; `vi` left alone for git rebase compatibility
- `rm` routed to `trash` when available
- `noclobber` enabled
- fzf backed by ripgrep (`rg --files --hidden`)
- Git aliases: `gs` (status), `gc` (commit -am), `gacp` (add + commit + push), `gpoh` (push origin HEAD)
- Moat + Claude: `mcl` (new worktree session), `mclpr <pr>` (resume PR branch), `mclb <branch>` (resume any remote branch). Pass `-r`/`--rebuild` to any of these (and `mco`) to force rebuild of the container image.
- Docker: `sd` (open Docker), `sac` (start container system)

## Chroma1-HD

On an Apple Silicon Mac, run `./scripts/install-chroma.sh` for offline image generation and variations with MLX Q6 at 20 steps. The default applies the Realistic Style LoRA at 0.8 and upscales the 1024 × 1024 render to 2048 × 2048 with Real-ESRGAN.
Use `INSTALL_CHROMA=1 ./setup.sh` to include the 14.1 GB download during full setup.
See [installation and usage](scripts/chroma/README.md).

## FLUX.2 Klein 4B

On an Apple Silicon Mac, run `./scripts/install-flux.sh` for offline image generation and editing.
The 16 GB model download is optional during full setup (`INSTALL_FLUX=1 ./setup.sh`).
See [installation and usage](scripts/flux/README.md).

## PDF to EPUB

Run `scripts/install-pdf-to-epub.sh` to install the `pdf-to-epub` command. See [conversion documentation](scripts/pdf_to_epub/README.md) for usage, supported PDFs, and YAML configuration.

## Gaia MCP registration

The host Codex defaults register `gaia`, launch
`~/code/antaeus/gaia/dist/index.js`, and explicitly use the Gaia checkout as the
server's working directory. This avoids inheriting a chat's stale checkout path.

When migrating an existing registration:

1. Fully quit Codex before moving the checkout or changing its saved project
   path. Closing a chat or window is insufficient: the running app can overwrite
   saved project changes with its in-memory state.
2. Move the whole checkout from `~/code/antaeus/internal-mcp` to
   `~/code/antaeus/gaia`, including its git-ignored credential file. Run
   `npm ci && npm run build` from the new checkout.
3. While Codex remains closed, update the matching project's `rootPaths` entry
   in `~/.codex/.codex-global-state.json` under `local-projects` to the new
   checkout path and set its name to `Gaia`. Preserve other projects and settings.
4. Apply the Gaia registration from the host defaults. Remove the obsolete
   `ANTAEUS_ADMIN_API_TOKEN` setting from Gaia's environment and preserve other
   settings. Use Gaia’s Google Workspace sign-in. Remove the old
   `internal-mcp` or `internal_mcp` registration.
5. Reopen Codex and open the Gaia project at its new path. Verify in the actual
   chat that `mcp__gaia__hello_world` is available and returns `Hello from Gaia`.
   A standalone server test does not verify the chat's cached MCP connection.

See [Gaia's migration instructions](https://github.com/PatrickSpieker/gaia#migrate-an-existing-registration).
