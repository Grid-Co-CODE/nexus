"""Início › Usinas: a equipe como na intranet, a fonte da tabela e a busca nos acessos (21/12/2026).

Levi, com o cartão de equipe da intranet: "Queria uma visão parecida com essa, mostrando se o cara foi desligado ou não.
O cara que tá ligado àquela usina". O Nexus escondia o desligado (a regra do `_time`): quem seguia na equipe depois de
sair sumia sem aviso (medido em 21/12: 1 desligado em equipe, 2 usinas). Depois: "aumenta um pouquinho mais a fonte [...]
pode reduzir [...] a parte do fractal. Megawatt pico, inversores e cliente pode deixar no tamanho pequeno mesmo e equipe";
e, nos acessos, "ao passar o mouse em cima, destacasse a linha [...] e que tenha na mesma linha do título [...] uma barra
para pesquisar".

O que estes testes seguram: a equipe traz todas as pessoas de campo, o desligado marcado e por último, os dois celulares
formatados, a base (a da usina; sem ela, a da região) e o desligado entre o gestor e o supervisor; a ficha desenha o
cartão (Ver a equipe, Mesma equipe, o selo sem corporativo); a fonte da tabela; o destaque de linha e a busca dos acessos
fora do summary, sem senha nem nota no texto buscado. Nomes e telefones inventados."""
import json
from pathlib import Path

from test_campo_visao import CHAVE_CADASTRO, _aba, banco  # noqa: F401  (fixture)
from test_inicio_usinas_14_12 import _cliente, _dados_da_pagina, URL, dados  # noqa: F401  (fixture)

from nexus.cadastro.cifra import Cofre
from nexus.campo import visao
from nexus.inicio import usinas as U

STATIC = Path(__file__).resolve().parents[1] / "nexus" / "static"


def _pessoas(gestor_desligado=False):
    """A SP Norte 01 (equipe 10) com três pessoas de campo, uma delas desligada; o gestor 90 e a supervisora 92."""
    cofre = Cofre(CHAVE_CADASTRO)

    def p(pid, vinculo, cargo, equipe, status, nome, **tel):
        s = dict({"nome": nome, "nome_padrao": nome}, **tel)
        return {"pessoa_id": pid, "vinculo": vinculo, "cargo": cargo, "equipe_id": equipe, "status": status,
                "supervisor_id": None, "excluido": "não",
                "sensivel_cifrado": cofre.cifrar(json.dumps(s), f"banco/pessoas/{pid}")}
    return [p(1, "Colaborador de campo", "Técnico O&M", 10, "Ativo", "Bruno Teste", telefone_pessoal="11987654321"),
            p(2, "Colaborador de campo", "Eletricista O&M", 10, None, "Ana Teste",
              telefone_corporativo="11912345678", telefone_pessoal="1133334444"),
            p(3, "Colaborador de campo", "Técnico O&M", 10, "Desligado", "Caio Teste", telefone_pessoal="+55 11 9999-0000"),
            p(4, "Colaborador de campo", "Técnico O&M", 20, "Ativo", "Davi Teste", telefone_pessoal="ramal 204"),
            p(90, "Supervisor", None, None, "Desligado" if gestor_desligado else None, "Beltrano Supervisor"),
            p(91, "Supervisor", None, None, None, "Ciclano Chefe"),
            p(92, "Supervisor de Campo", None, None, "Ativo", "Supervisora Campo")]


def _usinas(app, banco, **kw):
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas(**kw))
    visao.limpar()
    U._C.atualizar(app)
    html = _cliente(app).get(URL).get_data(as_text=True)
    return {u["n"]: u for u in _dados_da_pagina(html)["usinas"]}, html


# ── Task 1: os dados da equipe ──────────────────────────────────────────────────────────────────────────────────────
def test_a_equipe_traz_o_desligado_por_ultimo_e_os_celulares(app, banco, dados):
    por, _html = _usinas(app, banco)
    alt = por["Altair"]
    assert [(t["n"], t["c"], t["d"]) for t in alt["tn"]] == [
        ("Ana Teste", "Eletricista O&M", False), ("Bruno Teste", "Técnico O&M", False), ("Caio Teste", "Técnico O&M", True)]
    ana, bruno, caio = alt["tn"]
    assert (ana["tc"], ana["tp"]) == ("(11) 91234-5678", "(11) 3333-4444")
    assert (bruno["tc"], bruno["tp"]) == ("", "(11) 98765-4321")
    assert caio["tp"] == "(11) 9999-0000"                     # com o 55 e a pontuação: formatado pelos dígitos
    assert por["Coração 1"]["tn"][0]["tp"] == "ramal 204"     # o que não é número de telefone: como veio
    assert (alt["ei"], alt["eb"], alt["gd"], alt["rd"]) == (10, "São José do Rio Preto/SP", False, False)
    assert por["Coração 1"]["ei"] == 20 and por["Coração 1"]["eb"] == "Maringá/PR"


