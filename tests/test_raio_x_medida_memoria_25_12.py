"""A medida de memória do Raio-X conta certo e vai até o fim (levantamento de desempenho, 25/12/2026).

O caso: 5 a 7 GB do servidor sem explicação. A conta media só os 10 primeiros itens de um dicionário grande (uma variável
de 338 MB saía com 1,7 MB), o teto de relógio contava a espera pelas outras threads, e o que não coube numa passada não
cabia em nenhuma. O `medida_memoria.py` é o mesmo arquivo aqui e na plataforma (PerformancePainel)."""
import sys
import threading
import types

import pytest

from nexus.casca import medida_memoria as M
from nexus.casca import raio_x as R


def _real(raiz):
    vistos, total, pilha = set(), 0, [raiz]
    while pilha:
        o = pilha.pop()
        if id(o) in vistos:
            continue
        vistos.add(id(o))
        total += sys.getsizeof(o)
        if isinstance(o, dict):
            pilha += [*o.keys(), *o.values()]
        elif isinstance(o, (list, tuple, set)):
            pilha += o
        elif hasattr(o, "__dict__"):
            pilha.append(vars(o))
    return total


def _linhas(n):
    return [{f"col{j}": f"{i}-{j}-valor" for j in range(8)} for i in range(n)]


def _perto(obj):
    return 0.85 < M.tamanho_estimado(obj, set()) / _real(obj) < 1.15


def test_os_itens_grandes_no_meio_do_dicionario_contam():
    """Os 3 livros grandes não estão entre os 10 primeiros: a conta antiga dava menos de 1% do tamanho."""
    livros = {f"l{i}": {"linhas": _linhas(5000 if i in (120, 200, 240) else 2), "em": i} for i in range(242)}
    assert _perto(livros)
    assert _perto({"por_app": livros})                              # um nível abaixo também
    assert _perto(types.SimpleNamespace(livros=livros))             # e dentro de um objeto


def test_o_que_todos_os_itens_apontam_conta_uma_vez():
    cadastro = _linhas(1500)
    assert _perto([{"i": i + 10**6, "cadastro": cadastro} for i in range(20_000)])


def test_itens_parecidos_continuam_por_amostra():
    olhados = {"n": 0}

    class Ponto:
        __slots__ = ()

        def __sizeof__(self):
            olhados["n"] += 1
            return 1000
    total = M.tamanho_estimado([Ponto() for _ in range(200_000)], set())
    assert olhados["n"] < 100 and 180 < total / 2**20 < 210


def _estado_com_relogio(monkeypatch, custo):
    relogio = {"t": 0.0}

    def tamanho(valor, vistos, prazo=None):
        relogio["t"] += custo.get(valor[0], 1.0)
        return 2 * 2**20
    monkeypatch.setattr(M.time, "thread_time", lambda: relogio["t"])
    return tamanho


def test_a_passada_seguinte_comeca_pelo_que_faltou(monkeypatch):
    tamanho = _estado_com_relogio(monkeypatch, {})
    variaveis, estado = [(f"v{i}", [i], (i,)) for i in range(5)], {}
    r1 = M.medir_variaveis(variaveis, estado, tamanho=tamanho, cpu_s=2.5)
    assert ([c["nome"] for c in r1["caches"]], r1["faltam"], r1["parcial"]) == (["v0", "v1"], 3, True)
    r2 = M.medir_variaveis(variaveis, estado, tamanho=tamanho, cpu_s=2.5)
    assert (r2["variaveis"], r2["faltam"], r2["soma_mb"]) == (4, 1, 8)
    assert {c["nome"] for c in r2["caches"] if "medida_em" in c} == {"v0", "v1"}     # a de antes diz a hora dela
    r3 = M.medir_variaveis(variaveis, estado, tamanho=tamanho, cpu_s=2.5)
    assert (r3["faltam"], r3["parcial"], r3["soma_mb"]) == (0, False, 10)


def test_variavel_que_sozinha_passa_do_teto_nao_trava_o_rodizio(monkeypatch):
    tamanho = _estado_com_relogio(monkeypatch, {0: 99.0})
    variaveis, estado = [(f"v{i}", [i], (i,)) for i in range(3)], {}
    r = M.medir_variaveis(variaveis, estado, tamanho=tamanho, cpu_s=5)
    assert r["caches"][0] == {"nome": "v0", "mb": 2.0, "itens": 1, "ao_menos": True}
    r = M.medir_variaveis(variaveis, estado, tamanho=tamanho, cpu_s=5)
    assert r["faltam"] == 0 and r["parcial"]                        # as outras foram medidas, e a cortada continua dita


def test_variavel_que_saiu_do_processo_sai_da_soma():
    estado = {}
    M.medir_variaveis([("a", ["x" * 3 * 2**20], (0,)), ("b", [1], (1,))], estado)
    assert M.medir_variaveis([("b", [1], (1,))], estado)["soma_mb"] == 0


