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
            "linha_do_tempo", "erros", "diagnosticos", "criar_os"} <= set(g)
    # o "Comentar em" saiu da gaveta (Levi, 06/12/2026: "Deixe só comentário mesmo"): o comentário vai sempre ao caso
    assert "comentar_em" not in g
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
    # "problema": o lápis do "O problema" (05/12/2026), no caso em andamento
    assert g["acoes"] == ["ligar_os", "desligar_os", "diagnostico", "resolver", "mover", "problema", "comentar"]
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
    assert g["estado"] == "sug" and g["acoes"] == ["confirmar", "problema", "comentar"] and g["etms"] == ["BET200-ESTM1", "BET200-ESTM2"]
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
    # Levi, 05/12/2026 (rodada 2): o passo da OS do Fracttal é "data · OS N · título" com o status à direita; o
    # "Fracttal" saiu do "quem" (o status já diz de onde veio)
    c2, c1, c0 = ([(p["tipo"], p["titulo"], p["quem"], p["status"]) for p in b["passos"]] for b in blocos)
    assert c2 == [("comentario", "comentou no caso", "Pessoa A", ""), ("reaberto", "reabriu o caso", "alguém", "")]
    assert c1 == [("comentario_os", "comentou na OS 18431", "Pessoa B", ""),
                  ("resolvido", "resolveu o caso", "alguém", ""), ("os_criada", "Corretiva · ETM", "", "criada")]
    assert c0 == [("avulso", "comentou na usina (sem OS)", "Pessoa A", ""),
                  ("os_concluida", "ETM sem sinal", "", "concluída"), ("os_criada", "ETM sem sinal", "", "criada")]
    assert [p["os"] for p in blocos[2]["passos"]] == ["", "18300", "18300"]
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
    linhas = [(x["tipo"], x["os"], x["titulo"], x["quando"], x["status"]) for x in passos]
    assert ("os_cancelada", "8327", "Teste no Fracttal", "24/06 13:46", "criada às 13:30 e cancelada") in linhas
    assert ("os_cancelada", "8400", "Outra", "25/06 10:00", "criada em 20/06 e cancelada") in linhas
    assert not [x for x in passos if x["tipo"] == "os_criada" and x["os"] in ("8327", "8400")]
    # a concluída segue com as duas linhas; a cancelada sem a criada (de antes da cópia) segue como era
    assert [x["tipo"] for x in passos if x["os"] == "2181"] == ["os_concluida", "os_criada"]
    assert [(x["titulo"], x["status"]) for x in passos if x["os"] == "9000"] == [("Sem a criada na cópia", "cancelada")]
    assert len(passos) == 5


def test_a_data_do_ciclo_de_outro_ano_leva_o_ano():
    """Levi, 06/12/2026: a Timon 100 abriu em 19/12/2025 e o cabeçalho dizia "CICLO 1 · ABERTO EM 19/12", que parece uma
    data no futuro. A data de outro ano leva o ano; a do ano corrente fica como era. É o critério dos passos da linha do
    tempo (o passo de 19/12/2025 já mostrava o ano): uma função só para os dois."""
    from datetime import date
    from types import SimpleNamespace

    from nexus.performance.etm.casos import Ciclo

    def q(a, m, d):
        return datetime(a, m, d, 10, 0, tzinfo=LT.BRT)

    def ciclo(n, estado, aberto, **k):
        return Ciclo(n=n, aberto_em=aberto, origem="fracttal", estado=estado, mudou_em=k.pop("mudou", aberto), **k)

    def rotulos(*ciclos):
        return [(b["rotulo"], b["voltou_em"])
                for b in LT.montar(SimpleNamespace(antes=[], ciclos=list(ciclos)), {}, {}, hoje=date(2026, 12, 6))]
    assert rotulos(ciclo(1, "abe", q(2025, 12, 19))) == [("Ciclo 1 · aberto em 19/12/2025", None)]
    assert rotulos(ciclo(1, "abe", q(2026, 10, 1))) == [("Ciclo 1 · aberto em 01/10", None)]
    # o ciclo resolvido que atravessou o ano e o que voltou depois: cada data com o seu critério
    assert rotulos(ciclo(1, "res", q(2025, 12, 19), resolvido_em=q(2026, 1, 10), resolvido_por="pessoa"),
                   ciclo(2, "abe", q(2026, 10, 1))) == [("Ciclo 2 · aberto em 01/10", "01/10"),
                                                         ("Ciclo 1 · 19/12/2025 a 10/01", None)]
    assert rotulos(ciclo(1, "res", q(2025, 3, 2), resolvido_em=q(2025, 3, 9), resolvido_por="migracao"),
                   ciclo(2, "des", q(2025, 11, 30), mudou=q(2026, 1, 2))) == [
        ("Ciclo 2 · 30/11/2025 a 02/01", "30/11/2025"), ("Ciclo 1 · resolvido em 09/03/2025, antes dos casos", None)]
    # o passo de 19/12/2025 já levava o ano: o mesmo critério
    assert LT._quando_txt(q(2025, 12, 19), date(2026, 12, 6)) == "19/12/2025 10:00"
    assert LT._quando_txt(q(2026, 12, 1), date(2026, 12, 6)) == "01/12 10:00"


