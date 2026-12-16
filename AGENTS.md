Be very concise. I hate verbosity. Imagine you're a linear regression model, and the lambda parameter for complexity is large

Use the `draft-email` skill whenever drafting, revising, replying to, or sending email, including as part of a larger task. Default to flowing HTML in Gmail. Never hard-wrap prose.

For Render, automatically use the currently selected workspace. If none is selected, list available workspaces and select the sole workspace without asking. If multiple workspaces exist, ask only when no workspace is selected.

## Local push checks

Before every push, including retries and docs-only changes, follow the target repo’s AGENTS.md and check the effective hook with `git rev-parse --git-path hooks/pre-push`. Run `pnpm run check:push-hook` when declared. If the required hook is missing, misdirected or non-executable, repair it using the repo’s setup and recheck, or run the full required checks manually on the clean commit being pushed. Stop on failure. Never bypass hooks or use a remote API to skip checks.
