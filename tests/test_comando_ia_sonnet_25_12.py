"""A pergunta à Nexus IA pelo Claude Sonnet 5.6, e o Insights no Haiku (Levi, 25/12/2026).

"Pode mudar aí a padrão para Sonnet. Sonnet 5.6." O Sonnet custa 20 vezes o Haiku por token: o Insights das 147 usinas
toda noite daria uns US$ 145 por mês, contra o teto de US$ 12. Com a conta na mão, a decisão dele: "Aumenta o gasto [...]
para $30 por mês ali no geral. E aí a da madrugada fica com Haiku, e se a pessoa fizer alguma pergunta, vai para o
Sonnet". Nenhum teste vai à rede: o SDK da Anthropic é um dublê."""
import sys
import types

import pytest
from test_comando_ia import DOSSIE

from nexus.comando import diagnostico as DG
from nexus.comando import diagnostico_noite as NT
from nexus.comando import ia as IA

SONNET = next(m for m in IA.MODELOS_PADRAO if m.id == "sonnet")
COM_CHAVE = {"ANTHROPIC_API_KEY": "sk-ant-x", "OPENROUTER_API_KEY": "sk-or-x"}


def test_a_pergunta_e_do_sonnet_e_o_insights_do_haiku(tmp_path):
    cfg = dict(COM_CHAVE, NEXUS_DADOS=str(tmp_path))
    assert IA.padrao(cfg) == "sonnet" and SONNET.modelo == "claude-sonnet-5-6"
    assert DG.modelo(cfg) == "haiku" and NT._modelo(cfg).modelo == "claude-haiku-5-5"
    # quem quiser outro no Insights diz pelo nome dele; sem a chave da Anthropic, os dois vão às grátis
    assert DG.modelo(dict(cfg, NEXUS_IA_DIAGNOSTICO_MODELO="sonnet")) == "sonnet"
    assert DG.modelo({"OPENROUTER_API_KEY": "k"}) == IA.padrao({"OPENROUTER_API_KEY": "k"}) == "nemotron"


def test_o_teto_do_mes_e_30_e_vale_para_os_dois(tmp_path):
    cfg = dict(COM_CHAVE, NEXUS_DADOS=str(tmp_path))
    assert IA.teto(cfg) == 30.0
    IA.registrar(cfg, 1, "?", [{"id": "sonnet", "ok": True, "texto": "x", "custo_usd": 30.0}], "abc", 100)
    assert IA.padrao(cfg) == DG.modelo(cfg) == "nemotron"          # passou do teto: nem o Sonnet, nem o Haiku


def test_o_preco_do_sonnet_com_o_cache_dele():
    # 1.000 de entrada a US$ 2, 10.000 lidos do cache a US$ 0,10, 300 de saída a US$ 10 (a tabela da Anthropic)
    assert IA.custo(SONNET, 1000, 300, cache_lido=10000) == pytest.approx((2000 + 1000 + 3000) / 1e6)


def test_a_busca_do_sonnet_e_o_esforco_baixo_porque_ele_nao_desliga_o_pensamento():
    """O `thinking: disabled` volta 400 no Sonnet 5.6: mandar e refazer gastaria uma ida a cada pergunta."""
    busca = IA._pedido_anthropic(SONNET, DOSSIE, [], pensar=False)
    pensa = IA._pedido_anthropic(SONNET, DOSSIE, [], pensar=True)
    assert "thinking" not in busca and "thinking" not in pensa
    assert busca["output_config"] == {"effort": "low"} and pensa["output_config"] == {"effort": "medium"}
    assert busca["max_tokens"] == pensa["max_tokens"] == IA.MAX_SAIDA_ANTHROPIC      # o que ele pensa conta aqui dentro
    assert busca["system"] == pensa["system"]                                       # o cache do dossiê vale nos dois


@pytest.fixture
def sdk(monkeypatch):
    pedidos = []
    uso = types.SimpleNamespace(input_tokens=16, output_tokens=300, cache_read_input_tokens=0, cache_creation_input_tokens=9000)
    msg = types.SimpleNamespace(stop_reason="end_turn", model="claude-sonnet-5-6", usage=uso,
                                content=[types.SimpleNamespace(type="thinking", thinking=""), types.SimpleNamespace(type="text", text="Caiu.")])

    class _Fluxo:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def __iter__(self):
            yield types.SimpleNamespace(type="content_block_start", content_block=types.SimpleNamespace(type="thinking"))
            yield types.SimpleNamespace(type="content_block_delta", delta=types.SimpleNamespace(type="text_delta", text="Caiu."))

        def get_final_message(self):
            return msg

    def cliente(**_k):
        def rota(nome):
            return types.SimpleNamespace(create=lambda **k: pedidos.append((nome, k)) or msg,
                                         stream=lambda **k: pedidos.append((nome, k)) or _Fluxo())
        return types.SimpleNamespace(messages=rota("normal"), beta=types.SimpleNamespace(messages=rota("beta")))

    falso = types.ModuleType("anthropic")
    falso.Anthropic = cliente
    for nome in ("NotFoundError", "AuthenticationError", "RateLimitError", "APIStatusError", "APIConnectionError"):
        setattr(falso, nome, type(nome, (Exception,), {}))
    monkeypatch.setitem(sys.modules, "anthropic", falso)
    return pedidos


def test_o_texto_do_sonnet_tambem_aparece_enquanto_e_escrito_e_com_a_reserva(sdk, tmp_path):
    """Até 25/12/2026, o modelo com reserva no servidor não tinha texto ao vivo: com o Sonnet de padrão, a tela voltaria
    a ficar parada até a resposta inteira chegar (a queixa de 18/11)."""
    cfg = dict(COM_CHAVE, NEXUS_DADOS=str(tmp_path))
    ev = list(IA.perguntar_em_fluxo(cfg, ["sonnet"], DOSSIE, "Por que caiu?", pensar=False))
    assert ("texto", "Caiu.") in ev and ev[-1][1][0]["ok"] and ev[-1][1][0]["modo"] == "busca"
    rota, k = sdk[0]
    assert rota == "beta" and k["fallbacks"] == "default" and k["betas"] == ["server-side-fallback-2026-07-01"]
    r = IA.perguntar(cfg, ["sonnet"], DOSSIE, "Por que caiu?", pensar=True)[0]
    assert r["modo"] == "pensamento" and sdk[1][0] == "beta" and r["custo_usd"] == pytest.approx((16 * 2 + 9000 * 2.5 + 300 * 10) / 1e6)
