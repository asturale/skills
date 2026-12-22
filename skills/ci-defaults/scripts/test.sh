#!/usr/bin/env bash
# Self-test for ci-check.py: one workflow with every problem, one clean workflow.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
mkdir -p "$t/bad/.github/workflows" "$t/good/.github/workflows"
sha=0123456789abcdef0123456789abcdef01234567
cat > "$t/bad/.github/workflows/ci.yml" <<Y
on: [pull_request_target]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: some/action@$sha
      - uses: docker://alpine:3.20
      - run: echo "\${{ github.event.pull_request.title }}"
      - run: |
          git checkout \${{ github.head_ref }}
      - uses: actions/github-script@$sha # v7.0.1
        with:
          script: |
            console.log("\${{ github.event.comment.body }}")
  call:
    uses: org/repo/.github/workflows/x.yml@main
    secrets: inherit
Y
cat > "$t/good/.github/workflows/ci.yml" <<Y
on:
  pull_request:
permissions: {}
concurrency:
  group: ci-\${{ github.ref }}
  cancel-in-progress: true
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@$sha # v4.2.2
        with:
          persist-credentials: false
      - env:
          TITLE: \${{ github.event.pull_request.title }}
        run: |
          echo "\$TITLE" "\${{ github.sha }}"
Y
echo 'version: 2' > "$t/good/.github/dependabot.yml"
fail=0
out=$("$here/ci-check.py" "$t/bad" || true)
for rule in privileged-trigger unpinned pin-comment persist-credentials injection secrets-inherit permissions timeout concurrency updates; do
  if grep -q "	$rule	" <<<"$out"; then echo "ok   bad: $rule"; else echo "FAIL bad: $rule not reported"; fail=1; fi
done
[ "$(grep -c '	injection	' <<<"$out")" = 3 ] && echo "ok   bad: 3 injections" || { echo "FAIL injection count"; fail=1; }
[ "$(grep -c '	unpinned	' <<<"$out")" = 3 ] && echo "ok   bad: 3 unpinned" || { echo "FAIL unpinned count"; fail=1; }
if "$here/ci-check.py" "$t/good" >/dev/null; then echo "ok   good: exit 0"; else echo "FAIL good workflow flagged"; "$here/ci-check.py" "$t/good" || true; fail=1; fi
exit $fail
