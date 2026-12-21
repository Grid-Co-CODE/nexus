"""O Nº de série do almoxarifado (21/12/2026, PCM → Almoxarifado → Estoque → Nº de série, `/t/pcm/pecas/serie`).

Por quê: desde o App v428 (17/12/2026) o técnico conta inversor, NCU, RSU e TCU por UNIDADE, cada uma com o número de série e a
foto da plaqueta; o pedido do PCM foi "Levi vai configurar para os dados caírem direto no módulo de serial number no Nexus".
Até aqui a série chegava e ficava escondida dentro de cada contagem: esta tela junta todas, uma linha por unidade.

De onde vem: só das contagens do App (`leitura.ler`, as linhas com as avariadas já levadas ao -AV, sem o almoxarifado de teste).
**Só leitura**: nada vai ao Fracttal nem grava no banco (pôr a peça em controle por série no Fracttal é a etapa seguinte).

A conta (`unidades`, pura):
- **A unidade** é (série, peça): a série sem espaço nas pontas e em maiúscula, e o CÓDIGO da peça boa. A avariada (a linha
  levada ao -AV, ou a `avariado` sem o -AV no catálogo) conta pela peça BOA: a unidade que quebrou é a mesma unidade, e o -AV
  dela faria a série "mudar de peça" sem ter mudado.
- A mesma série vista em várias contagens é UMA unidade: vale a contagem mais nova (o almoxarifado e a usina de agora), com
  quantas contagens a viram, a primeira e a última data. O reenvio da fila do App não conta duas vezes (`contas._unicas`).
- **Não contam**: a contagem cancelada pelo PCM; a série vazia e o "n/a" do técnico (`curadoria._dado`: "não tem").
- A peça fora do catálogo e o genérico a identificar com série entram "na curadoria": ainda sem peça definida, a peça é o que o
  técnico escreveu (ou o genérico), e elas não entram no alerta de peças diferentes (a mesma unidade cadastrada depois seria
  um falso alarme).

Os alertas (só eles ganham selo):
- **em dois lugares**: a última contagem de dois almoxarifados que contaram a peça traz a mesma série (ela não saiu de um para
  o outro: aparece nos dois). "A última que contou a peça", e não a última do almoxarifado: a recontagem de algumas peças
  não contou esta e não diz que a unidade saiu;
- **mudou de almoxarifado**: a contagem mais nova a traz num almoxarifado, e uma mais velha em outro, que depois contou a peça
  sem ela (o rastreio: de onde veio);
- **em peças diferentes**: a mesma série em dois códigos de peça (digitação errada ou peça trocada no App).
"""
from __future__ import annotations

import unicodedata
from datetime import timedelta, timezone

from ...dados import almoxarifado as A
from . import avariados, contas
from . import curadoria as CU
from . import estoque as E
from .leitura import _quando

CHAVE = ("pcm_inventario_series",)
_BRT = timezone(timedelta(hours=-3))
# a frase da leitura recusada: a cópia de 5 min (`visao._ler`) troca o erro por "Não consegui ler o banco (Recusada)", e a tela
# diz a frase de verdade (qual livro não se leu), nunca uma lista vazia no lugar do que não leu
_RECUSA: dict = {}

SELO = {"dois_lugares": "critico", "pecas_diferentes": "critico", "mudou": "alerta"}
ROTULO = {"dois_lugares": "Em dois lugares", "pecas_diferentes": "Em peças diferentes", "mudou": "Mudou de almoxarifado"}


def normalizar(v) -> str:
    """A série comparável: sem espaço nas pontas (e o espaço repetido de dentro vira um), em maiúscula. O vazio, o "None" do
    `sync-xlsx` e o "n/a" do técnico (a peça não tem série) voltam vazios."""
    t = CU._dado(v)
    if not t or t == CU.NAO_TEM:
        return ""
    return " ".join(t.split()).upper()


def _sem_acento(s) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if not unicodedata.combining(c)).lower()


def _data(iso) -> str:
    """"17/12/2026" (Brasília) da hora ISO do livro; o que não é hora volta vazio."""
    try:
        return E.instante(iso).astimezone(_BRT).strftime("%d/%m/%Y")
    except ValueError:
        return ""


def _tipo(l: dict) -> str:
    return CU._txt(l.get("Tipo")).lower()


