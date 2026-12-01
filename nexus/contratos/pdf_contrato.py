"""O trecho do contrato marcado no próprio PDF (01/12/2026).

Levi, 01/12/2026, com a Nexus IA dos contratos no ar: "eu queria aqui na pergunta mostrasse exatamente que parte do
contrato fica isso, e que fosse possível ver o contrato até cobrindo a tela ali na esquerda, como um card que dá para
fechar. Ele vai apontar a página e já vai marcar onde é que está esse BO no contrato".

Tudo com o `pypdf`, que o servidor já tem (a assinatura da APR): o texto de cada pedaço da página vem com a posição
(`extract_text(visitor_text=...)`), o trecho é achado no texto da página citada (e nas vizinhas, porque a página da
leitura às vezes conta a capa), e a marca é uma anotação de destaque amarelo gravada numa cópia do PDF, que o leitor de
PDF do navegador mostra. O PDF guardado não muda. Página que é só imagem (a tabela escaneada) não tem texto: abre na
página citada, sem marca, e a tela diz por quê. Nada aqui lê banco nem Flask: recebe os bytes e devolve bytes.
"""
from __future__ import annotations

import io
import re
import unicodedata

VIZINHAS = (0, -1, 1, -2, 2)     # a página citada primeiro; a leitura às vezes conta uma capa a mais ou a menos
COR = "ffe066"                    # o amarelo do destaque (a cor da anotação vive dentro do PDF, não no tema do Nexus)
LARGURA_MEDIA = 0.5               # a largura média de uma letra, em "em": o pypdf dá onde o pedaço começa, não onde acaba


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _mult(m, n):
    return [m[0] * n[0] + m[1] * n[2], m[0] * n[1] + m[1] * n[3], m[2] * n[0] + m[3] * n[2], m[2] * n[1] + m[3] * n[3],
            m[4] * n[0] + m[5] * n[2] + n[4], m[4] * n[1] + m[5] * n[3] + n[5]]


def pedacos(page) -> list[tuple[str, float, float, float]]:
    """[(texto, x, y, tamanho da letra)] de cada pedaço de texto da página, na ordem do PDF."""
    out = []

    def v(text, cm, tm, _fd, fs):
        if not str(text).strip():
            return
        m = _mult(tm, cm)
        tam = float(fs or 0) * (abs(m[3]) or abs(m[0]) or 1.0)
        out.append((str(text), float(m[4]), float(m[5]), tam or 10.0))
    try:
        page.extract_text(visitor_text=v)
    except Exception:            # noqa: BLE001 — página com a fonte estragada: sem texto, abre sem marca
        return []
    return out


def _texto_com_mapa(ps):
    """O texto normalizado da página e, para cada letra dele, o índice do pedaço de onde veio."""
    txt, mapa = "", []
    for i, (t, *_r) in enumerate(ps):
        n = norm(t)
        if not n:
            continue
        if txt:
            txt += " "
            mapa.append(i)
        txt += n
        mapa.extend([i] * len(n))
    return txt, mapa


def _alvo(trecho: str) -> list[str]:
    """As palavras do trecho, até a 1ª reticência ou colchete (o trecho da leitura junta pedaços com "…" e anota as
    tabelas em imagem entre colchetes)."""
    return norm(re.split(r"…|\.\.\.|\[", str(trecho or ""))[0]).split()


def achar_na_pagina(page, trecho: str) -> list[tuple[str, float, float, float]]:
    """Os pedaços da página que formam o trecho: o começo pelas primeiras palavras (14, 9 ou 6, o que achar) e o fim
    pelas últimas, depois do começo. Nada achado: []."""
    palavras = _alvo(trecho)
    if len(palavras) < 3:
        return []
    ps = pedacos(page)
    txt, mapa = _texto_com_mapa(ps)
    if not txt:
        return []
    for k in (len(palavras), 14, 9, 6):
        ini = " ".join(palavras[:k])
        if len(ini) < 12 or k > len(palavras):
            continue
        j = txt.find(ini)
        if j < 0:
            continue
        fim = j + len(ini)
        if k < len(palavras):                        # o resto do trecho, até onde ele bate
            for n in (8, 5, 3):
                cauda = " ".join(palavras[-n:])
                f = txt.find(cauda, fim, fim + len(" ".join(palavras)) + 80)
                if f >= 0:
                    fim = f + len(cauda)
                    break
        idx = set(mapa[j:fim])
        # os outros pedaços do trecho, depois do "…" ("Nível X • a condição … Até N horas", a linha de uma tabela): cada um com 2
        # palavras ou mais, achado depois do anterior e perto dele, também é marcado
        pos = fim
        for seg in _segmentos(trecho)[1:]:
            if len(seg.split()) < 2:
                continue
            f = txt.find(seg, pos, pos + 900)
            if f >= 0:
                idx.update(mapa[f:f + len(seg)])
                pos = f + len(seg)
        return [ps[i] for i in sorted(idx)]
    return []


