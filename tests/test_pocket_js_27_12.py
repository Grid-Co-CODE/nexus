"""O Nexus Pocket no Node (`nexus/static/pocket`): o endereço das telas, os números, a fala que vira opção e usina, a conta dos
gráficos e a Análise (a porta da Performance tem os testes dela, test_pocket_porta_27_12.py). As usinas são inventadas; a tela mesma se confere no navegador (nexus/pocket/CLAUDE.md)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

PASTA = Path(__file__).resolve().parent.parent / "nexus" / "static" / "pocket"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem o Node")


def _node(arquivo: str, cena: str):
    p = subprocess.run(["node", "-e", "const M = require(%s);\nconsole.log(JSON.stringify((() => {%s})()));" % (json.dumps(str(PASTA / arquivo)), cena)],
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


# ── o endereço ───────────────────────────────────────────────────────────────────────────────────
def test_o_endereco_vai_e_volta():
    r = _node("base.js", """const e = M.endereco({a: "tempo", u: "12", aba: "trackers", det: "TRK 07"}); return [e, M.rotaDe(e), M.endereco(M.rotaDe(e)) === e, M.endereco({}), M.rotaDe("").a];""")
    assert r[0] == "#tempo?u=12&aba=trackers&det=TRK+07" and r[1]["det"] == "TRK 07" and r[2] is True
    assert r[3:] == ["#inicio", "inicio"]


def test_o_atalho_salvo_do_os_creator_pocket_segue_abrindo_na_parte_dele():
    r = _node("base.js", """return ["#solicitacao", "#criar", "#historico"].map((h) => { const r = M.rotaDe(h); return [r.a, r.aba]; });""")
    assert r == [["os", "solic"], ["os", "os"], ["os", "hist"]]


# ── números e datas ──────────────────────────────────────────────────────────────────────────────
def test_o_numero_sem_leitura_e_um_traco_e_nunca_zero():
    r = _node("base.js", """return [M.num(null), M.num(NaN), M.num(0), M.num(1234.56), M.num(-3.24), M.num(-0.04), M.num(7, 0)];""")
    assert r == ["—", "—", "0,0", "1.234,6", "−3,2", "0,0", "7"]


def test_o_dia_e_o_de_brasilia_mesmo_com_o_celular_em_outro_fuso():
    # 27/12 às 01:30 UTC ainda é dia 26 em Brasília
    r = _node("base.js", """const t = Date.UTC(2026, 11, 27, 1, 30); return [M.hoje(0, t), M.hoje(1, t), M.minutoDeHoje(t), M.diaPorExtenso("2026-12-26", t), M.diaPorExtenso("2026-12-25", t), M.diaPorExtenso("2026-12-20", t)];""")
    assert r == ["2026-12-26", "2026-12-25", 22 * 60 + 30, "Hoje, 26/12", "Ontem, 25/12", "20/12"]


def test_o_mes_vira_o_ano():
    r = _node("base.js", """return [M.mesMais("2026-01", -1), M.mesMais("2026-12", 1), M.mesPorExtenso("2026-03")];""")
    assert r == ["2025-12", "2027-01", "março de 2026"]


def test_a_barra_de_carga_so_chega_a_cem_quando_a_leitura_chega():
    r = _node("base.js", """return [M.quanto(0, 2000), M.quanto(1000, 2000), M.quanto(2000, 2000), M.quanto(600000, 2000), M.media(0, 900), M.media(1000, 2000)];""")
    assert r[0] == 0 and r[1] == 45 and r[2] == 90 and 98.9 < r[3] < 100 and r[4:] == [900, 1400]


# ── a fala ───────────────────────────────────────────────────────────────────────────────────────
USINAS = [{"id": "1", "nome": "Campo Belo 1", "outros": ["ABC100"]}, {"id": "2", "nome": "Campo Belo 2", "outros": ["ABC200", "CAMPO BELO II - PA"]},
          {"id": "3", "nome": "Serra Dourada", "outros": ["SDR100"]}, {"id": "4", "nome": "Vale Verde 3", "outros": []},
          {"id": "5", "nome": "Lagoa Nova 1", "outros": []}, {"id": "6", "nome": "Lagoa Nova 2", "outros": []},
          {"id": "7", "nome": "Porto Exemplo 2", "outros": []}, {"id": "8", "nome": "Porto Exemplo do Pará 1", "outros": []},
          {"id": "9", "nome": "Sete Colinas 2", "outros": []}, {"id": "10", "nome": "Baixada Verde", "outros": []},
          {"id": "11", "nome": "Ponto Alto 1", "outros": ["PQN100"]}, {"id": "12", "nome": "Bom Retorno", "outros": []}]     # a sigla soa como "PCM"


def _diz(*frases):
    return _node("entender.js", "const U = %s; return %s.map((f) => { const r = M.entender(f, U); return [r.area, r.aba, r.usinas.map((u) => u.id), r.certas]; });"
                 % (json.dumps(USINAS), json.dumps(frases, ensure_ascii=False)))


@pytest.mark.parametrize("frase, area, aba, ids", [
    ("tempo real, campo belo dois", "tempo", "", ["2"]),
    ("Quero ver os trackers da Vale Verde 3", "tempo", "trackers", ["4"]),
    ("rondas da serra dourada", "rondas", "", ["3"]),
    ("ocorrências normalizadas", "ocorrencias", "normalizadas", []),
    ("analisar a usina Lagoa Nova 1", "analise", "", ["5"]),
    ("criar OS do tracker sete em vale verde três", "os", "os", ["4"]),
    ("minhas OS", "os", "hist", []),
    ("nova OS", "os", "os", []),                                    # e não a Lagoa Nova
    ("nova solicitação na serra dourada", "os", "solic", ["3"]),
    ("nova ordem de serviço em lagoa nova dois", "os", "os", ["6"]),
    ("OS nova", "os", "os", []),
    ("abrir OS nova na serra dourada", "os", "os", ["3"]),
    ("solicitação nova", "os", "solic", []),
    ("criar uma OS nova para porto exemplo dois", "os", "os", ["7"]),    # o "para" não é o do Pará
    ("rondas em porto exemplo do Pará um", "rondas", "", ["8"]),
    ("rondas em porto exemplo do para 1", "rondas", "", ["8"]),          # como o reconhecimento às vezes escreve
    ("OS serra dourada", "os", "", ["3"]),                          # sem outra opção na frase, o "os" não é artigo
    ("os inversores da serra dourada", "tempo", "inversores", ["3"]),
    ("abrir os inversores da serra dourada", "tempo", "inversores", ["3"]),
    ("abrir os inversor da serra dourada", "tempo", "inversores", ["3"]),
    ("lagoa nova um, os trackers", "tempo", "trackers", ["5"]),          # o "nova" é do nome
    ("os alertas da serra dourada", "", "", ["3"]),
    ("quero ver os dados da lagoa nova dois", "", "", ["6"]),
    ("abrir OS serra dourada", "os", "os", ["3"]),
    ("criar uma OS de tracker em serra dourada", "os", "os", ["3"]),
    ("histórico de OS da serra dourada", "os", "hist", ["3"]),
    ("OS 23100", "os", "", []),
    ("abrir OS inversor 3 da serra dourada", "os", "os", ["3"]),
    ("minhas OS abertas na serra dourada", "os", "hist", ["3"]),
    ("as OS atrasadas da serra dourada", "os", "hist", ["3"]),
    ("OS concluídas", "os", "hist", []),
    ("OS pendentes", "os", "hist", []),
    ("quais OS estão abertas", "os", "hist", []),
    ("OS executadas hoje", "os", "hist", []),
    ("OS criadas", "os", "hist", []),
    ("OS em atraso", "os", "hist", []),
    ("OS que eu criei", "os", "hist", []),
    ("OS sete colinas 2", "os", "", ["9"]),                              # nome que começa por número
    ("OS corretiva na serra dourada", "os", "", ["3"]),
    ("OS Baixada Verde", "os", "", ["10"]),                              # "Baixada" não é "atrasada"
    ("criar OS do tracker sete", "os", "os", []),                        # o 7 não é a Sete Colinas
    ("rondas da Serradourada", "rondas", "", ["3"]),                     # a fala junta o nome
    ("tempo real Valeverde três", "tempo", "", ["4"]),
    ("tempo real Bomretorno", "tempo", "", ["12"]),
    ("ocorrências em campo", "ocorrencias", "", []),                     # palavra do pedido que também é de um nome: sozinha, não é a usina
    ("inversor um ponto três", "tempo", "inversores", []),
    ("inversor um ponto três da ponto alto", "tempo", "inversores", ["11"]),
    ("solicitação pro PCM", "os", "solic", []),
    ("rondas da PCM 100", "rondas", "", ["11"]),                         # com o número da sigla, é a usina
    ("criar OS no portão", "os", "os", []),                              # uma palavra parecida não sugere a Porto Exemplo
    ("rondas pro início", "rondas", "", []),
    ("bom dia, quero ver as rondas", "rondas", "", []),
    ("curva da serra dourada", "tempo", "", ["3"]),
    ("irradiância da serra dourada", "tempo", "etm", ["3"]),
    ("P50 da serra dourada", "analise", "", ["3"]),
    ("a b c 100", "", "", ["1"]),
])
def test_a_frase_vira_a_opcao_e_a_usina(frase, area, aba, ids):
    a, b, us, certas = _diz(frase)[0]
    assert (a, b, us) == (area, aba, ids)
    assert certas or not ids


@pytest.mark.parametrize("frase, fora", [
    ("rondas da Esperantina", "Esperantina"), ("ocorrências em Paranapanema", "Paranapanema"), ("criar OS na Esperantina", "Esperantina"),
    ("na Esperantina, quero ver as rondas", "Esperantina"), ("análise da Água Rasa", "Água Rasa"),
    ("rondas de Campo Velho", "Campo Velho"), ("ocorrências em Xique-Xique", "Xique-Xique"), ("criar OS da Ubá", "Ubá"), ("tempo real Esperantina", "Esperantina"),
    ("rondas dos Coqueiros", "Coqueiros"), ("análise da Pau-d'Alho.", "Pau-d'Alho"), ("todas as rondas da Esperantina", "Esperantina"), ("rondas da Três Rios", "Três Rios"),
    # o que se diz depois de "da" e "em" sem ser usina, e o serviço da OS
    ("rondas da semana", ""), ("ocorrências do COS", ""), ("ocorrências em andamento", ""), ("análise de novembro", ""), ("criar OS de poda", ""),
    ("tempo real de todas as usinas", ""), ("rondas da serra dourada", ""), ("inversores parados", ""), ("quero ver as rondas", ""),
    # e o que nenhuma lista prevê: só o nome próprio, que chega com maiúscula, é lugar
    ("rondas do pessoal", ""), ("ocorrências da madrugada", ""), ("criar OS no medidor", ""), ("tempo real da frota", ""), ("solicitação pra Engenharia", ""), ("Mostra as rondas", ""), ("mostra as Ocorrências de hoje", ""), ("quero ver o Tempo Real", ""), ("criar OS para trocar o conector", ""), ("criar OS no QGBT", ""),
    ("rondas da Usina Campo Belo Dois", "")])
def test_a_usina_que_a_lista_nao_tem_e_dita_e_nao_vira_a_que_estava_em_foco(frase, fora):
    assert _node("entender.js", "return M.entender(%s, %s).fora;" % (json.dumps(frase, ensure_ascii=False), json.dumps(USINAS))) == fora


def test_sem_o_numero_a_tela_pergunta_qual_e_um_nome_pela_metade_so_se_sugere():
    grupo, metade, nada, pedido = _diz("campo belo", "lagoa", "bom dia", "OS nova exemplo")
    assert grupo[2] == ["1", "2"] and grupo[3] is True               # "Qual Campo Belo?"
    assert metade[2] == ["5", "6"] and metade[3] is False            # nunca vai sozinha
    assert nada[2] == []
    assert pedido == ["os", "os", ["7"], False]                      # o "nova" do pedido não puxa as que têm Nova no nome


def test_o_numero_que_nenhuma_usina_tem_nao_leva_a_outra():
    grupo, uma = _diz("campo belo sete", "vale verde sete")
    assert grupo[2] == ["1", "2"]                                    # a tela pergunta qual das duas
    assert uma[2] == ["4"] and uma[3] is False                       # a única parecida só se sugere


@pytest.mark.parametrize("frase, ids, certa", [
    ("criar OS na Santa Rita", ["1"], False),                        # a lista só tem a Santa Rosa: sugere, e nunca abre sozinha
    ("criar OS na Santarosa", ["1"], True), ("rondas da Riomansinho do Sul", ["3"], True), ("rondas da Riomansinho 5", ["2"], True),
    ("rondas da Boavista do Prado 2", ["5"], True),                  # e não a Prado, que tem o nome mais curto
    ("rondas do Altodolago", ["9"], True),
    ("tempo real Pedra Azulada", ["6"], True), ("tempo real Pedra Azulada B", ["7"], True),
    ("rondas da Monte Clarinho", ["8"], True),                       # a que a fala partiu
    ("rondas da CanoasI", ["10", "11"], True),                       # colado ao número romano, o nome não diz qual das duas: a tela pergunta
    ("rondas da Prado Um", ["4"], True),                             # o número por extenso não é nome que sobra
    ("rondas da Prado do Oeste", ["4"], False)])                     # sobrou um nome próprio: só sugere
def test_nome_junto_partido_ou_parecido_nunca_abre_outra_usina(frase, ids, certa):
    lista = [{"id": str(i + 1), "nome": n, "outros": []} for i, n in enumerate((
        "Santa Rosa", "Rio Mansinho 5", "Rio Mansinho do Sul", "Prado 1", "Boa Vista do Prado 2", "Pedra Azulada", "Pedra Azulada B", "Monteclarinho", "Alto do Lago", "Canoas I", "Canoas II"))]
    r = _node("entender.js", "const r = M.entender(%s, %s); return [r.usinas.map((u) => u.id), r.certas, r.fora];" % (json.dumps(frase, ensure_ascii=False), json.dumps(lista)))
    assert r == [ids, certa, ""]


def test_a_fala_erra_a_grafia_e_a_usina_e_a_mesma():
    assert [x[2] for x in _diz("serra doirada", "campo bello 2", "vale verdi três")] == [["3"], ["2"], ["4"]]


# ── os gráficos ──────────────────────────────────────────────────────────────────────────────────
def test_o_eixo_sai_em_numeros_redondos_e_cabe_o_maximo():
    r = _node("grafico.js", """return [M.degraus(9.4), M.degraus(1130), M.degraus(52, -48), M.degraus(0)];""")
    for t, maximo in zip(r, (9.4, 1130, 52, 0)):
        assert t[-1] >= maximo and 2 <= len(t) <= 6 and 0 in t
    assert r[2][0] <= -48


def test_o_rotulo_do_eixo_nunca_diz_outro_numero():
    """O rótulo tem uma casa: no passo de 0,25 o eixo dizia 0,3 e 0,8 onde a linha estava em 0,25 e 0,75."""
    r = _node("grafico.js", """return Array.from({length: 400}, (_, i) => M.degraus((i + 1) / 40)).concat([M.degraus(90)]);""")
    assert all(abs(v * 10 - round(v * 10)) < 1e-6 for t in r for v in t)
    assert all(len(t) <= 7 for t in r) and r[-1] == [0, 25, 50, 75, 100]


def test_o_furo_da_leitura_interrompe_a_linha():
    r = _node("grafico.js", """const id = (v) => v; return [M.traco([1, 2, 3, 4, 5], [1, 2, null, 4, 5], id, id), M.traco([1, 2, 3], [null, 7, null], id, id)];""")
    assert r[0].count("M") == 2 and "3.0" not in r[0].split("M")[2].split(" ")[0]
    assert r[1] == "M2.0 7.0h.1"                                     # a leitura sozinha entre dois furos aparece


def test_o_toque_acha_a_leitura_mais_perto_e_pula_o_furo():
    r = _node("grafico.js", """const s = [{y: [1, null, 3]}]; return [M.maisPerto([10, 20, 30], s, 21), M.maisPerto([10, 20, 30], s, 14), M.maisPerto([10], [{y: [null]}], 10)];""")
    assert r == [2, 0, -1]


# ── a análise das usinas ─────────────────────────────────────────────────────────────────────────
MES = """const u = (x) => Object.assign({at: null, pr: null, meta: 80, prod: null, prod_pr: null, ipoa: 0, p50: 0, mwp: 10, dias: null, motivo: null, disp: null, oculta: null, uid: null}, x);
const D = {mes: "12/2026", lido: "10:41:07", periodo_disp: ["2026-12-01", "2026-12-27"], mes_pedido: "2026-12", usinas: [
  u({u: "Campo Belo 2", at: 88.1, pr: 74, meta: 80.5, prod: 1712.4, prod_pr: 1650.2, ipoa: 148.7, p50: 1943.7, mwp: 15, dias: 26, disp: 96.8, uid: "901"}),
  u({u: "Serra Dourada", at: 91.3, prod: 1284, prod_pr: 1284, ipoa: 25.9, p50: 1406.4, mwp: 12, dias: 26, disp: 100, motivo: "PR anômalo (POA subestimada)", pr_anom: {rotulo: "POA baixa"}, uid: "902"}),
  u({u: "Rio Manso 4", at: 96.2, pr: 79.8, prod: 1105, prod_pr: 1105, ipoa: 153.9, p50: 1148.6, mwp: 9, oculta: {quem: "x"}, uid: "904"}),
  u({u: "Vale Verde 3", meta: 78, p50: 962, mwp: 7.5, motivo: "geração não encontrada nas fontes do mês"})]};
