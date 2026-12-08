"""O checklist do serviço de zeladoria na tela da Grid (07/12/2026): o tema no Novo serviço, as respostas e as fotos na
Revisão, e o Aprovar que leva as respostas à OS do Fracttal e as fotos a cada subtarefa. Fracttal falso (os testes nunca
falam com o Fracttal), Radar falso; empresas e usinas fictícias."""
from contextlib import contextmanager
from datetime import date

import pytest
from test_setor_telas import _sem_copias, setores  # noqa: F401 — o portão por setor

from nexus.sso import arquivos as A
from nexus.sso import checklist as K
from nexus.sso import osg_rotas as O
from nexus.sso import servicos as S
from nexus.torres.zeladoria import checklist_temas as CT
from nexus.torres.zeladoria import servico_os as SO
from tests.test_sso_api import banco, sso  # noqa: F401 — as fixtures do SSO
from tests.test_sso_checklist import BASE, TEMA
from tests.test_zeladoria_seguranca_os import MESMO, mural  # noqa: F401
from tests.test_zeladoria_servicos import NOVO, FracttalFalso, zs  # noqa: F401

TEMAS = [{"chave": "vegetacao", "nome": "Vegetação — roçagem e supressão"},
         {"chave": "veg_pre", "nome": "Vegetação — inspeção inicial (pré-roçagem)"},
         {"chave": "mod_pre", "nome": "Módulos — inspeção inicial (pré-lavagem)"}]


@pytest.fixture
def temas(monkeypatch):
    monkeypatch.setattr(CT, "temas", lambda app: list(TEMAS))
    monkeypatch.setattr(CT, "checklist", lambda app, chave: K.do_tema(
        chave, dict((t["chave"], t["nome"]) for t in TEMAS)[chave], TEMA, BASE))


def _foto(nome):
    caminho = f"osg/S1/checklist/{nome}.jpg"
    return {"name": f"{nome}.jpg", "path": caminho,
            "url": f"http://localhost/t/sso/storage/v1/object/public/diario-midia/{caminho}"}


def _finalizado(app, fotos_no_disco=True):
    ck = K.do_tema("veg_pre", "Vegetação — inspeção inicial (pré-roçagem)", TEMA, BASE)
    S.criar(app.g, O._radar(), NOVO, "z", hoje=date(2026, 12, 8), checklist=ck)
    ck["respostas"].update(K.validar(ck, "inicial", {
        "0": {"valor": "08/12/2026 07:30"}, "1": {"valor": "1"}, "2": {"valor": "2 módulos trincados na fileira 3",
                                                                      "fotos": [_foto("a"), _foto("b")]},
        "3": {"valor": "0"}, "4": {"valor": "3", "fotos": [_foto("c")]}, "5": {"valor": "Rompida"}}))
    ck["respostas"].update(K.validar(ck, "final", {"6": {"valor": "Roçagem de toda a área"},
                                                   "7": {"valor": "", "fotos": [_foto("d")]}}))
    ck["inicial_em"] = ck["final_em"] = "2026-12-08T10:00:00-03:00"
    s = S.linha(app.g.estado["abas"], "S1")
    app.g.aplicar([S._upsert({**s, "status": "finalizado", "final_texto": "Roçagem de toda a área", "checklist": ck})],
                  {"email": "t", "status": "aprovado"}, app.g.estado["versao"], interno=True)
    if fotos_no_disco:
        for n in "abcd":
            alvo = A.arquivo(app.config, "diario-midia", _foto(n)["path"])
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.write_bytes(b"\xff\xd8\xff foto " + n.encode())


# ── o Novo serviço ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_o_tema_automatico_pela_atividade_e_a_escolha(zs, logado, temas):
    html = logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    assert 'name="checklist"' in html and "Automático pela atividade" in html and "Módulos — inspeção inicial" in html
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO, data=NOVO)
    assert r.status_code == 303
    assert K.ler(S.linha(zs.g.estado["abas"], "S1")["checklist"])["tema"] == "veg_pre"     # roçagem: a de pré-roçagem
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO,
                    data={**NOVO, "servico": "limpeza_modulos", "checklist": "-"})
    assert r.status_code == 303 and S.linha(zs.g.estado["abas"], "S2").get("checklist") is None
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO,
                    data={**NOVO, "servico": "poda_quimica", "checklist": "inventado"})
    assert r.status_code == 400 and "Escolha o checklist na lista" in r.get_data(as_text=True)


