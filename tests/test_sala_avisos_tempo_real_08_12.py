"""Os avisos do TEMPO REAL da Sala de controle no sino do topo e no pop-up do canto (08/12/2026).

Levi: "Ficou muita notificação [...] a minha ideia é mais ter ali o tempo real [...] conforme fosse vendo [...] só ia
aparecendo as novas [...] um pop-up [...] tal tracker parou". Escolhas dele: só tracker parado e string sem corrente, o
pop-up some em 10 s (desde 17/12/2026, fica até o X: ver o teste do script), a volta só no sino. A regra do aviso é da plataforma (`/api/sala/avisos`); o Nexus guarda a cópia e
até onde cada pessoa viu. Nenhum teste vai à rede; pessoas e usinas são de mentira.
"""
import json

import pytest

from nexus.auth import setor_telas
from nexus.cadastro import setor_ids as SID
from nexus.performance import ponte, sala_avisos

CFG = {"NEXUS_PLATAFORMA_URL": "http://plataforma.falsa:5050", "NEXUS_PLATAFORMA_TOKEN": "chave-de-teste"}


@pytest.fixture(autouse=True)
def _limpo():
    sala_avisos.limpar()
    yield
    sala_avisos.limpar()


def _do_setor(setor_id, tudo=True):
    return lambda: {"tudo": tudo, "telas": {"performance/sala-de-controle"},
                    "setor": {"id": setor_id, "nome": "Setor"} if setor_id else None, "erro": ""}


@pytest.fixture(autouse=True)
def _performance(monkeypatch):
    """Quem entra nestes testes é do setor Performance (desde 17/12/2026 só ele recebe o sino e o pop-up do tempo real)."""
    monkeypatch.setattr(setor_telas, "acesso", _do_setor(SID.PERFORMANCE))


def _av(i, tipo="parou", usina="Usina Teste 1", trk=(), strs=(), ini="2026-12-08 08:40", em="2026-12-08 09:00"):
    strings = [{"inversor": inv, "strings": list(ss)} for inv, ss in strs]
    return {"id": i, "tipo": tipo, "usina": usina, "em": em, "inicio": ini, "trackers": list(trk), "strings": strings,
            "inv": [x["inversor"] for x in strings], "trk": list(trk)}


class _Resp:
    def __init__(self, status=200, corpo=None, marca="1"):
        self.status_code, self._c = status, corpo
        self.headers = {"X-Nexus-Leitura-Ok": marca} if marca else {}

    def json(self):
        return self._c


def test_le_pela_ponte_os_avisos_depois_do_ultimo(monkeypatch):
    visto = {}

    def enviar(**pedido):
        visto.update(pedido)
        return _Resp(corpo={"ok": True, "seq": 2, "dia": "2026-12-08", "avisos": [
            _av(2, trk=["Tracker 12"]), {"id": 3, "tipo": "outro", "usina": "X"}, {"tipo": "parou", "usina": "Sem id"}]})
    monkeypatch.setattr(ponte, "enviar", enviar)
    d = sala_avisos.ler(CFG, 1)
    assert "/api/sala/avisos" in str(visto) and "desde" in str(visto)
    assert d["seq"] == 2 and [a["id"] for a in d["avisos"]] == [2]                 # o que não é aviso de verdade sai
    monkeypatch.setattr(ponte, "enviar", lambda **p: _Resp(corpo={"ok": True}, marca=None))
    assert sala_avisos.ler(CFG, 1) is None                                       # sem a marca da leitura: não vale
    assert sala_avisos.ler({}, 1) is None                                        # ponte desligada: nem pergunta


def test_a_copia_soma_o_que_chega_e_recomeca_se_a_plataforma_recomecar(monkeypatch):
    respostas = [{"seq": 2, "avisos": [_av(1), _av(2)]}, {"seq": 3, "avisos": [_av(3)]}, {"seq": 1, "avisos": [_av(1)]}]
    pedidos = []

    def leitor(cfg, desde):
        pedidos.append(desde)
        return respostas.pop(0)
    assert [a["id"] for a in sala_avisos.copia(CFG, leitor, em_fundo=False)["avisos"]] == [1, 2]
    monkeypatch.setattr(sala_avisos, "VALIDADE_S", -1)
    assert [a["id"] for a in sala_avisos.copia(CFG, leitor, em_fundo=False)["avisos"]] == [1, 2, 3]
    assert sala_avisos.copia(CFG, leitor, em_fundo=False) == {"seq": 1, "avisos": [_av(1)]}
    assert pedidos == [None, 2, 3]
    # a plataforma fora: vale a última boa
    monkeypatch.setattr(sala_avisos, "ESPERA_FALHA_S", -1)
    assert sala_avisos.copia(CFG, lambda c, d: None, em_fundo=False)["seq"] == 1


