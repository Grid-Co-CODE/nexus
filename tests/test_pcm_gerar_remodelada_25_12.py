"""A remodelagem do Gerar a semana (25/12/2026, Levi: "focar literalmente só na geração da semana"): o insumo só aparece
quando falta, as observações vêm primeiro, o Gerar no PC e o backoffice ficam recolhidos e as gerações ficam abertas."""
import json

from test_pcm_geracao import config, origem  # noqa: F401  (as fixtures da geração)


def _abrir(app, logado, config, **trocas):
    app.config.update({k: v for k, v in config.items() if k != "TESTING"})
    app.config.update(trocas)
    return logado.get("/t/pcm/gerar?semana=2026-W53").get_data(as_text=True)


def test_com_tudo_no_lugar_o_insumo_nao_aparece(app, logado, config):
    from nexus.pcm import geracao as G
    html = _abrir(app, logado, config)
    faltam = [i["nome"] for i in G.conferir(app.config, "2026-W53")["itens"] if not i["ok"]]
    assert ('id="falta-insumo"' in html) == bool(faltam)
    assert "O que o motor precisa" not in html and "Motor do PCM" not in html


def test_so_o_insumo_que_falta_aparece_e_o_botao_espera(app, logado, config):
    html = _abrir(app, logado, config, NEXUS_PCM_FRACTTAL_TESTE={})
    aviso = html.split('id="falta-insumo"', 1)[1].split("</ul>", 1)[0]
    assert "Credencial do Fracttal" in aviso and "Motor do PCM" not in aviso
    assert "disabled" in html.split('id="gs-form"', 1)[1].split("</button>", 1)[0]


def test_a_ordem_da_tela_e_a_palavra_sombra(app, logado, config):
    html = _abrir(app, logado, config)
    lugar = [html.index(x) for x in ('class="gs-caminho"', 'id="obs"', 'id="passo-gerar"', 'id="backoffice"')]
    assert lugar == sorted(lugar)
    assert '<details class="pcm-passo gs-recolhe gs-recolhe--bloco" id="backoffice">' in html
    assert "sombra" not in html.split("<main", 1)[1].lower()
    assert html.count('name="semana"') >= 1 and 'pattern="' not in html.split("<main", 1)[1]     # a semana é uma só, no alto


def test_a_semana_anda_com_as_setas_e_vira_o_ano(app, logado, config):
    html = _abrir(app, logado, config)
    assert "?semana=2026-W52" in html and "?semana=2027-W01" in html and "28/12 a 01/01" in html


def test_o_caminho_diz_em_que_passo_a_semana_esta(app, logado, config, tmp_path):
    from nexus.pcm import geracao as G
    html = " ".join(_abrir(app, logado, config).split())
    assert "Ainda não gerado" in html and "Depois de gerar" in html and "Ainda não publicada" in html
    rid = "20261225-140000-2026-W53"
    pasta = G.pasta_trabalho(app.config) / "geracoes" / rid
    pasta.mkdir(parents=True)
    st = {"id": rid, "semana": "2026-W53", "estado": "ok", "inicio": "2026-12-25T14:00:00-03:00", "fim": "2026-12-25T14:12:00-03:00"}
    (pasta / "status.json").write_text(json.dumps(st), encoding="utf-8")
    html = " ".join(logado.get("/t/pcm/gerar?semana=2026-W53").get_data(as_text=True).split())
    assert "Gerado em 25/12 14:12" in html and f'/t/pcm/quadro?rodada={rid}' in html
    assert "Ainda não gerado" in logado.get("/t/pcm/gerar?semana=2026-W52").get_data(as_text=True)      # a outra semana não


def test_a_geracao_que_o_servidor_derrubou_nao_fica_rodando_na_lista(app, logado, config):
    """No ar, em 25/12/2026: as rodadas de 18 e 21/12, mortas no reinício do Nexus, apareciam "Rodando" na lista."""
    from nexus.pcm import geracao as G
    rid = "20261221-170200-2026-W52"
    pasta = G.pasta_trabalho({**app.config, **config}) / "geracoes" / rid
    pasta.mkdir(parents=True)
    st = {"id": rid, "semana": "2026-W52", "estado": "rodando", "inicio": "2026-12-21T17:02:00-03:00"}
    (pasta / "status.json").write_text(json.dumps(st), encoding="utf-8")
    lista = _abrir(app, logado, config).split('id="passo-historico"', 1)[1].split("</table>", 1)[0]
    assert "Interrompida" in lista and "Rodando" not in lista
