---
name: publish-check
description: >
  Leak check for public repos: scans the whole git history, commit messages, author
  identities, tags, branch names and the working tree for secrets and for private names,
  hosts and domains from a denylist kept outside the repo. Use before a repo goes public
  ("make it public", "open source this", `gh repo create --public`, changing visibility)
  and before every commit and push to a repo that is already public. For missing hardening
  see secure-defaults; for workflow files see ci-defaults.
---

# Publish check

Publishing a repo publishes every commit, message, author email, tag and branch it ever
had. A code review reads the diff; this reads everything that will become visible.
A checklist, not a guarantee: a pass means the known patterns were not found.

## 1. Run the scan

```sh
scripts/publish-check.py /path/to/repo      # exit 0 = clean, 1 = findings, one per line
```

- **Denylist first.** The scan fails until `~/.config/publish-check/denylist` exists: one
  regex per line (case-insensitive) for what must never appear. Ask the user for it; do not
  guess. Typical lines: real names, employer and client names, hostnames, private domains,
  IP ranges, internal repo and project names, usernames, home directory paths. The file
  stays outside every repo, because it is a list of exactly what to hide.
- Secrets: uses gitleaks on the history when installed, otherwise built-in patterns (fewer
  rules; say so in your report). The working tree is always checked with the built-in set.
- It prints every author, committer and tagger identity as `info`. Read them: a work or
  personal email in old commits is the most common leak, and no secret scanner flags it.
- False positive: add a regex for the matched text to `~/.config/publish-check/allow`
  (gitleaks: `.gitleaksignore`). Never loosen the denylist to get a pass. gitleaks also honours a
  `.gitleaks.toml` or `.gitleaksignore` already in the repo: check those first, or run once
  with `--no-gitleaks` for a second opinion.
- Before a commit: run it (it reads uncommitted and untracked files). Run it again after
  committing and before pushing: the new commit message and author are only then scanned.
  On a large repo use `--range origin/main..HEAD` for the commits about to be pushed.

## 2. What the script cannot see
- Binary files, images, PDFs and archives (counted as `skipped`): check EXIF/GPS data,
  document author fields, screenshots with names, URLs or tabs in view, and notebooks'
  stored outputs.
- Everything that lives on the forge, not in git. Making an existing private repo public
  also exposes its issues, pull requests and review comments, discussions, wiki, releases
  and their assets, and Actions logs and artifacts. Read those, or publish a fresh repo.
- Paraphrase: "the server in the attic" or a client described without its name. Read the
  README, docs and commit subjects once as a stranger would.
- Local-only refs are scanned too (except the stash). A finding on a branch you will never
  push still deserves a look: `git push --all` or `--mirror` would send it.

## 3. Besides leaks
- A license file in the root (the script checks this); no license means nobody may use it.
- Credits for adapted work: name the source and its license, keep required copyright
  notices, and check that the source's license allows yours.
- No internal URLs or paths in examples and defaults: use `example.com`, `192.0.2.x`,
  `/home/user`. No deployment-specific values in committed config; keep those in a
  gitignored override file.
- Lockfiles and package metadata: no private registry URLs, no private package names.

## 4. When something is found

**Not yet public, history not worth keeping:** publish a fresh repo with one commit of the
checked tree (`git init` in a clean copy of the files, not in the old clone). Simplest and
complete. Set the commit identity first (`git config user.email`, a no-reply address).

**History must stay:** rewrite it with [git-filter-repo](https://github.com/newren/git-filter-repo)
in a fresh clone, then rerun the scan.
```sh
git filter-repo --replace-text ../replace.txt --replace-message ../replace.txt \
  --mailmap ../mailmap --invert-paths --path secrets.env
# replace.txt: literal==>REPLACEMENT  or  regex:PATTERN==>REPLACEMENT   (one per line)
# mailmap:     New Name <new@mail> <old@mail>
```
Each option covers one thing: `--replace-text` file contents, `--replace-message` commit
and tag messages, `--mailmap` author, committer and tagger, `--invert-paths --path` drops a
file from all history. Keep both input files outside the repo. filter-repo removes the `origin`
remote on purpose; re-add it and force-push all branches and tags.

**Already public:**
1. A leaked secret is compromised the moment it was pushed. Rotate or revoke it first,
   then check the provider's logs for use. Removing it from git does not make it safe.
2. Rewriting does not reach existing clones and forks, and the forge may keep serving the
   old commits by hash and through pull request refs. After the force-push, ask the forge's
   support to purge cached commits, or delete and recreate the repo.
3. Names and hostnames cannot be rotated. Tell the user plainly what was exposed and for
   how long, so they can decide what follows.

## Proof
- `publish-check.py` ran on the repo in this session, with a denylist, and its findings
  (or exit 0) are quoted in the reply.
- After any history rewrite or fix: the script was rerun and exited 0.
- For a leaked secret: the reply states it was rotated, or asks the user to rotate it.
- The reply names what was not scanned (binaries, forge-side content).

## Credits
Secret detection by [gitleaks](https://github.com/gitleaks/gitleaks) (MIT) when installed;
history rewriting by git-filter-repo (MIT).
