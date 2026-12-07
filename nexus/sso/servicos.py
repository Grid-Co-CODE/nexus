"""O serviço de zeladoria (07/12/2026; desenho em `docs/superpowers/specs/2026-12-07-conta-empresa-terceira-design.md`,
seção "O serviço").

Levi, 07/12/2026: "a zeladoria criaria um OS fora do fractal, tipo isso, e aí o terceiro faria, e aí ao ele finalizar,
que viraria um OS, entendeu? Com todo o histórico". As OS do Radar que já têm número do Fracttal são as antigas e seguem
pelo número; o que entra de novo é um serviço: a zeladoria cria (usina, atividade, empresa e o período combinado com o
terceiro), o terceiro faz os passos do dia pelo link (APR, EPI, RDO, justificativa) e finaliza, a zeladoria revisa e
aprova, e aí o Nexus cria a OS no Fracttal já finalizada, com o início e o fim da atividade.

Um serviço por usina, atividade e período ("o link é fixo por atividade e período ... o único por aquela atividade"): o
link é o mesmo do começo ao fim (`/t/sso/os/S<n>/<selo>`, a chave `osg.chave_os`). Quem lê o banco e grava é este módulo
pelo gravador do SSO; as regras do dia são as do `osg.py`, as mesmas da OS.
"""
from __future__ import annotations

import copy
import uuid
from datetime import date, datetime, timedelta

from . import checklist as K
from . import osg
from . import tabelas as T
from .esquema import Recusa

PERIODO_MAX = 180          # dias de um serviço: o de zeladoria dura de dias a semanas; mais que isso é ano digitado errado
INICIO_ATRAS = osg.JANELA_DIAS    # o serviço que começou antes do cadastro: até 7 dias, a janela do RDO
TEXTO_MAX = 600
ESPERA_FRACTTAL = timedelta(minutes=10)   # um pedido de OS no Fracttal em andamento segura o 2º clique por 10 min


Invalido = K.Invalido          # a mesma recusa das regras do checklist: a rota responde a frase e o status


def _txt(v, teto: int = TEXTO_MAX) -> str:
    return " ".join(str(v or "").split())[:teto]


def _agora() -> datetime:
    return datetime.now(osg.BRT)


# ── a leitura ───────────────────────────────────────────────────────────────────────────────────────────────────────
def linhas(abas: dict | None) -> list[dict]:
    return list((abas or {}).get(T.ABA_SERVICOS) or [])


def linha(abas: dict | None, codigo: str) -> dict | None:
    k = osg.chave_os(codigo)
    return next((s for s in linhas(abas) if osg.chave_os(s.get("os_link")) == k), None) if k else None


def _prazo_atual(abas: dict | None, codigo: str) -> tuple[date | None, date | None]:
    """(início, fim) do último evento de prazo: a criação grava o 1º, e cada remarcação na OS em campo, um novo."""
    ps = sorted((e for e in (abas or {}).get(T.ABA_OSG) or []
                 if e.get("evento") == "prazo" and osg.chave_os(e.get("os_link")) == codigo),
                key=lambda e: str(e.get("criado_em") or ""))
    return (osg._data(ps[-1].get("data")), osg._data(ps[-1].get("prazo_fim"))) if ps else (None, None)


