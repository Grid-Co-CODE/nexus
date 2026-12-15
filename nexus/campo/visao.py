"""A visão do Nexus para o Campo · App: as telas que antes abriam o painel do App (no Azure) numa moldura, agora com dado
nosso (Levi, 05/10/2026: "quero parar de referenciar o Azure e ter uma visão nossa!").

Tudo vem do banco (API db_performace), nunca do App nem do Azure:
- os livros que o próprio App grava de hora em hora (aos :25): `fechamentos_app_campo`, `pt_app_campo`,
  `zeladoria_app_campo`, `decisoes_app_campo` e `rondas_app_campo`;
- o cadastro do Nexus (`cadastro_nexus`): as usinas MOBILIZADAS (status OPERAÇÃO e data de mobilização já passada) e a
  equipe, o estado e a cidade de cada uma. A usina que o App escreve liga ao `usina_id` pelo mesmo `Ligador` da camada
  de dados (de-para do Fracttal; código do ativo de reserva).
A pessoa vem do App como código do e-mail (HMAC): o nome sai do cadastro do App (`identidades.json`), na hora, no
"Nome padrão" do cadastro (primeiro e último nome). Cópia de 5 min por tela; banco fora do ar = a tela avisa, não some.

Desde 08/10/2026 (passo 4 do Kimball) a contagem e a ligação (usina_id, pessoa_id, data_id) de Rondas, Central de
atenção e PT saem do FATO conformado (`nexus_fatos` · `fato_ronda`, `fato_pt`, `fato_fechamento`); o livro cru só dá o
que o fato não tem (veredito, pendências, observação, horários), juntado pela chave do fato. Ver "Os fatos" abaixo.

As contas são NOSSAS e estão escritas em cada função: quem quiser saber por que um número deu tanto lê aqui.

Estrutura de O&M de 10/2026 (Levi, 08/10/2026: "pode adaptar, deixa as vagas preparadas"): o "supervisor" de antes (o
`supervisor_id` dos técnicos, que na prática são os Gestores de contrato) saiu das telas. Agora cada usina tem a REGIÃO
DE CAMPO (pela equipe: `equipes.regiao_campo_id` → `regioes_campo`), com o Supervisor de Campo (aprova as OS) e o
Coordenador (aprova quando a vaga de supervisor está aberta), e o GESTOR DE CONTRATO (Supervisor PM, pela usina:
`usinas.gestor_contrato_id`). Vazio é vaga. Sem a aba `regioes_campo` no banco, a tela diz que a estrutura ainda não foi
publicada e tudo cai em "Sem região de campo" (nada quebra).
"""
import collections
import json
import re
import statistics
import threading
import time
from datetime import datetime, timedelta, timezone

from flask import current_app

from ..cadastro.calculos import nome_padrao
from ..dados import carga as C
from ..dados import conexao
from ..dados import dominios as DOM
from ..dados import fato_pt as FPT
from ..dados import fato_ronda as FR
from ..dados import fatos as D
from ..dados import livros
from . import apr_dia, leitura, livros_app

_BRT = timezone(timedelta(hours=-3))
STATUS_OPERACAO = "OPERAÇÃO"
DIAS_SEM_RONDA_ALERTA = 7        # usina mobilizada sem ronda há 7 dias ou mais = ronda pendente
DIAS_COBERTURA = 14              # janela da cobertura de ronda da Central e da Visão
PT_PARADA_MIN = DOM.PT_PARADA_MIN  # PT esperando o De acordo há mais de 2 h = parada (o mesmo limite do fato_pt)
# os pesos do ranking por região do painel do App (`_ranking_regioes`): o Índice das rondas do Painel (só as rondas). O
# Ranking das equipes da Visão do responsável também os usava e saiu em 09/11/2026
PESO_QUALIDADE, PESO_COBERTURA = 0.6, 0.4
_DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}")
# Região do Brasil pela UF do cadastro (Levi, 05/10: "Adicione uma coluna de região do Brasil"). Pela UF, e não pela
# coluna `regiao` do cadastro: medido em 05/10, ela tem "Centro Oeste" e "Centro-Oeste" e 2 usinas vazias.
REGIOES = ("Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul")
REGIAO_DA_UF = {**dict.fromkeys(("AC", "AP", "AM", "PA", "RO", "RR", "TO"), "Norte"),
                **dict.fromkeys(("AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"), "Nordeste"),
                **dict.fromkeys(("DF", "GO", "MT", "MS"), "Centro-Oeste"),
                **dict.fromkeys(("ES", "MG", "RJ", "SP"), "Sudeste"),
                **dict.fromkeys(("PR", "RS", "SC"), "Sul")}
SEM_EQUIPE = "Sem equipe"
SEM_CLUSTER = "Sem cluster"
# estrutura de O&M de 10/2026: a usina sem região (equipe de fora da estrutura) e sem gestor de contrato no cadastro
SEM_REGIAO = "Sem região de campo"
SEM_GESTOR = "Sem gestor de contrato"
# o Responsável O&M da usina (a ficha da usina no cadastro, `usinas.responsavel_om_id`; Levi, 12/10/2026: "Precisamos
# deixar filtrado por responsável"): usina sem ele vai para o cartão próprio
SEM_RESPONSAVEL = "Sem responsável O&M"
VAGA = "vaga"
CAMPO = "Colaborador de campo"       # o vínculo de quem vai a campo no cadastro (técnico, eletricista, mantenedor)


# a conexão com o banco mora na camada de dados desde 08/11/2026 (`dados/conexao.py`): a classe é a mesma, então o
# `except visao.SemBanco` de quem lê o Campo segue pegando
SemBanco = conexao.SemBanco


_CACHE: dict = {}
TTL_S = 300


_CALCULOS: dict = {}         # chave -> a conta que a gerou (para renovar sem ninguém pedir)
_USADO: dict = {}            # chave -> quando a tela pediu pela última vez
_RENOVANDO: set = set()
_LIVROS: dict = {}           # (livro, aba) -> (quando, linhas): as contas de um mesmo ciclo leem o banco uma vez
LIVRO_S = 120
FALHA_LIVRO_S = 60
# A cópia que ninguém pede há PRAZO_LIVRO_S sai da memória (03/12/2026, `podar_livros`, no laço de cada minuto do
# `manter_quente`). O Raio-X desse dia mostrou 219 entradas: tudo o que foi lido uma vez ficava para sempre (a pré-carga
# abre todas as telas logo depois do deploy), mas a cópia só é usada nos primeiros LIVRO_S; depois, quem pede relê de
# qualquer jeito. As fontes de dados são relidas pelos laços a cada <= 5 min e nunca chegam ao prazo. Nada muda para
# quem usa. O prazo tem de ficar bem acima do LIVRO_S: a tela de E-mails lê as abas logo depois do `carregar`.
PRAZO_LIVRO_S = 600
# A cópia vencida do livro que não mudou não é relida (04/12/2026, `_ainda_vale`): o Raio-X de 03/12 mostrou o Nexus
# pedindo 1,86 GB por hora ao banco, com os equipamentos (31 mil linhas) relidos ~14 vezes por hora sem mudar. Vencida a
# cópia (LIVRO_S), confere a marca do livro (o `updated_at` do /api/workbooks, `_atualizados`, um pedido só, guardado
# 2 min): igual à da leitura, a cópia segue; diferente, relê. A marca é lida ANTES das linhas. Só nos livros cuja marca
# anda a cada gravação, provado (`_marca_provada`). O que a pessoa vê segue no máximo 2 min atrás do banco.
_MARCAS: dict = {}           # (livro, aba) -> o `updated_at` do livro lido antes das linhas da cópia
_MARCA_APP = frozenset({"rondas_app_campo", "pt_app_campo", "fechamentos_app_campo", "bd_thopen", "bd_performance"})


def _marca_provada(livro) -> bool:
    """Os livros do Nexus (o `livros.publicar` troca o livro inteiro, e a marca anda: conferido em 11/11/2026 no
    `nexus_estrutura_usina`), o cadastro, os do App de ronda, PT e fechamento (o `_defasado` vive da marca deles desde
    08/10) e os BDs (o `carga.gerar_geracao` depende dela). Os outros livros do App, os da plataforma e o do OS Creator
    não: ninguém conferiu se o jeito de gravar deles anda a marca."""
    livro = str(livro or "")
    return livro.startswith("nexus_") or livro == "cadastro_nexus" or livro in _MARCA_APP


def _marca_agora(livro):
    """A marca do livro agora (cópia de 2 min do /api/workbooks), ou None (banco fora, livro sem marca, marca não provada)."""
    if not _marca_provada(livro):
        return None
    try:
        return _atualizados().get(livro) or None
    except Exception:           # noqa: BLE001 — sem a marca, relê como antes
        return None


def _ainda_vale(chave, agora) -> bool:
    """A cópia vencida de `chave` (livro, aba) segue valendo porque a marca do livro não andou: renova a hora dela."""
    g = _LIVROS.get(chave)
    if not g or not isinstance(chave, tuple) or not chave or str(chave[0]).startswith("_"):
        return False
    guardada = _MARCAS.get(chave)
    if guardada is None or _marca_agora(chave[0]) != guardada:
        return False
    _LIVROS[chave] = (agora, g[1])
    return True
USO_S = 2 * 3600             # conta que ninguém abriu em 2 h para de ser renovada (volta na próxima visita)
_TRAVA = __import__("threading").Lock()
# a conta em andamento de cada chave (fria, no pedido, ou por trás, no `_renovar`): {"pronto": Event, "r": Leitura}.
# Quem chega enquanto ela roda espera a MESMA conta em vez de fazer outra (19/10/2026, Raio-X das 15:06: duas Visões do
# responsável frias calculando juntas, cada uma lendo ~60 páginas do banco, que mora no mesmo servidor, e o Nexus parou)
_EM_CALCULO: dict = {}
ESPERA_S = 60                # quem espera a conta de outro desiste aqui e a tela diz que a conta está sendo feita
AVISO_CALCULANDO = ("A conta desta tela está sendo feita agora e o banco está lento: atualize a página em instantes")
# as páginas do banco lidas em paralelo pelo `carregar`, somando todas as threads do processo: sem o teto, cada conta fria
# abria 6 leituras juntas, e várias contas juntas viravam dezenas de pedidos ao banco (19/10/2026)
VAGAS_BANCO = 6
_VAGAS_BANCO = threading.BoundedSemaphore(VAGAS_BANCO)


def _calcular(chave, calcular) -> leitura.Leitura:
    try:
        r = leitura.Leitura(calcular(), time.time())
    except FR.GraoDuplicado:
        # o livro desta hora tem duas linhas para a mesma ronda (ou PT × ativo) e o banco ainda não tem um fato anterior:
        # a tela não mostra número contado em dobro (passo 4, 08/10/2026); a qualidade da carga diz qual chave repetiu
        return leitura.Leitura({}, time.time(), "O livro do App tem a mesma linha duas vezes (chave repetida no fato): "
                                                "a tela não conta em dobro")
    except Exception as e:      # noqa: BLE001 — banco fora do ar: a tela avisa
        return leitura.Leitura({}, time.time(), f"Não consegui ler o banco do Nexus ({type(e).__name__})")
    _CACHE[chave] = r
    return r


def _renovar(chave, app=None):
    """Refaz uma conta em segundo plano (uma por vez por chave); a tela segue com a cópia anterior até lá."""
    with _TRAVA:
        if chave in _RENOVANDO or chave in _EM_CALCULO or chave not in _CALCULOS:
            return
        _RENOVANDO.add(chave)
        _VENCIDAS.discard(chave)     # vencida de novo durante a conta (outra gravação): volta à lista e se refaz depois
        em = _EM_CALCULO[chave] = {"pronto": threading.Event(), "r": None}
    app = app or current_app._get_current_object()

    def rodar():
        try:
            with app.app_context():
                velha = _CACHE.get(chave)
                nova = _calcular(chave, _CALCULOS[chave])
                if nova.erro and velha:      # banco fora: fica a cópia boa, que a tela já mostra com a hora dela
                    _CACHE[chave] = velha
                em["r"] = _CACHE.get(chave) or nova
        finally:
            with _TRAVA:
                _RENOVANDO.discard(chave)
                _EM_CALCULO.pop(chave, None)
            em["pronto"].set()
    if app.config.get("TESTING"):
        rodar()
    else:
        __import__("threading").Thread(target=rodar, daemon=True, name="nexus-campo-renovar").start()


def _ler(chave, calcular) -> leitura.Leitura:
    """As contas das telas ficam prontas na memória (Levi, 06/10: "O certo seria carregar e ficar carregado no
    cache!"). Medido em 06/10: frias, Central 4,6 s, Rondas 3,0 s e Ranking 3,1 s (13, 7 e 8 leituras do banco);
    quentes, menos de 0,05 s. A cópia vencida (5 min) volta NA HORA e a conta se refaz em segundo plano; `manter_quente`
    refaz as contas usadas antes de vencerem e aquece as principais ao subir. Só a 1ª visita depois de subir, sem o
    aquecimento, espera a conta. Leitura com erro não fica guardada (a tela diz qual fonte falhou)."""
    _CALCULOS[chave] = calcular
    _USADO[chave] = time.time()
    g = _CACHE.get(chave)
    if g:
        if chave in _VENCIDAS or time.time() - g.lido_em >= TTL_S:
            _renovar(chave)
        return g
    return _fria(chave, calcular)


def _fria(chave, calcular) -> leitura.Leitura:
    """A conta sem cópia nenhuma, UMA por chave: o 1º pedido faz, e quem chega enquanto ela roda (outra pessoa, o mesmo
    que recarregou a página, a renovação por trás) espera a mesma, até ESPERA_S."""
    with _TRAVA:
        em = _EM_CALCULO.get(chave)
        dono = em is None
        if dono:
            em = _EM_CALCULO[chave] = {"pronto": threading.Event(), "r": None}
    if not dono:
        em["pronto"].wait(ESPERA_S)
        return _CACHE.get(chave) or em["r"] or leitura.Leitura({}, time.time(), AVISO_CALCULANDO)
    try:
        r = _calcular(chave, calcular)
        em["r"] = r
        return r
    finally:
        with _TRAVA:
            _EM_CALCULO.pop(chave, None)
        em["pronto"].set()


# o que cada gravação do Nexus muda (19/10/2026): a decisão de PT e a ronda avulsa chamavam o `limpar`, que zerava TODAS
# as contas e livros do Campo; cada tela voltava a ser feita do zero na visita seguinte, várias juntas, e com o banco no
# mesmo servidor o Nexus travou (Levi, 19/10: "o nexus travou foi tudo não carrega nada"). Agora sai só o que mudou: a
# conta de quem gravou é refeita na hora (a de quem precisa ver o que acabou de gravar); as outras que usam o mesmo dado
# ficam com a cópia e se refazem por trás (`_VENCIDAS`), sem ninguém esperar.
_VENCIDAS: set = set()


def _livros_dos_fatos(fato: str, outros) -> tuple:
    """Os livros e as cópias de ciclo de um fato do Campo (o do banco, a qualidade, a versão dos livros, o mapa das
    pessoas e o livro de origem que mudou)."""
    return (("_fato", fato), (C.LIVRO_FATOS, f"fato_{fato}"), (C.LIVRO_FATOS, "qualidade"), ("_abas", C.LIVRO_FATOS),
            ("_workbooks",), ("_mapas",), *outros)


# quem guarda, fora daqui, uma cópia feita destas contas e livros (o cadastro da Visão do gestor, 30/11/2026) se registra
# em `ao_esquecer`: a cópia sai junto a cada `esquecer`/`limpar` e não vive mais que a origem
_AO_ESQUECER: list = []


def ao_esquecer(fn) -> None:
    """Registra `fn()`, chamada (fora da trava) a cada `esquecer` e `limpar`."""
    if fn not in _AO_ESQUECER:
        _AO_ESQUECER.append(fn)


def _avisar_esquecimento() -> None:
    for fn in list(_AO_ESQUECER):
        try:
            fn()
        except Exception:       # noqa: BLE001 — quem guarda a cópia de fora não derruba quem gravou
            __import__("logging").getLogger(__name__).exception("visao: o esquecer de %s falhou",
                                                                getattr(fn, "__qualname__", fn))


def esquecer(contas=(), livros_=(), envelhecer=()) -> None:
    """Tira da memória as `contas` (pelo nome, o 1º item da chave: a Central tem uma por janela de dias), que voltam na
    próxima visita (uma vez, `_fria`), e os `livros_`; as de `envelhecer` ficam com a cópia e são refeitas por trás na
    próxima visita ou na volta do `manter_quente`. O resto não muda, menos as cópias de fora registradas em
    `ao_esquecer`, que saem junto."""
    with _TRAVA:
        for k in [k for k in _CACHE if k and k[0] in contas]:
            _CACHE.pop(k, None)
        _VENCIDAS.update(k for k in _CACHE if k and k[0] in envelhecer)
        for p in livros_:
            _LIVROS.pop(p, None)
    _avisar_esquecimento()


def esquecer_pt() -> None:
    """Antes de decidir uma PT: a conta das PT e os livros dela lidos de novo (a decisão vale sobre o livro do App de
    agora). As outras telas não mudam com a decisão: a decisão do Nexus aparece pela leitura do livro de decisões na
    própria página (`decisao_pt.da_pt`), e o livro do App só muda quando o App a processa (aí a renovação de sempre)."""
    esquecer(("visao_pt",), _livros_dos_fatos("pt", (C.ORIGEM_PT,)))


def esquecer_ronda() -> None:
    """Depois de lançar ou anular uma ronda avulsa: as Rondas (onde quem lançou se vê) refeitas na hora; a Central e a
    Visão do responsável, por trás."""
    esquecer(("visao_rondas",), _livros_dos_fatos("ronda", (C.ORIGEM_AVULSAS, ("_avulsas_tela",))),
             envelhecer=("visao_atencao", "visao_responsaveis"))


