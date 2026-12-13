"""Comando › Visão gerencial (teste), 19/11/2026: a página e o dados.json dela.

Levi, 19/11/2026, depois de aprovar o desenho em mockup com dado real: "tá massa! sobe como Visão gerencial (teste)". O
que a tela é, a nota de cumprimento do contrato e o que fica fora dela estão em `nexus/comando/gerencial.py` (puro) e no
`nexus/comando/CLAUDE.md`. Aqui só se juntam as fontes, cada uma na cópia que a tela dona já usa:

- as usinas, a meta, o PR e as OS: a conta do Usinas 360° › Usinas (`_usinas_montadas`) e a Visão do responsável;
- a disponibilidade e a meta dos meses fechados: o mês a mês do prontuário (`prontuario_dados._de_todas`);
- as rondas do mês fechado: o fechamento guardado (`nexus_atividade_mes`);
- a saúde de cada usina: a pontuação do dossiê do cliente (`dossie_cliente.pontuar`);
- o valor mensal, a vigência e a garantia de disponibilidade: o Comando › Contratos (`contratos/edicao.visao`, só leitura).

Só para quem é da Grid (o cliente não abre: a tela tem o valor dos contratos). Fonte que não abre vira aviso na tela, e o
resto vale. O nome do gestor do contrato não sai daqui (o dados.json não leva pessoa).
"""
import logging
import threading
import time

from flask import current_app, jsonify, render_template, request

from . import TORRE, bp
from .contratos_tela import _so_interno

_log = logging.getLogger(__name__)
COPIA_S = 60
# a cópia mais velha que isto é "velha": o pedido espera a conta nova por ESPERA_S (com as fontes quentes ela leva menos
# que isso) e, se não der, devolve a velha dizendo que é velha, e a tela oferece a nova quando ela chegar
VELHA_S = 300
ESPERA_S = 1.5
TENTAR_DEPOIS_S = 30        # depois de a conta por trás falhar, quanto se espera para tentar de novo
_REFAZENDO: dict = {"thread": None}


def _f(v):
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _contratos(hoje):
    """(o `edicao.visao` do Comando › Contratos, None) ou (None, o aviso) quando ele não abre: a tela segue sem os valores."""
    from ...contratos import edicao as E
    from .contratos_tela import _base
    try:
        base = _base()
        if not base["itens"]["cliente"]:
            return None, "os contratos (a carga inicial não está neste servidor)"
        return E.visao(base, E.aplicar(base, E.abrir(E.ler_banco())), hoje, [], None, False), None
    except Exception:            # noqa: BLE001 — o Contratos fora do ar não derruba o portfólio: os valores somem e a tela diz
        _log.exception("Visão gerencial: o Comando › Contratos não abriu")
        return None, "os contratos (o valor mensal e a garantia de disponibilidade)"


