"""A nota da verificação de cada OS (A, B ou C), no servidor (22/12/2026, Levi: "pode construir", a Aprovação de OS com a
Verificação dentro). São as MESMAS regras de `static/campo-verificacao-os-regras.js` (a cópia da página que a supervisão
já usava), porque a nota agora decide coisa que o servidor conta: a Pronta com nota C vai para Em dúvida, o número de cada
coluna, os 30 por vez, o filtro da Nota e o Painel. **Mudou uma regra num lado, muda no outro no mesmo trabalho**: o
`tests/test_campo_nota_no_servidor_22_12.py` roda os dois sobre as mesmas OS e compara nota, situação e texto. Em
22/12/2026 os dois deram o mesmo resultado nas 1.623 OS da fila.

O que fica só no JS: as sugestões de preenchimento e o texto que vai para a IA (abrem na barra lateral, uma OS por vez).

As expressões regulares são as do JS, traduzidas por `_rx`: lá o `\\b`, o `\\w` e o `\\d` são só ASCII ("não" tem borda no meio
para o JS) e o `$` não aceita a quebra de linha do fim. Escrever a regra "como em Python" muda a nota de OS real.

A conta de uma OS fica guardada enquanto as tarefas dela na fila e a leitura dela (`verificacao_os._DET`) forem os mesmos
objetos: a visita só refaz a OS que mudou, e a releitura da fila refaz por trás (`aquecer`)."""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import threading
import time
import unicodedata

from . import regras_app
from . import verificacao_os as VO
from . import verificacao_os_registro as VR

CRITERIOS = (("fotos", "Evidência fotográfica", 20), ("relato", "Relato de execução", 20),
             ("falha", "Classificação de falha", 20), ("tempo", "Apontamento de tempo", 15),
             ("check", "Checklist / subtarefas", 15), ("pend", "Pendências tratadas", 10))
NOME_DO_CRITERIO = {k: n for k, n, _p in CRITERIOS}
SITUACAO = {"ok": "OK", "pa": "Parcial", "no": "Não atende", "na": "Não se aplica"}
A_DE, B_DE = 85, 65
MIN_FOTOS = {"Preventiva": 4, "Corretiva": 2, "Corretiva Emergencial": 2, "Religamento": 1, "Inspeção": 3, "Handover": 2}

_PALAVRA = "[A-Za-z0-9_]"
_BORDA = f"(?:(?<={_PALAVRA})(?!{_PALAVRA})|(?<!{_PALAVRA})(?={_PALAVRA}))"


def _rx(js: str, linhas: bool = False):
    """A expressão do JS (sempre com a marca `i`) no `re`: `\\b`, `\\w` e `\\d` só ASCII, `$` sem a quebra do fim e, com
    `linhas` (a marca `m`), o fim de cada linha."""
    t = js.replace(r"\b", _BORDA).replace(r"\w", _PALAVRA).replace(r"\d", "[0-9]")
    t = re.sub(r"(?<!\\)\$", lambda _m: r"(?=[\\n\\r]|\\Z)".replace("\\\\", "\\") if linhas else r"\Z", t)
    return re.compile(t, re.I)


