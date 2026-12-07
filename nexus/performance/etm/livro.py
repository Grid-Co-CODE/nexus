"""O livro `nexus_etm_casos`: os eventos do caso de ETM de cada usina (Levi, 03/12/2026: um caso por usina, para sempre,
com ciclos; a linha do tempo com a OS, os comentários e a história de volta quando o caso volta).

1 linha = 1 evento de 1 caso. Só acrescenta; o estado de agora sai dos eventos na ordem da gravação. Livro PRÓPRIO, e
não uma aba do `nexus_performance_etm`: o `livros.publicar` troca o livro inteiro, e com duas abas o gravador do
comentário avulso (que grava só a dele) passaria a ser recusado.

Os passos do Fracttal (a OS aberta, a conferência) não são gravados aqui: duas máquinas do Nexus duplicariam ou
sobrescreveriam o evento automático, e a cópia do Fracttal já os tem. A API do banco tem LEITURA ABERTA (regra 8): o
texto e quem fez vão só CIFRADOS (o Cofre); a pessoa liga pelo código do e-mail (`pessoa_hmac`).
"""
import json
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable

from flask import current_app

from ...dados import dominios as D
from ...dados import livros
from ...dados.equipamento import equipamento_id
from ...engenharia import acompanhamento as AC
from .fluxo import caso_id_da_usina           # mora no `fluxo` (puro), para o `casos` não carregar o livro
from . import diagnosticos as DG
from . import onde as ON

LIVRO, NOME_LIVRO = "nexus_etm_casos", "ETMs em casos (Performance)"
ABA = "fato_caso_etm_evento"
# As quatro colunas `onde_*` (Levi, 07/12/2026, rodada 5: onde está o problema, para ligar aos Furos de coleta) vão no
# FIM: as de antes não mudam de lugar. São 1/0 só no evento `problema_onde` e vazias nos outros. CUIDADO: a instância do
# Nexus de antes da rodada 5 regrava o livro inteiro com o cabeçalho dela e as derruba; por isso o `problema_onde` leva
# os canais também no `dados_cifrados`, e a leitura os devolve (`_devolver_onde`)
CAB = ("id", "registrado_em", "data_id", "caso_id", "usina_id", "usina_ligada_por", "ciclo", "evento", "estado_de",
       "estado_para", "modo", "equipamento_id", "etm_codigo", "regra", "valor_pct", "dias_qtd", "os_id", "os_folio",
       "diagnostico_id", "silencio_dias_qtd", "data_id_conclusao", "origem", "pessoa_hmac", "dados_cifrados") + ON.COLUNAS
TTL_S = 60
PRAZO_S = 8                  # a tela lê o livro no clique: com a API do banco pendurada, no máximo isto
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_CACHE: dict = {}
_txt = AC._txt


def limpar() -> None:
    _CACHE.clear()


def _ctx(eid) -> str:
    return f"banco/etm_casos/{eid}/dados"


def abrir(cofre, linha: dict) -> dict:
    """{"quem": {"nome", "email"}, "texto"} do evento; sem cifra, cifra de outra chave ou adulterada → {}."""
    if not cofre or not linha.get("dados_cifrados"):
        return {}
    try:
        return json.loads(cofre.decifrar(_txt(linha.get("dados_cifrados")), _ctx(_txt(linha.get("id")))))
    except Exception:           # noqa: BLE001 — a tela conta o que não abriu, não quebra
        return {}


def _dominio(nome: str, valor, lista, obrigatorio: bool = False) -> str:
    v = _txt(valor)
    if not v and not obrigatorio:
        return ""
    if v not in lista:
        # É código nosso, não fonte externa: valor fora da lista é bug de quem chama, e some alto (regra 4 vale p/ fonte).
        raise ValueError(f"{nome} fora do domínio: {v!r}")
    return v


