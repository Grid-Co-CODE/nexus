"""As pendências do App de Campo no Raio-X (15/12/2026, Levi: "monta, deixa lá no raio-x [...] Quando eu quiser ver, eu
vejo lá"). O App publica `pendencias_app_campo · Pendencias` (v404): o que está travado no App e ninguém vê. Nomes de
mentira (o repositório é público)."""
from datetime import datetime, timedelta, timezone

from nexus.campo import pendencias_app as PE

BRT = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 15, 18, 0, tzinfo=BRT)


def _r(id_, tipo, desde, resolvido="", **k):
    return {"ID": id_, "Tipo": tipo, "Desde": desde, "Última vez": desde, "Usina": "Cliente - Usina 1 - SP",
            "OS": "13623", "Tarefa": "Handover", "Código": "ABC-UFV100-INV1", "Pessoa (HMAC)": "cod1",
            "Detalhe": "esperando a APR do dia de 04/11", "Resolvido em": resolvido, **k}


QUEM = {"cod1": ("pessoa@exemplo.com", "Fulano de Tal")}


def test_so_as_abertas_na_lista_da_mais_antiga_para_a_mais_nova():
    linhas = [_r("a", "fila_parada", "2026-12-14T10:00:00Z"), _r("b", "registro_apr", "2026-11-05T10:00:00Z"),
              _r("c", "registro_apr", "2026-11-01T10:00:00Z", resolvido="2026-11-02T10:00:00Z"),
              _r("d", "exec_alheia", "2026-12-01T10:00:00Z", resolvido="None")]     # o App manda "None" na aberta
    p = PE.montar(linhas, QUEM, AGORA)
    assert [i["id"] for i in p["abertas"]] == ["b", "d", "a"]
    assert p["por_tipo"] == [("Esperando a APR do dia", 1), ("Execução de outra pessoa", 1), ("Fila parada", 1)]
    assert p["resolvidas_7d"] == 0 and p["total"] == 4


def test_a_linha_traz_a_pessoa_pelo_nome_e_ha_quantos_dias():
    p = PE.montar([_r("a", "fila_parada", "2026-12-12T21:00:00Z")], QUEM, AGORA)
    i = p["abertas"][0]
    assert i["pessoa"] == "Fulano Tal" and i["tipo"] == "Fila parada" and i["dias"] == 3
    assert i["desde"].strftime("%d/%m %H:%M") == "12/12 18:00"     # em Brasília
    assert (i["os"], i["usina"], i["codigo"], i["detalhe"]) == ("13623", "Cliente - Usina 1 - SP", "ABC-UFV100-INV1",
                                                                 "esperando a APR do dia de 04/11")
    # o detalhe que repete o tipo (o registro_apr) fica só com o que falta
    j = PE.montar([_r("b", "registro_apr", "2026-12-12T21:00:00Z")], QUEM, AGORA)["abertas"][0]
    assert j["detalhe"] == "de 04/11"


def test_tipo_novo_do_app_aparece_com_o_nome_que_veio_e_sem_pessoa_vira_traco():
    p = PE.montar([_r("a", "coisa_nova", "2026-12-14T10:00:00Z", **{"Pessoa (HMAC)": ""})], QUEM, AGORA)
    assert p["abertas"][0]["tipo"] == "coisa_nova" and p["abertas"][0]["pessoa"] == "—"


def test_resolvidas_dos_ultimos_7_dias_contam():
    p = PE.montar([_r("a", "fila_parada", "2026-12-01T10:00:00Z", resolvido="2026-12-10T10:00:00Z"),
                   _r("b", "fila_parada", "2026-11-01T10:00:00Z", resolvido="2026-11-02T10:00:00Z")], QUEM, AGORA)
    assert p["resolvidas_7d"] == 1 and p["abertas"] == []


def test_a_aba_do_raio_x_abre_e_mostra_as_pendencias(logado, monkeypatch):
    from nexus.casca import raio_x as R
    monkeypatch.setattr(R, "_processador", lambda janela_s=1.0: {"pct": 1, "nucleos": 4, "carga": [0, 0, 0],
                                                                 "maquina": None})
    monkeypatch.setattr(PE, "ler", lambda: PE.montar([_r("a", "fila_parada", "2026-12-14T10:00:00Z")], QUEM, AGORA))
    html = logado.get("/t/base/raio-x?aba=pendencias").get_data(as_text=True)
    assert "Pendências do App" in html and "Fila parada" in html and "13623" in html and "Fulano Tal" in html
    # as outras abas não leem o livro (o Raio-X segue leve quando o Nexus está lento)
    monkeypatch.setattr(PE, "ler", lambda: (_ for _ in ()).throw(AssertionError("leu fora da aba")))
    assert logado.get("/t/base/raio-x?aba=agora").status_code == 200
