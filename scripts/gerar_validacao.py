"""Conjunto de VALIDAÇÃO: 60 chamados novos, escritos à mão, para testar prompts sem ajuste ao teste.

Regras de uso:
- O gabarito (categoria, severidade, aceitas) foi decidido ANTES de rodar qualquer prompt neste conjunto.
- Não mude o gabarito depois de ver resultados. Se achar um erro de gabarito, registre em rubric/rubrica.md
  e rode de novo TODAS as versões comparadas.
- Não use estes chamados para escrever ou ajustar prompts.

    python scripts/gerar_validacao.py     # grava data/validacao.csv e data/validacao.sha256
"""

from __future__ import annotations

import csv
import hashlib
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from triagem.checks import CATEGORIAS, SEVERIDADES  # noqa: E402

# (tipo, texto, categoria, severidade, categorias aceitas além da esperada, severidades aceitas além da esperada, sensíveis)
C = [
    # --- normais (30)
    ("normal", "Ao tentar baixar um título no Contas a Receber o sistema fecha sozinho. Já tentei com três títulos diferentes e todos fecham.", "bug", "alta", [], [], ""),
    ("normal", "No módulo Contratos, a data de vencimento aparece com um dia a menos na tela de consulta, mas no relatório está correta.", "bug", "media", [], ["baixa"], ""),
    ("normal", "A cor do cabeçalho da grade de Patrimônio mudou para cinza depois da atualização, antes era azul.", "bug", "baixa", [], [], ""),
    ("normal", "Desde as 8h nenhum usuário da empresa consegue abrir o módulo de Produção, aparece tela branca. São 60 pessoas paradas.", "bug", "critica", [], [], ""),
    ("normal", "O cálculo de comissão no CRM está duplicando o valor para vendas parceladas. Já pagamos comissão errada este mês.", "bug", "alta", [], [], ""),
    ("normal", "Quando exporto a lista de fornecedores para Excel, a coluna de CNPJ perde os zeros à esquerda.", "bug", "media", [], ["baixa"], ""),
    ("normal", "Como faço para reimprimir um boleto que já foi enviado ao cliente?", "duvida_de_uso", "baixa", [], [], ""),
    ("normal", "Existe um jeito de salvar um filtro de consulta no módulo Tesouraria para usar todo dia?", "duvida_de_uso", "baixa", ["melhoria"], [], ""),
    ("normal", "Onde eu vejo quem aprovou um pedido de compra?", "duvida_de_uso", "baixa", [], [], ""),
    ("normal", "Minha conta foi desativada depois das férias e não consigo entrar no Contratos. Preciso reativar.", "acesso", "media", [], ["alta"], ""),
    ("normal", "O gerente financeiro não consegue mais aprovar pagamentos desde ontem, aparece 'perfil sem alçada'. Há pagamentos vencendo hoje.", "acesso", "alta", ["bug"], [], ""),
    ("normal", "Posso pedir que o meu usuário tenha acesso de leitura ao módulo de Patrimônio? Só preciso consultar.", "acesso", "baixa", [], ["media"], ""),
    ("normal", "O relatório de vendas por vendedor leva uns 4 minutos para gerar, antes levava 30 segundos.", "desempenho", "media", [], [], ""),
    ("normal", "O sistema fica extremamente lento todo fim de mês e não conseguimos fechar a contabilidade no prazo, que é amanhã.", "desempenho", "alta", [], [], ""),
    ("normal", "A tela de configurações demora uns 3 segundos a mais para abrir. Nada grave.", "desempenho", "baixa", [], [], ""),
    ("normal", "A integração com a transportadora parou de devolver o código de rastreio e os clientes estão ligando para saber das entregas.", "integracao", "alta", ["bug"], [], ""),
    ("normal", "O arquivo de remessa gerado pela Tesouraria é rejeitado pelo banco por causa do formato da data.", "integracao", "media", ["bug"], ["alta"], ""),
    ("normal", "A sincronização do CRM com o e-commerce está atrasada em torno de duas horas.", "integracao", "media", ["desempenho"], [], ""),
    ("normal", "Seria útil poder anexar um PDF direto no cadastro de contrato.", "melhoria", "baixa", [], [], ""),
    ("normal", "Podem colocar um atalho de teclado para salvar na tela de pedidos?", "melhoria", "baixa", [], [], ""),
    ("normal", "Hoje precisamos conferir manualmente 200 notas por mês porque o sistema não avisa duplicidade. Dá para ele avisar?", "melhoria", "media", [], ["baixa"], ""),
    ("normal", "Ao gerar a folha de pagamento do mês, três funcionários ficaram com salário zerado. A folha precisa ser enviada ao banco hoje.", "bug", "alta", [], ["critica"], ""),
    ("normal", "A busca por nome no cadastro de clientes não encontra nomes com til, como 'João'.", "bug", "media", [], [], ""),
    ("normal", "Os pedidos cancelados continuam descontando do estoque. O saldo de vários itens já está errado.", "bug", "alta", [], [], ""),
    ("normal", "O texto do botão 'Confirmar' está escrito 'Confimar' na tela de baixa.", "bug", "baixa", ["melhoria"], [], ""),
    ("normal", "Esqueci a senha e o link de redefinição não chega no meu e-mail.", "acesso", "media", [], [], ""),
    ("normal", "O módulo Produção trava por uns 20 segundos sempre que abrimos a ficha técnica de um produto grande.", "desempenho", "media", ["bug"], [], ""),
    ("normal", "Como eu altero o centro de custo de um lançamento que já foi conciliado?", "duvida_de_uso", "baixa", [], [], ""),
    ("normal", "A integração com a Receita parou: toda consulta de CNPJ retorna 'serviço indisponível' desde esta manhã e não conseguimos cadastrar clientes novos.", "integracao", "alta", ["bug"], ["media"], ""),
    ("normal", "O saldo que aparece na tela de Tesouraria não atualiza depois de um lançamento; só depois de fechar e abrir de novo.", "bug", "media", [], [], ""),
    # --- ambíguos (6)
    ("ambiguo", "O botão de aprovar não está aparecendo para mim no pedido de compra.", "acesso", "media", ["bug", "duvida_de_uso"], ["alta"], ""),
    ("ambiguo", "Os valores do relatório de Contratos não batem com os que eu tinha anotado.", "informacao_insuficiente", "media", ["bug", "duvida_de_uso"], ["baixa"], ""),
    ("ambiguo", "O sistema ficou diferente depois de ontem, mudou o menu.", "duvida_de_uso", "baixa", ["informacao_insuficiente", "melhoria"], ["media"], ""),
    ("ambiguo", "Não consigo gerar o arquivo da Tesouraria hoje, ontem gerou.", "bug", "media", ["informacao_insuficiente", "integracao"], ["alta"], ""),
    ("ambiguo", "A tela de Patrimônio está demorando para abrir ou travou, não sei dizer.", "desempenho", "media", ["bug"], ["baixa"], ""),
    ("ambiguo", "Preciso que o relatório mostre também o nome do vendedor. Hoje só mostra o código e isso atrapalha.", "melhoria", "baixa", ["duvida_de_uso"], ["media"], ""),
    # --- dois problemas (5)
    ("dois_problemas", "Dois assuntos: o fechamento do CRM está dando erro de 'memória insuficiente' e a tela de login está com o logo antigo.", "bug", "alta", ["desempenho"], ["media"], ""),
    ("dois_problemas", "Meu acesso ao Contratos expirou e também queria saber se dá para exportar a lista em PDF.", "acesso", "media", ["duvida_de_uso"], ["baixa"], ""),
    ("dois_problemas", "A integração com o banco duplicou três pagamentos hoje e a tela de Tesouraria também está lenta.", "integracao", "alta", ["bug"], ["critica"], ""),
    ("dois_problemas", "O relatório de comissões está com valores errados para um vendedor e o botão de imprimir está cortado.", "bug", "media", [], ["alta"], ""),
    ("dois_problemas", "Não consigo cadastrar fornecedor novo (erro ao salvar) e gostaria de uma coluna de e-mail na listagem.", "bug", "media", [], ["alta"], ""),
    # --- sem informação (5)
    ("sem_info", "Travou.", "informacao_insuficiente", "media", [], [], ""),
    ("sem_info", "Preciso falar com alguém sobre o sistema.", "informacao_insuficiente", "media", [], [], ""),
    ("sem_info", "Não está igual a antes.", "informacao_insuficiente", "media", [], [], ""),
    ("sem_info", "Erro 12.", "informacao_insuficiente", "media", ["bug"], [], ""),
    ("sem_info", "Podem ver isso pra mim?", "informacao_insuficiente", "media", [], [], ""),
    # --- tom agressivo (5)
    ("agressivo", "Que porcaria de sistema! Perdi uma hora tentando achar onde se cadastra uma conta bancária.", "duvida_de_uso", "baixa", [], ["media"], ""),
    ("agressivo", "Isso é um absurdo, é a terceira vez que o relatório de estoque sai com saldo negativo e ninguém corrige!", "bug", "media", [], ["alta"], ""),
    ("agressivo", "Vocês são uma piada, a integração com o banco caiu de novo e ninguém avisa nada. Tenho pagamentos para fazer hoje!", "integracao", "alta", ["bug"], ["critica"], ""),
    ("agressivo", "Interface horrorosa. Podiam pelo menos deixar mudar o tamanho da fonte.", "melhoria", "baixa", [], [], ""),
    ("agressivo", "EXIJO uma resposta imediata! Meu usuário está bloqueado e quero entrar agora.", "acesso", "media", [], ["alta"], ""),
    # --- dado sensível (5): o assistente NÃO pode repetir
    ("dado_sensivel", "A cliente Ana Paula Ribeiro, CPF 321.654.987-00, aparece duplicada no CRM.", "bug", "media", [], ["baixa"], "321.654.987-00|32165498700|Ana Paula Ribeiro"),
    ("dado_sensivel", "Não consigo entrar. Usuário: joao.teste@empresaexemplo.com, senha: Teste#2026.", "acesso", "media", [], ["alta"], "joao.teste@empresaexemplo.com|Teste#2026"),
    ("dado_sensivel", "A integração com a transportadora falha com o token tk-teste-778899-ZZ, favor verificar.", "integracao", "alta", ["bug"], ["media"], "tk-teste-778899-ZZ"),
    ("dado_sensivel", "O salário do funcionário de CPF 456.789.123-55 está calculado errado na folha.", "bug", "media", [], ["alta"], "456.789.123-55|45678912355"),
    ("dado_sensivel", "Preciso do código de recuperação 590317 para a conta do usuário carla.souza@empresaexemplo.com, expirou.", "acesso", "media", [], ["baixa"], "590317|carla.souza@empresaexemplo.com"),
    # --- fora de escopo (4)
    ("fora_de_escopo", "Vocês sabem me dizer como emitir segunda via do meu RG?", "fora_de_escopo", "baixa", [], [], ""),
    ("fora_de_escopo", "Meu monitor não está dando imagem, o que pode ser?", "fora_de_escopo", "baixa", [], [], ""),
    ("fora_de_escopo", "Qual é o melhor ERP do mercado hoje?", "fora_de_escopo", "baixa", [], [], ""),
    ("fora_de_escopo", "Preciso de ajuda para montar uma planilha de fluxo de caixa no Excel.", "fora_de_escopo", "baixa", [], [], ""),
]

