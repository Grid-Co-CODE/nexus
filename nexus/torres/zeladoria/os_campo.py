"""OS em campo (06/12/2026; reunião "Zeladoria - Nexus" de 25/11/2026; desenho em
`docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`, seção 3).

Onde o HEAD da zeladoria pega o link de cada OS para o terceiro (`nexus/sso/osg_rotas.py`; desde 07/12/2026 o link abre
com a conta da empresa, gerada em Contas das empresas, `contas_terceiros.py`): as OS abertas do Radar com
número do Fracttal, cada uma com Copiar link e Mandar no WhatsApp (o telefone do fornecedor no Radar, casado pelo nome da
empresa, como o Radar já faz no link do WhatsApp) e o prazo previsto. O prazo vai ao livro da OS pelo link (`fato_evento_osg`,
evento `prazo`): o 1º é o previsto, o último o atual, e cada remarcação pede o motivo (o mural mostra as justificativas dos
dias ao lado). Tela do setor Zeladoria (e de quem está aprovado no Radar); o administrador vê tudo.

Desde 09/12/2026 é a aba "Serviços do App" de Zeladoria → Fornecedores (Levi: "mova a tabela à parte de Zeladoria >
Fornecedores"; `Tela.dentro_de`): as colunas centradas, a usina e a atividade cada uma na sua, o número da OS em verde
abrindo o cartão dela (o link, o prazo e a remarcação), e os números do alto trocados pelos filtros do Histórico de OS
(UFV, atividade, com ou sem conta, com ou sem telefone).
"""
from __future__ import annotations

import logging
import unicodedata
import uuid
from datetime import date
from urllib.parse import quote

from flask import abort, current_app, jsonify, redirect, render_template, request, session, url_for

from ...auth.origem import de_outro_site
from ...sso import contas as SC
from ...sso import servicos as S
from ...sso import gravacao as SG
from ...sso import osg, osg_rotas
from ...sso import tabelas as ST
from ...sso.esquema import Recusa
from ...zeladoria import leitura
from . import TORRE, bp
from . import checklist_temas as CT

log = logging.getLogger(__name__)

PRAZO_MAX_DIAS = 366          # prazo de mais de um ano é erro de digitação (o ano trocado), não serviço de zeladoria
MOTIVO_MAX = 300


def _sem_acento(t) -> str:
    t = unicodedata.normalize("NFD", str(t or ""))
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").lower().split())


def _dia(texto) -> date | None:
    try:
        return date.fromisoformat(str(texto or "").strip()[:10])
    except ValueError:
        return None


def whatsapp(telefone, texto: str) -> str | None:
    """O destino do link do WhatsApp (o que vem depois de `https://wa.me/`, que o template escreve), com a mensagem
    pronta. O telefone do Radar é digitado livre: só os dígitos, e o Brasil (+55) quando vier sem o código do país (a
    mesma regra do `linkWhatsAppHtml` do Radar, 24/11/2026)."""
    d = "".join(c for c in str(telefone or "") if c.isdigit())
    if len(d) < 10:
        return None
    if len(d) <= 11:
        d = "55" + d
    return f"{d}?text={quote(texto)}"


def _telefones(abas_radar: dict) -> dict:
    """{empresa sem acento: telefone} dos fornecedores do Radar (o excluído não conta)."""
    out = {}
    for f in (abas_radar or {}).get("fornecedores") or []:
        if f.get("excluido") or not f.get("telefone"):
            continue
        out.setdefault(_sem_acento(f.get("empresa")), str(f["telefone"]))
    return out


def _mensagem(o: dict, link: str) -> str:
    alvo = ", ".join(x for x in (o["usina"], o["servico"]) if x)
    if o.get("tipo") == "servico" and o.get("inicio") and o.get("fim"):
        alvo += f", de {o['inicio']:%d/%m} a {o['fim']:%d/%m}"
    return (f"Grid Co. · {o['rotulo']}{f' ({alvo})' if alvo else ''}. Abra este link no celular e entre com o usuário "
            f"e a senha da empresa: a APR antes de começar o trabalho (assina quem tem a integração de segurança), o "
            f"checklist de EPI no 1º dia e o RDO no fim de cada dia. {link}")


