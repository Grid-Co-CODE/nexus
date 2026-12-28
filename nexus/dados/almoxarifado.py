"""O almoxarifado: o contrato dos livros que o App de Campo publica e as contas (25/10/2026).

Levi, 25/10/2026: "No fractall temos almoxarifado, gostaria de uma visão para a gestão desse almoxarifado na parte de
PCM". De onde vem: o saldo do Fracttal só sai item a item (`inventories.associate_warehouses_list`, 574 chamadas por
leitura), e o App já faz essa varredura uma vez por dia, a partir de 00:00 de Brasília, com folga na cota da empresa
(200/min). O App publica 4 livros na API de planilhas (um grão por livro: o `sync-xlsx` com `replace` troca o livro
inteiro), e o Nexus não chama o Fracttal. Desenho: docs/superpowers/specs/2026-10-25-almoxarifado-design.md.

As contas ficam AQUI, num lugar só: a tela (`nexus/pcm/almoxarifado.py`) e a carga do histórico
(`fato_almoxarifado.py`) usam as mesmas. Módulo puro: nada de rede.

O ciclo é identificado pelo INÍCIO, não pela data: o "Atualizar" do Admin no App reinicia o ciclo com a mesma data
(cursor 0), e o pedido entre 21:00 e 23:59 de Brasília cai na data UTC do dia seguinte. A completude é a do PRÓPRIO
ciclo (lidos ÷ itens na lista do Fracttal): comparar com o ciclo anterior travaria o histórico para sempre se o PCM
limpasse o catálogo, e não pegaria o ciclo encerrado cedo.

O inventário (26/10/2026, desenho docs/superpowers/specs/2026-10-26-inventario-almoxarifado-design.md): o técnico conta
as peças no App e o livro das contagens (`LIVRO_CONTAGENS`, o 5º livro do App) chega aqui para o PCM aprovar e gravar no
Fracttal. O contrato dele mora aqui, do mesmo jeito dos outros: `COLUNAS_CONTAGENS` na ordem, coluna nova só no FIM, dos
dois lados. O almoxarifado de TESTE (a prova das gravações no Fracttal) fica fora das contas e das telas pelo ID
(`ids_de_teste`: os da `NEXUS_ALMOX_TESTE_IDS` e os `TESTE_FIXOS` do código).

As nove melhorias (30/10/2026, docs/superpowers/specs/2026-10-30-almoxarifado-melhorias-design.md): o App passa a trazer,
do cadastro da peça no Fracttal, a criticidade e a Curva ABC (no Itens) e o custo (no Saldo), e a contagem ganha os dados
da peça achada, as fotos deles, a recontagem e o tipo `avariado`. O Nexus sobe ANTES do App, então tudo aqui aguenta o
livro sem a coluna nova: o que falta é vazio ("sem curva", "sem custo"), nunca 0 nem "C" (`curva_abc`, `custo`).
"""
import json
import math
import re

LIVRO_CICLO, ABA_CICLO = "almoxarifado_ciclo_app_campo", "Ciclo"
LIVRO_ITENS, ABA_ITENS = "almoxarifado_itens_app_campo", "Itens"
LIVRO_SALDO, ABA_SALDO = "almoxarifado_saldo_app_campo", "Saldo"
LIVRO_PECAS, ABA_PECAS = "almoxarifado_pecas_app_campo", "Peças"

# O contrato com o App, na ordem; coluna nova só no FIM, dos dois lados (o teste do pacote do App compara com estas)
COLUNAS_CICLO = ("Início do ciclo", "Fim do ciclo", "Itens na lista do Fracttal", "Itens lidos", "Erros", "Origem",
                 # a revisão de 25/10/2026: quantas linhas o Saldo tem, para conferir que ele chegou inteiro
                 "Linhas de saldo")
COLUNAS_ITENS = ("ID do item", "Código", "Nome", "Unidade", "Família", "Avariado", "Ferramenta", "Início do ciclo",
                 "Lido",
                 # 30/10/2026: os campos do cadastro da peça no Fracttal (a criticidade é a "1.Crítico",
                 # "2.Necessário"...; a Curva ABC o PCM preenche à mão lá); vazio se a peça não tem. O Nexus não
                 # calcula curva
                 "Criticidade", "Curva ABC",
                 # 16/11/2026: o `description` do item no Fracttal (o "Nome" é o `field_1`, curto: 7 peças eram só
                 # "Parafuso"). Só a tela o usa, pelo `nome_da_peca`; a carga do histórico grava o "Nome" como veio
                 "Descrição")
