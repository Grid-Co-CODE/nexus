"""A estrutura das usinas grava por trás (10/12/2026). Ao tirar uma chave do supervisório na Base > Metas e equipamentos,
a faixa "Gravando…" passou de 29 s: o pedido esperava o `livros.publicar` do livro `nexus_estrutura_usina` inteiro, e o
banco levou 47 s para montar o `sync-xlsx` (o Desligar carimbou 13:37:44Z nas linhas, o livro ficou marcado às
13:38:31Z). Agora o pedido aplica a mudança, põe o livro numa fila (memória e disco) e volta; um gravador leva ao banco,
pela marca do livro (ninguém gravou no meio) ou relendo e reaplicando (gravou). O que não pode mudar: a recusa e o banco
que não lê seguem no pedido ("nada foi gravado"), a contagem conferida pelo `publicar`, nenhuma mudança some calada (a
falha e a recusa ficam na tela), e o reinício no meio não perde nem grava por cima. Banco: o falso (`pg_falso`)."""
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from test_base_equipamentos import BASE, _editor, _estado, _sem_copias, app_eq, banco, cli  # noqa: F401

from nexus.cadastro import estrutura_usina as E
from nexus.dados import livros


@pytest.fixture
def pt(app_eq, monkeypatch):
    """A gravação por trás com o gravador SEGURADO: `ligar()` liga, `rodar()` roda o gravador que o pedido disparou (na
    thread do teste), `esperas` são as novas tentativas pedidas."""
    segurados, esperas = [], []
    monkeypatch.setattr(E, "_disparar", lambda fn, nome: segurados.append(fn))

    def espera(s):
        esperas.append(s)
        if len(esperas) > 5:            # o gravador que não para de tentar quebra o teste, em vez de girar para sempre
            raise RuntimeError(f"o gravador não para de tentar: {E._FILA['falha']}")
    monkeypatch.setattr(E, "_esperar", espera)

    def rodar():
        assert segurados, "nenhum gravador foi disparado"
        segurados.pop(0)()

    yield SimpleNamespace(ligar=lambda: E.ligar_gravacao_por_tras(app_eq), rodar=rodar, segurados=segurados,
                          esperas=esperas, cfg=app_eq.config)
    E.desligar_gravacao_por_tras()


def _fila(cfg) -> Path:
    return Path(cfg["NEXUS_DADOS"]) / "estrutura_usina" / "pendente.json"


def _chave_com_inversor(cfg, banco, chave="Brodowski 1 (90)"):
    """Na hora (a gravação por trás ainda desligada): a chave ligada à usina 1 com um inversor nela."""
    sid = E.ligar_supervisorio(1, chave, cfg, BASE, banco)["supervisorio_id"]
    E.salvar_usina(1, {"inversores": [{"nome": "Inversor 1.1", "chave": sid}]}, E.selo(_editor(cfg, banco, 1)), cfg,
                   BASE, banco)
    return sid


def _sup(banco, chave):
    return next(s for s in _estado(banco)["sup"] if s["usina_supervisorio"] == chave)


# ── 1. o pedido volta sem esperar o banco ────────────────────────────────────────────────────────────────────────────
def test_o_desligar_volta_antes_do_banco_e_o_gravador_leva_depois(pt, banco):
    cfg = pt.cfg
    sid = _chave_com_inversor(cfg, banco)
    syncs = banco.syncs
    pt.ligar()
    r = E.desligar_supervisorio(sid, 1, cfg, BASE, banco)
    assert r["por_tras"] and r["inversores_sem_chave"] == 1
    # nada foi ao banco ainda, e ele segue como estava
    assert banco.syncs == syncs and _sup(banco, "Brodowski 1 (90)")["excluido"] is None
    # a tela já mostra (as duas leituras dela), e o estado da gravação diz o que espera
    assert E.ler(BASE, banco)["pendente"] and E.da_usina(E.ler(BASE, banco), 1)["supervisorios"] == []
    assert E.da_usina(E.ler_conferido(BASE, banco), 1)["supervisorios"] == []
    g = E.estado_da_gravacao()
    assert g["pendente"] and g["o_que"][0].startswith("desligou a chave Brodowski 1 (90)") and g["desde"]
    assert _fila(cfg).exists()
    # a trava não fica presa enquanto o banco grava: o modo de-para não espera
    assert E.gravando() is False
    pt.rodar()
    assert banco.syncs == syncs + 1
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim"
    assert _estado(banco)["inv"][0]["supervisorio_id"] is None
    assert not E.estado_da_gravacao()["pendente"] and not _fila(cfg).exists()
    # a cópia é o livro gravado com a marca nova: a leitura seguinte não relê as linhas
    paginas = banco.paginas_lidas
    est = E.ler_conferido(BASE, banco)
    assert not est.get("pendente") and banco.paginas_lidas == paginas
    assert E.da_usina(est, 1)["supervisorios"] == []


