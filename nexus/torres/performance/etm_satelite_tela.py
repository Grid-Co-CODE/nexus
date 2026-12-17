"""Performance › ETMs › Satélite (02/12/2026): quais usinas recebem irradiação de satélite no BD no lugar da ETM.

Levi, 02/12/2026: "na parte de performance ETM, quero conseguir ter o controle das usinas que vão receber esses dados de
estação". Só o HTTP; a regra e o livro em `nexus/performance/satelite_controle.py`. Fica num módulo à parte, importado no
fim do `__init__` da torre (como o `etm_tela`), e é uma página própria com a mesma barra de abas das ETMs: a tela das ETMs
monta as outras quatro abas no navegador, e esta não precisa do Fracttal.

- `GET /t/performance/etm/satelite`: a consulta de uma usina, a lista vigente (recolhida) e o Pôr uma usina.
- `GET /t/performance/etm/satelite/estado.json`: o último dia que já chegou ao BD de cada usina (pelo banco, por trás).
- `GET /t/performance/etm/satelite/consulta.json?usina_id=&ini=&fim=`: uma usina com coordenada num período (de
  01/10/2026 até ontem): SARAH-3, INPE e a ETM dia a dia, buscados na hora pelo servidor (`performance/satelite_consulta.py`).
  Só leitura; a coordenada não sai do servidor. Levi, 02/12/2026.
- `POST /t/performance/etm/satelite/decidir`: pôr, mudar ou tirar. O kWp e o nome vêm do cadastro do Nexus, nunca da
  página. Quem pode: o setor Performance e o administrador (`_quem_pode_etm`, Levi, 02/12/2026).
"""
import logging
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from flask import current_app, jsonify, render_template, request, session

from ..engenharia import _quem_pode_etm
from . import TORRE, bp

_ABAS_BD: dict = {}


def _norm(s) -> str:
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()


def _usinas_do_cadastro() -> tuple[list[dict], str]:
    """As usinas em operação do cadastro, com o kWp da potência real (ou, sem ela, a contratual), em MWp × 1000."""
    from ...cadastro.servico import chave_texto
    from ...cadastro.telas import SemCadastro, servico
    try:
        srv = servico()
        out = []
        for r in srv.registros("usinas"):
            if r.ilegivel or chave_texto(r.valores.get("status")) != "operacao":
                continue
            mwp = None
            for c in ("potencia_real", "potencia_contratual"):
                v = r.valores.get(c)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                    mwp = float(v)
                    break
            nome = " ".join(str(r.valor("nome") or "").split())
            cliente = " ".join(str(srv.titulo_de("clientes", r.valor("cliente")) or "").split())
            out.append({"id": int(r.id), "nome": nome, "cliente": cliente,
                        "kwp": round(mwp * 1000, 2) if mwp else None})
        return sorted(out, key=lambda u: (_norm(u["cliente"]), _norm(u["nome"]))), ""
    except SemCadastro as e:
        return [], str(e)
    except Exception as e:      # noqa: BLE001 — o cadastro que não abre não derruba a lista
        logging.warning("satélite: cadastro fora (%s: %s)", type(e).__name__, str(e)[:120])
        return [], f"{type(e).__name__}"


def _abas_do_bd() -> dict:
    """{bd: [nomes das abas]} pela listagem do banco, guardada 10 minutos (o datalist da aba no Pôr uma usina)."""
    from ...performance import satelite_controle as SC
    g = _ABAS_BD.get("v")
    if g and time.time() - g["em"] < 600:
        return g["abas"]
    abas = {bd: [] for bd in SC.BDS}
    if not current_app.config.get("TESTING"):
        try:
            base, sessao = SC._banco(current_app.config)
            for s in sessao.get(f"{base}/api/sheets", timeout=60).json():
                if s.get("workbook_key") in abas and s.get("visibility", "visible") == "visible":
                    abas[s["workbook_key"]].append(s["sheet_name"])
        except Exception as e:      # noqa: BLE001
            logging.warning("satélite: listagem do banco fora (%s)", type(e).__name__)
    for k in abas:
        abas[k] = sorted(set(abas[k]), key=_norm)
    _ABAS_BD["v"] = {"em": time.time(), "abas": abas}
    return abas


_DE_PARA: dict = {}


def _usinas_com_coordenada() -> tuple[list[dict], dict, str]:
    """([{id, nome, cliente}], {id: Usina}, erro): as usinas em operação com coordenada no Brasil, a mesma lista do Clima e
    risco (`clima.usinas.do_app`). A coordenada fica no servidor; a página só recebe o id e o nome."""
    from ...performance.clima import usinas as U
    try:
        cad = U.do_app()
    except U.SemCadastro as e:
        return [], {}, str(e)
    except Exception as e:      # noqa: BLE001
        logging.warning("satélite: cadastro fora (%s)", type(e).__name__)
        return [], {}, type(e).__name__
    por_id = {}
    for u in cad.usinas:
        try:
            por_id[int(str(u.id))] = u
        except ValueError:
            continue
    lst = sorted(({"id": i, "nome": u.nome, "cliente": u.cliente} for i, u in por_id.items()),
                 key=lambda u: (_norm(u["nome"]), _norm(u["cliente"])))
    return lst, por_id, ""


