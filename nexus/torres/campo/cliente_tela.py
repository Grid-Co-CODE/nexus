"""A tela Visão do cliente da Usinas 360° (fase 1, 05/11/2026): só a rota. A conta mora em `nexus/campo/visao_cliente.py`.

Fica num módulo à parte, importado no fim do `__init__` da torre, porque precisa do `bp` e da `TORRE` (como as
Ocorrências). A fase 1 é para a Grid, com o login de hoje: escolhe-se o cliente e a tela mostra a síntese das usinas
dele. Cada fonte que não responde fica "sem leitura" na tela, com o aviso, e o resto vale.
"""
import logging
from datetime import timedelta

from flask import current_app, redirect, render_template, request, session, url_for  # noqa: F401  (session: o modo do cliente)

from ...campo import disponibilidade_cliente as DC
from ...campo import responsaveis as campo_resp
from ...campo import visao
from ...campo import visao_cliente as VC
from ...dados import fatos as D
from ...prefixo import na_raiz
from . import TORRE, bp

_log = logging.getLogger("nexus.campo")


def _fontes(b, uids: set, hoje, mes=None, cliente="") -> tuple[dict, dict]:
    """As fontes da síntese, cada uma por conta própria: {nome: dado por usina, ou None} e {nome: o erro}. `mes` = o do topo
    (o 1º dia; sem ele, o corrente), que só a disponibilidade usa: o resto é de agora."""
    cfg = current_app.config
    fontes, erros = {}, {}
    # o tempo real (a ponte só de leitura)
    tr = VC.ler_tempo_real(cfg)
    if tr["erro"]:
        fontes["tempo_real"], erros["tempo_real"] = None, tr["erro"]
    else:
        todas = VC.juntar_tempo_real(tr["usinas"], campo_resp.Nomes(b))
        fontes["tempo_real"] = {uid: r for uid, r in todas.items() if uid in uids}
    fontes["tempo_real_ts"] = tr.get("cache_ts") or ""
    # os chamados de EQUIPAMENTO (16/12/2026, Levi: "Troca os chamados na distribuidora por chamados mesmo, chamados em
    # equipamentos"): o quadro de Garantias, pela cópia que o OS Creator guarda (`campo/chamados_do_cliente.py`). Os
    # chamados à distribuidora saíram do Comando do cliente: o `chamados` vazio deixa a conta dele de fora, sem aviso
    fontes["chamados"] = {}
    try:
        from ...campo import chamados_do_cliente as CDC
        lc = CDC.ler(current_app._get_current_object())
        if not lc["ok"]:
            raise RuntimeError(lc["motivo"])
        cartoes, _sem = CDC.do_cliente(lc["cartoes"], uids, campo_resp.Nomes(b), CDC._catalogo(), CDC.usinas_por_os())
        fontes["chamados_eq"] = {"por_usina": CDC.por_usina(cartoes), "numeros": CDC.numeros(cartoes)}
    except Exception as e:      # noqa: BLE001 — sem o quadro de chamados, o resto vale
        fontes["chamados_eq"], erros["chamados_eq"] = None, str(e)[:160]
    # as OS abertas (as tarefas das OS do Fracttal no banco)
    try:
        from ...dados import fato_tarefa_os as FT
        tarefas = visao._livro(FT.LIVRO, FT.ABA)
        if not tarefas:
            raise RuntimeError("as OS do Fracttal ainda não chegaram ao banco")
        os_chamado = {D._id(r.get("os")) for r in visao._livro(campo_resp.LIVRO_CHAMADOS, campo_resp.ABA_CHAMADOS)}
        fontes["os"] = VC.os_por_usina([t for t in tarefas if D._id(t.get("usina_id")) in uids],
                                       os_chamado - {None}, hoje)
    except Exception as e:      # noqa: BLE001
        fontes["os"], erros["os"] = None, str(e)[:160]
    # a próxima visita (a programação do PCM, a semana corrente e a próxima)
    try:
        from ...dados.calendario import data_id
        segunda = hoje - timedelta(days=hoje.weekday())
        prog = campo_resp._programacao_recente({data_id(segunda), data_id(segunda + timedelta(days=7))})
        agora = visao._agora()           # já em Brasília
        fontes["visitas"] = {uid: v for uid, v in VC.visitas_por_usina(prog, hoje, f"{agora:%H:%M}").items()
                             if uid in uids}
        fontes["agenda"] = {uid: v for uid, v in VC.agenda_de_hoje(prog, hoje, f"{agora:%H:%M}").items()
                            if uid in uids}
    except Exception as e:      # noqa: BLE001
        fontes["visitas"], fontes["agenda"], erros["visitas"] = None, None, str(e)[:160]
    # a disponibilidade do mês, das ocorrências do COS (22/12/2026, Levi: "Uma coluna de disponibilidade")
    try:
        fontes["disp"], erro = DC.para_o_comando(cfg, b, uids, mes or hoje.replace(day=1), visao._agora(), cliente)
        if erro:
            erros["disp"] = erro
    except Exception as e:      # noqa: BLE001
        _log.warning("disponibilidade do cliente: não consegui montar (%s: %s)", type(e).__name__, str(e)[:160])
        fontes["disp"], erros["disp"] = None, type(e).__name__
    return fontes, erros


