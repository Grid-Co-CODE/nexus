"""Comando › Contratos: o PDF do contrato no Nexus, aberto na página da citação com o trecho marcado (01/12/2026).

Levi, 01/12/2026: "que fosse possível ver o contrato até cobrindo a tela ali na esquerda, como um card que dá para
fechar. Ele vai apontar a página e já vai marcar onde é que está esse BO no contrato".

- **Onde mora o PDF:** na pasta de dados do servidor (`<dados>/contratos/pdf/<cliente>/<código>.pdf`), fora do git, como
  os anexos das demandas. Um arquivo por documento da leitura (`dossie_contrato.documentos`); o código é o do nome do
  arquivo da leitura, então o mesmo PDF reenviado substitui o anterior.
- **Quem envia e quem vê:** quem usa a Nexus IA dos contratos (o administrador e o Supervisor de Contrato,
  `contratos_ia.pode_o_chat`).
- **O PDF só entra com o mesmo número de páginas da leitura** (quando a leitura diz quantas): a página que a ficha cita é
  a desse PDF, e um PDF diferente (a minuta no lugar do assinado, o arquivo sem os anexos) faria a marca cair noutro
  lugar. Nunca nas coxas: com número diferente, a tela diz qual o esperado e nada é gravado.
- **A marca:** `/onde` diz em que página o trecho foi achado (a citada ou uma vizinha) e o `.pdf` devolve uma cópia com
  o destaque amarelo (`pdf_contrato.marcar`); o PDF guardado não muda.
"""
from __future__ import annotations

import logging
import os
import re
import tempfile
from pathlib import Path

from flask import abort, current_app, jsonify, request, session

from ...auth.origem import de_outro_site as _de_outro_site
from ...contratos import dossie_contrato as DC
from ...contratos import pdf_contrato as PDF
from . import bp
from .contratos_ia import _barrar, _clientes, _visao

_log = logging.getLogger("nexus.comando.contratos_pdf")
MAX_PDF = 40 * 1024 * 1024       # o maior contrato lido tem 9,5 MB; o teto deixa folga para o escaneado
_DOC = re.compile(r"^[0-9a-f]{10}$")


def _pasta(cliente: str) -> Path:
    """A pasta dos PDFs do cliente, pelo nome que a CARGA tinha (`nome_da_carga`): desde 14/12/2026 o cliente aparece
    com o nome do Registro mestre, e os PDFs já enviados estão na pasta do nome de antes. Trocar a pasta deixaria o
    contrato "sem PDF" na tela, com o arquivo no disco."""
    from .contratos_tela import _pasta_contratos
    try:
        cliente = next((c.get("nome_da_carga") or cliente for c in _visao().get("contratos") or []
                        if c.get("cliente") == cliente), cliente)
    except Exception:            # noqa: BLE001 — sem a visão (o banco fora), a pasta do nome pedido
        _log.warning("Contratos · PDF: sem a visão dos contratos, a pasta sai do nome pedido")
    nome = "".join(ch if ch.isalnum() else "-" for ch in DC._norm(cliente)).strip("-") or "cliente"
    return _pasta_contratos() / "pdf" / nome


def _doc(cliente: str, doc: str) -> dict:
    """O documento da leitura pelo código, do cliente da carteira; 404 para o resto."""
    if not _DOC.match(doc or ""):
        abort(404)
    vis = _visao()
    if cliente not in _clientes(vis):
        abort(404)
    d = next((x for x in DC.documentos(cliente, vis) if x["id"] == doc), None)
    if d is None:
        abort(404)
    return d


def _caminho(cliente: str, doc: str) -> Path:
    return _pasta(cliente) / f"{doc}.pdf"


def _ler(cliente: str, doc: str) -> bytes | None:
    p = _caminho(cliente, doc)
    return p.read_bytes() if p.exists() else None


def _pagina() -> int | None:
    v = request.args.get("pagina", "")
    return int(v) if v.isdigit() else None


@bp.route("/contratos/pdf/<path:cliente>/lista")
def contratos_pdf_lista(cliente):
    """Os PDFs do contrato do cliente: os documentos da leitura, cada um com o "está no Nexus" e as páginas."""
    _barrar()
    vis = _visao()
    if cliente not in _clientes(vis):
        abort(404)
    docs = []
    for d in DC.documentos(cliente, vis):
        p = _caminho(cliente, d["id"])
        docs.append(dict(d, tem_pdf=p.exists()))
    resp = jsonify(ok=True, cliente=cliente, documentos=docs, pode_enviar=True)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/contratos/pdf/<path:cliente>/<doc>/onde")
