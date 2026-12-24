"""O Painel sem a barra Por responsável / Painel / Visão geral, com os botões ao lado do Exportar relatório
(Levi, 30/11/2026: "tirar esse botão de visão do responsável, porque tem por responsável, painel e visão geral [...]
acrescentar do lado desse exportar relatório, sempre do lado esquerdo [...] exportar relatório a gente deixa do direito")."""
import re
from pathlib import Path

from test_campo_responsaveis import _responsavel, banco, tela  # noqa: F401  (fixtures)

BASE = "/t/campo/responsaveis"


def _rotulos(html):
    """Os rótulos dos botões do grupo `pn-acoes`, na ordem em que aparecem."""
    m = re.search(r'<div class="(?:pn|rd)-acoes">(.*?)</div>', html, re.S)
    assert m, "o grupo de botões não está na página"
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()
            for x in re.findall(r"<(?:a|button)\b.*?</(?:a|button)>", m.group(1), re.S)]


def test_sem_a_barra(tela, logado, cliente):
    for q in ("?responsavel=Ciclano+Chefe", "?responsavel=Ciclano+Chefe&modo=geral", "", "?modo=painel&responsavel=*",
              "?responsavel=*&modo=geral"):
        html = logado.get(BASE + q).get_data(as_text=True)
        assert 'class="cn-seg" aria-label="Visão"' not in html, q
    html = _responsavel(cliente).get(BASE).get_data(as_text=True)
    assert 'class="cn-seg" aria-label="Visão"' not in html and ">Por responsável" not in html


def test_os_botoes_de_cada_tela(tela, logado):
    painel = logado.get(BASE + "?responsavel=Ciclano+Chefe").get_data(as_text=True)
    assert 'class="pn"' in painel
    assert _rotulos(painel) == ["Visão em tabela", "Equipe", "Baixar dossiê", "Exportar relatório"]  # com um responsável: sem o Por responsável
    geral = logado.get(BASE + "?responsavel=Ciclano+Chefe&modo=geral").get_data(as_text=True)
    assert 'class="cr-gr"' in geral and _rotulos(geral) == ["Painel", "Equipe"]
    cartoes = logado.get(BASE).get_data(as_text=True)
    assert 'class="rs-t cn-ordenavel"' in cartoes and _rotulos(cartoes) == ["Painel", "Visão em tabela"]
    # com "Todos" não há um responsável: sem o botão da equipe
    todos = logado.get(BASE + "?modo=painel&responsavel=*").get_data(as_text=True)
    assert "Equipe" not in _rotulos(todos) and _rotulos(todos)[:2] == ["Por responsável", "Visão em tabela"]
    assert _rotulos(todos)[-1] == "Exportar relatório"
    # o Exportar fica na ponta direita: depois do grupo, não antes
    assert "Exportar relatório" in _rotulos(painel)[-1]


def test_os_destinos_dos_botoes(tela, logado):
    painel = logado.get(BASE + "?responsavel=Ciclano+Chefe&cliente=Thopen").get_data(as_text=True)
    grupo = re.search(r'<div class="(?:pn|rd)-acoes">(.*?)</div>', painel, re.S).group(1)
    hrefs = re.findall(r'href="([^"]*)"', grupo)
    assert any("modo=geral" in h and "responsavel=Ciclano+Chefe" in h and "cliente=Thopen" in h for h in hrefs)
    assert any(h.endswith("/t/campo/responsaveis/equipe?responsavel=Ciclano+Chefe") for h in hrefs)
    cartoes = logado.get(BASE).get_data(as_text=True)
    grupo = re.search(r'<div class="(?:pn|rd)-acoes">(.*?)</div>', cartoes, re.S).group(1)
    hrefs = re.findall(r'href="([^"]*)"', grupo)
    assert any("modo=painel" in h and "responsavel=*" in h.replace("%2A", "*") for h in hrefs)
    assert any("modo=geral" in h and "responsavel=*" in h.replace("%2A", "*") for h in hrefs)
    geral = logado.get(BASE + "?responsavel=Ciclano+Chefe&modo=geral&filtro=acomp.rondas&ver=mapa").get_data(as_text=True)
    grupo = re.search(r'<div class="(?:pn|rd)-acoes">(.*?)</div>', geral, re.S).group(1)
    painel_href = re.findall(r'href="([^"]*)"', grupo)[0]
    assert "modo=painel" in painel_href and "filtro=" not in painel_href and "ver=" not in painel_href \
        and "responsavel=Ciclano+Chefe" in painel_href


