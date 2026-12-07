"""Segurança das OS (06/12/2026; reunião "Zeladoria - Nexus" de 25/11/2026: o mural no lugar do SharePoint; desenho em
`docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`, seções 5 e 6).

Uma linha por OS em campo, os últimos 14 dias (o de hoje à direita), cada dia com a cor das regras do `nexus/sso/osg.py`
(`dias`): verde APR e RDO, amarelo só um dos dois (o RDO pode chegar até 7 dias depois), azul justificado, vermelho dia
útil sem nada, cinza fim de semana ou feriado, e "fora" antes do início da OS. O toque no dia abre o que foi enviado,
com as fotos pelo link assinado do SSO. As duas exceções da Grid gravam no livro da OS pelo link (`fato_evento_osg`):
liberar um CPF sem integração aprovada por até 7 dias (o CPF vai como HMAC, nunca em claro) e liberar a APR de um dia
anterior (o link aceita aquele dia uma vez). Tela do setor Zeladoria; a Segurança ganha pela marca em Base → Acessos.
"""
from __future__ import annotations

import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone

from flask import abort, current_app, redirect, render_template, request, url_for

from ...auth.origem import de_outro_site
from ...sso import api as SAPI
from ...sso import arquivos as SA
from ...sso import gravacao as SG
from ...sso import osg, osg_rotas
from ...sso import tabelas as ST
from ...zeladoria import leitura
from . import TORRE, bp
from .os_campo import MOTIVO_MAX, _dia, _ler, _quem, gravar_evento, tente_de_novo

JANELA = 14                   # o período padrão do mural, em dias
PERIODO_MAX = 92              # as datas escolhidas: no máximo três meses, contados do "até" (mais que isso não se lê)
# o filtro Período (Levi, 07/12/2026: "tem que ser filtrável esses dias... essa opção de escolher o período")
PERIODOS = (("7", "Últimos 7 dias"), ("14", "Últimos 14 dias"), ("30", "Últimos 30 dias"), ("mes", "Este mês"),
            ("mes-passado", "Mês passado"), ("datas", "Datas escolhidas"))
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")
SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")   # o título do dia no cabeçalho
LIBERA_DIAS_MAX = 7           # a liberação do CPF é ponte até a aprovação da integração, não acesso permanente
APR_ATRAS_MAX = 7             # a mesma janela do RDO: o link só oferece o dia liberado até 7 dias para trás
ROTULO = {"verde": "APR e RDO", "amarelo": "Falta completar", "azul": "Justificado", "vermelho": "Nada enviado",
          "cinza": "Fim de semana ou feriado", "fora": "Antes do início da OS", "antes": "Antes do link da OS"}


def _sem_acento(t) -> str:
    t = unicodedata.normalize("NFD", str(t or ""))
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").lower().split())


def _chave(t) -> str:
    """O mesmo fornecedor ou usina escrito de jeitos diferentes no Radar ("Empresa X", "EMPRESA X", "EMPRESAX")."""
    return _sem_acento(t).replace(" ", "")


def _hora_br(v) -> str | None:
    """"05/12 às 22:30" em Brasília. O banco guarda a hora com fuso (UTC); a gaveta mostrava a hora UTC crua (a prova de
    06/12/2026: "20:26 (UTC)" para uma APR das 17:26). Sem fuso, vale como UTC."""
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(osg.BRT).strftime("%d/%m às %H:%M")


def _hoje() -> date:
    return osg_rotas._agora().date()


def _texto_do_dia(d: dict) -> str:
    if d["estado"] == "amarelo":
        return "Só a APR: falta o RDO" if d.get("apr") else "RDO sem APR"
    if d["estado"] == "azul":
        return "Justificado: " + ST.MOTIVOS.get(d.get("motivo"), d.get("motivo") or "")
    return ROTULO[d["estado"]]


def _nomes_do_envio(aprs: list, epis: list) -> list[str]:
    """Quem mandou e quem assinou a APR, e o colaborador de cada EPI."""
    nomes = []
    for a in aprs:
        nomes.append(a.get("responsavel"))
        nomes += [x.get("nome") for x in osg._json(a.get("assinaturas")) or [] if isinstance(x, dict)]
    nomes += [e.get("colaborador") for e in epis]
    return [str(n).strip() for n in nomes if n and str(n).strip()]


def _data(v) -> date | None:
    try:
        return date.fromisoformat(str(v or "").strip())
    except ValueError:
        return None


