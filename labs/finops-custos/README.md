# FinOps: relatório por assinatura

> **English summary:** An offline Python CLI that turns synthetic cloud billing CSVs into one deterministic top-10 cost report per subscription. Missing or conflicting ownership blocks the entire batch. No network, email, credentials, or cloud account required.

## O problema

Como entregar a cada gestor os maiores custos da sua assinatura sem misturar dados nem depender de um serviço externo? O laboratório gera um JSON separado por assinatura e valida o mapeamento antes de criar qualquer relatório.

```text
Custos CSV + responsáveis CSV
   → validação do lote → consolidação mês/assinatura/serviço
   → ranking com desempate por nome → um JSON por assinatura
```

## Reproduzir

Requer Python 3.10+; nenhuma dependência externa. Na raiz do projeto:

```shell
python finops.py --month 2026-10 --costs examples/costs.csv --owners examples/owners.csv --output reports
python -m unittest discover -s tests -v
```

| Assinatura fictícia | Total | Top 10 | Demais |
| --- | ---: | ---: | ---: |
| sub-a | R$ 81,00 | R$ 78,00 | R$ 3,00 |
| sub-b | R$ 42,00 | R$ 42,00 | R$ 0,00 |

Os campos `*_minor` usam centavos inteiros. A chave de arquivo inclui mês e assinatura. Para repetir, use uma pasta de saída nova e compare os arquivos; o CLI não sobrescreve saídas existentes. “Isolamento” significa separação e validação na geração, não controle de acesso a arquivos. Nenhum e-mail é enviado. Em produção, eu validaria moeda e fechamento na origem, executaria com identidade dedicada de leitura e aplicaria controles de acesso e deduplicação no fluxo de entrega.

Laboratório de portfólio com exemplos inventados, sem código nem dados de empresa.
