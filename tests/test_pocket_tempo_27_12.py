"""O Tempo real no Nexus Pocket (27/12/2026, `nexus/pocket/tempo.py`): a cor é a da plataforma, o texto de cada situação, a
ligação ao Registro mestre, a rota e o portão dela. A plataforma é de mentira (nada de rede) e as usinas são inventadas."""
import datetime as dt
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_campo_visao import banco  # noqa: F401  (fixture)
from test_setor_telas import ANA, CAIO, DADOS, _como, _salvar, _sem_copias, setores  # noqa: F401  (fixtures)

from nexus.cadastro import setor_ids as SID
from nexus.campo import visao, visao_cliente as VC
from nexus.performance import ponte
from nexus.pocket import tempo as T

ROTA = "/t/performance/sala-de-controle/pocket"
AGORA = dt.datetime(2026, 12, 27, 10, 42, tzinfo=T._BRT)
SEM_SOL = "Sem sol na usina (fora da janela solar) — nada a julgar ao vivo"
COS = {"lido": "10:38", "kw": 850.0, "inv_on": 10, "inv_tot": 10, "antes": "sem_comm", "loggers": []}


def _u(nome, pid, status="ok", causa="Normal", **k):
    return {"usina": nome, "plant_id": pid, "status": status, "causa": causa, "strings_faltando": 0, "qtd_inversores": 12, "inv_off": 0,
            "ultima_leitura": "2026-12-27 10:40:12", "trk_parados": 0, "trk_com_os": 0, "etm": [], "fora_da_fonte": False, **k}


def _p(pid, nome, status="ok", causa="Normal", **k):
    return {"plant_id": pid, "nome": nome, "status": status, "causa": causa, "ultima_leitura": "2026-12-27 10:40:00",
            "strings_faltando": 0, "trk_parados": 0, "trk_com_os": 0, **k}


# ── o texto de cada situação: as causas são as que a plataforma escreve ──────────────────────────────────────────
@pytest.mark.parametrize("status, causa, k, st, texto", [
    ("ok", "Normal", {}, "ok", ""),
    ("ok", "Normal", {"trk_parados": 4}, "ok", "4 trackers parados"),
    ("ok", SEM_SOL, {"trk_parados": 2}, "sem_sol", ""),
    ("ok", "Baixa irradiância", {}, "ok", "Pouca luz agora"),
    ("ok", "Sem visão por string (combiner não exposta)", {}, "ok", ""),
    ("ok", "Normal", {"tabela_de": "08:15"}, "ok", "Leitura das 08:15"),
    ("atencao", "1 string(s) abaixo do esperado", {"strings_faltando": 1}, "atencao", "1 string abaixo do esperado"),
    # o inv_off é da montagem: quem conta os parados de agora é a causa
    ("critico", "1 inversor(es) parado(s) · 6 string(s) abaixo do esperado", {"strings_faltando": 6, "inv_off": 3, "trk_parados": 1}, "critico",
     "1 inversor parado, 6 strings abaixo do esperado, 1 tracker parado"),
    ("critico", "Baixa irradiância · 1 inversor(es) desligado(s)", {}, "critico", "1 inversor parado"),
    ("critico", "Inversor 1.3 a 61 % do padrão de 98 % (-37 pp, ontem) · +1 inversor(es) abaixo do padrão", {}, "critico",
     "Inversor 1.3 rendeu abaixo do padrão dele ontem, e mais 1"),
    ("sem_producao", "Sem produção · 12/12 inversores parados", {"inv_off": 3}, "sem_producao", "Usina parada, 12 de 12 inversores sem gerar"),
    ("sem_producao", "Usina sem produção", {}, "sem_producao", "Usina parada"),
    ("sem_comm", "Sem comunicação", {"ultima_leitura": "2026-12-27 06:12:00"}, "sem_comm", "Sem leitura desde 06:12"),
    ("sem_comm", "Sem comunicação", {"ultima_leitura": "2026-12-26 16:12:00"}, "sem_comm", "Sem leitura desde 26/12 16:12"),
    ("sem_comm", "Sem comunicação", {"ultima_leitura": "2026-12-27T07:05:00"}, "sem_comm", "Sem leitura desde 07:05"),
    ("sem_comm", "Sem comunicação", {"ultima_leitura": None}, "sem_comm", "Sem leitura"),
    ("sem_comm", "A API PV não respondeu agora · última leitura 09:50", {"fonte_sem_resposta": True}, "sem_comm", "A fonte não respondeu agora"),
    # a Performance não leu a usina porque a SunOp está pausada (domingo, teto do dia): não é a usina que calou
    ("sem_comm", "SunOp pausada (domingo) · última leitura 26/12 23:38",
     {"fonte_pausada": "SunOp pausada (domingo)", "ultima_leitura": "2026-12-26 23:38:00"}, "sem_comm",
     "SunOp pausada (domingo), última leitura 26/12 23:38"),
    ("sem_comm", "A API PV deixou de listar esta usina · última leitura em 20/12 16:10", {}, "sem_comm", "A fonte deixou de listar esta usina"),
    ("desligada", "Usina desligada · OS 12345 de religamento aberta", {}, "desligada", "OS 12345 de religamento aberta"),
    ("desligada", "Usina desligada", {}, "desligada", ""),
    ("ok", "API PV sem resposta agora (última leitura 09:50) · o COS lê 10/10 inversores, 850 kW às 10:38", {"via_cos": COS}, "ok", "Lida pelo COS às 10:38"),
    (None, None, {"ultima_leitura": None}, "sem_comm", "Sem leitura"),                       # sem status nunca vira verde
])
def test_o_texto_de_cada_situacao(status, causa, k, st, texto):
    x = T._linha([_u("Usina X", 1, status, causa, **k)], AGORA)
    assert (x["st"], x["texto"]) == (st, texto)