def periodo(args, hoje: date) -> dict:
    """O período do mural pelo endereço: um dos prontos (`periodo=7|14|30|mes|mes-passado`) ou as datas escolhidas
    (`periodo=datas&de=&ate=`). O "até" não passa de hoje (o futuro não tem o que mostrar), "de" e "até" trocados se
    desvirem, e as datas cabem em PERIODO_MAX dias contados do "até". O que não se entende vira o padrão, 14 dias."""
    chave = str(args.get("periodo") or "14")
    de_txt = ate_txt = ""
    if chave == "mes":
        de, ate, titulo = hoje.replace(day=1), hoje, f"Este mês ({MESES[hoje.month - 1]})"
    elif chave == "mes-passado":
        ate = hoje.replace(day=1) - timedelta(days=1)
        de, titulo = ate.replace(day=1), f"Mês passado ({MESES[ate.month - 1]})"
    elif chave == "datas" and (_data(args.get("de")) or _data(args.get("ate"))):
        ate = min(_data(args.get("ate")) or hoje, hoje)
        de = min(_data(args.get("de")) or ate - timedelta(days=JANELA - 1), hoje)
        de, ate = min(de, ate), max(de, ate)
        de = max(de, ate - timedelta(days=PERIODO_MAX - 1))
        titulo, de_txt, ate_txt = f"De {de:%d/%m} a {ate:%d/%m}", de.isoformat(), ate.isoformat()
    else:
        chave = chave if chave in ("7", "30") else "14"
        de, ate, titulo = hoje - timedelta(days=int(chave) - 1), hoje, f"Últimos {chave} dias"
    return {"chave": chave, "de": de, "ate": ate, "titulo": titulo, "de_txt": de_txt, "ate_txt": ate_txt,
            "colunas": [de + timedelta(days=i) for i in range((ate - de).days + 1)]}


def linhas(radar: dict, sso: dict, hoje: date, filtros: dict | None = None, colunas: list | None = None) -> list[dict]:
    """As OS abertas, cada uma com os dias do período (14 até hoje, sem dizer), as contagens e os CPFs liberados."""
    f = {k: _chave(v) for k, v in (filtros or {}).items() if v}
    colunas = colunas or [hoje - timedelta(days=JANELA - 1 - i) for i in range(JANELA)]
    aprovados = osg.nomes_aprovados(sso)
    out = []
    for o in osg.oss_do_radar(radar):
        if not o["aberta"]:
            continue
        if any(f.get(k) and _chave(o[c]) != f[k] for k, c in (("fornecedor", "empresa"), ("usina", "usina"),
                                                                      ("servico", "servico"))):
            continue
        reg = osg.registros(sso, o["numero"])
        ds = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
        por = {d["data"]: d for d in ds}
        celulas = []
        for c in colunas:
            d = por.get(c) or {"data": c, "estado": "fora", "hoje": c == hoje}
            if d["estado"] == "antes":            # sem nada para abrir: o tracejado de fora, com o porquê
                d = {**d, "estado": "fora"}
                celulas.append({**d, "texto": ROTULO["antes"], "abre": False})
                continue
            celulas.append({**d, "texto": _texto_do_dia(d) if d["estado"] != "fora" else ROTULO["fora"],
                            "abre": c in por})
        vermelhos = sum(1 for x in celulas if x["estado"] == "vermelho" and not x.get("hoje"))
        if f.get("vermelho") and not vermelhos:
            continue
        liberados = [e for e in reg["eventos"] if e.get("evento") == "excecao_cpf"
                     and (_dia(e.get("ate")) or date.min) >= hoje]
        na_janela = _nomes_do_envio([a for a in reg["apr"] if _dia(a.get("data_liberacao")) in colunas],
                                    [e for e in reg["epi"] if _dia(e.get("data")) in colunas])
        sem = {osg._sem_acento(n) for n in na_janela if not osg.tem_integracao(n, aprovados)}
        out.append({**o, "celulas": celulas, "contagens": osg.contagens(ds, reg["eventos"]), "vermelhos": vermelhos,
                    "sem_integracao": len(sem),
                    "liberados": len(liberados), "a_levar": len(osg.dias_para_a_nota(ds, reg["eventos"])),
                    # a busca da barra filtra enquanto se digita, no navegador (o modelo do Histórico de OS)
                    "busca": " ".join(_sem_acento(o[c]) for c in ("numero", "usina", "servico", "empresa") if o[c])})
    return sorted(out, key=lambda x: (-x["vermelhos"], _sem_acento(x["usina"]), x["numero"]))


def _opcoes(radar: dict) -> dict:
    abertas = [o for o in osg.oss_do_radar(radar) if o["aberta"]]
    out = {}
    for k, c in (("fornecedor", "empresa"), ("usina", "usina"), ("servico", "servico")):
        grafias: dict = {}
        for o in abertas:
            if o[c]:
                g = grafias.setdefault(_chave(o[c]), {})
                g[o[c]] = g.get(o[c], 0) + 1
        # uma opção por chave, com a grafia mais usada (no empate, a que não é toda maiúscula)
        out[k] = sorted((min(g, key=lambda v: (-g[v], v.isupper(), v)) for g in grafias.values()), key=_sem_acento)
    return out


