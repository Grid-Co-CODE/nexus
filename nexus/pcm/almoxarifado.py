"""A tela PCM → Almoxarifado (25/10/2026). Levi: "No fractall temos almoxarifado, gostaria de uma visão para a gestão
desse almoxarifado na parte de PCM"; a prévia foi aprovada no mesmo dia. Desenho:
docs/superpowers/specs/2026-10-25-almoxarifado-design.md.

A pergunta: que peça está abaixo do mínimo ou no limite, e em que almoxarifado? O dado é o que o App de Campo publica da
varredura diária do inventário do Fracttal (os livros e as contas em `nexus/dados/almoxarifado.py`, as MESMAS da carga do
histórico); o Nexus não chama o Fracttal.

De onde vem cada parte:
- o saldo, do ciclo mais novo dos livros do App quando os três (Ciclo, Itens, Saldo) são do mesmo ciclo e o ciclo leu
  90% da lista; senão, do último ciclo aplicado no histórico do Nexus (`nexus_almoxarifado`), com o aviso. Sem ciclo
  aplicado no Nexus (o ensaio, antes da NEXUS_ALMOX_GRAVAR), o aviso e nenhum número: número pela metade não vai à tela;
- o almoxarifado de TESTE (NEXUS_ALMOX_TESTE_IDS, 26/10/2026: a prova das gravações do inventário no Fracttal) não entra
  em nada daqui: as linhas dele saem do Saldo DEPOIS de os três livros serem conferidos como inteiros (o ciclo conta as
  do teste nas "Linhas de saldo"), senão todo ciclo com o teste viraria "chegou pela metade";
- o consumo, do `fato_peca_lancada` do Nexus (tudo desde o início, Levi, 25/10/2026); enquanto ele não existe, do livro
  Peças do App (90 dias). A aba Consumo nas OS saiu em 11/11/2026 (o PCM: "Cadastros a corrigir e consumo da OS podem ser
  tirados"), e a conta FICA: o número "Lançadas pelo App" do alto e a versão do cliente (`campo/versao_cliente.py`) a usam.

As melhorias de 30/10/2026 (docs/superpowers/specs/2026-10-30-almoxarifado-melhorias-design.md): a criticidade e a Curva
ABC do cadastro da peça no Fracttal (e o custo) vêm do App no fim dos livros Itens e Saldo. O Nexus sobe antes do App, então
"a coluna não existe no livro" (`tem_curva`, `tem_criticidade`, `tem_custo`) é diferente de "o Fracttal não deu o valor":
o primeiro não cobra nada, o segundo conta na conta do cadastro (`cadastro`, sem tela). O que o Fracttal não deu fica vazio,
nunca "C" nem 0.

Avariada é UMA definição, a do `regua.avariada` (a marca Avariado do catálogo OU o código terminado em -AV): vale na aba
Avariadas, no número do alto e na etiqueta do Catálogo. A avariada com saldo não é erro de cadastro (a peça espera destino): a
aba diz há quanto tempo (`_paradas`, pelos ciclos aplicados do histórico).
"""
from collections import Counter
from datetime import datetime, timedelta, timezone

from flask import abort, current_app, render_template, request

from ..cadastro.tipos import exibir
from ..campo import visao
from ..dados import almoxarifado as A
from ..dados import fato_almoxarifado as F
from ..dados import livros
from ..dados.dominios import norm
from .inventario import regua, revisao
from .inventario.estoque import instante

TELA = "pecas"
_RECUSA = "recusada"


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _num(v) -> float:
    return A.numero(v) or 0.0


# o texto de um campo do cadastro da peça, com o "None" (ou "nan") do `sync-xlsx` como o vazio que é: a mesma definição da
# carga do histórico, que não grava mais a palavra na dimensão do item (`nexus/dados/almoxarifado.py`)
_campo = A.campo


# o ID sem o ".0" que a API às vezes põe ("7.0" é o 7): o mesmo da dimensão de dados, que a carga e o filtro do teste usam
_id = A._id


def _abas(livro) -> dict:
    return visao._ciclo(("_abas", livro), lambda: livros.abas(visao._base(), visao._sessao(), livro))


def _quando(iso) -> str:
    d = visao._dt(iso)
    return d.astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m, %H:%M") if d else "?"


def _dia(data_id) -> str:
    t = _id(data_id)
    return f"{t[6:8]}/{t[4:6]}/{t[:4]}" if len(t) == 8 else ""


# ── as duas fontes do saldo, no mesmo formato ─────────────────────────────────────────────────────────────────────────

def _do_app(ciclo: dict, itens: list[dict], saldo: list[dict], b) -> dict:
    its = {_id(i.get("ID do item")): {"codigo": _txt(i.get("Código")), "nome": A.nome_da_peca(i.get("Nome"), i.get("Descrição")),
                                       "unidade": _txt(i.get("Unidade")), "familia": _txt(i.get("Família")),
                                       "avariado": _txt(i.get("Avariado")).lower() == "sim",
                                       "nao_lido": _txt(i.get("Lido")).lower() == "não",
                                       "criticidade": _campo(i.get("Criticidade")),
                                       "curva": A.curva_abc(i.get("Curva ABC"))} for i in itens}
    linhas = [{"id_item": _id(s.get("ID do item")), "id_almox": _id(s.get("ID do almoxarifado")),
               "almox": _txt(s.get("Almoxarifado")), "usina_id": b.lig.usina_do_fracttal(
                   A.chave_do_local(s.get("Local do almoxarifado")) or ""),
               "saldo": A.numero(s.get("Saldo")), "minimo": A.numero(s.get("Mínimo")),
               "custo": A.custo(s.get("Custo unitário"))} for s in saldo]
    # "tem" é a coluna existir no livro (o App de antes não a manda), e não ela ter valor: o livro sem a coluna não entra na
    # conta do cadastro, o com a coluna e a peça sem valor entra
    return {"inicio": _txt(ciclo.get(A.INICIO)), "fim": _txt(ciclo.get("Fim do ciclo")),
            "lidos": ciclo.get("Itens lidos"), "total": ciclo.get("Itens na lista do Fracttal"), "itens": its,
            "linhas": linhas, "tem_criticidade": bool(itens) and "Criticidade" in itens[0],
            "tem_curva": bool(itens) and "Curva ABC" in itens[0], "tem_custo": bool(saldo) and "Custo unitário" in saldo[0]}


