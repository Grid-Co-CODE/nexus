"""A Verificação de OS dentro da Aprovação (22/12/2026). O Levi aprovou o esboço ("pode construir"): a tela Verificação de
OS (11/12/2026) saiu do menu, e a nota A/B/C, o Devolver, o Aguardar cliente ou setor, o Painel e a análise com IA dela
passaram para a Aprovação de OS. O endereço antigo leva para lá com o filtro.

O que mora aqui (o quadro, os cartões e a barra lateral seguem em `__init__.py`):
- **a nota no cartão** (`por_a_nota`): `campo/verificacao_os_nota.py`, as regras da página original no servidor. A Pronta com
  nota C vai para Em dúvida (`prefiltro.com_a_nota`; Levi: "com a regra da nota C"); o que um fato já pôs em Não OK fica;
- **a OS que espera resposta** (`na_espera`): devolvida ao técnico ou aguardando o cliente ou um setor. Ela sai das colunas
  e vai para a aba Esperando resposta. Volta sozinha quando a OS muda no Fracttal depois da decisão (o `retrato` guardado
  com ela) ou quando as pendências dela foram resolvidas; e volta no botão Voltar para decidir;
- **decidir, ler na hora e a IA**: as rotas em `/aprovacao/...` (o portão por setor segue a tela pelo endereço). Quem
  decide: "É PCM, e o supervisores de campo/UFV" (Levi, 11/12/2026) e o administrador.

Nada aqui grava no Fracttal: devolver e aguardar são do Nexus (o livro `nexus_verificacao_os`), e a OS segue em
verificação lá; aprovar é o Concluir do OS Creator, como antes. A decisão "aprovada" da tela antiga não valia no Fracttal,
então ela não tira a OS do quadro."""
from __future__ import annotations

import gzip
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone

from flask import abort, current_app, make_response, redirect, request, session

from ...auth import setor_telas
from ...auth.origem import de_outro_site
from ...cadastro import setor_ids as SID
from ...campo import regras_app, visao
from ...campo import verificacao_os as VO
from ...campo import verificacao_os_ia as VIA
from ...campo import verificacao_os_nota as VN
from ...campo import verificacao_os_registro as VR
from ...prefixo import na_raiz
from . import bp

_log = logging.getLogger(__name__)
_BRT = timezone(timedelta(hours=-3))

QUEM_DECIDE = (SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV)
NA_ESPERA = ("devolvida", "cliente")
CLASSES = ("A", "B", "C")


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def _usuario() -> tuple[str, str]:
    u = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    email = str(u.get("email") or "").strip().lower()
    return email, " ".join(str(u.get("nome") or "").split()) or email


def pode_decidir() -> bool:
    """PCM, Supervisão de Campo, Responsável UFV ou administrador. O setor é lido pela pessoa do login (o mesmo
    `setor_da_pessoa` do menu), com o portão por setor ligado ou não: decidir não pode depender dele."""
    if _e_cliente():
        return False
    if session.get("admin"):
        return True
    email, _nome = _usuario()
    if not email:
        return False
    try:
        from ...dados.conexao import banco
        base, sessao = banco()
        setor = setor_telas.setor_da_pessoa(current_app.config, email, base, sessao)
    except Exception:           # noqa: BLE001 — sem o banco, ninguém decide (a tela diz)
        _log.warning("Aprovação de OS: o setor de quem entrou não foi lido", exc_info=True)
        return False
    return bool(setor) and setor.get("id") in QUEM_DECIDE


# ── o registro (as decisões e as pendências) e a nota de cada OS ───────────────────────────────────────────────────
def registro() -> dict:
    """{"decisoes": {folio: a última}, "pendencias": {folio: [...]}, "erro"}: a cópia da memória (`VR.estado` sem esperar o
    banco). Sem o livro, a tela abre com todas as OS nas colunas e a aba Esperando resposta diz que não leu."""
    try:
        e, erro = VR.estado(current_app.config, esperar=False), ""
    except Exception as ex:     # noqa: BLE001 — sem o banco: a fila abre assim mesmo
        _log.warning("Aprovação de OS: o livro das decisões não foi lido (%s)", type(ex).__name__)
        e, erro = {"decisoes": {}, "pendencias": []}, type(ex).__name__
    por: dict = {}
    for p in e["pendencias"]:
        if p.get("os"):
            por.setdefault(p["os"], []).append(p)
    return {"decisoes": e["decisoes"], "pendencias": por, "erro": erro}