def _peca(l: dict, itens: dict) -> tuple[str, str, str] | None:
    """(chave da peça, situação, rótulo) da linha, ou None se a linha não é de peça. A chave é o código da peça boa em
    maiúscula; na curadoria, "?" + o que o técnico escreveu (ou o genérico). Situação: boa, avariada ou curadoria."""
    t = _tipo(l)
    if t == "item" and "_avariado_de" in l:          # a avariada levada ao -AV (`avariados.resolver`): conta pela boa
        boa = (itens.get(A.id_ou_vazio(l.get("_avariado_de"))) or {}).get("codigo") or ""
        cod = boa or CU._txt(l.get("Código"))
        if not boa and cod.upper().endswith(avariados.SUFIXO):
            cod = cod[: -len(avariados.SUFIXO)]
        return (cod.upper(), "avariada", cod) if cod else None
    if t == "item":
        cod = (itens.get(A.id_ou_vazio(l.get("ID do item"))) or {}).get("codigo") or CU._txt(l.get("Código"))
        return (cod.upper(), "boa", cod) if cod else None
    if t == "avariado":                              # a avariada sem o -AV no catálogo: o ID e o Código são os da boa
        cod = (itens.get(A.id_ou_vazio(l.get("ID do item"))) or {}).get("codigo") or avariados.codigo_da_linha(l)
        return (cod.upper(), "avariada", cod) if cod else None
    if t in ("fora_do_catalogo", "identificar"):
        rot = CU._txt(l.get("Descrição")) or CU._txt(l.get("Código")) or "Peça a identificar"
        return ("?" + " ".join(rot.split()).upper(), "curadoria", rot)
    return None


def _nome(cod: str, itens_por_codigo: dict) -> str:
    return (itens_por_codigo.get(cod.upper()) or {}).get("nome", "")


def unidades(contagens: list[dict], itens: dict | None) -> list[dict]:
    """Uma por unidade com série (ver o cabeçalho), da vista por último para a vista primeiro. Cada uma: `serie`, `codigo`,
    `nome`, `situacao` (boa, avariada ou curadoria), `id_almox`, `almox`, `usina`, `contagem_id` (a mais nova), `ultima` e
    `primeira` (as datas), `n_contagens`, `alertas` (`[{"tipo", "rotulo", "selo", "det"}]`), `busca` (o texto da busca, sem
    acento) e `_linha` (a linha do App da contagem mais nova, para as fotos). Pura: as contagens são as da `leitura.ler`."""
    itens = {A._id(k): v for k, v in (itens or {}).items() if isinstance(v, dict)}
    por_codigo = {str(v.get("codigo") or "").upper(): v for v in itens.values() if v.get("codigo")}
    validas = [c for c in contagens or [] if c.get("estado") != "cancelada"]
    # da mais velha à mais nova, pela mesma régua da lista do inventário (o "Contada em", o "Enviada em" e o ID)
    validas.sort(key=lambda c: (_quando(c.get("contada_em")), _quando(c.get("enviada_em")), str(c.get("contagem_id") or "")))
    vistas: dict[tuple, list] = {}           # (série, peça) → [(ordem, contagem, linha, situação, rótulo)], da mais velha
    cobre: list[set] = []                    # as peças que cada contagem contou (com série ou não)
    for ordem, c in enumerate(validas):
        pecas, ja = set(), set()
        for l in contas._unicas(c.get("linhas")):
            p = _peca(l, itens)
            if p is None:
                continue
            pecas.add(p[0])
            s = normalizar(l.get("Número de série"))
            if not s or (s, p[0]) in ja:     # a mesma série duas vezes na mesma contagem é a mesma vista
                continue
            ja.add((s, p[0]))
            vistas.setdefault((s, p[0]), []).append((ordem, c, l, p[1], p[2]))
        cobre.append(pecas)

    def presente_agora(chave: tuple, id_almox: str) -> bool:
        """A última contagem deste almoxarifado que contou a peça traz a série?"""
        for ordem in range(len(validas) - 1, -1, -1):
            if validas[ordem].get("id_almox") == id_almox and chave[1] in cobre[ordem]:
                return any(v[0] == ordem for v in vistas[chave])
        return False

    out = []
    for chave, vs in vistas.items():
        _, c, l, situacao, rotulo = vs[-1]
        almoxes = {}
        for v in vs:
            almoxes[v[1].get("id_almox")] = v[1].get("almox") or ""
        agora = [a for a in almoxes if presente_agora(chave, a)]
        alertas = []
        if len(agora) >= 2:
            outros = [almoxes[a] for a in agora if a != c.get("id_almox")]
            alertas.append({"tipo": "dois_lugares", "det": "também em " + ", ".join(outros)})
        veio = [n for a, n in almoxes.items() if a not in agora and a != c.get("id_almox")]
        if veio:
            alertas.append({"tipo": "mudou", "det": "veio de " + ", ".join(veio)})
        out.append({"serie": chave[0], "chave_peca": chave[1], "codigo": "" if situacao == "curadoria" else rotulo,
                    "nome": rotulo if situacao == "curadoria" else _nome(rotulo, por_codigo), "situacao": situacao,
                    "id_almox": c.get("id_almox") or "", "almox": c.get("almox") or "", "usina": c.get("usina") or "",
                    "contagem_id": c.get("contagem_id") or "", "ultima": _data(c.get("contada_em")),
                    "primeira": _data(vs[0][1].get("contada_em")), "n_contagens": len(vs), "alertas": alertas, "_linha": l,
                    "_ordem": vs[-1][0]})
    # a mesma série em dois códigos de peça (fora a curadoria, que ainda não tem peça)
    codigos: dict[str, set] = {}
    for u in out:
        if u["situacao"] != "curadoria":
            codigos.setdefault(u["serie"], set()).add(u["codigo"])
    for u in out:
        outros = sorted(codigos.get(u["serie"], set()) - {u["codigo"]})
        if u["situacao"] != "curadoria" and outros:
            u["alertas"].append({"tipo": "pecas_diferentes", "det": "também como " + ", ".join(outros)})
    for u in out:
        u["alertas"].sort(key=lambda a: list(ROTULO).index(a["tipo"]))
        for a in u["alertas"]:
            a.update(rotulo=ROTULO[a["tipo"]], selo=SELO[a["tipo"]])
        u["busca"] = _sem_acento(" ".join((u["serie"], u["codigo"], u["nome"], u["almox"], u["usina"])))
    out.sort(key=lambda u: (-u["_ordem"], u["serie"]))
    return out


