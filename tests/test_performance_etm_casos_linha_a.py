"""A linha do tempo do caso de ETM no estilo A, "Uma linha por OS" (Levi, 06/12/2026: "faz do jeito A").

O caso real que a motivou: a gaveta da Timon 100 tinha 10 linhas para 5 OS (a criada e a concluída de cada uma em duas
linhas, longe uma da outra), bolinhas coloridas que não diziam nada e um "aberto em 19/12" sem o ano. No estilo A cada
OS do Fracttal vira UMA linha por bloco (o nº, o título, o selo do status ATUAL e, embaixo, o fio da abertura ao fim com
a duração no meio); os passos das pessoas seguem com a data na frente.

`linha_do_tempo.montar` é pura: os testes montam o caso à mão (sem livro, sem Flask, sem rede). Dados de exemplo, sem
nome de pessoa real; os horários sem fuso são de Brasília, como a cópia do Fracttal."""
import json
import shutil
import subprocess
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from nexus.performance.etm import linha_do_tempo as LT
from nexus.performance.etm.casos import Ciclo

JS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "etm-casos.js"
HOJE = date(2026, 12, 6)
AGORA = datetime(2026, 12, 6, 15, 0, tzinfo=LT.BRT)


def q(mes, dia, h=10, m=0, ano=2026):
    return datetime(ano, mes, dia, h, m, tzinfo=LT.BRT)


def os_row(folio, titulo="[ETM] - Coleta e análise de dados", status="Concluída", criada="", fim="", atividade=""):
    """Uma OS da cópia do Fracttal no formato do `os_equipe._cartao`: o `fim_iso` só com o DIA, a `atividade_iso` com a
    hora (o que se mexeu por último na OS)."""
    return {"os": folio, "titulo": titulo, "status": status, "criada_iso": criada, "fim_iso": fim,
            "atividade_iso": atividade}


def p(tipo, quando, ordem, linha, folio=None, pai=""):
    return {"tipo": tipo, "os": folio if folio is not None else linha.get("os", ""), "quando": quando, "ordem": ordem,
            "linha": linha, "pai": pai}


def ciclo(n, passos, aberto, estado="tra"):
    return Ciclo(n=n, aberto_em=aberto, origem="fracttal", estado=estado, mudou_em=aberto, passos=passos)


def montar(antes=(), ciclos=(), oss=None, fontes=None, textos=None, hoje=HOJE, agora=AGORA):
    return LT.montar(SimpleNamespace(antes=list(antes), ciclos=list(ciclos)), fontes or {}, textos or {}, hoje=hoje,
                     oss=oss, agora=agora)


def _os_de(bloco):
    return [x for x in bloco["passos"] if x["tipo"] == "os"]


def _fio(x):
    return (x["abriu_em"], x["duracao"], x["fim_em"], x["fim_tipo"])


# ── o agrupamento (Python) ────────────────────────────────────────────────────────────────────────────────────────────
def test_criada_e_concluida_viram_uma_linha_com_o_fio():
    curta = os_row("11169", criada="2026-08-13T14:17", fim="2026-08-13", atividade="2026-08-13T16:21")
    longa = os_row("10610", criada="2026-08-04T08:49", fim="2026-08-11", atividade="2026-08-11T10:22")
    velha = os_row("1183", titulo="Substituição de 1 DPS", criada="2025-12-19T11:05", fim="2025-12-19",
                   atividade="2025-12-19T14:18")
    antes = [p("os_criada", q(8, 13, 14, 17), 1, curta), p("os_concluida", q(8, 13, 16, 21), 2, curta),
             p("os_criada", q(8, 4, 8, 49), 3, longa), p("os_concluida", q(8, 11, 10, 22), 4, longa),
             p("os_criada", q(12, 19, 11, 5, 2025), 5, velha), p("os_concluida", q(12, 19, 14, 18, 2025), 6, velha)]
    b, = montar(antes=antes)
    assert [x["tipo"] for x in b["passos"]] == ["os"] * 3
    um, dois, tres = b["passos"]                     # o mais novo em cima, pela abertura
    assert (um["os"], um["titulo"], um["status"], um["filha_de"]) == ("11169", "[ETM] - Coleta e análise de dados",
                                                                      "Concluída", "")
    assert _fio(um) == ("13/08 14:17", "2 h", "16:21", "concluida")
    # o fim em outro dia leva o dia; de outro ano, com o ano
    assert _fio(dois) == ("04/08 08:49", "7 dias", "11/08 10:22", "concluida")
    assert _fio(tres) == ("19/12/2025 11:05", "3 h", "14:18", "concluida")
    assert um["quando"] == "13/08 14:17" and um["fio"] == "Criada em 13/08/2026 14:17; concluída em 13/08/2026 16:21 (2 h)"


