"""As Anotações do responsável da Minha equipe (01/12/2026): o contexto da página (as notas no topo da coluna do dia no
kanban, o lembrete no cabeçalho, a janela da anotação) e as rotas (salvar, excluir, histórico). O livro e as contas
puras moram em `nexus/campo/anotacoes_responsavel.py`; a página, em `minha_equipe_tela.py` (que só chama `contexto` e
`barra`).

Levi, 01/12/2026: "o cara bota lá a equipe, a usina e um título só. Se ele quiser, ele coloca alguma observação também
[...] a gente pode incluir como notas do supervisor, que ficaria em cima na parte da programação, tá? Ocupando menos
espaço, mostrando só o título. E aí, quando ele clica, aparece mesmo um formatinho de nota, de um bloco de notas bem legal
[...] anotações do responsável"; "vai aparecer ali naquele espaço vazio, paralelo à equipe [...] extremo lado direito,
[...] um lembrete para ele, daquela atividade". Levi, 02/12/2026 (a faixa acima do kanban saiu): "eu queria não que ela
aparecesse uma barra em cima dos dias. Eu queria que ela entrasse, entre aspas, na programação semanal e ela ficasse ali
no topo [...] Fica na mesma estrutura do Kanban. Vai entrar dentro do Kanban, na verdade".

As rotas moram debaixo de `/t/campo/responsaveis/equipe/` e herdam o portão da Visão do responsável. Gravar exige o login
de pessoa (Microsoft ou Fracttal), como o "Pedir a um setor": a senha de administrador não diz quem é a pessoa, e o evento
leva quem fez. As anotações são do responsável da página (quem vê a Minha equipe dele vê as anotações dele); editar e
excluir, o autor ou o administrador. O cliente nunca vê: 403. O POST de outro site é recusado (`_de_outro_site`, a régua
de toda gravação do Nexus).

Salvar e excluir respondem na hora (Levi, 02/12/2026: "demorou uns 20 segundos para salvar uma coisa que é pouco dado
[...] tem que ser meio que instantâneo"): o POST confere pela cópia da página (o livro mais as pendentes) e põe a linha
na fila do gravador por trás (`AR.enfileirar`); a página seguinte já mostra a nota, com o "gravando…" até o banco a ter.
A recusa que só o livro relido vê (a nota que outro Nexus excluiu) volta como o aviso de erro desta página
(`AR.avisos_de`)."""
from __future__ import annotations

import logging
import re
import uuid
from datetime import date, timedelta, timezone
from urllib.parse import urlencode

from flask import abort, current_app, make_response, redirect, render_template, request, session

from ...auth import setor_telas
from ...auth.origem import de_outro_site
from ...campo import anotacoes_responsavel as AR
from ...campo import minha_equipe as ME
from ...campo import responsaveis as campo_resp
from ...pcm import historico_banco as HB
from ...pcm import quadro as Q
from ...prefixo import na_raiz
from . import bp

_log = logging.getLogger(__name__)
_BRT = timezone(timedelta(hours=-3))
CAMINHO = "/t/campo/responsaveis/equipe"
# o motivo do formulário apagado (o mesmo do "Pedir a um setor": a senha de administrador não diz quem é a pessoa)
SEM_LOGIN = "Anotar exige o login de pessoa (Microsoft ou Fracttal)"
AVISO = "minha_equipe_notas_aviso"         # o ok ou o erro do salvar e do excluir, na sessão: só desta página
CONFIRMA_EXCLUIR = "Excluir esta anotação? Ela sai da programação e do histórico."
# os filtros que voltam com a Minha equipe depois de salvar (os mesmos do "Voltar para a programação")
_VOLTA = ("semana", "rodada", "equipe", "usina", "q")
# o que a barra de filtros tira junto ao tirar um filtro (o aviso do Gravar e o "mostrar todas" eram da página de antes)
_DA_PAGINA = ("feito", "n", "commit", "ok", "erro", "todos", "pend")
_DIAS = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def _meu_hmac() -> str:
    from ..comando import _meu_hmac as hmac_do_login
    return hmac_do_login()


def _dia_txt(d) -> str:
    return f"{_DIAS[d.weekday()]} {d.strftime('%d/%m')}" if d else "sem dia"