DEST_RX = (
    ("HSEQ", _rx(r"\b(epi|epis|luvas?|capacete|extintor\w*|seguran[çc]a|nr-?10|nr-?35|nr-?12|acidente|incidente|quase acidente|primeiros socorros|sinaliza[çc][ãa]o|apr|permiss[ãa]o de trabalho|hseq|meio ambiente|res[íi]duos?|derramamento|animal pe[çc]onhento|cobra|abelhas?)\b")),
    ("Chamados", _rx(r"\b(chamado|garantia|rma|fabricante|assist[êe]ncia t[ée]cnica|suporte t[ée]cnico|ticket)\b")),
    ("Frota", _rx(r"\b(carro|ve[íi]culo|pneu|frota|combust[íi]vel|oficina)\b")),
    ("Suprimentos", _rx(r"\b(ferramentas?|instrumentos?|mult[íi]metro|alicate|megger|termovisor|sobressalentes?|estoque)\b")),
)
PEND_RX = (
    ("Chamado", _rx(r"\b(abrir chamado|aberto chamado|abertura de chamado|chamado com|garantia|rma|assist[êe]ncia t[ée]cnica)\b")),
    ("Segurança (HSEQ)", _rx(r"\b(epi|epis|luvas? isolantes?|capacete|extintor\w*|nr-?10|nr-?35|acidente|incidente|primeiros socorros|sinaliza[çc][ãa]o de seguran[çc]a|animal pe[çc]onhento)\b")),
    ("Material", _rx(r"\b(troca|trocar|substitu\w*|pe[çc]a|pe[çc]as|material|materiais|fus[íi]vel|ventilador|cooler|cabo|conector|mc4|string box|queimad\w*|avariad\w*|danificad\w*|reposi[çc][ãa]o|sobressalente|compra|aquisi[çc][ãa]o|or[çc]amento|garantia|fabricante|rma|curto interno|defeito|quebrad\w*|disjuntor novo|bateria|nobreak)\b")),
    ("Autorização", _rx(r"\b(autoriza\w*|aprova[çc][ãa]o do cliente|libera[çc][ãa]o|permiss[ãa]o|desligamento programado|janela de manuten[çc][ãa]o|aguardando (o )?cliente|aguarda (o )?cliente|cliente (n[ãa]o )?autoriz\w*|aval do cliente|concession[áa]ria)\b")),
    ("Acesso", _rx(r"\b(sem acesso|acesso negado|chave|cadeado|port[ãa]o trancado|vigil[âa]ncia n[ãa]o|impedido|bloqueado)\b")),
)
_NEGATIVO = _rx(r"^(n[ãa]o|nenhum[a]?|sem pend[êe]ncias?|n\/a|na|-)\b\.?\s*$")
_SUB_RELATO = _rx(r"descrev|atividade realizada|relato|observa|o que foi feito|servi[çc]o executado|a[çc][ãa]o|diagn[óo]stico|sintoma")
_SUB_PEND = _rx(r"pend[êe]ncia")
_SIM = _rx(r"^sim\.?$")
_TIPO_DE_FALHA = _rx(r"corretiva|religamento")
_RONDA, _QUALIDADE = _rx(r"^Ronda"), _rx(r"qualidade\s*(\d+)%")
_ANOMALIA = _rx(r"^(n[ãa]o|obstru[íi]da|desligad[oa]|nok|ruim|danificad[oa]|suj[oa]|quebrad[oa]|alta|irregular)$")
_SUJIDADE = _rx(r"sujidade|vegeta")
_CARIMBO = re.compile(r"\[[^\]]*\]\s*[^:]{0,60}:\s*")
_COS = re.compile(r"Normaliza[çc][ãa]o registrada pelo COS:[^\n\r\u2028\u2029]*", re.I)
_LINHA_FORA = _rx(r"^\s*-\s*\[|Subtarefas:|sugerid[oa]:|OS pai:|^\s*$")
_FRASES = re.compile(r"(?<=[.!?\n])\s+")
_CABECA = re.compile(r"^\[[^\]]*\]\s*[^:]+:\s*")
_CONDICAO = _rx(r"^\s*(caso|se|recomend\w*)\b")
_SEM_PENDENCIA = _rx(r"normaliz|sem prote|n[ãa]o foi preciso")
_FEITO = _rx(r"n[ãa]o foi preciso|realizad[oa] com sucesso")
_COMUNICACAO, _QUEDA = _rx(r"comunica|mikrotik|sinal|switch"), _rx(r"queda de energia")
_ENERGIA = _rx(r"energia|disjuntor|deslig")
_HSEQ_RONDA = _rx(r"luva|epi|extintor|sinaliza|primeiros")
_SIM_BOOL, _NAO_BOOL = _rx(r"^(true|1|sim)$"), _rx(r"^(false|0|n[ãa]o)$")


# ── o `clean`, o `num` e o tamanho de texto do JS ──────────────────────────────────────────────────────────────────
def _c(v) -> str:
    if v is None or v in ("None", "nan", "NaN"):
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v == int(v):
        v = int(v)
    return str(v).strip()


def _num(v) -> float:
    if isinstance(v, bool) or v is None:
        return 0
    if isinstance(v, (int, float)):
        return 0 if v != v else v
    m = re.match(r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)", str(v))
    return float(m.group(1)) if m else 0


def _inteiro(v):
    """O `+valor` de um id do Fracttal: número ou None (o NaN do JS, que não é igual a nada)."""
    try:
        return int(float(str(v).strip() or 0)) if v is not None else None
    except ValueError:
        return None


def _verdade(v) -> bool:
    return v is True or v in ("True", "true")


def _tam(s: str) -> int:
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def _t(n) -> str:
    """O número como o JS escreve (30, não 30.0)."""
    return str(int(n)) if float(n) == int(n) else str(n)


