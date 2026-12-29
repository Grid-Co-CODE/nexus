"""A visão do técnico, rodada de 29/12/2026. Levi, com os prints do Modo técnico: "A equipe do técnico nunca seria tão grande
assim, costuma ser de 1 a 3 pessoas, cheque as fontes"; "em minhas OSs [...] deveria ser OSs da minha equipe"; "Pode deixar
escondido as OSs em verificação"; "Em minha usinas as rondas não são clicáveis, deixe clicável"; e "Deve ser possível o
técnico justificar o motivo de não ter feito certa tarefa que nem fazem no nexus field".

A equipe é a da ficha do cadastro (`equipe_id`): no banco desse dia, 55 técnicos sozinhos, 44 em dupla e 3 num trio. A de
antes, as usinas do mesmo supervisor, chegava a dezenas. Nomes de mentira (repositório público)."""
import json
import re

import pytest
from test_campo_responsaveis import _tarefa as _os
from test_campo_visao import HOJE, USINAS, _aba, banco  # noqa: F401
from test_tecnico_visao_25_12 import (ALTAIR, BRODOWSKI, COLEGA, CORACAO, EU, NOMES, OUTRO, _como, _h, _html,  # noqa: F401
                                      _main, _prog, _txt, campo, eu)

from nexus.campo import visao
from nexus.casca import _CODIGO_CASCA
from nexus.pcm import motivos as M

OS, PROG = "/t/tecnico/os", "/t/tecnico/programacao"


@pytest.fixture
def motivos(app, campo, tmp_path):          # noqa: F811
    app.config["NEXUS_PCM_MOTIVOS_ARQUIVO"] = str(tmp_path / "motivos.json")
    M.limpar()
    yield app.config
    M.limpar()


def _semana(app, *rows):
    """Mais linhas na semana publicada do PCM."""
    from pathlib import Path
    p = Path(app.config["NEXUS_PCM_FONTE"])
    d = json.loads(p.read_text(encoding="utf-8"))
    d["semanas"][0]["rows"] += rows
    p.write_text(json.dumps(d), encoding="utf-8")


def _motivo(cfg, nome):
    return next(m["id"] for m in M.ativos(M.ler(cfg)) if m["nome"] == nome)


def _marcas(cfg, os_):
    return [m for k, m in M.vigentes(cfg, M.ler(cfg, forcar=True)).items() if not k.startswith("_") and m["os"] == str(os_)]


def _codigo(c):
    c.get("/t/tecnico/os")
    with c.session_transaction() as s:
        return s[_CODIGO_CASCA]


# ── a equipe ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_equipe_e_a_da_ficha_e_nao_a_do_supervisor(app, eu, banco):          # noqa: F811
    """As três usinas do mesmo Responsável UFV: a equipe segue sendo a dupla da ficha."""
    _aba(banco, "cadastro_nexus", "usinas", [dict(u, responsavel_om_id=90) for u in USINAS])
    visao.limpar()
    html = _html(eu, "/t/tecnico/inicio")
    bloco = html[html.index('id="vt-eq"'):]
    bloco = bloco[:bloco.index("</section>")]
    assert bloco.count('class="vt-eq-p') == 2 and "Você" in bloco and "Técnico Souza" in bloco and "Lima" not in bloco
    assert "SP Norte 01" in bloco and "Supervis" not in bloco
    texto = _txt(eu, PROG)
    assert "Equipe SP Norte 01" in texto and "OS 903" not in texto and "Tarefa de outra equipe" not in texto


def test_o_tecnico_sozinho_na_equipe_ve_so_ele(app, campo):          # noqa: F811
    texto = _txt(_como(app, OUTRO), PROG)
    assert "OS 903" in texto and "OS 901" not in texto and "OS 911" not in texto
    inicio = _html(_como(app, OUTRO), "/t/tecnico/inicio")
    assert inicio.count('class="vt-eq-p') == 1


def test_a_tarefa_da_equipe_em_usina_de_outra_aparece(app, eu):
    """Com a equipe do tamanho certo, o apoio em usina de outra equipe é comum: a tarefa é da pessoa e fica na semana dela.
    Até 29/12/2026 a tela só dizia quantas eram e mandava falar com o supervisor."""
    _semana(app, _prog(920, CORACAO, "THPN-COR100", NOMES[1], tarefa="Apoio em Coração"),
            _prog(921, CORACAO, "THPN-COR100", NOMES[2], tarefa="Apoio do colega"))
    texto = _txt(eu, PROG)
    assert "OS 920" in texto and "OS 921" in texto and "OS 903" not in texto
    assert "não está ligada a você" not in texto
    assert "/t/tecnico/os/920?" not in _html(eu, PROG)                          # a usina não é dele: a OS não abre