def _do_nexus(ult: dict, abas_nx: dict, teste: frozenset | set = frozenset()) -> dict | None:
    """O último ciclo aplicado no histórico: a foto dele no livro do mês e as dimensões do Nexus. `teste`: os
    almoxarifados de teste (a carga não grava mais as linhas deles, mas o ID pode ser posto depois de uma já gravada)."""
    mes = F.livro_do_mes(int(float(_id(ult.get("data_id")))))
    if F.ABA_SALDO not in _abas(mes):
        return None
    inicio = _txt(ult.get("ciclo_inicio"))
    foto = [l for l in visao._livro(mes, F.ABA_SALDO)
            if _txt(l.get("ciclo_inicio")) == inicio and _id(l.get("id_almoxarifado")) not in teste]
    almox = {_id(a.get("id_almoxarifado")): _txt(a.get("nome"))
             for a in (visao._livro(F.LIVRO, F.ABA_DIM_ALMOX) if F.ABA_DIM_ALMOX in abas_nx else [])}
    # só os itens que estão na foto (a revisão de 25/10/2026): a dimensão guarda todo item já visto, inclusive os
    # desativados há meses, e o item não lido no ciclo apareceria como "sem saldo em nenhum almoxarifado"
    na_foto = {_id(l.get("id_item")) for l in foto}
    dim = visao._livro(F.LIVRO, F.ABA_DIM_ITEM) if F.ABA_DIM_ITEM in abas_nx else []
    its = {_id(i.get("id_item")): {"codigo": _txt(i.get("codigo")), "nome": _txt(i.get("nome")),
                                    "unidade": _txt(i.get("unidade")), "familia": _txt(i.get("familia")),
                                    "avariado": _txt(i.get("avariado")) in ("1", "1.0"), "nao_lido": False,
                                    "criticidade": _campo(i.get("criticidade")),
                                    "curva": A.curva_abc(i.get("curva_abc"))}
           for i in dim if _id(i.get("id_item")) in na_foto}
    linhas = [{"id_item": _id(l.get("id_item")), "id_almox": _id(l.get("id_almoxarifado")),
               "almox": almox.get(_id(l.get("id_almoxarifado")), _id(l.get("id_almoxarifado"))),
               "usina_id": int(float(_id(l.get("usina_id")))) if _id(l.get("usina_id")) else None,
               "saldo": A.numero(l.get("saldo_qtd")), "minimo": A.numero(l.get("minimo_qtd")),
               "custo": A.custo(l.get("custo_unitario_brl"))} for l in foto]
    # No histórico a chave da coluna não diz se o App a mandou: a carga grava as colunas novas (vazias) mesmo com o livro
    # do App de antes, e a dimensão e o livro do mês as têm desde o Nexus novo. Então "tem" é a chave existir E ao menos
    # uma peça trazer valor: o histórico em que nenhuma peça jamais teve curva (ou custo) é o App que não a manda, e contar
    # "todas as peças sem Curva ABC" na conta do cadastro seria cobrar o que o Fracttal nem foi perguntado
    def tem(linhas: list[dict], chave: str) -> bool:
        return any(_campo(l.get(chave)) != "" for l in linhas)

    return {"inicio": inicio, "fim": _txt(ult.get("fim")), "lidos": ult.get("itens_lidos_qtd"),
            "total": ult.get("itens_lista_qtd"), "itens": its, "linhas": linhas,
            "tem_criticidade": tem(dim, "criticidade"), "tem_curva": tem(dim, "curva_abc"),
            "tem_custo": tem(foto, "custo_unitario_brl")}


# ── as partes da tela ────────────────────────────────────────────────────────────────────────────────────────────────

def _usina(b, uid) -> str | None:
    u = b.por_id.get(uid) if uid else None
    return _txt(u.get("nome")) if u else None


def _cliente(b, uid) -> str:
    """O cliente da usina, pelo cadastro (o filtro de cliente do Estoque, 21/12/2026); "" na usina não ligada ou sem cliente."""
    from ..dados import fatos as D
    u = b.por_id.get(uid) if uid else None
    cid = D._id(u.get("cliente_id")) if u else None
    return _txt((getattr(b, "nome_cliente", None) or {}).get(cid)) if cid else ""


def _por_peca(linhas: list[dict]) -> list[dict]:
    """A Reposição agrupada por peça (21/12/2026; o PCM, no mockup de 18/12: "a mesma peça que falta em várias usinas aparece
    uma vez (abre e mostra as usinas), bom para compra em lote"). `linhas`: as abaixo do mínimo e as no limite. Cada grupo: a
    peça, `onde` (as linhas dela, uma por almoxarifado), `falta` (a soma, o que comprar) e `abaixo` (em quantos está abaixo).
    Ordem: as que têm algum almoxarifado abaixo primeiro; depois a criticidade, a curva e a maior falta."""
    grupos: dict = {}
    for x in linhas:
        g = grupos.setdefault(x["id_item"], {k: x.get(k) for k in ("id_item", "codigo", "nome", "familia", "unidade", "busca",
                                                                  "crit_n", "crit_nivel", "crit_nome", "criticidade", "curva")}
                              | {"onde": [], "falta": 0, "abaixo": 0})
        g["onde"].append(x)
        g["falta"] += x["falta"]
        g["abaixo"] += x["situacao"] == "abaixo"
    for g in grupos.values():
        g["almoxes"] = [x["almox"] for x in g["onde"]]
        g["clientes"] = sorted({x["cliente"] for x in g["onde"] if x.get("cliente")})
        g["usinas"] = sorted({x["usina"] for x in g["onde"] if x.get("usina")})
    return sorted(grupos.values(), key=lambda g: (0 if g["abaixo"] else 1, g["crit_n"] or 99, _CURVA_N.get(g["curva"], 3),
                                                  -g["falta"], g["codigo"] or ""))


def _situacao(saldo, minimo) -> str:
    """A situação de uma peça num almoxarifado, na tela: a `A.situacao` (que o histórico também usa e não muda) com o
    SALDO UNITÁRIO separado do "no limite" (Levi, 30/10/2026). Mínimo 1 e saldo 1 é quase todo o "no limite" (a peça que
    ninguém pediu para repor): a próxima saída zera, mas não é pedido de compra por si, e misturada escondia as que
    estão no limite de verdade (saldo 2 e mínimo 2 continua no limite)."""
    sit = A.situacao(saldo, minimo)
    return "saldo_unitario" if sit == "no_limite" and A.numero(saldo) == 1 else sit


_CURVA_N = {"A": 0, "B": 1, "C": 2}


