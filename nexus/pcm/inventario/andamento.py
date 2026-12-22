"""Andamento do inventário: a situação da auditoria do mês, por almoxarifado, por usina e por cliente (21/12/2026).

O PCM, com o mockup de 18/12/2026: "Andamento do inventário por cliente" (hoje só existia na planilha de Status), e a mesma
conta na visão do supervisor ("% de usinas auditadas no mês, em andamento, a refazer e nunca auditadas"). É UMA conta só,
usada no Andamento do PCM, no selo do Por almoxarifado e na tela do supervisor: se cada tela contasse do seu jeito, o número
do supervisor não bateria com o do PCM.

Como conta (a regra do PCM, a do mockup), por almoxarifado e no mês pedido (o de Brasília):
- **auditada**: uma contagem INTEIRA contada no mês e gravada pelo PCM (`gravada`, `gravada_com_conflitos`, `concluida`). A
  contagem do mês que o PCM recusou inteira (`recontagem_pedida`) também conta, com a marca `recontagem`: o técnico foi lá e
  contou, e a recontagem aparece à parte, como pendência. A marca sai quando ele reconta (uma contagem inteira mais nova que
  a recusada, mesmo que o PCM ainda não a tenha gravado: o que falta passou a ser do PCM; a revisão de 22/12/2026);
- **andamento**: o técnico contou no mês e o PCM ainda revisa ou grava (`nova`, `revisada`, `gravando`);
- **refazer**: existe contagem, mas a última é de outro mês;
- **nunca**: nenhuma contagem que o Nexus conheça (o livro do App guarda 90 dias; antes disso vale o evento do livro do
  inventário).
A recontagem só de algumas peças (a que traz o "Recontagem de") não audita o almoxarifado: não contou tudo. A `substituida` e
a `cancelada` não contam (a nova está no lugar; a repetida nunca valeu). O dia é o "Contada em", o do celular: a auditoria é
a contagem do técnico, não o dia em que o PCM gravou.

Por usina: a PIOR situação dos almoxarifados dela (a usina com dois só está auditada com os dois). Fora da conta (`fora`): a
usina marcada "sem almoxarifado" ou "compartilha" em Usinas e almoxarifados, e a que não tem almoxarifado ligado no Fracttal
nem marcação (essa não tem o que contar; a Minha fila já cobra a marcação).

Tudo aqui é conta pura sobre o que as outras leituras já trouxeram (`leitura.ler`, o livro do inventário, o cadastro e as
marcações); `montar` junta as leituras, e nada aqui grava.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ...dados import almoxarifado as A
from .estoque import instante

BRT = timezone(timedelta(hours=-3))
AUDITADA, ANDAMENTO, REFAZER, NUNCA, FORA = "auditada", "andamento", "refazer", "nunca", "fora"
ORDEM = (NUNCA, REFAZER, ANDAMENTO, AUDITADA)                   # da pior para a melhor: a usina fica com a pior
ROTULO = {AUDITADA: "Auditada", ANDAMENTO: "Em andamento", REFAZER: "A refazer", NUNCA: "Nunca auditada",
          FORA: "Fora da conta"}
TOM = {AUDITADA: "ok", ANDAMENTO: "info", REFAZER: "alerta", NUNCA: "critico", FORA: "neutro"}
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
MESES_INTEIROS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
                  "novembro", "dezembro")
_GRAVADAS = ("gravada", "gravada_com_conflitos", "concluida")
_COM_O_PCM = ("nova", "revisada", "gravando")
_NAO_CONTAM = ("substituida", "cancelada")
_DO_HISTORICO = ("peca_gravada", "contagem_concluida")


def mes_de(agora: datetime) -> tuple[int, int]:
    """(ano, mês) de Brasília: a contagem das 22h do dia 31 é do mês que acaba, não do seguinte (UTC)."""
    d = agora.astimezone(BRT)
    return d.year, d.month


def meses_ate(mes: tuple[int, int], quantos: int = 3) -> list[tuple[int, int]]:
    """Os `quantos` meses que terminam em `mes`, do mais velho ao mais novo."""
    out, (a, m) = [], mes
    for _ in range(quantos):
        out.append((a, m))
        a, m = (a - 1, 12) if m == 1 else (a, m - 1)
    return out[::-1]


def _dia(iso) -> datetime | None:
    try:
        return instante(iso).astimezone(BRT)
    except (ValueError, TypeError):
        return None


def por_almoxarifado(contagens: list[dict], eventos: list[dict], mes: tuple[int, int], teste=()) -> dict[str, dict]:
    """{id_almox: {"situacao", "recontagem", "ultima" (datetime de Brasília ou None), "contagem_id"}} de todo almoxarifado
    que tem contagem ou evento; o que não aparece aqui nunca foi contado. `contagens`: as da `leitura.ler` (com o `estado`);
    `eventos`: os do livro do inventário; `teste`: os IDs do almoxarifado de teste, que ficam de fora."""
    teste = {str(t) for t in teste}
    out: dict[str, dict] = {}
    recontada: dict[str, datetime] = {}             # a contagem inteira mais nova que não é a recusada, de cada almoxarifado
    recusada: dict[str, datetime] = {}
    for c in contagens:
        aid = A.id_ou_vazio(c.get("id_almox"))
        dia = _dia(c.get("contada_em"))
        if not aid or aid in teste or dia is None or c.get("estado") in _NAO_CONTAM or A._txt(c.get("recontagem_de")):
            continue
        o = out.setdefault(aid, {"situacao": REFAZER, "recontagem": False, "ultima": None, "contagem_id": ""})
        if o["ultima"] is None or dia > o["ultima"]:
            o["ultima"] = dia
        est = c.get("estado")
        quando = recusada if est == "recontagem_pedida" else recontada
        quando[aid] = max(dia, quando.get(aid, dia))
        if (dia.year, dia.month) != mes:
            continue
        nova = AUDITADA if est in _GRAVADAS or est == "recontagem_pedida" else ANDAMENTO if est in _COM_O_PCM else None
        if nova and ORDEM.index(nova) > ORDEM.index(o["situacao"]):
            o["situacao"], o["contagem_id"] = nova, A._txt(c.get("contagem_id"))
            o["recontagem"] = est == "recontagem_pedida"
        elif nova == AUDITADA and est in _GRAVADAS:
            o["recontagem"] = False                 # a gravada do mês vale mais que a recusada do mesmo mês
    for aid, o in out.items():
        if o["recontagem"] and aid in recontada and recontada[aid] > recusada[aid]:
            o["recontagem"] = False
    # o que o livro do App já não entrega (mais de 90 dias): a contagem que o PCM gravou deixou evento, e a usina não é "nunca"
    for e in eventos:
        aid = A.id_ou_vazio(e.get("id_almoxarifado"))
        if A._txt(e.get("tipo")) not in _DO_HISTORICO or not aid or aid in teste:
            continue
        dia = _dia(e.get("quando"))
        if dia is None:
            continue
        o = out.setdefault(aid, {"situacao": REFAZER, "recontagem": False, "ultima": None, "contagem_id": ""})
        if o["ultima"] is None:                     # só quando não há contagem no livro do App: o dia do evento é o da gravação
            o["ultima"] = dia
    return out


def por_usina(usinas: dict, marcadas: dict, almox_da_usina: dict, do_almox: dict[str, dict]) -> list[dict]:
    """Uma linha por usina do cadastro com o local no Fracttal: `id`, `nome`, `cliente`, `situacao`, `rotulo`, `tom`,
    `recontagem`, `ultima` (dd/mm/aaaa ou ""), `almoxarifados` ([{"id", "nome", "situacao"}]) e, na de fora da conta, `nota`
    (por quê). `usinas`: `almox_usinas.usinas_com_fracttal`; `marcadas`: as do livro das usinas e almoxarifados;
    `almox_da_usina`: {usina_id: {id_almox: nome}}; `do_almox`: a `por_almoxarifado`."""
    from ..almox_usinas import cliente_do_local
    linhas = []
    for u in usinas.values():
        m = marcadas.get(u["id"]) or {}
        sit_m = m.get("situacao")
        almoxes = [{"id": aid, "nome": nome, **_do(do_almox, aid)} for aid, nome in sorted((almox_da_usina.get(u["id"]) or {}).items(),
                                                                                          key=lambda x: x[1])]
        linha = {"id": u["id"], "nome": u["nome"], "cliente": u.get("cliente") or cliente_do_local(u.get("local")),
                 "recontagem": False, "ultima": "", "ultima_dia": None, "almoxarifados": almoxes, "nota": ""}
        if sit_m in ("sem_almoxarifado", "compartilha"):
            linha.update(situacao=FORA, nota="sem almoxarifado" if sit_m == "sem_almoxarifado"
                         else f"guarda no de {A._txt(m.get('usina_dona')) or 'outra usina'}")
        elif not almoxes and sit_m != "proprio":
            linha.update(situacao=FORA, nota="sem almoxarifado ligado no Fracttal, falta marcar")
        elif not almoxes:
            # marcada "próprio" e o saldo do Fracttal não traz almoxarifado dela: conta (o PCM disse que tem), e a nota diz
            # por que não há o que abrir (caso real de 21/12/2026: 68 das 77 "nunca auditadas" eram assim)
            linha.update(situacao=NUNCA, nota="marcada Próprio, sem almoxarifado no saldo do Fracttal")
        else:
            pior = min(almoxes, key=lambda a: ORDEM.index(a["situacao"]))
            ultimas = [a["ultima_dia"] for a in almoxes if a["ultima_dia"]]
            linha.update(situacao=pior["situacao"], recontagem=any(a["recontagem"] for a in almoxes),
                         ultima_dia=max(ultimas) if ultimas else None)
            linha["ultima"] = linha["ultima_dia"].strftime("%d/%m/%Y") if linha["ultima_dia"] else ""
        linha["rotulo"], linha["tom"] = ROTULO[linha["situacao"]], TOM[linha["situacao"]]
        linhas.append(linha)
    return sorted(linhas, key=lambda x: (A._txt(x["cliente"]).lower(), A._txt(x["nome"]).lower()))


def _do(do_almox: dict, aid: str) -> dict:
    o = do_almox.get(str(aid)) or {}
    return {"situacao": o.get("situacao", NUNCA), "recontagem": bool(o.get("recontagem")), "ultima_dia": o.get("ultima"),
            "contagem_id": o.get("contagem_id", "")}


def _pct(n: int, total: int) -> int | None:
    """O meio para cima, como a página faz ao filtrar: o `round` do Python dava 12% no 12,5% (3 de 24 usinas), e a página, 13%."""
    return (200 * n + total) // (2 * total) if total else None


def contas(linhas: list[dict]) -> dict:
    """{"total" (as que contam), "auditada", "andamento", "refazer", "nunca", "fora", "pct"}: o `pct` é das que contam; sem
    nenhuma que conte, None (não é 0%: não há o que auditar)."""
    c = {s: sum(1 for x in linhas if x["situacao"] == s) for s in (*ORDEM, FORA)}
    c["total"] = len(linhas) - c[FORA]
    c["pct"] = _pct(c[AUDITADA], c["total"])
    return c


def por_cliente(linhas: list[dict]) -> list[dict]:
    """A barra de cada cliente: `cliente`, as contas dele e as usinas, na ordem do nome."""
    grupos: dict[str, list] = {}
    for x in linhas:
        grupos.setdefault(x["cliente"] or "Sem cliente", []).append(x)
    return [{"cliente": cli, **contas(us), "usinas": us} for cli, us in sorted(grupos.items(), key=lambda g: g[0].lower())]


def montar(cfg, agora: datetime | None = None, b=None) -> dict:
    """O que as telas mostram: `linhas` (a `por_usina` do mês de agora), `contas`, `clientes` (a `por_cliente`), `meses` (o
    % de auditadas dos 3 últimos meses, por usina: `[{"rotulo", "ids": {usina_id: situação}}]`), `recontagens` (os pedidos
    de recontagem que esperam o técnico, com o almoxarifado e o dia) e `mes` (o nome do mês). Levanta
    `fato_inventario.Recusada` se o livro do App ou o do inventário não foram lidos: número pela metade não vai à tela."""
    from ...campo import visao
    from ...dados import almox_usinas as AU
    from ...dados import fato_inventario as F
    from .. import almox_usinas
    from . import leitura
    agora = agora or datetime.now(timezone.utc)
    d = leitura.ler(cfg)
    eventos = F.ler(cfg)[F.ABA_EVENTO]              # a cópia de 2 min que a `leitura.ler` acabou de usar
    teste = A.ids_de_teste(cfg)
    b = b or visao._Base()
    usinas = almox_usinas.usinas_com_fracttal(b)
    almox_da_usina, almox_lido = almox_usinas.almox_ids_por_usina(b)
    est = AU.ler(cfg)
    mes = mes_de(agora)
    meses = []
    for m in meses_ate(mes):
        ls = por_usina(usinas, est["marcadas"], almox_da_usina, por_almoxarifado(d["contagens"], eventos, m, teste))
        meses.append({"mes": m, "rotulo": MESES[m[1] - 1], "ids": {x["id"]: x["situacao"] for x in ls}, "linhas": ls})
    linhas = meses[-1]["linhas"]
    # o pedido de recontagem com o nome do almoxarifado e as usinas dele (a tela do supervisor recorta pelas usinas)
    usinas_do_almox: dict[str, list] = {}
    nome_do_almox = dict(d.get("almoxarifados") or {})
    for uid, almoxes in almox_da_usina.items():
        for aid, nome in almoxes.items():
            usinas_do_almox.setdefault(str(aid), []).append(uid)
            nome_do_almox.setdefault(str(aid), nome)
    itens = d.get("itens") or {}
    rec = leitura.pedidos_de_recontagem(d["contagens"], eventos, agora, teste)
    for p in rec["esperando"]:
        aid = str(p.get("id_almox") or "")
        dia = _dia(p.get("quando"))
        p["almox"] = nome_do_almox.get(aid) or f"Almoxarifado {aid}"
        p["usina_ids"] = usinas_do_almox.get(aid, [])
        p["pedida_em"] = dia.strftime("%d/%m/%Y") if dia else ""
        p["dias"] = (agora.astimezone(BRT).date() - dia.date()).days if dia else None
        p["peca"] = A._txt((itens.get(p.get("id_item")) or {}).get("nome")) if p.get("id_item") else ""
    return {"linhas": linhas, "contas": contas(linhas), "clientes": por_cliente(linhas),
            "meses": [{"rotulo": m["rotulo"], "ids": m["ids"]} for m in meses], "mes": MESES_INTEIROS[mes[1] - 1],
            "recontagens": rec["esperando"], "contagens": d["contagens"], "itens": itens,
            "usinas_do_almox": usinas_do_almox, "do_almox": por_almoxarifado(d["contagens"], eventos, mes, teste),
            "almox_lido": almox_lido, "marcacoes_lidas": est.get("lido_em") is not None, "livro_existe": d["livro_existe"]}


CHAVE = ("pcm_inventario_andamento",)
# a frase de quem não leu: a cópia de 5 min troca o erro por "Não consegui ler o banco (Recusada)", e a tela diz qual livro foi
_MOTIVO: dict = {}


def lido(cfg) -> tuple[dict | None, str]:
    """(o `montar`, "") pela cópia de 5 min das telas, ou (None, o motivo) quando não leu: o Andamento do PCM, o selo do
    Por almoxarifado e a tela do supervisor leem a MESMA cópia, e o número de um bate com o do outro.

    A leitura pela metade também não vale (22/12/2026): sem o saldo do App, toda usina "Próprio" virava "Nunca auditada" (e a
    cobrança pronta ia ao técnico); sem as marcações, as que não têm almoxarifado ligado saíam da conta, e o % subia sozinho.
    Levantar aqui faz a `visao._ler` manter a cópia boa de antes, e só sem cópia nenhuma a tela diz o que faltou."""
    from ...campo import visao
    from ...dados import fato_inventario as F

    def calcular():
        _MOTIVO.clear()
        try:
            d = montar(cfg)
        except F.Recusada as e:
            _MOTIVO["texto"] = str(e)
            raise
        if not d["almox_lido"] or not d["marcacoes_lidas"]:
            _MOTIVO["texto"] = (("O saldo do Fracttal (a varredura do App) não foi lido" if not d["almox_lido"] else
                                 "As marcações de Usinas e almoxarifados não foram lidas") +
                                " agora, e sem isso a conta sairia errada. Tente de novo em instantes.")
            raise RuntimeError(_MOTIVO["texto"])
        return d
    g = visao._ler(CHAVE, calcular)
    if g.erro or not g.dados:
        return None, str((g.erro and _MOTIVO.get("texto")) or g.erro or "O inventário não foi lido agora.")
    return g.dados, ""


def pct_do_mes(ids: dict, so: set | None = None) -> int | None:
    """O % de auditadas de um mês (`meses[i]["ids"]`), só das usinas de `so` quando dado; None sem usina que conte."""
    vals = [s for uid, s in ids.items() if (so is None or uid in so) and s != FORA]
    return _pct(sum(1 for s in vals if s == AUDITADA), len(vals))