def test_a_virada_nao_aparece_na_linha_do_tempo_mas_segue_no_livro_e_na_dobra(mesa, cliente):
    """Levi, 05/12/2026: "Que porra é essa virada aí? [...] não tem porque tá aí." Os passos com origem "migracao" (o "a
    virada: o caso entrou em X" e os "a virada ligou a OS N", todos na mesma hora) não são desenhados; continuam no livro
    e na dobra."""
    mesa["os"] = [OS_ALFA]
    livro.gravar_com(lambda antes: [ev("migracao", "2026-11-20T03:00:00Z", usina_id=1, estado_para="tra"),
                                    ev("os_ligada", "2026-11-20T03:00:00Z", usina_id=1, os_folio=18431, os_id=501,
                                       origem="migracao"),
                                    ev("comentario", "2026-11-27T10:00", usina_id=1)])
    livro.limpar()
    g = _gaveta(cliente, 1).get_json()
    passos = [p for b in g["linha_do_tempo"] for p in b["passos"]]
    assert [p["tipo"] for p in passos] == ["comentario", "os_criada"]
    assert not [p for p in passos if "virada" in p["titulo"].lower() or p["quem"] == "Virada"]
    # o livro e a dobra seguem com ela: o caso veio da virada em Em tratamento, com a OS ligada
    assert _tipos(1) == ["migracao", "os_ligada", "comentario"]
    c = retrato.retrato().casos[1]
    assert c.estado == "tra" and c.atual.pais == ["18431"] and c.atual.origem == "migracao"