def _ordem(x: dict) -> tuple:
    """A ordem DENTRO de um grupo da Reposição (o grupo vem antes: abaixo do mínimo, no limite, saldo unitário; um crítico
    no limite não passa à frente de uma peça comum abaixo): a criticidade (1.Crítico primeiro; sem número por último), a
    curva (A, B, C; sem curva por último) e, depois, a chave de sempre do grupo (abaixo: a mais longe do mínimo; os
    outros: almoxarifado e código). Sem criticidade nem curva no livro, é a ordem de antes."""
    base = (x["crit_n"] or 99, _CURVA_N.get(x["curva"], 3))
    return base + ((-x["falta"],) if x["situacao"] == "abaixo" else (x["almox"], x["codigo"]))


def _valor(linhas: list[dict], tem_custo: bool) -> tuple[dict | None, int]:
    """O valor em estoque de um almoxarifado, por curva (item 9 das melhorias de 30/10/2026): saldo × custo unitário que o
    Fracttal deu, somado por Curva ABC do cadastro da peça. `({"total", "A", "B", "C", "sem_curva"}, peças sem custo)`.

    A peça COM saldo e sem custo fica fora da soma e é CONTADA à parte (o cartão diz "N peças sem custo no Fracttal"): somar
    como se valesse zero seria inventar o número, e esconder a soma pela metade, enganar (o desenho: "soma pela metade avisa,
    não esconde"). A peça de saldo zero ou não informado não precisa de custo e não conta. O livro sem a coluna de custo (o App
    de antes) é `(None, 0)`: não há o que somar nem o que cobrar, e coluna ausente não é peça sem custo. O total 0 é "nenhuma
    peça entrou na conta" (todas sem saldo informado, zeradas ou sem custo): o cartão diz "–", nunca "R$ 0,00" (a revisão
    final de 04/11/2026)."""
    if not tem_custo:
        return None, 0
    v, sem_custo = {"total": 0.0, "A": 0.0, "B": 0.0, "C": 0.0, "sem_curva": 0.0}, 0
    for x in linhas:
        if not (x["saldo"] or 0) > 0:
            continue
        if x["custo"] is None:
            sem_custo += 1
            continue
        parcela = x["saldo"] * x["custo"]
        v["total"] += parcela
        v[x["curva"] or "sem_curva"] += parcela
    return {k: round(n, 2) for k, n in v.items()}, sem_custo


def _partes(fonte: dict, b) -> dict:
    its, out = fonte["itens"], []
    for l in fonte["linhas"]:
        i = its.get(l["id_item"], {})
        sit = _situacao(l["saldo"], l["minimo"])
        # saldo vazio (o Fracttal não deu o número) é "não informado": fora da Reposição e das contas (a revisão de
        # 25/10/2026: virava "abaixo, falta 2" e uma "zerada" no cartão)
        cod, nome = i.get("codigo") or l["id_item"], i.get("nome", "")
        crit_n, crit_nome = revisao._criticidade(i.get("criticidade"))
        out.append(dict(l, codigo=cod, nome=nome, familia=i.get("familia", ""), unidade=(i.get("unidade") or "").lower(),
                        # `avariado` é a marca crua do App (a coluna Avariado do livro Itens); `avariada` é a definição da
                        # tela (a marca OU o código -AV, `regua.avariada`). A aba, o número do alto e o valor usam SEMPRE a
                        # `avariada`: a peça "SP-3-AV" sem a marca no Fracttal é avariada e `avariado` diria que não
                        avariado=i.get("avariado", False), avariada=regua.avariada(cod, i.get("avariado", False)),
                        situacao=sit, usina=_usina(b, l["usina_id"]), cliente=_cliente(b, l["usina_id"]),
                        falta=max((l["minimo"] or 0) - l["saldo"], 0) if l["saldo"] is not None else 0,
                        busca=norm(f"{cod} {nome}"), criticidade=i.get("criticidade", ""), crit_n=crit_n,
                        crit_nome=crit_nome, crit_nivel=min(crit_n, 4) if crit_n else None, curva=i.get("curva", ""),
                        custo=l.get("custo")))
    abaixo = sorted((x for x in out if x["situacao"] == "abaixo"), key=_ordem)
    limite = sorted((x for x in out if x["situacao"] == "no_limite"), key=_ordem)
    unitario = sorted((x for x in out if x["situacao"] == "saldo_unitario"), key=_ordem)
    for x in abaixo + limite + unitario:
        x["pct"] = min(100, round(100 * x["saldo"] / x["minimo"])) if x["minimo"] else 0
    cards, do_almox = {}, {}
    for x in out:
        do_almox.setdefault(x["id_almox"], []).append(x)
        c = cards.setdefault(x["id_almox"], {"id": x["id_almox"], "nome": x["almox"], "usina": x["usina"],
                                             "cliente": x["cliente"], "busca": norm(f"{x['almox']} {x['usina'] or ''}"), "pecas": 0,
                                             "abaixo": 0, "no_limite": 0, "saldo_unitario": 0, "sem_minimo": 0,
                                             "zeradas": 0, "ok": 0, "nao_informado": 0})
        c["pecas"] += 1
        c["abaixo"] += x["situacao"] == "abaixo"
        c["no_limite"] += x["situacao"] == "no_limite"
        c["saldo_unitario"] += x["situacao"] == "saldo_unitario"
        c["sem_minimo"] += not (x["minimo"] and x["minimo"] > 0)
        c["zeradas"] += x["saldo"] == 0
        c["ok"] += x["situacao"] == "ok"
        c["nao_informado"] += x["situacao"] == "nao_informado"
    for c in cards.values():
        c["pct_ok"] = round(100 * c["ok"] / c["pecas"]) if c["pecas"] else 0
        c["valor"], c["sem_custo"] = _valor(do_almox[c["id"]], fonte.get("tem_custo", False))
        c["valor_txt"] = {k: exibir("moeda", v) for k, v in c["valor"].items()} if c["valor"] else None
    catalogo = []
    for iid, i in its.items():
        onde = [x for x in out if x["id_item"] == iid and (x["saldo"] or 0) > 0]
        catalogo.append(dict(i, id=iid, avariado=regua.avariada(i.get("codigo") or iid, i.get("avariado", False)),
                             total=sum(x["saldo"] for x in onde), almoxes=[x["almox"] for x in onde],
                             clientes=sorted({x["cliente"] for x in onde if x["cliente"]}),
                             usinas=sorted({x["usina"] for x in onde if x["usina"]}),
                             onde=[f"{x['almox']}: {x['saldo']:g}" for x in onde],
                             busca=norm(f"{i.get('codigo', '')} {i.get('nome', '')}")))
    catalogo.sort(key=lambda c: (c["familia"], c["codigo"]))
    sem_min = {}
    for x in out:
        if not (x["minimo"] and x["minimo"] > 0) and x["situacao"] != "nao_informado":
            sem_min[x["almox"]] = sem_min.get(x["almox"], 0) + 1
    # as peças COM saldo sem curva (ou sem criticidade) no Fracttal: completar é lá. None = o livro nem traz a coluna
    # ainda (o App de antes), e aí não há o que cobrar
    com_saldo = {x["id_item"] for x in out if (x["saldo"] or 0) > 0}

    def sem(campo: str, tem) -> int | None:
        return sum(1 for iid in com_saldo if not its.get(iid, {}).get(campo)) if tem else None

    kpis = {"almoxarifados": len(cards), "com_saldo": len(com_saldo),
            "abaixo": len(abaixo), "no_limite": len(limite), "saldo_unitario": len(unitario),
            "sem_minimo": sum(sem_min.values())}      # as avariadas (peça × almoxarifado com saldo) são contadas em `_avariadas`
    # `cadastro` é a conta da aba Cadastro a corrigir, que saiu da tela em 11/11/2026 (a pedido do PCM); a conta ficou
    return {"kpis": kpis, "reposicao": abaixo + limite, "reposicao_por_peca": _por_peca(abaixo + limite),
            "saldo_unitario": unitario, "linhas": out,
            # o filtro de cliente e de usina do Estoque (21/12/2026): só os que têm peça em algum almoxarifado
            "clientes": sorted({x["cliente"] for x in out if x["cliente"]}, key=norm),
            "usinas": sorted({x["usina"] for x in out if x["usina"]}, key=norm),
            "por_almoxarifado": sorted(cards.values(), key=lambda c: c["nome"]), "catalogo": catalogo,
            "tem_criticidade": fonte.get("tem_criticidade", False), "tem_curva": fonte.get("tem_curva", False),
            "tem_custo": fonte.get("tem_custo", False),
            "cadastro": {"sem_minimo": [{"almoxarifado": a, "n": n} for a, n in sorted(sem_min.items())],
                         "sem_curva": sem("curva", fonte.get("tem_curva")),
                         "sem_criticidade": sem("criticidade", fonte.get("tem_criticidade"))}}


