"""Verificação de OS (Usinas 360° > Verificação de OS, 11/12/2026): a fila em revisão do Fracttal com o que a nota precisa.

A nota A/B/C, as sugestões, as pendências e as mensagens são as regras da página de verificação que a supervisão de campo
já usava, copiadas sem reescrever em `nexus/static/campo-verificacao-os-regras.js` (o navegador avalia). Este módulo só
entrega o dado no formato que aquelas regras leem:

- **A fila: 0 pedido novo.** As tarefas em revisão (status 2) são as que a Aprovação de OS já relê por trás
  (`aprovacao._reler` → `regras_app._FILA_CACHE["linhas"]`, o REST cru). `linha_contrato` troca os nomes do REST pelos do
  contrato da lógica original (o conector MCP), campo a campo, pelo de-para medido em 11/12/2026
  (`nexus/torres/campo/DEPARA_VERIFICACAO_OS.md`). O que o REST não tem é derivado do que tem, como está escrito lá.
- **As subtarefas: tudo** (Levi, 11/12/2026: "Leitura das subtarefas, é importante ler tudo"). Para cada OS da fila, três
  GET (`work_orders_subtasks/?folio=`, `work_orders_attachments?folio=` e `wo_resources?folio=`), pelo `fracttal.ler`
  (só GET, o ritmo e o porteiro da cota da empresa), numa thread declarada de fundo no porteiro. A mais nova primeiro; a
  OS cujas tarefas mudaram (ganhou ou perdeu tarefa, ou mudou o fim) é relida; a que saiu da fila sai daqui.
- **O ritmo** (a cota de 200 pedidos por minuto é da EMPRESA inteira): fora do horário de campo, uma OS a cada
  `PAUSA_FORA_S` (3 GET em 6 s = no máximo 30 por minuto); no horário de campo (seg–sex, 06h–18h de Brasília, quando o App
  e as equipes usam a cota), uma a cada `PAUSA_CAMPO_S`. Recusa do Fracttal (406/429): espera `ESPERA_RECUSA_S` e segue;
  `RECUSAS_POR_VOLTA` seguidas param a volta. A 1ª passada inteira (~2.500 OS em 11/12/2026) fecha numa noite.
- **O card aberto antes da leitura de fundo** lê a OS na hora (`ler_agora`, os mesmos 3 GET), uma vez.
- Em memória e em `dados/campo/verificacao_os.json.gz` (fora do git), gravado a cada `GRAVAR_A_CADA_S` e no fim da volta.
  Guarda as respostas como vieram (o texto dos técnicos não vai ao banco nem ao log): a nota é refeita a cada visita.
- `ligado()` é o do pré-filtro: o servidor lê; o PC (com `NEXUS_CAMPO_AQUECER=0`) não.

Nada é escrito no Fracttal: a decisão da verificação e as pendências ficam no livro do Nexus (`verificacao_os_registro`).
"""
from __future__ import annotations

import gzip
import json
import logging
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from flask import current_app, has_app_context

from . import fracttal, nota_fracttal, regras_app

VERSAO = 1                     # a forma do que se guarda por OS: a OS lida com outra é relida
PAUSA_FORA_S = 6.0
PAUSA_CAMPO_S = 20.0
ESPERA_RECUSA_S = 60
RECUSAS_POR_VOLTA = 5
POR_VOLTA = 800                # OS por volta (a volta seguinte vem com a próxima releitura da fila)
GRAVAR_A_CADA_S = 120
RELER_S = 24 * 3600            # a OS que espera é relida uma vez por dia (a resposta corrigida pelo técnico)
NOME_DO_CAMPO = 60             # a foto é do campo pelos 60 primeiros caracteres (a regra de `prefiltro.fotos_faltando`)
_BRT = timezone(timedelta(hours=-3))

_DET: dict = {}                # {folio: {"v", "chave", "lido_em", "subtarefas", "recursos", "anexos", "por_tarefa"}}
_ESTADO = {"lendo": False, "erro": "", "lidas_na_volta": 0, "volta_em": 0.0}
_TRAVA = threading.Lock()
_LENDO_AGORA: set = set()
# as costuras dos testes (o padrão do pré-filtro): a espera e o relógio
_dormir = time.sleep
_agora = time.time