def manter_quente(app, intervalo_s: int = 60):
    """Ao subir, faz as contas das telas principais; depois, a cada minuto, refaz as que alguém usou nas últimas 2 h
    e estão a 1 min de vencer. Lê só o banco do Nexus (nada de Fracttal)."""
    def aquecer():
        with app.app_context():
            for f in (rondas, pts, zeladoria, lambda: atencao(), usinas_do_fracttal):
                try:
                    f()
                except Exception:       # noqa: BLE001 — a tela tenta de novo na visita
                    pass

    def laco():
        # as contas do boot na fila de subida (16/11/2026): uma tarefa de aquecimento por vez, para o clique da pessoa não
        # disputar o processador com dez delas juntas (nexus/casca/subida.py). As renovações de depois não entram
        from ..casca import subida
        with subida.vez("nexus-campo-quente"):
            aquecer()
        while True:
            time.sleep(intervalo_s)
            agora = time.time()
            try:
                podar_livros(agora)
            except Exception:           # noqa: BLE001 — a poda nunca derruba as renovações
                pass
            for chave in list(_CALCULOS):
                g = _CACHE.get(chave)
                if agora - _USADO.get(chave, 0) > USO_S:
                    continue
                if not g or chave in _VENCIDAS or agora - g.lido_em >= TTL_S - intervalo_s:
                    _renovar(chave, app)
    __import__("threading").Thread(target=laco, daemon=True, name="nexus-campo-quente").start()


def _sessao():
    """A sessão do banco (`dados/conexao.py`). Chama de lá na hora, para a troca no teste valer dos dois lados."""
    return conexao.sessao()


def _base() -> str:
    """O endereço do banco (`dados/conexao.py`)."""
    return conexao.base()


def carregar(pares) -> dict:
    """Põe na cópia (2 min), com UMA listagem do banco, os livros pedidos que não estão nela, e devolve o que a listagem
    disse de cada aba ({(livro, aba): (id, linhas)}; vazio quando nada faltava). Medido em 17/10/2026 (Técnicos por
    usina, a 1ª abertura em 11,6 s): cada `livros.ler` pede de novo a lista de todas as tabelas do banco (~0,6 s, 95 KB),
    e uma tela que lê 7 livros pagava 7 listagens.

    As páginas também vão juntas (19/10/2026, Visão do responsável: a 1ª abertura depois de um deploy levou 26 a 46 s, e
    4 a 15 s eram as 23 páginas do `nexus_equipamentos · dim_equipamento`, uma depois da outra): a listagem diz quantas
    linhas cada aba tem, e as páginas de todas as abas pedidas saem no mesmo grupo de 6. A aba que cresceu depois da
    listagem (a última página veio cheia) segue página a página até a incompleta, como o `livros._linhas`; a que encolheu
    para na 1ª incompleta. `(livro, None)` é a 1ª aba do livro na listagem, como no `livros.ler`. Aba que falha: as que
    vieram ficam na cópia e o erro sobe (quem chama decide)."""
    agora = time.time()
    faltam = [p for p in pares if not (_LIVROS.get(p) and agora - _LIVROS[p][0] < LIVRO_S)]
    faltam = [p for p in faltam if not _ainda_vale(p, agora)]
    if not faltam:
        return {}
    marcas = {p: _marca_agora(p[0]) for p in faltam}       # ANTES das linhas
    base, sessao = _base(), _sessao()
    lista = livros.listagem(base, sessao)      # a de todos, 60 s no servidor (livros.LISTAGEM_S, 02/12/2026)
    meta = {(x.get("workbook_key"), x.get("sheet_name")): (x.get("id"), int(x.get("row_count") or 0)) for x in lista}
    primeira, abas = {}, collections.defaultdict(dict)
    for x in lista:
        primeira.setdefault(x.get("workbook_key"), (x.get("id"), int(x.get("row_count") or 0)))
        abas[x.get("workbook_key")][x.get("sheet_name")] = x.get("id")
    # a mesma listagem serve ao `_ciclo` das abas de cada livro (o `livros.abas` do `_abas_dos_fatos`, mais uma listagem)
    for livro, a in abas.items():
        _LIVROS[("_abas", livro)] = (agora, dict(a))

    def onde(p):
        return (meta.get(p) if p[1] is not None else primeira.get(p[0])) or (None, 0)
    # (par, aba, offset) de cada página que a listagem promete (a vazia do fim, quando a conta fecha em mil, inclusive:
    # é a mesma que o `livros._linhas` pede para saber que acabou)
    paginas = [(p, onde(p)[0], off) for p in faltam if onde(p)[0]
               for off in range(0, onde(p)[1] + 1, livros.PAGINA)]
    from concurrent.futures import ThreadPoolExecutor
    lidas, falhas = collections.defaultdict(dict), {}
    if paginas:
        # as abas e as páginas são independentes: lidas juntas (a espera é a rede, não o processo)
        with ThreadPoolExecutor(max_workers=min(6, len(paginas))) as ex:
            futuros = [(p, off, ex.submit(_pagina, base, sessao, sid, off)) for p, sid, off in paginas]
        for p, off, f in futuros:
            try:
                lidas[p][off] = f.result()
            except Exception as e:      # noqa: BLE001 — a aba que falhou não entra na cópia; o erro sobe no fim
                falhas.setdefault(p, e)
    for p in faltam:
        if p in falhas:
            continue
        sid = onde(p)[0]
        linhas, off = [], 0
        try:
            for off in sorted(lidas[p]):
                linhas += lidas[p][off]
                if len(lidas[p][off]) < livros.PAGINA:
                    break
            else:
                # a última página prometida veio cheia: a aba cresceu depois da listagem; segue até a incompleta
                while sid:
                    off += livros.PAGINA
                    rows = _pagina(base, sessao, sid, off)
                    linhas += rows
                    if len(rows) < livros.PAGINA:
                        break
        except Exception as e:          # noqa: BLE001 — idem
            falhas[p] = e
            continue
        _LIVROS[p] = (time.time(), linhas)
        _MARCAS[p] = marcas.get(p)
    if falhas:
        raise next(iter(falhas.values()))
    return meta


def _pagina(base, sessao, sid, off) -> list[dict]:
    with _VAGAS_BANCO:
        return livros.pagina(base, sessao, sid, off)


def podar_livros(agora=None) -> int:
    """Tira do `_LIVROS` as cópias com mais de PRAZO_LIVRO_S (acima). Devolve quantas saíram. A que foi regravada entre a
    conta e a retirada fica (só sai o mesmo objeto que estava velho)."""
    agora = time.time() if agora is None else agora
    saiu = 0
    for chave, v in list(_LIVROS.items()):
        if isinstance(v, tuple) and v and isinstance(v[0], (int, float)) and agora - v[0] > PRAZO_LIVRO_S:
            if _LIVROS.get(chave) is v:
                _LIVROS.pop(chave, None)
                _MARCAS.pop(chave, None)
                saiu += 1
    return saiu


def _livro(nome, aba=None) -> list[dict]:
    """Um livro do banco; o mesmo livro pedido por várias contas no mesmo ciclo é lido uma vez (2 min)."""
    chave = (nome, aba)
    g = _LIVROS.get(chave)
    if g and time.time() - g[0] < LIVRO_S:
        return g[1]
    if g and _ainda_vale(chave, time.time()):
        return g[1]
    marca = _marca_agora(nome)                  # ANTES das linhas
    # a falha mora no mesmo `_LIVROS` (chave "_falha"): quem zera a cópia dos livros zera a falha lembrada junto
    f = _LIVROS.get(("_falha", nome, aba))
    if f and time.time() - f[0] < FALHA_LIVRO_S:
        raise f[1]       # a Mesa não refaz a leitura pendurada a cada visita (auditoria de 08/11/2026)
    try:
        linhas = livros.ler(_base(), _sessao(), nome, aba)
    except Exception as ex:      # noqa: BLE001
        _LIVROS[("_falha", nome, aba)] = (time.time(), ex)
        raise
    _LIVROS.pop(("_falha", nome, aba), None)
    _LIVROS[chave] = (time.time(), linhas)
    _MARCAS[chave] = marca
    return linhas


def _agora() -> datetime:
    return datetime.now(_BRT)


def _dt(iso) -> datetime | None:
    s = str(iso or "").strip().replace("Z", "+00:00")
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=_BRT)).astimezone(_BRT)


def _dia(iso) -> str:
    d = _dt(iso)
    return d.date().isoformat() if d else str(iso or "")[:10]


def _sim(v) -> bool:
    return str(v or "").strip().lower() in ("sim", "true", "1")


def _int(v):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        return None


def _norm_nome(s) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


# ── Quem tem a ronda cobrada (Levi, 11/12/2026) ────────────────────────────────────────────────────────────────────
# "Gostaria que o app parasse de cobrar ronda de usinas da E1, tanto nos indicadores quanto no app de campo." A regra é do
# CLIENTE, não uma lista de usinas: vale para toda usina da E1, inclusive a que entrar depois. Para SÓ a cobrança da ronda
# curta e da longa: a usina sai da cobertura (do total e das cobertas), do sem ronda, do nunca teve, da longa pendente,
# da regra R11, da nota do Comando › Visão gerencial, dos e-mails, da Minha equipe, do Painel e da Central de atenção. A
# ronda feita numa usina da E1 segue no histórico e na lista de rondas, e o extintor, o EPI (a luva conferida na ronda) e
# o inventário continuam cobrados como antes. Um lugar só: `cobra_ronda` e o `_Base.ronda_cobrada`.
CLIENTES_SEM_COBRANCA_RONDA = ("E1",)


def _chave_cliente(nome) -> str:
    """O cliente sem acento e sem caixa, como o Registro mestre escreve (a mesma regra de
    `comando.gerencial.chave_cliente`). O corte do "Energia" do fim saiu em 14/12/2026: quem chama passa o nome do
    cadastro, e o contrato, que escrevia o nome comprido, leva o do Registro mestre na carga."""
    return _norm_nome(nome)


_SEM_COBRANCA = frozenset(_chave_cliente(c) for c in CLIENTES_SEM_COBRANCA_RONDA)
# o nome da usina no formato do App e do Fracttal, "E1 - Cidade - UF", normalizado: "e1 - pocone - mt"
_PREFIXO_SEM_COBRANCA = re.compile(r"^(?:" + "|".join(re.escape(c) for c in sorted(_SEM_COBRANCA)) + r")\s*-\s")


def cobra_ronda(cliente: str = "", *nomes_da_usina) -> bool:
    """A usina tem a ronda cobrada? Pelo cliente do cadastro (`cadastro_nexus · clientes`, pelo `cliente_id` da usina),
    comparado sem acento nem caixa. Só sem o cliente (a usina sem `cliente_id`, ou com um que a aba não tem) vale a
    reserva: um dos nomes dela no formato do App e do Fracttal, "E1 - Cidade - UF" (no cadastro o nome é só "Poconé"; o
    "E1 - " vem do de-para do Fracttal). Nunca pela cidade nem pelo código do ativo: a Thopen tem a "Poconé 1"
    (`THPN-PCN100`), e o `E1EN-PCN100` não é nome de usina."""
    c = _chave_cliente(cliente)
    if c:
        return c not in _SEM_COBRANCA
    return not any(_PREFIXO_SEM_COBRANCA.match(_norm_nome(n)) for n in nomes_da_usina if n)


def papel_no_campo(email: str, nome: str = "") -> dict:
    """Para o login pelo Fracttal: quem entrou e o papel dele na estrutura de O&M de 10/2026 (o filtro que já vem
    marcado e quem pode aprovar OS). Vazio se a pessoa não tem papel (ou sem a chave do cadastro)."""
    b = _Base()
    return b.papel_da_pessoa(b.pessoa_do_login(email, nome))


def pessoa_do_login(email: str, nome: str = "") -> int | None:
    """O `pessoa_id` de quem entrou no Fracttal: pelo e-mail da ficha ou, sem ele, pelo nome de UMA pessoa."""
    return _Base().pessoa_do_login(email, nome)


def nome_curto(nome) -> str:
    """O "Nome padrão" do cadastro (primeiro e último nome): Levi, 05/10: "tem que ter o nome resumido do técnico"."""
    s = " ".join(str(nome or "").split())
    return str(nome_padrao(s)) if " " in s else s


def _quem() -> dict:
    """{código do App: (e-mail, nome)}: o cadastro do App, na hora."""
    try:
        return livros_app.pessoas_por_codigo(current_app.config.get("NEXUS_PESSOA_HMAC"))
    except Exception:       # noqa: BLE001 — sem o cadastro do App, sai sem nome
        return {}


def _codigo(codigo) -> str:
    return str(codigo or "").split(";")[0].strip()


def _nome(quem: dict, codigo) -> str:
    """O nome resumido de quem o App mandou como código (vários e-mails: o primeiro)."""
    c = _codigo(codigo)
    return nome_curto((quem.get(c) or ("", ""))[1]) if c else ""


def _email(quem: dict, codigo) -> str:
    """O e-mail de quem o App mandou como código (Fillipe Figueiró, 03/11/2026: o pódio vira pagamento no Caju, e o
    RH paga pelo e-mail, não pelo nome)."""
    c = _codigo(codigo)
    return str((quem.get(c) or ("", ""))[0] or "") if c else ""


def _mobilizada(u: dict, hoje: str) -> bool:
    """Mobilizada = OPERAÇÃO no cadastro e com a data de mobilização já passada. Medido em 05/10: das 177 em OPERAÇÃO,
    49 não têm data de mobilização e NENHUMA delas teve ronda pelo App; as 107 com ronda têm a data (Levi: "tem usina
    que nem mobilizada está")."""
    d = str(u.get("data_mobilizacao") or "").strip()
    return (str(u.get("status") or "").strip().upper() == STATUS_OPERACAO
            and str(u.get("excluido") or "").strip().lower() != "sim"
            and bool(_DATA_ISO.match(d)) and d[:10] <= hoje)


def nome_cluster(c) -> str:
    """O cluster do cadastro com uma grafia só: medido em 05/10, "SP Oeste" e "SP OESTE", "PR Norte" e "PR NORTE",
    "RN OESTE" conviviam (o conserto é no cadastro). A UF fica em maiúsculas; o resto, com a inicial maiúscula."""
    partes = str(c or "").split()
    if not partes:
        return SEM_CLUSTER
    return " ".join([partes[0].upper()] + [x.capitalize() for x in partes[1:]])