def test_a_linha_do_tempo_com_a_data_na_frente_e_a_bolinha_com_nome_no_node():
    """Levi, 05/12/2026 (rodada 2): cada passo começa pela data; o da OS do Fracttal é "DD/MM HH:MM · OS N · título" com o
    status à direita, em pouco contraste; os outros, "DD/MM HH:MM · quem · o que fez" e o texto embaixo. Cada bolinha diz
    o que é (`title` e `aria-label`), pelo tipo do passo."""
    g = {"linha_do_tempo": [{"ciclo": 1, "rotulo": "Ciclo 1 · aberto em 25/11", "voltou_em": None, "passos": [
        {"tipo": "comentario", "quando": "27/11 10:00", "quem": "Pessoa A", "titulo": "comentou no caso",
         "texto": "O datalogger reiniciou", "status": "", "os": "", "url": ""},
        {"tipo": "os_cancelada", "quando": "26/11 09:16", "quem": "", "titulo": "Teste <b>dos</b> sensores",
         "texto": "", "status": "criada às 09:00 e cancelada", "os": "18431", "url": ""},
        {"tipo": "filha_criada", "quando": "26/11 09:00", "quem": "", "titulo": "Troca do piranômetro",
         "texto": "Filha da OS 18431", "status": "filha criada", "os": "18450", "url": ""},
        {"tipo": "movido", "quando": "25/11 11:00", "quem": "Pessoa B", "titulo": "moveu de Aberto para Em tratamento",
         "texto": "", "status": "", "os": "", "url": ""}]}]}
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, g = JSON.parse(process.argv[2]);
    const tipos = ["os_criada", "os_concluida", "os_cancelada", "filha_criada", "comentario", "comentario_os", "movido",
                   "diagnostico", "resolvido", "reaberto", "problema", "demanda", "marca", "avulso", "apontado",
                   "confirmado", "os_ligada", "os_desligada", "etm_escolhida", "tipo_que_nao_existe"];
    process.stdout.write(JSON.stringify({linha: E.htmlLinha(g),
      nomes: tipos.map(t => E.nomeDoPonto({tipo: t, status: ""})),
      criadaECancelada: E.nomeDoPonto({tipo: "os_cancelada", status: "criada às 09:00 e cancelada"})}));
    """
    d = _no_node(script, json.dumps(g))
    linha = d["linha"]
    assert d["nomes"][:10] == ["OS criada", "OS concluída", "OS cancelada", "OS filha criada", "Comentário",
                               "Comentário na OS", "Mudança de estado", "Diagnóstico", "Caso resolvido", "Caso reaberto"]
    assert all(d["nomes"]) and d["nomes"][-1] == "Passo do caso" and d["criadaECancelada"] == "OS criada e cancelada"
    # a bolinha é um elemento com nome (o ::before não leva title)
    assert '<span class="e-tl-p" role="img" title="Comentário" aria-label="Comentário"></span>' in linha
    assert 'title="OS criada e cancelada" aria-label="OS criada e cancelada"' in linha
    assert 'title="OS filha criada"' in linha and 'title="Mudança de estado"' in linha
    # a data na frente; a OS sem o "Fracttal" e com o status à direita; o título da OS escapado
    assert "27/11 10:00 · <b>Pessoa A</b> · comentou no caso" in linha
    assert ("26/11 09:16 · <b>OS 18431</b> · Teste &lt;b&gt;dos&lt;/b&gt; sensores</span>"
            '<span class="e-tl-st">criada às 09:00 e cancelada</span>') in linha
    assert '<span class="e-tl-st">filha criada</span>' in linha and "Filha da OS 18431" in linha
    assert "Fracttal" not in linha
    assert '<div class="e-tl-x">O datalogger reiniciou</div>' in linha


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


# ── a rodada 2 da gaveta (Levi, 05/12/2026, com prints da tela no ar) ─────────────────────────────────────────────────
def test_cada_os_diz_de_quem_pediu_para_o_responsavel(mesa, cliente):
    """"de <quem pediu> para <responsável>": quem pediu é o `solicitante` (o `requested_by`) e, sem ele, o `criado_por`;
    o responsável é o `responsavel` (o `personnel_description` da cópia de ETM) e, nas filhas e ligadas, o `pessoa` do
    `_cartao`. Falta um lado, só o outro; faltam os dois, nada (sem dado não se inventa)."""
    pai = dict(OS_ALFA, solicitante="Pessoa B", criado_por="Pessoa C", responsavel="Pessoa A")
    filha = dict(FILHA, responsavel="", pessoa="Pessoa B", solicitante="", criado_por="Pessoa A")
    ligada = dict(OS_ZETA_CONCLUIDA, responsavel="", solicitante="", criado_por="")
    mesa["os"] = [pai]
    mesa["filhas"] = {"501": [filha]}
    mesa["ligadas"] = {"18500": ligada}
    livro.gravar_com(lambda antes: [ev("os_ligada", "2026-11-25T10:00", usina_id=1, os_folio=18500, os_id=777)])
    livro.limpar()
    g = _gaveta(cliente, 1).get_json()
    p, z = g["oss"]
    assert (p["de"], p["para"]) == ("Pessoa B", "Pessoa A")
    assert (p["filhas"][0]["de"], p["filhas"][0]["para"]) == ("Pessoa A", "Pessoa B")
    assert (z["de"], z["para"]) == ("", "")


def test_a_os_no_node_tem_o_de_para_e_o_menu_de_tres_pontos_em_toda_linha():
    """Rodada 2 (05/12/2026): o Desligar do caso saiu da linha para o menu de três pontos. Rodada 3 (Levi, 06/12/2026:
    "Bote 'Abrir OS' [...] nos três pontos"): o menu existe em TODA linha de OS (pai e filha) com "Abrir a OS" para
    quem vê a gaveta (o mesmo destino e o mesmo alvo do link de antes) e, só na pai e para quem pode, o Desligar do caso.
    O link "Abrir a OS" saiu da linha; o Concluir no Fracttal e o Criar OS filha continuam nela."""
    g = {"usina": "Usina Alfa", "estado": "tra", "fatos": {}, "acoes": ["desligar_os", "comentar"],
         "criar_os": {"filha": {"18431": "/criar?pai=18431"}}, "oss": [
             {"folio": "18431", "wid": 501, "status": "Em Processo", "titulo": "Corretiva", "url": "/os/18431",
              "concluir": True, "de": "Pessoa B", "para": "Pessoa A", "filhas": [
                  {"folio": "18450", "wid": 601, "status": "Em Processo", "titulo": "Troca", "url": "/os/18450",
                   "concluir": False, "de": "", "para": "Pessoa B"}]},
             {"folio": "18500", "wid": 777, "status": "Concluída", "titulo": "Inversor", "url": "/os/18500",
              "concluir": False, "de": "", "para": "", "filhas": []}]}
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, g = JSON.parse(process.argv[2]);
    // quem é de fora: sem ação e sem o Concluir (o servidor só manda o `concluir` para quem pode, `vista.gaveta`)
    const fora = Object.assign({}, g, {acoes: ["comentar"], criar_os: null,
                                       oss: g.oss.map(o => Object.assign({}, o, {concluir: false}))});
    process.stdout.write(JSON.stringify({dentro: E.htmlGaveta(g, {pessoa: true}), fora: E.htmlGaveta(fora, {pessoa: true})}));
    """
    d = _no_node(script, json.dumps(g))
    h = d["dentro"]
    assert '<small class="e-os-sub"><span>OS pai</span><span class="e-os-de">de Pessoa B para Pessoa A</span></small>' in h
    assert '<small class="e-os-sub"><span>OS filha</span><span class="e-os-de">para Pessoa B</span></small>' in h
    assert '<small class="e-os-sub"><span>OS pai</span></small>' in h            # a 18500, sem dado: nada

    def menu(html, folio):
        return html.split(f'id="e-os-menu-{folio}"', 1)[1].split("</span></span>", 1)[0]

    def linha(html, folio):
        return html.split(f'<span class="e-os-num">OS {folio}</span>', 1)[1].split("</li>", 1)[0]
    # o menu de três pontos em toda linha (as duas pai e a filha), acessível (disclosure)
    for html in (h, d["fora"]):
        assert html.count("data-os-menu") == 3 and "ph-dots-three-vertical" in html
        for folio in ("18431", "18450", "18500"):
            assert (f'<button class="e-os-mais" type="button" data-os-menu aria-label="Mais ações da OS {folio}" '
                    f'aria-expanded="false" aria-controls="e-os-menu-{folio}">') in html
            m = menu(html, folio)
            assert m.startswith(" hidden>") and m.count("<a ") == 1
            # o "Abrir a OS" no menu: o mesmo destino e o mesmo alvo (a mesma aba) do link de antes
            assert (f'<a href="/os/{folio}"><i class="ph ph-arrow-square-out" aria-hidden="true"></i>Abrir a OS</a>'
                    in m), folio
            assert "target=" not in m
            # o "Abrir a OS" saiu da linha
            assert "Abrir a OS" not in linha(html, folio).replace(m, "")
    # o Desligar do caso: só nas pai e só para quem desliga
    assert 'data-acao="desligar_os" data-os="18431"' in menu(h, "18431") and "Desligar do caso" in menu(h, "18431")
    assert 'data-acao="desligar_os" data-os="18500"' in menu(h, "18500")
    assert "desligar" not in menu(h, "18450").lower()
    assert "desligar_os" not in d["fora"] and "Desligar" not in d["fora"]
    # o Concluir no Fracttal e o Criar OS filha continuam na linha da pai
    acoes = [x.split("</span>", 1)[0] for x in h.split('class="e-os-acoes">')[1:]]
    assert len(acoes) == 1 and 'data-concluir="18431"' in acoes[0] and "Criar OS filha" in acoes[0]
    assert "desligar" not in acoes[0].lower()
    # a linha sem nenhuma ação na linha (a filha; a pai concluída; tudo para quem é de fora) não leva a linha vazia
    assert 'class="e-os-acoes"' not in linha(h, "18450") and 'class="e-os-acoes"' not in linha(h, "18500")
    assert 'class="e-os-acoes"' not in d["fora"]
    assert h.count("e-os--sem-acoes") == 2 and d["fora"].count("e-os--sem-acoes") == 3