def test_a_base_da_usina_vale_antes_da_base_da_regiao(app, banco, dados):
    from test_campo_visao import USINAS
    _aba(banco, "cadastro_nexus", "usinas", [dict(u, base_equipe="Ribeirão Preto/SP") if u["usina_id"] == 1 else u
                                             for u in USINAS])
    por, _html = _usinas(app, banco)
    assert por["Altair"]["eb"] == "Ribeirão Preto/SP" and por["Brodowski 1"]["eb"] == "São José do Rio Preto/SP"


def test_o_gestor_desligado_vem_marcado(app, banco, dados):
    por, _html = _usinas(app, banco, gestor_desligado=True)
    assert por["Altair"]["gd"] is True and por["Coração 1"]["gd"] is False


def test_sem_a_chave_do_cadastro_o_nome_e_o_papel_e_nao_ha_celular(app, banco, dados):
    _aba(banco, "cadastro_nexus", "pessoas", _pessoas())
    app.config["NEXUS_CHAVE_CADASTRO"] = None
    visao.limpar()
    U._C.atualizar(app)
    alt = {u["n"]: u for u in _dados_da_pagina(_cliente(app).get(URL).get_data(as_text=True))["usinas"]}["Altair"]
    assert [(t["n"], t["tc"], t["tp"]) for t in alt["tn"][:2]] == [("Técnico 1", "", ""), ("Técnico 2", "", "")]
    assert alt["tn"][-1]["d"] is True


# ── Task 2: o cartão Quem cuida e a fonte da tabela ─────────────────────────────────────────────────────────────────
def test_o_cartao_da_equipe_como_na_intranet(app, banco, dados):
    js = (STATIC / "inicio-usinas.js").read_text(encoding="utf-8")
    css = (STATIC / "inicio-usinas.css").read_text(encoding="utf-8")
    eq = js.split("function equipe(u)", 1)[1].split("\n  }\n", 1)[0]
    # o cabeçalho com a base e o Ver a equipe; cada pessoa com o cargo, o Desligado e os dois celulares; a Mesma equipe
    for trecho in ("'Equipe ' + esc(u.eq)", "'· base ' + esc(u.eb)", "' <span>'", "verEquipe", ">Ver a equipe</a>",
                   "us-desligado", "Sem celular corporativo registrado", "fone('corporativo', t.tc)",
                   "fone('pessoal', t.tp)", "Mesma equipe:", "data-abre=\"", "o.ei === u.ei && o.id !== u.id"):
        assert trecho in eq, trecho
    assert "'tel:+'" in js and "function abrirUsina(id)" in js and "e.target.closest('[data-abre]')" in js
    # o gestor e o supervisor desligados também vêm marcados; a coluna Técnicos da tabela só traz quem está ativo
    assert "cp('Gestor de contrato', pessoa(u.g, u.gd))" in js and "cp('Supervisor de campo', pessoa(u.r, u.rd))" in js
    assert ".filter(function (t) { return !t.d; })" in js.split("corpo.innerHTML = lista.map", 1)[1]
    assert ".us-desligado{color:var(--critico)" in css


def test_a_fonte_da_tabela(app, banco, dados):
    """Levi: "o resto aumenta um pouquinho"; Fracttal menor; MWp, inversores, cliente e equipe no tamanho pequeno."""
    js = (STATIC / "inicio-usinas.js").read_text(encoding="utf-8")
    css = (STATIC / "inicio-usinas.css").read_text(encoding="utf-8")
    td = css.split(".us-t td{", 1)[1].split("}", 1)[0]
    assert "font-size:11px" in td and ".us-t td.us-pq{font-size:9px}" in css and ".us-cod{font:500 7.5px/12px" in css
    linha = js.split("corpo.innerHTML = lista.map", 1)[1].split(".join('')", 1)[0]
    for classe in ("us-some us-pq", "us-forte us-pq", "us-eq us-pq"):
        assert f"'<td class=\"{classe}\">'" in linha, classe
    assert linha.count("us-pq") == 4                      # cliente, MWp, inversores e equipe


