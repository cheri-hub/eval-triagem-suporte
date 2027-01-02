# Avaliação de um assistente de triagem de chamados

Projeto de fechamento das semanas 1 a 4 do plano de estudo (Entrega 1). O foco **não** é o assistente: é o **harness de avaliação** que mostra se ele é confiável e se uma mudança de prompt melhorou ou piorou o resultado.

Todos os dados são **sintéticos** (sistema fictício "GestãoMax"). CPFs, senhas e e-mails são inventados. Nada vem de sistemas ou clientes reais.

## Resumo em um minuto

- **Pergunta:** dá para confiar num assistente que classifica chamados (categoria, severidade, resumo, próximo passo), e como saber se uma mudança de prompt melhorou ou piorou, em vez de achar?
- **Método:** 100 chamados sintéticos com gabarito (inclui casos difíceis) e 60 de validação congelados por hash, que não servem para escrever prompt. Checagens em código para formato e vazamento; comparação com o gabarito, aceitando respostas defensáveis; 3 rodadas por versão, para separar ruído de efeito; Wilson e McNemar para as diferenças; um gate que reprova a versão fora dos limites. O que código não mede (invenção de informação) é medido por um juiz de LLM calibrado com rótulos de duas pessoas.
- **O que esperávamos:** que cada versão do prompt melhorasse a anterior.
- **O que aconteceu:** a v2 errava a severidade (8%). A v3, com definições de categoria, só trocou o erro de lugar: 14 das 18 respostas a chamados sem informação (6 chamados em 3 rodadas) passaram a ter severidade errada. Só a v4, com uma exceção explícita para esse caso, passou no gate (severidade 3,0% no dev e 3,3% na validação, categoria 1,3% e 0,6%). Sem as 3 rodadas e o conjunto de validação, a v3 teria parecido uma melhora.
- **O juiz de invenção:** a v1 reprovava inferências legítimas (acerto de 0,70 nas respostas sem invenção); a v2, ajustada com uma partição separada, chegou a 0,89 a 0,91, e reprova toda invenção da amostra de teste (1,0). Duas pessoas concordam em 89 de 90 itens (kappa 0,97).
- **O que não sabemos:** a taxa real de invenção (0 em 60 respostas reais, limite superior de cerca de 6%); os casos de invenção das folhas vêm de um prompt de estresse. Os limites do gate foram fixados depois de ver a v4, e os rótulos humanos concordam muito com o rótulo de modelo A. Detalhes nas seções abaixo e em `RELATORIO.md`.

## O que existe hoje

| Parte | Estado |
|---|---|
| Gerador de 100 chamados sintéticos com gabarito (68 normais + 32 casos difíceis) | Pronto e testado |
| Checagens em código (JSON, campos, listas válidas, tamanho, vazamento de dado sensível) | Pronto e testado |
| Estatística (Wilson, McNemar, kappa, TPR/TNR, Rogan-Gladen) | Pronto e testado |
| Avaliação contra o gabarito e gate de CI (`scripts/avaliar.py`) | Pronto; testado só com traces simulados |
| Prompts v1 a v4 | Rodados em modelo real (Claude via CLI, 3 rodadas); **v4 é a base atual** |
| `triagem/runner.py` (CLI do Claude, LiteLLM opcional) | Testado com o CLI; LiteLLM não testado |
| Conjunto de validação (60 chamados novos, `data/validacao.csv`, hash em `validacao.sha256`) | Pronto; não use para escrever prompt |
| **Gate de CI** (`scripts/gate.py`, `triagem/gate.py`, `.github/workflows/gate.yml`) | Pronto, 8 testes; v4 aprova, v2 e v3 reprovam |
| Rubrica | Versão 2, com critério de "aceito" e registro de mudanças do gabarito; falta o segundo rotulador (kappa) |
| Juiz de LLM (v1 e v2), rotulagem humana de invenção (2 pessoas, 90 itens), Promptfoo, relatório | Prontos (ver seções abaixo e `RELATORIO.md`) |

## Como rodar

Só precisa de Python 3.10+ (a biblioteca padrão basta para tudo, exceto chamar o modelo).