def por_a_nota(oss: list[dict], cruas: dict, reg: dict) -> None:
    """Põe em cada OS a nota da verificação (`verif`; None = o Nexus ainda não leu as respostas e os anexos dela) e, na que
    foi devolvida ou depende de alguém, a espera (`espera`)."""
    for o in oss:
        ts, pend = cruas.get(str(o.get("id_wo") or ""), []), reg["pendencias"].get(o["os"]) or []
        o["verif"] = VN.da_os(o["os"], ts, len(pend))
        o["espera"], o["voltou"] = na_espera(o, ts, reg["decisoes"].get(o["os"]), pend)


def _instante(iso) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(_BRT)


def _ajustes(mensagem: str) -> str:
    """Os ajustes pedidos, numa linha para a tabela: os itens numerados da mensagem mandada ao técnico, como a pessoa a
    deixou. Sem item numerado (ela reescreveu tudo), o texto inteiro."""
    itens = [m.group(1).strip() for m in re.finditer(r"^\s*\d+[.)]\s*(.+)$", mensagem or "", re.M)]
    return "; ".join(i.rstrip(".;") for i in itens if i) or " ".join((mensagem or "").split())


def na_espera(o: dict, ts: list[dict], dec: dict | None, pend: list[dict]) -> tuple[dict | None, str]:
    """(a espera, o recado de volta). A espera é None quando a OS é para decidir; o recado diz por que uma devolvida voltou
    ao quadro ("Devolvida em 22/12, e a OS mudou depois")."""
    if not dec or dec.get("status") not in NA_ESPERA:
        return None, ""
    em = _instante(dec.get("em"))
    dia = em.strftime("%d/%m") if em else ""
    devolvida = dec["status"] == "devolvida"
    quando = f"{'Devolvida' if devolvida else 'Aguardando resposta'}{' em' if devolvida else ' desde'} {dia}"
    if VN.mudou(dec.get("retrato"), VN.retrato(o["os"], ts)):
        return None, f"{quando}, e a OS mudou depois"
    abertas = [p for p in pend if p.get("status") not in ("Resolvida", "Cancelada")]
    if not devolvida and pend and not abertas:
        return None, f"{quando}, e a pendência foi resolvida"
    if devolvida:
        quem = ", ".join(t for t in o["tecnicos"] if t != "—") or "Técnico"
    else:
        quem = ", ".join(dict.fromkeys((f"Cliente · {p['cliente']}" if p["destino"] == "Cliente" and p.get("cliente")
                                        else p["destino"]) for p in abertas)) or "Cliente"
    previsao = min((p["previsao"] for p in abertas if p.get("previsao")), default="")
    hoje = datetime.now(_BRT).date()
    return {"status": dec["status"], "quem": quem, "por": dec.get("quem") or "", "dia": dia,
            "falta": _ajustes(dec.get("comentario")) or "; ".join(p["descricao"] for p in abertas if p.get("descricao")),
            "mensagem": dec.get("comentario") or "",
            "dias": max(0, (hoje - em.date()).days) if em else 0, "ordem": em.isoformat() if em else "",
            "previsao": date.fromisoformat(previsao).strftime("%d/%m/%Y") if previsao else "",
            "vencida": bool(previsao) and previsao < hoje.isoformat(), "gravando": bool(dec.get("gravando"))}, ""


def painel(oss: list[dict]) -> dict:
    """A aba Painel, sobre as OS para decidir do recorte: em cada critério, quantas não atendem, atendem em parte, atendem
    e não se aplicam; e, por usina, quantas são, a nota média e quantas têm nota C."""
    com = [o for o in oss if o.get("verif")]
    por: dict = {}
    for o in com:
        por.setdefault(o["usina_cad"] or "Sem cadastro", []).append(o["verif"])
    return {"n": len(com), "sem_nota": len(oss) - len(com),
            "criterios": [{"nome": nome, "peso": peso,
                           **{s: sum(1 for o in com if o["verif"]["crit"][k]["st"] == s) for s in ("no", "pa", "ok", "na")}}
                          for k, nome, peso in VN.CRITERIOS],
            "usinas": sorted(({"usina": u, "n": len(v), "media": round(sum(x["nota"] for x in v) / len(v)),
                               "c": sum(1 for x in v if x["classe"] == "C")} for u, v in por.items()),
                             key=lambda x: (-x["n"], x["usina"]))}


