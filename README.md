# skills

Small Claude Code skills that add discipline without adding ceremony.

For people who build and ship services, sites and agents with Claude Code, mostly alone: checklists for what usually gets skipped (security, CI, privacy, findability, proof that it works), and three stdlib Python scripts that check the result instead of trusting it.

| Skill | Triggers | What it does |
|---|---|---|
| [`ponytail-proof`](skills/ponytail-proof/SKILL.md) | bugs, bulk/irreversible actions, visual changes, before "done" | Evidence before claims, a red-first loop for bugs, one-item-first for bulk changes, screenshots judged against what the visitor must see |
| [`review-gate`](skills/review-gate/SKILL.md) | before merge, deploy, go-live, making a repo public | One risk table that says which review a change needs, plus prompts for a fresh reviewer subagent that gets the code and not your conclusion |
| [`secure-defaults`](skills/secure-defaults/SKILL.md) | new services, public repos, releases | Checklist for *missing* hardening: closed by default, sessions, proxy, secrets, temp files, containers |
| [`ci-defaults`](skills/ci-defaults/SKILL.md) | adding or changing CI workflows | Safe defaults for pipelines: least-privilege tokens, pinned actions, no untrusted input in scripts |
| [`agent-defaults`](skills/agent-defaults/SKILL.md) | setting up agents, hooks, MCP servers, automation that runs unattended | Safe defaults for agent tooling: narrow permissions, untrusted input kept apart from instructions |
| [`privacy-defaults`](skills/privacy-defaults/SKILL.md) | anything that collects, stores or sends personal data | Collect less, keep it shorter, no third-party trackers, no personal data in logs or notifications |
| [`publish-check`](skills/publish-check/SKILL.md) | before a repo or package becomes public | Sweeps the tree and the git history for secrets, names, hosts and private references |
| [`findable`](skills/findable/SKILL.md) | building or launching a website; SEO, structured data, AI crawlers | SEO, AEO and GEO in one pass: one facts sheet, per-page basics, JSON-LD that matches the page, answer-first content, sitemap/robots/llms.txt, and a script that checks the build |
| [`grill`](skills/grill/SKILL.md) | only when you type `grill` / `/grill` | Questions your plan in short rounds, each with a recommended answer |

`ponytail-proof` pairs well with a minimal-change skill, but stands on its own. `review-gate` names review skills as examples; it works with any reviewer, or with the prompts it ships.

## Install

```sh
git clone https://github.com/asturale/skills.git
cp -r skills/skills/findable ~/.claude/skills/     # one skill
cp -rn skills/skills/* ~/.claude/skills/            # all, without overwriting skills you already have
```

Start a new Claude Code session to load them. Scripts need Python 3 and nothing else; they only read the directory you point them at.

## What the scripts say

`check-findability.py` on a broken test build:

```
$ python3 ~/.claude/skills/findable/scripts/check-findability.py dist --base-url https://example.com
FAIL index.html: <html> has no lang attribute
FAIL index.html: external script from www.googletagmanager.com (self-host it or pass --allow-host www.googletagmanager.com)
FAIL index.html: JSON-LD does not parse: Expecting property name enclosed in double quotes: line 1 column 74 (char 73)
FAIL about.html: page is not listed in sitemap.xml
FAIL robots.txt: blocks all crawlers (User-agent: * / Disallow: /)
3 pages checked (2 indexable): 28 fail, 7 warn
```

`publish-check.py` needs a denylist outside the repo, one regex per line, for what must never become public:

```
$ cat ~/.config/publish-check/denylist
\byour-surname\b
internal-host\.example\.net
10\.0\.42\.
$ python3 ~/.claude/skills/publish-check/scripts/publish-check.py .
info	identity	you <you@users.noreply.github.com> (first seen 1a2b3c4)
denylist:1	history:9f8e7d6:message:1	your-surname
info	skipped	0 binary or large file(s) not scanned (images, PDFs, archives: check by hand)
publish-check: 1 finding(s)
```

## A skill only helps if it loads

Claude decides from the description whether to load a skill, and it often decides not to. Name the skills you rely on in your `CLAUDE.md`, with the moment they apply. For example:

```md
- Load `ponytail-proof` for every bug, before any bulk or irreversible action, and before reporting work as done.
- Load `review-gate` before merging or deploying.
- Load `findable` when building or changing a public website.
```

Without a line like this, a test session did not pick up `ponytail-proof` on its own. Each skill ends with a `## Proof` section: the few things that must visibly have happened before the work may be called done.


## What to expect

These are checklists, not guarantees. They make Claude skip fewer steps; they do not make code secure, a site rank or a review complete. `findable` promises no ranking or AI citation, and its script checks markup, not whether the content is true. A benchmark that compares sessions with and without these skills is planned; there are no measured results yet, so none are claimed here.

## Credits

- `ponytail-proof`, `grill`: ideas adapted from [obra/superpowers](https://github.com/obra/superpowers) (verification-before-completion, systematic-debugging) and [mattpocock/skills](https://github.com/mattpocock/skills) (diagnosing-bugs, grilling), both MIT.
- `findable`: ideas adapted from [sanity-io/agent-toolkit](https://github.com/sanity-io/agent-toolkit) (seo-aeo-best-practices, MIT), [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (ai-seo, MIT) and [oegeyilmaz9/seo-aeo-geo-ultimate](https://github.com/oegeyilmaz9/seo-aeo-geo-ultimate) (Apache-2.0).

Each skill lists its own sources in a `## Credits` section. This repo is MIT licensed.