def _pronto(monkeypatch, avisos, seq=None):
    monkeypatch.setattr(sala_avisos, "ler", lambda cfg, desde=None: {"seq": seq or max(a["id"] for a in avisos), "avisos": avisos})
    sala_avisos.copia(CFG, em_fundo=False)


def test_quem_chega_comeca_do_mais_novo_e_o_visto_so_anda_para_frente(monkeypatch, tmp_path):
    cfg = dict(CFG, NEXUS_DADOS=str(tmp_path))
    _pronto(monkeypatch, [_av(1, trk=["Tracker 3"]), _av(2, trk=["Tracker 4"])])
    assert sala_avisos.do_sino(cfg, "Pessoa@Exemplo.test", em_fundo=False) == {"n": 0, "itens": [], "seq": 2}
    arq = tmp_path / "performance" / "sala_avisos_lidos.json"
    assert json.loads(arq.read_text(encoding="utf-8"))["pessoa@exemplo.test"]["ate"] == 2
    sala_avisos.limpar()
    _pronto(monkeypatch, [_av(1), _av(2), _av(3, trk=["Tracker 9"]), _av(4, tipo="voltou", trk=["Tracker 9"])])
    d = sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)
    assert d["n"] == 2 and [i["id"] for i in d["itens"]] == [4, 3]                # do mais novo ao mais antigo
    assert sala_avisos.marcar(cfg, "pessoa@exemplo.test", 99) == 4                 # não passa do mais novo
    assert sala_avisos.marcar(cfg, "pessoa@exemplo.test", 1) == 4                  # nem volta
    assert sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)["n"] == 0
    assert sala_avisos.do_sino(cfg, "", em_fundo=False) is None
    assert sala_avisos.do_sino(cfg, "admin@nexus.invalid", em_fundo=False) is None
    assert sala_avisos.marcar(cfg, "", 3) is None


def test_o_popup_so_traz_o_que_parou_depois_do_ultimo_mostrado(monkeypatch, tmp_path):
    cfg = dict(CFG, NEXUS_DADOS=str(tmp_path))
    _pronto(monkeypatch, [_av(1)])
    sala_avisos.do_sino(cfg, "pessoa@exemplo.test", em_fundo=False)              # começa do 1
    sala_avisos.limpar()
    _pronto(monkeypatch, [_av(1), _av(2, trk=["Tracker 3"]), _av(3, tipo="voltou", trk=["Tracker 3"]),
                          _av(4, usina="Usina Teste 2", strs=[("Inversor 2.1", ["4", "13"])])])
    d = sala_avisos.do_popup(cfg, "pessoa@exemplo.test", 2, em_fundo=False)
    assert d["seq"] == 4 and d["n_sino"] == 3 and [a["id"] for a in d["avisos"]] == [4]   # a volta fica só no sino
    assert [a["id"] for a in sala_avisos.do_popup(cfg, "pessoa@exemplo.test", None, em_fundo=False)["avisos"]] == []
    assert [a["id"] for a in sala_avisos.do_popup(cfg, "pessoa@exemplo.test", 0, em_fundo=False)["avisos"]] == [2, 4]


def test_as_frases_dizem_qual_tracker_e_qual_string():
    p, q = sala_avisos.partes(_av(1, trk=["Tracker 12"]))
    assert p == [("Tracker 12 parou", "alerta")] and q == ""
    p, q = sala_avisos.partes(_av(1, trk=["TRK%d" % i for i in range(1, 8)]))
    assert p == [("7 trackers pararam", "alerta")] and q == "TRK1, TRK2, TRK3, TRK4, TRK5 e mais 2"
    p, q = sala_avisos.partes(_av(1, trk=["TRK2", "TRK3"], strs=[("Inversor 2.1", ["4", "13"])]))
    assert p == [("2 trackers pararam", "alerta"), ("2 strings sem corrente · Inversor 2.1", "critico")]
    assert q == "TRK2 e TRK3 · Strings 4 e 13"
    p, q = sala_avisos.partes(_av(1, strs=[("Inversor 1.6", ["Ipv12"])]))
    assert p == [("String Ipv12 sem corrente · Inversor 1.6", "critico")]
    p, q = sala_avisos.partes(_av(1, strs=[("Inversor 1.1", ["1"]), ("Inversor 1.2", ["2", "3"])]))
    assert p == [("3 strings sem corrente em 2 inversores", "critico")] and q == "Inversor 1.1: 1; Inversor 1.2: 2 e 3"
    p, q = sala_avisos.partes(_av(1, tipo="voltou", trk=["Tracker 12"], strs=[("Inversor 2.1", ["4"])]))
    assert p == [("Tracker 12 voltou", "ok"), ("String 4 voltou · Inversor 2.1", "ok")]


