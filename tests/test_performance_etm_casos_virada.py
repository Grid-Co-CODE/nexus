"""A virada dos casos de ETM (spec 9; Levi, 03/12/2026: "Toda usina com OS de ETM na história ganha o seu caso [...] para
nada sumir com a saída do Histórico"): o plano (puro) sobre a cópia das OS de ETM, as marcações por OS, a cópia das filhas
e a ligação OS → usina; o ensaio em planilha, que vai ao Levi ANTES de gravar; e a gravação, uma vez só, que o
`casos.montar` lê de volta no estado do plano.

Banco de mentira (`pg_falso`), Fracttal dublado (`os_equipe.filhas`, `leitura._reler`) e ligação de mentira ("Alfa" → 1,
"Beta" → 2, "Gama" → 3, "Delta" → 4, "Teta" → 5; o resto não liga). As marcações vêm no formato do `marcas.estado`,
chaveadas pelo `wid` da OS (o `os_id` que o `marcas._evento` grava é o id do Fracttal, não o nº). Nenhuma usina, cliente
ou pessoa real."""
import io
import time
from datetime import datetime, timezone

import pytest
from openpyxl import load_workbook

from etm_casos_apoio import BRT, os_
from test_engenharia_etm import banco  # noqa: F401
from nexus.engenharia import acompanhamento as AC
from nexus.engenharia import os_equipe
from nexus.performance.etm import casos as C
from nexus.performance.etm import filhas, leitura, livro, retrato, virada

USINAS = {"Alfa": 1, "Beta": 2, "Gama": 3, "Delta": 4, "Teta": 5}
NOMES = {uid: f"Usina {nome}" for nome, uid in USINAS.items()}


def _liga(o) -> tuple:
    for nome, uid in USINAS.items():
        if f"Usina {nome} " in o["usina"]:
            return uid, "de-para do Fracttal"
    return None, None


def _os(folio, usina, wid, status, fim=""):
    # `fim_iso` só com o dia, como o `os_equipe._cartao` grava
    return os_(folio, usina=f"Cliente X - Usina {usina} - MG", wid=wid, status=status, fim=fim,
               criada="2026-11-01T08:00")


def _aberta(folio, usina, wid):
    return _os(folio, usina, wid, "Em Processo")


def _concluida(folio, usina, wid, fim="2026-11-20"):
    return _os(folio, usina, wid, "Concluída", fim)


def _cancelada(folio, usina, wid, fim=""):
    return _os(folio, usina, wid, "Cancelada", fim)


def _marca(*, diagnostico=False, finalizado=False, acompanhamento=False) -> dict:
    """Uma OS no formato do `marcas.estado` (só as chaves que a virada lê)."""
    q = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)
    return {"diagnostico_id": 1 if diagnostico else None, "diagnostico_em": q if diagnostico else None,
            "acompanhamento": acompanhamento, "finalizado": finalizado, "finalizado_em": q if finalizado else None}


def _plano(oss, marcas=None, filhas_=None):
    return virada.planejar(oss, marcas or {}, filhas_ or {}, _liga)


def _caso(plano, uid) -> dict:
    return next(c for c in plano["casos"] if c["usina_id"] == uid)


def _valores(wb) -> str:
    return " ".join(str(v) for ws in wb for linha in ws.iter_rows(values_only=True) for v in linha if v is not None)


# ── o plano (spec 9) ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_aberta_vira_aberto():
    plano = _plano([_aberta("18428", "Alfa", 501),
                    # R15: a concluída que espera a Performance entra no ciclo, DEPOIS das abertas (senão o finalizado
                    # que a resolução grava nas OS do ciclo, spec 6.1, nunca chegaria nela); a finalizada e a cancelada,
                    # não (ficam no ciclo 0)
                    _concluida("18400", "Alfa", 500), _concluida("18401", "Alfa", 503), _cancelada("18402", "Alfa", 504)],
                   {"503": _marca(finalizado=True)})
    c = _caso(plano, 1)
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("abe", ["18428", "18400"], None)
    assert c["por"] == "OS 18428 aberta no Fracttal; e 1 concluída a conferir (OS 18400)"
    assert plano["contas"] == {"abe": 1, "tra": 0, "con": 0, "res": 0, "sem_folio": 0} and plano["sem_ligacao"] == []