def contratos_pdf_onde(cliente, doc):
    """`?pagina=&trecho=` -> {tem_pdf, pagina (onde abrir), achou, paginas, arquivo}. Diz antes de abrir se o trecho foi
    achado, para a tela escrever "trecho marcado" ou "não achei o trecho no texto da página"."""
    _barrar()
    d = _doc(cliente, doc)
    conteudo = _ler(cliente, doc)
    if conteudo is None:
        return jsonify(ok=True, tem_pdf=False, arquivo=d["arquivo"], paginas_esperadas=d.get("paginas"))
    try:
        info = PDF.localizar(conteudo, _pagina(), request.args.get("trecho", "")[:600])
    except Exception as e:       # noqa: BLE001 — o PDF que não abre: a tela diz, sem derrubar a conversa
        _log.exception("Contratos · PDF: não li %s", d["arquivo"])
        return jsonify(ok=False, erro=f"Não consegui ler o PDF ({type(e).__name__})."), 500
    return jsonify(ok=True, tem_pdf=True, arquivo=d["arquivo"], pagina=info["pagina"], achou=info["achou"],
                   paginas=info["paginas"])


@bp.route("/contratos/pdf/<path:cliente>/<doc>.pdf")
def contratos_pdf_ver(cliente, doc):
    """O PDF, com o trecho marcado em amarelo quando vem `?pagina=&trecho=` (a cópia marcada; o guardado não muda).
    Abre no leitor de PDF do navegador (`inline`), na página que a tela põe no endereço (`#page=`)."""
    _barrar()
    d = _doc(cliente, doc)
    conteudo = _ler(cliente, doc)
    if conteudo is None:
        abort(404)
    trecho = request.args.get("trecho", "")[:600]
    if trecho:
        try:
            conteudo, _info = PDF.marcar(conteudo, _pagina(), trecho)
        except Exception:        # noqa: BLE001 — a marca que falha não tira o contrato da tela: vai sem marca
            _log.exception("Contratos · PDF: a marca falhou em %s", d["arquivo"])
    nome = "".join(ch if ch.isalnum() or ch in ".-_ " else "-" for ch in d["arquivo"])
    resp = current_app.response_class(conteudo, mimetype="application/pdf")
    resp.headers["Content-Disposition"] = f'inline; filename="{nome}"'
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


@bp.route("/contratos/pdf/<path:cliente>/<doc>", methods=["POST"])
def contratos_pdf_enviar(cliente, doc):
    """O PDF do documento (campo `arquivo`, multipart). Confere antes de gravar: é PDF de verdade, abre, e tem o número
    de páginas da leitura (quando ela diz). Grava por cima do anterior, inteiro ou nada (arquivo temporário e troca)."""
    _barrar()
    if _de_outro_site():
        return jsonify(ok=False, erro="Pedido de outro site."), 403
    d = _doc(cliente, doc)
    if (request.content_length or 0) > MAX_PDF + 64 * 1024:
        return jsonify(ok=False, erro=f"O PDF passa de {MAX_PDF // (1024 * 1024)} MB."), 413
    request.max_content_length = MAX_PDF + 64 * 1024
    f = request.files.get("arquivo")
    if f is None:
        return jsonify(ok=False, erro="Escolha o PDF."), 400
    conteudo = f.read(MAX_PDF + 1)
    if len(conteudo) > MAX_PDF:
        return jsonify(ok=False, erro=f"O PDF passa de {MAX_PDF // (1024 * 1024)} MB."), 413
    if not conteudo.startswith(b"%PDF-"):
        return jsonify(ok=False, erro="O arquivo não é um PDF."), 400
    try:
        n = PDF.paginas(conteudo)
    except Exception:            # noqa: BLE001
        return jsonify(ok=False, erro="O PDF não abriu (arquivo estragado ou protegido)."), 400
    esperadas = d.get("paginas")
    if esperadas and int(esperadas) != n:
        return jsonify(ok=False, erro=f"Este PDF tem {n} páginas e a leitura do contrato “{d['arquivo']}” tem "
                                      f"{esperadas}. As páginas que a IA cita são as desse arquivo: envie o mesmo PDF que "
                                      "foi lido. Nada foi gravado."), 400
    destino = _caminho(cliente, doc)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(destino.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(conteudo)
        os.replace(tmp, destino)
    except Exception:            # noqa: BLE001
        try:
            os.unlink(tmp)
        except OSError:
            pass
        _log.exception("Contratos · PDF: não gravei %s", d["arquivo"])
        return jsonify(ok=False, erro="Não consegui gravar o PDF agora. Nada mudou."), 500
    from .contratos_ia import _meu_hmac_ou_admin
    _log.info("Contratos · PDF: %s (%s) gravado, %d páginas, por %s", d["arquivo"], cliente, n, _meu_hmac_ou_admin())
    return jsonify(ok=True, paginas=n, aviso=f"PDF gravado no Nexus ({n} páginas).")
