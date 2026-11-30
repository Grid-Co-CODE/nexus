"""A Visão do gestor (Usinas 360°, 30/11/2026): quem vê e a casca da tela.

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não existe setor de gestor de contrato:
a pessoa é gestora quando o e-mail do login é o da ficha do `gestor_contrato_id` de alguma usina MOBILIZADA do cadastro
(só pelo e-mail, nunca pelo nome; a conta mora em `nexus/campo/gestores.py`). Usina que saiu da operação ou ainda não mobilizou não faz
ninguém gestor: o gestor dela não tem o que ver ali.

Duas guardas, de propósito: o item do menu (`setor_telas.acesso`, que pergunta a `campo/gestores`) e o portão da própria
tela (`quem_ve_o_gestor`), porque o portão por setor fica desligado sem a NEXUS_PESSOA_HMAC (e nos testes) e a marca de
outro setor em Base -> Acessos abriria a tela. O cliente (sessão de cliente ou Modo cliente) nunca vê. Nesta entrega a
página é só a casca; o conteúdo vem nas tarefas seguintes do plano."""

import logging
import threading
import time

from flask import current_app, render_template, request, session

from ...auth import setor_telas
from ...campo import gestores, visao, visao_gestor
from . import CAMPOS_DA_BUSCA, bp

_log = logging.getLogger(__name__)

REGRA = "A Visão do gestor é dos administradores e dos gestores de contrato do cadastro."


def _usuario() -> tuple[str, str]:
    u = session.get("usuario")
    if not isinstance(u, dict):
        return "", ""
    return str(u.get("email") or "").strip().lower(), str(u.get("nome") or "").strip()


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def quem_ve_o_gestor() -> dict:
    """{"pode", "aviso", "pessoa_id", "nome"}: o administrador, ou o gestor de contrato do cadastro; o cliente, nunca."""
    vazio = {"pode": False, "aviso": REGRA, "pessoa_id": None, "nome": ""}
    if _e_cliente():
        return vazio
    email, nome = _usuario()
    # a rota não é o portão: pode esperar a lista de gestores (esperar=True); só o e-mail da ficha vale, nunca o nome
    p = gestores.gestor_do_login(current_app, email, esperar=True)
    if session.get("admin"):
        return {"pode": True, "aviso": "", "pessoa_id": p["pessoa_id"] if p else None,
                "nome": (p or {}).get("nome") or nome}
    if not session.get("logado") or not email:
        return vazio
    if not p:
        return vazio
    return {"pode": True, "aviso": "", "pessoa_id": p["pessoa_id"], "nome": p["nome"]}


@bp.route("/gestor")
def gestor():
    """A Visão do gestor (casca; o conteúdo vem nas próximas tarefas). Sem poder: 403 com a regra."""
    quem = quem_ve_o_gestor()
    r = current_app.make_response(render_template("campo/gestor.html", quem=quem, regra=REGRA))
    r.status_code = 200 if quem["pode"] else 403
    r.headers["Cache-Control"] = "no-store"
    return r


def _sem_acento(s) -> str:
    return visao_gestor._sem_acento(s)


def usinas_do_filtro(args, quem: dict, todas: list[dict], gestor_id_de=None) -> set[int]:
    """Os `usina_id` das usinas do filtro da página, sobre as linhas da Visão (`gestor`, `cliente`, `equipe`, e a busca
    `q` nos mesmos campos da Visão do responsável). Padrão do gestor (sem `gestor` na URL): as usinas dele PELO NÚMERO da
    pessoa (`gestor_id_de(usina_id)` = o `gestor_contrato_id` do cadastro, contra `quem["pessoa_id"]`), para que uma
    grafia diferente entre o nome da ficha e o texto da linha da Visão não esvazie a tela; sem `gestor_id_de`, cai no
    nome. O gestor digitado vale pelo nome (sem acento e sem maiúscula); "*" = todos; o administrador sem usina
    (sem `pessoa_id`) abre em todos. Cliente e equipe pelo nome exato do cadastro. A gaveta das semanas e a página
    (Task 7) usam esta mesma conta."""
    pedido = args.get("gestor")
    pid = quem.get("pessoa_id")
    cliente, equipe = args.get("cliente") or "", args.get("equipe") or ""
    q = str(args.get("q") or "").strip().lower()
    saida = set()
    for u in todas:
        uid = u.get("usina_id")
        if uid is None:
            continue
        if pedido is None:
            if pid:
                if gestor_id_de is not None:
                    if gestor_id_de(uid) != pid:
                        continue
                elif _sem_acento(u.get("gestor") or visao.SEM_GESTOR) != _sem_acento(quem.get("nome")):
                    continue
        elif pedido not in ("", "*") and _sem_acento(u.get("gestor") or visao.SEM_GESTOR) != _sem_acento(pedido):
            continue
        if cliente and u.get("cliente") != cliente:
            continue
        if equipe and u.get("equipe") != equipe:
            continue
        if q and q not in " ".join(str(u.get(c) or "") for c in CAMPOS_DA_BUSCA).lower():
            continue
        saida.add(uid)
    return saida


