# os_creator/os_web/solic_pops.py
"""Os POPs (procedimentos operacionais da Grid Co.) montando as subtarefas do Pedir com IA (Levi, 30/11/2026, da reunião
do PCM): "o supervisor falar o que é para ser feito [...] solicitar uma OS dizendo o que vai ser feito. E automaticamente,
se não tiver no tema, ele vai procurar nos POPs, no Markdown dos POPs, e aí já vai montar todas as subtarefas de acordo com
o tema que ele encontrou".

De onde vem. Cada POP virou um Markdown (um arquivo por POP, o formato em `ferramentas/pops.py`), tirado do Word e dos POP
FLASH da pasta "16. Procedimentos Operacionais" do O&M. O conteúdo é da empresa e o repositório é público: o Markdown mora
FORA dele (a pasta de dados) e no banco do Nexus, cifrado, no livro `nexus_textos_reservados`, área `pops_om` (a chave é o
código do POP). A ponte liga o gancho `FONTE`; sem ele (o OS Creator sozinho), não há POP e tudo segue como antes.

A unidade é o BLOCO (`## Procedimento: <nome>`): um POP grande se divide por equipamento (a Inspeção Geral Anual tem 15,
um por POP FLASH), e cada bloco diz os tipos de ativo do cadastro a que vale e as subtarefas. A chave do bloco é
`<CÓDIGO>/<n>` (n = a ordem dele no arquivo, a partir de 1).

A regra (a mesma do resto do Pedir com IA: a IA só propõe, o catálogo decide):
- só na tela que tem subtarefas (a Nova solicitação do PCM) e só sem tema: o tema cadastrado vence o POP;
- o bloco tem de valer para o tipo do ativo (o POP de inversor nunca monta a OS do transformador); sem o tipo, vale
  qualquer um;
- a IA propõe a chave; a que não existe, ou não é do tipo, cai, e o Nexus procura pelas palavras do pedido;
- quem pediu vê de qual POP vieram e troca (os outros blocos do tipo) ou tira, antes de criar.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata

FONTE = None             # gancho da ponte: () -> {código do POP: markdown}; pops_reservados.ligar
MAX_SUBS = 20            # por bloco: o Markdown pede de 4 a 15; o resto é corte de segurança
MAX_DESC = 160
NOTA_MINIMA = 3          # pelas palavras do pedido: abaixo disso, nenhum POP (melhor a base que o POP errado)
LINHA_DESC = "Subtarefas pelo "   # a linha que a ficha acrescenta ao relato (o PCM vê de onde vieram)

# o marcador da subtarefa no Markdown -> (tipo do editor, foto obrigatória)
MARCAS = {"verif": ("verif", False), "num": ("num", False), "simnao": ("simnao", False), "texto": ("texto", False),
          "foto": ("texto", True)}
_RX_SUB = re.compile(r"^\s*[-*]\s*\[(\w+)\]\s*(.+?)\s*$")
_RX_ROTULO = re.compile(r"^(tipos|palavras|flash)\s*:\s*(.*)$", re.I)
_VAZIAS = {"a", "o", "as", "os", "de", "do", "da", "dos", "das", "e", "em", "no", "na", "nos", "nas", "um", "uma", "para",
           "pra", "por", "com", "que", "se", "ao", "aos", "the", "os", "precisa", "preciso", "quero", "fazer", "uma", "os",
           "usina", "ativo", "abrir", "solicitar", "solicitacao", "favor", "pedido"}


def norm(s) -> str:
    t = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def _raiz(p: str) -> str:
    """A palavra sem o plural e o gênero mais comuns ("inversores" = "inversor", "string boxes" = "string box")."""
    for fim in ("oes", "aes", "es", "s"):
        if len(p) > 4 and p.endswith(fim):
            return p[: -len(fim)]
    return p


def _palavras(s) -> set:
    return {_raiz(p) for p in norm(s).split() if p not in _VAZIAS and len(p) > 1}


def _lista(v) -> list:
    return [x.strip() for x in str(v or "").split(",") if x.strip()]


# ── o Markdown ───────────────────────────────────────────────────────────────────────────────────────────────────────
def ler(md: str) -> dict | None:
    """O POP de um Markdown: {codigo, titulo, grupo, situacao, palavras, objetivo, blocos}. None quando não é um POP
    (sem o cabeçalho com o código, ou sem nenhum bloco com subtarefa)."""
    texto = str(md or "").replace("\r\n", "\n")
    cab, corpo = {}, texto
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", texto, re.S)
    if m:
        for linha in m.group(1).splitlines():
            linha = linha.split("#", 1)[0] if not linha.strip().startswith("palavras") else linha
            if ":" in linha:
                k, v = linha.split(":", 1)
                cab[k.strip().lower()] = v.strip()
        corpo = m.group(2)
    codigo = str(cab.get("codigo") or "").strip()
    if not re.fullmatch(r"[A-Z0-9_]{4,40}", codigo):
        return None
    pop = {"codigo": codigo, "titulo": cab.get("titulo") or codigo, "grupo": cab.get("grupo") or "",
           "situacao": (cab.get("situacao") or "finalizado").lower(), "palavras": _lista(cab.get("palavras")),
           "objetivo": "", "blocos": []}
    secao, sub, bloco = "", "", None
    for linha in corpo.splitlines():
        s = linha.strip()
        if s.startswith("## "):
            sub, bloco = "", None
            titulo = s[3:].strip()
            if titulo.lower().startswith("procedimento:"):
                bloco = {"nome": titulo.split(":", 1)[1].strip() or pop["titulo"], "tipos": [], "palavras": [],
                         "flash": "", "subtarefas": [], "passos": []}
                pop["blocos"].append(bloco)
                secao = "bloco"
            else:
                secao = norm(titulo)
            continue
        if s.startswith("### "):
            sub = norm(s[4:])
            continue
        if secao == "objetivo" and s and not pop["objetivo"]:
            pop["objetivo"] = s
        if bloco is None:
            continue
        r = _RX_ROTULO.match(s)
        if r and not sub:
            k = r.group(1).lower()
            bloco[k] = r.group(2).strip() if k == "flash" else _lista(r.group(2))
            continue
        if sub.startswith("subtarefa"):
            x = _RX_SUB.match(linha)
            if x and x.group(1).lower() in MARCAS and len(bloco["subtarefas"]) < MAX_SUBS:
                tipo, anexo = MARCAS[x.group(1).lower()]
                bloco["subtarefas"].append({"desc": " ".join(x.group(2).split())[:MAX_DESC], "tipo": tipo, "anexo": anexo})
        elif sub.startswith("passo") and re.match(r"^\d+[.)]\s+", s):
            bloco["passos"].append(re.sub(r"^\d+[.)]\s+", "", s))
    pop["blocos"] = [b for b in pop["blocos"] if b["subtarefas"]]
    return pop if pop["blocos"] else None


# O POP grande vai ao banco em PARTES (30/11/2026, na 1ª publicação): a célula do banco guarda até 32.767 caracteres, e a
# cifra da Inspeção Geral Anual (40 mil) e da Cabine de MT (33 mil) voltou cortada. A parte 1 é a chave `<CÓDIGO>` e diz
# `partes: N` no cabeçalho; as outras são `<CÓDIGO>~2`... (`ferramentas/pops.py partir`). O livro só cresce: a parte que
# sobrou de uma versão maior fica lá, e o `partes` diz até onde ler.
SEP_PARTE = "~"


def juntar_partes(fonte: dict) -> dict:
    """{código: markdown inteiro}. O POP com parte faltando fica fora: melhor sem ele que pela metade."""
    out = {}
    for cod, md in (fonte or {}).items():
        if SEP_PARTE in cod or not isinstance(md, str):
            continue
        cab = re.match(r"^---\n(.*?)\n---", md.replace("\r\n", "\n"), re.S)
        m = re.search(r"^partes:\s*(\d+)\s*$", cab.group(1), re.M) if cab else None
        partes = [md] + [fonte.get("%s%s%d" % (cod, SEP_PARTE, i)) for i in range(2, int(m.group(1)) + 1 if m else 2)]
        if all(isinstance(p, str) for p in partes):
            out[cod] = "\n".join(partes)
    return out


LIMITE_PARTE = 18000     # caracteres do Markdown por parte: a cifra cresce ~1,36x (24,5 mil), longe dos 32.767


def partir(cod: str, md: str, limite: int = LIMITE_PARTE) -> dict:
    """{chave: texto} do POP para o banco: inteiro quando cabe; senão em partes, cortadas antes de um `## Procedimento:`
    (o bloco nunca se divide), com `partes: N` no cabeçalho da 1ª. `juntar_partes` devolve o original."""
    md = str(md or "").replace("\r\n", "\n")
    if len(md) <= limite:
        return {cod: md}
    pedacos = re.split(r"(?m)^(?=## Procedimento:)", md)
    partes = [pedacos[0]]
    for p in pedacos[1:]:
        if len(partes[-1]) + len(p) > limite and partes[-1].strip():
            partes.append(p)
        else:
            partes[-1] += p
    # o "\n" que o juntar põe entre as partes sai do fim de cada uma (a volta fica idêntica)
    partes = [p[:-1] if i < len(partes) - 1 and p.endswith("\n") else p for i, p in enumerate(partes)]
    if len(partes) > 1:
        partes[0] = re.sub(r"^---\n", "---\npartes: %d\n" % len(partes), partes[0], count=1)
    out = {cod: partes[0]}
    out.update({"%s%s%d" % (cod, SEP_PARTE, i): p for i, p in enumerate(partes[1:], 2)})
    return out


_GUARDA: dict = {"assinatura": None, "blocos": []}


def blocos(fonte: dict | None = None) -> list:
    """Todos os blocos de todos os POPs, em ordem de código: [{chave, codigo, titulo, grupo, situacao, nome, tipos,
    palavras, flash, subtarefas, passos}]. `fonte` é {código: markdown}; sem ela, o gancho `FONTE` (lido de novo a cada
    pedido, com a cópia do banco de 5 minutos dele) e o resultado guardado enquanto o texto não muda."""
    if fonte is None:
        try:
            fonte = FONTE() if FONTE else {}
        except Exception:        # noqa: BLE001 — banco fora: sem POP, a base de sempre
            fonte = {}
    fonte = fonte if isinstance(fonte, dict) else {}
    assinatura = hashlib.sha256("\0".join("%s\0%s" % (k, fonte[k]) for k in sorted(fonte)).encode("utf-8")).hexdigest()
    if _GUARDA["assinatura"] == assinatura:
        return _GUARDA["blocos"]
    out, fonte = [], juntar_partes(fonte)
    for cod in sorted(fonte):
        pop = ler(fonte[cod])
        if not pop:
            continue
        for n, b in enumerate(pop["blocos"], 1):
            out.append(dict(b, chave="%s/%d" % (pop["codigo"], n), codigo=pop["codigo"], titulo=pop["titulo"],
                            grupo=pop["grupo"], situacao=pop["situacao"], palavras_pop=pop["palavras"]))
    _GUARDA.update(assinatura=assinatura, blocos=out)
    return out


def rotulo(b: dict) -> str:
    """"POP_ANU_08 · Inspeção Geral Anual › Inversores" (o nome do bloco só quando o POP tem mais de um assunto)."""
    nome = b.get("nome") or ""
    base = "%s · %s" % (b.get("codigo") or "", b.get("titulo") or "")
    return base if not nome or norm(nome) == norm(b.get("titulo")) else "%s › %s" % (base, nome)


def do_tipo(lista: list, tipo: str) -> list:
    """Os blocos que valem para o tipo do ativo (a sigla ou o nome do cadastro, como o `tipo` do catálogo); sem tipo,
    todos."""
    if not tipo:
        return list(lista or [])
    alvo = norm(tipo)
    return [b for b in lista or [] if alvo in {norm(t) for t in b.get("tipos") or []}]


def para_ia(lista: list) -> str:
    """As linhas que vão à IA: a chave, o rótulo e os tipos (~15 tokens por bloco; o texto do POP não vai)."""
    return "\n".join("- %s: %s (tipos: %s)" % (b["chave"], rotulo(b), ", ".join(b.get("tipos") or []) or "qualquer")
                     for b in lista or [])


def nota(b: dict, texto: str) -> int:
    """O quanto o pedido fala deste bloco: a expressão inteira de `palavras` vale 3, cada palavra solta do nome, do
    título e das palavras vale 1."""
    alvo = " %s " % norm(texto)
    pts = sum(3 for p in (b.get("palavras") or []) + (b.get("palavras_pop") or []) if len(norm(p)) > 2
              and " %s " % norm(p) in alvo)
    ditas = _palavras(texto)
    do_bloco = _palavras(" ".join([b.get("nome") or "", b.get("titulo") or ""] + (b.get("palavras") or [])))
    return pts + len(ditas & do_bloco)


def _prefixos(s, tirar=()) -> set:
    """As palavras pelo começo (5 letras): "inspeção" e "inspecionar", "coleta" e "coletar" são o mesmo serviço."""
    fora = {p[:5] for t in tirar for p in _palavras(t)}
    return {p[:5] for p in _palavras(s)} - fora


def tema_e_o_servico(tema: dict, pedido: str, tipos_nomes=()) -> bool:
    """O tema é o serviço pedido, e não só o mesmo equipamento? Caso que criou (30/11/2026, a 1ª prova no ar): "coletar
    óleo do transformador" vinha com o tema "Proteção — transformador e cabine", só porque é o transformador, e o tema
    tirava o POP da Coleta de Óleo. As palavras do nome do tema, sem as do equipamento, têm de estar no pedido; o tema
    que só traz o equipamento no nome (nada a comparar) vale como antes."""
    servico = _prefixos(tema.get("nome") or "", tirar=list(tema.get("tipos") or []) + list(tipos_nomes or []))
    return not servico or bool(servico & _prefixos(pedido))


def escolher(pista, texto: str, tipo: str, lista: list) -> tuple:
    """(o bloco escolhido ou None, [os outros do tipo, os mais parecidos primeiro]). A chave que a IA propôs vale se for
    um bloco do tipo; senão, o de maior nota pelas palavras do pedido, a partir de `NOTA_MINIMA`."""
    validos = do_tipo(lista, tipo)
    if not validos:
        return None, []
    por_nota = sorted(validos, key=lambda b: (-nota(b, texto), b["chave"]))
    pista = str(pista or "").strip()
    achado = next((b for b in validos if b["chave"] == pista), None)
    if achado is None and por_nota and nota(por_nota[0], texto) >= NOTA_MINIMA:
        achado = por_nota[0]
    # as outras opções: com o tipo, todos os blocos dele (os mais parecidos primeiro); sem o tipo, só os que o pedido cita
    outros = [b for b in por_nota if b is not achado and (tipo or nota(b, texto) > 0)]
    return achado, outros


def subtarefas(b: dict) -> list:
    """As subtarefas do bloco no formato do editor, marcadas `do_pop` (a tela troca só estas quando a pessoa troca o POP)."""
    return [dict(s, do_pop=True, da_ia=False) for s in (b or {}).get("subtarefas") or []]


def resumo(b: dict | None) -> dict | None:
    if not b:
        return None
    return {"chave": b["chave"], "codigo": b["codigo"], "titulo": b["titulo"], "nome": b.get("nome") or "",
            "flash": b.get("flash") or "", "situacao": b.get("situacao") or "", "rotulo": rotulo(b),
            "n_subs": len(b.get("subtarefas") or [])}


def linha_desc(b: dict | None) -> str:
    """A linha do relato que diz de onde vieram as subtarefas (o PCM lê na Fila)."""
    if not b:
        return ""
    em_revisao = " (POP em revisão)" if "revis" in norm(b.get("situacao")) else ""
    return "%s%s%s." % (LINHA_DESC, rotulo(b), em_revisao)


def com_linha(descricao: str, b: dict | None) -> str:
    """O relato com a linha do POP trocada (ou tirada, sem POP)."""
    linhas = [l for l in str(descricao or "").splitlines() if not l.strip().startswith(LINHA_DESC + "POP")]
    texto = "\n".join(linhas).rstrip()
    nova = linha_desc(b)
    return (texto + ("\n\n" if texto else "") + nova) if nova else texto