def como_os(s: dict, abas: dict | None = None) -> dict:
    """O serviço no formato da OS do Radar (`osg.oss_do_radar`), para o link, o mural e as telas o lerem igual."""
    codigo = osg.chave_os(s.get("os_link"))
    status = str(s.get("status") or "em_campo")
    inicio, fim = _prazo_atual(abas, codigo)
    inicio = inicio or osg._data(s.get("data_inicio"))
    fim = fim or osg._data(s.get("data_fim"))
    fechou = osg._instante(s.get("finalizado_em")) if status in ("finalizado", "concluido") else \
        osg._instante(s.get("cancelado_em")) if status == "cancelado" else None
    return {"numero": codigo, "rotulo": f"Serviço {s.get('numero')}", "tipo": "servico", "id": s.get("id"),
            "usina": str(s.get("usina") or ""), "usina_id": s.get("usina_id"),
            "servico": T.SERVICOS.get(str(s.get("servico") or ""), str(s.get("servico") or "")),
            "servico_chave": str(s.get("servico") or ""), "descricao": s.get("descricao") or "",
            "empresa": str(s.get("empresa") or ""), "fornecedor_id": s.get("fornecedor_id"),
            "data": inicio, "data_fracttal": None, "inicio": inicio, "fim": fim,
            "concluida_em": fechou.astimezone(osg.BRT).date() if fechou else None, "status": status,
            "status_nome": T.STATUS_SERVICO.get(status, status),
            "aberta": status == "em_campo", "na_tela": status in ("em_campo", "finalizado"),
            "final_texto": s.get("final_texto") or "", "devolvido_motivo": s.get("devolvido_motivo") or "",
            "os_fracttal": s.get("os_fracttal") or "", "os_fracttal_id": s.get("os_fracttal_id") or "",
            "os_erro": s.get("os_erro") or "",
            "inicio_real": osg._data(s.get("data_inicio_real")), "fim_real": osg._data(s.get("data_fim_real")),
            "checklist": K.ler(s.get("checklist"))}


def do_codigo(abas: dict | None, codigo: str) -> dict | None:
    s = linha(abas, codigo)
    return como_os(s, abas) if s else None


def todos(abas: dict | None) -> list[dict]:
    return [como_os(s, abas) for s in linhas(abas)]


def usinas_do_radar(radar: dict) -> list[dict]:
    """As usinas do Radar que não foram excluídas, por nome (a lista do Novo serviço)."""
    us = [u for u in (radar or {}).get("usinas") or [] if not u.get("excluido") and str(u.get("usina") or "").strip()]
    return sorted(({"id": str(u["id"]), "usina": str(u["usina"]).strip(), "cliente": str(u.get("cliente") or "")}
                   for u in us), key=lambda u: osg._sem_acento(u["usina"]))


# ── a gravação ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _aplicar(g, ops: list, quem: str) -> None:
    g.aplicar(ops, {"email": quem, "status": "aprovado"}, g.estado["versao"], interno=True)


def _upsert(s: dict, **mudou) -> dict:
    return {"op": "upsert", "aba": T.ABA_SERVICOS, "linhas": [{**s, **mudou, "atualizado_em": _agora().isoformat()}],
            "filtros": []}


def _sobrepoe(a_ini: date, a_fim: date, b_ini: date | None, b_fim: date | None) -> bool:
    return bool(b_ini and b_fim) and a_ini <= b_fim and b_ini <= a_fim


