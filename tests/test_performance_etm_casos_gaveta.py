"""A gaveta do caso de ETM, as janelas, o arrastar e o Apontar (Levi, 03/12/2026: um caso por usina, para sempre, com
ciclos; "conseguir mover de uma para outra [...] A ideia mesmo é ficar bem direto"): `GET/POST /t/performance/etm/caso/<id>`,
`POST /t/performance/etm/apontar`, a linha do tempo por ciclo (`performance/etm/linha_do_tempo.py`) e as funções puras do
`etm-casos.js` no node (a página não abre navegador nesta máquina).

Banco de mentira (`pg_falso`), as cópias do Fracttal dubladas (o `_dublar` das ações) e o cadastro de mentira das ações:
"Alfa" → usina 1 (uma ETM), "Beta" → usina 2 (duas ETMs), a usina 9 é a da virada (20/11). Nenhuma usina, cliente ou
pessoa real."""
import json
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from etm_casos_apoio import ev, os_
from test_engenharia_acompanhamento import _como
from test_engenharia_etm import banco  # noqa: F401
from test_performance_etm_casos_acoes import OS_ALFA, PESSOA_A, VIRADA, _dublar
from test_performance_etm_casos_tela import DE_FORA, PERFORMANCE, PESSOA_B, SAME, TEXTO_PERIGOSO
from nexus.auth import setor_telas as ST
from nexus.dados import livros
from nexus.engenharia import acompanhamento as AC
from nexus.engenharia import os_acompanhamento as O
from nexus.performance.etm import acoes, comentarios as EC, conferencia, leitura, livro, retrato
from nexus.performance.etm import linha_do_tempo as LT

URL = "/t/performance/etm"
JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "etm-casos.js"
ALFA = "Cliente X - Usina Alfa - MG"
# a corretiva do inversor, concluída no Fracttal, que alguém liga à mão ao caso (outra OS pai)
OS_ZETA_CONCLUIDA = os_("18500", usina="Cliente Z - Usina Zeta - SP", wid=777, titulo="Corretiva · inversor",
                        criada="2026-11-21T09:00", status="Concluída", fim="2026-11-22", atividade="2026-11-22T10:00")
FILHA = os_("18450", criada="2026-11-26T09:00", wid=601, titulo="Troca do piranômetro")


def _cid(uid: int) -> str:
    return livro.caso_id_da_usina(uid)


@pytest.fixture
def mesa(banco, monkeypatch):  # noqa: F811
    est = _dublar(monkeypatch)
    est.update(acesso=PERFORMANCE, fracttal_pedidos=[])
    monkeypatch.setattr(leitura, "pedir_releitura", lambda app=None, esperar=False, forcar=False:
                        est["fracttal_pedidos"].append((esperar, forcar)))
    monkeypatch.setattr(conferencia, "pedir", lambda app: None)       # a rodada por trás abre uma thread
    monkeypatch.setattr(ST, "acesso", lambda: est["acesso"])
    EC.limpar()
    livro.gravar_com(lambda antes: [VIRADA])
    livro.limpar()
    yield est
    livro.limpar()
    EC.limpar()


def _em_tratamento(mesa):
    """A Alfa em Em tratamento: a OS pai 18431 aberta com a filha 18450 e a corretiva 18500 (concluída) ligada à mão."""
    mesa["os"] = [OS_ALFA]
    mesa["filhas"] = {"501": [FILHA]}
    mesa["ligadas"] = {"18500": OS_ZETA_CONCLUIDA}
    livro.gravar_com(lambda antes: [ev("os_ligada", "2026-11-25T10:00", usina_id=1, os_folio=18500, os_id=777)])
    livro.limpar()


def _gaveta(cli, uid, quem=PESSOA_A, admin=False, **kw):
    return _como(cli, quem, admin=admin).get(f"{URL}/caso/{_cid(uid)}", **kw)


def _post(cli, uid, corpo, quem=PESSOA_A, admin=False, headers=SAME):
    return _como(cli, quem, admin=admin).post(f"{URL}/caso/{_cid(uid)}", json=corpo, headers=headers)


def _tipos(uid):
    return [e["evento"] for e in livro._reler()["eventos"] if AC._int(e.get("usina_id")) == uid]


def _criar_os(url: str) -> dict:
    """Os campos do Criar OS dentro do `/os/_nexus/ir` (o `url` dele leva a tela tradicional com a consulta inteira)."""
    fora = urlsplit(url)
    assert fora.path.endswith("/os/_nexus/ir")
    dentro = urlsplit(parse_qs(fora.query)["url"][0])
    assert dentro.path == "/os/tradicional"
    return {k: v[0] for k, v in parse_qs(dentro.query).items()}