# ── o de-para REST → contrato (DEPARA_VERIFICACAO_OS.md) ───────────────────────────────────────────────────────────
# (nome no contrato, nome no REST). Os que não estão aqui são derivados em `linha_contrato`.
_MESMO_NOME = ("id_work_order", "wo_folio", "personnel_description", "requested_by", "created_by", "creation_date",
               "note", "task_note", "items_log_description", "code", "priorities_description", "done", "initial_date",
               "final_date", "date_maintenance", "duration", "real_duration", "types_description", "causes_description",
               "detection_method_description", "severiry_description", "trigger_description", "review_date")
_TROCADOS = (("id", "id_work_orders_tasks"), ("items_log_groups_1_description", "groups_1_description"),
             ("items_log_groups_2_description", "groups_2_description"),
             ("items_log_parent_description", "parent_description"),
             ("tasks_types_main_description", "tasks_log_task_type_main"),
             ("tasks_types_description", "tasks_log_types_description"),
             ("tasks_types_2_description", "tasks_log_types_2_description"))


def _falha_preenchida(w: dict) -> bool:
    """O REST não tem o `failure_asset`. Quem preencheu tipo, causa ou método de detecção disse que houve falha (os que
    faltam são cobrados pela regra); o tipo corretiva/religamento a lógica já marca sozinha."""
    return any(w.get(k) not in (None, "", 0) for k in ("id_failure_type", "id_failure_cause", "id_failure_detection_method"))


def linha_contrato(w: dict, det: dict | None = None) -> dict:
    """A tarefa crua do REST com os nomes do contrato da lógica original. `det` (a leitura da OS) dá os anexos e a
    conta do formulário, que o REST da fila não tem."""
    out = {k: w.get(k) for k in _MESMO_NOME}
    for contrato, rest in _TROCADOS:
        out[contrato] = w.get(rest)
    # o REST só tem o título da OS (`description`), o mesmo em todas as tarefas (medido em 29/10/2026)
    out["tasks_description"] = regras_app._txt_tarefa(w)
    out["failure_asset"] = _falha_preenchida(w)
    out["calendar_stop_assets_sec"] = w.get("real_stop_assets_sec") or w.get("stop_assets_sec")
    tid = str(w.get("id_work_orders_tasks") or "")
    if det:
        out["total_attachments"] = det.get("anexos") or 0
        out["total_attachments_task"] = (det.get("por_tarefa") or {}).get(tid, 0)
        subs = [s for s in det.get("subtarefas") or () if str(s.get("id_work_order_task")) == tid]
        out["form_items_total"] = len(subs)
        out["form_items_done"] = sum(1 for s in subs if str(s.get("value") or "").strip())
    else:
        out["total_attachments"] = out["total_attachments_task"] = 0
        out["form_items_total"] = out["form_items_done"] = 0
    return out


def _valor(s: dict):
    """A resposta como a lógica lê. A da foto validada (tipo 9) é um JSON grande; fica só o resultado da validação, que
    é o que o `fmtSubVal` mostra (a imagem não é guardada)."""
    v = s.get("value")
    if str(s.get("id_task_form_item_type")) == "9" and v:
        try:
            j = json.loads(v)
            val = (j or {}).get("validation") or {}
            return json.dumps({"validation": {"result": val.get("result"),
                                              "missing_items": val.get("missing_items") or []}}, ensure_ascii=False)
        except (ValueError, TypeError, AttributeError):
            return "{}"
    return v


def _fotos_do_campo(campo: str, tarefa: str, fotos: list[tuple[str, str]]) -> int:
    chave = regras_app._norm(campo)[:NOME_DO_CAMPO]
    return sum(1 for t, d in fotos if t == tarefa and chave and regras_app._norm(d)[:NOME_DO_CAMPO] == chave)