# a ordem da legenda do mapa: a pior primeiro
_TONS_DO_MAPA = ("critico", "alerta", "ok", "neutro")


def _fora_do_estado(lat: float, lon: float, uf: str) -> bool:
    """A coordenada do cadastro cai em outro estado, longe da divisa do dela? (22/12/2026: a Goytacazes 1, do RJ, tem uma
    coordenada do Ceará; 1 de 175 usinas.) Sem o contorno, ou sem o estado no cadastro, não há como dizer: não."""
    from ...performance.clima import mapa as ME
    from ...campo.equipe import situacao as SI
    achada = SI.uf_do_ponto(lat, lon)
    if not uf or achada in (None, uf):
        return False
    dela = next((e for e in ME.estados() if e.sigla == uf), None)
    return dela is not None and min(SI.km_da_borda(lon, lat, p) for p in dela.poligonos) > SI.FOLGA_UF_KM


def _mapa(linhas: list[dict]) -> dict | None:
    """O mapa das usinas do cliente (22/12/2026): {"pontos", "legenda", "fora"}, ou None sem nenhuma posição. O ponto leva
    a posição já no plano do desenho do COS (`cos.mapa.plano`, uma casa), nunca a latitude e a longitude; a usina sem
    coordenada no cadastro, ou com a de outro estado, vai em `fora`, pelo nome, para a tela dizer que ela falta no desenho
    e não na carteira."""
    from ...cos import mapa as MC
    from ...campo import mapa_responsaveis as MR
    try:
        onde, _erro = MR.coordenadas()
    except Exception as e:      # noqa: BLE001 — sem as posições o Comando abre sem o mapa
        _log.warning("mapa do cliente: sem as posições (%s)", type(e).__name__)
        onde = {}
    pontos, fora, rotulos = [], [], {}
    for x in linhas:
        c = onde.get(str(x["usina_id"]))
        if c and _fora_do_estado(*c[:3]):
            _log.warning("mapa do cliente: a coordenada da usina %s no cadastro cai fora do estado dela", x["usina_id"])
            c = None
        if not c:
            fora.append(x["usina"])
            continue
        px, py = MC.plano(c[0], c[1])
        st = x["status"]
        rotulos.setdefault(st["tom"], []).append(st["rotulo"])
        perf = f"{x['perf']['pct']:.1f}%".replace(".", ",") if x.get("perf") else ""
        pontos.append({"id": x["usina_id"], "n": x["usina"], "uf": c[2], "x": px, "y": py, "tom": st["tom"],
                       "st": st["rotulo"], "perf": perf})
    if not pontos:
        return None
    legenda = [(t, " ou ".join(r if i == 0 else r[:1].lower() + r[1:] for i, r in enumerate(dict.fromkeys(rotulos[t]))))
               for t in _TONS_DO_MAPA if t in rotulos]
    return {"pontos": pontos, "legenda": legenda, "fora": sorted(fora)}


