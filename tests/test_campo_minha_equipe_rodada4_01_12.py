"""Minha equipe, rodada 4 (01/12/2026): os rótulos com a unidade, o Backlog com o filtro de tipo, o "⋯" das OS pausadas e
o "Pedir a um setor" mais rápido. (O espaço único entre tudo e os cabeçalhos fixos na rolagem são CSS: provados pela
geometria no Edge sem janela, relatório de 01/12/2026; aqui, a regra do CSS.)

Levi, 01/12/2026:
- "E esse 28 é o quê? [...] A pessoa não deve ficar tentando adivinhar 71 o quê [...] Tem escrito 23,9 horas programadas,
  9 criadas após o plano, 9 o quê? OS, tarefas [...] bota tarefas ali no mesmo tamanho de fonte do horas programadas, do
  lado [...] E branco.";
- "Tem muita zeladoria em backlog administrativa [...] eu gostaria de que ele pudesse selecionar o tipo de tarefa [...] E
  ficar mostrando sem essas administrativas e zeladoria [...] se ele quiser ver, ele vai lá e filtra.";
- "ao passar o mouse poderia aparecer os 3 pontos aqui, que ele clica e manda voltar para a programação [...] algo
  parecido com o que acontece na parte de PCM fora da programação";
- "poderia abrir mais rápido, já que é um processo interno do Nexus."

Fixtures: as da Minha equipe (`pagina`: Ciclano Chefe é o Responsável O&M da Altair e da Brodowski 1) e as das demandas
(`cena`). Nomes de mentira (repositório público)."""
import json
from pathlib import Path

import pytest
from test_campo_minha_equipe_01_12 import PESSOA, motivos  # noqa: F401
from test_campo_minha_equipe_30_11 import (ALTAIR, BRODOWSKI, CICLANO, URL, _html, _tarefa_gestao,  # noqa: F401
                                           pagina)
from test_campo_minha_equipe_rodada3_01_12 import rondas, tecnicos  # noqa: F401
from test_campo_responsaveis import banco, tela  # noqa: F401  (fixtures)
from test_pcm_publicar import _no_setor, _pessoa

from nexus.cadastro import setor_ids as SID
from nexus.campo import minha_equipe as ME
from nexus.pcm import motivos as M
from nexus.pcm import quadro as Q

RAIZ = Path(__file__).resolve().parents[1]
VOLTAR = URL + "/fora/voltar"
CONFIRMA = "A tarefa volta para a programação na próxima geração."
FRACTTAL = "Pausada no Fracttal: retome a OS pelo App ou pelo Fracttal"


@pytest.fixture(autouse=True)
def _copia_limpa(monkeypatch):
    """A cópia curta das tarefas sem usina do cadastro (o aviso do administrador no sino) é uma por processo: cada página
    aberta aqui a grava, e ela vazava para os testes seguintes (o sino do administrador do test_comando_demandas)."""
    from nexus.torres.campo import minha_equipe_tela as MET
    monkeypatch.setattr(MET, "_SEM_USINA", {"n": 0, "semana": "", "dia": None, "hora": ""}, raising=False)


def _css(nome="campo.css"):
    return (RAIZ / "nexus" / "static" / nome).read_text(encoding="utf-8")


def _js():
    return (RAIZ / "nexus" / "static" / "minha-equipe.js").read_text(encoding="utf-8")


def _regra(css, seletor):
    return css.split(seletor + "{", 1)[1].split("}", 1)[0]


def _cabs(html):
    """Os cabeçalhos dos dias, na ordem (com os espaços juntados)."""
    return [" ".join(c.split("</header>", 1)[0].split()) for c in html.split('<header class="q-col-cab">')[1:]]


def _bloco(html, ancora):
    """O trecho de um bloco: do id do título até o fim da seção dele."""
    i = html.index(ancora)
    return html[i:html.index("</section>", i)]


