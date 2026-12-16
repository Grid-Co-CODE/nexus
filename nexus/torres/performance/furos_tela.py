# -*- coding: utf-8 -*-
"""Furos de coleta (o R01 da analista no Nexus, 16/11/2026): as rotas da aba "Furos de coleta" da tela Coletas. A regra mora em
`nexus/performance/coletas/` (`furos_r01.py` o motor, `furos_fonte.py` de onde vem cada dado, `furos_conf.py` as
validações); leia o CLAUDE.md de lá.

Tudo debaixo de `/coletas/`: vê e valida quem tem a tela Coletas em Base > Acessos (decisão do Levi, 16/11/2026).
"""
import json
import os
import threading
import time

from flask import current_app, render_template, request, session

from ...cos import andamento as AND
from ...performance.coletas import furos_conf as FC
from ...performance.coletas import furos_etm as FE
from ...performance.coletas import furos_fonte as FF
from ...performance.coletas import furos_r01 as R
from . import TORRE, bp
from .coletas_tela import _fabrica_do_banco, _json, _pasta

_TRAVA = threading.Lock()
ENVIO_MAX = 8 * 1024 * 1024          # o HTML R01 tem ~0,5 MB; o teto é folga, não convite
ETM_TTL_S = 60                       # o retrato dos casos de ETM que explicam furos (rodada 5), guardado por 1 minuto


def _quem():
    """Quem valida: o nome (ou o e-mail) de quem entrou; a senha de administrador não é uma pessoa."""
    u = session.get("usuario") or {}
    return (u.get("nome") or u.get("email") or "").strip() or "administrador (senha)"


def servico(app=None):
    """A conta dos furos deste Nexus: uma por pasta de dados (no servidor, uma só; o teste troca a pasta a cada caso)."""
    app = app or current_app._get_current_object()
    with app.app_context():
        pasta = _pasta("furos")
    with _TRAVA:
        todos = app.extensions.setdefault("nexus_furos_r01", {})
        s = todos.get(pasta)
        if s is None:
            cos_csv = app.config.get("NEXUS_FUROS_COS_CSV")      # bancada no PC: o CSV exportado da tela Ocorrências

            def ler_cos(_agora):
                if cos_csv:
                    return FF.linhas_cos_csv(cos_csv), "bancada: paradas do CSV " + os.path.basename(cos_csv)
                with app.app_context():
                    return FF.leitura_cos(app.config, AND.agora())      # diz se o COS veio inteiro (16/12/2026)
            relogio = app.config.get("NEXUS_FUROS_RELOGIO") or (lambda: AND.agora().replace(tzinfo=None))
            s = todos[pasta] = FF.Servico(pasta, _fabrica_do_banco(app), ler_cos, relogio)
        return s


def _conf():
    return FC.Confirmacoes(_pasta("furos"))


def publico(res):
    return {k: v for k, v in (res or {}).items() if not k.startswith("_")}


# ── o caso de ETM que explica o furo (Levi, 07/12/2026, rodada 5: "caso a pessoa aponte que o problema está no GHI, a
# partir da data do evento, da OS aberta naquele período, a parte do furo da coleta no GHI vai ser desconsiderado") ──
# A regra é pura (`performance/etm/onde.janelas` e `performance/coletas/furos_etm.cruzar`); aqui só se lê o retrato dos
# casos e se junta à resposta, à parte da conta guardada (que não muda). Os casos fora não derrubam os furos: a tela
# segue sem a explicação e diz por quê.
def limpar_etm(app=None) -> None:
    app = app or current_app._get_current_object()
    app.extensions.pop("nexus_furos_etm", None)


def _hoje(app):
    """O dia de hoje da conta dos furos (o relógio dela: a bancada e o teste trocam), para o fim do ciclo aberto."""
    relogio = app.config.get("NEXUS_FUROS_RELOGIO") or (lambda: AND.agora().replace(tzinfo=None))
    return relogio().date()