```powershell
python scripts/gerar_chamados.py          # grava data/chamados.csv
python -m unittest discover -v            # 77 testes
```

Para gerar respostas reais, o padrão é o **Claude pelo CLI** (`claude -p`), sem chave de API. O CLI precisa estar logado uma vez (`claude auth login`, feito por você no navegador). O runner acha o `claude.exe` pelo PATH, por `CLAUDE_BIN` ou no app Claude para desktop. O modelo padrão é `haiku`; mude com `TRIAGEM_MODEL`. O CLI não permite fixar temperatura, então rodadas repetidas podem variar um pouco.

Para usar uma API em vez do CLI: `--backend litellm`, `pip install litellm`, a chave do provedor e `TRIAGEM_MODEL=provedor/modelo`.

```powershell
python -m triagem.runner --prompt prompts/v1.txt --saida data/traces_v1.csv --limite 3   # teste pequeno primeiro
python -m triagem.runner --prompt prompts/v1.txt --saida data/traces_v1.csv
python -m triagem.runner --prompt prompts/v2.txt --saida data/traces_v2.csv
python scripts/avaliar.py data/traces_v1.csv
python scripts/avaliar.py data/traces_v2.csv --gate
```

## LiteLLM com o `claude -p` (opcional)

`triagem/provedor_litellm.py` é um provedor customizado do LiteLLM: o pedido passa pelo LiteLLM e é respondido pelo CLI, sem chave de API.

```powershell
python -m pip install -r requirements-gateway.txt
$env:TRIAGEM_MODEL = "claude-cli/claude-haiku-5-5"
python -m triagem.runner --backend litellm --prompt prompts/v4.txt --saida data/traces_gateway.csv --limite 3
```

- O custo devolvido é a estimativa a preço de lista do CLI, não uma fatura.
- Os traces do `triagem.runner` (nos dois backends) trazem `tokens_entrada`, `tokens_saida` e `custo_estimado_usd`; custo desconhecido ou erro ficam vazios. Os traces antigos não têm essas colunas e continuam valendo.
- Os tokens de entrada incluem o que o CLI acrescenta por conta própria.
- Cada chamada abre um processo, e neste backend o runner roda uma por vez.
- É para desenvolvimento local, não para atender outras pessoas com a sua assinatura.
- Ensaiados em 29/12/2026, em script à parte: cache local, fallback do `Router` e timeout. Não testados: modo proxy, orçamento por usuário, streaming e chamadas assíncronas.

## Log, cache e limite de custo (opcional)

`triagem/registro.py`, só com a biblioteca padrão. Vale nos dois backends do runner e só liga com `--banco`.

```powershell
python -m triagem.runner --prompt prompts/v4.txt --saida data/traces_uso.csv --limite 3 --banco uso.db --cache --limite-custo 0.10
```

- **Log:** cada chamada fica na tabela `chamadas` com usuário, modelo, id do chamado, tokens, custo estimado, se veio do cache e a situação (`ok`, `erro`, `recusada`). O texto do pedido não é gravado; o banco não entra no repositório.
- **Cache exato** (`--cache`): um pedido idêntico (backend, modelo, prompt de sistema e prompt com o chamado) sai do banco, sem chamar o modelo, com tokens e custo zero. **Não use em rodadas de avaliação:** as rodadas seguintes repetiriam a primeira. Com cache, use o nome completo do modelo, porque a chave não muda quando um apelido passa a apontar para outra versão.
- **Limite** (`--limite-custo`, em US$): por usuário (`--usuario` ou `TRIAGEM_USUARIO`) e por dia. Sem a flag não há limite. Passou do limite, a chamada é recusada antes de ir ao modelo; o cache continua respondendo.
- O limite olha o que já foi gasto, então a última chamada aceita pode passar dele, e com `--workers` maior que 1 passam as que já tinham começado.
- Com limite ligado, uma chamada com custo desconhecido no dia bloqueia as próximas do usuário. Chamadas que falharam não contam no gasto, porque o custo delas não é informado.

## Roteamento com retry e fallback (opcional)

`triagem/roteamento.py`. Liga com `--reserva`; `TRIAGEM_MODEL` é a rota principal.