# ── o JSON da gaveta ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_json_da_gaveta_traz_o_caso_as_os_e_o_que_a_pessoa_pode(mesa, cliente):
    _em_tratamento(mesa)
    r = _gaveta(cliente, 1)
    assert r.status_code == 200
    g = r.get_json()
    assert {"caso_id", "usina", "cliente", "estado", "estado_nome", "etiquetas", "fatos", "etms", "acoes", "oss",
            "comentar_em", "linha_do_tempo", "erros", "diagnosticos", "criar_os"} <= set(g)
    assert (g["caso_id"], g["usina"], g["cliente"], g["estado"], g["estado_nome"]) == \
        (_cid(1), "Usina Alfa", "Cliente X", "tra", "Em tratamento")
    assert set(g["fatos"]) == {"Estado", "ETM", "OS", "Responsável", "Aberto há"}
    assert g["fatos"]["OS"] == "2 pais · 1 filha" and g["fatos"]["ETM"] == "ALF100-ESTM1"
    assert g["fatos"]["Estado"] == "Em tratamento" and g["etms"] == ["ALF100-ESTM1"]
    # as filhas embaixo da pai; o Concluir no Fracttal só na pai aberta (a ligada já está concluída)
    pai, ligada = g["oss"]
    assert (pai["folio"], pai["wid"], pai["concluir"]) == ("18431", 501, True)
    assert [(f["folio"], f["wid"]) for f in pai["filhas"]] == [("18450", 601)]
    assert (ligada["folio"], ligada["status"], ligada["concluir"], ligada["filhas"]) == ("18500", "Concluída", False, [])
    assert pai["url"].endswith("/t/performance/etm/os/18431")
    # quem é do setor (com a pessoa) faz tudo o que o Em tratamento deixa; a Alfa tem uma ETM só: não há "etm"
    assert g["acoes"] == ["ligar_os", "desligar_os", "diagnostico", "resolver", "mover", "comentar"]
    assert [(c["valor"], c["rotulo"]) for c in g["comentar_em"]] == [
        ("caso", "O caso (sem OS)"), ("501", "OS 18431"), ("601", "OS 18450"), ("777", "OS 18500")]
    assert g["diagnosticos"] == [[1, "Falha de Equipamento"], [2, "Falha de Comunicação"], [3, "Sujidade"], [4, "Outro"]]
    # o Criar OS já preenchido (plano: "Caso de ETM · {usina}: {frase}" e "Caso de ETM · {usina} · filha da OS {nº}"); a
    # Alfa não tem apontado no ciclo, então a da pai vai sem a frase
    assert _criar_os(g["criar_os"]["pai"]) == {"ativo": "ALF100-ESTM1", "observacao": "Caso de ETM · Usina Alfa"}
    assert set(g["criar_os"]["filha"]) == {"18431"}
    assert _criar_os(g["criar_os"]["filha"]["18431"]) == {
        "ativo": "ALF100-ESTM1", "observacao": "Caso de ETM · Usina Alfa · filha da OS 18431", "os_pai": "501",
        "os_pai_folio": "18431"}
    assert g["erros"] == {} and g["demanda_usina"] == ALFA


def test_quem_e_de_fora_so_comenta_e_o_administrador_sem_pessoa_nao_comenta(mesa, cliente):
    _em_tratamento(mesa)
    mesa["acesso"] = DE_FORA
    g = _gaveta(cliente, 1, quem=PESSOA_B).get_json()
    assert g["acoes"] == ["comentar"] and g["criar_os"] is None
    assert not any(o["concluir"] for o in g["oss"])
    # de fora e sem a pessoa do login: nada
    assert _gaveta(cliente, 1, quem={}).get_json()["acoes"] == []
    # o administrador da senha age em tudo, mas não há a quem atribuir o comentário (spec 8.1)
    mesa["acesso"] = PERFORMANCE
    g = _gaveta(cliente, 1, quem={}, admin=True).get_json()
    assert "comentar" not in g["acoes"] and "resolver" in g["acoes"]


def test_a_gaveta_do_sugerido_e_do_resolvido(mesa, cliente):
    acoes.apontar(2, "Piranômetro coberto de poeira", PESSOA_A)
    livro.limpar()
    g = _gaveta(cliente, 2).get_json()
    assert g["estado"] == "sug" and g["acoes"] == ["confirmar", "comentar"] and g["etms"] == ["BET200-ESTM1", "BET200-ESTM2"]
    assert g["frase"] == "Piranômetro coberto de poeira" and g["oss"] == [] and g["fatos"]["OS"] == "Nenhuma"
    g = _gaveta(cliente, 9).get_json()                  # a usina da virada, resolvida antes dos casos
    assert g["estado"] == "res" and g["acoes"] == ["reabrir", "comentar"]
    assert set(g["fatos"]) == {"Estado", "ETM", "OS", "Responsável", "Resolvido em"} and g["fatos"]["Resolvido em"] == "01/11"


def test_a_gaveta_do_caso_migrado_mostra_o_responsavel_da_os_aberta(mesa, cliente):
    """C1/R25 (revisão final, 04/12/2026): o caso migrado leva a aberta (28/11) e a concluída a conferir de setembro
    (R15), gravada DEPOIS dela. O Responsável da gaveta é o da OS aberta, nunca o da última a entrar."""
    aberta = os_("18480", criada="2026-11-28T09:00", wid=511, responsavel="Pessoa B")
    velha = os_("18000", criada="2026-09-10T09:00", wid=510, status="Concluída", fim="2026-09-20",
                responsavel="Pessoa C")
    mesa["os"] = [aberta, velha]
    livro.gravar_com(lambda antes: [ev("migracao", "2026-11-20T03:00:00Z", usina_id=1, estado_para="abe"),
                                    ev("os_ligada", "2026-11-20T03:00:00Z", usina_id=1, origem="migracao",
                                       os_folio=18480, os_id=511),
                                    ev("os_ligada", "2026-11-20T03:00:00Z", usina_id=1, origem="migracao",
                                       os_folio=18000, os_id=510)])
    livro.limpar()
    g = _gaveta(cliente, 1, query_string={"linha": "0"}).get_json()
    assert g["estado"] == "abe" and g["fatos"]["Responsável"] == "Pessoa B"


