"""Aprovação de OS do Nexus: a fila de verificação do painel do App (Levi aprovou a proposta em 04/10/2026).

Quem calcula é a cópia das regras do App (regras_app.py): o mesmo `_fila_supervisao` da rota gestao/supervisao/fila,
com os mesmos grupos ("Evidência completa", "Precisa do seu olho", "Fechadas fora do App") e os mesmos números. A fila
crua vem do Fracttal (OS em revisão), lida pelo Nexus só com GET (fracttal.py); a nota do registro é a do livro que o
App grava no banco (fonte_pg.py). Aprovar uma OS é o Concluir do card do OS Creator, que a OS abre na tela (desde
18/10/2026; o portão do Aprovar do Nexus saiu no mesmo dia); aprovar em lote e devolver seguem no App.

**A tela nunca espera o Fracttal** (Levi, 05/10/2026: "Quando clico no botão 'Aprovação de OS' fica carregando
infinito"). Medido no log: a fila tem 55 páginas (5.495 tarefas), lida uma página por vez leva 1 min ou mais, e à
noite o Fracttal recusava (429) de 4 a 26 páginas; a leitura incompleta não ficava guardada e cada visita recomeçava
do zero. Agora a fila é relida EM SEGUNDO PLANO, uma leitura por vez, quando a última tem mais de 10 min; a tela mostra
a última fila boa e quando ela foi lida. Depois de uma recusa, 5 min sem tentar (a cota é da empresa inteira).

**Sem rajada e sem reler a cada deploy** (13/10/2026, com o deploy automático: cada push reinicia o servidor). A
releitura saía em 6 de uma vez (no teto de 4 por segundo do `fracttal.py`: as ~60 páginas em ~15 s, acima dos 200 por
minuto da empresa, e o App e o OS Creator recebiam o 429), ao subir e a cada 10 min com alguém em Rondas ou Aprovação.
Agora sai em 2 de uma vez, com 1 min de pausa depois de uma recusa (`paciente`), e a última fila boa fica em disco
(`dados/campo/fila_aprovacao.json.gz`): o reinício a põe na memória na hora e só relê se ela tem mais de 10 min.
"""
import contextlib
import contextvars
import gzip
import json
import logging
import os
import threading
import time
from datetime import datetime, timedelta, timezone

from flask import current_app, has_app_context

from . import fracttal, leitura, regras_app, tabelas
from .leitura import Leitura

# as tabelas do App que esta tela lê (a dos tokens só na linha do cadastro, por pessoas.py)
TABELAS = ("qualidadelog", "rondas", "rondaativos", "rondaos", ("fracttaltokens", "cadastro"))
# a que ela EXIGE para sair do painel do App: sem o registro dos fechamentos, todo mundo cairia em "fora do App"
EXIGIDAS = ("qualidadelog",)
# escopo de Admin: vê a fila inteira (no Nexus só entra quem tem a senha de admin)
ESCOPO_ADMIN = {"clusters": None, "papel": "Admin"}
# A fila INTEIRA, sem janela de dias (Levi, 08/10/2026: "NÃO DEVE TER FILTRO 'OS fechadas nos X dias'. A visão de ideia
# de fila eu acho ok mas ficar preso nessa visão é foda"). A conta do App só sabe contar por janela (`_janela`, até 3650
# dias); 3650 dias é a fila toda: nenhuma OS em verificação no Fracttal da empresa tem 10 anos.
FILA_INTEIRA = {"dias": "3650"}
VALIDADE_S = 600              # fila com mais de 10 min pede releitura (o mesmo tempo da cópia do App)
ESPERA_APOS_RECUSA_S = 300    # o Fracttal recusou: 5 min sem pedir de novo
_SEMPRE = 10 ** 9             # a cópia do App nunca relê a fila na hora da tela: quem relê é este módulo
_BRT = timezone(timedelta(hours=-3))
_ESTADO = {"lendo": False, "erro": "", "erro_em": 0.0}
_TRAVA = threading.Lock()
# a conta pronta da fila inteira (Levi, 18/10/2026: "Está demorando muito para carregar"): a regra do App sobre as ~5.500
# tarefas leva uns 3,5 s só de conta (medido em 18/10 com uma fila falsa do tamanho da real), mais a leitura das notas no
# banco, e a cópia de 5 min (`leitura.ler`) vencia entre uma releitura e outra: quase toda visita pagava a conta. Ela é
# feita uma vez por fila lida (logo depois da releitura e ao subir, em segundo plano) e vale até a fila mudar; o filtro
# da tela (o responsável) é feito sobre ela, na hora
_PRONTA: dict = {}
# as OS aprovadas pelo Nexus ({id_wo: hora}): a releitura que começou antes do Aprovar não as devolve à fila (achado 2 da
# auditoria de 08/11/2026: um lote de aprovações durante os minutos da releitura voltava inteiro para o quadro)
_APROVADAS: dict = {}
APROVADA_VALE_S = 20 * 60
_CONTA = threading.Lock()     # uma conta da fila_toda por vez (ver fila_toda)