"""


def test_o_total_da_analise_soma_so_quem_tem_os_dois_lados_da_conta():
    r = _node("analise.js", MES + "const c = M.carteira(D.usinas); return [c.at, c.pr, c.meta, c.disp].map((v) => +v.toFixed(2)).concat(Object.values(M.carteira([D.usinas[3]])));")
    assert r == [89.44, 73.98, 80.5, 98.22, None, None, None, None]        # a oculta, o PR anômalo e a sem dado ficam fora da razão delas


def test_a_lista_da_analise_poe_a_pior_antes_e_diz_por_que_ha_um_traco():
    r = _node("analise.js", MES + "return M.ordem(D.usinas).map((x) => [x.u, M.motivo(x), M.tons(x)]);")
    assert r == [["Campo Belo 2", "", {"ger": "alerta", "pr": "alerta", "disp": "alerta"}],
                 ["Serra Dourada", "PR: POA baixa", {"ger": "alerta", "pr": "", "disp": "ok"}],
                 ["Vale Verde 3", "geração não encontrada nas fontes do mês", {"ger": "", "pr": "", "disp": ""}]]


def test_a_usina_escondida_da_analise_so_aparece_quando_e_a_unica():
    r = _node("analise.js", MES + "return [M.visiveis(D.usinas), M.ordem(M.visiveis([D.usinas[2]])), M.visiveis([])].map((l) => l.map((x) => x.u));")
    assert r == [["Campo Belo 2", "Serra Dourada", "Vale Verde 3"], ["Rio Manso 4"], []]


def test_a_disponibilidade_sem_dia_fechado_nao_vira_cem_por_cento():
    r = _node("analise.js", MES + """const dia1 = M.preparar(Object.assign({}, D, {periodo_disp: ["2026-12-01", "2026-12-01"]})), velho = M.preparar(Object.assign({}, D, {periodo_disp: null}));
      return [M.preparar(D).disp, dia1.disp, dia1.todas[1].disp, velho.disp, M.preparar(D).lido, M.preparar(Object.assign({}, D, {mes: "11/2026"})).virou, M.preparar(D).virou];""")
    assert r == ["", "dia1", None, "mes", "10:41", True, False]


def test_o_que_tirou_geracao_cabe_na_linha():
    r = _node("analise.js", """return [M.oQue({t: "Inversor parado", eq: ["Inversor 1.1", "Inversor 1.2", "Inversor 2.1", "Inversor 2.2"]}), M.oQue({t: "Inversor parado", eq: ["Inversor 3.1"]}),
      M.oQue({t: "Tracker parado", eq: ["TRK 07", "TRK 11", "TRK 07"]}), M.oQue({t: "Rede", eq: [], s: "2 ocorrências, 6,5 h · 12,40 MWh no mês"}),
      M.completa("Usina D'Oeste 1", "2026-11")];""")
    assert r[:4] == ["Inversores 1.1, 1.2, 2.1 e mais 1", "Inversor 3.1", "TRK 07 e TRK 11", "2 ocorrências, 6,5 h"]
    assert r[4] == "?p=%2Fpainel%2Fanalise-das-usinas%3Fusina%3DUsina%2520D%2527Oeste%25201%26mes%3D2026-11"


# ── o que só o CSS faz ───────────────────────────────────────────────────────────────────────────────────────────────
def test_o_css_da_folha_que_fecha_e_da_tela_que_entra():
    """Duas falhas que só aparecem no celular: o segundo toque de quem fecha a folha caía no "Criar OS" ou no Menu atrás dela, e a tela
    que entra pela direita alargava a página e tirava a barra de baixo do lugar."""
    css = (PASTA / "pocket.css").read_text(encoding="utf-8")
    assert ".np-fechou :is(.topo,.np-palco,.np-inicio){pointer-events:none}" in css and "main.conteudo{overflow-x:clip}" in css


def test_os_avisos_da_sala_nao_cobrem_o_pocket_no_celular():
    """A pilha de avisos do tempo real (só o setor Performance a recebe) ocupava 40% da tela de 375 px, por cima da barra de baixo, do
    Falar e do botão verde. No computador ela segue: a regra só vale até 820 px, e depois do nexus.css, que a desenha."""
    css = (PASTA / "pocket.css").read_text(encoding="utf-8")
    celular = css.split("@media (max-width:820px){", 1)[1].split("\n}", 1)[0]
    assert ".tr-pilha{display:none}" in celular and css.count(".tr-pilha") == 1
    raiz = PASTA.parents[1]
    assert ".tr-pilha{position:fixed" in (raiz / "static" / "nexus.css").read_text(encoding="utf-8")
    pagina = (raiz / "torres" / "oscreator" / "templates" / "oscreator" / "pocket.html").read_text(encoding="utf-8")
    assert "pocket/pocket.css" in pagina.split("{% block cabeca %}", 1)[1].split("{% endblock %}", 1)[0]
    base = (raiz / "templates" / "base.html").read_text(encoding="utf-8")
    assert base.index("nexus.css") < base.index("{% block cabeca %}")