def _sem_poder(quem: dict, codigo: int = 403):
    r = current_app.make_response(quem["aviso"] or REGRA)
    r.status_code = codigo
    r.headers["Cache-Control"] = "no-store"
    return r


@bp.route("/gestor/semana")
def gestor_semana():
    """A gaveta de uma semana (`?w=AAAA-Wnn`, mais os filtros da página: gestor, cliente, equipe, q): as tarefas da Gestão
    PCM das usinas do filtro, usina por usina. Nunca espera a cópia da Gestão (`ler_gestao_sem_esperar`): sem ela, a gaveta
    diz que está carregando e o JS tenta de novo. Sem poder, 403 com a regra, como a página."""
    quem = quem_ve_o_gestor()
    if not quem["pode"]:
        return _sem_poder(quem)
    w = request.args.get("w", "")
    try:
        visao_gestor.segunda(w)
    except ValueError:
        return _sem_poder({"aviso": "Semana inválida: use AAAA-Wnn (por exemplo 2026-W49)."}, 400)
    from ...campo import responsaveis as campo_resp
    from ...pcm import fonte as pcm_fonte
    leitura_v = campo_resp.visao_responsaveis()
    todas = (leitura_v.dados or {}).get("usinas") or []
    base = visao._Base()
    # sem a Visão (erro ou sem linhas) o filtro daria zero usinas e a gaveta mostraria "nenhuma tarefa": um zero que não
    # é dado. Diz que não leu as usinas agora (revisão de 30/11/2026)
    sem_usinas = bool(getattr(leitura_v, "erro", None)) or not todas
    por_id = getattr(base, "por_id", None) or {}
    uids = usinas_do_filtro(request.args, quem, todas,
                            lambda uid: visao.D._id((por_id.get(uid) or {}).get("gestor_contrato_id")))
    try:
        leitura = pcm_fonte.ler_gestao_sem_esperar(current_app.config)
        tarefas = None if leitura is None or leitura.dados is None else (leitura.dados.get("tarefas") or [])
    except Exception:       # noqa: BLE001 — sem as tarefas, a gaveta diz que está carregando em vez de cair
        _log.exception("Visão do gestor: a Gestão PCM não abriu")
        tarefas = None
    d = visao_gestor.semana_detalhe(tarefas, uids, base.lig.usina_do_fracttal, w, visao._agora().date())
    r = current_app.make_response(render_template("campo/_gestor_semana.html", d=d, sem_usinas=sem_usinas))
    r.headers["Cache-Control"] = "no-store"
    return r


# ── o ofensor não mapeado, detalhado pela cascata da Análise da usina (no clique) ───────────────────────────────────────
# Levi, 30/11/2026: o alerta "Ofensor não mapeado" tem que dizer ONDE a energia foi. A resposta é a cascata que a
# plataforma já monta (`/api/cascata`): possível - geração = perda de irradiação (externo) + trackers + desligamentos +
# o que NENHUM desses explica (o ofensor não mapeado). Cópia de 10 min por (usina, ano, mês): a conta da plataforma é
# pesada (série diária, livro de paradas, Fracttal) e o gestor abre a mesma usina várias vezes. A falha NÃO é guardada:
# a próxima abertura tenta de novo.
_COPIA_S = 600
_COPIA: dict = {}
_TRAVA_COPIA = threading.Lock()