class _Pedido:
    """O pedaço do HttpRequest que as regras do App leem: só .params.get."""

    def __init__(self, params):
        self.params = dict(params)


# A CONTA DO APP EM PEDAÇOS (Desempenho, 16/11/2026). A regra copiada do App (`regras_app._fila_supervisao`) devolve no
# máximo 200 linhas por chamada e percorre a fila INTEIRA em cada uma; a `fila_toda` a chamava uma vez por página. Medido
# com a fila de verdade (6.511 tarefas, 33 páginas): 215 mil passagens por tarefa e 8,4 s de processador com tudo quente
# (23 s frio). No reinício das 21:13 de 16/11 esta conta (`nexus-fila-conta`) usou um núcleo inteiro por 22 s, e foi nela que
# o Raio-X voltou a abrir em 7 s. A regra copiada não se edita; muda o que ela recebe:
# - a fila vai a ela em pedaços de uma página (`_PEDACO`), cada tarefa uma vez, e as linhas são juntadas na ordem dela;
# - o que ela relia a cada chamada (o cadastro, as notas e as rondas) vale pela conta inteira (`_DA_CONTA`).
# As duas marcas valem só na thread que faz a conta (contextvars): outra thread, e qualquer chamada fora da conta, vê a
# fila inteira e lê como sempre. Na fila de verdade: as mesmas 6.425 linhas, na mesma ordem, em 0,6 s.
TAM_PAGINA = 200              # o teto da regra do App por chamada
_PEDACO: contextvars.ContextVar = contextvars.ContextVar("nexus_fila_pedaco", default=None)
_DA_CONTA: contextvars.ContextVar = contextvars.ContextVar("nexus_fila_da_conta", default=None)
_LEMBRADAS = ("_qlog_por_os", "_rondas_os_por_folio", "_pessoa_por_nome")
_ORIGINAIS: dict = {}         # as funções da cópia por baixo do que este módulo embrulhou


def _no_minuto(args) -> tuple:
    """A chave de uma leitura dentro da conta: a janela da regra do App sai com a hora da chamada (os microssegundos
    mudam a cada uma); dentro de uma conta de segundos, é a mesma janela."""
    return tuple(x.replace(second=0, microsecond=0) if isinstance(x, datetime) else x for x in args)


def _fila_bruta_em_pedacos(*a, **k):
    pedaco = _PEDACO.get()
    return pedaco if pedaco is not None else _ORIGINAIS["_fila_bruta"](*a, **k)


def _lembrada(nome):
    def leitura_da_conta(*a, **k):
        memo = _DA_CONTA.get()
        if memo is None or k:
            return _ORIGINAIS[nome](*a, **k)
        chave = (nome, _no_minuto(a))
        if chave not in memo:
            memo[chave] = _ORIGINAIS[nome](*a)
        return memo[chave]
    return leitura_da_conta


def _embrulhar_a_copia() -> None:
    """Põe a fila em pedaços e a memória da conta por baixo de quatro funções da cópia do App. O arquivo da cópia não
    muda (o teste de fidelidade compara o arquivo); fora de uma conta inteira, cada uma faz o de sempre. Refaz-se sozinho:
    a função que não está embrulhada (a cópia foi recarregada, `leitura.limpar_cache`) é embrulhada de novo, e a que está
    fica como está. Chamado ao importar este módulo, antes de cada conta inteira e depois de recarregar a cópia."""
    for nome in ("_fila_bruta",) + _LEMBRADAS:
        atual = getattr(regras_app, nome)
        if getattr(atual, "_nexus_embrulho", False):
            continue
        _ORIGINAIS[nome] = atual
        nova = _fila_bruta_em_pedacos if nome == "_fila_bruta" else _lembrada(nome)
        nova._nexus_embrulho = True
        setattr(regras_app, nome, nova)


