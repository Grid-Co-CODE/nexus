"""O retrato e as ações das pessoas no caso de ETM (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos; "conseguir
mover de uma para outra [...] A ideia mesmo é ficar bem direto"). Cada ação confere o estado FRESCO, o do livro relido
dentro da trava (`livro.gravar_com`), e não a cópia de 60 s que a página viu: a página velha recebe o `Conflito` (o 409).

Banco de mentira (`pg_falso`), as cópias do Fracttal dubladas (`leitura.dados`, `filhas.dados`, `os_equipe.ler_os`) e o
cadastro de mentira (a ligação do `etm_casos_apoio`: "Alfa" → usina 1, "Beta" → usina 2; a usina 9 é a da virada, sem ETM
no Fracttal). Nenhuma usina, cliente ou pessoa real. As horas semeadas são de novembro de 2026: o que as ações gravam é
"agora", e o passo de antes da virada não conta (ciclo 0)."""
import pytest

from etm_casos_apoio import ev, liga, os_
from test_engenharia_etm import banco  # noqa: F401
from nexus.engenharia import acompanhamento as AC
from nexus.engenharia import os_equipe
from nexus.performance.etm import acoes, filhas, fluxo, leitura, livro, retrato

# as de verdade, para os testes que rodam a cópia das filhas inteira (o `_dublar` troca as duas)
_DADOS_DAS_FILHAS, _PEDIR_RELEITURA = filhas.dados, filhas.pedir_releitura

PESSOA_A = {"email": "pessoa.a@exemplo.com", "nome": "Pessoa A"}
SEM_PESSOA = {}                 # o administrador que entrou pela senha: age, mas não há pessoa a quem atribuir
ETMS = {"ALF100-ESTM1": "Cliente X - Usina Alfa - MG", "BET200-ESTM1": "Cliente X - Usina Beta - MG",
        "BET200-ESTM2": "Cliente X - Usina Beta - MG"}
# a virada em 20/11 (a do `etm_casos_apoio` é de 04/12, depois do relógio de quem roda: tudo o que a ação grava cairia
# antes dela, no ciclo 0)
VIRADA = ev("migracao", "2026-11-20T03:00:00Z", usina_id=9, estado_para="res", data_id_conclusao=20261101)
OS_ALFA = os_("18431", criada="2026-11-25T09:00", wid=501)
OS_ALFA_CONCLUIDA = os_("18431", criada="2026-11-25T09:00", wid=501, status="Concluída", fim="2026-11-26",
                        atividade="2026-11-26T15:00")
OS_BETA = os_("18440", usina="Cliente X - Usina Beta - MG", criada="2026-11-25T09:00", wid=502)
# uma OS que não é de ETM (o corretivo do inversor), que só existe no Fracttal: a que se liga à mão
OS_ZETA = os_("18500", usina="Cliente Z - Usina Zeta - SP", wid=777, titulo="Corretiva · inversor")
SO_O_SETOR = "Só o setor Performance mexe no caso."
LENDO = "A leitura do Fracttal ainda não terminou: tente em 1 minuto."
SEM_VIRADA = "Os casos começam na virada, que ainda não rodou."


class _Ligador:
    def usina(self, texto, codigo):
        return liga({"usina": texto or ""})


class _BaseFalsa:
    """O `campo.visao._Base` de mentira: a ligação do `etm_casos_apoio` e as três usinas do cadastro."""
    por_id = {1: {"nome": "Usina Alfa"}, 2: {"nome": "Usina Beta"}, 9: {"nome": "Usina Teta"}}
    lig = _Ligador()

    def onde(self, uid, nome_da_fonte=""):
        u = self.por_id.get(uid) or {}
        return {"usina": u.get("nome") or nome_da_fonte, "cliente": "Cliente X" if u else ""}


