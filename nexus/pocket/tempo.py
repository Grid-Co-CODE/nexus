"""O Tempo real no Nexus Pocket (27/12/2026): a lista das usinas, a mesma leitura da Sala de controle, com uma linha por usina
do Registro mestre. A cor é a que a plataforma decidiu (`status`): aqui não se julga nada, só se liga a usina, junta as
linhas que são da mesma e escreve o motivo em poucas palavras. O dado chega por `campo/visao_cliente.ler_tempo_real`, a
leitura que o App e a visão do cliente já usam; a rota é a `/t/performance/sala-de-controle/pocket` (torres/performance)."""
import re
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from ..cadastro import ligacoes as LG
from ..campo import perf_campo as PC
from ..dados import fatos as D

_BRT = timezone(timedelta(hours=-3))
# quem vence quando a usina tem mais de uma linha: o degrau do rollup da plataforma (app.py, `_macro_item`), o menor
SEV = {"sem_producao": 0, "critico": 1, "atencao": 2, "desligada": 2, "sem_comm": 3, "ok": 5, "sem_sol": 5}
ALERTA = ("sem_producao", "critico", "atencao", "sem_comm")
FORA_DA_SALA = frozenset({"salenergia"})            # a Sala esconde esta fonte (sala_controle.html, `FORA_DA_SALA`): nunca tem leitura
DE_AGORA = ("status", "causa", "strings_faltando", "ultima_leitura", "via_cos", "fonte_sem_resposta", "fonte_pausada", "tabela_de")
_RX_PARADA = re.compile(r"(\d+)/(\d+) inversores parados")
LINHA_MAX = 90            # o motivo da usina desligada é texto livre de quem a marcou, com até 300 caracteres na plataforma


def _int(v) -> int:
    n = PC._num(v)
    return int(n) if n else 0


def _conta(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}" if n else ""


def _maiuscula(s: str) -> str:
    return s[:1].upper() + s[1:]


def _hora(ts, agora: datetime) -> str:
    """"HH:MM" de hoje ou "dd/mm HH:MM". A hora já chega em Brasília (`visao_cliente._em_brasilia`)."""
    t = PC._lido(ts)
    if t is None:
        return ""
    return f"{t:%H:%M}" if t.date() == agora.date() else f"{t:%d/%m %H:%M}"


def _cos(u) -> dict | None:
    return u["via_cos"] if isinstance(u.get("via_cos"), dict) else None


def _depois(causa: str) -> str:
    """O que a `causa` diz depois do primeiro " · ", com a inicial maiúscula."""
    return _maiuscula(causa.partition(" · ")[2])


def _curto(s: str) -> str:
    return s if len(s) <= LINHA_MAX else s[:LINHA_MAX - 1].rstrip() + "…"


def situacao(u) -> str:
    """O `status` da plataforma, sem refazer a conta. Só o verde de quem está sem sol ganha nome próprio."""
    st = str(u.get("status") or "")
    if st == "ok" and PC._diz(u, "sem sol"):
        return "sem_sol"
    return st if st in SEV else "sem_comm"          # vazio ou desconhecido nunca vira verde