def test_a_gaveta_sem_caso_ou_sem_retrato(mesa, cliente):
    assert _como(cliente, PESSOA_A).get(f"{URL}/caso/nao-existe").status_code == 404
    mesa["lido"] = 0
    r = _gaveta(cliente, 9)
    assert r.status_code == 503 and "Lendo" in r.get_json()["erro"]
    assert mesa["fracttal_pedidos"]                     # a cópia vazia pede a leitura e não vira "nenhum caso"


# ── a linha do tempo ──────────────────────────────────────────────────────────────────────────────────────────────────
def _quem_a():
    return AC._quem(PESSOA_A, True, "comentar", dono="do setor Performance")


def test_linha_do_tempo_por_ciclo_com_o_ciclo_0(mesa, cliente, monkeypatch, app):
    # antes da virada (20/11): a OS 18300 aberta e concluída e o comentário avulso da usina; depois, o ciclo 1 (a OS 18431,
    # o comentário nela, o resolvido) e o ciclo 2 (o reaberto e o comentário no caso)
    mesa["os"] = [os_("18300", criada="2026-11-10T09:00", wid=300, status="Concluída", fim="2026-11-12",
                      atividade="2026-11-12T10:00", titulo="ETM sem sinal"), OS_ALFA]
    cofre = AC._cofre()
    comentario = livro.novo_evento(cofre, usina_id=1, usina_ligada_por="caso", ciclo=2, evento="comentario",
                                   origem="pessoa", quem=_quem_a(), texto="O datalogger reiniciou de novo",
                                   quando=datetime(2026, 11, 29, 13, 0, tzinfo=timezone.utc))
    livro.gravar_com(lambda antes: [ev("resolvido", "2026-11-26T10:00", usina_id=1),
                                    ev("reaberto", "2026-11-28T10:00", usina_id=1, ciclo=2), comentario])
    livro.limpar()
    O.importar_comentarios([{"os_": {"wid": 501, "folio": "18431", "codigo": "ALF100-ESTM1"}, "autor": "Pessoa B",
                             "texto": "Fonte do datalogger trocada", "origem_id": "c1", "nota": "sim",
                             "quando": datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)}], "teste")
    avulso = EC._evento(cofre, _quem_a(), {"nome": ALFA, "usina_id": 1}, "Cliente avisado da falha",
                        quando=datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc))
    monkeypatch.setattr(EC, "ler", lambda forcar=False: {"eventos": [avulso], "lido_em": 1.0, "erro": ""})
    g = _gaveta(cliente, 1).get_json()
    assert g["erros"] == {}
    blocos = g["linha_do_tempo"]
    assert [(b["ciclo"], b["rotulo"], b["voltou_em"]) for b in blocos] == [
        (2, "Ciclo 2 · aberto em 28/11", "28/11"), (1, "Ciclo 1 · 25/11 a 26/11", None), (0, "Antes dos casos", None)]
    # o mais novo primeiro, em cada ciclo
    c2, c1, c0 = ([(p["tipo"], p["titulo"], p["quem"]) for p in b["passos"]] for b in blocos)
    assert c2 == [("comentario", "comentou no caso", "Pessoa A"), ("reaberto", "reabriu o caso", "alguém")]
    assert c1 == [("comentario_os", "comentou na OS 18431", "Pessoa B"), ("resolvido", "resolveu o caso", "alguém"),
                  ("os_criada", "OS 18431 criada no Fracttal", "Fracttal")]
    assert c0 == [("avulso", "comentou na usina (sem OS)", "Pessoa A"),
                  ("os_concluida", "OS 18300 concluída no Fracttal", "Fracttal"),
                  ("os_criada", "OS 18300 criada no Fracttal", "Fracttal")]
    p = blocos[0]["passos"][0]
    assert p["texto"] == "O datalogger reiniciou de novo" and p["quando"] == "29/11 10:00" and p["iso"]
    assert blocos[1]["passos"][0]["texto"] == "Fonte do datalogger trocada" and blocos[1]["passos"][0]["os"] == "18431"