def _meio(x: float) -> int:
    return math.floor(x + 0.5)          # o Math.round do JS (o do Python arredonda o meio para o par)


def _dur(s) -> str:
    if s < 60:
        return f"{_t(s)} s"
    m = _meio(s / 60)
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h " + (f"{m % 60} min" if m % 60 else "")


# ── a OS a partir das tarefas da fila (o `montarOS` e o `comDetalhe`) ──────────────────────────────────────────────
def _valor(s: dict) -> str:
    v, t = _c(s.get("value")), _inteiro(s.get("id_task_form_item_type"))
    if v == "":
        return ""
    if t == 2:
        return "Sim" if _SIM_BOOL.search(v) else ("Não" if _NAO_BOOL.search(v) else v)
    if t == 4:
        return {"1": "Aprovado", "2": "Alerta", "3": "Falha"}.get(v, v)
    if t == 9:
        try:
            val = (json.loads(v) or {}).get("validation") or {}
        except (ValueError, AttributeError):
            return "Foto registrada"
        r, falta = val.get("result"), val.get("missing_items") or []
        if not r:
            return "Foto registrada"
        return "Foto " + ("aprovada" if r == "APROBADO" else "reprovada") + (
            f" (faltou: {', '.join(str(x) for x in falta)})" if falta else "")
    if t == 6:
        return "Localização registrada"
    u = _c(s.get("unit_description") or s.get("units_code"))
    return f"{v} {u}" if u else v


def _montar(ts: list[dict], det: dict | None) -> dict:
    tarefas, nota, anexos = [], "", 0
    for w in ts:
        r = VO.linha_contrato(w, det)
        nota = nota or _c(r.get("note"))
        anexos = max(anexos, _num(r.get("total_attachments")))
        tarefas.append({"desc": _c(r.get("tasks_description")), "tnote": _c(r.get("task_note")),
                        "tipo": _c(r.get("tasks_types_main_description")) or _c(r.get("tasks_types_description")),
                        "dur": _num(r.get("duration")), "real": _num(r.get("real_duration")),
                        "failure": _verdade(r.get("failure_asset")), "fTipo": _c(r.get("types_description")),
                        "fCausa": _c(r.get("causes_description")), "fMet": _c(r.get("detection_method_description")),
                        "anexos": _num(r.get("total_attachments_task")), "formT": _num(r.get("form_items_total")),
                        "formD": _num(r.get("form_items_done"))})
    tipo = tarefas[0]["tipo"] or "—"
    subs = [{"task": _inteiro(s.get("id_work_order_task")) or 0, "ord": _inteiro(s.get("order_number")) or 0,
             "desc": _c(s.get("description")), "val": _valor(s), "tipo": _inteiro(s.get("id_task_form_item_type")),
             "req": _verdade(s.get("is_required")), "anexReq": _verdade(s.get("attachments_required")),
             "anex": _num(s.get("num_attachments"))} for s in (det or {}).get("subtarefas") or ()]
    subs.sort(key=lambda s: (s["task"], s["ord"]))
    return {"tarefas": tarefas, "nota": nota, "anexos": max(anexos, sum(t["anexos"] for t in tarefas)), "tipo": tipo,
            "falha": any(t["failure"] for t in tarefas) or bool(_TIPO_DE_FALHA.search(tipo)), "subs": subs,
            "texto": " \n ".join([nota] + [t["tnote"] + " " + t["desc"] for t in tarefas])}


def _ronda(tnote: str) -> dict | None:
    if not _RONDA.search(tnote or ""):
        return None
    q = _QUALIDADE.search(tnote)
    itens = []
    for s in "—".join(tnote.split("—")[1:]).split(";"):
        i = s.rfind(":")
        if i > 0:
            itens.append({"k": s[:i].strip(), "v": s[i + 1:].strip()})

    def anomalo(it):
        if _ANOMALIA.search(it["v"]):
            return True
        try:
            return bool(_SUJIDADE.search(it["k"])) and float(it["v"] or 0) >= 3
        except ValueError:
            return False
    return {"qual": int(q.group(1)) if q else None, "itens": itens, "anom": [it for it in itens if anomalo(it)]}


def _destino(txt: str) -> str:
    return next((d for d, rx in DEST_RX if rx.search(txt or "")), "Cliente")


def tipo_da_pendencia(txt: str) -> str:
    """O tipo de uma pendência escrita à mão (o Aguardar da Aprovação), pelas mesmas palavras do `detectPend`."""
    return next((k for k, rx in PEND_RX if rx.search(txt or "")), "Outro")