def _ler_cascata(usina: str, ano: int, mes: int) -> tuple[dict | None, str]:
    """(cascata, "") ou (None, motivo curto). Nunca levanta: sem dado não se inventa (Levi, 30/11/2026)."""
    chave = (usina, ano, mes)
    with _TRAVA_COPIA:
        c = _COPIA.get(chave)
        if c and time.monotonic() - c[0] < _COPIA_S:
            return c[1], ""
    url, token = current_app.config.get("NEXUS_PLATAFORMA_URL"), current_app.config.get("NEXUS_PLATAFORMA_TOKEN")
    if not url or not token:
        return None, "a plataforma não está ligada neste servidor"
    from ...performance import ponte
    try:
        r = ponte.enviar(**ponte.montar_pedido(url, token, "GET", "/api/cascata",
                                               [("usina", usina), ("ano", str(ano)), ("mes", str(mes))], None, None))
        if r.status_code != 200:
            return None, f"a plataforma respondeu {r.status_code}"
        d = r.json()
    except ValueError:
        return None, "a resposta da plataforma não pôde ser lida"
    except Exception as e:      # noqa: BLE001 — a rota nunca cai por causa da plataforma
        _log.warning("Visão do gestor: a cascata de %s não veio (%s)", usina, type(e).__name__)
        return None, f"a plataforma não respondeu ({type(e).__name__})"
    if not isinstance(d, dict):
        return None, "a resposta da plataforma não pôde ser lida"
    if not d.get("ok"):
        return None, str(d.get("motivo") or "a plataforma não montou a cascata")[:120]
    with _TRAVA_COPIA:
        agora = time.monotonic()
        for k in [k for k, v in _COPIA.items() if agora - v[0] >= _COPIA_S]:      # a cópia vencida não fica para sempre
            del _COPIA[k]
        _COPIA[chave] = (agora, d)
    return d, ""


def _mwh(v) -> str:
    """Energia em MWh com vírgula decimal e ponto de milhar (pt-BR); sem número, o travessão."""
    if not isinstance(v, (int, float)):
        return "—"
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " MWh"


def _data_br(iso) -> str:
    p = str(iso or "")[:10].split("-")
    return f"{p[2]}/{p[1]}/{p[0]}" if len(p) == 3 and all(p) else ""


@bp.route("/gestor/ofensor/<int:usina_id>")
def gestor_ofensor(usina_id: int):
    """O pedaço do ofensor de uma usina (`?ano=&mes=`, padrão o mês corrente em UTC-3). Sem poder, 403 com a regra."""
    quem = quem_ve_o_gestor()
    if not quem["pode"]:
        return _sem_poder(quem)
    hoje = visao._agora()
    try:
        ano, mes = int(request.args.get("ano") or hoje.year), int(request.args.get("mes") or hoje.month)
        if not (1 <= mes <= 12 and 2000 <= ano <= 2100):
            raise ValueError
    except ValueError:
        return _sem_poder({"aviso": "Mês inválido: use ano e mês numéricos (por exemplo ano=2026&mes=11)."}, 400)
    usina = str(((getattr(visao._Base(), "por_id", None) or {}).get(usina_id) or {}).get("nome") or "")
    if not usina:
        return _sem_poder({"aviso": "Usina não encontrada no cadastro."}, 404)
    d, motivo = _ler_cascata(usina, ano, mes)
    if d:
        ger, pos = d.get("geracao"), d.get("possivel")
        d = dict(d, abaixo=(pos - ger) if isinstance(pos, (int, float)) and isinstance(ger, (int, float)) else None,
                 deslig=sum(d.get(k) or 0 for k in ("perda_rede", "perda_equip")),
                 # Fracttal fora: a plataforma devolve 0 nas quedas e põe tudo no "não explicado"; trackers fora, o
                 # mesmo no degrau dele. Nenhum dos dois é leitura (Levi, 30/11/2026: sem dado não se inventa)
                 sem_fracttal=d.get("fracttal_ok") is False, sem_trk=d.get("trk_ok") is False,
                 abertos=[dict(a, desde_br=_data_br(a.get("desde"))) for a in (d.get("abertos") or [])
                          if isinstance(a, dict)])
    r = current_app.make_response(render_template("campo/_gestor_ofensor.html", d=d, motivo=motivo, usina=usina,
                                                  ano=ano, mes=mes, mwh=_mwh))
    r.headers["Cache-Control"] = "no-store"
    return r