def _paradas(chaves: set, hoje) -> dict:
    """Há quanto tempo cada (id_item, id_almox) está com saldo, SEM interrupção, pelos ciclos aplicados do histórico do Nexus
    (`nexus_almoxarifado`: a foto do Saldo de cada ciclo, um livro por mês). Anda do ciclo mais novo para trás enquanto o
    saldo da peça ali for maior que zero; o primeiro ciclo dessa corrida é o `desde`. `hoje` é a data (BRT) do cálculo.

    O que NUNCA se inventa é a data de entrada: a foto é de um ciclo por dia, não de cada saída. Se o saldo já era maior que
    zero no primeiro ciclo do histórico, a parada é "há pelo menos N dias" (`pelo_menos`, com o `inicio` do histórico), porque
    antes dele não se sabe. Saldo zero, vazio ou a peça fora da foto de um ciclo interrompe a corrida (o que não foi medido não
    vira "continuou com saldo"); o ciclo anulado não conta nem interrompe, nem vale como começo do histórico; o ciclo aplicado
    SEM nenhuma linha no livro do mês (livro que não veio) também é pulado, e não interrompe.

    Chave que não deu corrida (sem ciclo aplicado, ou o saldo de hoje ainda não está no histórico) fica fora do resultado:
    a tela diz "sem histórico ainda" em vez de chutar uma data. Sai: {chave: {"desde", "dias", "pelo_menos", "inicio"}}."""
    if not chaves or F.ABA_CICLO not in _abas(F.LIVRO):
        return {}
    bons = {_txt(c.get("ciclo_inicio")): _id(c.get("data_id")) for c in visao._livro(F.LIVRO, F.ABA_CICLO)
            if _txt(c.get("situacao")) == "aplicado" and _id(c.get("anulado")) != "1" and _id(c.get("data_id"))}
    fotos = {}
    for mes in sorted({F.livro_do_mes(int(float(d))) for d in bons.values()}):
        if F.ABA_SALDO not in _abas(mes):
            continue
        for l in visao._livro(mes, F.ABA_SALDO):
            inicio = _txt(l.get("ciclo_inicio"))
            if inicio not in bons:
                continue
            foto = fotos.setdefault(inicio, {})
            chave = (_id(l.get("id_item")), _id(l.get("id_almoxarifado")))
            if chave in chaves:
                foto[chave] = A.numero(l.get("saldo_qtd"))
    ordem = sorted(fotos)                  # o início é um ISO com o mesmo formato: a ordem do texto é a do tempo
    if not ordem:
        return {}
    out = {}
    for chave in chaves:
        corrida = []
        for inicio in reversed(ordem):
            saldo = fotos[inicio].get(chave)
            if saldo is None or saldo <= 0:
                break
            corrida.append(inicio)
        if corrida:
            primeiro = corrida[-1]
            dia = datetime.strptime(bons[primeiro], "%Y%m%d").date()
            out[chave] = {"desde": _dia(bons[primeiro]), "dias": max((hoje - dia).days, 0),
                          "pelo_menos": primeiro == ordem[0], "inicio": _dia(bons[ordem[0]])}
    return out


def _avariadas(linhas: list[dict], tem_custo: bool, hoje) -> list[dict]:
    """A aba Avariadas: cada peça avariada (a definição do `regua.avariada`) COM saldo, num almoxarifado, e há quanto tempo
    ela está parada ali; a mais parada primeiro (sem histórico por último). O valor é saldo × custo unitário só quando o livro
    traz o custo e o Fracttal o deu: sem ele, vazio, nunca 0."""
    av = [x for x in linhas if x["avariada"] and (x["saldo"] or 0) > 0]
    paradas = _paradas({(x["id_item"], x["id_almox"]) for x in av}, hoje)
    out = []
    for x in av:
        p = paradas.get((x["id_item"], x["id_almox"]), {})
        valor = round(x["saldo"] * x["custo"], 2) if tem_custo and x["custo"] is not None else None
        out.append({"id_item": x["id_item"], "id_almox": x["id_almox"], "codigo": x["codigo"], "nome": x["nome"],
                    "familia": x["familia"], "unidade": x["unidade"], "almox": x["almox"], "usina": x["usina"],
                    "cliente": x.get("cliente", ""),
                    "saldo": x["saldo"], "custo": x["custo"], "valor": valor,
                    "valor_txt": exibir("moeda", valor) if valor is not None else "", "busca": x["busca"],
                    "dias": p.get("dias"), "desde": p.get("desde", ""), "pelo_menos": p.get("pelo_menos", False),
                    "inicio": p.get("inicio", "")})
    out.sort(key=lambda a: (a["dias"] is None, -(a["dias"] or 0), a["codigo"], a["almox"]))
    return out


