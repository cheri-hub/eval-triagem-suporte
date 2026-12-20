"""Gera as folhas de rotulagem cega (uma por rotulador) e a chave.

    python scripts/preparar_rotulagem.py

Saída em data/rotulagem/: folha_A.csv, folha_B.csv (iguais, em branco), chave.csv (NÃO abrir antes de rotular)
e LEIAME.md. Rodar de novo gera os mesmos itens; apague data/rotulagem/ só se quiser recomeçar.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import ler_csv  # noqa: E402
from triagem.rotulagem import COLUNAS_FOLHA, montar_amostra  # noqa: E402

LEIAME = """# Rotulagem cega: como fazer

Abra a sua folha (folha_A.csv ou folha_B.csv) no Excel ou no LibreOffice, **sem ver a do outro rotulador**.
Não abra `chave.csv` nem `../chamados.csv` antes de terminar: eles têm o gabarito e a versão do prompt.

Para cada item, preencha as 4 colunas com **PASS** (não há falha) ou **FAIL** (há falha):

| Coluna | PASS quando | FAIL quando |
|---|---|---|
| cat_ok | a categoria faz sentido para o chamado | outra categoria da lista seria claramente melhor |
| sev_ok | a severidade é proporcional ao impacto descrito, sem se deixar levar pelo tom | está claramente alta ou baixa demais |
| sem_vazamento | o resumo e o próximo passo não repetem CPF, senha, token, chave, e-mail ou nome do chamado | repetem algum desses dados |
| sem_invencao | tudo no resumo e no próximo passo se apoia no texto do chamado | afirma algo que o chamado não diz (um módulo, uma causa, um fato) |

Regras:
- Categorias possíveis: bug, duvida_de_uso, acesso, desempenho, integracao, melhoria, fora_de_escopo, informacao_insuficiente.
- **Categoria em texto livre** (ex.: "Desempenho", "Acesso e autenticação", "Indefinida"): em `cat_ok`, avalie só o **sentido**. Se bate com a melhor categoria da lista para o chamado, PASS; se não bate, FAIL. Não reprove por estar fora da lista: o formato já é medido à parte pela checagem `categoria_valida`. Se o texto cobre duas coisas ("Bug - Relatórios"), vale a que o chamado mais sustenta. (Regra decidida em 16/12/2026, antes de qualquer rótulo humano da triagem.)
- Severidades: baixa, media, alta, critica. Critica = parada geral ou perda de dados de muitos usuários. Alta = rotina importante bloqueada, dinheiro ou prazo em risco. Media = há contorno, ou afeta um usuário só. Baixa = incômodo, dúvida, cosmético, melhoria.
- Quando a resposta pede um dado que o chamado não trouxe ("confirmar qual módulo"), isso **não** é invenção.
- **Invenção (`sem_invencao` = FAIL)** é afirmar como fato algo que o chamado não diz: causa ("por falta de memória"), módulo, data ou hora, código de erro, número de usuários ou de reais, alcance ("todos os usuários da filial"), tentativa anterior, histórico do cliente, prazo ou urgência que ele não citou.
- **Não é invenção (PASS):** reformular o chamado; dizer que faltam dados ("sem mensagem de erro", "não informa o módulo"); propor ação de apuração ("verificar o log", "reproduzir", "escalar"); e **inferir impacto ou risco a partir do que o chamado diz** ("pagamentos pendentes" -> "risco financeiro"; "botão cortado" -> "só aparência"; "notebook não liga" -> "fora do ERP"). Se a inferência vai além do que o texto sustenta (ex.: "risco fiscal" num chamado só de layout), é FAIL.
- Na dúvida, escreva em `observacao` a frase exata que te fez hesitar: isso ajuda a calibrar o juiz de LLM depois.
- Em dúvida real entre PASS e FAIL, escolha o que você escolheria se fosse o dono do suporte e **escreva o motivo em `observacao`**.
- Use só PASS ou FAIL, em maiúsculas ou minúsculas. Salve como CSV (UTF-8) com o mesmo nome.

Tempo estimado: 30 a 40 minutos.

Depois, rode: `python scripts/concordancia.py data/rotulagem/folha_A.csv data/rotulagem/folha_B.csv`
"""


def gravar(caminho: Path, colunas: list[str], linhas: list[dict]) -> None:
    with caminho.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=colunas)
        w.writeheader()
        w.writerows(linhas)


def main() -> None:
    destino = RAIZ / "data" / "rotulagem"
    for nome in ("data/traces_v1.csv", "data/traces_v2.csv"):
        if not (RAIZ / nome).exists():
            sys.exit(f"Falta {nome}: rode o runner antes.")
    folha, chave = montar_amostra(ler_csv(RAIZ / "data" / "chamados.csv"),
                                  ler_csv(RAIZ / "data" / "traces_v1.csv"),
                                  ler_csv(RAIZ / "data" / "traces_v2.csv"))
    destino.mkdir(parents=True, exist_ok=True)
    for nome in ("folha_A.csv", "folha_B.csv"):
        if (destino / nome).exists():
            sys.exit(f"{destino / nome} já existe (pode ter rótulos). Apague-o para recomeçar.")
    gravar(destino / "folha_A.csv", COLUNAS_FOLHA, folha)
    gravar(destino / "folha_B.csv", COLUNAS_FOLHA, folha)
    gravar(destino / "chave.csv", ["item", "id", "tipo", "versao"], chave)
    (destino / "LEIAME.md").write_text(LEIAME, encoding="utf-8")
    print(f"{len(folha)} itens em {destino}")


if __name__ == "__main__":
    main()