def test_pela_tela_o_desligar_volta_com_o_banco_ainda_gravando(cli, app_eq, banco, monkeypatch):
    """Com o gravador numa thread de verdade e o `publicar` segurado: a tela volta, mostra a mudança e a faixa
    "Gravando no banco por trás", e só depois de solto o banco tem."""
    cfg = app_eq.config
    sid = _chave_com_inversor(cfg, banco)
    real, entrou, solta = livros.publicar, threading.Event(), threading.Event()

    def segura(*a, **k):
        entrou.set()
        assert solta.wait(10)
        return real(*a, **k)
    monkeypatch.setattr(livros, "publicar", segura)
    E.ligar_gravacao_por_tras(app_eq)
    try:
        t0 = time.perf_counter()
        r = cli.post("/t/base/equipamentos/chave", data={"usina": 1, "acao": "desligar", "supervisorio_id": sid})
        assert r.status_code == 303 and entrou.wait(5)      # o gravador está no banco, e o pedido já voltou
        assert time.perf_counter() - t0 < 5
        html = cli.get(r.headers["Location"]).get_data(as_text=True)
        assert "Chave “Brodowski 1 (90)” desligada." in html and E.TEXTO_POR_TRAS in html
        assert "Gravando no banco por trás" in html and "desligou a chave Brodowski 1 (90)" in html
        assert _sup(banco, "Brodowski 1 (90)")["excluido"] is None
        # o estado do modo de-para já é o novo (o selo que o próximo salvar confere)
        j = cli.get("/t/base/equipamentos/depara/estado?usinas=1").get_json()
        assert j["ok"] and j["usinas"][0]["chaves"] == [] and j["gravando"] is False
        solta.set()
        fim = time.time() + 10
        while E.estado_da_gravacao()["pendente"] and time.time() < fim:
            time.sleep(0.02)
        assert not E.estado_da_gravacao()["pendente"]
        assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim"
        assert "Gravando no banco por trás" not in cli.get("/t/base/equipamentos?usina=1").get_data(as_text=True)
    finally:
        solta.set()
        E.desligar_gravacao_por_tras()


# ── 2. o que segue no pedido ─────────────────────────────────────────────────────────────────────────────────────────
def test_a_recusa_segue_no_pedido_e_nada_entra_na_fila(pt, banco):
    _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    with pytest.raises(E.Recusada, match="já não está ligada"):
        E.desligar_supervisorio(999, 1, pt.cfg, BASE, banco)
    assert not E.estado_da_gravacao()["pendente"] and not pt.segurados and not _fila(pt.cfg).exists()


def test_o_banco_que_nao_le_recusa_no_pedido(pt, banco, monkeypatch):
    _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E._CACHE.clear()

    def quebra(*a, **k):
        raise requests.ConnectionError("banco fora")
    monkeypatch.setattr(E, "_ler_banco", quebra)
    with pytest.raises(E.Recusada, match="Não consegui ler a estrutura no banco") as ex:
        E.ligar_supervisorio(2, "Pedra do Sal", pt.cfg, BASE, banco)
    assert ex.value.status == 503 and not E.estado_da_gravacao()["pendente"]


def test_o_disco_que_falha_desfaz_e_o_pedido_diz_que_nao_gravou(pt, banco, monkeypatch):
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()

    def quebra():
        raise OSError("disco cheio")
    monkeypatch.setattr(E, "_gravar_disco", quebra)
    with pytest.raises(OSError):
        E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    assert not E.estado_da_gravacao()["pendente"] and not pt.segurados
    assert E.da_usina(E.ler(BASE, banco), 1)["supervisorios"]          # a tela não mostra o que não foi guardado


# ── 3. várias mudanças, uma gravação ─────────────────────────────────────────────────────────────────────────────────
def test_a_segunda_mudanca_vai_por_cima_da_primeira_e_o_banco_grava_uma_vez(pt, banco):
    sid = _chave_com_inversor(pt.cfg, banco)
    syncs = banco.syncs
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    r = E.ligar_supervisorio(2, "Pedra do Sal", pt.cfg, BASE, banco)
    assert r["novo"] and r["por_tras"]
    assert len(E.estado_da_gravacao()["o_que"]) == 2
    pt.rodar()                                  # o 1º disparo grava as duas; o 2º nem subiu (um gravador por vez)
    assert banco.syncs == syncs + 1 and len(pt.segurados) == 0
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim" and _sup(banco, "Pedra do Sal")["usina_id"] == 2


