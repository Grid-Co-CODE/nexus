"""A Visão do gestor (Usinas 360°, 30/11/2026): quem vê e a casca da tela.

Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". Não existe setor de gestor de contrato:
a pessoa é gestora quando o e-mail do login é o da ficha do `gestor_contrato_id` de alguma usina MOBILIZADA do cadastro
(só pelo e-mail, nunca pelo nome; a conta mora em `nexus/campo/gestores.py`). Usina que saiu da operação ou ainda não mobilizou não faz
ninguém gestor: o gestor dela não tem o que ver ali.

Duas guardas, de propósito: o item do menu (`setor_telas.acesso`, que pergunta a `campo/gestores`) e o portão da própria
tela (`quem_ve_o_gestor`), porque o portão por setor fica desligado sem a NEXUS_PESSOA_HMAC (e nos testes) e a marca de
outro setor em Base -> Acessos abriria a tela. O cliente (sessão de cliente ou Modo cliente) nunca vê. Nesta entrega a
página é só a casca; o conteúdo vem nas tarefas seguintes do plano."""

from flask import current_app, render_template, session

from ...auth import setor_telas
from ...campo import gestores
from . import bp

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
