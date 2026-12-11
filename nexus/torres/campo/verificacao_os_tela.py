"""A Verificação de OS (11/12/2026): a fila das OS em revisão no Fracttal, com a nota A/B/C de cada uma, as sugestões
para os campos que faltam, as pendências com o cliente ou com um setor da Grid e as mensagens prontas. É a página
entregue ao Levi (lógica e visual) trazida para dentro do Usinas 360°, logo depois da Aprovação de OS.

De onde vem cada coisa:
- a fila: a mesma da Aprovação (`regras_app._FILA_CACHE`, relida por trás a cada 10 min por `campo/aprovacao.py`); 0
  pedido novo ao Fracttal por visita;
- as subtarefas, os anexos e os recursos de cada OS: a leitura de fundo `campo/verificacao_os.py` (3 GET por OS, com o
  porteiro da cota), ou na hora, quando o card de uma OS ainda não lida abre;
- a nota, os critérios e as sugestões: as regras da página original, copiadas sem reescrever
  (`static/campo-verificacao-os-regras.js`), rodando no navegador sobre o que esta rota manda;
- as decisões e as pendências: o livro `nexus_verificacao_os` (`campo/verificacao_os_registro.py`);
- o "Analisar com IA": `campo/verificacao_os_ia.py`, com o prompt da página original, sem nome de pessoa.

O filtro (Levi, 11/12/2026: "Vai ser filtrada por responsável [...] Responsável da usina, responsável de campo, os dois são
a mesma coisa. E [...] Gestor de contrato"): Responsável UFV e Gestor de contrato, os dois digitáveis e no servidor, e
abrem em quem entrou. Quem decide (aprovar, devolver, aguardando o cliente, pendências e a IA): "É PCM, e o supervisores de
campo/UFV" — os setores PCM, Supervisão de Campo e Responsável UFV, e o administrador.

Nada aqui grava no Fracttal: aprovar a OS no Fracttal segue pela Aprovação de OS (o Concluir do OS Creator)."""
from __future__ import annotations

import gzip
import json
import logging
import time

from flask import abort, current_app, make_response, render_template, request, session

from ...auth import setor_telas
from ...auth.origem import de_outro_site
from ...cadastro import setor_ids as SID
from ...campo import aprovacao, regras_app, visao
from ...campo import verificacao_os as VO
from ...campo import verificacao_os_ia as VIA
from ...campo import verificacao_os_registro as VR
from . import bp

_log = logging.getLogger(__name__)

TELA = "verificacao-os"
QUEM_DECIDE = (SID.PCM, SID.SUPERVISAO_CAMPO, SID.RESPONSAVEL_UFV)
TODOS = "*"     # o "Todos" do campo: a escolha explícita de ver a fila inteira (vazio = o padrão de quem entrou)


def _e_cliente() -> bool:
    return session.get("via") == "cliente" or setor_telas.em_modo_cliente()


def _usuario() -> tuple[str, str]:
    u = session.get("usuario") if isinstance(session.get("usuario"), dict) else {}
    email = str(u.get("email") or "").strip().lower()
    return email, " ".join(str(u.get("nome") or "").split()) or email


def pode_decidir() -> bool:
    """PCM, Supervisão de Campo, Responsável UFV ou administrador. O setor é lido pela pessoa do login (o mesmo
    `setor_da_pessoa` do menu), com o portão por setor ligado ou não: decidir não pode depender dele."""
    if _e_cliente():
        return False
    if session.get("admin"):
        return True
    email, _nome = _usuario()
    if not email:
        return False
    try:
        from ...dados.conexao import banco
        base, sessao = banco()
        setor = setor_telas.setor_da_pessoa(current_app.config, email, base, sessao)
    except Exception:           # noqa: BLE001 — sem o banco, ninguém decide (a tela diz)
        _log.warning("Verificação de OS: o setor de quem entrou não foi lido", exc_info=True)
        return False
    return bool(setor) and setor.get("id") in QUEM_DECIDE


def _por_nome() -> tuple[dict, str]:
    try:
        lido = visao.usinas_do_fracttal()
    except Exception as e:      # noqa: BLE001 — sem o cadastro, as usinas saem com o nome do Fracttal
        return {}, type(e).__name__
    return (lido.dados or {}).get("por_nome") or {}, lido.erro or ""