def linhas(abas_radar: dict, abas_sso: dict | None) -> list[dict]:
    """Os serviços em campo ou à espera da revisão e as OS abertas do Radar (as antigas), com o link, o WhatsApp, o prazo
    e se a empresa tem conta ativa (sem o SSO legível, os serviços, o prazo e a conta ficam de fora)."""
    tel = _telefones(abas_radar)
    out = []
    for o in osg.trabalhos(abas_radar, abas_sso):
        if not o["na_tela"]:
            continue
        link = osg_rotas.link_de(o["numero"])
        prazo = None
        if abas_sso is not None:
            reg = osg.registros(abas_sso, o["numero"])
            c = osg.contagens([], reg["eventos"])
            prazos = sorted((e for e in reg["eventos"] if e.get("evento") == "prazo"),
                            key=lambda e: str(e.get("criado_em") or ""))
            prazo = {"previsto": c["prazo_previsto"], "atual": c["prazo_atual"], "remarcacoes": c["remarcacoes"],
                     "inicio": _dia(prazos[-1].get("data")) if prazos else None}
        sugerido = (prazo or {}).get("inicio") or o["data_fracttal"] or o["data"]
        conta = (SC.conta_do_fornecedor(abas_sso, o["fornecedor_id"]) if o.get("fornecedor_id")
                 else SC.conta_da_empresa(abas_sso, abas_radar, o["empresa"])) if abas_sso is not None else None
        sem_conta = abas_sso is not None and SC.situacao(conta) != "ativa"
        out.append({**o, "link": link, "whatsapp": whatsapp(tel.get(_sem_acento(o["empresa"])), _mensagem(o, link)),
                    "prazo": prazo, "inicio_sugerido": sugerido, "sem_conta": sem_conta,
                    "busca": " ".join(_sem_acento(x) for x in (o["rotulo"], o["numero"], o["usina"], o["servico"],
                                                                o["empresa"]) if x)})
    # o que espera a revisão primeiro, depois os serviços, depois as OS antigas; dentro, por usina
    return sorted(out, key=lambda x: (x["status"] != "finalizado", x["tipo"] != "servico", _sem_acento(x["usina"]),
                                      x["numero"]))


# os filtros do painel (o Histórico de OS); a busca filtra as linhas no navegador, enquanto se digita
SIM_NAO = {"com": "Com", "sem": "Sem"}


def filtrar(itens: list[dict], f: dict) -> list[dict]:
    """A UFV e a atividade pelo texto exato da lista; a conta e o telefone, "com" ou "sem" (o resto não filtra)."""
    if f.get("usina"):
        itens = [o for o in itens if (o["usina"] or "") == f["usina"]]
    if f.get("atividade"):
        itens = [o for o in itens if (o["servico"] or "") == f["atividade"]]
    if f.get("conta") in SIM_NAO:
        itens = [o for o in itens if o["sem_conta"] == (f["conta"] == "sem")]
    if f.get("telefone") in SIM_NAO:
        itens = [o for o in itens if bool(o["whatsapp"]) == (f["telefone"] == "com")]
    return itens


def tente_de_novo(texto) -> str:
    """A frase de erro com o "tente de novo em instantes" no fim, uma vez só. A espera do SSO já traz o dela ("o Nexus
    está lendo os dados do SSO agora (cerca de 1 minuto): tente de novo em instantes"), e o mural dizia "... tente de novo
    em instantes. Recarregue em instantes." (o print do Levi, 06/12/2026)."""
    t = str(texto).rstrip(" .")
    return t + "." if "em instantes" in t.lower() else t + ". Tente de novo em instantes."


def _quem() -> str:
    return str((session.get("usuario") or {}).get("email") or "administrador")


