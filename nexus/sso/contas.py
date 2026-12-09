"""A conta da empresa terceira da zeladoria (07/12/2026; desenho em
`docs/superpowers/specs/2026-12-07-conta-empresa-terceira-design.md`).

O CPF na porta do link da OS saiu (Levi, ao revisar: "o jeito que tá aí com o CPF não dá certo não"). No lugar, uma conta
por empresa, só usuário e senha ("nome de usuário e fodase"); o resto vem do cadastro de fornecedores do Radar. A
zeladoria gera o link de senha (`/t/sso/conta/<código>`) e manda pelo WhatsApp; a empresa cria o usuário e a senha; quem
esquece pede um link novo à zeladoria ("Quando esquece a senha a zeladoria pode criar um link novo").

O código do link e o passe são assinados pelo Nexus (nada guardado além da conta): o link leva a `geracao` da conta e
vale uma vez (criar a senha avança a geração, e o link novo também); o passe leva a `sessao`, que avança a cada senha
nova (os celulares que entraram antes saem). A conta grava pelo gravador do SSO, cifrada, e fica fora da API do site.

Toda recusa é `Invalido(frase, status)`: a rota devolve a frase como `{"erro": ...}`.
"""
from __future__ import annotations

import re
from datetime import datetime

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from . import osg
from . import tabelas as T

LINK_S = 7 * 24 * 3600            # o link de senha vale 7 dias
PASSE_S = 30 * 24 * 3600          # a empresa entra uma vez no celular e segue 30 dias sem digitar
USUARIO = re.compile(r"^[a-z0-9._-]{3,40}$")
SENHA_MIN, SENHA_MAX = 8, 200     # o teto: a conta do scrypt numa senha de 1 MB pesaria na máquina
QUEM = "zeladoria"
# a conta da senha que não existe também custa o scrypt: o tempo da resposta não diz se o usuário existe
_HASH_FALSO = generate_password_hash("nexus-senha-que-nao-existe")


class Invalido(Exception):
    def __init__(self, frase: str, status: int = 400):
        super().__init__(frase)
        self.frase, self.status = frase, status


def _agora() -> datetime:
    return datetime.now(osg.BRT)


def _ser(sal: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.secret_key, salt=sal)


def _radar() -> dict:
    from . import osg_rotas
    return osg_rotas._radar()


# ── o Radar ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def fornecedores(radar: dict) -> list[dict]:
    """Os fornecedores do Radar que não foram para a lixeira."""
    return [f for f in (radar or {}).get("fornecedores") or [] if not f.get("excluido") and f.get("id") is not None]


def fornecedor(radar: dict, fid) -> dict | None:
    return next((f for f in fornecedores(radar) if str(f.get("id")) == str(fid)), None)


def empresa_atual(conta: dict, radar: dict) -> str | None:
    """O nome da empresa como está hoje no Radar (o fornecedor renomeado segue achando as OS dele); o fornecedor que foi
    para a lixeira não tem empresa: a conta não acha OS nenhuma."""
    f = fornecedor(radar, conta.get("fornecedor_id")) if conta else None
    return str(f.get("empresa") or "").strip() or None if f else None


def os_da_conta(conta: dict, radar: dict, o: dict) -> bool:
    """A OS ou o serviço é da empresa da conta? O serviço guarda o fornecedor do Radar (a ligação pelo id); a OS antiga
    do Radar só tem o nome da empresa, casado sem acento, caixa nem espaço."""
    if o.get("fornecedor_id"):
        return str(o["fornecedor_id"]) == str(conta.get("fornecedor_id")) and bool(fornecedor(radar, o["fornecedor_id"]))
    emp = empresa_atual(conta, radar)
    return bool(emp) and osg.chave_empresa(o.get("empresa")) == osg.chave_empresa(emp)


def oss_da_conta(conta: dict, radar: dict, abas: dict | None = None) -> list[dict]:
    """Os serviços em campo e as OS abertas do Radar da empresa da conta."""
    return [o for o in osg.trabalhos(radar, abas) if o["aberta"] and os_da_conta(conta, radar, o)]


# ── a conta no estado do SSO ────────────────────────────────────────────────────────────────────────────────────────
def contas(abas: dict) -> list[dict]:
    return list((abas or {}).get(T.ABA_CONTAS) or [])


def conta_do_fornecedor(abas: dict, fid) -> dict | None:
    return next((c for c in contas(abas) if str(c.get("fornecedor_id")) == str(fid)), None)


def conta_por_id(abas: dict, cid) -> dict | None:
    return next((c for c in contas(abas) if str(c.get("id")) == str(cid)), None)


