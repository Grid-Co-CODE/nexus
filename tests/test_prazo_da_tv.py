"""O prazo da sessão de quem abre uma TV (`moldura._prazo_da_tv`, revisão de 11/10/2026).

Nasceu com o modo TV do Painel NOC, que saiu com ele em 03/12/2026; hoje quem o usa é o vídeo wall do Mapa de equipe
(`torres/campo/equipe_tela.py`). A TV fica de pé enquanto valer a sessão do NEXUS de quem a abriu: pelo Fracttal, ~12 h a
partir do LOGIN (o `fracttal_exp`), e nada que a TV faz a estica (login às 07:00 e TV às 18:30 = 30 minutos de TV).
"""
from datetime import datetime, timedelta, timezone

import pytest

from nexus.performance import porta
from test_porta_moldura import _app, _cliente, _dados

BRT = timezone(timedelta(hours=-3))


def test_o_prazo_sai_no_relogio_de_brasilia_com_o_dia_quando_nao_e_hoje():
    from flask import session

    from nexus.torres import moldura
    vence = datetime(2026, 10, 11, 22, 0, tzinfo=timezone.utc).timestamp()          # 19:00 em Brasília
    with _app("").test_request_context():
        session["usuario"] = {"email": "pessoa@exemplo.test", "nome": "Pessoa Teste", "perfil": ""}
        session["fracttal_exp"] = vence
        assert moldura._prazo_da_tv(datetime(2026, 10, 11, 8, 0, tzinfo=BRT)) == {
            "nome": "Pessoa Teste", "ate": "19:00", "quando": "às 19:00", "vence": int(vence)}
        # login às 20:00: o token vence às 08:00 do dia seguinte, e o dia vai na frente
        session["fracttal_exp"] = vence + 13 * 3600
        p = moldura._prazo_da_tv(datetime(2026, 10, 11, 20, 0, tzinfo=BRT))
        assert (p["ate"], p["quando"]) == ("12/10 às 08:00", "em 12/10 às 08:00")
        # sem nome no Fracttal, não sai o e-mail (a TV fica numa sala com gente passando)
        session["usuario"] = {"email": "pessoa@exemplo.test", "nome": "", "perfil": ""}
        assert moldura._prazo_da_tv()["nome"] == "quem entrou"
        # o login põe o e-mail no nome quando o Fracttal não devolve o nome: também não sai (prova de 11/10/2026)
        session["usuario"] = {"email": "pessoa@exemplo.test", "nome": "pessoa@exemplo.test", "perfil": ""}
        assert moldura._prazo_da_tv()["nome"] == "quem entrou"
        # a sessão de antes do fracttal_exp e a senha de administrador: sem prazo conhecido
        session.pop("fracttal_exp")
        assert moldura._prazo_da_tv() is None
        session["fracttal_exp"] = vence
        session.pop("usuario")
        assert moldura._prazo_da_tv() is None


@pytest.mark.parametrize("t", porta.MAPA, ids=lambda t: f"{t.torre}-{t.tela}")
def test_o_tv_na_moldura_e_a_tela_de_sempre(t):
    """O modo TV da moldura saiu com o Painel NOC: o ?tv=1 de um favorito antigo abre a tela de sempre, com a casca."""
    h = _cliente().get(f"/t/{t.torre}/{t.tela}", query_string={"tv": "1"}).get_data(as_text=True)
    assert '<header class="topo">' in h and "porta-tv" not in h and "tv" not in _dados(h)