_embrulhar_a_copia()


def _pagina(p: dict, escopo: dict, pag: int) -> dict:
    return regras_app._fila_supervisao(_Pedido({**p, "pag": str(pag), "tam": str(TAM_PAGINA)}), escopo)


def _linhas_da_fila(p: dict, escopo: dict) -> tuple[dict, list]:
    """(a 1ª página da regra do App sobre a fila inteira: o resumo, os baldes e a janela; todas as linhas, na ordem
    dela). A fila de uma página sai numa chamada. A maior vai à regra em pedaços de uma página, sem as tarefas repetidas
    (vale a 1ª, como na regra), e as linhas são ordenadas como ela ordena (a espera, a maior primeiro; sem data, no fim;
    o empate na ordem da fila). Se o total não bater com o que a própria regra contou na fila inteira, vale o caminho de
    antes, página a página, e o log avisa: a regra do App mudou de um jeito que os pedaços não acompanham."""
    _embrulhar_a_copia()          # a cópia recarregada perde o embrulho: sem ele os pedaços não valem
    conta = _DA_CONTA.set({})
    try:
        primeira = _pagina(p, escopo, 1)
        todas = list(primeira.get("linhas") or [])
        paginas = int((primeira.get("pagina") or {}).get("paginas") or 1)
        if paginas <= 1:
            return primeira, todas
        vistos, unica = set(), []
        for w in regras_app._FILA_CACHE.get("linhas") or []:
            k = w.get("id_work_orders_tasks") or w.get("id_work_order")
            if k not in vistos:
                vistos.add(k)
                unica.append(w)
        em_pedacos = []
        for i in range(0, len(unica), TAM_PAGINA):
            pedaco = _PEDACO.set(unica[i:i + TAM_PAGINA])
            try:
                em_pedacos += _pagina(p, escopo, 1).get("linhas") or []
            finally:
                _PEDACO.reset(pedaco)
        esperado = (primeira.get("resumo") or {}).get("tarefas")
        if esperado is None or len(em_pedacos) == esperado:
            em_pedacos.sort(key=lambda x: (x.get("espera_d") is None, -(x.get("espera_d") or 0)))
            return primeira, em_pedacos
        logging.warning("fila da Aprovação: em pedaços saíram %d linhas e a regra do App contou %s; a conta vai página a "
                        "página", len(em_pedacos), esperado)
        for pag in range(2, paginas + 1):
            todas += _pagina(p, escopo, pag).get("linhas") or []
        return primeira, todas
    finally:
        _DA_CONTA.reset(conta)


def em_segundo_plano(fn):
    """Onde a releitura roda: numa thread, para a tela não esperar. Nos testes, na hora (o teste que prova que a tela
    não espera troca esta função)."""
    if not has_app_context() or current_app.config.get("TESTING"):
        fn()
        return
    threading.Thread(target=fn, daemon=True, name="nexus-fila-fracttal").start()


def configurado() -> bool:
    return tabelas.configurado(EXIGIDAS) and fracttal.configurado()


def _lida_em():
    """Quando a fila guardada foi lida (segundos desde 1970), ou None. É o relógio da cópia do App: desde o v235
    (06/10/2026) o `_fila_bruta` mede a idade por `_FILA_CACHE["t"]`; com só o "ts" de antes, ele achava a fila velha
    e relia as 55 páginas do Fracttal na hora da tela."""
    return regras_app._FILA_CACHE.get("t") or None