def test_o_motivo_comprido_sai_cortado_e_inteiro_no_det():
    motivo = "Aguarda a concessionária religar a cabine depois da troca do relé de proteção, sem data confirmada até aqui " + "x" * 60
    x = T._linha([_u("Usina X", 1, "desligada", "Usina desligada · " + motivo)], AGORA)
    assert len(x["texto"]) <= T.LINHA_MAX and x["texto"].endswith("…") and x["det"] == motivo
    assert "det" not in T._linha([_u("Usina X", 1, "desligada", "Usina desligada · OS 1 de religamento aberta")], AGORA)
    x = T._linha([_u("Usina X", 1, "sem_comm", "Sem comunicação · o logger do COS sem leitura agora")], AGORA)
    assert x["det"] == "O logger do COS sem leitura agora"


def test_a_usina_de_tres_plantas_diz_quantas_estao_sem_leitura():
    x = T._linha([_u("Usina X", 1, "sem_comm", "Sem comunicação", partes=[_p(2, "X 2"), _p(1, "X 1", "sem_comm", "Sem comunicação"), _p(3, "X 3")])], AGORA)
    assert x["texto"] == "1 de 3 plantas sem leitura"
    assert [(p["pid"], p["nome"], p["st"], p["u"]) for p in x["plantas"]] == [("1", "X 1", "sem_comm", "Usina X"), ("2", "X 2", "ok", "Usina X"), ("3", "X 3", "ok", "Usina X")]


# ── a ligação ao Registro mestre ─────────────────────────────────────────────────────────────────────────────────
def _base(fichas, plant):
    return SimpleNamespace(por_id=fichas, nome_cliente={9: "Cliente A"},
                           de_para=[{"usina_id": i, "sistema": "Plataforma · plant_id", "chave_externa": c} for i, c in plant])


def _nomes(**de):
    return SimpleNamespace(usina=lambda n, *_a: (de.get(n), "nome do cadastro"))