# ── o que a barra lateral mostra da nota ───────────────────────────────────────────────────────────────────────────
def mensagem_ao_tecnico(o: dict) -> str:
    """A mensagem pronta do Devolver, para editar: os fatos contra a OS e os critérios que faltaram. A pendência sem
    registro fica fora: registrar é de quem verifica, não do técnico."""
    fatos = [a["texto"] for a in o["avisos"] if a.get("nivel") in ("critico", "alerta") and a.get("tipo") != "nota_c"]
    v = o.get("verif") or {"crit": {}}
    faltas = [f"{nome}: {v['crit'][k]['msg']}" for k, nome, _p in VN.CRITERIOS
              if k != "pend" and (v["crit"].get(k) or {}).get("st") in ("no", "pa")]
    quem = next((t.split()[0] for t in o["tecnicos"] if t and t != "—"), "")
    linhas = "\n".join(f"{n}. {t}" for n, t in enumerate(fatos + faltas, 1)) or "1. "
    return (f"Olá{', ' + quem if quem else ''}! Na verificação da OS {o['os']} ({o['usina_cad'] or 'sem cadastro'}) ficaram "
            f"estes ajustes:\n\n{linhas}\n\nPor favor, ajuste no Fracttal e me avise. Obrigado!")


def dados_da_os(o: dict, ts: list[dict], reg: dict) -> dict:
    """O que as regras do navegador usam na barra lateral (as sugestões de preenchimento e o texto da IA): a OS no formato
    do contrato, a leitura dela, as pendências e o pedaço do índice de falhas das OS parecidas."""
    det = VO.detalhe(o["os"]) or {}
    grupo = str((ts[0] if ts else {}).get("groups_1_description") or "").strip()
    return {"linhas": [VO.linha_contrato(w, det or None) for w in ts],
            "usinas": {grupo: {"nome": o["usina_cad"], "cluster": str((ts[0] if ts else {}).get("groups_2_description") or "?"),
                               "cliente": o["cliente_cad"], "usina_id": o["usina_id_cad"]}},
            "detalhe": {"subtarefas": det.get("subtarefas") or [], "recursos": det.get("recursos") or []},
            "pendencias": reg["pendencias"].get(o["os"]) or [], "falhas": VN.indice_de_falha(ts)}


# ── as rotas ───────────────────────────────────────────────────────────────────────────────────────────────────────
@bp.route("/verificacao-os")
def verificacao_os_mudou():
    """O endereço da tela que saiu do menu em 22/12/2026: a Aprovação de OS, com o filtro que veio nele."""
    q = request.query_string.decode("utf-8", "ignore")
    return redirect(na_raiz("/t/campo/aprovacao") + (f"?{q}" if q else ""))