def _dublar(monkeypatch) -> dict:
    est = {"os": [], "etms": dict(ETMS), "lido": 1.0, "filhas": {}, "ligadas": {}, "filhas_lido": 1.0, "filhas_erro": "",
           "fracttal": {"18500": OS_ZETA}, "base": _BaseFalsa, "pedidos": [], "releituras": []}
    monkeypatch.setattr(leitura, "dados", lambda: {"os": list(est["os"]), "etms": dict(est["etms"]), "usinas": {},
                                                   "lido": est["lido"], "lendo": False, "erro": ""})
    monkeypatch.setattr(filhas, "dados", lambda: {"filhas": dict(est["filhas"]), "ligadas": dict(est["ligadas"]),
                                                  "lido": est["filhas_lido"], "erro": est["filhas_erro"]})
    monkeypatch.setattr(retrato, "_base", lambda: est["base"]())

    def ler_os(folio):
        est["pedidos"].append(str(folio))
        return est["fracttal"].get(str(int(folio)))
    monkeypatch.setattr(os_equipe, "ler_os", ler_os)
    monkeypatch.setattr(filhas, "pedir_releitura",
                        lambda app, pais, ligadas, carimbar=True: est["releituras"].append((pais, ligadas, carimbar)))
    livro.limpar()
    return est


@pytest.fixture
def mesa(banco, monkeypatch):  # noqa: F811
    est = _dublar(monkeypatch)
    livro.gravar_com(lambda antes: [VIRADA])
    yield est
    livro.limpar()


def _faz(uid, acao, quem=PESSOA_A, pode=True, **dados):
    return acoes.executar(livro.caso_id_da_usina(uid), acao, dados, quem, pode)


def _eventos(uid):
    """O livro relido do banco (sem a cópia de 60 s), só os eventos da usina."""
    return [e for e in livro._reler()["eventos"] if AC._int(e.get("usina_id")) == uid]


def _tipos(uid):
    return [e["evento"] for e in _eventos(uid)]


def _caso(uid):
    return retrato.retrato().casos.get(uid)


# ── o retrato ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_retrato_junta_o_livro_as_copias_e_o_cadastro(mesa):
    filha = os_("18450", criada="2026-11-26T09:00", wid=601)
    mesa["os"] = [OS_ALFA]
    mesa["filhas"] = {"501": [filha]}
    mesa["ligadas"] = {"18500": OS_ZETA}
    r = retrato.retrato()
    assert r.lido and r.filhas_lidas and r.virada and not r.erro
    assert set(r.casos) == {1, 9} and r.casos[1].estado == "tra" and r.casos[9].estado == "res"
    assert set(r.oss) == {"18431", "18450", "18500"}
    assert r.etms_da_usina == {1: ["ALF100-ESTM1"], 2: ["BET200-ESTM1", "BET200-ESTM2"]}
    assert r.usina(1) == {"usina": "Usina Alfa", "cliente": "Cliente X"}
    assert retrato.caso_por_id(r, livro.caso_id_da_usina(1)) is r.casos[1]
    assert retrato.caso_por_id(r, "nao-existe") is None
    # a OS no ciclo (a pai e a filha) e, fora de ciclo, o caso da usina dela
    assert retrato.caso_da_os(r, "18431") is r.casos[1] and retrato.caso_da_os(r, 18450) is r.casos[1]
    assert retrato.caso_da_os(r, "18500") is None                      # ligada a nenhum caso, de usina nenhuma
    mesa["filhas_lido"] = 0
    assert retrato.retrato().filhas_lidas is False


def test_a_copia_do_fracttal_diz_as_etms_de_cada_usina():
    # o `etms` da cópia (código → usina no Fracttal) é o que o retrato liga ao cadastro (spec 4.1: uma, várias, nenhuma)
    leitura.limpar()
    leitura._EST.update(etms={"ALF100-ESTM1": "Cliente X - Usina Alfa - MG"}, carregado=True)
    try:
        assert leitura.dados()["etms"] == {"ALF100-ESTM1": "Cliente X - Usina Alfa - MG"}
    finally:
        leitura.limpar()


def test_caso_da_os_fora_do_ciclo_e_o_da_usina(mesa):
    mesa["os"] = [OS_ALFA]
    livro.gravar_com(lambda antes: [ev("os_desligada", "2026-11-25T10:00", usina_id=1, os_folio=18431)])
    r = retrato.retrato()
    assert r.casos[1].atual.pais == [] and retrato.caso_da_os(r, "18431") is r.casos[1]