def novo_evento(cofre, *, usina_id: int, usina_ligada_por: str, ciclo: int, evento: str, origem: str,
                quem: dict | None, texto: str = "", quando: datetime | None = None, canais=None, **campos) -> dict:
    """A linha do evento, com todas as colunas de CAB. `campos`: estado_de, estado_para, modo, etm_codigo, regra,
    valor_pct, dias_qtd, os_id, os_folio, diagnostico_id, silencio_dias_qtd, data_id_conclusao. `canais`: só no
    `problema_onde` (e obrigatório nele; vazio = limpar), os códigos do `dominios.CANAIS_ETM`."""
    extras = set(campos) - {"estado_de", "estado_para", "modo", "etm_codigo", "regra", "valor_pct", "dias_qtd", "os_id",
                            "os_folio", "diagnostico_id", "silencio_dias_qtd", "data_id_conclusao"}
    if extras:
        raise ValueError(f"campo desconhecido no evento do caso: {sorted(extras)}")
    if (evento == "problema_onde") != (canais is not None):
        raise ValueError("os canais vão só no evento problema_onde, e nele são obrigatórios")
    escolhidos = ON.canais(canais) if canais is not None else None
    eid = uuid.uuid4().hex[:12]
    agora = (quando or datetime.now(timezone.utc)).astimezone(timezone.utc)
    etm = _txt(campos.get("etm_codigo"))
    dados = {}
    if quem:
        dados["quem"] = {"nome": quem["nome"], "email": quem["email"]}
    if texto:
        dados["texto"] = texto
    if escolhidos is not None:
        # o espelho dos canais (07/12/2026): a instância antiga que regrava o livro derruba as colunas novas, e é daqui
        # que a leitura as devolve. Os canais não são segredo; vão juntos porque o `dados_cifrados` é a única coluna que
        # o código antigo carrega sem saber o que é
        dados["canais"] = list(escolhidos)
    return {
        "id": eid, "registrado_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")),
        "caso_id": caso_id_da_usina(usina_id), "usina_id": int(usina_id), "usina_ligada_por": _txt(usina_ligada_por),
        "ciclo": int(ciclo), "evento": _dominio("evento", evento, D.EVENTOS_CASO_ETM, True),
        "estado_de": _dominio("estado_de", campos.get("estado_de"), D.ESTADOS_CASO_ETM),
        "estado_para": _dominio("estado_para", campos.get("estado_para"), D.ESTADOS_CASO_ETM),
        "modo": _dominio("modo", campos.get("modo"), D.MODOS_CONFIRMAR_ETM),
        "equipamento_id": equipamento_id(etm) if etm else None, "etm_codigo": etm,
        "regra": _dominio("regra", campos.get("regra"), D.REGRAS_ETM),
        "valor_pct": campos.get("valor_pct"), "dias_qtd": campos.get("dias_qtd"),
        "os_id": campos.get("os_id"), "os_folio": campos.get("os_folio"),
        "diagnostico_id": campos.get("diagnostico_id"), "silencio_dias_qtd": campos.get("silencio_dias_qtd"),
        "data_id_conclusao": campos.get("data_id_conclusao"),
        "origem": _dominio("origem", origem, D.ORIGENS_CASO_ETM, True),
        "pessoa_hmac": quem["hmac"] if quem else "",
        "dados_cifrados": cofre.cifrar(json.dumps(dados, ensure_ascii=False), _ctx(eid)) if dados else "",
        **(ON.colunas(escolhidos) if escolhidos is not None else {c: None for c in ON.COLUNAS}),
    }


def _devolver_onde(eventos: list[dict], cofre) -> int:
    """Devolve as colunas `onde_*` ao `problema_onde` que as perdeu (a instância antiga regravou o livro com o cabeçalho
    de antes da rodada 5), pelo espelho cifrado. Mexe só na memória: quem grava regrava com elas, e o banco volta a ter
    as colunas na 1ª gravação do Nexus novo. Sem o Cofre (ou com a cifra que não abre) a linha fica sem as colunas, e
    a dobra e a linha do tempo a tratam como ILEGÍVEL (não mexe no apontado, não é limpar): sem dado não se inventa.
    -> quantas linhas voltaram."""
    n = 0
    for e in eventos:
        if _txt(e.get("evento")) != "problema_onde" or not ON.sem_colunas(e):
            continue
        aberto = abrir(cofre, e)
        if isinstance(aberto.get("canais"), list):
            try:
                e.update(ON.colunas(ON.canais(aberto["canais"])))
                n += 1
            except ValueError:
                pass            # espelho torto: a linha fica sem as colunas (ilegível para a dobra)
    return n


def _ler_banco(base: str, sessao) -> dict:
    """Os eventos e o catálogo dos diagnósticos (`diagnosticos.ABA`, 05/12/2026), para a TELA; a aba do catálogo nasce na
    1ª gravação depois da rodada 2 (antes dela, vazia: valem os 4 do código). Quem grava relê pelo `_reler`, conferido."""
    a = livros.abas(base, sessao, LIVRO)
    return {"eventos": livros._linhas(base, sessao, a[ABA]) if ABA in a else [],
            "diagnosticos": livros._linhas(base, sessao, a[DG.ABA]) if DG.ABA in a else []}


class _Curta:
    """A sessão do banco com prazo curto (a mesma do comentário avulso)."""

    def __init__(self, sessao):
        self._s = sessao

    def get(self, *a, **k):
        k["timeout"] = min(float(k.get("timeout") or PRAZO_S), PRAZO_S)
        return self._s.get(*a, **k)