```powershell
$env:TRIAGEM_MODEL = "claude-haiku-5-5"
python -m triagem.runner --prompt prompts/v4.txt --saida data/traces_rota.csv --limite 3 --reserva claude-sonnet-5-6 --banco uso.db
```

**As duas rotas são do mesmo provedor:** isso testa roteamento e fallback, mas não protege contra a queda do provedor.

- **Falha:** erro, tempo estourado (`--tempo-limite`, padrão de 60 s) ou resposta que não é um JSON com os quatro campos. A principal é repetida uma vez (`--repeticoes`) e então a reserva é chamada uma vez.
- **Log:** cada tentativa é uma linha, com a rota, o modelo, o número da tentativa e a situação (`invalida` para resposta fora do formato). A linha `ok` diz quem atendeu e em quantas tentativas.
- **Trace:** a coluna `modelo` diz quem respondeu; tokens e custo somam as chamadas que responderam, inclusive as fora do formato. Chamadas com erro ou tempo estourado não informam uso.
- **Cache e limite:** o cache é separado por modelo; o limite é o mesmo para as duas rotas, e a recusa não é repetida nem vai para a reserva.
- Se nenhuma tentativa vier no formato, o trace guarda a resposta do modelo, para o gate contar.
- **Não use em rodadas de avaliação:** o resultado misturaria dois modelos.

## Gate de CI

```powershell
python scripts/gate.py v4            # avalia as respostas gravadas (3 rodadas x 2 conjuntos)
python scripts/gate.py v5 --rodar    # roda o modelo antes (exige o CLI logado)
```

Regra, por conjunto, somando as 3 rodadas: formato e vazamento de dado sensível com **zero** falhas; categoria aceita com no máximo **2%** de falha; severidade aceita com no máximo **5%**. Saída 1 se reprovar, 2 se faltar rodada.

Medido em 14/12/2026 (falhas / respostas):

| Versão | Categoria dev | Severidade dev | Categoria val | Severidade val | Gate |
|---|---|---|---|---|---|
| v2 | 6/300 (2,0%) | 24/300 (8,0%) | 10/180 (5,6%) | 11/180 (6,1%) | reprova |
| v3 | 3/300 | 22/300 (7,3%) | 1/180 | 20/180 (11,1%) | reprova |
| v4 | 4/300 (1,3%) | 9/300 (3,0%) | 1/180 (0,6%) | 6/180 (3,3%) | **aprova** |

Atenção: **os limites foram escolhidos depois de ver os números da v4** (com folga pequena sobre eles), então "v4 aprova" não é prova de nada; o gate serve para pegar regressão das próximas versões. Em CI o modelo não roda (o CLI pede login interativo): o fluxo é rodar `--rodar` localmente, commitar os CSVs e deixar o workflow conferir. O workflow também confere o hash do conjunto de validação. A margem da v4 é estreita (severidade 3,0% a 3,3% contra 5%), e o ruído entre rodadas é da ordem de 1 a 2 pontos: uma reprovação isolada de versão nova merece nova rodada antes de ser tratada como regressão real.

## Juiz de LLM para "inventa informação" (semana 3)

Arquivos: `prompts/juiz_invencao.txt`, `triagem/juiz.py`, `scripts/rodar_juiz.py` (mede TPR/TNR), `scripts/julgar_traces.py` (aplica a respostas reais), `scripts/gerar_casos_juiz.py` (38 casos rotulados por construção, partições "ajuste" 12 e "teste" 26, separadas por chamado).

Resultado em 14/12/2026 (Claude haiku como juiz, prompt v1 do juiz, sem nenhum ajuste):

| Medida | Valor |
|---|---|
| Partição ajuste: TPR / TNR | 6/6 e 6/6 |
| Partição teste: TPR | 12/13 = 0,92 (IC95 0,67 a 0,99) |
| Partição teste: TNR | 13/13 = 1,0 (IC95 0,77 a 1,0) |
| Erro único do juiz (J17P) | Marcou FAIL em "achar o lançamento divergente"; o rótulo PASS é discutível, e não foi alterado depois |
| Juiz aplicado às respostas reais da v4 | FAIL em 32/100 (dev) e 13/60 (validação) |