def _usinas(hoje) -> tuple[list[dict], list[str]]:
    """Uma por usina mobilizada, no formato do `gerencial.montar`, e o que ficou de fora."""
    from ...campo import visao
    from ...comando import carteira_ia as CI
    from ...comando import dossie_cliente as DC
    from ...comando import gerencial as G
    from ...comando import prontuario as PR
    from ...dados import fato_atividade_mes as AM
    from . import _carteira_ia, _usinas_montadas
    from .prontuario_dados import _de_todas
    m = _usinas_montadas()
    lei = _de_todas()
    d = lei.dados or {}
    avisos = list(m.get("avisos") or []) + list((d.get("erros") or {}).values())
    if lei.erro:
        avisos.append(f"o histórico das usinas ({lei.erro})")
    if m.get("erro"):
        avisos.append(f"a Visão do responsável ({m['erro']})")
    dz = _carteira_ia()
    brutos, mes_txt = dz.get("brutos") or {}, dz.get("mes") or "mês"
    da_visao = {u.get("usina_id"): u for u in (m.get("visao") or {}).get("usinas") or []}
    metas, disps, ms = d.get("metas") or {}, d.get("disps") or {}, G.meses(hoje)
    try:
        rondas, meses_fato = AM.rondas_por_mes(visao._livro(AM.LIVRO, AM.ABA) if any(not x["atual"] for x in ms) else [])
    except Exception:            # noqa: BLE001 — sem o fechamento guardado, as rotinas do mês fechado ficam fora da nota
        _log.exception("Visão gerencial: o fechamento guardado (nexus_atividade_mes) não abriu")
        rondas, meses_fato = {}, set()
        avisos.append("o fechamento guardado dos meses (as rondas do mês fechado)")
    out = []
    for l in m.get("linhas") or []:
        uid, nome = l.get("usina_id"), CI._t(l.get("usina"))
        if not uid or not nome:
            continue
        vu = da_visao.get(uid) or {}
        man, dias = vu.get("manutencao") or {}, PR._int((vu.get("ronda") or {}).get("dias"))
        nunca = dias is not None and dias >= 999            # 999 é a marca de "nunca teve ronda" da Visão
        # a usina sem cobrança de ronda (Levi, 11/12/2026: a E1) não tem a ronda na nota, nem no mês vigente nem no
        # fechado: a marca da Visão (`responsaveis.montar`) ou, sem a linha dela, o cliente pela mesma regra
        rv = vu.get("ronda") or {}
        cobrada = rv["cobrada"] if "cobrada" in rv else visao.cobra_ronda(l.get("cliente") or "", nome)
        prog, semana = PR._int(man.get("passada_prog")) or 0, str(man.get("passada") or "")
        meses = {}
        for x in ms:
            mid = x["id"]
            dd = (disps.get(mid) or {}).get(uid) or {}
            mes_id = int(mid[:4]) * 100 + int(mid[5:7])
            mt = (metas.get(mes_id) or {}).get(uid) or {}
            # a geração e a meta em kWh (22/11/2026): a energia que o contrato expurga se soma a elas
            kwh = {"prod_kwh": _f(mt.get("prod_kwh")), "meta_kwh": _f(mt.get("meta_kwh")),
                   # e a potência e os dias da disponibilidade: a geração média da usina nas horas de sol do mês
                   "pot_kwp": _f(dd.get("pot_kwp")), "dias": _f(dd.get("dias"))}
            if x["atual"]:
                meses[mid] = {"meta": _f(l.get("atingimento")), "pr": _f(l.get("pr")), "pr_prev": _f(l.get("pr_meta")),
                              "disp": _f(dd.get("disp")), **kwh}
                continue
            meses[mid] = {"meta": _f(mt.get("atingimento")), "pr": _f(mt.get("pr")), "pr_prev": _f(mt.get("pr_meta")),
                          "disp": _f(dd.get("disp")), **kwh,
                          # o mês que o fato tem é zero de verdade para a usina sem ronda; o que ele não tem, None
                          "rondas": AM.rondas_do_mes(rondas, meses_fato, uid, mes_id)}
        out.append({
            "uid": uid, "usina": nome, "cliente": l.get("cliente") or "", "codigo": l.get("codigo") or "", "mwp": _f(l.get("mwp")),
            "pontos": DC.pontuar(brutos[nome], mes_txt)[0] if nome in brutos else None,
            "ronda_dias": None if nunca else dias, "nunca_rondada": nunca, "ronda_cobrada": cobrada,
            "plano_pct": _f(man.get("passada_pct")) if prog else None,
            "plano_txt": (f"{PR._int(man.get('passada_feitas')) or 0} de {prog} tarefas do plano"
                          + (f" · {semana.split('-')[-1]}" if semana else "")) if prog else "",
            "os_abertas": l.get("os_abertas"),
            "os_urgentes": sum(1 for o in man.get("os_nao_iniciadas") or [] if isinstance(o, dict) and o.get("urgente")),
            "os_atrasadas_n": PR._int(man.get("atrasadas_os")) or 0, "mais_antiga_d": PR._int(man.get("maior_atraso")),
            "meses": meses})
    return out, avisos