def _reler(app):
    """Relê a fila inteira e só troca a guardada se veio completa. Falha = anota e espera para tentar de novo."""
    try:
        with app.app_context() if app else contextlib.nullcontext():
            # paciente: 2 de uma vez e 1 min de pausa depois de uma recusa (era 6 de uma vez: rajada na cota da empresa)
            linhas = regras_app._fx_wo_paralelo(2, "final_date", regras_app.SUP_CAP_BACKLOG, paciente=True)
        agora = time.time()
        for k in [k for k, t in _APROVADAS.items() if agora - t > APROVADA_VALE_S]:
            del _APROVADAS[k]
        linhas = [w for w in linhas if str(w.get("id_work_order")) not in _APROVADAS]
        regras_app._FILA_CACHE.update(t=agora, ts=agora, linhas=linhas)     # como o _fila_bruta do App grava
        _ESTADO.update(erro="", erro_em=0.0)
        if app:
            with app.app_context():
                _gravar_no_disco()
            # a conta da tela (a fila inteira pela regra do App) fica pronta: a 1ª visita depois da releitura não espera
            # os ~4 s dela (medido em 05/10). Desde 08/10 a tela não tem período: a conta pronta é a da fila toda
            try:
                with app.test_request_context():
                    _ESTADO["lendo"] = True          # para o fila_toda daqui não pedir outra releitura
                    fila_toda(FILA_INTEIRA)
            except Exception:      # noqa: BLE001 — aquecer é conforto; a tela calcula na hora se precisar
                pass
            # as fotos das OS novas da fila (o pré-filtro por fatos, 05/11/2026): uma volta por trás, nunca na tela
            from . import prefiltro_fundo
            prefiltro_fundo.pedir_conferencia(app)
            # e as subtarefas, os anexos e os recursos das OS novas, para a nota da verificação (11/12/2026): a mesma
            # regra de quem lê (o servidor sim, o PC não) e o mesmo porteiro da cota
            from . import verificacao_os, verificacao_os_nota
            verificacao_os_nota.aquecer(app)     # a nota das OS da fila nova, antes da 1ª visita (22/12/2026)
            verificacao_os.pedir_leitura(app)
    except Exception as e:      # noqa: BLE001 — 429, página faltando, rede: a tela segue com a última fila boa
        _ESTADO.update(erro=str(getattr(e, "msg", "") or e)[:160], erro_em=time.time())
    finally:
        _ESTADO["lendo"] = False


def _pedir_releitura():
    lida = _lida_em()
    if lida and time.time() - lida < VALIDADE_S:
        return
    with _TRAVA:
        if _ESTADO["lendo"] or time.time() - _ESTADO["erro_em"] < ESPERA_APOS_RECUSA_S:
            return
        _ESTADO["lendo"] = True
    app = current_app._get_current_object() if has_app_context() else None
    from ..casca import fracttal_conta              # a releitura por trás declara o fundo (o teto de 90 do porteiro)
    em_segundo_plano(fracttal_conta.de_fundo("fundo:nexus-fila-fracttal", lambda: _reler(app)))


def estado() -> dict:
    """Para a tela: se está lendo, quando a fila foi lida (horário de Brasília) e o erro da última tentativa."""
    lida = _lida_em()
    return {"lendo": _ESTADO["lendo"], "erro": _ESTADO["erro"],
            "lida_em": datetime.fromtimestamp(lida, _BRT).strftime("%d/%m %H:%M") if lida else ""}


def _arquivo():
    """A última fila boa em disco, na pasta de dados do Nexus (fora do git). Teste sem pasta própria: só memória."""
    if not has_app_context():
        return None
    from ..cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(current_app.config) / "campo" / "fila_aprovacao.json.gz"
    except RuntimeError:
        return None


_TRAVA_ARQUIVO = threading.Lock()


def _gravar_no_disco():
    """Grava a fila da memória (com a hora em que foi lida). Comprimida: são ~5.500 tarefas. Uma gravação por vez: duas
    no mesmo .tmp (a releitura e uma aprovação, ou duas aprovações do lote) podiam deixar a cópia ilegível."""
    arq = _arquivo()
    linhas = regras_app._FILA_CACHE.get("linhas")
    if arq is None or linhas is None:
        return
    try:
        with _TRAVA_ARQUIVO:
            arq.parent.mkdir(parents=True, exist_ok=True)
            tmp = arq.with_name(arq.name + ".tmp")
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                json.dump({"t": regras_app._FILA_CACHE.get("t"), "linhas": linhas}, f, ensure_ascii=False)
            os.replace(tmp, arq)
    except OSError as e:
        logging.warning("fila da Aprovação: não gravei a cópia em disco (%s)", e)