def conta_por_usuario(abas: dict, usuario) -> dict | None:
    u = str(usuario or "").strip().lower()
    return next((c for c in contas(abas) if u and c.get("usuario") == u), None) if u else None


def conta_da_empresa(abas: dict, radar: dict, empresa) -> dict | None:
    """A conta do fornecedor do Radar cujo nome casa com o texto da OS (`fornecedor_texto`), ou None."""
    k = osg.chave_empresa(empresa)
    f = next((f for f in fornecedores(radar) if k and osg.chave_empresa(f.get("empresa")) == k), None)
    return conta_do_fornecedor(abas, f["id"]) if f else None


def situacao(conta: dict | None) -> str:
    """"sem_conta", "link" (o link de senha saiu e a senha ainda não foi criada), "ativa" ou "desativada"."""
    if not conta:
        return "sem_conta"
    if conta.get("ativa") is False:
        return "desativada"
    if conta.get("senha_hash"):
        return "ativa"
    return "link" if conta.get("link_em") else "sem_conta"


def equipe(abas: dict, empresa: str | None) -> list[str]:
    """Os nomes da equipe da empresa com a integração de segurança aprovada (a presença aprovada com a empresa casada pelo
    nome): a sugestão de quem assina a APR. A regra de verdade é a do servidor (`osg.tem_integracao`, qualquer
    integração aprovada); aqui só a lista, porque a empresa da presença é texto digitado."""
    k = osg.chave_empresa(empresa)
    if not k:
        return []
    nomes = {" ".join(str(p.get("nome_completo") or "").split()) for p in (abas or {}).get("iv_presencas") or []
             if p.get("status_aprovacao") == "aprovado" and osg.chave_empresa(p.get("empresa_contratada")) == k}
    return sorted((n for n in nomes if n), key=osg._sem_acento)


def _gravar(g, linha: dict, por: str) -> None:
    g.aplicar([{"op": "upsert", "aba": T.ABA_CONTAS, "linhas": [linha], "filtros": []}],
              {"email": por or QUEM, "status": "aprovado"}, g.estado["versao"], interno=True)


# ── o link de senha ─────────────────────────────────────────────────────────────────────────────────────────────────
def link_de(codigo: str) -> str:
    from ..prefixo import na_raiz
    from . import api
    return api.endereco_publico() + na_raiz(f"/t/sso/conta/{codigo}")


def gerar_link(g, fid, por: str, radar: dict | None = None) -> str:
    """O link de senha da empresa (a 1ª senha ou a senha esquecida). Cria a conta se não existe; o link novo mata o
    velho. A conta desativada não ganha link: reative antes (o clique sem querer não devolve o acesso)."""
    f = fornecedor(_radar() if radar is None else radar, fid)
    if f is None:
        raise Invalido("Este fornecedor não está no Radar (ou foi para a lixeira).", 404)
    with g._trava:
        c = conta_do_fornecedor(g.estado["abas"], fid)
        if c is not None and c.get("ativa") is False:
            raise Invalido("A conta desta empresa está desativada. Reative antes de gerar o link.", 409)
        geracao = int((c or {}).get("geracao") or 0) + 1
        linha = {"fornecedor_id": str(f["id"]), "empresa": str(f.get("empresa") or "").strip() or None,
                 "geracao": geracao, "link_em": _agora().isoformat(), "link_por": por or QUEM}
        if c is not None:
            linha["id"] = c["id"]
        _gravar(g, linha, por)
        c = conta_do_fornecedor(g.estado["abas"], fid)
    return link_de(_ser("sso-conta-link").dumps({"c": str(c["id"]), "g": geracao}))


def ler_codigo(abas: dict, codigo: str) -> dict:
    """A conta do link de senha, ou a recusa: 404 (o código não é do Nexus), 410 (venceu, já foi usado ou trocado)."""
    try:
        d = _ser("sso-conta-link").loads(str(codigo or ""), max_age=LINK_S)
    except SignatureExpired:
        raise Invalido("Este link venceu (vale 7 dias). Peça um novo à zeladoria da Grid Co.", 410) from None
    except BadSignature:
        raise Invalido("Link inválido.", 404) from None
    c = conta_por_id(abas, d.get("c")) if isinstance(d, dict) else None
    if c is None:
        raise Invalido("Link inválido.", 404)
    if c.get("ativa") is False:
        raise Invalido("A conta desta empresa está desativada. Fale com a zeladoria da Grid Co.", 403)
    if int(c.get("geracao") or 0) != d.get("g"):
        raise Invalido("Este link já foi usado (ou a zeladoria gerou um novo). Se esqueceu a senha, peça um link novo à "
                       "zeladoria da Grid Co.", 410)
    return c


