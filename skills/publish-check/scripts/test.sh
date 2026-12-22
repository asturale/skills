#!/usr/bin/env bash
# Self-test for publish-check.py: builds a throwaway repo with planted leaks and checks they are found.
# Usage: test.sh [WORKDIR]   (new or empty dir; default: a new temp dir; removed afterwards)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [ -n "${1:-}" ]; then
  [ ! -e "$1" ] || [ -z "$(ls -A "$1")" ] || { echo "test.sh: WORKDIR must be new or empty" >&2; exit 2; }
  work=$1; mkdir -p "$work"
else
  work=$(mktemp -d)
fi
work=$(cd "$work" && pwd)
trap 'rm -rf "$work"' EXIT
g() { git -C "$work/repo" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c tag.gpgsign=false "$@"; }
fail=0
expect() { # expect <label> <grep pattern> <file>
  if grep -Eq "$2" "$3"; then echo "ok   $1"; else echo "FAIL $1 (wanted: $2)"; fail=1; fi
}

mkdir -p "$work/repo" "$work/cfg"; git init -q "$work/repo"
g config user.name "Jane Example"; g config user.email "jane@corp-secret.example"
printf '%s\n' 'corp-secret\.example' 'buildbox-07' 'acme-internal-tools' > "$work/cfg/denylist"

# Planted leaks. Secret-shaped strings are assembled here so this file itself stays clean.
ssh-keygen -q -t ed25519 -N '' -C test -f "$work/repo/deploy_key"; rm "$work/repo/deploy_key.pub"
echo "see http://192.168""."'7.20:8080/admin' > "$work/repo/notes.md"
g add -A; g commit -qm "add notes, deployed from buildbox-07"
g rm -q deploy_key notes.md; echo "hello" > "$work/repo/README.md"
g add -A; g commit -qm "clean up"                       # leaks now live in history only
g tag -a v1 -m "release built with acme-internal-tools"
g branch client-buildbox-07
echo "tok = \"ghp""_$(head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 36)\"" > "$work/repo/untracked.cfg"

run() { set +e; "$here/publish-check.py" "$work/repo" --denylist "$work/cfg/denylist" --allow "$work/cfg/allow" "$@" > "$work/cfg/out" 2>&1; rc=$?; set -e; }
for mode in "" "--no-gitleaks"; do
  [ -z "$mode" ] && ! command -v gitleaks >/dev/null && { echo "skip gitleaks mode (not installed)"; continue; }
  run $mode; echo "--- mode: ${mode:-gitleaks} (exit $rc)"
  [ "$rc" = 1 ] || { echo "FAIL exit code $rc, wanted 1"; fail=1; }
  expect "private key in history"     'secret:private-key.*history:[0-9a-f]{7,}:deploy_key' "$work/cfg/out"
  expect "token in untracked file"    'secret:github-token.*tree:untracked.cfg'  "$work/cfg/out"
  expect "internal URL in history"    'internal-url.*history:[0-9a-f]{7,}:notes.md' "$work/cfg/out"
  expect "denylist in commit message" 'denylist:2.*history:[0-9a-f]{7,}:message' "$work/cfg/out"
  expect "denylist in author email"   'denylist:1.*identity:'                   "$work/cfg/out"
  expect "denylist in tag message"    'denylist:3.*ref:refs/tags/v1:message'    "$work/cfg/out"
  expect "denylist in branch name"    'denylist:2.*ref:refs/heads/client-'      "$work/cfg/out"
  expect "missing license"            '^license'                                "$work/cfg/out"
done

# The allow file silences a match; a missing denylist is itself a finding.
echo '192\.168\.7\.20' > "$work/cfg/allow"; run --no-gitleaks
if grep -q internal-url "$work/cfg/out"; then echo "FAIL allow file ignored"; fail=1; else echo "ok   allow file"; fi
set +e; "$here/publish-check.py" "$work/repo" --denylist "$work/cfg/none" > "$work/cfg/out" 2>&1; set -e
expect "missing denylist is a finding" '^denylist.*missing' "$work/cfg/out"

# A clean repo passes with exit 0.
mkdir -p "$work/clean"; git init -q "$work/clean"
echo MIT > "$work/clean/LICENSE"; echo hi > "$work/clean/README.md"
git -C "$work/clean" add -A
git -C "$work/clean" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=dev -c user.email=dev@users.noreply.example commit -qm init
if "$here/publish-check.py" "$work/clean" --denylist "$work/cfg/denylist" > "$work/cfg/out" 2>&1; then echo "ok   clean repo exits 0"; else echo "FAIL clean repo"; cat "$work/cfg/out"; fail=1; fi
exit $fail
