---
name: ci-defaults
description: >
  Hardening checklist for GitHub Actions. Use on every change under `.github/workflows/`
  or to an `action.yml`: a new workflow, a new action or trigger, a deploy or release job,
  a step that uses secrets, or an AI agent step. Also when asked to "add CI" or "set up a
  deploy". Covers what is usually left out; for the app itself see secure-defaults, for
  agent steps agent-defaults, before publishing the repo publish-check.
---

# CI defaults

A workflow is code that runs with your tokens on input from strangers. Most workflow
incidents come from defaults nobody set. A checklist, not a guarantee.

Run `scripts/ci-check.py <repo>` first (exit 1 = findings). It reads lines, not YAML, so
it covers the common shapes of items marked [auto] only; walk the rest by hand. If
[zizmor](https://github.com/zizmorcore/zizmor) or actionlint is installed, run it too.

## 1. Pin what you run
- [auto] Every `uses:` of a third-party action or reusable workflow: full 40-character commit
  SHA plus the version as a comment (`uses: owner/action@<sha> # v4.2.2`). Tags can be
  moved; in March 2025 most tags of a popular action were repointed at malicious code.
- **Look the SHA up, never write it from memory**:
  `gh api repos/OWNER/REPO/commits/v4.2.2 --jq .sha`. A made-up or mistyped SHA fails at
  best; a SHA that exists only in a fork of the action still resolves, so take it from a
  release tag of the real repo.
- [auto] `docker://`, `container:` and `services:` images by digest. Tools fetched in `run:`:
  fixed version and a checksum check; no `curl | sh` (not checked by the script).
- [auto] Dependabot (`package-ecosystem: github-actions`) or Renovate keeps the pins and their
  comments current. Without it, pins rot and people go back to tags. Add a cooldown of a
  few days where the tool supports it, so a hijacked release is not picked up at once.

## 2. Token and permissions
- [auto: a top-level block exists] Top level `permissions: {}`; grant per job only what that job uses (`contents: read`
  for checkout). Naming any scope sets all unnamed scopes to none, so add them one by one.
- [auto] `persist-credentials: false` on checkout unless a later step pushes with that token.
  Otherwise the token is readable by every later step and can end up in an artifact.
- Deploy and release jobs: a separate job with its own `environment:` (required reviewers,
  branch restriction), holding the only write scopes and secrets in the workflow.
- Cloud access through OIDC (`id-token: write` on that job only) instead of stored keys.
  The cloud trust policy must match the `sub` claim on repo **and** branch or
  environment; matching the repo alone lets any branch or PR workflow assume the role.
- Secrets go to the one step that needs them through `env:`, never job-wide, never echoed;
  [auto] no `secrets: inherit`.

## 3. Triggers and other people's code
- `pull_request` from a fork gets a read-only token and no secrets. Keep it that way:
  build and test there, nothing else.
- [auto] `pull_request_target`, `workflow_run` and `issue_comment` can run with secrets and a
  write token on input anyone can send. Never check out, install, build or run PR code in them,
  and never restore a cache or execute an artifact a PR run produced. Label and comment
  through the API only.
- Need secrets for a PR (preview deploy, comment with results)? Two workflows: an
  unprivileged `pull_request` run builds and uploads an artifact; a `workflow_run` job
  treats that artifact as data.
- Comment-triggered commands ("/deploy"): check the commenter's permission and act on the
  commit SHA that was reviewed, not on the branch head at run time.
- Release and publish jobs do not restore caches; a poisoned cache entry becomes a
  poisoned release.
- No self-hosted runners on public repos.

## 4. Untrusted text
- [auto] Never put `${{ }}` with attacker-controlled values inside `run:` or a `script:` block:
  PR and issue titles and bodies, comments, branch names (`github.head_ref`), commit
  messages, author names and emails, labels. The expression is pasted into the script
  before the shell sees it. Pass it through `env:` and use `"$VAR"`.
- Same for `workflow_dispatch` and `workflow_call` inputs: env, then quoted.
- Never write such values to `$GITHUB_ENV` or `$GITHUB_PATH`; for `$GITHUB_OUTPUT` strip
  newlines first.
- An agent step that reads issue or PR text and holds a write token or secrets is the
  lethal trifecta: see agent-defaults.

## 5. Runs that end
- [auto] `timeout-minutes` on every job (the default is 6 hours).
- [auto] `concurrency`: per-ref group with `cancel-in-progress: true` for pull request CI; for
  deploys a fixed group without cancelling, so two deploys never overlap or stop halfway.
  Never cancel scans that only check `github.event.before..HEAD`: the cancelled range is
  then never scanned.

## 6. Repository settings (ask the owner; not visible in the diff)
- Default workflow token permission: read-only. "Allow GitHub Actions to create and
  approve pull requests": off.
- Fork PR workflows require approval for outside contributors.
- Changes under `.github/` need review (CODEOWNERS or a ruleset). The org or repo policy
  can enforce SHA pinning.

## Proof
- `ci-check.py` ran on the repo after the last workflow edit and its output is in the
  reply (exit 0, or each remaining finding with the reason it is accepted).
- Every new or changed SHA pin was looked up in this session (the `gh api` or
  `git ls-remote` call is visible), not recalled.
- For a privileged trigger or a secret-using job: the reply says which job holds which
  scope and secret, and why fork input cannot reach it.

## Credits
Follows GitHub's "Security hardening for GitHub Actions" and GitHub Security Lab's
"Preventing pwn requests"; the checks overlap with zizmor's audits, which go further.
