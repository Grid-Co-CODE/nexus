"""A Verificação de OS (Usinas 360°, 11/12/2026).

Levi, 11/12/2026: "Ela pode ser uma tela nova, mas ela vai ficar no Usinas 360. Dois. Vai ser filtrada por responsável
[...] Responsável da usina, responsável de campo, os dois são a mesma coisa. E [...] Gestor de contrato [...] Quem pode
aprovar, devolver, enfim. É PCM, e o supervisores de campo/UFV"; "Leitura das subtarefas, é importante ler tudo".

O que estes testes seguram (o Fracttal SEMPRE dublado: nenhum teste vai à rede):
- o de-para REST → contrato da lógica original (DEPARA_VERIFICACAO_OS.md): os nomes trocados, a falha preenchida, os
  anexos e o formulário vindos da leitura da OS;
- a leitura de uma OS: exatamente 3 GET (anexos, subtarefas, recursos), nenhum outro verbo, as subtarefas só das tarefas
  em revisão, a foto contada no campo pelo nome, a foto validada reduzida ao resultado;
- a volta de fundo: só as OS novas ou mudadas, a pausa entre uma e outra, a recusa do Fracttal (406/429) para a volta;
- o recorte do filtro (Responsável UFV e Gestor de contrato) e o formato que a tela recebe;
- as regras copiadas (no node): a nota, a classe, os alertas e o `dados` da IA;
- a tela: no Usinas 360° logo depois da Aprovação, as 9 colunas, os filtros digitáveis (nenhum <select>), sem cor fixa;
- os dados em JSON comprimido; decidir e registrar pendência (cifrado no livro, só acrescenta); quem decide (PCM,
  Supervisão de Campo, Responsável UFV, administrador); o cliente e o POST de outro site recusados;
- a IA: sem nome de pessoa e sem e-mail, sem a chave recusa, a rota devolve a análise;
- o livro registrado no catálogo antes da 1ª gravação (regra 10), com os dois fatos e a explicação.

Nomes de mentira (repositório público)."""
import gzip
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from test_campo_visao import CHAVE_CADASTRO, banco  # noqa: F401  (fixture)

from nexus.cadastro import setor_ids as SID
from nexus.cadastro.cifra import Cofre
from nexus.campo import aprovacao, fracttal, regras_app
from nexus.campo import verificacao_os as VO
from nexus.campo import verificacao_os_ia as VIA
from nexus.campo import verificacao_os_registro as VR
from nexus.dados import catalogo, explica

RAIZ = Path(__file__).resolve().parents[1]
REGRAS = RAIZ / "nexus" / "static" / "campo-verificacao-os-regras.js"
TELA_JS = RAIZ / "nexus" / "static" / "campo-verificacao-os.js"
URL = "/t/campo/verificacao-os"
USINA_FR = "Thopen - Altair 1 - SP"          # o nome da Altair no Fracttal (o de-para do cadastro de teste)
TECNICO = "Fulano Pereira da Silva"


def _tarefa(folio="21410", tid=501, wo=9001, **k):
    """Uma tarefa crua da fila de revisão (status 2), com os nomes do REST."""
    w = {"id_work_orders_tasks": tid, "id_work_order": wo, "wo_folio": folio, "groups_1_description": USINA_FR,
         "groups_2_description": "SP Norte", "personnel_description": TECNICO, "requested_by": "Beltrano Abridor",
         "creation_date": "2026-12-01T10:00:00", "note": "", "task_note": "Verificar o inversor 2",
         "items_log_description": "Inversor 2 - Altair", "code": "THPN-ALT100-INVR2", "description": "Corretiva no inversor 2",
         "tasks_log_task_type_main": "Corretiva", "tasks_log_types_description": "Elétrica", "initial_date": "2026-12-09T13:00:00",
         "final_date": "2026-12-09T15:00:00", "real_duration": 7200, "duration": 3600, "review_date": "2026-12-09T15:05:00",
         "id_failure_type": None, "id_failure_cause": None, "id_failure_detection_method": None}
    w.update(k)
    return w