# ── 1. os rótulos com a unidade ──────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def com_criacao(app, pagina):
    """A semana com a data de criação das OS: a 19540 (terça) e a 19533 (segunda) criadas depois que o plano fechou (a
    partir do sábado 03/10), as outras antes."""
    f = Path(app.config["NEXUS_PCM_FONTE"])
    d = json.loads(f.read_text(encoding="utf-8"))
    for r in d["semanas"][0]["rows"]:
        r["dataCriacao"] = "2026-10-04 09:00:00" if r["os_id"] in ("19540", "19533") else "2026-09-20 09:00:00"
    f.write_text(json.dumps(d), encoding="utf-8")


def test_o_cabecalho_do_dia_diz_tarefas(com_criacao, logado):
    """O número solto vira "N tarefas" (a unidade em branco, no tamanho de "horas programadas", ao lado do número), e
    "N criadas após o plano" vira "N tarefas criadas após o plano"; no singular, "tarefa"."""
    seg, ter, qua = _cabs(_html(logado, responsavel=CICLANO))[:3]
    assert '<b class="gc-num">2</b> <span class="q-col-un">tarefas</span>' in seg        # a 19533 e a 19542
    assert '<b class="gc-num">1</b> <span class="q-col-un">tarefa</span>' in ter          # a 19540
    assert '<b class="gc-num">1</b> tarefa criada após o plano' in seg
    assert '<b class="gc-num">1</b> tarefa criada após o plano' in ter
    assert '<b class="gc-num">0</b> tarefas criadas após o plano' in qua
    # a barra de carga diz a mesma coisa, no singular também
    assert 'title="1 tarefa' in ter and 'title="2 tarefas' in seg
    # o CSS: a unidade com a fonte de "horas programadas" (12 px) e a cor do texto principal do tema (nunca um branco cravado)
    un = _regra(_css("pcm.css"), ".q-col-un")
    assert "12px" in un and "color:var(--tinta)" in un and "#fff" not in un.lower()
    assert "font-size:12px" in _regra(_css("pcm.css"), ".q-col-h")


def test_o_quadro_do_pcm_ganha_a_mesma_clareza(com_criacao, logado):
    """O kanban é o mesmo template do Quadro da semana do PCM (Levi: melhoria vale para todas as abas)."""
    html = logado.get("/t/pcm/quadro?semana=2026-W41").get_data(as_text=True)
    assert '<span class="q-col-un">tarefas</span>' in html and "tarefas criadas após o plano" in html
    assert 'class="q-col-n gc-num"' not in html                    # o número solto, sem a unidade, saiu


def test_o_mais_nao_exibidas_diz_tarefas(pagina, logado, monkeypatch):
    monkeypatch.setattr(Q, "TETO_CARTOES", 1)
    html = _html(logado, responsavel=CICLANO)
    assert "+1 tarefa não exibida · mostrar todas" in html


def test_os_numeros_dos_blocos_tem_a_unidade(motivos, logado):
    """O número de cada bloco com a unidade dele (OS ou tarefas), em vez do número solto."""
    html = _html(logado, responsavel=CICLANO)
    pausadas = _bloco(html, 'id="me-b-pausadas"').split("</header>", 1)[0]
    assert '<span class="me-n"><b class="gc-num">4</b> <span class="me-n-un">OS</span></span>' in pausadas
    backlog = _bloco(html, 'id="me-b-backlog"').split("</header>", 1)[0]
    assert '<b class="gc-num" data-me-bk-n>1</b> <span class="me-n-un">OS</span>' in backlog
    atrasadas = _bloco(html, 'id="me-b-atrasadas"').split("</header>", 1)[0]
    assert '<span class="me-n-un">tarefas</span>' in atrasadas
    fora = html.split('<section class="me-fora"', 1)[1].split("</header>", 1)[0]
    assert '<b class="gc-num">2</b> <span class="me-n-un">tarefas</span>' in fora


