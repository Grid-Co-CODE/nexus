import pytest

from nexus.config import ConfigErro, OPCIONAIS, carregar_config


def test_a_ponte_da_plataforma_e_opcional():
    assert "NEXUS_PLATAFORMA_URL" in OPCIONAIS and "NEXUS_PLATAFORMA_TOKEN" in OPCIONAIS


def test_falta_variavel_diz_o_nome():
    with pytest.raises(ConfigErro) as erro:
        carregar_config({})
    assert "NEXUS_SECRET_KEY" in str(erro.value)


def test_falta_so_a_senha():
    with pytest.raises(ConfigErro) as erro:
        carregar_config({"NEXUS_SECRET_KEY": "valor-secreto-9f3a"})
    assert "NEXUS_SENHA_ADMIN" in str(erro.value)
    # A mensagem vai para log e terminal: nunca pode trazer o valor de um segredo.
    assert "valor-secreto-9f3a" not in str(erro.value)


def test_variavel_vazia_conta_como_faltando():
    with pytest.raises(ConfigErro):
        carregar_config({"NEXUS_SECRET_KEY": "x", "NEXUS_SENHA_ADMIN": "  "})


def test_completa():
    cfg = carregar_config({"NEXUS_SECRET_KEY": "a", "NEXUS_SENHA_ADMIN": "b"})
    assert cfg["NEXUS_SECRET_KEY"] == "a"
    assert cfg["NEXUS_SENHA_ADMIN"] == "b"


def test_a_ponte_chega_ao_app_config():
    from nexus import create_app
    cfg = {"NEXUS_SECRET_KEY": "x", "NEXUS_SENHA_ADMIN": "y",
           "NEXUS_PLATAFORMA_URL": "http://127.0.0.1:5050", "NEXUS_PLATAFORMA_TOKEN": "t"}
    app = create_app(cfg)
    assert app.config["NEXUS_PLATAFORMA_URL"] == "http://127.0.0.1:5050"
    assert app.config["NEXUS_PLATAFORMA_TOKEN"] == "t"
    sem = create_app({"NEXUS_SECRET_KEY": "x", "NEXUS_SENHA_ADMIN": "y"})
    assert "NEXUS_PLATAFORMA_URL" not in sem.config


def test_os_enderecos_do_clima_sao_opcionais_e_chegam_ao_app_config():
    from nexus import create_app
    for nome in ("NEXUS_CLIMA_INMET_URL", "NEXUS_CLIMA_FOCOS_URL", "NEXUS_CLIMA_RISCO_URL", "NEXUS_CLIMA_POWER_URL"):
        assert nome in OPCIONAIS
    app = create_app({"NEXUS_SECRET_KEY": "x", "NEXUS_SENHA_ADMIN": "y",
                      "NEXUS_CLIMA_INMET_URL": "https://espelho.exemplo.test/avisos"})
    assert app.config["NEXUS_CLIMA_INMET_URL"] == "https://espelho.exemplo.test/avisos"
    assert "NEXUS_CLIMA_FOCOS_URL" not in app.config                 # vazio: vale o padrão do fontes.py
    # e o .env vazio não vira configuração
    assert "NEXUS_CLIMA_RISCO_URL" not in carregar_config({"NEXUS_SECRET_KEY": "a", "NEXUS_SENHA_ADMIN": "b",
                                                           "NEXUS_CLIMA_RISCO_URL": "  "})
    espelho = "https://espelho.exemplo.test/p?x={lat},{lon}&a={inicio}&b={fim}"
    assert create_app({"NEXUS_SECRET_KEY": "x", "NEXUS_SENHA_ADMIN": "y", "NEXUS_CLIMA_POWER_URL": espelho}
                      ).config["NEXUS_CLIMA_POWER_URL"] == espelho


# ── a chave que o código lê e a configuração ignorava (23/12/2026) ─────────────────────────────────────────────────
# `carregar_config` só leva ao app.config o que está nas duas listas. A NEXUS_IA_NOITE=0 (a IA paga da noite), a
# NEXUS_RESPONSAVEIS=0 e a NEXUS_HSEQ_EXT_FOTO_AUTO=0 eram o jeito documentado de desligar o robô e não desligavam nada