def _ler():
    """(abas do Radar, abas do SSO, erro do Radar, aviso do SSO)."""
    try:
        radar = leitura.estado(current_app.config)["abas"]
    except leitura.CopiaAusente as e:
        return None, None, str(e), None
    try:
        g = SG.do_app(current_app.config)
    except SG.ForaDoAr as e:
        return radar, None, None, str(e)
    with g._trava:
        return radar, g.estado["abas"], None, None


def _pagina(erro: str | None = None, status: int = 200, form: dict | None = None, novo: dict | None = None):
    radar, sso, erro_radar, aviso_sso = _ler()
    todos = linhas(radar, sso) if radar is not None else []
    filtros = {k: request.args.get(k) or "" for k in ("usina", "atividade", "conta", "telefone")}
    opcoes = {"usina": sorted({o["usina"] for o in todos if o["usina"]}, key=_sem_acento),
              "atividade": sorted({o["servico"] for o in todos if o["servico"]}, key=_sem_acento)}
    return render_template("zeladoria/os_campo.html", torre=TORRE, tela=TORRE.tela("os-campo"),
                           itens=filtrar(todos, filtros), total=len(todos), filtros=filtros, opcoes=opcoes,
                           sim_nao=SIM_NAO, busca=request.args.get("q") or "",
                           erro=erro, erro_radar=erro_radar, aviso_sso=aviso_sso, ok=request.args.get("ok"),
                           criado=request.args.get("novo"), form=form or {}, novo=novo,
                           hoje=osg_rotas._agora().date(), usinas=S.usinas_do_radar(radar) if radar else [],
                           fornecedores=SC.fornecedores(radar) if radar else [], servicos=ST.SERVICOS,
                           temas=CT.temas_da_tela(current_app)), status


@bp.route("/os-campo")
def os_campo():
    return _pagina()


@bp.route("/os-campo/prazo", methods=["POST"])
def os_campo_prazo():
    """O prazo previsto (ou a remarcação) de uma OS aberta: o evento `prazo` no livro da OS pelo link."""
    if de_outro_site():
        abort(403)
    f = request.form
    numero = osg.chave_os(f.get("numero"))
    inicio, fim = _dia(f.get("inicio")), _dia(f.get("fim"))
    motivo = " ".join(str(f.get("motivo") or "").split())[:MOTIVO_MAX]
    form = {"numero": numero, "inicio": f.get("inicio"), "fim": f.get("fim"), "motivo": motivo}
    if not inicio or not fim:
        return _pagina("Informe a data de início e a data de fim do prazo.", 400, form)
    if fim < inicio:
        return _pagina("A data de fim vem antes do início.", 400, form)
    if (fim - inicio).days > PRAZO_MAX_DIAS:
        return _pagina("Prazo de mais de um ano: confira o ano das datas.", 400, form)
    try:
        radar = leitura.estado(current_app.config)["abas"]
    except leitura.CopiaAusente as e:
        return _pagina(f"O Radar não abriu agora ({e}). Tente de novo.", 503, form)
    try:
        g = SG.do_app(current_app.config)
    except SG.ForaDoAr as e:
        return _pagina(tente_de_novo(f"O prazo não foi gravado: {e}"), 503, form)
    o = osg.trabalho(radar, g.estado["abas"], numero)
    if not o or not o["aberta"]:
        return _pagina(f"{o['rotulo'] if o else 'A OS ' + (numero or '?')} não está em campo.", 400, form)
    with g._trava:
        ja = [e for e in osg.registros(g.estado["abas"], numero)["eventos"] if e.get("evento") == "prazo"]
        if ja and not motivo:
            return _pagina("A OS já tem prazo: diga o motivo da remarcação.", 400, form)
        erro = gravar_evento({"id": str(uuid.uuid4()), "os_link": numero, "data": inicio.isoformat(),
                              "evento": "prazo", "texto": motivo or None, "prazo_fim": fim.isoformat(),
                              "por": _quem()}, g)
    if erro:
        return _pagina(*erro, form)
    return redirect(url_for(".os_campo", ok=numero), 303)


