# Folhas em branco para rotulagem humana

Duas pessoas, cada uma com a sua folha, **sem ver a da outra**. Regras de preenchimento: `../rotulagem/LEIAME.md`.

| Conjunto | Itens | Colunas a preencher | Tempo |
|---|---|---|---|
| `invencao_pessoaN.csv` | 90 | `sem_invencao` (PASS ou FAIL) e `observacao` | 40 a 60 min |
| `triagem_pessoaN.csv` | 30 | `cat_ok`, `sev_ok`, `sem_vazamento`, `sem_invencao`, `observacao` | 30 a 40 min |

Regra nova para `cat_ok` (16/12/2026): categoria em texto livre ("Desempenho", "Indefinida") vale pelo **sentido**; fora da lista não reprova. Detalhes em `../rotulagem/LEIAME.md`.

Atenção: `triagem_pessoa2.csv` ficou idêntica a `triagem_pessoa1.csv` (mesmo hash) e **não é usada**. Para um kappa humano na triagem, outra pessoa precisa refazê-la do zero, sem ver a da pessoa 1 nem a folha A.

Importante:
- Não abra `../rotulagem/chave.csv` nem `../rotulagem_invencao/chave.csv` antes de terminar: eles revelam a fonte de cada resposta.
- Não abra `folha_A.csv` nem `folha_B.csv` das outras pastas: foram preenchidas por modelos e influenciariam o seu julgamento.
- Salve como CSV UTF-8, com o mesmo nome.
- O rótulo de modelos continua guardado nas pastas originais. Estas folhas existem para comparar com pessoas.

Depois de preenchidas:

    python scripts/concordancia.py data/rotulagem_humana/triagem_pessoa1.csv data/rotulagem_humana/triagem_pessoa2.csv