def _quando_txt(dt) -> str:
    return dt.astimezone(_BRT).strftime("%d/%m/%Y às %H:%M") if dt else ""


def _sem_texto(n: dict) -> dict:
    """A anotação que não abriu com a chave deste Nexus: a página diz, nunca inventa o texto."""
    if n.get("legivel"):
        return n
    return dict(n, titulo="Anotação cifrada: não abriu com a chave deste Nexus", anotacao="", equipe="")


def _para_tela(n: dict, nomes: dict, meu: str, admin: bool, hoje) -> dict:
    """A anotação como a página e o JS a usam (o bloco de notas do clique e o lembrete)."""
    n = _sem_texto(n)
    autor = n.get("autor") or "alguém sem nome no registro"
    uid = n.get("usina_id")
    # sem usina (opcional desde 02/12/2026): vazio; com usina que saiu das dele, o nome de quando foi escrita
    usina = (nomes.get(uid) or n.get("usina_txt") or "usina fora das dele") if uid else (n.get("usina_txt") or "")
    # o id da usina vai junto (11/12/2026): o filtro de usina da Minha equipe, no navegador, esconde a nota de outra
    return {"id": n["id"], "usina": usina, "usina_id": uid or None,
            "equipe": n.get("equipe") or "", "titulo": n.get("titulo") or "", "anotacao": n.get("anotacao") or "",
            "dia": n["dia"].isoformat() if n.get("dia") else "",
            "dia_txt": "Hoje" if n.get("dia") == hoje else _dia_txt(n.get("dia")),
            "turno": n.get("turno") or "", "turno_rot": n.get("turno_rot") or "",
            "autor": autor, "criada_txt": _quando_txt(n.get("criada_em")),
            "editada_txt": (f"editada por {n.get('editada_por') or 'alguém sem nome no registro'} em "
                            f"{_quando_txt(n['editada_em'])}") if n.get("editada_em") else "",
            "pode": AR.pode_mexer(n, meu, admin), "gravando": bool(n.get("gravando"))}


def _volta(fonte) -> list[tuple[str, str]]:
    return [(k, str(fonte.get(k))[:80]) for k in _VOLTA if fonte.get(k)]


def url_sem(*params) -> str:
    """O endereço desta página sem os `params` (o × da etiqueta do filtro e o Limpar do painel)."""
    q = [(k, v) for k, v in request.args.items(multi=True) if k not in params and k not in _DA_PAGINA]
    return CAMINHO + ("?" + urlencode(q) if q else "")


def barra() -> dict:
    """Os endereços da barra de filtros compacta (01/12/2026): o × de cada etiqueta e o Limpar do painel."""
    return {"sem_equipe": url_sem("equipe"), "sem_usina": url_sem("usina"), "limpar": url_sem("equipe", "usina")}


def no_kanban(notas: list[dict], seg, colunas: list[str]) -> dict[str, list[dict]]:
    """As notas no topo da coluna do dia delas (Levi, 02/12/2026: "ela ficasse ali no topo"): {o dia da coluna ("seg"...):
    [as notas, na ordem em que vieram]}. `seg` = a segunda da semana mostrada; `colunas` = os dias das colunas do kanban
    (o `id` de cada uma, os de `pcm.quadro.DIAS`). A chave é o dia da COLUNA, e não a data, porque o kanban (que é o do
    Quadro do PCM) só conhece o `c.id`.
    - a nota de fora da semana mostrada não entra (fica no histórico; a do futuro aparece quando a semana dela for a
      mostrada);
    - o dia sem coluna (o sábado e o domingo da semana de segunda a sexta, ou o dia sem tarefa nenhuma na semana, que o
      Quadro não desenha) vai no topo da última coluna antes dele, ou da primeira se não há nenhuma antes, com o dia
      escrito no cartão (`outro_dia`, "sáb 10/10"); na coluna dela, `outro_dia` fica vazio."""
    if seg is None or not colunas:
        return {}
    data_de = {d: seg + timedelta(days=Q.DIAS.index(d)) for d in colunas if d in Q.DIAS}
    ordem = sorted(data_de, key=data_de.get)
    if not ordem:
        return {}
    coluna_do_dia = {v: k for k, v in data_de.items()}
    fim = seg + timedelta(days=6)
    out: dict[str, list[dict]] = {}
    for x in notas:
        try:
            dia = date.fromisoformat(str(x.get("dia") or ""))
        except ValueError:
            continue
        if not seg <= dia <= fim:
            continue
        col, outro = coluna_do_dia.get(dia), ""
        if col is None:
            antes = [d for d in ordem if data_de[d] < dia]
            col, outro = (antes[-1] if antes else ordem[0]), _dia_txt(dia)
        out.setdefault(col, []).append(dict(x, outro_dia=outro))
    return out