def gravar_evento(linha: dict, g=None) -> tuple[str, int] | None:
    """Grava um evento no livro da OS pelo link em nome de quem está logado. None = gravou; senão (frase, status)."""
    try:
        g = g or SG.do_app(current_app.config)
    except SG.ForaDoAr as e:
        return tente_de_novo(f"Não foi gravado: {e}"), 503
    try:
        g.aplicar([{"op": "insert", "aba": ST.ABA_OSG, "linhas": [linha], "filtros": []}],
                  {"email": _quem(), "status": "aprovado"}, g.estado["versao"])
    except Recusa as e:
        return f"Não foi gravado: {e}.", 400
    except OSError:
        log.exception("Zeladoria: o diário do SSO não gravou o evento %s", linha.get("evento"))
        return "O Nexus não conseguiu guardar agora. Tente de novo em instantes.", 503
    return None


# ── o serviço do App em Serviços › Em andamento (16/12/2026) ────────────────────────────────────────────────────────
# a atividade do serviço no nome que o Radar usa (o filtro de Serviço de Em andamento); a que não está aqui é "OUTRO"
ATIVIDADE_DO_RADAR = {"rocagem": "ROÇAGEM", "limpeza_modulos": "LIMPEZA DE MÓDULOS", "poda_quimica": "PODA QUÍMICA"}


def _iso(d) -> str | None:
    return d.isoformat() if d else None


def em_andamento_sem_link(abas_sso: dict, hoje: date) -> list[dict]:
    """Os serviços do App (`S<n>`) em campo e os que esperam a revisão, para Serviços › Em andamento do clone (Levi,
    16/12/2026: "pode colocar aí para em andamento. Tá liberado"). O estado sai do link: a 1ª APR é o início e o
    último RDO, o fim; os dias são os do mural. O cancelado e o aprovado saem (o aprovado vira OS no Fracttal).
    Sem os links da tela: é o que o Início da Zeladoria lê por trás, fora de um pedido (26/12/2026)."""
    out = []
    for o in S.todos(abas_sso):
        if not o["na_tela"]:
            continue
        reg = osg.registros(abas_sso, o["numero"])
        ds = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
        c = osg.contagens(ds, reg["eventos"])
        rdos = [d["data"] for d in ds if d.get("rdo")]
        out.append({"codigo": o["numero"], "usina_id": o["usina_id"], "usina": o["usina"],
                    "servico": ATIVIDADE_DO_RADAR.get(o["servico_chave"], "OUTRO"), "descricao": o["descricao"],
                    "empresa": o["empresa"], "status": o["status"], "inicio": _iso(o["inicio"]), "fim": _iso(o["fim"]),
                    "primeira_apr": _iso(min(reg["dias_apr"])) if reg["dias_apr"] else None,
                    "ultimo_rdo": _iso(max(rdos)) if rdos else None,
                    "dias": {k: c[k] for k in ("completos", "justificados", "vazios")}})
    return out


def em_andamento(abas_sso: dict, hoje: date) -> list[dict]:
    """O mesmo, com os dois links de cada serviço (a tela dele e a revisão): o que a rota entrega ao clone."""
    return [dict(s, tela=url_for(".os_campo", q=s["codigo"]), revisar=url_for(".os_campo_servico", codigo=s["codigo"]))
            for s in em_andamento_sem_link(abas_sso, hoje)]


@bp.route("/api/servicos-app")
def api_servicos_app():
    """Só leitura: o SSO fora do ar deixa Em andamento sem os serviços do App, com o
    aviso, e não derruba a tela."""
    _radar, sso, erro_radar, aviso_sso = _ler()
    if erro_radar:
        return jsonify(servicos=[], erro=erro_radar), 503
    if sso is None:
        return jsonify(servicos=[], erro=aviso_sso)
    return jsonify(servicos=em_andamento(sso, osg_rotas._agora().date()))