def test_aberta_com_filha_vira_tratamento():
    filha = os_("18450", criada="2026-11-12T08:00")
    plano = _plano([_aberta("18431", "Alfa", 502), _aberta("18428", "Alfa", 501), _concluida("18300", "Alfa", 701),
                    _concluida("18310", "Alfa", 711),
                    # o "Criar OS filha" feito na própria ETM cai também na cópia de ETM: é filha, não outra OS pai
                    _aberta("18450", "Alfa", 601)], filhas_={"501": [filha]})
    c = _caso(plano, 1)
    # as abertas primeiro, depois as concluídas a conferir (mesmo com o nº menor)
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("tra", ["18428", "18431", "18300", "18310"], None)
    assert c["por"] == ("OS 18428 e 18431 abertas no Fracttal; com OS filha na 18428; e 2 concluídas a conferir "
                        "(OS 18300, 18310)")
    assert plano["sem_ligacao"] == []
    # sem filha na cópia, a mesma usina é só Aberto
    assert _caso(_plano([_aberta("18428", "Alfa", 501)], filhas_={"999": [filha]}), 1)["estado"] == "abe"


def test_concluida_sem_finalizado_vira_conferencia():
    oss = [_concluida("18300", "Beta", 701), _concluida("18301", "Beta", 702), _concluida("18302", "Beta", 703)]
    # pelo wid: a marcação chaveada pelo nº da OS ("18301") não encerraria nada
    marcas = {"702": _marca(finalizado=True), "703": _marca(diagnostico=True)}
    c = _caso(_plano(oss, marcas), 2)
    # só a que segue aberta para a Performance (sem o finalizado nem o diagnóstico) entra no ciclo
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("con", ["18300"], None)
    assert "18300" in c["por"]
    assert _caso(_plano(oss, {"18301": _marca(finalizado=True), "703": _marca(diagnostico=True)}), 2)["oss"] == \
        ["18300", "18301"]


def test_acompanhamento_sem_finalizado_vira_conferencia():
    oss = [_concluida("18310", "Beta", 711), _concluida("18320", "Gama", 721)]
    marcas = {"711": _marca(diagnostico=True, acompanhamento=True),                  # diagnóstico, mas em acompanhamento
              "721": _marca(diagnostico=True, acompanhamento=True, finalizado=True)}  # acompanhamento já finalizado
    plano = _plano(oss, marcas)
    beta = _caso(plano, 2)
    assert (beta["estado"], beta["oss"]) == ("con", ["18310"]) and "acompanhamento" in beta["por"]
    assert _caso(plano, 3)["estado"] == "res"


def test_tudo_finalizado_vira_resolvido_com_a_data():
    oss = [_concluida("18330", "Delta", 731, fim="2026-11-10"), _concluida("18331", "Delta", 732, fim="2026-11-26"),
           _concluida("18332", "Delta", 733, fim="2026-11-18")]
    marcas = {"731": _marca(finalizado=True), "732": _marca(diagnostico=True), "733": _marca(finalizado=True)}
    c = _caso(_plano(oss, marcas), 4)
    assert (c["estado"], c["oss"], c["data_id_conclusao"]) == ("res", [], 20261126)
    assert "26/11/2026" in c["por"]
    assert _plano(oss, marcas)["contas"] == {"abe": 0, "tra": 0, "con": 0, "res": 1, "sem_folio": 0}


def test_os_sem_numero_entra_na_conta():
    # R16 (regra 4: não liga = vazio + conta): a OS sem nº, ou com letra, não vira caso nem some calada
    oss = [_aberta("18428", "Alfa", 501), _aberta("", "Beta", 502), _aberta("OS-A", "Gama", 503)]
    plano = _plano(oss)
    assert [c["usina_id"] for c in plano["casos"]] == [1] and plano["contas"]["sem_folio"] == 2
    wb = load_workbook(io.BytesIO(virada.planilha(plano, NOMES.get)))
    contas = {linha[0]: linha[1] for linha in wb["Contas"].iter_rows(min_row=2, values_only=True)}
    assert contas["OS sem número (não viram caso)"] == 2