def test_temas_que_nao_abrem_nao_criam_calado(zs, logado, monkeypatch):
    def fora(app):
        raise ConnectionError("o banco não respondeu")
    monkeypatch.setattr(CT, "temas", fora)
    assert "Automático pela atividade" in logado.get("/t/zeladoria/os-campo").get_data(as_text=True)
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO, data=NOVO)
    assert r.status_code == 503 and "Sem checklist" in r.get_data(as_text=True)
    assert S.linha(zs.g.estado["abas"], "S1") is None
    r = logado.post("/t/zeladoria/os-campo/servico/novo", headers=MESMO, data={**NOVO, "checklist": "-"})
    assert r.status_code == 303                                                            # sem checklist, cria


# ── a Revisão ───────────────────────────────────────────────────────────────────────────────────────────────────────
def test_a_revisao_mostra_as_respostas_e_as_fotos(zs, logado):
    _finalizado(zs)
    html = logado.get("/t/zeladoria/os-campo/servico/S1").get_data(as_text=True)
    assert "Inspeção inicial" in html and "Os módulos da área foram inspecionados antes do início?" in html
    assert "2 módulos trincados na fileira 3" in html and "Falhou" in html and "Rompida" in html
    assert "/storage/v1/object/public/diario-midia/osg/S1/checklist/a.jpg?a=" in html       # a foto pelo link assinado
    assert "Roçagem de toda a área" in html and "Fechamento" in html


# ── o Aprovar ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _fracttal(monkeypatch, f):
    from nexus.torres.oscreator import ponte as P
    monkeypatch.setattr(P, "sessao_do_os", lambda app: {"jwt": "x", "conta": {"email": "z@exemplo.test"}})
    monkeypatch.setattr(SO, "_no_fracttal", lambda app, s, fazer: fazer(f))


def test_aprovar_leva_as_subtarefas_e_as_respostas_do_checklist(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalFalso()
    _fracttal(monkeypatch, f)
    corpo = {"inicio": "2026-12-08", "fim": "2026-12-08", "ativo": "A-1", "descricao": "Roçagem - Usina Teste",
             "responsavel": "5", "subtarefas": ["Roçar"]}                                  # a lista da tela não vale
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=corpo)
    assert r.status_code == 200, r.get_json()
    _ativos, _desc, _tipo, subs, kw = f.criadas[0]
    assert [s["description"] for s in subs] == [t["description"] for t in TEMA]
    assert [s["id_task_form_item_type"] for s in subs] == [1, 2, 1, 3, 4, 7, 1, 1, 1]
    assert kw["finalizar"]["respostas"] == ["08/12/2026 07:30", "1", "2 módulos trincados na fileira 3", "0", "3",
                                            "Rompida", "Roçagem de toda a área", "1 foto(s) anexada(s)", ""]
    assert r.get_json()["fotos"] == 4 and kw["finalizar"]["to_in_review"] is True         # as fotos vão depois