def criar_senha(g, codigo: str, usuario, senha, senha2) -> dict:
    """Grava o usuário e a senha pelo link (vale uma vez). Devolve a conta como ficou."""
    u = str(usuario or "").strip().lower()
    senha, senha2 = str(senha or ""), str(senha2 or "")
    ler_codigo(g.estado["abas"], codigo)
    if not USUARIO.match(u):
        raise Invalido("O usuário tem de 3 a 40 letras sem acento, números, ponto, hífen ou sublinhado, sem espaço.")
    if not SENHA_MIN <= len(senha) <= SENHA_MAX:
        raise Invalido(f"A senha precisa de {SENHA_MIN} ou mais caracteres.")
    if senha != senha2:
        raise Invalido("As duas senhas não são iguais.")
    hash_ = generate_password_hash(senha)          # fora da trava: o scrypt leva ~0,1 s
    with g._trava:
        c = ler_codigo(g.estado["abas"], codigo)    # de novo, sob a trava: dois cliques no mesmo link, um só vale
        outra = conta_por_usuario(g.estado["abas"], u)
        if outra is not None and str(outra["id"]) != str(c["id"]):
            raise Invalido("Este usuário já é de outra empresa. Escolha outro.")
        _gravar(g, {"id": c["id"], "usuario": u, "senha_hash": hash_, "geracao": int(c.get("geracao") or 0) + 1,
                    "sessao": int(c.get("sessao") or 0) + 1, "senha_em": _agora().isoformat()},
                f"conta:{c['id']}")
        return conta_por_id(g.estado["abas"], c["id"])


# ── entrar ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def entrar(abas: dict, usuario, senha) -> dict:
    c = conta_por_usuario(abas, usuario)
    senha = str(senha or "")[:SENHA_MAX]
    confere = check_password_hash((c or {}).get("senha_hash") or _HASH_FALSO, senha)
    if c is None or not c.get("senha_hash") or not confere:
        raise Invalido("Usuário ou senha não conferem.", 401)
    if c.get("ativa") is False:
        raise Invalido("A conta da empresa está desativada. Fale com a zeladoria da Grid Co.", 403)
    return c


def passe_de(conta: dict) -> str:
    return _ser("sso-conta-passe").dumps({"conta": str(conta["id"]), "s": int(conta.get("sessao") or 0)})


def ler_passe(abas: dict, passe: str) -> dict:
    """A conta do passe. O passe velho (outra senha, conta desativada, o passe do CPF de antes de 07/12) volta 401."""
    sair = Invalido("Entre de novo com o usuário e a senha da empresa.", 401)
    try:
        d = _ser("sso-conta-passe").loads(str(passe or ""), max_age=PASSE_S)
    except BadSignature:
        raise sair from None
    c = conta_por_id(abas, d.get("conta")) if isinstance(d, dict) else None
    if c is None or c.get("ativa") is False or not c.get("senha_hash") or int(c.get("sessao") or 0) != d.get("s"):
        raise sair
    return c


# ── a zeladoria ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _ligar(g, cid, ativa: bool, por: str) -> dict:
    with g._trava:
        c = conta_por_id(g.estado["abas"], cid)
        if c is None:
            raise Invalido("Conta não encontrada.", 404)
        if bool(c.get("ativa", True)) != ativa:
            _gravar(g, {"id": c["id"], "ativa": ativa}, por)
        return conta_por_id(g.estado["abas"], cid)


def desativar(g, cid, por: str) -> dict:
    """Tira a empresa de todos os celulares na hora (o passe confere a conta ativa a cada pedido)."""
    return _ligar(g, cid, False, por)


def reativar(g, cid, por: str) -> dict:
    """Devolve o acesso com a mesma senha (quem estava dentro volta sem digitar)."""
    return _ligar(g, cid, True, por)


def excluir(g, cid, por: str) -> dict:
    """Apaga a conta (09/12/2026, Levi: a conta criada de teste num fornecedor; "exclua a conta"): a linha sai do livro, o
    passe dos celulares deixa de valer no pedido seguinte (a conta não é achada) e a empresa volta a "Sem conta", pronta
    para um link novo. O histórico de versões da API guarda a linha antiga (só a T.I. apaga). Devolve a conta apagada."""
    with g._trava:
        c = conta_por_id(g.estado["abas"], cid)
        if c is None:
            raise Invalido("Conta não encontrada.", 404)
        g.aplicar([{"op": "delete", "aba": T.ABA_CONTAS, "linhas": [], "filtros": [["eq", "id", c["id"]]]}],
                  {"email": por or QUEM, "status": "aprovado"}, g.estado["versao"], interno=True)
        return c