def _pendencias(o: dict) -> list[dict]:
    """O `detectPend`: o que o texto da OS, as respostas e a ronda dizem que depende do cliente ou de um setor."""
    out, vistos = [], set()
    linhas = [ln for ln in o["nota"].split("\n") if not _LINHA_FORA.search(ln)]
    frases = [s for s in _FRASES.split("\n".join(linhas)) if not _CONDICAO.search(_CABECA.sub("", s, count=1))]
    for tipo, rx in PEND_RX:
        for s in frases:
            if rx.search(s) and not _SEM_PENDENCIA.search(s):
                d = _CABECA.sub("", s, count=1).strip()[:220]
                if len(d) > 8 and d not in vistos:
                    vistos.add(d)
                    out.append({"tipo": tipo, "descricao": d, "fonte": "texto da OS", "destino": _destino(d)})
    for s in o["subs"]:
        if not s["val"] or _NEGATIVO.search(s["val"]):
            continue
        tipo = None
        if _SUB_PEND.search(s["desc"]):
            tipo = next((k for k, rx in PEND_RX if rx.search(s["val"])), "Outro")
        elif s["tipo"] == 1 and not _FEITO.search(s["val"]):
            tipo = next((k for k, rx in PEND_RX if rx.search(s["val"])), None)
        if tipo and s["val"] not in vistos:
            vistos.add(s["val"])
            out.append({"tipo": tipo, "descricao": s["val"][:220], "fonte": "subtarefa: " + s["desc"],
                        "destino": _destino(s["val"])})
    for t in o["tarefas"]:
        for a in (_ronda(t["tnote"]) or {}).get("anom") or ():
            hseq = bool(_HSEQ_RONDA.search(a["k"]))
            out.append({"tipo": "Segurança (HSEQ)" if hseq else "Outro", "descricao": f"Ronda: {a['k']} = {a['v']}",
                        "fonte": "ronda", "destino": "HSEQ" if hseq else "Cliente"})
    return out