def _consumo(pecas_nx: list[dict] | None, pecas_app: list[dict], fonte: dict) -> tuple[list[dict], str]:
    """As peças lançadas pelo App, do `fato_peca_lancada` (ou, sem ele, do livro Peças), cada uma com `de_outro_almox` (12/11/2026,
    a 15ª coluna do livro Peças): a peça saiu de um almoxarifado que não é da usina da OS. O fato do Nexus não guarda a coluna: a
    marca vem do livro do App pelo ID do lançamento (a janela de 90 dias dele); fora dela, ou no livro de antes da v339, sem
    marca."""
    its = fonte["itens"] if fonte else {}
    nomes = {l["id_almox"]: l["almox"] for l in (fonte or {}).get("linhas", [])}
    da_os = {_txt(p.get("ID do lançamento")): p.get("ID do almoxarifado da usina da OS") for p in pecas_app
             if _txt(p.get("ID do lançamento"))}
    out = []
    if pecas_nx is not None:
        for p in pecas_nx:
            lancada = _id(p.get("lancada")) == "1"
            out.append({"data_id": _id(p.get("data_id")), "os": _txt(p.get("os")), "id_item": _id(p.get("id_item")),
                        "codigo": _txt(p.get("codigo")), "quantidade": _num(p.get("quantidade_qtd")),
                        "id_almox": _id(p.get("id_almoxarifado")),
                        "situacao": "lançada" if lancada else _RECUSA, "recusa": _txt(p.get("recusa")),
                        "de_outro_almox": A.de_outro_almoxarifado(p.get("id_almoxarifado"),
                                                                  da_os.get(_txt(p.get("lancamento_id"))))})
        origem = "nexus"
    else:
        for p in pecas_app:
            iso = _txt(p.get("Usada em")) or _txt(p.get("Recebido em"))
            d = visao._dt(iso)
            out.append({"data_id": d.astimezone(timezone(timedelta(hours=-3))).strftime("%Y%m%d") if d else "",
                        "os": _txt(p.get("OS")), "id_item": _id(p.get("ID do item")), "codigo": _txt(p.get("Código")),
                        "quantidade": _num(p.get("Quantidade")), "id_almox": _id(p.get("ID do almoxarifado")),
                        "situacao": "lançada" if _txt(p.get("Situação")).lower() == "lançada" else _RECUSA,
                        "recusa": _txt(p.get("Motivo da recusa")) or ("outro" if _txt(p.get("Situação")).lower()
                                                                       != "lançada" else ""),
                        "de_outro_almox": A.de_outro_almoxarifado(p.get("ID do almoxarifado"),
                                                                  p.get("ID do almoxarifado da usina da OS"))})
        origem = "app"
    for c in out:
        i = its.get(c["id_item"], {})
        c.update(nome=i.get("nome", ""), familia=i.get("familia", ""), almox=nomes.get(c["id_almox"], c["id_almox"]),
                 dia=_dia(c["data_id"]), busca=norm(f"{c['codigo']} {i.get('nome', '')} {c['os']}"))
    out.sort(key=lambda c: (c["data_id"], c["os"]))
    return out, origem


# ── os almoxarifados que o saldo do ciclo não traz (11/11/2026, item 4 da 2ª rodada do Almoxarifado) ─────────────────────
# O PCM: "atualizar conforme as usinas forem subindo o almoxarifado e ir aparecendo as usinas". Os cartões saíam só das linhas
# do Saldo do App, e o almoxarifado sem peça ligada no Fracttal (o de uma usina nova, cuja contagem ainda não foi gravada: é a
# gravação que liga as peças a ele) não aparecia até o ciclo do App seguinte à gravação. A lista é a união do Saldo, dos
# almoxarifados com contagem no livro do App e dos já vistos no histórico (`dim_almoxarifado`).

def _instante(valor):
    try:
        return instante(valor)
    except ValueError:
        return None


def _contagens_por_almox(teste) -> tuple[dict, bool]:
    """({id do almoxarifado: {"contada_em", "local"}}, se o livro se leu) do livro das contagens do App: o "Contada em" (UTC) da
    contagem mais nova de cada almoxarifado e a usina como o App a manda, sem os de teste. O livro só acrescenta cartões: a falha
    (o banco que caiu só nele) não derruba a tela, que diz que esses cartões não aparecem agora. O App que ainda não publica o
    livro é lido e vazio."""
    try:
        if A.ABA_CONTAGENS not in _abas(A.LIVRO_CONTAGENS):
            return {}, True
        linhas = visao._livro(A.LIVRO_CONTAGENS, A.ABA_CONTAGENS)
    except Exception:       # noqa: BLE001 — só acrescenta cartões; o aviso diz que eles não aparecem agora
        return {}, False
    por: dict[str, dict] = {}
    for l in linhas:
        aid = A.id_ou_vazio(l.get("ID do almoxarifado"))
        if not aid or aid in teste:
            continue
        c = por.setdefault(aid, {"contada_em": "", "local": ""})
        quando = _instante(l.get("Contada em"))
        if quando and (not c["contada_em"] or quando > _instante(c["contada_em"])):
            c["contada_em"] = _txt(l.get("Contada em"))
        c["local"] = c["local"] or _campo(l.get("Usina"))
    return por, True


def _dim_almox(abas_nx) -> tuple[list[dict], bool]:
    """As linhas da `dim_almoxarifado` do histórico do Nexus (todo almoxarifado que um ciclo aplicado já trouxe), e se se leram."""
    if F.ABA_DIM_ALMOX not in abas_nx:
        return [], True
    try:
        return visao._livro(F.LIVRO, F.ABA_DIM_ALMOX), True
    except Exception:       # noqa: BLE001 — só acrescenta cartões
        return [], False