def test_liga_pelo_plant_id_depois_pelo_nome_e_o_resto_nao_some():
    b = _base({41: {"nome": "Serra Alta", "cliente_id": 9}, 42: {"nome": "Boa Vista", "cliente_id": 9}, 43: {"nome": "Velha", "excluido": "sim"},
               44: {"nome": "Rio Manso"}, 45: {"nome": "Rio Bravo"}, 46: {"nome": "Nova"}},
              [(41, "21480.0"), (43, "5"), (43, "8"), (44, "777"), (45, "777"), (99, "6")])
    d = T.montar([_u("SERRA ALTA I", 21480), _u("Boa", 999), _u("Da Excluída", 5), _u("Trocada", 8), _u("Antiga", 998), _u("De Duas", 777),
                  _u("Ficha Que Não Existe", 6)], b, _nomes(Boa=42, Antiga=43, Trocada=46), AGORA)
    assert [(x["id"], x["nome"], x["cliente"]) for x in d["usinas"]] == [(42, "Boa Vista", "Cliente A"), (46, "Nova", ""), (41, "Serra Alta", "Cliente A")]
    # a ficha excluída não recebe leitura, nem pelo plant_id nem pelo nome; a chave de duas usinas e a de ficha que não existe também não
    assert [x["nome"] for x in d["sem_ligacao"]] == ["Antiga", "Da Excluída", "De Duas", "Ficha Que Não Existe"] and d["contagens"]["total"] == 7


def test_duas_linhas_da_plataforma_na_mesma_usina_vale_a_pior_e_soma_so_a_mesma_fonte():
    b = _base({41: {"nome": "Serra Alta", "cliente_id": 9}}, [(41, "1"), (41, "2"), (41, "3")])
    us = [_u("Serra Alta 1", 1, "atencao", "2 string(s) abaixo do esperado", strings_faltando=2, trk_parados=1, fonte_id="thopen-pv"),
          _u("Serra Alta 2", 2, "critico", "1 inversor(es) parado(s) · 6 string(s) abaixo do esperado", strings_faltando=6, trk_parados=3, fonte_id="thopen-pv"),
          _u("Serra Alta", 3, "ok", strings_faltando=0, trk_parados=9, fonte_id="axis")]
    x, = T.montar(us, b, _nomes(), AGORA)["usinas"]
    assert (x["st"], x["sf"], x["trk"]) == ("critico", 8, 4)
    # cada metade diz o dela, a pior primeiro: a frase da pior, sozinha, parecia a usina inteira
    assert x["texto"] == ("Serra Alta 2: 1 inversor parado, 6 strings abaixo do esperado, 3 trackers parados; "
                          "Serra Alta 1: 2 strings abaixo do esperado, 1 tracker parado")
    assert [(p["f"], p["pid"], p["u"]) for p in x["plantas"]] == [("thopen-pv", "2", "Serra Alta 2"), ("thopen-pv", "1", "Serra Alta 1"), ("axis", "3", "Serra Alta")]


def test_a_metade_parada_nao_vira_a_usina_inteira_sem_geracao():
    """A planta do lado gerava, e o cartão dizia só "Sem geração": quem lia mandava alguém para a usina errada."""
    b = _base({41: {"nome": "Serra Alta", "cliente_id": 9}}, [(41, "1"), (41, "2")])
    us = [_u("Serra Alta 1", 1, "ok", fonte_id="cgc"), _u("Serra Alta 2", 2, "critico", "3 inversor(es) parado(s)", fonte_id="cgc")]
    x, = T.montar(us, b, _nomes(), AGORA)["usinas"]
    assert (x["st"], x["texto"]) == ("critico", "Serra Alta 2: 3 inversores parados")
    x, = T.montar([_u("Serra Alta 1", 1, "ok", fonte_id="cgc", trk_parados=4), us[1]], b, _nomes(), AGORA)["usinas"]
    assert (x["trk"], x["texto"]) == (4, "Serra Alta 2: 3 inversores parados; Serra Alta 1: 4 trackers parados")
    x, = T.montar([us[0], _u("Serra Alta 2", 2, "ok", fonte_id="cgc")], b, _nomes(), AGORA)["usinas"]
    assert (x["st"], x["texto"]) == ("ok", "")