@bp.route("/cliente")
def cliente():
    """A Visão do cliente: a escolha do cliente e, com um escolhido, os 5 números e a tabela das usinas dele."""
    from ...auth import setor_telas
    # só do cliente desde 09/11/2026 (`Tela.so_do_cliente`; Levi: "pode tirar pois já temos no modo cliente do nosso
    # menu"): quem é da Grid fora do Modo cliente não vê mais a escolha do cliente, e o endereço guardado leva à Visão do
    # responsável. Antes da conta: a leitura da Visão não sai à toa
    if not (session.get("via") == "cliente" or setor_telas.em_modo_cliente()):
        return redirect(na_raiz("/t/campo/responsaveis"))
    leitura = campo_resp.visao_responsaveis()
    d = leitura.dados or {}
    erro_visao = leitura.erro
    try:
        b = visao._Base()
    except Exception as e:      # noqa: BLE001 — sem o cadastro, a tela abre com o aviso, como as outras do Campo
        _log.warning("Visão do cliente: não consegui ler o cadastro (%s)", type(e).__name__)
        b, erro_visao = None, f"Não consegui ler o cadastro do Nexus ({type(e).__name__})"
    grupos = VC.por_cliente(d.get("usinas") or [], b) if b else {}
    # o próprio cliente (07/11/2026, o acesso dos clientes, `auth/clientes.py`): o cliente vem da SESSÃO, nunca do
    # endereço (o ?cliente= de outro é ignorado), e não há escolha
    # (e o administrador no Modo cliente, 07/11/2026: `setor_telas.cliente_da_sessao`)
    from ...auth import setor_telas
    modo_cliente = session.get("via") == "cliente" or setor_telas.em_modo_cliente()
    opcoes = [] if modo_cliente else (VC.opcoes_de_cliente(grupos, b.nome_cliente) if b else [])
    cid = D._id(setor_telas.cliente_da_sessao() if modo_cliente else request.args.get("cliente"))
    if cid not in grupos:
        cid = None
    sintese, erros, ts, sel = None, {}, "", None
    # o mês escolhido no topo (08/11/2026, Levi: "filtro de mês", no topo, vale para todas): na Visão do cliente ele
    # muda a performance do mês (o Gerencial daquele mês); status, chamados, OS e próxima visita são de AGORA
    mes = setor_telas.mes_do_cliente() if modo_cliente else None
    mes_outro = bool(mes and mes != visao._agora().date().replace(day=1))
    if cid:
        hoje = visao._agora().date()
        usinas = grupos[cid]
        if mes_outro:
            met, _info = campo_resp.metas(campo_resp.Nomes(b), mes.year * 100 + mes.month)
            usinas = [dict(u, meta=met.get(u["usina_id"]) or {}) for u in usinas]
        fontes, erros = _fontes(b, {u["usina_id"] for u in usinas}, hoje, mes, b.nome_cliente.get(cid) or "")
        ts = fontes.get("tempo_real_ts") or ""
        sintese = VC.montar(usinas, fontes["tempo_real"], fontes["chamados"], fontes["os"], fontes["visitas"], hoje,
                            agenda=fontes.get("agenda"), disp=fontes.get("disp"))
        # o detalhe aberto: a usina do endereço, se for DESTE cliente; senão a primeira que pede atenção
        ids = [x["usina_id"] for x in sintese["linhas"] + sintese["normais"]]
        sel = D._id(request.args.get("usina"))
        if sel not in ids:
            sel = ids[0] if ids else None
    return render_template("campo/cliente.html", torre=TORRE, tela=TORRE.tela("cliente"), opcoes=opcoes, cid=cid,
                           nome=(b.nome_cliente.get(cid) or "") if cid else "", sintese=sintese, erros=erros,
                           erro_visao=erro_visao, lido_tr=ts, fontes_nome=FONTES_NOME, sel=sel,
                           modo_cliente=modo_cliente, saudacao=_saudacao(), mes_outro=mes_outro,
                           cheq=(fontes.get("chamados_eq") if cid else None),
                           mapa=_mapa(sintese["linhas"] + sintese["normais"]) if sintese else None,
                           mes_nome=setor_telas.nome_do_mes(mes) if mes else "")


