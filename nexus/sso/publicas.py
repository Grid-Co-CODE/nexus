"""As rotas públicas do SSO da zeladoria: as que o terceiro (fornecedor, empresa, quem recebe o link da OS) abre sem
login do Nexus. Cada uma confere o passe, o selo do link ou cai na regra do anônimo, com limite (`limite.py`).

Moram aqui, e não no portão (`nexus/auth/__init__.py`), desde 21/12/2026 (Levi: quem programa a Zeladoria mexe à
vontade no acesso dos terceiros, nunca no acesso do Nexus). O portão lê esta lista e só aceita dela rota `sso.*` que não
seja da Gestão (`sso.voltar`, `sso.admin`): um nome de outra área escrito aqui fica fechado, e o
`tests/test_sso_publicas.py` reprova. Sem import: o portão lê este arquivo ao subir."""

ROTAS = frozenset({
    # o site do SSO (12/11/2026, `api.py`): o passe da Gestão ou, sem passe, o fornecedor que só envia
    "sso.preflight", "sso.eu", "sso.ler", "sso.gravar", "sso.progresso", "sso.arquivo_enviar",
    "sso.funcao_upload", "sso.funcao_assinatura", "sso.arquivo_abrir", "sso.video",
    # o link da OS para o terceiro (06/12/2026, `osg_rotas.py`): o selo do link e o passe da conta
    "sso.osg_pagina", "sso.osg_entrar", "sso.osg_dia", "sso.osg_apr", "sso.osg_epi", "sso.osg_rdo",
    "sso.osg_justificar", "sso.osg_finalizar", "sso.osg_checklist",
    # a conta da empresa terceira (07/12/2026, `conta_rotas.py`): o link de senha e a lista das OS
    "sso.conta_pagina", "sso.conta_criar", "sso.terceiro_pagina", "sso.terceiro_entrar",
    "sso.terceiro_oss",
})