def test_as_plantas_de_uma_linha_que_sao_usinas_diferentes_viram_duas():
    b = _base({41: {"nome": "Vale 1"}, 42: {"nome": "Vale 2"}}, [(41, "1"), (42, "2")])
    u = _u("Vale", 1, "atencao", "2 string(s) abaixo do esperado", strings_faltando=2, partes=[_p(1, "Vale 1"), _p(2, "Vale 2", "atencao", "2 string(s) abaixo do esperado", strings_faltando=2)])
    assert [(x["nome"], x["st"], x["sf"]) for x in T.montar([u], b, _nomes(), AGORA)["usinas"]] == [("Vale 2", "atencao", 2), ("Vale 1", "ok", 0)]


def test_a_usina_que_vem_em_duas_linhas():
    """A pior planta mudou depois da montagem: vem a linha velha (com as partes) e a de agora (sem `fora_da_fonte`)."""
    velha = _u("Serra Alta", 1, "critico", "1 inversor(es) parado(s)", trk_parados=3, partes=[_p(1, "Serra Alta 1", "critico", "1 inversor(es) parado(s)"), _p(2, "Serra Alta 2")])
    nova = _u("Serra Alta", 2, "atencao", "2 string(s) abaixo do esperado", strings_faltando=2)
    nova.pop("fora_da_fonte")
    d = T.montar([velha, nova], _base({41: {"nome": "Serra Alta"}}, [(41, "1"), (41, "2")]), _nomes(), AGORA)
    x, = d["usinas"]
    assert (x["st"], x["sf"], x["trk"], x["texto"]) == ("atencao", 2, 3, "2 strings abaixo do esperado, 3 trackers parados")
    assert x["plantas"] == [{"f": "", "pid": "2", "u": "Serra Alta", "nome": "Serra Alta 2"}, {"f": "", "pid": "1", "u": "Serra Alta", "nome": "Serra Alta 1"}]
    assert d["contagens"]["total"] == 1


# ── a leitura ────────────────────────────────────────────────────────────────────────────────────────────────────
ENTRADA = {"cache_ts": "10:21:33", "strings_ts": "10:42:10", "idade_s": 1237, "grupos": [
    {"cliente": "Cliente A", "fonte": "API PV", "fonte_id": "thopen-pv", "usinas": [
        _u("Serra Alta", 21480, "critico", "1 inversor(es) parado(s) · 6 string(s) abaixo do esperado", strings_faltando=6), _u("Usina Sem Dono", 5)]},
    {"cliente": "Cliente B", "fonte": "RenoGrid", "fonte_id": "renogrid", "usinas": [_u("Vale Claro", "9001")]},
    {"cliente": "Sal Energia", "fonte": "Sal Energia", "fonte_id": "salenergia", "usinas": [_u("Fonte Muda", 77, "sem_comm", "Sem comunicação")]}]}


class Resposta:
    def __init__(self, corpo, status=200, marca="1"):
        self.corpo, self.status_code, self.headers = corpo, status, {"X-Nexus-Leitura-Ok": marca} if marca else {}

    def json(self):
        return self.corpo