# ── Task 3: acessos, destaque da linha e busca ──────────────────────────────────────────────────────────────────────
def test_os_acessos_destacam_a_linha_e_a_busca_filtra():
    """Levi: "ao passar o mouse em cima, destacasse a linha [...] É muito importante isso. E que tenha na mesma linha do
    título acesso de senhas [...] uma barra para pesquisar [...] como se estivesse filtrando mesmo a tabela"."""
    js = (STATIC / "inicio-usinas.js").read_text(encoding="utf-8")
    css = (STATIC / "inicio-usinas.css").read_text(encoding="utf-8")
    assert "table.us-ac tbody tr:hover>td{background:" in css      # o tom: test_o_desligado_nao_e_cortado...
    bloco = js.split("function blocoDeAcessos(", 1)[1].split("\n  }", 1)[0]
    # a busca fica FORA do summary (digitar não abre nem fecha o bloco), na linha do título
    assert bloco.index("</details>") < bloco.index('class="us-ac-busca"') and "us-ac-vaga" in bloco
    # cada linha leva o texto buscável: o acesso, a origem, o endereço e o usuário; a senha e a nota nunca
    linha = js.split("function acessos(lista, origem)", 1)[1].split("\n  }", 1)[0]
    busca = linha.split('data-busca="', 1)[1].split("'\"", 1)[0]
    assert all(c in busca for c in ("a.s", "a.o", "a.a", "a.e", "a.u")) and not any(c in busca for c in ("a.p", "a.r", "senha", "nota"))
    filtra = js.split("function filtraAcessos(", 1)[1].split("\n  }", 1)[0]
    assert "Nenhum acesso com esse texto." in js and "vistos + ' de ' + n" in filtra and "det.open = true" in filtra
    # a ficha mora dentro do <tbody> da tabela das usinas: "tbody tr" solto pegava o cabeçalho da tabela de acessos (a
    # tabela do cliente sem nenhuma linha ficava com o cabeçalho à vista, na foto de 21/12); só as linhas da própria tabela
    assert "table.us-ac>tbody>tr" in filtra and "'tbody tr" not in filtra
    assert "e.key === 'Escape'" in js and "closest('.us-ac-busca')" in js


# ── a revisão de 21/12 ──────────────────────────────────────────────────────────────────────────────────────────────
def test_o_marcador_do_cadastro_no_telefone_e_vazio():
    """O telefone aceita os marcadores do cadastro (N/A, N/I, -): eles são "sem número", e a ficha mostra o selo."""
    for v in ("N/I", "n/a", "-", " - ", None, ""):
        assert U._telefone(v) == "", v


def test_a_pessoa_sem_numero_no_cadastro_nao_marca_ninguem_de_desligado(app, banco, dados):
    """Uma linha de pessoa sem `pessoa_id` e Desligada punha o "None" entre os desligados: toda usina sem gestor ou sem
    responsável viraria "Desligado"."""
    linhas = _pessoas() + [{"pessoa_id": None, "vinculo": "Colaborador de campo", "cargo": "Técnico O&M",
                            "equipe_id": 20, "status": "Desligado", "supervisor_id": None, "excluido": "não",
                            "sensivel_cifrado": None}]
    _aba(banco, "cadastro_nexus", "pessoas", linhas)
    visao.limpar()
    U._C.atualizar(app)
    us = _dados_da_pagina(_cliente(app).get(URL).get_data(as_text=True))["usinas"]
    assert not any(u["rd"] or u["gd"] for u in us)              # nenhuma usina tem responsável O&M; gestores ativos


def test_o_desligado_nao_e_cortado_e_a_linha_sob_o_mouse_aparece():
    js = (STATIC / "inicio-usinas.js").read_text(encoding="utf-8")
    css = (STATIC / "inicio-usinas.css").read_text(encoding="utf-8")
    # o Desligado fica fora do trecho que encolhe com reticências (cortado nas telas de notebook, medido na revisão)
    eq = js.split("function equipe(u)", 1)[1].split("\n  }\n", 1)[0]
    assert "<span class=\"us-tec-nc\">" in eq and eq.index("us-tec-nc") < eq.index("us-desligado")
    assert ".us-tec-l{display:flex" in css and ".us-tec-nc{" in css and ".us-tec-l .us-desligado{flex:none" in css
    # o destaque da linha: o clarão de 8% (o --superficie-2 por cima do bloco tinha contraste 1,004: não se via)
    assert "table.us-ac tbody tr:hover>td{background:var(--clarao-a08)" in css
    # a Mesma equipe rola a linha da usina para baixo da barra do topo, não para debaixo dela
    assert ".us-l{cursor:pointer;scroll-margin-top:calc(var(--topo) + 8px)}" in css


def test_o_ver_a_equipe_so_para_quem_abre_a_base(app, banco, dados):
    """A ficha da equipe (Base › Equipes) é só do administrador: para os outros, o botão levava a um "sem acesso"."""
    from test_inicio_usinas_14_12 import CHEFE
    U._C.atualizar(app)
    assert "data-equipe=" not in _cliente(app).get(URL).get_data(as_text=True)
    assert 'data-equipe="/t/base/equipe/"' in _cliente(app, admin=True, usuario=CHEFE).get(URL).get_data(as_text=True)
    js = (STATIC / "inicio-usinas.js").read_text(encoding="utf-8")
    assert "u.ei && verEquipe ?" in js


def test_a_coluna_do_cliente_cabe_no_notebook():
    """Em 1366 px as duas colunas de 487 px faziam a tabela do cliente (565 px no dado real de 21/12) rolar para o lado e
    esconder a senha: cada coluna tem pelo menos o que a tabela dela pede, e o resto se divide. Abaixo de 1280 px, uma
    embaixo da outra (as duas juntas não cabem)."""
    css = (STATIC / "inicio-usinas.css").read_text(encoding="utf-8")
    assert ".us-ac2{display:grid;grid-template-columns:minmax(min-content,1fr) minmax(min-content,1fr);" in css
    assert "@media (max-width:1280px){.us-ac2{grid-template-columns:1fr}}" in css