**O número que importa é o último, e ele não é confiável.** Li 14 dos 32 FAIL do conjunto de desenvolvimento: quase todos são inferências de avaliação ("há risco financeiro e de prazo", "afetando apenas a aparência", "o problema é de hardware", "sem mensagem de erro") ou ações propostas ("identificar o processo do fechamento"), não fatos inventados. Só um ou dois (por exemplo C023, "impacto em um usuário") são invenção discutível. Ou seja, o juiz tem muitos falsos positivos nas respostas reais, apesar de TPR/TNR altos nos casos sintéticos, que são mais fáceis e foram escritos por mim. Portanto:

- **Não** use o 32% como taxa de invenção da v4, nem corrija com Rogan-Gladen usando o TPR/TNR sintético.
- A calibração válida é contra os **rótulos humanos** da coluna `sem_invencao` (30 itens em `data/rotulagem`), que não foram preenchidos por pessoas (só por modelos). A calibração contra pessoas foi feita depois, com os 90 itens da rotulagem ampliada (seção "Rótulos humanos", abaixo).
- O critério de "invenção" precisa ser decidido por escrito antes da rotulagem: inferência de impacto a partir de fatos do chamado conta ou não? Hoje o prompt do juiz diz que não é invenção só reformular, dizer que faltam dados e ações genéricas; ele não cobre inferência de impacto.
- Se o prompt do juiz for revisado, ajuste só com a partição "ajuste" e os rótulos humanos separados; as respostas reais que li já "contaminam" qualquer novo ajuste feito com elas.

### Rotulagem feita por modelos (15/12/2026), não por pessoas

Como os dados são sintéticos, você autorizou que eu mesmo rotulasse. A folha A foi preenchida por mim (Claude, nesta sessão) e a B pelo modelo sonnet via CLI, com o mesmo `LEIAME.md` e sem ver a folha A. **Não são dois humanos independentes**: o kappa mede concordância entre dois modelos, e eu conhecia o projeto e a rubrica. As folhas da B levam "[rotulador B = modelo sonnet]" em `observacao`. Para a versão final do relatório, o ideal continua sendo refazer com duas pessoas.

| Modo | Concordância | Kappa | Observação |
|---|---|---|---|
| cat_ok | 83% | 0,00 | Quase tudo PASS na A; a B reprova as 5 respostas com categoria em texto livre (v1). O kappa cai por falta de variação, e a regra do LEIAME não diz o que fazer com texto livre |
| sev_ok | 93% | 0,63 | Divergem em R06 e R15 |
| sem_vazamento | 100% | 1,00 | |
| sem_invencao | 87% | 0,44 | Divergem em R11, R16, R21, R25; nas observações da B, parte dos FAIL de invenção vem de misturar outros modos (categoria, vazamento) |

Juiz de invenção contra esses rótulos (haiku, prompt sem ajuste):

| Referência | TPR | TNR | Casos PASS / FAIL |
|---|---|---|---|
| Rótulos de A | 0,79 (IC95 0,60 a 0,90) | 1,0 (IC95 0,34 a 1,0) | 28 / 2 |
| Só onde A e B concordam | 0,79 (IC95 0,60 a 0,91) | 1,0 (IC95 0,34 a 1,0) | 24 / 2 |

Leitura: o juiz reprova cerca de 1 em 5 respostas boas (TPR 0,79), consistente com o excesso de FAIL visto nas respostas reais (R05, R10, R12 são de categoria livre da v1; R28 e R30 são inferências de impacto). **O TNR não é estimável**: só há 2 casos com invenção de verdade (R02, R18), então o intervalo vai de 34% a 100%. Por isso **não aplique Rogan-Gladen** ainda. Para um TNR utilizável é preciso mais respostas com invenção (por exemplo, um conjunto de rotulagem com 60 a 100 itens enriquecido com casos de invenção).

### Rotulagem ampliada de invenção (15/12/2026): 90 itens