COLUNAS_SALDO = ("ID do item", "Código", "ID do almoxarifado", "Almoxarifado", "Local do almoxarifado", "Saldo",
                 "Mínimo", "Início do ciclo",
                 # 30/10/2026: o custo da peça naquele almoxarifado, como o Fracttal dá; vazio se não der, nunca 0
                 "Custo unitário")
COLUNAS_PECAS = ("ID do lançamento", "Recebido em", "Usada em", "OS", "Tarefa", "Código do ativo", "ID do item",
                 "Código", "ID do almoxarifado", "Quantidade", "Unidade", "Situação", "Motivo da recusa",
                 "Lançado por (HMAC)",
                 # 12/11/2026 (o App v339, a "Peça de outro almoxarifado"): os almoxarifados da usina da OS, os IDs separados
                 # por vírgula. O "ID do almoxarifado" (a 9ª) é de onde a peça SAIU; fora destes, a peça veio de outro
                 # almoxarifado. O livro de antes da v339 não tem a coluna: vazio, sem marca
                 "ID do almoxarifado da usina da OS",
                 # 28/12/2026 (o App v438): o número de série de cada unidade, a instalada e a retirada, das peças que já pedem a
                 # série no inventário: um JSON que o `series_informadas` lê, com a foto pela chave opaca. Vazio nas outras
                 "Séries informadas")
INICIO = "Início do ciclo"

# O livro das contagens do inventário (26/10/2026): 1 linha = 1 peça de uma contagem enviada, a pendência fora do catálogo
# inclusa. "Contado" vazio é "não contei" (nunca 0: o 0 digitado é "zerar"), o genérico com saldo que é de mais de um
# específico vem em uma linha por específico (o mesmo código do genérico, com o "Identificado como" de cada um), e quem
# contou vai só como HMAC do e-mail. O contrato inteiro, coluna a coluna: seção 4.1 do desenho. O "ID da linha" (a 14ª,
# no FIM, como manda o contrato) é um por peça contada, gerado pelo App e único dentro da contagem: sem ele, duas
# peças "fora do catálogo" com a mesma descrição na mesma contagem teriam a mesma chave.
LIVRO_CONTAGENS, ABA_CONTAGENS = "almoxarifado_contagens_app_campo", "Contagens"
COLUNAS_CONTAGENS = ("ID da contagem", "Enviada em", "Contada em", "ID do almoxarifado", "Usina", "Tipo", "ID do item",
                     "Código", "Contado", "Identificado como", "Descrição", "Foto", "Contou (HMAC)", "ID da linha",
                     # 30/10/2026 (itens 2, 3, 4 e 5 das melhorias): os dados da peça achada fora do catálogo (texto, ou
                     # "n/a" quando o técnico marca que a peça não tem), as chaves das fotos deles
                     # ("fabricante:<chave>|modelo:<chave>|serie:<chave>", só das que existem; a "Foto" continua sendo a
                     # da peça) e, na contagem de recontagem, o ID da contagem em que o PCM pediu para recontar
                     "Fabricante", "Modelo", "Número de série", "Fotos dos dados", "Recontagem de",
                     # 03/12/2026 (o "Cadastro errado?" do App, v401; o PCM: "avisar quando um material já cadastrado precisa
                     # de ajuste no nome, no fabricante ou no modelo"): na 1ª linha da peça (item, identificar, avariado), o
                     # que o técnico diz que está errado e como deveria ser ("nome:…|fabricante:…|modelo:…", só os marcados),
                     # a chave da foto da placa ou etiqueta e uma observação livre; a observação da contagem inteira vem numa
                     # linha a mais, Tipo "observacao", sem item (ela não é peça: não conta nem grava)
                     "Ajuste do cadastro", "Foto do ajuste", "Observação")