def _sem_saldo(com_saldo: set, contagens: dict, dim: list[dict], b, teste) -> tuple[list[dict], list[dict]]:
    """Os almoxarifados que o saldo do ciclo não traz (`com_saldo`: os que têm linha nele), em duas listas: (os cartões, os
    vistos antes). Os com contagem no livro do App são cartões (`sem_saldo.porque` "contagem", com o "Contada em" da mais nova):
    a usina subindo o almoxarifado. Os só do histórico (`dim_almoxarifado`: um ciclo aplicado já os viu, e o de agora não lista
    peça nenhuma ligada a eles) vão para os "vistos antes", fora dos cartões e do número do alto (a revisão de 11/11/2026: a
    dimensão nunca encolhe, e todo almoxarifado dela, o desativado inclusive, virava "sem saldo ainda" para sempre). O mesmo
    almoxarifado nas duas fontes é um cartão, com o nome da dimensão; sem ela, "Almoxarifado <ID>", como na lista do Inventário. A
    usina vem pela de-para de hoje, como a do saldo (`usina_do_fracttal` sobre o "Cliente - Usina - UF"), e, na dimensão, sem
    ela, a que a carga ligou. Número nenhum: os contadores são None (zero seria inventado, e "0 peças" na tela diria que foi
    lido)."""
    dims = {}
    for r in dim:
        aid = A.id_ou_vazio(r.get("id_almoxarifado"))
        if aid and aid not in teste:
            dims[aid] = r
    out: dict[str, dict] = {}
    for aid in [*contagens, *dims]:
        if aid in com_saldo or aid in out:
            continue
        r, c = dims.get(aid) or {}, contagens.get(aid)
        local = (A.chave_do_local(c["local"]) or c["local"]) if c and c["local"] else _campo(r.get("local"))
        uid = b.lig.usina_do_fracttal(local) if local else None
        if not uid and _campo(r.get("usina_id")) and _id(r.get("usina_id")):
            uid = int(float(_id(r.get("usina_id"))))
        nome = _campo(r.get("nome")) or f"Almoxarifado {aid}"
        out[aid] = {"id": aid, "nome": nome, "usina": _usina(b, uid), "cliente": _cliente(b, uid),
                    "busca": norm(f"{nome} {_usina(b, uid) or local}"),
                    "local": local, **dict.fromkeys(_NUMEROS_DO_CARTAO), "valor": None, "valor_txt": None,
                    "sem_saldo": {"porque": "contagem" if c else "visto_antes", "contada_em": c["contada_em"] if c else ""}}
    cartoes = [c for c in out.values() if c["sem_saldo"]["porque"] == "contagem"]
    return cartoes, sorted((c for c in out.values() if c["sem_saldo"]["porque"] == "visto_antes"), key=lambda c: c["nome"])


_NUMEROS_DO_CARTAO = ("pecas", "abaixo", "no_limite", "saldo_unitario", "sem_minimo", "zeradas", "ok", "nao_informado", "pct_ok",
                      "sem_custo")


def _vistos_por_ultimo(ids: set) -> dict[str, str]:
    """{id do almoxarifado: "dd/mm/aaaa"}: o dia do ciclo aplicado (e não anulado) mais novo do histórico em que ele tinha linha
    no saldo (a foto do mês, `nexus_almoxarifado_saldo_AAAA_MM`). Lê os meses do mais novo para trás e para quando achou todos:
    a cota aqui é a do banco. O que nenhuma foto traz fica de fora (a tela diz "sem data no histórico", nunca uma data
    inventada). Só enfeita: a falha de leitura devolve o que já achou."""
    if not ids:
        return {}
    try:
        if F.ABA_CICLO not in _abas(F.LIVRO):
            return {}
        bons = {_txt(c.get("ciclo_inicio")): _id(c.get("data_id")) for c in visao._livro(F.LIVRO, F.ABA_CICLO)
                if _txt(c.get("situacao")) == "aplicado" and _id(c.get("anulado")) != "1" and _id(c.get("data_id"))}
        falta, out = set(ids), {}
        for mes in sorted({F.livro_do_mes(int(float(d))) for d in bons.values()}, reverse=True):
            if not falta:
                break
            if F.ABA_SALDO not in _abas(mes):
                continue
            neste: dict[str, str] = {}
            for l in visao._livro(mes, F.ABA_SALDO):
                aid, inicio = _id(l.get("id_almoxarifado")), _txt(l.get("ciclo_inicio"))
                if aid in falta and inicio in bons and bons[inicio] > neste.get(aid, ""):
                    neste[aid] = bons[inicio]
            for aid, data_id in neste.items():
                out[aid] = _dia(data_id)
                falta.discard(aid)
        return out
    except Exception:       # noqa: BLE001 — só enfeita: sem a data, "sem data no histórico"
        return {}


SEM_CONTAGENS = ("O livro das contagens do App não foi lido agora: os almoxarifados que só têm contagem do inventário não "
                 "aparecem nesta lista. Tente de novo em alguns minutos.")
SEM_HISTORICO = ("O histórico do Nexus não foi lido agora: os almoxarifados que só ele conhece não aparecem nesta lista. Tente "
                 "de novo em alguns minutos.")