class _Base:
    """O cadastro e o ligador, lidos uma vez por cálculo."""

    def __init__(self):
        self.usinas = _livro("cadastro_nexus", "usinas")
        self.equipes = _livro("cadastro_nexus", "equipes")
        self.de_para = _livro("cadastro_nexus", "de_para")
        self.lig = D.Ligador(self.usinas, self.de_para, self.equipes, {})
        self._nomes_lidos, self._nomes_pedidos = {}, set()
        self.nome_equipe = {D._id(e.get("equipe_id")): str(e.get("nome") or "") for e in self.equipes}
        self.por_id = {D._id(u.get("usina_id")): u for u in self.usinas if D._id(u.get("usina_id"))}
        hoje = _agora().date().isoformat()
        self.mobilizadas = {uid: u for uid, u in self.por_id.items() if _mobilizada(u, hoje)}
        # em OPERAÇÃO no cadastro, mas sem data de mobilização (ou com ela no futuro): conserto é no cadastro
        self.sem_mobilizacao = sorted(str(u.get("nome") or "") for uid, u in self.por_id.items()
                                      if uid not in self.mobilizadas
                                      and str(u.get("status") or "").strip().upper() == STATUS_OPERACAO)
        self.pessoas = _livro("cadastro_nexus", "pessoas")
        self.time = self._time(self.pessoas)
        self.nome_cliente = {D._id(c.get("cliente_id")): str(c.get("nome") or "") for c in _livro("cadastro_nexus", "clientes")}
        # as mobilizadas cuja ronda é cobrada (Levi, 11/12/2026: a E1 sai da cobrança de ronda; `cobra_ronda`): toda conta
        # de COBRANÇA de ronda itera estas; o resto (PT, OS, EPI, extintores, ocorrências, as rondas feitas) segue nas
        # mobilizadas. O mesmo formato de `mobilizadas` ({usina_id: ficha}, na mesma ordem). Os nomes do de-para entram
        # só como a reserva da usina sem cliente
        nomes_fora = collections.defaultdict(list)
        for d in self.de_para:
            nomes_fora[D._id(d.get("usina_id"))].append(str(d.get("chave_externa") or ""))
        self.ronda_cobrada = {uid: u for uid, u in self.mobilizadas.items()
                              if cobra_ronda(self.nome_cliente.get(D._id(u.get("cliente_id")), ""), u.get("nome"),
                                             *nomes_fora.get(uid, ()))}
        # a estrutura de O&M de 10/2026: as regiões de campo (aba que só existe depois da 1ª publicação com ela) e a
        # região de cada equipe. Aba que não existe lê vazio: `estrutura_publicada` diz isso para a tela
        self.regiao = {}
        for r in _livro("cadastro_nexus", "regioes_campo"):
            rid = D._id(r.get("regiao_campo_id"))
            if rid and str(r.get("excluido") or "").strip().lower() != "sim":
                self.regiao[rid] = {"nome": str(r.get("nome") or f"Região {rid}").strip(), "base": str(r.get("base") or ""),
                                    "supervisor_id": D._id(r.get("supervisor_campo_id")),
                                    "coordenador_id": D._id(r.get("coordenador_campo_id")),
                                    "ordem": D._int(r.get("ordem")) or rid}
        self.estrutura_publicada = bool(self.regiao)
        self.regiao_da_equipe = {D._id(e.get("equipe_id")): D._id(e.get("regiao_campo_id")) for e in self.equipes
                                 if D._id(e.get("regiao_campo_id")) in self.regiao}
        self.codigo_da_equipe = {D._id(e.get("equipe_id")): str(e.get("codigo") or "").strip() for e in self.equipes
                                 if str(e.get("codigo") or "").strip()}

    def _time(self, pessoas) -> dict:
        """{equipe_id: técnicos, ativos, cargos} pelo cadastro de pessoas (Levi, 05/10: "um número ao lado indicando o
        número de técnicos"). Técnico = colaborador de campo da equipe que não está Desligado: medido em 05/10, os 28 sem
        status no cadastro estão todos em equipes sem nenhum Ativo, e contar só os Ativos zerava essas equipes. (O
        "supervisor" da equipe, o `supervisor_id` dos técnicos, saiu com a estrutura de O&M de 10/2026: quem lidera a
        equipe é o Supervisor de Campo da região dela.)"""
        time = {}
        for p in pessoas:
            eid = D._id(p.get("equipe_id"))
            if (not eid or str(p.get("vinculo") or "").strip() != CAMPO
                    or str(p.get("status") or "").strip().lower() == "desligado"
                    or str(p.get("excluido") or "").strip().lower() == "sim"):
                continue
            e = time.setdefault(eid, {"tecnicos": 0, "ativos": 0, "cargos": collections.Counter()})
            e["tecnicos"] += 1
            e["ativos"] += str(p.get("status") or "").strip() == "Ativo"
            e["cargos"][str(p.get("cargo") or "sem cargo").strip()] += 1
        for e in time.values():
            e["cargos"] = dict(e["cargos"])
        return time

    @staticmethod
    def _nomes(ids, pessoas) -> dict:
        """O "Nome padrão" de cada pessoa pedida, decifrado da ficha. Sem a chave do cadastro, vazio (a tela mostra o
        número da pessoa)."""
        chave = current_app.config.get("NEXUS_CHAVE_CADASTRO")
        if not chave or not ids:
            return {}
        from ..cadastro.cifra import CifraErro, Cofre
        cofre, out = Cofre(chave), {}
        for p in pessoas:
            pid = D._id(p.get("pessoa_id"))
            if pid in ids and p.get("sensivel_cifrado"):
                try:
                    s = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
                except (CifraErro, ValueError):
                    continue
                out[pid] = nome_curto(s.get("nome_padrao") or s.get("nome"))
        return out

    def nomes(self, ids) -> dict:
        """{pessoa_id: "Nome padrão"} das pessoas pedidas, decifradas uma vez por cálculo (rondas, última OS e PT pedem
        as mesmas pessoas). O `pessoa_id` vem do fato: o nome é atributo da pessoa, sai da ficha do cadastro."""
        falta = {i for i in ids if i} - self._nomes_pedidos
        if falta:
            self._nomes_pedidos |= falta
            self._nomes_lidos.update(self._nomes(falta, self.pessoas))
        return self._nomes_lidos

    def pessoa_do_login(self, email: str, nome: str = "") -> int | None:
        """O `pessoa_id` de quem entrou pelo Fracttal: pelo e-mail da ficha, ou pelo nome quando ele é de UMA pessoa.
        Medido em 06/10: nenhum dos 10 supervisores de então tinha e-mail no cadastro, então o nome decide, comparado de
        três jeitos (completo, curto e o do e-mail: fulana.souza@ -> "fulana souza") contra o nome e o "Nome padrão" da
        ficha. Dois ou nenhum = None (ninguém ganha papel por um nome que serve a duas pessoas)."""
        chave = current_app.config.get("NEXUS_CHAVE_CADASTRO")
        if not chave:
            return None
        from ..cadastro.cifra import CifraErro, Cofre
        cofre = Cofre(chave)
        por_email, por_nome = [], []
        alvo_email = str(email or "").strip().lower()
        local = alvo_email.split("@")[0].replace(".", " ").replace("_", " ").replace("-", " ") if "@" in alvo_email else ""
        alvos = {x for x in (_norm_nome(nome), _norm_nome(nome_curto(nome)), _norm_nome(local)) if x}
        for p in self.pessoas:
            pid = D._id(p.get("pessoa_id"))
            if not pid or not p.get("sensivel_cifrado") or str(p.get("excluido") or "").strip().lower() == "sim":
                continue
            try:
                s = json.loads(cofre.decifrar(p["sensivel_cifrado"], f"banco/pessoas/{pid}"))
            except (CifraErro, ValueError):
                continue
            if alvo_email and str(s.get("email") or "").strip().lower() == alvo_email:
                por_email.append((p, s))
            elif alvos & {_norm_nome(x) for x in (s.get("nome"), s.get("nome_padrao"), nome_curto(s.get("nome")),
                                                   nome_curto(s.get("nome_padrao"))) if x}:
                por_nome.append((p, s))
        achados = por_email or por_nome
        if len(achados) != 1:
            return None
        p, s = achados[0]
        pid = D._id(p.get("pessoa_id"))
        self._nomes_lidos.setdefault(pid, nome_curto(s.get("nome_padrao") or s.get("nome")))
        return pid

    def papel_da_pessoa(self, pid) -> dict:
        """O papel de `pid` na estrutura de O&M de 10/2026, para o filtro que já vem marcado no login (Levi, 06/10:
        "Quando um supervisor logar, o filtro supervisor já fica para a pessoa automaticamente, mas ela pode mudar"):
        Coordenador de Campo = todas as regiões (sem filtro); Supervisor de Campo = a região dele (a 1ª pela ordem, se
        cobrir mais de uma); Gestor de contrato = as usinas dele (o filtro de gestor). Nessa ordem, se tiver mais de um
        papel. Sem papel = {}. Leva o `pessoa_id`: é por ele que a tela da Aprovação sabe se mostra o Aprovar."""
        if not pid:
            return {}
        regs = sorted(self.regiao.items(), key=lambda kv: (kv[1]["ordem"], kv[1]["nome"]))
        coord = [r["nome"] for _rid, r in regs if r["coordenador_id"] == pid]
        sup = [r["nome"] for _rid, r in regs if r["supervisor_id"] == pid]
        gestor = any(D._id(u.get("gestor_contrato_id")) == pid for u in self.usinas)
        nome = self.nome_da_pessoa(pid, "Pessoa")
        if coord:
            return {"pessoa_id": pid, "nome": nome, "papel": "coordenador", "regioes": coord}
        if sup:
            return {"pessoa_id": pid, "nome": nome, "papel": "supervisor_campo", "regioes": sup}
        if gestor:
            return {"pessoa_id": pid, "nome": nome, "papel": "gestor", "gestor": nome}
        return {}

    def nome_da_pessoa(self, pid, papel="Pessoa") -> str:
        """O "Nome padrão" da ficha; sem a chave do cadastro, o papel com o número da pessoa ("Gestor 7")."""
        if not pid:
            return ""
        return self.nomes({pid}).get(pid) or f"{papel} {pid}"

    def info_regiao(self, rid) -> dict:
        """A região de campo como as telas mostram: nome, base, quem é o Supervisor de Campo e o Coordenador (ou "vaga")
        e o rótulo do filtro ("Nordeste 02 · vaga")."""
        r = self.regiao.get(rid)
        if not r:
            return {"nome": SEM_REGIAO, "base": "", "supervisor": "", "coordenador": "", "supervisor_id": None,
                    "coordenador_id": None, "ordem": 10 ** 6, "rotulo": SEM_REGIAO}
        sup = self.nome_da_pessoa(r["supervisor_id"], "Supervisor")
        coord = self.nome_da_pessoa(r["coordenador_id"], "Coordenador")
        return {"nome": r["nome"], "base": r["base"], "ordem": r["ordem"], "supervisor_id": r["supervisor_id"],
                "coordenador_id": r["coordenador_id"], "supervisor": sup or VAGA, "coordenador": coord or VAGA,
                "rotulo": f"{r['nome']} · {sup or VAGA}"}

    def regioes(self) -> list[dict]:
        """As regiões de campo na ordem da estrutura (a da carga), para os filtros e os cartões."""
        return [self.info_regiao(rid) for rid in sorted(self.regiao, key=lambda i: (self.regiao[i]["ordem"], i))]

    def regiao_da_usina(self, uid):
        u = self.por_id.get(uid) or {}
        return self.regiao_da_equipe.get(D._id(u.get("equipe_id")))

    def gestor_da_usina(self, uid) -> str:
        """O Gestor de contrato (Supervisor PM) da usina, pelo cadastro (`usinas.gestor_contrato_id`)."""
        u = self.por_id.get(uid) or {}
        return self.nome_da_pessoa(D._id(u.get("gestor_contrato_id")), "Gestor") or SEM_GESTOR

    def responsavel_da_usina(self, uid) -> str:
        """O Responsável O&M da usina, pela ficha dela no cadastro (`usinas.responsavel_om_id`). Medido em 12/10/2026: 175
        das 177 usinas em operação com ele, 9 pessoas (os supervisores de antes); não é o gestor de contrato (5 deles
        também são gestores, de outras usinas)."""
        u = self.por_id.get(uid) or {}
        return self.nome_da_pessoa(D._id(u.get("responsavel_om_id")), "Responsável") or SEM_RESPONSAVEL

    def equipe_da_usina(self, uid) -> str:
        u = self.por_id.get(uid) or {}
        return self.nome_equipe.get(D._id(u.get("equipe_id")), "")

    def time_da_usina(self, uid) -> dict:
        u = self.por_id.get(uid) or {}
        return self.time.get(D._id(u.get("equipe_id"))) or {}

    def times(self) -> dict:
        """{nome da equipe: técnicos, ativos, cargos, código, região de campo, supervisor de campo e coordenador}, para
        os cartões. Toda equipe do cadastro entra (a sem técnico, com 0): a região é da equipe, não dos técnicos."""
        out = {}
        for eid, nome in self.nome_equipe.items():
            if not nome:
                continue
            r = self.info_regiao(self.regiao_da_equipe.get(eid))
            out[nome] = {"tecnicos": 0, "ativos": 0, "cargos": {}, **(self.time.get(eid) or {}),
                         "codigo": self.codigo_da_equipe.get(eid, ""), "regiao_campo": r["nome"],
                         "supervisor_campo": r["supervisor"], "coordenador_campo": r["coordenador"]}
        return out

    def onde(self, uid, nome_da_fonte="") -> dict:
        """Usina (o nome do cadastro), equipe, estado, região do Brasil, cidade, cliente e cluster, e os papéis da
        estrutura de O&M de 10/2026: a região de campo (pela equipe), o Supervisor de Campo e o Coordenador dela ("vaga"
        se não há ninguém) e o Gestor de contrato (pela usina). Sem ligação: o nome que a fonte escreveu, o resto vazio."""
        u = self.por_id.get(uid) or {}
        uf = str(u.get("uf") or "").strip().upper()
        r = self.info_regiao(self.regiao_da_usina(uid)) if u else {}
        return {"usina": str(u.get("nome") or nome_da_fonte or ""), "uf": uf,
                "regiao_br": REGIAO_DA_UF.get(uf, ""), "cidade": str(u.get("cidade") or "").strip(),
                "equipe": (self.equipe_da_usina(uid) or SEM_EQUIPE) if u else "",
                "regiao_campo": r.get("nome", ""), "supervisor_campo": r.get("supervisor", ""),
                "coordenador_campo": r.get("coordenador", ""),
                "gestor": self.gestor_da_usina(uid) if u else "",
                "responsavel": self.responsavel_da_usina(uid) if u else "",
                "cliente": self.nome_cliente.get(D._id(u.get("cliente_id")), "") if u else "",
                "cluster": nome_cluster(u.get("cluster")) if u else ""}


# ── Os fatos (passo 4 do Kimball, 08/10/2026) ─────────────────────────────────────────────────────────────────────
# Levi, 08/10: as telas tiram a contagem e a ligação (usina_id, pessoa_id, data_id) do fato conformado, e não refazendo
# a ligação dos livros crus a cada conta. Antes, Rondas, Central e PT ligavam a usina de novo a cada cálculo, com um
# `Ligador` próprio, e liam o checklist da carga única à parte: duas regras para a mesma conta (a da carga e a da tela).
# Agora a tela usa o fato do banco quando ele é da MESMA versão dos livros de origem; senão (o banco ainda não tem o
# fato, ou o App regravou o livro depois da carga, ou a carga falhou nele) monta o fato NA HORA com a mesma função da
# carga (`carga.montar_*`) e diz isso, discretamente, no topo da tela. O que o fato não tem (veredito, pendências, a
# observação, os horários, o texto das falhas) vem do livro cru, juntado pela chave do fato.
LIVRO_FATOS = C.LIVRO_FATOS
# fato -> (aba no banco, livro do App de onde vem, livros que só o Nexus grava e o fato também lê)
FATOS_DA_TELA = {"ronda": ("fato_ronda", C.ORIGEM_RONDAS[0], (C.ORIGEM_AVULSAS[0], C.ORIGEM_CHECKLIST[0])),
                 "pt": ("fato_pt", C.ORIGEM_PT[0], ()),
                 "fechamento": ("fato_fechamento", C.ORIGEM_FECHAMENTOS[0], ())}
_CAB_DO_FATO = {"ronda": FR.CAB_RONDA, "pt": FPT.CAB_PT, "fechamento": D.CAB_FECHAMENTO}
FORCAR_MEMORIA = False          # monta sempre na hora (a medição antes × depois e os testes)


def _ciclo(chave, ler):
    """O mesmo dado pedido por várias contas no mesmo ciclo (2 min) é lido uma vez (como `_livro`)."""
    g = _LIVROS.get(chave)
    if g and time.time() - g[0] < LIVRO_S:
        return g[1]
    v = ler()
    _LIVROS[chave] = (time.time(), v)
    return v


def _atualizados() -> dict:
    """{livro: quando foi gravado} pela API (`/api/workbooks`)."""
    def ler():
        r = _sessao().get(f"{_base()}/api/workbooks", timeout=60)
        r.raise_for_status()
        return {w.get("key"): w.get("updated_at") or w.get("atualizado_em") for w in r.json()}
    return _ciclo(("_workbooks",), ler)


def _abas_dos_fatos() -> dict:
    return _ciclo(("_abas", LIVRO_FATOS), lambda: livros.abas(_base(), _sessao(), LIVRO_FATOS))


def _hm_brt(iso) -> str:
    d = _dt(iso)
    return d.strftime("%d/%m %H:%M") if d else "?"


def _defasado(nome: str, q: dict | None) -> str:
    """Vazio se o fato gravado no banco é da versão dos livros de origem que a API tem agora; senão, o porquê (vai
    para o aviso discreto da tela). A carga grava `origem_atualizada_em` = a hora do livro do App que ela leu."""
    if not q:
        return "o banco ainda não tem"
    if "falhou_nesta_carga" in str(q.get("extra") or ""):
        return f"a carga das {_hm_brt(q.get('gerado_em'))} falhou neste fato"
    _aba, origem, do_nexus = FATOS_DA_TELA[nome]
    quando = _atualizados()
    lido, agora = _dt(q.get("origem_atualizada_em")), _dt(quando.get(origem))
    if not lido or not agora or lido != agora:
        return (f"o banco tem a carga das {_hm_brt(q.get('gerado_em'))}, de antes do livro do App das "
                f"{_hm_brt(quando.get(origem))}")
    gerado = _dt(q.get("gerado_em"))
    for livro in do_nexus:            # a avulsa é lançada no Nexus a qualquer hora: lançamento novo = fato velho
        em = _dt(quando.get(livro))
        if em and (not gerado or em > gerado):
            return f"o banco tem a carga das {_hm_brt(q.get('gerado_em'))}, de antes do último lançamento no Nexus"
    return ""


def _montar_na_hora(nome: str, b: "_Base") -> list[dict]:
    """O fato montado na memória com a MESMA função da carga (`carga.montar_*`), o mesmo `Ligador` e a mesma tradução
    da pessoa (`carga.mapas_das_linhas`). Sem o `equipamento_id` (a tela não usa; montar a dimensão leria 15 abas)."""
    m = _ciclo(("_mapas",), lambda: C.mapas_das_linhas(current_app.config, b.de_para, b.pessoas))
    lig = C.ligador({"usinas": b.usinas, "de_para": b.de_para, "equipes": b.equipes}, m)

    def ler(livro, aba):
        return _livro(livro, aba)
    if nome == "ronda":
        linhas = C.montar_ronda(ler, lig, m)[0]
    elif nome == "pt":
        linhas = C.montar_pt(ler, lig, agora=_agora())[0]
    else:
        linhas = C.montar_fechamento(ler, lig)[0]
    cab = _CAB_DO_FATO[nome]
    return [dict(zip(cab, l)) for l in linhas]


def _fato(nome: str, b: "_Base") -> dict:
    """{"linhas": [{coluna: valor}], "de": "banco" | "memoria", "aviso": texto discreto para a tela}. Uma vez por ciclo.
    As linhas do banco podem vir como texto (a API não garante o tipo): quem usa passa por `D._id`, `D._int`, `D._txt`."""
    def ler():
        aba = FATOS_DA_TELA[nome][0]
        q = None
        try:
            abas = _abas_dos_fatos()
            if aba in abas and "qualidade" in abas:
                q = next((l for l in _livro(LIVRO_FATOS, "qualidade") if D._txt(l.get("fato")) == nome), None)
            motivo = _defasado(nome, q) if aba in abas else "o banco ainda não tem"
        except Exception:       # noqa: BLE001 — sem saber de que versão é o fato do banco, a conta é feita na hora
            abas, motivo = {}, "não consegui conferir o fato do banco"
        if not motivo and not FORCAR_MEMORIA:
            return {"linhas": _livro(LIVRO_FATOS, aba), "de": "banco", "aviso": ""}
        try:
            return {"linhas": _montar_na_hora(nome, b), "de": "memoria",
                    "aviso": f"{aba} calculado na hora; {motivo or 'medição'}"}
        except FR.GraoDuplicado:
            # o grão quebrou no livro desta hora: nunca número contado em dobro. Se o banco tem o da carga anterior, a
            # tela mostra esse e diz; senão, a tela avisa o erro (`_calcular`)
            if aba not in abas:
                raise
            return {"linhas": _livro(LIVRO_FATOS, aba), "de": "banco",
                    "aviso": f"{aba}: o livro desta hora tem linha repetida; a tela mostra a carga das "
                             f"{_hm_brt((q or {}).get('gerado_em'))}"}
    return _ciclo(("_fato", nome), ler)


def _avisos(*nomes) -> dict:
    """{fato: aviso} dos fatos que a conta usou (vazio quando veio do banco)."""
    return {n: (_LIVROS.get(("_fato", n)) or (0, {}))[1].get("aviso", "") for n in nomes}


def _dia_do_fato(v) -> str:
    """`data_id` (AAAAMMDD, o dia de Brasília) -> "AAAA-MM-DD"."""
    i = D._id(v)
    return f"{i // 10000:04d}-{i // 100 % 100:02d}-{i % 100:02d}" if i else ""


# os sensores na ordem em que a tela sempre mostrou (IPOA, albedômetro, GHI)
SENSORES_DA_TELA = (("ipoa_sujo", "IPOA"), ("albedo_sujo", "Albedômetro"), ("ghi_sujo", "GHI"))


def _checklist_do_fato(x) -> dict | None:
    """As respostas que o FATO tem (a carga única das rondas sem OS e a avulsa), no formato do
    `ronda_checklist.ler_nota`. A ronda com OS não tem resposta no fato: vem do texto da OS no Fracttal."""
    if not D._txt(x.get("checklist_fonte")):
        return None
    sombra = D._int(x.get("sombreamento"))
    return {"sujidade": DOM.nivel(x.get("sujidade_nivel")), "vegetacao": DOM.nivel(x.get("vegetacao_nivel")),
            "vala": DOM.VALA_ROTULO.get(D._int(x.get("vala_nivel")), ""),
            "sombreamento": {1: "sim", 0: "não"}.get(sombra, ""),
            "sensores_sujos": [n for c, n in SENSORES_DA_TELA if D._int(x.get(c)) == 1]}