# ── as OS da equipe ──────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def abertas(banco, campo):          # noqa: F811
    """901 na Altair (dele, atrasada), 902 na Brodowski 1 (da equipe), 904 na Altair em verificação, 903 na Coração 1."""
    _aba(banco, "nexus_os", "fato_tarefa_os", [
        _os(1, 901, 1, 31), _os(2, 902, 2, 2), _os(3, 903, 3, 12),
        _os(4, 904, 1, 3, status="em_verificacao", estado="finalizada_parcial")])
    visao.limpar()


def test_minhas_os_sao_as_da_equipe(app, abertas, eu):
    html = _html(eu, OS)
    corpo = html[html.index("<tbody>"):html.index("</tbody>")]
    assert re.findall(r'data-busca="(\d+)', corpo) == ["901", "902"]
    assert 'href="/t/tecnico/os/901"' in corpo and 'href="/t/tecnico/os/902"' not in corpo      # abre só a da usina dele
    texto = _txt(eu, OS)
    assert "Da equipe" in texto and "Em meu nome" in texto
    minhas = _html(eu, OS + "?de=minha")
    assert re.findall(r'data-busca="(\d+)', minhas) == ["901"]


def test_a_os_em_verificacao_nao_aparece(app, abertas, eu):
    for url in (OS, OS + "?de=minha", "/t/tecnico/usinas/1", "/t/tecnico/inicio"):
        assert "904" not in _txt(eu, url) and "Em verificação" not in _txt(eu, url), url


def test_o_apoio_programado_noutra_usina_entra_nas_os(app, abertas, eu):
    """O que a Programação mostra aberto está em Minhas OS: as duas telas contam a mesma equipe."""
    _semana(app, _prog(903, CORACAO, "THPN-COR100", NOMES[1], tarefa="Apoio em Coração"))
    corpo = _html(eu, OS)
    assert set(re.findall(r'data-busca="(\d+)', corpo)) == {"901", "902", "903"}


# ── a ronda na tela da usina ─────────────────────────────────────────────────────────────────────────────────────────
def test_a_ronda_abre_na_tela_da_usina(eu):
    html = _html(eu, "/t/tecnico/usinas/1")
    linhas = re.findall(r'<tr class="rd-linha" tabindex="0"[^>]*data-detalhe="([^"]+)"', html)
    assert len(linhas) == 2
    for url in linhas:
        r = eu.get(url)                                                          # o endereço que a tela escreveu
        assert r.status_code == 200 and "Altair" in r.get_data(as_text=True)
    assert 'id="rd-gaveta"' in html and "cn-caixa-foto" in html and "campo.css" in html and "tecnico.js" in html


# ── justificar ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_justificar_esta_nas_os_e_na_programacao(motivos, eu, app):
    _semana(app, _prog(930, ALTAIR, "THPN-ALT100", NOMES[1], status="Finalizada"))
    os_, prog = _html(eu, OS), _html(eu, PROG)
    assert 'href="/t/tecnico/os/901/justificar?volta=' in os_
    assert 'href="/t/tecnico/os/901/justificar?volta=' in prog and "/os/930/justificar" not in prog     # a feita, não
    assert "/os/912/justificar" in prog                                          # a do colega da equipe, também


def test_a_janela_traz_as_tarefas_da_os_e_os_motivos(motivos, eu):
    r = eu.get(OS + "/901/justificar?parcial=1")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "<html" not in html
    assert "Tarefa 901" in html and html.count('name="tarefa"') == 1             # dois ativos, uma tarefa
    assert f'value="{_motivo(motivos, "Aguardando material")}"' in html and 'name="obs"' in html
    assert "<html" in eu.get(OS + "/901/justificar").get_data(as_text=True)      # o link aberto direto é uma página


def test_a_justificativa_entra_como_a_do_nexus_field(motivos, eu, app):
    am = _motivo(motivos, "Aguardando material")
    r = eu.post(OS + "/901/justificar", data={"codigo": _codigo(eu), "motivo_id": am, "obs": "falta o conector",
                                              "tarefa": "Tarefa 901", "volta": PROG})
    assert r.status_code == 303 and r.headers["Location"].endswith(PROG)
    m, = _marcas(motivos, 901)
    assert (m["motivo_id"], m["obs"], m["origem"], m["codigo"], m["quem_hmac"]) == (am, "falta o conector", "app", "", _h(EU))
    assert m["quem"] and m["usina"] == ALTAIR
    html = _html(eu, PROG)
    assert "Motivo marcado na OS 901." in html
    assert "Aguardando material" in _txt(eu, PROG)                               # no cartão
    assert "Motivo marcado" not in _html(eu, PROG)                               # o aviso sai uma vez
    assert "Aguardando material" in _txt(eu, OS)                                 # e na lista
    assert "Aguardando material" in eu.get(OS + "/901/justificar?parcial=1").get_data(as_text=True)