def criar(g, radar: dict, dados: dict, por: str, *, hoje: date, checklist: dict | None = None) -> dict:
    """Cria o serviço e o 1º prazo (o período combinado com o terceiro). Devolve a linha gravada. `checklist` é a cópia
    do tema (`checklist.do_tema`): o tema mudado depois não muda o serviço que já está em campo."""
    from . import contas as C
    usina = next((u for u in usinas_do_radar(radar) if u["id"] == str(dados.get("usina_id") or "")), None)
    if not usina:
        raise Invalido("Escolha a usina na lista.")
    servico = str(dados.get("servico") or "")
    if servico not in T.SERVICOS:
        raise Invalido("Escolha a atividade na lista.")
    descricao = _txt(dados.get("descricao"))
    if servico == "outro" and not descricao:
        raise Invalido("Atividade Outro: diga qual é na descrição.")
    f = C.fornecedor(radar, str(dados.get("fornecedor_id") or ""))
    if not f:
        raise Invalido("Escolha a empresa terceira na lista.")
    ini, fim = osg._data(dados.get("data_inicio")), osg._data(dados.get("data_fim"))
    if not ini or not fim:
        raise Invalido("Informe o início e o fim combinados com o terceiro.")
    if fim < ini:
        raise Invalido("O fim vem antes do início.")
    if (fim - ini).days > PERIODO_MAX:
        raise Invalido(f"Serviço de mais de {PERIODO_MAX} dias: confira o ano das datas.")
    if ini < hoje - timedelta(days=INICIO_ATRAS):
        raise Invalido(f"O início pode ser no máximo {INICIO_ATRAS} dias atrás (os dias de antes não teriam APR).")
    if ini > hoje + timedelta(days=365):
        raise Invalido("O início é daqui a mais de um ano: confira o ano.")
    with g._trava:
        abas = g.estado["abas"]
        for s in todos(abas):
            if s["na_tela"] and str(s["usina_id"]) == usina["id"] and s["servico_chave"] == servico \
                    and _sobrepoe(ini, fim, s["inicio"], s["fim"]):
                raise Invalido(f"Já existe o {s['rotulo']} de {s['servico'].lower()} nesta usina nesse período "
                               f"({s['status_nome'].lower()}). Um serviço por atividade e período: use o link dele.",
                               409)
        numero = max([int(s.get("numero") or 0) for s in linhas(abas)] + [0]) + 1
        codigo = f"S{numero}"
        agora = _agora().isoformat()
        nova = {"id": str(uuid.uuid4()), "numero": numero, "os_link": codigo, "usina_id": usina["id"],
                "usina": usina["usina"], "servico": servico, "descricao": descricao or None,
                "fornecedor_id": str(f["id"]), "empresa": str(f.get("empresa") or "").strip(),
                "data_inicio": ini.isoformat(), "data_fim": fim.isoformat(), "status": "em_campo",
                "criado_em": agora, "criado_por": por, "atualizado_em": agora}
        if checklist:
            nova["checklist"] = checklist
        prazo = {"id": str(uuid.uuid4()), "os_link": codigo, "data": ini.isoformat(), "evento": "prazo",
                 "prazo_fim": fim.isoformat(), "texto": None, "por": por}
        _aplicar(g, [{"op": "insert", "aba": T.ABA_SERVICOS, "linhas": [nova], "filtros": []},
                     {"op": "insert", "aba": T.ABA_OSG, "linhas": [prazo], "filtros": []}], por)
    return nova


def pendencias(dias_: list) -> list[str]:
    """O que falta para o terceiro finalizar: dia com APR sem RDO (ou o contrário) e dia útil sem nada (menos hoje)."""
    out = []
    for d in dias_:
        if d["estado"] == "amarelo":
            out.append(f"{d['data']:%d/%m}: falta o {'RDO' if d['apr'] else 'APR'}")
        elif d["estado"] == "vermelho" and not d.get("hoje"):
            out.append(f"{d['data']:%d/%m}: sem APR nem justificativa")
    return out


def _do_terceiro(abas: dict, codigo: str, conta: dict) -> dict:
    s = linha(abas, codigo)
    if not s:
        raise Invalido("Este serviço não existe mais. Fale com a zeladoria da Grid Co.", 404)
    if str(s.get("fornecedor_id")) != str(conta.get("fornecedor_id")):
        raise Invalido("Este serviço é de outra empresa.", 403)
    if s.get("status") != "em_campo":
        raise Invalido("Este serviço já foi finalizado.", 409)
    return s


def checklist_inicial(g, codigo: str, conta: dict, respostas, *, aceita=None) -> dict:
    """A inspeção inicial do checklist, pelo terceiro, uma vez, antes do 1º RDO (a OS 11624 de exemplo: o dano que já
    estava na usina antes do serviço, com foto, para não virar culpa de quem lavou ou roçou)."""
    with g._trava:
        s = _do_terceiro(g.estado["abas"], codigo, conta)
        ck = K.ler(s.get("checklist"))
        if not K.itens(ck, "inicial"):
            raise Invalido("Este serviço não tem inspeção inicial.", 409)
        if ck.get("inicial_em"):
            raise Invalido("A inspeção inicial já foi enviada.", 409)
        ok = K.validar(ck, "inicial", respostas, aceita)
        ck = {**ck, "respostas": {**(ck.get("respostas") or {}), **ok}, "inicial_em": _agora().isoformat()}
        nova = {**s, "checklist": ck}
        _aplicar(g, [_upsert(nova)], f"conta:{conta['id']}")
    return nova


