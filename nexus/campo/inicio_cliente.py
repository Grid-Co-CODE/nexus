"""O Início do cliente (23/12/2026): o que o mapa na janela toda, o painel e os cartões suspensos mostram.

Levi: "eu quero que abra com a visão do mapa que tem comando [...] E a primeira não vai ser ocorrência, vai ser uma chamada
início, onde tem o mapa da usina [...] e as informações ali do cliente, quantidade de usina, megawatt pico, nome do cliente,
quantidade de inversores [...] uma coisa bem generalizada mesmo". Vendo o esboço com a Apolo: "tudo assim que tá contando ali
tem que aparecer no mapa. E aí só tem que aparecer as que estão em operação, claro. De acordo com o registro mestre".

Nenhuma conta nova, cada número é o da tela dona:
- as usinas são as da Visão do responsável (as mobilizadas do cadastro) com o `cliente_id` da sessão, as mesmas do Comando;
- a situação é a do Comando (`visao_cliente.status_da_usina`). A usina que o tempo real não traz é "sem leitura", nunca parada
  (a Ibipeba, mobilizada em 01/12/2026 e ainda sem monitoramento: "essa usina ainda não foi nem iniciada");
- os fatos são os do Início › Usinas (`inicio/usinas.py`), e o que falta em alguma usina é dito ("módulos, em 72 usinas");
- o número de cada cartão sai da mesma função que a tela dele usa (`CARTOES`): o cartão e a tela nunca discordam.

A página abre na hora e busca isto depois (`/t/campo/cliente/inicio`): o logo cobre a espera. A cópia fica guardada por
cliente, mês e telas (`guardado`), para a volta ao Início já nascer com o mapa.
"""
from __future__ import annotations

import logging
import threading
import time

from flask import current_app

from ..dados import fatos as D
from . import responsaveis as campo_resp
from . import visao
from . import visao_cliente as VC

_log = logging.getLogger("nexus.campo")

# a situação pela chave do status (`status_da_usina`): (o desenho no mapa, uma, mais de uma), a que pede atenção primeiro. Um
# desenho por situação: a "Sem comunicação" é amarela como a perda no Comando, e aqui ganha o aro cortado; a perda forte, que
# lá é vermelha, fica amarela, porque o losango vermelho é da parada
SITUACOES = {
    "parada": ("critico", "parada", "paradas"),
    "perda": ("alerta", "gerando com perda", "gerando com perda"),
    "sem_com": ("semcom", "sem comunicação", "sem comunicação"),
    "gerando": ("ok", "gerando", "gerando"),
    "sem_sol": ("neutro", "sem sol", "sem sol"),
    "sem_leitura": ("neutro", "sem leitura", "sem leitura"),
}