@bp.route("/chamados")
def chamados_cliente():
    """Os Chamados do cliente (16/12/2026): os chamados de equipamento das usinas dele, em andamento e concluídos, com o
    histórico de status e comentários de cada um, o conteúdo do relatório das Garantias (`campo/chamados_do_cliente.py`).
    Só do cliente: quem é da Grid tem a tela dona (Chamados › Garantias)."""
    from ...auth import setor_telas
    from ...campo import chamados_do_cliente as CDC
    if not (session.get("via") == "cliente" or setor_telas.em_modo_cliente()):
        return redirect(na_raiz("/os/chamados/acompanhamento"))
    usinas = setor_telas.usinas_do_cliente() or set()
    d, erro = None, ""
    try:
        b = visao._Base()
        app = current_app._get_current_object()
        lc = CDC.ler(app)
        if not lc["ok"]:
            erro = lc["motivo"]
        else:
            cartoes, _sem = CDC.do_cliente(lc["cartoes"], usinas, campo_resp.Nomes(b), CDC._catalogo(), CDC.usinas_por_os())
            nome_de = {uid: str(b.por_id[uid].get("nome") or "") for uid in usinas if uid in b.por_id}
            d = CDC.relatorio(app, cartoes, lc, nome_de)
    except Exception as e:      # noqa: BLE001 — a tela abre com o aviso, como as outras do cliente
        _log.warning("Chamados do cliente: não consegui montar (%s: %s)", type(e).__name__, str(e)[:160])
        erro = "Não consegui ler os chamados agora."
    return render_template("campo/chamados_cliente.html", torre=TORRE, tela=TORRE.tela("chamados"), d=d, erro=erro,
                           aberta=str(request.args.get("os") or "").strip())


def _saudacao() -> str:
    """Bom dia, boa tarde ou boa noite, pela hora de Brasília (o cabeçalho do próprio cliente, 08/11/2026)."""
    h = visao._agora().hour
    return "Bom dia" if 5 <= h < 12 else "Boa tarde" if 12 <= h < 18 else "Boa noite"


def _ronda_do_cliente(usina_id: int, chave: str) -> tuple[dict, dict]:
    """(a ronda do livro, a linha da usina na versão do cliente), ou 404. Só no Modo cliente ou na conta do cliente, só de
    usina dele, e só a ronda que é daquela usina."""
    from flask import abort
    from ...auth import setor_telas
    from ...campo import ronda_checklist
    from ...campo import versao_cliente as VCL
    from . import luvas_por_ronda
    usinas = setor_telas.usinas_do_cliente()
    if not usinas or usina_id not in usinas:
        abort(404)
    d = visao.rondas().dados or {}
    crua = next((r for r in d.get("todas") or [] if r.get("usina_id") == usina_id
                 and VCL.chave_da_ronda(r) == chave), None)
    if crua is None:
        abort(404)
    linhas = VCL.rondas(d, {usina_id}, setor_telas.mes_do_cliente(), respostas=ronda_checklist.respostas(),
                        hoje=visao._agora().date(), luvas=luvas_por_ronda())["linhas"]
    return crua, linhas[0]


def _fotos_da_ronda(crua: dict):
    """O que o `ronda_fotos` lê: o número da OS, a `RondaApp` da ronda sem OS, ou None (sem fotos ao alcance). A mesma
    escolha da barra lateral da Grid (`_ronda_detalhe.html`)."""
    from ...campo import ronda_fotos
    if crua.get("os") and not crua.get("sem_os"):
        return crua["os"]
    if crua.get("fotos_ref"):
        ronda_fotos.configurar_app(current_app.config)
        if ronda_fotos.app_ligado():
            return ronda_fotos.RondaApp(crua["fotos_ref"], crua["fotos_data"], tuple(crua["fotos_rotulos"]))
    return None


