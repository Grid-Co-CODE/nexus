"""Onde está o problema do caso de ETM (Levi, 07/12/2026, rodada 5: "o analista ali da performance, ele conseguir
selecionar onde é que está o problema [...] no ETM a gente tem [IPOA], GHI e [Temperatura]. E chuva, a gente vai setar
esses 4 [...] Justamente para linkar com a parte de coleta de dados").

PURO de propósito (nada de Flask, banco ou disco): a dobra (`casos`), a gaveta (`vista`), a linha do tempo, o livro e os
Furos de coleta (`coletas/furos_etm.py`) leem daqui a mesma regra.

- Os canais são os do `dominios.CANAIS_ETM`, sempre na ordem dos botões (IPOA, GHI, Temperatura, Chuva). O livro guarda
  cada um numa coluna 1/0 (`onde_<canal>`): a ordem em que a pessoa clicou não fica, e o texto sai sempre na mesma
  ordem ("IPOA · GHI", nunca às vezes "GHI · IPOA").
- `janelas`: o pedaço do calendário em que o caso explica o furo do canal (Levi: "a partir da data do evento, da OS
  aberta naquele período, a parte do furo da coleta no GHI vai ser desconsiderado"). Começa no incidente da OS pai do
  ciclo (o `evento_local` da cópia do Fracttal; sem ele, a abertura da OS; sem OS, a abertura do ciclo) e vai até o
  "Resolvido em" (o ciclo em andamento, até hoje), os dois dias inclusive, no dia de Brasília (regra 7).
"""
import re
from datetime import date, datetime, timedelta, timezone

from ...dados.dominios import CANAIS_ETM, CANAIS_ETM_NOME

CANAIS = CANAIS_ETM
NOME = CANAIS_ETM_NOME
COLUNAS = tuple(f"onde_{c}" for c in CANAIS)
BRT = timezone(timedelta(hours=-3))
# o artigo de cada canal na frase dos furos ("problema no GHI", "problema na Temperatura")
_ARTIGO = {"ipoa": "no", "ghi": "no", "temperatura": "na", "chuva": "na"}
_INCIDENTE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")     # o `evento_local` do `os_equipe._cartao`


def canais(valores) -> tuple:
    """Os canais de uma lista (a que a página manda), na ordem dos botões e sem repetir. Canal fora do domínio levanta
    `ValueError` (é código nosso ou pedido torto: some alto, não vira vazio)."""
    escolhidos = set()
    for v in valores or ():
        c = str(v or "").strip()
        if c not in CANAIS:
            raise ValueError(f"canal fora do domínio: {c!r}")
        escolhidos.add(c)
    return tuple(c for c in CANAIS if c in escolhidos)


def _um(v) -> bool:
    try:
        return int(float(str(v).strip())) == 1 if v not in (None, "") else False
    except (TypeError, ValueError):
        return False


def da_linha(e: dict) -> tuple:
    """Os canais de uma linha do livro (as colunas 1/0); o banco devolve o número como int, texto ou float."""
    return tuple(c for c, col in zip(CANAIS, COLUNAS) if _um(e.get(col)))


def sem_colunas(e: dict) -> bool:
    """A linha sem nenhuma das quatro colunas (vazias): a instância antiga do Nexus regravou o livro com o cabeçalho de
    antes da rodada 5 e as derrubou. O limpar tem as quatro em 0, e 0 não é vazio."""
    return all(e.get(col) in (None, "") for col in COLUNAS)


def colunas(escolhidos) -> dict:
    """{"onde_ipoa": 1 ou 0, ...} de uma lista de canais já conferida (`canais`)."""
    return {col: 1 if c in escolhidos else 0 for c, col in zip(CANAIS, COLUNAS)}


def curto(escolhidos) -> str:
    """O texto curto do cartão, da lista e da gaveta: "IPOA · GHI"; "" sem nenhum."""
    return " · ".join(NOME[c] for c in CANAIS if c in escolhidos)


def frase(escolhidos) -> str:
    """O "em ..." da linha do tempo: "GHI", "IPOA e GHI", "IPOA, GHI e Temperatura"."""
    nomes = [NOME[c] for c in CANAIS if c in escolhidos]
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1] if nomes else ""


