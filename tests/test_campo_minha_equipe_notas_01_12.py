"""Minha equipe: as Anotações do responsável e a barra de filtros compacta (01/12/2026).

Levi, 01/12/2026: "eu queria que a gente conseguisse incluir atividades avulsas. E aí ela não precisa ser nada sério. Tipo
assim, o cara bota lá a equipe, a usina e um título só. Se ele quiser, ele coloca alguma observação também [...] a gente
pode incluir como notas do supervisor, que ficaria em cima na parte da programação [...] mostrando só o título. E aí,
quando ele clica, aparece mesmo um formatinho de nota, de um bloco de notas"; "Nessa parte de filtro de equipe usina, a
gente deixa pequenininho, para ficar no mesmo estilo do histórico de OS Creator, e aí a gente abre espaço para um botão";
"quando [...] ele estiver nesse turno [...] vai aparecer [...] ao lado direito, extremo lado direito, [...] um lembrete
para ele, daquela atividade [...] E aí depois se perde. Aí ele pode até ver um histórico".

Levi, 02/12/2026 (a faixa saiu): "eu queria não que ela aparecesse uma barra em cima dos dias. Eu queria que ela
entrasse, entre aspas, na programação semanal e ela ficasse ali no topo [...] Fica na mesma estrutura do Kanban"; "depois
de excluir a anotação, apareceu a anotação excluída, e aí ficou lá, não sumiu essa notificação".

O que estes testes seguram:
- criar, editar e excluir (o livro só acrescenta: cada um é um evento; o excluído sai do kanban e do histórico);
- o texto cifrado no banco: a linha gravada não tem o título, a anotação nem o nome em claro;
- cada nota no topo da coluna do dia dela no kanban (antes das tarefas, sem arrastar, fora das contas do dia), com o
  note-pencil, o título, "usina · equipe" e o turno; só as da semana mostrada e só as do responsável da página; o dia sem
  coluna (o sábado) vai no topo da última coluna antes dele, com o dia escrito; o Quadro do PCM não ganha nota;
- o aviso de sucesso marcado para sumir sozinho (e o parâmetro do endereço que o trouxe), o de erro com o ×;
- o lembrete no turno certo (a régua do Quadro do PCM, horário de Brasília) e fora dele, a noite que passa da meia-noite;
- o histórico (as notas cujo turno acabou, da mais nova para a mais velha);
- quem grava: o login de pessoa; quem edita e exclui: o autor ou o administrador; o cliente leva 403; o POST de outro site
  é recusado;
- a usina preenche a equipe (o mapa no HTML, que o JS lê);
- a barra de filtros compacta, no padrão do Histórico de OS (a busca, o botão Filtros com o painel e as etiquetas), sem
  nenhum <select>, com o botão "Anotações do responsável".

Levi, 02/12/2026 (salvar na hora): "está demorando muito para salvar as anotações. Acho que demorou uns 20 segundos para
salvar uma coisa que é pouco dado, simples, e é um processo interno, não depende de API nenhuma, então tem que ser meio
que instantâneo". O POST confere e põe a linha cifrada na fila (memória e disco) e volta na hora; um gravador por trás
grava todas as que esperam numa publicação só, tenta de novo quando o banco falha e avisa quando a conferência recusa.
Nos testes, o gravador roda NA HORA, dentro do próprio POST (a costura `_disparar`, fixture `gravador`): a página
seguinte já lê o banco, como antes. Os testes da seção 10 seguram o disparo para ver a nota pendente.

Fixtures: as da Minha equipe (`pagina`: Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1, as duas da equipe
SP Norte 01 no cadastro; a Coração 1 é do Beltrano Supervisor). Nomes de mentira (repositório público)."""
import json
import re
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import pytest
from test_campo_minha_equipe_30_11 import CICLANO, URL, _html, pagina  # noqa: F401  (fixture)
from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)
from test_campo_visao import CHAVE_CADASTRO

from nexus.cadastro.cifra import Cofre
from nexus.campo import anotacoes_responsavel as AR
from nexus.dados import catalogo, explica
from nexus.pcm import quadro as Q

RAIZ = Path(__file__).resolve().parents[1]
BRT = timezone(timedelta(hours=-3))
SALVAR, EXCLUIR, HIST = URL + "/notas/salvar", URL + "/notas/excluir", URL + "/notas/historico"
DONO = {"responsavel": CICLANO}
TITULO = "Chamar o técnico do portão"
TEXTO = "Ligar antes das 8h para combinar a peça."
BELTRANO = ("beltrano@exemplo.test", "Beltrano Supervisor")


def _em(dia: date, hh: int, mm: int = 0) -> datetime:
    """Um instante no horário de Brasília, em UTC (o `_agora` do módulo devolve UTC)."""
    return datetime(dia.year, dia.month, dia.day, hh, mm, tzinfo=BRT).astimezone(timezone.utc)


HOJE = date(2026, 10, 7)            # a quarta da W41 (o `Q.hoje` do fixture `pagina`)


@pytest.fixture
def relogio(monkeypatch):
    """O relógio das anotações: começa na manhã de hoje (09:30 de Brasília); `relogio(dia, hh, mm)` muda a hora."""
    agora = {"t": _em(HOJE, 9, 30)}
    monkeypatch.setattr(AR, "_agora", lambda: agora["t"])

    def mudar(dia, hh, mm=0):
        agora["t"] = _em(dia, hh, mm)
    return mudar


@pytest.fixture(autouse=True)
def gravador(monkeypatch):
    """A costura do gravador por trás (como o `_disparar` / `_agora` do `gestor_tela`; nunca o `threading` nem o `time` do
    processo inteiro). Por padrão o gravador roda NA HORA, dentro do próprio POST: a página seguinte já lê o banco.
    `gravador.segurar()` guarda o disparo (a nota fica pendente) e `gravador()` roda o gravador quando o teste quiser;
    `gravador.esperas` são as esperas da nova tentativa (o banco que falhou), sem dormir. A fila começa e termina vazia
    (`esquecer_fila`: a memória que um reinício perde; o disco fica)."""
    modo, disparos, esperas = {"segurar": False}, [], []

    def disparar(fn, nome):
        if modo["segurar"]:
            disparos.append(fn)
        else:
            fn()
    def esperar(s):
        esperas.append(s)
        if len(esperas) > 50:           # o gravador na hora, dentro do POST, não pode girar para sempre num teste
            raise RuntimeError("o gravador não para de falhar (teste)")
    monkeypatch.setattr(AR, "_disparar", disparar, raising=False)
    monkeypatch.setattr(AR, "_esperar", esperar, raising=False)
    esquecer = getattr(AR, "esquecer_fila", lambda: None)
    esquecer()

    def rodar():
        n = 0
        while disparos:
            disparos.pop(0)()
            n += 1
        return n
    rodar.disparos, rodar.esperas = disparos, esperas
    rodar.segurar = lambda: modo.update(segurar=True)
    yield rodar
    esquecer()