class FracttalComFotos(FracttalFalso):
    """O Fracttal como o de verdade (a sonda da OS 21651 do TESTE - PA, 07/12/2026): a OS criada Em Verificação aceita a
    foto na subtarefa e conclui depois com as respostas e o anexo; a OS concluída recusa a foto na subtarefa ("ERROR WO
    FINISHED BY OTHER USER") e aceita o anexo da OS."""
    def __init__(self, concluida=False):
        super().__init__()
        self.status = 3 if concluida else None
        self.no_item, self.na_os, self.concluiu = {}, [], 0

    def create_work_orders_bulk(self, ativos, desc, task_type, subs, **kw):
        self.status = 2 if kw["finalizar"]["to_in_review"] else 3
        return super().create_work_orders_bulk(ativos, desc, task_type, subs, **kw)

    def _ids_tarefas_da_os(self, wid):
        return [77] if wid == 999 else []

    def subtarefas_da_tarefa(self, tid):
        return [{"id_form_item": 100 + i, "descricao": t["description"], "tipo": t["id_task_form_item_type"],
                 "valor": None, "n_anexos": len(self.no_item.get(100 + i, []))} for i, t in enumerate(TEMA)]

    def anexos_do_item(self, tid, fid):
        return [{"id": n, "value": f".ot/999/{n}"} for n in self.no_item.get(fid, [])]

    def anexar_no_item(self, wid, tid, fid, tipo, valor, dados, nome):
        if self.status == 3:
            raise RuntimeError("O Fracttal recusou o checklist: ERROR WO FINISHED BY OTHER USER")
        self.no_item.setdefault(fid, []).append(nome)
        self.ultimo = dados
        return {"ok": True}

    @contextmanager
    def enxuta(self, *cortes):
        yield

    def get_os_anexos(self, wid):
        return [{"value": f".ot/{wid}/{n}"} for n in self.na_os]

    def attach_imagem_os(self, wid, tid, dados, nome):
        self.na_os.append(nome)
        return {"ok": True}

    def status_da_os(self, wid):
        return self.status

    def concluir_os(self, wid):
        self.concluiu += 1
        self.status = 3
        return {"ok": True}

    def concluir_os_checado(self, wid):
        # a conclusão com a trava do registro de execução (07/12/2026): a OS do serviço nasce com o início e o fim do
        # terceiro, então passa
        return self.concluir_os(wid)


NOMES = ["item-03-quantos-modulos-ja-apresentavam-danos-foto-1.jpg",
         "item-03-quantos-modulos-ja-apresentavam-danos-foto-2.jpg",
         "item-05-verifique-o-estado-dos-modulos-foto-1.jpg", "item-08-registro-fotografico-da-atividade-foto-1.jpg"]
APROVAR = {"inicio": "2026-12-08", "fim": "2026-12-08", "ativo": "A-1", "descricao": "x", "responsavel": "5"}


def _no_disco(app):
    return sorted(n for n in "abcd" if A.arquivo(app.config, "diario-midia", _foto(n)["path"]).is_file())


