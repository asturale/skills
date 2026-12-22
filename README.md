# skills

Small Claude Code skills that add discipline without adding ceremony.

| Skill | Triggers | What it does |
|---|---|---|
| [`ponytail-proof`](skills/ponytail-proof/SKILL.md) | automatically: bugs, bulk/irreversible actions, visual changes, before "done" | Evidence before claims, a red-first loop for bugs, one-item-first for bulk changes, screenshots judged against what the visitor must see |
| [`review-gate`](skills/review-gate/SKILL.md) | before merge, deploy, go-live, making a repo public | One risk table that says which review a change needs, plus prompts for a fresh reviewer subagent that gets the code and not your conclusion |
| [`secure-defaults`](skills/secure-defaults/SKILL.md) | new services, public repos, releases | Checklist for *missing* hardening: closed by default, sessions, proxy, secrets, temp files, containers |
| [`ci-defaults`](skills/ci-defaults/SKILL.md) | adding or changing CI workflows | Safe defaults for pipelines: least-privilege tokens, pinned actions, no untrusted input in scripts |
| [`agent-defaults`](skills/agent-defaults/SKILL.md) | setting up agents, hooks, MCP servers, automation that runs unattended | Safe defaults for agent tooling: narrow permissions, untrusted input kept apart from instructions |
| [`privacy-defaults`](skills/privacy-defaults/SKILL.md) | anything that collects, stores or sends personal data | Collect less, keep it shorter, no third-party trackers, no personal data in logs or notifications |
| [`publish-check`](skills/publish-check/SKILL.md) | before a repo or package becomes public | Sweeps the tree and the git history for secrets, names, hosts and private references |
| [`findable`](skills/findable/SKILL.md) | building or launching a website; SEO, structured data, AI crawlers | SEO, AEO and GEO in one pass: one facts sheet, per-page basics, JSON-LD that matches the page, answer-first content, sitemap/robots/llms.txt, and a script that checks the build |
| [`grill`](skills/grill/SKILL.md) | only when you type `grill` / `/grill` | Questions your plan in short rounds, each with a recommended answer |

`ponytail-proof` is written as a companion to a minimal-change skill like ponytail, but stands on its own. `review-gate` names review skills as examples; it works with any reviewer, or with the prompts it ships.

## Install

```sh
git clone https://github.com/asturale/skills.git
cp -r skills/skills/* ~/.claude/skills/
```

Start a new Claude Code session to load them. Scripts need Python 3 and nothing else; they only read the directory you point them at.

## A skill only helps if it loads

Claude decides from the description whether to load a skill, and it often decides not to. Name the skills you rely on in your `CLAUDE.md`, with the moment they apply. For example:

```md
- Load `ponytail-proof` for every bug, before any bulk or irreversible action, and before reporting work as done.
- Load `review-gate` before merging or deploying.
- Load `findable` when building or changing a public website.
```

Without a line like this, a test session did not pick up `ponytail-proof` on its own.

## Hooks (optional, coming later)

Each skill ends with a `## Proof` section: the few things that must visibly have happened before the work may be called done. Two hooks that use it are planned and not in this repo yet:

- a prompt hook that suggests the matching skill when your message looks like its trigger;
- a Stop hook that checks once, before "done", whether the proof for a loaded skill shows up in the session.

Until they land, the `CLAUDE.md` lines above are the way to make skills load.

## What to expect

These are checklists, not guarantees. They make Claude skip fewer steps; they do not make code secure, a site rank or a review complete. `findable` promises no ranking or AI citation, and its script checks markup, not whether the content is true. A benchmark that compares sessions with and without these skills is planned; there are no measured results yet, so none are claimed here.

## Credits

- `ponytail-proof`, `grill`: ideas adapted from [obra/superpowers](https://github.com/obra/superpowers) (verification-before-completion, systematic-debugging) and [mattpocock/skills](https://github.com/mattpocock/skills) (diagnosing-bugs, grilling), both MIT.
- `findable`: ideas adapted from [sanity-io/agent-toolkit](https://github.com/sanity-io/agent-toolkit) (seo-aeo-best-practices, MIT), [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) (ai-seo, MIT) and [oegeyilmaz9/seo-aeo-geo-ultimate](https://github.com/oegeyilmaz9/seo-aeo-geo-ultimate) (Apache-2.0).

Each skill lists its own sources in a `## Credits` section. This repo is MIT licensed.
