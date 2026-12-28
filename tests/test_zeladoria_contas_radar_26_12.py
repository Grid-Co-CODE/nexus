"""As contas do Radar no servidor (`nexus/zeladoria/contas_radar`, 26/12/2026) dizem o mesmo que as do clone.

O Início da Zeladoria mostra números das telas do clone do Radar, e as contas do clone rodam no navegador. O pacote é a
cópia delas no servidor; estes testes são o que segura a cópia igual ao dono:
- o teste cruzado roda o clone INTEIRO no node e o pacote sobre as mesmas tabelas de mentira e compara tudo, valor a
  valor (foi ele que achou, no dia em que nasceu, a lista padrão de tipos de documento copiada com 16 dos 26 tipos: o
  colaborador saía "Aguardando Conferência" onde o clone dizia "Não Liberado");
- as marcas (`espelho.MARCAS`) acusam a função do clone que alguém mexeu sem levar a mudança ao pacote.
A mesma comparação foi feita com os dados reais de 26/12/2026 (16,5 mil valores, em 5 datas, nenhuma diferença); ela
não mora aqui porque o dado da Zeladoria é reservado e o repositório é público."""
from __future__ import annotations

import copy
import re
from datetime import datetime, timedelta, timezone

import pytest

import zeladoria_radar_extrato as X
from nexus.zeladoria import contas_radar as CR
from nexus.zeladoria.contas_radar import espelho, estado, js

HOJE = "2026-12-26"


# ── o clone contra o servidor ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("semente", [1, 2, 3])
def test_o_servidor_faz_as_contas_do_clone(semente, tmp_path):
    no_clone, no_servidor = X.os_dois_lados(tmp_path, semente, HOJE)
    if no_clone is None:
        pytest.skip("sem node nesta máquina")
    # a comparação só vale com o que comparar: os dados de mentira têm de encher cada parte do extrato
    assert len(no_clone["linha"]) > 30 and len(no_clone["cotacoes"]) > 30 and len(no_clone["farol"]["linhas"]) > 15
    assert all(no_clone["andamento"][k] for k in ("cot", "rota", "plan", "app"))
    assert len(no_clone["crit"]["linhas"]) > 15 and no_clone["contratos"] and no_clone["fin"] and no_clone["danos"]
    assert X.diferencas(no_clone, no_servidor) == []


def test_o_comparador_enxerga_a_diferenca():
    a = {"x": {"k": [1, 2.0, None], "t": "a"}}
    assert X.diferencas(a, {"x": {"k": [1, 2, float("nan")], "t": "a", "novo": None}}) == []
    d = X.diferencas(a, {"x": {"k": [3, 2, None], "t": "b"}})
    assert len(d) == 2 and "x.k[0]" in d[0] and "no clone 1, no servidor 3" in d[0]
    assert X.diferencas({"l": [1, 2]}, {"l": [1]}) and X.diferencas({"a": 1}, {})


def test_as_contas_nao_mexem_nas_linhas_de_quem_chama():
    """A linha que chega é a do estado vivo do gravador; `objetoEtapaRota` escreve dentro de `etapas`, como no clone.
    Sem a cópia a fundo do `montar`, a conta do Início sujaria o dado que vai para o banco."""
    rf, apps = X.rf_de_mentira(1, HOJE)
    antes = copy.deepcopy(rf)
    X.extrato(CR.Radar(estado.montar(rf), HOJE, CR.apelidos_de_cliente(X.APELIDOS)), apps)
    assert rf == antes


# ── as marcas do clone ───────────────────────────────────────────────────────────────────
def test_a_copia_esta_em_dia_com_o_clone():
    mudaram = espelho.mudaram()
    assert mudaram == [], (
        f"O clone do Radar mudou em {', '.join(mudaram)}: leve a mesma mudança à função de mesmo nome em "
        "nexus/zeladoria/contas_radar, rode este arquivo (o teste cruzado) e só então refaça as marcas com "
        "`python -m nexus.zeladoria.contas_radar.espelho`.")


def test_a_marca_acusa_a_funcao_mexida_e_a_que_sumiu():
    html = espelho.CLONE.read_text(encoding="utf-8")
    assert espelho.mudaram(html.replace("function docStatus(d){", "function docStatus(d){ var x;")) == ["docStatus"]
    assert espelho.mudaram(html.replace("\nfunction docStatus(", "\nfunction docStatusNovo(")) == ["docStatus"]
    assert "var DEFAULT_TIPOS_DOCUMENTO" in espelho.mudaram(html.replace("{id:'TD-26'", "{id:'TD-27'"))
    assert espelho.marca("a\r\nb") == espelho.marca("a\nb")       # o fim de linha do Windows não muda a marca


def test_toda_conta_do_pacote_com_irma_no_clone_tem_marca():
    """A função nova do pacote com o nome de uma do clone entra nas marcas: sem isso ela ficaria sem guarda."""
    import inspect
    from nexus.zeladoria.contas_radar import _cadastro, _farol, _servicos, _usinas
    html = espelho.CLONE.read_text(encoding="utf-8")
    nomes = {n for n, _f in inspect.getmembers(CR.Radar, inspect.isfunction) if not n.startswith("_")}
    for mod in (estado, js, _cadastro, _usinas, _servicos, _farol):
        nomes |= {n for n, f in vars(mod).items()
                  if not n.startswith("_") and inspect.isfunction(f) and f.__module__ == mod.__name__}
    sem_marca = sorted(n for n in nomes if f"\nfunction {n}(" in html and n not in espelho.MARCAS)
    assert sem_marca == []
    assert {"carregarEstado", "renderAndamento", "servicosAppEmAndamento"} <= set(espelho.MARCAS)


