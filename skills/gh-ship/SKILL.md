---
name: gh-ship
description: Commit, push, and create or update a pull request with consumer-visible interface changes, API contract diffs, required web or iOS walkthrough screenshots, and verification evidence. Use when shipping local changes to GitHub or updating an existing PR.
---

# Ship

Commit, push, and create or update a PR. Treat reviewer evidence as part of the change: infer changed surfaces from the diff, delegate required screenshots, describe API contract deltas, and use draft status when required evidence is incomplete.

## Local push checks

Before every push, including retries and docs-only changes, follow the target repo’s AGENTS.md and check the effective hook with `git rev-parse --git-path hooks/pre-push`. Run `pnpm run check:push-hook` when declared. If the required hook is missing, misdirected or non-executable, repair it using the repo’s setup and recheck, or run the full required checks manually on the clean commit being pushed. Stop on failure. Never bypass hooks or use a remote API to skip checks.

## Hard rules

- Never push to `main` or `master`. If currently there, create a feature branch yourself before continuing; when the repo has no convention, use `codex/short-desc`.
- Never push onto a branch whose PR is merged or closed. Recover onto a fresh branch as described below.
- Never use `git add .` or `git add -A`. Stage explicit paths only.
- Never include unrelated working-tree changes.
- Use one commit unless changes are clearly separate concerns.
- If there are no branch or working-tree diffs from the PR base, stop.
- Required screenshots and API descriptions gate **ready** status, not shipping. Incomplete evidence produces a draft PR with an explicit warning.
- Never automatically promote an existing draft PR to ready. Automatically downgrade a ready PR when required evidence becomes incomplete.

Read `AGENTS.md`, `CLAUDE.md`, and `CONTRIBUTING.md` when present.

## 1. Establish the branch and base

```bash
git branch --show-current
gh pr view --json state,number,url,baseRefName,body,isDraft 2>/dev/null || echo "NONE"
```

If on the default branch, create a feature branch before continuing. Choose a short kebab-case name from the requested work or current diff, prefer the repository's established branch prefix when obvious, and otherwise use `codex/<short-desc>`:

```bash
default_branch=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name)
cur=$(git branch --show-current)
if [ "$cur" = "$default_branch" ] || [ "$cur" = "main" ] || [ "$cur" = "master" ]; then
  new="codex/<short-desc>"
  git rev-parse --verify "$new" 2>/dev/null && new="${new}-$(date +%H%M%S)"
  git checkout -b "$new"
fi
```

If the current branch's PR is `MERGED` or `CLOSED`, do not add commits to it. Fetch the default branch, then create a fresh branch:

```bash
default_branch=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name)
git fetch origin "$default_branch:$default_branch" 2>/dev/null || git fetch origin "$default_branch"
cur=$(git branch --show-current)
new="${cur}-followup"
git rev-parse --verify "$new" 2>/dev/null && new="${new}-$(date +%H%M%S)"
git checkout -b "$new"
```

For independent work, stash only the intended paths, branch from `origin/$default_branch`, and restore them. Do not move unrelated changes.

Resolve the comparison base from the open PR when one exists, otherwise from the repository default:

```bash
BASE=$(gh pr view --json baseRefName -q .baseRefName 2>/dev/null || \
  gh repo view --json defaultBranchRef -q .defaultBranchRef.name)
git fetch origin "$BASE"
```

## 2. Inspect and classify the complete change

Inspect both committed branch work and pending changes:

```bash
git status --porcelain
git diff --name-status "origin/$BASE"...HEAD
git diff --name-status
git diff "origin/$BASE"...HEAD
git diff
```

Classify behavior from the diff, not merely from repository contents or file extensions.

### UI surfaces

Require screenshots only for consumer-visible UI changes:

- **Web:** pages, routes, components, copy, styling, interactions, or responsive behavior rendered in a browser.
- **iOS:** SwiftUI/UIKit views, navigation, copy, styling, interactions, or adaptive layout rendered by an iOS app.
- **Both:** capture both when both surfaces changed.
- **Neither:** tests, docs, configuration, models, and internal refactors without a visible delta do not require screenshots.

Infer affected user journeys from the changed behavior. Do not ask repositories to declare path mappings or launch commands before attempting discovery.

### API surfaces