def _json(dados: dict, codigo: int = 200):
    corpo = json.dumps(dados, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
    if "gzip" in (request.headers.get("Accept-Encoding") or "") and len(corpo) > 2048:
        r = make_response(gzip.compress(corpo, 5), codigo)
        r.headers["Content-Encoding"] = "gzip"
        r.headers["Vary"] = "Accept-Encoding"
    else:
        r = make_response(corpo, codigo)
    r.headers["Content-Type"] = "application/json; charset=utf-8"
    r.headers["Cache-Control"] = "no-store"
    return r


def _erro(msg: str, codigo: int):
    return _json({"erro": msg}, codigo)


def _portao_de_gravar():
    if _e_cliente() or de_outro_site():
        abort(403)
    if not pode_decidir():
        abort(_erro("Devolver, marcar que depende de alguém e analisar com IA são do PCM, da Supervisão de Campo, do "
                    "Responsável UFV e do administrador.", 403))


@bp.route("/aprovacao/ler/<folio>", methods=["POST"])
def aprovacao_ler(folio):
    """A OS aberta que a leitura de fundo ainda não leu: os 3 GET na hora, para a nota sair. Só a OS que está na fila."""
    if _e_cliente() or de_outro_site():
        abort(403)
    folio = str(folio or "").strip()
    if not folio.isdigit():
        return _erro("OS sem número.", 400)
    try:
        d = VO.ler_agora(folio)
    except Exception as e:      # noqa: BLE001 — 429, rede: a barra diz e segue com o que tem
        return _erro(f"O Fracttal não entregou a OS agora ({type(e).__name__}). Tente de novo em instantes.", 503)
    if d is None:
        return _erro("Esta OS não está mais em verificação.", 404)
    return _json({"ok": True, "folio": folio})


def _quem() -> tuple[str, str, int | None]:
    from . import minha_equipe_notas as MEN
    try:
        return MEN._quem()
    except Exception:           # noqa: BLE001 — sem o login de pessoa, nada é gravado
        raise VR.Recusada("Entre com a sua conta (Microsoft ou Fracttal) para decidir: nada foi gravado.") from None


@bp.route("/aprovacao/decidir", methods=["POST"])
def aprovacao_decidir():
    """Devolvida ao técnico, aguardando o cliente ou um setor, ou de volta para decidir (situação vazia). Só no Nexus: o
    Fracttal não muda. O Aguardar grava também a pendência (de quem depende, o que falta e a previsão); o Voltar para
    decidir resolve as pendências abertas da OS. A nota é a do servidor, não a que o navegador disser."""
    _portao_de_gravar()
    p = request.get_json(silent=True) or {}
    cfg, folio, situacao = current_app.config, str(p.get("os") or "").strip(), str(p.get("situacao") or "").strip()
    ts = VO.por_os(regras_app._FILA_CACHE.get("linhas") or []).get(folio)
    if not ts:
        return _erro("Esta OS não está mais em verificação.", 404)
    if situacao not in NA_ESPERA + ("",):
        return _erro("Situação desconhecida.", 400)
    try:
        cad = ((visao.usinas_do_fracttal().dados or {}).get("por_nome") or {}).get(
            regras_app._norm(ts[0].get("groups_1_description"))) or {}
    except Exception:           # noqa: BLE001 — sem o cadastro, a linha vai sem a usina ligada
        cad = {}
    try:
        meu, quem, pessoa_id = _quem()
        comum = {"agora": VR._agora(), "pessoa_id": pessoa_id, "pessoa_hmac": meu, "quem": quem}
        abertas = [x for x in registro()["pendencias"].get(folio) or [] if x["status"] not in ("Resolvida", "Cancelada")]
        novas = []
        if situacao == "cliente":
            x = p.get("pendencia") or {}
            falta = str(x.get("descricao") or "").strip()
            if not falta:
                raise VR.Recusada("Escreva o que falta para decidir.")
            novas.append((VR.ABA_P, VR.linha_pendencia(cfg, evento="criou", usina_id=cad.get("usina_id"), form={
                "os": folio, "tipo": VN.tipo_da_pendencia(falta), "destino": x.get("destino") or "Cliente",
                "descricao": falta, "previsao": x.get("previsao"), "usina": cad.get("usina") or "",
                "cliente": cad.get("cliente") or "", "cluster": str(ts[0].get("groups_2_description") or "")}, **comum)))
        elif not situacao:
            novas += [(VR.ABA_P, VR.linha_pendencia(cfg, evento="status", form={**x, "status": "Resolvida"}, **comum))
                      for x in abertas]
        nota = VN.da_os(folio, ts, len(abertas)) or {}
        novas.append((VR.ABA_V, VR.linha_decisao(cfg, folio=folio, situacao=situacao, nota=nota.get("nota"),
                                                 classe=nota.get("classe"), comentario=p.get("comentario"),
                                                 usina_id=cad.get("usina_id"),
                                                 retrato=VN.retrato(folio, ts) if situacao else None, **comum)))
        for aba, linha in novas:
            VR.enfileirar(cfg, aba, linha)
    except VR.Recusada as e:
        return _erro(str(e), 400)
    except Exception as e:      # noqa: BLE001
        _log.exception("Aprovação de OS: a decisão não foi gravada")
        return _erro(f"A decisão não foi gravada agora ({type(e).__name__}). Tente de novo.", 500)
    return _json({"ok": True, "em": novas[-1][1]["evento_em"], "quem": quem})


@bp.route("/aprovacao/ia", methods=["POST"])
def aprovacao_ia():
    """O "Analisar com IA" da barra lateral: os dados da OS (o `dadosIA` das regras), sem nome de pessoa, com o prompt da
    página original. Dentro do teto do mês da Nexus IA."""
    _portao_de_gravar()
    p = request.get_json(silent=True) or {}
    dados = p.get("dados")
    if not isinstance(dados, dict) or not str(dados.get("os") or "").isdigit():
        return _erro("Faltam os dados da OS.", 400)
    _email, nome = _usuario()
    try:
        r = VIA.analisar(current_app.config, dados, usina_id=p.get("usina_id"), quem=nome)
    except VIA.Recusada as e:
        return _erro(str(e), 400)
    except Exception as e:      # noqa: BLE001
        _log.exception("Aprovação de OS: a IA falhou")
        return _erro(f"A IA não respondeu agora ({type(e).__name__}).", 502)
    if not r.get("ok"):
        return _erro(r.get("erro") or "A IA não devolveu uma análise.", 502)
    return _json({"ok": True, "analise": r["analise"], "modelo": r.get("servido_por") or VIA.modelo(current_app.config),
                  "custo_usd": r.get("custo_usd"), "ms": r.get("ms")})


def ia_ligada() -> bool:
    return bool(VIA.ia.chave(current_app.config, "anthropic"))