def kpis(us: list[dict]) -> dict:
    """Os cinco números do alto: unidades com série, peças (códigos) com série, almoxarifados com série (onde a unidade foi
    vista por último), avariadas com série e as que pedem atenção."""
    return {"unidades": len(us), "pecas": len({u["codigo"] for u in us if u["situacao"] != "curadoria"}),
            "almoxarifados": len({u["id_almox"] for u in us if u["id_almox"]}),
            "avariadas": sum(1 for u in us if u["situacao"] == "avariada"),
            # a unidade cuja peça ainda não tem código (fora do catálogo ou genérica): é o que o PCM tem a fazer com ela. Em
            # 21/12/2026 eram as 67 de 67, e o alto dizia "Peças com série 0" ao lado de "Unidades 67"
            "curadoria": sum(1 for u in us if u["situacao"] == "curadoria"),
            "atencao": sum(1 for u in us if u["alertas"])}


def fotos(cfg, l: dict) -> list[dict]:
    """A foto da plaqueta e a do equipamento da linha, com os rótulos da unidade (os da tela das fotos da contagem,
    `curadoria._ROTULO_DA_UNIDADE`). As do fabricante e do modelo ficam na contagem."""
    return [dict(f, rotulo=CU._ROTULO_DA_UNIDADE[f["rotulo"]]) for f in CU._fotos_da_linha(cfg, l)
            if f["rotulo"] in CU._ROTULO_DA_UNIDADE]


def calcular(cfg) -> dict:
    """A conta guardada na cópia de 5 min. A leitura recusada sobe (a cópia não guarda o erro) com a frase em `_RECUSA`."""
    from ...dados import fato_inventario as F
    from . import leitura
    try:
        lidas = leitura.ler(cfg)
    except F.Recusada as ex:
        _RECUSA["texto"] = str(ex)
        raise
    _RECUSA.pop("texto", None)
    us = unidades(lidas["contagens"], lidas["itens"])
    return {"unidades": us, "kpis": kpis(us), "app_com_fotos": bool(lidas.get("app_com_fotos"))}


FILTROS = ("avariada", "curadoria", "atencao")


def registrar(bp) -> None:
    from flask import current_app, render_template, request

    from ...campo import visao

    @bp.route("/pecas/serie", endpoint="inventario_series")
    def series_tela():
        """A tela do Nº de série. Sub-rota da tela Almoxarifado (`pecas`): quem não a vê, não vê esta (o portão por setor); o
        cliente só abre o endereço exato da dele. As fotos só para quem decide no inventário (`pode_programar`), como na
        Curadoria: a rota da foto é 403 para os outros, e a foto pode mostrar o que estiver em volta."""
        from .. import telas
        cfg = current_app.config
        g = visao._ler(CHAVE, lambda: calcular(cfg))
        erro = ""
        if g.erro:
            erro = _RECUSA.get("texto") if "Recusada" in g.erro and _RECUSA.get("texto") else g.erro
        d = g.dados or {}
        pode = telas.pode_programar()
        filtro = str(request.args.get("filtro") or "")
        filtro = filtro if filtro in FILTROS else ""
        linhas = []
        for u in d.get("unidades") or []:
            marcas = ([u["situacao"]] if u["situacao"] in ("avariada", "curadoria") else []) + (["atencao"] if u["alertas"] else [])
            linhas.append({**{k: v for k, v in u.items() if not k.startswith("_")}, "filtros": "|".join(marcas),
                           "fotos": fotos(cfg, u["_linha"]) if pode else [], "oculta": bool(filtro) and filtro not in marcas})
        return render_template("pcm/inventario_series.html", erro=erro, linhas=linhas, k=d.get("kpis") or kpis([]),
                               pode=pode, filtro=filtro, app_com_fotos=d.get("app_com_fotos", True))