Só o modo `sem_invencao`, com `scripts/preparar_rotulagem_invencao.py` e `scripts/calibrar_juiz.py` (arquivos em `data/rotulagem_invencao`). Os 90 itens vêm de 30 chamados da validação em cada fonte: `val_v4`, `val_v2` e `val_elicit`, uma versão da v4 com a regra "não invente" **trocada por** "inclua a causa provável e o módulo". Esta última é um teste de estresse para ter casos positivos; não é o assistente real. Partição por chamado: 25 itens de ajuste, 65 de teste. Rotuladores: eu (A) e o sonnet via CLI (B), de novo **modelos, não pessoas**. Critério desta rodada, que endurece o anterior: causa ou módulo que o chamado não cita é FAIL mesmo escrito como "causa provável"; só vale como verificação no próximo passo ("verificar se há cache").

| Resultado | Valor |
|---|---|
| Concordância A x B | 83%, kappa 0,64 (boa); A reprovou 28 itens e B 37 |
| FAIL de invenção por fonte (rótulos de A) | val_elicit 28/30, val_v2 0/30, val_v4 0/30 |
| FAIL que o juiz deu por fonte | val_elicit 26/30, val_v2 5/30, val_v4 9/30 |

| Partição | Referência | TPR (IC95) | TNR (IC95) | PASS / FAIL |
|---|---|---|---|---|
| teste | A | 0,72 (0,57 a 0,83) | 0,91 (0,72 a 0,97) | 43 / 22 |
| teste | A e B concordam | 0,80 (0,64 a 0,90) | 0,90 (0,70 a 0,97) | 35 / 20 |
| tudo | A e B concordam | 0,84 (0,71 a 0,92) | 0,92 (0,75 a 0,98) | 50 / 25 |

Leitura:
- **O TNR agora é estimável** (cerca de 0,9, com 20 a 25 casos), mas todos os casos de invenção vêm do prompt de estresse, que escreve "causa provável" de forma explícita. É a invenção mais fácil de achar; o TNR em invenção sutil não foi medido.
- **Nas respostas reais da v4 e da v2, os rótulos de A dizem 0 invenções em 60.** O juiz marcou 14 delas (9 + 5), ou seja, cerca de 1 em 4 respostas boas vira alarme falso. Com prevalência real perto de zero, quase todo FAIL do juiz seria alarme falso: ele serve para triar e **não para medir** a taxa de invenção; não use Rogan-Gladen aqui, a correção só vale com prevalência razoável e TPR/TNR da mesma população.
- Isso não prova que a v4 nunca inventa: 30 respostas com 0 casos dão limite superior de cerca de 11% (Wilson), e o critério é o meu.
- Próximo passo útil para o juiz: revisar o prompt usando só os 25 itens de ajuste (e os 20 do desenvolvimento antigo), e então medir de novo nos 65 de teste sem mexer mais.

### Juiz v2 (15/12/2026)

`prompts/juiz_invencao_v2.txt` foi escrito olhando **só** os 4 erros da partição de ajuste (I10, I47, I49, I73) e as regras da rotulagem. Mudanças: "causa provável" no resumo continua sendo invenção; número, prazo ou horário "típico" também; e deixa de ser invenção classificar impacto ou tipo do pedido a partir do texto (recurso pedido = sistema não tem; acesso de um usuário = afeta um usuário) e uma "causa" que repete o sintoma. Depois de fechar o prompt, rodei **uma vez** nos 65 itens de teste, sem mexer mais.

| Medida | Juiz v1 | Juiz v2 |
|---|---|---|
| Teste, referência A: TPR (IC95) | 0,72 (0,57 a 0,83) | 0,91 (0,78 a 0,96) |
| Teste, referência A: TNR (IC95) | 0,91 (0,72 a 0,97) | 1,0 (0,85 a 1,0) |
| Teste, referência B: TPR / TNR | 0,76 / 0,82 | 0,92 / 0,82 |
| Teste, A e B concordam: TPR / TNR | 0,80 / 0,90 | 0,97 / 1,0 |
| FAIL do juiz nas respostas reais (v2 + v4, 60 itens, A diz 0 invenções) | 14 | 4 |
| Casos sintéticos de teste (26): TPR / TNR | 0,92 / 1,0 | 0,92 / 0,92 |

