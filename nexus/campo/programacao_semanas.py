"""As linhas do `fato_programacao` das semanas pedidas (Visão do responsável, Visão do cliente, dossiê e Técnicos por usina).

A aba é lida INTEIRA, sempre. Até 25/12/2026 vinha do fim para trás e parava na 1ª página sem a semana pedida, porque a
carga punha as semanas novas no fim. Desde 09/12/2026 a gravação mantém a ordem do banco (`livros.na_ordem_do_banco`): a
linha nova ocupa o buraco de uma que saiu, e as semanas se misturam. Na cópia de 23/12, a semana de 21/12 estava nas
páginas 19, 20, 25 e 26 de 27, e as telas recebiam 541 das 679 linhas. **Posição no banco não diz a semana**: quem quer uma
semana lê tudo e filtra.

Na memória ficam só as linhas da semana passada em diante (medido em 23/12: 7 MB, contra 83 MB da aba inteira). A cópia
mora no `visao._LIVROS`, com as regras dos outros livros: 2 min, depois vale enquanto a marca do livro não anda, e sai sem
uso (`podar_livros`). Assim a aba é relida quando a carga grava, e não a cada conta."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from ..dados import fatos as D
from ..dados import livros
from ..dados import programacao as PG
from ..dados.calendario import data_id
from . import visao

ESPERA_S = 90               # quem chega com a leitura em curso espera por ela; passou disso, a fonte falha e a tela diz
_TRAVA = threading.Lock()


def _semana(linha) -> int:
    return D._id(linha.get("data_id_semana")) or 0


def das_semanas(segundas, listagem: dict | None = None) -> list[dict]:
    """As linhas das semanas `segundas` (o `data_id` de cada segunda-feira). `listagem`: a da pré-leitura da mesma conta
    (`visao.carregar`), uma listagem do banco a menos. Livro que não existe = vazio; leitura incompleta sobe. Precisa do
    contexto do app: quem lê noutra thread chama daqui, da sua."""
    hoje = visao._agora().date()
    corte = min(*segundas, data_id(hoje - timedelta(days=hoje.weekday() + 7)))
    chave = (PG.LIVRO, f"{PG.ABA} desde {corte}")
    linhas = _guardada(chave)
    if linhas is None:
        if not _TRAVA.acquire(timeout=ESPERA_S):
            raise TimeoutError("a leitura da programação do PCM não terminou")
        try:
            linhas = _guardada(chave)            # quem esperou usa a que acabou de sair
            if linhas is None:
                marca = visao._marca_agora(PG.LIVRO)         # ANTES das linhas
                linhas = _ler(corte, listagem)
                visao._LIVROS[chave] = (time.time(), linhas)
                visao._MARCAS[chave] = marca
        finally:
            _TRAVA.release()
    return [x for x in linhas if _semana(x) in segundas]


def _guardada(chave) -> list[dict] | None:
    g = visao._LIVROS.get(chave)
    agora = time.time()
    return g[1] if g and (agora - g[0] < visao.LIVRO_S or visao._ainda_vale(chave, agora)) else None


def _trocada(e: Exception) -> bool:
    """A aba foi trocada entre a listagem (guardada até 60 s) e as páginas: o id sumiu ou a contagem não bate."""
    return isinstance(e, livros.LeituraIncompleta) or getattr(getattr(e, "response", None), "status_code", None) == 404


def _ler(corte: int, listagem: dict | None) -> list[dict]:
    """A leitura, repetida uma vez com a listagem de agora quando a aba foi trocada no meio; o erro da segunda sobe."""
    base, sessao = visao._base(), visao._sessao()
    meta = (listagem or {}).get((PG.LIVRO, PG.ABA))
    for ultima in (False, True):
        if not (meta and meta[0]):
            meta = next(((x.get("id"), livros._int(x.get("row_count"))) for x in livros.listagem(base, sessao)
                         if x.get("workbook_key") == PG.LIVRO and x.get("sheet_name") == PG.ABA), None)
        if not meta:
            return []
        try:
            return _aba(base, sessao, meta, corte)
        except Exception as e:      # noqa: BLE001 — só a aba trocada se tenta de novo
            if ultima or not _trocada(e):
                raise
            livros.esquecer_listagem()
            meta = None
    return []


def _aba(base, sessao, meta, corte: int) -> list[dict]:
    """A aba inteira, página por página (juntas, no teto de `visao.VAGAS_BANCO`); de cada uma ficam só as linhas do
    `corte` em diante. Veio menos linha do que a listagem diz = `LeituraIncompleta`: semana menor não vai para a tela."""
    sid, n = meta
    n = n or 0

    def pagina(off):
        rows = visao._pagina(base, sessao, sid, off)
        return len(rows), [x for x in rows if _semana(x) >= corte]
    offs = list(range(0, n + 1, livros.PAGINA))
    with ThreadPoolExecutor(max_workers=min(visao.VAGAS_BANCO, len(offs))) as ex:
        lidas = list(ex.map(pagina, offs))
    while lidas[-1][0] >= livros.PAGINA:         # a aba cresceu depois da listagem: segue até a página incompleta
        lidas.append(pagina(len(lidas) * livros.PAGINA))
    total = sum(q for q, _ in lidas)
    if total < n or any(q < livros.PAGINA for q, _ in lidas[:-1]):
        raise livros.LeituraIncompleta(f"{PG.LIVRO}.{PG.ABA}: li {total} linhas e o banco diz {n}")
    return [x for _, linhas in lidas for x in linhas]