def _pagina(erro: str | None = None, status: int = 200):
    radar, sso, erro_radar, aviso_sso = _ler()
    filtros = {k: request.args.get(k, "") for k in ("fornecedor", "usina", "servico", "vermelho")}
    hoje = _hoje()
    per = periodo(request.args, hoje)
    itens = linhas(radar, sso, hoje, filtros, per["colunas"]) if radar is not None and sso is not None else []
    return render_template("zeladoria/seguranca_os.html", torre=TORRE, tela=TORRE.tela("seguranca-os"), itens=itens,
                           opcoes=_opcoes(radar) if radar is not None else {}, filtros=filtros, erro=erro,
                           erro_radar=erro_radar, aviso_sso=tente_de_novo(aviso_sso) if aviso_sso else None,
                           ok=request.args.get("ok"), hoje=hoje, busca=request.args.get("q", ""),
                           colunas=per["colunas"], periodo=per, periodos=PERIODOS, padrao=str(JANELA),
                           rotulo=ROTULO, libera_max=LIBERA_DIAS_MAX, cobra_desde=osg.COBRA_DESDE, semana=SEMANA), status


@bp.route("/seguranca-os")
def seguranca_os():
    return _pagina()


def _do_dia(sso: dict, o: dict, d: date, hoje: date) -> dict:
    """O que foi enviado num dia de uma OS, com as fotos pelo link assinado do SSO."""
    reg = osg.registros(sso, o["numero"])
    ds = osg.dias(o, reg["apr"], reg["rdo"], reg["epi"], reg["eventos"], hoje)
    item = next((x for x in ds if x["data"] == d), None)
    no_dia = {"apr": [a for a in reg["apr"] if _dia(a.get("data_liberacao")) == d],
              "rdo": [r for r in reg["rdo"] if _dia(r.get("data")) == d],
              "epi": [e for e in reg["epi"] if _dia(e.get("data")) == d],
              "eventos": [e for e in reg["eventos"] if _dia(e.get("data")) == d
                          and e.get("evento") in ("justificativa", "excecao_apr")]}
    app = current_app._get_current_object()
    no_dia = SA.assinadas(app, no_dia, SAPI._base_absoluta())
    for a in no_dia["apr"]:
        a["_assinaturas"] = [s.get("nome") for s in osg._json(a.get("assinaturas")) or [] if isinstance(s, dict)]
        a["_desvios"] = [u for u in osg._json(a.get("desvios_urls")) or [] if isinstance(u, str)]
        a["_nao_conformes"] = [k for k, v in (osg._json(a.get("riscos")) or {}).items() if v == "nao_conforme"]
        a["_recebida"] = _hora_br(a.get("criado_em")) if a.get("criado_em") else None
    aprovados = osg.nomes_aprovados(sso)
    sem = {n for n in _nomes_do_envio(no_dia["apr"], no_dia["epi"]) if not osg.tem_integracao(n, aprovados)}
    for r in no_dia["rdo"]:
        r["_fotos"] = [x for x in osg._json(r.get("fotos")) or [] if isinstance(x, dict) and x.get("url")]
        r["_videos"] = [x for x in osg._json(r.get("videos")) or [] if isinstance(x, dict) and x.get("url")]
        r["_outro_dia"] = sorted({x for x in osg._json(r.get("fotos_datas")) or [] if _dia(x) and _dia(x) != d})
    for e in no_dia["epi"]:
        e["_faltam"] = [i for i in osg._json(e.get("itens")) or [] if isinstance(i, dict) and i.get("status") == "nao_possui"]
    pode_liberar = (not no_dia["apr"] and d < hoje and (hoje - d).days <= APR_ATRAS_MAX
                    and d not in reg["liberadas"])
    return {"item": item, **no_dia, "pode_liberar": pode_liberar, "liberada": bool(item and item.get("liberada")),
            "sem_integracao": sem}


@bp.route("/seguranca-os/<numero>/<data>")
def seguranca_os_dia(numero: str, data: str):
    d = _dia(data)
    if not d or len(data) != 10:
        abort(404)
    # ?parcial=1: só o miolo, para a gaveta do mural (seguranca_os.js); sem JavaScript, a página inteira
    modelo = "zeladoria/_seguranca_os_dia.html" if request.args.get("parcial") else "zeladoria/seguranca_os_dia.html"
    radar, sso, erro_radar, aviso_sso = _ler()
    if radar is None or sso is None:
        return render_template(modelo, torre=TORRE, o=None, d=d, erro=tente_de_novo(erro_radar or aviso_sso)), 503
    o = osg.os_do_radar(radar, numero)
    if not o:
        abort(404)
    hoje = _hoje()
    return render_template(modelo, torre=TORRE, o=o, d=d, dia=_do_dia(sso, o, d, hoje), erro=None, hoje=hoje,
                           motivos=ST.MOTIVOS, texto=_texto_do_dia, apr_atras=APR_ATRAS_MAX)


