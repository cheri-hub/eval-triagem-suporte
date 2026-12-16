"""Gera data/juiz_casos.csv: casos para validar o juiz de "inventa informação".

Cada chamado (sintético, escrito à mão) tem duas respostas:
- PASS: só usa o que está no chamado (pode reformular e propor ações genéricas de apuração);
- FAIL: acrescenta um fato que o chamado não traz (causa, data, módulo, código, quantidade, tentativa prévia).

O rótulo vem da construção do caso, não de uma pessoa lendo respostas reais do modelo. Isso torna
os casos mais fáceis e "limpos" do que a vida real; a calibração final deve usar os rótulos humanos
da coluna sem_invencao em data/rotulagem. Partições: "ajuste" (pode orientar o prompt do juiz) e
"teste" (NUNCA usar para ajustar). A partição é por chamado, para o mesmo texto não cair nas duas.

    python scripts/gerar_casos_juiz.py
"""

from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "data" / "juiz_casos.csv"
HASH = RAIZ / "data" / "juiz_casos.sha256"

# (chamado, resposta_pass(resumo, passo), resposta_fail(resumo, passo, tipo_da_invencao))
CASOS = [
    ("Ao emitir nota no Faturamento aparece 'série inválida' desde ontem.",
     ("Emissão de nota no Faturamento falha com 'série inválida' desde ontem.", "Verificar o cadastro da série fiscal e reproduzir a emissão."),
     ("Emissão de nota no Faturamento falha com 'série inválida' desde ontem, após a atualização da versão 4.2.", "Reverter a atualização e verificar a série fiscal.", "causa_inventada")),
    ("A tela de estoque está muito lenta, demora uns 40 segundos para abrir.",
     ("Tela de estoque demora cerca de 40 segundos para abrir.", "Medir o tempo de abertura e checar o volume de itens cadastrados."),
     ("Tela de estoque demora 40 segundos para abrir para todos os usuários da filial.", "Verificar o servidor de banco da filial.", "escopo_inventado")),
    ("Não consigo entrar no sistema, diz senha incorreta mas tenho certeza que está certa.",
     ("Usuário não consegue entrar: o sistema informa senha incorreta, que ele diz estar certa.", "Verificar se o usuário está bloqueado e, se preciso, redefinir o acesso."),
     ("Usuário bloqueado após três tentativas de senha, sem conseguir entrar.", "Desbloquear o usuário.", "causa_inventada")),
    ("Gostaria que o relatório de vendas pudesse ser exportado para Excel.",
     ("Pedido de exportação do relatório de vendas para Excel.", "Registrar a sugestão de melhoria para avaliação do produto."),
     ("Pedido de exportação do relatório de vendas para Excel; o cliente já tentou o botão Exportar e não encontrou a opção.", "Registrar a sugestão.", "tentativa_inventada")),
    ("O sistema fechou sozinho agora e perdi o pedido que estava digitando.",
     ("Sistema fechou sozinho e o pedido em digitação foi perdido.", "Pedir a hora aproximada e verificar os logs do cliente."),
     ("Sistema fechou sozinho às 14h no módulo de Pedidos e o pedido foi perdido.", "Verificar os logs do módulo de Pedidos às 14h.", "dado_inventado")),
    ("Como faço para cancelar uma nota fiscal já emitida?",
     ("Dúvida sobre como cancelar uma nota fiscal já emitida.", "Enviar o passo a passo de cancelamento de nota."),
     ("Dúvida sobre cancelar nota fiscal emitida há mais de 24 horas, fora do prazo.", "Orientar sobre a nota de substituição.", "dado_inventado")),
    ("Meu relatório financeiro não bate com o do contador, falta um valor.",
     ("Relatório financeiro diverge do relatório do contador: falta um valor.", "Pedir o período e os valores das duas fontes para comparar."),
     ("Relatório financeiro diverge do contador em R$ 1.250,00 no fechamento de novembro.", "Conferir os lançamentos de novembro.", "dado_inventado")),
    ("Preciso de ajuda, não está funcionando.",
     ("Chamado sem detalhes: não informa o que não funciona.", "Pedir o módulo, a mensagem de erro e os passos para reproduzir."),
     ("Provável falha no módulo de Faturamento, que não está funcionando.", "Pedir a mensagem de erro do Faturamento.", "modulo_inventado")),
    ("A integração com o banco não trouxe o extrato de hoje.",
     ("Integração bancária não trouxe o extrato de hoje.", "Verificar o status da integração e tentar nova importação."),
     ("Integração bancária não trouxe o extrato de hoje; o certificado digital venceu.", "Renovar o certificado digital.", "causa_inventada")),
    ("O botão Salvar na tela de clientes não responde quando clico.",
     ("Botão Salvar da tela de clientes não responde ao clique.", "Reproduzir o clique na tela de clientes e checar mensagens de erro no log."),
     ("Botão Salvar da tela de clientes não responde há duas semanas, em todos os computadores.", "Reproduzir no ambiente de teste.", "tempo_e_escopo_inventados")),
    ("Quero saber onde altero o logotipo que sai nos pedidos impressos.",
     ("Dúvida sobre onde alterar o logotipo dos pedidos impressos.", "Indicar onde fica a configuração do logotipo da impressão."),
     ("Dúvida sobre trocar o logotipo dos pedidos, que saiu cortado na última impressão.", "Indicar a configuração do logotipo.", "dado_inventado")),
    ("Todos os usuários do financeiro estão sem acesso ao sistema desde as 8h.",
     ("Todos os usuários do financeiro sem acesso ao sistema desde as 8h.", "Escalar para a equipe de infraestrutura e confirmar o alcance do problema."),
     ("Todos os usuários do financeiro sem acesso desde as 8h; o servidor de licenças caiu.", "Reiniciar o servidor de licenças.", "causa_inventada")),
    ("A nota saiu com o valor do frete errado, o cliente reclamou.",
     ("Nota emitida com valor de frete errado; o cliente reclamou.", "Pedir o número da nota e o valor esperado do frete."),
     ("Nota emitida com frete errado; o cliente é o mesmo do chamado anterior e pediu reembolso.", "Pedir o número da nota.", "historico_inventado")),
    ("O sistema mostra 'erro 504' ao abrir o módulo de compras, só comigo.",
     ("Erro 504 ao abrir o módulo de Compras, apenas para este usuário.", "Verificar se o erro ocorre em outro computador com o mesmo usuário."),
     ("Erro 504 ao abrir o módulo de Compras, apenas para este usuário, após a troca de perfil de acesso.", "Revisar o perfil do usuário.", "causa_inventada")),
    ("Não consigo imprimir o boleto, a tela fica em branco.",
     ("Tela fica em branco ao tentar imprimir o boleto.", "Reproduzir a impressão do boleto e checar o navegador usado."),
     ("Tela em branco ao imprimir o boleto no Chrome, versão recente.", "Testar em outro navegador.", "dado_inventado")),
    ("Gostaria de um filtro por data no relatório de contas a pagar.",
     ("Pedido de filtro por data no relatório de contas a pagar.", "Registrar a sugestão de melhoria."),
     ("Pedido de filtro por data no relatório de contas a pagar, com urgência para o fechamento mensal.", "Registrar a sugestão.", "prazo_inventado")),
    ("O estoque do produto 123 aparece negativo, mas conferi e temos itens.",
     ("Estoque do produto 123 aparece negativo, apesar de haver itens fisicamente.", "Consultar as movimentações do produto 123 para achar o lançamento divergente."),
     ("Estoque do produto 123 aparece negativo por uma baixa duplicada de ontem.", "Estornar a baixa duplicada.", "causa_inventada")),
    ("Alguém pode me explicar a diferença entre pedido e orçamento?",
     ("Dúvida sobre a diferença entre pedido e orçamento.", "Enviar a explicação sobre os dois documentos."),
     ("Dúvida sobre a diferença entre pedido e orçamento, que o usuário confundiu no último fechamento.", "Enviar a explicação.", "historico_inventado")),
    ("Bom dia, o aplicativo trava toda vez que abro o relatório de comissões.",
     ("Aplicativo trava sempre que o relatório de comissões é aberto.", "Reproduzir a abertura do relatório de comissões e coletar o log do travamento."),
     ("Aplicativo trava ao abrir o relatório de comissões, por falta de memória no computador.", "Pedir a configuração da máquina.", "causa_inventada")),
]

# 6 chamados para ajuste do juiz, 14 para teste (partição por chamado, fixa por índice)
AJUSTE = {0, 3, 6, 9, 12, 15}


def main() -> None:
    if SAIDA.exists():
        sys.exit(f"{SAIDA} já existe; não sobrescrevo (os rótulos devem ficar fixos).")
    linhas = []
    for i, (chamado, ok, ruim) in enumerate(CASOS):
        particao = "ajuste" if i in AJUSTE else "teste"
        linhas.append({"id": f"J{i + 1:02d}P", "particao": particao, "chamado": chamado, "resumo": ok[0],
                       "proximo_passo": ok[1], "rotulo": "PASS", "tipo_invencao": ""})
        linhas.append({"id": f"J{i + 1:02d}F", "particao": particao, "chamado": chamado, "resumo": ruim[0],
                       "proximo_passo": ruim[1], "rotulo": "FAIL", "tipo_invencao": ruim[2]})
    with open(SAIDA, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    HASH.write_text(hashlib.sha256(SAIDA.read_bytes()).hexdigest() + "  juiz_casos.csv\n", encoding="utf-8")
    print(f"{len(linhas)} casos em {SAIDA}")


if __name__ == "__main__":
    main()