def test_cancelada_nao_conta_como_aberta():
    oss = [_concluida("18340", "Alfa", 741, fim="2026-11-20"), _cancelada("18341", "Alfa", 742, fim="2026-11-25"),
           # concluída aberta para a Performance e uma cancelada: Em conferência só com a concluída
           _concluida("18342", "Beta", 743), _cancelada("18343", "Beta", 744),
           # só canceladas: a usina tem OS de ETM na história e ganha o caso, Resolvido no dia da última
           _cancelada("18344", "Gama", 745, fim="2026-11-05"), _cancelada("18345", "Gama", 746, fim="2026-11-07")]
    plano = _plano(oss, {"741": _marca(finalizado=True)})
    alfa, beta, gama = (_caso(plano, u) for u in (1, 2, 3))
    # a data é a da última conclusão, não a do cancelamento depois dela
    assert (alfa["estado"], alfa["oss"], alfa["data_id_conclusao"]) == ("res", [], 20261120)
    assert (beta["estado"], beta["oss"]) == ("con", ["18342"])
    assert (gama["estado"], gama["oss"], gama["data_id_conclusao"]) == ("res", [], 20261107)
    assert "cancelada" in gama["por"]


def test_sem_ligacao_vai_para_a_aba_propria():
    plano = _plano([_aberta("18499", "Zeta", 799), _aberta("18428", "Alfa", 501)])
    assert plano["sem_ligacao"] == ["18499"] and [c["usina_id"] for c in plano["casos"]] == [1]
    wb = load_workbook(io.BytesIO(virada.planilha(plano, NOMES.get)))
    sem = list(wb["Sem ligação"].iter_rows(values_only=True))
    assert len(sem) == 2 and sem[1][0] == 18499 and "Usina Zeta" in sem[1][1]
    contas = {linha[0]: linha[1] for linha in wb["Contas"].iter_rows(min_row=2, values_only=True)}
    assert contas["OS sem ligação (não viram caso)"] == 1 and contas["Total de casos"] == 1


def test_planilha_abre_no_openpyxl():
    plano = _plano([_aberta("18428", "Alfa", 501), _concluida("18400", "Alfa", 500), _concluida("18300", "Beta", 701),
                    _concluida("18330", "Delta", 731, fim="2026-11-26")], {"731": _marca(finalizado=True)})
    wb = load_workbook(io.BytesIO(virada.planilha(plano, NOMES.get)))
    assert wb.sheetnames == ["Casos", "Sem ligação", "Contas"]
    casos = list(wb["Casos"].iter_rows(values_only=True))
    assert casos[0] == ("Usina", "Estado", "OS no ciclo", "Data da conclusão", "Por quê", "usina_id")
    assert [linha[:4] for linha in casos[1:]] == [("Usina Alfa", "Aberto", "18428, 18400", None),
                                                  ("Usina Beta", "Em conferência", "18300", None),
                                                  ("Usina Delta", "Resolvido", None, datetime(2026, 11, 26))]
    assert [linha[5] for linha in casos[1:]] == [1, 2, 4] and all(linha[4] for linha in casos[1:])
    contas = list(wb["Contas"].iter_rows(values_only=True))
    assert contas == [("Estado", "Casos"), ("Aberto", 1), ("Em tratamento", 0), ("Em conferência", 1),
                      ("Resolvido", 1), ("Total de casos", 3), ("OS sem ligação (não viram caso)", 0),
                      ("OS sem número (não viram caso)", 0)]
    # nenhum nome de pessoa (o responsável da OS, "Pessoa A", está na cópia do Fracttal)
    assert "Pessoa A" not in _valores(wb)


# ── a gravação ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _historia():
    """Uma usina em cada estado, com os dois casos do Task 4 que a dobra podia errar pela ordem da gravação: uma OS
    concluída a conferir e uma aberta (Aberto, as duas no ciclo: R15) e duas concluídas sem o finalizado (Em conferência).
    A finalizada da Alfa fica fora do ciclo."""
    oss = [_concluida("18400", "Alfa", 500), _aberta("18428", "Alfa", 501), _concluida("18401", "Alfa", 503),
           _concluida("18301", "Beta", 702), _concluida("18300", "Beta", 701),
           _aberta("18320", "Gama", 721), _concluida("18321", "Gama", 722),
           _concluida("18330", "Delta", 731, fim="2026-11-26"),
           _cancelada("18344", "Teta", 745, fim="2026-11-07"),
           _aberta("18499", "Zeta", 799)]
    return (oss, {"731": _marca(finalizado=True), "503": _marca(finalizado=True)},
            {"721": [os_("18450", criada="2026-11-12T08:00")]})


