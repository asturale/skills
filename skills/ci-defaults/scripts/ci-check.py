#!/usr/bin/env python3
"""ci-check: flag missing hardening in GitHub Actions workflows.

  ci-check.py [REPO_OR_FILE ...]     (default: current directory)

Line-based on purpose (stdlib only, no YAML parser), so it catches the common shapes, not every
shape. A pass is not a review: run zizmor and actionlint as well if you have them.
Exit 0 = nothing found, 1 = findings (FILE:LINE <tab> RULE <tab> DETAIL).
"""
import glob
import os
import re
import sys

USES = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^'\"\s#]+)['\"]?\s*(#.*)?$")
BLOCK = re.compile(r"^(\s*)(?:-\s*)?(run|script):\s*(.*)$")
UNTRUSTED = re.compile(
    r"\$\{\{[^}]*\b(?:github\.head_ref|github\.event\.[\w.\[\]*]*"
    r"(?:title|body|message|label|name|email|head_ref|head\.ref|head_branch|default_branch|display_title))\b[^}]*\}\}")


def check(path):
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    add = lambda n, rule, detail: out.append((n, rule, detail))
    is_workflow = any(re.match(r"jobs:", l) for l in lines)

    block_indent = None           # indentation of the run:/script: key we are inside
    jobs, in_jobs = [], False     # [name, line, has_permissions, has_timeout, calls_reusable]
    for n, line in enumerate(lines, 1):
        body = line.split(" #")[0]
        indent = len(line) - len(line.lstrip())
        if block_indent is not None and line.strip() and indent <= block_indent:
            block_indent = None
        if re.match(r"\S", line):
            in_jobs = line.startswith("jobs:")
        m = re.match(r"  ([\w-]+):\s*$", body)
        if in_jobs and m:
            jobs.append([m.group(1), n, False, False, False])
        if jobs and in_jobs and indent == 4:
            jobs[-1][2] |= body.strip().startswith("permissions:")
            jobs[-1][3] |= body.strip().startswith("timeout-minutes:")
            jobs[-1][4] |= body.strip().startswith("uses:")

        if re.search(r"permissions:\s*write-all", body):
            add(n, "permissions", "write-all: grant only the scopes this job needs")
        if re.search(r"^\s*(?:-\s*)?(?:pull_request_target|workflow_run|issue_comment)\b|^on:.*\b(?:pull_request_target|workflow_run|issue_comment)\b", body):
            add(n, "privileged-trigger", "runs with secrets on input anyone can send: never check out, build or run PR code here")
        if re.search(r"secrets:\s*inherit", body):
            add(n, "secrets-inherit", "pass the called workflow only the secrets it needs")

        img = re.match(r"\s*(?:-\s*)?(?:container|image):\s*['\"]?([^\s'\"#{]+)", body)
        if img and "@sha256:" not in img.group(1):
            add(n, "unpinned", f"{img.group(1)}: pin the container image by digest (@sha256:...)")

        m = USES.match(line)
        if m:
            ref = m.group(1)
            if ref.startswith("./"):
                pass
            elif ref.startswith("docker://"):
                if "@sha256:" not in ref:
                    add(n, "unpinned", f"{ref}: pin the image by digest (@sha256:...)")
            elif not re.search(r"@[0-9a-f]{40}$", ref):
                add(n, "unpinned", f"{ref}: pin to a full commit SHA with the version as a comment")
            elif not re.search(r"#\s*v?\d", m.group(2) or ""):
                add(n, "pin-comment", f"{ref.split('@')[0]}: add the version as a comment (# v1.2.3) so updates stay reviewable")
            if re.match(r"actions/checkout@", ref):
                step = []
                for nxt in lines[n:]:
                    if nxt.strip() and len(nxt) - len(nxt.lstrip()) < indent or re.match(r"\s*-\s", nxt) and len(nxt) - len(nxt.lstrip()) <= indent:
                        break
                    step.append(nxt)
                if not any(re.search(r"persist-credentials:\s*['\"]?false", s) for s in step):
                    add(n, "persist-credentials", "set persist-credentials: false unless a later step pushes with this token")

        m = BLOCK.match(line)
        if m and block_indent is None:
            if re.match(r"[|>]", m.group(3)):
                block_indent = len(m.group(1)) + (2 if line.lstrip().startswith("-") else 0)
            elif UNTRUSTED.search(m.group(3)):
                add(n, "injection", f"{UNTRUSTED.search(m.group(3)).group(0)} inlined in {m.group(2)}: pass it through env: and use \"$VAR\"")
        elif block_indent is not None and UNTRUSTED.search(line):
            add(n, "injection", f"{UNTRUSTED.search(line).group(0)} inlined in a script: pass it through env: and use \"$VAR\"")

    if is_workflow:
        top = any(re.match(r"permissions:", l) for l in lines)
        for name, n, perms, timeout, reusable in jobs:
            if not top and not perms:
                add(n, "permissions", f"job '{name}': no permissions block here or at the top level (start with permissions: {{}})")
            if not timeout and not reusable:
                add(n, "timeout", f"job '{name}': no timeout-minutes (the default is 6 hours)")
        if not any(re.match(r"concurrency:|    concurrency:", l) for l in lines):
            add(1, "concurrency", "no concurrency group: stacked runs of the same ref keep running (deploys can race)")
    return out


def main():
    targets = sys.argv[1:] or ["."]
    if targets[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    files = []
    for t in targets:
        if os.path.isdir(t):
            for pat in (".github/workflows/*.yml", ".github/workflows/*.yaml", ".github/actions/*/action.y*ml", "action.y*ml"):
                files += sorted(glob.glob(os.path.join(t, pat)))
        else:
            files.append(t)
    total = 0
    for path in files:
        for n, rule, detail in check(path):
            print(f"{path}:{n}\t{rule}\t{detail}")
            total += 1
    updaters = (".github/dependabot.yml", ".github/dependabot.yaml", ".github/renovate.json", ".github/renovate.json5",
                "renovate.json", "renovate.json5", ".renovaterc", ".renovaterc.json")
    for t in targets:
        if os.path.isdir(os.path.join(t, ".github", "workflows")) and not any(os.path.exists(os.path.join(t, u)) for u in updaters):
            print(f"{os.path.join(t, '.github')}\tupdates\tno Dependabot or Renovate config: SHA pins will never be updated")
            total += 1
    print(f"ci-check: {len(files)} file(s), {total} finding(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