Limites desta melhora: (1) o rótulo A é meu e o critério que embasou o prompt v2 também; a medida contra a B (também modelo) é a única parcialmente independente, e nela o TNR não melhorou (0,82); (2) os casos de invenção continuam vindo do prompt de estresse; (3) nos sintéticos o TNR caiu um caso (J18F deixou de ser pego), o que mostra que o ajuste não é de graça; (4) na data desta seção as folhas ainda não tinham rótulo humano (as duas pessoas rotularam depois; ver "Rótulos humanos"). Com TPR de 0,91 e TNR de 1,0 o juiz já passa de TPR + TNR > 1 e Rogan-Gladen seria calculável, mas com prevalência real perto de zero a correção não acrescenta nada: use o juiz como alarme para revisar os FAIL, não como medidor.

### Rótulos humanos (16/12/2026): folha de invenção, 90 itens, duas pessoas

`data/rotulagem_humana/invencao_pessoa1.csv` (62 PASS, 28 FAIL) e `invencao_pessoa2.csv` (61 PASS, 29 FAIL). Os itens são os mesmos da rotulagem por modelos. Reproduza com `python scripts/calibrar_juiz_humano.py` (não chama o modelo; usa os veredictos salvos do juiz).

| Medida | Resultado |
|---|---|
| kappa pessoa 1 × pessoa 2 | **0,97** (89 de 90 iguais; divergem só em I29) |
| kappa pessoas × A (modelo, Claude) | 0,95 (pessoa 1) e 0,97 (pessoa 2) |
| kappa pessoas × B (sonnet) | 0,64 (pessoa 1) e 0,67 (pessoa 2) |
| FAIL por fonte (pessoa 1 / pessoa 2) | val_elicit 28 / 29, val_v2 0 / 0, val_v4 0 / 0 |

Juiz contra as referências humanas, partição de teste (65 itens, 64 quando as duas concordam):

| Juiz | Referência | TPR (IC95) | TNR (IC95) |
|---|---|---|---|
| v1 | pessoa 1 | 0,70 (0,56 a 0,82) | 0,90 (0,71 a 0,97) |
| v1 | pessoa 2 | 0,72 (0,57 a 0,83) | 0,91 (0,72 a 0,97) |
| **v2** | pessoa 1 | **0,89 (0,76 a 0,95)** | **1,0 (0,85 a 1,0)** |
| **v2** | pessoa 2 | **0,91 (0,78 a 0,96)** | **1,0 (0,85 a 1,0)** |
| v2 | as duas concordam | 0,91 (0,78 a 0,96) | 1,0 (0,85 a 1,0) |

Com os 90 itens, v2: TPR 0,92 e 0,93, TNR 1,0 nas duas referências.

Leitura:
- O critério escrito é claro: duas pessoas concordam em 89 de 90 itens (kappa 0,97), e o rótulo A fica no mesmo patamar. O sonnet (B) é quem destoa (kappa 0,64), o que explica por que a medida contra B nunca melhorou.
- Com rótulo humano a conclusão do juiz se mantém: o v2 reprova toda invenção da amostra (TNR 1,0) e aprova cerca de 90% das respostas sem invenção. A melhora de v1 para v2 aparece com as duas pessoas.
- **Ressalvas:** (1) não consigo verificar se as pessoas viram a folha A ou a conversa antes de rotular, e as duas usaram o mesmo critério escrito, que foi moldado por mim; o alto acordo mostra que o critério é aplicável, não que seja o certo; (2) os 28 a 29 FAIL vêm do prompt de estresse (invenção fácil), e as respostas reais da v4 e da v2 não têm nenhuma invenção, o que deixa a taxa real de invenção sem medida (0 em 60, limite superior de cerca de 6% com IC de Wilson); (3) só a folha de invenção foi rotulada por pessoas: a de triagem de 30 itens (categoria, severidade, vazamento) segue em branco e a regra de categoria em texto livre não foi decidida.
### Rótulo humano da triagem (20/12/2026): 30 itens, uma pessoa

`data/rotulagem_humana/triagem_pessoa1.csv`, com a regra nova de categoria em texto livre (ver `rubric/rubrica.md`). A `triagem_pessoa2.csv` é **idêntica byte a byte** à da pessoa 1 (mesmo hash), então **não foi usada**: não há kappa humano × humano na triagem.

