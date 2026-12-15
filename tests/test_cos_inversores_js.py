"""O detalhe de um inversor na janela do Monitoramento (static/cos/inversores.js, 13/11/2026), as contas no node.

O dono: clicar num inversor e ver o gráfico dele "junto com o gráfico das strings dele, individual ou em grupo (por
exemplo por MPPT)". A regra das entradas é a da Ronda COS (entradas-do-inversor.ts), portada: a tela só afirma o MPPT que
o coletor declarou. A string não tem série gravada: o registro é da janela aberta, um ponto a cada 20 s, com buraco onde
não houve leitura. Ids fictícios (EXA01): o repositório é público."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "cos" / "inversores.js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")


def rodar(corpo, *args):
    """Roda `corpo` no node com `N` = as contas do inversores.js e devolve o JSON que ele imprimir."""
    script = "require(process.argv[1]); const N = globalThis.NexusCosInversores; const A = process.argv.slice(2);\n" + corpo
    r = subprocess.run(["node", "-e", script, str(JS), *args], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def s(indice, corrente, mppt=None, **mais):
    return {"indice": indice, "mppt": mppt, "corrente": corrente, "sem_corrente": corrente is not None and corrente <= 0.05, **mais}


def mppt(indice, strings=(), tensao=650.0, corrente=10.0):
    return {"indice": indice, "nome": f"MPPT{indice}", "tensao": tensao, "corrente": corrente, "potencia": tensao * corrente / 1000,
            "corrente_strings": None, "discorda_das_strings": False, "strings": list(strings)}


# os formatos que chegam (os da Ronda COS): só strings (Huawei, SmartLogger), MPPT com strings (Sungrow SG75CX), só MPPT
# (SG125HV antigo) e nenhum dos dois (SG125HV do pacote novo); e as soltas ao lado de MPPT
HUAWEI = {"id": "EXA01:1", "mppts": [], "strings_sem_mppt": [s(1, 8.1), s(2, 0.0), s(3, None)]}
SUNGROW = {"id": "EXA02:1", "mppts": [mppt(1, [s(1, 9.0, 1), s(2, 0.0, 1)]), mppt(2, [s(3, 8.8, 2), s(4, 8.7, 2)])], "strings_sem_mppt": []}
SO_MPPT = {"id": "EXA03:1", "mppts": [mppt(1, tensao=700, corrente=50.0), mppt(2, tensao=702, corrente=49.0)], "strings_sem_mppt": []}
NADA = {"id": "EXA04:1", "mppts": [], "strings_sem_mppt": []}
MISTO = {"id": "EXA05:1", "mppts": [mppt(1, [s(1, 7.0, 1)])], "strings_sem_mppt": [s(5, 6.0), s(6, 6.1)]}


def vista(inv):
    return rodar("process.stdout.write(JSON.stringify(N.vistaDasEntradas(JSON.parse(A[0]))));", json.dumps(inv))


def entradas(inv):
    return rodar("process.stdout.write(JSON.stringify(N.entradasDoInversor(JSON.parse(A[0]))));", json.dumps(inv))


def test_a_vista_das_entradas_nos_quatro_formatos():
    v = vista(HUAWEI)
    assert v["titulo"] == "Strings (3)" and v["mppts"] == [] and not v["vazio"]
    assert v["rotuloSoltas"].startswith("O coletor não informa MPPT neste inversor")
    assert "não informa MPPT — por isso não há tensão na lista" in v["notaTensao"]
    assert v["teto"] == 8.1
    v = vista(SUNGROW)
    assert v["titulo"] == "MPPT e strings (2 MPPT · 4 strings)" and v["rotuloSoltas"] is None
    assert v["notaTensao"].endswith("a tensão mostrada é a do MPPT a que ela pertence.")
    v = vista(SO_MPPT)
    assert v["titulo"] == "MPPT (2)" and v["notaTensao"] is None and not v["temStrings"]
    v = vista(NADA)
    assert v["titulo"] == "MPPT e strings" and v["vazio"]
    v = vista(MISTO)
    assert v["titulo"] == "MPPT e strings (1 MPPT · 3 strings)" and v["rotuloSoltas"] == "Strings sem MPPT declarado (2)"


def test_o_nome_do_grupo_das_soltas_vale_para_cada_uma():
    # a string que declara um MPPT que a lista não traz não é "sem MPPT declarado"
    inv = {"id": "EXA06:1", "mppts": [mppt(1, [s(1, 7.0, 1)])], "strings_sem_mppt": [s(5, 6.0, 3)]}
    assert vista(inv)["rotuloSoltas"] == "Strings fora dos MPPT listados (1)"
    assert vista({"id": "EXA06:2", "mppts": [], "strings_sem_mppt": [s(1, 6.0, 3)]})["rotuloSoltas"].startswith("O coletor não lista MPPT")


def test_o_nome_da_string_e_o_do_coletor_so_quando_veio():
    assert rodar("process.stdout.write(JSON.stringify([N.nomeDaString({indice: 7}), N.nomeDaString({indice: 7, nome: ' PV7 '}),"
                 "N.nomeDaString({indice: 2, nome: ''})]));") == ["String7", "PV7", "String2"]


def test_as_series_nunca_inventam_mppt():
    e = entradas(HUAWEI)                                  # SmartLogger: strings sem MPPT, sem o "Por MPPT"
    assert e["tipo"] == "strings" and not e["porMppt"]
    assert [g["mppt"] for g in e["grupos"]] == [False] and e["grupos"][0]["nome"] == "Strings sem MPPT declarado"
    assert [x["chave"] for x in e["lista"]] == ["s1", "s2", "s3"] and e["lista"][2]["valor"] is None
    e = entradas(SUNGROW)                                 # MPPT declarado com strings: um grupo por MPPT
    assert e["porMppt"] and [(g["nome"], len(g["itens"])) for g in e["grupos"]] == [("MPPT1", 2), ("MPPT2", 2)]
    assert [x["grupo"] for x in e["lista"]] == ["m1", "m1", "m2", "m2"]
    e = entradas(MISTO)                                   # as soltas ao lado do MPPT ficam num grupo que se diz como tal
    assert [(g["chave"], g["mppt"]) for g in e["grupos"]] == [("m1", True), ("soltas", False)]
    e = entradas(SO_MPPT)                                 # sem string: a série é o MPPT, e não há o que agrupar
    assert e["tipo"] == "mppts" and not e["porMppt"] and [x["valor"] for x in e["lista"]] == [50.0, 49.0]
    assert entradas(NADA) == {"tipo": "nada", "lista": [], "grupos": [], "porMppt": False}
    # índice repetido (payload torto) não cola duas séries numa só
    dup = {"id": "EXA07:1", "mppts": [], "strings_sem_mppt": [s(1, 5.0), s(1, 6.0)]}
    assert [x["chave"] for x in entradas(dup)["lista"]] == ["s1", "s1~2"]


# 13/11/2026 10:00 em São Paulo (UTC−3)
T0 = 1794574800000


def test_a_ponta_das_entradas_anda_a_cada_leitura_de_3_s():
    # 13/11/2026, o dono no ar: "as strings não mostram o gráfico do dia, apenas somente depois de 50 segundos
    # praticamente. Eu preciso do gráfico do dia em tempo real". A 1ª versão anotava um ponto a cada 20 s; agora cada
    # leitura de 3 s entra, como a ponta da curva. Valor que repete não empilha ponto: o último anda até agora.
    r = rodar("""
    const t0 = +A[0], k = "EXA01:1|s1";
    Date.now = () => t0 + 20000;                    // o relógio parado em 13/11, 10:00:20 (nada de bomba-relógio)
    N.limparPontaEnt();
    N.anotarPontaEnt(k, 8.1, t0);
    N.anotarPontaEnt(k, 8.2, t0 + 3000);            // 3 s depois: já é ponto
    N.anotarPontaEnt(k, 8.2, t0 + 6000);
    N.anotarPontaEnt(k, 8.2, t0 + 9000);            // repetiu: o último anda, sem ponto novo
    N.anotarPontaEnt(k, 8.3, t0 + 12000);
    const antes = N.pontaEnt(k).map((p) => [Math.round(p[0] * 60), p[1]]);
    N.anotarPontaEnt(k, 8.4, t0 + 15 * 3600000);    // 01:00 do dia seguinte: a de ontem sai
    Date.now = () => t0 + 15 * 3600000 + 1000;
    const depois = N.pontaEnt(k).length;
    Date.now = () => t0 + 20000;
    N.limparPontaEnt();
    for (let n = 0; n <= N.PONTA_MAX; n++) { N.anotarPontaEnt(k, n, t0 + n * 3000); }
    process.stdout.write(JSON.stringify({antes, depois, cheio: N.pontaEnt(k).length, outra: N.pontaEnt("EXA01:1|s2")}));
    """, str(T0))
    assert r["antes"] == [[36000, 8.1], [36003, 8.2], [36009, 8.2], [36012, 8.3]]      # em segundos do dia: 10:00:00...
    assert r["cheio"] == 400 and r["outra"] == []
    assert r["depois"] == 1                                                            # no dia seguinte, só o ponto dele


def test_as_marcas_do_eixo_de_um_trecho():
    assert rodar("process.stdout.write(JSON.stringify([N.marcasDoEixo(600, 610), N.marcasDoEixo(601.5, 700), N.marcasDoEixo(600, 600.2)]));") == [
        [600, 602, 604, 606, 608, 610], [630, 660, 690], [600]]


def test_os_pedidos_sao_os_tres_caminhos_do_repasse_do_nexus():
    # as strings de AGORA vêm na resposta de 3 s do monitoramento; desde 13/11/2026 o histórico do dia vem do terceiro
    # caminho (`scada/entradas/<logger>/<modbus>?dia=`), e a curva leva o `?dia=`. Nada além do que o servidor repassa
    texto = JS.read_text(encoding="utf-8")
    # desde 25/11/2026, também os inversores do SunOP (`/sunop/monitoramento`), na janela e no laço de 20 s, e desde
    # 30/11/2026 os do SolarEdge (`/solaredge/monitoramento`, a RenoGrid), no laço de 30 s; a janela pede o caminho da
    # fonte da usina (`caminhoDoVivo`)
    assert set(re.findall(r'pedir\("([^"]+)"', texto)) == {"/scada/monitoramento?entradas=separadas", "/scada/curva/",
                                                          "/scada/entradas/", "/sunop/monitoramento", "/solaredge/monitoramento"}
    assert 'pedir(caminhoDoVivo(art._portal))' in texto
    # o refresh do login, o pedido direto, o pela porta e, desde 26/11/2026, o do nome de campo (que escreve)
    assert "fetch(" in texto and texto.count("fetch(") == 4


def test_fechar_fecha_mesmo_com_o_inversor_aberto():
    # 13/11/2026, o dono: "o botão de fechar a tela de graficos nao ta funcionando". O `fechar()` zerava o detalhe ANTES
    # de limpar os gráficos; a limpeza chama o `aoMarcar` da curva do inversor, que lia `det.f` (já nulo): TypeError, e o
    # `dlg.close()` nunca chegava. Agora a limpeza vem antes, o fechamento fica num `finally`, e nenhum `aoMarcar` lê o
    # `det` global.
    texto = JS.read_text(encoding="utf-8")
    corpo = texto[texto.index("function fechar() {"):]
    corpo = corpo[: corpo.index("\n  }\n")]
    assert corpo.index("limparTodos()") < corpo.index("sairDoDetalhe()")
    assert corpo.index("finally") < corpo.index("dlg.close()")
    for trecho in texto.split("aoMarcar: function")[1:]:
        assert "det.f" not in trecho[: trecho.find("}") + 400].split("aoMarcar")[0][:400]


# --- o dia e o histórico das entradas (13/11/2026) ----------------------------------------------------------------------
# O dono: "como faço pra ver os gráficos de ontem ? precisamos armazenar por pelo menos 40 dias". A resposta é o contrato
# EntradasDoDia da Ronda COS (scada.entradas.ts): as correntes em centésimos de A, um ponto por balde de 5 min.

def historico(**mudar):
    r = {"usina_id": "EXA01", "modbus_id": 2, "dia": "2026-11-12", "hoje": "2026-11-13", "passo_min": 5,
         "primeiro_dia": "2026-11-10", "gravacao_desde": "2026-11-09", "unidades": {"s": "cA", "mv": "dV", "ma": "cA"},
         "strings": [{"indice": 1, "mppt": 1}, {"indice": 2, "mppt": 1}, {"indice": 3, "mppt": None}],
         "mppts": [{"indice": 1}],
         # 10:00, 10:05 e 10:20 de São Paulo (13:00Z...): entre 10:05 e 10:20 não houve balde
         "pontos": [{"em": "2026-11-12T13:00:00.000Z", "s": [812, 0, None], "mv": [6896], "ma": [812]},
                    {"em": "2026-11-12T13:05:00.000Z", "s": [820, 0, 455], "mv": [6900], "ma": [820]},
                    {"em": "2026-11-12T13:20:00.000Z", "s": [830, 5, 460], "mv": [6910], "ma": [835]}]}
    r.update(mudar)
    return r


def do_historico(r):
    return rodar("process.stdout.write(JSON.stringify(N.entradasDoHistorico(JSON.parse(A[0]))));", json.dumps(r))


def test_o_historico_vira_as_series_com_as_chaves_do_ao_vivo_e_buraco_onde_faltou_balde():
    h = do_historico(historico())
    # a mesma regra das entradas de agora: MPPT declarado com string, e a solta num grupo que se diz como tal
    assert h["ent"]["tipo"] == "strings" and h["ent"]["porMppt"]
    assert [(g["chave"], [x["chave"] for x in g["itens"]]) for g in h["ent"]["grupos"]] == [("m1", ["s1", "s2"]), ("soltas", ["s3"])]
    assert h["pontos"] == 3 and h["dia"] == "2026-11-12" and h["primeiroDia"] == "2026-11-10"
    s1 = h["series"]["s1"]
    assert [p[1] for p in s1] == [8.12, 8.2, None, 8.3]               # em A; o null no meio é o buraco de 10:05 a 10:20
    assert [round(p[0], 2) for p in s1] == [600, 605, 612.5, 620]
    assert [p[1] for p in h["series"]["s3"]] == [None, 4.55, None, 4.6]


def test_o_historico_do_so_mppt_e_do_que_nao_le_nada():
    so_mppt = do_historico(historico(strings=[], mppts=[{"indice": 1}, {"indice": 2}],
                                     pontos=[{"em": "2026-11-12T13:00:00.000Z", "s": [], "mv": [7001, 7020], "ma": [8050, None]}]))
    assert so_mppt["ent"]["tipo"] == "mppts" and not so_mppt["ent"]["porMppt"]
    assert so_mppt["series"] == {"m1": [[600, 80.5]], "m2": [[600, None]]}
    nada = do_historico(historico(strings=[], mppts=[], pontos=[]))
    assert nada["ent"]["tipo"] == "nada" and nada["series"] == {} and nada["pontos"] == 0


def test_a_ponta_ao_vivo_entra_depois_do_ultimo_balde_gravado():
    r = rodar("""
    const base = [[600, 8.1], [605, 8.2], [610, null]];
    process.stdout.write(JSON.stringify([
      N.comPontaAoVivo(base, [[604, 9], [606, 8.3], [606.5, 8.4]]),     // só o que vem depois de 10:05
      N.comPontaAoVivo(base, [[640, 8.5]]),                             // a janela abriu às 10:40: buraco no meio
      N.comPontaAoVivo(base, []),
    ]));""")
    assert r[0] == [[600, 8.1], [605, 8.2], [610, None], [606, 8.3], [606.5, 8.4]]
    assert r[1] == [[600, 8.1], [605, 8.2], [610, None], [622.5, None], [640, 8.5]]
    assert r[2] == [[600, 8.1], [605, 8.2], [610, None]]


def test_o_aviso_diz_desde_quando_ha_historico():
    def aviso(hist, hoje=False, dia="2026-11-08", falhou=False, ponta=False):
        return rodar("process.stdout.write(JSON.stringify(N.avisoDoHistorico(JSON.parse(A[0]), A[1] === '1', A[2], A[3] === '1', A[4] === '1')));",
                     json.dumps(hist), "1" if hoje else "0", dia, "1" if falhou else "0", "1" if ponta else "0")
    vazio = lambda **m: {"pontos": 0, "dia": m.get("dia", "2026-11-08"), "primeiroDia": m.get("primeiro"), "desde": m.get("desde")}
    assert aviso(None) == "Lendo o histórico das strings do dia…"
    assert aviso(None, falhou=True).startswith("Não deu para ler o histórico das strings agora")
    assert aviso({"pontos": 5}) == ""
    # o dia de antes de a gravação começar: a frase do coordenador, com a data
    assert aviso(vazio(primeiro="2026-11-10", desde="2026-11-09")) == "O histórico das strings começou em 10/11."
    assert aviso(vazio()) == "O histórico das strings ainda não começou a ser gravado."
    assert aviso(vazio(dia="2026-11-12", desde="2026-11-09")).startswith("O coletor deste inversor não mandou string nem MPPT desde 09/11")
    assert aviso(vazio(dia="2026-11-12", primeiro="2026-11-10", desde="2026-11-09")).startswith("Nenhuma leitura de string gravada neste dia")
    assert aviso(vazio(dia="2026-11-13", primeiro="2026-11-13"), hoje=True, dia="", ponta=True).endswith(
        "Aparece a leitura ao vivo desde a abertura da janela.")


def test_o_dia_de_sao_paulo_ontem_e_o_limite_de_40_dias():
    r = rodar("""process.stdout.write(JSON.stringify([
      N.diaTexto(Date.UTC(2026, 10, 14, 2, 30)),       // 23:30 de 13/11 em São Paulo
      N.diaTexto(Date.UTC(2026, 10, 14, 3, 0)),        // 00:00 de 14/11
      N.diaMenos("2026-11-13", 1), N.diaMenos("2026-03-01", 1), N.diaMenos("2026-11-13", N.DIAS_ATRAS),
      N.diaCurto("2026-11-09")]));""")
    assert r == ["2026-11-13", "2026-11-14", "2026-11-12", "2026-02-28", "2026-10-04", "09/11"]


# --- as cores das strings (13/11/2026) ----------------------------------------------------------------------------------
# O dono, no modo Todas: "eu preciso que todas as strings apareçam com uma cor destacada, aí só estou podendo selecionar
# 4". Toda string tem a cor do índice dela (24 tons, nos dois temas), e o chip destaca, sem teto.

CSS = JS.with_name("inversores.css")


def test_a_cor_e_a_do_indice_da_string_em_todo_modo():
    r = rodar("""process.stdout.write(JSON.stringify([N.corDaEntrada("s1"), N.corDaEntrada("s24"), N.corDaEntrada("s25"),
      N.corDaEntrada("m3"), N.corDaEntrada("s7~2"), N.N_CORES, N.estiloDaCor(7)]));""")
    assert r == [1, 24, 1, 3, 7, 24, "--cor:var(--cos-str-7)"]


def test_a_paleta_tem_24_tons_nos_dois_temas_e_nenhum_teto_de_destaque():
    css = CSS.read_text(encoding="utf-8")
    escuro = css[css.index(":root{"):css.index("}", css.index(":root{"))]
    claro = css[css.index(':root[data-tema="claro"]{'):css.index("}", css.index(':root[data-tema="claro"]{'))]
    for bloco in (escuro, claro):
        cores = re.findall(r"--cos-str-(\d+):(#[0-9a-f]{6});", bloco)
        assert [int(n) for n, _ in cores] == list(range(1, 25))
        assert len({c for _, c in cores}) == 24                       # 24 tons diferentes
    assert escuro != claro
    texto = JS.read_text(encoding="utf-8")
    # as 4 cores de antes e o teto saíram; a cor vai ao SVG só pelo número (`--cor`), nunca um hex no JavaScript
    assert "DESTAQUES" not in texto and "pg-c1" not in texto and "pg-c1" not in css
    assert not re.search(r"#[0-9a-fA-F]{6}\b", texto)
    assert ".pg-s--forte{" in css and ".pg-s--fraca{" in css


# --- o zoom no horário (13/11/2026) ---------------------------------------------------------------------------------
# O dono: "quero poder dar zoom nos graficos, da usina, dos inversores, das strings..". Um trecho só para a janela
# inteira, em minutos do dia (5h = 300, 19h = 1140); null é o dia inteiro. O mínimo é de 10 min.

def zoom(expr):
    return rodar("process.stdout.write(JSON.stringify(" + expr + "));")


def test_o_trecho_fica_no_dia_e_nunca_abaixo_de_10_min():
    assert zoom("[N.ZOOM_MIN, N.DE, N.ATE]") == [10, 300, 1140]
    assert zoom("N.limitarTrecho(660, 600)") == {"de": 600, "ate": 660}            # o arraste da direita para a esquerda
    assert zoom("N.limitarTrecho(600, 603)") == {"de": 596.5, "ate": 606.5}        # 3 min viram 10, em torno do meio
    assert zoom("N.limitarTrecho(250, 400)") == {"de": 300, "ate": 450}            # antes das 5h: encosta no começo
    assert zoom("N.limitarTrecho(1100, 1200)") == {"de": 1040, "ate": 1140}        # depois das 19h: encosta no fim
    assert zoom("N.limitarTrecho(1138, 1139)") == {"de": 1130, "ate": 1140}        # o mínimo também cabe no fim
    assert zoom("N.limitarTrecho(200, 1300)") is None                              # o dia inteiro (ou mais) é sem zoom


def test_aproximar_e_afastar_em_torno_do_ponteiro():
    assert zoom("N.aproximar(null, 0.5, 720)") == {"de": 510, "ate": 930}          # do dia inteiro, metade em torno das 12h
    assert zoom("N.aproximar({de: 600, ate: 720}, 0.5, 630)") == {"de": 615, "ate": 675}   # o 10:30 fica no lugar
    assert zoom("N.aproximar({de: 600, ate: 720}, 0.5)") == {"de": 630, "ate": 690}        # sem ponteiro: o meio
    assert zoom("N.aproximar({de: 600, ate: 612}, 0.5, 606)") == {"de": 601, "ate": 611}   # não passa dos 10 min
    assert zoom("N.aproximar({de: 600, ate: 720}, 2, 660)") == {"de": 540, "ate": 780}     # afastar
    assert zoom("N.aproximar({de: 400, ate: 1000}, 2, 700)") is None                       # afastar até o dia inteiro


def test_deslizar_o_trecho_sem_sair_do_dia_e_sem_mudar_a_largura():
    assert zoom("N.deslizar({de: 600, ate: 660}, 30)") == {"de": 630, "ate": 690}
    assert zoom("N.deslizar({de: 600, ate: 660}, -400)") == {"de": 300, "ate": 360}       # para no começo do dia
    assert zoom("N.deslizar({de: 1000, ate: 1100}, 500)") == {"de": 1040, "ate": 1140}    # para no fim do dia
    assert zoom("N.deslizar(null, 30)") is None


def test_o_trecho_com_agora_acompanha_a_ponta_e_o_do_passado_fica_parado():
    segue = zoom("N.novoTrecho({de: 600, ate: 660}, 650)")
    assert segue == {"de": 600, "ate": 660, "segue": True, "folga": 10}
    assert zoom("N.seguirPonta(" + json.dumps(segue) + ", 655)") == {"de": 605, "ate": 665, "segue": True, "folga": 10}
    assert zoom("N.seguirPonta(" + json.dumps(segue) + ", 1138)") == {"de": 1080, "ate": 1140, "segue": True, "folga": 10}
    parado = zoom("N.novoTrecho({de: 500, ate: 560}, 650)")                       # um trecho de antes de agora
    assert parado["segue"] is False and zoom("N.seguirPonta(" + json.dumps(parado) + ", 700)") == parado
    assert zoom("N.novoTrecho({de: 600, ate: 660}, null)")["segue"] is False      # num dia que passou nada anda
    assert zoom("N.novoTrecho(null, 650)") is None


def test_a_serie_recortada_no_trecho_e_o_eixo_y_do_que_se_ve():
    pts = [[600, 1], [610, 9], [620, 2], [630, 3], [640, 50], [650, 4]]
    assert zoom("N.recortar(" + json.dumps(pts) + ", 615, 632)") == [[610, 9], [620, 2], [630, 3], [640, 50]]   # com os vizinhos
    assert zoom("N.recortar(" + json.dumps(pts) + ", 300, 1140)") == pts                                       # dia inteiro: tudo
    # o eixo Y é o do que se vê: no trecho das 10:21 às 10:29, o pico das 10:40 fica de fora
    assert zoom("N.maximoNoTrecho(" + json.dumps(pts) + ", 621, 629)") == 3
    assert zoom("N.maximoNoTrecho(" + json.dumps(pts) + ", 300, 1140)") == 50
    assert zoom("[N.textoDoTrecho({de: 640, ate: 680}), N.textoDoTrecho(null)]") == ["10:40–11:20", "05:00–19:00"]


def test_os_gestos_do_zoom_nao_tomam_a_roda_nem_leem_o_det():
    texto = JS.read_text(encoding="utf-8")
    corpo = texto[texto.index("function ligarZoom(host) {"):texto.index("var dica = document.getElementById")]
    # a roda sozinha rola a janela; só com Ctrl (ou Cmd, ou a pinça do trackpad) aproxima
    assert "if (!(ev.ctrlKey || ev.metaKey) || !host._g) { return; }" in corpo and "passive: false" in corpo
    assert "det." not in corpo and "det[" not in corpo                          # a lição do PR #25
    assert 'addEventListener("dblclick"' in corpo                                # o duplo clique volta ao dia inteiro


# --- separar as linhas (13/11/2026) ---------------------------------------------------------------------------------
# O dono: "tipo o das strings, todas, ficam todas juntas e não consigo separar qual é qual, por isso o zoom". As strings
# andam em 4 a 5 A e viram um feixe: com zoom, o Y vai do menor ao maior do que se vê; a caixa escolhe também o valor.

def test_o_y_justo_abre_o_feixe_e_nao_comeca_em_0():
    serie = lambda *vs: [[600 + 5 * k, v] for k, v in enumerate(vs)]
    a, b = serie(4.1, 4.3, 4.6), serie(4.4, 4.9, 4.2)
    assert zoom("N.faixaDoTrecho(" + json.dumps([a, b]) + ", 600, 610)") == {"min": 4.1, "max": 4.9}
    assert zoom("N.faixaDoTrecho([[]], 600, 610)") is None
    # o feixe de 4,1 a 4,9 A: o eixo de 4 a 5 A (e não de 0 a 6)
    assert zoom("N.escalaJusta({min: 4.1, max: 4.9}, 4)") == {"min": 4, "max": 5}
    assert zoom("N.escalaJusta({min: 4.5, max: 4.5}, 4)") == {"min": 4.4, "max": 4.6}     # uma linha reta ganha folga
    assert zoom("N.escalaJusta({min: 0.02, max: 812}, 4)") == {"min": 0, "max": 1000}     # nunca abaixo de 0 sem negativo
    assert zoom("N.escalaJusta({min: -2, max: 3}, 4)")["min"] < -2                         # com negativo, desce
    assert zoom("N.escalaJusta(null, 4)") == {"min": 0, "max": 1}


def test_a_caixa_do_arraste_horario_valor_ou_os_dois():
    assert zoom("[N.LIMIAR_Y_PX, N.LIMIAR_X_PX]") == [18, 8]
    # quase só na horizontal (10 px de altura): zoom só de horário, como antes
    assert zoom("N.caixaDoArraste(600, 660, 4.2, 4.6, 120, 10)") == {"trecho": {"de": 600, "ate": 660}, "faixa": None}
    # a caixa: o horário e a faixa de valor (em qualquer ordem)
    assert zoom("N.caixaDoArraste(660, 600, 4.6, 4.2, -120, 40)") == {"trecho": {"de": 600, "ate": 660}, "faixa": {"min": 4.2, "max": 4.6}}
    # quase só na vertical (3 px de largura): só o valor, e o horário fica como está (trecho ausente)
    assert zoom("N.caixaDoArraste(600, 600.1, 4.2, 4.6, 3, 60)") == {"faixa": {"min": 4.2, "max": 4.6}}
    # a faixa mínima: uma caixa achatada não vira uma linha
    f = zoom("N.limitarFaixa(4.5, 4.501)")
    assert (round(f["min"], 4), round(f["max"], 4)) == (4.4755, 4.5255)          # 0,05 A de altura, no mínimo


def test_a_linha_mais_proxima_do_ponteiro_naquele_horario():
    lista = [{"pts": [[600, 4.1], [605, 4.2]], "nome": "String1"}, {"pts": [[600, 4.6], [605, 4.7]], "nome": "String2"},
             {"pts": [[600, None], [605, 4.4]], "nome": "String3"}, {"pts": [], "nome": "String4"}]
    perto = lambda minuto, valor: zoom("N.maisPerto(" + json.dumps(lista) + ", " + str(minuto) + ", " + str(valor) + ")")
    assert perto(605, 4.45) == 2          # às 10:05, o ponteiro em 4,45 A: a String3 (4,4)
    assert perto(600, 4.45) == 1          # às 10:00 a String3 não tem leitura: a String2 (4,6) é a mais perto
    assert perto(600, 3.0) == 0
    assert zoom("N.maisPerto([], 600, 4)") == -1


def test_so_esta_isola_uma_string_e_mostrar_todas_volta():
    lista = [{"chave": "s1"}, {"chave": "s2"}, {"chave": "s3"}]
    assert zoom("N.visiveis(" + json.dumps(lista) + ", 's2')") == [{"chave": "s2"}]
    assert zoom("N.visiveis(" + json.dumps(lista) + ", null)") == lista
    assert zoom("N.visiveis(" + json.dumps(lista) + ", 's9')") == lista                   # a isolada sumiu: todas de novo


def test_o_eixo_cortado_se_diz_e_o_ampliar_e_o_isolar_estao_na_tela():
    texto = JS.read_text(encoding="utf-8")
    assert '"o eixo começa em " + rotuloDoEixo(lo, un)' in texto and '"pg-base" + (lo > 0 ? " pg-base--corte" : "")' in texto
    assert "window.innerHeight * 0.7" in texto and '"Voltar ao tamanho" : "Ampliar"' in texto
    assert 'addEventListener("dblclick", function (ev) { ev.preventDefault(); isolarString(e.chave); })' in texto
    assert '"Mostrar todas"' in texto
    # "Dia inteiro" e o duplo clique no gráfico zeram também a faixa de valor
    assert "function zerarZoom() { faixasY = {}; definirZoom(null); }" in texto
    assert 'host.addEventListener("dblclick", function (ev) { ev.preventDefault(); zerarZoom(); });' in texto


def test_o_link_do_ver_abre_a_usina_so_com_id_de_cartao():
    # 13/11/2026: o "Ver" do aviso de falha do Console embutido traz ?usina=<id do cartão> — só scada-/sunop- abrem.
    r = rodar("console.log(JSON.stringify([N.usinaDoLink('?usina=scada-exa01'), N.usinaDoLink('?x=1&usina=sunop-exa100'),"
              " N.usinaDoLink('?usina=fusion-NE%3D1'), N.usinaDoLink(''), N.usinaDoLink('?usina=scada-exa01%22%3E'),"
              " N.usinaDoLink('?usina=solaredge-cts100')]))")
    assert r == ["scada-exa01", "sunop-exa100", None, None, None, "solaredge-cts100"]


def test_a_ponta_ao_vivo_leva_a_hora_da_leitura_e_nao_a_do_pedido():
    # 13/11/2026, o dono: "Ipixuna 2c, a ultima leitura foi 15:49, mas no grafico está como 16:04". Com o coletor calado, a
    # resposta de 3 s repete a leitura velha; carimbada com a hora do pedido, ela esticava a curva até agora.
    r = rodar("const pedido = Date.parse('2026-11-13T19:04:00Z');"
              "console.log(JSON.stringify(["
              " N.horaDaLeitura({ recebido_em: '2026-11-13T18:49:48.085Z' }, pedido),"
              " N.horaDaLeitura({}, pedido),"
              " N.horaDaLeitura({ recebido_em: 'lixo' }, pedido),"
              " N.horaDaLeitura({ recebido_em: '2026-11-13T19:10:00Z' }, pedido),"
              " pedido]))")
    assert r[0] == 1794595788085      # 15:49:48 de São Paulo, a hora da leitura
    assert r[1] == r[4] and r[2] == r[4]   # sem hora de leitura: a do pedido
    assert r[3] == r[4]               # nunca uma hora adiante do relógio daqui
    texto = JS.read_text(encoding="utf-8")
    assert 'anotarPonta("u:" + pid, mapa[pid].pac_total_kw, horaDaLeitura(' in texto
    # 30/11/2026: o do SolarEdge na hora do balde dele (o `lido_em`), os outros na hora da leitura da usina
    assert 'anotarPonta("i:" + i.id, i.pac, isFinite(doBalde) ? doBalde : lidoEm)' in texto


def test_a_curva_interrompe_onde_ninguem_mediu_em_vez_de_ligar_com_uma_reta():
    # 13/11/2026, o dono: "em alguns casos ela fica sem dados de amostra e só completa com uma linha reta, não acho isso
    # ideal". A gravada de 5 em 5 min com um vão de 30 min ganha um null no meio; a do cartão (15 em 15) não se parte à toa.
    r = rodar("console.log(JSON.stringify(["
              " N.comBuracos([[720, 700], [725, 650], [755, 225], [760, 230]]),"
              " N.comBuracos([[720, 700], [735, 650], [750, 600]]),"
              " N.limiarDeBuraco([[720, 1], [725, 1]]), N.limiarDeBuraco([[720, 1], [735, 1]]), N.limiarDeBuraco([])]))")
    com_vao, de_15, lim5, lim15, lim_vazio = r
    assert com_vao == [[720, 700], [725, 650], [740, None], [755, 225], [760, 230]]
    assert de_15 == [[720, 700], [735, 650], [750, 600]]          # passo de 15: nada a partir
    assert lim5 == 7.5 and lim15 == 22.5 and lim_vazio == 7.5


# --- a seção do relé (refeita 18/11/2026) -------------------------------------------------------------

def test_rele_fase_sem_medicao_e_so_zero_com_outra_fase_em_carga():
    """Céu Azul 1 (18/11/2026): a fase A em 0 com B e C em carga é TC/entrada do relé que não traz a corrente
    (a máxima da fase A nunca passou de 2 A) — "sem medição", não zero medido. Zero nas três (disjuntor aberto),
    corrente baixa de madrugada e leitura ausente NÃO são sem medição."""
    r = rodar("console.log(JSON.stringify([[0, 13.95, 13.59], [0, 0, 0], [0.4, 0, 0.5], [13.6, 13.5, 13.0], [null, 13, 13]]"
              ".map(N.releSemMedicao)))")
    assert r == [[True, False, False], [False, False, False], [False, False, False], [False, False, False], [False, False, False]]


def test_rele_desequilibrio_entre_fases():
    r = rodar("console.log(JSON.stringify([N.releDesequilibrio([13.59, 13.48, 13.01]), N.releDesequilibrio([19.79, 19.75, 19.87]),"
              " N.releDesequilibrio([0, 13.95, 13.59], [true, false, false]), N.releDesequilibrio([0, 0, 0]), N.releDesequilibrio([13, null, 13])]))")
    assert round(r[0], 1) == 2.6   # Céu Azul 2, corrente
    assert round(r[1], 1) == 0.3   # Céu Azul 2, tensão
    assert r[2] is None            # fase sem medição: não se calcula com duas
    assert r[3] is None            # sem corrente
    assert r[4] is None            # leitura ausente


def test_rele_fase_do_codigo_e_disjuntor():
    r = rodar("console.log(JSON.stringify([['67B', '59N', '81', '27A', '86'].map(N.releFaseDoCodigo), [1, 0, null].map(N.releDisjuntor)]))")
    assert r == [["fase B", "neutro", "", "fase A", ""], ["Fechado", "Aberto", "Sem leitura"]]


# --- o SunOP na janela e as barras por inversor (25/11/2026) -------------------------------------------------------------
# O print do dono da aba Athon: "0 de N inversores" nos dez cartões e a janela sem gráfico. E o pedido do cliente: ver as
# usinas em barras, uma por inversor, para enxergar quem gera menos que os vizinhos. Ids fictícios.

def inv(n, pac, veredito="GERANDO", capacidade=None, usina="EXA01"):
    return {"id": f"{usina}:{n}", "modbus_id": n, "nome": f"INV{n:02d}", "pac": pac, "veredito": veredito, "capacidade": capacidade}


def barras(c):
    return rodar("process.stdout.write(JSON.stringify(N.barrasDaUsina(JSON.parse(A[0]))));", json.dumps(c))


def resumo(b, gerando):
    return rodar("process.stdout.write(JSON.stringify(N.resumoDasBarras(JSON.parse(A[0]), A[1] === 'sim')));",
                 json.dumps(b), "sim" if gerando else "nao")


def test_o_sunop_se_reconhece_pelo_cartao_e_pelo_inversor():
    r = rodar("process.stdout.write(JSON.stringify(JSON.parse(A[0]).map(function (x) { return N.ehDoSunop(x); })));", json.dumps([
        {"pid": "sunop-exa100"}, {"fonte": "SUNOP"}, {"id": "SUNOP-EXA100:7"}, {"usina_id": "SUNOP-EXA100"},
        {"pid": "scada-exa01"}, {"id": "EXA01:7"}, None]))
    assert r == [True, True, True, True, False, False, False]


def test_as_barras_na_ordem_da_usina_com_a_mediana_dos_que_geram():
    c = {"situacao": {"chave": "GERANDO"}, "inversores": [inv(1, 200), inv(2, 0, "DESLIGADO"), inv(3, 180), inv(4, 190),
                                                            inv(5, None, "SEM_COMUNICACAO")]}
    b = barras(c)
    assert [x["nome"] for x in b["barras"]] == ["INV01", "INV02", "INV03", "INV04", "INV05"]   # a ordem da usina
    assert [x["tom"] for x in b["barras"]] == ["ok", "fora", "ok", "ok", "sem"]
    assert [x["fracao"] for x in b["barras"]] == [1, 0, 0.9, 0.95, 0]
    # a mediana é só dos que geram (200, 180, 190): 190, e o menor com medida é o desligado
    assert b["medianaKw"] == 190 and b["mediana"] == 0.95 and b["menor"]["nome"] == "INV02" and not b["porNominal"]
    assert resumo(b, True) == "mediana 190 kW · menor: INV02, 0 kW"


def test_com_a_nominal_de_todos_a_barra_e_a_fracao_da_nominal():
    # dois tamanhos na mesma usina: o de 125 kW a 120 kW gera, proporcionalmente, mais que o de 250 a 200
    c = {"situacao": {"chave": "GERANDO"}, "inversores": [inv(1, 200, capacidade=250), inv(2, 120, capacidade=125)]}
    b = barras(c)
    assert b["porNominal"] and [x["pct"] for x in b["barras"]] == [80, 96] and b["barras"][1]["fracao"] == 1
    assert resumo(b, True) == "mediana 88% da nominal · menor: INV01, 80%"
    # um só sem a nominal: volta ao kW, para não misturar as duas réguas
    c["inversores"].append(inv(3, 100))
    b = barras(c)
    assert not b["porNominal"] and [x["pct"] for x in b["barras"]] == [None, None, None] and b["barras"][0]["fracao"] == 1


def test_sem_inversor_ou_de_noite_as_barras_nao_afirmam_nada():
    b = barras({"inversores": []})
    assert b["barras"] == [] and b["mediana"] is None and b["menor"] is None
    assert resumo(b, True) == "sem a leitura dos inversores agora"
    noite = barras({"situacao": {"chave": "STANDBY"}, "inversores": [inv(1, 0, "STANDBY"), inv(2, 0, "STANDBY")]})
    assert noite["mediana"] is None and noite["menor"] is None and noite["gerando"] == 0
    assert resumo(noite, False) == "2 inversores · nenhum gerando agora"


def test_a_vista_guardada_comeca_na_curva_e_lembra_as_barras():
    script = """
      var mem = {}; var arm = { getItem: function (k) { return k in mem ? mem[k] : null; }, setItem: function (k, v) { mem[k] = String(v); } };
      var quebrado = { getItem: function () { throw new Error('bloqueado'); }, setItem: function () { throw new Error('bloqueado'); } };
      var r = [N.vistaGuardada(arm)];
      N.guardarVista(arm, "barras"); r.push(N.vistaGuardada(arm), mem[N.CHAVE_DA_VISTA]);
      N.guardarVista(arm, "qualquer"); r.push(N.vistaGuardada(arm));
      N.guardarVista(quebrado, "barras"); r.push(N.vistaGuardada(quebrado), N.vistaGuardada(null));
      process.stdout.write(JSON.stringify(r));
    """
    assert rodar(script) == ["curva", "barras", "barras", "curva", "curva", "curva"]


def test_a_janela_do_sunop_nao_para_mais_no_aviso_e_nao_pede_o_historico_das_strings():
    texto = JS.read_text(encoding="utf-8")
    assert "A curva de cada inversor nesta janela ainda não está disponível para o SunOP" not in texto
    assert "aberta._sunop) { return; }" not in texto
    corpo = texto[texto.index("function desenharEntradasDoDia(i, hoje, dia) {"):]
    corpo = corpo[: corpo.index("lerHistorico(")]
    assert "if (ehDePortal(i)) {" in corpo and "return;" in corpo         # volta antes de pedir o histórico (SunOP e SolarEdge)


def test_o_historico_do_inversor_so_e_pedido_no_clique_nunca_ao_passar_o_mouse():
    # 14/12/2026, decisão do dono: cada passada do mouse era uma consulta ao banco da Ronda COS. O histórico sai de
    # `desenharEntradasDoDia`, que só roda com o detalhe do inversor aberto.
    texto = JS.read_text(encoding="utf-8")
    assert "preCarregarHist" not in texto
    nomeadas = [(m.start(), m.group(1)) for m in re.finditer(r"function (\w+)\(", texto)]
    donos = []
    for m in re.finditer(r"lerHistorico\(", texto):
        if texto[: m.start()].endswith("function "):
            continue                                                      # a definição
        donos.append([nome for inicio, nome in nomeadas if inicio < m.start()][-1])
    assert donos == ["desenharEntradasDoDia"], donos


# --- o SolarEdge na janela (30/11/2026) --------------------------------------------------------------------------------
# As sete usinas da RenoGrid, lidas do portal SolarEdge pela Ronda COS, nos mesmos campos do SunOP. A janela abria só um
# aviso ("ainda não abrem nesta janela"); o dono, com a Crateús 1 aberta: "não abre".

def test_o_solaredge_se_reconhece_e_e_um_portal_com_nome_proprio():
    r = rodar("process.stdout.write(JSON.stringify(JSON.parse(A[0]).map(function (x) {"
              " return [N.ehDoSolaredge(x), N.ehDoSunop(x), N.ehDePortal(x), x ? N.nomeDoPortal(x) : null]; })));", json.dumps([
        {"pid": "solaredge-cts100"}, {"fonte": "SOLAREDGE"}, {"id": "SOLAREDGE-CTS100:7"}, {"usina_id": "SOLAREDGE-CTS100"},
        {"pid": "sunop-exa100"}, {"pid": "scada-exa01"}, None]))
    se = [True, False, True, "SolarEdge"]
    assert r == [se, se, se, se, [False, True, True, "SunOP"], [False, False, False, "SunOP"], [False, False, False, None]]


def test_cada_cartao_pede_os_inversores_pelo_caminho_da_fonte_dele():
    r = rodar("process.stdout.write(JSON.stringify(JSON.parse(A[0]).map(function (x) {"
              " var p = N.portalDoCartao(x[0], x[1]); return [p, N.caminhoDoVivo(p)]; })));", json.dumps([
        ["solaredge-cts100", "SolarEdge"], ["solaredge-cts100", ""], ["x", "SolarEdge"],
        ["sunop-exa100", "SunOP"], ["scada-exa01", "SCADA Grid"]]))
    assert r == [["solaredge", "/solaredge/monitoramento"], ["solaredge", "/solaredge/monitoramento"],
                 ["solaredge", "/solaredge/monitoramento"], ["sunop", "/sunop/monitoramento"],
                 ["", "/scada/monitoramento?entradas=separadas"]]


def test_a_janela_do_solaredge_nao_para_mais_no_aviso_e_tem_o_laco_dela():
    texto = JS.read_text(encoding="utf-8")
    assert "ainda não abrem nesta janela. O cartão mostra a usina inteira" not in texto
    assert "function temSolaredgeNaTela() { return !!document.querySelector('[data-gid^=\"solaredge-\"]'); }" in texto
    assert "\n  lerSolaredge();\n" in texto.replace("\r\n", "\n") and "proximoSolaredge(0);" in texto
    # a ponta do inversor do SolarEdge fica na hora do balde dele (o `lido_em`), não na da leitura da usina
    assert "var doBalde = ehDoSolaredge(c) && i.lido_em ? Date.parse(i.lido_em) : NaN;" in texto


# --- as barras na JANELA da usina (25/11/2026) --------------------------------------------------------------------------
# O dono, com a janela da Altair 5 aberta: "aqui tinha que ter a visualização em barra também". O bloco "Cada inversor"
# ganha Curvas | Barras (a mesma escolha do alto da tela) e, nas barras, o kW de agora ou a energia do trecho, pela curva
# gravada de 5 em 5 min.

def test_a_energia_do_trecho_pela_curva_gravada_de_5_em_5_min():
    # 360 = 06:00; três baldes de 120 kW (15 min = 30 kWh), um buraco (None) e um ponto fora do trecho
    pts = [[360, 120], [365, 120], [370, None], [375, 120], [600, 999]]
    r = rodar("var p = JSON.parse(A[0]); process.stdout.write(JSON.stringify([N.energiaDaSerie(p, 300, 420), "
              "N.energiaDaSerie(p, 0, 300), N.energiaDaSerie([], 300, 420)]));", json.dumps(pts))
    assert r == [30, None, None]


def test_as_barras_de_energia_sem_o_estado_de_um_dia_que_passou():
    c = {"situacao": {"chave": "STANDBY"}, "inversores": [inv(1, 0, "DESLIGADO"), inv(2, 0, "STANDBY"), inv(3, None, "SEM_COMUNICACAO")]}
    valores = {"EXA01:1": 800.0, "EXA01:2": 400.0, "EXA01:3": None}
    b = rodar("process.stdout.write(JSON.stringify(N.barrasDaUsina(JSON.parse(A[0]), { valores: JSON.parse(A[1]), semEstado: true })));",
              json.dumps(c), json.dumps(valores))
    # a cor de agora não vale num dia que passou; quem não tem curva gravada fica só no contorno
    assert [x["tom"] for x in b["barras"]] == ["ok", "ok", "sem"] and [x["rotulo"] for x in b["barras"]] == [None, None, None]
    assert b["energia"] and [x["fracao"] for x in b["barras"]] == [1, 0.5, 0]
    # a mediana é de quem gerou energia, qualquer que seja o estado de agora
    assert b["medianaBruta"] == 600 and b["menor"]["nome"] == "INV02" and b["gerando"] == 2
    assert resumo(b, False) == "mediana 600 kWh · menor: INV02, 400 kWh"


def test_a_energia_com_a_nominal_de_todos_vira_kwh_por_kw():
    c = {"inversores": [inv(1, 0, capacidade=250), inv(2, 0, capacidade=125)]}
    valores = {"EXA01:1": 1000.0, "EXA01:2": 600.0}
    r = rodar("var b = N.barrasDaUsina(JSON.parse(A[0]), { valores: JSON.parse(A[1]) });"
              "process.stdout.write(JSON.stringify([b.porNominal, b.barras.map(function (x) { return x.porKw; }), "
              "N.valorDaBarra(b, b.barras[1]), N.textoDaMediana(b)]));", json.dumps(c), json.dumps(valores))
    # o de 125 kW, com 600 kWh, rendeu 4,8 kWh por kW contra 4 do de 250: a barra dele é a mais alta
    assert r == [True, [4, 4.8], "4,8 kWh/kW (600 kWh)", "4,4 kWh/kW"]


def test_a_janela_tem_curvas_ou_barras_e_nao_desenha_as_curvas_escondidas():
    texto = JS.read_text(encoding="utf-8")
    montar = texto[texto.index("function montar(c) {"):]
    montar = montar[: montar.index("\n  }\n")]
    assert '[["curva", "Curvas"], ["barras", "Barras"]]' in montar and "trocarVista(par[0])" in montar
    assert '[["agora", "Agora (kW)"], ["energia", "Energia do trecho"]]' in montar
    atualizar = texto[texto.index("function atualizar(c, cv) {"):]
    atualizar = atualizar[: atualizar.index("\n  }\n")]
    assert 'emBarras = vista === "barras"' in atualizar and "if (!emBarras) grafico(p.graf" in atualizar
    assert "energiaDaSerie(serie(s.pontos), tr.de, tr.ate)" in atualizar     # a gravada, nunca a ponta ao vivo
    assert 'metrica = hoje ? metricaBarras : "energia"' in atualizar         # num dia que passou, só a energia
    # a janela troca a vista da tela inteira (um localStorage só), e a coluna abre o inversor
    troca = texto[texto.index("function trocarVista(v) {"):]
    assert troca.index("guardarVista(raiz.localStorage, vista)") < troca.index("desenharTodasAsBarras(mapaVivo)")
    barras = texto[texto.index("function graficoDeBarras(host, b, o) {"):]
    assert "abrirInversor(x.id)" in barras[: barras.index("\n  }\n")]


def test_o_css_das_barras_da_janela_so_com_tokens():
    css = (JS.parent / "inversores.css").read_text(encoding="utf-8")
    bloco = css[css.index("CURVAS OU BARRAS NA JANELA"):]
    assert ".cos-inv-grade[hidden]" in bloco and ".cos-inv-barra--fora{fill:var(--critico)}" in bloco
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b|rgba?\(", bloco)


# --- o número de série na janela da usina (26/11/2026) -----------------------------------------------------------------
# O pedido do dono: o serial de cada inversor no Monitoramento do Nexus. O coletor 2026.11.26.1 o lê do equipamento, e a
# Ronda COS o manda em `numero_serie` (a chave nem vem quando não há). Seriais fictícios.

def test_o_serial_so_quando_ha_e_sem_espaco_sobrando():
    r = rodar("process.stdout.write(JSON.stringify(JSON.parse(A[0]).map(function (i) { return [N.serialDoInversor(i), N.textoDoSerial(i)]; })));",
              json.dumps([{"numero_serie": "EXA0000001"}, {"numero_serie": "  EXA0000002 "}, {"numero_serie": ""}, {"numero_serie": None}, {}]))
    assert r == [["EXA0000001", "S/N EXA0000001"], ["EXA0000002", "S/N EXA0000002"], [None, ""], [None, ""], [None, ""]]


def test_as_barras_levam_o_serial_de_cada_inversor():
    c = {"situacao": {"chave": "GERANDO"}, "inversores": [dict(inv(1, 86), numero_serie="EXA0000001"), inv(2, 84)]}
    assert [x["serial"] for x in barras(c)["barras"]] == ["EXA0000001", None]


def test_o_serial_aparece_no_cartao_nas_barras_na_tabela_e_no_detalhe():
    texto = JS.read_text(encoding="utf-8")
    montar = texto[texto.index("function montar(c) {"):]
    montar = montar[: montar.index("\n  }\n")]
    # ao lado do nome, nos dois jeitos de montar o cartão (com e sem o detalhe), e só quando há serial
    assert montar.count("if (textoDoSerial(i)) {") == 2 and montar.count("textContent = textoDoSerial(i)") == 2
    # e, desde o nome de campo (26/11/2026), o nome do coletor ao lado, discreto, nos mesmos dois jeitos
    assert montar.count("if (textoDoColetor(i)) {") == 2
    atualizar = texto[texto.index("function atualizar(c, cv) {"):]
    atualizar = atualizar[: atualizar.index("\n  }\n")]
    assert '"#" + (serialDoInversor(i) || "")' in atualizar                # o serial que chega depois remonta a janela
    assert 'nomeDoInversor(i) + (textoDoSerial(i) ? " · " + textoDoSerial(i) : "")' in atualizar   # a tabela
    barras = texto[texto.index("function graficoDeBarras(host, b, o) {"):]
    barras = barras[: barras.index("\n  }\n")]
    assert 'el("tspan", { class: "cos-inv-barras-sn" }, tn)' in barras and '"S/N " + x.serial' in barras
    assert '(x.serial ? " (S/N " + x.serial + ")" : "")' in barras         # a dica da coluna
    assert "[i.parte, i.modelo, textoDoSerial(i), " in texto              # o subtítulo do detalhe (e o coletor, desde 26/11)
    css = (JS.parent / "inversores.css").read_text(encoding="utf-8")
    assert ".cos-inv-sn{" in css and not re.search(r"#[0-9a-fA-F]{3,6}\b|rgba?\(", css[css.index("O NÚMERO DE SÉRIE"):])


# --- o nome de campo do inversor (26/11/2026) -----------------------------------------------------------------------------
# O dono: renomear o INV02 do Altair 1 para INV3, "e caso o inversor tivesse sido substituido, eu colocaria o SN do
# inversor Novo e já buscaria em tempo real". Quem decide é a API da Ronda COS; daqui, as frases. Seriais fictícios.

def busca(r, nome="INV3", serie_atual="EXA0000001", cartao="scada-exa01"):
    return rodar("process.stdout.write(JSON.stringify(N.textoDaBusca(JSON.parse(A[0]), JSON.parse(A[1]))));",
                 json.dumps(r), json.dumps({"nome": nome, "serieAtual": serie_atual, "cartao": cartao}))


def ao_vivo(cartao="scada-exa01", modbus=4, coletor="INV04", pac=52.3, veredito="GERANDO", nome_cartao="Usina Exemplo 1"):
    return {"cartao": cartao, "cartao_nome": nome_cartao, "inversor_id": f"EXA01:{modbus}", "logger": "EXA01", "modbus_id": modbus,
            "nome": coletor, "nome_coletor": coletor, "pac": pac, "online": True, "veredito": veredito}


def test_a_forma_do_numero_de_serie_e_a_da_api():
    r = rodar("process.stdout.write(JSON.stringify(JSON.parse(A[0]).map(function (x) { return N.serieComForma(x); })));",
              json.dumps(["EXA0000001", " exa-12/3.4 ", "ABC", "A" * 33, "1 2 3 4", "", None, "-ABCD"]))
    assert r == [True, True, False, False, False, False, False, False]


def test_o_nome_do_coletor_so_com_nome_de_campo_diferente():
    r = rodar("process.stdout.write(JSON.stringify(JSON.parse(A[0]).map(function (x) { return N.textoDoColetor(x); })));", json.dumps([
        {"nome": "INV3", "nome_de_campo": True, "nome_coletor": "INV02"}, {"nome": "INV02", "nome_de_campo": True, "nome_coletor": "inv02"},
        {"nome": "INV02"}, {"nome": "INV3", "nome_coletor": "INV02"}]))
    assert r == ["coletor: INV02", "", "", ""]


def test_o_que_a_busca_achou_em_palavras():
    # o mesmo S/N que está aqui
    assert busca({"serie": "EXA0000001", "ao_vivo": ao_vivo(), "no_mesmo_cartao": True, "nome_de_campo": None}) == {
        "tom": "ok", "texto": "É o S/N que já está aqui: endereço 4 do EXA01, no coletor: INV04, 52 kW agora (gerando)."}
    # lido nesta usina com o nome de outro: troca de lugar
    r = busca({"serie": "EXA0000002", "ao_vivo": ao_vivo(modbus=8, coletor="INV08"), "no_mesmo_cartao": True,
               "nome_de_campo": {"nome": "INV5", "cartao": "scada-exa01"}})
    assert r["tom"] == "troca" and "Hoje ele aparece como INV5: salvar troca os dois de lugar" in r["texto"]
    # lido nesta usina, sem nome: o nome vai para ele
    r = busca({"serie": "EXA0000002", "ao_vivo": ao_vivo(modbus=8, coletor="INV08"), "no_mesmo_cartao": True, "nome_de_campo": None})
    assert r["tom"] == "troca" and r["texto"].endswith("Salvar põe o nome INV3 nesse inversor.")
    # com nome noutra usina: a API recusa, e a tela já diz
    r = busca({"serie": "EXA0000002", "ao_vivo": ao_vivo(cartao="scada-exa02", nome_cartao="Usina Exemplo 2"), "no_mesmo_cartao": False,
               "nome_de_campo": {"nome": "INV7", "cartao": "scada-exa02"}})
    assert r["tom"] == "erro" and "já tem o nome INV7 noutra usina (Usina Exemplo 2)" in r["texto"]
    # lido noutra usina, sem nome: o nome fica esperando
    r = busca({"serie": "EXA0000002", "ao_vivo": ao_vivo(cartao="scada-exa02", nome_cartao="Usina Exemplo 2"), "no_mesmo_cartao": False,
               "nome_de_campo": None})
    assert r["tom"] == "espera" and "noutra usina (Usina Exemplo 2" in r["texto"]
    # o inversor novo que ninguém lê ainda
    r = busca({"serie": "EXA0000009", "ao_vivo": None, "no_mesmo_cartao": False, "nome_de_campo": None})
    assert r == {"tom": "espera", "texto": "Nenhum coletor desta usina lê esse S/N agora. Salvar deixa INV3 esperando esse S/N, "
                                           "e os dados aparecem sozinhos quando o coletor o ler."}
    # ninguém lê, mas ele espera com outro nome nesta usina: troca
    r = busca({"serie": "EXA0000009", "ao_vivo": None, "no_mesmo_cartao": False, "nome_de_campo": {"nome": "INV6", "cartao": "scada-exa01"}})
    assert r["tom"] == "troca" and "espera com o nome INV6 nesta usina" in r["texto"]


def test_o_que_a_gravacao_fez_e_o_historico_em_palavras():
    r = rodar("""var c = JSON.parse(A[0]); process.stdout.write(JSON.stringify(c.map(function (d) { return N.textoDoResultado(d); })));""",
              json.dumps([{"gravado": False}, {"gravado": True, "nome": "INV3", "numero_serie": "EXA0000002", "troca": None, "esperando": False},
                          {"gravado": True, "nome": "INV3", "numero_serie": "EXA0000002", "troca": {"nome": "INV5", "numero_serie": "EXA0000001"}},
                          {"gravado": True, "nome": "INV3", "numero_serie": "EXA0000009", "troca": None, "esperando": True}]))
    assert r == ["Nada mudou: o nome e o S/N já eram esses.", "Gravado: INV3 (S/N EXA0000002).",
                 "Gravado: INV3 (S/N EXA0000002). Trocou de lugar com INV5, que ficou com o S/N EXA0000001.",
                 "Gravado: INV3 espera o S/N EXA0000009. Nenhum coletor desta usina o lê agora; os dados aparecem sozinhos quando ler."]
    h = rodar("process.stdout.write(JSON.stringify(N.textoDoHistorico(JSON.parse(A[0]))));",
              json.dumps({"nome_antes": "INV02", "nome_depois": "INV3", "serie_antes": "EXA0000001", "serie_depois": "EXA0000002", "motivo": "substituído"}))
    assert h == "nome: INV02 → INV3 · S/N: EXA0000001 → EXA0000002 (substituído)"


def test_a_tela_do_nome_grava_so_pela_porta_sem_quem_e_com_a_busca_antes():
    texto = JS.read_text(encoding="utf-8")
    form = texto[texto.index("function formularioDoNome(e) {"):]
    form = form[: form.index("\n  }\n")]
    # os quatro pedidos, todos pelo Nexus (`nomePelaPorta`); o `quem` nunca sai do navegador (o servidor põe o de quem está logado)
    assert 'nomePelaPorta("GET", "/serie?serie="' in form and 'nomePelaPorta("PUT", "",' in form and 'nomePelaPorta("POST", "/remover"' in form
    assert 'nomePelaPorta("GET", "/historico?cartao="' in texto
    assert "quem" not in form
    # o S/N novo só vai depois de buscado, e a busca que achou nome noutra usina já barra
    salvar = form[form.index("function salvar() {"):]
    assert salvar.index("Clique em Buscar para conferir o novo S/N antes de salvar.") < salvar.index('nomePelaPorta("PUT"')
    assert 'e.achado.frase.tom === "erro"' in salvar
    # editar só pela porta e só no cartão do SCADA (o SunOP não tem nome de campo)
    assert 'function podeEditarNome(c) { return !!CFG.pelaPorta && !!c && /^scada-/.test(String(c.pid || "")); }' in texto
    # o detalhe mostra o S/N e o endereço, e o nome de campo entra na assinatura da montagem
    assert '["serie", "Nº de série"], ["endereco", "Endereço no logger"]' in texto
    assert '"#" + nomeDoInversor(i) + "#" + textoDoColetor(i)' in texto
    # a faixa dos que esperam o S/N, com o atalho que abre a edição já com o S/N novo
    assert 'bt.textContent = "Usar o S/N " + x.provavel_troca.numero_serie;' in texto and "abrirEdicao(x.provavel_troca.numero_serie)" in texto


def test_o_css_do_nome_so_com_tokens():
    css = (JS.parent / "inversores.css").read_text(encoding="utf-8")
    bloco = css[css.index("O NOME DE CAMPO DO INVERSOR"):]
    assert ".cos-inv-editar{" in bloco and ".cos-inv-busca--erro{" in bloco and ".cos-inv-esp-item{" in bloco
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b|rgba?\(", bloco)


# --- os inversores por SKID na janela da usina (11/12/2026) ------------------------------------------------------------
# O dono, com a janela do Castelo do Piauí aberta (dois SmartLoggers num cartão): "A divisão por skid ficou mal organizada.
# Precisa deixar bem separado dentro do unico card". A Ronda COS manda `parte` em cada inversor do cartão de vários coletores.

def com_parte(n, pac, parte, veredito="GERANDO", usina="EXA01"):
    d = inv(n, pac, veredito, usina=usina)
    d["parte"] = parte
    d["nome"] = f"{parte} · INV{n:02d}"
    return d


def grupos(lista):
    return rodar("process.stdout.write(JSON.stringify(N.gruposPorParte(JSON.parse(A[0])).map(function (g) {"
                 " return [g.parte, g.inversores.map(function (i) { return i.id; })]; })));", json.dumps(lista))


def test_com_dois_skids_um_bloco_por_skid_e_dentro_dele_a_ordem_de_sempre():
    lista = [com_parte(1, 0.0, "SKID 2", "STANDBY", "EXB"), com_parte(1, 57.0, "SKID 1"), com_parte(2, 50.0, "SKID 2", usina="EXB"),
             com_parte(2, 55.0, "SKID 1"), com_parte(4, 0.0, "SKID 2", "STANDBY", "EXB")]
    # o caso do print: o parado do SKID 2 vinha PRIMEIRO da grade inteira; agora fica primeiro dentro do bloco dele
    assert grupos(lista) == [["SKID 1", ["EXA01:1", "EXA01:2"]], ["SKID 2", ["EXB:1", "EXB:4", "EXB:2"]]]


def test_a_ordem_dos_skids_e_a_natural():
    lista = [com_parte(1, 1.0, "SKID 10"), com_parte(2, 1.0, "SKID 2"), com_parte(3, 1.0, "SKID 1")]
    assert [g[0] for g in grupos(lista)] == ["SKID 1", "SKID 2", "SKID 10"]


def test_com_um_skid_so_ou_nenhum_nada_muda():
    sem = [inv(2, 10.0), inv(1, 0.0, "DESLIGADO"), inv(3, 5.0)]
    assert grupos(sem) == [[None, ["EXA01:1", "EXA01:2", "EXA01:3"]]]
    um = [com_parte(2, 1.0, "SKID 1"), com_parte(1, 1.0, "SKID 1")]
    assert grupos(um) == [[None, ["EXA01:1", "EXA01:2"]]]


def test_o_desligado_vem_primeiro_como_o_ordem_manda():
    # ⚠ DESLIGADO vale 0 no ORDEM, e `0 || 9` o mandava para o fim
    r = rodar("process.stdout.write(JSON.stringify(['DESLIGADO','FALHA','GERANDO','OUTRO'].map(N.posicaoDoEstado)));")
    assert r == [0, 1, 5, 9]


def test_o_inversor_sem_parte_num_cartao_dividido_nao_some():
    lista = [com_parte(1, 1.0, "SKID 1"), com_parte(2, 1.0, "SKID 2"), inv(9, 1.0)]
    assert grupos(lista)[-1] == ["", ["EXA01:9"]]


def test_dentro_do_bloco_o_nome_sem_o_skid_e_o_resumo_do_bloco():
    r = rodar("process.stdout.write(JSON.stringify([N.nomeNoBloco('SKID 1 · INV03', 'SKID 1'), N.nomeNoBloco('SKID 1 · INV03', 'SKID 2'),"
              " N.nomeNoBloco('INV03', null), N.resumoDaParte(JSON.parse(A[0])), N.resumoDaParte([JSON.parse(A[0])[0]])]));",
              json.dumps([com_parte(1, 57.0, "SKID 1"), com_parte(2, None, "SKID 1", "SEM_COMUNICACAO"), com_parte(3, 0.0, "SKID 1", "STANDBY")]))
    assert r[0] == "INV03" and r[1] == "SKID 1 · INV03" and r[2] == "INV03"
    assert r[3].startswith("3 inversores · 1 gerando · ") and r[3].endswith(" agora")
    assert r[4].startswith("1 inversor · 1 gerando")


def test_a_janela_monta_um_bloco_por_skid_e_as_barras_escondem_o_involucro():
    texto = JS.read_text(encoding="utf-8")
    montar = texto[texto.index("  function montar(c) {"):]
    montar = montar[: montar.index("\n  }\n")]
    assert "var grupos = gruposPorParte(c.inversores), porParte = grupos.length > 1;" in montar
    assert 'grade.className = porParte ? "cos-inv-por-parte" : "cos-inv-grade"' in montar
    assert "gradeDe[i.id].appendChild(p.art);" in montar and "grade.appendChild(p.art);" not in montar
    assert "nb.textContent = nomeCurto;" in montar and 'p.art.title = "Abrir o detalhe do " + nome;' in montar
    ordem = texto[texto.index("  function ordenados(c) {"):]
    assert "gruposPorParte(c.inversores)" in ordem[: ordem.index("\n  }\n")]
    atualizar = texto[texto.index("  function atualizar(c, cv) {"):]
    assert "resumoDaParte(" in atualizar and 'escrever(partes.grade, "hidden", emBarras)' in atualizar
    css = (JS.parent / "inversores.css").read_text(encoding="utf-8")
    assert ".cos-inv-por-parte[hidden]" in css
    bloco = css[css.index("OS INVERSORES POR SKID"):]
    bloco = bloco[: bloco.index(".cos-inv-i{")]
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b|rgba?\(", bloco)


# --- a proposta do bit do disjuntor (14/12/2026) -----------------------------------------------------------------------
# A Ronda COS aponta, numa queda real, qual entrada do relé é o disjuntor (`disjuntor_proposta`), e o COS declara depois.
# Até lá a ficha diz que foi identificado e aguarda aprovação, sem nunca afirmar aberto ou fechado.

def test_a_hora_da_queda_sai_no_fuso_da_operacao():
    r = rodar("process.stdout.write(JSON.stringify([N.quandoDaQueda('2026-12-14T14:02:49.000Z'), N.quandoDaQueda('x')]));")
    assert r == ["14/12 11:02", "?"]


def test_a_ficha_diz_a_proposta_so_sem_disjuntor_declarado_e_nunca_afirma_o_estado():
    texto = JS.read_text(encoding="utf-8")
    bloco = texto[texto.index("var prop = r.responde && dj !== 0 && dj !== 1 ? r.disjuntor_proposta : null;"):]
    bloco = bloco[: bloco.index("// proteção:")]
    assert "aguardando aprovação" in bloco
    assert 'releDisjuntor(dj)' in bloco                     # o estado continua vindo só do disjuntor declarado
    assert "prop.bit" in bloco and "prop.ultima_queda" in bloco.split("var sigD")[1]   # a assinatura muda com a proposta


def test_a_usina_sai_da_curva_do_cartao_enquanto_a_gravada_nao_chega():
    """15/12/2026, o dono com a janela da Jucurutu 1.2 só com o ponto ao vivo: "Quando abro as vezes demora muito pra
    mostar o grafico". A série de 15 min do cartão da grade vira a base da usina até a gravada chegar; chegando, a
    gravada manda, vazia inclusive. E o cartão sem desenho não inventa curva."""
    r = rodar("""
      const atributos = { "data-de": "06:00", "data-passo": "15", "data-kw": "0|12.5||40" };
      const svg = { getAttribute: (k) => atributos[k] };
      const art = { querySelector: (sel) => (sel.indexOf("svg.cos-curva") >= 0 ? svg : null) };
      const prov = N.curvaProvisoria(art);
      console.log(JSON.stringify({
        prov: prov,
        mesma: N.curvaProvisoria(art) === prov,
        semGravada: N.baseDaUsina(null, prov),
        gravadaManda: N.baseDaUsina([[360, 5]], prov),
        gravadaVazia: N.baseDaUsina([], prov),
        semCartao: N.curvaProvisoria({ querySelector: () => null }),
        semNada: N.baseDaUsina(null, null),
      }));
    """)
    assert r["prov"] == [[360, 0], [375, 12.5], [390, None], [405, 40]]
    assert r["mesma"] is True                       # uma vez por desenho do cartão
    assert r["semGravada"] == r["prov"]
    assert r["gravadaManda"] == [[360, 5]]
    assert r["gravadaVazia"] == []                  # o coletor sem nada gravado não ganha a curva do cartão
    assert r["semCartao"] == [] and r["semNada"] == []


def test_a_janela_diz_qual_curva_da_usina_esta_a_vista():
    """A tela não pode chamar de "gravada de 5 em 5 min" a de 15 do cartão (tela e dado não discordam)."""
    fonte = JS.read_text(encoding="utf-8")
    assert "a curva do cartão, de 15 em 15 min (a gravada de 5 em 5 min ainda está chegando)" in fonte
    assert re.search(r"baseDaUsina\(cv === SEM_CURVA \? null : serie\(cv\.usina\), provisoria\)", fonte)
    # e a provisória é a do cartão aberto, só em hoje e só sem a gravada (sem esta linha a janela voltava ao ponto sozinho)
    assert "var provisoria = hoje && cv === SEM_CURVA ? curvaProvisoria(aberta) : null;" in fonte
