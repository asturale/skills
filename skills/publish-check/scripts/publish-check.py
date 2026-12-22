#!/usr/bin/env python3
"""publish-check: scan a git repo for things that must not become public.

Reads the whole history (all refs except the stash), commit messages, author and
tagger identities, ref names and the working tree. Read-only on the repo.

  publish-check.py [REPO] [--denylist FILE] [--allow FILE] [--range A..B] [--no-gitleaks]

Exit 0 = nothing found, 1 = findings (one per line: KIND <tab> WHERE <tab> DETAIL), 2 = usage error.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

MAX_BYTES = 5_000_000  # shortcut: larger and binary files are counted, not scanned; scan those by hand

# Fallback when gitleaks is missing, and always used on the working tree (uncommitted files).
SECRETS = [(n, re.compile(r)) for n, r in [
    ("private-key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("aws-access-key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("github-token", r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b"),
    ("slack-token", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("stripe-key", r"\b[sr]k_live_[A-Za-z0-9]{20,}"),
    ("google-api-key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("llm-api-key", r"\bsk-[A-Za-z0-9_-]{32,}"),
    ("telegram-bot-token", r"\b\d{8,10}:AA[A-Za-z0-9_-]{33}\b"),
    ("jwt", r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("url-with-password", r"\b[a-z][a-z0-9+.-]*://[^/\s:@'\"]+:[^/\s:@'\"${<]{6,}@"),
    ("generic-secret", r"(?i)\b(?:password|passwd|secret|api[_-]?key|token)\b\s*[:=]\s*['\"][^'\"\s]{16,}['\"]"),
]]
INTERNAL = re.compile(
    r"\b[a-z][a-z0-9+.-]*://(?:[^\s/@'\"]+@)?(?:10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+"
    r"|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+"
    r"|[a-z0-9.-]+\.(?:local|lan|internal|intranet|corp|home\.arpa|ts\.net))(?![a-z0-9.-])", re.I)


def git(repo, *args, stdin=None):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, stdin=stdin)
    if r.returncode:
        sys.exit(f"publish-check: git {' '.join(args)} failed: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout


def load_patterns(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if line and not line.startswith("#"):
                try:
                    out.append((n, re.compile(line, re.I)))
                except re.error as e:
                    sys.exit(f"publish-check: {path}:{n}: bad regex: {e}")
    return out


class Scan:
    def __init__(self, deny, allow, fallback_secrets):
        self.deny, self.allow, self.fallback = deny, allow, fallback_secrets
        self.findings, self.seen = [], set()

    def add(self, kind, where, detail, key=None):
        key = key or (kind, where, detail)
        if key not in self.seen:
            self.seen.add(key)
            self.findings.append((kind, where, detail))

    def text(self, text, where, key, content=True, secrets=None):
        """Check one piece of text. content=False: names and paths, denylist only."""
        checks = [(f"denylist:{n}", rx, False) for n, rx in self.deny]
        if content:
            checks.append(("internal-url", INTERNAL, False))
            if self.fallback if secrets is None else secrets:
                checks += [(f"secret:{n}", rx, True) for n, rx in SECRETS]
        for kind, rx, redact in checks:
            for m in rx.finditer(text):
                hit = m.group(0)
                if not hit or any(a.search(hit) for _, a in self.allow):
                    continue
                line = text.count("\n", 0, m.start()) + 1
                shown = hit[:4] + "...(redacted)" if redact else re.sub(r"://[^\s/@]+@", "://***@", hit)[:60]
                self.add(kind, f"{where}:{line}" if content else where, shown, (kind, hit, key))


def history_blobs(repo, revs):
    """Yield (oid, path, bytes) for every text blob reachable from revs; return skipped count via list."""
    objs = git(repo, "rev-list", "--objects", *revs)
    listing = git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize) %(rest)",
                  stdin=_tmp(objs))
    blobs, skipped = {}, 0
    for line in listing.decode(errors="replace").splitlines():
        oid, typ, size, *rest = line.split(" ", 3)
        if typ == "blob":
            if int(size) > MAX_BYTES:
                skipped += 1
            else:
                blobs[oid] = rest[0] if rest else ""
    proc = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"],
                            stdin=_tmp("".join(o + "\n" for o in blobs).encode()), stdout=subprocess.PIPE)
    for _ in blobs:
        oid, _typ, size = proc.stdout.readline().split()
        data = proc.stdout.read(int(size))
        proc.stdout.read(1)
        if b"\0" in data[:8000]:
            skipped += 1
        else:
            yield oid.decode(), blobs[oid.decode()], data
    proc.wait()
    yield None, None, skipped


def _tmp(data):
    f = tempfile.TemporaryFile()
    f.write(data)
    f.seek(0)
    return f


def gitleaks(repo, revs, scan):
    """Scan history with gitleaks. Returns False if gitleaks could not run."""
    with tempfile.TemporaryDirectory() as d:
        report = os.path.join(d, "r.json")
        r = subprocess.run(["gitleaks", "git", "--no-banner", "--redact", "--exit-code", "0",
                            "--report-format", "json", "--report-path", report,
                            "--log-opts=" + " ".join(revs), repo], capture_output=True)
        if r.returncode or not os.path.exists(report):
            print("publish-check: gitleaks failed, using built-in patterns", file=sys.stderr)
            return False
        with open(report, encoding="utf-8") as f:
            for x in json.load(f) or []:
                scan.add(f"secret:{x.get('RuleID')}",
                         f"history:{x.get('Commit', '')[:8]}:{x.get('File')}:{x.get('StartLine')}",
                         "gitleaks (redacted)")
    return True


def main():
    cfg = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "publish-check")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo", nargs="?", default=".")
    p.add_argument("--denylist", default=os.path.join(cfg, "denylist"), help="one regex per line, kept outside the repo")
    p.add_argument("--allow", default=os.path.join(cfg, "allow"), help="regexes for matches to ignore")
    p.add_argument("--range", help="only scan history in this rev range (default: all refs)")
    p.add_argument("--no-gitleaks", action="store_true", help="use the built-in secret patterns only")
    a = p.parse_args()

    top = git(a.repo, "rev-parse", "--show-toplevel").decode().strip()
    revs = [a.range] if a.range else ["--exclude=refs/stash", "--all"]
    scan = Scan([], load_patterns(a.allow) if os.path.exists(a.allow) else [], True)

    if not os.path.exists(a.denylist):
        scan.add("denylist", a.denylist, "missing: private names, hosts and domains were NOT checked")
    else:
        scan.deny = load_patterns(a.denylist)
        if os.path.realpath(a.denylist).startswith(os.path.realpath(top) + os.sep):
            scan.add("denylist", a.denylist, "lives inside the repo: move it out, it lists what you want to hide")

    if not a.no_gitleaks and shutil.which("gitleaks"):
        gitleaks(top, revs, scan)  # extra rules; the built-in set still runs, so a repo's own gitleaks allowlist hides nothing

    # 1. Commit messages and identities.
    idents = {}
    for rec in git(top, "log", *revs, "--format=%h%x1f%an <%ae>%x1f%cn <%ce>%x1f%B%x1e").decode(errors="replace").split("\x1e"):
        if rec.strip():
            h, author, committer, msg = rec.strip("\n").split("\x1f", 3)
            idents.setdefault(author, h)
            idents.setdefault(committer, h)
            scan.text(msg, f"history:{h}:message", ("msg", h), secrets=True)  # gitleaks does not read messages
    # 2. Ref names, tag messages and taggers.
    for rec in git(top, "for-each-ref", "--format=%(refname)%1f%(objecttype)%1f%(taggername) %(taggeremail)%1f%(contents)%1e").decode(errors="replace").split("\x1e"):
        if rec.strip() and not rec.strip().startswith("refs/stash"):
            ref, typ, tagger, body = rec.strip("\n").split("\x1f", 3)
            scan.text(ref, f"ref:{ref}", ("ref", ref), content=False)
            if typ == "tag":
                idents.setdefault(tagger, ref)
                scan.text(body, f"ref:{ref}:message", ("tagmsg", ref), secrets=True)
    for ident, where in sorted(idents.items()):
        print(f"info\tidentity\t{ident} (first seen {where})")
        scan.text(ident, f"identity:{where}", ("ident", ident), content=False)
    # 3. Every path ever committed (binary and large files included), then every text blob.
    for path in set(git(top, "log", *revs, "-m", "--root", "--no-renames", "--name-only", "-z", "--format=")
                    .decode(errors="replace").split("\0")):
        if path.strip():
            scan.text(path.strip("\n"), f"history:{path.strip()}", ("hpath", path.strip()), content=False)
    skipped = 0
    for oid, path, data in history_blobs(top, revs):
        if oid is None:
            skipped = data
            continue
        before = len(scan.findings)
        scan.text(path, f"history:{path}", ("hpath", path), content=False)
        scan.text(data.decode("utf-8", "replace"), f"history:{oid[:8]}:{path}", ("hist", path))
        if len(scan.findings) > before:  # name the oldest commit that has this blob
            commits = git(top, "log", *revs, "--format=%h", f"--find-object={oid}").decode().split()
            for i in range(before, len(scan.findings)):
                k, w, d = scan.findings[i]
                scan.findings[i] = (k, w.replace(oid[:8], f"{commits[-1] if commits else oid[:8]}", 1), d)
    # 4. Working tree: tracked and untracked files that are not ignored.
    names = [n for n in git(top, "ls-files", "-co", "--exclude-standard", "-z").decode(errors="replace").split("\0") if n]
    for name in names:
        full = os.path.join(top, name)
        scan.text(name, f"tree:{name}", ("tpath", name), content=False)
        if os.path.islink(full) or not os.path.isfile(full):
            continue
        if os.path.getsize(full) > MAX_BYTES:
            skipped += 1
            continue
        with open(full, "rb") as f:
            data = f.read()
        if b"\0" in data[:8000]:
            skipped += 1
            continue
        scan.text(data.decode("utf-8", "replace"), f"tree:{name}", ("tree", name), secrets=True)
    if not any(re.match(r"(?i)(licen[cs]e|copying|unlicense)(\.|$)", n) for n in names):
        scan.add("license", "tree", "no LICENSE, COPYING or UNLICENSE file in the repo root")

    for f in scan.findings:
        print("\t".join(f))
    print(f"info\tskipped\t{skipped} binary or large file(s) not scanned (images, PDFs, archives: check by hand)")
    print(f"publish-check: {len(scan.findings)} finding(s)" + ("" if scan.deny else ", denylist empty or missing"))
    sys.exit(1 if scan.findings else 0)


if __name__ == "__main__":
    main()
