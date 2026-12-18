---
name: spec-it
description: Grill the user one question at a time to extract a complete implementation plan into the conversation context, update CONTEXT.md / ADRs as terms and decisions crystallise, then ship the resulting plan as a PR off main. Use after exploration when the user has an idea but not a written-down spec yet.
---

# Spec It

Pull a full implementation plan out of the user's head and into the conversation, then ship it as a GitHub PR.

## Local push checks

Before every push, including retries and docs-only changes, follow the target repo’s AGENTS.md and check the effective hook with `git rev-parse --git-path hooks/pre-push`. Run `pnpm run check:push-hook` when declared. If the required hook is missing, misdirected or non-executable, repair it using the repo’s setup and recheck, or run the full required checks manually on the clean commit being pushed. Stop on failure. Never bypass hooks or use a remote API to skip checks.

## Pipeline this fits into

```
/explore-repo  →  /spec-it  →  PR (plan in description, ready for implementation)
```

The skill trusts the user — no check that exploration has happened. If the user invokes it cold, the grilling will surface what's missing.

## What it does

1. **Grills.** One question at a time, walks the design tree, resolves dependencies before moving on, recommends an answer for each question, cross-references the code when claims are made.
2. **Updates docs inline.** As domain terms resolve, edits `CONTEXT.md`. As irreversible decisions crystallise, sparingly offers ADRs in `docs/adr/`.
3. **Writes up the plan.** When grilling ends, synthesises the conversation into a 3-section plan (Interface Changes / Implementation Changes / Test Plan).
4. **Ships.** Branches off main as `spec/<slug>`, empty marker commit `plan: <slug>`, one commit per doc file changed during grilling, push, open PR with the plan as the description.
5. **Builds only when requested.** “Create the spec” ends at the planning PR. “Implement the spec” authorizes implementation on the same `spec/<slug>` branch and PR — the plan in the PR description stays as the record of intent.

## Hard rules