def _padroes() -> dict:
    """O Responsável UFV e o Gestor de contrato de quem entrou, para o filtro já vir neles."""
    from . import _responsavel_logado_pelo_cadastro
    resp = gest = ""
    try:
        resp = _responsavel_logado_pelo_cadastro() or ""
    except Exception:           # noqa: BLE001
        resp = ""
    try:
        email, nome = _usuario()
        pid = visao.pessoa_do_login(email, nome) if email else None
        if pid:
            b = visao._Base()
            if any(visao.D._id(u.get("gestor_contrato_id")) == pid for u in b.usinas):
                gest = b.nome_da_pessoa(pid, "")
    except Exception:           # noqa: BLE001 — sem o cadastro: abre em todas
        gest = ""
    return {"responsavel": resp, "gestor": gest}


def _filtro() -> dict:
    """O filtro pedido: ausente no endereço = o padrão de quem entrou; "*" ou vazio pedido = todos."""
    pad = _padroes()
    out = {}
    for k in ("responsavel", "gestor"):
        if k in request.args:
            v = " ".join(str(request.args.get(k) or "").split())[:120]
            out[k] = "" if v in ("", TODOS) else v
        else:
            out[k] = pad[k]
    return out


@bp.route("/verificacao-os")
def verificacao_os():
    if _e_cliente():
        abort(403)
    por_nome, erro_cad = _por_nome()
    resp = sorted({u.get("responsavel") for u in por_nome.values() if u.get("responsavel")})
    gest = sorted({u.get("gestor") for u in por_nome.values() if u.get("gestor")})
    _email, nome = _usuario()
    from . import _comum
    return render_template("campo/verificacao_os.html", **_comum(
        TELA, aprovacao.Leitura({}, time.time(), ""), filtro=_filtro(), responsaveis=resp, gestores=gest, erro_cad=erro_cad,
        pode=pode_decidir(), assinatura=nome, ia_ligada=bool(VIA.ia.chave(current_app.config, "anthropic")),
        ia_modelo=VIA.modelo(current_app.config), fila=aprovacao.estado()))


