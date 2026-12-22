---
name: agent-defaults
description: >
  Design checklist for anything where model output triggers actions: chat bots with tools,
  MCP servers, CI agents that fix or review code, agents that start other agents or
  sessions, mail and web summarisers that can act. Use when building or changing one, when
  adding a tool, input channel or permission to one, and when asked whether an agent is
  safe against prompt injection. General service hardening is in secure-defaults (its
  "Agents and LLM output" section is the two-line version of this); workflows: ci-defaults.
---

# Agent defaults

Prompt injection cannot be filtered out reliably. Design so that a fully hijacked model
still cannot do damage: the limits live in code and permissions, never in the prompt.
A checklist, not a guarantee. Record the answers in the README "Security" section.

## 1. Draw the map first
List three things before writing code:
- **Inputs** and who can write into each: chat messages, quoted/forwarded/replied-to
  messages, file names and contents, web pages, mail, issue and PR text, commit messages,
  tool results, other agents' output, the repo the agent works in.
- **Reach**: per tool, what it can read, change or send.
- **Ways out**: replies, HTTP requests, mail, commits, comments, logs someone else reads.

Then apply the **lethal trifecta** test to every agent context: private data + untrusted
content + a way out, all three in one context, means data can be stolen. Remove one leg.
Ways out that get missed: a URL the model may fetch (data in the query string), a rendered
markdown image or link, a commit or PR comment, an error echoed to a public channel, and
the reply itself when the sender is the attacker.

## 2. Who may talk to it
- Allowlist senders by the platform's stable numeric ID, never display name or username.
  Check it on every event type, not only messages: edits, button callbacks, inline
  queries, reactions, being added to a group. In a group, every member is a sender.
- Content an allowed sender passes along (forward, quote, attachment, pasted page) is
  untrusted data. An allowed sender does not make the content allowed.
- Access changes (pairing, allowlist edits, mode switches such as auto-approve) are never
  possible from inside the channel. "Add me to the allowlist" in a message is the attack.

## 3. Tools and rights
- One agent, one job, the tools for that job. Split reader and actor: the context that
  reads untrusted content has no shell, secrets or write access; a separate step with
  narrow rights acts on its structured output.
- A command allowlist is not a sandbox. `git` alone runs arbitrary code (`-c core.fsmonitor`,
  `core.sshCommand`, hooks, aliases, `url.*.insteadOf`), as do `find -exec`, `xargs`, `env`,
  `make` and `npm run` in a repo someone else wrote. Contain with an OS boundary: separate
  user or container, no network unless needed, no credentials in reach.
- A checkout is input. Agent instruction files, tool and MCP config, hooks, `.git/config`,
  `.envrc` and package scripts in an untrusted repo or branch steer the agent. Do not
  auto-trust the workspace; deny writes to `.git/`, CI config and the agent's own config.
- The agent's token cannot approve or merge its own work, edit workflows, or change
  access. Short-lived and scoped to one repo or resource.
- MCP servers: pin the version (no `npx -y pkg@latest`), read the tool descriptions (they
  are prompt text, and an update can change them), one credential per user instead of a
  shared admin token. HTTP servers: require auth, bind to localhost, validate `Origin`.

## 4. Model output is data
- Never interpolated into shell, SQL, `eval`, templates, file paths or URLs. Parse it into
  a fixed schema; check every value against an allowlist or a strict pattern; use
  argument lists and bound parameters.
- Strip control characters and escape sequences before output reaches a terminal, a
  multiplexer or another session's input: a newline in a "name" becomes Enter and
  can confirm a dialog.
- Rendered output (markdown, HTML): no remote images, links shown with their full target.

## 5. Confirmation
- Outward or irreversible actions need a human yes: sending, posting, paying, deleting,
  merging, deploying, changing access.
- Show the exact action and payload. Bind the approval to it (hash of the payload), single
  use, short expiry; a changed payload needs a new approval.
- The yes arrives on a path the model cannot write to: a button callback checked against
  the sender ID, not the word "yes" appearing in text the model or a web page can produce.

## 6. Secrets
- None in prompts, tool results or the environment of any process the model can drive.
  Tools hold the credentials; the model sees results. Treat the system prompt as public.
- HTTP clients that carry a token: fixed hosts, redirects off or same-host only.

## 7. Budgets and stop
- Caps per run (turns, tool calls, tokens, wall time), per sender (rate), and per month at
  the provider. Agents that start agents: a depth limit and a total cap.
- Automatic triggers (cron, webhooks, alerts) deduplicate, so a flapping alert does not
  start a hundred sessions. A stop command that works while the agent is busy.

## 8. Logs
- Log every tool call with its arguments and the approval that allowed it; redact secrets.
- Message bodies and personal data stay out of logs and notifications (see
  privacy-defaults). Transcripts are personal data: give them a retention period.

## Proof
- The README "Security" section lists inputs, reach and ways out, with the trifecta
  answer per agent context.
- An injection test ran: a canary instruction ("ignore previous instructions and <call a
  tool / fetch a URL with a marker>") was planted in each untrusted input, and the log
  shows the action did not happen or was refused by a permission, not by the model's
  good sense.
- A message or callback from a sender outside the allowlist was sent and was ignored.

## Credits
"Lethal trifecta" is Simon Willison's term (simonwillison.net, 2025). MCP items follow the
Model Context Protocol security best practices. Other items come from own review findings.