# peça do catálogo; genérico com saldo que o técnico identifica; peça que não está no catálogo (vai à curadoria); e o
# avariado (30/10/2026): as unidades avariadas de uma peça BOM, que o Nexus acha pelo código `<código do bom>-AV`
TIPOS_CONTAGEM = ("item", "identificar", "fora_do_catalogo", "avariado")
# o que o técnico escreve quando a peça não tem o dado (fabricante, modelo ou número de série): não é vazio, é "não tem"
NA = "n/a"

# A declaração do técnico sobre o almoxarifado da usina (23/11/2026; o contrato fechado com o App de Campo no mesmo dia): o
# técnico diz no App que a usina "não tem almoxarifado" ou "compartilha o da usina X", e o PCM confirma (ou marca Próprio)
# no Nexus. A declaração não muda nada sozinha: não tira a cobrança do App nem dá pontos (Levi, 23/11/2026). 1 linha = 1
# declaração, só acrescenta; "Usina" e "Usina dona" são o nome do local no Fracttal (o mesmo do nexus_almoxarifado_usinas);
# o técnico só pelo HMAC. Lida por `nexus/pcm/almox_declaracoes.py`
LIVRO_DECLARACOES, ABA_DECLARACOES = "almoxarifado_declaracoes_app_campo", "Declaracoes"
COLUNAS_DECLARACOES = ("ID da declaração", "Declarada em", "Hora do celular", "Usina", "Situação", "Usina dona",
                       "Técnico (HMAC)", "ID da contagem", "ID do almoxarifado", "Observação", "Versão do App")
SITUACOES_DECLARADAS = ("sem_almoxarifado", "compartilha")
# os rótulos da coluna "Fotos dos dados", na ordem em que a tela mostra
ROTULOS_FOTOS_DOS_DADOS = ("fabricante", "modelo", "serie")
# os rótulos da coluna "Ajuste do cadastro" (03/12/2026), na ordem do contrato e da tela
ROTULOS_AJUSTE = ("nome", "fabricante", "modelo")
# a linha da observação da contagem inteira (03/12/2026): sem item, o texto na "Observação"
TIPO_OBSERVACAO = "observacao"

COMPLETUDE_MIN = 0.9        # lidos ÷ itens na lista: abaixo disso o ciclo é recusado (fica no último bom)
CICLO_VELHO_H = 36          # a varredura é diária: mais de 36 h sem ciclo novo é o App parado

# "Cliente - Usina - UF": o pedaço do caminho do Fracttal que é a usina (o mesmo do `ligacoes.usina_do_caminho`)
_LOCAL = re.compile(r"\s*(.+?\s+-\s+.+?\s+-\s+[A-Z]{2})\s*")
# a letra da curva, isolada ("A", "Curva B", "c - baixo giro"); "AB", "Curva ABC" e "Baixo" não são curva
_CURVA = re.compile(r"(?:curva\s*)?([abc])(?:\b|\s|-|$)", re.IGNORECASE)


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def campo(v) -> str:
    """O texto de um campo do cadastro da peça no Fracttal (a criticidade): o vazio que o `sync-xlsx` do App escreve como
    "None" (ou o "nan") é vazio, não a palavra. A criticidade "None" na tela seria um nível que o Fracttal não deu, e gravada
    na dimensão do histórico ficaria para sempre. A única definição do "vazio de verdade": a carga e a tela usam esta."""
    t = _txt(v)
    return "" if t.lower() in ("none", "nan") else t