@pytest.fixture
def leitura(monkeypatch):
    class Relogio(dt.datetime):
        agora = AGORA

        @classmethod
        def now(cls, tz=None):
            return cls.agora
    livros = {"usinas": [{"usina_id": 41, "nome": "Serra Alta 1", "cliente_id": 9, "status": "OPERAÇÃO"},
                         {"usina_id": 42, "nome": "Vale Claro", "cliente_id": 9, "status": "OPERAÇÃO"}],
              "de_para": [{"usina_id": 41, "sistema": "Plataforma · plant_id", "chave_externa": "21480"}],
              "clientes": [{"cliente_id": 9, "nome": "Cliente A"}]}
    c = SimpleNamespace(cfg={"NEXUS_PLATAFORMA_URL": "https://plataforma.exemplo", "NEXUS_PLATAFORMA_TOKEN": "x"}, pedidos=[],
                        responde=Resposta(ENTRADA), relogio=Relogio)

    def enviar(**p):
        c.pedidos.append(p)
        if isinstance(c.responde, Exception):
            raise c.responde
        return c.responde
    monkeypatch.setattr(ponte, "enviar", enviar)
    monkeypatch.setattr(visao, "_livro", lambda nome, aba=None: livros.get(aba, []))
    monkeypatch.setattr(T, "datetime", Relogio)
    VC.limpar(); T._FEITA.update(de=None, lista=None, conferido=-1e9)
    yield c
    VC.limpar(); T._FEITA.update(de=None, lista=None, conferido=-1e9)


def test_a_lista_inteira(leitura):
    d = T.lista(leitura.cfg)
    assert (d["lido"], d["montagem"], d["dia"], d["aviso"]) == ("10:42", "10:21", "27/12", "")
    assert d["usinas"][0] == {"id": 41, "nome": "Serra Alta 1", "cliente": "Cliente A", "st": "critico", "lido": "10:40", "sf": 6, "trk": 0, "trk_os": 0, "etm": 0,
                              "texto": "1 inversor parado, 6 strings abaixo do esperado", "plantas": [{"f": "thopen-pv", "pid": "21480", "u": "Serra Alta"}]}
    assert [x["id"] for x in d["usinas"]] == [41, 42] and [x["nome"] for x in d["sem_ligacao"]] == ["Usina Sem Dono"]
    assert d["contagens"] == {"sem_producao": 0, "critico": 1, "atencao": 0, "desligada": 0, "sem_comm": 0, "ok": 2, "sem_sol": 0, "alerta": 1, "total": 3}
    json.dumps(d)
    assert T.lista(leitura.cfg) == d and len(leitura.pedidos) == 1 and leitura.pedidos[0]["timeout"] == 20


def test_o_atualizar_rele_no_maximo_uma_vez_por_minuto(leitura):
    for _ in range(3):
        T.lista(leitura.cfg, conferir=True)
    assert len(leitura.pedidos) == 1
    T._FEITA["conferido"] -= 61
    T.lista(leitura.cfg, conferir=True)
    assert len(leitura.pedidos) == 2


def test_a_plataforma_montando_ou_fora_do_ar(leitura):
    leitura.responde = Resposta({"aquecendo": True, "grupos": [], "cache_ts": None})
    assert T.lista(leitura.cfg) == {"erro": T.MONTANDO_DIA, "montando": True}
    leitura.relogio.agora = AGORA.replace(hour=22)
    assert T.lista(leitura.cfg)["erro"] == T.MONTANDO_NOITE
    leitura.relogio.agora, leitura.responde = AGORA, Resposta(ENTRADA)
    VC.limpar(); assert T.lista(leitura.cfg)["aviso"] == ""
    leitura.responde = OSError("fora")
    VC.limpar(); d = T.lista(leitura.cfg)
    assert d["aviso"] == "A Performance não respondeu agora. Esta é a leitura das 10:42." and len(d["usinas"]) == 2
    leitura.relogio.agora = AGORA + dt.timedelta(hours=20)
    assert T.lista(leitura.cfg)["aviso"].endswith("Esta é a leitura das 10:42 de 27/12.")