def test_gravar_e_montar_concordam(banco):  # noqa: F811
    oss, marcas, fil = _historia()
    plano = virada.planejar(oss, marcas, fil, _liga)
    assert {c["usina_id"]: c["estado"] for c in plano["casos"]} == {1: "abe", 2: "con", 3: "tra", 4: "res", 5: "res"}
    # o plano não depende da ordem da cópia
    assert virada.planejar(list(reversed(oss)), marcas, fil, _liga) == plano
    assert virada.gravar(plano) == 5
    eventos = livro._reler()["eventos"]
    assert [C._folio(e.get("os_folio")) for e in eventos if e["evento"] == "os_ligada"] == \
        ["18428", "18400", "18300", "18301", "18320", "18321"]
    assert sum(e["evento"] == "migracao" for e in eventos) == 5
    # a virada é do sistema: sem pessoa e sem texto (regra 8), origem "migracao"
    assert all(e["origem"] == "migracao" and not e.get("pessoa_hmac") and not e.get("dados_cifrados") for e in eventos)
    assert {C._folio(e.get("os_id")) for e in eventos if e["evento"] == "os_ligada"} == \
        {"501", "500", "701", "702", "721", "722"}
    casos, contas = C.montar(eventos, oss, fil, {}, _liga)
    assert set(casos) == {1, 2, 3, 4, 5} and contas["sem_ligacao"] == 1 and contas["ignorados"] == 0
    for p in plano["casos"]:
        c = casos[p["usina_id"]]
        assert (c.estado, c.atual.pais, c.atual.origem, len(c.ciclos)) == (p["estado"], p["oss"], "migracao", 1)
    assert casos[4].atual.resolvido_em == datetime(2026, 11, 26, tzinfo=BRT) and casos[4].atual.resolvido_por == "migracao"
    assert casos[3].atual.filhas == {"18320": ["18450"]}
    assert virada.conferir(plano, casos) == []


def test_virada_nao_roda_duas_vezes(banco):  # noqa: F811
    assert virada.gravar(_plano([_aberta("18428", "Alfa", 501)])) == 1
    antes = livro._reler()["eventos"]
    dia = C._hora(antes[0]["registrado_em"], timezone.utc).astimezone(BRT).strftime("%d/%m")
    with pytest.raises(AC.Recusada, match=f"A virada já rodou em {dia}"):
        virada.gravar(_plano([_aberta("18428", "Alfa", 501)]))
    # nem um plano de outras usinas: a virada é uma vez só
    with pytest.raises(AC.Recusada, match="A virada já rodou"):
        virada.gravar(_plano([_aberta("18440", "Beta", 502)]))
    assert len(livro._reler()["eventos"]) == len(antes)


def test_a_virada_vale_na_hora_da_foto_do_fracttal(banco):  # noqa: F811
    """I1/R26 (revisão final, 04/12/2026): a virada leva a hora da FOTO do Fracttal (`t0`, tomada antes da releitura), e
    não a da escrita. Com a hora da escrita, a OS criada no intervalo caía antes da virada (ciclo 0) e nunca virava caso,
    e a OS que concluiu no intervalo deixava o caso preso em Aberto; o livro só cresce e a virada roda uma vez."""
    t0 = datetime(2026, 12, 4, 3, 0, tzinfo=timezone.utc)            # 04/12 00:00 em Brasília
    plano = _plano([_aberta("18428", "Alfa", 501)])
    assert virada.gravar(plano, quando=t0) == 1
    eventos = livro._reler()["eventos"]
    assert {e["registrado_em"] for e in eventos} == {"2026-12-04T03:00:00Z"}
    # depois da foto e antes da escrita: a 18428 concluiu (00:30) e a Beta ganhou a 1ª OS de ETM (00:05)
    concluiu = os_("18428", usina="Cliente X - Usina Alfa - MG", wid=501, status="Concluída", fim="2026-12-04",
                   atividade="2026-12-04T00:30", criada="2026-11-01T08:00")
    nova = os_("18490", usina="Cliente X - Usina Beta - MG", wid=502, criada="2026-12-04T00:05")
    casos, contas = C.montar(eventos, [concluiu, nova], {}, {}, _liga)
    assert casos[1].estado == "con" and casos[1].atual.pais == ["18428"]
    assert casos[2].estado == "abe" and casos[2].atual.pais == ["18490"] and casos[2].atual.origem == "fracttal"
    assert contas["ignorados"] == 0


# ── a linha de comando (R13: provada aqui, sem Fracttal nem banco de verdade) ──────────────────────────────────────────
class _Ligador:
    def usina(self, texto, codigo):
        return _liga({"usina": texto or ""})