def _ler_falso(respostas, chamadas):
    """O `ler` do Fracttal dublado: devolve a página pelo começo do caminho e anota cada pedido."""
    def ler(path):
        chamadas.append(path)
        for prefixo, linhas in respostas.items():
            if path.startswith(prefixo):
                ini = int(re.search(r"start=(\d+)", path).group(1))
                return {"data": linhas[ini:ini + 100]}
        raise AssertionError(f"pedido inesperado ao Fracttal: {path}")
    return ler


SUBS = [
    {"id_work_order_task": 501, "order_number": 1, "description": "Descreva a atividade realizada",
     "value": "Trocado o fusível da string 3 e medido 780 V; inversor voltou a gerar.", "id_task_form_item_type": 1,
     "is_required": True},
    {"id_work_order_task": 501, "order_number": 2, "description": "Foto do inversor depois",
     "value": json.dumps({"validation": {"result": "APROBADO", "missing_items": []}, "imagem": "x" * 5000}),
     "id_task_form_item_type": 9, "is_required": True},
    {"id_work_order_task": 999, "order_number": 1, "description": "De outra tarefa (fora da revisão)", "value": "x",
     "id_task_form_item_type": 1},
]
ANEXOS = [{"id_work_order_task": 501, "description": "Foto do inversor depois · GPS -21.1,-48.2 · 2026-12-09T10:31:00"},
          {"id_work_order_task": 501, "description": "Foto do inversor depois"},
          {"id_work_order_task": 501, "description": "Visão geral"}]


@pytest.fixture(autouse=True)
def _limpo(monkeypatch):
    """Cada teste começa sem leitura, sem fila e sem registro; o gravador do livro roda NA HORA (sem thread), e nenhum
    pedido escapa para o Fracttal de verdade."""
    VO.limpar()
    VR.esquecer_fila()
    VR.limpar()
    monkeypatch.setattr(VR, "_disparar", lambda fn: fn())
    monkeypatch.setattr(VR, "_esperar", lambda s: (_ for _ in ()).throw(RuntimeError("o gravador falhou (teste)")))
    monkeypatch.setattr(fracttal, "ler", lambda path: (_ for _ in ()).throw(AssertionError(f"Fracttal de verdade: {path}")))
    monkeypatch.setattr(VO, "_dormir", lambda s: None)
    antes = dict(regras_app._FILA_CACHE)
    yield
    regras_app._FILA_CACHE.clear()
    regras_app._FILA_CACHE.update(antes)
    VO.limpar()
    VR.esquecer_fila()
    VR.limpar()


# ── 1. o de-para e a leitura de uma OS ─────────────────────────────────────────────────────────────────────────────
def test_a_linha_do_contrato_troca_os_nomes_e_marca_a_falha_preenchida():
    w = _tarefa(id_failure_cause=12)
    sem = VO.linha_contrato(w)
    assert sem["id"] == 501 and sem["items_log_groups_1_description"] == USINA_FR
    assert sem["items_log_groups_2_description"] == "SP Norte" and sem["tasks_types_main_description"] == "Corretiva"
    assert sem["failure_asset"] is True and VO.linha_contrato(_tarefa())["failure_asset"] is False
    assert sem["total_attachments"] == 0 and sem["form_items_total"] == 0         # sem a leitura: zero, não chute
    det = {"anexos": 3, "por_tarefa": {"501": 2}, "subtarefas": [{"id_work_order_task": 501, "value": "ok"},
                                                                 {"id_work_order_task": 501, "value": ""}]}
    com = VO.linha_contrato(w, det)
    assert (com["total_attachments"], com["total_attachments_task"]) == (3, 2)
    assert (com["form_items_total"], com["form_items_done"]) == (2, 1)