def texto(u, agora: datetime, plantas=()) -> str:
    """A linha curta, tirada da `causa` (que é de agora; o `inv_off` da usina é da montagem). "" = o rótulo do estado basta."""
    st, causa = situacao(u), PC._causa(u)
    if st == "desligada":
        return _curto(_depois(causa))               # o motivo: a OS de religamento, ou o que a pessoa escreveu ao marcar
    if st == "sem_sol":
        return ""
    if st == "sem_comm":
        caladas = [p for p in plantas if situacao(p) == "sem_comm"]
        if caladas and len(caladas) < len(plantas):
            return f"{len(caladas)} de {len(plantas)} plantas sem leitura"
        if "deixou de listar" in causa:
            return "A fonte deixou de listar esta usina"
        if u.get("fonte_sem_resposta"):
            return "A fonte não respondeu agora"
        lido = _hora(u.get("ultima_leitura"), agora)
        if u.get("fonte_pausada"):                  # "SunOp pausada (domingo)": ninguém leu a usina, ela não calou
            return u["fonte_pausada"] + (f", última leitura {lido}" if lido else "")
        return f"Sem leitura desde {lido}" if lido else "Sem leitura"
    if st == "sem_producao":
        m = _RX_PARADA.search(causa)
        return "Usina parada" + (f", {m[1]} de {m[2]} inversores sem gerar" if m else "")
    if st == "ok":
        itens = ["pouca luz agora" if PC._diz(u, "baixa irradiância") else f"lida pelo COS às {_cos(u).get('lido')}" if _cos(u) else ""]
    else:
        m = PC._RX_PARADOS.search(causa)
        itens = [PC._do_padrao(causa), _conta(int(m[1]) if m else 0, "inversor parado", "inversores parados"),
                 _conta(_int(u.get("strings_faltando")), "string abaixo do esperado", "strings abaixo do esperado")]
        if not any(itens):
            itens = ["o COS tem alarme de inversor parado" if _cos(u) else _curto(causa)]
    itens += [_conta(_int(u.get("trk_parados")), "tracker parado", "trackers parados"),
              f"leitura das {u['tabela_de']}" if u.get("tabela_de") else ""]     # a tabela da fonte atrasou na plataforma
    return _maiuscula(", ".join(x for x in itens if x))


def uma_por_usina(usinas_tr: list[dict]) -> list[dict]:
    """Uma linha por usina física. A agrupada cuja PIOR planta mudou depois da montagem vem em duas (app.py:7389-7429): a da
    montagem, com a situação de então, e a de agora, que entra sem `fora_da_fonte`, trackers, ETM nem `partes`. Vale a de
    agora, com o que só a montagem tem; as plantas ficam marcadas `velha`: a situação delas é a de então."""
    nome = lambda u: str(u.get("usina") or "").strip().casefold()
    novas, out = {nome(u): u for u in usinas_tr if "fora_da_fonte" not in u}, []
    for v in (u for u in usinas_tr if "fora_da_fonte" in u):
        n = novas.pop(nome(v), None)
        if n:
            pior = lambda p: str(p.get("plant_id")) == str(n.get("plant_id"))
            partes = sorted(v.get("partes") or [], key=lambda p: not pior(p)) if v.get("fonte_id") == n.get("fonte_id") else []
            v = dict(n, **{k: x for k, x in v.items() if k.startswith(("trk_", "etm"))},
                     partes=[dict(p, velha=True, **({k: n.get(k) for k in DE_AGORA} if pior(p) else {})) for p in partes])
        out.append(v)
    return out + list(novas.values())


def por_plant_id(b) -> dict[str, int]:
    """{plant_id: usina_id} do de-para "Plataforma · plant_id". A chave que leva a duas usinas não liga."""
    donos = defaultdict(set)
    for d in b.de_para:
        if str(d.get("sistema") or "").strip() == LG.SISTEMA_PLANT and D._id(d.get("usina_id")):
            donos[LG._plant(d.get("chave_externa"))].add(D._id(d.get("usina_id")))
    return {pid: next(iter(ids)) for pid, ids in donos.items() if pid and len(ids) == 1}


