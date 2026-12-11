"""Os Insights das usinas do supervisor nas telas (11/12/2026): o lembrete ao entrar, o check e o bloco "Nas suas usinas
hoje" do Início e da Visão geral. A conta pura mora em `nexus/campo/insights_supervisor.py`; aqui, quem é o supervisor,
as usinas dele e a rota do lembrete.

Levi, 11/12/2026: "bora testar uns pop-ups de lembrete para os supervisores [...] poderia ter um check para os
supervisores [...] Faça uma visão na tela início e na parte de visão geral, para os supervisores aparecer isso".

- O supervisor é o Responsável O&M do login (`_responsavel_logado_pelo_cadastro`, o mesmo do Painel e da Minha equipe);
  as usinas dele são as mobilizadas com ele na ficha (a regra da Visão do responsável). O administrador sem usina não
  tem; o cliente nunca.
- Só lê o diagnóstico guardado (`insights_supervisor.guardados`): nada no pedido chama a IA, pega a trava ou monta dossiê.
- O check mora no navegador (localStorage), por pessoa e por dia, e a tela diz isso ("neste navegador"): é um TESTE (o
  "bora testar"), e assim nada novo vai ao banco. A pessoa vai no navegador como uma marca (HMAC do e-mail), nunca o
  e-mail. Se o teste pegar, o passo seguinte é o livro do check no banco, pelo `nexus/dados/CLAUDE.md`.
- A rota mora debaixo de /t/campo/responsaveis/: herda o portão da Visão do responsável."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time

from flask import abort, current_app, get_template_attribute, jsonify, make_response, request, session
from markupsafe import Markup

from ...auth import setor_telas
from ...campo import insights_supervisor as IS
from ...campo import visao
from ...comando import diagnostico as DG
from ...prefixo import na_raiz
from . import bp

_log = logging.getLogger(__name__)

TELA = "campo/responsaveis"


def pessoa_do_lembrete(email: str) -> str:
    """A marca da pessoa no navegador (a chave do check e do lembrete do dia): o HMAC do e-mail com a chave do Nexus,
    curto. O e-mail não vai ao localStorage; duas pessoas no mesmo navegador têm checks separados."""
    chave = str(current_app.config.get("NEXUS_SECRET_KEY") or current_app.secret_key or "nexus").encode("utf-8")
    return hmac.new(chave, str(email or "").strip().lower().encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def _pode_ver() -> bool:
    """Quem abre a Visão do responsável (o mesmo portão da rota). O cliente e o Modo cliente nunca."""
    if session.get("via") == "cliente" or setor_telas.em_modo_cliente():
        return False
    a = setor_telas.acesso()
    return bool(a.get("tudo") or TELA in (a.get("telas") or ()))


def usinas_do_responsavel(nome: str) -> list[dict]:
    """[{usina_id, usina}] das usinas mobilizadas cujo Responsável O&M é `nome` (a ficha da usina no cadastro, a mesma
    regra da Visão do responsável), em ordem de nome. Uma cópia do ciclo do cadastro (2 min, `visao._ciclo`): o Início
    não relê o cadastro a cada abertura."""
    if not nome:
        return []

    def ler():
        b = visao._Base()
        return sorted(({"usina_id": uid, "usina": str(u.get("nome") or "")} for uid, u in b.mobilizadas.items()
                       if b.responsavel_da_usina(uid) == nome), key=lambda x: visao._norm_nome(x["usina"]))
    return visao._ciclo(("insights_supervisor", nome), ler)


COPIA_S = 60
_COPIA: dict = {}


def _juntados(usinas: list[dict], dia: str) -> dict:
    """Os itens das usinas (`insights_supervisor.juntar` sobre os guardados), numa cópia curta (`COPIA_S`) por pasta, dia
    e usinas: o Início é a 1ª página de todos e não relê o disco nem refaz a conta a cada abertura. Medido em 11/12/2026
    no PC, o responsável de 34 usinas: sem o diagnóstico de hoje (8 arquivos procurados por usina) a leitura levava 8,2
    ms; com o diagnóstico cheio de todas (~370 itens), a conta levava 16,7 ms (o `para_tela`, que tira a conferência da
    Performance item a item, é 10,5 ms dela). O diagnóstico novo do dia aparece em até 1 minuto. A cópia é de leitura:
    quem a usa não a altera."""
    ids = tuple(int(u["usina_id"]) for u in usinas)
    chave = (str(DG._pasta(current_app.config, dia) or ""), dia, ids, tuple(u.get("usina") or "" for u in usinas))
    agora = time.time()
    g = _COPIA.get(chave)
    if g and agora - g[0] < COPIA_S:
        return g[1]
    out = IS.juntar(usinas, IS.guardados(current_app.config, list(ids), dia), dia)
    for k in [k for k, v in _COPIA.items() if agora - v[0] >= COPIA_S]:
        _COPIA.pop(k, None)
    _COPIA[chave] = (agora, out)
    return out


def bloco(usinas: list[dict]) -> dict:
    """O bloco das usinas pedidas: a conta pura sobre os diagnósticos guardados de hoje (ou o anterior), mais a marca da
    pessoa e o dia, que o JavaScript usa no check, e os ids das usinas na ordem (o "Ver mais" pede as mesmas)."""
    out = dict(_juntados(usinas, DG.hoje()))
    email = str((session.get("usuario") or {}).get("email") or "")
    out["pessoa"] = pessoa_do_lembrete(email) if email else ""
    out["ids"] = [int(u["usina_id"]) for u in usinas]
    return out


# o bloco leva só os mais urgentes de cada coluna; o resto vem no "Ver mais" (`responsaveis_insights_mais`). Medido em
# 11/12/2026 no PC, o responsável de 34 usinas com o diagnóstico cheio (os guardados reais trazem ~10 itens por usina:
# 4, 3 e 3 em média): com todos os ~370 itens na página, o Início ia de 44 KB a 408 KB e de ~12 ms a ~60 ms quente
VISIVEIS = 8
# o que os botões do Insights usam (`NexusDiag.botoesDoItem`): o resto do item não vai à página
_CAMPOS_DOS_BOTOES = ("usina_id", "usina", "lista", "texto", "os", "os_tipo", "destino", "ver", "pedido", "data", "situacao")


def _dados(x: dict) -> Markup:
    """O item para o atributo `data-isv-item` (entre aspas simples): o JSON curto, sem escapar o acento (o `tojson`
    escaparia cada "ç" em seis caracteres), com o que fecharia o atributo ou abriria uma tag escapado como no
    `htmlsafe_json_dumps` do Flask."""
    s = json.dumps({k: x.get(k) for k in _CAMPOS_DOS_BOTOES}, ensure_ascii=False, separators=(",", ":"))
    s = s.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e").replace("'", "\\u0027")
    return Markup(s)


def para_tela(b: dict) -> dict:
    """O bloco como o `_insights_supervisor.html` desenha: em cada coluna os `VISIVEIS` primeiros (com os `dados` dos
    botões), quantos ficam para o "Ver mais" (`resto`) e os ids da coluna inteira (o "· N vistos" conta os marcados de
    toda a coluna, inclusive os que ainda não vieram)."""
    cols = []
    for c in b["colunas"]:
        vis = [{**x, "dados": _dados(x)} for x in c["itens"][:VISIVEIS]]
        cols.append({**c, "visiveis": vis, "resto": max(0, c["n"] - VISIVEIS), "ids": [x["id"] for x in c["itens"]]})
    return {**b, "colunas": cols}


def responsavel_do_login() -> str:
    """O Responsável O&M de quem entrou (com pessoa), ou "" (o administrador pela senha, o cliente, quem não é
    responsável). Lê o cadastro só na 1ª vez da sessão (`_responsavel_logado_pelo_cadastro` guarda na sessão)."""
    u = session.get("usuario")
    if not (isinstance(u, dict) and u.get("email")) or not _pode_ver():
        return ""
    from . import _responsavel_logado_pelo_cadastro
    return _responsavel_logado_pelo_cadastro() or ""


def do_login() -> dict | None:
    """Os itens das usinas do supervisor que entrou (o lembrete e o Início); None para quem não é (ou não tem usina)."""
    nome = responsavel_do_login()
    usinas = usinas_do_responsavel(nome) if nome else []
    return bloco(usinas) if usinas else None


def lembrete_da_sessao() -> dict | None:
    """O que toda página do supervisor leva para o lembrete ao entrar (base.html): a rota, a marca da pessoa e o dia. Só
    da sessão (o responsável que o Início, o Painel ou a Aprovação já guardaram): nenhuma página lê o cadastro por causa
    dele. None = não abre lembrete."""
    u = session.get("usuario")
    nome = session.get("responsavel_padrao")
    if not (session.get("logado") and isinstance(u, dict) and u.get("email") and nome) or not _pode_ver():
        return None
    return {"url": na_raiz("/t/campo/responsaveis/insights"), "pessoa": pessoa_do_lembrete(u["email"]),
            "dia": DG.hoje(), "inicio": na_raiz("/") + "#isv"}


@bp.route("/responsaveis/insights")
def responsaveis_insights():
    """O lembrete ao entrar (JSON): os "Tem que fazer" mais urgentes das usinas do supervisor, sem os que ele marcou
    hoje neste navegador (`vistos`, os ids), até o teto. Quem não é supervisor recebe a lista vazia; o cliente, 403."""
    if session.get("via") == "cliente" or setor_telas.em_modo_cliente():
        abort(403)
    try:
        b = do_login()
    except Exception:            # noqa: BLE001 — o lembrete nunca derruba a página: sem ele, a janela não abre
        _log.exception("Insights do supervisor: o lembrete não montou")
        resp = jsonify(ok=False, supervisor=False, itens=[])
        resp.headers["Cache-Control"] = "no-store"
        return resp
    if not b:
        resp = jsonify(ok=True, supervisor=False, itens=[])
        resp.headers["Cache-Control"] = "no-store"
        return resp
    vistos = [v for v in (request.args.get("vistos") or "").split(",") if v.strip()]
    u = IS.urgentes(b["itens"], vistos)
    resp = jsonify(ok=True, supervisor=True, dia=b["dia"], pessoa=b["pessoa"], itens=u["itens"], restam=u["restam"],
                   total=u["total"], completo=b["completo"], usinas=b["usinas"], ver_tudo=na_raiz("/") + "#isv")
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/responsaveis/insights/mais")
def responsaveis_insights_mais():
    """O "Ver mais" de uma coluna do bloco (o Início e a Visão geral): os itens dela depois dos `VISIVEIS` primeiros, das
    usinas pedidas (`usinas`, os ids na ordem do bloco), no MESMO desenho (a macro `isv_item`), para a página só
    acrescentar. Lê o mesmo guardado, pela cópia curta. A usina que não é mobilizada no cadastro fica de fora; o
    cliente, 403."""
    if session.get("via") == "cliente" or setor_telas.em_modo_cliente():
        abort(403)
    lista = request.args.get("lista", "")
    if lista not in IS.URGENCIA:
        abort(400)
    pedidos = [int(i) for i in (request.args.get("usinas") or "").split(",") if i.strip().isdigit()][:500]
    b = visao._Base()
    usinas = [{"usina_id": uid, "usina": str(b.mobilizadas[uid].get("nome") or "")}
              for uid in dict.fromkeys(pedidos) if uid in b.mobilizadas]
    col = next(c for c in bloco(usinas)["colunas"] if c["lista"] == lista)
    item = get_template_attribute("_insights_supervisor.html", "isv_item")
    html = "".join(str(item({**x, "dados": _dados(x)})) for x in col["itens"][VISIVEIS:])
    resp = make_response(html)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.headers["Cache-Control"] = "no-store"
    return resp