def test_ler_uma_os_sao_tres_get_e_le_todas_as_subtarefas_da_tarefa_em_revisao():
    chamadas = []
    ler = _ler_falso({"work_orders_attachments": ANEXOS, "work_orders_subtasks": SUBS, "wo_resources": [
        {"id_work_orders_tasks": 501, "description": "Fusível 15 A", "type_description": "Material", "qty": 1},
        {"id_work_orders_tasks": 999, "description": "Outra", "type_description": "Material", "qty": 1}]}, chamadas)
    d = VO.ler_os([_tarefa()], ler)
    assert len(chamadas) == 3 and all("folio=21410" in c for c in chamadas)
    assert [c.split("?")[0] for c in chamadas] == ["work_orders_attachments", "work_orders_subtasks/", "wo_resources"]
    assert [s["description"] for s in d["subtarefas"]] == ["Descreva a atividade realizada", "Foto do inversor depois"]
    foto = d["subtarefas"][1]
    assert foto["num_attachments"] == 2                       # as duas fotos do campo, pelo nome (o GPS e a hora saem)
    assert "imagem" not in foto["value"] and json.loads(foto["value"])["validation"]["result"] == "APROBADO"
    assert d["anexos"] == 3 and d["por_tarefa"] == {"501": 3}
    assert [r["description"] for r in d["recursos"]] == ["Fusível 15 A"]


def test_o_leitor_so_le_no_fracttal_nunca_escreve():
    """A tela inteira é só leitura no Fracttal (o pedido: "nada é escrito no Fracttal")."""
    for arq in ("nexus/campo/verificacao_os.py", "nexus/campo/verificacao_os_registro.py",
                "nexus/campo/verificacao_os_ia.py", "nexus/torres/campo/verificacao_os_tela.py"):
        txt = (RAIZ / arq).read_text(encoding="utf-8")
        assert not re.search(r"fracttal\.(escrever|gravar|post|put|patch|delete|enviar)", txt, re.I), arq
        assert "requests." not in txt, arq


def test_a_volta_de_fundo_le_so_o_que_mudou_com_pausa_e_para_na_recusa(app, monkeypatch):
    linhas = [_tarefa(str(f), f, f) for f in (100, 200, 300)]
    lidas, pausas = [], []
    monkeypatch.setattr(VO, "ler_os", lambda ts, ler=None: lidas.append(ts[0]["wo_folio"]) or
                        {"v": VO.VERSAO, "chave": VO._chave(ts), "lido_em": VO._agora(), "subtarefas": [], "recursos": [],
                         "anexos": 0, "por_tarefa": {}})
    monkeypatch.setattr(VO, "_dormir", pausas.append)
    assert VO.ler_volta(app, linhas) == 3 and sorted(lidas) == ["100", "200", "300"] and len(pausas) == 3
    lidas.clear()
    assert VO.ler_volta(app, linhas) == 0 and lidas == []                       # já lidas: nada de novo
    linhas[1] = _tarefa("200", 2, 2, final_date="2026-12-10T09:00:00")           # devolvida e fechada de novo
    assert VO.ler_volta(app, linhas) == 1 and lidas == ["200"]
    VO.limpar()
    linhas = [_tarefa(str(f), f, f) for f in range(100, 107)]                    # 7 OS: a 5ª recusa seguida para a volta
    def recusa(ts, ler=None):
        raise fracttal.Recusado("429")
    monkeypatch.setattr(VO, "ler_os", recusa)
    pausas.clear()
    assert VO.ler_volta(app, linhas) == 0
    assert pausas == [VO.ESPERA_RECUSA_S] * (VO.RECUSAS_POR_VOLTA - 1) and "429" in VO._ESTADO["erro"]