# ── Rondas ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _avulsas_da_tela() -> list[dict]:
    """As linhas válidas do livro da avulsa com o nome e o comentário decifrados (`ronda_avulsa.para_tela`), uma vez por
    ciclo: as rondas avulsas e as validações por foto moram no mesmo livro."""
    from . import ronda_avulsa
    return _ciclo(("_avulsas_tela",), lambda: ronda_avulsa.para_tela(_livro(ronda_avulsa.LIVRO, ronda_avulsa.ABA)))


def resposta_da_ronda(r, respostas: dict) -> dict:
    """As respostas do checklist de UMA ronda: pela OS (o texto da OS no Fracttal) ou, sem OS, as do fato (a carga única
    das rondas sem OS, a avulsa)."""
    return (respostas.get(str(r["os"])) if r.get("os") else None) or r.get("checklist") or {}


def _nome_do_tecnico(r: dict, quem: dict) -> str:
    """O nome que o livro de rondas traz: `Técnico` (o nome em claro, até o App trocar) ou `Técnico (HMAC)` (o código do
    e-mail, a partir do pacote `rondas-tecnico-hmac` do App, 08/10/2026), pela mesma tradução dos outros livros do
    App (`livros_app.nome_do_tecnico`, a mesma da fonte das regras copiadas). As DUAS colunas valem: na troca, uma
    leitura no meio do `sync-xlsx` pode pegar linha com o cabeçalho velho e linha com o novo."""
    return nome_curto(livros_app.nome_do_tecnico(r, quem))


def _rondas_ligadas(b: _Base) -> list[dict]:
    """As rondas pelo fato único de ronda (`fato_ronda`): uma linha por ronda realizada (App com e sem OS, a resposta
    da carga única, a avulsa válida). Do fato: a ronda (`ronda_id`), o dia (`data_id`, dia de Brasília do início), a
    usina (`usina_id`), a pessoa (`pessoa_id`), o tipo, a nota, os trackers, se ficou sem OS e as respostas que o fato
    tem. Do livro cru, pela chave (a ronda do App pelo `Início`, a avulsa pelo `ronda_id` dela): o texto das falhas, a
    situação da OS (o motivo), a região escrita pelo App, o nome e o comentário da avulsa. Equipe, estado, região do
    Brasil, cliente e supervisor são os do cadastro pela usina (Levi, 05/10: nunca a "Região" que o App escreve; o
    `equipe_id` do fato é o papel "registro", a equipe que o App anotou). O nome da pessoa é o "Nome padrão" da ficha
    pelo `pessoa_id`; sem ele, o que o livro traz."""
    f = _fato("ronda", b)
    cru = {D._txt(r.get("Início")): r for r in _livro(*C.ORIGEM_RONDAS)}
    avulsas = {FR.chave("avulsa", a.get("id")): a for a in _avulsas_da_tela()}
    quem = _quem()
    nomes = b.nomes({D._id(x.get("pessoa_id")) for x in f["linhas"]})
    out = []
    for x in f["linhas"]:
        origem, rid = D._txt(x.get("origem")), D._txt(x.get("ronda_id"))
        uid, pid = D._id(x.get("usina_id")), D._id(x.get("pessoa_id"))
        base = {"ronda_id": rid, "origem": origem, "data": _dia_do_fato(x.get("data_id")), "usina_id": uid,
                "pessoa_id": pid, "tipo": D._txt(x.get("tipo_ronda")), "mobilizada": uid in b.mobilizadas,
                "inicio": D._txt(x.get("inicio")) or None, "fim": D._txt(x.get("fim")) or None,
                "checklist": _checklist_do_fato(x)}
        if origem == "avulsa":
            # a ronda AVULSA, lançada à mão no Nexus (07/10/2026): sem OS por natureza (não é a pendência "sem OS no
            # Fracttal") e sem nota (a do App depende de foto e GPS)
            a = avulsas.get(rid) or {}
            if FR.eh_validacao_foto(a):
                continue        # uma carga antiga pode ter posto a validação por foto no fato: ela não é ronda
            out.append({**base, "os": None, **b.onde(uid), "regiao": "",
                        "tecnico": nomes.get(pid) or nome_curto(a.get("nome")), "nota": None, "falhas": "",
                        "trk_apontados": 0, "trk_respondidos": 0, "situacao_os": "", "sem_os": False,
                        "sem_os_cliente": False, "avulsa": True, "avulsa_id": str(a.get("id") or ""),
                        "avulsa_hmac": a.get("pessoa_hmac"),
                        "comentario": a.get("comentario") or ""})
            continue
        r = cru.get(D._txt(x.get("inicio"))) or {}
        sit = str(r.get("Situação da OS") or "")
        # a ronda sem OS por regra do cliente (a Élis, App v424, 15/12/2026) é ronda feita, não a pendência "sem OS no
        # Fracttal": pelo texto do livro também, porque o fato do banco gravado antes do domínio novo a traz vazia
        cliente = "sem_os_cliente" in (DOM.os_situacao(sit), D._txt(x.get("os_situacao")))
        out.append({**base, "os": D._txt(x.get("os")) or None, **b.onde(uid, r.get("Usina")),
                    "regiao": r.get("Região") or "", "tecnico": nomes.get(pid) or _nome_do_tecnico(r, quem),
                    "nota": D._int(x.get("nota_pts")), "falhas": str(r.get("Falhas") or "").strip(),
                    "trk_apontados": D._int(x.get("trackers_apontados_qtd")) or 0,
                    "trk_respondidos": D._int(x.get("trackers_respondidos_qtd")) or 0, "situacao_os": sit,
                    "sem_os": not cliente and (origem == "app_sem_os" or D._txt(x.get("os_situacao")) == "nao_criada"),
                    # as fotos do App valem para toda ronda SEM OS que traga a referência (a com OS tem as do Fracttal)
                    "sem_os_cliente": cliente, **({} if D._txt(x.get("os")) else _fotos_do_app(r)),
                    "tecnico_codigo": bool(D._txt(r.get("Técnico (HMAC)")))})
    return out


_REF_FOTOS = re.compile(r"^[0-9a-f]{20}$")


def _fotos_do_app(r: dict) -> dict:
    """As fotos da ronda sem OS, que ficam no App (v424, 15/12/2026): a referência opaca (20 hex, sem e-mail nem nome:
    a API do banco tem leitura aberta), o dia da coluna "Data" (a rota assinada do App pede os dois) e o rótulo de cada
    foto, na ordem. O Nexus baixa pela rota assinada (`ronda_fotos.RondaApp`); o link não sai para o navegador."""
    ref = D._txt(r.get("Referência das fotos")).lower()
    dia = str(r.get("Data") or "")[:10]
    if not _REF_FOTOS.match(ref) or not _DATA_ISO.match(dia):
        return {}
    # o índice da foto na rota é a POSIÇÃO no texto: um rótulo vazio no meio fica (como "Foto N"), nunca encolhe a lista
    txt = str(r.get("Fotos da ronda") or "").strip()
    rotulos = tuple(s.strip() or f"Foto {i + 1}" for i, s in enumerate(txt.split("|"))) if txt else ()
    return {"fotos_ref": ref, "fotos_data": dia, "fotos_rotulos": rotulos} if rotulos else {}


# ── Validação por foto (Levi, 08/10/2026) ────────────────────────────────────────────────────────────────────────
# O livro da avulsa recebe também linhas de "criticidade validada pela foto": níveis de sujidade e vegetação que um
# colega revisou a partir das fotos das rondas do App, em nome de quem validou (`origem = "validacao_foto"`). NÃO é ronda
# realizada: fora do fato_ronda, de Registros, cobertura, Quem ronda, Painel e duração. Entra só como a LEITURA de
# sujidade e vegetação da usina naquele dia (aba Sujidade e vegetação e Histórico da usina), com o selo "Validada por
# foto". Havendo ronda do App no mesmo dia na mesma usina, o valor validado é o que vale para a usina e a linha do
# técnico aparece marcada como revisada.
VALIDADA_EXPLICACAO = ("Validada por foto: níveis de sujidade e vegetação revisados a partir das fotos das rondas do "
                       "App. Não é ronda nova.")


def validacoes_por_foto(b: _Base) -> list[dict]:
    """As validações por foto que valem (sem as anuladas), com a usina do cadastro e quem validou. Lidas do livro da
    avulsa (são outro grão: não entram em fato nenhum por enquanto), com os domínios de `dominios.py`."""
    linhas = [a for a in _avulsas_da_tela() if FR.eh_validacao_foto(a)]
    nomes = b.nomes({D._id(a.get("pessoa_id")) for a in linhas})
    out = []
    for a in linhas:
        uid = D._id(a.get("usina_id"))
        dia = _dia_do_fato(a.get("data_id")) or str(a.get("data") or "")[:10]
        if not uid or not _DATA_ISO.match(dia):
            continue
        out.append({"id": str(a.get("id") or ""), "data": dia, "usina_id": uid, **b.onde(uid),
                    "mobilizada": uid in b.mobilizadas, "validada": True, "lancada_em": str(a.get("lancada_em") or ""),
                    "tecnico": nomes.get(D._id(a.get("pessoa_id"))) or nome_curto(a.get("nome")),
                    "sujidade": DOM.nivel(a.get("sujidade")), "vegetacao": DOM.nivel(a.get("vegetacao")),
                    "vala": DOM.VALA_ROTULO.get(DOM.vala(a.get("vala")), ""),
                    "sombreamento": {1: "sim", 0: "não"}.get(DOM.sim_nao(a.get("sombreamento")), ""),
                    "sensores_sujos": [n for c, n in SENSORES_DA_TELA if DOM.sensor_avulsa(a.get(c)) == 1]})
    # a mais recente do dia vence (duas validações da mesma usina no mesmo dia: vale a última lançada)
    out.sort(key=lambda v: (v["data"], v["lancada_em"]), reverse=True)
    return out


def _validacao_do_dia(validacoes) -> dict:
    """{(usina_id, dia): a validação que vale naquele dia} (a lista já vem da mais recente para a mais antiga)."""
    out = {}
    for v in validacoes:
        out.setdefault((v["usina_id"], v["data"]), v)
    return out


def _cobertura(b: _Base, rondas: list[dict], hoje) -> list[dict]:
    """Uma linha por usina MOBILIZADA: a última ronda e há quantos dias. Nunca teve ronda = 999. `cobrada` diz se a usina
    tem a ronda cobrada (`_Base.ronda_cobrada`, Levi, 11/12/2026): quem COBRA ronda (a cobertura, o sem ronda, as
    pendências) usa só as cobradas; a linha da não cobrada serve ao que não é cobrança (a sujidade e a vegetação, os
    filtros, a busca, a última ronda na Visão do responsável)."""
    ultima = {}
    for r in rondas:
        # ronda sem dia (o fato não achou o dia do início) não diz há quanto tempo foi: fica fora desta conta
        if r["usina_id"] and r["data"] and (r["usina_id"] not in ultima or r["data"] > ultima[r["usina_id"]]["data"]):
            ultima[r["usina_id"]] = r
    out = []
    for uid in b.mobilizadas:
        r = ultima.get(uid)
        dias = (hoje - datetime.fromisoformat(r["data"]).date()).days if r else 999
        out.append({"usina_id": uid, **b.onde(uid), "ultima": r["data"] if r else None, "dias": dias, "tecnico": r["tecnico"] if r else "",
                    "tipo": r["tipo"] if r else "", "falhas": r["falhas"] if r else "", "os": r["os"] if r else None,
                    "cobrada": uid in b.ronda_cobrada})
    out.sort(key=lambda x: (-x["dias"], x["usina"]))
    return out


# Os limites da ronda são os do App (LIMIARES_PADRAO do function_app.py, copiado em regras_app.py): a tela do Nexus
# chama de "Muito bom", "Atenção" e "Não está bom" exatamente o que o painel do App chamava.
def _limites() -> dict:
    from . import regras_app
    return regras_app.LIMIARES_PADRAO


def _duracao_min(r) -> int | None:
    """Do início ao fim, carimbados pelo aparelho (como o `_duracao_ronda` do App, sem a pausa, que o livro não traz).
    Fora de 0 a 8 h = relógio errado, não ronda: fica sem duração."""
    a, b = _dt(r.get("inicio")), _dt(r.get("fim"))
    if not a or not b:
        return None
    m = (b - a).total_seconds() / 60
    return int(round(m)) if 0 <= m <= 480 else None


def _veredito(r, lim) -> tuple[str, str]:
    """O `_veredito_ronda` do App, na mesma ordem, com o que o livro traz: o GPS só aparece como a falha "sem GPS"."""
    q, dur = r["nota"] or 0, r["dur_min"]
    falhas = [f for f in (x.strip() for x in r["falhas"].split(";")) if f]
    sem_gps = any("gps" in f.lower() for f in falhas)
    tt, tr = r["trk_apontados"], r["trk_respondidos"]
    curta = dur is not None and dur < lim["ronda_dur_min"]
    if curta and (sem_gps or (tt and tr == 0)) or sem_gps:
        return "critico", "Não está bom"
    if tt and tr == 0:
        return "critico", "Sem devolutiva"
    if curta:
        return "alerta", "Atenção"
    if q < lim["ronda_critico_q"]:
        return "critico", "Não está bom"
    if q >= lim["ronda_exemplar_q"] and not falhas and (not tt or tr == tt):
        return "ok", "Muito bom"
    if q < lim["ronda_atencao_q"] or falhas:
        return "alerta", "Atenção"
    return "ok", "Bom"


def motivo_sem_os(situacao) -> str:
    """O motivo de a OS da ronda não ter nascido, em português de quem lê a tela (Levi, 05/10: "não entendi essa
    observação, minha conta fracttal já está conectada"). O App cria a OS de ronda com a conta Fracttal do TÉCNICO
    (`token_fracttal_valido(email do técnico)`); a mensagem crua dele ("Conecte sua conta Fracttal") é para o técnico.
    Medido em 05/10: 114 de 771 rondas sem OS por isso, e o App desiste depois de 5 tentativas (uma por minuto), então a
    ronda antiga não ganha OS quando o técnico conecta depois."""
    s = str(situacao or "")
    if DOM.os_situacao(s) == "sem_os_cliente":
        return s        # a regra do cliente (a Élis, 15/12/2026): não é falha, o texto do App já diz
    if "Conecte sua conta Fracttal" in s:
        return "OS não criada: o técnico não tinha conectado a conta Fracttal dele no App"
    if "Sessão Fracttal expirada" in s:
        return "OS não criada: a conta Fracttal do técnico tinha desconectado no App (sessão vencida)"
    if "responsável não resolvido" in s:
        quem = s.split("para", 1)[-1].strip(" '\"") if "para" in s else ""
        return "OS não criada: o Fracttal não achou o técnico como responsável" + (f" ({quem})" if quem else "")
    return s or "OS não criada"


def _hm(iso) -> str:
    d = _dt(iso)
    return d.strftime("%H:%M") if d else ""


def _tecnicos_por_equipe(b: _Base) -> dict:
    """{equipe_id: [nome curto dos técnicos]} pelo cadastro de pessoas, com a regra de `_Base._time` (colaborador de
    campo da equipe que não está Desligado). O nome é decifrado na hora (NEXUS_CHAVE_CADASTRO); sem a chave, as listas
    vêm vazias e a tela mostra só quantos são."""
    ids = {}
    for p in b.pessoas:
        eid = D._id(p.get("equipe_id"))
        if (not eid or str(p.get("vinculo") or "").strip() != CAMPO
                or str(p.get("status") or "").strip().lower() == "desligado"
                or str(p.get("excluido") or "").strip().lower() == "sim"):
            continue
        ids.setdefault(eid, set()).add(D._id(p.get("pessoa_id")))
    nomes = b._nomes({pid for s in ids.values() for pid in s}, b.pessoas)
    return {eid: sorted({nomes[pid] for pid in pids if nomes.get(pid)}) for eid, pids in ids.items()}


def _ultima_os_por_usina(b: _Base) -> dict:
    """{usina_id: a última OS fechada pelo App na usina, de QUALQUER tipo}: número, dia, tipo e quem fez (Levi, 08/10:
    "última OS feita na usina (para conseguir rastrear a última vez que o técnico foi lá)"). Vem do fato
    `fato_fechamento` (passo 4, 08/10/2026): a usina, a OS, o tipo, a hora e a pessoa (`pessoa_id`) são os do fato; o
    nome de quem não ligou ao cadastro sai do código do App no livro cru, juntado pela chave do fato
    (`fechamento_id`). Limite: só o que passou pelo App, e o livro guarda 90 dias; OS fechada direto no Fracttal não
    aparece."""
    f = _fato("fechamento", b)
    cru = {D.chave_fechamento(a): a for a in _livro(*C.ORIGEM_FECHAMENTOS)}
    quem = _quem()
    nomes = b.nomes({D._id(x.get("pessoa_id")) for x in f["linhas"]})
    out = {}
    for x in f["linhas"]:
        uid, quando = D._id(x.get("usina_id")), _dt(x.get("registrado_em"))
        if not uid or not quando:
            continue
        if uid not in out or quando > out[uid]["quando"]:
            pid = D._id(x.get("pessoa_id"))
            nome = nomes.get(pid) or _nome(quem, (cru.get(D._txt(x.get("fechamento_id"))) or {}).get("Técnico (HMAC)"))
            out[uid] = {"os": D._txt(x.get("os")), "quando": quando, "data": quando.date().isoformat(),
                        "tipo": D._txt(x.get("tipo_os")), "tecnico": nome}
    return out


def _registro_da_cobertura(b: _Base, cobertura: list[dict], ligadas: list[dict]) -> str:
    """Completa cada usina da cobertura para a aba "Sem ronda" e o indicador "Nunca tiveram ronda" (Levi, 08/10/2026):
    - `nunca`: nenhuma ronda em TODO o registro do Nexus, não só no período. Desde o passo 4 (08/10) é o fato único de
      ronda inteiro (`ligadas`): ele já une o livro de rondas do App, as avulsas e a carga única do checklist das
      rondas sem OS (`nexus_rondas_checklist`), inclusive a ronda que já saiu da janela de 90 dias do App;
    - `tecnicos` (nomes curtos) e `n_tecnicos`: os técnicos da equipe da usina, pelo cadastro;
    - `ultima_os`: a última OS fechada pelo App na usina (`_ultima_os_por_usina`).
    Devolve desde quando vai o registro (o dia mais antigo do fato), que o indicador diz no `title`."""
    com_ronda = {r["usina_id"] for r in ligadas if r["usina_id"]}
    datas = [r["data"] for r in ligadas if _DATA_ISO.match(r["data"] or "")]
    tecnicos, ultima_os = _tecnicos_por_equipe(b), _ultima_os_por_usina(b)
    for c in cobertura:
        eid = D._id((b.por_id.get(c["usina_id"]) or {}).get("equipe_id"))
        c["nunca"] = c["usina_id"] not in com_ronda
        c["tecnicos"] = tecnicos.get(eid, [])
        c["n_tecnicos"] = (b.time.get(eid) or {}).get("tecnicos", 0)
        c["ultima_os"] = ultima_os.get(c["usina_id"])
    return min(datas, default="")