class _BaseFalsa:
    lig = _Ligador()

    def onde(self, uid, nome_da_fonte=""):
        return {"usina": NOMES.get(uid) or nome_da_fonte, "cliente": "Cliente X"}


@pytest.fixture
def linha(banco, monkeypatch):  # noqa: F811
    """A ferramenta com o Fracttal dublado: `leitura._reler` põe a cópia das OS; `os_equipe.filhas` responde por wid
    (`cai`: os wid que o Fracttal recusa)."""
    from ferramentas import etm_virada
    oss, _marcas, _fil = _historia()
    est = {"oss": oss, "filhas": {721: [os_("18450", criada="2026-11-12T08:00")]}, "cai": set(), "pedidos": []}

    def reler(app):
        leitura._EST.update(os=list(est["oss"]), etms={}, ts=time.time(), erro="", erro_setores="")

    def filhas_de(wid):
        est["pedidos"].append(wid)
        if wid in est["cai"]:
            raise RuntimeError("recusou")
        return list(est["filhas"].get(wid, []))
    monkeypatch.setattr(leitura, "_reler", reler)
    monkeypatch.setattr(os_equipe, "filhas", filhas_de)
    monkeypatch.setattr(retrato, "_base", _BaseFalsa)
    filhas.limpar()
    yield etm_virada, est
    filhas.limpar()
    leitura.limpar()


def test_linha_de_comando_ensaio_nao_grava_e_gravar_grava(app, linha, tmp_path):
    cli, est = linha
    saida = tmp_path / "ensaio.xlsx"
    rel = cli.rodar(app, ensaio=str(saida))
    # sem o finalizado nas marcações (o livro está vazio), a Delta também fica Em conferência
    assert rel["contas"] == {"abe": 1, "tra": 1, "con": 2, "res": 1, "sem_folio": 0} and rel["sem_ligacao"] == 1
    assert not rel["avisos"] and not rel["ja_rodou"]
    assert sorted(est["pedidos"]) == [501, 721]                # as filhas só das OS abertas que ligam a uma usina
    assert load_workbook(saida).sheetnames == ["Casos", "Sem ligação", "Contas"]
    assert livro._reler()["eventos"] == []                      # o ensaio não grava nada no banco
    rel = cli.rodar(app, gravar=True)
    # gravou e conferiu: o livro relido, dobrado com as mesmas cópias, dá a cada usina o estado do plano
    assert rel["gravados"] == 5 and rel["divergencias"] == []
    assert sum(e["evento"] == "migracao" for e in livro._reler()["eventos"]) == 5


