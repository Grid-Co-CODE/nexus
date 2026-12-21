"""A ficha da usina em blocos e os paralelos de nome da planilha de senhas (21/12/2026).

Levi, com a ficha da Boa Esperança do Sul aberta no Início › Usinas: "separasse em blocos [...] quem cuida, e aí destaca um
pouco esse bloco [...] dando uma ênfase um pouquinho maior nos técnicos. Equipamentos, também [...] num bloquinho [...]
acessos e senhas tem que estar de acordo com a planilha. Então, muitas vezes o nome vai estar diferente, e aí seria muito
interessante analisar os nomes e fazer os paralelos". A planilha escrevia "Boa Esperança do Sul IA" e "IB", e a ficha
dizia que ela não tinha nada da usina.

O que estes testes seguram: cada paralelo liga UMA usina do cliente (a letra do bloco, o equipamento no fim, o nome sem
espaço, a abreviação, o nome dentro do texto), dois candidatos = nenhum; o portal da aba sem cliente vale para os
clientes que ele enumera; a ficha tem os blocos, o Quem cuida destacado e os técnicos com sigla; o livro vazio diz que a
planilha não foi enviada (antes dizia que ela não tinha nada da usina). Nomes e valores inventados."""
from pathlib import Path

from test_campo_visao import banco  # noqa: F401  (fixture)
from test_inicio_usinas_14_12 import URL, _base, _cliente, dados  # noqa: F401  (fixture)
from nexus.cadastro import acessos_usina as A
from nexus.inicio import usinas as U


class _Nomes:
    """O cadastro de nomes: só liga o nome exato."""
    def __init__(self, exatos):
        self.exatos = exatos

    def usina(self, nome):
        return (self.exatos.get(nome), None)


VALIDAS = {n: {} for n in range(1, 10)}
DO_CLIENTE = {1: ["Lagoa Azul 1 e 2", "Lagoa Azul 1", "Lagoa Azul 2"], 2: ["Pedra Branca 2", "PBII"],
              3: ["Serra Verde 1", "serra_vrede"], 4: ["Rio Claro Grande"], 5: ["Monte Alto"],
              6: ["Vale do Sol 1"], 7: ["Vale do Sol 2"], 8: ["Ponte\xa0Funda", "Ponte"], 9: ["Ilha Seca 3"]}


def _liga(nome):
    return A.ligar(_Nomes({"Ilha Seca 3": 9}), VALIDAS, nome, DO_CLIENTE)


def test_cada_paralelo_liga_uma_usina_do_cliente():
    assert _liga("Lagoa Azul IA") == _liga("Lagoa Azul IB") == [1]        # a letra do bloco, a única Lagoa Azul
    assert _liga("Ilha Seca 3 CFTV") == [9]                                # o equipamento no fim, pelo cadastro
    assert _liga("Pedra Branca 2 câmeras") == [2]                          # ... e entre as do cliente
    assert _liga("PB II") == [2]                                           # o apelido sem espaço
    assert _liga("Serra Vrede") == [3]                                     # o plant_id escrito com erro, igual
    assert _liga("Rio CL Grande") == [4]                                   # a abreviação
    assert _liga("Ponte FU 1, 2 e 3") == [8]                               # a abreviação, com o espaço do cadastro
    assert _liga("XYZ Monte Alto") == [5]                                  # o nome da usina dentro do texto


def test_dois_candidatos_ou_nenhum_nao_liga():
    assert _liga("Vale do Sol IA") == []           # a Vale do Sol 1 e a 2: não dá para saber de qual é o bloco A
    assert _liga("Fazenda Nova") == [] and _liga("") == []
    # nome curto dentro do texto não vale ("Ponte" está em muito texto) e o portal geral não vira usina
    assert _liga("Acesso da Ponte") == [] and _liga("Usinas (Todas)") == []
    # sem o cliente da aba, só a regra do cadastro
    assert A.ligar(_Nomes({}), VALIDAS, "PB II", None) == []


def test_o_portal_diz_os_clientes_e_vale_para_cada_um():
    nomes = {1: "Thopen", 2: "Outro Cliente", 3: "Ultragaz", 4: "2C", 5: "Sem Usina"}
    assert A.clientes_do_texto(nomes, "Mesa 1 (Thopen O&M, 2C e Ultragás)") == ["Thopen", "2C", "Ultragaz"]
    assert A.clientes_do_texto(nomes, "Mesa 2 (Thopen Supervisório e Thopen O&M)") == ["Thopen"]
    assert A.clientes_do_texto(nomes, "Mesa 3 (Ninguém)") == [] and A.clientes_do_texto(nomes, "") == []


