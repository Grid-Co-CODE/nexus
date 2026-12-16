"""O relatório de Garantias vira a página da analista de chamados (16/12/2026, Levi: "gerar relatórios exatamente nesse
estilo aí, tá? Com as mesmas funcionalidades [...] Dá para escolher qualquer cliente [...] Coloca o logo também").
`os_web/relatorio_chamados.py` (os dados) e a rota `/os/chamados/acompanhamento/relatorio` (a página). Fracttal e banco
de mentira; clientes, usinas, ativos e textos inventados (o repositório é público)."""
import datetime as dt
import io
import json
import re
import sys
import zipfile

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

from test_oscreator_garantias_28_10 import tela  # noqa: E402,F401 — a fixture é usada pelo nome

from os_web import acomp_web as aw  # noqa: E402
from os_web import relatorio_chamados as rc  # noqa: E402

HOJE = dt.datetime(2026, 12, 16, 10, 0)


def _l(i, folio, cliente="Cliente A", usina="Usina A1", status=1, marca="Huawei", note="", data_fim="",
       data="2026-11-01T13:00:00"):
    return {"id": i, "folio": str(folio), "cliente": cliente, "usina": usina, "ativo": "Inversor %d.1" % i,
            "code": "TST-%d" % i, "tipo": "Inversor", "tipo_tarefa": "Administrativa", "note": note,
            "status_id": status, "status": "", "descricao": "[Inversor] - Acompanhamento de chamado %s" % marca,
            "data": data, "data_fim": data_fim, "atribuido_a": "Analista Teste", "id_atribuido": None,
            "criado_por": "Pessoa Teste"}


NOTA_RETRO = ("[CHAMADO] Acompanhamento — STI · Tracker\n"
              "Sem OS de abertura · Ativo: TST-4\n"
              "Data da ocorrência: 02/09/2026 · Abertura do chamado: 02/09/2026\n"
              "Histórico:\n"
              "05/09 - Ticket aberto no fabricante.\n"
              "20/09 - Fabricante pediu fotos da placa.\n")


def _obs(i, os_, quando, texto, tipo="obs", extra=None):
    return {"id": i, "quando": quando, "os": str(os_), "tipo": tipo, "texto": texto, "quem": "", "email": "",
            "ativo": "", "extra": extra or {}}


OBS = [_obs("a", 9201, "2026-12-01T09:00:00-03:00", "Pedimos a declaração de transporte."),
       _obs("b", 9201, "2026-12-15T16:30:00-03:00", "Declaração enviada.\nAguardando a coleta."),
       _obs("s", 9201, "2026-12-15T16:31:00-03:00", "Status: x", tipo="status",
            extra={"status": "Aguardando retorno do Fabricante"}),
       _obs("c", 9202, "2026-12-10T08:00:00-03:00", "Texto apagado depois."),
       _obs("d", 9202, "2026-12-10T08:05:00-03:00", "", tipo="exclusao", extra={"de": "c"}),
       _obs("e", 9205, "2026-12-12T11:00:00-03:00", "Peça reposta e testada.")]


def _cards():
    linhas = [_l(1, 9201), _l(2, 9202, cliente="Cliente B", marca=""), _l(3, 9203, status=4),
              _l(4, 9204, note=NOTA_RETRO, marca="STI"),
              _l(5, 9205, status=3, data_fim="2026-12-12T14:00:00")]
    status = {"9201": "Aguardando retorno do Fabricante"}
    q = aw.montar_quadro(linhas, {1: "SR 1", 2: "", 4: "RMA 44", 5: "SR 5"},
                         {o["os"]: o["quando"] for o in OBS if o["tipo"] == "obs"}, HOJE, {}, status=status)
    return [c for k in ("chegou", "ticket", "fim") for c in q["colunas"][k]], {l["folio"]: l["note"] for l in linhas}


def _dados(cliente="Cliente A"):
    cards, notas = _cards()
    return rc.dados(cards, cliente, HOJE, OBS, notas, "16/12/2026 09:40")


def test_andamento_e_concluidos_do_cliente():
    d = _dados()
    assert (d["cliente"], d["todos"], d["lidoEm"], d["hoje"]) == ("Cliente A", False, "16/12/2026 09:40", "2026-12-16")
    assert [x["os"] for x in d["abertos"]] == ["9201", "9204"]           # a cancelada 9203 fica fora
    assert [x["os"] for x in d["concluidos"]] == ["9205"]
    assert d["concluidos"][0]["fechado"] == "2026-12-12"