# A regravação depois de tirar uma OS da fila (~1,5 s com a fila real): no lote da Aprovação, as aprovações chegam a cada
# poucos segundos (revisão de 05/11/2026). Uma por vez; a que chega durante outra só marca que falta gravar, e a que está
# andando grava de novo no fim, uma vez por todas as que chegaram.
_GRAVA = {"rodando": False, "sujo": False}
_TRAVA_GRAVA = threading.Lock()


def _regravar(app) -> None:
    with _TRAVA_GRAVA:
        if _GRAVA["rodando"]:
            _GRAVA["sujo"] = True
            return
        _GRAVA["rodando"] = True

    def laco():
        try:
            while True:
                with app.app_context():
                    _gravar_no_disco()
                with _TRAVA_GRAVA:
                    if not _GRAVA["sujo"]:
                        _GRAVA["rodando"] = False
                        return
                    _GRAVA["sujo"] = False
        except BaseException:
            with _TRAVA_GRAVA:
                _GRAVA.update(rodando=False, sujo=False)
            raise
    em_segundo_plano(laco)


def carregar_do_disco(app) -> bool:
    """A última fila boa do disco para a memória, se a memória ainda não tem fila (o boot). Devolve se carregou."""
    with app.app_context():
        if regras_app._FILA_CACHE.get("linhas") is not None:
            return False
        arq = _arquivo()
        if arq is None or not arq.exists():
            return False
        try:
            with gzip.open(arq, "rt", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError, EOFError) as e:
            logging.warning("fila da Aprovação: cópia em disco ilegível (%s)", e)
            return False
    t, linhas = float(d.get("t") or 0), d.get("linhas")
    if not t or not isinstance(linhas, list):
        return False
    with _TRAVA:
        if regras_app._FILA_CACHE.get("linhas") is not None:      # uma releitura chegou antes: vale a dela
            return False
        regras_app._FILA_CACHE.update(t=t, ts=t, linhas=linhas)
    logging.info("fila da Aprovação: %d tarefas do disco, lidas em %s", len(linhas),
                 datetime.fromtimestamp(t, _BRT).strftime("%d/%m %H:%M"))
    return True


def aquecer(app):
    """Ao subir o Nexus: a última fila boa do disco na hora, e a releitura (em segundo plano) só se ela tem mais de 10
    min (05/10: "fila ainda não lida" logo depois de cada reinício; 13/10: cada deploy relia a fila inteira)."""
    # as duas tarefas entram na fila de subida (16/11/2026, nexus/casca/subida.py): no reinício das 17:47 desse dia a
    # releitura usava 37 a 39% de um núcleo e a conta 23%, juntas com as outras tarefas do boot
    from ..casca import subida
    carregar_do_disco(app)
    lida = _lida_em()
    if lida and time.time() - lida < VALIDADE_S:
        # a fila do disco ainda vale: a conta da tela fica pronta em segundo plano, e a 1ª visita não espera por ela
        threading.Thread(target=subida.uma_por_vez("nexus-fila-conta", lambda: _preparar(app)), daemon=True,
                         name="nexus-fila-conta").start()
        return
    with _TRAVA:
        if _ESTADO["lendo"]:
            return
        _ESTADO["lendo"] = True
    from ..casca import fracttal_conta              # a releitura por trás declara o fundo (o teto de 90 do porteiro)
    # a releitura leva minutos, e quem abre a tela nesse meio tempo vê a fila do disco: a conta dela começa já (05/11/2026,
    # a 1ª visita depois do deploy esperou 97 s fazendo esta conta); as fotos esperam a fila relida, como antes. A conta
    # entra ANTES da releitura na fila de subida: a releitura segura a vez pelo prazo inteiro
    threading.Thread(target=subida.uma_por_vez("nexus-fila-conta", lambda: _preparar(app, fotos=False)), daemon=True,
                     name="nexus-fila-conta").start()
    releitura = subida.uma_por_vez("nexus-fila-fracttal", lambda: _reler(app))
    threading.Thread(target=fracttal_conta.de_fundo("fundo:nexus-fila-fracttal", releitura), daemon=True,
                     name="nexus-fila-fracttal").start()


