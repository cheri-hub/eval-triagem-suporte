# Relatório: avaliação do assistente de triagem de chamados (semanas 1–4)

Projeto: harness de avaliação para um assistente que triagem chamados de suporte de um ERP legado fictício ("GestãoMax"). Dados 100% sintéticos. Python stdlib, 70 testes unitários. Data: 15/12/2026.

## O que foi entregue
- **Conjuntos:** 100 chamados de desenvolvimento e 60 de validação (congelado por hash SHA-256, não usado para escrever prompts).
- **Avaliação:** checagens de código (JSON, campos, categoria, severidade, vazamento de dado sensível), comparação com gabarito, intervalos de Wilson, McNemar exato, kappa, ruído entre rodadas (3 por versão).
- **Prompts v1 a v4**, chamados via Claude CLI (modelo haiku).
- **Gate de CI** (`scripts/gate.py`, `.github/workflows/gate.yml`).
- **Juiz de LLM** para "inventa informação", com calibração.

## Resultado principal: v4 passa no gate, v2 e v3 não
Regra: zero falhas nas checagens estruturais, categoria errada ≤ 2%, severidade errada ≤ 5%, em 3 rodadas.

| Versão | Categoria errada (dev / val) | Severidade errada (dev / val) | Gate |
|---|---|---|---|
| v2 | 2,0% / 5,6% | 8,0% / 6,1% | Reprovado |
| v3 | — | 7,3% / 11,1% | Reprovado |
| **v4** | **1,3% / 0,6%** | **3,0% / 3,3%** | **Aprovado** |

Os limites foram escolhidos depois de ver os números da v4. O gate é, portanto, enviesado a favor dela, e isso está registrado no README e na rubrica.

## Juiz de invenção (v1 → v2)
Medido em 65 itens de teste (rótulo A):

| | v1 | v2 |
|---|---|---|
| TPR (aprova quem não inventa) | 0,72 | 0,91 |
| TNR (reprova quem inventa) | 0,91 | 1,0 |
| Marcações em 60 respostas reais | 14 | 4 |

A v2 foi ajustada olhando só a partição de ajuste e rodada uma vez no teste.

## Limites que importam
1. **Rótulos são de modelos** (eu e o sonnet), não de humanos. A melhora do juiz é medida contra rótulos meus; contra o sonnet o TNR não melhorou (0,82).
2. **Os casos de invenção vêm de um prompt de estresse**, ou seja, são os mais fáceis. Nas respostas reais da v4 houve 0 invenções em 30 itens (limite superior ≈ 11%).
3. Por isso o juiz serve como **alarme para revisão**, não como medidor da taxa de invenção.
4. O workflow do GitHub nunca rodou, e o modelo não roda no CI (o CLI exige login interativo). O backend LiteLLM não foi testado.

## Próximos passos
1. Rotulagem humana por duas pessoas (folhas de 30 e 90 itens) e definição da regra para categoria em texto livre.
2. Recalcular kappa e recalibrar o juiz com rótulos humanos.
3. Integrar Promptfoo; testes unitários para os scripts de calibração; investigar a regressão da v4 em `fora_de_escopo`.