Treat a change as an API contract change when it alters an external or service-to-service boundary, including HTTP routes, RPC methods, GraphQL operations/schema, protobuf or message formats, exported SDK methods, request/response DTOs, authentication, status codes, or documented errors.

For every changed contract, determine:

- classification:
  - `additive`: a backward-compatible new contract surface or optional capability; existing consumers continue working unchanged.
  - `compatible behavior change`: observable behavior, side effects, validation, defaults, status timing, or documented errors changed, but existing consumers should continue working correctly.
  - `breaking`: an existing consumer may need code, configuration, auth, data, or workflow changes to keep working correctly.
- breaking detail, when applicable: removed, renamed, required field added, response shape changed, auth changed, status or error semantics changed incompatibly, or documented behavior removed.
- native contract identifier, such as `PATCH /v1/orders/{id}` or `OrderService.Cancel`;
- **Before** contract;
- **After** contract;
- changed request, response, auth, status, error, or behavior semantics;
- evidence source: schema/spec, contract test, or implementation files.

Use schemas and contract tests first. When none exist, infer from routes, handlers, DTOs, and consumers, and label the evidence `inferred from implementation`. If the diff appears to alter a contract but the before/after contract cannot be reconstructed confidently, mark API evidence incomplete.

## 3. Capture required walkthroughs before committing

Choose a kebab-case PR slug from the branch or feature. Generated files live under:

```text
docs/screenshots/<pr-slug>/web/
docs/screenshots/<pr-slug>/ios/
```

For each changed UI surface, load and follow the corresponding skill in **capture mode**:

- Web: `/pr-screenshots` or `$pr-screenshots`.
- iOS: `/pr-screenshots-ios` or `$pr-screenshots-ios`.

For iOS, default to direct XcodeBuildMCP UI automation of the changed journeys. Reuse an existing focused XCUITest tour only when the screenshot skill determines it is more efficient; do not create a tour solely for PR screenshots. Let that skill discover and verify the project/workspace, scheme, and simulator context through XcodeBuildMCP before building or capturing. Do not substitute raw `xcodebuild`, `simctl`, or browser screenshots for native iOS evidence.

Pass the resolved base, slug, changed journeys, and pending diff context. Capture the resulting branch only, never a before image. Use one representative environment by default:

- Web: desktop `1400x860`; add mobile/tablet only for responsive changes.
- iOS: use a portrait iPhone on the newest available installed iOS runtime, minimum iOS 26.5. Pass its exact UDID and runtime to the screenshot skill; replace stale session defaults. Reuse existing devices; any additional devices must use that same runtime. Never download/reinstall older runtimes, create devices on them, or fall back to them for build compatibility. Missing runtime/device or SDK incompatibility is a capture blocker (ship draft), not a reason to downgrade. Add devices/orientations only for adaptive changes.

The delegated skill must remove obsolete PNGs only inside its platform directory, use isolated fixture/demo data or a fresh throwaway staging account, inspect every generated image, and return the captured paths grouped by journey or a precise blocker. If authentication or persisted server state is needed for a representative capture, create the staging account and test records yourself when the repository exposes a safe staging path; do not treat account creation as a reason to bail. Do not stage unsafe screenshots containing credentials, personal data, production records, or notifications. If representative evidence still cannot be produced safely, treat it as incomplete.

Do not abort when capture is blocked. Record the missing platform and blocker for the PR warning, then continue shipping as draft.

### iOS verification

For iOS code or build-configuration changes, follow repository validation instructions and use XcodeBuildMCP to build the affected app and run relevant existing tests. Reuse the verified project/workspace, scheme, and simulator context from capture; when no screenshots are required, discover that context first using the iOS screenshot skill's session setup. A successful screenshot capture establishes only the build and journeys actually exercised, not a passing test suite.

Record the scheme, configuration, simulator/runtime, checks run, results, and any skipped or blocked checks in `## Test Plan`. Use repository CI results when local validation is unavailable, identifying the checked commit. If required iOS validation fails or cannot be established, include the precise blocker and ship draft. A signing or device-only capability that cannot be exercised on the simulator must be reported as unverified, not as passed.

## 4. Stage and commit

Review the final status after capture. Stage only the intended source, tests, screenshot-tour files, and generated screenshots by explicit path:

```bash
git status --short
git add path/to/file1 path/to/file2 docs/screenshots/<pr-slug>/<platform>/
git commit -m "type(scope): short description"
```

