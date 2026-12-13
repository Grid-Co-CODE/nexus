"""O Início do administrador: o portfólio da Comando › Visão gerencial (teste) (12/12/2026).

Levi, 12/12/2026, com o Início dos quatro setores no ar: "eu queria que para admin, no início, aparecesse a opção de
dizer como outros setores enxergam [...] E aí a gente vai fazer uma coisa para quem não tem setor nenhum, admin sem setor,
que seria a parte de comando, visão gerencial teste. Aí a gente vai colocar ali no início."

O bloco NÃO faz conta nenhuma: é a capa do portfólio da própria tela (`static/gerencial.js`, o mesmo desenho: os MWp, o
símbolo, o anel por cliente e a tabela Potência por cliente). Desde 13/12/2026 a cópia do portfólio que o Nexus já tem
vai DENTRO da página, enxuta (`inicial`, `comando/gerencial.so_o_portfolio`; Levi: "sobre o início, ele já tem que vir
carregado"), e a capa nasce desenhada; sem cópia (o Nexus acabou de subir), a página pede o portfólio enxuto
(`/t/comando/visao-gerencial/dados.json?nivel=portfolio`) e espera montar. No clique num cliente, leva à Visão gerencial
já nele (`data-base`). A conta é a da tela, na cópia dela, e nenhum pedido espera por ela
(`gerencial_tela.copia_na_hora`, `dados_gerencial_sem_esperar`).

Quem vê: só o administrador (o registro `nexus/inicio.INICIOS` o lista sem setor). A tela tem o valor dos contratos, e
quem a abre é o administrador e o setor que ele marcar em Base › Acessos; o dados.json confere isso de novo.
"""
from __future__ import annotations

NOME = "Administrador"
TEMPLATE = "_inicio_comando.html"
CSS = "gerencial.css"
TELA = "/t/comando/visao-gerencial"


def bloco(app) -> dict:
    """O que o `_inicio_comando.html` precisa: os dois endereços e, se já existe, a cópia do portfólio (enxuta, com
    `velho` quando passou do prazo da tela). Não faz conta nenhuma na frente de quem pede (a página nunca espera)."""
    from ..comando import gerencial as G
    from ..torres.comando import gerencial_tela as GT      # adiado: inicio -> torres seria circular no import
    v = {"tela": TELA, "dados": TELA + "/dados.json?nivel=portfolio", "inicial": None}
    try:
        dados, velha = GT.copia_na_hora(app)
        if dados:
            v["inicial"] = dict(G.so_o_portfolio(dados), velho=True) if velha else G.so_o_portfolio(dados)
    except Exception:       # noqa: BLE001 — sem a cópia a página pede o portfólio, como antes
        app.logger.exception("Início do administrador: a cópia do portfólio")
    return v


def aquecer(app) -> None:
    """O portfólio refeito agora, por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min)."""
    from ..torres.comando import gerencial_tela as GT
    GT.aquecer(app)