def test_a_volta_diz_a_hora_a_frota_e_um_aviso_e_o_recorrente_leva_a_marca():
    """22/12/2026, Levi: "sem gerar informações precipitadas" ("faz tudo"): os três campos novos da plataforma viram frase;
    o que vier pela metade é ignorado, e o aviso sem eles sai como antes."""
    def limpo(**k):
        return sala_avisos._limpo({**_av(1, **{c: k.pop(c) for c in ("tipo", "trk", "strs") if c in k}), **k})
    a = limpo(tipo="voltou", trk=["Tracker 12"], volta=["10:35", "10:35"])
    assert sala_avisos.partes(a) == ([("Tracker 12 voltou a andar às 10:35", "ok")], "")
    assert sala_avisos.item(a, hoje="2026-12-08")["hora"] == "10:35"              # a hora da volta, não a da parada (08:40)
    a = limpo(tipo="voltou", trk=["TRK1", "TRK2"], volta=["09:50", "10:35"])
    assert sala_avisos.partes(a) == ([("2 trackers voltaram a andar entre 09:50 e 10:35", "ok")], "TRK1 e TRK2")
    a = limpo(trk=["TRK%d" % i for i in range(40)], frota=[45, 60])
    assert sala_avisos.partes(a) == ([("Frota parada: 45 de 60 trackers", "alerta")], "")
    a = limpo(trk=["TRK1"], rec={"n": 1, "dias": 8})
    assert sala_avisos.partes(a) == ([("TRK1 parou", "alerta")], "Recorrente: parou em 8 dias do mês")
    a = limpo(trk=["TRK1", "TRK2"], strs=[("Inversor 1.1", ["4"])], rec={"n": 2, "dias": 6})
    assert sala_avisos.partes(a)[1] == "TRK1 e TRK2 · 2 recorrentes, até 6 dias com parada no mês"
    for ruim in ({"volta": ["10:35"]}, {"volta": ["x", "10:35"]}, {"frota": [0, 60]}, {"frota": "x"}, {"rec": {"n": 1}}, {"rec": 5}):
        assert not {"volta", "frota", "rec"} & set(limpo(trk=["TRK1"], **ruim))


def test_o_aviso_abre_a_sala_na_usina_e_nos_equipamentos(monkeypatch):
    from urllib.parse import parse_qs, urlsplit
    i = sala_avisos.item(_av(7, usina="Usina Teste 2", trk=["Tracker 3"], strs=[("Inversor 1.2", ["5"])]), hoje="2026-12-08")
    assert i["hora"] == "08:40" and i["usina"] == "Usina Teste 2"
    q = parse_qs(urlsplit(parse_qs(urlsplit(i["link"]).query)["p"][0]).query)
    assert q["usina"] == ["Usina Teste 2"] and q["inv"] == ["Inversor 1.2"] and q["trk"] == ["Tracker 3"] and q["aba"] == ["str"]
    assert sala_avisos.item(_av(7, ini="2026-12-07 15:10"), hoje="2026-12-08")["hora"] == "07/12 15:10"


# ── o sino, o pop-up e as rotas, na página ─────────────────────────────────────────────────────────────────────
def _entrar(app, email="pessoa@exemplo.test"):
    c = app.test_client()
    with c.session_transaction() as s:
        s.update(logado=True, admin=True, usuario={"email": email, "nome": "Pessoa"}, casca_codigo="x")
    return c


DADO_SINO = {"n": 2, "seq": 9, "itens": [
    sala_avisos.item(_av(9, usina="Usina Teste 1", trk=["Tracker 3", "Tracker 12"]), hoje="2026-12-08"),
    sala_avisos.item(_av(8, tipo="voltou", usina="Usina Teste 2", strs=[("Inversor 1.1", ["4"])]), hoje="2026-12-08")]}


def test_o_sino_mostra_o_tempo_real_e_a_pagina_traz_o_popup(app, monkeypatch):
    monkeypatch.setattr(sala_avisos, "do_sino", lambda cfg, email, **k: DADO_SINO if email == "pessoa@exemplo.test" else None)
    html = _entrar(app).get("/").get_data(as_text=True)
    assert "Do tempo real: o tracker que parou e a string sem corrente" in html
    assert "Usina Teste 1" in html and "2 trackers pararam" in html and "Tracker 3 e Tracker 12" in html
    assert "String 4 voltou · Inversor 1.1" in html and 'nt-st--ok' in html and 'nt-st--alerta' in html
    assert 'data-tr-seq="9" data-tr-n="2"' in html
    assert 'id="tr-pilha"' in html and "sala-avisos.js" in html
    assert 'data-url="/t/performance/sala-de-controle/avisos"' in html
    assert "Nova na Sala de controle" not in html                                 # o sino antigo, por usina, saiu
    # zero aviso: o pop-up segue ligado para quem tem a Sala
    monkeypatch.setattr(sala_avisos, "do_sino", lambda cfg, email, **k: {"n": 0, "seq": 9, "itens": []})
    html = _entrar(app).get("/").get_data(as_text=True)
    assert 'id="tr-pilha"' in html and 'data-tr-n="0"' in html
    # sem a cópia da plataforma (logo depois de subir) ou sem pessoa: nada de pop-up
    monkeypatch.setattr(sala_avisos, "do_sino", lambda cfg, email, **k: None)
    assert 'id="tr-pilha"' not in _entrar(app).get("/").get_data(as_text=True)