def test_a_os_aberta_vai_ate_hoje_com_a_idade_no_meio():
    aberta = os_row("16555", status="Em Verificação", criada="2026-10-16T09:42")
    de_hoje = os_row("16700", status="Em Processo", criada="2026-12-06T11:40")
    b, = montar(antes=[p("os_criada", q(10, 16, 9, 42), 1, aberta), p("os_criada", q(12, 6, 11, 40), 2, de_hoje)])
    hoje_, antiga = _os_de(b)
    assert (antiga["status"], _fio(antiga)) == ("Em Verificação", ("16/10 09:42", "51 dias", "", "aberta"))
    assert antiga["fio"] == "Criada em 16/10/2026 09:42; aberta há 51 dias"
    # aberta hoje: a idade em horas (de agora, 15:00)
    assert _fio(hoje_) == ("06/12 11:40", "3 h", "", "aberta")
    # revisão da rodada 3: um `agora` sem fuso é a hora de Brasília (a régua das horas sem fuso do Fracttal), não um
    # TypeError na conta da duração
    b2, = montar(antes=[p("os_criada", q(12, 6, 11, 40), 2, de_hoje)], agora=AGORA.replace(tzinfo=None))
    assert _fio(_os_de(b2)[0]) == ("06/12 11:40", "3 h", "", "aberta")


def test_a_cancelada_vai_ate_a_hora_do_cancelamento():
    """Levi, 04/12/2026 (a gaveta da Marialva): OS de teste abertas e canceladas no Fracttal ocupavam duas linhas cada.
    O `_antes_enxuto` juntava só no "Antes dos casos"; o estilo A junta em todo bloco, e o fio diz quanto durou."""
    teste = os_row("9001", titulo="Teste de abertura", status="Cancelada", criada="2026-06-24T10:10", fim="2026-06-24",
                   atividade="2026-06-24T10:12")
    b, = montar(antes=[p("os_criada", q(6, 24, 10, 10), 1, teste), p("os_cancelada", q(6, 24, 10, 12), 2, teste)])
    x, = b["passos"]
    assert (x["os"], x["status"], _fio(x)) == ("9001", "Cancelada", ("24/06 10:10", "2 min", "10:12", "cancelada"))
    assert x["fio"] == "Criada em 24/06/2026 10:10; cancelada em 24/06/2026 10:12 (2 min)"


def test_so_a_conclusao_no_bloco_mostra_o_fio_inteiro_pela_copia():
    """A OS abriu num ciclo e fechou no seguinte: a linha aparece nos dois blocos, cada uma na posição do 1º passo dela
    ali; no bloco que só tem a conclusão o fio vem inteiro, porque a abertura está na cópia da OS."""
    os_ = os_row("18431", criada="2026-11-25T09:00", fim="2026-11-29", atividade="2026-11-29T16:00")
    c1 = ciclo(1, [p("os_criada", q(11, 25, 9), 1, os_)], q(11, 25, 9), estado="res")
    c2 = ciclo(2, [p("reaberto", q(11, 28, 10), 2, {"id": "e1"}, folio=""), p("os_concluida", q(11, 29, 16), 3, os_)],
               q(11, 28, 10))
    b2, b1 = montar(ciclos=[c1, c2])
    assert [x["tipo"] for x in b2["passos"]] == ["os", "reaberto"]
    assert _fio(b2["passos"][0]) == ("25/11 09:00", "4 dias", "29/11 16:00", "concluida")
    assert b2["passos"][0]["quando"] == "29/11 16:00"          # a posição: o 1º passo dela NESTE bloco
    assert _fio(_os_de(b1)[0]) == ("25/11 09:00", "4 dias", "29/11 16:00", "concluida")
    # sem a abertura na cópia (a OS ligada à mão, que só traz a conclusão): só o fim, com a data inteira
    ligada = {"os": "18500", "titulo": "Corretiva · inversor", "status": "Concluída", "fim_iso": "2026-11-22",
              "atividade_iso": "2026-11-22T10:00"}
    b, = montar(ciclos=[ciclo(1, [p("os_concluida", q(11, 22, 10), 1, ligada)], q(11, 20, 9))])
    x, = _os_de(b)
    assert _fio(x) == ("", "", "22/11 10:00", "concluida") and x["fio"] == "Concluída em 22/11/2026 10:00"