def ler(forcar: bool = False) -> dict:
    """{"eventos", "lido_em", "erro"}, guardado por 1 minuto. A leitura que falha devolve a última boa com o erro; o livro
    que existe e veio sem a aba é leitura incompleta, não "nenhum caso"."""
    g = _CACHE.get("livro")
    if g and not forcar and time.time() - g["lido_em"] < TTL_S:
        return g
    f = _CACHE.get("falha")
    if f and not forcar and time.time() - f["em"] < TTL_S:
        return dict(g, erro=f["erro"], velha=True) if g else {"eventos": [], "diagnosticos": [], "lido_em": None,
                                                              "erro": f["erro"]}
    try:
        base, sessao = AC._banco()
        curta = _Curta(sessao)
        d = _ler_banco(base, curta)
        _devolver_onde(d["eventos"], AC._cofre_ou_nada())
        token = current_app.config.get("GRIDCO_SQL_TOKEN")
        if not d["eventos"] and token and livros.existe(LIVRO, base=base, token=token, sessao=curta):
            raise livros.GravacaoRecusada(f"{LIVRO}: o livro existe e a aba dos eventos não veio na leitura")
    except Exception as ex:      # noqa: BLE001 — banco fora, rede: a tela diz e segue
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        _CACHE["falha"] = {"em": time.time(), "erro": erro}
        if g:
            return dict(g, erro=erro, velha=True)
        return {"eventos": [], "diagnosticos": [], "lido_em": None, "erro": erro}
    _CACHE.pop("falha", None)
    g = dict(d, lido_em=time.time(), erro="")
    _CACHE["livro"] = g
    return g


def _reler() -> dict:
    """O livro relido do banco agora, sem a cópia, CONFERIDO (`livros.ler_conferido`, uma listagem só para as duas abas):
    a troca do livro é integral, e o que não veio na leitura sumiria na gravação seguinte. É `LeituraIncompleta` (a rota
    responde 503 e nada se grava):
    - a listagem com menos abas do que o /api/workbooks diz (6cbe3937): o catálogo omitido pareceria vazio;
    - a aba que volta com menos linhas do que o `row_count` dela (revisão da rodada 2, 05/12/2026): com o catálogo de 1 a
      6 lido só até o 5, o diagnóstico novo pegaria o 6 e a troca (6 linhas por 6) passaria pela trava do crescer-só,
      trocando o nome que os eventos do 6 apontam; nos eventos, a troca com a mesma conta apagaria o que não veio.
    O catálogo é opcional na listagem: o livro de antes da rodada 2 (só a aba dos eventos) segue gravando, e ganha a aba
    na 1ª gravação."""
    base, sessao = AC._banco()
    cru = livros.ler_conferido(base, sessao, LIVRO, (ABA,), opcionais=(DG.ABA,))
    lido = {"eventos": cru[ABA], "diagnosticos": cru[DG.ABA]}
    # as colunas `onde_*` que uma instância antiga derrubou voltam aqui, antes da troca integral (rodada 5)
    _devolver_onde(lido["eventos"], AC._cofre_ou_nada())
    if not lido["eventos"] and livros.existe(LIVRO, base=base, token=current_app.config["GRIDCO_SQL_TOKEN"],
                                             sessao=sessao):
        raise livros.GravacaoRecusada(f"{LIVRO}: os eventos não vieram na leitura do banco; não gravo por cima (tente "
                                      "de novo em instantes)")
    return lido


def gravar_com(faz: Callable[[list[dict]], list[dict]]) -> list[dict]:
    """Relê o livro DENTRO da trava, chama `faz(eventos)` (devolve as linhas novas) e grava antes + novas num `publicar`
    só. Devolve as linhas gravadas. O `faz` decide sobre o estado relido, não sobre a cópia de 60 s."""
    return gravar_com_catalogo(lambda eventos, _diagnosticos: (faz(eventos), []))[0]


def gravar_com_catalogo(faz: Callable[[list[dict], list[dict]], tuple]) -> tuple[list[dict], list[dict]]:
    """O `gravar_com` que também acrescenta ao catálogo dos diagnósticos (05/12/2026): `faz(eventos, diagnosticos)`, os
    dois relidos dentro da trava, devolve `(eventos novos, diagnósticos novos)`, e os dois vão no MESMO `publicar` (o
    Resolver com um diagnóstico novo grava o diagnóstico, o evento `diagnostico` e o `resolvido` juntos). Toda gravação
    leva a aba do catálogo inteira: a troca do livro é integral, e sem ela a aba sumiria (o `publicar` recusa)."""
    with _TRAVA:
        lido = _reler()
        novos, diags = faz(lido["eventos"], lido["diagnosticos"])
        novos, diags = list(novos or []), list(diags or [])
        if not novos and not diags:
            return [], []
        base, sessao = AC._banco()
        catalogo = DG.para_gravar(lido["diagnosticos"], diags)
        livros.publicar(LIVRO, NOME_LIVRO,
                        {ABA: (list(CAB), [[e.get(c) for c in CAB] for e in lido["eventos"] + novos]),
                         DG.ABA: (list(DG.CAB), [[d.get(c) for c in DG.CAB] for d in catalogo])},
                        base=base, token=current_app.config["GRIDCO_SQL_TOKEN"], sessao=sessao)
        limpar()
    return novos, diags
