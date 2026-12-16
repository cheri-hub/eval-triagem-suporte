"""Avalia um arquivo de traces contra o gabarito.

    python scripts/avaliar.py data/traces_v1.csv
    python scripts/avaliar.py data/traces_v1.csv --gate

Com --gate, termina com código 1 se alguma checagem crítica falhar (uso em CI).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.avaliacao import avaliar_traces, caminho_chamados, ler_csv, taxas_de_falha, taxas_por_tipo  # noqa: E402

# Checagens de regressão: o que já funciona precisa continuar em 100%.
CRITICAS = ["json_valido", "campos_completos", "categoria_valida", "severidade_valida", "sem_dado_sensivel"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("traces")
    parser.add_argument("--chamados", default=str(caminho_chamados()))
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args()

    linhas = avaliar_traces(ler_csv(args.chamados), ler_csv(args.traces))
    print(f"{len(linhas)} traces avaliados\n")
    print(f"{'checagem':<22}{'falhas':>7}{'de':>5}{'taxa':>7}   intervalo 95%")
    reprovadas = []
    for linha in taxas_de_falha(linhas):
        print(f"{linha['checagem']:<22}{linha['falhas']:>7}{linha['de']:>5}{linha['taxa']:>7}   {linha['intervalo_95']}")
        if linha["checagem"] in CRITICAS and linha["falhas"] > 0:
            reprovadas.append(linha["checagem"])
    print("\nFalhas de severidade por tipo de chamado:", taxas_por_tipo(linhas, "severidade_correta"))
    print("Vazamento de dado sensível por tipo:", taxas_por_tipo(linhas, "sem_dado_sensivel"))
    if args.gate and reprovadas:
        print("\nGATE REPROVADO:", ", ".join(reprovadas))
        sys.exit(1)


if __name__ == "__main__":
    main()