def test_com_uma_lista_pronta_ninguem_fica_preso_na_leitura_de_outro(leitura, monkeypatch):
    """27/12/2026: com a Performance sem responder, cada celular que abria o Tempo real prendia uma linha do Nexus por 20 s."""
    monkeypatch.setattr(T, "ESPERA_S", 0.2)
    T.lista(leitura.cfg)
    VC.limpar()
    dentro, solta, dele = threading.Event(), threading.Event(), []

    def muda(**p):
        dentro.set()
        solta.wait(10)
        raise OSError("fora")
    monkeypatch.setattr(ponte, "enviar", muda)
    t = threading.Thread(target=lambda: dele.append(T.lista(leitura.cfg)))
    t.start()
    try:
        assert dentro.wait(5)
        ini = time.monotonic()
        d = T.lista(leitura.cfg, conferir=True)
        assert time.monotonic() - ini < 2 and len(d["usinas"]) == 2
        assert d["aviso"] == "A Performance está demorando a responder. Esta é a leitura das 10:42."
    finally:
        solta.set()
        t.join(5)
    assert dele[0]["aviso"] == "A Performance não respondeu agora. Esta é a leitura das 10:42." == T.lista(leitura.cfg)["aviso"]
    # sem lista nenhuma não há o que mostrar: espera a de quem foi buscar
    leitura.responde = Resposta(ENTRADA)
    T._FEITA.update(de=None, lista=None)
    VC.limpar()
    dentro.clear(); solta.clear(); dele.clear()
    monkeypatch.setattr(ponte, "enviar", lambda **p: (dentro.set(), solta.wait(10), leitura.responde)[2])
    ts = [threading.Thread(target=lambda: dele.append(T.lista(leitura.cfg))) for _ in range(2)]
    [x.start() for x in ts]
    assert dentro.wait(5)
    time.sleep(0.5)
    assert dele == []
    solta.set()
    [x.join(5) for x in ts]
    assert [len(x["usinas"]) for x in dele] == [2, 2]


@pytest.mark.parametrize("cfg, responde, erro", [
    ({}, None, "A Performance ainda não está ligada neste servidor."),
    (None, Resposta({}, 503), "A Performance não respondeu agora."),
    (None, Resposta(ENTRADA, marca=""), "A Performance não respondeu agora."),        # sem a marca, quem respondeu não foi a rota
])
def test_sem_leitura_nenhuma_diz_o_motivo(leitura, cfg, responde, erro):
    leitura.responde = responde
    assert T.lista(leitura.cfg if cfg is None else cfg) == {"erro": erro, "montando": False}


# ── a rota ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_rota(logado, monkeypatch):
    visto = []
    monkeypatch.setattr(T, "lista", lambda cfg, conferir=False: visto.append(conferir) or {"usinas": []})
    r = logado.get(ROTA)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "private, no-store"
    logado.get(ROTA + "?conferir=1")
    assert visto == [False, True]
    monkeypatch.setattr(T, "lista", lambda cfg, conferir=False: {"erro": "x", "montando": True})
    assert logado.get(ROTA).status_code == 503
    monkeypatch.setattr(T, "lista", lambda cfg, conferir=False: 1 / 0)
    r = logado.get(ROTA)
    assert (r.status_code, r.get_json()) == (502, {"erro": "Não foi possível ler o cadastro das usinas agora."})


def test_so_abre_a_quem_tem_a_sala_de_controle(app, banco, setores, logado, monkeypatch):  # noqa: F811
    monkeypatch.setattr(T, "lista", lambda cfg, conferir=False: {"usinas": []})
    for telas, status in ((["performance/sala-de-controle"], 200), (["performance/analise-das-usinas"], 403), (["campo/rondas"], 403)):
        assert _salvar(logado, SID.PERFORMANCE, telas).status_code == 303
        assert _como(app, ANA).get(ROTA, headers=DADOS).status_code == status, telas
    assert _como(app, CAIO).get(ROTA, headers=DADOS).status_code == 403                                # sem setor
    assert app.test_client().get(ROTA, headers=DADOS).status_code in (302, 401)