def _chave(tarefas: list[dict]) -> str:
    """O que, mudando, pede nova leitura: as tarefas da OS e o fim de cada uma (a devolvida volta com outro fim)."""
    return ",".join(sorted(f"{w.get('id_work_orders_tasks')}@{w.get('final_date') or ''}" for w in tarefas))


def ler_os(tarefas: list[dict], ler=None) -> dict:
    """Os 3 GET de uma OS e o que fica guardado dela: as subtarefas das tarefas em revisão (com as fotos de cada campo
    contadas pelo nome), os recursos e os anexos (o total, como o `total_attachments` do conector, e por tarefa)."""
    ler = ler or fracttal.ler
    folio = str(tarefas[0].get("wo_folio") or "")
    ids = {str(w.get("id_work_orders_tasks")) for w in tarefas}
    anexos = nota_fracttal.anexos_da_os(folio, ler)
    subs = nota_fracttal.subtarefas_da_os(folio, ler)
    recursos = nota_fracttal._paginas(f"wo_resources?folio={quote(folio)}", ler)
    fotos = [(str(a.get("id_work_order_task") or ""), nota_fracttal.descricao_da_foto(a.get("description"))[0])
             for a in anexos]
    por_tarefa: dict = {}
    for t, _d in fotos:
        if t:
            por_tarefa[t] = por_tarefa.get(t, 0) + 1
    subtarefas = [{"id_work_order_task": s.get("id_work_order_task"), "order_number": s.get("order_number"),
                   "description": s.get("description"), "value": _valor(s),
                   "id_task_form_item_type": s.get("id_task_form_item_type"), "is_required": s.get("is_required"),
                   "unit_description": s.get("unit_description"), "units_code": s.get("units_code"),
                   "group": s.get("group"),
                   "num_attachments": _fotos_do_campo(str(s.get("description") or ""),
                                                      str(s.get("id_work_order_task") or ""), fotos)}
                  for s in subs if str(s.get("id_work_order_task")) in ids]
    rec = [{"id_work_orders_tasks": r.get("id_work_orders_tasks"), "description": r.get("description"),
            "type_description": r.get("type_description"), "qty": r.get("qty")}
           for r in recursos if str(r.get("id_work_orders_tasks")) in ids]
    return {"v": VERSAO, "chave": _chave(tarefas), "lido_em": _agora(), "subtarefas": subtarefas, "recursos": rec,
            "anexos": len(anexos), "por_tarefa": por_tarefa}


# ── a cópia em disco ───────────────────────────────────────────────────────────────────────────────────────────────
def _arquivo() -> Path | None:
    if not has_app_context():
        return None
    from ..cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(current_app.config) / "campo" / "verificacao_os.json.gz"
    except RuntimeError:
        return None


def _gravar() -> None:
    arq = _arquivo()
    if arq is None:
        return
    try:
        arq.parent.mkdir(parents=True, exist_ok=True)
        tmp = arq.with_name(arq.name + ".tmp")
        with _TRAVA:
            texto = json.dumps({"v": VERSAO, "os": _DET}, ensure_ascii=False)
        with open(tmp, "wb") as f:
            f.write(gzip.compress(texto.encode("utf-8"), compresslevel=6))
        os.replace(tmp, arq)
    except OSError as e:
        logging.warning("verificação de OS: não gravei a cópia em disco (%s)", e)


def carregar_do_disco(app) -> bool:
    with app.app_context():
        arq = _arquivo()
    if arq is None or not arq.exists() or _DET:
        return False
    try:
        with gzip.open(arq, "rt", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError, EOFError) as e:
        logging.warning("verificação de OS: cópia em disco ilegível (%s)", e)
        return False
    with _TRAVA:
        if not _DET:
            _DET.update({k: v for k, v in (d.get("os") or {}).items() if (v or {}).get("v") == VERSAO})
    return True