def test_com_quem_esta_status_e_fornecedor():
    d = _dados()
    a = {x["os"]: x for x in d["abertos"]}
    assert (a["9201"]["com"], a["9201"]["st"], a["9201"]["forn"]) == ("Fabricante", "Aguardando retorno do Fabricante",
                                                                      "Huawei")
    assert (a["9204"]["com"], a["9204"]["st"]) == ("Sem status", "Sem status (novo)")
    assert (a["9201"]["ticket"], a["9201"]["usina"], a["9201"]["tipo"]) == ("SR 1", "Usina A1", "Inversor")
    b = rc.dados(*_cards()[:1], "Cliente B", HOJE, OBS, _cards()[1], "")["abertos"][0]
    assert b["forn"] == "Sem fornecedor"


def test_a_ultima_atualizacao_e_o_historico_do_mais_novo_ao_mais_antigo():
    a = {x["os"]: x for x in _dados()["abertos"]}
    x = a["9201"]
    assert (x["cd"], x["cm"]) == ("15/12/2026", "Declaração enviada.\nAguardando a coleta.")
    assert [h["d"] for h in x["hist"]] == ["15/12/2026", "01/12/2026", "01/11/2026"]
    assert x["hist"][-1]["t"] == "Abertura do chamado."          # a abertura no fim; o status automático fica fora


def test_a_retroativa_traz_o_historico_da_nota():
    x = {x["os"]: x for x in _dados()["abertos"]}["9204"]
    assert [(h["d"], h["t"]) for h in x["hist"]] == [("20/09/2026", "Fabricante pediu fotos da placa."),
                                                      ("05/09/2026", "Ticket aberto no fabricante."),
                                                      ("02/09/2026", "Abertura do chamado.")]
    assert (x["cd"], x["cm"]) == ("20/09/2026", "Fabricante pediu fotos da placa.")


def test_a_observacao_excluida_nao_entra():
    b = rc.dados(_cards()[0], "Cliente B", HOJE, OBS, _cards()[1], "")["abertos"][0]
    assert (b["cd"], b["cm"]) == ("", "") and [h["t"] for h in b["hist"]] == ["Abertura do chamado."]


def test_todos_os_clientes():
    d = _dados(None)
    assert d["todos"] is True and d["cliente"] == "Todos os clientes"
    assert sorted(x["os"] for x in d["abertos"]) == ["9201", "9202", "9204"]
    assert {x["cliente"] for x in d["abertos"]} == {"Cliente A", "Cliente B"}


# ── a página (a rota do Exportar relatório) ─────────────────────────────────────────────────────────────────────
def _pagina_dados(html: str) -> dict:
    m = re.search(r"const DATA = (.*?);\n", html, re.S)
    return json.loads(m.group(1))


def test_a_pagina_de_um_cliente(tela):
    c, _, _ = tela
    r = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": ["Cliente A"]})
    assert r.status_code == 200 and r.mimetype == "text/html"
    html = r.data.decode("utf-8")
    assert "<title>Chamados em Garantia - Cliente A - Grid Co.</title>" in html
    assert 'src="data:image/png;base64,' in html                       # o logo embutido: a página abre sem rede
    assert not re.search(r'(src|href)="https?:', html)                  # nada carregado de fora
    d = _pagina_dados(html)
    assert d["cliente"] == "Cliente A" and {x["os"] for x in d["abertos"]} == {"9101", "9102"}
    assert 'filename*=' in r.headers["Content-Disposition"] or "Cliente A" in r.headers["Content-Disposition"]


def test_a_pagina_de_todos_os_clientes(tela):
    c, _, _ = tela
    r = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": [rc.VALOR_TODOS]})
    d = _pagina_dados(r.data.decode("utf-8"))
    assert d["todos"] is True and {x["cliente"] for x in d["abertos"]} == {"Cliente A", "Cliente B"}
    assert "Todos os clientes" in r.headers["Content-Disposition"]


def test_texto_com_fim_de_script_nao_quebra_a_pagina(tela, monkeypatch):
    import chamados_obs_store as obs_store
    c, _, _ = tela
    ruim = 'Fornecedor respondeu: </script><script>alert("x")</script> & "aspas"'
    banco = obs_store.listar() + [_obs("z", 9101, "2026-12-15T10:00:00-03:00", ruim)]
    monkeypatch.setattr(obs_store, "listar", lambda forcar=False: list(banco))
    html = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": ["Cliente A"]}).data.decode("utf-8")
    assert '<script>alert("x")' not in html
    x = {x["os"]: x for x in _pagina_dados(html)["abertos"]}["9101"]
    assert x["cm"] == ruim                                              # o texto volta inteiro no JSON


def test_os_de_campo_e_inspecao_nos_dados():
    d = _dados()
    assert all("osc" in x and "insp" in x for x in d["abertos"] + d["concluidos"])