def rondas(dias: int = DIAS_COBERTURA) -> leitura.Leitura:
    """As rondas de usina mobilizada, cada uma com duração, horário de Brasília e veredito, e a cobertura das usinas.
    A conta do período (os indicadores) é `painel_rondas`, depois dos filtros da tela.
    - `todas`: as rondas FEITAS em usina mobilizada, com e sem cobrança de ronda (a ronda feita na E1 segue na lista);
    - `cobertura`: uma linha por usina com a ronda COBRADA (Levi, 11/12/2026): a base de toda cobrança (o total e as
      cobertas, o sem ronda, o nunca teve, a regra R11, a cobertura da versão do cliente);
    - `mobilizadas`: a mesma linha de TODA usina mobilizada, com `cobrada`: para o que não é cobrança (a sujidade e a
      vegetação, a zeladoria, os filtros e a busca das Rondas, o nome da usina na página dela)."""
    def calcular():
        b = _Base()
        hoje = _agora().date()
        lim = _limites()
        ligadas = _rondas_ligadas(b)
        todas = [r for r in ligadas if r["mobilizada"]]
        for r in todas:
            r["dur_min"] = _duracao_min(r)
            r["ini_hm"], r["fim_hm"] = _hm(r["inicio"]), _hm(r["fim"])
            # a avulsa não tem nota (sem foto nem GPS): veredito "—", nunca o "Não está bom" de nota zero
            r["veredito"] = ("neutro", "—") if r.get("avulsa") else _veredito(r, lim)
            # o que ficou faltando na ronda (as "rondas feitas" que saíram da Central de atenção, 05/10)
            faltas = [f.strip() for f in r["falhas"].split(";") if f.strip() and f.strip().lower() != LONGA_PENDENTE]
            r["pendencia"] = "sem_os" if r["sem_os"] else ("incompleta" if faltas else "")
            r["pend_obs"] = "; ".join(([motivo_sem_os(r["situacao_os"])] if r["sem_os"] else []) + faltas)
        todas.sort(key=lambda r: (r["data"], r["fim"] or ""), reverse=True)
        mobilizadas = _cobertura(b, todas, hoje)
        desde = _registro_da_cobertura(b, mobilizadas, ligadas)
        return {"todas": todas, "cobertura": [c for c in mobilizadas if c["cobrada"]], "mobilizadas": mobilizadas,
                "sem_mobilizacao": b.sem_mobilizacao,
                "hoje": hoje.isoformat(), "registro_desde": desde,
                "validacoes": [v for v in validacoes_por_foto(b) if v["mobilizada"]],
                "fatos": _avisos("ronda", "fechamento"), "aviso_tecnico": _aviso_tecnico(ligadas),
                **_estrutura(b)}
    return _ler(("visao_rondas",), calcular)


def _estrutura(b: _Base) -> dict:
    """O que toda tela do Campo leva da estrutura de O&M de 10/2026: as regiões (para o filtro "Nordeste 02 · vaga" e os
    cartões) e se ela já está no banco (sem a aba `regioes_campo`, a tela avisa e tudo fica em "Sem região de campo")."""
    return {"regioes": b.regioes(), "estrutura_publicada": b.estrutura_publicada}


def _aviso_tecnico(ligadas) -> str:
    """O App passa a mandar o técnico das rondas como código (`Técnico (HMAC)`, pacote de 08/10/2026). Sem a chave
    NEXUS_PESSOA_HMAC neste Nexus o código não vira nome: a tela não quebra e diz o que falta."""
    sem_nome = sum(1 for r in ligadas if r.get("tecnico_codigo") and not r["tecnico"])
    if not sem_nome or current_app.config.get("NEXUS_PESSOA_HMAC"):
        return ""
    return (f"O App manda o técnico das rondas como código (HMAC) e este Nexus não tem a chave NEXUS_PESSOA_HMAC: "
            f"{sem_nome} ronda{'s' if sem_nome != 1 else ''} sem o nome do técnico.")


def _quem_ronda(r) -> tuple:
    """Quem fez a ronda, para agrupar (Quem ronda): o `pessoa_id` do fato; sem ele, o nome que o livro trouxe. Até
    08/10/2026 o grupo era o nome escrito: a mesma pessoa com duas grafias virava duas linhas (79 grafias para 54
    pessoas nos 90 dias medidos em 08/10)."""
    return ("p", r["pessoa_id"]) if r.get("pessoa_id") else ("n", r["tecnico"] or "—")


def _pendente(c) -> bool:
    """A usina pede ronda: a mesma regra da Central de atenção (sem ronda há 7 dias ou mais, nunca, ou a ronda longa
    pendente pela última ronda)."""
    return c["dias"] >= DIAS_SEM_RONDA_ALERTA or LONGA_PENDENTE in str(c.get("falhas") or "").lower()


def _resumo_rondas(rondas, lim) -> dict:
    notas = [r["nota"] for r in rondas if r["nota"] is not None]
    durs = [r["dur_min"] for r in rondas if r["dur_min"] is not None]
    return {"rondas": len(rondas), "longas": sum(1 for r in rondas if r["tipo"] == "longa"),
            "usinas_rondadas": len({r["usina_id"] or r["usina"] for r in rondas}),
            "nota": round(statistics.mean(notas)) if notas else None,
            "dur_media": round(statistics.mean(durs)) if durs else None,
            "dur_mediana": round(statistics.median(durs)) if durs else None,
            "curtas": sum(1 for d in durs if d < lim["ronda_dur_min"]),
            "ultima": max((r["data"] for r in rondas), default="")}


def _por_cluster(periodo, cobertura, lim) -> list[dict]:
    """Quem ronda por cluster (Levi, 05/10: "seria melhor por cluster, aí nesse cluster clicando apareceria as mesmas
    informações porém por pessoa do cluster e também tem que ter um contador de usinas pendentes de ronda"). O cluster é
    o do cadastro (registro mestre), pela usina. Pendentes do cluster = usinas de ronda cobrada dele que pedem ronda (a regra
    da Central). Pendentes da pessoa = as da equipe em que ela mais ronda (a equipe da usina, do cadastro), e QUAIS são
    (Levi, 08/10: "quando aparece o técnico tem tipo 'pendentes de ronda = 5' clicando na linha tem que aparecer quais
    são essas 5"). Cobertura do cluster = usinas dele com ronda no período ÷ usinas dele, a mesma conta do indicador
    "Cobertura de usinas" e do Painel (para o cartão do cluster bater com o resto da tela)."""
    com_ronda = {r["usina_id"] for r in periodo if r["usina_id"]}
    pend_eq, usinas_cl, pend_cl, equipes_cl, lista_eq, lista_cl, cobertas_cl = {}, {}, {}, {}, {}, {}, {}
    for c in cobertura:                     # a cobertura já vem da mais atrasada para a menos
        cl, eq = c.get("cluster") or SEM_CLUSTER, c.get("equipe") or SEM_EQUIPE
        usinas_cl[cl] = usinas_cl.get(cl, 0) + 1
        cobertas_cl[cl] = cobertas_cl.get(cl, 0) + (c["usina_id"] in com_ronda)
        equipes_cl.setdefault(cl, set()).add(eq)
        if _pendente(c):
            pend_cl[cl] = pend_cl.get(cl, 0) + 1
            pend_eq[eq] = pend_eq.get(eq, 0) + 1
            lista_eq.setdefault(eq, []).append(_item_pendente(c))
            lista_cl.setdefault(cl, []).append(_item_pendente(c))
    rondas_cl = {}
    for r in periodo:
        rondas_cl.setdefault(r.get("cluster") or SEM_CLUSTER, []).append(r)
    out = []
    for cl in sorted(set(usinas_cl) | set(rondas_cl)):
        rs = rondas_cl.get(cl, [])
        pessoas = {}
        for r in rs:
            pessoas.setdefault(_quem_ronda(r), []).append(r)
        lista = []
        for prs in pessoas.values():
            eqs = {}
            for r in prs:
                eqs[r["equipe"] or SEM_EQUIPE] = eqs.get(r["equipe"] or SEM_EQUIPE, 0) + 1
            equipe = max(eqs, key=eqs.get)
            lista.append({"tecnico": prs[0]["tecnico"] or "—", "equipe": equipe, "pendentes": pend_eq.get(equipe, 0),
                          "pendentes_usinas": lista_eq.get(equipe, []), **_resumo_rondas(prs, lim)})
        n = usinas_cl.get(cl, 0)
        out.append({"cluster": cl, "usinas": n, "pendentes": pend_cl.get(cl, 0), "pendentes_usinas": lista_cl.get(cl, []),
                    "cobertas": cobertas_cl.get(cl, 0),
                    "cobertura_pct": round(100 * cobertas_cl.get(cl, 0) / n) if n else None,
                    "equipes": sorted(equipes_cl.get(cl, set())), "tecnicos": len(pessoas),
                    "pessoas": sorted(lista, key=lambda q: (-q["rondas"], q["tecnico"])), **_resumo_rondas(rs, lim)})
    return sorted(out, key=lambda c: (-c["pendentes"], -c["rondas"], c["cluster"]))


def _item_pendente(c) -> dict:
    """Uma usina que pede ronda, com o porquê escrito como a Central de atenção escreve (`atencao`): o status
    (`PENDENTE`) e a observação."""
    longa = LONGA_PENDENTE in str(c.get("falhas") or "").lower()
    if c["dias"] >= 999:
        tipo, obs = "nunca", "Nenhuma ronda pelo App desde que a usina foi mobilizada"
    elif c["dias"] >= DIAS_SEM_RONDA_ALERTA:
        tipo, obs = "sem_ronda", f"Última ronda em {_dm(c.get('ultima'))}" + (
            "; a ronda longa também está pendente" if longa else "")
    else:
        tipo, obs = "longa_pendente", f"O App pede a ronda longa (última ronda em {_dm(c.get('ultima'))})"
    rot, cor = PENDENTE[tipo]
    return {"usina": c["usina"], "usina_id": c["usina_id"], "equipe": c.get("equipe") or "", "dias": c["dias"],
            "ultima": c.get("ultima"), "tipo": tipo, "longa": longa, "status": rot, "cor": cor, "obs": obs}


# ── Painel: quem está melhor (Levi, 08/10/2026: "acho que deve inserir uma visão a mais, dashboards que mostre de
# fato, regiões com melhores indicadores, melhores coberturas, quais equipes tem melhor qualidade e cobertura, qual
# cliente, qual supervisor!") ────────────────────────────────────────────────────────────────────────────────────
# "Região de campo" e "Gestor de contrato" no lugar de "Supervisor" (estrutura de O&M de 10/2026): o supervisor de
# antes era, na prática, o gestor de contrato; quem lidera a equipe no campo é o Supervisor de Campo da região
DIMENSOES = (("regiao_br", "Região do Brasil"), ("equipe", "Equipe"), ("cliente", "Cliente"),
             ("regiao_campo", "Região de campo"), ("gestor", "Gestor de contrato"))
# grupo com 1 ou 2 usinas mobilizadas: uma usina a mais ou a menos com ronda muda a cobertura em 50 pontos ou mais
BASE_PEQUENA = 3


def comparativos(periodo, cobertura, lim=None) -> dict:
    """Os mesmos números do painel, agrupados por região do Brasil (pela UF), equipe, cliente, região de campo e gestor
    de contrato, todos do cadastro, pela usina (a região de campo pela equipe dela). Na região de campo, `sub` diz quem é
    o Supervisor de Campo (ou que a vaga está aberta). Cobertura = usinas de ronda cobrada do grupo com ronda no período ÷ essas usinas (a conta do
    indicador "Cobertura de usinas"); qualidade = a nota média das rondas do grupo; duração média = a média de fim −
    início; pendentes = a regra da Central. Índice das rondas = 60% qualidade + 40% cobertura: a fórmula do ranking por
    região do painel do App, só com as rondas (o App soma também as tarefas, como o Ranking das equipes da Visão do
    responsável; o nome mudou em 18/10/2026 para os dois números não se confundirem); grupo sem uma das duas não ganha
    índice, para não ganhar 100 pela outra metade. Melhor índice primeiro. `base_pequena` marca o grupo com menos de
    `BASE_PEQUENA` usinas (o número dele oscila muito)."""
    lim = lim or _limites()
    com_ronda = {r["usina_id"] for r in periodo if r["usina_id"]}
    out = {}
    for chave, _rot in DIMENSOES:
        g = {}
        for c in cobertura:
            a = g.setdefault(c.get(chave) or "—", {"nome": c.get(chave) or "—", "usinas": 0, "cobertas": 0,
                                                    "pendentes": 0, "rs": [],
                                                    "sub": (f"Supervisor de Campo: {c.get('supervisor_campo')}"
                                                            if chave == "regiao_campo" and c.get("supervisor_campo")
                                                            else "")})
            a["usinas"] += 1
            a["cobertas"] += c["usina_id"] in com_ronda
            a["pendentes"] += _pendente(c)
        for r in periodo:
            if (r.get(chave) or "—") in g:
                g[r.get(chave) or "—"]["rs"].append(r)
        lista = []
        for a in g.values():
            a.update(_resumo_rondas(a.pop("rs"), lim))
            a["cobertura_pct"] = round(100 * a["cobertas"] / a["usinas"]) if a["usinas"] else None
            a["indice"] = (round(PESO_QUALIDADE * a["nota"] + PESO_COBERTURA * a["cobertura_pct"])
                           if a["nota"] is not None and a["cobertura_pct"] is not None else None)
            a["base_pequena"] = a["usinas"] < BASE_PEQUENA
            lista.append(a)
        lista.sort(key=lambda a: (a["indice"] is None, -(a["indice"] or 0), -(a["cobertura_pct"] or 0), a["nome"]))
        out[chave] = lista
    return out


# ── Sujidade e vegetação: o que está mais crítico ─────────────────────────────────────────────────────────────────
# Levi, 08/10/2026: "quero que não fique ordenado pela data e sim pelo o que está mais crítico, um balanço entre
# vegetação, sujidade, vala e sensores. Terá um status com atenção por exemplo (vegetação 4 = vegetação alta, vegetação
# 5 = vegetação muito alta, alta sujidade, vala obstruída e etc.)". Os pesos (a soma é a nota de criticidade):
# - sujidade e vegetação: nível 5 vale 5, nível 4 vale 3, nível 3 vale 1 (acima de 3 já pede ação no App; o 3 só
#   desempata), 1 e 2 valem 0;
# - vala obstruída (ou "suja", a palavra da ronda avulsa) vale 4; parcial, 2;
# - cada sensor sujo (IPOA, albedômetro, GHI) vale 2: sensor sujo falseia a irradiação e o PR da usina inteira.
# Assim vegetação 5 + vala obstruída (9) passa à frente de sujidade 5 sozinha (5), e uma usina com tudo no nível 4
# (3 + 3 = 6) passa à frente de uma vala só obstruída (4). O sombreamento entra no Status, mas não pesa: em 804 rondas
# lidas (07/10) só uma tinha a resposta, e era texto livre.
PESO_NIVEL = {5: 5, 4: 3, 3: 1}
PESO_VALA = {"obstruida": 4, "suja": 4, "parcial": 2}
PESO_SENSOR = 2
_SEM_SOMBRA = {"", "nao", "sem", "nenhum", "nenhuma", "ausente", "nao se aplica", "sem sombreamento", "nao ha", "ok",
               "limpo", "none"}


def criticidade(x) -> tuple[int, list[tuple[str, str]]]:
    """(nota de criticidade, [(o que chama atenção, cor)]) de uma leitura de sujidade e vegetação, o mais grave
    primeiro. Cor: "critico" (nível 5, vala obstruída), "alerta" (nível 4, vala parcial, sensor sujo), "info"
    (sombreamento apontado). Sem nada: lista vazia (a tela diz "Sem alerta")."""
    pontos, itens = 0, []
    for campo, nome in (("vegetacao", "Vegetação"), ("sujidade", "Sujidade")):
        n = x.get(campo)
        pontos += PESO_NIVEL.get(n, 0)
        if n == 5:
            itens.append((f"{nome} muito alta", "critico"))
        elif n == 4:
            itens.append((f"{nome} alta", "alerta"))
    vala = _norm_txt(x.get("vala"))
    pontos += PESO_VALA.get(vala, 0)
    if PESO_VALA.get(vala) == 4:
        itens.append(("Vala obstruída", "critico"))
    elif vala == "parcial":
        itens.append(("Vala parcial", "alerta"))
    sensores = list(x.get("sensores_sujos") or [])
    if sensores:
        pontos += PESO_SENSOR * len(sensores)
        itens.append(("Sensor sujo (" + ", ".join(sensores) + ")", "alerta"))
    if _norm_txt(x.get("sombreamento")) not in _SEM_SOMBRA:
        itens.append(("Sombreamento", "info"))
    ordem = {"critico": 0, "alerta": 1, "info": 2}
    itens.sort(key=lambda i: ordem[i[1]])
    return pontos, itens