def test_sem_leitura_do_fracttal_recusa(mesa):
    # Review Focus: sem a cópia do Fracttal (a subida a frio), os passos automáticos sumiriam e os casos voltariam ao
    # estado da virada; o retrato sai sem casos e as ações recusam
    mesa["os"] = [OS_ALFA]
    mesa["lido"] = 0
    r = retrato.retrato()
    assert r.lido is False and r.casos == {} and r.virada
    for acao, dados in (("comentar", {"texto": "oi"}), ("mover", {"de": "abe", "para": "tra"})):
        with pytest.raises(AC.Recusada, match=LENDO):
            _faz(1, acao, **dados)
    with pytest.raises(AC.Recusada, match=LENDO):
        acoes.apontar(1, "lê zero", PESSOA_A)
    assert _tipos(1) == []


def test_cadastro_fora_nao_quebra_o_retrato(mesa):
    def cai():
        raise RuntimeError("banco fora")
    mesa["base"] = cai
    mesa["os"] = [OS_ALFA]
    r = retrato.retrato()
    assert r.lido and r.casos == {} and "cadastro" in r.erro and r.usina(1)["usina"]
    with pytest.raises(AC.Recusada, match="cadastro"):
        _faz(1, "mover", de="abe", para="tra")


def test_antes_da_virada_tudo_recusa(banco, monkeypatch):  # noqa: F811
    # R5: sem `migracao` no livro não há caso; nem o apontar abre um
    est = _dublar(monkeypatch)
    est["os"] = [OS_ALFA]
    assert retrato.retrato().virada is False
    with pytest.raises(AC.Recusada, match=SEM_VIRADA):
        _faz(1, "mover", de="abe", para="tra")
    with pytest.raises(AC.Recusada, match=SEM_VIRADA):
        _faz(1, "comentar", texto="oi")
    with pytest.raises(AC.Recusada, match=SEM_VIRADA):
        acoes.apontar(1, "lê zero", PESSOA_A)
    assert livro._reler()["eventos"] == []


def test_pais_e_ligadas_sao_as_os_dos_casos_em_andamento(mesa):
    # a ligada só está no livro (o `os_id` gravado no clique): a 1ª volta da cópia já relê as filhas dela
    mesa["os"] = [OS_ALFA, os_("18300", usina="Cliente X - Usina Beta - MG", criada="2026-11-21T09:00", wid=400,
                               status="Concluída", fim="2026-11-22", atividade="2026-11-22T10:00")]
    livro.gravar_com(lambda antes: [ev("os_ligada", "2026-11-25T10:00", usina_id=1, os_folio=18500, os_id=777),
                                    ev("resolvido", "2026-11-23T10:00", usina_id=2)])
    r = retrato.retrato()
    assert r.casos[2].estado == "res"
    assert retrato.pais_e_ligadas(r) == ([{"wid": 501, "os": "18431", "status": "Em Processo"},
                                          {"wid": 777, "os": "18500", "status": ""}], ["18500"])


def test_sem_o_retrato_pronto_a_copia_das_filhas_nao_fica_lida(mesa, app, monkeypatch, tmp_path):
    # a lista vazia carimbaria a hora da cópia das filhas sem ler nada (e a volta seguinte só 30 min depois): sem a cópia
    # do Fracttal (a subida a frio), sem o cadastro ou sem leitura nenhuma do livro, a `fonte` levanta e o laço tenta de
    # novo no minuto seguinte
    from nexus.performance import etm
    fontes = []
    monkeypatch.setattr(leitura, "manter_quente", lambda a: None)
    monkeypatch.setattr(filhas, "manter_quente", lambda a, fonte: fontes.append(fonte))
    monkeypatch.setattr(leitura, "usada_ha", lambda s, agora=None: True)
    monkeypatch.setattr(filhas, "pedir_releitura", _PEDIR_RELEITURA)
    monkeypatch.setattr(os_equipe, "filhas", lambda wid: [])
    app.config.update(NEXUS_CAMPO_AQUECER="0", NEXUS_DADOS=str(tmp_path))
    etm.instalar(app)
    filhas.limpar()
    mesa["os"] = [OS_ALFA]

    def cai():
        raise RuntimeError("banco fora")
    try:
        mesa["lido"] = 0
        with pytest.raises(RuntimeError):
            filhas._tique(app, fontes[0])
        mesa["lido"], mesa["base"] = 1.0, cai
        with pytest.raises(RuntimeError, match="cadastro"):
            filhas._tique(app, fontes[0])
        mesa["base"] = _BaseFalsa
        with monkeypatch.context() as m:
            m.setattr(livro, "ler", lambda forcar=False: {"eventos": [], "lido_em": None, "erro": "ConnectionError: x"})
            with pytest.raises(RuntimeError, match="livro"):
                filhas._tique(app, fontes[0])
        assert filhas._EST["ts"] == 0
        assert filhas._tique(app, fontes[0]) is True and filhas._EST["ts"] > 0     # com o retrato pronto, lê
    finally:
        filhas.limpar()