def _expurgos(hoje) -> tuple[dict, list[str]]:
    """O que o Nexus registra e os contratos podem expurgar (22/11/2026; a conta em `nexus/comando/expurgos.py`), por mês
    do filtro e por usina: a queda da rede pelas OS de religamento que a plataforma publica (`falhas_performance ·
    disponibilidade_os`, a mesma ligação pelo nome da disponibilidade) e a limitação imposta pelo cadastro de Performance ›
    Limitações. Fonte que não abre vira aviso, e a nota segue sem o expurgo dela."""
    from datetime import datetime, timedelta
    from ...campo import limitacoes as L
    from ...campo import responsaveis as R
    from ...campo import visao
    from ...comando import expurgos as EXP
    from ...comando import gerencial as G
    ms, out, avisos = G.meses(hoje), {"rede": {}, "limitacao": {}}, []
    tz = L._BRT
    janelas = {}
    for x in ms:
        ini = datetime(int(x["id"][:4]), int(x["id"][5:7]), 1, tzinfo=tz)
        prox = (ini + timedelta(days=32)).replace(day=1)
        janelas[x["id"]] = (ini, datetime(hoje.year, hoje.month, hoje.day, tzinfo=tz) if x["atual"] else prox)
    try:
        from ...cos import normalizacoes_banco as NB
        # a queda é a OS de religamento que o COS ligou à geração parada (Levi, 22/11/2026: "vai contar lá"): as
        # ocorrências normalizadas e as ainda abertas
        cos = visao._livro(NB.LIVRO, NB.ABA) + visao._livro(NB.LIVRO, NB.ABA_ABERTAS)
        nomes = R.Nomes(visao._Base())
        linhas_os, linhas_dia = visao._livro(R.LIVRO_DISP, R.ABA_DISP_OS), visao._livro(R.LIVRO_DISP, R.ABA_DISP)
        for mid, (ini, fim) in janelas.items():
            out["rede"][mid] = EXP.rede_por_usina(cos, linhas_os, linhas_dia, mid, ini, fim,
                                                  lambda n, f: nomes.usina(n, fracttal=f)[0])
    except Exception:            # noqa: BLE001 — sem o COS ou as OS da disponibilidade, a queda da rede não sai da conta
        _log.exception("Visão gerencial: as ocorrências do COS ou as OS da disponibilidade (expurgo da rede) não abriram")
        avisos.append("as ocorrências do COS e as OS de religamento (o expurgo da queda da rede)")
    try:
        lido = L.ler()
        if lido.get("erro"):
            raise RuntimeError(lido["erro"])
        lista = L.vigentes(lido)
        for mid, (ini, fim) in janelas.items():
            out["limitacao"][mid] = EXP.limitacao_por_usina(lista, ini, fim)
    except Exception:            # noqa: BLE001 — sem o cadastro, a limitação imposta não sai da conta
        _log.exception("Visão gerencial: o cadastro das limitações (expurgo da limitação imposta) não abriu")
        avisos.append("o cadastro das limitações de potência (o expurgo da limitação imposta)")
    return out, avisos


@bp.route("/visao-gerencial")
def visao_gerencial():
    """A página: o JavaScript pede o dados.json e desenha o portfólio, o parque do cliente e a nota da usina."""
    _so_interno()
    return render_template("comando/gerencial.html", torre=TORRE, tela=TORRE.tela("visao-gerencial"))


_ORDEM_SEV = {"critico": 0, "atencao": 1, "info": 2}


def _sem_a_usina(titulo: str, usina: str) -> str:
    """"Usina X: CAB1 sem comunicação" vira "CAB1 sem comunicação": na tela da usina, o nome dela já está no alto."""
    pre = f"{usina}: "
    return titulo[len(pre):] if usina and titulo.startswith(pre) and len(titulo) > len(pre) else titulo