def test_os_tipos_de_documento_padrao_sao_os_do_clone():
    """O caso de 26/12/2026: a lista copiada tinha 16 dos 26 tipos (faltavam os do colaborador)."""
    texto = espelho.tabela(espelho.CLONE.read_text(encoding="utf-8"), "DEFAULT_TIPOS_DOCUMENTO")
    no_clone = re.findall(r"\{id:'([^']+)', nome:'([^']+)', responsavel:'([^']+)', excluido:false, aplicavelA:'([^']+)'\}",
                          texto)
    assert len(no_clone) == 26
    assert [(t["id"], t["nome"], t["responsavel"], t["aplicavelA"]) for t in estado.DEFAULT_TIPOS_DOCUMENTO] == no_clone
    assert not any(t["excluido"] for t in estado.DEFAULT_TIPOS_DOCUMENTO)


# ── o JavaScript em Python (`js.py`) ─────────────────────────────────────────────────────────
def test_numero_e_data_como_o_javascript():
    # o `null` não passa por aqui: quem chama já o tratou, como os mapeadores do clone (`r.x == null ? null : Number(r.x)`)
    assert [js.numero(x) for x in ("12", " 3.5 ", "", True, "1e3")] == [12, 3.5, 0, 1, 1000.0]
    assert js.eh_nan(js.numero("abc")) and js.eh_nan(js.ms("N/A")) and js.eh_nan(js.ms(""))
    # só a data = meia-noite em UTC; data e hora sem fuso = a hora de Brasília; `null` = 1970
    assert js.ms("2026-12-26T00:00:00") - js.ms("2026-12-26") == 3 * 3600 * 1000 and js.ms(None) == 0
    assert [js.mathRound(x) for x in (0.5, 1.5, 2.5, -0.5, -1.5, 2.4999)] == [1, 2, 3, 0, -1, 2]
    assert js.eh_nan(js.mathRound(js.NAN)) and js.eh_nan(js.mathMax(0, js.NAN)) and js.mathMax(0, -3) == 0


def test_as_contas_de_dia_e_de_mes():
    assert js.analiseDiasEntre("2026-12-01", HOJE) == 25 and js.analiseDiasEntre("2026-12-25T12:30:00Z", HOJE) == 0
    assert js.eh_nan(js.analiseDiasEntre("N/A", HOJE))
    assert js.somarDias("2026-12-30", 5) == "2027-01-04"
    assert js.analiseAddMeses("2026-01-31", 1) == "2026-02-28" and js.analiseAddMeses("2024-01-31", 1) == "2024-02-29"
    assert js.analiseAddMeses("2026-08-31", 12) == "2027-08-31"
    # a data que não é data QUEBRA, como no clone (lá, `toISOString` de data inválida): devolver um dia inventado
    # faria o servidor seguir com um prazo que a tela não calcula
    for conta, args in ((js.somarDias, ("N/A", 5)), (js.analiseAddMeses, ("N/A", 12))):
        with pytest.raises(ValueError):
            conta(*args)


def test_o_nome_sem_acento_e_a_data_escrita():
    assert js.semAcentoLower("  São  JOÃO\tdo Piauí ") == "sao joao do piaui" and js.semAcentoLower(None) == ""
    assert js.fmtDate("2026-12-26") == "26/12/2026" and js.fmtDate(None) == "—"


# ── o que o pacote tem de seu ─────────────────────────────────────────────────────────────
def test_os_apelidos_de_cliente_saem_do_texto_reservado():
    assert CR.apelidos_de_cliente("'beta': 'beta energia', \"x y\": 'z'") == {"beta": "beta energia", "x y": "z"}
    # sem o texto do banco (a ficha à vista no clone versionado) não há apelido: quem chama não segue sem eles
    assert CR.apelidos_de_cliente(None) == {} and CR.apelidos_de_cliente(CR.FICHA_DOS_APELIDOS) == {}
    html = espelho.CLONE.read_text(encoding="utf-8")
    assert "var CLIENTE_ALIAS = { %s };" % CR.FICHA_DOS_APELIDOS in html


def test_o_hoje_do_clone_e_a_data_em_utc():
    brt = timezone(timedelta(hours=-3))
    assert CR.agora_do_clone(datetime(2026, 12, 26, 20, 59, tzinfo=brt)) == "2026-12-26"
    assert CR.agora_do_clone(datetime(2026, 12, 26, 22, 30, tzinfo=brt)) == "2026-12-27"


def test_a_lista_de_em_andamento_junta_as_quatro_origens():
    rf, apps = X.rf_de_mentira(2, HOJE)
    r = CR.Radar(estado.montar(rf), HOJE, CR.apelidos_de_cliente(X.APELIDOS))
    ea = r.emAndamento(apps)
    assert [a["servicoApp"]["codigo"] for a in ea["app"]] == [s["codigo"] for s in apps]
    assert all(a.get("rota") for a in ea["rota"]) and all(a.get("planejado") for a in ea["plan"])
    assert not any(a["concluido"] for a in ea["rota"]) and ea["rotaParadas"] >= 1
    assert r.emAndamento()["app"] == []