def test_instalar_liga_a_copia_das_filhas_pelo_retrato(mesa, app, monkeypatch):
    from nexus.performance import etm
    fontes = []
    monkeypatch.setattr(leitura, "manter_quente", lambda a: None)
    monkeypatch.setattr(filhas, "manter_quente", lambda a, fonte: fontes.append(fonte))
    app.config["NEXUS_CAMPO_AQUECER"] = "0"
    etm.instalar(app)
    mesa["os"] = [OS_ALFA]
    assert len(fontes) == 1 and fontes[0]() == ([{"wid": 501, "os": "18431", "status": "Em Processo"}], [])


# ── confirmar ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_confirmar_vale_no_sugerido_e_nao_no_aberto(mesa):
    acoes.apontar(1, "  lê   zero desde ontem ", PESSOA_A)
    assert _caso(1).estado == "sug"
    r = _faz(1, "confirmar", modo="sem")
    assert r["ok"] and r["ir"] is None and "sem OS" in r["mensagem"]
    assert _tipos(1) == ["apontado", "confirmado"] and _eventos(1)[1]["modo"] == "sem"
    assert _caso(1).estado == "abe"
    with pytest.raises(AC.Recusada, match="não está em Sugerido"):
        _faz(1, "confirmar", modo="sem")
    assert _tipos(1) == ["apontado", "confirmado"]


def test_confirmar_abrindo_a_os_devolve_a_etm_e_a_observacao(mesa):
    acoes.apontar(1, "lê zero desde ontem", PESSOA_A)
    r = _faz(1, "confirmar", modo="abrir")
    assert r["ir"] == {"etm": "ALF100-ESTM1", "observacao": "Caso de ETM · Usina Alfa: lê zero desde ontem"}
    assert _tipos(1) == ["apontado", "confirmado"] and _eventos(1)[1]["modo"] == "abrir"
    with pytest.raises(AC.Recusada, match="Escolha como confirmar"):
        _faz(1, "confirmar", modo="talvez")


def test_confirmar_ligando_os_grava_so_o_confirmado(mesa):
    # R11: o `confirmado` com modo "ligar" já põe a OS como pai na dobra; um `os_ligada` junto seria ruído (ignorado)
    acoes.apontar(1, "lê zero", PESSOA_A)
    with pytest.raises(AC.Recusada, match="A OS 99999 não existe no Fracttal"):
        _faz(1, "confirmar", modo="ligar", os_folio="99999")
    with pytest.raises(AC.Recusada, match="número da OS"):
        _faz(1, "confirmar", modo="ligar", os_folio="")
    r = _faz(1, "confirmar", modo="ligar", os_folio="OS 18500")
    assert "18500" in r["mensagem"] and _tipos(1) == ["apontado", "confirmado"]
    e = _eventos(1)[1]
    assert (e["modo"], AC._int(e["os_folio"]), AC._int(e["os_id"])) == ("ligar", 18500, 777)
    c = _caso(1)
    assert c.estado == "abe" and c.atual.pais == ["18500"]
    assert retrato.retrato().contas["ignorados"] == 0
    # R14: a OS ligada relida por trás só ela, sem carimbar a hora da cópia das filhas (as tentativas recusadas, nada)
    assert mesa["releituras"] == [([{"wid": 777, "os": "18500", "status": "Em Processo"}], ["18500"], False)]