def historico_usina(todas, respostas: dict, usina_id, validacoes=()) -> list[dict]:
    """O histórico de rondas de uma usina (Levi, 05/10: "quando clicarmos no nome da usina já aparece o histórico de
    rondas com data e sujidade e vegetação"): todas as rondas do livro (90 dias), a mais recente primeiro, com as
    respostas do checklist lidas da OS no Fracttal (`ronda_checklist`; só das OS que o Nexus leu: as em verificação e
    as aprovadas dos últimos 45 dias).
    Validação por foto (Levi, 08/10/2026): entra como uma linha própria (`validada`, a leitura da usina naquele dia,
    em nome de quem validou), que não é ronda; a ronda do App do MESMO dia ganha `revisada` (os níveis dela foram
    revisados: o que vale para a usina é a linha validada)."""
    do_dia = {dia: v for (uid, dia), v in _validacao_do_dia(validacoes).items() if uid == usina_id}
    out = []
    for r in todas:
        if r["usina_id"] != usina_id:
            continue
        resp = resposta_da_ronda(r, respostas)
        v = do_dia.get(r["data"])
        out.append({**r, "sujidade": resp.get("sujidade"), "vegetacao": resp.get("vegetacao"), "vala": resp.get("vala") or "",
                    "sombreamento": resp.get("sombreamento") or "", "sensores_sujos": resp.get("sensores_sujos") or [],
                    "lida": bool(resp), "revisada": ({"por": v["tecnico"], "sujidade": v["sujidade"],
                                                      "vegetacao": v["vegetacao"]} if v else None)})
    for dia, v in do_dia.items():
        revisa = [x for x in out if x["data"] == dia and x.get("revisada")]
        out.append({**v, "tipo": "", "dur_min": None, "nota": None, "veredito": ("neutro", "—"), "falhas": "",
                    "pendencia": "", "pend_obs": "", "os": None, "sem_os": False, "avulsa": False, "lida": True,
                    "ini_hm": "", "fim_hm": "", "fim": None, "revisa": [{"tecnico": x["tecnico"], "os": x["os"]}
                                                                       for x in revisa]})
    # a validação fica em cima das rondas do dia dela: é o valor que vale para a usina
    return sorted(out, key=lambda r: (r["data"], "~" if r.get("validada") else (r["fim"] or "")), reverse=True)


def painel_rondas(todas, cobertura, dias: int, hoje_iso: str) -> dict:
    """Os indicadores do período, sobre as listas já filtradas pela tela (região, supervisor):
    - cobertura = usinas com a ronda cobrada (`rondas()["cobertura"]`: a E1 fora, Levi, 11/12/2026) com ronda no período
      ÷ essas usinas, e a mesma conta no período anterior de mesmo tamanho (a seta);
    - qualidade abaixo do limite = nota abaixo de 85 (o "atenção" do App);
    - abaixo de 10 min = checklist não percorrido (o tempo mínimo do App);
    - usina mais atrasada = a de ronda cobrada há mais tempo sem ronda."""
    lim = _limites()
    hoje = datetime.fromisoformat(hoje_iso).date()
    piso = (hoje - timedelta(days=dias - 1)).isoformat()
    piso_ant = (hoje - timedelta(days=2 * dias - 1)).isoformat()
    periodo = [r for r in todas if r["data"] >= piso]
    anterior = [r for r in todas if piso_ant <= r["data"] < piso]
    usinas = {c["usina_id"] for c in cobertura}
    cobertas = {r["usina_id"] for r in periodo} & usinas
    cobertas_ant = {r["usina_id"] for r in anterior} & usinas
    pct = lambda n: round(100 * n / len(usinas)) if usinas else None
    notas = [r["nota"] for r in periodo if r["nota"] is not None]
    durs = [r["dur_min"] for r in periodo if r["dur_min"] is not None]
    atrasada = cobertura[0] if cobertura else None
    quem = {}
    for r in periodo:
        q = quem.setdefault(_quem_ronda(r), {"tecnico": r["tecnico"] or "—", "rondas": 0, "usinas": set(), "notas": [],
                                                  "durs": [], "curtas": 0, "longas": 0, "ultima": "", "equipe": r["equipe"]})
        q["rondas"] += 1
        q["usinas"].add(r["usina"])
        q["notas"] += [r["nota"]] if r["nota"] is not None else []
        q["durs"] += [r["dur_min"]] if r["dur_min"] is not None else []
        q["curtas"] += r["dur_min"] is not None and r["dur_min"] < lim["ronda_dur_min"]
        q["longas"] += r["tipo"] == "longa"
        q["ultima"] = max(q["ultima"], r["data"])
    for q in quem.values():
        q["usinas"] = len(q["usinas"])
        q["nota"] = round(statistics.mean(q["notas"])) if q["notas"] else None
        q["dur_mediana"] = round(statistics.median(q["durs"])) if q["durs"] else None
        del q["notas"], q["durs"]
    return {"clusters": _por_cluster(periodo, cobertura, lim),
        "periodo": periodo, "trackers": [r for r in periodo if r["trk_apontados"]], "hoje": hoje_iso,
        "quem": sorted(quem.values(), key=lambda q: (-q["rondas"], q["tecnico"])),
        "kpi": {"rondas": len(periodo), "hoje": sum(1 for r in periodo if r["data"] == hoje_iso),
                "usinas": len(usinas), "cobertas": len(cobertas), "cobertura_pct": pct(len(cobertas)),
                "cobertura_ant_pct": pct(len(cobertas_ant)),
                "qualidade": round(statistics.mean(notas)) if notas else None,
                "abaixo_limite": sum(1 for n in notas if n < lim["ronda_atencao_q"]), "limite": lim["ronda_atencao_q"],
                "dur_media": round(statistics.mean(durs)) if durs else None,
                "dur_mediana": round(statistics.median(durs)) if durs else None,
                "curtas": sum(1 for d in durs if d < lim["ronda_dur_min"]), "dur_min": lim["ronda_dur_min"],
                # nunca teve ronda em TODO o registro do Nexus, não só no período (Levi, 08/10: "em KPIs coloque mais
                # um, quantas usinas nunca tiveram ronda"); `rondas` marca `nunca` com o livro, as avulsas e a carga
                "atrasada": atrasada, "nunca": sum(1 for c in cobertura if c.get("nunca", c["dias"] >= 999)),
                "sem_ronda_alerta": sum(1 for c in cobertura if c["dias"] >= DIAS_SEM_RONDA_ALERTA),
                "sem_os": sum(1 for r in periodo if r["sem_os"])}}


def sujidade_vegetacao(todas, cobertura, respostas: dict, dias: int, hoje_iso: str, validacoes=()) -> dict:
    """Sujidade dos módulos e altura da vegetação por usina (Levi, 05/10: "é importante!"): a última leitura de cada
    usina mobilizada no período e a anterior a ela (a seta), pelas respostas da ronda que o App escreve na OS do
    Fracttal (`ronda_checklist`). Nível de 1 a 5; acima de 3 pede ação (o `alerta_acima` do App). Junto: vala de
    drenagem, sombreamento, dejeto de pássaro e os sensores (IPOA, albedômetro, GHI) que a ronda achou sujos.
    Validação por foto (Levi, 08/10/2026): é a leitura da usina naquele dia (`validada`, em nome de quem validou) e,
    havendo ronda no mesmo dia, vale no lugar dela (a ronda do dia não é leitura da usina: foi revisada). Não conta nas
    rondas lidas (não é ronda)."""
    hoje = datetime.fromisoformat(hoje_iso).date()
    piso = (hoje - timedelta(days=dias - 1)).isoformat()
    usinas = {c["usina_id"]: c for c in cobertura}
    do_dia = {k: v for k, v in _validacao_do_dia(validacoes).items() if k[0] in usinas}
    leituras = {}
    com_os = lidas = 0
    revisadas = {}
    for r in sorted(todas, key=lambda r: (r["data"], r["fim"] or ""), reverse=True):
        if r["usina_id"] not in usinas or not (r["os"] or r.get("checklist")):
            continue
        com_os += r["data"] >= piso
        resp = resposta_da_ronda(r, respostas)
        if not resp or (resp.get("sujidade") is None and resp.get("vegetacao") is None):
            continue
        lidas += r["data"] >= piso
        if (r["usina_id"], r["data"]) in do_dia:     # revisada pela foto: a validação do dia é a leitura da usina
            revisadas.setdefault((r["usina_id"], r["data"]), []).append(r)
            continue
        leituras.setdefault(r["usina_id"], []).append((r, resp))
    for (uid, dia), v in do_dia.items():
        leituras.setdefault(uid, []).append(({**v, "os": next((x["os"] for x in revisadas.get((uid, dia), []) if x["os"]), None),
                                              "fim": None, "tipo": "", "revisa": [{"tecnico": x["tecnico"], "os": x["os"]}
                                                                                for x in revisadas.get((uid, dia), [])]}, v))
    for lst in leituras.values():
        lst.sort(key=lambda par: (par[0]["data"], "~" if par[0].get("validada") else (par[0]["fim"] or "")), reverse=True)
    linhas = []
    for uid, lst in leituras.items():
        r, resp = lst[0]
        if r["data"] < piso:
            continue
        ant = lst[1][1] if len(lst) > 1 else {}
        c = usinas[uid]
        linhas.append({"usina": c["usina"], "usina_id": uid, "equipe": c["equipe"], "uf": c["uf"], "regiao_br": c["regiao_br"],
                       "regiao_campo": c.get("regiao_campo"), "gestor": c.get("gestor"), "data": r["data"],
                       "tecnico": r["tecnico"], "os": r["os"],
                       "tipo": r["tipo"], "sujidade": resp.get("sujidade"), "sujidade_ant": ant.get("sujidade"),
                       "vegetacao": resp.get("vegetacao"), "vegetacao_ant": ant.get("vegetacao"),
                       "vala": resp.get("vala") or "", "sombreamento": resp.get("sombreamento") or "",
                       "dejeto": resp.get("dejeto") or "", "sensores_sujos": resp.get("sensores_sujos") or [],
                       "avulsa": bool(r.get("avulsa")), "validada": bool(r.get("validada")),
                       "revisa": r.get("revisa") or []})
    for x in linhas:
        x["pontos"], x["status"] = criticidade(x)
        x["vala_peso"] = PESO_VALA.get(_norm_txt(x["vala"]), 0)      # a cor e a ordem da coluna Vala, sem acento
    alto = lambda n: n is not None and n > 3
    # o mais crítico primeiro (Levi, 08/10: "não fique ordenado pela data"); empate: o maior nível, depois a mais
    # recente, depois o nome
    linhas.sort(key=lambda x: x["usina"])
    linhas.sort(key=lambda x: x["data"], reverse=True)          # ordenação estável: o critério principal fica por último
    linhas.sort(key=lambda x: (-x["pontos"], -max(x["sujidade"] or 0, x["vegetacao"] or 0)))
    dist = lambda k: {n: sum(1 for x in linhas if x[k] == n) for n in range(1, 6)}
    media = lambda k: round(statistics.mean([x[k] for x in linhas if x[k] is not None]), 1) if any(x[k] is not None for x in linhas) else None
    return {"linhas": linhas,
            "resumo": {"usinas": len(usinas), "com_leitura": len(linhas), "sem_leitura": len(usinas) - len(linhas),
                       "sujidade_alta": sum(1 for x in linhas if alto(x["sujidade"])),
                       "vegetacao_alta": sum(1 for x in linhas if alto(x["vegetacao"])),
                       "sensores": sum(1 for x in linhas if x["sensores_sujos"]),
                       "vala": sum(1 for x in linhas if x["vala"] and _norm_txt(x["vala"]) not in ("limpa", "ok", "nao se aplica")),
                       "sujidade_media": media("sujidade"), "vegetacao_media": media("vegetacao"),
                       "dist_sujidade": dist("sujidade"), "dist_vegetacao": dist("vegetacao"),
                       "rondas_com_os": com_os, "rondas_lidas": lidas}}


def _norm_txt(s) -> str:
    import unicodedata
    return " ".join(unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().split())


# ── Permissões de trabalho ───────────────────────────────────────────────────────────────────────────────────────
_UF_NO_FIM = re.compile(r"^[A-Z]{2}$")


def nome_da_usina_crua(texto) -> str:
    """O nome da usina sem o cliente e o estado, quando o cadastro não a tem: "Thopen · Thopen - Pharmas - PR" e
    "Thopen - Pharmas - PR" viram "Pharmas" (Levi, 23/11/2026: "Tá vindo com o nome do cliente e o estado também. Sem
    sentido nenhum, tem que vir só o nome da usina mesmo"). Texto fora do padrão "Cliente - Usina - UF" fica como está."""
    s = str(texto or "").strip()
    if " · " in s:
        s = s.split(" · ")[-1].strip()
    partes = [p.strip() for p in s.split(" - ")]
    if len(partes) >= 3 and _UF_NO_FIM.match(partes[-1]):
        return " - ".join(partes[1:-1])
    return s


def _usina_pela_os() -> dict:
    """{número da OS: (usina_id ou None, o local do Fracttal)} pelo `nexus_os · fato_tarefa_os`: a usina da PT que o
    livro do App não liga. Caso de 23/11/2026: o App escreveu "Transformador 1" (o equipamento) no campo Usina de uma
    PT da Iramaia II e deixou vazio o de uma PT de Cedro 1; a OS das duas no Fracttal diz a usina. Sem o livro, {}."""
    out = {}
    try:
        for t in _livro("nexus_os", "fato_tarefa_os"):
            os_ = D._txt(t.get("os"))
            if not os_:
                continue
            uid, site = D._id(t.get("usina_id")), D._txt(t.get("site_fracttal"))
            if os_ not in out or (uid and not out[os_][0]):
                out[os_] = (uid, site)
    except Exception:       # noqa: BLE001 — sem o fato das tarefas, a PT fica com o que o App escreveu
        return {}
    return out