@bp.route("/visao-gerencial/usina/<int:uid>/insights.json")
def visao_gerencial_insights(uid: int):
    """O que o Nexus Insights aponta AGORA na usina, para a tela da usina juntar com a nota do contrato (19/11/2026, Levi:
    "clicando na usina, eu queria que a informação fosse uma mescla do que a gente tem agora com o que a gente tem no Nexus
    Insights"). Os insights vivos (não concluídos) da usina, do mais grave para o menos, com o que a regra viu, o que
    fazer, a torre dona e com quem está; o resto (responder, assumir, a conversa) fica no Nexus Insights, aberto pelo
    `abrir`. A janela é sempre AGORA: o filtro de mês da tela vale para a nota, não para os insights."""
    from urllib.parse import quote

    from ...comando import regras as RG
    from ...prefixo import na_raiz
    from . import ES, MO, PD, _com_estado, _meu_hmac, _nomes_das_torres, _usinas_montadas, _ve_o_insight
    _so_interno()
    m = _usinas_montadas()
    vivos = [i for i in (m.get("vivos") or {}).get(uid) or [] if _ve_o_insight(i)]
    lista = _com_estado(vivos, ES.atual(), _meu_hmac(), MO.torres_da_pessoa(), peds=PD.por_objeto(PD.atual()))
    nomes = _nomes_das_torres()
    out = []
    for i in sorted(lista, key=lambda x: (_ORDEM_SEV.get(x["sev"], 9), x.get("regra") or "", x["id"])):
        if i["pedidos"]:
            com_quem = ", ".join(f"{p['nome']}: {p['sit_rotulo'] if p.get('situacao') in ('atrasado', 'hoje') else p['rotulo']}"
                                 for p in i["pedidos"])
        elif i["estado"] == "assumiu":
            com_quem = "Com você" if i["meu"] else (f"Com {i['por']}" if i["por"] else "Assumido")
        else:
            com_quem = "Ninguém avisado"
        out.append({"id": i["id"], "regra": i["regra"], "regra_nome": i["regra_nome"], "sev": i["sev"],
                    "sev_rot": i["sev_rot"], "sev_tom": i["sev_tom"], "titulo": _sem_a_usina(i.get("titulo") or "", i.get("usina") or ""),
                    "torre_nome": nomes.get(i.get("torre"), i.get("torre") or ""), "evid": list(i.get("evid") or [])[:6],
                    "acao": i.get("acao") or "", "link": na_raiz(i["link"]) if i.get("link") else "",
                    "abrir": na_raiz("/t/comando/insights") + f"?abrir={quote(i['id'], safe='')}#ins-{i['id'].replace(':', '-')}",
                    "com_quem": com_quem, "estado": i["estado"]})
    resp = jsonify({"ok": True, "janela": "agora", "calculando": bool(m.get("insights_calculando")), "insights": out,
                    "contas": {k: sum(1 for x in out if x["sev"] == k) for k in RG.SEVERIDADES}})
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/visao-gerencial/dados.json")
def visao_gerencial_dados():
    """O portfólio de agora: clientes, usinas, o contrato de cada cliente e a nota de cada usina em cada mês do filtro.

    O pedido NÃO espera a conta (12/12/2026, Levi: "A parte de ler portfólio eu acho que está demorando muito, a gente
    poderia melhorar"). Medido no banco real, num processo novo: a conta fria leva 23 s no PC (a Visão do responsável
    12,4 s e 130 leituras do banco; o mês a mês do prontuário 9,5 s e 58 leituras) e 0,33 s com as fontes quentes; e a
    cópia de 1 minuto fazia quem chegasse depois dela esperar a conta inteira, no pedido. Agora sai NA HORA a cópia que
    há (`dados_gerencial_sem_esperar`) e a nova se faz por trás; a cópia velha (mais de 5 min) ainda espera a nova por
    1,5 s e, se ela não vier, sai marcada `velho` (a tela diz de quando é o dado e oferece a leitura nova quando chega);
    sem cópia nenhuma (o Nexus acabou de subir) a resposta é `montando` e a tela pede de novo sozinha.
    `?nivel=portfolio` = só o que a capa do portfólio desenha (o Início do administrador, `gerencial.so_o_portfolio`).
    `?aquecer=1` = a pré-carga depois do deploy: faz a conta, espera por ela e não devolve o corpo (204)."""
    from ...comando import gerencial as G
    _so_interno()
    if request.args.get("aquecer"):
        dados_gerencial()
        return "", 204
    d = dados_gerencial_sem_esperar(ESPERA_S)
    if d is None:
        resp = jsonify({"ok": False, "montando": True})
    else:
        if request.args.get("nivel") == "portfolio":
            d = G.so_o_portfolio(d)
        resp = jsonify(dict(d, velho=True) if _velha() else d)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _velha() -> bool:
    """A cópia que há foi feita há mais de VELHA_S (a conta nova está por trás e ainda não chegou)."""
    copia = current_app.extensions.get("nexus_gerencial") or {}
    return bool(copia.get("dados")) and time.time() - copia.get("feita", 0) > VELHA_S


def dados_gerencial() -> dict:
    """O portfólio de agora (`gerencial.montar`), na cópia de 1 minuto por aplicação: a conta junta cinco fontes (1,5 s
    com todas quentes, medido na bancada em 19/11/2026) e não muda de pessoa para pessoa (não leva nome nem o que cada um
    pode editar). O Comando › Nexus Insights lê a mesma cópia (19/11/2026), sem o valor dos contratos."""
    from ...campo import visao
    from ...comando import gerencial as G
    copia = current_app.extensions.setdefault("nexus_gerencial", {})
    if not copia.get("dados") or time.time() - copia.get("ts", 0) > COPIA_S:
        agora = visao._agora()
        usinas, avisos = _usinas(agora.date())
        contratos, aviso = _contratos(agora.date())
        if aviso:
            avisos.append(aviso)
        expurgos, avisos_exp = _expurgos(agora.date())
        feita = time.time()
        copia.update(dados=G.montar(usinas, contratos, agora.date(), agora.strftime("%d/%m/%Y às %H:%M"),
                                    avisos + avisos_exp, expurgos=expurgos), ts=feita, feita=feita)
    return copia["dados"]