# lidas do app.config, mas não são do .env: quem as põe é o teste, a cópia de prova ou a bancada
SO_DE_TESTE = {
    "NEXUS_COLETAS_BANCO", "NEXUS_COLETAS_TMP", "NEXUS_EQUIP_VIRADA", "NEXUS_ESTATICO_VERSAO", "NEXUS_FAMA_CADASTRO_TESTE",
    "NEXUS_FAMA_GERADO_EM_TESTE", "NEXUS_FAMA_LINHAS_TESTE", "NEXUS_FUROS_AQUECER", "NEXUS_FUROS_COS_CSV",
    "NEXUS_FUROS_OS_LISTA", "NEXUS_FUROS_RELOGIO", "NEXUS_INICIO_CLIENTE_S", "NEXUS_LIGACOES_FONTES_TESTE",
    "NEXUS_PCM_CADASTRO_TESTE", "NEXUS_PCM_COPIAS_TESTE", "NEXUS_PCM_FRACTTAL_TESTE", "NEXUS_PCM_GITHUB_SESSAO",
    "NEXUS_PCM_HISTORICO_TESTE", "NEXUS_PCM_REPO_TESTE", "NEXUS_SATELITE_ETM_TESTE", "NEXUS_SATELITE_EXTRAS_TESTE"}
# o próprio leitor vai ao ambiente (ou ao .env) quando o app.config não tem
LEITOR_VAI_AO_AMBIENTE = {
    "NEXUS_CAMPO_IDENTIDADES", "NEXUS_CHAMADOS_ABERTOS", "NEXUS_FRACTTAL_ENV", "NEXUS_PCM_FONTE",
    "NEXUS_PCM_GITHUB_TOKEN", "NEXUS_PCM_MOTOR", "NEXUS_PCM_ORIGEM", "NEXUS_PCM_RAMO", "NEXUS_PCM_REPO",
    "NEXUS_PCM_TRABALHO", "NEXUS_PEDIR_COM_IA", "NEXUS_SSO_ENDERECO", "NEXUS_SSO_GRAVA", "NEXUS_SSO_ORIGENS",
    "NEXUS_ZELADORIA_GRAVA"}


def _lidas_do_config() -> dict:
    """{chave: "arquivo:linha"} de todo `config.get("NEXUS_...")` (cfg, app.config, `_cfg(config, ...)`) do pacote."""
    import re
    from pathlib import Path
    import nexus
    raiz = Path(nexus.__file__).parent
    padrao = re.compile(r"""(?:(?:config|cfg)\s*(?:\.get\(|\[)|_cfg\(\s*config\s*,|_ler\(\s*config\s*,)\s*["'](NEXUS_[A-Z0-9_]+)["']""")
    achadas = {}
    for arq in sorted(raiz.rglob("*.py")):
        texto = arq.read_text(encoding="utf-8", errors="ignore")
        for m in padrao.finditer(texto):
            achadas.setdefault(m[1], f"{arq.relative_to(raiz.parent)}:{texto.count(chr(10), 0, m.start()) + 1}")
    return achadas


def test_toda_chave_que_o_codigo_le_chega_ao_app_config():
    from nexus.config import OBRIGATORIAS
    lidas = _lidas_do_config()
    assert len(lidas) > 60                              # o padrão ainda acha as leituras
    conhecidas = set(OBRIGATORIAS) | set(OPCIONAIS) | SO_DE_TESTE | LEITOR_VAI_AO_AMBIENTE
    # `*_ARQUIVO` é o livro de mentira dos testes
    ignoradas = {k: v for k, v in lidas.items() if k not in conhecidas and not k.endswith("_ARQUIVO")}
    assert not ignoradas, f"lidas do app.config e fora do OPCIONAIS (no .env não fazem nada): {ignoradas}"


@pytest.mark.parametrize("nome", ["NEXUS_IA_NOITE", "NEXUS_RESPONSAVEIS", "NEXUS_HSEQ_EXT_FOTO_AUTO",
                                  "NEXUS_SOLICITACOES_FRACTTAL"])
def test_o_zero_do_env_chega_e_desliga(nome):
    cfg = carregar_config({"NEXUS_SECRET_KEY": "a", "NEXUS_SENHA_ADMIN": "b", nome: "0"})
    assert cfg.get(nome) == "0"
    assert nome not in carregar_config({"NEXUS_SECRET_KEY": "a", "NEXUS_SENHA_ADMIN": "b"})      # sem ela, o padrão