def test_minha_equipe_ou_equipe(tela, logado, cliente):
    # o administrador (sem ser responsável) no Painel de alguém: "Equipe" (o `logado` e o `cliente` são o mesmo cliente:
    # este trecho vem antes de ele virar o Beltrano)
    html = logado.get(BASE + "?responsavel=Beltrano+Supervisor").get_data(as_text=True)
    assert _rotulos(html)[1] == "Equipe"
    # o responsável logado, no Painel dele: "Minha equipe"; no de outro, o administrador e ele veem "Equipe"
    html = _responsavel(cliente).get(BASE).get_data(as_text=True)
    assert _rotulos(html) == ["Visão em tabela", "Minha equipe", "Baixar dossiê", "Exportar relatório"]
    assert "responsavel=Beltrano+Supervisor" in re.search(r'<div class="(?:pn|rd)-acoes">(.*?)</div>', html, re.S).group(1)
    html = cliente.get(BASE + "?responsavel=Ciclano+Chefe").get_data(as_text=True)
    assert _rotulos(html)[1] == "Equipe"
    # o responsável logado nunca chega à tabela comparativa
    html = _responsavel(cliente).get(BASE + "?modo=cartoes").get_data(as_text=True)
    assert 'class="rs-t cn-ordenavel"' not in html


def test_o_aviso_da_minha_equipe_sem_responsavel(tela, logado):
    html = logado.get(BASE + "?aviso=minha_equipe").get_data(as_text=True)
    assert "Escolha um responsável para abrir a Minha equipe" in html and 'role="status"' in html
    assert "Escolha um responsável para abrir a Minha equipe" not in logado.get(BASE).get_data(as_text=True)
    # o aviso só vale enquanto não há um responsável escolhido
    html = logado.get(BASE + "?aviso=minha_equipe&responsavel=Ciclano+Chefe").get_data(as_text=True)
    assert "Escolha um responsável para abrir a Minha equipe" not in html


def test_o_css_do_grupo_na_ponta_direita():
    css = (Path(__file__).resolve().parent.parent / "nexus" / "static" / "campo.css").read_text(encoding="utf-8")
    assert ".cn-filtros .pn-acoes{margin-left:auto;display:flex;gap:8px;flex-wrap:wrap}" in css
    assert ".cn-filtros .pn-exportar{margin-left:auto" not in css


def test_o_por_responsavel_segue_com_botao_quando_o_responsavel_e_todos(tela, logado, cliente):
    """Nenhuma entrada de hoje se perde (spec 30/11/2026, seção 2): com "Todos" a tabela comparativa tem o botão de volta, o
    primeiro do grupo, no Painel e na Visão geral; com um responsável escolhido, não; o responsável logado nunca o vê."""
    for q in ("?modo=painel&responsavel=*", "?modo=geral&responsavel=*"):
        html = logado.get(BASE + q).get_data(as_text=True)
        assert _rotulos(html)[0] == "Por responsável", q
        grupo = re.search(r'<div class="(?:pn|rd)-acoes">(.*?)</div>', html, re.S).group(1)
        h = re.findall(r'href="([^"]*)"', grupo)[0]
        assert "modo=cartoes" in h and "filtro=" not in h and "ver=" not in h and "ph-users" in grupo
    assert _rotulos(logado.get(BASE + "?modo=geral&responsavel=*").get_data(as_text=True)) == ["Por responsável", "Painel"]
    assert "Por responsável" not in _rotulos(logado.get(BASE + "?responsavel=Ciclano+Chefe").get_data(as_text=True))
    # o responsável logado, mesmo com "Todos": nunca a tabela comparativa
    c = _responsavel(cliente)
    for q in ("?modo=painel&responsavel=*", "?modo=geral&responsavel=*", "?responsavel=*"):
        assert "Por responsável" not in _rotulos(c.get(BASE + q).get_data(as_text=True)), q