def test_as_rotas_do_popup_e_do_visto(app, monkeypatch, tmp_path):
    app.config["NEXUS_DADOS"] = str(tmp_path)
    _pronto(monkeypatch, [_av(1), _av(2, trk=["Tracker 3"])])
    c = _entrar(app)
    r = c.get("/t/performance/sala-de-controle/avisos?desde=0").get_json()
    assert r["seq"] == 2 and r["avisos"] == []                                    # a 1ª vez da pessoa começa do 2
    sala_avisos.limpar()
    _pronto(monkeypatch, [_av(1), _av(2), _av(3, trk=["Tracker 7"])])
    r = c.get("/t/performance/sala-de-controle/avisos?desde=2").get_json()
    assert [a["id"] for a in r["avisos"]] == [3] and r["avisos"][0]["partes"] == [["Tracker 7 parou", "alerta"]]
    assert c.get("/t/performance/sala-de-controle/avisos?desde=x").status_code == 400
    assert c.post("/t/performance/sala-de-controle/avisos/visto", data={"ate": "3"}).get_json() == {"ok": True, "ate": 3}
    assert c.get("/t/performance/sala-de-controle/avisos?desde=2").get_json()["avisos"] == []
    assert c.post("/t/performance/sala-de-controle/avisos/visto", data={"ate": "x"}).status_code == 400


def test_o_script_marca_visto_ao_abrir_fica_ate_o_x_e_nao_repete_entre_abas():
    """Desde 17/12/2026 o pop-up NÃO some com o tempo (Levi: "eu não quero que elas sumam [...] pode dar um X, mas elas
    não sumam com o tempo, para ter tempo de analisar um a um"): nem o relógio de 10 s nem o 4º aviso derrubando o mais
    antigo. Na tela, os 3 mais antigos; o resto espera na fila e entra quando um fecha; os abertos ficam no localStorage."""
    from pathlib import Path
    js = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "sala-avisos.js").read_text(encoding="utf-8")
    assert "MAX = 3" in js and "DURA" not in js and "relogio" not in js, "nada fecha o aviso sozinho"
    assert "'nexus.sala.avisos.abertos'" in js and "na fila" in js and "abertos.slice(0, MAX)" in js
    assert "x.addEventListener('click', function () { fechar(el); })" in js, "só o X fecha"
    assert "'toggle'" in js and "data-tr-n" in js and "VISTO" in js
    assert "localStorage" in js and "'storage'" in js and "visibilityState" in js
    assert "innerHTML" not in js                                                   # o texto da plataforma entra como texto
    css = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "nexus.css").read_text(encoding="utf-8")
    assert ".tr-pilha{position:fixed;right:" in css and "prefers-reduced-motion:reduce){.tr-pop{transition-duration:.12s}" in css


def test_so_o_setor_performance_recebe_o_sino_e_o_popup(app, monkeypatch, tmp_path):
    # Levi, 17/12/2026: "essas notificações da performance estão aparecendo para todo mundo. Tem que aparecer só pro setor
    # de performance". Quem tem a Sala por outro setor, o administrador de outro setor e quem não tem setor não recebem
    app.config["NEXUS_DADOS"] = str(tmp_path)
    monkeypatch.setattr(sala_avisos, "do_sino", lambda cfg, email, **k: DADO_SINO)
    _pronto(monkeypatch, [_av(1), _av(2, trk=["Tracker 3"])])
    for setor_id, tudo in ((SID.PCM, False), (SID.COS, True), (None, True)):
        monkeypatch.setattr(setor_telas, "acesso", _do_setor(setor_id, tudo))
        c = _entrar(app)
        html = c.get("/").get_data(as_text=True)
        assert 'id="tr-pilha"' not in html and "Usina Teste 1" not in html, setor_id
        assert c.get("/t/performance/sala-de-controle/avisos?desde=0").get_json() == {"seq": None, "n_sino": 0, "avisos": []}
        assert c.post("/t/performance/sala-de-controle/avisos/visto", data={"ate": "2"}).get_json() == {"ok": False, "ate": None}
    monkeypatch.setattr(setor_telas, "acesso", _do_setor(SID.PERFORMANCE))
    html = _entrar(app).get("/").get_data(as_text=True)
    assert 'id="tr-pilha"' in html and "Usina Teste 1" in html