def test_antes_dos_casos_junta_a_os_criada_e_cancelada_numa_linha():
    """Levi, 04/12/2026 (a gaveta da Marialva): três OS de teste abertas e canceladas no Fracttal em
    24/06, com "ACONTECE ISSO ISSO ISSO" no título, ocupavam seis linhas do "Antes dos casos". A criada e a cancelada da
    mesma OS viram uma linha só (escolha dele: juntar, não esconder; a história fica inteira)."""
    from datetime import date
    from types import SimpleNamespace

    def q(dia, h, m):
        return datetime(2026, 6, dia, h, m, tzinfo=LT.BRT)

    def passo(tipo, folio, quando, ordem, titulo):
        return {"tipo": tipo, "os": folio, "quando": quando, "ordem": ordem, "linha": {"titulo": titulo}}
    antes = [passo("os_criada", "8327", q(24, 13, 30), 1, "Teste no Fracttal"),
             passo("os_cancelada", "8327", q(24, 13, 46), 2, "Teste no Fracttal"),
             passo("os_criada", "8400", q(20, 9, 0), 3, "Outra"), passo("os_cancelada", "8400", q(25, 10, 0), 4, "Outra"),
             passo("os_criada", "2181", q(23, 8, 0), 5, "Coleta"), passo("os_concluida", "2181", q(24, 9, 17), 6, "Coleta"),
             passo("os_cancelada", "9000", q(24, 11, 0), 7, "Sem a criada na cópia")]
    blocos = LT.montar(SimpleNamespace(antes=antes, ciclos=[]), {}, {}, hoje=date(2026, 12, 4))
    passos = blocos[0]["passos"]
    linhas = [(x["tipo"], x["os"], x["titulo"], x["quando"], x["texto"]) for x in passos]
    assert ("os_cancelada", "8327", "OS 8327 criada às 13:30 e cancelada no Fracttal", "24/06 13:46",
            "Teste no Fracttal") in linhas
    assert ("os_cancelada", "8400", "OS 8400 criada em 20/06 e cancelada no Fracttal", "25/06 10:00", "Outra") in linhas
    assert not [x for x in passos if x["tipo"] == "os_criada" and x["os"] in ("8327", "8400")]
    # a concluída segue com as duas linhas; a cancelada sem a criada (de antes da cópia) segue como era
    assert [x["tipo"] for x in passos if x["os"] == "2181"] == ["os_concluida", "os_criada"]
    assert [x["titulo"] for x in passos if x["os"] == "9000"] == ["OS 9000 cancelada no Fracttal"]
    assert len(passos) == 5


def test_fonte_que_falha_vira_erro_e_o_resto_vem(mesa, cliente, monkeypatch):
    mesa["os"] = [OS_ALFA]

    def cai(forcar=False):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(O, "ler", cai)
    g = _gaveta(cliente, 1).get_json()
    assert set(g["erros"]) == {"comentarios_os"} and "RuntimeError" in g["erros"]["comentarios_os"]
    assert [p["tipo"] for b in g["linha_do_tempo"] for p in b["passos"]] == ["os_criada"]
    # a fonte pendurada: cada uma tem o seu prazo, a que não responde vem vazia com o erro, e a gaveta não espera por ela
    monkeypatch.setattr(O, "ler", lambda forcar=False: {"eventos": [], "lido_em": 1.0, "erro": ""})
    monkeypatch.setattr(LT, "PRAZO_S", 0.3)
    # a fonte fica pendurada até o teste soltar (no máximo 30 s): a gaveta tem que voltar ANTES, e com folga larga para
    # máquina lenta (R31 da revisão final, 04/12/2026: o "< 1,8 s contra um sleep de 2 s" quebrava por um triz)
    solta = threading.Event()
    monkeypatch.setattr(EC, "ler", lambda forcar=False: solta.wait(30) and {"eventos": [], "lido_em": 1.0, "erro": ""})
    t = time.monotonic()
    try:
        g = _gaveta(cliente, 1).get_json()
        assert time.monotonic() - t < 15 and not solta.is_set()
    finally:
        solta.set()
    assert set(g["erros"]) == {"avulsos"} and "sem resposta" in g["erros"]["avulsos"]
    assert [p["tipo"] for b in g["linha_do_tempo"] for p in b["passos"]] == ["os_criada"]


def test_as_fontes_leem_so_as_os_do_caso(mesa, app):
    # os comentários das OS pelo id da OS (o `wid`) ou pelo nº; o de outra OS e a classificação não entram; o comentário
    # cuja cifra não abre conta, para a gaveta dizer
    def item(wid, folio, texto, dia, autor="Pessoa Um"):
        return {"os_": {"wid": wid, "folio": folio, "codigo": "ALF100-ESTM1"}, "autor": autor, "texto": texto,
                "quando": datetime(2026, 10, dia, 12, 0, tzinfo=timezone.utc), "origem_id": f"c{wid}{dia}", "nota": "sim"}
    O.importar_comentarios([item(501, "18431", "Sem comunicação desde ontem", 20),
                            item(503, "18433", "Piranômetro trocado", 22, autor="Pessoa Dois"),
                            item(999, "9", "De outra usina", 23)], "teste")
    O.classificar({"wid": 501, "folio": "18431", "codigo": "ALF100-ESTM1"}, 2, None, PESSOA_A, True)
    f = LT.fontes({"id": 1, "nomes": [ALFA]}, {"18431", "18433"}, {"501": "18431", "503": "18433"})
    assert [(c["os"], c["nome"], c["texto"]) for c in f["comentarios_os"]] == [
        ("18433", "Pessoa Dois", "Piranômetro trocado"), ("18431", "Pessoa Um", "Sem comunicação desde ontem")]
    assert f["erro_comentarios_os"] == "" and f["ilegiveis"] == 0
    assert {k for k in f if k.startswith("erro_")} == {"erro_comentarios_os", "erro_marcas", "erro_avulsos", "erro_demandas"}


