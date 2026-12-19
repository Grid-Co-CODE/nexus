"""Sobe o Nexus local em http://localhost:5070.

No servidor o app é criado por create_app() atrás de um servidor WSGI e HTTPS; aqui é só para
desenvolvimento, por isso o cookie de sessão perde o Secure (em http o navegador o descartaria).

Escuta em IPv4 E IPv6: o Edge resolve "localhost" para ::1 primeiro, e com o servidor só em
127.0.0.1 a página dava "localhost se recusou a se conectar" (29/09/2026).

Com `NEXUS_PLATAFORMA_LOCAL` (ex.: http://127.0.0.1:5050, no .env do PC), a 5070 faz também o papel do Caddy do
servidor: os caminhos do Nexus ficam neste processo e o resto vai à plataforma local, como em app.gridco.com.br com o
Nexus na raiz. Por quê (Levi, 10/10/2026, com o print do Tempo real dizendo "configurada em outra origem"): a moldura
da Performance só abre na MESMA origem do Nexus (a plataforma manda `frame-ancestors 'self'`), e no PC cada porta é
outra origem; antes era preciso abrir outro endereço (ferramentas/porta_local.py). Assim o localhost:5070 de sempre
abre as 14 telas da Performance. Sem a variável, nada muda.
"""
import sys

from waitress import serve

from nexus import create_app
from nexus.campo import instalar as instalar_campo
from nexus.dados import instalar as instalar_dados
from nexus.engenharia import instalar as instalar_engenharia
from nexus.config import ConfigErro, ler_ambiente

PORTA = 5070


def juntar_com_a_plataforma(nexus_wsgi, plataforma: str):
    """Um WSGI só: caminho do Nexus (a mesma divisão do Caddy na raiz, `ferramentas/porta_local.destino`) vai ao
    Nexus deste processo, sem salto de rede; o resto vai à plataforma pelo repasse da porta local (cookies do navegador
    como vieram, nada guardado aqui)."""
    from ferramentas.porta_local import criar_app, destino

    repasse = criar_app("http://127.0.0.1:9", plataforma, "raiz", False)   # o lado Nexus do repasse nunca é usado

    def wsgi(environ, start_response):
        quem, _ = destino(environ.get("PATH_INFO") or "/", "raiz")
        return (nexus_wsgi if quem == "nexus" else repasse)(environ, start_response)

    return wsgi


if __name__ == "__main__":
    try:
        app = create_app()
    except ConfigErro as erro:
        sys.exit(f"Nexus não subiu: {erro}")
    app.config["SESSION_COOKIE_SECURE"] = False
    # a fila de subida (16/11/2026): as tarefas de aquecimento do boot uma depois da outra (nexus/casca/subida.py)
    from nexus.casca import subida
    subida.ligar()
    instalar_campo(app)
    instalar_dados(app)
    instalar_engenharia(app)
    # as normalizações da Ronda COS no banco, de hora em hora, para a disponibilidade da Thopen (29/10/2026; só grava
    # onde a chave do Andamento está, o servidor; NEXUS_NORMALIZACOES_PUBLICAR=0 desliga)
    from nexus.cos import normalizacoes_banco
    normalizacoes_banco.ligar(app)
    # o retrato do COS para a plataforma, de 120 em 120 s (18/12/2026): no PC fica inerte (a NEXUS_PLATAFORMA_URL vazia e
    # sem a chave do Andamento); NEXUS_COS_RETRATO=0 desliga
    from nexus.performance import cos_retrato
    cos_retrato.ligar(app)
    # o PR e a disponibilidade de cada usina e mês, com e sem o expurgo, no banco, para a aba Indicadores dos contratos
    # (27/11/2026; NEXUS_KPI_PUBLICAR=0 desliga)
    from nexus.comando import kpi_mes
    kpi_mes.ligar(app)
    from nexus.pcm.relatorios import agenda as relatorios_pcm
    relatorios_pcm.ligar(app)                # os relatórios do PCM nos horários de lá (14/10/2026; 0 = desliga)
    from nexus.auth import pre_carga
    pre_carga.aquecer_ao_subir(app)          # as telas quentes depois de subir (13/10/2026; 5 min, ver a função)
    from nexus.pcm import fama_quadro
    fama_quadro.aquecer_ao_subir(app)        # as OS da FAMA do Quadro, na hora e por trás (11/11/2026; só o banco)
    from nexus.inicio import quente as inicio_quente
    inicio_quente.ligar(app)                 # o Início de cada setor lido ao subir e de 15 em 15 min (13/12/2026)
    plataforma = (ler_ambiente().get("NEXUS_PLATAFORMA_LOCAL") or "").strip()
    # a plataforma tem pedidos longos (trackers de um dia passam de minutos): mais threads para eles não segurarem o Nexus
    threads = 32 if plataforma else 8
    from nexus.casca import presos
    presos.ligar(app, threads)               # o que cada pedido esperava quando o Nexus parou (13/10/2026)
    from nexus.casca import memoria_nexus
    memoria_nexus.ligar(app)                 # o Nexus por dentro no Raio-X, a cada 10 min (24/10/2026)
    alvo = app
    if plataforma:
        alvo = juntar_com_a_plataforma(app, plataforma)
        print(f"Nexus em http://localhost:{PORTA}, com a plataforma de {plataforma} no mesmo endereço", flush=True)
    else:
        print(f"Nexus em http://localhost:{PORTA}", flush=True)
    serve(alvo, listen=f"127.0.0.1:{PORTA} [::1]:{PORTA}", threads=threads)