def test_ligar_uma_os_ja_concluida_leva_o_caso_a_conferencia_na_hora(mesa, app, monkeypatch, tmp_path):
    # a corretiva do inversor, já concluída, ligada no Confirmar: a releitura parcial traz a conclusão e as filhas dela
    # no mesmo clique, e a hora da cópia das filhas (a da rodada inteira) não se mexe
    app.config["NEXUS_DADOS"] = str(tmp_path)
    monkeypatch.setattr(filhas, "dados", _DADOS_DAS_FILHAS)
    monkeypatch.setattr(filhas, "pedir_releitura", _PEDIR_RELEITURA)
    mesa["fracttal"]["18500"] = os_("18500", usina="Cliente Z - Usina Zeta - SP", wid=777, status="Concluída",
                                    fim="2026-11-26", atividade="2026-11-26T15:00")
    monkeypatch.setattr(os_equipe, "filhas", lambda wid: [os_("18510", criada="2026-11-26T10:00", wid=888)]
                        if int(wid) == 777 else [])
    filhas.limpar()
    filhas._EST.update(ts=1000.0, erro="1 OS não pôde ser relida", carregado=True)
    try:
        acoes.apontar(1, "lê zero", PESSOA_A)
        _faz(1, "confirmar", modo="ligar", os_folio="18500")
        c = _caso(1)
        assert c.estado == "con" and c.atual.pais == ["18500"] and c.atual.filhas == {"18500": ["18510"]}
        assert (filhas._EST["ts"], filhas._EST["erro"]) == (1000.0, "1 OS não pôde ser relida")
    finally:
        filhas.limpar()


def test_confirmar_com_duas_etms_exige_escolha(mesa):
    # Review Focus: a usina Beta tem duas ETMs no Fracttal; quem confirma escolhe (spec 4.1)
    acoes.apontar(2, "lê zero", PESSOA_A)
    with pytest.raises(AC.Recusada, match="2 ETMs"):
        _faz(2, "confirmar", modo="sem")
    with pytest.raises(AC.Recusada, match="não é desta usina"):
        _faz(2, "confirmar", modo="sem", etm="ALF100-ESTM1")
    r = _faz(2, "confirmar", modo="abrir", etm="bet200-estm2")
    assert r["ir"]["etm"] == "BET200-ESTM2"
    assert _tipos(2) == ["apontado", "confirmado", "etm_escolhida"]
    assert _eventos(2)[2]["etm_codigo"] == "BET200-ESTM2" and _caso(2).atual.etms == ["BET200-ESTM2"]


def test_usina_sem_etm_so_confirma_sem_os(mesa):
    # Review Focus: a usina 9 não tem ETM no Fracttal: só o Confirmar sem OS, com o aviso
    acoes.apontar(9, "a estação sumiu", PESSOA_A)
    assert _caso(9).estado == "sug" and _caso(9).voltou == 1
    for modo, extra in (("abrir", {}), ("ligar", {"os_folio": "18500"})):
        with pytest.raises(AC.Recusada, match="ETM sem cadastro no Fracttal"):
            _faz(9, "confirmar", modo=modo, **extra)
    r = _faz(9, "confirmar", modo="sem")
    assert "ETM sem cadastro no Fracttal" in r["mensagem"] and _caso(9).estado == "abe"
    assert _tipos(9) == ["migracao", "apontado", "confirmado"]


# ── ligar e desligar OS, ETM, diagnóstico ─────────────────────────────────────────────────────────────────────────────
def test_ligar_e_desligar_os(mesa):
    mesa["os"] = [OS_ALFA]
    assert _caso(1).estado == "abe"
    with pytest.raises(AC.Recusada, match="A OS 99999 não existe no Fracttal"):
        _faz(1, "ligar_os", os_folio="99999")
    _faz(1, "ligar_os", os_folio="18500")
    e = _eventos(1)[-1]
    assert (e["evento"], AC._int(e["os_folio"]), AC._int(e["os_id"])) == ("os_ligada", 18500, 777)
    assert _caso(1).atual.pais == ["18431", "18500"]
    with pytest.raises(AC.Recusada, match="já está no caso"):
        _faz(1, "ligar_os", os_folio="18431")                   # a de ETM, que já é pai (e está na cópia)
    _faz(1, "desligar_os", os_folio="18500")
    assert _tipos(1) == ["os_ligada", "os_desligada"] and _caso(1).atual.pais == ["18431"]
    with pytest.raises(AC.Recusada, match="não está no caso"):
        _faz(1, "desligar_os", os_folio="18500")
    assert mesa["pedidos"] == ["99999", "18500"]               # a OS da cópia não gasta pedido ao Fracttal
    # só a ligação bem-sucedida pede a releitura parcial (R14); o desligar, não
    assert mesa["releituras"] == [([{"wid": 777, "os": "18500", "status": "Em Processo"}], ["18500"], False)]


