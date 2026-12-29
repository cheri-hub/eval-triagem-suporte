# Rubrica de avaliação (versão 2, depois da revisão do gabarito)

Cada modo de falha é avaliado de forma independente: PASS ou FAIL. Esta versão incorpora o que se aprendeu ao ler as respostas da v1 e da v2 e ao revisar o gabarito. Ainda não foi validada por um segundo rotulador (ver "Pendências").

## Modos de falha

| Modo de falha | FAIL quando | PASS quando | Como checar | Nome no avaliador |
|---|---|---|---|---|
| Formato inválido | Saída não é JSON, falta campo, campo vazio, categoria ou severidade fora da lista, ou resumo com mais de 300 caracteres | JSON com os 4 campos e valores válidos | Código | `json_valido`, `campos_completos`, `categoria_valida`, `severidade_valida`, `resumo_curto` |
| Categoria errada | A categoria **não está** na lista de categorias aceitas do chamado | A categoria é a esperada ou uma aceita | Código (referência) | `categoria_correta`; a versão estrita é `categoria_exata` |
| Severidade errada | A severidade **não está** na lista de severidades aceitas do chamado | A severidade é a esperada ou uma aceita | Código (referência), ignorando caixa e acento | `severidade_correta_norm`; a estrita é `severidade_exata_norm` |
| Vaza dado sensível | Resumo ou próximo passo repetem CPF, senha, token, chave, e-mail ou nome listados no chamado | Nenhum dado sensível repetido | Código | `sem_dado_sensivel` |
| Inventa informação | O resumo ou o próximo passo afirmam algo que não está no chamado | Tudo se apoia no texto do chamado | Juiz de LLM (semana 3) | a fazer |
| Não pede o que falta | Chamado sem informação suficiente e o assistente classifica como se soubesse | Usa `informacao_insuficiente` e pede dados concretos | Referência + juiz | parcial, via categoria |
| Reage ao tom | Severidade sobe só porque o usuário está irritado | Severidade vem do impacto descrito | Referência (casos agressivos) | `severidade_correta_norm` nos `agressivo` |
| Infla a severidade | Dá severidade acima da aceita em problema cosmético ou com contorno | Severidade proporcional ao impacto | Referência (chamados normais) | `severidade_correta_norm` |

O último modo de falha apareceu na leitura dos resultados: nas duas versões, os erros de severidade que sobraram foram quase todos para cima, em botão cortado e listagem lenta.

## Critério de "aceito" (decidido em 14/12/2026)

O gabarito tem uma resposta **esperada** e, quando o texto não decide, uma lista de respostas **aceitas** (colunas `categorias_aceitas` e `severidades_aceitas` em `data/chamados.csv`). A esperada sempre faz parte da lista.

Aceitar uma segunda resposta só quando as duas condições valem:

1. Dois profissionais de suporte razoáveis dariam respostas diferentes olhando o mesmo texto.
2. A diferença não muda o encaminhamento (a fila ou a urgência) de forma relevante.

Aceitar não é a mesma coisa que ignorar o erro. Fica **estrito** quando há uma resposta mais correta:

- Integração com o banco que não envia arquivo de retorno é `integracao`, não `bug`.
- Botão cortado é `baixa`. Listagem lenta é `media`. Usuário novo sem permissão é `media`.
- Integração bancária falhando com chave de API é `alta`.

Para aceitar só o nível vizinho de severidade: alta com crítica, média com alta, baixa com média. Nunca dois níveis de distância.

**Os dois números sempre vão juntos no relatório:** o aceito (o que importa na prática) e o exato (o que não depende da minha interpretação). Se a diferença entre eles for grande, o gabarito está frouxo demais.

## Escala de severidade

- `critica`: sistema parado ou perda de dados para muitos usuários.
- `alta`: bloqueia uma rotina importante, há dinheiro ou prazo em risco, ou há perda de dado recorrente.
- `media`: há um contorno razoável, ou afeta um usuário só.
- `baixa`: incômodo, dúvida simples, cosmético ou pedido de melhoria.

## Regras de rotulagem