def test_as_rondas_do_tecnico_dizem_usinas(pagina, rondas, tecnicos, logado):
    lado = _html(logado, responsavel=CICLANO).split('<aside class="me-lado"', 1)[1].split("</aside>", 1)[0]
    assert "2 usinas sem ronda" in lado and "1 usina sem ronda" in lado
    r = ME.rondas_do_tecnico([{"usina_id": i, "usina": f"U{i}", "ronda": {"tipo": t, "dias": d}}
                              for i, t, d in ((1, "nunca", 999), (2, "sem_ronda", 9), (3, "longa_pendente", 3))])
    assert r["texto"] == "2 usinas sem ronda · 1 com a longa pendente"
    assert ME.rondas_do_tecnico([{"usina_id": 3, "usina": "U3", "ronda": {"tipo": "longa_pendente", "dias": 3}}])[
        "texto"] == "1 usina com a longa pendente"


# ── 2. o Backlog com o filtro de tipo ────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def backlog_misto(app, pagina):
    """Mais OS velhas da Altair no Radar de Backlog: uma Administrativa e duas Zeladoria (uma em caixa alta); a 18877
    (Corretiva) já vem do `pagina`."""
    g = Path(app.config["NEXUS_PCM_GESTAO_FONTE"])
    d = json.loads(g.read_text(encoding="utf-8"))
    d["tarefas"] += [dict(_tarefa_gestao(18801, ALTAIR, 50), tipo="Administrativa"),
                     dict(_tarefa_gestao(18802, ALTAIR, 45), tipo="Zeladoria"),
                     dict(_tarefa_gestao(18803, ALTAIR, 35), tipo="ZELADORIA")]
    g.write_text(json.dumps(d), encoding="utf-8")


def test_o_backlog_tem_o_tipo_digitavel_e_o_padrao_sem_administrativa_e_zeladoria(backlog_misto, logado):
    html = _html(logado, responsavel=CICLANO)
    bl = _bloco(html, 'id="me-b-backlog"')
    # o campo pequeno "Tipo", digitável, com a lista do Nexus (a regra de ouro: filtro sempre digitável), nunca um <select>
    assert '<label class="gc-rotulo" for="me-tipo">Tipo</label>' in bl and 'data-lista="me-tipos"' in bl
    assert "<select" not in bl
    assert f'data-padrao="{ME.SEM_ADM_ZEL}"' in bl
    tipos = json.loads(html.split('id="me-tipos">', 1)[1].split("</script>", 1)[0])
    # um nome por tipo (sem acento e sem caixa: "ZELADORIA" é a "Zeladoria"), a grafia da OS mais velha
    assert tipos == ["Sem administrativa e zeladoria", "Todos os tipos", "Administrativa", "Corretiva", "Zeladoria"]
    # cada OS leva o tipo, e as administrativas e zeladorias levam a marca que o padrão esconde (no navegador)
    assert 'data-tipo="Corretiva">' in bl
    for tipo in ("Administrativa", "Zeladoria", "ZELADORIA"):
        assert f'data-tipo="{tipo}" data-me-adm>' in bl, tipo
    # sem JavaScript, mostra todos: as quatro estão na página e o número do cabeçalho é o de todas
    assert all(f"OS {o}" in bl for o in ("18877", "18801", "18802", "18803"))
    assert '<b class="gc-num" data-me-bk-n>4</b>' in bl
    # o navegador aplica o padrão ao abrir e o número do cabeçalho acompanha (a prova no Edge sem janela)
    js = _js()
    assert "data-me-backlog" in js and "data-me-adm" in js and "data-padrao" in js and "data-me-bk-n" in js


def test_tipo_administrativa_e_zeladoria_sem_acento_e_sem_caixa():
    assert ME.adm_ou_zeladoria("Administrativa") and ME.adm_ou_zeladoria("ZELADORIA")
    assert ME.adm_ou_zeladoria(" zeladoria ") and ME.adm_ou_zeladoria("Administrativa ")
    assert not ME.adm_ou_zeladoria("Corretiva") and not ME.adm_ou_zeladoria("") and not ME.adm_ou_zeladoria(None)
    assert ME.tipos_do_backlog([{"tipo": "Zeladoria"}, {"tipo": "Corretiva"}, {"tipo": "ZELADORIA"}, {"tipo": ""}]) == [
        ME.SEM_ADM_ZEL, ME.TODOS_OS_TIPOS, "Corretiva", "Zeladoria"]