def _segunda(sem) -> date | None:
    """A segunda da semana mostrada (`sem["week"]`, "2026-W41"); sem semana (o Quadro que não abriu), nada."""
    try:
        return HB.segunda((sem or {}).get("week") or "")
    except ValueError:
        return None


def contexto(cfg, nome: str, pid: int, minhas: list[dict], equipes: list[str], sem: dict | None = None,
             quadro: dict | None = None) -> dict:
    """O que a página leva das anotações do responsável `nome` (pessoa `pid`): as notas no topo da coluna do dia no
    kanban da semana mostrada (`sem`, `quadro`: a semana e o kanban do Quadro, o `q` da página; `por_dia`, que a página
    passa ao kanban como `me_notas_por_dia`), o lembrete do turno de agora, o dado do JS (as de ontem em diante, para o lembrete conferir o
    turno no navegador, e as do kanban, para o clique), a janela do formulário e o aviso do último salvar. O livro que não
    abre vira o aviso no lugar das notas (a regra 13: o resto da página segue), nunca um 500."""
    agora = AR._agora()
    hoje = agora.astimezone(_BRT).date()
    _dia_t, turno_t = AR.turno_de(agora)
    meu, admin = _meu_hmac(), bool(session.get("admin"))
    nomes = {u["usina_id"]: u["usina"] for u in minhas}
    q = urlencode({"responsavel": nome})
    out = {"por_dia": {}, "lembrete": [], "dados": {"notas": [], "regua": [list(t) for t in AR.REGUA]},
           "erro": "", "aviso": session.pop(AVISO, None) or {}, "tem_login": bool(meu), "sem_login": SEM_LOGIN,
           "turnos": AR.TURNOS, "turno_agora": turno_t, "hoje": hoje.isoformat(), "novo_id": uuid.uuid4().hex[:12],
           # o Excluir leva o código dele: com o mesmo do Salvar, o 2º envio da mesma página seria tomado por repetido
           "novo_id_excluir": uuid.uuid4().hex[:12], "usinas_lista": ME.nomes_das_usinas(minhas),
           "usina_equipe": {u["usina"]: u.get("equipe") or "" for u in minhas if u.get("usina")},
           "equipes_lista": list(equipes), "titulo_max": AR.TITULO_MAX, "anotacao_max": AR.ANOTACAO_MAX,
           "equipe_max": AR.EQUIPE_MAX, "volta": _volta(request.args), "confirma_excluir": CONFIRMA_EXCLUIR,
           "url_salvar": f"{CAMINHO}/notas/salvar?{q}", "url_excluir": f"{CAMINHO}/notas/excluir?{q}",
           "url_historico": f"{CAMINHO}/notas/historico?{q}"}
    colunas = [c.get("id") for c in (quadro or {}).get("colunas") or []]
    try:
        out.update(_anotacoes(cfg, pid, nomes, meu, admin, agora, hoje, _segunda(sem), colunas))
    except Exception as e:      # noqa: BLE001 — o livro fora (ou uma linha estranha): o aviso no lugar das notas
        _log.exception("Minha equipe: as anotações do responsável não abriram")
        out["erro"] = type(e).__name__
    # as recusadas na hora de gravar, por trás: o aviso de erro desta Minha equipe, uma vez (o livro fora não o segura)
    try:
        out["avisos_gravacao"] = AR.avisos_de(cfg, pid)
    except Exception:           # noqa: BLE001
        _log.exception("Minha equipe: os avisos da gravação das anotações não abriram")
        out["avisos_gravacao"] = []
    return out