def _milhar(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def _virgula(v) -> str:
    return f"{v:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _nomes(usinas) -> list:
    return sorted(usinas, key=lambda u: str(u[1]).lower())


# ── as usinas, com a meta do mês do topo ────────────────────────────────────────────────────────────────────────────
def com_meta_do_mes(b, usinas: list[dict], mes) -> list[dict]:
    """As linhas da Visão com a meta do `mes` (o do topo) no lugar da do mês corrente; sem mês, ou no corrente, como vieram."""
    if not mes or mes == visao._agora().date().replace(day=1):
        return usinas
    met, _info = campo_resp.metas(campo_resp.Nomes(b), mes.year * 100 + mes.month)
    return [dict(u, meta=met.get(u["usina_id"]) or {}) for u in usinas]


# ── o mapa ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def fora_do_estado(lat: float, lon: float, uf: str) -> bool:
    """A coordenada do cadastro cai em outro estado, longe da divisa do dela? (22/12/2026: a Goytacazes 1, do RJ, tem uma
    coordenada do Ceará; 1 de 175 usinas.) Sem o contorno, ou sem o estado no cadastro, não há como dizer: não."""
    from ..performance.clima import mapa as ME
    from .equipe import situacao as SI
    achada = SI.uf_do_ponto(lat, lon)
    if not uf or achada in (None, uf):
        return False
    dela = next((e for e in ME.estados() if e.sigla == uf), None)
    return dela is not None and min(SI.km_da_borda(lon, lat, p) for p in dela.poligonos) > SI.FOLGA_UF_KM


def mapa(linhas: list[dict], detalhe: dict[int, str]) -> tuple[list[dict], list[str]]:
    """(os pontos, as usinas sem posição). O ponto leva a posição já no plano do desenho do COS (`cos.mapa.plano`, uma casa),
    nunca a latitude e a longitude. A usina sem coordenada no cadastro, ou com a de outro estado, vai na segunda lista, pelo
    nome: a tela diz que ela falta no desenho, e ela continua na conta."""
    from ..cos import mapa as MC
    from . import mapa_responsaveis as MR
    try:
        onde, _erro = MR.coordenadas()
    except Exception as e:      # noqa: BLE001 — sem as posições o Início abre com os nomes
        _log.warning("Início do cliente: sem as posições (%s)", type(e).__name__)
        onde = {}
    pontos, fora = [], []
    for x in linhas:
        c = onde.get(str(x["usina_id"]))
        if c and fora_do_estado(*c[:3]):
            _log.warning("Início do cliente: a coordenada da usina %s no cadastro cai fora do estado dela", x["usina_id"])
            c = None
        if not c:
            fora.append(x["usina"])
            continue
        px, py = MC.plano(c[0], c[1])
        st = x["status"]
        pontos.append({"id": x["usina_id"], "n": x["usina"], "uf": c[2], "x": px, "y": py, "g": st["chave"],
                       "tom": SITUACOES[st["chave"]][0], "st": st["rotulo"], "det": detalhe.get(x["usina_id"], "")})
    return pontos, sorted(fora)


def grupos(linhas: list[dict]) -> list[dict]:
    """Quantas em cada situação, e quais: a soma é sempre o total das usinas."""
    out = []
    for chave, (tom, uma, mais) in SITUACOES.items():
        us = _nomes([[x["usina_id"], x["usina"]] for x in linhas if x["status"]["chave"] == chave])
        if us:
            out.append({"id": chave, "tom": tom, "n": len(us), "rot": uma if len(us) == 1 else mais, "us": us})
    return out


# ── os fatos do cliente ─────────────────────────────────────────────────────────────────────────────────────────────
def fatos(linhas: list[dict], do_cadastro: dict[int, dict]) -> list[list[str]]:
    """[[número, rótulo]]: as usinas em operação, os MWp, os inversores, os trackers, os módulos e os estados. O que nenhuma
    usina tem não aparece; o que falta em alguma é dito no rótulo. Tracker que falta é usina de estrutura fixa: sem aviso."""
    out = [[_milhar(len(linhas)), "usina em operação" if len(linhas) == 1 else "usinas em operação"]]
    us = [do_cadastro.get(x["usina_id"]) or {} for x in linhas]

    def soma(campo, um, mais, texto=_milhar, avisa=True):
        tem = [u[campo] for u in us if u.get(campo)]
        if not tem:
            return
        rot = um if sum(tem) == 1 else mais
        if avisa and len(tem) < len(us):
            rot += f", em {len(tem)} usina{'s' if len(tem) != 1 else ''}"
        out.append([texto(sum(tem)), rot])
    soma("mw", "MWp instalados", "MWp instalados", _virgula)
    soma("inv", "inversor", "inversores")
    soma("tr", "tracker", "trackers", avisa=False)
    soma("mod", "módulo", "módulos")
    ufs = {u["uf"] for u in us if u.get("uf")}
    if ufs:
        out.append([str(len(ufs)), "estado" if len(ufs) == 1 else "estados"])
    return out


def _detalhe(u: dict) -> str:
    """O que o ponto diz além da situação: "6,9 MWp · 40 inversores"."""
    det = [f"{_virgula(u['mw'])} MWp"] if u.get("mw") else []
    if u.get("inv"):
        det.append(f"{_milhar(u['inv'])} inversor{'es' if u['inv'] != 1 else ''}")
    return " · ".join(det)


# ── os cartões: [número, o que ele conta] ───────────────────────────────────────────────────────────────────────────
def _do_mes(mes, corrente: str) -> str:
    """"dezembro", e "dezembro de 2025" no mês de outro ano. `corrente` = o texto quando é o mês corrente ("" = o nome)."""
    from ..auth import setor_telas as ST
    hoje = visao._agora().date()
    if corrente and mes == hoje.replace(day=1):
        return corrente
    nome = ST.nome_do_mes(mes)
    return nome.split(" de ")[0] if mes.year == hoje.year else nome


def _comando(ctx):
    pct = (ctx["kpis"].get("perf") or {}).get("pct")
    return [None if pct is None else f"{pct:.1f}%".replace(".", ","), f"do esperado {_do_mes(ctx['mes'], 'no mês')}"
            if ctx["corrente"] else f"do esperado em {_do_mes(ctx['mes'], '')}"]


def _ocorrencias(ctx):
    from ..cos import andamento as AND
    from ..cos import normalizacoes as NO
    from ..torres import cos
    cfg, agora = current_app.config, AND.agora()
    if not AND.fonte(cfg).ligada:
        return None
    d = cos.ocorrencias_do_cliente(cfg, agora, NO.meses(agora)[0][0])       # as em andamento são de agora, em qualquer mês do topo
    if not d:
        return None
    if d["minhas"] and len(d["sem_leitura"]) == len(d["minhas"]):
        return [None, "sem leitura"]                # o COS não acompanha nenhuma usina dele: é o que a tela diz, e o 0 diria "nenhuma"
    return [_milhar(d["r"]["andamento"]), "em andamento, leitura parcial" if d["falta"] else "em andamento"]


def _chamados(ctx):
    n = ctx["chamados"]()
    return None if n is None else [_milhar(n["n"]), "em andamento"]


def _rondas(ctx):
    from ..torres import campo
    r, erro = campo.rondas_do_cliente()
    return None if erro else [_milhar(r["n"]), f"feita{'s' if r['n'] != 1 else ''} em {_do_mes(ctx['mes'], '')}"]


def _quadro(ctx):
    from datetime import timedelta

    from ..pcm import telas
    d = telas.quadro_do_cliente()
    if d["erro"]:
        return None
    kb = d["kb"]
    if kb is None:
        return [None, "sem semana publicada"]
    hoje = visao._agora().date()
    desta = kb["semana"] == hoje - timedelta(days=hoje.weekday())
    return [_milhar(kb["n"]), "OS nesta semana" if desta else f"OS na semana de {kb['semana']:%d/%m}"]


def _almoxarifado(ctx):
    from ..pcm import almoxarifado
    r, erro = almoxarifado.do_cliente()
    return None if erro else [_milhar(r["abaixo"]), "peça abaixo do mínimo" if r["abaixo"] == 1 else "peças abaixo do mínimo"]


def _extintores(ctx):
    from ..torres import hseq
    r, erro = hseq.extintores_do_cliente()
    return None if erro else [_milhar(r["atrasados"]), f"vencido{'s' if r['atrasados'] != 1 else ''}, de {_milhar(r['n'])}"]


CARTOES = {"/t/campo/cliente": _comando, "/t/cos/normalizacoes": _ocorrencias, "/t/campo/chamados": _chamados,
           "/t/campo/rondas": _rondas, "/t/pcm/quadro": _quadro, "/t/pcm/pecas": _almoxarifado,
           "/t/hseq/extintores": _extintores}
SEM_LEITURA = [None, "sem leitura agora"]


def _cartoes(ctx: dict, telas) -> dict:
    """{endereço da tela: [número, rótulo]} só das telas que o cliente tem. A fonte que falha deixa o cartão dela sem número,
    sem dizer o erro (a página é do cliente); os outros valem."""
    out = {}
    for url, conta in CARTOES.items():
        if url[3:] not in telas:
            continue
        try:
            out[url] = conta(ctx) or SEM_LEITURA
        except Exception as e:      # noqa: BLE001
            _log.warning("Início do cliente: o cartão %s não carregou (%s)", url, type(e).__name__)
            out[url] = SEM_LEITURA
    return out


def _numeros_dos_chamados(b, usinas: set):
    """Os chamados de equipamento em andamento (a mesma leitura do Comando e da tela Chamados), ou None sem o quadro."""
    from . import chamados_do_cliente as CDC
    lc = CDC.ler(current_app._get_current_object())
    if not lc["ok"]:
        return None
    cartoes, _sem = CDC.do_cliente(lc["cartoes"], usinas, campo_resp.Nomes(b), CDC._catalogo(), CDC.usinas_por_os())
    return CDC.numeros(cartoes)


# ── tudo junto ──────────────────────────────────────────────────────────────────────────────────────────────────────
def montar(app, cid: int, mes, telas) -> dict:
    """O Início do cliente `cid` para o navegador. `telas`: as que ele abre ("campo/rondas")."""
    from ..auth import setor_telas as ST
    from ..inicio import usinas as IU
    hoje = visao._agora().date()
    b = visao._Base()
    leitura = campo_resp.visao_responsaveis()
    usinas = com_meta_do_mes(b, VC.por_cliente((leitura.dados or {}).get("usinas") or [], b).get(cid) or [], mes)
    tr = VC.ler_tempo_real(app.config)
    reais = None if tr["erro"] else VC.juntar_tempo_real(tr["usinas"], campo_resp.Nomes(b))
    s = VC.montar(usinas, reais, None, None, None, hoje)
    linhas = s["linhas"] + s["normais"]
    p = IU.pagina(app)
    do_cadastro = {u["id"]: u for u in p.get("usinas") or []}
    pontos, fora = mapa(linhas, {uid: _detalhe(u) for uid, u in do_cadastro.items()})
    ctx = {"kpis": s["kpis"], "mes": mes, "corrente": mes == hoje.replace(day=1),
           "chamados": lambda: _numeros_dos_chamados(b, ST.usinas_do_cliente() or set())}
    aviso = ""
    if leitura.erro and not linhas:
        aviso = "As usinas não carregaram agora."
    elif tr["erro"]:
        aviso = "O status das usinas não carregou agora."
    return {"nome": b.nome_cliente.get(cid) or "", "ts": (tr.get("cache_ts") or "")[:5], "fatos": fatos(linhas, do_cadastro),
            "grupos": grupos(linhas), "pontos": pontos, "fora": fora, "cartoes": _cartoes(ctx, telas), "aviso": aviso,
            # a cópia do cadastro ainda não foi lida (logo depois de subir): a página pergunta de novo em instantes
            "espera": not p.get("lido")}


# ── a cópia guardada: a volta ao Início nasce com o mapa ────────────────────────────────────────────────────────────
VALIDADE_S = 60                  # o tempo real por trás já vale 2 min (`visao_cliente.TR_VALIDADE_S`)
SERVE_S = 15 * 60                # a página pode nascer com uma cópia de até 15 min, e a troca pela nova sozinha
_GUARDADO: dict[tuple, tuple[float, dict]] = {}
_TRAVA = threading.Lock()


def limpar() -> None:
    with _TRAVA:
        _GUARDADO.clear()


def _validade(app) -> float:
    """Nos testes nada fica guardado de um para o outro (como a `inicio/copia.py`), a não ser que o teste peça."""
    return float(app.config.get("NEXUS_INICIO_CLIENTE_S", 0 if app.config.get("TESTING") else VALIDADE_S))


def _chave(cid, mes, telas) -> tuple:
    return cid, f"{mes:%Y-%m}", tuple(sorted(telas))


def guardado(app, cid, mes, telas) -> dict | None:
    """A última cópia deste cliente, para a página nascer com ela; None sem nenhuma recente."""
    if not _validade(app):
        return None
    with _TRAVA:
        t, d = _GUARDADO.get(_chave(cid, mes, telas)) or (0.0, None)
    return d if d and time.monotonic() - t < SERVE_S else None


def ler(app, cid, mes, telas) -> dict:
    """O Início deste cliente: a cópia de até 1 min, ou a conta feita agora."""
    chave, validade = _chave(cid, mes, telas), _validade(app)
    with _TRAVA:
        t, d = _GUARDADO.get(chave) or (0.0, None)
    if d and time.monotonic() - t < validade:
        return d
    d = montar(app, cid, mes, telas)
    if validade and not d.get("espera"):
        with _TRAVA:
            for k in [k for k, (t, _d) in _GUARDADO.items() if time.monotonic() - t > SERVE_S]:
                del _GUARDADO[k]
            _GUARDADO[chave] = (time.monotonic(), d)
    return d