def test_com_foto_a_os_nasce_em_verificacao_as_fotos_vao_a_subtarefa_e_ela_conclui(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    url = "/os/_nexus/servico/S1/fotos"
    assert logado.post(url, headers=MESMO).status_code == 409                              # a OS ainda não existe
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    assert r.get_json()["fotos"] == 4 and f.status == 2                                    # Em Verificação
    r = logado.post(url, headers=MESMO)
    assert r.status_code == 200 and r.get_json() == {"ok": True, "levadas": 3, "faltam": 1, "concluida": False}
    assert f.concluiu == 0 and _no_disco(zs) == ["d"]                                     # conferidas e apagadas
    r = logado.post(url, headers=MESMO)
    assert r.get_json() == {"ok": True, "levadas": 1, "faltam": 0, "concluida": True}
    assert f.no_item == {102: NOMES[:2], 104: NOMES[2:3], 107: NOMES[3:]} and f.na_os == []
    assert f.status == 3 and f.concluiu == 1 and _no_disco(zs) == []
    ck = K.ler(S.linha(zs.g.estado["abas"], "S1")["checklist"])
    assert ck["os_fracttal"] == "concluida" and K.fotos_pendentes(ck) == []
    assert all(ft["apagada"] and ft["onde"] == "subtarefa" for r_ in ck["respostas"].values() for ft in r_["fotos"])
    assert logado.post(url, headers=MESMO).get_json() == {"ok": True, "levadas": 0, "faltam": 0, "concluida": True}
    assert f.concluiu == 1
    html = logado.get("/t/zeladoria/os-campo/servico/S1").get_data(as_text=True)
    assert "Na subtarefa da OS" in html and "checklist/a.jpg" not in html               # a miniatura saiu com o arquivo


def test_sem_foto_a_os_nasce_concluida(zs, logado, monkeypatch):
    ck = K.do_tema("veg_pre", "Vegetação — inspeção inicial (pré-roçagem)", TEMA, BASE)
    S.criar(zs.g, O._radar(), NOVO, "z", hoje=date(2026, 12, 8), checklist=ck)
    s = S.linha(zs.g.estado["abas"], "S1")
    zs.g.aplicar([S._upsert({**s, "status": "finalizado", "final_texto": "ok", "checklist": ck})],
                 {"email": "t", "status": "aprovado"}, zs.g.estado["versao"], interno=True)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    r = logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    assert r.get_json()["fotos"] == 0 and f.status == 3 and f.concluiu == 0


def test_a_foto_que_ja_esta_na_subtarefa_nao_sobe_de_novo(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    f.no_item[102] = [NOMES[0]]                            # subiu, e o Nexus caiu antes de marcar
    assert logado.post("/os/_nexus/servico/S1/fotos", headers=MESMO).get_json()["levadas"] == 3
    assert f.no_item[102] == NOMES[:2] and _no_disco(zs) == ["d"]


def test_os_ja_concluida_leva_as_fotos_aos_anexos_da_os(zs, logado, monkeypatch):
    """O serviço aprovado antes (a OS nasceu concluída) ou a OS concluída à mão no Fracttal: a subtarefa recusa, e a foto
    vai aos anexos da OS, com o item no nome."""
    _finalizado(zs)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    f.status = 3
    r = logado.post("/os/_nexus/servico/S1/fotos", headers=MESMO)
    assert r.get_json() == {"ok": True, "levadas": 3, "faltam": 1, "concluida": True}
    assert f.na_os == NOMES[:3] and f.no_item == {} and f.concluiu == 0 and _no_disco(zs) == ["d"]
    ck = K.ler(S.linha(zs.g.estado["abas"], "S1")["checklist"])
    assert ck["respostas"]["2"]["fotos"][0]["onde"] == "os"


def test_a_foto_que_nao_aparece_no_fracttal_fica_no_disco(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    f.anexar_no_item = lambda *a: {"ok": True}                                             # aceita calado e não grava
    r = logado.post("/os/_nexus/servico/S1/fotos", headers=MESMO)
    assert r.status_code == 502 and "não apareceu" in r.get_json()["erro"]
    assert _no_disco(zs) == ["a", "b", "c", "d"] and f.concluiu == 0


def test_foto_que_nao_esta_no_disco_nao_trava_as_outras(zs, logado, monkeypatch):
    _finalizado(zs, fotos_no_disco=False)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    r = logado.post("/os/_nexus/servico/S1/fotos", headers=MESMO)
    assert r.get_json()["faltam"] == 1 and f.no_item == {}                                 # 3 sem arquivo, marcadas
    html = logado.get("/t/zeladoria/os-campo/servico/S1").get_data(as_text=True)
    assert "não está no disco" in html


def test_o_fracttal_que_cai_no_meio_guarda_as_que_foram(zs, logado, monkeypatch):
    _finalizado(zs)
    f = FracttalComFotos()
    _fracttal(monkeypatch, f)
    logado.post("/os/_nexus/servico/S1/aprovar", headers=MESMO, json=APROVAR)
    original = f.anexar_no_item

    def cai_na_segunda(*a):
        if f.no_item:
            raise ConnectionError("o Fracttal não respondeu")
        return original(*a)
    f.anexar_no_item = cai_na_segunda
    r = logado.post("/os/_nexus/servico/S1/fotos", headers=MESMO)
    assert r.status_code == 502 and "Tente de novo" in r.get_json()["erro"]
    assert len(K.fotos_pendentes(K.ler(S.linha(zs.g.estado["abas"], "S1")["checklist"]))) == 3   # a 1ª ficou marcada
    html = logado.get("/t/zeladoria/os-campo/servico/S1").get_data(as_text=True)
    assert "Levar as fotos e concluir a OS (3)" in html and "Em Verificação" in html
