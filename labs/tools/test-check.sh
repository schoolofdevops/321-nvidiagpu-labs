#!/usr/bin/env bash
# Tests for labs/tools/check. They build a small labs tree in a temporary folder.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/labs/tools" "$tmp/labs/m9" "$tmp/labs/m8" "$tmp/labs/gpu-platform"
cp "$here/check" "$tmp/labs/tools/check"
echo "four" > "$tmp/labs/gpu-platform/note.txt"
cat > "$tmp/labs/m9/checks.json" <<'JSON'
{ "checks": [
  { "id": "a-matches",  "describe": "a line matches",        "run": "printf 'x\\n4\\n'", "assert": { "matches": "^4$" } },
  { "id": "b-contains", "describe": "output contains text",  "run": "cat labs/gpu-platform/note.txt", "assert": { "contains": "four" } },
  { "id": "c-exit",     "describe": "the command exits 3",   "run": "exit 3", "assert": { "exit": 3 } },
  { "id": "d-absent",   "describe": "no error in output",    "run": "echo fine", "assert": { "absent": "error" } },
  { "id": "e-fails",    "describe": "this one fails",        "run": "echo seven", "assert": { "matches": "^8$" }, "hint": "Part B. Do the thing." }
] }
JSON
cat > "$tmp/labs/m9/optional.checks.json" <<'JSON'
{ "checks": [ { "id": "opt-ok", "describe": "optional passes", "run": "echo yes", "assert": { "matches": "^yes$" } } ] }
JSON
cat > "$tmp/labs/m8/checks.json" <<'JSON'
{ "checks": [ { "id": "only", "describe": "passes", "run": "echo ok", "assert": { "contains": "ok" } } ] }
JSON
fail=0; ok(){ echo "ok   $1"; }; bad(){ echo "FAIL $1"; fail=1; }
cd /
out="$("$tmp/labs/tools/check" m9 2>&1)"; rc=$?
[ $rc = 1 ] && ok "a failed check makes the exit code 1" || bad "a failed check makes the exit code 1"
grep -q '^PASS  a-matches' <<<"$out" && grep -q '^PASS  b-contains' <<<"$out" && grep -q '^PASS  c-exit' <<<"$out" && grep -q '^PASS  d-absent' <<<"$out" && ok "matches, contains, exit and absent assertions pass, from any folder" || bad "matches, contains, exit and absent assertions pass, from any folder"
grep -q '^FAIL  e-fails' <<<"$out" && grep -q 'Observed: seven' <<<"$out" && grep -q 'Where to look: Part B. Do the thing.' <<<"$out" && ok "a failed check shows what was observed and its hint" || bad "a failed check shows what was observed and its hint"
grep -q '^4 of 5 checks passed' <<<"$out" && ok "the last line counts the checks" || bad "the last line counts the checks"
out="$("$tmp/labs/tools/check" m8 2>&1)"; rc=$?
[ $rc = 0 ] && grep -q '^1 of 1 checks passed' <<<"$out" && ok "all checks passing exits 0" || bad "all checks passing exits 0"
out="$("$tmp/labs/tools/check" m9 --optional 2>&1)"; rc=$?
[ $rc = 0 ] && grep -q '^PASS  opt-ok' <<<"$out" && ok "--optional runs the optional checks" || bad "--optional runs the optional checks"
out="$("$tmp/labs/tools/check" m8 --optional 2>&1)"; [ $? = 2 ] && grep -q 'no optional checks' <<<"$out" && ok "a module with no optional checks says so" || bad "a module with no optional checks says so"
out="$("$tmp/labs/tools/check" m77 2>&1)"; [ $? = 2 ] && grep -q 'no checks for m77' <<<"$out" && ok "an unknown module gives a clear message" || bad "an unknown module gives a clear message"
out="$("$tmp/labs/tools/check" 2>&1)"; [ $? = 2 ] && grep -q usage <<<"$out" && ok "no argument prints usage" || bad "no argument prints usage"
exit $fail