def _janelas_etm(app) -> tuple[list, str]:
    """As janelas dos casos com canal apontado, guardadas por 1 minuto: a tela pergunta de 4 em 4 s enquanto a conta
    roda, e o retrato lê o livro dos casos, as cópias do Fracttal e o cadastro. -> (janelas, aviso)."""
    g = app.extensions.get("nexus_furos_etm")
    if g and time.time() - g["em"] < ETM_TTL_S:
        return g["janelas"], g["aviso"]
    from ...performance.etm import onde as ON
    from ...performance.etm import retrato as RT
    try:
        r = RT.retrato()
        if not r.lido:
            # a cópia do Fracttal ainda não foi lida (o servidor acabou de subir) ou a leitura falhou: o retrato vem sem
            # casos e, no 1º caso, sem erro nenhum. A explicação sumia calada, e por 1 minuto (revisão de 07/12/2026):
            # aqui diz por quê e NÃO guarda o vazio, para a próxima pergunta da tela (de 4 em 4 s) já pegar a cópia lida
            if r.erro:
                return [], f"Os casos de ETM ainda não explicam furos: {r.erro}"
            return [], "A leitura do Fracttal ainda não terminou; os casos de ETM ainda não explicam furos."
        janelas = ON.janelas(r.casos, r.oss, _hoje(app))
        aviso = f"Os casos de ETM não entraram por inteiro agora: {r.erro}" if r.erro else ""
    except Exception as e:      # noqa: BLE001 — o livro dos casos fora: os furos seguem sem a explicação
        app.logger.info("furos: os casos de ETM não responderam", exc_info=True)
        janelas, aviso = [], f"Os casos de ETM não responderam agora ({type(e).__name__}): os furos seguem sem eles."
    app.extensions["nexus_furos_etm"] = {"em": time.time(), "janelas": janelas, "aviso": aviso}
    return janelas, aviso


def etm_dos_furos(res) -> tuple[dict, str]:
    """O que os casos de ETM explicam nos furos da conta `res` (o formato do `furos_etm.cruzar`, com o link do caso pelo
    prefixo deste pedido) e o aviso (""= tudo certo). Nada vai à conta guardada."""
    if not res or not res.get("months"):
        return {}, ""
    from ...prefixo import na_raiz
    app = current_app._get_current_object()
    janelas, aviso = _janelas_etm(app)
    if not janelas:
        return {}, aviso
    try:
        return FE.cruzar(res["months"], janelas, lambda cid: na_raiz(f"/t/performance/etm?caso={cid}")), aviso
    except Exception as e:      # noqa: BLE001 — dado torto num caso não derruba a tela dos furos
        app.logger.warning("furos: a explicação pelos casos de ETM falhou", exc_info=True)
        return {}, f"A explicação pelos casos de ETM falhou agora ({type(e).__name__})."


@bp.route("/coletas/furos-de-coleta")
def coletas_furos_tela():
    return render_template("performance/coletas_furos.html", torre=TORRE, tela=TORRE.tela("coletas"),
                           motivos=FC.MOTIVOS)


@bp.route("/coletas/furos/r01")
def coletas_furos_r01():
    """Os furos calculados (o JSON do §9.1 do documento da analista) e as validações de todos."""
    s = servico()
    res, rodando = s.resultado()
    try:
        conf, rev = _conf().ler()
    except FC.Ilegivel as e:
        return _json({"erro": str(e)}, 500)
    d = publico(res)
    etm, etm_aviso = etm_dos_furos(res)
    # `de_novo_em`: faltou COS na conta (o Nexus acabou de reiniciar e a leitura não veio inteira, 16/12/2026): a conta se
    # refaz em 1 minuto, e a tela pergunta de novo sozinha nesse prazo, em vez de ficar com o aviso até alguém recarregar
    d.update(pronto=bool(res), calculando=rodando, erro_conta=s.erro, conf=conf, conf_rev=rev, quem=_quem(), etm=etm,
             etm_aviso=etm_aviso, de_novo_em=FF.TENTAR_DE_NOVO_S if (res or {}).get("_cos_falta") else 0)
    return _json(d)


def _lista_central():
    """A lista central de OS do OS Creator (só no servidor). Bancada e teste: `NEXUS_FUROS_OS_LISTA` (uma função)."""
    dublada = current_app.config.get("NEXUS_FUROS_OS_LISTA")
    if dublada is not None:
        return dublada()
    from ..oscreator import ponte
    return ponte.modulo_do_clone("os_central").atual()


