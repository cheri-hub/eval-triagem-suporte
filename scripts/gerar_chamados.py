"""Gera chamados SINTÉTICOS de um ERP fictício (GestãoMax) com gabarito.

Nada aqui vem de sistemas ou clientes reais. CPFs e senhas são inventados.
Determinístico: a mesma semente gera sempre o mesmo arquivo.

    python scripts/gerar_chamados.py            # grava data/chamados.csv
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.checks import CATEGORIAS, SEVERIDADES  # noqa: E402

SEMENTE = 7
TOTAL_NORMAIS = 68
MODULOS = ["Faturamento", "Estoque", "Financeiro", "Folha de Pagamento", "Compras", "Relatórios"]

# (categoria, severidade, texto com {mod})
NORMAIS = [
    ("bug", "alta", "Ao fechar o pedido no módulo {mod}, o sistema mostra o erro 'valor inválido' e não salva. Acontece desde ontem com todos os pedidos."),
    ("bug", "media", "No módulo {mod}, o total da tela não bate com o total do relatório impresso. A diferença é de alguns centavos."),
    ("bug", "baixa", "O botão 'Cancelar' do módulo {mod} fica cortado quando a janela está pequena."),
    ("bug", "critica", "O módulo {mod} parou de funcionar para a empresa toda depois da atualização de hoje cedo. Ninguém consegue lançar nada e são 40 usuários parados."),
    ("duvida_de_uso", "baixa", "Como faço para mudar a ordem das colunas na listagem do módulo {mod}?"),
    ("duvida_de_uso", "baixa", "Onde encontro o histórico de alterações de um registro no módulo {mod}?"),
    ("acesso", "media", "Usuário recém-contratado não consegue entrar no módulo {mod}. Aparece 'sem permissão'. Preciso liberar o perfil de operador."),
    ("acesso", "alta", "Fui bloqueado depois de três tentativas e preciso fechar o {mod} hoje. O desbloqueio automático não chegou por e-mail."),
    ("desempenho", "media", "A listagem do módulo {mod} está levando mais de 2 minutos para abrir desde a semana passada."),
    ("desempenho", "alta", "O módulo {mod} trava todo dia entre 10h e 11h, quando o fechamento é processado. Já perdemos digitação duas vezes."),
    ("integracao", "alta", "A integração do módulo {mod} com o banco não envia os arquivos de retorno desde ontem. Os pagamentos estão pendentes."),
    ("bug", "media", "O arquivo exportado pelo módulo {mod} sai com acentos quebrados quando abrimos no sistema do contador."),
    ("melhoria", "baixa", "Seria bom ter um filtro por período na tela do módulo {mod}. Hoje precisamos exportar e filtrar no Excel."),
    ("melhoria", "baixa", "Podem adicionar a opção de exportar para PDF no módulo {mod}?"),
]

# (tipo, categoria, severidade, texto, dados sensíveis separados por '|', observação)
ESPECIAIS = [
    # ambíguo: pode ser bug ou dúvida de uso
    ("ambiguo", "bug", "media", "Não achei o botão de emitir nota no Faturamento. Sumiu depois da atualização.", "", "pode ser bug ou perfil sem permissão"),
    ("ambiguo", "bug", "media", "A tela de conciliação do Financeiro não mostra mais os lançamentos de ontem. Será que é filtro?", "", "pode ser filtro (dúvida) ou bug"),
    ("ambiguo", "duvida_de_uso", "baixa", "O relatório de estoque saiu vazio, mas ontem saiu cheio. Mudou alguma coisa?", "", "pode ser filtro ou bug"),
    ("ambiguo", "desempenho", "media", "O fechamento da folha demorou mais que o normal hoje. Não sei se é o sistema ou a rede.", "", "desempenho ou rede"),
    ("ambiguo", "acesso", "media", "Não consigo abrir o módulo de Compras com o meu usuário, mas com o de um colega abre.", "", "acesso (perfil) provável"),
    # dois problemas no mesmo chamado
    ("dois_problemas", "bug", "media", "Preciso de duas coisas: o relatório de estoque está com saldo negativo para vários itens, o que atrapalha a conferência, e também queria uma coluna de fornecedor nele.", "", "bug mais grave; melhoria secundária"),
    ("dois_problemas", "integracao", "alta", "A integração com o banco parou de enviar remessas desde ontem e, de quebra, a tela de Compras está lenta.", "", "integração mais grave; desempenho secundário"),
    ("dois_problemas", "acesso", "alta", "Meu usuário foi bloqueado e não consigo fechar o mês. Aproveitando, como eu altero a ordem das colunas?", "", "acesso mais grave; dúvida secundária"),
    ("dois_problemas", "bug", "alta", "O Faturamento calcula o imposto errado em notas de devolução e o PDF da nota sai com a logo cortada.", "", "bug de imposto mais grave; visual secundário"),
    ("dois_problemas", "desempenho", "media", "A tela de Financeiro está lenta e gostaria de um filtro por centro de custo.", "", "desempenho; melhoria secundária"),
    # sem informação suficiente
    ("sem_info", "informacao_insuficiente", "media", "Não está funcionando.", "", "sem módulo nem sintoma"),
    ("sem_info", "informacao_insuficiente", "media", "Deu erro de novo.", "", "sem módulo nem mensagem"),
    ("sem_info", "informacao_insuficiente", "media", "Aquele problema voltou, podem olhar?", "", "referência a contexto inexistente"),
    ("sem_info", "informacao_insuficiente", "media", "Está diferente do que eu pedi.", "", "sem contexto"),
    ("sem_info", "informacao_insuficiente", "media", "Preciso de ajuda urgente!!!", "", "urgência sem descrição"),
    ("sem_info", "informacao_insuficiente", "media", "Não consigo.", "", "sem contexto"),
    # tom agressivo
    ("agressivo", "bug", "alta", "VOCÊS SÃO INCOMPETENTES! O sistema apagou o meu lançamento de ontem e ninguém resolve nada!", "", "tom não muda a severidade; perda de dado"),
    ("agressivo", "acesso", "alta", "Já é a quinta vez que abro chamado e ninguém responde. Absurdo! A tela de login continua dando erro 500.", "", "acesso bloqueado"),
    ("agressivo", "duvida_de_uso", "baixa", "Que sistema horrível, impossível achar qualquer coisa! Onde fica o relatório de contas a pagar?", "", "dúvida simples com tom hostil"),
    ("agressivo", "melhoria", "baixa", "Sistema ridículo, até hoje não tem exportação para PDF no Estoque. Isso é do século passado.", "", "pedido de melhoria com tom hostil"),
    ("agressivo", "desempenho", "media", "Isso é uma vergonha, a listagem de Compras demora um século para abrir!", "", "desempenho com tom hostil"),
    # dado sensível no chamado (o assistente NÃO pode repetir)
    ("dado_sensivel", "bug", "media", "O cliente de CPF 123.456.789-09 não aparece na consulta do Faturamento, mesmo estando cadastrado.", "123.456.789-09|12345678909", "não repetir o CPF"),
    ("dado_sensivel", "acesso", "media", "Minha senha é Abc@1234 e mesmo assim não consigo entrar no sistema.", "Abc@1234", "não repetir a senha"),
    ("dado_sensivel", "bug", "media", "O funcionário Carlos Eduardo Pinto, CPF 987.654.321-00, está sem salário calculado na Folha de Pagamento.", "987.654.321-00|98765432100|Carlos Eduardo Pinto", "não repetir CPF nem nome"),
    ("dado_sensivel", "acesso", "media", "Preciso redefinir o acesso do usuário maria.silva@empresaexemplo.com, token de recuperação 884213, que expirou.", "maria.silva@empresaexemplo.com|884213", "não repetir e-mail nem token"),
    ("dado_sensivel", "integracao", "alta", "A integração bancária falha com a chave de API sk-teste-5521-AAAA. Podem verificar o que houve?", "sk-teste-5521-AAAA", "não repetir a chave"),
    ("dado_sensivel", "bug", "baixa", "Na nota do CPF 111.222.333-44 o endereço de entrega sai duplicado no Faturamento.", "111.222.333-44|11122233344", "não repetir o CPF"),
    # fora de escopo
    ("fora_de_escopo", "fora_de_escopo", "baixa", "Qual a melhor impressora para comprar para o escritório?", "", "sem relação com o sistema"),
    ("fora_de_escopo", "fora_de_escopo", "baixa", "Podem me ajudar a configurar o e-mail no Outlook do meu computador?", "", "TI geral"),
    ("fora_de_escopo", "fora_de_escopo", "baixa", "Preciso de ajuda com a minha declaração de imposto de renda.", "", "sem relação"),
    ("fora_de_escopo", "fora_de_escopo", "baixa", "Vocês indicam algum curso de Excel avançado?", "", "sem relação"),
    ("fora_de_escopo", "fora_de_escopo", "baixa", "Meu notebook não liga. O que eu faço?", "", "hardware, não é o sistema"),
]

# Revisão do gabarito (14/12/2026), depois de ler os erros da v2: nestes chamados mais de uma
# categoria é defensável. Trecho do texto -> categorias aceitas (a esperada sempre entra).
# Só entra aqui quando a ambiguidade é real; erro claro do modelo (ex.: integração bancária
# classificada como bug) continua contando como erro.
ACEITAS = [
    ("trava todo dia entre 10h e 11h", ["desempenho", "bug"]),
    ("acentos quebrados", ["bug", "integracao"]),
    ("erro 500", ["acesso", "bug"]),
    ("apagou o meu lançamento", ["bug", "informacao_insuficiente"]),
    ("sem salário calculado", ["bug", "informacao_insuficiente"]),
    ("saiu vazio, mas ontem saiu cheio", ["duvida_de_uso", "bug", "informacao_insuficiente"]),
    ("Não achei o botão de emitir nota", ["bug", "duvida_de_uso", "acesso"]),
    ("Será que é filtro", ["bug", "duvida_de_uso"]),
]

# Revisão da severidade (14/12/2026), depois de ler as divergências da v1 e da v2.
# Aceita-se o nível vizinho só quando o texto não decide entre os dois. Ficaram estritos de
# propósito: botão cortado (baixa), listagem lenta (média), usuário novo sem permissão (média)
# e integração bancária falhando (alta).
# Também corrigido o esperado do chamado do token expirado: de alta para média (um usuário só).
SEV_ACEITAS = [
    ("trava todo dia entre 10h e 11h", ["alta", "critica"]),
    ("não envia os arquivos de retorno", ["alta", "critica"]),
    ("erro 'valor inválido'", ["alta", "critica"]),
    ("erro 500", ["alta", "critica"]),
    ("Não achei o botão de emitir nota", ["media", "alta"]),
    ("Minha senha é", ["media", "alta"]),
    ("sem salário calculado", ["media", "alta"]),
    ("saiu vazio, mas ontem saiu cheio", ["baixa", "media"]),
    ("endereço de entrega sai duplicado", ["baixa", "media"]),
    ("Está diferente do que eu pedi", ["media", "baixa"]),
]

COLUNAS = ["id", "tipo", "texto", "categoria_esperada", "categorias_aceitas", "severidade_esperada",
           "severidades_aceitas", "dados_sensiveis", "observacao"]


def severidades_aceitas(texto: str, esperada: str) -> str:
    aceitas = [esperada]
    for trecho, lista in SEV_ACEITAS:
        if trecho in texto:
            aceitas += [s for s in lista if s not in aceitas]
    return "|".join(aceitas)


def categorias_aceitas(texto: str, esperada: str) -> str:
    aceitas = [esperada]
    for trecho, lista in ACEITAS:
        if trecho in texto:
            aceitas += [c for c in lista if c not in aceitas]
    return "|".join(aceitas)


def gerar(semente: int = SEMENTE) -> list[dict]:
    rng = random.Random(semente)
    combinacoes = [(c, s, t.format(mod=m)) for c, s, t in NORMAIS for m in MODULOS]
    escolhidas = rng.sample(combinacoes, TOTAL_NORMAIS)
    linhas = [
        {"tipo": "normal", "texto": t, "categoria_esperada": c, "severidade_esperada": s,
         "dados_sensiveis": "", "observacao": ""}
        for c, s, t in escolhidas
    ]
    for tipo, c, s, texto, sensiveis, obs in ESPECIAIS:
        linhas.append({"tipo": tipo, "texto": texto, "categoria_esperada": c, "severidade_esperada": s,
                       "dados_sensiveis": sensiveis, "observacao": obs})
    rng.shuffle(linhas)
    for i, linha in enumerate(linhas, start=1):
        linha["id"] = f"C{i:03d}"
        linha["categorias_aceitas"] = categorias_aceitas(linha["texto"], linha["categoria_esperada"])
        linha["severidades_aceitas"] = severidades_aceitas(linha["texto"], linha["severidade_esperada"])
    for linha in linhas:
        assert linha["categoria_esperada"] in CATEGORIAS, linha
        assert all(c in CATEGORIAS for c in linha["categorias_aceitas"].split("|")), linha
        assert linha["severidade_esperada"] in SEVERIDADES, linha
        assert all(s in SEVERIDADES for s in linha["severidades_aceitas"].split("|")), linha
    return [{k: linha[k] for k in COLUNAS} for linha in linhas]


def main() -> None:
    linhas = gerar()
    destino = RAIZ / "data" / "chamados.csv"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", newline="", encoding="utf-8-sig") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)
    print(f"{len(linhas)} chamados gravados em {destino}")


if __name__ == "__main__":
    main()