# ── a leitura de fundo ─────────────────────────────────────────────────────────────────────────────────────────────
def horario_de_campo(agora: float | None = None) -> bool:
    """Seg–sex, 06h–18h de Brasília: a cota do Fracttal é das equipes (só leitura pequena)."""
    b = datetime.fromtimestamp(_agora() if agora is None else agora, _BRT)
    return b.weekday() < 5 and 6 <= b.hour < 18


def _pausa() -> float:
    return PAUSA_CAMPO_S if horario_de_campo() else PAUSA_FORA_S


def por_os(linhas) -> dict[str, list[dict]]:
    """As tarefas cruas da fila agrupadas pelo folio (o número que todo mundo fala)."""
    g: dict = {}
    for w in linhas or ():
        f = str(w.get("wo_folio") or "").strip()
        if f:
            g.setdefault(f, []).append(w)
    return g


def _devidas(grupos: dict) -> list[tuple[str, list[dict]]]:
    agora = _agora()
    novas, relidas = [], []
    for f, ts in grupos.items():
        d = _DET.get(f)
        if d is None or d.get("v") != VERSAO or d.get("chave") != _chave(ts):
            novas.append((f, ts))
        elif agora - float(d.get("lido_em") or 0) >= RELER_S:
            relidas.append((f, ts))
    # a mais nova na revisão primeiro (quem acabou de chegar é quem o supervisor vai abrir)
    novas.sort(key=lambda c: max(str(w.get("review_date") or w.get("final_date") or "") for w in c[1]), reverse=True)
    relidas.sort(key=lambda c: float(_DET[c[0]].get("lido_em") or 0))
    return novas + relidas


def ler_volta(app, linhas) -> int:
    """Uma volta: as OS sem leitura (ou que mudaram, ou de versão velha) e as do dia anterior, até `POR_VOLTA`. A fila
    vazia é soluço do Fracttal: não apaga nada. Quantas OS foram lidas."""
    grupos = por_os(linhas)
    if not grupos:
        return 0
    with _TRAVA:
        for f in [k for k in _DET if k not in grupos]:
            _DET.pop(f, None)
    lidas, recusas, gravou = 0, 0, time.monotonic()
    with app.app_context():
        for f, ts in _devidas(grupos)[:POR_VOLTA]:
            try:
                d = ler_os(ts)
            except fracttal.Recusado as e:
                recusas += 1
                if recusas >= RECUSAS_POR_VOLTA:
                    _ESTADO["erro"] = str(e)[:160]
                    break
                _dormir(ESPERA_RECUSA_S)
                continue
            except Exception as e:      # noqa: BLE001 — Fracttal fora, resposta estranha: fica para a próxima volta
                logging.warning("verificação de OS: a OS %s não foi lida (%s)", f, type(e).__name__)
                _dormir(_pausa())
                continue
            with _TRAVA:
                _DET[f] = d
            lidas, recusas = lidas + 1, 0
            _ESTADO["lidas_na_volta"] = lidas
            if time.monotonic() - gravou >= GRAVAR_A_CADA_S:
                _gravar()
                gravou = time.monotonic()
            _dormir(_pausa())
        else:
            _ESTADO["erro"] = ""
        _gravar()
    return lidas


def _volta(app) -> None:
    from ..casca import subida
    subida.esperar_calma()
    try:
        carregar_do_disco(app)
        ler_volta(app, list(regras_app._FILA_CACHE.get("linhas") or []))
    except Exception:      # noqa: BLE001
        logging.exception("verificação de OS: a volta de fundo falhou")
    finally:
        _ESTADO.update(lendo=False, volta_em=_agora())


def pedir_leitura(app) -> None:
    """Uma volta por trás, se não há outra andando e a máquina lê (`prefiltro_fundo.ligado`). Chamada depois de cada
    releitura da fila da Aprovação. Nos testes não roda sozinha (o teste chama `ler_volta`)."""
    from . import prefiltro_fundo
    if not prefiltro_fundo.ligado(app.config) or app.config.get("TESTING"):
        return
    with _TRAVA:
        if _ESTADO["lendo"]:
            return
        _ESTADO["lendo"] = True
    from ..casca import fracttal_conta
    threading.Thread(target=fracttal_conta.de_fundo("fundo:nexus-verificacao-os", lambda: _volta(app)), daemon=True,
                     name="nexus-verificacao-os").start()