def _salvar(c, dono=CICLANO, **campos):
    dados = {"usina": "Altair", "equipe": "SP Norte 01", "titulo": TITULO, "anotacao": TEXTO,
             "dia": HOJE.isoformat(), "turno": "manha", "novo_id": uuid.uuid4().hex[:12]}
    dados.update(campos)
    return c.post(SALVAR + "?" + urlencode({"responsavel": dono}), data=dados)


def _linhas(banco):
    return banco.linhas(AR.LIVRO, AR.ABA)


def _kanban(html) -> dict:
    """{o dia da coluna: o HTML da coluna} do kanban da página."""
    quadro = html.split('<div class="q-quadro"', 1)[1]
    return dict(re.findall(r'<section class="q-col" data-dia="(\w+)"(.*?)</section>', quadro, re.S))


_NOTA = re.compile(r'<button type="button" class="q-cartao mn-cartao[^"]*"[^>]*>(.*?)</button>', re.S)


def _notas_no_kanban(html) -> dict:
    """{o dia da coluna: [o texto de cada cartão de nota, na ordem]}, só das colunas com nota."""
    out = {}
    for dia, col in _kanban(html).items():
        textos = [" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in _NOTA.findall(col)]
        if textos:
            out[dia] = textos
    return out


def _aviso(html, texto):
    """O aviso (`pcm-aviso`) que traz `texto`: do começo dele até o próximo aviso ou formulário."""
    i = html.index(texto)
    ini = html.rindex('<div class="pcm-aviso', 0, i)
    fim = min(x for x in (html.find('<div class="pcm-aviso', i), html.find("<form", i), len(html)) if x > 0)
    return html[ini:fim]


def _lembrete(html):
    cab = html.split('<div class="cn-cab">', 1)[1].split('<form', 1)[0]
    if "data-mn-lembrete" not in cab:
        return None
    return cab.split("data-mn-lembrete", 1)[1].split("</div>", 1)[0]


def _dados(html):
    return json.loads(html.split('id="mn-dados">', 1)[1].split("</script>", 1)[0])


def _pessoa(c, email, nome, admin=False):
    """Uma pessoa logada pelo Fracttal (sem a senha de administrador, salvo `admin`)."""
    with c.session_transaction() as s:
        s["logado"], s["admin"] = True, admin
        s["usuario"] = {"email": email, "nome": nome, "perfil": ""}
    return c


# ── 1. criar, cifrado no banco, no kanban ────────────────────────────────────────────────────────────────────────
def test_criar_grava_cifrado_e_volta_com_o_aviso(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    r = _salvar(cliente, v_equipe="SP Norte 01")
    assert r.status_code == 303
    assert r.headers["Location"] == URL + "?" + urlencode({"responsavel": CICLANO, "equipe": "SP Norte 01"})
    linhas = _linhas(banco)
    assert len(linhas) == 1
    x = linhas[0]
    assert list(x) == list(AR.CAB)
    assert (x["evento"], x["usina_id"], x["equipe_id"], x["responsavel_pessoa_id"]) == ("criou", 1, 10, 91)
    assert (x["data_id_anotacao"], x["turno"], x["usina_ligada_por"], x["equipe_ligada_por"]) == (
        20261007, "manha", "tela", "nome do cadastro")
    assert x["data_id"] == 20261007 and x["evento_em"].endswith("Z") and x["pessoa_hmac"]
    assert x["anotacao_id"] == x["id"]
    # nada em claro no banco (a API tem leitura aberta): nem o título, nem a anotação, nem quem escreveu
    bruto = json.dumps(x, ensure_ascii=False)
    for claro in ("técnico do portão", "Ligar antes", "Beltrano", "beltrano@", "SP Norte 01"):
        assert claro not in bruto, claro
    assert x["dados_cifrados"].startswith("cf1:")
    corpo = json.loads(Cofre(CHAVE_CADASTRO).decifrar(x["dados_cifrados"], f"campo/anotacoes/{x['anotacao_id']}/{x['id']}"))
    assert (corpo["titulo"], corpo["anotacao"], corpo["equipe"], corpo["quem"]) == (
        TITULO, TEXTO, "SP Norte 01", "Beltrano Supervisor")
    # copiado para outra linha, não abre (o contexto é a linha)
    with pytest.raises(Exception):
        Cofre(CHAVE_CADASTRO).decifrar(x["dados_cifrados"], f"campo/anotacoes/{x['anotacao_id']}/outro")
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "Anotação salva." in html


def test_a_nota_no_kanban_so_com_usina_equipe_titulo_e_turno(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    html = _html(cliente, responsavel=CICLANO)
    # sem notas, nenhum cartão de nota: só o botão
    assert _notas_no_kanban(html) == {} and "data-mn-novo" in html
    _salvar(cliente)
    _salvar(cliente, usina="Brodowski 1", equipe="", titulo="Ajeitar o portão", anotacao="", dia="2026-10-09",
            turno="tarde")
    _salvar(cliente, titulo="Coisa de ontem", dia="2026-10-06")
    html = _html(cliente, responsavel=CICLANO)
    # a semana da página tem as colunas de segunda a quarta (as das tarefas das usinas dele): a de ontem fica na terça
    # (é a semana mostrada), a de hoje na quarta e a de sexta, sem coluna, no topo da quarta (a última antes dela), com
    # o dia escrito. Só usina · equipe, título e turno: a equipe vazia não deixa um "·" sobrando, a anotação não aparece
    assert _notas_no_kanban(html) == {
        "ter": ["Anotação Manhã Altair · SP Norte 01 Coisa de ontem"],
        "qua": [f"Anotação Manhã Altair · SP Norte 01 {TITULO}", "Anotação sex 09/10 Tarde Brodowski 1 Ajeitar o portão"]}
    assert TEXTO not in "".join(_kanban(html).values())
    # a nota inteira (o bloco de notas) vem no dado da página, para o clique: a anotação, quem e quando
    nota = next(n for n in _dados(html)["notas"] if n["titulo"] == TITULO)
    assert nota["anotacao"] == TEXTO and nota["autor"] == "Beltrano Supervisor" and nota["pode"] is True
    assert nota["dia"] == "2026-10-07" and nota["turno"] == "manha" and nota["criada_txt"].startswith("07/10/2026 às ")


def test_as_notas_sao_do_responsavel_da_pagina(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente)
    assert TITULO in json.dumps(_notas_no_kanban(_html(cliente, responsavel=CICLANO)), ensure_ascii=False)
    # a Minha equipe do Beltrano (o kanban da Coração 1) não mostra a anotação da página do Ciclano
    html = _html(cliente, responsavel="Beltrano Supervisor")
    assert _kanban(html) and _notas_no_kanban(html) == {} and TITULO not in html


def test_a_nota_fica_no_topo_da_coluna_do_dia(pagina, cliente, banco, relogio):
    """Levi, 02/12/2026: "eu queria que ela entrasse [...] na programação semanal e ela ficasse ali no topo [...] Fica na
    mesma estrutura do Kanban". A nota vem antes do 1º cartão de tarefa do dia, não arrasta, não entra na fila do Quadro
    nem nas contas do cabeçalho do dia (o "N tarefas" é só das tarefas)."""
    _responsavel(cliente, *BELTRANO)
    antes = _html(cliente, responsavel=CICLANO)
    _salvar(cliente)                                    # hoje (qua 07/10), manhã: o turno de agora (09:30)
    html = _html(cliente, responsavel=CICLANO)
    qua = _kanban(html)["qua"]
    i_nota = qua.index('class="q-cartao mn-cartao')
    assert i_nota < qua.index("data-cartao=")
    cartao = qua[qua.rindex("<button", 0, i_nota):].split("</button>", 1)[0]
    # o cartão do kanban com cara de nota: o note-pencil, o título em negrito, e a do turno de agora destacada
    assert "ph-note-pencil" in cartao and f'<b class="mn-c-t" title="{TITULO}">{TITULO}</b>' in cartao
    assert "mn-cartao--agora" in cartao
    # sem arrastar e fora da fila: nada do que o pcm-quadro.js lê, nem o que a marca do técnico lê (o `[data-cartao]`).
    # Desde 11/12/2026 a nota leva a usina e a equipe dela (`data-usina-id`, `data-equipe`) para o filtro no navegador
    for attr in ("draggable", "data-cartao", "data-os", "data-pend", "data-tec-id"):
        assert attr not in cartao, attr
    assert 'data-me-f="nota" data-usina-id="1" data-equipe="sp norte 01"' in cartao
    # o clique abre o bloco de notas: a nota está no dado da página
    aid = _linhas(banco)[0]["anotacao_id"]
    assert f'data-mn-abrir="{aid}"' in cartao and aid in {n["id"] for n in _dados(html)["notas"]}
    # as contas do dia são só das tarefas: o cabeçalho, os cartões e os itens da fila são os de antes da nota
    def cab(h):
        return _kanban(h)["qua"].split("</header>", 1)[0]

    def itens(h):
        return json.loads(h.split('id="q-dados">', 1)[1].split("</script>", 1)[0])["itens"]
    assert cab(html) == cab(antes)
    assert html.count("data-cartao=") == antes.count("data-cartao=") == 4 and itens(html) == itens(antes)
    # fora do turno de agora, o destaque sai (o JS também o confere a cada minuto)
    relogio(HOJE, 13, 0)
    assert "mn-cartao--agora" not in _kanban(_html(cliente, responsavel=CICLANO))["qua"]
    # a de outra semana não entra no kanban (fica no histórico; a do futuro aparece quando a semana dela for mostrada); a
    # de sábado, sem coluna, vai no topo da última coluna antes dela, com o dia escrito
    _salvar(cliente, titulo="Da semana que vem", dia="2026-10-14")
    _salvar(cliente, titulo="Da semana passada", dia="2026-09-30")
    _salvar(cliente, titulo="Do sábado", dia="2026-10-10", turno="tarde")
    notas = _notas_no_kanban(_html(cliente, responsavel=CICLANO))
    tudo = json.dumps(notas, ensure_ascii=False)
    assert "Da semana que vem" not in tudo and "Da semana passada" not in tudo
    assert notas["qua"][-1] == "Anotação sáb 10/10 Tarde Altair · SP Norte 01 Do sábado"


def test_a_nota_vai_para_a_semana_dela():
    """A conta pura (`minha_equipe_notas.no_kanban`): a nota entra na coluna do dia dela só se o dia é da semana
    mostrada; o dia sem coluna vai na última coluna antes dele (sem nenhuma antes, na primeira), com o dia escrito."""
    from nexus.torres.campo import minha_equipe_notas as MN
    seg = date(2026, 10, 12)                            # a W42

    def nota(i, dia):
        return {"id": i, "dia": dia, "dia_txt": "x", "titulo": i}
    notas = [nota("a", "2026-10-07"), nota("b", "2026-10-12"), nota("c", "2026-10-14"), nota("d", "2026-10-15"),
             nota("e", "2026-10-18"), nota("f", "2026-10-19")]
    por_dia = MN.no_kanban(notas, seg, ["ter", "qui"])
    assert {d: [(x["id"], x["outro_dia"]) for x in xs] for d, xs in por_dia.items()} == {
        "ter": [("b", "seg 12/10"), ("c", "qua 14/10")], "qui": [("d", ""), ("e", "dom 18/10")]}
    assert MN.no_kanban(notas, None, ["ter"]) == {} and MN.no_kanban(notas, seg, []) == {}


def test_o_quadro_do_pcm_nao_ganha_notas(app, logado, tmp_path, monkeypatch):
    """O kanban é o mesmo do Quadro do PCM (`pcm/_quadro_kanban.html`): a nota entra SÓ pela `me_notas_por_dia`, que só a
    Minha equipe define. No Quadro do PCM a variável não existe e nada muda."""
    from flask import render_template
    from test_pcm_quadro_pedacos_30_11 import _pagina
    html = _pagina(app, logado, tmp_path, monkeypatch)
    assert "mn-cartao" not in html and "data-mn-abrir" not in html and "ph-note-pencil" not in html
    linha = {"os_id": "9", "tarefa": "T", "usina": "Usina 1 - SP", "tipo": "Corretiva", "dia": "Segunda-feira",
             "h_ini": "08:00", "duracao": 1, "vezes": 1}
    q = Q.montar({"week": "2026-W42", "rows": [linha], "pendentes": []}, [], {})
    x = {"id": "abcdef012345", "titulo": "Chamar o técnico", "usina": "Altair", "equipe": "SP Norte 01",
         "turno": "manha", "turno_rot": "manhã", "outro_dia": "", "agora": False}
    with app.test_request_context("/t/pcm/quadro"):
        sem = render_template("pcm/_quadro_kanban.html", q=q, url_todos="/x")
        com = render_template("pcm/_quadro_kanban.html", q=q, url_todos="/x", me_notas_por_dia={"seg": [x]})
    assert "mn-cartao" not in sem
    assert com.index('class="q-cartao mn-cartao') < com.index("data-cartao=")
    assert re.sub(r"\s+", " ", com).count("Chamar o técnico") >= 1


def test_a_usina_tem_de_ser_do_responsavel_e_o_titulo_e_obrigatorio(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    for campos, erro in (({"usina": "Coração 1"}, "Escolha a usina na lista"),
                         ({"titulo": "  "}, "Escreva o título"),
                         ({"titulo": "x" * 121}, "O título passou de 120 caracteres"),
                         ({"anotacao": "y" * 1001}, "A anotação passou de 1.000 caracteres"),
                         ({"turno": "madrugada"}, "Escolha o turno"),
                         ({"dia": "ontem"}, "Escolha o dia")):
        r = _salvar(cliente, **campos)
        assert r.status_code == 303, campos
        assert erro in cliente.get(r.headers["Location"]).get_data(as_text=True), campos
    assert _linhas(banco) == []
    # a grafia da lista não importa: "altair" é a Altair
    _salvar(cliente, usina="altair")
    assert _linhas(banco)[0]["usina_id"] == 1


# ── 2. editar e excluir ──────────────────────────────────────────────────────────────────────────────────────────
def test_editar_e_excluir(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente)
    aid = _linhas(banco)[0]["anotacao_id"]
    r = _salvar(cliente, anotacao_id=aid, titulo="Chamar o eletricista", equipe="Equipe avulsa", turno="tarde")
    assert r.status_code == 303
    linhas = _linhas(banco)
    assert [l["evento"] for l in linhas] == ["criou", "editou"] and linhas[1]["anotacao_id"] == aid
    # a equipe digitada que não é do cadastro vai sem id (não liga = vazio), e o texto, cifrado
    assert linhas[1]["equipe_id"] in (None, "") and linhas[1]["equipe_ligada_por"] in (None, "")
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert _notas_no_kanban(html) == {"qua": ["Anotação Tarde Altair · Equipe avulsa Chamar o eletricista"]}
    nota = next(n for n in _dados(html)["notas"] if n["id"] == aid)
    assert nota["editada_txt"].startswith("editada por Beltrano Supervisor em 07/10/2026")
    # o Salvar e o Excluir da mesma página levam códigos diferentes (o 2º não é tomado pelo envio repetido do 1º)
    codigos = re.findall(r'name="novo_id" value="([0-9a-f]{12})"', html)
    assert len(codigos) == 2 and len(set(codigos)) == 2
    r = cliente.post(EXCLUIR + "?" + urlencode(DONO), data={"anotacao_id": aid, "novo_id": uuid.uuid4().hex[:12]})
    assert r.status_code == 303
    assert [l["evento"] for l in _linhas(banco)] == ["criou", "editou", "excluiu"]
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "Anotação excluída." in html and _notas_no_kanban(html) == {}
    assert "Chamar o eletricista" not in cliente.get(HIST, query_string=DONO).get_data(as_text=True)


def test_o_mesmo_envio_duas_vezes_nao_duplica(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente, novo_id="abcdef012345")
    _salvar(cliente, novo_id="abcdef012345")
    assert len(_linhas(banco)) == 1


def test_so_o_autor_ou_o_administrador_edita_e_exclui(app, pagina, banco, relogio):
    autor = _pessoa(app.test_client(), "autor.teste@exemplo.test", "Autor Teste")
    _salvar(autor)
    aid = _linhas(banco)[0]["anotacao_id"]
    # outra pessoa (sem ser administrador): vê a nota sem Editar e Excluir, e não grava
    outra = _pessoa(app.test_client(), "outra.pessoa@exemplo.test", "Outra Pessoa")
    html = _html(outra, responsavel=CICLANO)
    assert next(n for n in _dados(html)["notas"] if n["id"] == aid)["pode"] is False
    r = _salvar(outra, anotacao_id=aid, titulo="Trocado por outra pessoa")
    assert "Só quem escreveu a anotação ou o administrador" in outra.get(r.headers["Location"]).get_data(as_text=True)
    outra.post(EXCLUIR + "?" + urlencode(DONO), data={"anotacao_id": aid, "novo_id": uuid.uuid4().hex[:12]})
    assert [l["evento"] for l in _linhas(banco)] == ["criou"]
    # o autor edita a dele
    _salvar(autor, anotacao_id=aid, titulo="Chamar o técnico amanhã")
    # o administrador (com o login de pessoa: a lista de agora, `_admin_em_dia`) edita e exclui a de outro
    app.config["NEXUS_ADMINS"] = "adm.teste@exemplo.test"
    adm = _pessoa(app.test_client(), "adm.teste@exemplo.test", "Adm Teste", admin=True)
    _salvar(adm, anotacao_id=aid, titulo="Visto pelo administrador")
    adm.post(EXCLUIR + "?" + urlencode(DONO), data={"anotacao_id": aid, "novo_id": uuid.uuid4().hex[:12]})
    assert [l["evento"] for l in _linhas(banco)] == ["criou", "editou", "editou", "excluiu"]


# ── 3. quem grava ────────────────────────────────────────────────────────────────────────────────────────────────
def test_sem_login_de_pessoa_nao_grava(pagina, logado, banco, relogio):
    """A senha de administrador não diz quem é a pessoa (como o "Pedir a um setor")."""
    html = _html(logado, responsavel=CICLANO)
    assert "Anotar exige o login de pessoa (Microsoft ou Fracttal)" in html
    r = _salvar(logado)
    assert "Anotar exige o login de pessoa" in logado.get(r.headers["Location"]).get_data(as_text=True)
    assert _linhas(banco) == []


def test_o_cliente_leva_403(pagina, cliente, banco, relogio, monkeypatch):
    """A conta de cliente ativa (o portão do cliente: só a tela exata dele) e, de reserva, a guarda da própria rota."""
    import time
    from nexus.auth import clientes
    monkeypatch.setattr(clientes, "conta_ativa", lambda *a, **k: True)
    with cliente.session_transaction() as s:
        s.update(logado=True, admin=False, via="cliente", cliente_id=1, cliente_ate=time.time() + 3600,
                 usuario={"email": "cliente.teste@exemplo.test", "nome": "Cliente Teste", "perfil": ""})
    assert _salvar(cliente).status_code == 403
    assert cliente.post(EXCLUIR + "?" + urlencode(DONO), data={"anotacao_id": "abc"}).status_code == 403
    assert cliente.get(HIST, query_string=DONO).status_code == 403
    assert _linhas(banco) == []


def test_a_rota_recusa_o_cliente_mesmo_sem_o_portao(app, pagina, banco, relogio):
    """A guarda de reserva das rotas (como a `abort(403)` do `montar`): chamada direta, sem o portão na frente."""
    from werkzeug.exceptions import Forbidden
    from nexus.torres.campo import minha_equipe_notas as MN
    for rota, metodo in ((MN.responsaveis_equipe_notas_salvar, "POST"), (MN.responsaveis_equipe_notas_excluir, "POST"),
                         (MN.responsaveis_equipe_notas_historico, "GET")):
        with app.test_request_context(SALVAR, method=metodo, query_string=DONO):
            from flask import session
            session.update(logado=True, via="cliente")
            with pytest.raises(Forbidden):
                rota()
    assert _linhas(banco) == []


def test_o_post_de_outro_site_e_recusado(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    dados = {"usina": "Altair", "titulo": TITULO, "dia": HOJE.isoformat(), "turno": "manha"}
    r = cliente.post(SALVAR + "?" + urlencode(DONO), data=dados, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403
    r = cliente.post(EXCLUIR + "?" + urlencode(DONO), data={"anotacao_id": "abc"},
                     headers={"Origin": "https://fora.exemplo.test"})
    assert r.status_code == 403
    assert _linhas(banco) == []


def test_responsavel_que_nao_existe_leva_404(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    assert _salvar(cliente, dono="Fulano").status_code == 404
    assert cliente.get(HIST, query_string={"responsavel": "Fulano"}).status_code == 404


# ── 4. o lembrete ───────────────────────────────────────────────────────────────────────────────────────────────
def test_a_regua_dos_turnos_e_a_do_quadro():
    """Manhã 07–12, tarde 12–17, noite 17–07 (`pcm.quadro.turno`): a régua do lembrete é a mesma, minuto a minuto, e a
    noite que passa da meia-noite é a do dia anterior."""
    rotulo = {"manha": "Manhã", "tarde": "Tarde", "noite": "Noite"}
    for m in range(24 * 60):
        hh, mm = divmod(m, 60)
        dia, turno = AR.turno_de(_em(HOJE, hh, mm))
        assert rotulo[turno] == Q.turno(f"{hh:02d}:{mm:02d}"), (hh, mm)
        assert dia == (HOJE - timedelta(days=1) if m < 7 * 60 else HOJE), (hh, mm)
        # a régua que vai ao navegador (o JS confere o turno a cada minuto) é a mesma
        cod = next(c for c, ini, fim in AR.REGUA if (ini <= m < fim if ini < fim else (m >= ini or m < fim)))
        assert cod == turno, (hh, mm)
    assert [c for c, _r in AR.TURNOS] == ["manha", "tarde", "noite"]
    assert [r for _c, r in AR.TURNOS] == list(Q.TURNOS)
    assert AR.fim_do_turno(HOJE, "noite") == datetime(2026, 10, 8, 7, 0, tzinfo=BRT)


def test_o_lembrete_no_turno_certo_e_fora_dele(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente, titulo="Da manhã")
    _salvar(cliente, titulo="Da tarde", turno="tarde")
    _salvar(cliente, titulo="Da noite", turno="noite")
    _salvar(cliente, titulo="De amanhã cedo", dia="2026-10-08")
    html = _html(cliente, responsavel=CICLANO)                         # 09:30: a manhã
    lem = _lembrete(html)
    assert lem is not None and "Da manhã" in lem and "Da tarde" not in lem and "manhã" in lem
    assert ' hidden' not in lem.split(">", 1)[0]
    # o lembrete fica no cabeçalho, à direita do título, e abre a nota
    assert 'data-mn-abrir="' in lem
    relogio(HOJE, 13, 0)
    lem = _lembrete(_html(cliente, responsavel=CICLANO))
    assert "Da tarde" in lem and "Da manhã" not in lem
    relogio(HOJE, 18, 30)
    assert "Da noite" in _lembrete(_html(cliente, responsavel=CICLANO))
    # a noite passa da meia-noite: às 02:00 do dia seguinte ainda é a noite de hoje
    relogio(HOJE + timedelta(days=1), 2, 0)
    html = _html(cliente, responsavel=CICLANO)
    assert "Da noite" in _lembrete(html) and "De amanhã cedo" not in _lembrete(html)
    # o turno passou: o lembrete some ("depois se perde"), a nota fica no histórico
    relogio(HOJE + timedelta(days=1), 7, 30)
    html = _html(cliente, responsavel=CICLANO)
    lem = _lembrete(html)
    assert "Da noite" not in lem and "De amanhã cedo" in lem
    # sem nota no turno, o espaço fica escondido (o JS o acende quando o turno vira)
    relogio(HOJE + timedelta(days=1), 13, 0)
    lem = _lembrete(_html(cliente, responsavel=CICLANO))
    assert lem is not None and ' hidden' in lem.split(">", 1)[0] and "De amanhã cedo" not in lem
    hist = cliente.get(HIST, query_string=DONO).get_data(as_text=True)
    assert "Da noite" in hist
    # o navegador confere o turno sozinho: a régua e as notas de ontem em diante vão no dado da página
    d = _dados(_html(cliente, responsavel=CICLANO))
    assert d["regua"] == [list(t) for t in AR.REGUA]
    assert {n["titulo"] for n in d["notas"]} == {"Da manhã", "Da tarde", "Da noite", "De amanhã cedo"}


# ── 5. o histórico ──────────────────────────────────────────────────────────────────────────────────────────────
def test_o_historico_das_anotacoes(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente, titulo="Antiga", dia="2026-10-01", turno="tarde")
    _salvar(cliente, titulo="Mais nova", dia="2026-10-06", turno="noite")
    _salvar(cliente, titulo="Desta manhã", dia=HOJE.isoformat(), turno="manha")
    _salvar(cliente, titulo="Da tarde de hoje", dia=HOJE.isoformat(), turno="tarde")
    relogio(HOJE, 13, 0)                                                # a manhã de hoje acabou; a tarde, não
    r = cliente.get(HIST, query_string=DONO)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    hist = r.get_data(as_text=True)
    assert "<html" not in hist
    assert "Da tarde de hoje" not in hist
    i = [hist.index(t) for t in ("Desta manhã", "Mais nova", "Antiga")]
    assert i == sorted(i)                                               # da mais nova para a mais velha
    assert TEXTO in hist and "Beltrano Supervisor" in hist
    # o link do histórico, na janela da anotação
    html = _html(cliente, responsavel=CICLANO)
    assert "Histórico das anotações" in html and f'data-mn-hist-url="{HIST}?responsavel=Ciclano+Chefe"' in html


# ── 6. a usina preenche a equipe ─────────────────────────────────────────────────────────────────────────────────
def test_a_usina_preenche_a_equipe(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    html = _html(cliente, responsavel=CICLANO)
    mapa = json.loads(html.split('id="mn-usina-equipe">', 1)[1].split("</script>", 1)[0])
    assert mapa == {"Altair": "SP Norte 01", "Brodowski 1": "SP Norte 01"}
    usinas = json.loads(html.split('id="mn-nota-usinas">', 1)[1].split("</script>", 1)[0])
    assert usinas == ["Altair", "Brodowski 1"]
    form = html.split('data-mn-form', 1)[1].split("</form>", 1)[0]
    assert 'name="usina" data-lista="mn-nota-usinas"' in form and 'name="equipe" data-lista="mn-nota-equipes"' in form
    assert 'name="titulo"' in form and 'maxlength="120"' in form and 'maxlength="1000"' in form
    assert 'type="date" name="dia" value="2026-10-07"' in form
    # o turno em botões (nunca <select>), o de agora marcado
    assert "<select" not in form
    assert re.search(r'type="radio" name="turno" value="manha"[^>]*checked', form)
    js = (RAIZ / "nexus" / "static" / "minha-equipe-notas.js").read_text(encoding="utf-8")
    assert "mn-usina-equipe" in js


# ── 7. a barra de filtros compacta ───────────────────────────────────────────────────────────────────────────────
def test_a_barra_de_filtros_compacta_sem_select(pagina, cliente, banco, relogio):
    _responsavel(cliente, *BELTRANO)
    html = _html(cliente, responsavel=CICLANO, equipe="SP Norte 01")
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert "<select" not in form
    # o padrão do Histórico de OS (fo-*): a busca com a lupa, o botão Filtros com quantos estão aplicados e o painel
    assert 'class="fo-campo fo-busca' in form and "ph-magnifying-glass" in form
    assert re.search(r'<summary class="fo-btn[^"]*"[^>]*>.*?Filtros.*?<span class="fo-badge">1</span>', form, re.S)
    assert 'class="fo-painel' in form
    # os filtros seguem digitáveis, com as mesmas listas
    assert 'id="me-eq" name="equipe" data-lista="me-equipes" value="SP Norte 01"' in form
    assert 'id="me-us" name="usina" data-lista="me-usinas" value=""' in form
    # o botão novo, com o ícone note-pencil
    botao = form.split("data-mn-novo", 1)[1].split("</button>", 1)[0]
    assert "ph-note-pencil" in botao and "Anotações do responsável" in botao
    # a etiqueta do filtro aplicado, com o × que tira só aquele (na página inteira, a sem JavaScript, o × a mantém:
    # 11/12/2026, a página leve virou o padrão)
    etq = html.split('class="fo-etiquetas', 1)[1].split("</div>", 1)[0]
    assert "SP Norte 01" in etq and 'href="/t/campo/responsaveis/equipe?responsavel=Ciclano+Chefe&amp;inteira=1"' in etq
    css = (RAIZ / "nexus" / "static" / "minha-equipe-notas.css").read_text(encoding="utf-8")
    assert ".me-fs" in css and ".mn-papel" in css
    assert "minha-equipe-notas.css" in html and "minha-equipe-notas.js" in html


def test_o_aviso_do_filtro_abre_o_painel(pagina, cliente, banco, relogio):
    """A equipe pedida que não é dele: o aviso fica à vista (o painel abre), como antes ao lado do campo."""
    _responsavel(cliente, *BELTRANO)
    html = _html(cliente, responsavel=CICLANO, equipe="Equipe Fantasma")
    form = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert re.search(r"<details[^>]*data-me-fs[^>]*\bopen\b", form)
    assert "A equipe Equipe Fantasma não é das usinas deste responsável" in form


# ── 8. o livro no catálogo, a fonte que falha ────────────────────────────────────────────────────────────────────
def test_o_livro_registrado_antes_da_1a_gravacao():
    livro = catalogo.LIVRO_POR_NOME[AR.LIVRO]
    assert livro.abas == (AR.ABA,) and livro.so_cresce == (AR.ABA,) and not livro.no_banco
    f = catalogo.POR_ID["evento_anotacao_responsavel"]
    assert f.livro == f"{AR.LIVRO} · {AR.ABA}" and f.chave == ("id",) and f.tipo == "sem_medida"
    assert f.dims["usina"][0] == f.dims["data"][0] == f.dims["equipe"][0] == f.dims["pessoa"][0] == "id"
    assert "evento_anotacao_responsavel" in explica.RESUMO and "evento_anotacao_responsavel" in explica.PARA_QUE
    # nada de texto em claro no cabeçalho: o texto livre e quem fez só em dados_cifrados
    assert not [c for c in AR.CAB if c in ("titulo", "anotacao", "equipe", "nome", "quem", "texto")]


def test_o_livro_que_nao_abre_vira_aviso(pagina, cliente, banco, relogio, monkeypatch):
    _responsavel(cliente, *BELTRANO)

    def quebrado(cfg):
        raise RuntimeError("banco fora")
    monkeypatch.setattr(AR, "linhas", quebrado)
    html = _html(cliente, responsavel=CICLANO)
    assert "Não consegui ler as anotações do responsável agora (RuntimeError)" in html
    assert html.count("data-cartao=") == 4                              # o resto da página segue



def test_a_nota_sem_usina_grava_e_aparece_sem_usina(pagina, cliente, banco, relogio):
    """Levi, 02/12/2026: "pode soltar a usina obrigatória na nota". Em branco, a nota grava sem usina e aparece só com a
    equipe, o título e o turno (sem um " · " sobrando); digitada fora da lista, segue recusada (o erro de digitação não
    vira nota sem usina calado)."""
    _responsavel(cliente, *BELTRANO)
    r = _salvar(cliente, usina="", equipe="", titulo="Ligar para o almoxarifado")
    assert r.status_code == 303
    linhas = _linhas(banco)
    assert len(linhas) == 1 and linhas[0]["usina_id"] in (None, "") and linhas[0]["usina_ligada_por"] in (None, "")
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "Ligar para o almoxarifado" in html and "usina fora das dele" not in html
    # no kanban, sem a linha "usina · equipe" (nem um "·" sobrando)
    assert _notas_no_kanban(html) == {"qua": ["Anotação Manhã Ligar para o almoxarifado"]}
    cartao = html.split('class="q-cartao mn-cartao', 1)[1].split("</button>", 1)[0]
    assert "mn-c-onde" not in cartao and "·" not in cartao


# ── 9. a faixa saiu: as notas no kanban, o histórico na janela, o aviso que some (Levi, 02/12/2026) ─────────────────
def test_sem_faixa_de_notas(pagina, cliente, banco, relogio):
    """Levi, 02/12/2026: "eu queria não que ela aparecesse uma barra em cima dos dias". A faixa saiu: o HTML, o CSS e o
    JS dela; a nota está dentro do kanban."""
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente)
    html = _html(cliente, responsavel=CICLANO)
    for velho in ("mn-faixa", "mn-chip", 'class="mn-dia"'):
        assert velho not in html, velho
    assert html.index('class="me-kanban"') < html.index('class="q-cartao mn-cartao') < html.index('class="me-blocos"')
    css = (RAIZ / "nexus" / "static" / "minha-equipe-notas.css").read_text(encoding="utf-8")
    js = (RAIZ / "nexus" / "static" / "minha-equipe-notas.js").read_text(encoding="utf-8")
    assert "mn-faixa" not in css and "mn-chip" not in css and "mn-chip" not in js
    assert ".mn-cartao" in css and "mn-cartao--agora" in js


def test_o_historico_fica_na_janela(pagina, cliente, banco, relogio):
    """O "Histórico das anotações" saiu da faixa: mora no pé do formulário do botão "Anotações do responsável", que segue
    na barra."""
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente)
    html = _html(cliente, responsavel=CICLANO)
    assert html.count("data-mn-historico") == 1
    form = html.split('id="mn-form"', 1)[1].split("</dialog>", 1)[0]
    rodape = form.split('class="mn-rodape"', 1)[1]
    assert "data-mn-historico" in rodape and "Histórico das anotações" in rodape
    barra = html.split("data-me-filtros", 1)[1].split("</form>", 1)[0]
    assert "data-mn-novo" in barra and "Anotações do responsável" in barra


def test_o_aviso_de_sucesso_e_marcado_para_sumir(pagina, cliente, banco, relogio):
    """Levi, 02/12/2026: "depois de excluir a anotação, apareceu a anotação excluída, e aí ficou lá, não sumiu essa
    notificação. Bora tomar cuidado para não deixar muita coisa ocupando espaço à toa". Todo aviso de SUCESSO da página
    leva a marca que o JS lê para tirá-lo em ~4 s (`data-me-some`) e, se veio pelo endereço, os parâmetros que o
    trouxeram (`data-me-url`, que o replaceState tira); o de ERRO fica, com o ×."""
    _responsavel(cliente, *BELTRANO)
    # a anotação (na sessão): o ok some, o erro fica com o ×
    r = _salvar(cliente)
    ok = _aviso(cliente.get(r.headers["Location"]).get_data(as_text=True), "Anotação salva.")
    assert "pcm-aviso--ok" in ok and "data-me-some" in ok and 'role="status"' in ok and "data-me-url" not in ok
    r = _salvar(cliente, titulo="  ")
    erro = _aviso(cliente.get(r.headers["Location"]).get_data(as_text=True), "Escreva o título")
    assert "pcm-aviso--critico" in erro and "data-me-some" not in erro
    x = re.compile(r'<button type="button" class="me-aviso-x" data-me-aviso-x aria-label="Fechar o aviso"[^>]*>&times;'
                   r'</button>')
    assert x.search(erro)
    # o Gravar da fila do Quadro (feito, n, o da ordem do dia, commit) e a Nova demanda (ok / erro), pelo endereço
    ok = _aviso(_html(cliente, responsavel=CICLANO, feito="aplicado", n="2", commit="abc1234"), "2 linhas gravadas")
    assert "data-me-some" in ok and 'data-me-url="feito n o commit"' in ok
    ok = _aviso(_html(cliente, responsavel=CICLANO, ok="Demanda enviada ao PCM."), "Demanda enviada ao PCM.")
    assert "data-me-some" in ok and 'data-me-url="ok"' in ok
    erro = _aviso(_html(cliente, responsavel=CICLANO, erro="A demanda não foi enviada."), "A demanda não foi enviada.")
    assert "data-me-some" not in erro and 'data-me-url="erro"' in erro and x.search(erro)
    # o "Voltar para a programação" (na sessão)
    for tipo, texto in (("ok", "A tarefa volta para a programação."), ("erro", "A tarefa não voltou.")):
        with cliente.session_transaction() as s:
            s["minha_equipe_fora_aviso"] = {"ok": "", "erro": "", tipo: texto}
        av = _aviso(_html(cliente, responsavel=CICLANO), texto)
        assert ("data-me-some" in av) == (tipo == "ok") and bool(x.search(av)) == (tipo == "erro")
    # o JS: um lugar só, ~4 s, o replaceState e o ×
    js = (RAIZ / "nexus" / "static" / "minha-equipe-notas.js").read_text(encoding="utf-8")
    assert "[data-me-some]" in js and "4000" in js and "history.replaceState" in js and "[data-me-aviso-x]" in js
    assert "transition" not in js and "animate" not in js


# ── 10. salvar na hora, o livro grava por trás (Levi, 02/12/2026) ────────────────────────────────────────────────────
ATRASO_S = 20           # o `publicar` no ar: listar os livros, conferir o "só cresce", o sync-xlsx e reler, ~20 s
MARCA = "gravando…"


def _publicar_contado(monkeypatch, falhas=()):
    """O `publicar` da casa, contado; as primeiras chamadas levantam as exceções de `falhas` (o banco fora, a trava do
    livro que só cresce com a listagem incompleta, a contagem que não bateu): nada é gravado nelas."""
    real, chamadas = AR.livros.publicar, []

    def publicar(livro, *a, **k):
        chamadas.append(livro)
        if len(chamadas) <= len(falhas):
            raise falhas[len(chamadas) - 1]
        return real(livro, *a, **k)
    monkeypatch.setattr(AR.livros, "publicar", publicar)
    return chamadas


def _cartao(html, titulo):
    """O cartão do kanban da nota com o `titulo` (o HTML dele), ou None."""
    for col in _kanban(html).values():
        for m in re.finditer(r'<button type="button" class="q-cartao mn-cartao[^"]*"[^>]*>.*?</button>', col, re.S):
            if f">{titulo}</b>" in m.group(0):
                return m.group(0)
    return None


def _fila(app):
    return json.loads(AR.arquivo_da_fila(app.config).read_text(encoding="utf-8"))


def test_salvar_responde_na_hora_e_grava_por_tras(pagina, cliente, banco, relogio, monkeypatch):
    """O `publicar` dublado leva até `ATRASO_S` (o que o banco leva no ar), e o gravador é uma thread de verdade (pela
    costura `_disparar`). O POST volta muito antes do banco, a página seguinte já mostra a nota com o "gravando…" e o banco
    ainda não a tem; o banco respondeu, ela está nele e a marca sai."""
    _responsavel(cliente, *BELTRANO)
    real, liberar = AR.livros.publicar, threading.Event()

    def publicar(*a, **k):
        liberar.wait(ATRASO_S)
        return real(*a, **k)
    monkeypatch.setattr(AR.livros, "publicar", publicar)
    threads = []

    def disparar(fn, nome):
        t = threading.Thread(target=fn, name=f"teste-{nome}", daemon=True)
        threads.append(t)
        t.start()
    monkeypatch.setattr(AR, "_disparar", disparar, raising=False)
    try:
        t0 = time.perf_counter()
        r = _salvar(cliente)
        dt = time.perf_counter() - t0
        assert r.status_code == 303
        # a folga é larga de propósito: com 0,3 s o teste media a carga do PC (308 e 379 ms em 24/12/2026), não a espera
        assert dt < ATRASO_S / 4, f"o POST levou {dt * 1000:.0f} ms com o publicar de {ATRASO_S} s"
        html = cliente.get(r.headers["Location"]).get_data(as_text=True)
        assert "Anotação salva." in html
        cartao = _cartao(html, TITULO)
        assert cartao and MARCA in cartao and "mn-cartao--gravando" in cartao
        assert next(n for n in _dados(html)["notas"] if n["titulo"] == TITULO)["gravando"] is True
        assert _linhas(banco) == [] and len(threads) == 1 and threads[0].is_alive()
    finally:
        liberar.set()
        for t in threads:
            t.join(10)
    assert not threads[0].is_alive()
    linhas = _linhas(banco)
    assert len(linhas) == 1 and linhas[0]["evento"] == "criou"
    cartao = _cartao(_html(cliente, responsavel=CICLANO), TITULO)
    assert cartao and MARCA not in cartao and "mn-cartao--gravando" not in cartao


def test_pendente_sobrevive_ao_reinicio(app, pagina, cliente, banco, relogio, gravador, tmp_path):
    """A fila mora na memória E no disco (a pasta de dados do Nexus), só com as linhas já cifradas, como vão ao banco. O
    reinício no meio perde a memória: no 1º uso (a página) ou no boot (`retomar`) as pendentes voltam do disco e o
    gravador recomeça."""
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    _responsavel(cliente, *BELTRANO)
    gravador.segurar()
    _salvar(cliente)
    assert _linhas(banco) == [] and len(gravador.disparos) == 1
    fila = _fila(app)
    assert len(fila["pendentes"]) == 1
    linha = fila["pendentes"][0]["linha"]
    assert list(linha) == list(AR.CAB) and linha["dados_cifrados"].startswith("cf1:")
    bruto = AR.arquivo_da_fila(app.config).read_text(encoding="utf-8")
    for claro in ("técnico do portão", "Ligar antes", "Beltrano", "beltrano@", "SP Norte 01"):
        assert claro not in bruto, claro
    # o reinício: a memória some (o disparo guardado era da thread que morreu junto)
    AR.esquecer_fila()
    gravador.disparos.clear()
    html = _html(cliente, responsavel=CICLANO)
    assert MARCA in (_cartao(html, TITULO) or "")
    assert len(gravador.disparos) == 1                  # o 1º uso pôs o gravador de volta
    gravador()
    gravadas = _linhas(banco)
    assert [(l["id"], l["dados_cifrados"]) for l in gravadas] == [(linha["id"], linha["dados_cifrados"])]
    assert _fila(app)["pendentes"] == []
    assert MARCA not in _cartao(_html(cliente, responsavel=CICLANO), TITULO)
    # no boot (`campo.instalar` chama o `retomar`), sem esperar a página
    _salvar(cliente, titulo="Depois do reinício")
    AR.esquecer_fila()
    gravador.disparos.clear()
    AR.retomar(app)
    assert len(gravador.disparos) == 1
    gravador()
    assert len(_linhas(banco)) == 2 and _fila(app)["pendentes"] == []


def test_falha_de_banco_tenta_de_novo_sem_perder(app, pagina, cliente, banco, relogio, gravador, tmp_path, monkeypatch):
    """O banco fora, a trava do livro que só cresce (a listagem incompleta) e a contagem que não bateu NÃO são recusa da
    conferência: a linha fica na fila e no disco, a nota segue na página com o "gravando…", e o gravador tenta de novo com
    a espera crescente (10 s, 30 s, 2 min, até 10 min)."""
    import requests
    app.config["NEXUS_DADOS"] = str(tmp_path / "dados")
    _responsavel(cliente, *BELTRANO)
    chamadas = _publicar_contado(monkeypatch, falhas=(
        requests.ConnectionError("banco fora (teste)"), AR.livros.GravacaoRecusada("listagem incompleta (teste)"),
        AR.livros.GravacaoErro("contagem diferente (teste)")))
    no_disco = []

    def esperar(s):
        gravador.esperas.append(s)
        no_disco.append(len(_fila(app)["pendentes"]))
    monkeypatch.setattr(AR, "_esperar", esperar, raising=False)
    gravador.segurar()
    _salvar(cliente)
    assert MARCA in (_cartao(_html(cliente, responsavel=CICLANO), TITULO) or "")
    gravador()
    assert gravador.esperas == [10, 30, 120] and no_disco == [1, 1, 1] and len(chamadas) == 4
    assert AR.ESPERAS_S[-1] == 600
    assert len(_linhas(banco)) == 1 and _fila(app)["pendentes"] == []
    html = _html(cliente, responsavel=CICLANO)
    assert MARCA not in _cartao(html, TITULO) and "não foi gravada" not in html


def test_recusada_vira_aviso_de_erro_e_a_nota_some(app, pagina, cliente, banco, relogio, gravador):
    """A edição passou pela cópia da página, mas, na hora de gravar, o livro relido diz que a nota foi excluída (por outro
    Nexus: o PC e o servidor gravam o mesmo livro). A linha sai da fila sem ir ao banco e vira o aviso de erro na Minha
    equipe do responsável dela (com o ×, como os erros de hoje), uma vez; a nota não finge estar no banco."""
    _responsavel(cliente, *BELTRANO)
    _salvar(cliente)                                    # gravada na hora
    aid = _linhas(banco)[0]["anotacao_id"]
    gravador.segurar()
    r = _salvar(cliente, anotacao_id=aid, titulo="Chamar o eletricista")
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "Anotação salva." in html and MARCA in (_cartao(html, "Chamar o eletricista") or "")
    # a exclusão gravada por outro Nexus, pelo caminho da casa
    fora = AR.linha_do_evento(app.config, evento="excluiu", anotacao_id=aid, eid=uuid.uuid4().hex[:12],
                              agora=AR._agora(), responsavel_pid=91, pessoa_id=None, pessoa_hmac="0" * 24,
                              quem="Adm Teste", antes={"dia": HOJE, "turno": "manha", "usina_id": 1})
    AR.acrescentar(app.config, [(fora, None)])
    gravador()
    assert [l["evento"] for l in _linhas(banco)] == ["criou", "excluiu"]
    # o aviso é da Minha equipe do responsável da nota: a do Beltrano não o mostra (nem o consome)
    assert "não foi gravada" not in _html(cliente, responsavel="Beltrano Supervisor")
    html = _html(cliente, responsavel=CICLANO)
    texto = 'A anotação "Chamar o eletricista" não foi gravada: esta anotação não existe mais nesta Minha equipe.'
    aviso = _aviso(html, texto.replace('"', "&#34;"))
    assert "pcm-aviso--critico" in aviso and 'role="alert"' in aviso and "data-me-aviso-x" in aviso
    assert "data-me-some" not in aviso
    assert _notas_no_kanban(html) == {} and "Chamar o eletricista" not in json.dumps(_dados(html), ensure_ascii=False)
    # uma vez: a página seguinte não o traz de novo
    assert "não foi gravada" not in _html(cliente, responsavel=CICLANO)


def test_varias_pendentes_numa_publicacao_so(pagina, cliente, banco, relogio, gravador, monkeypatch):
    """Criar duas, editar a 1ª (ainda pendente) e excluir a 2ª (ainda pendente): a página confere pela cópia (o livro mais
    as pendentes), um gravador só é disparado, e ele grava as quatro linhas numa publicação, na ordem."""
    _responsavel(cliente, *BELTRANO)
    chamadas = _publicar_contado(monkeypatch)
    gravador.segurar()
    _salvar(cliente, titulo="Primeira")
    _salvar(cliente, titulo="Segunda", turno="tarde")
    ids = {n["titulo"]: n["id"] for n in _dados(_html(cliente, responsavel=CICLANO))["notas"]}
    r = _salvar(cliente, anotacao_id=ids["Primeira"], titulo="Primeira editada")
    assert "Anotação salva." in cliente.get(r.headers["Location"]).get_data(as_text=True)
    r = cliente.post(EXCLUIR + "?" + urlencode(DONO), data={"anotacao_id": ids["Segunda"], "novo_id": uuid.uuid4().hex[:12]})
    html = cliente.get(r.headers["Location"]).get_data(as_text=True)
    assert "Anotação excluída." in html
    assert _notas_no_kanban(html) == {"qua": [f"Anotação {MARCA} Manhã Altair · SP Norte 01 Primeira editada"]}
    assert _linhas(banco) == [] and len(gravador.disparos) == 1 and chamadas == []
    gravador()
    assert chamadas == [AR.LIVRO]
    assert [l["evento"] for l in _linhas(banco)] == ["criou", "criou", "editou", "excluiu"]
    assert _notas_no_kanban(_html(cliente, responsavel=CICLANO)) == {
        "qua": ["Anotação Manhã Altair · SP Norte 01 Primeira editada"]}