def _grupos_do_cliente(alvo) -> list[dict]:
    """As fotos sem a capa da ronda: a descrição dela traz a nota de qualidade, que avalia o técnico."""
    from ...campo import ronda_fotos
    gs = ronda_fotos.grupos(alvo)
    for g in gs:
        g["fotos"] = [f for f in g["fotos"] if f["tipo"] != "capa"]
    gs[2]["tipos"] = [tp for tp in gs[2]["tipos"] if tp["chave"] != "capa"]
    return gs


@bp.route("/cliente/ronda/<int:usina_id>/<chave>")
def cliente_ronda(usina_id, chave):
    """A ronda na barra lateral do cliente (22/12/2026, Levi: "seria melhor aparecer a mesma barra lateral das rondas
    tradicionais do nexus com informações e fotos direto!"): o checklist, as luvas e as fotos, e as outras rondas da usina
    a um clique. Sem técnico, qualidade, veredito, duração nem as pendências internas."""
    crua, linha = _ronda_do_cliente(usina_id, chave)
    i = next(n for n, h in enumerate(linha["hist"]) if h["chave"] == chave)
    return render_template("campo/_ronda_detalhe_cliente.html", x=linha, r=linha["hist"][i], i=i, usina_id=usina_id,
                           com_fotos=_fotos_da_ronda(crua) is not None)


@bp.route("/cliente/ronda/<int:usina_id>/<chave>/fotos")
def cliente_ronda_fotos(usina_id, chave):
    from ...campo import ronda_checklist, ronda_fotos
    crua, _linha = _ronda_do_cliente(usina_id, chave)
    alvo, gs, erro = _fotos_da_ronda(crua), [], ""
    if alvo is not None:
        try:
            gs = _grupos_do_cliente(alvo)
            ronda_fotos.preparar(alvo, ronda_checklist.em_segundo_plano)      # nos testes, na hora
        except Exception as e:      # noqa: BLE001 — a fonte das fotos fora: o pedaço diz, a barra tenta de novo
            _log.warning("fotos da ronda do cliente: %s", type(e).__name__)
            gs, erro = [], "As fotos não carregaram agora."
    return render_template("campo/_ronda_fotos.html", os_=None, app=None, grupos=gs, erro=erro,
                           total=sum(len(g["fotos"]) for g in gs),
                           base=url_for("torre_campo.cliente_ronda", usina_id=usina_id, chave=chave))


@bp.route("/cliente/ronda/<int:usina_id>/<chave>/foto/<int:i>")
def cliente_ronda_foto(usina_id, chave, i):
    """Uma foto da ronda (a miniatura com ?mini=1, senão a de tela), baixada pelo Nexus. A capa não sai nem pelo número."""
    from flask import Response, abort
    from ...campo import ronda_fotos
    crua, _linha = _ronda_do_cliente(usina_id, chave)
    alvo = _fotos_da_ronda(crua)
    if alvo is None:
        abort(404)
    try:
        if i not in {f["i"] for g in _grupos_do_cliente(alvo) for f in g["fotos"]}:
            abort(404)
        corpo, mime = (ronda_fotos.miniatura if request.args.get("mini") else ronda_fotos.tela)(alvo, i)
    except ronda_fotos.SemFoto:
        abort(404)
    except Exception as e:      # noqa: BLE001
        if getattr(e, "code", None) == 404:
            raise
        _log.warning("foto da ronda do cliente: %s", type(e).__name__)
        abort(502)
    guarda = "private, max-age=604800, immutable" if request.args.get("v") else "private, max-age=3600"
    return Response(corpo, mimetype=mime, headers={"Cache-Control": guarda, "X-Content-Type-Options": "nosniff"})


