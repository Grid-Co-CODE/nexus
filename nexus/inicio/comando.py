"""O Início do administrador: o portfólio da Comando › Visão gerencial (teste) (12/12/2026).

Levi, 12/12/2026, com o Início dos quatro setores no ar: "eu queria que para admin, no início, aparecesse a opção de
dizer como outros setores enxergam [...] E aí a gente vai fazer uma coisa para quem não tem setor nenhum, admin sem setor,
que seria a parte de comando, visão gerencial teste. Aí a gente vai colocar ali no início."

O bloco NÃO tem número nenhum: é a capa do portfólio da própria tela (`static/gerencial.js`, o mesmo desenho: os MWp, o
símbolo, o anel por cliente e a tabela Potência por cliente), que pede o portfólio enxuto
(`/t/comando/visao-gerencial/dados.json?nivel=portfolio`, `comando/gerencial.so_o_portfolio`) e, no clique num cliente,
leva à Visão gerencial já nele (`data-base`). A conta é a da tela, na cópia dela, e o pedido não espera
(`gerencial_tela.dados_gerencial_sem_esperar`).

Quem vê: só o administrador (o registro `nexus/inicio.INICIOS` o lista sem setor). A tela tem o valor dos contratos, e
quem a abre é o administrador e o setor que ele marcar em Base › Acessos; o dados.json confere isso de novo.
"""
from __future__ import annotations

NOME = "Administrador"
TEMPLATE = "_inicio_comando.html"
CSS = "gerencial.css"
TELA = "/t/comando/visao-gerencial"


def bloco(app) -> dict:
    """O que o `_inicio_comando.html` precisa: os dois endereços. Não lê nada (a página nunca espera)."""
    return {"tela": TELA, "dados": TELA + "/dados.json?nivel=portfolio"}
