"""A OS inteira para o cliente, só leitura, no card do OS Creator (16/12/2026).

Levi, 16/12/2026, no Modo cliente da Athon: "ao clicar na OS deveria aparecer o card da OS, de acordo com o OS Creator. Aí
na parte do histórico, quando a pessoa clica no número da OS, aparece tudo o card, todas as informações, as subtarefas, os
horários, as etiquetas, os responsáveis, quem criou, os anexos". O cartão de 08/11/2026 (`os_do_cliente.py`) lia só o
retrato do banco (`fato_tarefa_os`), que não tem subtarefa, etiqueta, pessoa nem anexo, e não tem a OS concluída e
conferida (16 das 31 rondas da Athon em dezembro). A regra de 08/11 ("quem fez, horas e comentário interno não vão")
mudou com este pedido: o cliente vê o card inteiro, sem as ações.

No mesmo dia, com o exemplo do card do OS Creator na mão (`card-os-exemplo.html`, o guia técnico do card): "Esse é o
estilo [...] não coloca esses botões de baixo. Fluxo, enviar para verificação, concluir, cancelar e abrir chamado. Pode
tirar. E fazer OS também em cima, tira [...] Só quero fechar, a PDF e qual foi a solicitação caso tenha". O card daqui é
aquele, com as mesmas regras de conta (o "Feito", a situação da tarefa pela execução, a duração "1d 16h 20m", o status na
cor do Fracttal), e sem nenhum botão que muda a OS: ficam o Fechar, o PDF e o número da solicitação.

**De onde vem.** O card do OS Creator lê pelo RPC com o login do Fracttal de quem olha, que o cliente não tem. Aqui é o
REST, com a credencial do Nexus (`campo.fracttal.ler`: só GET, no ritmo e no porteiro da cota da empresa, 200 por
minuto dividida com o App), as mesmas três leituras da Verificação de OS (`nota_fracttal`):
  1. `work_orders?wo_folio=` (as tarefas: título, tipo, status, datas, pessoas, etiquetas, notas, ativos);
  2. `work_orders_subtasks/?folio=` (as respostas do checklist);
  3. `work_orders_attachments?folio=` (os anexos, com o link já assinado que vale 24 h).
A 2 e a 3 só saem DEPOIS de conferir que a OS é de usina do cliente (a usina de cada tarefa pelo Ligador do cadastro,
`groups_1_description` + código do ativo, o mesmo do `fato_tarefa_os`): OS de outro cliente custa um pedido e devolve
None. A leitura fica `GUARDA_S` na memória por nº (o cliente que abre e volta não gasta a cota de novo). A solicitação
que gerou a OS vem da leitura das solicitações que o Nexus já faz por trás (`comando.solicitacoes_fracttal`), sem
pedido a mais; a que ele ainda não leu fica sem o número, nunca com um inventado.

**O que não vira texto.** O link do anexo NÃO vai ao navegador (como o PDF da PT, `pt_fracttal`): a imagem passa pelo
Nexus (`anexo`). A localização (o GPS da subtarefa do tipo Localização e o "GPS lat,lon" que o App grava na descrição
da foto) não aparece: lat/long nunca vira texto na tela nem no PDF.

**O PDF** é o do OS Creator (`os_web/os_pdf.py`, o mesmo que o Fracttal junta para imprimir), montado com o que o card
leu, sem a seção dos Recursos (traz custo, que o cliente não vê).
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
PDF_PRAZO_FOTOS_S = 60          # as fotos do PDF baixam até aqui; a que passar sai no PDF como "não veio"
BRT = timezone(timedelta(hours=-3))
# o status da OS e a cor dele, os do card do OS Creator (`STATUS` do guia técnico)
STATUS_OS = {1: ("Em Processo", "#F5A623"), 2: ("Em Verificação", "#4A9EF5"), 3: ("Concluída", "#48D07A"),
             4: ("Cancelada", "#F5766B")}
# a situação da tarefa pela execução, como o card (`situacao`): o código do Fracttal manda; sem ele, as datas
SITUACAO = {"finalizada": ("Finalizada", "ok"), "em_progresso": ("Iniciada", "and"), "pausada": ("Pausada", "and"),
            "nao_iniciada": ("Não iniciada", "nao")}
# o tipo da subtarefa (`id_task_form_item_type`, o de-para medido em 11/12/2026, DEPARA_VERIFICACAO_OS.md)
TIPO_SUBTAREFA = {1: "Texto", 2: "Sim/Não", 3: "Número", 4: "Verificação", 6: "Localização", 7: "Lista", 9: "Foto"}
_VERIFICACAO = {"1": "Aprovado", "2": "Alerta", "3": "Falha"}
# a criticidade vem do REST em inglês (16/12/2026, a OS 19483 no ar mostrava "VERY_HIGH"): o mesmo de-para da Engenharia
# (`torres/engenharia.PRIORIDADE_FRACTTAL`); a que vier fora dele segue como veio
CRITICIDADE = {"VERY_HIGH": "Muito alta", "HIGH": "Alta", "MEDIUM": "Média", "LOW": "Baixa", "VERY_LOW": "Muito baixa"}
_IMAGEM = re.compile(r"\.(jpe?g|png|gif|webp|bmp|heic)(\?|$)", re.I)
_COR = re.compile(r"^#[0-9a-fA-F]{6}$")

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


def _data_hora(d: datetime | None) -> str:
    return d.strftime("%d/%m/%Y %H:%M") if d else "—"


def _utc(d: datetime | None) -> str:
    """A data como o PDF do OS Creator a recebe: ISO em UTC, sem fuso."""
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") if d else ""


def duracao(segundos) -> str:
    """'1d 16h 20m', '2h 5m', '12m' (o `duracao` do card); '' sem tempo."""
    try:
        s = int(float(segundos))
    except (TypeError, ValueError):
        return ""
    if s <= 0:
        return ""
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    return " ".join(p for p in (f"{d}d" if d else "", f"{h}h" if (h or d) else "", f"{m}m") if p)


def iniciais(nome: str) -> str:
    p = str(nome or "").split()
    if not p:
        return "?"
    return ((p[0][:1]) + (p[-1][:1] if len(p) > 1 else "")).upper()


def _nome(v) -> str:
    return " ".join(str(v or "").split())


def _ativo(w: dict) -> str:
    """O ativo da tarefa sem o código entre chaves e sem o endereço da usina no fim (`foto_ativos.sem_endereco`)."""
    from ..dados.foto_ativos import sem_endereco
    bruto = str(w.get("items_log_description") or w.get("items_description") or "").split("{")[0].strip()
    return (sem_endereco(bruto)[0] or "").strip() or _nome(w.get("code"))


def _titulo_tarefa(w: dict) -> str:
    from .regras_app import _txt_tarefa
    return _nome(_txt_tarefa(w))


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
        return "Localização registrada"
    if tipo == 2:
        return "Sim" if v.lower() in ("true", "1", "sim") else "Não" if v.lower() in ("false", "0", "nao", "não") else v
    if tipo == 4:
        return _VERIFICACAO.get(v[:1], v)
    if tipo == 9:
        return "Foto enviada"
    return v


def _etiquetas(tarefas: list) -> list[dict]:
    """[{nome, cor}]; a cor só quando é um hexadecimal de verdade (vai para o style)."""
    out, vistos = [], set()
    for w in tarefas:
        for e in w.get("labels") or ():
            nome = _nome((e.get("description") or e.get("name")) if isinstance(e, dict) else e)
            cor = str(e.get("color") or "").strip() if isinstance(e, dict) else ""
            if nome and nome not in vistos:
                vistos.add(nome)
                out.append({"nome": nome, "cor": cor if _COR.match(cor) else ""})
    return out


def _chave_foto(texto) -> str:
    """A foto é da subtarefa pelos primeiros caracteres do nome (a regra da Verificação de OS, `_fotos_do_campo`)."""
    from .regras_app import _norm
    from .verificacao_os import NOME_DO_CAMPO
    return _norm(texto)[:NOME_DO_CAMPO]


def _situacao(w: dict, ini, fim) -> tuple[str, str]:
    from ..dados.fato_tarefa_os import ESTADO_TAREFA as CODIGO_ESTADO
    from ..texto import sem_acento
    est = CODIGO_ESTADO.get(sem_acento(w.get("task_status")).upper())
    if est in SITUACAO:
        return SITUACAO[est]
    return ("Finalizada", "ok") if fim else ("Iniciada", "and") if ini else ("Não iniciada", "nao")


def _conta(subs: list) -> dict:
    total = len(subs)
    feitas = sum(1 for s in subs if s["feita"])
    pct = round(100 * feitas / total) if total else None
    classe = "vazia" if not total else "cheia" if feitas == total else "zerada" if not feitas else "parcial"
    return {"total": total, "feitas": feitas, "pct": pct, "classe": classe}


# os anexos que o App grava em nome de uma pessoa: a capa da ronda (traz a nota de quem fez), a APR e a PT (a assinatura)
_PESSOAIS = ("ronda ", "apr os ", "permissao de trabalho ")


def anexo_pessoal(descricao) -> bool:
    """O anexo avalia ou é assinado por uma pessoa? O técnico vê o card das OS da usina, também as de colega: para ele estes
    não saem (25/12/2026); a APR e a PT dele estão na tela APR e PT."""
    from ..texto import sem_acento
    return sem_acento(descricao).startswith(_PESSOAIS)


# a nota de quem fez a ronda, como o App a escreve no texto da OS: "Ronda <dia> · <usina> · qualidade 95% · duração real..."
_NOTA_NO_TEXTO = re.compile(r"\s*·\s*qualidade\s+[^\s%]{1,8}\s*%", re.I)


def sem_a_nota(texto) -> str:
    """O texto da OS sem a nota da ronda; o resto fica (conferência em produção, 25/12/2026: a capa já não saía, mas a
    resposta da subtarefa trazia a nota do colega)."""
    return _NOTA_NO_TEXTO.sub("", str(texto or ""))


def montar(folio: int, tarefas: list, subtarefas: list, anexos: list, nomes_usina: list[str],
           solicitacao: str = "", esconder=None) -> dict:
    """O card a partir das três leituras cruas do REST (função pura: os testes conferem nela). `esconder(descrição)`: o
    anexo que não sai para quem pede; os outros guardam o número que têm na OS. Com ele, os textos também saem sem a nota
    da ronda (`sem_a_nota`)."""
    from ..dados.fato_tarefa_os import ESTADO_TAREFA as CODIGO_ESTADO
    from ..texto import sem_acento
    texto = sem_a_nota if esconder else lambda v: str(v or "")
    ordem = sorted(tarefas, key=lambda x: D._int(x.get("id_work_orders_tasks")) or 0)
    t0 = ordem[0]
    st = D._int(t0.get("id_status_work_order"))
    status, cor = STATUS_OS.get(st, ("—", "#8A93A8"))
    inicios = [d for d in (_quando(w.get("initial_date")) for w in ordem) if d]
    fins = [d for d in (_quando(w.get("final_date")) for w in ordem) if d]
    todas_feitas = all(CODIGO_ESTADO.get(sem_acento(w.get("task_status")).upper()) == "finalizada" for w in ordem)
    evento = min(inicios, default=None)
    fim = max(fins, default=None) if (todas_feitas or st in (2, 3)) else None

    subs_de: dict = {}
    for s in sorted(subtarefas, key=lambda x: D._int(x.get("order_number")) or 0):
        subs_de.setdefault(str(s.get("id_work_order_task")), []).append(s)
    # cada anexo: da subtarefa (o nome dele é o da subtarefa, na mesma tarefa) ou da OS
    chaves_sub = {(tid, _chave_foto(s.get("description"))) for tid, ss in subs_de.items() for s in ss
                  if _chave_foto(s.get("description"))}
    lista_anexos = []
    for i, a in enumerate(anexos):
        if esconder and esconder(a.get("description")):
            continue
        desc, _gps = nota_fracttal.descricao_da_foto(a.get("description"))
        valor = str(a.get("value") or "")
        tid = str(a.get("id_work_order_task") or "")
        lista_anexos.append({"i": i, "nome": desc or "Anexo", "imagem": bool(_IMAGEM.search(valor.split("?")[0] + "?")),
                             "tarefa": tid, "da_sub": (tid, _chave_foto(desc)) in chaves_sub})

    grupos = []
    for n, w in enumerate(ordem, 1):
        tid = str(w.get("id_work_orders_tasks") or "")
        ini = _quando(w.get("initial_date"))
        est = CODIGO_ESTADO.get(sem_acento(w.get("task_status")).upper())
        fi = _quando(w.get("final_date")) if est == "finalizada" else None
        situacao, sit = _situacao(w, ini, fi)
        subs = []
        for s in subs_de.get(tid, []):
            pergunta = _nome(s.get("description"))
            if not pergunta:
                continue
            fotos = [a["i"] for a in lista_anexos
                     if a["da_sub"] and a["tarefa"] == tid and _chave_foto(a["nome"]) == _chave_foto(pergunta)]
            resposta = texto(_resposta(s))
            subs.append({"descricao": pergunta, "tipo": TIPO_SUBTAREFA.get(D._int(s.get("id_task_form_item_type")), "Outro"),
                         "resposta": resposta, "feita": bool(resposta or fotos), "fotos": fotos})
        prog = _quando(w.get("date_maintenance"))
        execucao = (f"{ini:%d/%m %H:%M} → " + (f"{fi:%d/%m %H:%M}" if fi else "em aberto")) if ini else "sem registro"
        c = _conta(subs)
        grupos.append({"n": n, "id": tid, "titulo": _titulo_tarefa(w) or _ativo(w) or f"Tarefa {n}", "ativo": _ativo(w),
                       "codigo": _nome(w.get("code")), "situacao": situacao, "sit": sit,
                       "tipo": _nome(w.get("tasks_log_task_type_main")), "programada": f"{prog:%d/%m}" if prog else "—",
                       "execucao": execucao, "tecnico": _nome(w.get("personnel_description")),
                       "tempo": duracao(w.get("real_duration")), "nota": texto(w.get("task_note")).strip(),
                       "subtarefas": subs, "conta": c, "anexos": sum(1 for a in lista_anexos if a["tarefa"] == tid),
                       "inicio": ini, "fim": fi, "prog_dt": prog})

    def _unicos(campo) -> list[str]:
        out = []
        for w in ordem:
            v = campo(w)
            if v and v not in out:
                out.append(v)
        return out

    todas = [s for g in grupos for s in g["subtarefas"]]
    criada = _quando(t0.get("creation_date"))
    dur = duracao((fim - evento).total_seconds()) if (evento and fim and fim > evento) else ""
    cancelamento = _nome(t0.get("work_orders_status_custom_description")) if st == 4 else ""
    return {"os": folio, "wid": D._int(t0.get("id_work_order")), "status_id": st, "status": status, "status_cor": cor,
            "tipo": " · ".join(_unicos(lambda w: _nome(w.get("tasks_log_task_type_main")))) or "OS",
            "solicitacao": str(solicitacao or "").strip(),
            "usinas": nomes_usina, "ativos": _unicos(_ativo), "codigo": " · ".join(_unicos(lambda w: _nome(w.get("code")))),
            "feito": _conta(todas), "evento": _data_hora(evento), "fim": _data_hora(fim),
            "atribuidos": [{"nome": p, "iniciais": iniciais(p)} for p in _unicos(lambda w: _nome(w.get("personnel_description")))],
            "criado_por": _nome(t0.get("created_by")),
            "duracao": dur, "duracao_ajuda": ("OS ainda sem data de fim" if not fim else "do evento ao fim" if dur
                                              else "datas sem intervalo válido"),
            "criada_data": f"{criada:%d/%m/%Y}" if criada else "—",
            "criada_hora": f"às {criada:%H:%M}" if criada else "sem a data no Fracttal",
            "etiquetas": _etiquetas(ordem), "titulo": _nome(t0.get("description")) or grupos[0]["titulo"],
            "notas": texto(t0.get("note")).strip(),
            "tarefas": grupos, "varias": len(grupos) > 1, "anexos": lista_anexos,
            "n_anexos_sub": sum(1 for a in lista_anexos if a["da_sub"]),
            "n_anexos_os": sum(1 for a in lista_anexos if not a["da_sub"]),
            "registro": [("Tipo de tarefa", " · ".join(_unicos(lambda w: _nome(w.get("tasks_log_task_type_main")))) or "—"),
                         ("Classificação", " · ".join(_unicos(lambda w: _nome(w.get("tasks_log_types_description")))) or "—"),
                         ("Criticidade", " · ".join(_unicos(lambda w: CRITICIDADE.get(_nome(w.get("priorities_description")).upper(),
                                                                            _nome(w.get("priorities_description"))))) or "—")],
            "cancelamento": cancelamento,
            "_evento_dt": evento, "_fim_dt": fim}


def _solicitacao(wid) -> str:
    """O nº da solicitação que gerou a OS, da leitura das solicitações que o Nexus já faz; '' sem ela."""
    try:
        from flask import current_app
        from ..comando import solicitacoes_fracttal as SF
        return SF.codigo_da_os(wid, current_app._get_current_object())
    except Exception:           # noqa: BLE001 — sem a leitura, o card sai sem o número
        return ""


def _ler(folio: int, usinas: set[int] | None, b, leitor=None) -> dict:
    """As leituras cruas da OS e as usinas dela. OSDeOutro quando não existe ou não é de usina do cliente."""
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
    return {"tarefas": tarefas, "subtarefas": subtarefas, "anexos": anexos, "uids": uids, "nomes": [n for n in nomes if n]}


def _guardado(folio: int, usinas: set[int] | None, b, leitor=None) -> dict:
    """As leituras cruas, da guarda de `GUARDA_S` ou do Fracttal, conferida a usina de quem pede."""
    agora = time.time()
    with _TRAVA:
        g = _GUARDA.get(folio)
    if g and agora - g[0] < GUARDA_S:
        cru = g[1]
        if usinas is not None and (not cru["uids"] or not cru["uids"] <= usinas):
            raise OSDeOutro(folio)
        return cru
    cru = _ler(folio, usinas, b, leitor)
    with _TRAVA:
        for k in [k for k, v in _GUARDA.items() if agora - v[0] >= GUARDA_S]:
            _GUARDA.pop(k, None)
        _GUARDA[folio] = (agora, cru)
    return cru


def _card(folio: int, cru: dict, esconder=None) -> dict:
    wid = D._int(cru["tarefas"][0].get("id_work_order"))
    return montar(folio, cru["tarefas"], cru["subtarefas"], cru["anexos"], cru["nomes"], _solicitacao(wid),
                  esconder)


def ler(folio: int, usinas: set[int] | None, b, leitor=None, esconder=None) -> dict:
    """O card da OS `folio` para quem vê `usinas` (None = a Grid, todas)."""
    return _card(folio, _guardado(folio, usinas, b, leitor), esconder)


def _baixar(url: str) -> bytes:
    import requests
    r = requests.get(str(url or ""), timeout=30)
    r.raise_for_status()
    if len(r.content) > ARQUIVO_MAX:
        raise ValueError("arquivo grande demais")
    return r.content


_EXTENSAO = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heic": ".heic",
             "application/pdf": ".pdf", "video/mp4": ".mp4", "video/webm": ".webm", "video/3gpp": ".3gp",
             "video/quicktime": ".mov"}


def anexo(folio: int, i: int, usinas: set[int] | None, b, leitor=None, esconder=None) -> tuple[bytes, str, str]:
    """(o arquivo, o tipo, o nome) do anexo `i` da OS, baixado pelo Nexus: o link assinado não vai ao navegador. O tipo e a
    extensão saem dos primeiros bytes: o armazenamento do Fracttal diz `binary/octet-stream` para tudo, e a foto baixava
    sem extensão em vez de abrir (OS 22051, 25/12/2026)."""
    from ..sso.esquema import tipo_do_arquivo
    cru = _guardado(folio, usinas, b, leitor)
    if not (0 <= i < len(cru["anexos"])) or (esconder and esconder(cru["anexos"][i].get("description"))):
        raise OSDeOutro(folio)
    import requests
    r = requests.get(str(cru["anexos"][i].get("value") or ""), timeout=30)
    r.raise_for_status()
    if len(r.content) > ARQUIVO_MAX:
        raise OSDeOutro(folio)
    tipo = (tipo_do_arquivo(r.content[:32]) or r.headers.get("Content-Type", "").split(";")[0].strip()
            or "application/octet-stream")
    desc, _gps = nota_fracttal.descricao_da_foto(cru["anexos"][i].get("description"))
    nome, ext = (desc or "Anexo")[:75], _EXTENSAO.get(tipo, "")
    return r.content, tipo, nome if nome.lower().endswith((ext, ".jpeg") if ext == ".jpg" else ext) else nome + ext


def modelo_pdf(card: dict, cru: dict) -> tuple[dict, list, list]:
    """(o `d` do card do OS Creator, os anexos das subtarefas, os anexos da OS), no formato que o `os_pdf.modelo` lê."""
    tarefas, subtarefas = [], []
    for g in card["tarefas"]:
        tarefas.append({"id": g["id"], "titulo": g["titulo"], "ativo": g["ativo"], "tipo": g["tipo"],
                        "programada": _utc(g["prog_dt"]), "inicio": _utc(g["inicio"]), "fim": _utc(g["fim"]),
                        "nota": g["nota"]})
        subtarefas += [{"id_tarefa": g["id"], "descricao": s["descricao"], "tipo": s["tipo"], "resposta": s["resposta"],
                        "feito": s["feita"]} for s in g["subtarefas"]]
    d = {"folio": str(card["os"]), "descricao": card["titulo"], "status_id": card["status_id"],
         "ativo": " · ".join(card["ativos"]), "code": card["codigo"], "tipo": card["registro"][0][1],
         "classif": card["registro"][1][1], "criticidade": card["registro"][2][1],
         "responsavel": ", ".join(p["nome"] for p in card["atribuidos"]), "criado_por": card["criado_por"],
         "event_date": _utc(card["_evento_dt"]), "data_fim": _utc(card["_fim_dt"]), "solicitacao": card["solicitacao"],
         "os_pai": "", "etiquetas": [{"nome": e["nome"]} for e in card["etiquetas"]], "tarefas": tarefas,
         "subtarefas": subtarefas, "notas": card["notas"], "cancel_motivo": card["cancelamento"]}
    sub_de = {}
    for g in card["tarefas"]:
        for s in g["subtarefas"]:
            for i in s["fotos"]:
                sub_de[i] = s["descricao"]
    a_sub, a_os = [], []
    for a in card["anexos"]:
        link = str(cru["anexos"][a["i"]].get("value") or "")
        if a["da_sub"]:
            a_sub.append({"nome": a["nome"], "descricao": a["nome"], "subtarefa": sub_de.get(a["i"], ""), "url": link,
                          "value": link, "is_image": a["imagem"]})
        else:
            a_os.append({"nome": f'{a["nome"]} #{a["i"] + 1}', "url": link, "value": link, "is_image": a["imagem"],
                         "user": ""})
    return d, a_sub, a_os


def pdf(folio: int, usinas: set[int] | None, b, leitor=None, baixar=None, esconder=None) -> tuple[bytes, str]:
    """(o PDF, o nome do arquivo): o PDF do OS Creator, sem os Recursos (custo)."""
    import os
    from concurrent.futures import ThreadPoolExecutor
    from ..torres.oscreator import ponte
    os_pdf = ponte.modulo_do_clone("os_web.os_pdf")
    cru = _guardado(folio, usinas, b, leitor)
    card = _card(folio, cru, esconder)
    d, a_sub, a_os = modelo_pdf(card, cru)
    m = os_pdf.modelo(d, anexos_sub=a_sub, anexos_os=a_os, local=("", ", ".join(card["usinas"]), ""))
    m["recursos"] = False                   # a seção sai inteira (`os_pdf._gerar`): o recurso traz custo
    baixar = baixar or _baixar
    inicio = time.monotonic()

    def _foto(f):
        if time.monotonic() - inicio > PDF_PRAZO_FOTOS_S:
            return None
        try:
            return os_pdf.reduzir(baixar(f["item"]["url"]))
        except Exception:                   # noqa: BLE001 — a que não vem sai no PDF dizendo isso
            return None
    with ThreadPoolExecutor(max_workers=6) as ex:
        fotos = list(ex.map(_foto, m["fotos"]))
    logo = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(os_pdf.__file__))), "assets", "grid-logo.png")
    dados = os_pdf.gerar(m, fotos=fotos, gerado_em=datetime.now(BRT).strftime("%d/%m/%Y %H:%M"),
                         logo=logo if os.path.exists(logo) else None)
    return dados, f"OS {folio}.pdf"


def do_banco(o: dict) -> dict:
    """O card com o retrato do banco (`os_do_cliente`), quando o Fracttal não respondeu: o MESMO desenho do card (o Levi,
    16/12/2026, vendo a página antiga: "essa tela ridícula aqui de feia"), só com o que o retrato tem (a usina, os
    ativos, a situação de cada um, a abertura, a programação e a conclusão). Subtarefas, pessoas, notas e anexos não
    estão no banco e não se inventam: o card diz que não carregaram, e o PDF (que precisa deles) não aparece."""
    rot, cor = STATUS_OS.get(o.get("status_id") or 1, STATUS_OS[1])
    dia = lambda d, f="%d/%m/%Y": d.strftime(f) if d else "—"      # noqa: E731
    tarefas = []
    for n, a in enumerate(o.get("ativos") or [], 1):
        sit, cls = SITUACAO.get(a.get("estado") or "", SITUACAO["nao_iniciada"])
        tarefas.append({"n": n, "ativo": a["ativo"], "situacao": sit, "sit": cls, "programada": dia(a.get("programada"), "%d/%m"),
                        "fim": dia(a.get("fim"), "%d/%m") if a.get("fim") else ""})
    feito = _conta([{"feita": t["sit"] == "ok"} for t in tarefas])
    return {"resumo": True, "os": o["os"], "tipo": (o.get("tipo") or "OS").replace("_", " "), "status": rot, "status_cor": cor,
            "usinas": [o["usina"]] if o.get("usina") else [], "ativos": [t["ativo"] for t in tarefas],
            "feito": feito, "aberta": dia(o.get("aberta")), "programada": dia(o.get("programada")),
            "concluida": dia(o.get("concluida")), "tarefas": tarefas}


def limpar() -> None:
    with _TRAVA:
        _GUARDA.clear()
