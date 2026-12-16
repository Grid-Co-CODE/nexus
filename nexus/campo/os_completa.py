"""A OS inteira para o cliente, só leitura, no desenho do card do OS Creator (16/12/2026).

Levi, 16/12/2026, no Modo cliente da Athon: "ao clicar na OS deveria aparecer o card da OS, de acordo com o OS Creator. Aí
na parte do histórico, quando a pessoa clica no número da OS, aparece tudo o card, todas as informações, as subtarefas, os
horários, as etiquetas, os responsáveis, quem criou, os anexos". O cartão de 08/11/2026 (`os_do_cliente.py`) lia só o
retrato do banco (`fato_tarefa_os`), que não tem subtarefa, etiqueta, pessoa nem anexo, e não tem a OS concluída e
conferida (16 das 31 rondas da Athon em dezembro). A regra de 08/11 ("quem fez, horas e comentário interno não vão")
mudou com este pedido: o cliente vê o card inteiro, sem as ações.

**De onde vem.** O card do OS Creator lê pelo RPC com o login do Fracttal de quem olha, que o cliente não tem. Aqui é o
REST, com a credencial do Nexus (`campo.fracttal.ler`: só GET, no ritmo e no porteiro da cota da empresa, 200 por
minuto dividida com o App), as mesmas três leituras da Verificação de OS (`nota_fracttal`):
  1. `work_orders?wo_folio=` (as tarefas: título, tipo, status, datas, pessoas, etiquetas, notas, ativos);
  2. `work_orders_subtasks/?folio=` (as respostas do checklist);
  3. `work_orders_attachments?folio=` (os anexos, com o link já assinado que vale 24 h).
A 2 e a 3 só saem DEPOIS de conferir que a OS é de usina do cliente (a usina de cada tarefa pelo Ligador do cadastro,
`groups_1_description` + código do ativo, o mesmo do `fato_tarefa_os`): OS de outro cliente custa um pedido e devolve
None. A leitura fica `GUARDA_S` na memória por nº (o cliente que abre e volta não gasta a cota de novo).

**O que não vira texto.** O link do anexo NÃO vai ao navegador (como o PDF da PT, `pt_fracttal`): a imagem passa pelo
Nexus (`anexo`). A localização (o GPS da subtarefa do tipo Localização e o "GPS lat,lon" que o App grava na descrição
da foto) não aparece: lat/long nunca vira texto na tela.
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timedelta, timezone

from ..dados import fatos as D
from . import nota_fracttal

GUARDA_S = 300
ARQUIVO_MAX = 25 * 1024 * 1024
BRT = timezone(timedelta(hours=-3))
STATUS_OS = {1: ("Em processo", "info"), 2: ("Em verificação", "ok"), 3: ("Concluída", "ok"), 4: ("Cancelada", "neutro")}
ESTADO_TAREFA = {"nao_iniciada": ("Não iniciada", "neutro"), "em_progresso": ("Em execução", "info"),
                 "pausada": ("Pausada", "alerta"), "finalizada": ("Concluída", "ok")}
# o tipo da subtarefa (`id_task_form_item_type`, o de-para medido em 11/12/2026, DEPARA_VERIFICACAO_OS.md)
TIPO_SUBTAREFA = {1: "Texto", 2: "Sim/Não", 3: "Número", 4: "Verificação", 6: "Localização", 7: "Lista", 9: "Foto"}
_VERIFICACAO = {"1": "Aprovado", "2": "Alerta", "3": "Falha"}
_IMAGEM = re.compile(r"\.(jpe?g|png|gif|webp|bmp|heic)(\?|$)", re.I)

_GUARDA: dict = {}
_TRAVA = threading.Lock()


class OSDeOutro(LookupError):
    """A OS não existe no Fracttal ou não é de usina do cliente: a tela diz que não achou, sem dizer qual dos dois."""


def _quando(v) -> datetime | None:
    """A data do REST (UTC, com ou sem fuso) em Brasília."""
    s = str(v or "").strip()
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(BRT)


def duracao(segundos) -> str:
    """'2 h 05 min', '3 d 4 h', '12 min'; '' sem tempo."""
    try:
        s = int(float(segundos))
    except (TypeError, ValueError):
        return ""
    if s <= 0:
        return ""
    m = s // 60
    if m < 60:
        return f"{max(m, 1)} min"
    h, m = divmod(m, 60)
    if h < 24:
        return f"{h} h {m:02d} min" if m else f"{h} h"
    d, h = divmod(h, 24)
    return f"{d} d {h} h" if h else f"{d} d"


def _nome(v) -> str:
    return " ".join(str(v or "").split())


def _ativo(w: dict) -> str:
    """O ativo da tarefa sem o código entre chaves e sem o endereço da usina no fim (`foto_ativos.sem_endereco`)."""
    from ..dados.foto_ativos import sem_endereco
    bruto = str(w.get("items_log_description") or w.get("items_description") or "").split("{")[0].strip()
    return (sem_endereco(bruto)[0] or "").strip() or _nome(w.get("code"))


def _resposta(s: dict) -> str:
    """A resposta da subtarefa como o card mostra; a localização não vira texto."""
    tipo = D._int(s.get("id_task_form_item_type"))
    valor, na = nota_fracttal.separar_nao_se_aplica(s.get("value"))
    if na:
        return "Não se aplica"
    v = str(valor or "").strip()
    if not v:
        return ""
    if tipo == 6:
        return "registrada"
    if tipo == 2:
        return "Sim" if v.lower() in ("true", "1", "sim") else "Não" if v.lower() in ("false", "0", "nao", "não") else v
    if tipo == 4:
        return _VERIFICACAO.get(v[:1], v)
    if tipo == 9:
        return "foto enviada"
    return v


def _etiquetas(tarefas: list) -> list[str]:
    out = []
    for w in tarefas:
        for e in w.get("labels") or ():
            t = _nome((e.get("description") or e.get("name")) if isinstance(e, dict) else e)
            if t and t not in out:
                out.append(t)
    return out


def montar(folio: int, tarefas: list, subtarefas: list, anexos: list, nomes_usina: list[str]) -> dict:
    """O card a partir das três leituras cruas do REST (função pura: os testes conferem nela)."""
    t0 = tarefas[0]
    st = D._int(t0.get("id_status_work_order"))
    status, tom = STATUS_OS.get(st, ("—", "neutro"))
    from ..dados.fato_tarefa_os import ESTADO_TAREFA as CODIGO_ESTADO
    from ..texto import sem_acento
    inicios = [d for d in (_quando(w.get("initial_date")) for w in tarefas) if d]
    fins = [d for d in (_quando(w.get("final_date")) for w in tarefas) if d]
    todas_feitas = all(CODIGO_ESTADO.get(sem_acento(w.get("task_status")).upper()) == "finalizada" for w in tarefas)
    evento = min(inicios, default=None)
    fim = max(fins, default=None) if (todas_feitas or st in (2, 3)) else None
    subs_de: dict = {}
    for s in sorted(subtarefas, key=lambda x: D._int(x.get("order_number")) or 0):
        subs_de.setdefault(str(s.get("id_work_order_task")), []).append(s)
    lista_anexos = []
    for i, a in enumerate(anexos):
        desc, _gps = nota_fracttal.descricao_da_foto(a.get("description"))
        valor = str(a.get("value") or "")
        lista_anexos.append({"i": i, "nome": desc or "Anexo", "imagem": bool(_IMAGEM.search(valor.split("?")[0] + "?")),
                             "tarefa": str(a.get("id_work_order_task") or "")})
    grupos = []
    for w in sorted(tarefas, key=lambda x: D._int(x.get("id_work_orders_tasks")) or 0):
        tid = str(w.get("id_work_orders_tasks") or "")
        est = CODIGO_ESTADO.get(sem_acento(w.get("task_status")).upper())
        rot, tm = ESTADO_TAREFA.get(est, ("—", "neutro"))
        subs = [{"pergunta": _nome(s.get("description")), "tipo": TIPO_SUBTAREFA.get(D._int(s.get("id_task_form_item_type")), ""),
                 "resposta": _resposta(s)} for s in subs_de.get(tid, []) if _nome(s.get("description"))]
        ini, fi = _quando(w.get("initial_date")), _quando(w.get("final_date"))
        grupos.append({"id": tid, "ativo": _ativo(w), "codigo": _nome(w.get("code")), "situacao": rot, "tom": tm,
                       "tecnico": _nome(w.get("personnel_description")), "inicio": ini, "fim": fi if est == "finalizada" else None,
                       "tempo": duracao(w.get("real_duration")), "subtarefas": subs,
                       "feitas": sum(1 for s in subs if s["resposta"]),
                       "anexos": sum(1 for a in lista_anexos if a["tarefa"] == tid)})
    n_sub = sum(len(g["subtarefas"]) for g in grupos)
    n_feitas = sum(g["feitas"] for g in grupos)
    tipos = []
    for w in tarefas:
        t = _nome(w.get("tasks_log_task_type_main"))
        if t and t not in tipos:
            tipos.append(t)
    atribuidos = []
    for w in tarefas:
        p = _nome(w.get("personnel_description"))
        if p and p not in atribuidos:
            atribuidos.append(p)
    return {"os": folio, "status": status, "tom": tom, "tipo": " · ".join(tipos), "titulo": _nome(t0.get("description")),
            "notas": str(t0.get("note") or "").strip(), "usinas": nomes_usina, "etiquetas": _etiquetas(tarefas),
            "criado_por": _nome(t0.get("created_by")), "criada": _quando(t0.get("creation_date")),
            "atribuidos": atribuidos, "evento": evento, "fim": fim,
            "duracao": duracao((fim - evento).total_seconds()) if (evento and fim and fim > evento) else "",
            "programada": _quando(t0.get("date_maintenance")),
            "tarefas": grupos, "n_sub": n_sub, "n_feitas": n_feitas,
            "pct": round(100 * n_feitas / n_sub) if n_sub else None, "anexos": lista_anexos}


def _ler(folio: int, usinas: set[int] | None, b, leitor=None) -> tuple[dict, list, set]:
    """(o card, os anexos crus com o link, as usinas da OS). OSDeOutro quando não existe ou não é de usina do cliente."""
    tarefas = [w for w in nota_fracttal.tarefas_da_os(folio, leitor) if str(w.get("wo_folio")) == str(folio)]
    if not tarefas:
        raise OSDeOutro(folio)
    uids = set()
    for w in tarefas:
        uid, _como = b.lig.usina(D._txt(w.get("groups_1_description")), D._txt(w.get("code")))
        uids.add(D._id(uid))
    uids.discard(None)
    if usinas is not None and (not uids or not uids <= usinas):
        raise OSDeOutro(folio)
    subtarefas = nota_fracttal.subtarefas_da_os(folio, leitor)
    anexos = nota_fracttal.anexos_da_os(folio, leitor)
    nomes = sorted(str((b.por_id.get(u) or {}).get("nome") or "") for u in uids)
    return montar(folio, tarefas, subtarefas, anexos, [n for n in nomes if n]), anexos, uids


def _guardado(folio: int, usinas: set[int] | None, b, leitor=None) -> tuple[dict, list]:
    """(o card, os anexos crus), da guarda de `GUARDA_S` ou do Fracttal, conferida a usina de quem pede."""
    agora = time.time()
    with _TRAVA:
        g = _GUARDA.get(folio)
    if g and agora - g[0] < GUARDA_S:
        _t, card, anexos, uids = g
        if usinas is not None and (not uids or not uids <= usinas):
            raise OSDeOutro(folio)
        return card, anexos
    card, anexos, uids = _ler(folio, usinas, b, leitor)
    with _TRAVA:
        for k in [k for k, v in _GUARDA.items() if agora - v[0] >= GUARDA_S]:
            _GUARDA.pop(k, None)
        _GUARDA[folio] = (agora, card, anexos, uids)
    return card, anexos


def ler(folio: int, usinas: set[int] | None, b, leitor=None) -> dict:
    """O card da OS `folio` para quem vê `usinas` (None = a Grid, todas)."""
    return _guardado(folio, usinas, b, leitor)[0]


def anexo(folio: int, i: int, usinas: set[int] | None, b, leitor=None) -> tuple[bytes, str, str]:
    """(o arquivo, o tipo, o nome) do anexo `i` da OS, baixado pelo Nexus: o link assinado não vai ao navegador."""
    card, crus = _guardado(folio, usinas, b, leitor)
    if not (0 <= i < len(crus)):
        raise OSDeOutro(folio)
    import requests
    r = requests.get(str(crus[i].get("value") or ""), timeout=30)
    r.raise_for_status()
    if len(r.content) > ARQUIVO_MAX:
        raise OSDeOutro(folio)
    tipo = r.headers.get("Content-Type", "application/octet-stream").split(";")[0].strip() or "application/octet-stream"
    return r.content, tipo, card["anexos"][i]["nome"]


def limpar() -> None:
    with _TRAVA:
        _GUARDA.clear()
