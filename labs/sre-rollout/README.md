# SRE Drill: rollout travado no Kubernetes

**Laboratório local e simulado.** Um deploy sobe um contêiner que responde HTTP, mas não publica o endpoint de prontidão. O desafio é separar **um rollout que não progrediu** de **uma indisponibilidade para o usuário** e recuperar com evidência.

## Reproduzir

Pré-requisitos: Docker ativo, kind, kubectl e Bash. No Windows, use WSL2 com acesso ao Docker. Os comandos de operação ficam restritos ao contexto `kind-sre-drill` e ao namespace `sre-drill`. Não execute o exercício em clusters reais.

```bash
kind create cluster --name sre-drill
bash scripts/drill.sh start
bash scripts/drill.sh break
bash scripts/drill.sh recover
```

O primeiro comando do script precisa baixar a imagem pública BusyBox se ela não estiver no cluster. O passo `break` pode levar cerca de um minuto e só passa se a razão do Deployment for `ProgressDeadlineExceeded` e duas réplicas permanecerem disponíveis. O passo `recover` volta para a revisão anterior e verifica disponibilidade de réplicas e HTTP via Service.

## Runbook de diagnóstico

| Momento | Sinal a observar | Interpretação |
| --- | --- | --- |
| Antes da mudança | Duas réplicas disponíveis, `/ready` responde via Service | Linha de base |
| Durante o rollout | Um pod novo aparece `Running`, mas não `Ready` | Processo vivo não significa apto a servir tráfego |
| Após o prazo | `ProgressDeadlineExceeded`; duas réplicas antigas ainda disponíveis | A atualização falhou, mas a disponibilidade do serviço pode ter sido preservada |
| Depois do rollback | Rollout concluído, duas réplicas disponíveis e HTTP responde via Service | Evidência de recuperação; não é medição de SLO |

```bash
kubectl --context kind-sre-drill -n sre-drill describe deployment demo
kubectl --context kind-sre-drill -n sre-drill get rs,pods -l app=demo
kubectl --context kind-sre-drill -n sre-drill describe pod NOME_DO_POD_NOVO
kubectl --context kind-sre-drill -n sre-drill get endpointslices -l kubernetes.io/service-name=demo
```

**Hipótese:** o novo template não cria `/ready` quando `READY_FLAG=false`. Confirme pelo evento da probe e compare o template/revisão com o anterior. O Service encaminha tráfego aos pods prontos; `maxUnavailable: 0` preserva as réplicas antigas durante a troca. Para decidir em produção, acrescente sinais de erro e latência vistos pelo cliente e valide se o rollback é seguro para o estado da aplicação. Este lab não mede disponibilidade contínua, latência ou MTTR.

**Teste sem cluster:** `bash tests/smoke.sh` valida o fluxo do script, inclusive rejeição de falhas inesperadas, com um kubectl simulado. O teste não valida o comportamento do Kubernetes.

**Limpeza opcional:** se o cluster foi criado só para este exercício, use `kind delete cluster --name sre-drill`.

**English summary:** Local SRE exercise showing how to distinguish a stuck rollout from a service outage, diagnose a failed readiness probe, and verify rollback using replica status and a Service-level HTTP check.

Referências: [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) · [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/).
