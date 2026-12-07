"""TEMPORÁRIO (06/12/2026): a medição do banco pelo servidor do Nexus (`nexus/dados/medir_banco.py`). Sai com ela."""
from conftest import SENHA_TESTE  # noqa: F401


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
        self.linhas = [[f"C{i}", i] for i in range(1203)]

    def get(self, url, params=None, timeout=None):
        if url.endswith("/api/workbooks"):
            return _Resp([{"key": "gemeo_digital", "updated_at": "2026-12-06T22:00:00", "sheet_count": 7},
                          {"key": "outro", "updated_at": "x", "sheet_count": 1}])
        if url.endswith("/api/sheets"):
            return _Resp([{"id": 1, "workbook_key": "gemeo_digital", "sheet_name": "usina", "row_count": 25},
                          {"id": 2, "workbook_key": "nexus_equipamentos", "sheet_name": "dim_equipamento",
                           "row_count": 1203}])
        if "/history" in url:
            return _Resp([{"changed_at": f"2026-12-06T2{h}:00:00", "values": ["a", 1]} for h in range(3)])
        if url.endswith("/rows"):
            off, lim = params["offset"], params["limit"]
            return _Resp({"rows": [{"values": v} for v in self.linhas[off:off + lim]]})
        return _Resp({}, 404)


def test_so_administrador_e_le_pelo_servidor(app):
    app.extensions["nexus_dados_sessao"] = _Sessao()
    c = app.test_client()
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, False
        s["usuario"] = {"email": "pessoa.teste@exemplo.test", "nome": "Pessoa Teste", "perfil": "PCM"}
    assert c.get("/t/base/governanca/_medir").status_code == 404
    c = app.test_client()
    assert c.post("/entrar", data={"senha": SENHA_TESTE}).status_code == 302
    j = c.get("/t/base/governanca/_medir").get_json()
    assert list(j["livros"]) == ["gemeo_digital"]
    h = j["historico"]["gemeo_digital · usina"]
    assert h["versoes"] == 3 and h["iguais_a_anterior"] == [True, True] and h["linhas"] == 25
    b = c.get("/t/base/governanca/_medir?modo=blocos&aba=dim_equipamento&tam=500").get_json()
    assert b["n"] == 1203 and len(b["blocos"]) == 3
    li = c.get("/t/base/governanca/_medir?modo=linhas&aba=dim_equipamento&ini=1000&fim=1010").get_json()
    assert li["linhas"][0] == ["C1000", 1000] and len(li["linhas"]) == 10
    assert c.get("/t/base/governanca/_medir?modo=linhas&aba=cadastro_nexus").status_code == 404