def _de_para(cfg) -> list[dict]:
    """O de-para publicado (`cadastro_nexus · de_para`), guardado 10 minutos: é por ele que a usina acha as abas do BD."""
    from ...dados import livros
    from ...performance import satelite_controle as SC
    g = _DE_PARA.get("v")
    if g and time.time() - g["em"] < 600:
        return g["linhas"]
    base, sessao = SC._banco(cfg)
    linhas = livros.ler(base, sessao, "cadastro_nexus", "de_para")
    _DE_PARA["v"] = {"em": time.time(), "linhas": linhas}
    return linhas


@bp.route("/etm/satelite")
def etm_satelite():
    from ...performance import satelite_consulta as SQ
    from ...performance import satelite_controle as SC
    cfg = current_app.config
    est = SC.ler(cfg)
    pode, _meu = _quem_pode_etm()
    usinas, erro_cad = _usinas_do_cadastro() if pode else ([], "")
    consulta = _usinas_com_coordenada()[0]
    # o histórico das decisões saiu da tela (09/12/2026, Levi: "fodase esse histórico sinceramente. eu pedi pra guardar?");
    # o livro segue guardando cada decisão, que é como o coletor sabe o que vale em cada dia
    return render_template(
        "performance/etm_satelite.html", torre=TORRE, tela=TORRE.tela("etm"), pode=pode,
        vigentes=SC.vigentes(est["decisoes"]), existe=est.get("existe"),
        erro=(est.get("erro") or "").split(":")[0], modos=SC.MODOS, bds=SC.BDS, regra=SC.REGRA,
        usinas=usinas, rotulos_usinas={_rotulo(u): {"id": u["id"], "kwp": u["kwp"]} for u in usinas},
        erro_cadastro=erro_cad, abas_bd=_abas_do_bd() if pode else {},
        hoje=SC.hoje().isoformat(), admin=bool(session.get("admin")),
        usinas_consulta=consulta, rotulos_consulta={_rotulo(u): u["id"] for u in consulta},
        inicio_consulta=SQ.INICIO.isoformat(), ontem=(SC.hoje() - timedelta(days=1)).isoformat())


def _rotulo(u: dict) -> str:
    """O texto da usina nas listas da tela (lista-sugestoes.js): "nome · cliente"; a página manda o id que vem com ele."""
    return u["nome"] + (f" · {u['cliente']}" if u.get("cliente") else "")


@bp.route("/etm/satelite/estado.json")
def etm_satelite_estado():
    """{"usinas": {"bd|aba": {"dia", "erro"}}}: o último dia que já chegou ao BD (pelo banco), por usina vigente."""
    from ...performance import satelite_controle as SC
    cfg = current_app.config
    out = {}
    for v in SC.vigentes(SC.ler(cfg)["decisoes"]):
        out[f"{v['bd']}|{v['aba']}"] = ({"dia": None, "erro": "sem banco nos testes"} if cfg.get("TESTING")
                                        else SC.ultimo_dia(cfg, v["bd"], v["aba"], v["modo"]))
    return jsonify({"usinas": out})


@bp.route("/etm/satelite/decidir", methods=["POST"])
def etm_satelite_decidir():
    from ...performance import satelite_controle as SC
    pode, _meu = _quem_pode_etm()
    if not pode:
        return jsonify({"ok": False, "texto": "Só o setor Performance e o administrador mudam esta lista."}), 403
    p = request.get_json(silent=True) or request.form
    ativo = str(p.get("ativo") or "").lower() in ("1", "sim", "true")
    usina_id, usina, kwp = None, "", None
    if ativo:
        try:
            usina_id = int(str(p.get("usina_id") or "0"))
        except ValueError:
            usina_id = 0
        u = next((x for x in _usinas_do_cadastro()[0] if x["id"] == usina_id), None)
        if u is None:
            return jsonify({"ok": False, "texto": "Escolha a usina da lista (do cadastro do Nexus, em operação)."}), 400
        usina, kwp = u["nome"], u["kwp"]
    else:
        usina = str(p.get("usina") or "")
    u_sessao = session.get("usuario")
    usuario = u_sessao if isinstance(u_sessao, dict) else None      # a senha de administrador vai sem código
    try:
        r = SC.decidir(current_app.config, bd=str(p.get("bd") or ""), aba=str(p.get("aba") or ""), ativo=ativo,
                       usuario=usuario, modo=str(p.get("modo") or ""), desde=str(p.get("desde") or ""),
                       usina_id=usina_id, usina=usina, kwp=kwp)
    except SC.Recusada as e:
        return jsonify({"ok": False, "texto": str(e)}), 400
    except Exception as e:      # noqa: BLE001 — a gravação que falhou diz por quê, sem derrubar a tela
        logging.warning("satélite: gravação falhou (%s: %s)", type(e).__name__, str(e)[:200])
        return jsonify({"ok": False, "texto": f"Não consegui gravar agora ({type(e).__name__}): nada mudou. Tente de "
                                              "novo em instantes."}), 502
    return jsonify({"ok": True, **r})