def _linha(us: list[dict], agora: datetime) -> dict:
    """A usina: a pior das linhas dela dá a cor; soma só o que é da mesma fonte (a regra do rollup)."""
    u = min(us, key=lambda x: (SEV[situacao(x)], -_int(x.get("strings_faltando"))))
    da_fonte = [x for x in us if x.get("fonte_id") == u.get("fonte_id")]
    soma = lambda k: sum(_int(x.get(k)) for x in da_fonte)
    plantas = [dict(p, fonte_id=x.get("fonte_id"), usina=x.get("usina")) for x in us for p in (x.get("partes") or [x])]
    plantas.sort(key=lambda p: 0 if p.get("velha") else SEV[situacao(p)])
    st, cos, causa = situacao(u), _cos(u), PC._causa(u)
    # "Santarém 1 e 2" são duas linhas na fonte: a frase da pior, sozinha, dizia "Usina parada" com a outra metade gerando
    ruins = [x for x in sorted(us, key=lambda x: SEV[situacao(x)]) if situacao(x) not in ("ok", "sem_sol")] if len(us) > 1 else []
    ruins += [x for x in da_fonte if ruins and x not in ruins and _int(x.get("trk_parados"))]      # os trackers da metade que vai bem
    x = {"st": st, "texto": "; ".join(f"{x.get('nome') or x.get('usina')}: {texto(x, agora, x.get('partes') or [x]) or 'Desligada'}"
                                      for x in ruins)
         or texto(dict(u, strings_faltando=soma("strings_faltando"), trk_parados=soma("trk_parados")), agora,
                  [p for p in plantas if not p.get("velha")]),
         "lido": cos.get("lido") if cos else _hora(u.get("ultima_leitura"), agora),
         "sf": soma("strings_faltando"), "trk": soma("trk_parados"), "trk_os": soma("trk_com_os"),
         "etm": sum(len(x.get("etm_alarmes") or []) for x in us),
         "plantas": [{"f": p["fonte_id"] or "", "pid": LG._plant(p.get("plant_id")), "u": str(p["usina"] or "")} for p in plantas]}
    if len(plantas) > 1:
        for y, p in zip(x["plantas"], plantas):
            y["nome"] = str(p.get("nome") or p.get("usina") or "")
            if not p.get("velha"):
                y.update(st=situacao(p), texto=texto(p, agora),
                         lido=_cos(p).get("lido") if _cos(p) else _hora(p.get("ultima_leitura"), agora))
    if st == "sem_comm" and u.get("fonte_pausada"):     # quem parou foi a leitura da Performance (a SunOp no domingo): não é alerta
        x["pausada"] = True
    elif _depois(causa) and not ruins and (st == "sem_comm" or st == "desligada" and x["texto"] != _depois(causa)):
        x["det"] = _depois(causa)
    return x


def montar(usinas_tr: list[dict], b, nomes, agora: datetime) -> dict:
    """{"usinas", "sem_ligacao", "contagens"}. A usina que não liga ao Registro mestre não some: vai em `sem_ligacao`, e com
    ela a que liga a uma ficha excluída."""
    fichas = {uid: f for uid, f in b.por_id.items() if str(f.get("excluido") or "").strip().lower() != "sim"}
    pid_de, de, soltas = {pid: uid for pid, uid in por_plant_id(b).items() if uid in fichas}, defaultdict(list), []
    dono = lambda x: pid_de.get(LG._plant(x.get("plant_id")))
    for u in uma_por_usina([u for u in usinas_tr if u.get("fonte_id") not in FORA_DA_SALA]):
        partes = [dict(p, fonte_id=u.get("fonte_id"), usina=u.get("usina")) for p in u.get("partes") or []]
        donos = {dono(p) for p in partes} - {None}
        if len(donos) > 1:                          # as plantas são usinas diferentes no Registro mestre
            itens = [(dono(p), p) for p in partes]
        else:
            itens = [(dono(u) or next(iter(donos), None) or nomes.usina(u.get("usina"))[0], u)]
        for uid, x in itens:
            if uid in fichas:
                de[uid].append(x)
            else:
                soltas.append(dict(_linha([x], agora), nome=str(x.get("nome") or x.get("usina") or "Usina sem nome")))
    linhas = []
    for uid, us in de.items():
        linhas.append(dict(_linha(us, agora), id=uid, nome=str(fichas[uid].get("nome") or f"Usina {uid}"),
                           cliente=b.nome_cliente.get(D._id(fichas[uid].get("cliente_id"))) or ""))
    ordem = lambda x: (SEV[x["st"]], -x["sf"], x["trk_os"] - x["trk"], x["nome"].casefold())
    linhas.sort(key=ordem)
    soltas.sort(key=ordem)
    n = {k: sum(x["st"] == k and not x.get("pausada") for x in linhas + soltas) for k in SEV}
    return {"usinas": linhas, "sem_ligacao": soltas,
            "contagens": dict(n, alerta=sum(n[k] for k in ALERTA), total=len(linhas) + len(soltas))}