def _preparar(app, fotos=True):
    """A conta da tela sobre a fila da memória (o boot com a fila do disco). Conforto: sem ela, a tela faz."""
    try:
        with app.test_request_context() if app else contextlib.nullcontext():
            fila_toda(FILA_INTEIRA)
    except Exception:      # noqa: BLE001
        logging.exception("fila da Aprovação: a conta pronta não saiu")
    if fotos:
        from . import prefiltro_fundo             # e a volta do pré-filtro sobre a fila do disco
        prefiltro_fundo.pedir_conferencia(app)
        from . import verificacao_os, verificacao_os_nota    # e a nota da verificação e a leitura dela, na mesma fila
        verificacao_os_nota.aquecer(app)
        verificacao_os.pedir_leitura(app)


def fila_toda(params: dict) -> Leitura:
    """A fila inteira, tarefa a tarefa, pela conta do App (`_fila_supervisao`), para os insights da tela (Levi, 05/10:
    "refaça essa parte de aprovação de OS para retirada de bons insights"). A cópia do App devolve no máximo 200 linhas
    por chamada; aqui as páginas são juntadas (medido em 05/10: 24 páginas, 0,1 s cada depois da 1ª, que leva ~3,5 s
    para carregar o registro das notas) e a soma fica na cópia de 5 min, que muda quando a fila é relida. Cada tarefa
    ganha a usina do Fracttal (`groups_1_description`), que a cópia do App não devolve: vem da fila crua."""
    p = {k: str(v) for k, v in params.items() if k in ("de", "ate", "dias") and v not in (None, "")}
    regras_app.FILA_TTL_S = _SEMPRE
    _pedir_releitura()
    lida = _lida_em()
    if regras_app._FILA_CACHE.get("linhas") is None:
        return Leitura({}, time.time(), "")
    escopo = ESCOPO_ADMIN

    def calcular():
        primeira, todas = _linhas_da_fila(p, escopo)     # a regra do App, com a fila em pedaços (16/11/2026)
        crua = {w.get("id_work_orders_tasks") or w.get("id_work_order"): w for w in regras_app._FILA_CACHE.get("linhas") or []}
        fechado = _ultimo_fechamento_no_app()
        comp = _composicao_da_nota()
        for x in todas:
            # o porquê da nota (09/11/2026): a Composição da nota do fechamento da mesma nota, só nas tarefas do App
            x["nota_itens"] = (_composicao_de(comp, x.get("os"), x.get("qualidade"))
                               if x.get("pelo_app") and not x.get("ronda") else "")
            # o último fechamento da OS no App (o pré-filtro por fatos, 05/11/2026: foto anexada mais de 24 h depois
            # dele é Não OK); fechada fora do App, vazio (a anexação não é julgada)
            x["fechado_app"] = fechado.get(str(x.get("os") or "").strip(), "")
            w = crua.get(x.get("id_wt")) or {}
            # a usina do Fracttal e o id da OS (o que o Concluir do OS Creator pede), que a cópia do App não devolve.
            # E a criação da OS (Levi, 08/10: "DATA DA CRIAÇÃO DA OS"): o `creation_date` vem na mesma linha do REST
            # que a fila já lê (conferido em 08/10 nas 1.583 linhas em verificação guardadas pela Engenharia: todas
            # com a data), sem pedido novo ao Fracttal
            x["usina_fx"], x["id_wo"] = w.get("groups_1_description") or "", w.get("id_work_order")
            x["criada"] = str(w.get("creation_date") or "")
            # o tempo de execução da tarefa no Fracttal, em segundos (a regra do tempo curto, 05/11/2026): o App grava
            # o início e o fim dele; na mesma linha do REST que a fila já lê
            x["exec_s"] = regras_app._int0(w.get("real_duration"))
        return {"janela": primeira.get("janela"), "resumo": primeira.get("resumo"), "baldes": primeira.get("baldes"),
                "sem_cadastro": primeira.get("sem_cadastro"), "linhas": todas}
    chave = ("fila_toda", str(lida)) + tuple(sorted(p.items()))
    pronta = _PRONTA.get(chave)
    if pronta is not None:
        return pronta
    # uma conta por vez (Desempenho, 05/11/2026): a visita que chega com a conta em curso (a do boot, a da releitura ou
    # a de outra visita) espera por ela e leva a pronta da cópia do `leitura.ler`, em vez de fazer outra ao lado,
    # disputando o processador
    with _CONTA:
        r = leitura.ler(chave, calcular)
        if not r.erro and isinstance((r.dados or {}).get("linhas"), list):
            for velha in [k for k in _PRONTA if k[1] != str(lida)]:      # só as contas da fila de agora
                del _PRONTA[velha]
            _PRONTA[chave] = r
    return r