def test_o_portal_da_aba_sem_cliente_vai_aos_clientes_com_usina(app, banco, dados):
    b = _base()
    b.nome_cliente[77] = "Cliente Sem Usina"
    item = {"bloco": "portal", "acesso": "Mesa", "endereco": "", "usuario": "", "senha": "x", "nota": ""}
    d = A._distribuir([{"pacote_id": "abc", "cliente_id": None, "aba": "Mesas", "titulo": "", "itens": [
        dict(item, nome="Mesa 1 (Thopen, Outro Cliente e Cliente Sem Usina)"), dict(item, nome="Mesa 9 (Ninguém)")]}], b)
    assert [(x["a"], x["o"]) for x in d["por_cliente"]["Thopen"]] == [("Mesas", "Mesa 1 (Thopen, Outro Cliente e Cliente Sem Usina)")]
    assert list(d["por_cliente"]) == ["Thopen", "Outro Cliente"]
    assert [(x["a"], x["o"]) for x in d["soltos"]] == [("Mesas", "Mesa 9 (Ninguém)")]


def test_o_livro_vazio_diz_que_a_planilha_nao_foi_enviada(app, banco, dados):
    U._C.atualizar(app)
    html = _cliente(app).get(URL).get_data(as_text=True)
    assert 'data-livro="ok" data-livro-vazio="1"' in html
    js = (Path(__file__).resolve().parents[1] / "nexus" / "static" / "inicio-usinas.js").read_text(encoding="utf-8")
    assert "livroVazio ? '<p class=\"us-nada\">A planilha de senhas do COS ainda não foi enviada ao Nexus" in js


def test_a_ficha_em_blocos_com_o_quem_cuida_destacado():
    raiz = Path(__file__).resolve().parents[1] / "nexus" / "static"
    js = (raiz / "inicio-usinas.js").read_text(encoding="utf-8")
    css = (raiz / "inicio-usinas.css").read_text(encoding="utf-8")
    f = js.split("return '<div class=\"us-f\">'", 1)[1]
    # os quatro blocos, na ordem; o Quem cuida é o destacado
    assert f.index("'Quem cuida', '', quem, 'us-bloco--quem')") < f.index("'Equipamentos'") < \
        f.index("'Projetos e documentos'") < f.index("blocoDeAcessos(u.id")
    assert ".us-bloco{" in css and ".us-bloco--quem{background:var(--faixa-verde);border-color:var(--verde-a42)}" in css
    # gestor e supervisor numa linha; a equipe embaixo, como o cartão da intranet (21/12/2026: a sigla saiu com ele;
    # o cartão em si, em test_usinas_equipe_21_12)
    assert "cp('Gestor de contrato'" in js and "us-cps--2" in js and "function equipe(u)" in js
    assert ".us-eqp{" in css and ".us-tec-l b{font-weight:600;font-size:13px" in css
    # a usina que recebe acesso de mais de um nome da planilha diz de qual veio cada um
    assert "nomesDaPlanilha.length > 1 ? 'nome' : false" in js


def test_o_bloco_de_acessos_abre_fechado_e_aberto_mostra_tudo_com_o_copiar():
    """Levi, 21/12/2026: "Esse mostrar aí [...] deixa recolhido. Se a pessoa quiser, ela expande e já mostra. E aí é
    possível copiar [...] bota botões de copiar"."""
    raiz = Path(__file__).resolve().parents[1] / "nexus" / "static"
    js = (raiz / "inicio-usinas.js").read_text(encoding="utf-8")
    bloco = js.split("function blocoDeAcessos(", 1)[1].split("\n  }", 1)[0]
    assert "<details class=\"us-sec us-bloco us-bloco--ac\"" in bloco and " open" not in bloco      # fechado
    # aberto, um pedido só com todas as referências; o copiar no endereço, no usuário, na senha e na nota
    assert "corpo.addEventListener('toggle'" in js and "revelar(c, aberta)" in js
    assert "'&ref=' + encodeURIComponent" in js
    assert js.count("copiar(a.e)") == 1 and js.count("copiar(a.u)") == 1 and "copiar(i.senha)" in js and "copiar(i.nota)" in js
    assert "navigator.clipboard.writeText(v)" in js and "Mostrar</button>" not in js


def test_aberto_o_bloco_pede_todas_as_senhas_de_uma_vez_e_registra_cada_uma(app, banco, dados):
    from test_inicio_usinas_14_12 import _codigo, _dados_da_pagina, _gravado
    _gravado(app)
    c = _cliente(app)
    codigo = _codigo(c)
    altair = _dados_da_pagina(c.get(URL).get_data(as_text=True))["usinas"][0]
    refs = [a["r"] for a in altair["ac"] if a["p"]]
    r = c.post(URL + "&acao=mostrar", data={"codigo": codigo, "ref": refs, "usina": "1"})
    j = r.get_json()
    assert r.status_code == 200 and [i["ref"] for i in j["itens"]] == refs and len(refs) >= 3
    assert {"any-altair", "cmd-altair", "pc-altair"} <= {i["senha"] for i in j["itens"]}
    with app.app_context():
        assert len(A._fila(app).pendentes()) == len(refs)          # uma linha de quem viu por senha
    # uma referência torta recusa o pedido inteiro, sem deixar linha nova
    assert c.post(URL + "&acao=mostrar", data={"codigo": codigo, "ref": refs + ["torto"]}).status_code == 409
    with app.app_context():
        assert len(A._fila(app).pendentes()) == len(refs)
