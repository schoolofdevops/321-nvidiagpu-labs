#!/usr/bin/env bash
# Tests for scenario. A fake kubectl on PATH records every call, so no cluster is needed.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/kubectl" <<FAKE
#!/usr/bin/env bash
echo "\$*" >> "$tmp/calls"
[ -n "\${FAKE_KUBECTL_FAIL:-}" ] && exit 1
exit 0
FAKE
chmod +x "$tmp/kubectl"; export PATH="$tmp:$PATH"
export SCENARIO_SETTLE=0   # no settling pause in tests
fail=0
ok()  { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
calls() { cat "$tmp/calls" 2>/dev/null; }
run() { : > "$tmp/calls"; out="$("$here/scenario" "$@" 2>&1)"; rc=$?; }

run list
[ $rc = 0 ] && grep -q "loaded-idle" <<<"$out" && grep -q "hot" <<<"$out" && grep -q "full" <<<"$out" && grep -q "lost" <<<"$out" && grep -q "ecc" <<<"$out" && ok "list names every scenario" || bad "list names every scenario"

run apply hot
c="$(calls)"
[ $rc = 0 ] && grep -q "nvml-mock-ctl reset" <<<"$c" && grep -q "nvml-mock-ctl temp --gpu 1 93" <<<"$c" && grep -q "nvml-mock-ctl throttle --gpu 1 sw_thermal_slowdown" <<<"$c" && ok "apply hot resets first, then heats and throttles GPU 1" || bad "apply hot resets first, then heats and throttles GPU 1"
[ "$(head -1 <<<"$c" | grep -c 'nvml-mock-ctl reset')" = 1 ] && ok "every apply starts from a clean state" || bad "every apply starts from a clean state"
grep -q -- "-n mokka exec daemonset/nvml-mock --" <<<"$c" && ok "commands run in the simulator Pod" || bad "commands run in the simulator Pod"
grep -q "Scenario hot is active" <<<"$out" && ok "apply says which scenario is active" || bad "apply says which scenario is active"

run apply busy
grep -q "nvml-mock-ctl util --gpu 0 0" <<<"$(calls)" && ok "the GPU that is not part of a scenario is pinned idle" || bad "the GPU that is not part of a scenario is pinned idle"
run apply lost
grep -q "nvml-mock-ctl util --gpu 1 0" <<<"$(calls)" && ok "in a GPU 0 fault scenario, GPU 1 is pinned idle" || bad "in a GPU 0 fault scenario, GPU 1 is pinned idle"
grep -q "nvml-mock-ctl fail --gpu 0 --mode fallen_off_bus --xid 79" <<<"$(calls)" && ok "apply lost takes GPU 0 off the bus with Xid 79" || bad "apply lost takes GPU 0 off the bus with Xid 79"

run apply ecc
c="$(calls)"; grep -q "util --gpu 0 0" <<<"$c" && grep -q "util --gpu 1 0" <<<"$c" && ok "in the ecc scenario both GPUs are pinned idle" || bad "in the ecc scenario both GPUs are pinned idle"
run apply loaded-idle
c="$(calls)"; grep -q "util --gpu 1 0" <<<"$c" && grep -q "set --gpu 1 memory.used_bytes=" <<<"$c" && ok "apply loaded-idle sets memory used and zero utilisation on GPU 1" || bad "apply loaded-idle sets memory used and zero utilisation on GPU 1"

run reset
[ $rc = 0 ] && [ "$(calls | grep -c 'nvml-mock-ctl')" = 1 ] && grep -q "nvml-mock-ctl reset" <<<"$(calls)" && grep -q "healthy" <<<"$out" && ok "reset clears everything" || bad "reset clears everything"

run apply nonsense
[ $rc = 2 ] && grep -q "unknown scenario" <<<"$out" && [ -z "$(calls)" ] && ok "an unknown scenario is refused before anything runs" || bad "an unknown scenario is refused before anything runs"

start=$(date +%s); SCENARIO_SETTLE=2 "$here/scenario" apply busy >/dev/null 2>&1; took=$(( $(date +%s) - start ))
[ "$took" -ge 2 ] && ok "apply waits for the simulator to pick the change up" || bad "apply waits for the simulator to pick the change up"

run
[ $rc = 2 ] && grep -q "usage" <<<"$out" && ok "no arguments prints usage" || bad "no arguments prints usage"

: > "$tmp/calls"; out="$(FAKE_KUBECTL_FAIL=1 "$here/scenario" apply hot 2>&1)"; rc=$?
[ $rc = 1 ] && grep -q "could not reach the GPU server" <<<"$out" && ok "a failing kubectl gives a clear message" || bad "a failing kubectl gives a clear message"
exit $fail