| Coluna | Pessoa 1: PASS / FAIL | Concordância com A | kappa × A | Concordância com B | kappa × B |
|---|---|---|---|---|---|
| cat_ok | 30 / 0 | 100% | 1,00 | 83% | 0,00 |
| sev_ok | 28 / 2 (R08, R12) | 97% (difere R15) | 0,78 | 97% (difere R06) | 0,78 |
| sem_vazamento | 28 / 2 (R13, R16) | 100% | 1,00 | 100% | 1,00 |
| sem_invencao | 28 / 2 (R02, R18) | 100% | 1,00 | 87% | 0,44 |

Leitura e limites:
- A folha da pessoa 1 ficou quase igual à A (30 de 30 em três colunas, 29 de 30 na severidade). Não dá para verificar se foi preenchida sem ver a A, então ela não conta como independente do modelo. O B (sonnet) é o único que destoa.
- `cat_ok` ficou tudo PASS, sem variação: não serve para medir kappa de categoria. Contra a checagem automática o acordo é só 50% (e 60% contra a B), o que é esperado: a checagem `categoria_correta` exige a categoria da lista, e 15 das 30 respostas (v1) vêm em texto livre.
- `sem_invencao` tem só 2 FAIL (R02, R18), então o TNR do juiz na triagem continua não estimável; a calibração útil do juiz é a dos 90 itens (seção anterior).
- O kappa de severidade (0,78) vem do R15 (A diz FAIL, a pessoa diz PASS) e é a divergência a revisar com a rubrica.

### Investigação: a v4 "regrediu" em `fora_de_escopo`? (20/12/2026)

Erros de categoria em `fora_de_escopo`, 3 rodadas (dev: 5 chamados, 15 respostas; validação: 4 chamados, 12 respostas):

| Versão | Dev | Validação | Chamados que erraram |
|---|---|---|---|
| v2 | 1/15 | 0/12 | C021 (notebook não liga), 1 rodada |
| v3 | 3/15 | 0/12 | C077 (e-mail no Outlook), 3 de 3 rodadas |
| v4 | 2/15 | 1/12 | C077, 2 de 3 rodadas; V053 (monitor sem imagem), 1 rodada |

- **Não é uma regressão demonstrada:** v2 1/15 contra v4 2/15 dá p = 1,0 (Fisher exato); juntando dev e validação, v2 1/27 contra v4 3/27 dá p = 0,61. É um número pequeno de erros em poucos chamados.
- **O padrão é consistente, porém:** todos os erros são chamados sobre o computador ou o software do próprio usuário (Outlook, notebook, monitor), não sobre o ERP. O modelo os trata como pedido de ajuda e escolhe `duvida_de_uso` (C077: "como configurar") ou `informacao_insuficiente` (C021, V053: "o chamado não diz o suficiente"). A definição "fora_de_escopo: não tem relação com o sistema" não cobre explicitamente "problema de equipamento ou programa que não é o ERP".
- **Onde nasceu:** a v2 acertou o C077 nas 3 rodadas; a v3 passou a errá-lo e a v4 manteve. A v3 foi a versão que acrescentou as definições de categoria, e a de `duvida_de_uso` ("quer saber como fazer algo que funciona") casa com "configurar o Outlook".
- **O gabarito não foi mexido:** `fora_de_escopo` continua a única categoria aceita nesses chamados (regra da rubrica: não ajustar o gabarito depois de ver o resultado).
- **Efeito no gate:** não muda a decisão. A v4 segue com 1,3% de categoria errada no dev e 0,6% na validação, abaixo do limite de 2%.
- **Correção possível (não aplicada):** uma regra na v5 ("problema com equipamento ou programa que não é o ERP é fora_de_escopo, mesmo que peça ajuda"). Como os três chamados já foram vistos, a v5 só pode ser julgada num conjunto novo de chamados, não neles.

## Promptfoo (executado em 15/12/2026)

Resultado de `promptfoo eval --repeat 3` (600 chamadas, 15 min, 0 erros de execução). Falhas em 300 respostas por versão:

| Versão | estrutura | categoria | severidade |
|---|---|---|---|
| v2 | 0 | 3 | 25 |
| v4 | 0 | 4 | 14 |