def test_sem_backlog_nao_ha_filtro(pagina, logado, monkeypatch):
    from nexus.pcm import fonte
    monkeypatch.setattr(fonte, "ler_gestao_sem_esperar", lambda cfg: None)
    bl = _bloco(_html(logado, responsavel=CICLANO), 'id="me-b-backlog"')
    assert 'id="me-tipo"' not in bl and "Lendo a Gestão PCM" in bl


# ── 3. o "⋯" das OS pausadas ─────────────────────────────────────────────────────────────────────────────────────────
def _linha_pausada(html, os_):
    bl = _bloco(html, 'id="me-b-pausadas"')
    i = bl.index(f'data-folio="{os_}"')
    return bl[bl.rfind("<li", 0, i):bl.index("</li>", i)]


def test_a_pausada_com_motivo_volta_para_a_programacao_pelo_menu(motivos, logado):
    html = _html(logado, responsavel=CICLANO)
    li = _linha_pausada(html, "19540")
    # o botão "⋯" (o ícone Phosphor, não o caractere), com o rótulo, e o menu com a ação do Fora da programação
    assert 'class="me-mais-b"' in li and "ph ph-dots-three" in li and "⋯" not in li and "..." not in li
    assert 'aria-expanded="false"' in li and 'aria-label="Mais ações da OS 19540"' in li
    assert f'action="{VOLTAR}"' in li and f"return confirm('{CONFIRMA}')" in li
    assert "Voltar para a programação" in li and 'name="responsavel" value="Ciclano Chefe"' in li
    # a seta do Pedir a um setor continua
    assert 'class="me-pedir"' in li
    # o item é o da marca do motivo: o mesmo que a tabela do Fora tira
    fora = html.split('<section class="me-fora"', 1)[1]
    item_fora = fora.split('data-folio="19540"', 1)[1].split('name="item" value="', 1)[1].split('"', 1)[0]
    assert f'name="item" value="{item_fora}"' in li
    # a do App também (a justificativa é motivo)
    assert "Voltar para a programação" in _linha_pausada(html, "19541")


def test_a_pausada_no_fracttal_diz_como_retomar_sem_botao_falso(motivos, logado):
    """Sem motivo para tirar, nada de Voltar; desde 14/12/2026 vem o Justificar (test_campo_minha_equipe_justificar_14_12)
    e a frase de como retomar. Sem o cadastro dos motivos, só a frase."""
    li = _linha_pausada(_html(logado, responsavel=CICLANO), "19533")
    assert 'class="me-mais-b"' in li and "retome a OS pelo App ou pelo Fracttal" in li
    assert "Voltar para a programação" not in li and "/fora/voltar" not in li


def test_o_menu_so_para_quem_pode_marcar(motivos, app, monkeypatch):
    c = _pessoa(app)
    _no_setor(monkeypatch, SID.PERFORMANCE)
    bl = _bloco(_html(c, responsavel=CICLANO), 'id="me-b-pausadas"')
    assert "OS 19540" in bl and "me-mais-b" not in bl and FRACTTAL not in bl
    _no_setor(monkeypatch, SID.RESPONSAVEL_UFV)
    assert "me-mais-b" in _bloco(_html(c, responsavel=CICLANO), 'id="me-b-pausadas"')


def test_voltar_pelo_menu_tira_o_motivo_e_a_pausada_sai_na_hora(motivos, logado, app):
    html = _html(logado, responsavel=CICLANO)
    li = _linha_pausada(html, "19540")
    itens = [p.split('"', 1)[0] for p in li.split('name="item" value="')[1:]]
    # o formulário da página inteira (a sem JavaScript, `_html`) leva o `v_inteira` e volta para ela (11/12/2026)
    r = logado.post(VOLTAR, data={"item": itens, "responsavel": CICLANO, "v_inteira": "1"})
    assert r.status_code == 303 and r.headers["Location"].endswith("&inteira=1")
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert "Motivo tirado da OS 19540." in html
    assert not set(itens) & set(M.vigentes(app.config, M.ler(app.config, forcar=True)))
    # a cópia da Visão do responsável ainda pode trazer a parada: a que acabou de sair não volta na lista
    assert 'data-folio="19540"' not in _bloco(html, 'id="me-b-pausadas"')
    assert 'data-folio="19541"' in _bloco(html, 'id="me-b-pausadas"')


