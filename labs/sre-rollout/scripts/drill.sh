#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
k() { kubectl --context kind-sre-drill "$@"; }
kn() { k --namespace sre-drill "$@"; }

service_check() {
  local result
  result="$(kn exec deployment/demo -- wget -qO- http://demo:8080/ready)"
  [[ "$result" == ready ]] || { echo "Resposta inesperada no Service" >&2; return 1; }
}
replicas_check() {
  local available
  available="$(kn get deployment/demo -o 'jsonpath={.status.availableReplicas}')"
  [[ "$available" == 2 ]] || { echo "Esperava 2 replicas disponíveis" >&2; return 1; }
}

case "${1:-}" in
  start)
    k apply -f "$ROOT/k8s/demo.yaml"
    kn rollout status deployment/demo --timeout=120s
    replicas_check
    service_check
    ;;
  break)
    kn set env deployment/demo READY_FLAG=false
    if kn rollout status deployment/demo --timeout=75s; then
      echo "O rollout deveria falhar; resultado inesperado" >&2
      exit 1
    fi
    reason="$(kn get deployment/demo -o 'jsonpath={.status.conditions[?(@.type=="Progressing")].reason}')"
    [[ "$reason" == ProgressDeadlineExceeded ]] || {
      echo "Falha inesperada: $reason" >&2
      exit 1
    }
    replicas_check
    kn get pods -l app=demo -o wide
    kn get events --sort-by=.lastTimestamp
    echo "Falha de readiness reproduzida; 2 replicas continuam disponiveis."
    ;;
  recover)
    kn rollout undo deployment/demo
    kn rollout status deployment/demo --timeout=120s
    replicas_check
    service_check
    echo "Recuperacao verificada: 2 replicas disponiveis e HTTP OK no Service."
    ;;
  *)
    echo "Uso: bash scripts/drill.sh start|break|recover" >&2
    exit 2
    ;;
esac