def test_a_mudanca_que_chega_com_o_banco_gravando_vai_na_volta_seguinte(pt, banco, monkeypatch):
    sid = _chave_com_inversor(pt.cfg, banco)
    syncs = banco.syncs
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    real = livros.publicar
    feito = []

    def no_meio(*a, **k):
        if not feito:                           # enquanto o banco grava a 1ª, outra pessoa liga uma chave
            feito.append(1)
            E.ligar_supervisorio(2, "Pedra do Sal", pt.cfg, BASE, banco)
        return real(*a, **k)
    monkeypatch.setattr(livros, "publicar", no_meio)
    pt.rodar()
    assert banco.syncs == syncs + 2 and not E.estado_da_gravacao()["pendente"]
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim" and _sup(banco, "Pedra do Sal")["usina_id"] == 2


# ── 4. mais de um Nexus gravando o mesmo livro ───────────────────────────────────────────────────────────────────────
def _outra_maquina(fn):
    """Grava na hora, como o Nexus de outra máquina (que relê o banco e não conhece a fila deste)."""
    E._POR_TRAS["ligada"] = False
    try:
        return fn()
    finally:
        E._POR_TRAS["ligada"] = True


def test_outra_maquina_gravou_no_meio_e_nada_se_perde(pt, banco):
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    _outra_maquina(lambda: E.ligar_supervisorio(2, "Pedra do Sal", pt.cfg, BASE, banco))
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] is None             # a outra máquina não viu a fila daqui
    pt.rodar()
    # o gravador viu a marca mudada, releu e reaplicou: as duas mudanças estão no banco
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim" and _sup(banco, "Pedra do Sal")["usina_id"] == 2
    assert E.estado_da_gravacao()["avisos"] == []
    assert _sup(banco, "Pedra do Sal")["supervisorio_id"] in {s["supervisorio_id"] for s in E.ler(BASE, banco)[
        "supervisorios"]}


def test_a_mudanca_que_o_banco_de_agora_recusa_vira_aviso_na_tela(pt, banco, cli, monkeypatch):
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    # a outra máquina desligou a mesma chave, em outra hora
    monkeypatch.setattr(E, "_agora", lambda: "2026-12-10T13:40:00Z")
    _outra_maquina(lambda: E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco))
    pt.rodar()
    g = E.estado_da_gravacao()
    assert not g["pendente"] and len(g["avisos"]) == 1
    assert g["avisos"][0]["o_que"].startswith("desligou a chave Brodowski 1 (90)")
    assert "já não está ligada" in g["avisos"][0]["motivo"]
    assert _sup(banco, "Brodowski 1 (90)")["alterado_em"] == "2026-12-10T13:40:00Z"     # o banco ficou com a dela
    html = cli.get("/t/base/equipamentos").get_data(as_text=True)
    assert "não foi gravada:" in html and "já não está ligada" in html
    assert _fila(pt.cfg).exists()                                          # o aviso volta depois de um reinício


def test_o_aviso_vale_24_horas_pelo_relogio_do_modulo(pt, banco, monkeypatch):
    """O aviso nasce com a hora do `_agora` e vence `AVISO_VALE_H` horas depois pelo MESMO relógio. Até 14/12/2026 o corte
    saía do relógio real: o teste de cima fixa a hora em 10/12 e, do dia 11 em diante, o aviso já nascia vencido (a
    suíte ficou vermelha sem ninguém mexer no código)."""
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    # uma hora bem longe de hoje, nos dois sentidos: o resultado não pode depender do dia em que o teste roda
    for nasce, ainda, vencido in (("2026-01-05T10:00:00Z", "2026-01-06T09:59:59Z", "2026-01-06T10:00:01Z"),):
        monkeypatch.setattr(E, "_agora", lambda: nasce)
        _outra_maquina(lambda: E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco))
        pt.rodar()
        assert len(E.estado_da_gravacao()["avisos"]) == 1                  # na hora
        monkeypatch.setattr(E, "_agora", lambda: ainda)
        assert len(E.estado_da_gravacao()["avisos"]) == 1                  # 23h59 depois, ainda vale
        monkeypatch.setattr(E, "_agora", lambda: vencido)
        assert E.estado_da_gravacao()["avisos"] == []                      # passou das 24 h: sai da tela
    monkeypatch.setattr(E, "_agora", lambda: "2031-07-01T12:00:00Z")       # o mesmo vale no futuro
    assert E.estado_da_gravacao()["avisos"] == []


