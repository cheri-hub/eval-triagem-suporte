# Relatório: avaliação do assistente de triagem de chamados (semanas 1–4)

Harness de avaliação para um assistente que faz a triagem de chamados de suporte de um ERP legado fictício ("GestãoMax"). Dados 100% sintéticos. Python stdlib, 77 testes unitários, licença MIT. Repositório: github.com/cheri-hub/eval-triagem-suporte. Data: 21/12/2026.

## O que foi entregue
- **Conjuntos:** 100 chamados de desenvolvimento e 60 de validação (congelado por hash SHA-256, não usado para escrever prompts).
- **Avaliação:** checagens de código (JSON, campos, categoria, severidade, vazamento), comparação com gabarito, Wilson, McNemar exato, kappa, ruído entre 3 rodadas.
- **Prompts v1 a v4**, chamados via Claude CLI (haiku).
- **Gate de CI** (`scripts/gate.py`), executado no GitHub em 4 PRs (passou nos 4); **Promptfoo** configurado e executado (600 chamadas), com as mesmas asserções do gate.
- **Juiz de LLM** para "inventa informação", calibrado contra rótulos humanos.

## Resultado principal: v4 passa no gate, v2 e v3 não
Regra: zero falhas estruturais, categoria errada ≤ 2%, severidade errada ≤ 5%, em 3 rodadas.

| Versão | Categoria errada (dev / val) | Severidade errada (dev / val) | Gate |
|---|---|---|---|
| v2 | 2,0% / 5,6% | 8,0% / 6,1% | Reprovado |
| v3 | — | 7,3% / 11,1% | Reprovado |
| **v4** | **1,3% / 0,6%** | **3,0% / 3,3%** | **Aprovado** |

Os limites foram fixados depois de ver a v4, então o gate favorece a v4 (registrado na rubrica). Numa rodada nova pelo Promptfoo a severidade da v4 foi 4,7%: ainda passa, com pouca folga.

## Juiz de invenção, contra duas pessoas (partição de teste, 65 itens)
| Juiz | TPR (aprova quem não inventa) | TNR (reprova quem inventa) |
|---|---|---|
| v1 | 0,70 a 0,72 | 0,90 a 0,91 |
| **v2** | **0,89 a 0,91** (IC 0,76 a 0,96) | **1,0** (IC 0,85 a 1,0) |

As duas pessoas concordam em 89 de 90 itens (kappa 0,97). O juiz v2 foi ajustado olhando só a partição de ajuste e rodado uma vez no teste. Na triagem de 30 itens, a pessoa 1 e a folha de modelo A coincidem quase por inteiro (kappa 1,00 a 0,78).

## Erros da v4 em `fora_de_escopo`
2 em 15 respostas (dev) e 1 em 12 (validação), contra 1 e 0 na v2 (p = 1,0): não é regressão demonstrada. Todos os erros são chamados sobre equipamento ou programas do usuário (Outlook, notebook, monitor). Não escrevi v5, porque só um conjunto novo poderia julgá-la.

## Limites que importam
1. **Invenção real sem medida:** nas respostas reais da v4 e da v2 houve 0 invenções em 60 (limite superior ≈ 6%). Os 28 a 29 FAIL das folhas vêm do prompt de estresse, a invenção mais fácil de achar. O juiz é um alarme para revisão, não um medidor da taxa.
2. **Independência dos rótulos:** os rótulos humanos concordam muito com o rótulo A (modelo) e o critério escrito foi moldado por modelo. Não dá para verificar se as folhas foram preenchidas sem ver a A.
3. **Triagem sem kappa humano × humano:** a folha da pessoa 2 saiu idêntica à da pessoa 1 e não foi usada; `cat_ok` ficou tudo PASS.
4. **CI:** o modelo não roda no GitHub (o CLI exige login interativo), então o gate lê traces salvos. O backend LiteLLM não foi testado.

## Próximos passos
1. Outra pessoa refazer a triagem de 30 itens do zero, para ter kappa humano na triagem.
2. Medir invenção real em mais respostas reais (hoje 0 em 60) e escrever o juiz de "não pede o que falta".
3. Se `fora_de_escopo` pesar no uso real: gerar um terceiro conjunto de chamados e só então escrever a v5.