def _segmentos(trecho: str) -> list[str]:
    """Os pedaços do trecho separados por reticências, normalizados (o colchete da tabela em imagem fica de fora)."""
    t = re.split(r"\[", str(trecho or ""))[0]
    return [norm(x) for x in re.split(r"…|\.\.\.", t) if norm(x)]


def localizar(conteudo: bytes, pagina: int | None, trecho: str = "") -> dict:
    """{"paginas", "pagina" (onde marcar ou abrir), "achou", "linhas": [(x0, y0, x1, y1)]}. Sem trecho, ou sem achá-lo
    na página citada e nas vizinhas, abre na página citada e `achou` é False."""
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(conteudo))
    total = len(r.pages)
    pag = pagina if pagina and 1 <= pagina <= total else 1
    out = {"paginas": total, "pagina": pag, "achou": False, "linhas": []}
    if not trecho:
        return out
    for d in VIZINHAS:
        p = pag + d
        if not 1 <= p <= total:
            continue
        ps = achar_na_pagina(r.pages[p - 1], trecho)
        if ps:
            out.update(pagina=p, achou=True, linhas=_linhas(ps, float(r.pages[p - 1].mediabox.right)))
            return out
    return out


def _linhas(ps, direita: float) -> list[tuple[float, float, float, float]]:
    """Um retângulo por linha de texto (os pedaços na mesma altura), do 1º pedaço ao fim estimado do último."""
    por: dict[int, list[float]] = {}
    for t, x, y, tam in ps:
        x1 = x + len(t) * tam * LARGURA_MEDIA
        k = round(y)
        r = por.setdefault(k, [x, x1, y, tam])
        r[0], r[1], r[3] = min(r[0], x), max(r[1], x1), max(r[3], tam)
    out = []
    for _k, (x0, x1, y, tam) in sorted(por.items(), reverse=True):
        out.append((x0 - 2, y - tam * 0.25, min(x1, direita - 18) + 2, y + tam * 0.95))
    return out


def marcar(conteudo: bytes, pagina: int | None, trecho: str = "") -> tuple[bytes, dict]:
    """(o PDF com o destaque, o `localizar`). Sem o trecho achado, devolve o PDF como está. A cópia é gravada aos
    acréscimos (`incremental`): o contrato inteiro não é reescrito, só a anotação vai no fim."""
    info = localizar(conteudo, pagina, trecho)
    if not info["achou"]:
        return conteudo, info
    from pypdf import PdfReader, PdfWriter
    from pypdf.annotations import Highlight
    from pypdf.generic import ArrayObject, FloatObject
    try:
        w = PdfWriter(io.BytesIO(conteudo), incremental=True)
    except Exception:            # noqa: BLE001 — o PDF que não aceita acréscimo é copiado inteiro
        w = PdfWriter(clone_from=PdfReader(io.BytesIO(conteudo)))
    for x0, y0, x1, y1 in info["linhas"]:
        quad = ArrayObject([FloatObject(v) for v in (x0, y1, x1, y1, x0, y0, x1, y0)])
        w.add_annotation(page_number=info["pagina"] - 1,
                         annotation=Highlight(rect=(x0, y0, x1, y1), quad_points=quad, highlight_color=COR))
    saida = io.BytesIO()
    w.write(saida)
    return saida.getvalue(), info


def paginas(conteudo: bytes) -> int:
    """Quantas páginas o PDF tem (levanta se não é PDF)."""
    from pypdf import PdfReader
    return len(PdfReader(io.BytesIO(conteudo)).pages)