def _json(dados: dict, codigo: int = 200):
    """JSON comprimido quando o navegador aceita (todos aceitam): a fila inteira com as subtarefas passa de 20 MB em
    texto e cai para ~2 MB (medido em 11/12/2026 nas 20 OS da comparação: o gzip deixa 9%)."""
    corpo = json.dumps(dados, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")
    if "gzip" in (request.headers.get("Accept-Encoding") or "") and len(corpo) > 2048:
        r = make_response(gzip.compress(corpo, 5), codigo)
        r.headers["Content-Encoding"] = "gzip"
        r.headers["Vary"] = "Accept-Encoding"
    else:
        r = make_response(corpo, codigo)
    r.headers["Content-Type"] = "application/json; charset=utf-8"
    r.headers["Cache-Control"] = "no-store"
    return r


def _erro(msg: str, codigo: int):
    return _json({"erro": msg}, codigo)


@bp.route("/verificacao-os/dados")
def verificacao_os_dados():
    """A fila no filtro, já no formato do contrato da página, com a leitura de cada OS, as decisões e as pendências."""
    if _e_cliente():
        abort(403)
    regras_app.FILA_TTL_S = aprovacao._SEMPRE      # a fila é relida por trás, nunca na visita (o mesmo da Aprovação)
    aprovacao._pedir_releitura()
    fila = aprovacao.estado()
    linhas = regras_app._FILA_CACHE.get("linhas")
    if linhas is None:
        return _json({"fila": fila, "pronta": False})
    f = _filtro()
    por_nome, erro_cad = _por_nome()
    r = VO.recorte(linhas, por_nome, f["responsavel"], f["gestor"])
    folios = {str(l.get("wo_folio") or "") for l in r["linhas"]}
    try:
        reg = VR.estado(current_app.config)
        erro_reg = ""
    except Exception as e:      # noqa: BLE001 — sem o livro: a fila abre e a tela diz
        _log.warning("Verificação de OS: o registro não foi lido", exc_info=True)
        reg, erro_reg = {"decisoes": {}, "pendencias": []}, type(e).__name__
    return _json({**r, "pronta": True, "fila": fila, "filtro": f, "erro_cad": erro_cad, "erro_reg": erro_reg,
                  "decisoes": {k: v for k, v in reg["decisoes"].items() if k in folios},
                  "pendencias": [p for p in reg["pendencias"] if not p.get("os") or p.get("os") in folios],
                  "leitura": VO.estado(r["total_os"])})


def _portao_de_gravar():
    if _e_cliente() or de_outro_site():
        abort(403)
    if not pode_decidir():
        abort(_erro("Decidir, registrar pendência e analisar com IA são do PCM, da Supervisão de Campo, do "
                    "Responsável UFV e do administrador.", 403))


@bp.route("/verificacao-os/ler/<folio>", methods=["POST"])
def verificacao_os_ler(folio):
    """O card de uma OS ainda não lida (ou o Reler): os 3 GET na hora. Só a OS que está na fila em revisão."""
    if _e_cliente() or de_outro_site():
        abort(403)
    folio = str(folio or "").strip()
    if not folio.isdigit():
        return _erro("OS sem número.", 400)
    try:
        d = VO.ler_agora(folio)
    except Exception as e:      # noqa: BLE001 — 429, rede: o card diz e segue com o que tem
        return _erro(f"O Fracttal não entregou a OS agora ({type(e).__name__}). Tente de novo em instantes.", 503)
    if d is None:
        return _erro("Esta OS não está mais na fila em revisão.", 404)
    return _json({"folio": folio, "detalhe": {"subtarefas": d["subtarefas"], "recursos": d["recursos"],
                                              "lido_em": d["lido_em"]}})


def _quem() -> tuple[str, str, int | None]:
    from . import minha_equipe_notas as MEN
    try:
        return MEN._quem()
    except Exception as e:      # noqa: BLE001 — sem o login de pessoa, nada é gravado
        raise VR.Recusada(str(e)) from None


@bp.route("/verificacao-os/decidir", methods=["POST"])
def verificacao_os_decidir():
    """Aprovada, devolvida, aguardando o cliente ou desfeita (situação vazia). Só no Nexus: o Fracttal não muda."""
    _portao_de_gravar()
    p = request.get_json(silent=True) or {}
    cfg = current_app.config
    try:
        meu, quem, pessoa_id = _quem()
        linha = VR.linha_decisao(cfg, folio=p.get("os"), situacao=p.get("situacao") or "", nota=p.get("nota"),
                                 classe=p.get("classe"), comentario=p.get("comentario"), usina_id=p.get("usina_id"),
                                 agora=VR._agora(), pessoa_id=pessoa_id, pessoa_hmac=meu, quem=quem)
        VR.enfileirar(cfg, VR.ABA_V, linha)
    except VR.Recusada as e:
        return _erro(str(e), 400)
    except Exception as e:      # noqa: BLE001
        _log.exception("Verificação de OS: a decisão não foi gravada")
        return _erro(f"A decisão não foi gravada agora ({type(e).__name__}). Tente de novo.", 500)
    return _json({"ok": True, "em": linha["evento_em"], "quem": quem})


@bp.route("/verificacao-os/pendencia", methods=["POST"])
def verificacao_os_pendencia():
    """Cria, edita, muda o status ou exclui uma pendência (o livro só cresce: excluir é um evento)."""
    _portao_de_gravar()
    p = request.get_json(silent=True) or {}
    cfg = current_app.config
    try:
        meu, quem, pessoa_id = _quem()
        linha = VR.linha_pendencia(cfg, evento=str(p.get("evento") or ""), form=p.get("pendencia") or {},
                                   agora=VR._agora(), pessoa_id=pessoa_id, pessoa_hmac=meu, quem=quem)
        VR.enfileirar(cfg, VR.ABA_P, linha)
    except VR.Recusada as e:
        return _erro(str(e), 400)
    except Exception as e:      # noqa: BLE001
        _log.exception("Verificação de OS: a pendência não foi gravada")
        return _erro(f"A pendência não foi gravada agora ({type(e).__name__}). Tente de novo.", 500)
    return _json({"ok": True, "id": linha["pendencia_id"], "em": linha["evento_em"], "quem": quem})


@bp.route("/verificacao-os/ia", methods=["POST"])
def verificacao_os_ia():
    """O "Analisar com IA" do card: os dados da OS (o `dadosIA` das regras), sem nome de pessoa, com o prompt da página
    original. Dentro do teto do mês da Nexus IA."""
    _portao_de_gravar()
    p = request.get_json(silent=True) or {}
    dados = p.get("dados")
    if not isinstance(dados, dict) or not str(dados.get("os") or "").isdigit():
        return _erro("Faltam os dados da OS.", 400)
    _email, nome = _usuario()
    try:
        r = VIA.analisar(current_app.config, dados, usina_id=p.get("usina_id"), quem=nome)
    except VIA.Recusada as e:
        return _erro(str(e), 400)
    except Exception as e:      # noqa: BLE001
        _log.exception("Verificação de OS: a IA falhou")
        return _erro(f"A IA não respondeu agora ({type(e).__name__}).", 502)
    if not r.get("ok"):
        return _erro(r.get("erro") or "A IA não devolveu uma análise.", 502)
    return _json({"ok": True, "analise": r["analise"], "modelo": r.get("servido_por") or VIA.modelo(current_app.config),
                  "custo_usd": r.get("custo_usd"), "ms": r.get("ms")})