def _anotacoes(cfg, pid, nomes, meu, admin, agora, hoje, seg, colunas) -> dict:
    """As notas do kanban (por dia da coluna), o lembrete e o dado do JS das anotações do responsável `pid`."""
    todas = AR.estado(cfg, AR.linhas(cfg))
    dele = sorted((n for n in todas.values() if n.get("responsavel_pid") == pid), key=AR._chave_ordem)
    tela = {n["id"]: _para_tela(n, nomes, meu, admin, hoje) for n in dele}
    lembrete = [tela[n["id"]] for n in AR.lembrete(dele, agora)]
    agora_ids = {x["id"] for x in lembrete}
    # a do turno de agora fica destacada no kanban, como era na faixa (o JS confere a cada minuto)
    por_dia = no_kanban([dict(tela[n["id"]], agora=n["id"] in agora_ids) for n in dele], seg, colunas)
    no_quadro = {x["id"] for xs in por_dia.values() for x in xs}
    ontem = hoje - timedelta(days=1)
    notas = [tela[n["id"]] for n in dele if n.get("dia") and (n["dia"] >= ontem or n["id"] in no_quadro)]
    return {"por_dia": por_dia, "lembrete": lembrete,
            "dados": {"notas": notas, "regua": [list(t) for t in AR.REGUA]}}


# ── as rotas ────────────────────────────────────────────────────────────────────────────────────────────────────
def _portao_de_gravar():
    if _e_cliente():
        abort(403)
    if de_outro_site():
        abort(403)


def _dono():
    """(nome, pessoa_id, as usinas dele) do responsável da página (o `?responsavel=` da ação); 404 sem UM responsável."""
    from . import minha_equipe_tela as MET
    leitura = campo_resp.visao_responsaveis()
    d = leitura.dados or {}
    nome, pid = MET.responsavel_pedido(d, leitura)
    if pid is None:
        abort(404)
    return nome, pid, ME.usinas_do_responsavel(d.get("usinas") or [], nome)


def _voltar(nome: str, ok: str = "", erro: str = ""):
    session[AVISO] = {"ok": ok, "erro": erro}
    f = request.form
    q = [("responsavel", nome)] + [(k, str(f.get("v_" + k))[:80]) for k in _VOLTA if f.get("v_" + k)]
    return redirect(na_raiz(CAMINHO) + "?" + urlencode(q), code=303)


def _quem() -> tuple[str, str, int | None]:
    """(o código do e-mail do login, o nome, o pessoa_id do cadastro). Sem o login de pessoa, recusa."""
    from ...campo import visao
    u = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    email = str(u.get("email") or "").strip().lower()
    nome = " ".join(str(u.get("nome") or "").split()) or email
    meu = _meu_hmac()
    if not email or not meu:
        raise AR.Recusada(SEM_LOGIN + ": nada foi gravado.")
    try:
        pid = visao.pessoa_do_login(email, nome)
    except Exception:           # noqa: BLE001 — sem o cadastro: fica o código do e-mail (regra 4: não liga = vazio)
        pid = None
    return meu, nome, pid


def _id_do_form(v) -> str:
    v = str(v or "").strip().lower()
    return v if re.fullmatch(r"[0-9a-f]{12}", v) else ""


def _conferir_na_copia(cfg, copia: list[dict], aid: str, pid: int, meu: str, admin: bool) -> None:
    """A permissão de editar e excluir pela cópia da página (o livro mais as pendentes: a nota criada há pouco, ainda na
    fila, já se edita), sem esperar o banco. O gravador confere de novo no livro relido (`AR.conferir_dono`)."""
    try:
        AR.conferir_dono(cfg, aid, pid, meu, admin)(copia)
    except AR.Recusada as e:
        m = str(e)
        raise AR.Recusada(f"{m[:1].upper()}{m[1:]}: nada foi gravado.") from None