def test_no_horario_de_campo_a_pausa_e_maior():
    from datetime import datetime, timedelta, timezone
    brt = timezone(timedelta(hours=-3))
    assert VO.horario_de_campo(datetime(2026, 12, 9, 10, 0, tzinfo=brt).timestamp())        # quarta, 10h
    assert not VO.horario_de_campo(datetime(2026, 12, 9, 19, 0, tzinfo=brt).timestamp())    # quarta, 19h
    assert not VO.horario_de_campo(datetime(2026, 12, 12, 10, 0, tzinfo=brt).timestamp())   # sábado
    assert VO.PAUSA_CAMPO_S > VO.PAUSA_FORA_S


def test_a_leitura_de_fundo_nao_roda_sozinha_nos_testes(app):
    VO.pedir_leitura(app)
    assert VO._ESTADO["lendo"] is False


# ── 2. o recorte do filtro ─────────────────────────────────────────────────────────────────────────────────────────
POR_NOME = {regras_app._norm(USINA_FR): {"usina": "Altair", "usina_id": 1, "cliente": "Cliente Um",
                                         "responsavel": "Ciclano Chefe", "gestor": "Gestor Um"},
            regras_app._norm("Outro - Coração 1 - SC"): {"usina": "Coração 1", "usina_id": 3, "cliente": "Cliente Dois",
                                                         "responsavel": "Beltrano Supervisor", "gestor": "Gestor Dois"}}


def test_o_recorte_filtra_por_responsavel_e_por_gestor_e_manda_a_leitura():
    linhas = [_tarefa("100", 1, 1), _tarefa("100", 2, 1), _tarefa("200", 3, 2, groups_1_description="Outro - Coração 1 - SC")]
    VO._DET["100"] = {"v": VO.VERSAO, "chave": "x", "lido_em": 1.0, "subtarefas": [{"id_work_order_task": 1}],
                      "recursos": [], "anexos": 4, "por_tarefa": {"1": 4}}
    todos = VO.recorte(linhas, POR_NOME)
    assert todos["total_os"] == 2 and len(todos["linhas"]) == 3
    assert todos["responsaveis"] == ["Beltrano Supervisor", "Ciclano Chefe"] and todos["gestores"] == ["Gestor Dois", "Gestor Um"]
    assert todos["usinas"][USINA_FR] == {"nome": "Altair", "cluster": "SP Norte", "cliente": "Cliente Um", "usina_id": 1,
                                         "responsavel": "Ciclano Chefe", "gestor": "Gestor Um"}
    assert set(todos["detalhes"]) == {"100"}                                # a OS 200 ainda não foi lida
    so = VO.recorte(linhas, POR_NOME, responsavel="ciclano  chefe")         # sem caixa e sem espaço a mais
    assert {l["wo_folio"] for l in so["linhas"]} == {"100"} and so["linhas"][0]["total_attachments"] == 4
    assert {l["wo_folio"] for l in VO.recorte(linhas, POR_NOME, gestor="Gestor Dois")["linhas"]} == {"200"}
    assert VO.recorte(linhas, POR_NOME, responsavel="Ciclano Chefe", gestor="Gestor Dois")["linhas"] == []