def ler_agora(folio: str) -> dict | None:
    """O card aberto de uma OS que a volta de fundo ainda não leu (ou o Reler do card): os 3 GET na hora, uma vez por
    OS de cada vez. None = a OS não está na fila em revisão."""
    folio = str(folio or "").strip()
    ts = por_os(regras_app._FILA_CACHE.get("linhas") or []).get(folio)
    if not ts:
        return None
    with _TRAVA:
        if folio in _LENDO_AGORA:
            return _DET.get(folio)
        _LENDO_AGORA.add(folio)
    try:
        d = ler_os(ts)
        with _TRAVA:
            _DET[folio] = d
        return d
    finally:
        with _TRAVA:
            _LENDO_AGORA.discard(folio)


def detalhe(folio) -> dict | None:
    return _DET.get(str(folio or "").strip())


def estado(total_os: int) -> dict:
    lidas = sum(1 for d in _DET.values() if d.get("v") == VERSAO)
    return {"lendo": _ESTADO["lendo"], "erro": _ESTADO["erro"], "lidas": lidas, "total": total_os,
            "horario_de_campo": horario_de_campo()}


def limpar() -> None:
    with _TRAVA:
        _DET.clear()
        _LENDO_AGORA.clear()
    _ESTADO.update(lendo=False, erro="", lidas_na_volta=0, volta_em=0.0)


# ── o que a tela recebe ────────────────────────────────────────────────────────────────────────────────────────────
_ESPACOS = re.compile(r"\s+")


def _n(s) -> str:
    return regras_app._norm(_ESPACOS.sub(" ", str(s or "")).strip())


def recorte(linhas, por_nome: dict, responsavel: str = "", gestor: str = "") -> dict:
    """As OS da fila no filtro da tela (Levi, 11/12/2026: "Vai ser filtrada por responsável [...] Gestor de contrato"), já
    no formato do contrato, com a leitura de cada uma. `por_nome` é o `visao.usinas_do_fracttal().dados["por_nome"]`
    (o nome do Fracttal normalizado → a usina do cadastro, o Responsável UFV e o Gestor de contrato). "" = todos.
    Devolve {"linhas", "usinas": {nome do Fracttal: a usina}, "detalhes": {folio: leitura}, "responsaveis", "gestores",
    "total_os"}."""
    grupos = por_os(linhas)
    usinas, resp, gest = {}, set(), set()
    for ts in grupos.values():
        g = str(ts[0].get("groups_1_description") or "").strip()
        if g in usinas:
            continue
        cad = por_nome.get(regras_app._norm(g)) or {}
        usinas[g] = {"nome": cad.get("usina") or g or "?", "cluster": str(ts[0].get("groups_2_description") or "?"),
                     "cliente": cad.get("cliente") or "", "usina_id": cad.get("usina_id"),
                     "responsavel": cad.get("responsavel") or "", "gestor": cad.get("gestor") or ""}
        if cad.get("responsavel"):
            resp.add(cad["responsavel"])
        if cad.get("gestor"):
            gest.add(cad["gestor"])
    rn, gn = _n(responsavel), _n(gestor)
    sai, detalhes = [], {}
    for f, ts in grupos.items():
        u = usinas.get(str(ts[0].get("groups_1_description") or "").strip()) or {}
        if rn and _n(u.get("responsavel")) != rn:
            continue
        if gn and _n(u.get("gestor")) != gn:
            continue
        d = _DET.get(f) if (_DET.get(f) or {}).get("v") == VERSAO else None
        sai += [linha_contrato(w, d) for w in ts]
        if d:
            detalhes[f] = {"subtarefas": d["subtarefas"], "recursos": d["recursos"], "lido_em": d["lido_em"]}
    return {"linhas": sai, "usinas": usinas, "detalhes": detalhes, "responsaveis": sorted(resp),
            "gestores": sorted(gest), "total_os": len(grupos)}
