"""O filtro único do Almoxarifado (22/12/2026, `nexus/pcm/almox_filtro.py`; o PCM: "Filtro de cliente fixo: escolhe uma vez e vale
para todas as abas"), o nome com que o almoxarifado aparece, a navegação que leva o filtro e a Minha fila.
Dado de mentira: usinas, clientes e almoxarifados inventados."""
import re
from datetime import datetime, timedelta, timezone

import pytest
from test_campo_visao import banco  # noqa: F401  (banco é fixture)
from test_pcm_almoxarifado import _semear
from test_pcm_inventario_leitura import _linha, _publicar, inv  # noqa: F401  (inv é fixture)
from test_pcm_inventario_telas import _historia, _pcm
from test_setor_telas import setores  # noqa: F401  (setores é fixture)

from nexus.campo import visao
from nexus.pcm import almox_fila, almox_filtro as FL
from nexus.pcm.inventario import andamento, requisicoes

PARTES = ("/t/pcm/pecas", "/t/pcm/pecas/serie", "/t/pcm/pecas/inventario", "/t/pcm/pecas/inventario/curadoria",
          "/t/pcm/pecas/inventario/auditoria", "/t/pcm/pecas/inventario/andamento", "/t/pcm/pecas/requisicoes",
          "/t/pcm/pecas/usinas", "/t/pcm/pecas/transferir", "/t/pcm/pecas/ligar")


@pytest.mark.parametrize("almox, usina, nome, det", [
    ("Almoxarifado 139516", "Usina Teste", "Usina Teste", "Almoxarifado 139516"),       # o que o Fracttal ainda não nomeou
    ("Cliente - Usina Teste 1", "Usina Teste 1", "Cliente - Usina Teste 1", ""),        # a usina já está no nome
    ("Cliente - Usina Teste 2", "Usina Teste II", "Cliente - Usina Teste 2", ""),       # o romano do cadastro é o mesmo número
    ("Galpão central", "Usina Teste", "Galpão central", "Usina Teste"),
    ("Almoxarifado 7", "", "Almoxarifado 7", ""), ("", "Usina Teste", "Usina Teste", ""), ("", "", "sem almoxarifado", "")])
def test_o_nome_do_almoxarifado(almox, usina, nome, det):
    assert FL.nome_de_tela(almox, usina) == {"nome": nome, "det": det}


def test_marcar_barra_e_passa(monkeypatch):
    """O cliente e a usina de cada linha vêm da conta do Andamento (pelo almoxarifado, ou pela usina que a linha já traz); o
    escolhido no endereço que a parte não tem continua na lista, para o filtro não sumir calado."""
    conta = {"linhas": [{"nome": "Usina A", "cliente": "Cliente X", "almoxarifados": [{"id": 10}]},
                        {"nome": "Usina B", "cliente": "Cliente Y", "almoxarifados": []}]}
    monkeypatch.setattr(andamento, "lido", lambda cfg: (conta, ""))
    linhas = [{"id_almox": "10"}, {"usina": "Usina B"}, {"id_almox": "99"}]
    FL.marcar({}, linhas)
    assert [(x["f_usina"], x["f_cliente"]) for x in linhas] == [("Usina A", "Cliente X"), ("Usina B", "Cliente Y"), ("", "")]
    f = FL.barra({"cliente": "Cliente X"}, linhas)
    assert f == {"clientes": ["Cliente X", "Cliente Y"], "usinas": ["Usina A", "Usina B"], "cliente": "Cliente X", "usina": ""}
    assert [FL.passa(x, f) for x in linhas] == [True, False, False]
    assert FL.barra({"usina": "Usina Z"}, linhas)["usinas"] == ["Usina A", "Usina B", "Usina Z"]
    # sem a conta do Andamento a barra fica com o que as linhas trazem
    monkeypatch.setattr(andamento, "lido", lambda cfg: (None, "o banco não abriu"))
    linhas = [{"id_almox": "10"}, {"usina": "Usina B"}]
    FL.marcar({}, linhas)
    assert [(x["f_usina"], x["f_cliente"]) for x in linhas] == [("", ""), ("Usina B", "")]