@bp.route("/cliente/os/<int:numero>")
def cliente_os(numero):
    """A OS só leitura. Desde 16/12/2026, o card inteiro do Fracttal (`campo/os_completa.py`: subtarefas, horários,
    etiquetas, pessoas e anexos, sem as ações); sem o Fracttal agora, o mesmo card com o retrato do banco (`do_banco`). O cliente
    (e o administrador no Modo cliente) só abre OS de usina dele; a Grid, qualquer uma. Mora debaixo de /cliente/ para o
    portão do cliente a tratar como a tela."""
    from ...auth import setor_telas
    from ...campo import fracttal
    from ...campo import os_completa as OC
    from ...campo import os_do_cliente as OSC
    usinas = setor_telas.usinas_do_cliente()
    volta = request.args.get("volta") or ""
    volta = volta if volta.startswith("/t/") and "//" not in volta else "/t/campo/cliente"
    c = o = None
    falhou = False
    try:
        if not fracttal.configurado():
            raise RuntimeError("sem a credencial do Fracttal")
        c = OC.ler(numero, usinas, visao._Base())
    except OC.OSDeOutro:
        pass                    # não existe ou não é do cliente: "não achamos", sem dizer qual dos dois
    except Exception as e:      # noqa: BLE001 — sem o Fracttal agora, o cartão do banco
        _log.warning("OS %s do cliente: o Fracttal não respondeu (%s)", numero, type(e).__name__)
        o = OSC.os_do_cliente(numero, usinas)
        falhou = not o          # sem leitura não é "não existe" (22/12/2026)
        c = OC.do_banco(o) if o else None   # o mesmo card, com o que o banco tem (16/12/2026: "ridícula de feia")
    if request.args.get("parcial") == "1":
        # a janela por cima da tela (static/cliente-os.js): só o card; sem ele, a janela leva à página, que explica
        if not c:
            return "", 404
        return render_template("campo/_os_card.html", c=c, parcial=True)
    return render_template("campo/cliente_os.html", torre=TORRE, tela=TORRE.tela("cliente"), c=c, numero=numero,
                           volta=volta, falhou=falhou), (200 if c else 404)


@bp.route("/cliente/os/<int:numero>/pdf")
def cliente_os_pdf(numero):
    """O PDF da OS (o do OS Creator, `os_web/os_pdf.py`, sem os Recursos), montado pelo Nexus com o que o card leu. A
    mesma conferência da usina do card; o Levi, 16/12/2026: "Só quero fechar, a PDF e qual foi a solicitação"."""
    from urllib.parse import quote

    from flask import Response, abort
    from ...auth import setor_telas
    from ...campo import os_completa as OC
    try:
        dados, nome = OC.pdf(numero, setor_telas.usinas_do_cliente(), visao._Base())
    except OC.OSDeOutro:
        abort(404)
    except Exception as e:      # noqa: BLE001 — o Fracttal fora: a janela diz que não deu
        _log.warning("PDF da OS %s do cliente: %s", numero, type(e).__name__)
        abort(502)
    return Response(dados, mimetype="application/pdf", headers={
        "Cache-Control": "private, no-store",
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nome)}",
        "X-Content-Type-Options": "nosniff"})


@bp.route("/cliente/os/<int:numero>/anexo/<int:i>")
def cliente_os_anexo(numero, i):
    """Um anexo da OS (a foto do card), baixado pelo Nexus: o link assinado do Fracttal não vai ao navegador. A mesma
    conferência da usina do card."""
    from flask import Response, abort
    from ...auth import setor_telas
    from ...campo import os_completa as OC
    try:
        corpo, tipo, nome = OC.anexo(numero, i, setor_telas.usinas_do_cliente(), visao._Base())
    except OC.OSDeOutro:
        abort(404)
    except Exception as e:      # noqa: BLE001
        _log.warning("anexo %s da OS %s: %s", i, numero, type(e).__name__)
        abort(502)
    # a imagem e o PDF abrem na aba; o resto (e o SVG, que roda script) só baixa
    jeito = "inline" if (tipo.startswith("image/") and "svg" not in tipo) or tipo == "application/pdf" else "attachment"
    from urllib.parse import quote
    return Response(corpo, mimetype=tipo, headers={
        "Cache-Control": "private, max-age=300",
        "Content-Disposition": f"{jeito}; filename*=UTF-8''{quote((nome or 'anexo')[:80])}",
        "X-Content-Type-Options": "nosniff"})


FONTES_NOME = {"tempo_real": "o status do tempo real", "chamados_eq": "os chamados de equipamento",
               "os": "as OS do Fracttal", "visitas": "a programação do PCM", "disp": "a disponibilidade"}