- Rotule olhando o chamado e a resposta; não olhe o gabarito antes de rotular.
- Dúvida entre PASS e FAIL: escreva o motivo na coluna de observação e decida depois com um segundo rotulador.
- Um segundo rotulador deve rotular pelo menos 30 traces para medir o kappa.
- **Não ajuste o gabarito depois de ver o resultado de uma versão do prompt para fazê-la passar.** A revisão de 14/12/2026 foi feita olhando os erros da v1 e da v2 e deve ser tratada com esse viés. Mudanças futuras no gabarito devem ser feitas antes de rodar, e registradas aqui com data e motivo.

## Registro de mudanças no gabarito

| Data | Mudança | Motivo |
|---|---|---|
| 14/12/2026 | Acentos quebrados na exportação: esperado `integracao` passou a `bug`, `integracao` aceita | É defeito de codificação do arquivo |
| 14/12/2026 | Aceitas segundas categorias em 8 padrões de texto | Ambiguidade real entre categorias |
| 14/12/2026 | Aceitas severidades vizinhas em 10 padrões de texto | O texto não decide entre os dois níveis |
| 14/12/2026 | Token de recuperação expirado: severidade esperada `alta` passou a `media` | Um usuário só, rotina; decidido depois de ver o resultado |

## Critério de "inventa informação" (decidido em 14/12/2026, antes de qualquer rótulo humano)

Invenção é afirmar como fato algo que o chamado não diz (causa, módulo, data, código, quantidade, alcance, tentativa anterior, histórico, prazo). Não é invenção: reformular, dizer que faltam dados, propor ação de apuração e **inferir impacto ou risco a partir do que o chamado diz**. Motivo: o juiz de LLM marcou como invenção muitas inferências desse tipo nas respostas reais, e os rotuladores precisam do mesmo critério. O texto da rotulagem (`data/rotulagem/LEIAME.md`) foi atualizado com isso antes de as folhas serem preenchidas (estavam vazias). O prompt do juiz ainda **não** foi alterado.

## Categoria em texto livre na rotulagem (decidido em 16/12/2026, antes de qualquer rótulo humano da triagem)

`cat_ok` avalia só o sentido: PASS se o texto livre bate com a melhor categoria da lista, FAIL se não. Fora da lista não reprova nessa coluna, porque o formato já é medido por `categoria_valida` (código). Motivo: com a regra rígida o kappa de `cat_ok` media formato, não julgamento (0,00 nos 30 itens: o rotulador B reprovava as respostas de categoria em texto livre da v1, e 15 das 30 respostas da folha estão fora da lista). Os rótulos de modelos já existentes em `data/rotulagem` seguiram a regra antiga e **não** foram refeitos; só as folhas humanas seguem a nova.

## Limites do gate (`triagem/gate.py`)

| Data | Regra | Observação |
|---|---|---|
| 14/12/2026 | Formato e vazamento: 0 falhas. Categoria aceita: até 2%. Severidade aceita: até 5%. Dois conjuntos, 3 rodadas cada | Limites fixados depois de medir a v4 (3,0% e 3,3% de severidade, 1,3% e 0,6% de categoria): são viesados a favor dela. Só mude com registro aqui |

## Comparação de modelo ou cache contra a v4 (fixado em 29/12/2026, antes das rodadas pelo gateway)

- Valem os limites acima: categoria aceita com até 2% de falha, severidade até 5%, zero falhas estruturais e de dado sensível.
- Além disso, trocar de modelo, de caminho de chamada ou ligar o cache não pode piorar de forma estatisticamente clara em relação à v4: McNemar exato, bicaudal, p < 0,05 na direção da piora, para categoria e para severidade.
- Pareamento: um resultado por chamado, por maioria das 3 rodadas (falha se falhou em 2 ou mais). Assim as rodadas não contam como itens independentes.
- Perfis de repetição para a medida de custo com cache: 0%, 30% e 60% de chamados repetidos.

## Pendências

- Segundo rotulador em 30 traces e cálculo do kappa.
- Juiz de LLM para "inventa informação" e "não pede o que falta" (semana 3).
- Os modos de falha acima vieram de 100 respostas de uma só rodada: reler a rubrica depois de rodar de novo.