@bp.route("/coletas/furos/r01/os")
def coletas_furos_r01_os():
    """As OS de coleta (ETM, coleta da usina e dos inversores) de cada usina do mês: abertas, criadas ou concluídas nele
    (`furos_os.os_de_coleta`). Uma leitura por mês para a tela inteira (o detalhe de cada usina lê daqui)."""
    from ...performance.coletas import furos_os
    res, _rodando = servico().resultado()
    mes = str(request.args.get("mes") or "")
    mv = ((res or {}).get("months") or {}).get(mes)
    if not mv:
        return _json({"ok": False, "aviso": "Mês sem conta.", "por_usina": {}})
    codigos = {f"{p['src']}|{p['usina']}": (p.get("cad") or {}).get("codigo") or "" for p in mv.get("plants") or []}
    try:
        lista = _lista_central()
        n = len(getattr(lista, "por_folio", {}) or {})
    except Exception:                                   # noqa: BLE001 — sem a lista, o detalhe diz e segue
        current_app.logger.info("furos: a lista central de OS não respondeu", exc_info=True)
        return _json({"ok": False, "por_usina": {},
                      "aviso": "A lista de OS do Fracttal não respondeu agora (ela só existe no servidor do Nexus)."})
    if not n:
        return _json({"ok": False, "por_usina": {}, "aviso": "A lista de OS do Fracttal ainda não carregou neste servidor."})
    return _json({"ok": True, "aviso": "", "por_usina": furos_os.os_de_coleta(lista, codigos, mes),
                  "sem_codigo": sorted(k for k, c in codigos.items() if not c)})


@bp.route("/coletas/furos/r01/conf")
def coletas_furos_r01_conf():
    try:
        conf, rev = _conf().ler()
    except FC.Ilegivel as e:
        return _json({"erro": str(e)}, 500)
    if request.args.get("rev") == str(rev):
        return _json({"igual": True, "conf_rev": rev})
    return _json({"conf": conf, "conf_rev": rev})


@bp.route("/coletas/furos/r01/conf", methods=["POST"])
def coletas_furos_r01_gravar():
    ops = (request.get_json(silent=True) or {}).get("ops")
    try:
        conf, rev = _conf().aplicar(ops, _quem())
    except FC.Conflito as e:
        return _json({"erro": "Outra pessoa mudou esta validação agora há pouco. A tela trouxe o que está valendo: "
                              "confira e refaça a sua.", "conflito": e.chaves}, 409)
    except ValueError as e:
        return _json({"erro": f"Não gravei: {e}."}, 400)
    except FC.Ilegivel as e:
        return _json({"erro": str(e)}, 500)
    return _json({"conf": conf, "conf_rev": rev})


def importar(nome, texto, quem):
    """O JSON de confirmações da analista ou o HTML R01 (as marcações dele e as paradas que o Nexus não refaz). -> resumo."""
    pasta = _pasta("furos")
    resumo = {"arquivo": nome}
    if texto.lstrip().startswith("<"):
        db, conf = R.ler_html_r01(texto)
        resumo["paradas"] = FC.Congeladas(pasta).importar(R.congelar(db), db.get("gen") or "", nome, quem)
    else:
        try:
            j = json.loads(texto)
        except ValueError as e:
            raise ValueError("o arquivo não é o JSON de confirmações nem o HTML do relatório") from e
        conf = j.get("conf", j) if isinstance(j, dict) else None
    resumo["validacoes"] = FC.Confirmacoes(pasta).importar(conf, quem, nome)
    return resumo


@bp.route("/coletas/furos/r01/importar", methods=["POST"])
def coletas_furos_r01_importar():
    f = request.files.get("arquivo")
    if f is None:
        return _json({"erro": "Nenhum arquivo."}, 400)
    bruto = f.read(ENVIO_MAX + 1)
    if len(bruto) > ENVIO_MAX:
        return _json({"erro": "O arquivo é grande demais para ser as confirmações ou o relatório."}, 400)
    try:
        resumo = importar(os.path.basename(f.filename or "arquivo"), bruto.decode("utf-8-sig", "replace"), _quem())
    except (ValueError, RuntimeError) as e:
        return _json({"erro": f"Não importei: {e}."}, 400)
    except FC.Ilegivel as e:
        return _json({"erro": str(e)}, 500)
    if resumo.get("paradas", {}).get("congelados"):
        servico().refazer()
    conf, rev = _conf().ler()
    return _json({"resumo": resumo, "conf": conf, "conf_rev": rev})