def test_o_de_para_fica_na_linha_do_rotulo_encostado_a_direita():
    """Acabamento da rodada 2 (Levi, 05/12/2026: o de/para "em paralelo com esse campo de OS pai, do outro lado"): na pai o
    de/para parava no meio (a coluna do título termina antes do status) e na filha caía para baixo do "OS filha". O rótulo
    sai de dentro do título e vira a linha 2 da OS, da coluna do título até o fim (por baixo do status e dos três pontos),
    com o de/para encostado à direita; sem caber, quebra para baixo alinhado à direita, sem reticências. A 375 px o nº da
    OS sobe para cima do título, numa linha só ("└ OS 18402" quebrava o número)."""
    css = (JS.parent / "etm.css").read_text(encoding="utf-8")
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify(E.htmlGaveta({usina: "Usina Alfa", estado: "tra", fatos: {}, acoes: [],
      criar_os: {filha: {}}, oss: [{folio: "18431", status: "Em Processo", titulo: "Corretiva", url: "/os/18431",
        de: "Pessoa B", para: "Pessoa A", filhas: [{folio: "18450", status: "Em Processo", titulo: "Troca",
        url: "/os/18450", de: "Pessoa A", para: "Pessoa A"}]}]}, {})));
    """
    h = _no_node(script)
    assert '<span class="e-os-desc">Corretiva</span><small class="e-os-sub"><span>OS pai</span>' in h
    assert '<span class="e-os-desc">Troca</span><small class="e-os-sub"><span>OS filha</span>' in h
    css = css.replace("\r\n", "\n")
    regra = lambda sel: css.split("\n" + sel + "{", 1)[1].split("}", 1)[0]
    assert "grid-row:2" in regra(".e-os-sub") and "grid-column:2 / -1" in regra(".e-os-sub")
    assert "margin-left:auto" in regra(".e-os-de") and "text-align:right" in regra(".e-os-de")
    assert "ellipsis" not in regra(".e-os-sub") + regra(".e-os-de")
    assert ".e-os--menu .e-os-sub{margin-right:-32px}" in css          # por baixo dos três pontos (o padding de 44 px)
    assert "white-space:nowrap" in regra(".e-os-num")
    estreita = css.split("@media (max-width:480px){", 1)[1].split("\n}", 1)[0]
    assert ".e-os-num{grid-row:1;grid-column:1;" in estreita and ".e-os-desc{grid-row:2;grid-column:1 / -1}" in estreita


def test_o_comentario_vai_sempre_ao_caso():
    """Levi, 06/12/2026: "o 'Comentar em' não importa [...] Deixe só comentário mesmo". O campo mostrava "O caso (sem
    OS)" preenchido e parecia a opção única. Ele saiu: o comentário vai sempre ao caso (a ação `comentar`), com o
    placeholder do caso. A rota que comenta numa OS fica no servidor (não quebra o que já grava), mas a tela não a usa."""
    src = JS.read_text(encoding="utf-8")
    assert "e-com-em" not in src and "comentar_em" not in src and "/os/_nexus/engenharia/os/" not in src
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify([typeof E.pedeOndeComentar, typeof E.alvoDoComentario]));
    """
    assert _no_node(script) == ["undefined", "undefined"]