def finalizar(g, codigo: str, conta: dict, texto, *, hoje: date, respostas=None, aceita=None) -> dict:
    """O terceiro diz que acabou: só com os dias fechados (o histórico vai inteiro para a OS do Fracttal). Com checklist,
    leva o fechamento (`respostas`), e o "Descreva a atividade realizada" vira o texto final."""
    with g._trava:
        abas = g.estado["abas"]
        s = _do_terceiro(abas, codigo, conta)
        o = como_os(s, abas)
        reg = osg.registros(abas, codigo)
        dias_ = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
        if not any(d["estado"] == "verde" for d in dias_):
            raise Invalido("Ainda não há nenhum dia com APR e RDO: o serviço não pode ser finalizado.", 409)
        falta = pendencias(dias_)
        if falta:
            raise Invalido("Antes de finalizar, feche estes dias: " + "; ".join(falta) + ".", 409)
        ck = K.ler(s.get("checklist"))
        if K.precisa_inicial(ck):
            raise Invalido("Antes de finalizar, faça a inspeção inicial do checklist.", 409)
        mais = {}
        if K.itens(ck, "final"):
            ok = K.validar(ck, "final", respostas, aceita)
            ck = {**ck, "respostas": {**(ck.get("respostas") or {}), **ok}, "final_em": _agora().isoformat()}
            texto, mais = K.texto_final(ck) or texto, {"checklist": ck}
        nova = {**s, **mais, "status": "finalizado", "finalizado_em": _agora().isoformat(),
                "finalizado_por": f"conta:{conta['id']}", "final_texto": _txt(texto) or None}
        _aplicar(g, [_upsert(nova)], f"conta:{conta['id']}")
    return nova


def foto_na_os(g, codigo: str, i: int, j: int, por: str, *, perdida: str | None = None, onde: str | None = None,
               apagada: bool = False) -> None:
    """Marca a foto j do item i do checklist como conferida na OS do Fracttal (`onde`: "subtarefa" ou "os"; `apagada`:
    o arquivo saiu do disco do Nexus, porque já está no Fracttal) ou perdida, com o motivo. Uma a uma: o Fracttal que
    cai no meio do lote não faz a foto já levada subir de novo."""
    with g._trava:
        s = linha(g.estado["abas"], codigo)
        ck = copy.deepcopy(K.ler((s or {}).get("checklist")))
        fotos = (((ck or {}).get("respostas") or {}).get(str(i)) or {}).get("fotos") or []
        if not 0 <= j < len(fotos):
            return
        fotos[j].update({"perdida": perdida} if perdida else {"na_os": True, "onde": onde, "apagada": bool(apagada)})
        _aplicar(g, [_upsert({**s, "checklist": ck})], por)


def checklist_os(g, codigo: str, por: str, estado: str) -> None:
    """Onde a OS do checklist está no Fracttal: "verificacao" (criada Em Verificação, esperando as fotos nas subtarefas)
    ou "concluida"."""
    with g._trava:
        s = linha(g.estado["abas"], codigo)
        ck = copy.deepcopy(K.ler((s or {}).get("checklist")))
        if not ck or ck.get("os_fracttal") == estado:
            return
        ck["os_fracttal"] = estado
        _aplicar(g, [_upsert({**s, "checklist": ck})], por)


def _da_zeladoria(g, codigo: str, aceita: tuple, frase: str) -> dict:
    s = linha(g.estado["abas"], codigo)
    if not s:
        raise Invalido("Serviço não encontrado.", 404)
    if s.get("status") not in aceita:
        raise Invalido(frase, 409)
    return s