@pytest.mark.parametrize("caminho", PARTES)
def test_o_filtro_segue_para_as_outras_partes(app, inv, monkeypatch, caminho):  # noqa: F811
    """O cliente e a usina escolhidos vão no link de cada parte; toda parte tem o mesmo título."""
    _publicar(inv, _linha("C-1", "L1", "501", "3"))
    r = _pcm(app, monkeypatch).get(caminho, query_string={"cliente": "Cliente X", "usina": "Usina & B"})
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and '<h1 class="titulo-pagina">Almoxarifado</h1>' in html
    navs = re.findall(r"<nav[^>]*data-alm-nav[^>]*>.*?</nav>", html, re.S)
    links = [h for n in navs for h in re.findall(r'href="([^"]+)"', n)]
    assert links and all("cliente=Cliente%20X&amp;usina=Usina%20%26%20B" in h or
                         "cliente=Cliente+X&amp;usina=Usina+%26+B" in h for h in links), links


def test_o_menu_segue_aceso_nas_partes(app):
    """O item do menu lateral só acendia na primeira parte: dentro do Andamento ou da Curadoria nada dizia onde se está. O item
    de cada tela casa com o que vem depois da barra; o de nome parecido (`/pecas-x`) não."""
    from nexus.torres import montar_menu
    (item,) = [s for t in montar_menu(app.extensions["nexus_torres"], None) for s in t["telas"] if s["url"] == "/t/pcm/pecas"]
    assert all(p.startswith(item["prefixos"]) for p in PARTES[1:]) and not "/t/pcm/pecas-x".startswith(item["prefixos"])


# ── a Minha fila ────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_o_zero_velho_das_requisicoes_nao_e_nada_esperando(monkeypatch):
    """As requisições só se leem com o login do Fracttal de quem abre: o "nenhuma" de horas atrás não garante nada, e a linha
    fica, sem número, com a hora da última leitura (a revisão de 22/12/2026)."""
    monkeypatch.setattr(requisicoes, "_FILA_LEMBRADA", {})
    agora = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)
    assert requisicoes.fila_lembrada(agora) is None
    requisicoes._FILA_LEMBRADA.update(para_pcm=0, falhas=0, quando="22/12 09:00", em=agora)
    assert requisicoes.fila_lembrada(agora + timedelta(minutes=59))["velha"] is False
    velha = requisicoes.fila_lembrada(agora + timedelta(minutes=61))
    assert velha["velha"] is True and "em" not in velha
    d = {"por_almoxarifado": [], "reposicao": [], "reposicao_por_peca": []}

    def linha(req):
        return [x for x in almox_fila.montar(d, None, {}, req) if x["titulo"].startswith("Requisições")]
    assert linha(dict(velha, velha=False)) == []                    # acabou de ler e não há nenhuma: a linha sai
    (x,) = linha(velha)
    assert x["n"] is None and "22/12 09:00" in x["nota"]


def test_a_conta_da_fila_que_falhou_nao_fica_guardada(app, monkeypatch):
    """O livro das usinas que não se leu era guardado como "–" por 5 min, por cima da cópia boa."""
    from nexus.pcm import almox_usinas
    lido = {"v": False}
    monkeypatch.setattr(almox_usinas, "montar", lambda cfg, args: {"livro_lido": lido["v"], "contas": {"sem_marcacao": 7}})
    visao.limpar()
    try:
        assert almox_fila.contas(app.config, inventario_lido=False)["sem_marcacao"] is None
        lido["v"] = True
        assert almox_fila.contas(app.config, inventario_lido=False)["sem_marcacao"] == 7
    finally:
        visao.limpar()


@pytest.mark.parametrize("caminho", ["/t/pcm/pecas/serie", "/t/pcm/pecas/inventario", "/t/pcm/pecas/inventario/curadoria",
                                     "/t/pcm/pecas/inventario/auditoria", "/t/pcm/pecas/inventario/andamento", "/t/pcm/pecas/usinas"])
def test_a_faixa_tem_quatro_numeros_com_a_nota(app, inv, monkeypatch, caminho):  # noqa: F811
    """O molde de Chamados → Garantias (Levi, 22/12/2026: "compacto e direto"): quatro números numa faixa só, cada um com a nota
    ao lado, e as listas longas abrem com as primeiras 60 linhas."""
    _semear(inv)
    _publicar(inv, _linha("C-1", "L1", "501", "3", **{"Número de série": "SN-TESTE-001"}))
    _historia(app)
    html = _pcm(app, monkeypatch).get(caminho).get_data(as_text=True)
    faixas = re.findall(r'<nav class="kb-kpis alm-kpis".*?</nav>', html, re.S)
    assert len(faixas) == 1
    assert len(re.findall(r'class="kb-kpi-rot"', faixas[0])) == 4
    notas = re.findall(r'class="kb-kpi-nota"[^>]*>(.*?)</span>', faixas[0], re.S)
    assert len(notas) == 4 and all(n.strip() for n in notas)
    assert "/curadoria" in caminho or 'data-fl-limite="60"' in html