def pts() -> leitura.Leitura:
    """Todas as PT, pelo fato conformado (`fato_pt`, passo 4 de 08/10/2026): 1 linha = 1 PT × ativo (o App decide por
    linha), a mesma contagem de antes (linha do livro). Do fato: a PT, a usina (`usina_id`), a situação (o domínio de
    `dominios.py`), as datas, a espera, o solicitante e o decisor (`*_pessoa_id`, `*_hmac`), as respostas NÃO e a
    forçada. Do livro cru, pela chave do fato (`pt_linha_id` = Número + Código do ativo): tarefa, ativo, papel, motivo,
    efeito, o que falta, as atividades e o 1º aviso. A idade de quem espera é a de AGORA (o `parada` do fato é a foto da
    hora da carga; o limite é o mesmo, `dominios.PT_PARADA_MIN`). A PT NÃO passa pelo filtro de usina mobilizada: PT
    esperando decisão sempre aparece (esconder deixaria o técnico parado no campo)."""
    def calcular():
        b = _Base()
        quem = _quem()
        agora = _agora()
        f = _fato("pt", b)
        cru = {FR.chave(D._txt(r.get("Número")), D._txt(r.get("Código do ativo"))): r for r in _livro(*C.ORIGEM_PT)}
        nomes = b.nomes({D._id(x.get(c)) for x in f["linhas"] for c in ("solicitante_pessoa_id", "decisor_pessoa_id")})
        # a PT que o App não ligou a uma usina do cadastro ganha a usina da OS dela no Fracttal (23/11/2026)
        pela_os = _usina_pela_os() if any(not D._id(x.get("usina_id")) for x in f["linhas"]) else {}
        out = []
        for x in f["linhas"]:
            r = cru.get(D._txt(x.get("pt_linha_id"))) or {}
            criada, decidida = _dt(x.get("criada_em")), _dt(x.get("decidida_em"))
            # situação fora do domínio (o App escreveu uma nova): o fato fica vazio; a tela mostra a palavra do App
            sit = D._txt(x.get("situacao")) or str(r.get("Situação") or "").strip() or "aguardando"
            uid = D._id(x.get("usina_id"))
            uid_os, site_os = pela_os.get(D._txt(x.get("os")), (None, "")) if not uid else (None, "")
            uid = uid or uid_os
            out.append({"numero": D._txt(x.get("pt")), "os": D._txt(x.get("os")) or None, "tarefa": r.get("Tarefa") or "",
                        "usina_id": uid, **b.onde(uid, nome_da_usina_crua(site_os or r.get("Usina"))),
                        "ativo": r.get("Ativo") or "",
                        "codigo": D._txt(x.get("codigo_ativo")),
                        "solicitante": nomes.get(D._id(x.get("solicitante_pessoa_id")))
                        or _nome(quem, x.get("solicitante_hmac")), "situacao": sit,
                        # o código de quem pediu, o MESMO que o App compara: quem pediu a PT não a decide
                        # (`decisao_pt.pode_decidir`; revisão adversarial de 11/10/2026)
                        "solicitante_hmac": D._txt(x.get("solicitante_hmac")).lower(),
                        "solicitante_pessoa_id": D._id(x.get("solicitante_pessoa_id")),
                        # o que o App fez com a decisão do Nexus (v257): "aplicada", "recusada" ou vazio, a hora da
                        # decisão a que respondeu e o porquê da recusa (`decisao_pt.recusada_pelo_app`)
                        "nexus_app": D._txt(r.get("Decisão do Nexus")).lower(), "nexus_app_em": D._txt(r.get("Decisão do Nexus em")),
                        "nexus_recusa": D._txt(r.get("Motivo da recusa")),
                        "criada": criada, "decidida": decidida,
                        "decidida_por": nomes.get(D._id(x.get("decisor_pessoa_id"))) or _nome(quem, x.get("decisor_hmac")),
                        "papel": r.get("Papel de quem decidiu") or "", "motivo": r.get("Motivo") or "",
                        "efeito": r.get("Efeito") or "",
                        "respostas_nao": D._int(x.get("respostas_nao_qtd")) or 0, "faltam": r.get("Faltam") or "",
                        "atividades": [a.strip() for a in str(r.get("Atividades") or "").split(";") if a.strip()],
                        # os títulos dos itens marcados NÃO (coluna no fim do livro, pedida ao App em 30/10/2026 para o
                        # card de assinar); sem ela, o card mostra só a contagem (`respostas_nao`)
                        "itens_nao": [a.strip() for a in str(r.get("Itens NÃO") or "").split(";") if a.strip()],
                        "forcada": D._int(x.get("forcada")) == 1, "aviso_em": _dt(r.get("1º aviso em")),
                        "aviso_motivo": r.get("1º aviso: motivo") or "",
                        "espera_min": D._int(x.get("espera_min")),
                        "idade_min": int((agora - criada).total_seconds() // 60) if criada and sit == "aguardando" else None})
        # a APR do dia (App v246, para todos desde a v256) não é de uma tarefa: as tarefas e os equipamentos vêm das
        # tarefas da OS no Fracttal (Levi, 11/10/2026: "aparece como 'APR do dia'? sendo que está ligado a atividade de
        # um ativo no fractal")
        _completar_apr_dia(out)
        for p in out:
            p["parada"] = (p["idade_min"] or 0) > PT_PARADA_MIN
        aguardando = sorted((p for p in out if p["situacao"] == "aguardando"), key=lambda p: p["criada"] or agora)
        historico = sorted((p for p in out if p["situacao"] != "aguardando"), key=lambda p: p["criada"] or agora,
                           reverse=True)
        esperas = [p["espera_min"] for p in historico if p["espera_min"] is not None]
        situacoes = {}
        for p in out:
            situacoes[p["situacao"]] = situacoes.get(p["situacao"], 0) + 1
        return {"aguardando": aguardando, "historico": historico, "situacoes": situacoes, "times": b.times(),
                "fatos": _avisos("pt"), **_estrutura(b),
                "resumo": {"aguardando": len(aguardando),
                           "mais_antiga_min": aguardando[0]["idade_min"] if aguardando else None,
                           "paradas": sum(1 for p in aguardando if p["parada"]),
                           "espera_mediana_min": round(statistics.median(esperas)) if esperas else None,
                           "com_nao": sum(1 for p in out if p["respostas_nao"])}}
    return _ler(("visao_pt",), calcular)


_APR_DIA_INDICE: dict = {}


def _completar_apr_dia(pts) -> None:
    """As tarefas da OS nas PT da APR do dia (`apr_dia`), pelo gestao_pcm.json que a Gestão PCM já lê (cópia de 5 min,
    conferida pelo ETag). Sem PT da APR do dia, não lê nada; sem o arquivo (fora do ar, ou nos testes sem a fonte), a
    linha fica como o App mandou. O índice por OS fica guardado pela versão do arquivo."""
    if not any(apr_dia.dia_da_apr(p.get("tarefa")) for p in pts):
        return
    try:
        from ..pcm import fonte as pcm_fonte
        # sem esperar o GitHub (16/11/2026: logo depois de uma publicação, o Comando › Usinas ficou 37 s preso baixando
        # este arquivo de 14,9 MB): sem cópia ainda, a PT fica como o App mandou e a próxima conta (até 5 min) completa
        lg = pcm_fonte.ler_gestao_sem_esperar(current_app.config)
    except Exception:       # noqa: BLE001 — sem as tarefas do Fracttal, a PT fica como o App mandou
        return
    if lg is None or lg.dados is None:
        return
    versao = lg.dados.get("dataHash") or lg.dados.get("geradoEm") or id(lg.dados)
    if _APR_DIA_INDICE.get("versao") != versao:
        _APR_DIA_INDICE.clear()
        _APR_DIA_INDICE.update(versao=versao, por_os=apr_dia.indice(lg.dados.get("tarefas")))
    apr_dia.completar(pts, _APR_DIA_INDICE["por_os"])


def pts_por_equipe(pts, times=None) -> list[dict]:
    """Um cartão por equipe com as PT dela (Levi, 05/10: "a divisão por equipe mostrando o que está pendente"): a região
    de campo e o Supervisor de Campo dela, quantos técnicos, quantas esperam, quantas paradas e a lista, da mais antiga
    para a mais nova. A equipe com mais PT parada vem primeiro."""
    eq = {}
    for p in pts:
        nome = p.get("equipe") or SEM_EQUIPE
        tm = (times or {}).get(nome) or {}
        c = eq.setdefault(nome, {"equipe": nome, "regiao_campo": p.get("regiao_campo") or tm.get("regiao_campo") or SEM_REGIAO,
                                 "supervisor_campo": p.get("supervisor_campo") or tm.get("supervisor_campo") or "",
                                 "tecnicos": tm.get("tecnicos", 0), "cargos": tm.get("cargos", {}), "regioes": set(),
                                 "pts": [], "parada": 0})
        c["pts"].append(p)
        c["parada"] += bool(p.get("parada"))
        c["regioes"].update([p["regiao_br"]] if p.get("regiao_br") else [])
    for c in eq.values():
        c["regioes"] = sorted(c["regioes"])
    return sorted(eq.values(), key=lambda c: (-c["parada"], -len(c["pts"]), c["equipe"]))


def pt_linhas(numero) -> list[dict]:
    """As linhas de uma PT pelo número, do livro do App (a cópia de 5 min): uma por ativo, porque o App decide POR LINHA
    (a PT de 3 ativos tem 3 linhas, cada uma com a sua situação; auditoria de 08/10/2026, GR-4). As que esperam vêm
    primeiro, da mais antiga."""
    d = pts().dados
    n = str(numero or "").strip()
    return [p for p in (d.get("aguardando") or []) + (d.get("historico") or []) if p["numero"] == n]


def pt(numero, codigo=None) -> dict | None:
    """Uma PT pelo número, do livro do App (a cópia de 5 min). Com `codigo` (o código do ativo da linha; "" = a linha
    sem ativo, como a da APR do dia), aquela linha; sem ele, a 1ª (a que espera há mais tempo)."""
    linhas = pt_linhas(numero)
    if codigo is not None:
        return next((p for p in linhas if (p.get("codigo") or "") == str(codigo).strip()), None)
    return linhas[0] if linhas else None


# ── Zeladoria ────────────────────────────────────────────────────────────────────────────────────────────────────
def zeladoria() -> leitura.Leitura:
    def calcular():
        quem = _quem()
        hoje = _agora().date().isoformat()
        servicos = {}
        for r in _livro("zeladoria_app_campo"):
            os_ = str(r.get("OS") or "")
            s = servicos.setdefault(os_, {"os": os_, "usina": r.get("Usina") or "", "servico": r.get("Serviço") or "",
                                          "prestador": r.get("Prestador") or "", "etapas": [], "fechada": False,
                                          "motivo": ""})
            s["etapas"].append({"data": str(r.get("Data") or "")[:10], "etapa": r.get("Etapa") or "",
                                "quem": _nome(quem, r.get("Registrado por (HMAC)")), "fotos": _int(r.get("Fotos")) or 0,
                                "nao": _int(r.get("Respostas NÃO")) or 0, "assinada": _sim(r.get("Assinada"))})
            s["fechada"] = s["fechada"] or _sim(r.get("OS fechada"))
            s["motivo"] = s["motivo"] or (r.get("Motivo do fechamento") or "")
        lista = []
        for s in servicos.values():
            s["etapas"].sort(key=lambda e: e["data"])
            feitas = {str(e["etapa"]).lower() for e in s["etapas"]}
            s["ultima"] = s["etapas"][-1]["data"] if s["etapas"] else None
            s["diaria_hoje"] = any(e["data"] == hoje and "diar" in str(e["etapa"]).lower() for e in s["etapas"])
            s["epi"] = any("epi" in f for f in feitas)
            s["com_nao"] = sum(e["nao"] for e in s["etapas"])
            lista.append(s)
        lista.sort(key=lambda s: (s["fechada"], s["ultima"] or ""))
        abertas = [s for s in lista if not s["fechada"]]
        return {"servicos": lista, "resumo": {"servicos": len(lista), "abertos": len(abertas),
                                              "sem_diaria_hoje": sum(1 for s in abertas if not s["diaria_hoje"]),
                                              "sem_epi": sum(1 for s in abertas if not s["epi"])}}
    return _ler(("visao_zeladoria",), calcular)


# (o Ranking de 06/10, a comparação por região e equipe, saiu em 08/10/2026 com a tela dele, Levi: "ordens de serviço e
# imagens da ronda e ranking são redundantes"; a régua 60/40 vive nos comparativos do Painel das Rondas)


# ── Ranking de pontos (13/10/2026) ────────────────────────────────────────────────────────────────────────────────
# Levi: "Quero que traga o ranking de pontos dos técnicos para o Nexus. Cria uma seção de Ranking de Pontos no App de
# Campo!". É o placar do CICLO do App (`_ciclo_v2` no function_app.py: a régua de 01/09/2026 revista em 30/09; o App
# Setting `PLACAR_V2` diz se é ela que os técnicos veem): as melhores tarefas com o peso do tipo, a anulação pelas notas
# abaixo do piso, as rondas num balde com teto, os bônus das semanas encerradas e os mínimos (quem não alcança fica FORA
# DO CICLO, não em último). Quem calcula é o App; o Nexus mostra o que ele publica no livro `ranking_app_campo` (o mês
# corrente e o anterior, de hora em hora aos :25), sem recalcular: recalcular já deu errado (a nota do coletor batia com a
# do painel do App em 14% das tarefas, 05/10). A pessoa vem como HMAC do e-mail; o nome sai do cadastro do App, na hora,
# e o código sem dono fica sem nome (nunca o código na tela). Não é o Ranking que saiu em 08/10 (comparação por região).
LIVRO_RANKING = "ranking_app_campo"
_MES_RANKING = re.compile(r"^\d{4}-\d{2}$")
# o ciclo do dia 20 ao 19 (App v362, Levi 19/11/2026): o "Mês" segue AAAA-MM e é o NOME do ciclo (o mês em que ele
# termina: 2026-11 = 20/10 a 19/11); as datas vêm no fim do livro, em "Início do ciclo" e "Fim do ciclo". Até 2026-10 o
# ciclo era o mês do calendário. O livro de antes da v362 não tem as colunas: a tela segue pelo mês
_DIA_RANKING = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# a régua de cada mês vem nas colunas do próprio livro (o App a lê dos App Settings PLACAR_*): a tela explica com os números
# que valem, e não com os de quando ela foi escrita
_REGUA_RANKING = (("piso", "Piso da nota"), ("teto", "Teto de tarefas"), ("anula_max", "Anulação máxima"),
                  ("ronda_teto", "Teto das rondas (pts)"), ("min_tarefas", "Mínimo de tarefas"),
                  ("min_cumprimento", "Mínimo de cumprimento (%)"), ("bonus_prog", "Bônus programação (%)"),
                  ("bonus_prev", "Bônus preventivas (%)"))


def _pessoa_do_ranking(r: dict, nome: str, email: str = "") -> dict:
    def n(col):
        return _int(r.get(col)) or 0
    # o código da pessoa fica só no servidor: é por ele que a linha acha as tarefas dela (`ranking_tarefas`)
    return {"posicao": _int(r.get("Posição")), "tecnico": nome, "email": email,
            "regiao": str(r.get("Região") or "").strip(),
            "hmac": str(r.get("Técnico (HMAC)") or "").strip(),
            "total": n("Total (pts)"), "tarefas_pts": n("Tarefas (pts)"), "rondas_pts": n("Rondas (pts)"),
            "bonus": n("Bônus (pts)"), "bonus_prog": n("Bônus programação (pts)"),
            "bonus_prev": n("Bônus preventivas (pts)"),
            # o inventário do almoxarifado (App v368, 22/11/2026): já está no "Total (pts)"; o livro de antes não tem a
            # coluna (vem 0)
            "inventario_pts": n("Inventário (pts)"),
            "tarefas": n("Tarefas registradas"), "os": n("OS distintas"),
            "contadas": n("Tarefas contadas"), "acima_do_teto": n("Acima do teto"), "abaixo_do_piso": n("Abaixo do piso"),
            "anuladas": n("Anuladas"), "devolvidas": n("Devolvidas"), "nota_media": _int(r.get("Nota média")),
            "rondas": n("Rondas"), "rondas_no_teto": _sim(r.get("Rondas no teto")), "programado": n("Programado"),
            "concluido": n("Concluído"), "cumprimento": _int(r.get("Cumprimento (%)")),
            "pontualidade": _int(r.get("Pontualidade (%)")), "sequencia": n("Sequência (dias)"), "sem_gps": n("Sem GPS"),
            "motivo": str(r.get("Motivo fora do ciclo") or "").strip()}


def ranking_pontos() -> leitura.Leitura:
    """{"meses": [{"mes", "inicio", "fim", "classificacao", "fora", "calculado_em", "regua", "vale"}], "sem_nome"}, o
    ciclo mais novo primeiro. `inicio`/`fim` = as datas do ciclo que o App publica (AAAA-MM-DD; "" no livro de antes da
    v362). `classificacao` na ordem do App (a posição dele); `fora` = fora do ciclo, pelos pontos."""
    def calcular():
        quem = _quem()
        meses, sem_nome = {}, 0
        for r in _livro(LIVRO_RANKING):
            mes = str(r.get("Mês") or "").strip()[:7]
            if not _MES_RANKING.match(mes):
                continue
            m = meses.setdefault(mes, {"mes": mes, "inicio": "", "fim": "", "classificacao": [], "fora": [],
                                       "calculado_em": "", "vale": "", "regua": {}})
            for k, col in (("inicio", "Início do ciclo"), ("fim", "Fim do ciclo")):
                dia = str(r.get(col) or "").strip()[:10]
                if not m[k] and _DIA_RANKING.match(dia):
                    m[k] = dia
            nome = _nome(quem, r.get("Técnico (HMAC)"))
            sem_nome += 0 if nome else 1
            (m["classificacao"] if _sim(r.get("No ciclo")) else m["fora"]).append(
                _pessoa_do_ranking(r, nome, _email(quem, r.get("Técnico (HMAC)"))))
            m["calculado_em"] = max(m["calculado_em"], str(r.get("Calculado em") or "").strip())
            m["vale"] = m["vale"] or str(r.get("Régua") or "").strip().lower()
            for k, col in _REGUA_RANKING:
                if k not in m["regua"] and _int(r.get(col)) is not None:
                    m["regua"][k] = _int(r.get(col))
        for m in meses.values():
            m["classificacao"].sort(key=lambda p: (p["posicao"] or 10 ** 6, -p["total"], p["tecnico"]))
            m["fora"].sort(key=lambda p: (-p["total"], p["tecnico"]))
        return {"meses": [meses[k] for k in sorted(meses, reverse=True)], "sem_nome": sem_nome}
    return _ler(("visao_ranking_pontos",), calcular)


LIVRO_TAREFAS_RANKING, ABA_TAREFAS_RANKING = "ranking_tarefas_app_campo", "Tarefas"
SITUACOES_RANKING = ("devolvida", "abaixo do piso", "anulada")      # a ordem da lista: o que cobrar primeiro


def ranking_tarefas() -> leitura.Leitura:
    """As tarefas de cada técnico que não pontuaram cheio no mês, com a OS, a nota, os pontos e o motivo (Levi,
    18/10/2026: "Quando tiver OSs devolvidas ou anuladas quero que dê para clicar na linha e mostre qual foi a OS e o
    motivo!"). Quem lista é o App, no livro `ranking_tarefas_app_campo` (a sessão do App, 18/10/2026: o extrato dele não
    vai ao banco e a anulação depende da ordem por pontos; pelo banco não fecha: em outubro, 17 devolvidas nos
    fechamentos contra 43 no placar). O Nexus só mostra. {"publicado", "por": {(mês, código da pessoa): [tarefa]}}."""
    def calcular():
        linhas = _livro(LIVRO_TAREFAS_RANKING, ABA_TAREFAS_RANKING)
        por = {}
        for r in linhas:
            mes, hmac = str(r.get("Mês") or "").strip()[:7], str(r.get("Técnico (HMAC)") or "").strip()
            if not _MES_RANKING.match(mes) or not hmac:
                continue
            por.setdefault((mes, hmac), []).append({
                "os": str(r.get("OS") or "").strip(), "tarefa": str(r.get("Tarefa") or "").strip(),
                "situacao": str(r.get("Situação") or "").strip().lower(), "nota": _int(r.get("Nota")),
                "pontos": _int(r.get("Pontos")), "motivo": str(r.get("Motivo") or "").strip(),
                "registrado_em": str(r.get("Registrado em") or "").strip()})
        ordem = {s: i for i, s in enumerate(SITUACOES_RANKING)}
        for lista in por.values():
            lista.sort(key=lambda t: (ordem.get(t["situacao"], len(ordem)), t["registrado_em"], t["os"]))
        return {"publicado": bool(linhas), "por": por}
    return _ler(("visao_ranking_tarefas",), calcular)


# ── Equipe e supervisor das usinas do Fracttal ───────────────────────────────────────────────────────────────────
FRACTTAL_C1 = "Fracttal · Classificação 1"


def usinas_do_fracttal() -> leitura.Leitura:
    """Para filtrar o que vem do Fracttal por equipe, região de campo ou gestor de contrato e saber quem aprova cada OS
    (Levi, 05/10: "As usinas do Fracttal são ligadas com as usinas do antigo BD_Operações de forma que dê para fazer essas
    ligações, certo?" Sim: pelo de-para "Fracttal · Classificação 1" do cadastro, o mesmo do Ligador). {"equipes",
    "regioes", "gestores": {nome: [nome no Fracttal]}, "por_nome": {nome do Fracttal normalizado: a usina do cadastro, a
    equipe, a região de campo, o supervisor de campo, o gestor e o `aprovador`}, "sem_de_para", "regioes_info",
    "estrutura_publicada"}."""
    def calcular():
        b = _Base()
        nomes = {}
        for d in _livro("cadastro_nexus", "de_para"):
            uid = D._id(d.get("usina_id"))
            if uid and str(d.get("sistema") or "").strip() == FRACTTAL_C1 and str(d.get("chave_externa") or "").strip():
                nomes.setdefault(uid, set()).add(str(d["chave_externa"]).strip())
        from . import regras_app
        equipes, regioes, gestores, por_nome = {}, {}, {}, {}
        for uid in b.por_id:
            o = b.onde(uid)
            for n in nomes.get(uid, ()):
                equipes.setdefault(o["equipe"], set()).add(n)
                regioes.setdefault(o["regiao_campo"], set()).add(n)
                gestores.setdefault(o["gestor"], set()).add(n)
                # o nome do Fracttal (normalizado como a cópia do App normaliza) -> a usina do cadastro; o id vai junto
                # para o filtro de usina da Aprovação de OS (15/11/2026: o prontuário abre ?usina=<usina_id>)
                por_nome[regras_app._norm(n)] = {**{k: o[k] for k in ("usina", "equipe", "regiao_campo", "supervisor_campo",
                                                                      "coordenador_campo", "gestor", "uf", "regiao_br",
                                                                      "responsavel", "cliente")}, "usina_id": uid}
        return {"equipes": {k: sorted(v) for k, v in equipes.items() if k},
                "regioes": {k: sorted(v) for k, v in regioes.items() if k},
                "gestores": {k: sorted(v) for k, v in gestores.items() if k}, "por_nome": por_nome,
                "sem_de_para": sorted(str(u.get("nome") or "") for uid, u in b.mobilizadas.items() if uid not in nomes),
                "regioes_info": b.regioes(), "estrutura_publicada": b.estrutura_publicada}
    return _ler(("visao_usinas_fracttal",), calcular)


# ── Central de atenção ───────────────────────────────────────────────────────────────────────────────────────────
# Três visões (Levi, 05/10/2026): "separar Rondas feitas (histórico de rondas) e rondas pendentes, dando bastante
# atenção nas pendentes" e "separe o que é ronda e o que é Permissão de Trabalho".
PENDENTE = {"nunca": ("Nunca teve ronda", "critico"), "sem_ronda": ("Sem ronda", "critico"),
            "longa_pendente": ("Ronda longa pendente", "alerta")}
FEITA = {"sem_os": ("Sem OS no Fracttal", "alerta"), "incompleta": ("Evidência incompleta", "info"),
         "ok": ("Sem pendência", "ok")}
PT_STATUS = {"parada": ("Parada há mais de 2 h", "critico"), "aguardando": ("Aguardando", "alerta")}
LONGA_PENDENTE = "ronda longa pendente"
# os papéis da estrutura de O&M de 10/2026 que cada linha da Central leva (os filtros e os cartões leem daqui)
_PAPEIS = ("regiao_campo", "supervisor_campo", "coordenador_campo", "gestor", "responsavel")


def _dm(iso) -> str:
    s = str(iso or "")
    return f"{s[8:10]}/{s[5:7]}" if len(s) >= 10 else ""


def atencao(dias: int = 14) -> leitura.Leitura:
    """O que pede ação no campo, em três visões. Só usina MOBILIZADA (a PT é a exceção, ver `pts`).
    - Rondas pendentes: uma linha por usina que pede ronda: sem ronda há 7 dias ou mais (ou nunca) ou com a ronda longa
      pendente pela última ronda dela (o App repete o aviso em toda ronda curta: uma linha só por usina).
    - Rondas feitas: o histórico do período, com o que ficou faltando: OS que o Fracttal não criou, evidência
      incompleta (foto, registro de ação, checklist).
    - Permissões de trabalho: as PT esperando o De acordo, da mais antiga para a mais nova.
    Nota baixa de fechamento NÃO entra: é a fila da Aprovação de OS.
    Rondas pendentes e `usinas` (o total dos cartões, o % feitas e o kanban) são só as usinas de ronda COBRADA (Levi,
    11/12/2026: a E1 sai da conta); `usinas_sem_cobranca` leva a última ronda das outras, sem régua, para a Visão do
    responsável mostrar sem cobrar. As rondas feitas seguem todas."""
    def calcular():
        b = _Base()
        hoje = _agora().date()
        piso = (hoje - timedelta(days=dias - 1)).isoformat()
        rond = [r for r in _rondas_ligadas(b) if r["mobilizada"]]
        linhas = _cobertura(b, rond, hoje)
        cob = [c for c in linhas if c["cobrada"]]
        pendentes = []
        for c in cob:
            longa = LONGA_PENDENTE in c["falhas"].lower()
            if c["dias"] >= 999:
                tipo, obs = "nunca", "Nenhuma ronda pelo App desde que a usina foi mobilizada"
            elif c["dias"] >= DIAS_SEM_RONDA_ALERTA:
                tipo, obs = "sem_ronda", f"Última ronda em {_dm(c['ultima'])}" + (
                    "; a ronda longa também está pendente" if longa else "")
            elif longa:
                tipo, obs = "longa_pendente", f"O App pede a ronda longa (última ronda em {_dm(c['ultima'])})"
            else:
                continue
            pendentes.append({"tipo": tipo, "usina": c["usina"], "usina_id": c["usina_id"], "uf": c["uf"],
                              "cidade": c["cidade"], "equipe": c["equipe"], "regiao_br": c["regiao_br"],
                              "cliente": c.get("cliente") or "",
                              **{k: c[k] for k in _PAPEIS}, "dias": c["dias"], "ultima": c["ultima"],
                              "tecnico": c["tecnico"], "obs": obs})
        # a última ronda e quem a fez vão junto: o kanban do responsável mostra também as usinas em dia
        # e a OS dela: a Visão do responsável abre o card da ronda pela OS (18/10/2026)
        # a equipe da usina pode ser mais de uma (o kanban do responsável, 19/10/2026): na conta guardada da Central, que
        # se renova em segundo plano, e não no clique (as atribuições do PCM levam ~2 s na 1ª leitura)
        eqs = equipes_das_usinas([c["usina_id"] for c in linhas], b)

        def da_usina(c):
            return {**{k: c[k] for k in ("usina", "usina_id", "equipe", "uf", "regiao_br", "cidade", "dias", "ultima",
                                         "tecnico", "os", "cobrada") + _PAPEIS}, "cliente": c.get("cliente") or "",
                    "equipes": eqs.get(c["usina_id"]) or ([c["equipe"]] if c.get("equipe") else [])}
        usinas = [da_usina(c) for c in cob]
        sem_cobranca = [da_usina(c) for c in linhas if not c["cobrada"]]
        feitas = []
        for r in sorted((r for r in rond if r["data"] >= piso), key=lambda r: (r["data"], r["fim"] or ""), reverse=True):
            faltas = [f.strip() for f in r["falhas"].split(";") if f.strip() and f.strip().lower() != LONGA_PENDENTE]
            status = "sem_os" if r["sem_os"] else ("incompleta" if faltas else "ok")
            obs = "; ".join(([motivo_sem_os(r["situacao_os"])] if r["sem_os"] else []) + faltas)
            feitas.append({"data": r["data"], "status": status, "usina": r["usina"], "uf": r["uf"], "cidade": r["cidade"],
                           "equipe": r["equipe"], "regiao_br": r["regiao_br"], **{k: r[k] for k in _PAPEIS},
                           "obs": obs, "feito_por": r["tecnico"], "os": None if r["sem_os"] else r["os"],
                           "nota": r["nota"], "tipo": r["tipo"]})
        p = pts()
        if p.erro:
            raise SemBanco(p.erro)
        return {"pendentes": pendentes, "feitas": feitas, "pts": p.dados.get("aguardando") or [], "usinas": usinas,
                "usinas_sem_cobranca": sem_cobranca, "times": b.times(), "sem_mobilizacao": b.sem_mobilizacao,
                "fatos": {**_avisos("ronda"), **(p.dados.get("fatos") or {})}, **_estrutura(b)}
    return _ler(("visao_atencao", dias), calcular)


def por_equipe(usinas, pendentes, feitas, pts, times=None) -> list[dict]:
    """Um cartão por equipe (Levi, 05/10: "agrupamento por cards das equipes, usinas pendentes de ronda e % de rondas
    feitas da equipe"). Feitas = usinas mobilizadas da equipe que NÃO estão pendentes (ronda nos últimos 7 dias e sem a
    longa pendente); % feitas = feitas ÷ usinas. Junto: as rondas do período, as PT esperando e, do cadastro, quantos
    técnicos a equipe tem e quem é o supervisor. As listas chegam já filtradas pela tela (região, supervisor, busca),
    então o cartão conta o mesmo que a tabela."""
    eq = {}

    def card(nome):
        return eq.setdefault(nome or SEM_EQUIPE, {"equipe": nome or SEM_EQUIPE, "regioes": set(), "ufs": set(),
                                                  "usinas": 0, "pendentes": 0, "nunca": 0, "sem_ronda": 0,
                                                  "longa_pendente": 0, "rondas": 0, "ok": 0, "sem_os": 0,
                                                  "incompleta": 0, "pts": 0, "parada": 0})
    for u in usinas:
        c = card(u["equipe"])
        c["usinas"] += 1
        c["ufs"].update([u["uf"]] if u["uf"] else [])
        c["regioes"].update([u["regiao_br"]] if u["regiao_br"] else [])
    for x in pendentes:
        c = card(x["equipe"])
        c["pendentes"] += 1
        c[x["tipo"]] += 1
    for x in feitas:
        c = card(x["equipe"])
        c["rondas"] += 1
        c[x["status"]] += 1
    for x in pts:
        c = card(x.get("equipe"))
        c["pts"] += 1
        c["parada"] += bool(x.get("parada"))
        c["ufs"].update([x["uf"]] if x.get("uf") else [])
        c["regioes"].update([x["regiao_br"]] if x.get("regiao_br") else [])
    for c in eq.values():
        tm = (times or {}).get(c["equipe"]) or {}
        c["tecnicos"], c["ativos"], c["cargos"] = tm.get("tecnicos", 0), tm.get("ativos", 0), tm.get("cargos", {})
        # a região de campo da equipe e quem a lidera (estrutura de O&M de 10/2026); equipe fora dela: "Sem região"
        c["regiao_campo"] = tm.get("regiao_campo") or SEM_REGIAO
        c["supervisor_campo"], c["codigo"] = tm.get("supervisor_campo") or "", tm.get("codigo") or ""
        c["feitas"] = max(0, c["usinas"] - c["pendentes"])
        c["pct_feitas"] = round(100 * c["feitas"] / c["usinas"]) if c["usinas"] else None
        c["regioes"], c["ufs"] = sorted(c["regioes"]), sorted(c["ufs"])
    return list(eq.values())


# Somados por região de campo (estrutura de O&M de 10/2026; antes, "por supervisor", Levi, 08/10/2026: "além de por
# equipe e tabela, adicione mais um botão (por supervisor). Faça o mesmo na tela permissões de trabalho"). Só os
# números que se somam; o % e as feitas são refeitos sobre a soma.
_SOMA = ("usinas", "pendentes", "nunca", "sem_ronda", "longa_pendente", "rondas", "ok", "sem_os", "incompleta", "pts",
         "parada", "tecnicos", "ativos")


def _fechar_soma(s) -> dict:
    s["equipes"] = sorted(s["equipes"])
    s["n_equipes"] = len(s["equipes"])
    s["feitas"] = max(0, s["usinas"] - s["pendentes"])
    s["pct_feitas"] = round(100 * s["feitas"] / s["usinas"]) if s["usinas"] else None
    s["regioes"], s["ufs"] = sorted(s["regioes"]), sorted(s["ufs"])
    return s


def por_regiao(cartoes, regioes=()) -> list[dict]:
    """Um cartão por região de campo, somando os cartões de equipe dela (`por_equipe`, já filtrados pela tela): usinas
    pendentes, % feitas, o detalhe por status, PT esperando e paradas, técnicos e equipes; e, da estrutura, o Supervisor
    de Campo e o Coordenador ("vaga" quando não há ninguém) e a base. A região é a da equipe; equipe
    de fora da estrutura vai para o cartão próprio `SEM_REGIAO`. `regioes` = `_Base.regioes()`."""
    info = {r["nome"]: r for r in regioes or ()}
    g = {}
    for c in cartoes:
        nome = c.get("regiao_campo") or SEM_REGIAO
        r = info.get(nome) or {}
        s = g.setdefault(nome, {"regiao": nome, "supervisor_campo": r.get("supervisor", ""),
                                "coordenador_campo": r.get("coordenador", ""), "base": r.get("base", ""),
                                "ordem": r.get("ordem", 10 ** 6),
                                "equipes": [], "regioes": set(), "ufs": set(), **dict.fromkeys(_SOMA, 0)})
        s["equipes"].append(f"{c['codigo']} {c['equipe']}" if c.get("codigo") else c["equipe"])
        for k in _SOMA:
            s[k] += c.get(k) or 0
        s["regioes"].update(c.get("regioes") or [])
        s["ufs"].update(c.get("ufs") or [])
    return [_fechar_soma(s) for s in g.values()]


def por_gestor(usinas, pendentes, pts, times=None) -> list[dict]:
    """Um cartão por Gestor de contrato (Supervisor PM), pelas USINAS dele (o gestor é da usina, não da equipe: uma
    equipe atende usinas de gestores diferentes): usinas, pendentes de ronda por status, % feitas, PT esperando e
    paradas; as equipes das usinas e os técnicos delas (cada equipe uma vez). Usina sem gestor no cadastro vai para o
    cartão próprio `SEM_GESTOR`. As listas chegam já filtradas pela tela."""
    g = {}

    def card(nome):
        return g.setdefault(nome or SEM_GESTOR, {"gestor": nome or SEM_GESTOR, "equipes": [], "regioes": set(),
                                                 "ufs": set(), **dict.fromkeys(_SOMA, 0)})
    for u in usinas:
        s = card(u.get("gestor"))
        s["usinas"] += 1
        if u.get("equipe") and u["equipe"] not in s["equipes"]:
            s["equipes"].append(u["equipe"])
        s["ufs"].update([u["uf"]] if u.get("uf") else [])
        s["regioes"].update([u["regiao_br"]] if u.get("regiao_br") else [])
    for x in pendentes:
        s = card(x.get("gestor"))
        s["pendentes"] += 1
        s[x["tipo"]] += 1
    for x in pts:
        s = card(x.get("gestor"))
        s["pts"] += 1
        s["parada"] += bool(x.get("parada"))
        if x.get("equipe") and x["equipe"] not in s["equipes"]:
            s["equipes"].append(x["equipe"])
    for s in g.values():
        tm = [(times or {}).get(e) or {} for e in s["equipes"]]
        s["tecnicos"], s["ativos"] = sum(t.get("tecnicos", 0) for t in tm), sum(t.get("ativos", 0) for t in tm)
    return [_fechar_soma(s) for s in g.values()]


def por_responsavel(usinas, pendentes) -> list[dict]:
    """Um cartão por Responsável O&M (Levi, 12/10/2026: "tem que mostrar usinas desse responsável que nunca tiveram
    ronda, rondas pendentes e feitas!"), pelas USINAS dele (o responsável é da usina, como o gestor): usinas, pendentes
    por status, feitas (= usinas dele que não estão pendentes, a regra dos cartões de equipe) e o %; as equipes das
    usinas. Usina sem responsável no cadastro vai para o cartão próprio `SEM_RESPONSAVEL`. As listas chegam já filtradas
    pela tela."""
    g = {}

    def card(nome):
        return g.setdefault(nome or SEM_RESPONSAVEL, {"responsavel": nome or SEM_RESPONSAVEL, "equipes": [],
                                                      "regioes": set(), "ufs": set(), **dict.fromkeys(_SOMA, 0)})
    for u in usinas:
        s = card(u.get("responsavel"))
        s["usinas"] += 1
        if u.get("equipe") and u["equipe"] not in s["equipes"]:
            s["equipes"].append(u["equipe"])
        s["ufs"].update([u["uf"]] if u.get("uf") else [])
        s["regioes"].update([u["regiao_br"]] if u.get("regiao_br") else [])
    for x in pendentes:
        s = card(x.get("responsavel"))
        s["pendentes"] += 1
        s[x["tipo"]] += 1
    return [_fechar_soma(s) for s in g.values()]


# As três colunas do kanban do responsável (Levi, 12/10/2026: "Ao clicar aparecerá um kanban com essas três colunas!"):
# o status sai da ronda, não se arrasta.
COLUNAS_KANBAN = (("nunca", "Nunca teve ronda", "critico"), ("pendente", "Ronda pendente", "alerta"),
                  ("feita", "Ronda feita", "ok"))


def kanban(usinas, pendentes) -> dict:
    """{"nunca", "pendente", "feita"}: as usinas (já filtradas pela tela, no caso pelo responsável) em três colunas.
    Nunca = mobilizada e nenhuma ronda pelo App; pendente = sem ronda há 7 dias ou mais, ou com a ronda longa pendente
    (`tipo` e `obs` da pendência); feita = as outras, com a última ronda e quem a fez. Ordem: a mais urgente em cima
    (pendente pelos dias sem ronda; feita pela ronda mais recente; nunca pelo nome)."""
    pend = {(x.get("usina_id"), x["usina"]): x for x in pendentes}
    out = {"nunca": [], "pendente": [], "feita": []}
    for u in usinas:
        x = pend.get((u.get("usina_id"), u["usina"]))
        if x and x["tipo"] == "nunca":
            out["nunca"].append(dict(u, tipo="nunca", obs=x.get("obs", "")))
        elif x:
            out["pendente"].append(dict(u, tipo=x["tipo"], obs=x.get("obs", "")))
        else:
            out["feita"].append(dict(u, tipo="feita", obs=""))
    out["nunca"].sort(key=lambda u: u["usina"])
    out["pendente"].sort(key=lambda u: (-(u.get("dias") or 0), u["usina"]))
    out["feita"].sort(key=lambda u: (u.get("dias") or 0, u["usina"]))
    return out



def pt_por_responsavel(pts) -> list[dict]:
    """Um cartão por Responsável UFV (o Responsável O&M da ficha da usina) com as PT esperando o De acordo nas usinas dele
    (Levi, 19/10/2026: "Em permissão de trabalho deixe por responsável, tire por equipe"): quantas, quantas paradas há
    mais de 2 h, as usinas e as equipes. A PT sem usina ligada ao cadastro vai ao "Sem responsável O&M". A ordem é a dos
    cartões de PT: mais paradas, mais PT, o nome; o "Sem" por último."""
    g: dict[str, dict] = {}
    for p in pts:
        r = p.get("responsavel") or SEM_RESPONSAVEL
        c = g.setdefault(r, {"responsavel": r, "pts": 0, "parada": 0, "usinas": set(), "equipes": set()})
        c["pts"] += 1
        c["parada"] += bool(p.get("parada"))
        c["usinas"].add(p.get("usina") or "")
        if p.get("equipe"):
            c["equipes"].add(p["equipe"])
    out = [{**c, "usinas": len(c["usinas"] - {""}), "equipes": sorted(c["equipes"])} for c in g.values()]
    out.sort(key=lambda c: (c["responsavel"] == SEM_RESPONSAVEL, -c["parada"], -c["pts"], c["responsavel"]))
    return out


def equipes_das_usinas(uids, b: "_Base | None" = None) -> dict:
    """{usina_id: [equipes]}: a equipe do cadastro da usina e as dos técnicos que a tela Técnicos por usina do PCM põe
    nela hoje (`pcm.atribuicoes`, as que valem) (Levi, 19/10/2026, no kanban do responsável: "tem que aparecer também a
    equipe da usina, pode ser uma ou mais"). Medido em 19/10/2026: 125 das 131 usinas da Central com técnico e nenhuma
    com técnico de outra equipe; a lista vale quando houver. Sem as atribuições, só a do cadastro."""
    b = b or _Base()
    out = {uid: {b.equipe_da_usina(uid)} - {""} for uid in uids}
    try:
        from ..pcm import atribuicoes as A
        est = A.ler(current_app.config)
        if not (est.get("erro") and not est.get("velha")):
            eq = {D._id(p.get("pessoa_id")): b.nome_equipe.get(D._id(p.get("equipe_id")), "") for p in b.pessoas}
            for (uid, pid, _papel), x in A.atuais(est, int(_agora().strftime("%Y%m%d"))).items():
                if uid in out and x.get("status") == "vale" and eq.get(pid):
                    out[uid].add(eq[pid])
    except Exception:       # noqa: BLE001 — sem as atribuições do PCM: a equipe do cadastro basta
        pass
    return {uid: sorted(e) for uid, e in out.items()}

def limpar():
    _CACHE.clear()
    _LIVROS.clear()
    _MARCAS.clear()
    _CALCULOS.clear()
    _USADO.clear()
    _EM_CALCULO.clear()
    _VENCIDAS.clear()
    _avisar_esquecimento()