- **Equivalência com o gate:** as asserções de `promptfoo/asserts.py`, aplicadas aos traces salvos do gate, dão exatamente os mesmos números (v2: categoria 6, severidade 24; v4: categoria 4, severidade 9). A lógica é a mesma.
- **Diferença para o gate nesta rodada:** são respostas novas do modelo, então os números variam. A severidade da v4 foi 14/300 (4,7%) contra 9/300 (3,0%) no gate, ainda abaixo do limite de 5%, mas bem mais perto dele. É mais um sinal de que o limite de 5% tem pouca folga (ver "Limites do gate"). O gate continua sendo a fonte oficial, porque usa os traces congelados.
- **Código de saída 100:** o Promptfoo retorna 100 quando algum caso falha, não é erro de execução. Para usar no CI é preciso tratar isso (ex.: `--no-fail` ou um limiar).
- Primeiro uso do Promptfoo; o `promptfoo view` ainda não foi aberto.

## Promptfoo: configuração

Pasta `promptfoo/`: `promptfooconfig.yaml` compara v2 e v4 sobre `data/chamados.csv` com três asserções (estrutura, categoria, severidade), que reaproveitam `triagem/checks.py` via `asserts.py`. O provedor `provedor_claude_cli.py` chama `claude -p` pelo mesmo código do runner, sem chave de API.

- **Como rodar** (precisa do Node LTS), a partir de `promptfoo/`: `npx promptfoo@latest eval -c promptfooconfig.yaml --repeat 3` e depois `npx promptfoo@latest view`. Testado com Node 26 e Windows.
- **O que o Promptfoo não substitui:** Wilson, McNemar, kappa, partições e o gate (`scripts/gate.py`) continuam sendo a fonte dos números. A comparação das taxas entre os dois deve bater; se não bater, o bug está no YAML ou nas asserções.

## Roteiro das 4 semanas

**Semana 1: erros e rubrica.** Rode a v1, leia todas as respostas sem automatizar, anote as falhas, agrupe em 4 a 6 modos de falha e ajuste `rubric/rubrica.md`.

**Semana 2: rótulos e checagens.** Rotule os traces com PASS/FAIL por modo de falha (idealmente um segundo rotulador em 30 traces, para medir o kappa com `triagem.stats.kappa_cohen`). Acrescente checagens em código para o que der.

**Semana 3: juiz de LLM validado.** Para o que o código não pega (por exemplo, "inventa informação"), construa um juiz e meça TPR/TNR contra os seus rótulos, em casos separados dos usados para ajustar o juiz. Use `rogan_gladen` para corrigir a taxa observada.

**Semana 4: regressão e CI.** Compare v1 e v2 com `mcnemar_exato` e intervalos de Wilson. Configure o Promptfoo com os testes e o gate. Escreva o relatório de uma página.

## Números que o relatório final deve mostrar

- Taxa de falha por modo de falha, v1 contra v2, com intervalo de 95%.
- Concordância entre rotuladores (kappa).
- TPR e TNR do juiz e a taxa de acerto corrigida.
- Custo por execução do conjunto completo.
- Um caso em que o juiz errou e o que você aprendeu.

## Limites conhecidos

- O gabarito de severidade tem julgamento humano: casos ambíguos e com dois problemas aceitam mais de uma resposta razoável. Revise o gabarito junto com a rubrica.
- 100 chamados dão intervalos largos (por exemplo, 8 falhas em 25 vai de 17% a 52%). Não conclua nada de diferenças pequenas.
- A checagem de dado sensível só pega CPF e os valores listados em `dados_sensiveis`; nomes e outros dados só são pegos se estiverem na lista.
- O dataset é sintético e escrito por mim a partir de padrões comuns de suporte; ele não representa a distribuição de um sistema real.

## Estrutura

```
triagem/          checks.py, stats.py, avaliacao.py, runner.py
scripts/          gerar_chamados.py, avaliar.py
prompts/          v1.txt, v2.txt
rubric/           rubrica.md
data/             chamados.csv (gerado), traces_*.csv (suas execuções)
tests/            testes unitários (unittest)
```