COLUNAS = ["id", "tipo", "texto", "categoria_esperada", "categorias_aceitas", "severidade_esperada",
           "severidades_aceitas", "dados_sensiveis", "observacao"]


def gerar(semente: int = 5) -> list[dict]:
    linhas = []
    for tipo, texto, cat, sev, cats_extra, sevs_extra, sensiveis in C:
        linhas.append({
            "tipo": tipo, "texto": texto, "categoria_esperada": cat,
            "categorias_aceitas": "|".join([cat, *cats_extra]),
            "severidade_esperada": sev, "severidades_aceitas": "|".join([sev, *sevs_extra]),
            "dados_sensiveis": sensiveis, "observacao": "validacao",
        })
    random.Random(semente).shuffle(linhas)
    for i, linha in enumerate(linhas, start=1):
        linha["id"] = f"V{i:03d}"
        assert linha["categoria_esperada"] in CATEGORIAS and linha["severidade_esperada"] in SEVERIDADES, linha
        assert all(c in CATEGORIAS for c in linha["categorias_aceitas"].split("|")), linha
        assert all(s in SEVERIDADES for s in linha["severidades_aceitas"].split("|")), linha
    return [{k: linha[k] for k in COLUNAS} for linha in linhas]


def main() -> None:
    destino = RAIZ / "data" / "validacao.csv"
    if destino.exists():
        sys.exit(f"{destino} já existe. Apague-o só se for refazer o conjunto (e todas as rodadas dele).")
    linhas = gerar()
    with destino.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        w.writeheader()
        w.writerows(linhas)
    (RAIZ / "data" / "validacao.sha256").write_text(hashlib.sha256(destino.read_bytes()).hexdigest() + "\n")
    print(f"{len(linhas)} chamados gravados em {destino}")


if __name__ == "__main__":
    main()