def test_sem_hora_mostra_so_o_lado_que_existe():
    """Sem dado não se inventa. A concluída sem `fim_iso` nem `atividade_iso` não tem fim (a dobra põe o passo dela na
    hora da criada, mas isso não é a hora da conclusão): o fio mostra só a abertura. O `fim_iso` só com o dia e a última
    atividade de outro dia: o fim é o dia, sem hora inventada, e a duração em dias."""
    sem_fim = os_row("2181", criada="2026-06-23T08:00")
    so_dia = os_row("2200", criada="2026-08-04T08:49", fim="2026-08-11", atividade="2026-08-09T10:00")
    b, = montar(antes=[p("os_criada", q(6, 23, 8), 1, sem_fim), p("os_concluida", q(6, 23, 8), 2, sem_fim),
                       p("os_criada", q(8, 4, 8, 49), 3, so_dia), p("os_concluida", q(8, 11), 4, so_dia)])
    dia, nada = b["passos"]
    assert _fio(nada) == ("23/06 08:00", "", "", "concluida") and nada["fio"] == "Criada em 23/06/2026 08:00"
    assert _fio(dia) == ("04/08 08:49", "7 dias", "11/08", "concluida")
    # sem status na cópia: não se diz que está aberta (sem "hoje")
    muda = os_row("2300", status="", criada="2026-09-01T09:00")
    b, = montar(antes=[p("os_criada", q(9, 1, 9), 1, muda)])
    assert _fio(b["passos"][0]) == ("01/09 09:00", "", "", "")


def test_a_filha_diz_de_quem_e_filha_e_o_status_vem_da_copia_da_os():
    """O selo é o status ATUAL da OS, o mesmo da lista "OS do caso" da gaveta: o `oss` do retrato (a cópia de ETM, das
    ligadas ou das filhas, nessa ordem) vence a linha que o passo carregou."""
    filha = {"os": "16602", "titulo": "Troca do chip do datalogger", "status": "Em Processo",
             "criada_iso": "2026-12-03T16:40"}
    pai = os_row("16555", status="Em Processo", criada="2026-10-16T09:42")
    c = ciclo(1, [p("os_criada", q(10, 16, 9, 42), 1, pai), p("filha_criada", q(12, 3, 16, 40), 2, filha, pai="16555")],
              q(10, 16, 9, 42))
    b, = montar(ciclos=[c], oss={"16555": dict(pai, status="Em Verificação")})
    f, pai_ = b["passos"]
    assert (f["os"], f["filha_de"], f["status"], _fio(f)) == ("16602", "16555", "Em Processo",
                                                             ("03/12 16:40", "3 dias", "", "aberta"))
    assert (pai_["os"], pai_["filha_de"], pai_["status"]) == ("16555", "", "Em Verificação")


def test_a_linha_da_os_fica_na_ordem_do_tempo_com_os_passos_das_pessoas():
    os_ = os_row("18431", criada="2026-11-25T09:00", fim="2026-11-26", atividade="2026-11-26T15:00")
    c = ciclo(1, [p("os_criada", q(11, 25, 9), 1, os_), p("comentario", q(11, 25, 13), 2, {"id": "c1"}, folio=""),
                  p("os_concluida", q(11, 26, 15), 3, os_)], q(11, 25, 9))
    b, = montar(ciclos=[c], textos={"c1": {"texto": "Vou ver amanhã", "quem": {"nome": "Pessoa A"}}})
    assert [(x["tipo"], x["quando"]) for x in b["passos"]] == [("comentario", "25/11 13:00"), ("os", "25/11 09:00")]
    assert (b["passos"][0]["quem"], b["passos"][0]["texto"]) == ("Pessoa A", "Vou ver amanhã")


def test_o_cabecalho_do_ciclo_e_o_historico_no_fracttal():
    os_ = os_row("4248", criada="2026-03-16T16:01", fim="2026-03-24", atividade="2026-03-24T08:29")
    teste = os_row("9001", status="Cancelada", criada="2026-06-24T10:10", fim="2026-06-24", atividade="2026-06-24T10:12")
    antes = [p("os_criada", q(3, 16, 16, 1), 1, os_), p("os_concluida", q(3, 24, 8, 29), 2, os_),
             p("os_criada", q(6, 24, 10, 10), 3, teste), p("os_cancelada", q(6, 24, 10, 12), 4, teste)]
    c = ciclo(1, [p("comentario", q(12, 6, 15, 46), 5, {"id": "c1"}, folio="")], q(12, 19, 11, 5, 2025))
    b1, b0 = montar(antes=antes, ciclos=[c])
    assert (b1["ciclo"], b1["nome"], b1["sub"]) == (1, "Ciclo 1", "aberto em 19/12/2025")
    assert (b0["ciclo"], b0["nome"], b0["sub"]) == (0, "Histórico no Fracttal", "antes do caso · 2 OS")
    assert "rotulo" not in b0