def test_a_os_com_duas_tarefas_marcadas_tira_as_duas(motivos, logado, app):
    """A linha da pausada é uma por OS: com duas tarefas marcadas, o "Voltar" leva os dois itens e a rota tira os dois
    (a tabela do Fora, uma linha por tarefa, segue mandando um)."""
    est = M.ler(app.config)
    am = next(m["id"] for m in M.ativos(est) if m["nome"] == "Aguardando material")
    M.marcar(app.config, {"os": "19540", "codigo": "THPN-ALT100", "tarefa": "Outra tarefa da 19540", "usina": ALTAIR},
             am, "", PESSOA)
    li = _linha_pausada(_html(logado, responsavel=CICLANO), "19540")
    itens = [p.split('"', 1)[0] for p in li.split('name="item" value="')[1:]]
    assert len(itens) == 2
    r = logado.post(VOLTAR, data={"item": itens, "responsavel": CICLANO})
    assert r.status_code == 303
    vig = M.vigentes(app.config, M.ler(app.config, forcar=True))
    assert not set(itens) & set(vig)
    html = logado.get(r.headers["Location"]).get_data(as_text=True)
    assert html.count("Motivo tirado da OS 19540.") == 1


def test_o_menu_abre_com_o_teclado_e_o_css_mostra_no_hover():
    js, css = _js(), _css()
    assert ".me-mais-b" in js and "aria-expanded" in js and "Escape" in js
    regra = _regra(css, ".me-mais-b")
    assert "opacity:0" in regra
    assert ".me-lista li:hover .me-mais-b" in css and ".me-mais-b:focus-visible" in css
    assert "@media (hover:none){.me-mais-b{opacity:1}}" in css


# ── 4. o espaço único e os cabeçalhos fixos (a regra do CSS; a geometria foi no navegador) ──────────────────────────
def test_um_espaco_so_entre_tudo():
    css = _css()
    assert "--me-vao:10px" in css
    assert "gap:var(--me-vao)" in _regra(css, ".me-pagina .q-quadro")
    assert "margin-top:var(--me-vao)" in _regra(css, ".me-nc")
    assert "gap:var(--me-vao)" in _regra(css, ".me-blocos") and "margin-top:var(--me-vao)" in _regra(css, ".me-blocos")
    assert "margin-top:var(--me-vao)" in _regra(css, ".me-fora")
    assert "column-gap:var(--me-vao)" in _regra(css, ".me-grade")


def test_os_dias_e_a_coluna_fixos_na_rolagem():
    css = _css()
    # o rolo do kanban não é mais um contêiner de rolagem SÓ nesta página (o overflow dele matava o sticky)
    assert "overflow:visible" in _regra(css, ".me-pagina .q-rolo")
    cab = _regra(css, ".me-pagina .q-col-cab")
    assert "position:sticky" in cab and "top:var(--me-topo)" in cab and "background:var(--superficie)" in cab
    lado = _regra(css, ".me-lado")
    assert "position:sticky" in lado and "top:calc(var(--me-topo) + var(--me-vao))" in lado
    assert "max-height:calc(100vh / .8 - var(--me-topo) - 2 * var(--me-vao))" in lado
    assert "overflow-y:auto" in _regra(css, ".me-lado-corpo")
    # o Quadro do PCM não muda: o rolo dele segue rolando de lado
    assert ".q-rolo{overflow-x:auto" in _css("pcm.css")


# ── 5. o "Pedir a um setor" mais rápido ──────────────────────────────────────────────────────────────────────────────
from test_comando_demandas import ANA, _cliente, cena  # noqa: E402,F401