def test_ligar_os_nao_vale_no_resolvido(mesa):
    for acao in ("ligar_os", "desligar_os"):
        with pytest.raises(AC.Recusada, match="não está em andamento"):
            _faz(9, acao, os_folio="18500")
    assert _tipos(9) == ["migracao"]


def test_ligar_a_filha_do_ciclo_recusa(mesa):
    mesa["os"] = [OS_ALFA]
    mesa["filhas"] = {"501": [os_("18450", criada="2026-11-26T09:00", wid=601)]}
    with pytest.raises(AC.Recusada, match="já está no caso"):
        _faz(1, "ligar_os", os_folio="18450")


def test_etm_escolhida_so_das_etms_da_usina(mesa):
    mesa["os"] = [OS_BETA]
    _faz(2, "etm", etm="BET200-ESTM1")
    assert _tipos(2) == ["etm_escolhida"] and _caso(2).atual.etms == ["BET200-ESTM1"]
    with pytest.raises(AC.Recusada, match="já está no caso"):
        _faz(2, "etm", etm="BET200-ESTM1")
    with pytest.raises(AC.Recusada, match="não é desta usina"):
        _faz(2, "etm", etm="ALF100-ESTM1")
    with pytest.raises(AC.Recusada, match="não está em andamento"):
        _faz(9, "etm", etm="ALF100-ESTM1")
    assert _tipos(2) == ["etm_escolhida"]


def test_diagnostico_vale_de_aberto_a_conferencia(mesa):
    mesa["os"] = [OS_ALFA]
    r = _faz(1, "diagnostico", diagnostico_id="3")
    assert "Sujidade" in r["mensagem"] and _tipos(1) == ["diagnostico"]
    c = _caso(1)
    assert (c.estado, c.atual.diagnostico_id) == ("tra", 3)
    with pytest.raises(AC.Recusada, match="já é Sujidade"):
        _faz(1, "diagnostico", diagnostico_id=3)
    with pytest.raises(AC.Recusada, match="Escolha o diagnóstico"):
        _faz(1, "diagnostico", diagnostico_id=9)
    acoes.apontar(2, "lê zero", PESSOA_A)                     # um caso em Sugerido: ainda não confirmado
    with pytest.raises(AC.Recusada, match="não está em Aberto, Em tratamento ou Em conferência"):
        _faz(2, "diagnostico", diagnostico_id=1)
    assert _tipos(1) == ["diagnostico"]


# ── comentar, resolver, reabrir ───────────────────────────────────────────────────────────────────────────────────────
def test_comentar_vale_em_qualquer_estado_e_vai_cifrado(mesa):
    r = _faz(9, "comentar", texto="  a estação   foi trocada\n em novembro ")
    assert r["ok"] and _tipos(9) == ["migracao", "comentario"]
    e = _eventos(9)[1]
    assert "estação" not in " ".join(str(v) for v in e.values()) and AC._int(e["ciclo"]) == 1
    aberto = livro.abrir(AC._cofre(), e)
    assert aberto["texto"] == "a estação foi trocada em novembro" and aberto["quem"]["nome"] == "Pessoa A"
    assert e["pessoa_hmac"] == AC.codigo(PESSOA_A) and e["usina_ligada_por"] == "caso"