def montar():
    """Tudo o que a tela mostra (cópia de 5 min e renovada por trás, como as telas do Campo)."""
    def calcular():
        abas_app = {l: _abas(l) for l in (A.LIVRO_CICLO, A.LIVRO_ITENS, A.LIVRO_SALDO, A.LIVRO_PECAS)}
        if not all(abas_app[l] for l in (A.LIVRO_CICLO, A.LIVRO_ITENS, A.LIVRO_SALDO)):
            return {"estado": "sem_livro"}
        ciclo, itens = visao._livro(A.LIVRO_CICLO, A.ABA_CICLO), visao._livro(A.LIVRO_ITENS, A.ABA_ITENS)
        saldo = visao._livro(A.LIVRO_SALDO, A.ABA_SALDO)
        pecas_app = visao._livro(A.LIVRO_PECAS, A.ABA_PECAS) if abas_app[A.LIVRO_PECAS] else []
        abas_nx = _abas(F.LIVRO)
        b, aviso = visao._Base(), ""
        ciclos = visao._livro(F.LIVRO, F.ABA_CICLO) if F.ABA_CICLO in abas_nx else []
        anulados = {_txt(c.get("ciclo_inicio")) for c in ciclos if _id(c.get("anulado")) == "1"}
        bons = [c for c in ciclos if _txt(c.get("situacao")) == "aplicado" and _id(c.get("anulado")) != "1"]
        inicio = A.ciclo_comum(ciclo, itens, saldo)
        # por que o ciclo do App não serve (a revisão de 25/10/2026: os livros que chegaram pela metade e o ciclo
        # anulado no Nexus também vão para a reserva)
        porque = ("Os livros do App chegaram de ciclos diferentes" if not inicio
                  else f"Os livros do App chegaram pela metade ({A.conferir_ciclo(ciclo, itens, saldo)})"
                  if A.conferir_ciclo(ciclo, itens, saldo)
                  else "O último ciclo do App leu menos de 90% dos itens" if not A.completo(ciclo[0])
                  else f"O ciclo de {_quando(inicio)} foi anulado no Nexus" if inicio in anulados else "")
        cfg = current_app.config
        if not porque:
            # o teste sai AGORA, depois de `conferir_ciclo` (que conta as linhas do livro inteiro)
            fonte = _do_app(ciclo[0], itens, A.sem_almoxarifado_de_teste(saldo, cfg), b)
            antes = [c for c in bons if _txt(c.get("ciclo_inicio")) != inicio]
            n_antes = A.numero(max(antes, key=lambda c: _txt(c.get("ciclo_inicio"))).get("itens_lista_qtd")) if antes \
                else None
            n_agora = A.numero(fonte["total"])
            if n_antes and n_agora is not None and n_agora < A.COMPLETUDE_MIN * n_antes:
                aviso = (f"O Fracttal listou {n_agora:g} itens, {n_antes - n_agora:g} a menos que no ciclo anterior: "
                         "confira se o catálogo foi limpo.")
        else:
            fonte = _do_nexus(max(bons, key=lambda c: _txt(c.get("ciclo_inicio"))), abas_nx,
                              A.ids_de_teste(cfg)) if bons else None
            if not fonte:
                return {"estado": "incoerente",
                        "aviso": f"{porque}, e o Nexus ainda não guardou um ciclo bom: nenhum número até o próximo."}
            aviso = f"{porque}: mostrando o saldo de {_quando(fonte['inicio'])}."
        fim = visao._dt(fonte["fim"] or fonte["inicio"])
        if fim and visao._agora() - fim > timedelta(hours=A.CICLO_VELHO_H):
            aviso = (aviso + " " if aviso else "") + (f"Saldo de {_quando(fonte['fim'] or fonte['inicio'])}: a "
                                                       "varredura do App não publicou desde então.")
        d = _partes(fonte, b)
        # a união com os almoxarifados que o saldo do ciclo não traz (item 4 de 11/11/2026), na mesma cópia de 5 min
        teste = A.ids_de_teste(cfg)
        contagens, contagens_lidas = _contagens_por_almox(teste)
        dim, dim_lida = _dim_almox(abas_nx)
        extras, vistos = _sem_saldo({c["id"] for c in d["por_almoxarifado"]}, contagens, dim, b, teste)
        d["por_almoxarifado"] = sorted(d["por_almoxarifado"] + extras, key=lambda c: c["nome"])
        # o número do alto conta os que têm saldo ou contagem; os vistos antes ficam num grupo recolhido, com a data
        d["kpis"]["almoxarifados"], d["kpis"]["sem_saldo"] = len(d["por_almoxarifado"]), len(extras)
        quando = _vistos_por_ultimo({c["id"] for c in vistos})
        d["vistos_antes"] = [dict(c, visto_em=quando.get(c["id"], "")) for c in vistos]
        # o cliente e a usina de quem ainda não tem saldo também se escolhem na barra (22/12/2026)
        for chave, campo in (("clientes", "cliente"), ("usinas", "usina")):
            d[chave] = sorted(set(d[chave]) | {c[campo] for c in extras if c[campo]}, key=norm)
        d["avisos_sem_saldo"] = [m for lido, m in ((contagens_lidas, SEM_CONTAGENS), (dim_lida, SEM_HISTORICO)) if not lido]
        d["avariadas"] = _avariadas(d["linhas"], d["tem_custo"], visao._agora().date())
        d["kpis"]["avariadas"] = len(d["avariadas"])
        pecas_nx = visao._livro(F.LIVRO, F.ABA_PECA) if F.ABA_PECA in abas_nx else None
        d["consumo"], d["consumo_fonte"] = _consumo(pecas_nx, pecas_app, fonte)
        d["kpis"]["lancadas"] = sum(1 for c in d["consumo"] if c["situacao"] == "lançada")
        d["kpis"]["recusadas"] = sum(1 for c in d["consumo"] if c["situacao"] == _RECUSA)
        # a peça lançada que saiu de outro almoxarifado que não o da usina da OS (o App v339; a 15ª coluna do livro Peças)
        d["kpis"]["de_outro_almox"] = sum(1 for c in d["consumo"] if c["situacao"] == "lançada" and c["de_outro_almox"])
        d["cadastro"]["recusadas"] = [c for c in d["consumo"] if c["situacao"] == _RECUSA]
        n = (lambda v: f"{A.numero(v):g}" if A.numero(v) is not None else "?")        # "574.0" da API vira "574"
        d.update(estado="ok", aviso=aviso, ciclo={"fim": _quando(fonte["fim"] or fonte["inicio"]),
                                                  "lidos": n(fonte["lidos"]), "total": n(fonte["total"]),
                                                  "inicio_iso": fonte["inicio"], "fim_iso": fonte["fim"]},
                 almoxarifados=sorted({x["almox"] for x in d["linhas"]}),
                 familias=sorted({i["familia"] for i in fonte["itens"].values() if i["familia"]}))
        return d
    return visao._ler(("pcm_almoxarifado",), calcular)


# a ordem das peças de um almoxarifado aberto: o grupo de gravidade vem antes (como na Reposição: abaixo do mínimo, no limite,
# saldo unitário) e depois as sem mínimo (a zerada sem mínimo é uma delas), as em dia e, por último, as sem saldo informado
_GRUPO = {"abaixo": 0, "no_limite": 1, "saldo_unitario": 2, "sem_minimo": 3, "zerada": 3, "ok": 4, "nao_informado": 5}


def _pecas_do_almox(linhas: list[dict], id_almox: str) -> list[dict]:
    """As peças de UM almoxarifado, do grupo mais grave ao em dia e, dentro dele, na ordem da Reposição (`_ordem`: a
    criticidade, a curva e o resto). Filtra as linhas da conta guardada (`montar`): abrir as peças não lê o Fracttal."""
    return sorted((x for x in linhas if x["id_almox"] == id_almox), key=lambda x: (_GRUPO[x["situacao"]], _ordem(x)))


_BRT = timezone(timedelta(hours=-3))


def _porque_sem_saldo(c: dict, d: dict, gravada_em: str | None) -> str:
    """Por que o cartão (o da contagem) não tem saldo, sem prometer o que já não veio. Com a contagem gravada no Fracttal
    (`gravada_em`, a `peca_gravada` mais nova do almoxarifado), o saldo vem no próximo ciclo do App, porque a gravação liga as
    peças ao almoxarifado; gravada ANTES do ciclo que a tela mostra, o ciclo já devia ter trazido o saldo, e o cartão manda conferir
    as peças ligadas no Fracttal. Sem a gravação (ou com o inventário que não se leu agora), a contagem foi enviada e o saldo vem
    depois da gravação."""
    ciclo = d.get("ciclo") or {}
    if gravada_em:
        inicio, gravada = _instante(ciclo.get("inicio_iso")), _instante(gravada_em)
        if inicio and gravada and gravada < inicio:
            return (f"Contagem gravada no Fracttal, e o ciclo do App de {ciclo.get('fim', '')} não trouxe o saldo: confira no "
                    "Fracttal as peças ligadas a este almoxarifado.")
        return "Contagem gravada no Fracttal: o saldo vem no próximo ciclo do App."
    q = _instante(c["sem_saldo"]["contada_em"])
    dia = f" em {q.astimezone(_BRT):%d/%m/%Y}" if q else ""
    return f"Contagem enviada{dia}: o saldo vem no próximo ciclo do App depois da gravação."