def test_o_comentario_na_pagina_vai_ao_caso_no_node():
    """O clique no Comentar posta `{"acao": "comentar", "texto"}` no endereço do caso, com ou sem OS no ciclo."""
    script = _PAGINA_FALSA + """
    const pedidos = [];
    global.fetch = (url, op) => { pedidos.push({url, corpo: op && op.body ? JSON.parse(op.body) : null});
      return Promise.resolve({ok: true, status: 200, redirected: false, url: "http://n" + url,
        text: () => Promise.resolve(JSON.stringify({caso_id: "x", usina: "Usina Alfa", estado: "tra", acoes: ["comentar"],
          oss: [{folio: "18431", wid: 501, url: "/os/18431", filhas: []}], linha_do_tempo: []}))}); };
    E.abrirCaso("x");
    setTimeout(() => {
      document.getElementById("e-com-txt").value = "Vi a estação apagada";
      document.getElementById("e-com-ok").__clique();
      setTimeout(() => process.stdout.write(JSON.stringify(pedidos)), 30);
    }, 30);
    """
    pedidos = _no_node(script.replace("addEventListener() {}, matches()",
                                      "addEventListener(t, f) { if (t === 'click') this.__clique = f; }, matches()"))
    # o POST do comentário (e, depois dele, a gaveta relida com o comentário novo)
    assert [p for p in pedidos if p["corpo"]] == [
        {"url": "/t/performance/etm/caso/x", "corpo": {"acao": "comentar", "texto": "Vi a estação apagada"}}]
    assert pedidos[-1] == {"url": "/t/performance/etm/caso/x", "corpo": None}