def test_os_passos_das_pessoas_dizem_quem_e_o_verbo_como_no_painel_a():
    """No painel A: "Pessoa B moveu o caso de Aberto para Em tratamento", "Pessoa B definiu o diagnóstico Falha de
    Comunicação" (os nomes em destaque) e "Pessoa B mudou o problema para" com o texto embaixo."""
    def ev(eid, tipo, **k):
        return p(tipo, q(12, 5, 10), int(eid[1:]), dict({"id": eid}, **k), folio="")
    c = ciclo(1, [ev("e1", "movido", estado_de="abe", estado_para="tra"), ev("e2", "diagnostico", diagnostico_id=2),
                  ev("e3", "problema")], q(12, 1))
    textos = {"e1": {"quem": {"nome": "Pessoa B"}}, "e2": {"quem": {"nome": "Pessoa B"}},
              "e3": {"quem": {"nome": "Pessoa B"}, "texto": "Falta de dados da ETM desde 01/12"}}
    b, = LT.montar(SimpleNamespace(antes=[], ciclos=[c]), {}, textos, hoje=HOJE, diagnosticos={2: "Falha de Comunicação"})
    d = {x["tipo"]: (x["quem"], x["titulo"], x["texto"], x["destaques"]) for x in b["passos"]}
    assert d["movido"] == ("Pessoa B", "moveu o caso de Aberto para Em tratamento", "", ["Aberto", "Em tratamento"])
    assert d["diagnostico"] == ("Pessoa B", "definiu o diagnóstico Falha de Comunicação", "", ["Falha de Comunicação"])
    assert d["problema"] == ("Pessoa B", "mudou o problema para", "Falta de dados da ETM desde 01/12", [])


@pytest.mark.parametrize("min_, txt", [(0.5, "menos de 1 min"), (2, "2 min"), (59, "59 min"), (60, "1 h"),
                                       (124, "2 h"), (150, "3 h"), (23 * 60, "23 h"), (23 * 60 + 29, "23 h"), (23 * 60 + 30, "1 dia"),
                                       (23 * 60 + 59, "1 dia"), (25 * 60, "1 dia"),
                                       (7 * 24 * 60 + 90, "7 dias")])
def test_a_duracao_em_minutos_horas_e_dias(min_, txt):
    from datetime import timedelta
    a = q(8, 13, 9, 0)
    assert LT._duracao(a, a + timedelta(minutes=min_)) == txt