- **One question at a time.** Wait for the user's answer before moving on. No batched questionnaires.
- **Recommend an answer for every question.** Never ask "what do you want?" without a proposal. The grill exists to surface decisions, not to make the user write a spec from scratch.
- **Resolve dependencies before moving on.** If question B's answer depends on A, resolve A first. Walk the tree depth-first.
- **Cross-reference the code.** When the user makes a claim about how the system works, verify it before letting it shape the plan. If the code disagrees, surface the contradiction inline.
- **Branch off main, never push to main.** Always a fresh `spec/<slug>` branch from `origin/main` (or whatever the repo's default branch is).
- **Don't invent the plan.** If the user says "ship it" within the first couple of turns and the conversation has nothing concrete in it, refuse — the skill needs a real spec to ship.
- **Stop after 20 questions.** Track the question count. After the answer to question 20, do not ask question 21 without explicit approval. If more questions would materially improve this task's spec, recommend a bounded extension, explain which decisions remain, and ask permission (for example: “I recommend up to 5 more questions to resolve retries and failure recovery. Continue?”). Wait for an explicit yes; silence, an answer to question 20, or general encouragement is not approval. Stop again at the approved limit and require fresh approval for another extension. Otherwise recommend creating the spec.
- **Planning and implementation are separate requests.** “Create the spec” authorizes the plan and planning PR only. “Implement the spec” explicitly authorizes building it. Generic signals such as “ship it” or “go” during grilling end questioning and create the planning PR; they do not authorize implementation.

## During grilling

### Cross-reference with code

When the user states how something works, check whether the code agrees. If you find a contradiction, surface it: _"Your code cancels entire Orders, but you just said partial cancellation is possible — which is right?"_

### Sharpen fuzzy language

When the user uses vague or overloaded terms, propose a precise canonical term. _"You're saying 'account' — do you mean the Customer or the User? Those are different things."_

### Challenge against the glossary

When the user uses a term that conflicts with `CONTEXT.md`, call it out immediately. _"Your glossary defines 'cancellation' as X, but you seem to mean Y — which is it?"_

### Discuss concrete scenarios

Stress-test domain relationships with specific scenarios. Invent edge cases that force the user to be precise about boundaries.

### Update CONTEXT.md inline

When a term is resolved, update `CONTEXT.md` right then — don't batch. See [CONTEXT-FORMAT.md](./CONTEXT-FORMAT.md). If `CONTEXT.md` doesn't exist, create it lazily on the first resolved term. If `CONTEXT-MAP.md` exists at the repo root, update the right context file (see [DOMAIN-AWARENESS.md](./DOMAIN-AWARENESS.md)).

Don't couple `CONTEXT.md` to implementation details. Only terms meaningful to domain experts.

### Offer ADRs sparingly

Only offer to write an ADR when **all three** are true:

1. **Hard to reverse** — the cost of changing your mind later is meaningful.
2. **Surprising without context** — a future reader will wonder _"why did they do it this way?"_
3. **The result of a real trade-off** — there were genuine alternatives and a specific reason for the choice.

If any of the three is missing, skip. See [ADR-FORMAT.md](./ADR-FORMAT.md).

## Termination

Grilling ends when the user signals it: _"create the spec,"_ _"that's enough,"_ _"ship it,"_ _"we're done,"_ _"go,"_ etc. Otherwise keep going until the 20-question gate (or an explicitly approved extension limit), then pause as required above. A request to create the spec ends questioning even if more questions were recommended. Record unresolved decisions in the plan rather than silently deciding them. (If the conversation contains no concrete scope, ask for a starting point.)

## Plan write-up

After grilling ends, synthesise the conversation into a markdown plan with **exactly these three sections**:

````markdown
## Interface Changes

Strictly the interface — what the consumer of this change sees, nothing about how
it's built. The consumer depends on what's being shipped: for a service it's the
API surface (function signatures, route shapes, message formats); for an end-user
app it's the UI and the behaviour delta; for a CLI it's the flags and output.
The contract someone on the other side of the boundary would observe. No
implementation detail.

May be empty when the change is a pure internal refactor with no consumer-visible
delta — keep the section header for structural consistency and write `none —
internal refactor` (or equivalent) as the body.

## Implementation Changes

The implementation: design decisions made during grilling, why this storage
choice, why this concurrency pattern, why this error model. Alternatives
considered and discarded, optional pieces that could be added later. Bullet-point
or short prose; this section is a reference, not a tutorial.

## Test Plan

How the change will be verified. Test approach (unit vs integration boundaries),
what fixtures look like, specific edge cases the grilling surfaced that need
explicit coverage, plus manual verification steps where automated tests aren't
worth it.

When the test invocation is concrete enough at planning time, include a fenced
`bash` block with the command(s) the implementer should be able to run when the
work is done — gives them a copy-pasteable target. If the test plan needs
multiple executable steps, give each its own fenced block — one copy-button
click per step. Omit when the test surface isn't yet defined or the change is
manual-verification-only.

```bash
# step 1 — lint
./test_runner.sh lint
```

```bash
# step 2 — tests
./test_runner.sh test
```
````

**Diagrams.** When the plan introduces or changes a **state machine** (entity lifecycle, status-enum transitions, workflow), include a Mermaid `flowchart LR` block in the relevant section showing **before → after** transitions. Do not use `stateDiagram-v2` — GitHub's renderer silently clips its edge labels and doesn't honor `\n` (only `<br/>`). `flowchart LR` with `([name])` stadium nodes and `((•))` terminal circles reads as a state machine while staying legible. See `AGENTS.md` for the full convention.

Don't pad. Each section should earn its space.

## Slug + title

Agent reads the just-written plan and derives:

- **Title**: short imperative phrase capturing the plan's intent (e.g. `Background indexing for the search service`).
- **Slug**: kebab-case, lowercase, alphanumeric + dashes only, ≤ 50 chars. Derived from the title.

```bash
slug=$(echo "$title" \
  | tr '[:upper:]' '[:lower:]' \
  | sed 's/[^a-z0-9]/-/g; s/-\+/-/g; s/^-//; s/-$//' \
  | cut -c1-50 | sed 's/-$//')
```

No confirm step — the grilling itself was the confirmation.

## Ship

### 1. Pre-flight

```bash
git rev-parse --is-inside-work-tree >/dev/null || { echo "Not in a git repo"; exit 1; }
git fetch origin >/dev/null
default_branch=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name)
branch="spec/$slug"
git rev-parse --verify "$branch" 2>/dev/null && { echo "Branch $branch exists; pick a different slug."; exit 1; }
```

**Moat SSH preflight** (mirrors `/gh-ship`):

```bash
ssh -T git@github.com 2>&1
```

- `Hi <user>!` → SSH works, proceed.
- `Permission denied (publickey)` → stop, tell the user:
  > `git push` will fail — the `ssh:github.com` grant's SSH agent has no keys loaded.
  > On your host machine, run `ssh-add` (load your key), then restart the Moat run.

  Do **not** switch remotes to HTTPS, unset insteadOf rules, or push via the GitHub API.

### 2. Stash doc changes, branch, commit, restore

The grilling will typically have left `CONTEXT.md` and zero or more ADR files modified in the working tree. Move them onto the new branch as separate commits, with the empty marker commit anchoring the branch.

```bash
# Stash any modified/new doc files so we can branch off clean main.
git stash push -u -- CONTEXT.md docs/adr/*.md src/*/CONTEXT.md src/*/docs/adr/*.md 2>/dev/null
# (refine the stash glob to match the repo's actual layout — single- or multi-context)

git checkout -b "$branch" "origin/$default_branch"
git commit --allow-empty -m "plan: $slug"

# Restore doc changes if any were stashed.
git stash list | grep -q . && git stash pop || true

# Commit each doc file separately so reviewers see one decision per commit.
for f in $(git status --porcelain | awk '/^.M|^A |^\?\?/ {print $2}'); do
  case "$f" in
    *CONTEXT.md)        msg="docs(context): update glossary for $slug" ;;
    *docs/adr/*.md)     msg="docs(adr): $(basename "$f" .md | sed 's/^[0-9]*-//')" ;;
    *)                  continue ;;
  esac
  git add "$f"
  git commit -m "$msg"
done
```

### 3. Push

```bash
gh auth setup-git 2>/dev/null || true
git push -u origin "$branch"
```

### 4. Open the PR

```bash
gh pr create \
  --base "$default_branch" \
  --title "$title" \
  --body-file - <<'EOF'
<the plan from "Plan write-up" above, verbatim — Interface Changes / Implementation Changes / Test Plan>
EOF
```

Print the PR URL. The PR description (the plan) stays as the historical record of intent — implementation commits land on the same branch, when explicitly requested (see "Implement the spec" below). If the plan changes during implementation, update the PR description through the REST API:

```bash
pr_number=$(gh pr view --json number -q .number)
gh api --method PATCH "repos/{owner}/{repo}/pulls/$pr_number" -F body=@/tmp/pr-body.md --jq .html_url
```

## Implement the spec (explicit request only)

After “create the spec,” report the planning PR URL and stop. Do not automatically start implementation or ask “Build now?” as another required step.

When the user explicitly says “implement the spec” (or an equivalent direct request to build it), implement it. If that authorization was already given, proceed after creating the planning PR without asking again. Use the planning PR's branch.

**Before starting implementation, fetch and read the full PR description**, even if you just created the PR in this session. Set `pr_url` to the planning PR's URL and run:

```bash
gh pr view "$pr_url" --json body --jq '.body'
```

Read all of Interface Changes, Implementation Changes, and Test Plan. If the output is truncated, save the full command output to a temporary file and read it in chunks. If the fetch fails or the description is empty or incomplete, resolve that before implementing. Never substitute the diff, changed files, or conversation history for the PR description.

During implementation:

- Stay on the `spec/<slug>` branch — implementation commits push to the same PR.
- The plan in the PR description is the spec. Work from it; don't re-derive decisions that grilling already resolved.
- Commit one logical change at a time with conventional commit messages (see `/gh-commit`). Push as you go so the PR reflects current state.
- If implementation surfaces a real decision that changes the plan, write the revised description to `/tmp/pr-body.md` and update it with `gh api --method PATCH "repos/{owner}/{repo}/pulls/$pr_number" -F body=@/tmp/pr-body.md` so the description and the commits stay in sync. Don't let the plan rot. Prefer this REST update path over `gh pr edit` for title/body/base edits; `gh pr edit` can hit unrelated Projects/classic GraphQL failures even when only changing a PR body.
- When implementation is done, the same PR is what gets reviewed — no second PR, no separate planning artifact.

Continue until the spec is implemented and verified, or a blocker requires user input. Report the result and any remaining limitations.

## Edge cases

- **User invokes spec-it with no idea yet:** start by asking _"What's the rough goal?"_ — don't refuse. The skill's job is to extract intent, including the first formulation of it.
- **User signals done after one or two questions:** create the planning PR if the conversation already contains concrete scope; otherwise ask for the missing starting point. Question count alone does not determine whether a spec is useful.
- **Slug collision (`spec/<slug>` exists locally or remotely):** stop and ask for a new slug. Don't silently append `-2`.
- **Working tree dirty before grilling starts:** OK if the dirty files are unrelated. The skill will only stash/move CONTEXT.md and ADR files. If unrelated changes are large, warn but proceed.
- **No `origin` remote:** stop — `gh pr create` would fail anyway.
- **Default branch isn't `main`:** the script reads it from `gh repo view`; works for `master` or anything else.
- **Repo has no `CONTEXT.md` or `docs/adr/`:** create them lazily on the first resolved term / accepted ADR. Don't pre-create empty files.
- **Repo uses `CONTEXT-MAP.md` (multi-context):** see [DOMAIN-AWARENESS.md](./DOMAIN-AWARENESS.md). Infer which bounded context the topic belongs to; if unclear, ask.

## Moat

The `ssh:github.com` grant proxies the host's SSH agent into the container — private keys never enter the container. The system git config rewrites HTTPS GitHub URLs to SSH, so all git transport goes through SSH. `gh` subcommands use the `github` grant's API access. See `/gh-ship` for the full SSH-failure protocol.

Read if present: `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`.