def motivo(canal: str, folio: str = "") -> str:
    """O motivo do furo explicado (Levi, 07/12/2026): "Caso de ETM: problema no GHI (OS 18401)"; sem OS, sem o nº."""
    return f"Caso de ETM: problema {_ARTIGO[canal]} {NOME[canal]}" + (f" (OS {folio})" if folio else "")


def resumo(escolhidos, folio: str = "") -> str:
    """O mesmo motivo com todos os canais do caso na usina: "Caso de ETM: problema no IPOA e no GHI (OS 18401)"."""
    partes = [f"{_ARTIGO[c]} {NOME[c]}" for c in CANAIS if c in escolhidos]
    if not partes:
        return ""
    meio = partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]
    return f"Caso de ETM: problema {meio}" + (f" (OS {folio})" if folio else "")


# ── a janela de cada ciclo, para os Furos de coleta ─────────────────────────────────────────────────────────────────
def _dia(v) -> date | None:
    """O dia de Brasília de uma hora (datetime ou texto ISO; a sem fuso é de Brasília, como na cópia do Fracttal)."""
    if isinstance(v, datetime):
        d = v
    elif isinstance(v, date):
        return v
    else:
        s = str(v or "").strip()
        if not s:
            return None
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    return (d if d.tzinfo else d.replace(tzinfo=BRT)).astimezone(BRT).date()


def _incidente(o: dict) -> date | None:
    s = str((o or {}).get("evento_local") or "").strip()
    return _dia(s) if _INCIDENTE.fullmatch(s) else None


def inicio(cic, oss: dict) -> tuple[date | None, str]:
    """(o 1º dia da janela, a OS que o deu). A OS pai do ciclo com o incidente mais antigo (o `evento_local`; sem ele,
    a abertura dela); sem OS pai com data, a abertura do ciclo e nenhuma OS."""
    datas = []
    for f in cic.pais:
        o = oss.get(f) or {}
        d = _incidente(o) or _dia(o.get("criada_iso"))
        if d:
            datas.append((d, f))
    if datas:
        return min(datas)
    return _dia(cic.aberto_em), ""


def janelas(casos: dict, oss: dict, hoje: date) -> list[dict]:
    """Uma janela por ciclo com canal apontado: `{"usina_id", "caso_id", "ciclo", "canais", "de", "ate", "aberto",
    "os"}` (`de` e `ate` são `date`, os dois inclusive; `os` é o nº da OS que deu o começo, "" sem OS).

    O ciclo descartado não explica nada (o problema não era da ETM). O reaberto é outro ciclo, com o apontado dele: o
    de antes acaba no "Resolvido em" dele, e o novo começa no maior entre o incidente da OS dele e o dia SEGUINTE ao
    "Resolvido em" do anterior (revisão de 07/12/2026: a mesma OS religada no ciclo 2 tem o incidente lá do ciclo 1, e
    os dias em que o caso estava resolvido não são explicados pelo ciclo novo). A janela vazia (o incidente depois do
    resolvido, ou depois de hoje) não entra."""
    out = []
    for uid in sorted(casos):
        caso = casos[uid]
        fim_anterior = None
        for cic in sorted(caso.ciclos, key=lambda c: c.n):
            fim_aqui = _dia(cic.resolvido_em or cic.mudou_em) if cic.estado in ("res", "des") else None
            depois_do_anterior, fim_anterior = fim_anterior, fim_aqui
            if not cic.onde or cic.estado == "des":
                continue
            de, folio = inicio(cic, oss)
            if de is not None and depois_do_anterior is not None and de <= depois_do_anterior:
                de = depois_do_anterior + timedelta(days=1)
            aberto = cic.estado != "res"
            ate = hoje if aberto else _dia(cic.resolvido_em or cic.mudou_em)
            if de is None or ate is None or de > ate:
                continue
            out.append({"usina_id": caso.usina_id, "caso_id": caso.caso_id, "ciclo": cic.n, "canais": tuple(cic.onde),
                        "de": de, "ate": ate, "aberto": aberto, "os": folio})
    return out