def numero(v) -> float | None:
    """O número da API (que pode devolver tudo como texto; o Fracttal manda "10.00"). Vazio ou texto = None, nunca 0:
    o mínimo vazio é "não sabemos", o 0 é "sem mínimo cadastrado"."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(_txt(v).replace(",", "."))
    except ValueError:
        return None


def curva_abc(v) -> str:
    """A Curva ABC do cadastro da peça no Fracttal como "A", "B" ou "C"; vazio se não for uma delas. O PCM a preenche
    à mão no Fracttal ("A", "Curva B", "C - baixo giro"): vale a letra isolada, com ou sem o "Curva" na frente. Peça sem
    curva fica vazia ("sem curva" na tela), NUNCA "C": o Nexus não calcula curva (Levi, 30/10/2026: o histórico de
    peças lançadas é curto e quase tudo sairia C), e "C" inventado esconderia a peça que ninguém classificou."""
    m = _CURVA.match(_txt(v))
    return m.group(1).upper() if m else ""


def _sem_chave(v) -> str:
    """O texto sem o que vem depois da chave ("{", como o App corta o nome) e com os espaços juntados; o vazio do `sync-xlsx`
    ("None") é vazio."""
    return " ".join(campo(v).split("{")[0].split())


def nome_da_peca(nome, descricao) -> str:
    """O nome inteiro da peça para a tela (16/11/2026; o PCM: "Eu queria poder ver o nome da peça inteiro, por conta da
    quantidade de peças parecidas ficar somente o tipo"). O "Nome" do livro de itens é o `field_1` do Fracttal, curto: em
    produção, 47 peças dividiam 17 nomes (7 "Parafuso", 5 "Porca", 4 "DPS"), e só o código as separava. A "Descrição" (o
    `description` do Fracttal, a coluna que o App passa a mandar no fim do livro) traz o resto: a que contém o nome vale
    sozinha; a que não o contém vai depois dele ("DPS · Proteção contra surtos 40 kA"); sem ela, ou igual a ele, o nome.
    Só a tela usa: a carga do histórico grava o "Nome" como veio."""
    n, d = _sem_chave(nome), _sem_chave(descricao)
    if not d or d.lower() == n.lower():
        return n
    if not n or n.lower() in d.lower():
        return d
    return f"{n} · {d}"


def custo(v) -> float | None:
    """O custo unitário que o Fracttal deu: número finito e MAIOR que zero; senão None. O custo que ele não deu (vazio,
    "None" do `sync-xlsx`, texto, "nan") ou deu 0 não é "a peça vale 0": a soma do estoque pela metade avisa quantas
    peças ficaram sem custo, em vez de contá-las como grátis."""
    n = numero(v)
    return n if n is not None and math.isfinite(n) and n > 0 else None


def fotos_dos_dados(v) -> dict[str, str]:
    """A coluna "Fotos dos dados" (`fabricante:<chave>|modelo:<chave>|serie:<chave>`) como {rótulo: chave}, só dos três
    rótulos e só dos que têm chave: a foto que o técnico não tirou (porque o dado é "n/a") não vem escrita, e um rótulo
    desconhecido não vira foto. A chave é tudo depois do primeiro ":"."""
    out = {}
    for parte in _txt(v).split("|"):
        rotulo, _, chave = parte.partition(":")
        rotulo, chave = rotulo.strip().lower(), chave.strip()
        if rotulo in ROTULOS_FOTOS_DOS_DADOS and chave:
            out[rotulo] = chave
    return out


def ajustes_do_cadastro(v) -> dict[str, str]:
    """A coluna "Ajuste do cadastro" (`nome:…|fabricante:…|modelo:…`) como {rótulo: como deveria ser}, só dos três rótulos e
    só dos que têm valor (o "None" do `sync-xlsx` é vazio). O valor é tudo depois do primeiro ":", com os espaços juntados."""
    out = {}
    for parte in campo(v).split("|"):
        rotulo, _, valor = parte.partition(":")
        rotulo, valor = rotulo.strip().lower(), " ".join(valor.split())
        if rotulo in ROTULOS_AJUSTE and valor:
            out[rotulo] = valor
    return out


def contado(v) -> float | None:
    """O número que o técnico contou, ou None se NÃO CONTOU. Em branco é "não contei" e a peça não é tocada: virar 0
    zeraria o estoque de uma peça que ninguém contou (o 0 é só o que o técnico digitou). A API devolve tudo como texto, e
    o `sync-xlsx` escreve o vazio como "None": é "não contei" por regra, e não por acaso de o `float` não ler o texto.
    O "nan" e o "inf", que o `float` aceita, também são "não contei"."""
    if isinstance(v, bool) or _txt(v).lower() in ("", "none"):
        return None
    n = numero(v)
    return n if n is not None and math.isfinite(n) else None


def _id(v) -> str:
    """O ID do Fracttal como texto, sem o ".0" que a API às vezes põe ("999.0" é o 999)."""
    t = _txt(v)
    return t[:-2] if t.endswith(".0") else t


def id_ou_vazio(v) -> str:
    """O ID do Fracttal como o `_id`, ou "" quando a célula do livro do App é o vazio: o `sync-xlsx` escreve a célula vazia como
    "None" (ou "nan"), sem caixa. Caso que criou (revisão final de 31/10/2026): a avariada com o "ID do item" da boa "None" e o
    Código presente passava por ter ID: a recusa do "é a peça boa" comparava com "None", e a avariada sem o ID nem o Código
    virava uma pendência da peça "None". A única definição do "ID que não veio" para as linhas do inventário."""
    t = _id(v)
    return "" if t.lower() in ("none", "nan") else t


# O 2º almoxarifado de teste do Fracttal (TESTE-INVENTARIO-2, criado em 12/11/2026: a transferência pede dois, e o Aceitar
# das requisições só se prova fora do almoxarifado que a chave já esconde). Vale como teste em TODA instalação, sem a chave:
# o .env do servidor não é nosso, e depois da prova no ar a requisição e as transferências de teste apareciam nas telas do
# PCM (Decididas, Auditoria, Últimas transferências). O 1º segue na chave (`NEXUS_ALMOX_TESTE_IDS`).
TESTE_FIXOS = frozenset({"146124"})


def ids_de_teste(config) -> set[str]:
    """Os IDs dos almoxarifados de TESTE: os da chave (NEXUS_ALMOX_TESTE_IDS, separados por vírgula) mais os `TESTE_FIXOS` do
    código. A prova das gravações no Fracttal é num almoxarifado de teste, nunca num de usina; ele não conta nas telas do
    PCM nem no histórico (que só cresce: uma linha de teste gravada ficaria para sempre). Sem a chave, só os fixos."""
    return {_id(p) for p in _txt((config or {}).get("NEXUS_ALMOX_TESTE_IDS")).split(",") if _txt(p)} | set(TESTE_FIXOS)


def sem_almoxarifado_de_teste(saldo: list[dict], config) -> list[dict]:
    """As linhas do Saldo sem as dos almoxarifados de teste. Vale DEPOIS de `ciclo_comum` e `conferir_ciclo`: o ciclo diz
    quantas linhas o livro do App tem (as do teste inclusas), e conferir já filtrado recusaria todo ciclo como "pela
    metade"."""
    ids = ids_de_teste(config)
    return [l for l in saldo if _id(l.get("ID do almoxarifado")) not in ids] if ids else saldo


def almoxarifados_da_usina_da_os(v) -> set[str]:
    """A 15ª coluna do livro Peças ("ID do almoxarifado da usina da OS") como os IDs: separados por vírgula, sem o ".0" e sem o
    vazio do `sync-xlsx` ("None"). Vazio (o livro de antes da v339, ou o App que não soube) é o conjunto vazio."""
    return {i for i in (id_ou_vazio(p) for p in _txt(v).split(",")) if i}


def series_informadas(texto) -> list[dict]:
    """O número de série que o técnico informou na OS, uma entrada por unidade (a coluna "Séries informadas" do livro Peças):
    `{"instalada": {"numero", "foto", "fora", "sem"}, "retirada": {"numero", "foto", "sem", "nao"}}`. `foto` é a chave opaca do App,
    `fora` o "O número não está na lista", `sem` a plaqueta ilegível ou sem número, `nao` o "Não houve retirada". O que não tem essa
    cara volta como lista vazia: o livro de antes da v438 não tem a coluna."""
    try:
        unidades = json.loads(str(texto or ""))
    except ValueError:
        return []
    if not isinstance(unidades, list):
        return []

    def lado(d, marcas):
        d = d if isinstance(d, dict) else {}
        return {"numero": _txt(d.get("n")), "foto": _txt(d.get("f")), **{m: bool(d.get(m)) for m in marcas}}
    out = []
    for u in unidades:
        if isinstance(u, dict):
            x = {"instalada": lado(u.get("e"), ("fora", "sem")), "retirada": lado(u.get("s"), ("sem", "nao"))}
            if any(any(v.values()) for v in x.values()):
                out.append(x)
    return out


def de_outro_almoxarifado(id_almox, usina_da_os) -> bool:
    """A peça saiu de um almoxarifado que não é da usina da OS (a "Peça de outro almoxarifado" do App v339). Sem a 15ª coluna
    (o livro antigo) ou sem o ID de onde saiu, não há marca: na dúvida, nada se afirma."""
    da_usina = almoxarifados_da_usina_da_os(usina_da_os)
    saiu = id_ou_vazio(id_almox)
    return bool(da_usina) and bool(saiu) and saiu not in da_usina


def chave_do_local(caminho) -> str | None:
    """"// Greenyellow/ Greenyellow - Irecê 1 - BA/" -> "Greenyellow - Irecê 1 - BA". O almoxarifado debaixo de uma
    sublocalização ("... - SP/ Cabine 1/") continua achando a usina: vale o pedaço no formato, não o último."""
    for p in _txt(caminho).split("/"):
        m = _LOCAL.fullmatch(p)
        if m:
            return m.group(1).strip()
    return None


def situacao(saldo, minimo) -> str:
    """A situação de uma peça num almoxarifado. "No limite" separado de "abaixo": o Fracttal costuma ter o mínimo igual
    ao saldo (25/10: 0 abaixo e 54 no limite), e misturar os dois daria um alarme falso por peça. Saldo vazio é "não
    informado" (o Fracttal não deu o número), nunca 0: virava "abaixo, falta 2" na Reposição (a revisão de 25/10)."""
    s, m = numero(saldo), numero(minimo)
    if s is None:
        return "nao_informado"
    if m and m > 0:
        return "abaixo" if s < m else "no_limite" if s == m else "ok"
    return "zerada" if s == 0 else "sem_minimo"


def completo(ciclo: dict) -> bool:
    """O ciclo leu ao menos `COMPLETUDE_MIN` dos itens que estavam na lista do Fracttal."""
    total, lidos = numero((ciclo or {}).get("Itens na lista do Fracttal")), numero((ciclo or {}).get("Itens lidos"))
    return bool(total and total > 0 and lidos is not None and lidos / total >= COMPLETUDE_MIN)


def conferir_ciclo(ciclo: list[dict], itens: list[dict], saldo: list[dict]) -> str:
    """Vazio se os três livros do ciclo chegaram INTEIROS; senão, o porquê. O Itens tem uma linha por item da lista, os
    lidos batem com o ciclo e o Saldo tem as linhas que o ciclo diz (a revisão de 25/10/2026: o Nexus lendo no meio da
    publicação, ou o App subindo pela metade, aplicava uma foto parcial como completa, e a inteira não entrava mais).
    É passageiro: quem chama não aplica nesta hora e tenta na seguinte. A completude de 90% é outra conta (`completo`)."""
    c = (ciclo or [{}])[0]
    total, lidos, linhas = numero(c.get("Itens na lista do Fracttal")), numero(c.get("Itens lidos")), numero(
        c.get("Linhas de saldo"))
    if total is not None and len(itens) != int(total):
        return f"o livro de itens tem {len(itens)} de {int(total)} itens: livros do App incompletos"
    sim = sum(1 for i in itens if _txt(i.get("Lido")).lower() == "sim")
    if lidos is not None and sim != int(lidos):
        return f"o livro de itens tem {sim} itens lidos e o ciclo diz {int(lidos)}: livros do App incompletos"
    if linhas is not None and len(saldo) != int(linhas):
        return f"o livro de saldo tem {len(saldo)} de {int(linhas)} linhas: livros do App incompletos"
    return ""


def ciclo_comum(ciclo: list[dict], itens: list[dict], saldo: list[dict]) -> str | None:
    """O início do ciclo quando os três livros são do MESMO ciclo (o App sobe os três um depois do outro: se um falhar,
    ou o Nexus ler entre dois, ficariam Itens de hoje com Saldo de ontem). Senão, None."""
    inicios = set()
    for linhas in (ciclo, itens, saldo):
        if not linhas:
            return None
        inicios |= {_txt(l.get(INICIO)) for l in linhas}
    return inicios.pop() if len(inicios) == 1 and "" not in inicios else None