Include initial screenshots and any screenshot-tour test in the same logical commit as the UI change. Use one commit unless the work contains clearly separate concerns. A later standalone screenshot refresh uses its own `docs: refresh PR screenshots` commit.

## 5. Push

Inside Moat, preflight SSH:

```bash
ssh -T git@github.com 2>&1
```

- `Hi <user>!` means proceed.
- `Permission denied (publickey)` means stop immediately and tell the user to run `ssh-add` on the host and restart the Moat run. Do not switch remotes, alter `insteadOf`, configure HTTPS credentials, or push through the API.

```bash
gh auth setup-git 2>/dev/null || true
git push -u origin "$(git branch --show-current)"
SHA=$(git rev-parse HEAD)
```

## 6. Compose the PR body

For a non-trivial change, use this hierarchy:

````markdown
## Interface Changes
<strictly consumer-visible behavior; no implementation detail>

### API Contract Changes
<include only when an API changed>

#### `PATCH /v1/orders/{id}` - breaking; required field added

**Before**
```http
PATCH /v1/orders/{id}
{ "status": "cancelled" }
-> 200 Order
```

**After**
```http
PATCH /v1/orders/{id}
{ "reason": string }
-> 202 Cancellation
```

Changed behavior: authentication unchanged; `409 conflict` added; processing is asynchronous.

Evidence: `openapi.yaml` and `tests/contracts/test_orders.py`.

### Walkthrough
<include only when web or iOS UI changed>

#### Web
##### <Journey>
<commit-pinned images and short captions>

#### iOS
##### <Journey>
<commit-pinned images and short captions>

## Implementation Changes
<non-obvious implementation choices; omit prose when the diff speaks for itself>

## Test Plan
<automated and manual verification>

## Rollout Steps
<concise numbered actions in execution order, including merge and promotion when applicable>
````

`### API Contract Changes` and `### Walkthrough` are generated authoritatively from the complete current base-to-branch diff on every run. Replace stale generated content rather than appending fragments. Preserve hand-written Interface, Implementation, and Test content that remains accurate.

Use native notation and fenced-language identifiers appropriate to each API. List every contract change, not only breaking ones.

Build screenshot URLs from the final commit SHA so they work in public and private repositories:

```html
<img src="https://github.com/<owner>/<repo>/blob/<SHA>/docs/screenshots/<slug>/<platform>/NN-name.png?raw=true" alt="..." width="900" />
```

Use `width="320"` for portrait iOS screenshots. Keep screenshots grouped by platform and journey.

When evidence is incomplete, keep the relevant subsection and add:

```markdown
> [!WARNING]
> Evidence incomplete; this PR remains draft.
> - Missing: iOS walkthrough
> - Blocker: XcodeBuildMCP is unavailable in this environment
```

For a pure internal refactor, retain `## Interface Changes` and write `none - internal refactor`. Trivial changes may stay concise, but must not omit applicable contract or walkthrough evidence.

### Rollout steps

Every PR, including trivial changes, must include `## Rollout Steps`. Read the repository's deployment instructions and relevant workflows, deployment configuration, environment examples, and migration scripts; reconcile them with the complete PR diff. Write a concise numbered sequence specific to this change:

- Always include **Merge the PR**, naming the target branch and any automatic deployment it triggers. Include **Promote to production** when the repo has a promotion workflow, with the exact command or UI action and artifact/ref to promote.
- Put prerequisites before the action that needs them, even when that means before merge. Order environment changes, migrations, merge, deployment, and promotion by actual dependencies; do not assume merge comes first.
- For each required environment-variable change, name the variable, whether to create/update/remove it, the target service and environment, the non-secret value or secret source, and any required restart/redeploy. Never put secret values in the PR.
- For migrations, backfills, or other manual operations, provide exact copyable commands, where to run them, and the target environment/database. Distinguish automatic deploy hooks from manual commands so operators do not run them twice. Include required waits or checks before advancing to the next step.
- For iOS releases, inspect the repository's release workflows and Fastlane configuration when present. Distinguish merging from distributing an app: identify the applicable version/build number, archive/upload workflow, TestFlight validation, and App Store submission/release steps, including manual or phased release when configured. Name the actual scheme, workflow/lane, and build artifact where established; do not invent a release pipeline or assume merge publishes to the App Store. Include signing, entitlements, or App Store configuration changes only when this diff requires them, referencing credential sources without exposing secrets.
- When iOS and backend changes ship together, order rollout so already-installed app versions remain supported during review and gradual adoption. State required compatibility windows or feature-flag sequencing from the changed contracts; do not assume all users update immediately.
- Use one short action per step, with separate `bash` blocks for commands when needed. Include concrete console navigation for UI-only actions. Link the relevant repo deployment instructions; a link alone is not a substitute for the steps.
- If merge/promotion are the only actions, say so briefly. If instructions or required values cannot be established, identify the specific unresolved item at the affected step instead of inventing a command or assuming no manual work.