# ── a leitura, uma para todos ────────────────────────────────────────────────────────────────────────────────────────
CONFERIR_MIN_S = 60
# a plataforma acabou de subir e ainda não montou a leitura; o pedido do Nexus não a dispara (app.py:7293): das 5h às 19h o
# laço do sino dela monta sozinho, de noite só quando alguém abre a Sala
MONTANDO_DIA = "A Performance acabou de ser atualizada e está montando o tempo real. Leva de 2 a 7 minutos."
MONTANDO_NOITE = ("O tempo real ainda não foi montado depois da atualização da Performance. Ele volta às 5h, ou quando alguém "
                  "abrir a Sala de controle.")


def _frase(motivo: str) -> str:
    """O motivo do `visao_cliente` ("a plataforma respondeu 503 ao tempo real") nas duas frases que o resto do Pocket usa
    para a Performance (`plataforma.js`): sem o código HTTP nem o erro do Python."""
    return "A Performance ainda não está ligada neste servidor." if "não está ligado" in motivo else "A Performance não respondeu agora."


_FEITA = {"de": None, "lista": None, "conferido": -1e9}
_TRAVA = threading.Lock()
ESPERA_S = 5              # quem já tem uma lista para mostrar não espera mais que isto pela nova


def _de_antes(feita: dict, motivo: str) -> dict:
    """A última lista boa, com o motivo de não ser a de agora, a hora dela e o dia, quando não é hoje."""
    de = "" if feita["dia"] == f"{datetime.now(_BRT):%d/%m}" else f" de {feita['dia']}"
    return dict(feita, aviso=f"{motivo} Esta é a leitura das {feita['lido']}{de}.")


def lista(cfg, conferir: bool = False) -> dict:
    """O pacote da rota. A leitura é a do `visao_cliente.ler_tempo_real` (2 min, a mesma do App e do cliente). Sem leitura
    nova, vale a última boa, com o `aviso`; sem nenhuma, {"erro", "montando"}.

    Um só busca a lista nova; os outros esperam até ESPERA_S e, sem ela, levam a de antes. Com a Performance sem responder (20 s
    de prazo), cada tela aberta nesse tempo prendia uma linha do servidor até o fim."""
    from ..campo import responsaveis, visao
    from ..campo import visao_cliente as VC
    pronta = _FEITA["lista"]
    if not _TRAVA.acquire(timeout=-1 if pronta is None else ESPERA_S):          # -1: sem lista nenhuma, espera
        return _de_antes(pronta, "A Performance está demorando a responder.")
    try:
        if conferir and time.monotonic() - _FEITA["conferido"] >= CONFERIR_MIN_S:
            _FEITA["conferido"] = time.monotonic()
            VC.limpar()
        tr = VC.ler_tempo_real(cfg)
        if tr["usinas"] and tr is not _FEITA["de"]:
            b = visao._Base()
            agora = datetime.now(_BRT)
            feita = montar(tr["usinas"], b, responsaveis.Nomes(b), agora)
            feita.update(lido=(tr.get("strings_ts") or tr.get("cache_ts") or "")[:5], montagem=(tr.get("cache_ts") or "")[:5],
                         dia=f"{agora:%d/%m}")
            _FEITA.update(de=tr, lista=feita)
        feita, agora = _FEITA["lista"], datetime.now(_BRT)
        if tr["usinas"]:
            return dict(feita, aviso="")
        motivo = str(tr["erro"] or "")
        falta = _frase(motivo) if motivo else MONTANDO_DIA if 5 <= agora.hour < 19 else MONTANDO_NOITE
        if feita is None:
            return {"erro": falta, "montando": not motivo}
        return _de_antes(feita, falta)
    finally:
        _TRAVA.release()