def _cartoes(d: dict, r: dict | None) -> list[dict]:
    """Os cartões da aba Por almoxarifado com a última contagem gravada do inventário: "dd/mm/aaaa"; "" se o livro foi lido e
    não tem nenhuma gravada daquele almoxarifado ("sem contagem gravada na janela lida"); e None se o inventário não deu para ler
    ou o App ainda não publica o livro (a linha não aparece). Ela vem de fora da conta de 5 min, como o número da aba Inventário:
    o estado das contagens muda a cada gravação. `r`: o `revisao.resumo` (ou None). O cartão sem saldo (item 4 de 11/11/2026)
    ganha o `porque` (`_porque_sem_saldo`). Cópias: a conta guardada é de todos."""
    from .inventario import andamento as AN
    ultimas = None if r is None else r.get("ultimas")
    gravadas = (r or {}).get("gravadas_em") or {}
    auditoria = (r or {}).get("auditoria")       # None: o inventário não foi lido (a linha fica sem o selo)
    avariadas = Counter(x["id_almox"] for x in d.get("avariadas") or [])       # a coluna Avariadas (22/12/2026, o mockup do PCM)
    out = []
    for c in d.get("por_almoxarifado", []):
        c = dict(c, ultima_contagem=None if ultimas is None else ultimas.get(c["id"], ""), avariadas=avariadas.get(c["id"], 0))
        if auditoria is not None:
            # o selo da auditoria do mês (21/12/2026), a mesma conta do Andamento; fora do livro lido é "nunca auditada"
            sit = (auditoria.get(str(c["id"])) or {}).get("situacao", AN.NUNCA)
            c["auditoria"] = {"situacao": sit, "rotulo": AN.ROTULO[sit], "tom": AN.TOM[sit],
                              "recontagem": bool((auditoria.get(str(c["id"])) or {}).get("recontagem"))}
        if c.get("sem_saldo"):
            c["porque"] = _porque_sem_saldo(c, d, gravadas.get(c["id"]))
        out.append(c)
    return out


def do_cliente() -> tuple[dict, bool]:
    """(o almoxarifado das usinas do cliente da sessão, se não deu para ler): a conta da versão do cliente (10/11/2026,
    entrega 2; sem custo nem a gestão do PCM), que o Início do cliente usa para o número do cartão."""
    from ..auth import setor_telas as ST
    from ..campo import versao_cliente as VCL
    g = montar()
    d = g.dados or {}
    ok = d.get("estado") == "ok"
    return VCL.almoxarifado(d if ok else {}, ST.usinas_do_cliente() or set(), ST.mes_do_cliente()), bool(g.erro) or not ok


def registrar(bp) -> None:
    @bp.route(f"/{TELA}", endpoint=TELA)
    def tela():
        from ..auth import setor_telas as ST
        if ST.visao_de_cliente():
            mes = ST.mes_do_cliente()
            r, erro = do_cliente()
            if request.args.get("formato"):
                # o Excel e o PDF de um almoxarifado (22/12/2026, Levi), no mesmo endereço da tela: o portão do cliente só
                # abre o exato
                from ..campo import cliente_relatorio as CR
                a = next((x for x in r["almoxarifados"] if str(x["id"]) == request.args.get("almox")), None)
                return CR.resposta("almoxarifado", a, request.args["formato"], mes_nome=ST.nome_do_mes(mes),
                                   saldo_de=r["saldo_de"])
            return render_template("pcm/almoxarifado_cliente.html", r=r,
                                   mes_nome=ST.nome_do_mes(mes), erro=erro)
        g = montar()
        d = g.dados or {}
        # quantas contagens do inventário esperam o PCM (o número da aba Inventário) e a última contagem gravada de cada
        # almoxarifado; fora da conta guardada de 5 min, porque o estado vem dos eventos e muda a cada revisão. UMA chamada ao
        # `revisao.resumo` por abertura: a falha de leitura não fica guardada, e duas chamadas leriam o livro duas vezes justo
        # quando o banco está ruim. Sem ler o livro, a aba segue sem número e o cartão sem a linha
        cfg = current_app.config
        r = revisao.resumo(cfg)
        # a Minha fila (21/12/2026): o que espera o PCM, das contas que já existem (`almox_fila`); nada lê o Fracttal aqui
        from . import almox_fila, almox_filtro
        from .inventario import requisicoes
        contas = almox_fila.contas(cfg, inventario_lido=r is not None)
        fila = almox_fila.montar(d, r, contas, requisicoes.fila_lembrada())
        return render_template("pcm/almoxarifado.html", d=d, erro=g.erro,
                               inventario_a_revisar=None if r is None else r["n"],
                               cartoes=_cartoes(d, r), fila=fila, auditadas=contas["auditadas"],
                               f_barra=almox_filtro.barra(request.args, clientes=d.get("clientes"), usinas=d.get("usinas")))

    @bp.route(f"/{TELA}/almox/<id_almox>", endpoint="pecas_almox")
    def pecas_almox(id_almox):
        """O pedaço HTML com as peças de um almoxarifado (item 1 das melhorias de 30/10/2026): o botão "Ver peças" do cartão o
        busca no 1º clique. Sai da MESMA conta guardada de 5 min da tela (`montar`), sem ler o Fracttal nem o banco de novo:
        a página não engorda com as peças de todos os almoxarifados, que são centenas de linhas. Sub-rota da tela: quem não
        vê o Almoxarifado (outro setor) não vê as peças (o portão de setor olha o prefixo `/t/pcm/pecas`)."""
        g = montar()
        d = g.dados or {}
        if d.get("estado") != "ok":
            abort(503 if g.erro else 404)          # a fonte caiu agora, ou a tela nem tem cartão para abrir
        pecas = _pecas_do_almox(d["linhas"], _id(id_almox))
        if not pecas:
            abort(404)
        return render_template("pcm/_almox_pecas.html", pecas=pecas, tem_criticidade=d["tem_criticidade"],
                               tem_curva=d["tem_curva"])

