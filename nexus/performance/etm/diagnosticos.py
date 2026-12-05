"""O catálogo dos diagnósticos do caso de ETM (Levi, 05/12/2026, na rodada 2 da gaveta: digitar um diagnóstico que não
existe oferece "Adicionar «nome» como diagnóstico", e o novo aparece para todos, em todas as gavetas).

Os 4 da lista do app de ETM (`marcas.DIAGNOSTICOS`, ids 1 a 4) ficam com os MESMOS ids: o livro antigo da Engenharia
(`nexus_engenharia_etm`) e os eventos `diagnostico` gravados desde 03/12/2026 usam esses números. Os novos ganham o id
seguinte ao maior que existe, numa dimensão do próprio livro dos casos (`nexus_etm_casos · dim_diagnostico_caso_etm`), e
não num livro à parte: o diagnóstico novo escolhido no Resolver vai junto do evento `diagnostico` e do `resolvido` no mesmo
`livro.gravar_com_catalogo` (um `publicar` só; com dois livros, o evento poderia apontar um id que não chegou ao banco).

1 linha = 1 diagnóstico. Só cresce: nada se renomeia nem se apaga (o id é o que os eventos guardam). Quem criou vai só pelo
código do e-mail (`pessoa_hmac`, regra 8 do `nexus/dados/CLAUDE.md`); o nome do diagnóstico é o rótulo da categoria e vai
em claro, como na `dim_diagnostico_etm` da Engenharia (o banco diz o que cada número quer dizer). Os 4 da lista são
reescritos do código a cada gravação (`origem` "app_etm", sem data nem pessoa): a contagem nunca encolhe.

PURO (sem Flask nem banco): quem lê e grava é o `livro`; quem decide, as `acoes`, sobre a dimensão relida DENTRO da trava.
"""
import unicodedata
from datetime import datetime, timedelta, timezone

ABA = "dim_diagnostico_caso_etm"
CAB = ("id", "nome", "registrado_em", "data_id", "origem", "pessoa_hmac")
NOME_MAX = 60                 # é o nome de uma categoria ("Falha de Comunicação"), não um relato
# o que a tela mostra quando o id do caso não está no catálogo (a gaveta e a linha do tempo); não serve de nome: a janela
# do Resolver chegou a vir preenchida com ele e a oferecer "Adicionar «sem nome»" (revisão da rodada 2, 05/12/2026)
SEM_NOME = "sem nome"
_BRT = timezone(timedelta(hours=-3))


def fixos() -> tuple:
    """Os 4 da lista do app de ETM, com os ids de sempre (importados aqui dentro: o `marcas` traz o banco e o Flask, e
    este módulo é puro)."""
    from .marcas import DIAGNOSTICOS
    return DIAGNOSTICOS


def _id(linha: dict) -> int | None:
    """O banco devolve número como int, texto ou float ("5", "5.0")."""
    try:
        v = linha.get("id")
        return int(float(v)) if str(v if v is not None else "").strip() else None
    except (TypeError, ValueError):
        return None


def _uma_linha(nome) -> str:
    return " ".join(str(nome or "").split())


def chave(nome) -> str:
    """Sem diferença de maiúscula, acento nem espaço (pedido do Levi): "Falha de  Comunicação" é a "falha de comunicacao"
    e a "FALHADECOMUNICAÇÃO"; o espaço sai de todo, para o "Falha de Comunicação" digitado sem um espaço não virar outro.
    A MESMA régua da tela (`chave` do etm-casos.js e o `novoDe` do lista-sugestoes.js): NFKD, sem as marcas de acento
    (categoria Mn), minúscula, sem espaço. Até a revisão da rodada 2 (05/12/2026) o Python jogava fora todo caractere fora
    do ASCII: "Falha ±" era a "Falha" aqui e outra na tela."""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(nome or "")) if unicodedata.category(c) != "Mn")
    return "".join(s.lower().split())


def recusa(nome) -> str:
    """A frase que recusa CRIAR um diagnóstico com esse nome, ou "" quando ele serve. O nome de chave vazia (só marcas de
    acento) nunca seria achado de novo e cada "Adicionar" gravaria outro igual; o `SEM_NOME` é o que a tela mostra."""
    n = _uma_linha(nome)
    if not n:
        return "Escreva o nome do diagnóstico."
    if len(n) > NOME_MAX:
        return f"Até {NOME_MAX} caracteres no nome do diagnóstico: o nome tem {len(n)}."
    if not chave(n):
        return "Escreva o nome do diagnóstico com letras ou números."
    if chave(n) == chave(SEM_NOME):
        return (f"«{SEM_NOME}» não serve de diagnóstico: é o que a tela mostra quando não conhece o nome. Escolha um da "
                "lista ou escreva outro.")
    return ""


def catalogo(linhas: list[dict]) -> dict[int, str]:
    """{id: nome}: os 4 fixos primeiro, depois os novos na ordem do id. A linha com o id de um fixo (a cópia dele que a
    gravação escreve) não troca o nome do código; a sem id ou sem nome fica de fora."""
    out = dict(fixos())
    novos = {}
    for l in linhas or []:
        i, nome = _id(l), _uma_linha(l.get("nome"))
        if i is not None and nome and i not in out:
            novos.setdefault(i, nome)
    out.update(sorted(novos.items()))
    return out


def achar(cat: dict[int, str], nome) -> int | None:
    """O id do diagnóstico com esse nome (pela `chave`), ou None."""
    k = chave(nome)
    return next((i for i, n in cat.items() if chave(n) == k), None) if k else None


def nova(linhas: list[dict], nome, quem: dict | None, quando: datetime | None = None) -> dict:
    """A linha do diagnóstico novo, com o id seguinte ao maior do catálogo (os fixos inclusive). `quem` = o `AC._quem`
    (None: o administrador da senha, que age sem pessoa). O nome que a `recusa` não aceita é ValueError (quem chama
    confere antes e diz à pessoa)."""
    n = _uma_linha(nome)
    if recusa(n):
        raise ValueError(f"nome de diagnóstico inválido: {n[:20]!r}")
    agora = (quando or datetime.now(timezone.utc)).astimezone(timezone.utc)
    maior = max([i for i, _ in fixos()] + [i for i in (_id(l) for l in linhas or []) if i is not None])
    return {"id": maior + 1, "nome": n, "registrado_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")), "origem": "pessoa",
            "pessoa_hmac": quem["hmac"] if quem else ""}


def para_gravar(lidas: list[dict], novas: list[dict]) -> list[dict]:
    """A aba inteira para a troca do livro: os 4 fixos (do código), os lidos do banco (menos as cópias dos fixos) e os
    novos, um por id."""
    fix = [{"id": i, "nome": n, "registrado_em": "", "data_id": None, "origem": "app_etm", "pessoa_hmac": ""}
           for i, n in fixos()]
    vistos = {i for i, _ in fixos()}
    out = list(fix)
    for l in [*(lidas or []), *(novas or [])]:
        i = _id(l)
        if i is not None and i not in vistos:
            vistos.add(i)
            out.append(l)
    return out