def _ultimo_fechamento_no_app() -> dict[str, str]:
    """{folio: a hora do último fechamento da OS no App}, em ISO UTC: em cada linha do registro do App (`qualidadelog`)
    daquela OS, a maior entre a hora do celular (`dev_ts`) e a da chegada no servidor (`server_ts`), e a maior das linhas.
    A chegada vale porque o celular sem sinal fecha a OS e só sobe o fechamento e as fotos dias depois: pela hora do
    celular, "fotos anexadas 3 dias depois" era Não OK falso (revisão de 05/11/2026). É a hora da OS, não a da tarefa
    (desenho de 05/11/2026). O registro que não abre deixa todas vazias: sem a hora, a anexação não é julgada."""
    from . import prefiltro
    out: dict[str, tuple] = {}
    try:
        for e in regras_app.tabela_qlog().query_entities("PartitionKey eq 'q'"):
            folio = str(e.get("os") or e.get("fx_folio") or "").strip()
            q = max(filter(None, (prefiltro._quando(e.get("dev_ts")), prefiltro._quando(e.get("server_ts")))), default=None)
            if folio and q and (folio not in out or q > out[folio]):
                out[folio] = q
    except Exception as ex:      # noqa: BLE001 — o registro fora: a fila segue, sem a hora do fechamento
        logging.warning("aprovação: o registro do App não abriu para a hora do fechamento (%s)", str(ex)[:160])
        return {}
    return {k: v.isoformat(timespec="seconds") for k, v in out.items()}


def _composicao_da_nota() -> dict[str, list[tuple[str, int, str]]]:
    """{folio: [(chegada, nota, composição)]}: cada fechamento da OS no registro do App (`qualidadelog`, `nota_itens`, a
    "Composição da nota" que o App grava), para o motivo da nota abaixo de 80 (09/11/2026). O registro que não abre deixa
    tudo vazio: a nota baixa segue com "o App não guardou a composição", nunca com um porquê inventado."""
    out: dict[str, list[tuple[str, int, str]]] = {}
    try:
        for e in regras_app.tabela_qlog().query_entities("PartitionKey eq 'q'"):
            folio = str(e.get("os") or e.get("fx_folio") or "").strip()
            if folio:
                out.setdefault(folio, []).append((str(e.get("server_ts") or ""), int(e.get("qualidade") or 0),
                                                  str(e.get("nota_itens") or "")))
    except Exception as ex:      # noqa: BLE001 — o registro fora: a fila segue, sem o porquê da nota
        logging.warning("aprovação: o registro do App não abriu para a composição da nota (%s)", str(ex)[:160])
        return {}
    return out


def _composicao_de(comp: dict, folio: str, nota) -> str:
    """A composição do fechamento da OS com a MESMA nota que a fila mostra, o mais novo deles (a cópia do App guarda um
    fechamento por OS; a OS fechada duas vezes no App tem duas composições). Sem um da mesma nota = ""."""
    if nota is None:
        return ""
    mesmas = [c for c in comp.get(str(folio or "").strip(), ()) if c[1] == int(nota)]
    return max(mesmas)[2] if mesmas else ""