def _os_aberta(numero: str):
    """(os, erro, status) da OS aberta no Radar."""
    try:
        radar = leitura.estado(current_app.config)["abas"]
    except leitura.CopiaAusente as e:
        return None, f"O Radar não abriu agora ({e}). Tente de novo.", 503
    o = osg.os_do_radar(radar, numero)
    if not o or not o["aberta"]:
        return None, f"A OS {numero or '?'} não está aberta no Radar.", 400
    return o, None, 200


@bp.route("/seguranca-os/liberar-cpf", methods=["POST"])
def seguranca_os_liberar_cpf():
    """Libera um CPF sem integração aprovada para uma OS, por 1 a 7 dias (o HMAC do CPF, nunca o CPF)."""
    if de_outro_site():
        abort(403)
    f = request.form
    numero, cpf = osg.so_digitos(f.get("numero")), osg.so_digitos(f.get("cpf"))
    motivo = " ".join(str(f.get("motivo") or "").split())[:MOTIVO_MAX]
    try:
        dias = int(str(f.get("dias") or "").strip())
    except ValueError:
        dias = 0
    if len(cpf) != 11:
        return _pagina("O CPF precisa dos 11 números.", 400)
    if not 1 <= dias <= LIBERA_DIAS_MAX:
        return _pagina(f"A liberação vale de 1 a {LIBERA_DIAS_MAX} dias.", 400)
    if not motivo:
        return _pagina("Diga o motivo da liberação (por exemplo, integração feita e esperando a aprovação).", 400)
    o, erro, status = _os_aberta(numero)
    if erro:
        return _pagina(erro, status)
    hoje = _hoje()
    ate = hoje + timedelta(days=dias - 1)
    erro = gravar_evento({"id": str(uuid.uuid4()), "os_link": numero, "data": hoje.isoformat(), "evento": "excecao_cpf",
                          "cpf_hmac": osg_rotas.cpf_hmac_de(cpf), "ate": ate.isoformat(), "texto": motivo,
                          "por": _quem()})
    if erro:
        return _pagina(*erro)
    return redirect(url_for(".seguranca_os", ok=f"CPF liberado na OS {numero} até {ate:%d/%m}."), 303)


@bp.route("/seguranca-os/liberar-apr", methods=["POST"])
def seguranca_os_liberar_apr():
    """Libera a APR de um dia anterior de uma OS (o link aceita aquele dia uma vez; o dia fica marcado para sempre)."""
    if de_outro_site():
        abort(403)
    f = request.form
    numero, d = osg.so_digitos(f.get("numero")), _dia(f.get("data"))
    motivo = " ".join(str(f.get("motivo") or "").split())[:MOTIVO_MAX]
    hoje = _hoje()
    if not d:
        return _pagina("Informe o dia da APR.", 400)
    if d >= hoje:
        return _pagina("A APR de hoje não precisa de liberação: o terceiro manda pelo link.", 400)
    if (hoje - d).days > APR_ATRAS_MAX:
        return _pagina(f"Só se libera a APR dos últimos {APR_ATRAS_MAX} dias.", 400)
    if not motivo:
        return _pagina("Diga o motivo da liberação (por exemplo, celular sem bateria).", 400)
    o, erro, status = _os_aberta(numero)
    if erro:
        return _pagina(erro, status)
    try:
        g = SG.do_app(current_app.config)
    except SG.ForaDoAr as e:
        return _pagina(tente_de_novo(f"A liberação não foi gravada: {e}"), 503)
    with g._trava:
        reg = osg.registros(g.estado["abas"], numero)
        if d in reg["dias_apr"]:
            return _pagina(f"O dia {d:%d/%m} já tem APR nesta OS.", 400)
        if d in reg["liberadas"]:
            return _pagina(f"O dia {d:%d/%m} já está liberado e espera a APR.", 400)
        erro = gravar_evento({"id": str(uuid.uuid4()), "os_link": numero, "data": d.isoformat(),
                              "evento": "excecao_apr", "texto": motivo, "por": _quem()}, g)
    if erro:
        return _pagina(*erro)
    return redirect(url_for(".seguranca_os_dia", numero=numero, data=d.isoformat()), 303)
