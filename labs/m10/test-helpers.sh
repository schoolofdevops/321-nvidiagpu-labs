#!/usr/bin/env bash
# Tests for promql and gpu-load. A fake kubectl records calls and returns canned Prometheus JSON.
set -uo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/kubectl" <<FAKE
#!/usr/bin/env bash
echo "\$*" >> "$tmp/calls"
[ -n "\${FAKE_FAIL:-}" ] && exit 1
case "\$*" in
  *"/api/dashboards/uid/missing"*) echo 'Error from server (NotFound): {"message":"Dashboard not found"}' >&2; exit 1 ;;
  *"/api/dashboards/uid/"*) echo '{"dashboard":{"title":"GPU platform","panels":[{"title":"GPU utilisation","targets":[{"expr":"DCGM_FI_DEV_GPU_UTIL_RATIO"}]},{"title":"Allocated","targets":[{"expr":"FILL_IN_ALLOCATED"},{"expr":"count(X{instance=~\"\$instance\"})"}]},{"title":"Empty one","targets":[{"expr":"nothing_here"}]}]}}' ;;
  *"query=nothing_here"*) echo '{"status":"success","data":{"resultType":"vector","result":[]}}' ;;
  *"/api/v1/alerts"*) echo '{"status":"success","data":{"alerts":[{"labels":{"alertname":"GPUAllocatedButIdle","pod":"nb-1","hostname":"w2","gpu":"1"},"state":"firing"}]}}' ;;
  *"query=bad"*) echo 'Error from server (BadRequest): {"status":"error","errorType":"bad_data","error":"parse error"}' >&2; exit 1 ;;
  *"/api/v1/query"*) echo '{"status":"success","data":{"resultType":"vector","result":[{"metric":{"hostname":"w2","gpu":"0","pod":"nb-1"},"value":[1,"0.85"]},{"metric":{"hostname":"w3","gpu":"2"},"value":[1,"0.1"]}]}}' ;;
esac
FAKE
chmod +x "$tmp/kubectl"; export PATH="$tmp:$PATH"
fail=0; ok(){ echo "ok   $1"; }; bad(){ echo "FAIL $1"; fail=1; }
out="$("$here/promql" 'DCGM_FI_DEV_GPU_UTIL_RATIO{pod!=""} < 0.05' 2>&1)"; rc=$?
[ $rc = 0 ] && grep -qE '^NODE +GPU +POD +VALUE' <<<"$out" && grep -qE '^w2 +0 +nb-1 +0\.85' <<<"$out" && grep -qE '^w3 +2 +- +0\.1' <<<"$out" && ok "a query prints one row per series, with - for a missing pod" || bad "a query prints one row per series, with - for a missing pod"
grep -q 'query=DCGM_FI_DEV_GPU_UTIL_RATIO%7Bpod%21%3D%22%22%7D%20%3C%200.05' "$tmp/calls" && ok "the query is URL-encoded" || bad "the query is URL-encoded"
grep -q 'namespaces/monitoring/services/prometheus:9090/proxy' "$tmp/calls" && ok "it asks Prometheus through the API server" || bad "it asks Prometheus through the API server"
out="$("$here/promql" --alerts 2>&1)"; rc=$?
[ $rc = 0 ] && grep -qE '^GPUAllocatedButIdle +firing +w2 +1 +nb-1' <<<"$out" && ok "--alerts lists alerts with their state" || bad "--alerts lists alerts with their state"
out="$("$here/promql" 'bad' 2>&1)"; rc=$?
[ $rc = 1 ] && grep -q "query rejected" <<<"$out" && grep -q "parse error" <<<"$out" && ! grep -q "could not reach" <<<"$out" && ok "a Prometheus error is shown and exits 1" || bad "a Prometheus error is shown and exits 1"
out="$("$here/promql" 2>&1)"; [ $? = 2 ] && grep -q usage <<<"$out" && ok "promql without arguments prints usage" || bad "promql without arguments prints usage"
out="$(FAKE_FAIL=1 "$here/promql" up 2>&1)"; [ $? = 1 ] && grep -q "could not reach Prometheus" <<<"$out" && ok "an unreachable Prometheus gives a clear message" || bad "an unreachable Prometheus gives a clear message"
: > "$tmp/calls"; out="$("$here/gpu-load" 1 85 2>&1)"; rc=$?
[ $rc = 0 ] && grep -q -- "-n mokka exec daemonset/nvml-mock-t4 -- nvml-mock-ctl util --gpu 1 85" "$tmp/calls" && grep -q "85%" <<<"$out" && ok "gpu-load sets the utilisation of one T4" || bad "gpu-load sets the utilisation of one T4"
: > "$tmp/calls"; "$here/gpu-load" reset >/dev/null 2>&1; grep -q "nvml-mock-ctl reset" "$tmp/calls" && ok "gpu-load reset clears the settings" || bad "gpu-load reset clears the settings"
out="$("$here/gpu-load" 1 250 2>&1)"; [ $? = 2 ] && ok "a percentage above 100 is refused" || bad "a percentage above 100 is refused"
out="$("$here/gpu-load" 7 50 2>&1)"; [ $? = 2 ] && ok "a GPU other than 0 or 1 is refused" || bad "a GPU other than 0 or 1 is refused"
rm -f "$tmp/calls"; out="$("$here/panel-check" gpu-platform 2>&1)"; rc=$?
grep -qE '^PANEL +SERIES +QUERY' <<<"$out" && grep -qE '^GPU utilisation +2 +DCGM_FI_DEV_GPU_UTIL_RATIO$' <<<"$out" && ok "panel-check prints one row per query with its number of series" || bad "panel-check prints one row per query with its number of series"
grep -qE '^Allocated +- +FILL_IN_ALLOCATED +<- not written yet' <<<"$out" && [ $rc = 1 ] && ok "a query that is still a placeholder is named and exits 1" || bad "a query that is still a placeholder is named and exits 1"
grep -qE '^Empty one +0 +nothing_here +<- no data' <<<"$out" && ok "a query with no series is marked no data" || bad "a query with no series is marked no data"
grep -q 'services/grafana:3000/proxy/api/datasources/proxy/uid/prometheus/api/v1/query?query=count%28X%7Binstance%3D~%22.%2A%22%7D%29' "$tmp/calls" && ok "dashboard variables are replaced with .* and the query goes through Grafana's data source" || bad "dashboard variables are replaced with .* and the query goes through Grafana's data source"
! grep -q 'query=FILL_IN' "$tmp/calls" && ok "a placeholder is not sent to Prometheus" || bad "a placeholder is not sent to Prometheus"
out="$("$here/panel-check" missing 2>&1)"; [ $? = 1 ] && grep -q "no dashboard with uid missing" <<<"$out" && ok "an unknown dashboard gives a clear message" || bad "an unknown dashboard gives a clear message"
out="$("$here/panel-check" 2>&1)"; [ $? = 2 ] && grep -q usage <<<"$out" && ok "panel-check without arguments prints usage" || bad "panel-check without arguments prints usage"
exit $fail
