"""As rotas públicas dos terceiros moram no SSO (21/12/2026, Levi: quem programa a Zeladoria mexe à vontade no acesso
dos terceiros, nunca no acesso do Nexus). O portão lê a lista do SSO e só aceita dela rota `sso.*` que não seja da
Gestão: um nome de outra área escrito ali fica fechado."""


def test_as_rotas_dos_terceiros_moram_no_sso_e_o_portao_as_le():
    from nexus.auth import ROTAS_PUBLICAS
    from nexus.sso import api, publicas
    assert publicas.ROTAS <= ROTAS_PUBLICAS
    assert api.PUBLICAS == publicas.ROTAS
    # nenhuma rota `sso.*` pública escrita à parte no portão: a lista é uma só
    assert {r for r in ROTAS_PUBLICAS if r.startswith("sso.")} == set(publicas.ROTAS)


def test_o_portao_so_aceita_da_lista_do_sso_rota_dos_terceiros():
    from nexus.auth import _publicas_do_sso
    pedidas = {"sso.pagina_nova", "torre_base.acessos", "auth.sair", "casca.inicio", "sso.voltar", "sso.admin", "sso"}
    assert _publicas_do_sso(pedidas) == {"sso.pagina_nova"}