def dados_gerencial_sem_esperar(espera_s: float = 0.0) -> dict | None:
    """A cópia do portfólio sem segurar o pedido (19/11/2026, para o Comando › Nexus Insights; desde 12/12/2026 também o
    dados.json da própria Visão gerencial e o Início do administrador). Logo depois do deploy das 14:29 de 19/11 o Levi
    abriu a tela e o portfólio ficou em "Lendo o portfólio…" até a conta fria terminar ("a tela mudou do nada, cadê os
    clientes?"; carregou depois). Como o motor dos insights (`motor.sem_esperar`): com a cópia em dia, ela; vencida, ela
    mesma na hora e a nova se faz por trás; sem cópia (o Nexus acabou de subir), a conta começa por trás e volta None, e
    a tela diz que está montando e pede de novo sozinha. `espera_s`: a cópia VELHA (mais de VELHA_S) espera a nova por
    esse tempo antes de sair; a que só venceu sai na hora."""
    if current_app.config.get("TESTING"):
        return dados_gerencial()
    copia = current_app.extensions.setdefault("nexus_gerencial", {})
    if copia.get("dados") and time.time() - copia.get("ts", 0) <= COPIA_S:
        return copia["dados"]
    if time.time() < copia.get("tentar_depois", 0):      # a conta por trás acabou de falhar: não se tenta a cada pedido
        return copia.get("dados")
    velha = _velha()
    t = _refazer_por_tras()
    if espera_s and velha:
        t.join(espera_s)
    return copia.get("dados")


def copia_na_hora(app) -> tuple[dict | None, bool]:
    """A cópia do portfólio que JÁ existe, sem conta nenhuma na frente de quem pede: (os dados ou None, é velha?).
    O Início do administrador a leva dentro da página (13/12/2026, Levi: "sobre o início, ele já tem que vir
    carregado"): com ela, a capa nasce desenhada, sem "Lendo o portfólio". Vencida ou ausente, a conta nova começa por
    trás, como no dados.json; nos testes nada começa sozinho."""
    with app.app_context():
        copia = current_app.extensions.get("nexus_gerencial") or {}
        dados = copia.get("dados")
        vencida = not dados or time.time() - copia.get("ts", 0) > COPIA_S
        if vencida and not app.config.get("TESTING") and time.time() >= copia.get("tentar_depois", 0):
            _refazer_por_tras()
        return dados, _velha()


def aquecer(app, espera_s: float = 180.0) -> bool:
    """A cópia do portfólio refeita agora, por trás (a ronda do `inicio/quente.py`: ao subir e de 15 em 15 min). Em
    dia, fica; vencida, é a mesma conta de uma thread só do `_refazer_por_tras`, e quem chamou espera por ela (até
    `espera_s`) para a ronda não passar ao próximo com esta ainda rodando. True = refez."""
    with app.app_context():
        copia = current_app.extensions.setdefault("nexus_gerencial", {})
        if copia.get("dados") and time.time() - copia.get("ts", 0) <= COPIA_S:
            return False
        _refazer_por_tras().join(espera_s)
        return True


def _refazer_por_tras() -> threading.Thread:
    """A conta nova numa thread só (quem chega com ela rodando não começa outra). Não entra na fila de subida
    (`casca/subida.py`): nasce do pedido de uma pessoa, que está olhando a tela, e pedido de pessoa não espera a vez."""
    t = _REFAZENDO["thread"]
    if t is not None and t.is_alive():
        return t
    app = current_app._get_current_object()

    def rodar():
        with app.app_context():
            try:
                app.extensions.setdefault("nexus_gerencial", {})["ts"] = 0      # vencida: a `dados_gerencial` refaz
                dados_gerencial()
            except Exception:    # noqa: BLE001 — a tela segue com a cópia velha, ou dizendo que está montando
                _log.exception("Visão gerencial: a conta por trás falhou")
                app.extensions.setdefault("nexus_gerencial", {})["tentar_depois"] = time.time() + TENTAR_DEPOIS_S
    t = threading.Thread(target=rodar, name="nexus-gerencial", daemon=True)
    _REFAZENDO["thread"] = t
    t.start()
    return t