@bp.route("/responsaveis/equipe/notas/salvar", methods=["POST"])
def responsaveis_equipe_notas_salvar():
    """Cria a anotação (sem `anotacao_id`) ou edita (com ele). Volta à Minha equipe com o aviso de sempre, na hora: a
    linha vai para a fila do gravador por trás."""
    _portao_de_gravar()
    nome, pid, minhas = _dono()
    cfg = current_app.config
    f = request.form
    aid = _id_do_form(f.get("anotacao_id"))
    eid = _id_do_form(f.get("novo_id")) or uuid.uuid4().hex[:12]
    try:
        meu, quem, pessoa_id = _quem()
        from ...campo import visao
        agora = AR._agora()
        try:
            nomes_equipe = visao._Base().nome_equipe
        except Exception:       # noqa: BLE001 — sem o cadastro, a equipe vai sem id (não liga = vazio)
            nomes_equipe = {}
        campos = AR.validar(f, minhas, nomes_equipe, agora.astimezone(_BRT).date())
        admin = bool(session.get("admin"))
        if aid:
            _conferir_na_copia(cfg, AR.linhas(cfg), aid, pid, meu, admin)
        linha = AR.linha_do_evento(cfg, evento="editou" if aid else "criou", anotacao_id=aid or eid, eid=eid,
                                   agora=agora, responsavel_pid=pid, pessoa_id=pessoa_id, pessoa_hmac=meu, quem=quem,
                                   campos=campos)
        AR.enfileirar(cfg, linha, admin=admin)
    except AR.Recusada as e:
        return _voltar(nome, erro=str(e))
    except Exception as e:      # noqa: BLE001 — o banco que falhou na gravação: a página diz, nada some calado
        _log.exception("Minha equipe: a anotação não foi gravada")
        return _voltar(nome, erro=f"A anotação não foi gravada agora ({type(e).__name__}). Tente de novo.")
    return _voltar(nome, ok="Anotação salva.")


@bp.route("/responsaveis/equipe/notas/excluir", methods=["POST"])
def responsaveis_equipe_notas_excluir():
    """Exclui a anotação (o evento `excluiu`: o banco não apaga, ela sai do kanban e do histórico)."""
    _portao_de_gravar()
    nome, pid, _minhas = _dono()
    cfg = current_app.config
    f = request.form
    aid = _id_do_form(f.get("anotacao_id"))
    eid = _id_do_form(f.get("novo_id")) or uuid.uuid4().hex[:12]
    try:
        meu, quem, pessoa_id = _quem()
        if not aid:
            raise AR.Recusada("Anotação desconhecida: nada foi excluído.")
        admin = bool(session.get("admin"))
        copia = AR.linhas(cfg)
        _conferir_na_copia(cfg, copia, aid, pid, meu, admin)
        # a linha do evento repete o dia, o turno e a usina da anotação, pela cópia (o gravador confere no livro relido)
        antes = AR.estado(cfg, copia).get(aid) or {}
        linha = AR.linha_do_evento(cfg, evento="excluiu", anotacao_id=aid, eid=eid, agora=AR._agora(),
                                   responsavel_pid=pid, pessoa_id=pessoa_id, pessoa_hmac=meu, quem=quem, antes=antes)
        AR.enfileirar(cfg, linha, admin=admin)
    except AR.Recusada as e:
        return _voltar(nome, erro=str(e))
    except Exception as e:      # noqa: BLE001
        _log.exception("Minha equipe: a anotação não foi excluída")
        return _voltar(nome, erro=f"A anotação não foi excluída agora ({type(e).__name__}). Tente de novo.")
    return _voltar(nome, ok="Anotação excluída.")


@bp.route("/responsaveis/equipe/notas/historico")
def responsaveis_equipe_notas_historico():
    """O pedaço do histórico (a janela "Histórico das anotações"): as anotações do responsável cujo turno acabou, da mais
    nova para a mais velha."""
    if _e_cliente():
        abort(403)
    nome, pid, minhas = _dono()
    cfg = current_app.config
    agora = AR._agora()
    hoje = agora.astimezone(_BRT).date()
    itens, erro = [], ""
    try:
        dele = [n for n in AR.estado(cfg, AR.linhas(cfg)).values() if n.get("responsavel_pid") == pid]
        nomes = {u["usina_id"]: u["usina"] for u in minhas}
        itens = [_para_tela(n, nomes, "", False, hoje) for n in AR.historico(dele, agora)][:300]
    except Exception as e:      # noqa: BLE001 — o livro fora: a janela diz
        _log.exception("Minha equipe: o histórico das anotações não abriu")
        erro = type(e).__name__
    r = make_response(render_template("campo/_minha_equipe_notas_historico.html", itens=itens, erro=erro,
                                      responsavel=nome))
    r.headers["Cache-Control"] = "no-store"
    return r
