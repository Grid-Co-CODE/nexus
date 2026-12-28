"""O Nº de série do almoxarifado (21/12/2026, PCM → Almoxarifado → Estoque → Nº de série, `/t/pcm/pecas/serie`).

Por quê: desde o App v428 (17/12/2026) o técnico conta inversor, NCU, RSU e TCU por UNIDADE (e, desde o v432, 25/12/2026, toda
peça Rank A do Fracttal; desde o v436, 28/12/2026, a Rank B dos tipos com plaqueta), cada uma com o número de série e a foto da plaqueta; o pedido do PCM foi "Levi vai configurar para os dados caírem direto no módulo de serial number no Nexus".
Até aqui a série chegava e ficava escondida dentro de cada contagem: esta tela junta todas, uma linha por unidade.

De onde vem: só das contagens do App (`leitura.ler`, as linhas com as avariadas já levadas ao -AV, sem o almoxarifado de teste).
**Só leitura**: nada vai ao Fracttal nem grava no banco (pôr a peça em controle por série no Fracttal é a etapa seguinte).

A conta (`unidades`, pura):
- **A unidade** é (série, peça): a série sem espaço nas pontas e em maiúscula, e o CÓDIGO da peça boa. A avariada (a linha
  levada ao -AV, ou a `avariado` sem o -AV no catálogo) conta pela peça BOA: a unidade que quebrou é a mesma unidade, e o -AV
  dela faria a série "mudar de peça" sem ter mudado.
- A mesma série vista em várias contagens é UMA unidade: vale a contagem mais nova (o almoxarifado e a usina de agora), com
  quantas contagens a viram, a primeira e a última data. O reenvio da fila do App não conta duas vezes (`contas._unicas`).
- **Sem número legível** (`sem_numero`, App v432): a unidade cuja plaqueta não se lê vem com "n/a" e a foto. Sem a série não se
  sabe se é a mesma de outra contagem: vale só a última contagem que contou a peça em cada almoxarifado, sem alerta nenhum.
- **Não contam**: a contagem cancelada pelo PCM; a série vazia e o "n/a" do técnico (`curadoria._dado`: "não tem").
- A peça fora do catálogo e o genérico a identificar com série entram "na curadoria" até o PCM decidir: a peça é o que o técnico
  escreveu (ou o genérico). Decidida (`curadoria._decisoes_do_livro`, a mesma decisão da tela da Curadoria), vale a peça da
  decisão: a cadastrada, a que ela é, a confirmada; a descartada sai (22/12/2026: sem isso, ela ficaria "na curadoria" para
  sempre, e a contagem seguinte, já com a peça, criaria uma segunda unidade com a mesma série).
- A mesma série vista sem peça e, em outra contagem, com UMA peça é a mesma unidade: as vistas se juntam nessa peça.

Os alertas (só eles ganham selo):
- **em dois lugares**: a última contagem de dois almoxarifados que contaram a peça traz a mesma série (ela não saiu de um para
  o outro: aparece nos dois). "A última que contou a peça", e não a última do almoxarifado: a recontagem de algumas peças
  não contou esta e não diz que a unidade saiu;
- **mudou de almoxarifado**: a contagem mais nova a traz num almoxarifado, e uma mais velha em outro, que depois contou a peça
  sem ela (o rastreio: de onde veio);
- **em peças diferentes**: a mesma série em dois códigos de peça (digitação errada ou peça trocada no App).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import timedelta, timezone

from ...dados import almoxarifado as A
from . import avariados, contas
from . import curadoria as CU
from . import estoque as E
from .leitura import _quando
from .tipo_equipamento import SEM_TIPO, tipo_da_peca

CHAVE = ("pcm_inventario_series",)
_BRT = timezone(timedelta(hours=-3))
# a frase da leitura recusada: a cópia de 5 min (`visao._ler`) troca o erro por "Não consegui ler o banco (Recusada)", e a tela
# diz a frase de verdade (qual livro não se leu), nunca uma lista vazia no lugar do que não leu
_RECUSA: dict = {}

# A peça que a Curadoria cadastrou e cujo código o PCM trocou depois no Fracttal: o item antigo saiu do catálogo, e a unidade
# aparecia como "Código fora do catálogo" (17 em 28/12/2026). ID do item antigo → ID do novo, conferidos um a um pelo PCM; pelo
# ID, porque um código antigo pode voltar em outra peça: no mesmo dia o SP-CTR-103.06 passou a ser outra peça, e a de antes virou
# SP-CTR-103.09. Faltam duas TCU que são do 103.06 novo (54312858, SP-CTR-003, e 54637529, SP-CTR-008), porque o ID dele só
# chega na varredura do App. Troca nova é uma linha aqui, só com a confirmação do PCM.
TROCADAS = {
    "54351775": "54812000",      # SP-COM-003 → SP-SEN-205.01
    "54351798": "54812001",      # SP-COM-005 → SP-COM-204.04
    "53960730": "54670280",      # SP-CTR-002 → SP-CTR-103.04
    "54565020": "54811991",      # SP-CTR-006 → SP-CTR-102.01
    "53785015": "45562151",      # SP-EAX-002 → SP-EAX-101.00
    "54322166": "54812003",      # SP-EAX-009 → SP-EAX-101.21
    "53960733": "54812005",      # SP-HSE-001 → SP-HSE-101.05
    "53913439": "54811981",      # SP-INS-004 → SP-INS-601.05
    "53960735": "54811993",      # SP-INS-007 → SP-SEN-104.04
    "54159000": "54811985",      # SP-INS-010 → SP-INS-606.01-AV: o inversor está avariado
    "54637566": "54811986",      # SP-INS-021 → SP-INS-606.03
    "53786620": "54811996",      # SP-PEL-003 → SP-EAX-401.05
    "54386003": "54811994",      # SP-SEN-006 → SP-SEN-301.02
    "54386007": "54811999",      # SP-SEN-007 → SP-SEN-105.04
    "54636008": "54811997",      # SP-SEN-009 → SP-SEN-201.03
}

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


def _decidida(dec: dict, itens: dict) -> tuple[str, str, str] | None:
    """(chave, situação, rótulo) da peça que o PCM decidiu (cadastrar, é a peça, confirmar): o código do catálogo, o da peça
    que ficou no lugar dela (`TROCADAS`) ou, se ele ainda não chegou com a varredura do App, o que o cadastro criou. O -AV
    conta pela peça boa, avariada."""
    id_item = A.id_ou_vazio(dec.get("id_item"))
    cod = (itens.get(id_item) or itens.get(TROCADAS.get(id_item)) or {}).get("codigo") or CU._txt(dec.get("codigo_criado"))
    av = cod.upper().endswith(avariados.SUFIXO)
    cod = cod[: -len(avariados.SUFIXO)] if av else cod
    return (cod.upper(), "avariada" if av else "boa", cod) if cod else None


def _peca(l: dict, itens: dict, dec: dict | None = None) -> tuple[str, str, str] | None:
    """(chave da peça, situação, rótulo) da linha, ou None se a linha não é de peça (ou se o PCM a descartou). A chave é o
    código da peça boa em maiúscula; na curadoria, "?" + o que o técnico escreveu (ou o genérico). Situação: boa, avariada ou
    curadoria. `dec`: a decisão do PCM sobre a linha, se houver."""
    t = _tipo(l)
    if dec and t in CU.DECISOES_DO_TIPO:
        if CU._txt(dec.get("decisao")) == "descartar":
            return None
        if t != "avariado":                          # a avariada segue pela peça boa dela, decidida ou não
            p = _decidida(dec, itens)
            if p:
                return p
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


def _identidade(l: dict, situacao: str, rotulo: str, por_codigo: dict) -> dict:
    """`codigo`, `nome`, `tipo` (o de equipamento, "" sem) e `fora` (o código não está no catálogo de hoje) da unidade.

    25/12/2026, o caso da série que aparecia só com um código: a peça foi cadastrada pela Curadoria e depois saiu do catálogo
    (18 das 69 unidades estavam assim), e a tela perdia o nome sem dizer nada. Sem o nome do catálogo vale o da avariada do
    mesmo código (o "-AV" sem a boa) e, sem ela, o que o técnico escreveu, com `fora` para a tela dizer por quê. O genérico a
    identificar traz o código dele: a tela mostra o nome, e não o código no lugar do nome."""
    meta = por_codigo.get(rotulo.upper())
    if situacao == "curadoria":
        codigo, nome = (rotulo, meta.get("nome") or "") if meta else ("", rotulo)
        return {"codigo": codigo, "nome": nome, "fora": False, "tipo": tipo_da_peca(nome, l.get("Descrição"))}
    da_av = (por_codigo.get(rotulo.upper() + avariados.SUFIXO) or {}).get("nome") or ""
    nome = (meta or {}).get("nome") or re.sub(r"^\[AVARIAD[OA]\]\s*", "", da_av, flags=re.I)
    fora = bool(por_codigo) and not meta and not da_av
    return {"codigo": rotulo, "nome": nome or CU.escrito(l), "fora": fora, "tipo": tipo_da_peca(nome, l.get("Descrição"))}


def _juntar_na_peca(vistas: dict, cobre: list[set]) -> None:
    """A série vista "na curadoria" que outra contagem trouxe com UMA peça: as vistas passam para ela, na ordem das contagens.
    Com duas peças não se sabe qual é, e nada se junta."""
    for serie in {s for s, p in vistas if p.startswith("?")}:
        chaves = [k for k in vistas if k[0] == serie]
        com_peca = [k for k in chaves if not k[1].startswith("?")]
        if len(com_peca) != 1:
            continue
        destino = com_peca[0]
        _, _, _, situacao, rotulo = vistas[destino][-1]
        for k in chaves:
            if k != destino:
                vistas[destino] += [(o, c, l, situacao, rotulo) for o, c, l, _s, _r in vistas.pop(k)]
        vistas[destino].sort(key=lambda v: v[0])
        for v in vistas[destino]:
            cobre[v[0]].add(destino[1])


def unidades(contagens: list[dict], itens: dict | None, decisoes: dict | None = None) -> list[dict]:
    """Uma por unidade com série (ver o cabeçalho), da vista por último para a vista primeiro. Cada uma: `serie`, `codigo`,
    `nome`, `tipo` e `fora` (`_identidade`), `situacao` (boa, avariada ou curadoria), `id_almox`, `almox`, `usina`, `contagem_id` (a mais nova), `ultima` e
    `primeira` (as datas), `n_contagens`, `alertas` (`[{"tipo", "rotulo", "selo", "det"}]`), `busca` (o texto da busca, sem
    acento) e `_linha` (a linha do App da contagem mais nova, para as fotos). Pura: as contagens são as da `leitura.ler`, e
    `decisoes`, as do livro da curadoria (`curadoria._decisoes_do_livro`: `{(contagem_id, ID da linha): decisão}`)."""
    decisoes = decisoes or {}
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
            p = _peca(l, itens, decisoes.get((CU._txt(c.get("contagem_id")), A._id(l.get("ID da linha")))))
            if p is None:
                continue
            pecas.add(p[0])
            s = normalizar(l.get("Número de série"))
            if not s or (s, p[0]) in ja:     # a mesma série duas vezes na mesma contagem é a mesma vista
                continue
            ja.add((s, p[0]))
            vistas.setdefault((s, p[0]), []).append((ordem, c, l, p[1], p[2]))
        cobre.append(pecas)

    _juntar_na_peca(vistas, cobre)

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
        out.append({"serie": chave[0], "chave_peca": chave[1], **_identidade(l, situacao, rotulo, por_codigo), "situacao": situacao,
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
        u["busca"] = _sem_acento(" ".join(filter(None, (u["serie"], u["codigo"], u["nome"], u["tipo"], u["almox"], u["usina"]))))
    out.sort(key=lambda u: (-u["_ordem"], u["serie"]))
    return out


def sem_numero(contagens: list[dict], itens: dict | None) -> list[dict]:
    """As unidades de plaqueta ilegível ou sem número (ver o cabeçalho), da contagem mais nova para a mais velha, com as chaves de
    `unidades` e a `serie` vazia. Só a peça contada por unidade (`curadoria.e_unidade`): na fora do catálogo, o "n/a" quer
    dizer que a peça não tem número. Pura."""
    itens = {A._id(k): v for k, v in (itens or {}).items() if isinstance(v, dict)}
    por_codigo = {str(v.get("codigo") or "").upper(): v for v in itens.values() if v.get("codigo")}
    out, ja = [], set()                      # ja: (almoxarifado, peça) que uma contagem mais nova já contou
    for c in sorted((c for c in contagens or [] if c.get("estado") != "cancelada"), reverse=True, key=lambda c: (
            _quando(c.get("contada_em")), _quando(c.get("enviada_em")), str(c.get("contagem_id") or ""))):
        contou = set()
        for l in contas._unicas(c.get("linhas")):
            p = _peca(l, itens)
            if p is None or A.contado(l.get("Contado")) is None:
                continue
            chave = (c.get("id_almox"), p[0])
            contou.add(chave)
            if chave in ja or not CU.e_unidade(l) or normalizar(l.get("Número de série")):
                continue
            quem, dia = _identidade(l, p[1], p[2], por_codigo), _data(c.get("contada_em"))
            out.append({"serie": "", "chave_peca": p[0], **quem, "situacao": p[1],
                        "id_almox": c.get("id_almox") or "", "almox": c.get("almox") or "", "usina": c.get("usina") or "",
                        "contagem_id": c.get("contagem_id") or "", "ultima": dia, "primeira": dia, "n_contagens": 1,
                        "alertas": [], "_linha": l,
                        "busca": _sem_acento(" ".join(filter(None, (CU.SEM_NUMERO, p[2], quem["nome"], quem["tipo"], c.get("almox"),
                                                                         c.get("usina")))))})
        ja |= contou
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
        decisoes = CU._decisoes_do_livro(F.ler(cfg)[F.ABA_CURADORIA])       # a cópia de 2 min que a `leitura.ler` usou
    except F.Recusada as ex:
        _RECUSA["texto"] = str(ex)
        raise
    _RECUSA.pop("texto", None)
    us = unidades(lidas["contagens"], lidas["itens"], decisoes)
    sem = sem_numero(lidas["contagens"], lidas["itens"])
    return {"unidades": us + sem, "kpis": {**kpis(us), "sem_numero": len(sem)}, "app_com_fotos": bool(lidas.get("app_com_fotos"))}


# o filtro Situação, na ordem do painel; os quatro números do alto são atalhos das mesmas escolhas
FILTROS = {"atencao": "Pede atenção", "sem_numero": "Sem número", "curadoria": "Na curadoria", "avariada": "Avariada", "boa": "Boa"}


def linha_do_app(u: dict) -> str:
    """O "ID da linha" do App da unidade: o "Abrir" leva a ele, e a contagem abre na peça."""
    return CU._txt((u.get("_linha") or {}).get("ID da linha"))


def registrar(bp) -> None:
    from flask import current_app, render_template, request

    from ...campo import visao

    @bp.route("/pecas/serie", endpoint="inventario_series")
    def series_tela():
        """A tela do Nº de série. Sub-rota da tela Almoxarifado (`pecas`): quem não a vê, não vê esta (o portão por setor); o
        cliente só abre o endereço exato da dele. As fotos só para quem decide no inventário (`pode_programar`), como na
        Curadoria: a rota da foto é 403 para os outros, e a foto pode mostrar o que estiver em volta."""
        from .. import almox_filtro as FL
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
            marcas = [u["situacao"]] + (["atencao"] if u["alertas"] else []) \
                + ([] if u["serie"] else ["sem_numero"])
            linhas.append({**{k: v for k, v in u.items() if not k.startswith("_")}, "filtros": "|".join(marcas),
                           "tipo": u["tipo"] or SEM_TIPO, "linha": linha_do_app(u),
                           "fotos": fotos(cfg, u["_linha"]) if pode else [], "oculta": bool(filtro) and filtro not in marcas})
        # os tipos das unidades que existem, com o "Sem tipo" no fim; o do endereço entra mesmo sem nenhuma, como a usina
        tipo = str(request.args.get("tipo") or "").strip()[:FL.MAX]
        tipos = sorted(({u["tipo"] for u in linhas} | {tipo}) - {""}, key=lambda t: (t == SEM_TIPO, _sem_acento(t)))
        FL.marcar(cfg, linhas)
        f_barra = FL.barra(request.args, linhas)
        for u in linhas:
            u["oculta"] = u["oculta"] or not FL.passa(u, f_barra) or bool(tipo and u["tipo"] != tipo)
        return render_template("pcm/inventario_series.html", erro=erro, linhas=linhas, k=d.get("kpis") or {**kpis([]), "sem_numero": 0},
                               pode=pode, filtro=filtro, filtros=FILTROS, f_barra=f_barra, tipo=tipo, tipos=tipos, app_com_fotos=d.get("app_com_fotos", True))