def avaliar(ts: list[dict], det: dict | None, n_pend: int = 0) -> dict:
    """{"nota", "classe", "crit": {chave: {"st", "msg"}}, "faltas": [nomes], "pend": [citadas na OS]} de uma OS: as
    tarefas cruas dela na fila, a leitura de fundo dela e quantas pendências ela tem registradas."""
    o, c = _montar(ts, det), {}
    tk, subs = o["tarefas"], o["subs"]
    minimo, n = MIN_FOTOS.get(o["tipo"], 1), o["anexos"]
    c["fotos"] = (("ok", 1, f"{_t(n)} anexo(s) (mínimo {minimo})") if n >= minimo else
                  ("pa", .5, f"{_t(n)} de {minimo} anexos mínimos") if n > 0 else ("no", 0, "Nenhum anexo"))
    ronda = next((r for r in (_ronda(t["tnote"]) for t in tk) if r), None)
    relato = _COS.sub("", _CARIMBO.sub("", o["nota"])).strip()
    sub_rel = " ".join(s["val"] for s in subs if s["tipo"] == 1 and _SUB_RELATO.search(s["desc"]) and _tam(s["val"]) > 3)
    escrito = _tam(relato) + _tam(sub_rel)
    tam = escrito + (200 if ronda else 0)
    c["relato"] = (("ok", 1, "Ronda com checklist preenchido" if ronda else
                    f"Relato com {escrito} caracteres" + (" (inclui subtarefas)" if sub_rel else "")) if tam >= 60 else
                   ("pa", .5, f"Relato curto ({escrito} caracteres)") if tam >= 20 else
                   ("no", 0, "Relato só com registro automático do COS" if o["nota"] else "Sem relato de execução"))
    if o["falha"]:
        falta = list(dict.fromkeys(nome for t in tk for nome, k in (("tipo de falha", "fTipo"), ("causa", "fCausa"),
                                                                    ("método de detecção", "fMet")) if not t[k]))
        t0 = tk[0]
        incoerente = (t0["fCausa"] and _COMUNICACAO.search(o["texto"]) and _QUEDA.search(t0["fCausa"])
                      and not _ENERGIA.search(o["nota"]))
        c["falha"] = (("no" if len(falta) >= 3 else "pa", 1 - len(falta) / 3, "Faltando: " + ", ".join(falta)) if falta else
                      ("pa", .6, "Campos preenchidos, mas há possível incoerência") if incoerente else
                      ("ok", 1, f"{t0['fTipo']} · {t0['fCausa']}"))
    else:
        c["falha"] = ("na", 0, "Não se aplica (OS sem falha)")
    estranho = []
    for t in tk:
        if t["real"] < 120:
            estranho.append(f"tempo real {_dur(t['real'])}")
        elif t["dur"] > 0 and t["real"] > t["dur"] * 6 and t["real"] > 3 * 3600:
            estranho.append(f"real {_dur(t['real'])} vs previsto {_dur(t['dur'])}")
    c["tempo"] = (("pa", .4, "Suspeito: " + "; ".join(estranho[:2])) if estranho else
                  ("ok", 1, "Real " + _dur(sum(t["real"] for t in tk))))
    ruins = 0
    for s in subs:
        ruins += bool(((s["req"] or s["tipo"] == 1) and not s["val"])
                      or (s["tipo"] == 1 and s["val"] and _tam(s["val"]) < 6 and not _NEGATIVO.search(s["val"])
                          and not _SIM.search(s["val"]))
                      or (s["anexReq"] and not s["anex"])
                      or (s["tipo"] == 4 and re.search("Falha|Alerta", s["val"])))
    f_t, f_d = sum(t["formT"] for t in tk), sum(t["formD"] for t in tk)
    if subs:
        c["check"] = (("ok", 1, f"{len(subs)} subtarefa(s) respondida(s)") if not ruins else
                      ("no" if ruins >= len(subs) / 2 else "pa", max(0, 1 - ruins / len(subs)),
                       f"{ruins} de {len(subs)} subtarefa(s) com problema"))
    elif f_t > 0:
        c["check"] = (("ok", 1, f"{_t(f_d)}/{_t(f_t)} subtarefas") if f_d >= f_t else
                      ("pa" if f_d > 0 else "no", f_d / f_t, f"{_t(f_d)}/{_t(f_t)} subtarefas concluídas"))
    elif ronda:
        q = ronda["qual"]
        c["check"] = (("pa", q / 100, f"Ronda com qualidade {q}%") if q is not None and q < 90 else
                      ("ok", 1, f"Ronda {'—' if q is None else q}% · {len(ronda['itens'])} itens"))
    else:
        c["check"] = ("na", 0, "Tarefa sem formulário")
    pend = _pendencias(o)
    contam = [p for p in pend if not (p["fonte"] == "ronda" and p["tipo"] == "Outro")]
    c["pend"] = (("na", 0, "Nenhum indício de pendência (cliente ou setor Grid)") if not contam else
                 ("ok", 1, f"{n_pend} pendência(s) registrada(s)") if n_pend else
                 ("no", 0, f"{len(contam)} possível(is) pendência(s) sem registro"))
    pts = maximo = 0
    for k, _nome, peso in CRITERIOS:
        if c[k][0] != "na":
            maximo += peso
            pts += peso * c[k][1]
    nota = _meio(pts / maximo * 100) if maximo else 100
    return {"nota": nota, "classe": "A" if nota >= A_DE else ("B" if nota >= B_DE else "C"),
            "crit": {k: {"st": v[0], "msg": v[2]} for k, v in c.items()},
            "faltas": [nome for k, nome, _p in CRITERIOS if c[k][0] in ("no", "pa")], "pend": pend}


# ── a conta guardada ───────────────────────────────────────────────────────────────────────────────────────────────
_GUARDADA: dict = {}            # {folio: (as tarefas, a leitura, quantas pendências, a nota)}
_AQUECENDO = threading.Lock()


def da_os(folio, ts: list[dict], n_pend: int = 0) -> dict | None:
    """A nota da OS, da memória. None = a leitura de fundo ainda não passou por ela: sem os anexos e as respostas a conta
    daria uma nota menor que a verdadeira, e dado pela metade não vai para a tela como inteiro."""
    folio = str(folio or "").strip()
    det = VO.detalhe(folio)
    if not ts or not det or det.get("v") != VO.VERSAO:
        return None
    g = _GUARDADA.get(folio)
    if g and g[1] is det and g[2] == n_pend and len(g[0]) == len(ts) and all(a is b for a, b in zip(g[0], ts)):
        return g[3]
    r = avaliar(ts, det, n_pend)
    _GUARDADA[folio] = (list(ts), det, n_pend, r)
    return r


