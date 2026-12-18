#!/usr/bin/env bash
# Tests for check-review. A fake kubectl on PATH replays real nvidia-smi output
# saved in testdata/ (captured from the simulated H100 server), so no cluster is needed.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/kubectl" <<FAKE
#!/usr/bin/env bash
case "\$*" in
  *"topo -m"*) cat "$here/testdata/\${FAKE_TOPO:-h100-topo.txt}" ;;
  *"--query-gpu"*) cat "$here/testdata/\${FAKE_QUERY:-h100-query.txt}" ;;
  *) echo "unexpected kubectl call: \$*" >&2; exit 9 ;;
esac
FAKE
chmod +x "$tmp/kubectl"
export PATH="$tmp:$PATH"
fail=0
t() { # name, expected exit, expected text, file, [extra args]
  out="$("$here/check-review" "$4" ${5:-} 2>&1)"; rc=$?
  if [ "$rc" = "$2" ] && grep -q -- "$3" <<<"$out"; then echo "ok   $1"; else echo "FAIL $1 (exit $rc)"; echo "$out" | sed 's/^/     /'; fail=1; fi
}
t "correct review passes" 0 "8 of 8 fields match" "$here/solutions/h100-server.json"
jq '.gpu_count=4' "$here/solutions/h100-server.json" > "$tmp/wrong-count.json"
t "wrong gpu_count is reported by name" 1 "gpu_count *4 *differs" "$tmp/wrong-count.json"
t "--show adds the server's value" 1 "gpu_count *4 *8 *differs" "$tmp/wrong-count.json" --show
out="$("$here/check-review" "$tmp/wrong-count.json" 2>&1)"
if grep -q "SERVER" <<<"$out" || grep -q "81920" <<<"$(grep -v memory_per_gpu_mib <<<"$out")"; then :; fi
if grep -q "SERVER" <<<"$out"; then echo "FAIL the server's values are hidden without --show"; fail=1; else echo "ok   the server's values are hidden without --show"; fi
jq '.gpu_to_gpu_link="PCIe"' "$here/solutions/h100-server.json" > "$tmp/wrong-link.json"
t "wrong link type is reported" 1 "gpu_to_gpu_link *PCIe *NVLink *differs" "$tmp/wrong-link.json" --show
jq 'del(.numa_nodes)' "$here/solutions/h100-server.json" > "$tmp/missing.json"
t "a missing field is reported, not crashed on" 1 "numa_nodes.*(missing).*differs" "$tmp/missing.json"
t "a missing file gives a message" 2 "file not found" "$tmp/nope.json"
echo "{ not json" > "$tmp/bad.json"
t "invalid JSON gives a message" 2 "not valid JSON" "$tmp/bad.json"
FAKE_TOPO=l40s-topo.txt FAKE_QUERY=l40s-query.txt t "the L40S server review passes (PCIe, 2 per NUMA node)" 0 "8 of 8 fields match" "$here/solutions/l40s-server.json"
FAKE_TOPO=derived-h100-topo-numa-id-na.txt t "NUMA nodes come from NUMA Affinity, not GPU NUMA ID" 0 "8 of 8 fields match" "$here/solutions/h100-server.json"
jq '.gpu_to_gpu_link="mixed"' "$here/solutions/h100-server.json" > "$tmp/mixed.json"
FAKE_TOPO=derived-h100-topo-partial-nvlink.txt t "NVLink between some GPUs only is 'mixed'" 0 "8 of 8 fields match" "$tmp/mixed.json"
FAKE_TOPO=derived-h100-topo-partial-nvlink.txt t "partial NVLink is not accepted as NVLink" 1 "gpu_to_gpu_link *NVLink *differs" "$here/solutions/h100-server.json"
FAKE_TOPO=derived-topo-6-gpus-uneven.txt FAKE_QUERY=derived-query-6-gpus.txt t "uneven GPUs per NUMA node is reported, not divided" 1 "gpus_per_numa_node *4 *uneven *differs" "$here/solutions/h100-server.json" --show
exit $fail
