#!/usr/bin/env bash
# Run the docs checkers against fixtures: each `pass-*` page must be clean and
# each `fail-*` page must be reported. A checker that stops finding a known
# fault fails here instead of passing every pull request. A fixture with a
# dead link is named `.fixture`, so the link check of the pull request skips it;
# the link checker reads `.md` only, so that one is copied for the run.
#
#   scripts/docs-check-selftest.sh
set -euo pipefail
cd "$(dirname "$0")/.."
root=scripts/testdata/docs-check
bad=0

expect() { # <label> <expected findings> <actual output>
  local got
  got=$(printf '%s' "$3" | grep -c . || true)
  if [ "$got" -ne "$2" ]; then
    echo "selftest: $1: expected $2 finding(s), got $got"
    printf '%s\n' "$3"
    bad=1
  fi
}

books="$root/docs/observability/runbooks"
expect "alertexpr pass" 0 "$(python3 -I scripts/docs-alertcheck.py --root "$root" "$books"/pass-*.md || true)"
expect "alertexpr fail" 3 "$(python3 -I scripts/docs-alertcheck.py --root "$root" "$books"/fail-*.md || true)"
expect "link pass" 0 "$(python3 -I scripts/docs-linkcheck.py "$root/links/pass.md" || true)"
cp "$root/links/fail.fixture" "$root/links/fail.tmp.md"
trap 'rm -f "$root/links/fail.tmp.md"' EXIT
expect "link fail" 3 "$(python3 -I scripts/docs-linkcheck.py "$root/links/fail.tmp.md" || true)"
expect "status pass" 0 "$(python3 -I scripts/docs-statuscheck.py "$root"/status/pass-*.md || true)"
expect "status fail" 5 "$(python3 -I scripts/docs-statuscheck.py "$root"/status/fail-* || true)"

[ "$bad" -eq 0 ] && echo "docs-check-selftest: 6 group(s) passed"
exit "$bad"