def test_linha_de_comando_grava_com_a_hora_de_antes_da_releitura(app, linha, monkeypatch):
    """I1/R26: o `--gravar` passa ao `virada.gravar` o `t0` que o `preparar` tomou ANTES de reler o Fracttal; os passos
    com data depois dele dobram depois da migração (a OS criada no meio da releitura e da escrita não se perde)."""
    cli, _est = linha
    vistos = {}
    reler_de_verdade = leitura._reler

    def reler(app_):
        vistos["releitura"] = datetime.now(timezone.utc)
        reler_de_verdade(app_)
    monkeypatch.setattr(leitura, "_reler", reler)
    de_verdade = virada.gravar

    def gravar(plano, quando=None):
        vistos["quando"] = quando
        return de_verdade(plano, quando=quando)
    monkeypatch.setattr(virada, "gravar", gravar)
    rel = cli.rodar(app, gravar=True)
    assert rel["gravados"] == 5 and rel["divergencias"] == []
    q = vistos["quando"]
    assert q is not None and q.tzinfo is not None and q <= vistos["releitura"]
    assert {e["registrado_em"] for e in livro._reler()["eventos"]} == {q.astimezone(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")}


def test_linha_de_comando_nao_grava_com_aviso(app, linha, tmp_path, monkeypatch):
    cli, est = linha
    esperas = []
    monkeypatch.setattr(cli, "_esperar", esperas.append)
    est["cai"] = {721}                         # a filha da Gama não veio: o plano diria Aberto no lugar de Em tratamento
    rel = cli.rodar(app, ensaio=str(tmp_path / "ensaio.xlsx"))
    assert rel["avisos"] and (tmp_path / "ensaio.xlsx").exists()
    # tentou as vezes todas, com a espera entre elas, antes de desistir
    assert est["pedidos"].count(721) == cli.FILHAS_TENTATIVAS
    assert esperas == [cli.FILHAS_ESPERA_S] * (cli.FILHAS_TENTATIVAS - 1)
    with pytest.raises(RuntimeError, match="aviso"):
        cli.rodar(app, gravar=True)
    assert livro._reler()["eventos"] == []


def test_linha_de_comando_rele_as_filhas_que_o_fracttal_recusou(app, linha, tmp_path, monkeypatch):
    """04/12/2026, a 1ª virada de verdade: uma pai em 79 voltou 429 ao pedir as filhas, logo depois da leitura das OS de
    ETM (a cota do Fracttal é da empresa inteira); relida um minuto depois, veio inteira. A ferramenta espera e relê antes
    de desistir, e o plano sai sem aviso, com a filha que veio na 2ª vez."""
    cli, est = linha
    esperas = []
    monkeypatch.setattr(cli, "_esperar", esperas.append)
    est["cai"] = {721}
    filhas_de = os_equipe.filhas

    def cai_uma_vez(wid):
        try:
            return filhas_de(wid)
        finally:
            est["cai"].discard(wid)            # o 429 passou: o próximo pedido dessa pai responde
    monkeypatch.setattr(os_equipe, "filhas", cai_uma_vez)
    rel = cli.rodar(app, ensaio=str(tmp_path / "ensaio.xlsx"))
    assert rel["avisos"] == []
    assert rel["contas"]["tra"] == 1                     # a Gama, com a filha que veio na releitura
    assert est["pedidos"].count(721) == 2 and esperas == [cli.FILHAS_ESPERA_S]
    # só a que falhou é pedida de novo: reler as outras encheria a cota outra vez e o 429 voltaria no fim da fila
    assert all(est["pedidos"].count(w) == 1 for w in set(est["pedidos"]) - {721}) and est["pedidos"][-1] == 721


def _main(monkeypatch, app, argv):
    """O `main` da ferramenta com o app do teste no lugar do `create_app` (o `.env` do servidor) e sem ligar o porteiro
    (ele embrulharia o `Session.send` da suíte inteira)."""
    import nexus
    from ferramentas import etm_virada
    from nexus.casca import fracttal_conta
    monkeypatch.setattr(nexus, "create_app", lambda: app)
    monkeypatch.setattr(fracttal_conta, "ligar", lambda: None)
    etm_virada.main(argv)


def test_linha_de_comando_confere_depois_de_gravar(app, linha, monkeypatch, capsys):
    # R16 (conferir antes e depois de gravar): o que foi gravado sai diferente do plano (aqui, dublado: a Alfa gravada
    # como Resolvido) e a ferramenta diz cada divergência e sai com erro
    de_verdade = virada.gravar

    def gravar_torto(plano, quando=None):
        torto = {**plano, "casos": [dict(c, estado="res", oss=[], data_id_conclusao=20261120) if c["usina_id"] == 1
                                    else c for c in plano["casos"]]}
        return de_verdade(torto, quando=quando)
    monkeypatch.setattr(virada, "gravar", gravar_torto)
    with pytest.raises(SystemExit) as saida:
        _main(monkeypatch, app, ["--gravar"])
    assert saida.value.code == 1
    texto = capsys.readouterr().out
    assert "Usina Alfa (1): o plano dá Aberto com 18428, 18400, 18401; o livro dá Resolvido sem OS" in texto
    assert "Usina Beta" not in texto.split("}")[-1]           # só a que divergiu, depois das contas


def test_ensaio_avisa_quando_a_virada_ja_rodou(app, linha, monkeypatch, capsys, tmp_path):
    livro.gravar_com(lambda antes: [livro.novo_evento(None, usina_id=9, usina_ligada_por="teste", ciclo=1,
                                                      evento="migracao", origem="migracao", quem=None,
                                                      quando=datetime(2026, 12, 4, 3, 0, tzinfo=timezone.utc),
                                                      estado_para="res", data_id_conclusao=20261101)])
    _main(monkeypatch, app, ["--ensaio", str(tmp_path / "ensaio.xlsx")])
    texto = capsys.readouterr().out
    assert texto.splitlines()[0] == "A virada já rodou em 04/12; o --gravar vai recusar"
    assert (tmp_path / "ensaio.xlsx").exists()                # o ensaio sai assim mesmo