def test_a_marca_do_ativo_nao_esconde_a_justificativa_nova(motivos, eu):
    """O Nexus Field marca por ativo, e a do ativo vence a da OS inteira: sem trocar as duas, o motivo novo não apareceria."""
    pr, am = _motivo(motivos, "Prioridade"), _motivo(motivos, "Aguardando material")
    M.marcar(motivos, {"os": "901", "codigo": "THPN-ALT100-INVR1", "tarefa": "Tarefa 901", "usina": ALTAIR}, pr, "",
             {"nome": "Pessoa"}, origem="app", quem_hmac=_h(EU))
    eu.post(OS + "/901/justificar", data={"codigo": _codigo(eu), "motivo_id": am, "tarefa": "Tarefa 901"})
    assert {m["motivo_id"] for m in _marcas(motivos, 901)} == {am} and len(_marcas(motivos, 901)) == 2


def test_o_motivo_marcado_errado_se_tira(motivos, eu, app):
    am = _motivo(app.config, "Aguardando material")
    assert "Tirar o motivo" not in eu.get(OS + "/901/justificar?parcial=1").get_data(as_text=True)     # sem motivo, nada a tirar
    eu.post(OS + "/901/justificar", data={"codigo": _codigo(eu), "motivo_id": am, "tarefa": "Tarefa 901"})
    html = eu.get(OS + "/901/justificar?parcial=1").get_data(as_text=True)
    assert "Tirar o motivo" in html and 'class="gc-btn gc-btn--primario"' in html                      # os botões do Nexus, e não os do navegador
    eu.post(OS + "/901/justificar", data={"codigo": _codigo(eu), "acao": "tirar", "tarefa": "Tarefa 901"})
    assert not [m for m in _marcas(app.config, 901) if m.get("motivo_id")]
    assert "Aguardando material," not in eu.get(OS + "/901/justificar?parcial=1").get_data(as_text=True)


def test_so_a_tarefa_escolhida_e_justificada(motivos, eu, app):
    _semana(app, _prog(901, ALTAIR, "THPN-ALT100", NOMES[1], tarefa="Outra tarefa da mesma OS"))
    am = _motivo(motivos, "Aguardando material")
    html = eu.get(OS + "/901/justificar?parcial=1").get_data(as_text=True)
    assert html.count('name="tarefa"') == 2
    eu.post(OS + "/901/justificar", data={"codigo": _codigo(eu), "motivo_id": am, "tarefa": "Outra tarefa da mesma OS"})
    assert [m["tarefa"] for m in _marcas(motivos, 901)] == ["Outra tarefa da mesma OS"]


@pytest.mark.parametrize("dados,frase", [({"motivo_id": ""}, "Escolha o motivo."),
                                         ({"motivo_id": "1", "tarefa": ""}, "Escolha a tarefa."),
                                         ({"motivo_id": "1", "codigo": "velho"}, "O formulário venceu")])
def test_o_que_falta_nao_grava_e_diz(motivos, eu, dados, frase):
    r = eu.post(OS + "/901/justificar", data={"codigo": _codigo(eu), "tarefa": "Tarefa 901", **dados})
    assert r.status_code == 303 and not _marcas(motivos, 901)
    assert frase in _html(eu, OS)


def test_a_os_de_outra_equipe_nao_se_justifica(motivos, eu):
    assert eu.get(OS + "/903/justificar?parcial=1").status_code == 404
    assert eu.get(OS + "/99999/justificar").status_code == 404
    r = eu.post(OS + "/903/justificar", data={"codigo": _codigo(eu), "motivo_id": 1, "tarefa": "Tarefa de outra equipe"})
    assert r.status_code == 404 and not _marcas(motivos, 903)


def test_no_modo_tecnico_a_justificativa_e_so_consulta(motivos, logado):
    from test_tecnico_visao_25_12 import _codigo_da_casca
    cod = _codigo_da_casca(logado)
    assert logado.post("/t/base/modo-tecnico", data={"codigo": cod, "escolha": 1}).status_code == 303
    html = logado.get(OS + "/901/justificar?parcial=1").get_data(as_text=True)
    assert "No modo técnico" in html and 'name="motivo_id"' not in html
    r = logado.post(OS + "/901/justificar", data={"codigo": cod, "motivo_id": 1, "tarefa": "Tarefa 901"})
    assert r.status_code == 403 and not _marcas(motivos, 901)