# ── o desenho (node) ──────────────────────────────────────────────────────────────────────────────────────────────────
def _no_node(script: str, *args: str):
    r = subprocess.run(["node", "-e", script, str(JS), *args], capture_output=True, text=True, encoding="utf-8",
                       timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_o_realce_procura_do_fim():
    """Revisão da rodada 3: o diagnóstico criado pelo usuário com o nome de um pedaço de "definiu o diagnóstico" ficava
    em negrito no lugar errado (o 1º "diagnóstico" da frase). O realce procura cada trecho do fim para o começo, e os
    trechos seguem a ordem da frase (o "de" antes do "para")."""
    r = _no_node("""require(process.argv[1]); const E = globalThis.EtmCasos; console.log(JSON.stringify([
      E.realce("definiu o diagnóstico diagnóstico", ["diagnóstico"]),
      E.realce("definiu o diagnóstico o diagnóstico", ["o diagnóstico"]),
      E.realce("moveu o caso de Aberto para Aberto", ["Aberto", "Aberto"]),
      E.realce("moveu o caso de Aberto para Em tratamento", ["Aberto", "Em tratamento"]),
      E.realce("a <b> c", ["<b>"])]));""")
    assert r == ["definiu o diagnóstico <b>diagnóstico</b>",
                 "definiu o diagnóstico <b>o diagnóstico</b>",
                 "moveu o caso de <b>Aberto</b> para <b>Aberto</b>",
                 "moveu o caso de <b>Aberto</b> para <b>Em tratamento</b>",
                 "a <b>&lt;b&gt;</b> c"]


LINHA = {"linha_do_tempo": [
    {"ciclo": 1, "nome": "Ciclo 1", "sub": "aberto em 19/12/2025", "voltou_em": None, "passos": [
        {"tipo": "comentario", "iso": "2026-12-06T15:46:00-03:00", "quando": "06/12 15:46", "quem": "Pessoa A",
         "titulo": "comentou no caso", "texto": "Comentário <b>teste</b>", "status": "", "os": "", "url": "",
         "destaques": []},
        {"tipo": "movido", "iso": "2026-12-04T09:30:00-03:00", "quando": "04/12 09:30", "quem": "Pessoa B",
         "titulo": "moveu o caso de Aberto para Em tratamento", "texto": "", "status": "", "os": "", "url": "",
         "destaques": ["Aberto", "Em tratamento"]},
        {"tipo": "os", "iso": "2026-12-03T16:40:00-03:00", "quando": "03/12 16:40", "os": "16602",
         "titulo": "Troca do <i>chip</i>", "status": "Em Processo", "filha_de": "16555", "abriu_em": "03/12 16:40",
         "fim_em": "", "fim_tipo": "aberta", "duracao": "3 dias", "fio": "Criada em 03/12/2026 16:40; aberta há 3 dias",
         "quem": "", "texto": "", "url": "", "destaques": []}]},
    {"ciclo": 0, "nome": "Histórico no Fracttal", "sub": "antes do caso · 3 OS", "voltou_em": None, "passos": [
        {"tipo": "os", "iso": "x", "quando": "13/08 14:17", "os": "11169", "titulo": "[ETM] - Coleta",
         "status": "Concluída", "filha_de": "", "abriu_em": "13/08 14:17", "fim_em": "16:21", "fim_tipo": "concluida",
         "duracao": "2 h", "fio": "Criada em 13/08/2026 14:17; concluída em 13/08/2026 16:21 (2 h)", "quem": "",
         "texto": "", "url": "", "destaques": []},
        {"tipo": "os", "iso": "x", "quando": "24/06 10:10", "os": "9001", "titulo": "Teste de abertura",
         "status": "Cancelada", "filha_de": "", "abriu_em": "24/06 10:10", "fim_em": "10:12", "fim_tipo": "cancelada",
         "duracao": "2 min", "fio": "f", "quem": "", "texto": "", "url": "", "destaques": []},
        {"tipo": "os", "iso": "x", "quando": "22/11 10:00", "os": "18500", "titulo": "Corretiva", "status": "Concluída",
         "filha_de": "", "abriu_em": "", "fim_em": "22/11 10:00", "fim_tipo": "concluida", "duracao": "",
         "fio": "Concluída em 22/11/2026 10:00", "quem": "", "texto": "", "url": "", "destaques": []}]}]}


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_desenho_do_estilo_a_no_node():
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, g = JSON.parse(process.argv[2]);
    process.stdout.write(JSON.stringify({linha: E.htmlLinha(g), ponto: typeof E.nomeDoPonto}));
    """
    d = _no_node(script, json.dumps(LINHA))
    h = d["linha"]
    # sem trilho e sem bolinhas (o nome delas perdeu o motivo)
    assert "e-tl-p" not in h and "e-tl--" not in h and d["ponto"] == "undefined"
    # o cabeçalho: "Ciclo N" e, em tom baixo, a data; o histórico com a conta das OS
    assert '<div class="e-ciclo"><b>Ciclo 1</b><span>aberto em 19/12/2025</span></div>' in h
    assert ('<div class="e-ciclo e-ciclo--antigo"><b>Histórico no Fracttal</b><span>antes do caso · 3 OS</span></div>'
            in h)
    # o passo da pessoa: a data na frente (coluna mono), quem em negrito, o verbo, os destaques e o texto embaixo
    assert ('<li><time class="e-tl-q" datetime="2026-12-06T15:46:00-03:00">06/12 15:46</time><p class="e-tl-o">'
            '<b>Pessoa A</b> comentou no caso</p><p class="e-tl-x">Comentário &lt;b&gt;teste&lt;/b&gt;</p></li>') in h
    assert "<b>Pessoa B</b> moveu o caso de <b>Aberto</b> para <b>Em tratamento</b>" in h
    # a OS: o nº, o título escapado, o selo do status atual (as cores da lista "OS do caso"), a filha e o fio
    assert ('<li class="e-tl-os"><span class="e-tl-num">OS 16602</span><p class="e-tl-t">Troca do &lt;i&gt;chip&lt;/i&gt;'
            '</p><span class="q-st q-st--info">Em Processo</span><p class="e-tl-sub">OS filha da 16555</p>') in h
    assert ('<p class="e-fio e-fio--info e-fio--aberta" title="Criada em 03/12/2026 16:40; aberta há 3 dias">'
            '<span>03/12 16:40</span><i aria-hidden="true"></i><b>3 dias</b><i aria-hidden="true"></i>'
            '<span class="e-fio-hoje">hoje</span></p>') in h
    assert '<span class="q-st q-st--ok">Concluída</span>' in h
    assert ('<span>13/08 14:17</span><i aria-hidden="true"></i><b>2 h</b><i aria-hidden="true"></i><span>16:21</span>'
            in h)
    assert '<span class="q-st q-st--des">Cancelada</span>' in h and 'class="e-fio e-fio--des"' in h
    # só o fim: a frase, sem fio
    assert '<p class="e-fio e-fio--so" title="Concluída em 22/11/2026 10:00">concluída em 22/11 10:00</p>' in h
    assert "Fracttal</b>" in h and "criada às" not in h


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_o_fio_pela_metade_no_node():
    """Só a abertura (o fim sem hora na cópia): "criada em ..."; sem status, sem "hoje"; sem nada, sem fio."""
    base = {"tipo": "os", "iso": "x", "quando": "q", "titulo": "t", "status": "Concluída", "filha_de": "", "quem": "",
            "texto": "", "url": "", "destaques": [], "duracao": "", "fim_em": ""}
    passos = [dict(base, os="1", abriu_em="23/06 08:00", fim_tipo="concluida", fio="Criada em 23/06/2026 08:00"),
              dict(base, os="2", status="", abriu_em="01/09 09:00", fim_tipo="", fio="Criada em 01/09/2026 09:00"),
              dict(base, os="3", abriu_em="", fim_tipo="", fio=""),
              dict(base, os="4", abriu_em="04/08 08:49", fim_em="11/08", duracao="", fim_tipo="concluida", fio="f")]
    g = {"linha_do_tempo": [{"ciclo": 0, "nome": "Histórico no Fracttal", "sub": "antes do caso · 4 OS",
                             "voltou_em": None, "passos": passos}]}
    script = """
    require(process.argv[1]);
    const E = globalThis.EtmCasos, g = JSON.parse(process.argv[2]);
    process.stdout.write(JSON.stringify(E.htmlLinha(g)));
    """
    h = _no_node(script, json.dumps(g))
    assert '<p class="e-fio e-fio--so" title="Criada em 23/06/2026 08:00">criada em 23/06 08:00</p>' in h
    assert '<p class="e-fio e-fio--so" title="Criada em 01/09/2026 09:00">criada em 01/09 09:00</p>' in h
    assert h.count('class="e-fio') == 3 and "hoje" not in h and '<span class="q-st q-st--des">sem leitura</span>' in h
    # as duas pontas sem a duração: o fio sem o meio
    assert '<span>04/08 08:49</span><i aria-hidden="true"></i><span>11/08</span>' in h


def test_o_css_do_estilo_a():
    """Sem trilho e sem bolinhas; a data e o nº numa coluna mono; o fio com as pontas, tracejado na aberta; a 480 px o nº
    e o selo da OS na mesma linha e o título e o fio com a largura toda."""
    css = (JS.parent / "etm.css").read_text(encoding="utf-8").replace("\r\n", "\n")

    def regra(sel):
        return css.split("\n" + sel + "{", 1)[1].split("}", 1)[0]
    assert ".e-tl-p" not in css and "border-left:2px" not in regra(".e-tl")
    assert "grid-template-columns:84px minmax(0,1fr) auto" in regra(".e-tl>li")
    assert "var(--font-mono)" in regra(".e-tl-q") and "var(--font-mono)" in regra(".e-tl-num")
    assert "grid-column:3" in regra(".e-tl-os>.q-st")
    assert "border-top-style:dashed" in regra(".e-fio--aberta i")
    estreita = css.split("@media (max-width:480px){\n  .e-tl>li{", 1)[1].split("\n}", 1)[0]
    assert ".e-tl>li.e-tl-os{grid-template-columns:minmax(0,1fr) auto}" in estreita
    assert ".e-tl-os .e-tl-t{grid-column:1 / -1;grid-row:2" in estreita
    assert ".e-tl-os .e-tl-sub,.e-tl-os .e-fio{grid-column:1 / -1}" in estreita