# ── 3. as regras copiadas, no node ─────────────────────────────────────────────────────────────────────────────────
NODE = r"""
const R = require(process.argv[1]);
const cena = JSON.parse(process.argv[2]);
const os = R.montarOS(cena.linhas, g => cena.usinas[g] || null);
os.forEach(o => R.comDetalhe(o, cena.detalhes[o.folio] || null));
R.buildFalhaIndex(os);
os.forEach(o => R.avaliar(o, cena.pend));
console.log(JSON.stringify(os.map(o => ({folio: o.folio, usina: o.usina, detalhe: o.detalhe, score: o.score, classe: o.classe,
  alertas: o.alertas, fotos: o.crit.fotos.st, falha: o.crit.falha.st, pend: o.crit.pend.st, dados: R.dadosIA(o),
  msg: R.msgTecnico(o, "Mandar a foto da placa")}))));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_as_regras_dao_a_nota_a_classe_e_os_dados_da_ia():
    boa = [_tarefa("100", 501, 1, note="[09/12 15:00] " + TECNICO + ": Encontrado o fusível da string 3 queimado. Trocado o "
                   "fusível e medido 780 V na string; inversor voltou a gerar normalmente.", id_failure_type=1,
                   types_description="Elétrica", causes_description="Fusível queimado",
                   detection_method_description="Monitoramento de Condição Online (MCO)")]
    ruim = [_tarefa("200", 2, 2, note="Falta peça: aguardando o cliente enviar o fusível de 15 A para a troca.",
                    real_duration=30)]
    det = {"anexos": 3, "por_tarefa": {"501": 3}, "subtarefas": SUBS[:1]}
    linhas = [VO.linha_contrato(w, det) for w in boa] + [VO.linha_contrato(w) for w in ruim]
    cena = {"linhas": linhas, "usinas": {USINA_FR: {"nome": "Altair", "cluster": "SP Norte", "cliente": "Cliente Um", "usina_id": 1}},
            "detalhes": {"100": {"subtarefas": SUBS[:1], "recursos": []}}, "pend": []}
    r = subprocess.run(["node", "-e", NODE, str(REGRAS), json.dumps(cena)], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    a, b = json.loads(r.stdout)
    assert (a["folio"], a["usina"], a["detalhe"], a["classe"]) == ("100", "Altair", "ok", "A") and a["score"] >= 85
    assert a["fotos"] == "ok" and a["falha"] == "ok"
    assert b["detalhe"] == "falta" and b["classe"] == "C" and "Evidência fotográfica" in b["alertas"]
    assert b["pend"] == "no"                                            # "aguardando o cliente" sem pendência registrada
    d = a["dados"]
    assert d["os"] == "100" and d["tecnico_responsavel"] == TECNICO and d["tarefas"][0]["subtarefas_respondidas"]
    assert "Mandar a foto da placa" in b["msg"] and b["msg"].startswith("Olá, Fulano!")


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_js_da_tela_e_valido():
    r = subprocess.run(["node", "--check", str(TELA_JS)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


# ── 4. a tela ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_tela_mora_no_usinas_360_logo_depois_da_aprovacao():
    from nexus.torres.campo import TORRE
    ids = [t.id for t in TORRE.telas]
    assert ids[ids.index("aprovacao") + 1] == "verificacao-os"
    t = TORRE.tela("verificacao-os")
    assert t.nome == "Verificação de OS" and set(t.do_setor) == {SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV}


def test_a_pagina_tem_as_nove_colunas_e_os_filtros_digitaveis(banco, logado):
    html = logado.get(URL).get_data(as_text=True)
    for col in ("OS", "Usina / cluster", "Tipo", "Atividade", "Técnico", "Dias em revisão", "Nota", "Alertas", "Situação"):
        assert f">{col}</th>" in html, col
    assert "<select" not in html
    assert 'data-lista="vos-responsaveis"' in html and 'data-lista="vos-gestores"' in html
    assert "Responsável UFV" in html and "Gestor de contrato" in html
    assert "campo-verificacao-os-regras.js" in html and "campo-verificacao-os.js" in html
    assert 'data-pode="1"' in html                                    # o administrador decide


def _fila(linhas):
    regras_app._FILA_CACHE.update(linhas=linhas, ts=1.0, t=1.0)


def test_os_dados_vem_comprimidos_com_a_fila_no_formato_do_contrato(banco, logado, monkeypatch):
    monkeypatch.setattr(aprovacao, "_pedir_releitura", lambda: None)
    _fila([_tarefa("100", 1, 1), _tarefa("200", 2, 2)])
    r = logado.get(URL + "/dados?responsavel=*&gestor=*", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 200 and r.headers.get("Content-Encoding") == "gzip"
    d = json.loads(gzip.decompress(r.get_data()))
    assert d["pronta"] and d["total_os"] == 2 and d["filtro"] == {"responsavel": "", "gestor": ""}
    assert d["usinas"][USINA_FR]["nome"] == "Altair" and d["usinas"][USINA_FR]["usina_id"] == 1
    assert {l["wo_folio"] for l in d["linhas"]} == {"100", "200"} and "items_log_groups_1_description" in d["linhas"][0]
    assert d["leitura"]["lidas"] == 0 and d["decisoes"] == {} and d["pendencias"] == []


def test_sem_a_fila_lida_os_dados_dizem_que_esta_lendo(banco, logado, monkeypatch):
    monkeypatch.setattr(aprovacao, "_pedir_releitura", lambda: None)
    regras_app._FILA_CACHE.update(linhas=None)
    d = logado.get(URL + "/dados").get_json()
    assert d["pronta"] is False and "fila" in d


def _pessoa(cliente, email="pessoa@exemplo.test", nome="Pessoa de Teste"):
    """A sessão de uma pessoa (o login do Fracttal): o `admin` dela segue a lista de administradores a cada pedido."""
    with cliente.session_transaction() as s:
        s["usuario"] = {"email": email, "nome": nome, "perfil": ""}
    return cliente


@pytest.fixture
def decisor(monkeypatch):
    """A pessoa do login é do PCM (o setor lido pela pessoa, como o menu)."""
    from nexus.auth import setor_telas
    monkeypatch.setattr(setor_telas, "setor_da_pessoa", lambda cfg, email, base, sessao: {"id": SID.PCM, "nome": "PCM"})


def _livro(app):
    with app.app_context():
        return VR._ler_banco()


def test_decidir_grava_cifrado_no_livro_e_volta_na_tela(app, banco, logado, decisor, monkeypatch):
    monkeypatch.setattr(aprovacao, "_pedir_releitura", lambda: None)
    _fila([_tarefa("100", 1, 1)])
    c = _pessoa(logado)
    r = c.post(URL + "/decidir", json={"os": "100", "situacao": "devolvida", "nota": 58, "classe": "C",
                                       "comentario": "Falta a foto da placa do inversor", "usina_id": 1})
    assert r.status_code == 200, r.get_data(as_text=True)
    linhas = _livro(app)[VR.ABA_V]
    assert len(linhas) == 1
    x = linhas[0]
    assert (x["os_folio"], x["evento"], x["situacao"], x["classe"]) == ("100", "decidiu", "devolvida", "C")
    assert int(float(x["nota"])) == 58 and int(float(x["usina_id"])) == 1 and x["usina_ligada_por"] == "fracttal c1"
    bruto = json.dumps(x, ensure_ascii=False, default=str)
    assert "placa do inversor" not in bruto and "Pessoa de Teste" not in bruto       # só cifrado
    corpo = json.loads(Cofre(CHAVE_CADASTRO).decifrar(x["dados_cifrados"], VR.contexto(VR.ABA_V, x["id"])))
    assert corpo == {"comentario": "Falta a foto da placa do inversor", "quem": "Pessoa de Teste"}
    d = c.get(URL + "/dados?responsavel=*&gestor=*").get_json()
    assert d["decisoes"]["100"]["status"] == "devolvida" and d["decisoes"]["100"]["comentario"].startswith("Falta a foto")
    # desfazer é outro evento: o livro só cresce, e a decisão sai da tela
    assert c.post(URL + "/decidir", json={"os": "100", "situacao": ""}).status_code == 200
    VR.limpar()
    assert len(_livro(app)[VR.ABA_V]) == 2
    assert c.get(URL + "/dados?responsavel=*&gestor=*").get_json()["decisoes"] == {}


def test_a_pendencia_cria_edita_e_exclui_sem_apagar_do_livro(app, banco, logado, decisor, monkeypatch):
    monkeypatch.setattr(aprovacao, "_pedir_releitura", lambda: None)
    _fila([_tarefa("100", 1, 1)])
    c = _pessoa(logado)
    p = {"os": "100", "usina_id": 1, "usina": "Altair", "cluster": "SP Norte", "cliente": "Cliente Um", "tipo": "Material",
         "destino": "Cliente", "prioridade": "Alta", "status": "Aberta", "descricao": "Fusível de 15 A para a string 3",
         "item": "Fusível 15 A", "qtd": "2", "previsao": "2026-12-20"}
    r = c.post(URL + "/pendencia", json={"evento": "criou", "pendencia": p}).get_json()
    pid = r["id"]
    d = c.get(URL + "/dados?responsavel=*&gestor=*").get_json()
    [x] = d["pendencias"]
    assert (x["id"], x["os"], x["tipo"], x["destino"], x["prioridade"], x["previsao"]) == (pid, "100", "Material", "Cliente", "Alta", "2026-12-20")
    assert x["descricao"] == p["descricao"] and x["item"] == "Fusível 15 A" and x["usina"] == "Altair"
    assert "Fusível de 15 A" not in json.dumps(_livro(app)[VR.ABA_P], ensure_ascii=False, default=str)
    assert c.post(URL + "/pendencia", json={"evento": "editou", "pendencia": dict(p, id=pid, status="Resolvida")}).status_code == 200
    VR.limpar()
    assert c.get(URL + "/dados?responsavel=*&gestor=*").get_json()["pendencias"][0]["status"] == "Resolvida"
    assert c.post(URL + "/pendencia", json={"evento": "excluiu", "pendencia": {"id": pid, "os": "100"}}).status_code == 200
    VR.limpar()
    assert c.get(URL + "/dados?responsavel=*&gestor=*").get_json()["pendencias"] == []
    assert len(_livro(app)[VR.ABA_P]) == 3                              # criou, editou, excluiu
    ruim = c.post(URL + "/pendencia", json={"evento": "criou", "pendencia": dict(p, destino="Marketing")})
    assert ruim.status_code == 400 and "Destino" in ruim.get_json()["erro"]


@pytest.mark.parametrize("setor,pode", [(SID.PCM, True), (SID.SUPERVISAO_CAMPO, True), (SID.RESPONSAVEL_UFV, True),
                                        (SID.COS, False), (None, False)])
def test_quem_decide_e_pcm_supervisao_de_campo_e_responsavel_ufv(app, banco, logado, monkeypatch, setor, pode):
    from nexus.auth import setor_telas
    monkeypatch.setattr(setor_telas, "setor_da_pessoa", lambda cfg, email, base, sessao: {"id": setor, "nome": "x"} if setor else None)
    c = _pessoa(logado)
    r = c.post(URL + "/decidir", json={"os": "100", "situacao": "aprovada", "nota": 90, "classe": "A"})
    assert (r.status_code == 200) is pode, r.get_data(as_text=True)
    if not pode:
        assert r.status_code == 403 and "PCM" in r.get_json()["erro"]
        assert c.post(URL + "/ia", json={"dados": {"os": "100"}}).status_code == 403


def test_o_cliente_e_o_post_de_outro_site_sao_recusados(banco, logado, decisor):
    c = _pessoa(logado)
    assert c.post(URL + "/decidir", json={"os": "100", "situacao": "aprovada"},
                  headers={"Origin": "https://outro.exemplo.test"}).status_code == 403
    with c.session_transaction() as s:
        s["via"] = "cliente"
    assert c.get(URL).status_code in (302, 403) and c.get(URL + "/dados").status_code in (302, 403)   # o portão ou a rota


def test_ler_na_hora_so_a_os_da_fila_e_com_o_fracttal_dublado(banco, logado, monkeypatch):
    _fila([_tarefa()])
    chamadas = []
    monkeypatch.setattr(fracttal, "ler", _ler_falso({"work_orders_attachments": ANEXOS, "work_orders_subtasks": SUBS,
                                                      "wo_resources": []}, chamadas))
    c = _pessoa(logado)
    r = c.post(URL + "/ler/21410").get_json()
    assert len(chamadas) == 3 and len(r["detalhe"]["subtarefas"]) == 2
    assert c.post(URL + "/ler/99999").status_code == 404


# ── 5. a IA ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_ia_recebe_sem_nome_de_pessoa_e_sem_email():
    dados = {"os": "100", "usina": "Altair", "tecnico_responsavel": TECNICO, "aberta_por": "Beltrano Abridor",
             "historico_e_observacoes_da_os": f"[09/12 15:00] {TECNICO}: trocado o fusível. Fulano avisou o cliente "
                                              "pelo fulano.pereira@exemplo.test.\n[09/12 16:00] Outro Nome: conferido.",
             "tarefas": [{"descricao": "Corretiva", "subtarefas_respondidas": [{"pergunta": "Quem acompanhou?",
                                                                               "resposta": "Beltrano Abridor"}]}],
             "campo_estranho": "não vai"}
    limpo = VIA.sem_nomes(dados)
    txt = json.dumps(limpo, ensure_ascii=False)
    assert "Fulano" not in txt and "Pereira" not in txt and "Beltrano" not in txt and "Outro Nome" not in txt
    assert "@" not in txt.replace("<e-mail>", "") and "campo_estranho" not in limpo
    assert limpo["tecnico_responsavel"] == "técnico responsável" and "trocado o fusível" in txt
    p = VIA.montar_prompt(limpo)
    assert p.startswith("Você é o supervisor de O&M") and '{"nota_conteudo"' in p and "{dados}" not in p


def test_a_ia_sem_a_chave_recusa_e_a_rota_devolve_a_analise(banco, logado, decisor, monkeypatch):
    with pytest.raises(VIA.Recusada):
        VIA.analisar({"TESTING": True}, {"os": "100"})
    c = _pessoa(logado)
    monkeypatch.setattr(VIA, "analisar", lambda cfg, dados, usina_id=None, quem="": {
        "ok": True, "analise": {"nota_conteudo": 8, "classificacao": "A", "parecer": "Boa."}, "servido_por": "modelo-x",
        "custo_usd": 0.001, "ms": 900})
    r = c.post(URL + "/ia", json={"dados": {"os": "100"}, "usina_id": 1}).get_json()
    assert r["ok"] and r["analise"]["classificacao"] == "A" and r["modelo"] == "modelo-x"
    assert c.post(URL + "/ia", json={"dados": {}}).status_code == 400


def test_a_resposta_da_ia_sai_do_texto_sem_lacunas():
    a = VIA.ler_resposta('Segue: {"relato_sugerido": "Trocado o fusível [a definir] na string 3.", "nota_conteudo": 7} fim')
    assert a["nota_conteudo"] == 7 and a["relato_sugerido"] == "Trocado o fusível na string 3."


# ── 6. o livro no catálogo ─────────────────────────────────────────────────────────────────────────────────────────
def test_o_livro_esta_no_catalogo_com_os_dois_fatos_e_a_explicacao():
    livro = next(l for l in catalogo.LIVROS if l.nome == VR.LIVRO)
    assert set(livro.abas) == {VR.ABA_V, VR.ABA_P} and livro.so_cresce
    fatos = {f.id: f for f in catalogo.FATOS}
    assert fatos["evento_verificacao_os"].livro == f"{VR.LIVRO} · {VR.ABA_V}"
    assert fatos["evento_pendencia_os"].livro == f"{VR.LIVRO} · {VR.ABA_P}"
    for fid in ("evento_verificacao_os", "evento_pendencia_os"):
        assert fid in explica.RESUMO and fid in explica.PARA_QUE