def test_a_caixa_do_comentario_fica_entre_o_titulo_e_os_blocos_com_a_ajuda(mesa, cliente):
    html = _como(cliente, PESSOA_A).get(URL).get_data(as_text=True)
    sec = html.split('class="e-g-linha-tempo"', 1)[1].split("</section>", 1)[0]
    assert sec.index("<h3>Linha do tempo</h3>") < sec.index('id="e-com-txt"') < sec.index("data-det-tl")
    assert "O comentário entra no topo da linha do tempo." in sec
    assert sec.index('id="e-com-txt"') < sec.index("O comentário entra no topo da linha do tempo.") < sec.index("data-det-tl")
    assert 'aria-describedby="e-com-ajuda"' in sec
    # só a caixa do comentário, com o placeholder do caso (o "Comentar em" saiu, Levi 06/12/2026)
    assert "data-com-em" not in sec and "e-com-em" not in html and "Comentar em" not in html
    assert 'placeholder="O que você viu ou fez no caso"' in sec


def test_o_menu_do_mover_cabe_na_gaveta_no_node():
    """O Mover para passava da largura e fazia rolagem para os lados: o menu abre para a direita do botão quando cabe, para
    a esquerda quando não cabe, e, sem lugar nos dois lados (375 px), fica preso à esquerda com a largura que sobra."""
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify([E.ladoDoMenu(300, 420, 220, 0, 560), E.ladoDoMenu(400, 520, 220, 0, 560),
      E.ladoDoMenu(10, 130, 220, 0, 200), E.ladoDoMenu(100, 200, 220, 20, 360)]));
    """
    assert _no_node(script) == [{"lado": "esq", "max": 0}, {"lado": "dir", "max": 0}, {"lado": "esq", "max": 190},
                                {"lado": "esq", "max": 0}]


def test_os_fatos_do_topo_e_o_numero_da_os_centralizados():
    css = (JS.parent / "etm.css").read_text(encoding="utf-8")
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos;
    process.stdout.write(JSON.stringify(E.htmlGaveta({usina: "Usina Alfa", fatos: {"Estado": "Aberto"}, acoes: []}, {})));
    """
    assert '<div class="q-fatos e-fatos">' in _no_node(script)
    assert ".e-fatos>div{" in css and "justify-items:center" in css and "align-content:center" in css
    # as três linhas da OS (o título, o rótulo com o de/para e as ações): o nº no meio delas (acabamento, 05/12/2026)
    assert ".e-os-num{" in css and "grid-row:1 / span 3" in css
    # o menu de três pontos aparece ao passar o mouse e no foco; na tela de toque, sempre
    assert "@media (hover:none){.e-os-mais{opacity:1}}" in css
    assert ".e-os-arvore li:hover .e-os-mais" in css and ".e-os-arvore li:focus-within .e-os-mais" in css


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