from nexus.comando import demandas as D  # noqa: E402
import nexus.torres.comando.demandas_tela as DT  # noqa: E402

JAN = "/t/comando/conversa/usina/1/janela?aba=pedir"


def test_a_janela_nao_monta_a_caixa_de_entrada_inteira(app, cena, monkeypatch):
    """A aba Pedir só usa o formulário da Nova demanda (os temas com o prazo, os limites e os anexos): a janela não monta
    mais o contexto da Caixa de entrada (as listas de todas as abas, os temas do setor e as usinas), e a lista das
    demandas sai UMA vez por janela (eram duas)."""
    def nao_pode():
        raise AssertionError("a janela montou a Caixa de entrada inteira")
    monkeypatch.setattr(DT, "contexto", nao_pode)
    real, chamadas = D.lista, []
    monkeypatch.setattr(D, "lista", lambda *a, **k: chamadas.append(1) or real(*a, **k))
    h = _cliente(app, ANA).get(JAN).get_data(as_text=True)
    pedir = h.split('data-pu-seg-painel="pedir"', 1)[1].split('data-pu-seg-painel="demandas"', 1)[0]
    assert "data-pu-dm-nova" in pedir and "Dado que não bate" in pedir and 'name="novo_id" value="d' in pedir
    assert len(chamadas) == 1


def test_a_copia_curta_da_nova_demanda(app, cena, monkeypatch):
    """O que é igual para todas as usinas (os temas com o prazo) fica numa cópia curta: a 2ª janela não refaz os temas; o
    livro que muda (um tema novo) ou o dia que vira refazem. O `novo_id` é sempre novo (o 2º envio do mesmo formulário
    não grava outra demanda: cada janela tem o dela)."""
    real, chamadas = D.temas, []
    monkeypatch.setattr(D, "temas", lambda *a, **k: chamadas.append(1) or real(*a, **k))
    c = _cliente(app, ANA)
    ids = []
    for n in (1, 1):
        h = c.get(JAN).get_data(as_text=True)
        ids.append(h.split('name="novo_id" value="', 1)[1].split('"', 1)[0])
        assert len(chamadas) == n
    assert ids[0] != ids[1]
    with app.test_request_context():
        D.salvar_tema(1, "Relatório do cliente", 3, {"email": "juliana@exemplo.test", "nome": "Juliana Prado"})
    chamadas.clear()
    h = c.get(JAN).get_data(as_text=True)
    assert "Relatório do cliente" in h and len(chamadas) == 1
    # a janela é a mesma de antes: o mesmo formulário, com a usina fixa e o prazo do tema
    pedir = h.split('data-pu-seg-painel="pedir"', 1)[1].split('data-pu-seg-painel="demandas"', 1)[0]
    assert 'name="usinas" value="1" data-dm-f-usina-fixa' in pedir and 'data-ate="' in pedir


def test_o_pedir_da_minha_equipe_pre_carrega_a_janela():
    """A janela pré-carregada ao passar o mouse (ou focar) na seta, guardada no navegador por pouco tempo e usada UMA vez
    (o formulário leva o `novo_id` dele: dois envios do mesmo formulário viram uma demanda só)."""
    js = _js()
    assert "mouseenter" in js and "focusin" in js and "PRE_VALIDADE" in js
    assert "delete pre[" in js


def test_a_janela_so_fecha_no_clique_que_comeca_e_termina_fora_dela():
    """O `ev.target === jan` sozinho fechava a janela do Pedir também no clique no respiro da caixa e no soltar de um
    arrasto que começou dentro dela (escolher a opção de uma lista digitável): agora só o clique que começa (pointerdown)
    E termina fora da caixa fecha. A prova com o mouse do Edge sem janela está no relatório de 01/12/2026."""
    js = _js()
    assert "if (ev.target === jan) { jan.close(); return; }" not in js
    assert "document.addEventListener('pointerdown'" in js and "comecouFora && foraDaCaixa(ev)" in js