def motivos(x) -> list[tuple[str, str]]:
    """Por que a tarefa caiu no grupo dela (Levi, 05/10: "pq precisa do meu olho?"): a regra do App (`_triagem`), na
    mesma ordem, mas mostrando TODOS os motivos que valem, não só o primeiro. Mais o que explica o tempo sem pesar
    contra o técnico (previsto curto, execução longa)."""
    if not x.get("pelo_app"):
        return [("neutro", "Fechada fora do App: sem as fotos, o GPS e o checklist do App para julgar por aqui. "
                           "Olhe a OS no Fracttal antes de aprovar.")]
    m, q = [], x.get("qualidade")
    if q is None or int(q) < regras_app.TRIAGEM_NOTA_OK:
        # com o porquê (09/11/2026, Levi: "tem que ter 'motivo da nota abaixo de 80'"): os critérios da Composição da
        # nota do App em que a tarefa perdeu pontos (`nota_app`); era a lista fixa dos seis critérios
        from . import nota_app
        m.append(("alerta", nota_app.frase(q, x.get("nota_itens"))))
    if x.get("ronda") and x.get("falhas"):
        m.append(("alerta", "Ronda com pendências: " + "; ".join(str(f) for f in x["falhas"])))
    if x.get("foi_devolvida"):
        m.append(("alerta", "Já foi devolvida ao técnico uma vez"))
    if x.get("estouro_causa") == "tecnico":
        m.append(("alerta", f"Tempo real {x.get('estouro')} vezes o previsto, e não é o previsto que está curto"))
    if x.get("foto_divergente"):
        m.append(("alerta", "Foto marcada pelo App como divergente (não bate com o item que ela deveria mostrar)"))
    if not m:
        m.append(("ok", f"Subtarefas respondidas, nota {int(q or 0)}% ({regras_app.TRIAGEM_NOTA_OK}% ou mais), tempo dentro "
                        "do previsto e nenhuma foto marcada: é decisão, não análise"))
    if x.get("estouro_causa") == "previsto":
        m.append(("neutro", f"O tempo passou {x.get('estouro')} vezes o previsto, mas o previsto é curto demais para a tarefa"))
    elif x.get("estouro_causa") == "execucao":
        m.append(("neutro", "Execução longa (mais de 8 h): o tempo não pesa contra o técnico"))
    return m


def os_na_fila(id_wo) -> dict | None:
    """A OS na fila guardada, pelo id do Fracttal: o número e as usinas do Fracttal das tarefas dela. É a fila que o
    Nexus já leu (sem pedido ao Fracttal); OS que não está esperando aprovação = None, e o portão do Aprovar recusa."""
    tarefas = [w for w in regras_app._FILA_CACHE.get("linhas") or [] if str(w.get("id_work_order")) == str(id_wo)]
    if not tarefas:
        return None
    return {"id_wo": tarefas[0].get("id_work_order"), "os": str(tarefas[0].get("wo_folio") or ""),
            "usinas_fx": sorted({str(w.get("groups_1_description") or "") for w in tarefas} - {""})}


def tirar_da_fila(id_wo) -> int:
    """A OS aprovada pelo Nexus sai da fila guardada na hora (sem esperar a releitura de 10 min). Quantas tarefas saíram."""
    if id_wo:
        _APROVADAS[str(id_wo)] = time.time()
    linhas = regras_app._FILA_CACHE.get("linhas")
    if not linhas or not id_wo:
        return 0
    restam = [w for w in linhas if str(w.get("id_work_order")) != str(id_wo)]
    regras_app._FILA_CACHE["linhas"] = restam
    leitura.limpar()
    for r in _PRONTA.values():          # a conta pronta perde a OS também, sem ser refeita
        r.dados["linhas"] = [x for x in r.dados.get("linhas") or [] if str(x.get("id_wo")) != str(id_wo)]
    if has_app_context() and len(restam) != len(linhas):
        # a cópia em disco também: um reinício logo depois não pode trazer de volta a OS que acabou de ser aprovada
        _regravar(current_app._get_current_object())
    return len(linhas) - len(restam)


def tarefas_do_app() -> dict[str, set[str]] | None:
    """{folio: as tarefas da OS fechadas pelo App (id da tarefa)}, da conta pronta da fila inteira, sem refazer a conta;
    None se ela ainda não saiu. A leitura de fundo das fotos usa para não ler o que não muda a coluna (05/11/2026): a OS
    sem tarefa do App e as fotos das tarefas fechadas fora do App."""
    alvo = tuple(sorted({k: str(v) for k, v in FILA_INTEIRA.items()}.items()))
    for chave, r in list(_PRONTA.items()):
        if chave[0] == "fila_toda" and chave[2:] == alvo:
            out: dict[str, set[str]] = {}
            for x in (r.dados or {}).get("linhas") or ():
                ids = out.setdefault(str(x.get("os") or ""), set())
                if x.get("pelo_app") and x.get("id_wt"):
                    ids.add(str(x["id_wt"]))
            return out
    return None


def limpar():
    _PRONTA.clear()
    _APROVADAS.clear()
    _ESTADO.update(lendo=False, erro="", erro_em=0.0)
    _GRAVA.update(rodando=False, sujo=False)
    regras_app._FILA_CACHE.update(t=0.0, ts=None, linhas=None)