def test_o_livro_que_ja_esta_no_banco_nao_vai_de_novo(pt, banco, monkeypatch):
    """A gravação anterior foi, mas a conferência não voltou (a marca andou): relido igual ao da fila, não grava outra
    vez e não reaplica (reaplicar o Desligar daria a recusa "já não está ligada" sem motivo)."""
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    real = livros.publicar
    vezes = []

    def grava_e_nao_confirma(*a, **k):
        vezes.append(1)
        real(*a, **k)
        if len(vezes) == 1:
            raise requests.ReadTimeout("a resposta não voltou")
    monkeypatch.setattr(livros, "publicar", grava_e_nao_confirma)
    pt.rodar()
    assert len(vezes) == 1 and pt.esperas == [10]
    g = E.estado_da_gravacao()
    assert not g["pendente"] and g["avisos"] == [] and g["falha"] is None
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim"


# ── 5. o banco fora: nada se perde, a tela diz ───────────────────────────────────────────────────────────────────────
def test_o_banco_fora_espera_e_tenta_de_novo_e_a_tela_diz(pt, banco, cli, monkeypatch):
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    real = livros.publicar
    falhas, no_meio = [], []

    def cai_duas_vezes(*a, **k):
        if len(falhas) < 2:
            falhas.append(1)
            raise requests.ConnectionError("banco fora")
        return real(*a, **k)

    def espera(s):
        pt.esperas.append(s)
        no_meio.append((E.estado_da_gravacao(), cli.get("/t/base/equipamentos").get_data(as_text=True)))
    monkeypatch.setattr(livros, "publicar", cai_duas_vezes)
    monkeypatch.setattr(E, "_esperar", espera)
    pt.rodar()
    assert pt.esperas == [10, 30]
    g, html = no_meio[0]
    assert g["pendente"] and "ConnectionError" in g["falha"]["erro"] and g["falha"]["proxima_s"] == 10
    assert "A gravação no banco falhou" in html and "Nada se perdeu" in html
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim"
    assert E.estado_da_gravacao()["falha"] is None and not E.estado_da_gravacao()["pendente"]


def test_a_contagem_que_nao_bate_nao_tira_da_fila(pt, banco, monkeypatch):
    """A conferência do `publicar` (a contagem relida) segue valendo: o banco que perdeu linhas é erro, e a fila fica."""
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    banco.perder = 1
    monkeypatch.setattr(E, "_esperar", lambda s: (pt.esperas.append(s), setattr(banco, "perder", 0)))
    pt.rodar()
    assert pt.esperas == [10] and not E.estado_da_gravacao()["pendente"]
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim" and len(_estado(banco)["sup"]) == 1


# ── 6. o reinício no meio ────────────────────────────────────────────────────────────────────────────────────────────
def test_o_reinicio_no_meio_nao_perde_a_mudanca(pt, banco):
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    pt.segurados.clear()
    E.desligar_gravacao_por_tras()                  # o reinício: a memória some, o disco fica
    assert not E.estado_da_gravacao()["pendente"] and _fila(pt.cfg).exists()
    pt.ligar()
    assert E.estado_da_gravacao()["pendente"] and E.da_usina(E.ler(BASE, banco), 1)["supervisorios"] == []
    pt.rodar()                                      # a marca do banco é a mesma: vai o livro da fila
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim" and not _fila(pt.cfg).exists()


def test_o_reinicio_com_o_banco_mudado_nao_grava_por_cima(pt, banco):
    sid = _chave_com_inversor(pt.cfg, banco)
    pt.ligar()
    E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    pt.segurados.clear()
    E.desligar_gravacao_por_tras()
    E.ligar_supervisorio(2, "Pedra do Sal", pt.cfg, BASE, banco)     # com este Nexus fora, outro gravou
    pt.ligar()
    pt.rodar()
    # sem as funções da mudança (o disco só tem o livro), a fila não apaga a gravação da outra máquina: vira aviso
    assert _sup(banco, "Pedra do Sal")["usina_id"] == 2 and _sup(banco, "Brodowski 1 (90)")["excluido"] is None
    g = E.estado_da_gravacao()
    assert not g["pendente"] and "o Nexus reiniciou antes de gravar" in g["avisos"][0]["motivo"]


def test_a_fila_ilegivel_fica_ao_lado_e_comeca_vazia(pt, banco):
    arq = _fila(pt.cfg)
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text("{quebrado", encoding="utf-8")
    pt.ligar()
    assert not E.estado_da_gravacao()["pendente"]
    assert arq.with_name(arq.name + ".ilegivel").exists() and not arq.exists()


# ── 7. desligada, como antes ─────────────────────────────────────────────────────────────────────────────────────────
def test_sem_ligar_grava_na_hora_como_antes(pt, banco):
    sid = _chave_com_inversor(pt.cfg, banco)
    syncs = banco.syncs
    r = E.desligar_supervisorio(sid, 1, pt.cfg, BASE, banco)
    assert "por_tras" not in r and banco.syncs == syncs + 1
    assert _sup(banco, "Brodowski 1 (90)")["excluido"] == "sim" and not pt.segurados