Refresh this section on every PR update, preserving accurate operator-supplied details and removing stale steps. These are instructions for the operator; creating the PR does not itself authorize executing the rollout.

When tests were added or changed, include exact copyable commands. Give separate executable steps separate `bash` blocks.

**Diagrams.** When the PR introduces or changes a **state machine** (entity lifecycle, status-enum transitions, workflow), include a Mermaid `flowchart LR` block in the relevant section. Show **before -> after** when the change is to an existing machine, not just the after. Do not use `stateDiagram-v2`; GitHub's renderer silently clips its edge labels and does not honor `\n`. See `AGENTS.md` for the full convention.

## 7. Create or update the PR

Evidence is incomplete when any required platform walkthrough is blocked, any apparent API contract remains uncertain, or required iOS validation has failed or remains unverified.

For a new PR:

```bash
# Complete evidence: create ready (the default).
gh pr create --title "type(scope): desc" --body-file /tmp/pr-body.md

# Incomplete evidence: create draft.
gh pr create --draft --title "type(scope): desc" --body-file /tmp/pr-body.md
```

For an existing open PR, update the description through REST:

```bash
OWNER_REPO=$(gh repo view --json nameWithOwner -q .nameWithOwner)
PR=$(gh pr view --json number -q .number)
gh api --method PATCH "repos/$OWNER_REPO/pulls/$PR" \
  -F body=@/tmp/pr-body.md --jq .html_url
```

If evidence is incomplete and the existing PR is ready, downgrade it:

```bash
gh pr ready --undo "$PR"
```

Never mark an existing draft ready automatically, even when all evidence is now complete; it may be draft for an unrelated reason.

**PR edit API rule:** for title/body/base edits, prefer `gh api --method PATCH "repos/{owner}/{repo}/pulls/$PR"` over `gh pr edit`. `gh pr edit` is convenient and still documented, but it has a recurring GraphQL failure mode where it fetches Projects/classic `projectCards` even when only changing the body/title, which can break in automation or with narrower tokens. The REST update endpoint is narrower and only needs Pull requests write permission. `gh pr edit` is still acceptable for labels, reviewers, assignees, milestones, or projects when you specifically need those high-level helpers.

Report the PR URL, readiness state, captured screenshot counts by platform/journey, API contract count, and any unresolved evidence.

## Production hotfixes

For repositories that promote `main` to `production` by fast-forward, every direct
production hotfix or cherry-pick must be followed by merging `production` back into
`main`. Include this in the PR rollout steps and complete it when the authorized
release scope includes merging. Otherwise, identify the pending merge-back explicitly.
Use a real merge preserving both parents, including when main already contains the
same patch. Squash, rebase, or another cherry-pick will not restore ancestry. Inspect
and resolve conflicts without dropping either branch's changes; never force-push or
use the `ours` strategy to bypass reconciliation.

After merging, fetch both remote branches and verify:

```bash
git fetch origin main production
git merge-base --is-ancestor origin/production origin/main
```

Do not call the hotfix release complete until this succeeds. For a history-only
repair, also verify the merge changes no files relative to the pre-merge main tip.

## Edge cases

- **Working tree has unrelated changes:** leave them unstaged and unmentioned in the commit.
- **No `origin`:** stop; push and PR creation require it.
- **Capture succeeds for one platform and fails for another:** embed the successful evidence, warn for the missing platform, and ship draft.
- **Existing screenshots are stale:** regenerate the applicable platform directory and update URLs to the new SHA.
- **Screenshot refresh after review:** invoke the platform screenshot skill independently; it owns a separate refresh commit and updates only its generated platform block.

## Moat

The `ssh:github.com` grant proxies the host SSH agent. A system Git config rewrites GitHub HTTPS URLs to SSH, so there is no HTTPS fallback. `gh` commands use the GitHub API grant.