# ── as ações pela rota ────────────────────────────────────────────────────────────────────────────────────────────────
def test_post_mover_grava_e_o_conflito_e_409(mesa, cliente):
    mesa["os"] = [OS_ALFA]
    r = _post(cliente, 1, {"acao": "mover", "de": "abe", "para": "con"})
    assert r.status_code == 200
    assert r.get_json() == {"ok": True, "mensagem": "Usina Alfa: Aberto → Em conferência", "ir": None}
    assert _tipos(1) == ["movido"] and retrato.retrato().casos[1].estado == "con"
    # a página velha (o cartão ainda no Aberto): 409, a página recarrega; nada gravado
    r = _post(cliente, 1, {"acao": "mover", "de": "abe", "para": "tra"})
    assert r.status_code == 409 and "Em conferência" in r.get_json()["erro"] and "janela" not in r.get_json()
    assert _tipos(1) == ["movido"]
    # soltar no Resolvido pede a janela; o sugerido solto no Aberto, a do Confirmar
    r = _post(cliente, 1, {"acao": "mover", "de": "con", "para": "res"})
    assert r.status_code == 409 and r.get_json()["janela"] == "resolver"
    acoes.apontar(2, "Sem leitura", PESSOA_A)
    r = _post(cliente, 2, {"acao": "mover", "de": "sug", "para": "abe"})
    assert r.status_code == 409 and r.get_json()["janela"] == "confirmar"
    # a recusa é 400 com o texto (soltar no Sugerido)
    r = _post(cliente, 1, {"acao": "mover", "de": "con", "para": "sug"})
    assert r.status_code == 400 and "Sugerido" in r.get_json()["erro"]


def test_o_confirmar_abrindo_a_os_devolve_o_criar_os(mesa, cliente):
    acoes.apontar(2, "Sem leitura desde segunda", PESSOA_A)
    r = _post(cliente, 2, {"acao": "confirmar", "modo": "abrir", "etm": "bet200-estm2"})
    assert r.status_code == 200
    j = r.get_json()
    assert j["mensagem"].startswith("Caso confirmado")
    assert _criar_os(j["ir"]) == {"ativo": "BET200-ESTM2", "observacao": "Caso de ETM · Usina Beta: Sem leitura desde segunda"}
    assert _tipos(2) == ["apontado", "confirmado", "etm_escolhida"]
    # a gaveta do caso confirmado (sem OS ainda) oferece a mesma OS pai, com a mesma observação, e a filha só com a pai
    livro.limpar()
    g = _gaveta(cliente, 2).get_json()
    assert g["estado"] == "abe" and g["oss"] == []
    assert _criar_os(g["criar_os"]["pai"]) == {"ativo": "BET200-ESTM2",
                                               "observacao": "Caso de ETM · Usina Beta: Sem leitura desde segunda"}
    assert g["criar_os"]["filha"] == {}


def test_post_de_fora_do_setor_e_403_menos_comentar(mesa, cliente):
    mesa["os"] = [OS_ALFA]
    mesa["acesso"] = DE_FORA
    for corpo in ({"acao": "mover", "de": "abe", "para": "tra"}, {"acao": "resolver", "texto": "ok"},
                  {"acao": "diagnostico", "diagnostico_id": 3}, {"acao": "ligar_os", "os_folio": "18500"},
                  {"acao": "confirmar", "modo": "sem"}, {"acao": "reabrir"}):
        r = _post(cliente, 1, corpo, quem=PESSOA_B)
        assert r.status_code == 403 and r.get_json()["erro"] == acoes.SO_O_SETOR, corpo
    assert _tipos(1) == [] and mesa["pedidos"] == []    # nem o Fracttal foi lido para a OS do "ligar"
    r = _post(cliente, 1, {"acao": "comentar", "texto": "Vi a estação apagada na visita"}, quem=PESSOA_B)
    assert r.status_code == 200 and r.get_json()["mensagem"] == "Comentário salvo no caso."
    assert _tipos(1) == ["comentario"]
    # o comentário sem a pessoa do login é recusa (400), não permissão
    r = _post(cliente, 1, {"acao": "comentar", "texto": "oi"}, quem={})
    assert r.status_code == 400 and "login" in r.get_json()["erro"]


