"""TEMPORÁRIO (08/12/2026): a medição das versões de linha pelo servidor (`nexus/dados/medir_banco.py`). Sai com ela."""
from conftest import SENHA_TESTE

from nexus.dados import medir_banco as M


class _Resp:
    def __init__(self, dados, status=200):
        self._d, self.status_code, self.ok = dados, status, status < 400

    def json(self):
        return self._d

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError(self.status_code)


class _Sessao:
    def __init__(self):
        self.pedidos = []

    def get(self, url, params=None, timeout=None):
        self.pedidos.append(url)
        if url.endswith("/api/workbooks"):
            return _Resp([{"key": k, "updated_at": "2026-12-08T10:00:00", "sheet_count": 1} for k in
                          ("nexus_fatos", "nexus_equipe_pontos_2026_12_06", "nexus_equipe_pontos_2026_12_07",
                           "nexus_equipe_pontos_2026_12_08", "outro")])
        if url.endswith("/api/sheets"):
            return _Resp([{"id": 1, "workbook_key": "nexus_fatos", "sheet_name": "fato_ronda", "row_count": 100},
                          {"id": 2, "workbook_key": "nexus_equipe_pontos_2026_12_06", "sheet_name": "f",
                           "row_count": 3},
                          {"id": 3, "workbook_key": "outro", "sheet_name": "x", "row_count": 5}])
        if "/history" in url:
            # 4 versões: uma de 2 dias atrás (fora) e três nas últimas horas, a última igual à anterior
            return _Resp([{"changed_at": "2026-12-01T00:00:00", "values": {"id": "a", "v": 1}},
                          {"changed_at": "2099-01-01T01:00:00", "values": {"id": "b", "v": 1}},
                          {"changed_at": "2099-01-01T02:00:00", "values": {"id": "b", "v": 2}},
                          {"changed_at": "2099-01-01T03:00:00", "values": {"id": "b", "v": 2}}])
        return _Resp({}, 404)


def test_amostra_espalhada_e_numerada_como_a_planilha():
    assert M.amostra(0) == []
    assert M.amostra(1) == [2]
    assert M.amostra(100) == [2, 27, 52, 77, 101]


def test_so_administrador_e_mede_os_livros_do_pedido(app):
    app.extensions["nexus_dados_sessao"] = _Sessao()
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": "pessoa.teste@exemplo.test", "nome": "Pessoa Teste", "perfil": "PCM"}
    assert c.get("/t/base/governanca/_medir").status_code == 404
    c = app.test_client()
    assert c.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    j = c.get("/t/base/governanca/_medir").get_json()
    # o nexus_fatos e só os dois dias mais novos dos pontos; o "outro" fica fora
    assert set(j["livros"]) == {"nexus_fatos", "nexus_equipe_pontos_2026_12_07", "nexus_equipe_pontos_2026_12_08"}
    a = j["abas"]["nexus_fatos · fato_ronda"]
    assert a["linhas"] == 100 and a["versoes_por_linha"] == 3 and a["estimativa_versoes"] == 300
    assert a["iguais_a_anterior"] == 5 and len(a["amostra"]) == 5
    assert j["estimativa_total"] == 300
    # por linha: a->b trocou a chave (outra linha na posição), b1->b2 só o v; só os nomes, nunca o valor
    assert a["chave_mudou"] == 5 and a["colunas_que_mudaram"] == {"id": 5, "v": 5}
    j = c.get("/t/base/governanca/_medir?livros=outro").get_json()
    assert list(j["abas"]) == ["outro · x"]


def test_mudancas_em_lista_com_cabecalho():
    assert M.mudancas(["1", 5, "x"], ["1", 6, "x"], ["id", "v", "t"]) == (["v"], False)
    assert M.mudancas(["1", 5], ["2", 5]) == (["coluna_1"], True)
    assert M.mudancas(None, ["1"]) == (["coluna_1"], False)
