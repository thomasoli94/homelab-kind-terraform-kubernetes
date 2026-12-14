#!/usr/bin/env bash
# Simulates kubectl's contract without a cluster. Not a substitute for the kind drill.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -f -- "$scratch/kubectl"; rmdir -- "$scratch"' EXIT
cat > "$scratch/kubectl" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
[[ "$1" == --context && "$2" == kind-sre-drill ]] || exit 81
shift 2
if [[ "$1" == apply ]]; then
  [[ "$2" == -f && -f "$3" ]] || exit 82
  exit 0
fi
[[ "$1" == --namespace && "$2" == sre-drill ]] || exit 83
shift 2
case "$*" in
  'rollout status deployment/demo --timeout=120s'|'rollout undo deployment/demo') ;;
  'set env deployment/demo READY_FLAG=false') ;;
  'rollout status deployment/demo --timeout=75s') [[ "${EXPECTED_FAILURE:-1}" != 1 ]] ;;
  'get deployment/demo -o jsonpath={.status.availableReplicas}') printf '%s' "${REPLICAS:-2}" ;;
  'get deployment/demo -o jsonpath={.status.conditions['*) printf '%s' "${REASON:-ProgressDeadlineExceeded}" ;;
  'exec deployment/demo -- wget -qO- http://demo:8080/ready') printf '%s\n' "${HTTP_BODY:-ready}" ;;
  'get pods -l app=demo -o wide'|'get events --sort-by=.lastTimestamp') ;;
  *) printf 'Unexpected command: %s\n' "$*" >&2; exit 84 ;;
esac
FAKE
chmod +x "$scratch/kubectl"
export PATH="$scratch:$PATH"
run() { bash "$root/scripts/drill.sh" "$1" >/dev/null 2>&1; }
reject() {
  if run "$1"; then echo "Expected rejection: $1" >&2; exit 1; fi
}
run start
run break
run recover
EXPECTED_FAILURE=0 reject break
REASON=UnknownFailure reject break
REPLICAS=1 reject start
HTTP_BODY=unready reject recover
reject unknown
echo "8 verificacoes com kubectl simulado passaram"
