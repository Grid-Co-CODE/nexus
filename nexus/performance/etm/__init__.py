"""A regra da ETM na Performance. Desde 03/12/2026, os CASOS de ETM (um caso por usina, para sempre, com ciclos; spec em
docs/superpowers/specs/2026-12-03-performance-etm-casos-design.md): o livro dos casos (`livro`), a dobra pura que monta os
casos (`casos`) e o fluxo das colunas (`fluxo`), as ações das pessoas (`acoes`), a cópia das filhas e das OS ligadas à mão
(`filhas`), o retrato que junta tudo (`retrato`), as contas da tela (`vista`), a linha do tempo da gaveta
(`linha_do_tempo`) e a virada que abre os casos uma vez (`virada`, pela `ferramentas/etm_virada.py`).

De antes dos casos e ainda em uso: a leitura das OS de ETM do Fracttal (`leitura`), o livro das marcações por OS
(`marcas`; a tela não marca mais, a virada e a linha do tempo leem), o histórico do app de ETM (`historico`), os
comentários avulsos da usina (`comentarios`, lidos na linha do tempo) e a conferência automática por OS pelo PG
(`conferencia`, desligada por padrão desde 04/12/2026: só `NEXUS_ETM_CONFERENCIA_POR_OS=1` liga).

Os módulos de antes moravam em `nexus/engenharia/` (e dois em `nexus/performance/etm_*.py`). Mudaram de lugar, sem mudar
comportamento, porque a trava de pasta da Engenharia (`.github/workflows/pasta-da-area.yml`) barrava toda mudança da ETM,
que é da Performance: quem cuida das ETMs é o setor Performance. As telas continuam em `nexus/torres/performance/`.
"""


def instalar(app):
    """Na subida (chamada pelo `instalar` da Engenharia, no mesmo ponto onde as duas linhas moravam): a tela ETMs pronta
    enquanto alguém a usa (`leitura.manter_quente`, liga sempre) e, no servidor (sem NEXUS_CAMPO_AQUECER=0), a 1ª leitura
    270 s depois de subir, para a 1ª pessoa que abrir depois de um reinício (no servidor, o deploy) já achar a tela lida.

    Desde 03/12/2026 (os casos de ETM), também a cópia das filhas e das OS ligadas à mão (`filhas.manter_quente`, spec
    4.3: de 30 em 30 min, só com a tela em uso): o que ela relê sai do retrato, as OS pai dos casos em andamento."""
    import threading
    from . import filhas, leitura, retrato
    leitura.manter_quente(app)
    filhas.manter_quente(app, lambda: retrato.pais_e_ligadas(retrato.retrato()))
    if str(app.config.get("NEXUS_CAMPO_AQUECER", "1")) != "0":
        threading.Timer(270, lambda: leitura.pedir_releitura(app)).start()
