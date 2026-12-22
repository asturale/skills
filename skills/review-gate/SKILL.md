---
name: review-gate
description: >
  One answer to "has this been reviewed enough?": a risk table that says which review a
  change needs before merge, deploy, go-live or making a repo public, plus ready-to-paste
  prompts for a fresh reviewer subagent. Use before merging or deploying, before opening or
  approving a PR, and when asked "is this reviewed / ready to merge / safe to ship".
  It picks the review; the review itself is done by a review skill or the prompts below.
---

# Review gate

A review by the session that wrote the code counts only at the lowest risk level: the
author checks what they already believe. Higher levels need a reviewer with fresh context.

## 1. Classify the change

List what changed (`git diff --stat <base>...HEAD`) and take the **highest** row that
matches any file. If unsure between two rows, take the higher.

| Change | Review required before merge |
|---|---|
| Text, docs, content, images only | None beyond your own read-through |
| Ordinary code | **Quality review** by a fresh subagent that gets the repo and the diff, not your conclusion |
| Login/sessions, forms and public endpoints, payment code, CI workflows, Dockerfile/compose/unit files, install scripts, anything run as root/sudo, a new dependency, the first commit of a new service, any change to a public repo | **Security review** by a fresh subagent, plus the hardening checklist (`secure-defaults`; also `ci-defaults`, `agent-defaults`, `privacy-defaults` where the change touches CI, agent tooling or personal data). Findings go to the human before merge |
| A site or service going live | The row above, plus a go-live security checklist (TLS, headers, auth on every route, backups, monitoring, no debug output) |
| Quarterly, and before a repo becomes public | Full-repo audit plus `publish-check` (history included, not only the current tree) |

"Docs only" that edits a workflow example, an install command or a config snippet people
will copy is code. A dependency bump is a new dependency when the major version or the
publisher changes.

## 2. Run the review without anchoring it

- Spawn a **fresh** subagent. Give it the repo path and the diff range. Do not give it
  your summary, your reasoning, what you tested or what you think is fine: a reviewer
  handed a conclusion tends to return it confirmed.
- Use a review skill if you have one (for example `ponytail-review` for quality,
  `security-review` for security), or paste a prompt from section 4.
- Its report is a set of claims. Open the cited file and line for every finding before
  you act on it or dismiss it.

## 3. Close the gate

- Fix confirmed findings, then re-run the check that covers them. A security fix gets a
  second look by a fresh reviewer, limited to the fix.
- Security level: send the human a short list (finding, severity, fixed or accepted and
  why) **before** merging. Accepting a risk is their decision.
- Merge when CI is green and the review of the right level is done. State the level and
  who reviewed in the PR or the hand-off, e.g. "Review: security, fresh subagent, 2
  findings fixed, 1 accepted by owner".
- No review possible (no subagents, no time)? Say "not reviewed" in plain words. Never
  report a self-review as a review.

## 4. Prompts for the fresh reviewer

Quality review:

```text
Review the change in <repo path>, range <base>..<head> (run: git diff <base>..<head>).
You get no description of the intent on purpose. Read the diff, then the code it
connects to: callers, callees, tests, config.
Look for: wrong logic and unhandled cases, behaviour under real load and bad input,
risky code without a test, data loss or irreversible effects, slow paths, code that is
not needed. Do not report style.
For each finding give: file:line, what goes wrong, a concrete input or sequence that
triggers it (run it if you can and paste the output), severity (high/medium/low), and
the smallest fix. Mark anything you could not verify as "unverified".
End with what you did not look at. If you find nothing, say so; do not pad the list.
Do not change any files.
```

Security review:

```text
Security-review the change in <repo path>, range <base>..<head>. You get no description
on purpose. Read the diff and everything it touches or exposes.
Check: who can reach each new or changed entry point without logging in; input that
reaches a shell, query, file path, template, URL fetch or deserialiser; authorisation on
every object access; secrets in code, logs, URLs, argv or history; session and cookie
handling; CI workflow triggers, permissions, unpinned actions and use of untrusted input;
container and install scripts running as root or piping downloads to a shell; new
dependencies (publisher, install scripts, maintenance).
Also list protections that are missing rather than broken: rate limits, size limits,
timeouts, security headers, fail-closed error handling.
For each finding give: file:line, the attacker and what they gain, the exact request or
input that exploits it (try it against a local run if you can and paste the result),
severity, and the fix. Separate "confirmed" from "suspected". End with what you did not
cover. Do not change any files and do not print secret values.
```

## Proof

- The changed files were listed and the risk row was named.
- For code and above: a fresh subagent was spawned with repo and diff only, and its
  findings were checked against the cited lines.
- For the security level: the findings list was sent to the human before the merge.
- The hand-off states the review level, or says "not reviewed".