def test_com_as_outras_threads_ocupadas_mede_tudo():
    """O teto é de processador: a espera pelas outras threads não come a medida."""
    para = threading.Event()

    def ocupa():
        while not para.is_set():
            sum(range(500))
    for _ in range(4):
        threading.Thread(target=ocupa, daemon=True).start()
    try:
        r = M.medir_variaveis([(f"v{i}", _linhas(400), (i,)) for i in range(30)], {}, cpu_s=5)
    finally:
        para.set()
    assert r["faltam"] == 0 and not r["parcial"] and r["variaveis"] == 30


def test_o_alocador_diz_o_que_esta_em_uso_e_sem_ele_nada():
    class _Func:
        def __call__(self):
            return M._Mallinfo2(uordblks=300 * 2**20, hblkhd=200 * 2**20, fordblks=50 * 2**20)
    assert M.do_alocador(types.SimpleNamespace(mallinfo2=_Func())) == {"em_uso_mb": 500}
    assert M.do_alocador(None) == {} and M.do_alocador(types.SimpleNamespace()) == {}


def _rel(**k):
    return {"quando": "2026-12-25T10:00:00", "rss_mb": 3000, "swap_mb": 1000, "parcial": False, "historico": [],
            "caches": [{"nome": "app._x", "mb": 1500.4, "itens": 7}], **k}


def test_a_conta_do_raio_x_diz_quanto_falta():
    c = R._resumir(_rel(soma_mb=2500, variaveis=900, faltam=0, em_uso_mb=3200))["conta"]
    assert (c["total_mb"], c["soma_mb"], c["resto_mb"], c["outros_mb"], c["solta_mb"]) == (4000, 2500, 1500, 700, 800)
    assert c["outros_mb"] + c["solta_mb"] == c["resto_mb"]
    # sem o alocador (glibc antiga), só o total sem explicação; estimativa acima do real nunca dá número negativo
    assert R._resumir(_rel(soma_mb=2500, variaveis=9))["conta"]["outros_mb"] is None
    c = R._resumir(_rel(soma_mb=4100, variaveis=9, em_uso_mb=3900))["conta"]
    assert (c["resto_mb"], c["outros_mb"], c["solta_mb"]) == (0, 0, 0)


def test_o_relatorio_de_antes_continua_aberto():
    """A plataforma e o Nexus sobem separados: o relatório sem a soma aparece como sempre."""
    r = R._resumir(_rel(parcial=True))
    assert r["conta"] is None and r["parcial"] and r["caches"][0]["medida_as"] is None


@pytest.fixture
def tela(app, logado, monkeypatch):
    def abre(rel):
        monkeypatch.setattr(R, "_processador", lambda janela_s=1.0: {"pct": 10, "nucleos": 4, "carga": None})
        monkeypatch.setattr(R, "_memoria_por_programa", lambda prazo_s=R.PRAZO_MEMORIA_S: None)
        monkeypatch.setattr(R, "_web_plataforma", lambda *a, **k: None)
        monkeypatch.setattr(R, "_worker_plataforma", lambda *a, **k: R._resumir(rel))
        return " ".join(logado.get("/t/base/raio-x").get_data(as_text=True).split())
    return abre


def test_a_tela_diz_o_que_falta_e_a_hora_da_medida_antiga(tela):
    h = tela(_rel(soma_mb=2500, variaveis=900, faltam=12, em_uso_mb=3200, parcial=True, caches=[
        {"nome": "app._x", "mb": 1500.4, "itens": 7, "medida_em": "2026-12-25T09:50:00"},
        {"nome": "app._y", "mb": 900.0, "itens": 7, "ao_menos": True}]))
    assert "somam <strong>2500 MB</strong>. Sem explicação: <strong>1500 MB</strong>, sendo 700 MB em uso fora delas" in h
    assert "Medida incompleta: faltam 12 variáveis" in h and "medida às 09:50" in h and "mais de 900 MB" in h


def test_a_tela_com_o_relatorio_de_antes_avisa_no_alto(tela):
    h = tela(_rel(parcial=True))
    assert "Medida incompleta: parou no limite de tempo" in h and "Sem explicação" not in h


def test_a_variavel_cortada_nao_vira_variavel_faltando(tela):
    h = tela(_rel(soma_mb=2500, variaveis=900, faltam=0, parcial=True, caches=[
        {"nome": "app._y", "mb": 900.0, "itens": 7, "ao_menos": True}]))
    assert "passou sozinha do limite de tempo" in h and "faltam" not in h


def test_o_mesmo_modulo_registrado_duas_vezes_nao_zera_a_medida():
    grande, outra = _linhas(3000), _linhas(3000)
    r = M.medir_variaveis([("m.x", grande, (0,)), ("m.x", grande, (0,)), ("m.x", outra, (0,))], {})
    assert [c["nome"] for c in r["caches"]] in (["m.x", "m.x (2)"], ["m.x (2)", "m.x"]) and r["variaveis"] == 2