def test_resolver_pede_o_texto_e_vale_de_aberto_a_conferencia(mesa):
    # o diagnóstico que o Resolver também pede (05/12/2026) tem os testes dele em test_performance_etm_casos_diagnosticos
    mesa["os"] = [OS_ALFA]
    with pytest.raises(AC.Recusada, match="comentário"):
        _faz(1, "resolver", texto="   ", diagnostico_id=3)
    _faz(1, "resolver", texto="limpeza do piranômetro", diagnostico_id=3)
    assert _tipos(1) == ["diagnostico", "resolvido"] and _caso(1).estado == "res"
    with pytest.raises(AC.Recusada, match="não está em Aberto, Em tratamento ou Em conferência"):
        _faz(1, "resolver", texto="de novo")
    assert _tipos(1) == ["diagnostico", "resolvido"]


def test_reabrir_abre_um_ciclo_novo(mesa):
    r = _faz(9, "reabrir")
    assert r["ok"] and _tipos(9) == ["migracao", "reaberto"] and AC._int(_eventos(9)[1]["ciclo"]) == 2
    c = _caso(9)
    assert (c.estado, c.voltou) == ("abe", 1)


def test_duplo_reabrir_grava_um(mesa):
    _faz(9, "reabrir", texto="voltou a ler zero")
    with pytest.raises(AC.Recusada, match="O caso não está resolvido"):
        _faz(9, "reabrir", texto="voltou a ler zero")
    assert _tipos(9) == ["migracao", "reaberto"] and _caso(9).voltou == 1


# ── mover ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_mover_entre_os_tres_grava_o_movido(mesa):
    mesa["os"] = [OS_ALFA]
    r = _faz(1, "mover", de="abe", para="con")
    assert r["mensagem"] == "Usina Alfa: Aberto → Em conferência"
    e = _eventos(1)[-1]
    assert (e["evento"], e["estado_de"], e["estado_para"]) == ("movido", "abe", "con") and _caso(1).estado == "con"
    with pytest.raises(AC.Recusada, match=fluxo.AVISO_SUGERIDO):
        _faz(1, "mover", de="con", para="sug")
    with pytest.raises(AC.Recusada, match="Coluna desconhecida"):
        _faz(1, "mover", de="con", para="lixo")
    assert _tipos(1) == ["movido"]


def test_mover_que_pede_janela_e_conflito_com_a_janela(mesa):
    mesa["os"] = [OS_ALFA]
    with pytest.raises(acoes.Conflito) as erro:
        _faz(1, "mover", de="abe", para="res")
    assert erro.value.janela == "resolver"
    acoes.apontar(2, "lê zero", PESSOA_A)
    with pytest.raises(acoes.Conflito) as erro:
        _faz(2, "mover", de="sug", para="abe")
    assert erro.value.janela == "confirmar"
    assert _tipos(1) == [] and _tipos(2) == ["apontado"]


def test_mover_do_resolvido_para_o_aberto_reabre(mesa):
    r = _faz(9, "mover", de="res", para="abe")
    assert r["ok"] and _tipos(9) == ["migracao", "reaberto"] and _caso(9).estado == "abe"


def test_pagina_velha_recebe_conflito(mesa):
    # Review Focus: a página viu Aberto, mas a OS concluiu e o caso está em Em conferência: 409, nada gravado
    mesa["os"] = [OS_ALFA_CONCLUIDA]
    assert _caso(1).estado == "con"
    with pytest.raises(acoes.Conflito, match="O caso já está em Em conferência: a página vai recarregar.") as erro:
        _faz(1, "mover", de="abe", para="tra")
    assert erro.value.janela is None and _tipos(1) == []


def test_decide_pelo_livro_relido_na_trava(mesa, monkeypatch):
    # outra máquina resolveu o caso; a cópia de 60 s do livro ainda diz Aberto, mas a trava relê o banco
    mesa["os"] = [OS_ALFA]
    velho = livro.ler(forcar=True)
    livro.gravar_com(lambda antes: [ev("resolvido", "2026-11-26T10:00", usina_id=1)])
    monkeypatch.setattr(livro, "ler", lambda forcar=False: velho)
    assert retrato.retrato().casos[1].estado == "abe"
    with pytest.raises(acoes.Conflito, match="O caso já está em Resolvido"):
        _faz(1, "mover", de="abe", para="tra")
    assert _tipos(1) == ["resolvido"]