def test_o_dialogo_tem_todos_os_clientes(tela):
    c, _, _ = tela
    html = c.get("/os/chamados/acompanhamento").data.decode("utf-8")
    dlg = html[html.index("data-dlg-relatorio"):html.index("data-exportar-relatorio")]
    assert 'value="%s"' % rc.VALOR_TODOS in dlg and "Todos os clientes" in dlg
    assert 'value="Cliente A"' in dlg and 'value="Cliente B"' in dlg and "PDF por cliente" not in dlg


def test_a_linha_e_o_cabecalho_abrem_pelo_teclado_e_o_standby_tem_contraste():
    """Revisão de design de 16/12/2026: a linha (o histórico) e o cabeçalho (a ordem) recebem foco e respondem ao Enter
    e ao espaço; o cinza do standby leva texto branco com contraste de 4,5:1 ou mais."""
    from pathlib import Path
    t = (Path(rc.__file__).parent / "templates" / "relatorio_chamados.html").read_text(encoding="utf-8")
    assert 'class="ln${ab?\' ab\':\'\'}" tabindex="0"' in t and '<th tabindex="0"' in t
    assert "$('tb').onkeydown" in t
    cinza = re.search(r"--sb:#([0-9a-f]{6})", t).group(1)

    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    assert 1.05 / (lum(cinza) + .05) >= 4.5


# ── a revisão final de 16/12/2026 ───────────────────────────────────────────────────────────────────────────────
def _retro(obs_extra):
    cards, notas = _cards()
    return {x["os"]: x for x in rc.dados(cards, "Cliente A", HOJE, OBS + obs_extra, notas, "")["abertos"]}["9204"]


def test_a_linha_da_nota_excluida_sai_e_a_editada_vem_com_o_texto_novo():
    k_ex = aw.chave_do_historico({"data": "05/09/2026", "texto": "Ticket aberto no fabricante."})
    k_ed = aw.chave_do_historico({"data": "20/09/2026", "texto": "Fabricante pediu fotos da placa."})
    x = _retro([_obs("x1", 9204, "2026-12-01T10:00:00-03:00", "", tipo="exclusao", extra={"de": k_ex}),
                _obs("x2", 9204, "2026-12-01T10:01:00-03:00", "Fabricante pediu fotos da placa e do lacre.",
                     tipo="edicao", extra={"de": k_ed})])
    assert [(h["d"], h["t"]) for h in x["hist"]] == [("20/09/2026", "Fabricante pediu fotos da placa e do lacre."),
                                                      ("02/09/2026", "Abertura do chamado.")]


def test_a_observacao_e_a_nota_se_juntam_pela_data():
    """A observação escrita na tela entra na ordem das datas com o histórico da nota: a última atualização é a mais nova
    das duas, não a observação só por ser observação."""
    x = _retro([_obs("m1", 9204, "2026-09-10T09:00:00-03:00", "Observação do meio.")])
    assert [h["d"] for h in x["hist"]] == ["20/09/2026", "10/09/2026", "05/09/2026", "02/09/2026"]
    assert (x["cd"], x["cdi"]) == ("20/09/2026", "2026-09-20")
    x = _retro([_obs("m2", 9204, "2026-12-12T09:00:00-03:00", "Abertura do chamado.")])   # o texto não engana
    assert (x["cd"], x["cm"], x["cdi"]) == ("12/12/2026", "Abertura do chamado.", "2026-12-12")


def test_a_ultima_atualizacao_leva_a_data_iso_para_ordenar():
    a = {x["os"]: x for x in _dados()["abertos"]}
    assert (a["9201"]["cdi"], a["9204"]["cdi"]) == ("2026-12-15", "2026-09-20")
    assert {x["os"]: x["cdi"] for x in rc.dados(_cards()[0], "Cliente B", HOJE, OBS, _cards()[1], "")["abertos"]} == \
        {"9202": ""}


def test_sem_o_banco_das_observacoes_o_relatorio_nao_sai_pela_metade(tela, monkeypatch):
    import chamados_obs_store as obs_store

    def fora(forcar=False):
        raise RuntimeError("Read timed out")
    c, _, _ = tela
    monkeypatch.setattr(obs_store, "listar", fora)
    r = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": ["Cliente A"]})
    assert r.status_code == 503 and "observações" in r.get_json()["erro"]


def test_a_pagina_de_todos_os_clientes_diz_que_e_de_uso_interno(tela):
    c, _, _ = tela
    todos = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": [rc.VALOR_TODOS]}).data.decode("utf-8")
    um = c.post("/os/chamados/acompanhamento/relatorio", json={"clientes": ["Cliente A"]}).data.decode("utf-8")
    assert "Uso interno" in todos and "Uso interno" not in um