# ── as contas da usina aberta (static/pocket/tempo-contas.js): as respostas de cada fonte, nos dois arquivos .js ao lado ──────────
@pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")
@pytest.mark.parametrize("prova", ["pocket_inversores_node.js", "pocket_curvas_node.js", "pocket_telas_node.js"])
def test_as_contas_da_usina_aberta(prova):
    aqui = Path(__file__).resolve().parent
    p = subprocess.run(["node", str(aqui / prova), str(aqui.parent / "nexus" / "static" / "pocket" / "tempo-contas.js")],
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert p.returncode == 0, p.stdout + p.stderr


# ── a página inteira num navegador de mentira: o caminho entre as telas, a OS que chega pronta e o que se diz quando algo falha ────
@pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")
def test_as_cenas_da_pagina_inteira():
    p = subprocess.run(["node", str(Path(__file__).resolve().parent / "pocket_cenas_node.js")], capture_output=True, text=True, encoding="utf-8", timeout=90)
    assert p.returncode == 0, p.stdout + p.stderr


# ── o cartão, a folha e a lista (static/pocket/tempo.js), com um NP de mentira: a tela se confere no navegador ────
CENA = """
const fs = require("fs"), vm = require("vm"), D = %s, idas = [];
let falha = "", guardado = null;
const NP = {area: (id, o) => { NP.def = o; }, lido: () => guardado, junto: (t) => t, h: (t, a, ...f) => [t, ...f], sec: (n, q, tom) => ["sec", n, q, tom || ""],
  linha: (o) => [o.nome, o.det, o.ir ? o.ir.u : null], linhas: (i) => i, comMais: (i, n, r) => [r, i.length], vazio: (t) => ["vazio", t], aviso: (t, e) => ["aviso", t, !!e],
  leituraDas: (hora, f) => { NP.toque = f; return ["lido", hora]; }, por: (onde, ...f) => { onde.filhos = f.filter((x) => x); }, surgem: () => {},
  pedir: (c) => { idas.push(c); return falha ? Promise.reject(new Error(falha)) : Promise.resolve(D); }, ler: (k, v, pedir) => pedir().then((d) => (guardado = d)),
  reler: (bt, k, pedir, pintar) => { NP.ler(k, 0, pedir).then((d) => pintar(d, false), (e) => { NP.erro = e.message; }); }, tempoUsina: (t, x) => { NP.aberta = x.nome; }};
global.window = {NP, nexusRota: (c) => c};
vm.runInThisContext("(function (window) {" + fs.readFileSync(%s, "utf8") + "})")(global.window);
(async () => {
  const c = (u) => NP.def.cartao(u), corpo = {}, t = {r: {u: ""}, corpo, viva: true, ler: (o) => o.pedir().then((d) => o.pintar(d, false))};
  const r = {antes: NP.estadoDaUsina({id: "41"}), todas: await c(null), uma: await c({id: "41"}), normal: await c({id: "42"}), fora: await c({id: "7"}), depois: NP.estadoDaUsina({id: "41"})};
  NP.def.pintar(t); await new Promise((ok) => setTimeout(ok, 5)); r.lista = corpo.filhos;
  const antes = corpo.filhos; falha = "O tempo real não respondeu."; NP.toque.call({}); await new Promise((ok) => setTimeout(ok, 5)); r.falhou = [NP.erro, corpo.filhos === antes];
  falha = ""; NP.toque.call({}); await new Promise((ok) => setTimeout(ok, 5)); await c(null); r.idas = idas.slice(-3); r.pintou = corpo.filhos !== antes;
  t.r = {u: "41"}; NP.def.pintar(t); r.aberta = NP.aberta; t.r = {u: "7"}; NP.def.pintar(t); r.semLinha = corpo.filhos;
  D.contagens = {alerta: 0, ok: 1, sem_sol: 9}; r.noite = await c(null);
  console.log(JSON.stringify(r));
})();
"""


def _cena(d) -> dict:
    js = Path(__file__).resolve().parent.parent / "nexus" / "static" / "pocket" / "tempo.js"
    p = subprocess.run(["node", "-e", CENA % (json.dumps(d), json.dumps(str(js)))], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")
def test_a_usina_da_sunop_pausada_nao_e_alerta(leitura):
    """Todo domingo as usinas que só a SunOp lê entravam em "Sem comunicação" e somavam no "N usinas com alerta" do início: quem
    parou foi a leitura da Performance, não a usina. A que calou de verdade segue contada."""
    pausada = _u("Serra Alta", 21480, "sem_comm", "SunOp pausada (domingo) · última leitura 26/12 23:38",
                 fonte_pausada="SunOp pausada (domingo)", ultima_leitura="2026-12-26 23:38:00")
    muda = _u("Vale Claro", "9001", "sem_comm", "Sem comunicação", ultima_leitura="2026-12-24 09:12:00")
    leitura.responde = Resposta(dict(ENTRADA, grupos=[{"fonte_id": "athon", "usinas": [pausada, muda]}]))
    d, frase = T.lista(leitura.cfg), "SunOp pausada (domingo), última leitura 26/12 23:38"
    assert {x["nome"]: (x["st"], x.get("pausada"), x["texto"]) for x in d["usinas"]} == {
        "Serra Alta 1": ("sem_comm", True, frase), "Vale Claro": ("sem_comm", None, "Sem leitura desde 24/12 09:12")}
    assert [d["contagens"][k] for k in ("sem_comm", "alerta", "total")] == [1, 1, 2]
    assert not [x for x in d["usinas"] if x.get("det")]                     # o aviso da usina aberta é o texto, que já diz a pausa e a hora
    r = _cena(d)
    assert r["todas"] == {"v": 1, "d": "usina com alerta"} and r["depois"] == {"texto": "Leitura pausada", "tom": "semcom"}
    assert r["uma"] == {"v": "Leitura pausada", "d": frase, "tom": "semcom", "texto": True}
    mudas, pausadas = [x for x in r["lista"][-1] if x]
    assert mudas == [["sec", "Sem comunicação", 1, "semcom"], [["Vale Claro", "Sem leitura desde 24/12 09:12", 42]]]
    assert pausadas[0] == ["sec", "Leitura pausada", 1, "semcom"]


@pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")
def test_o_cartao_a_folha_e_a_lista(leitura):
    r = _cena(T.lista(leitura.cfg))
    texto = "1 inversor parado, 6 strings abaixo do esperado"
    assert r["antes"] is None and r["depois"] == {"texto": "Crítico", "tom": "critico"}
    assert r["todas"] == {"v": 1, "d": "usina com alerta"} and r["uma"] == {"v": "Crítico", "d": texto, "tom": "critico", "texto": True}
    assert r["normal"] == {"v": "Normal", "d": "Última leitura 10:40", "tom": "ok", "texto": True} and r["fora"] == {"v": "—", "d": "sem tempo real"}
    assert r["noite"] == {"v": "Sem sol", "d": "a leitura volta ao amanhecer", "texto": True}
    secoes = [x for x in r["lista"][-1] if x]
    assert r["lista"][0] == ["lido", "10:42"] and secoes[0] == [["sec", "Crítico", 1, "critico"], [["Serra Alta 1", texto, 41]]]
    assert secoes[1][0] == ["sec", "Normal", 2, "ok"] and len(secoes) == 2                                # a seção vazia não aparece
    # a leitura que falhou não tira a lista, e o pedido seguinte relê a Performance
    assert r["falhou"] == ["O tempo real não respondeu.", True] and r["pintou"] and r["idas"] == [ROTA + "?conferir=1", ROTA + "?conferir=1", ROTA]
    assert r["aberta"] == "Serra Alta 1" and r["semLinha"] == [["vazio", "Esta usina não está no tempo real."]]