@bp.route("/etm/satelite/consulta.json")
def etm_satelite_consulta():
    """A consulta de uma usina num período: SARAH-3, INPE e a ETM, dia a dia (Levi, 02/12/2026: "a gente vai colocar lá o
    período, escolher a usina e já vai puxar automaticamente"). Só leitura; a coordenada não sai do servidor."""
    from ...performance import satelite_consulta as SQ
    from ...performance import satelite_controle as SC
    cfg = current_app.config
    try:
        usina_id = int(str(request.args.get("usina_id") or "0"))
    except ValueError:
        usina_id = 0
    try:
        ini, fim = SQ.periodo(request.args.get("ini") or "", request.args.get("fim") or "")
    except ValueError as e:
        return jsonify({"ok": False, "texto": str(e)}), 400
    _lst, por_id, erro_cad = _usinas_com_coordenada()
    u = por_id.get(usina_id)
    if u is None:
        return jsonify({"ok": False, "texto": erro_cad and f"Sem o cadastro agora ({erro_cad})."
                        or "Escolha a usina da lista (só as que têm latitude e longitude no cadastro)."}), 400
    fontes = {"sarah": {"ok": True, "erro": "", "ultimo": None}, "inpe": {"ok": True, "erro": ""},
              "etm": {"ok": True, "erro": "", "abas": []},
              "goes": {"ok": True, "erro": "", "ultimo": None}, "lsa": {"ok": True, "erro": "", "ultimo": None}}

    def _sarah():
        try:
            r = SQ.sarah(cfg, u.lat, u.lon, ini, fim)
            fontes["sarah"]["ultimo"] = r["ultimo"]
            return r["dias"]
        except SQ.ForaDoAr as e:
            fontes["sarah"].update(ok=False, erro=str(e))
            return {}

    def _outro(fonte):
        # GOES-19 e LSA SAF (17/12/2026), pelo mesmo Open-Meteo do SARAH-3; nos testes só com a chave ligada, como a ETM
        if cfg.get("TESTING") and not cfg.get("NEXUS_SATELITE_EXTRAS_TESTE"):
            return {}
        try:
            r = SQ.open_meteo(cfg, u.lat, u.lon, ini, fim, fonte)
            fontes[fonte]["ultimo"] = r["ultimo"]
            return r["dias"]
        except SQ.ForaDoAr as e:
            fontes[fonte].update(ok=False, erro=str(e))
            return {}

    def _inpe():
        try:
            return SQ.inpe(cfg, u.lat, u.lon, ini, fim)
        except SQ.ForaDoAr as e:
            fontes["inpe"].update(ok=False, erro=str(e))
            return {}

    def _etm():
        if cfg.get("TESTING") and not cfg.get("NEXUS_SATELITE_ETM_TESTE"):
            return {}
        try:
            base, sessao = SC._banco(cfg)
            r = SQ.etm(base, sessao, _de_para(cfg), usina_id, ini, fim)
            fontes["etm"]["abas"] = [f"{SC.BDS.get(bd, bd)} · {aba}" for bd, aba in r["abas"]]
            return r["dias"]
        except Exception as e:      # noqa: BLE001 — banco fora: a tela diz e segue com o satélite
            fontes["etm"].update(ok=False, erro=type(e).__name__)
            return {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        fs, fi, fe = ex.submit(_sarah), ex.submit(_inpe), ex.submit(_etm)
        fg, fl = ex.submit(_outro, "goes"), ex.submit(_outro, "lsa")
        d_sarah, d_inpe, d_etm, d_goes, d_lsa = fs.result(), fi.result(), fe.result(), fg.result(), fl.result()
    preenchido = next((v["desde"] for v in SC.vigentes(SC.ler(cfg)["decisoes"])
                       if v["usina_id"] == usina_id and v["modo"] == "ipoa"), None)
    linhas = SQ.montar(d_sarah, d_inpe, d_etm, preenchido, ini, fim, extras={"goes": d_goes, "lsa": d_lsa})
    return jsonify({"ok": True, "usina": {"id": usina_id, "nome": u.nome, "cliente": u.cliente},
                    "ini": ini.isoformat(), "fim": fim.isoformat(), "linhas": linhas, "resumo": SQ.resumo(linhas),
                    "fontes": fontes, "preenchido_desde": preenchido})