# ── quem pode, o texto ────────────────────────────────────────────────────────────────────────────────────────────────
def test_fora_do_setor_so_comenta_e_aponta(mesa):
    mesa["os"] = [OS_ALFA]
    for acao, dados in (("confirmar", {"modo": "sem"}), ("ligar_os", {"os_folio": "18500"}),
                        ("desligar_os", {"os_folio": "18431"}), ("etm", {"etm": "ALF100-ESTM1"}),
                        ("diagnostico", {"diagnostico_id": 1}), ("resolver", {"texto": "ok"}),
                        ("reabrir", {}), ("mover", {"de": "abe", "para": "tra"})):
        with pytest.raises(AC.Recusada, match=SO_O_SETOR):
            _faz(1, acao, pode=False, **dados)
    assert _faz(1, "comentar", pode=False, texto="vi a ETM parada")["ok"]
    assert acoes.apontar(2, "lê zero", PESSOA_A)["ok"]
    assert _tipos(1) == ["comentario"] and _tipos(2) == ["apontado"]


def test_admin_sem_pessoa_age_mas_nao_comenta(mesa):
    mesa["os"] = [OS_ALFA]
    assert _faz(1, "mover", quem=SEM_PESSOA, de="abe", para="tra")["ok"]
    e = _eventos(1)[-1]
    assert e["evento"] == "movido" and not e["pessoa_hmac"] and not e["dados_cifrados"]      # o banco lê "" como nulo
    with pytest.raises(AC.Recusada, match="login"):
        _faz(1, "comentar", quem=SEM_PESSOA, texto="oi")
    with pytest.raises(AC.Recusada, match="login"):
        acoes.apontar(2, "lê zero", SEM_PESSOA)
    assert _tipos(1) == ["movido"] and _tipos(2) == []


def test_texto_so_de_espacos_recusa(mesa):
    mesa["os"] = [OS_ALFA]
    with pytest.raises(AC.Recusada, match="Escreva o comentário"):
        _faz(1, "comentar", texto=" \n\t ")
    with pytest.raises(AC.Recusada, match="comentário"):
        _faz(1, "resolver", texto="  ")
    with pytest.raises(AC.Recusada, match="Escreva o que você viu"):
        acoes.apontar(2, "   ", PESSOA_A)
    assert _tipos(1) == [] and _tipos(2) == []


def test_texto_longo_recusa(mesa):
    with pytest.raises(AC.Recusada, match="Até 2000 caracteres"):
        _faz(9, "comentar", texto="x" * 2001)
    with pytest.raises(AC.Recusada, match="Até 2000 caracteres"):
        acoes.apontar(1, "y" * 2001, PESSOA_A)
    assert _faz(9, "comentar", texto="x" * 2000)["ok"] and _tipos(9) == ["migracao", "comentario"]


def test_acao_desconhecida_e_caso_que_nao_existe(mesa):
    with pytest.raises(AC.Recusada, match="Ação desconhecida"):
        _faz(9, "apagar")
    with pytest.raises(AC.Recusada, match="Caso não encontrado"):
        _faz(2, "comentar", texto="oi")                       # a usina 2 não tem caso


# ── apontar ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_apontar_abre_o_sugerido_ou_vai_para_a_linha_do_tempo(mesa):
    mesa["os"] = [OS_ALFA]
    r = acoes.apontar(2, "lê zero desde ontem", PESSOA_A)
    assert r["ok"] and r["caso_id"] == livro.caso_id_da_usina(2) and _caso(2).estado == "sug"
    e = _eventos(2)[0]
    assert (e["evento"], AC._int(e["ciclo"]), e["usina_ligada_por"]) == ("apontado", 1, "tela")
    r = acoes.apontar(1, "lê zero", PESSOA_A)
    assert r["mensagem"] == "A usina já tem um caso em Aberto: o apontamento foi para a linha do tempo dele."
    assert _tipos(1) == ["apontado"] and _caso(1).estado == "abe" and AC._int(_eventos(1)[0]["ciclo"]) == 1
    with pytest.raises(AC.Recusada, match="cadastro"):
        acoes.apontar(77, "lê zero", PESSOA_A)
