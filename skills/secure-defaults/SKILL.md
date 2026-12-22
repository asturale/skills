---
name: secure-defaults
description: >
  Checklist for missing hardening in small self-hosted apps, services, scripts and public
  repos: things a diff-based security review does not flag because they are absent.
  Use when building a new service/app/script, before publishing a repo, before a release,
  and when asked whether a project is "security-first". Neighbours: agent-defaults (bots,
  agents), ci-defaults (workflows), privacy-defaults (personal data), publish-check (leaks).
---

# Secure defaults

A vulnerability review finds bad code. This finds **missing** protection. Walk every
group; for each item that applies, either build it or accept it consciously and write
down why (README "Security" section or a code comment). Unchecked is not an option.

## 0. Five questions first
Answer these before building, in the README "Security" section. Every later item is judged
against them.
- Who can reach it: internet, private network, localhost only?
- What does it store or pass on: personal data, money, tokens?
- What can the account or token it runs under do?
- What outside input does it read: forms, mail, webhooks, files, scan output, LLM output?
- What is the damage if it is taken over, and how would you notice?

## 1. Closed by default
- Auth is on out of the box. Required secrets (session key, tokens) are mandatory: refuse
  to start without them, or generate one and print it once. No "optional" token that
  silently leaves a guessable URL open.
- First-account setup only with a one-time code from the logs, never "whoever comes first".
- Every route needs auth unless deliberately public: API, downloads, exports, feeds,
  websockets. Test it: request each route anonymously.
- Allowlists, not denylists: senders, commands, paths, hosts, file types.
- Fail closed: on an error in an auth or permission check, refuse. Fail-open only on
  purpose and documented.

## 2. Login and sessions
- Rate-limit logins per IP and per account; compare secrets in constant time.
- Cookies: Secure (on by default, explicit opt-out for plain-HTTP LAN), HttpOnly, SameSite.
- Sessions: an absolute and an idle expiry, a new session ID at login, logout that really
  revokes.
- State-changing requests: CSRF token or a strict Origin check; never change state on GET;
  CORS off unless needed.
- SSO/OIDC: accept exactly one account, pinned on issuer + subject (not a username or an
  unverified email); validate signature, audience, expiry, nonce; use PKCE.
- Signed links and approvals: single use, with a nonce or short expiry (no replay).

## 3. Behind a proxy
- The app port is reachable only through the proxy/tunnel (bind to localhost or an
  internal network), so SSO and IP limits can't be bypassed.
- Trust X-Forwarded-For / identity headers only from that proxy. Behind container NAT the
  client IP may be the bridge gateway: check before relying on it.
- Security headers: CSP without 'unsafe-inline' (move inline JS/CSS to files),
  nosniff, frame-ancestors, Referrer-Policy, HSTS where HTTPS.

## 4. Input and output
- Lookups keyed by outside input: `Object.hasOwn`/`Map` (JS) or a dict with explicit
  membership, never a plain object index (prototype keys like `constructor`).
- Limits: request body, upload size, processing time, concurrent jobs, memory.
- No debug pages or stack traces in production; error messages without internals.

## 5. Secrets
- Never in URLs (webhook `sig=` links count as secrets), argv, logs, error output or git.
- Read from env/secret files with 0600 permissions. A secret pasted into a chat or log is
  leaked: rotate it.

## 6. Files and processes
- Temp files: `mktemp` in a private directory, 0600, write-then-rename (atomic); no fixed
  `/tmp` paths (symlink and race attacks).
- Shell out with an argument list, never a string with user input.
- State and cache files: in the user's own dir, not world-writable, not followed through symlinks.

## 7. Containers
- Rootless, a dedicated user per service, non-root inside the image.
- Own network per service towards the proxy, never one shared network for everything.
- `cap_drop: [ALL]`, `no-new-privileges`, read-only filesystem where the app tolerates it.
- No Docker/Podman socket, no privileged mode, no broad host mounts.
- Outbound traffic only where needed. Pin base images; scan images in CI (e.g. Trivy).
- Host-specific rules (users, uids, firewall, proxy layout) belong in your own deployment
  checklist; follow it if you have one.

## 8. Be honest about it
- README "Security" section: the answers to section 0, what is protected, what isn't, what
  the operator must do (HTTPS, proxy, secrets). Accepted risks listed there. Writing this
  section is how the walk-through is recorded; no section means it was not done.

## 9. Dependencies
- A new package needs one line of justification in the commit: why it is needed (no stdlib
  alternative), who maintains it, its age and usage, and whether it has install scripts.
- Lockfile committed and updated; base images pinned by digest.
- Install with a release cooldown and without install scripts where the tooling allows it.

## 10. Agents and LLM output
- Model output and fetched content (mail, web pages, scan results) are data, never
  instructions.
- An agent that reads untrusted content gets no shell, no secrets and no write access; a
  separate step with narrow rights acts on its summary.
- Anything with tools or a chat channel: walk agent-defaults as well.

## 11. Cloudflare Pages and Workers
Walk `references/cloudflare.md` when the project deploys there. The ones that bite:
- Access on the custom domain does not cover `*.pages.dev`, `*.workers.dev` or preview
  URLs. Protect or switch off each hostname, then request the admin path on all of them.
- Secrets with `wrangler secret put`, never in `vars`. `_headers` covers static assets
  only: Functions and Workers set their security headers in code.
- Bind each Worker only to what it uses; previews never get production data.

## Proof
- The README has a "Security" section with the five answers and the accepted risks.
- Every route was requested anonymously in this session and the status codes are shown
  (on Cloudflare: on the `pages.dev` / `workers.dev` and preview hostnames too).

## Credits
Own review findings; additions inspired by OWASP cheat sheets (session management, CSRF,
OAuth2, REST, Docker) and the Cloudflare Pages and Workers documentation.