def devolver(g, codigo: str, motivo, por: str) -> dict:
    """A zeladoria devolve ao terceiro o serviço finalizado (falta algo): volta a receber envios, com o motivo no link."""
    m = _txt(motivo, 300)
    if not m:
        raise Invalido("Diga ao terceiro o que falta.")
    with g._trava:
        s = _da_zeladoria(g, codigo, ("finalizado",), "Só o serviço finalizado pelo terceiro volta para ele.")
        nova = {**s, "status": "em_campo", "devolvido_em": _agora().isoformat(), "devolvido_motivo": m,
                "finalizado_em": None, "finalizado_por": None}
        _aplicar(g, [_upsert(nova)], por)
    return nova


def cancelar(g, codigo: str, motivo, por: str) -> dict:
    m = _txt(motivo, 300)
    if not m:
        raise Invalido("Diga o motivo do cancelamento.")
    with g._trava:
        s = _da_zeladoria(g, codigo, ("em_campo", "finalizado"), "Serviço concluído ou já cancelado não se cancela.")
        if s.get("os_pedido_em") and not s.get("os_erro"):
            raise Invalido("A OS deste serviço está sendo criada no Fracttal. Espere o resultado.", 409)
        nova = {**s, "status": "cancelado", "cancelado_em": _agora().isoformat(), "cancelado_motivo": m}
        _aplicar(g, [_upsert(nova)], por)
    return nova


def periodo_real(dias_: list) -> tuple[date | None, date | None]:
    """O 1º dia com APR e o último com RDO: o início e o fim que a OS do Fracttal leva (a zeladoria pode mudar)."""
    com_apr = [d["data"] for d in dias_ if d["apr"]]
    com_rdo = [d["data"] for d in dias_ if d["rdo"]]
    return (min(com_apr) if com_apr else None), (max(com_rdo) if com_rdo else None)


def reservar_os(g, codigo: str, por: str, inicio: date, fim: date) -> dict:
    """Marca o pedido da OS no Fracttal antes de chamar (o 2º clique, ou outra pessoa, não cria uma 2ª OS). O início e o
    fim que a zeladoria aprovou ficam guardados."""
    with g._trava:
        s = _da_zeladoria(g, codigo, ("finalizado",), "Só o serviço finalizado pelo terceiro vira OS.")
        # com o número já guardado (a OS foi criada e não finalizou), a nova tentativa só finaliza: quem chama decide
        pedido = osg._instante(s.get("os_pedido_em"))
        if pedido and not s.get("os_erro") and _agora() - pedido < ESPERA_FRACTTAL:
            raise Invalido("A OS deste serviço já está sendo criada no Fracttal. Espere o resultado.", 409)
        nova = {**s, "os_pedido_em": _agora().isoformat(), "os_erro": None,
                "data_inicio_real": inicio.isoformat(), "data_fim_real": fim.isoformat()}
        _aplicar(g, [_upsert(nova)], por)
    return nova


def os_criada(g, codigo: str, por: str, folio: str, id_fracttal: str | None) -> dict:
    """A OS foi criada e finalizada no Fracttal: o serviço fica concluído, com o número."""
    with g._trava:
        s = linha(g.estado["abas"], codigo)
        nova = {**s, "status": "concluido", "os_fracttal": str(folio), "os_fracttal_id": id_fracttal,
                "aprovado_em": _agora().isoformat(), "aprovado_por": por, "os_erro": None}
        _aplicar(g, [_upsert(nova)], por)
    return nova


def os_falhou(g, codigo: str, por: str, erro: str, folio: str | None = None, id_fracttal: str | None = None) -> None:
    """O Fracttal recusou (ou criou e não finalizou: o número fica, para não criar outra)."""
    with g._trava:
        s = linha(g.estado["abas"], codigo)
        if not s:
            return
        nova = {**s, "os_erro": _txt(erro, 300) or "O Fracttal não respondeu."}
        if folio:
            nova |= {"os_fracttal": str(folio), "os_fracttal_id": id_fracttal}
        try:
            _aplicar(g, [_upsert(nova)], por)
        except (Recusa, OSError):
            pass