def aquecer(app) -> int:
    """Refaz por trás a nota das OS que mudaram, depois de a fila ser relida: a visita seguinte encontra tudo pronto.
    Cede a vez a cada OS (a conta é só processador, e o Nexus atende as pessoas no mesmo processo)."""
    if not _AQUECENDO.acquire(blocking=False):
        return 0
    try:
        n_pend: dict = {}
        try:
            with app.app_context():
                for p in VR.estado(app.config)["pendencias"]:
                    n_pend[p["os"]] = n_pend.get(p["os"], 0) + 1
        except Exception:       # noqa: BLE001 — sem o livro, a visita refaz a nota da OS que tem pendência
            logging.warning("nota da verificação: o livro não foi lido no aquecimento")
        grupos = VO.por_os(regras_app._FILA_CACHE.get("linhas") or ())
        for f in [k for k in list(_GUARDADA) if k not in grupos]:
            _GUARDADA.pop(f, None)
        feitas = 0
        for f, ts in grupos.items():
            feitas += da_os(f, ts, n_pend.get(f, 0)) is not None
            time.sleep(0)
        return feitas
    except Exception:           # noqa: BLE001 — a visita faz a conta que faltar
        logging.exception("nota da verificação: o aquecimento parou")
        return 0
    finally:
        _AQUECENDO.release()


def limpar() -> None:
    _GUARDADA.clear()
    _INDICE.clear()


# ── o retrato da OS na hora de devolver ou aguardar ────────────────────────────────────────────────────────────────
def retrato(folio, ts: list[dict]) -> dict:
    """O que a OS tinha na hora da decisão, em dois resumos: as tarefas (o fim, o tempo, os textos e a classificação da
    falha) e a leitura dela (as respostas e os anexos). Mudou depois, o técnico mexeu: a OS volta sozinha para o quadro.
    A leitura que ainda não existia na hora da decisão não conta como mudança."""
    def resumo(x) -> str:
        return hashlib.blake2b(json.dumps(x, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8", "replace"),
                               digest_size=8).hexdigest()
    campos = ("id_work_orders_tasks", "final_date", "real_duration", "note", "task_note", "types_description",
              "causes_description", "detection_method_description")
    det = VO.detalhe(folio)
    tarefas = sorted(([str(w.get(c) if w.get(c) is not None else "") for c in campos] for w in ts or ()))
    lida = None
    if det and det.get("v") == VO.VERSAO:
        lida = resumo([det.get("anexos") or 0,
                       sorted([str(s.get("id_work_order_task")), str(s.get("order_number")), str(s.get("value") or "")]
                              for s in det.get("subtarefas") or ())])
    return {"tarefas": resumo(tarefas), "lida": lida}


def mudou(antes: dict | None, agora: dict) -> bool:
    if not antes:
        return False
    if antes.get("tarefas") and antes["tarefas"] != agora["tarefas"]:
        return True
    return bool(antes.get("lida") and agora.get("lida") and antes["lida"] != agora["lida"])


# ── a classificação de falha das OS parecidas (para a sugestão da barra lateral) ───────────────────────────────────
_INDICE: dict = {}
_FORA_DO_INDICE = re.compile(r"^(thopen|verificacao|para|com|usina|realizar|realizado|religamento|from|cabine)$")


def _palavras(s: str) -> set:
    t = "".join(ch for ch in unicodedata.normalize("NFD", str(s or "")) if not "\u0300" <= ch <= "\u036f").lower()
    return {w for w in re.split(r"[^a-z0-9]+", re.sub(r"\[.*?\]", " ", t)) if len(w) > 3 and not _FORA_DO_INDICE.match(w)}


def indice_de_falha(ts: list[dict]) -> dict:
    """O pedaço do índice de falhas (o `buildFalhaIndex` do JS, sobre a fila inteira) com as palavras desta OS."""
    linhas = regras_app._FILA_CACHE.get("linhas")
    if _INDICE.get("de") is not linhas or not linhas:
        idx: dict = {}
        for w in linhas or ():
            tipo, causa = _c(w.get("types_description")), _c(w.get("causes_description"))
            if not (tipo and causa):
                continue
            chave = f"{tipo}|{causa}|{_c(w.get('detection_method_description'))}"
            for p in _palavras(_c(regras_app._txt_tarefa(w)) + " " + _c(w.get("task_note"))):
                k = idx.setdefault(p, {})
                k[chave] = k.get(chave, 0) + 1
        _INDICE.update(de=linhas, idx=idx)
    minhas = {p for w in ts for p in _palavras(_c(regras_app._txt_tarefa(w)) + " " + _c(w.get("task_note")))}
    return {p: _INDICE["idx"][p] for p in minhas if p in _INDICE["idx"]}
