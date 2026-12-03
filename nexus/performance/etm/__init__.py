"""A regra da ETM na Performance (03/12/2026): a leitura das OS de ETM do Fracttal (`leitura`), as marcações da equipe
(`marcas`), o histórico do app de ETM (`historico`), a conferência automática pelo PG (`conferencia`) e os comentários
avulsos da usina (`comentarios`).

Esses cinco módulos moravam em `nexus/engenharia/` (e dois em `nexus/performance/etm_*.py`). Mudaram de lugar, sem mudar
comportamento, porque a trava de pasta da Engenharia (`.github/workflows/pasta-da-area.yml`) barrava toda mudança da ETM,
que é da Performance: quem cuida das ETMs é o setor Performance. As telas continuam em `nexus/torres/performance/`.
"""


def instalar(app):
    """Na subida (chamada pelo `instalar` da Engenharia, no mesmo ponto onde as duas linhas moravam): a tela ETMs pronta
    enquanto alguém a usa (`leitura.manter_quente`, liga sempre) e, no servidor (sem NEXUS_CAMPO_AQUECER=0), a 1ª leitura
    270 s depois de subir, para a 1ª pessoa que abrir depois de um reinício (no servidor, o deploy) já achar a tela lida."""
    import threading
    from . import leitura
    leitura.manter_quente(app)
    if str(app.config.get("NEXUS_CAMPO_AQUECER", "1")) != "0":
        threading.Timer(270, lambda: leitura.pedir_releitura(app)).start()
