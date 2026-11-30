"""A Visão do gestor (Usinas 360°, 30/11/2026): quem vê e a casca da tela.

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não existe setor de gestor de contrato:
a pessoa é gestora quando o login dela é o `gestor_contrato_id` de alguma usina MOBILIZADA do cadastro (o mesmo cadastro e
a mesma ligação login -> pessoa de `visao.pessoa_do_login`). Usina que saiu da operação ou ainda não mobilizou não faz
ninguém gestor: o gestor dela não tem o que ver ali.

Duas guardas, de propósito: o item do menu (`setor_telas.acesso`, que chama `pessoa_gestora`) e o portão da própria
tela (`quem_ve_o_gestor`), porque o portão por setor fica desligado sem a NEXUS_PESSOA_HMAC (e nos testes) e a marca de
outro setor em Base -> Acessos abriria a tela. O cliente (sessão de cliente ou Modo cliente) nunca vê. Nesta entrega a
página é só a casca; o conteúdo vem nas tarefas seguintes do plano."""
import logging

from flask import current_app, render_template, request, session

from ...auth import setor_telas
from ...campo import visao
from ...dados import fatos as D
from . import bp

_log = logging.getLogger("nexus.campo.gestor")
REGRA = "A Visão do gestor é dos administradores e dos gestores de contrato do cadastro."


def _usuario() -> tuple[str, str]:
    u = session.get("usuario")
    if not isinstance(u, dict):
        return "", ""
    return str(u.get("email") or "").strip().lower(), str(u.get("nome") or "").strip()


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def pessoa_gestora(email: str, nome: str = "") -> dict | None:
    """{"pessoa_id", "nome"} se o login é o gestor de contrato de alguma usina MOBILIZADA; senão None. Qualquer falha na
    leitura do cadastro vira None (não sei = não mostra), e vai ao log só pelo tipo do erro."""
    try:
        b = visao._Base()
        pid = b.pessoa_do_login(email, nome)
        if not pid:
            return None
        if not any(D._id(u.get("gestor_contrato_id")) == pid for u in b.mobilizadas.values()):
            return None
        return {"pessoa_id": pid, "nome": b.nome_da_pessoa(pid, "Gestor")}
    except Exception as e:      # noqa: BLE001 — sem ler o cadastro, o item não aparece
        _log.warning("gestor: não consegui ler o cadastro para a Visão do gestor (%s)", type(e).__name__)
        return None


def pessoa_gestora_do_pedido(email: str, nome: str = "") -> dict | None:
    """O `pessoa_gestora` guardado no próprio pedido (o menu e o portão perguntam no mesmo clique; o cadastro é lido uma
    vez). No pedido, e não no `g`, pelo mesmo motivo do `setor_telas.acesso`: o `g` pode emprestar um contexto a vários."""
    guardado = getattr(request, "_nexus_gestor", None)
    if guardado is None:
        guardado = request._nexus_gestor = {"p": pessoa_gestora(email, nome)}
    return guardado["p"]


def quem_ve_o_gestor() -> dict:
    """{"pode", "aviso", "pessoa_id", "nome"}: o administrador, ou o gestor de contrato do cadastro; o cliente, nunca."""
    vazio = {"pode": False, "aviso": REGRA, "pessoa_id": None, "nome": ""}
    if _e_cliente():
        return vazio
    email, nome = _usuario()
    if session.get("admin"):
        p = pessoa_gestora_do_pedido(email, nome) if email else None
        return {"pode": True, "aviso": "", "pessoa_id": p["pessoa_id"] if p else None,
                "nome": (p or {}).get("nome") or nome}
    if not session.get("logado") or not email:
        return vazio
    p = pessoa_gestora_do_pedido(email, nome)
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