def test_post_confere_a_origem_e_aceita_so_json(mesa, cliente):
    mesa["os"] = [OS_ALFA]
    r = _post(cliente, 1, {"acao": "comentar", "texto": "oi"}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    c = _como(cliente, PESSOA_A)
    r = c.post(f"{URL}/caso/{_cid(1)}", data={"acao": "comentar", "texto": "oi"}, headers=SAME)
    assert r.status_code == 400
    assert c.post(f"{URL}/caso/{_cid(1)}", json=["comentar"], headers=SAME).status_code == 400
    assert c.post(f"{URL}/apontar", json={"usina_id": 1, "texto": "x"}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.post(f"{URL}/apontar", data={"usina_id": 1, "texto": "x"}, headers=SAME).status_code == 400
    assert _tipos(1) == []


def test_o_livro_que_nao_grava_e_503_com_a_frase(mesa, cliente, monkeypatch):
    # a recusa do livro (a aba que não veio na releitura) e a rede caída não viram 500: a pessoa lê o que houve
    mesa["os"] = [OS_ALFA]

    def recusa(faz):
        raise livros.GravacaoRecusada("nexus_etm_casos: os eventos não vieram na leitura do banco")
    # as ações gravam pelo `gravar_com_catalogo` (05/12/2026: o diagnóstico novo vai junto); o Apontar, pelo `gravar_com`
    monkeypatch.setattr(livro, "gravar_com", recusa)
    monkeypatch.setattr(livro, "gravar_com_catalogo", recusa)
    r = _post(cliente, 1, {"acao": "comentar", "texto": "oi"})
    assert r.status_code == 503
    assert r.get_json()["erro"].startswith("O livro dos casos não respondeu agora") and "tente de novo" in r.get_json()["erro"]
    r = _como(cliente, PESSOA_A).post(f"{URL}/apontar", json={"usina_id": 2, "texto": "Sem sinal"}, headers=SAME)
    assert r.status_code == 503 and r.get_json()["erro"].startswith("O livro dos casos não respondeu agora")

    def rede(faz):
        raise requests.ConnectionError("o banco não atendeu")
    monkeypatch.setattr(livro, "gravar_com", rede)
    monkeypatch.setattr(livro, "gravar_com_catalogo", rede)
    r = _post(cliente, 1, {"acao": "comentar", "texto": "oi"})
    assert r.status_code == 503 and r.get_json()["erro"] == (
        "O livro dos casos não respondeu agora (ConnectionError); tente de novo em instantes.")


def test_o_erro_do_nexus_nao_culpa_o_livro(mesa, cliente, monkeypatch, caplog):
    # R22 (revisão da Task 11): um bug nosso (o KeyError dentro de uma regra) não vira "o livro não respondeu, tente de
    # novo": a pessoa lê um texto neutro em JSON (500, nunca o traceback) e o registro guarda o traceback
    mesa["os"] = [OS_ALFA]

    def bug(faz):
        raise KeyError("estado_para")
    monkeypatch.setattr(livro, "gravar_com", bug)
    monkeypatch.setattr(livro, "gravar_com_catalogo", bug)
    caplog.set_level("ERROR")
    for r in (_post(cliente, 1, {"acao": "comentar", "texto": "oi"}),
              _como(cliente, PESSOA_A).post(f"{URL}/apontar", json={"usina_id": 2, "texto": "Sem sinal"}, headers=SAME)):
        assert r.status_code == 500 and r.is_json
        assert r.get_json() == {"erro": "Não deu para fazer isso agora por um erro do Nexus; a equipe foi avisada pelo "
                                        "registro."}
        assert "Traceback" not in r.get_data(as_text=True) and "KeyError" not in r.get_data(as_text=True)
    falhas = [x for x in caplog.records if x.exc_info and x.exc_info[0] is KeyError]
    assert len(falhas) == 2


def test_apontar_pela_rota(mesa, cliente):
    # quem é de fora aponta (com a pessoa do login): o caso entra em Sugerido e a página abre a gaveta dele
    mesa["acesso"] = DE_FORA
    c = _como(cliente, PESSOA_B)
    html = c.get(URL).get_data(as_text=True)
    usinas = json.loads(html.split('<script type="application/json" id="etm-usinas">', 1)[1].split("</script>", 1)[0])
    assert {"id": 2, "rotulo": "Usina Beta · Cliente X"} in usinas and len(usinas) == 3
    r = c.post(f"{URL}/apontar", json={"usina_id": 2, "texto": "Piranômetro coberto de poeira"}, headers=SAME)
    assert r.status_code == 200
    j = r.get_json()
    assert j["ok"] is True and j["caso_id"] == _cid(2) and "Sugerido" in j["mensagem"]
    assert retrato.retrato().casos[2].estado == "sug"
    # a usina fora do cadastro e o texto vazio são recusas; sem a pessoa do login também
    assert c.post(f"{URL}/apontar", json={"usina_id": 77, "texto": "x"}, headers=SAME).status_code == 400
    assert c.post(f"{URL}/apontar", json={"usina_id": 1, "texto": "  "}, headers=SAME).status_code == 400
    r = _como(cliente, {}, admin=True).post(f"{URL}/apontar", json={"usina_id": 1, "texto": "x"}, headers=SAME)
    assert r.status_code == 400 and "login" in r.get_json()["erro"]
    assert _tipos(2) == ["apontado"] and _tipos(1) == []


# ── a regra R6: o chat da usina e o comentário avulso saíram (a gaveta do caso os substitui) ─────────────────────────
def test_as_rotas_do_chat_da_usina_sairam(mesa, cliente):
    c = _como(cliente, PESSOA_A)
    assert c.get(f"{URL}/usina/comentarios", query_string={"usina": ALFA}).status_code == 404
    assert c.post(f"{URL}/usina/comentar", json={"usina": ALFA, "texto": "oi"}, headers=SAME).status_code in (404, 405)
    assert c.get(f"{URL}/usina/demanda", query_string={"usina": ALFA}).status_code != 404     # a Nova demanda fica


# ── a página: as janelas e as funções puras do etm-casos.js ──────────────────────────────────────────────────────────
def test_a_pagina_tem_a_gaveta_e_as_janelas(mesa, cliente):
    mesa["os"] = [OS_ALFA]
    html = _como(cliente, PESSOA_A).get(URL).get_data(as_text=True)
    for i in ("q-det", "j-confirmar", "j-resolver", "j-apontar", "j-campo", "j-concluir", "j-demanda"):
        assert f'id="{i}"' in html, i
    assert 'id="etm-aviso"' in html and 'popover="manual"' in html
    assert "<select" not in html                       # filtro e escolha sempre digitáveis (Levi, 25/11/2026)
    # as listas digitáveis estão na página antes do lista-sugestoes.js (ele liga só os campos que já existem)
    assert html.index('id="j-apontar-usina"') < html.index("lista-sugestoes.js")
    assert html.index('id="e-com-em"') < html.index("lista-sugestoes.js")


def _node():
    node = shutil.which("node")
    if not node:
        pytest.skip("sem o node nesta máquina")
    return node


def _no_node(script: str, *args) -> dict:
    r = subprocess.run([_node(), "-e", script, str(JS), *args], capture_output=True, text=True, encoding="utf-8",
                       timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_moverPara_e_os_avisos_no_node():
    # o etm-casos.js carrega no node sem `document`: as funções de página só ligam com a página presente
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify({
      mover: [["abe", "con"], ["sug", "abe"], ["con", "res"], ["res", "abe"], ["abe", "sug"], ["tra", "tra"]]
        .map(([de, para]) => E.soltar(de, para)),
      aviso: E.avisoMovido("Usina Alfa", "abe", "con"),
      destinos: [E.destinos("abe"), E.destinos("con"), E.destinos("sug"), E.destinos("res")],
      esc: E.esc(`<b a="1">'&`),
      busca: [E.buscaComCaso("?estado=Aberto&caso=velho", "abc"), E.buscaComCaso("?caso=x", ""), E.buscaComCaso("", "abc")]
    }));
    """
    d = _no_node(script)
    assert d["mover"] == [
        {"tipo": "post", "dados": {"acao": "mover", "de": "abe", "para": "con"}},
        {"tipo": "janela", "janela": "confirmar"},
        {"tipo": "janela", "janela": "resolver"},
        {"tipo": "post", "dados": {"acao": "mover", "de": "res", "para": "abe"}},
        {"tipo": "aviso", "aviso": "O Sugerido é a entrada do robô e de quem aponta: o caso confirmado não volta para lá."},
        {"tipo": "nada"}]
    assert d["aviso"] == "Usina Alfa: Aberto → Em conferência"
    assert d["destinos"] == [["tra", "con"], ["abe", "tra"], [], []]
    assert d["esc"] == "&lt;b a=&quot;1&quot;&gt;&#39;&amp;"
    assert d["busca"] == ["?estado=Aberto&caso=abc", "", "?caso=abc"]


def test_a_gaveta_desenhada_no_node_escapa_o_texto_e_mostra_so_o_que_a_pessoa_pode(mesa, cliente):
    # o JSON de verdade (a rota) desenhado pelo etm-casos.js: o texto do servidor entra escapado, e quem é de fora não vê
    # botão de ação nenhum (só o comentário, que fica fora do corpo da gaveta)
    _em_tratamento(mesa)
    _post(cliente, 1, {"acao": "comentar", "texto": TEXTO_PERIGOSO})
    dentro = _gaveta(cliente, 1).get_json()
    mesa["acesso"] = DE_FORA
    fora = _gaveta(cliente, 1, quem=PESSOA_B).get_json()
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, gs = JSON.parse(process.argv[2]);
    process.stdout.write(JSON.stringify(gs.map(g => ({corpo: E.htmlGaveta(g, {pessoa: true}), linha: E.htmlLinha(g)}))));
    """
    (d, f) = _no_node(script, json.dumps([dentro, fora]))
    assert "<script>alert" not in d["linha"] and "&lt;script&gt;alert(1)&lt;/script&gt;" in d["linha"]
    assert "Usina Alfa" in d["corpo"] and "OS 18450" in d["corpo"] and 'data-acao="resolver"' in d["corpo"]
    assert 'data-concluir="18431"' in d["corpo"] and 'data-concluir="18500"' not in d["corpo"]
    assert 'data-mover="tra"' not in d["corpo"] and 'data-mover="con"' in d["corpo"]
    assert "data-acao=" not in f["corpo"] and "data-concluir" not in f["corpo"] and "data-mover" not in f["corpo"]
    assert "Ciclo 1 · aberto em 25/11" in d["linha"]


def test_o_diagnostico_digitado_vira_o_pedido_certo_no_node():
    """Levi, 05/12/2026: o diagnóstico da lista vai pelo id; o nome que não existe só vai como novo quando a pessoa
    escolheu "Adicionar «nome» como diagnóstico" (o `data-novo-escolhido` do campo); o Resolver pede um diagnóstico e um
    comentário, com a frase do servidor."""
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, l = [[1, "Falha de Equipamento"], [3, "Sujidade"], [5, "Cabo rompido"]];
    process.stdout.write(JSON.stringify({
      diag: [E.pedidoDoDiagnostico(l, "sujidade", ""), E.pedidoDoDiagnostico(l, " CABO  rompido", ""),
             E.pedidoDoDiagnostico(l, "Sensor solto", "Sensor solto"), E.pedidoDoDiagnostico(l, "Sensor solto", ""),
             E.pedidoDoDiagnostico(l, "Sensor solto", "Sensor"), E.pedidoDoDiagnostico(l, "  ", "")],
      res: [E.dadosDoResolver(l, "", "", "trocado"), E.dadosDoResolver(l, "Sujidade", "", "  "),
            E.dadosDoResolver(l, "Sujidade", "", " trocado "), E.dadosDoResolver(l, "Sensor solto", "Sensor solto", "x"),
            E.dadosDoResolver(l, "Sensor solto", "", "x")]
    }));
    """
    d = _no_node(script)
    nao_esta = 'O diagnóstico «Sensor solto» não está na lista: escolha um dela ou use "Adicionar «Sensor solto» como '                'diagnóstico".'
    assert d["diag"] == [{"diagnostico_id": 3}, {"diagnostico_id": 5}, {"nome": "Sensor solto", "novo": True}, nao_esta,
                         nao_esta, None]
    assert d["res"] == ["Escolha o diagnóstico: o Resolver pede um diagnóstico e um comentário.",
                        "Escreva o que resolveu o caso: o Resolver pede um diagnóstico e um comentário.",
                        {"acao": "resolver", "texto": "trocado", "diagnostico_id": 3},
                        {"acao": "resolver", "texto": "x", "nome": "Sensor solto", "novo": True}, nao_esta]


def test_a_janela_do_resolver_tem_o_diagnostico_digitavel(mesa, cliente):
    html = _como(cliente, PESSOA_A).get(URL).get_data(as_text=True)
    jan = html.split('id="j-resolver"', 1)[1].split("</dialog>", 1)[0]
    assert 'id="j-resolver-diag"' in jan and 'data-lista="etm-l-vazia"' in jan
    assert 'data-novo="Adicionar «{}» como diagnóstico"' in jan
    assert html.index('id="j-resolver-diag"') < html.index("lista-sugestoes.js")


# browser check, 04/12/2026: a sessão encerrada desenhava a gaveta vazia. A página falsa abaixo roda o etm-casos.js de
# verdade no node; o fetch responde como o navegador depois do 302 do portão para /entrar (redirected, 200, HTML do login)
_PAGINA_FALSA = """
const textoDe = n => n == null ? "" : (n.__t !== undefined ? n.__t : "") + (n.__filhos || []).map(textoDe).join("");
function falso(extra) {
  const alvo = Object.assign({__t: "", __filhos: [], classList: {toggle() {}, add() {}, remove() {}, contains() { return false; }},
    style: {}, dataset: {}, appendChild(c) { this.__filhos.push(c); return c; },
    replaceChildren(...cs) { this.__filhos = cs; this.__t = ""; },
    set textContent(v) { this.__t = String(v); this.__filhos = []; }, get textContent() { return textoDe(this); },
    getAttribute() { return null; },
    querySelector(q) { return nos[q] || (nos[q] = falso()); }, setAttribute() {}, addEventListener() {}, matches() { return false; }}, extra || {});
  return new Proxy(alvo, {get(o, k) {
    if (k in o) return o[k];
    if (typeof k === "symbol") return undefined;
    if (k === "open" || k === "hidden" || k === "value" || k === "disabled") return o["__" + String(k)];
    return function () { return falso(); };
  }, set(o, k, v) { o[k] = v; return true; }});
}
var nos = {"etm-dados": falso({__t: '{"casos": {}}'})};
global.document = {getElementById: id => nos[id] || (nos[id] = falso()), createElement: () => falso(),
  createTextNode: t => ({__t: String(t)}), contains: () => true, body: falso(), addEventListener() {}};
global.location = {search: "", hash: "", pathname: "/t/performance/etm", href: "", replaceArgs: [],
  replace(u) { this.replaceArgs.push(u); }};
global.history = {replaceState() {}};
const guardado = {};
global.sessionStorage = {getItem: k => guardado[k] || null, setItem: (k, v) => { guardado[k] = v; }, removeItem() {}};
const SESSAO_FIM = {redirected: true, url: "http://nexus.teste/entrar?next=%2Ft%2Fperformance%2Fetm%2Fcaso%2Fx", status: 200,
  ok: true, text: () => Promise.resolve("<!doctype html><html><body>Entrar</body></html>")};
global.fetch = () => Promise.resolve(SESSAO_FIM);
require(process.argv[1]);
const E = globalThis.EtmCasos;
const tudo = () => Object.values(nos).map(textoDe).join(" | ");
"""


def test_gaveta_com_sessao_encerrada_diz_isso_e_nao_desenha_vazio():
    script = _PAGINA_FALSA + """
    E.abrirCaso("x");
    setTimeout(() => process.stdout.write(JSON.stringify({texto: tudo(), pedir: null})), 50);
    """
    d = _no_node(script)
    assert "Sua sessão no Nexus acabou. Entre de novo; nada foi salvo nesta tentativa." in d["texto"]
    assert "Nenhuma OS no ciclo" not in d["texto"] and "Nada na linha do tempo" not in d["texto"]


def test_acao_com_sessao_encerrada_nao_diz_salvo_nem_recarrega():
    script = _PAGINA_FALSA + """
    E.postar({acao: "comentar", texto: "oi"}, {caso: "x", usina: "Usina Alfa"});
    setTimeout(() => process.stdout.write(JSON.stringify({texto: tudo(), recarregou: location.replaceArgs.length,
      aviso: guardado["etm-casos-aviso"] || null})), 50);
    """
    d = _no_node(script)
    assert d["recarregou"] == 0 and d["aviso"] is None
    assert "Salvo." not in d["texto"] and "Sua sessão no Nexus acabou" in d["texto"]


def test_resposta_json_normal_e_a_recusa_do_servidor_seguem_como_antes():
    script = """
    require(process.argv[1]);
    const L = globalThis.EtmCasos.lerResposta;
    const ok = {ok: true, status: 200, redirected: false, url: "http://n/t/x"};
    const ruim = {ok: false, status: 500, redirected: false, url: "http://n/t/x"};
    process.stdout.write(JSON.stringify([L(ok, '{"a": 1}').j, L(ok, "{}").r.ok, L(ruim, "<html>").r.status,
      L(ruim, "<html>").j, L({ok: true, status: 200, redirected: true, url: "http://n/nx/entrar?next=%2F"}, "{}").r.status]));
    """
    assert _no_node(script) == [{"a": 1}, True, 500, {}, 401]
