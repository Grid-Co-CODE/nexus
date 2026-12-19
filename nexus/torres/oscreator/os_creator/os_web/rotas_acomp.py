# os_creator/os_web/rotas_acomp.py
"""Acompanhamento de chamados — a porta do card de Chamados que faltava (Levi, 27/09/2026: "uma espécie de kanban
mostrando OSs que chegam, que a analista de chamados já escreveu número de tickets e OSs finalizadas! Ao clicar na OS abre uma tela
onde ela vê todas as informações do chamado daquele ativo e pode escrever observações").

DE ONDE VEM CADA COISA — nada aqui inventa estado:
- o quadro: as OS com a etiqueta CHAMADOS (`api.list_chamados`) que são OS de acompanhamento, e o nº do ticket de cada
  uma, que é a ÚNICA subtarefa dela (`api.tickets_os3_em_massa`);
- o ticket se grava NA subtarefa, pela mesma função do "fazer a tarefa" do card (`api.salvar_subtarefas`);
- finalizar é o Concluir do card, a mesma função (`api.concluir_os_checado`), com a reconferência da data de fim;
- as observações moram no banco da Gridco (`chamados_obs_store`), uma linha por observação, com a data do servidor.

A regra pura (colunas, tempo parado, a nota lida de volta) está em `acomp_web.py`."""
from __future__ import annotations

import datetime as dt
import io
import json
import logging
import os
import threading
import time
import zipfile
from urllib.parse import urlencode

import requests
from flask import (Blueprint, has_request_context, jsonify, redirect, render_template, request, send_file, session,
                   url_for)

import api
import canto_disco
import chamado_spec as cs
import chamados_obs_store as obs_store
import gridco_abas as ga

from . import acomp_cadeia
from . import acomp_equipe
from . import acomp_local as al
from . import acomp_nova
from . import acomp_web as aw
from . import historico_store as HS
from . import lista_central, rotas, sessao
from .rotas import _conta, exige_sessao

bp = Blueprint("os_web_acomp", __name__, url_prefix="/os")

# s: a cópia do quadro (ver `_dono`). Era 3 min até 20/10/2026 (Levi: "quando tento voltar para acompanhamento dá uma
# travada, faz outra pesquisa no fractal? ... só pesquisar caso a singrid clique em atualizar, fora isso fica mostrando o
# que já carregou ou carrega a cada 30 min"): a volta da tela de um chamado ao quadro não vai ao Fracttal, e o que a
# própria tela grava (ticket, finalizar, responsável) ajusta a cópia em vez de apagá-la (`_ajustar`). O Atualizar relê.
TTL_QUADRO = 30 * 60
DIAS_BUSCA = 365          # a primeira OS de acompanhamento é de ago/2026; um ano cobre as abertas com folga
# s: o ticket de OS CONCLUÍDA (ver `_tickets`), lido uma vez enquanto ela aparece no quadro (os DIAS_FINALIZADOS). Era 30 min
# até 03/11/2026, e cada releitura pedia de novo o ticket de todas as concluídas dos últimos 90 dias; concluída não volta e o
# Fracttal não aceita mais editar, e a que reabre sai das concluídas e é lida de novo (`fechadas` em `_tickets`)
TTL_TICKET_FIM = (aw.DIAS_FINALIZADOS + 1) * 86400
# s: o ticket já lido de OS aberta (18/12/2026). Até aqui o quadro pedia ao Fracttal, a cada releitura, o ticket de TODAS as
# abertas (umas 200, 8 de cada vez, na cota de 200/min da empresa); a OS cuja leitura o Fracttal recusava ficava "Sem
# ticket" por 30 min (a analista de chamados viu quatro assim, com o ticket na página de cada uma). Agora o ticket lido
# fica guardado (memória e disco) e só é relido depois disto; a OS sem ticket, a cada releitura. Quem grava o ticket pela
# tela, abre a página da OS ou o Raio X põe o ticket no quadro na hora (`_ajustar`, `_lembrar_ticket`)
TTL_TICKET_COM = 6 * 3600
# Passados os 30 min, o quadro abre NA HORA com a leitura anterior e relê o Fracttal por trás, com a sessão da pessoa
# (Levi, 09/10/2026: "teria como utilizarmos essas requisições de forma mais inteligente?"): até então, quadro vencido
# era a tela esperando o Fracttal na frente de quem abriu. Mais velha que VELHA_MAX, a tela de um chamado espera a leitura
# como antes; o quadro abre com ela desde 24/10/2026 (a 1ª abertura do dia esperava ~40 s), com a hora à vista, e troca
# sozinho quando a nova chega (`quadro_estado`), só para quem vê o mesmo total no Fracttal (`_mesma_visao_da_velha`).
VELHA_MAX = 2 * 3600      # s

# O que cada leitura guarda, por DONO da cópia (`_dono`). Até 19/10/2026 o dono era sempre a pessoa ("uma pessoa
# nunca vê a cópia de outra": a lista vem com a sessão dela no Fracttal), e cada pessoa com o quadro aberto relia a
# lista e os tickets a cada 3 min, para o mesmo quadro. Desde então (Levi, 19/10/2026: "quebre essa regra"), quem vê no
# Fracttal o MESMO total de OS com a etiqueta CHAMADOS divide a cópia "TODOS": a pessoa confere o total na sessão dela
# (`api.total_chamados`, 2 pedidos pequenos a cada 30 min, `historico_store.mesma_visao`; quem acabou de ler a lista já
# tem o total dela), e quem vê outro total (visão restrita no Fracttal), ou não conseguiu conferir, segue com a cópia
# dela, como antes.
# Levi, 08/10/2026: "O carregamento de Acompanhamento de chamados e a tela que abre quando clica na OS está demorando
# um pouco para carregar". Com o Fracttal falso a 300 ms por pedido (65 tickets lidos, 8 de cada vez):
# - ("acomp_linhas", dono): as OS de acompanhamento (lista + tarefas) e o total do Fracttal, SEM os tickets. É o que a
#   tela de um chamado precisa; antes, abrir um chamado com o quadro vencido relia os 65 tickets só para achar a linha;
# - ("acomp", dono): o quadro inteiro, as linhas acima + o ticket de cada uma;
# - ("acomp_tk", "TODOS"): o ticket das OS CONCLUÍDAS, {id: (quando, ticket)}, um só para todos (o ticket é da OS, e
#   cada pessoa só pede o das OS da lista que ela vê). Concluída não volta e o Fracttal não aceita mais editar (ver
#   `api.editar_nota_os`: ERROR_WO_FINISHED_BY_OTHER_USER), então o ticket dela não muda: vale 30 min. O "Atualizar"
#   relê a lista, as abertas e as em verificação.
# Tudo na memória do rotas (`rotas._MEMO`, com o teto dela): quem limpa a memória limpa tudo.

# ── a cópia em disco (03/11/2026) ────────────────────────────────────────────────────────────────────────────────────
# Levi, 03/11/2026: "Nexus > Chamados > Garantias demora muito para carregar na 1ª vez e ele é 99% Fracttal" e "tem que ser
# como no OS Creator... pega a informação de um canto centralizado e mitiga essas perdas por reinício". O servidor reinicia a
# cada push na `main` (5 só nesse dia), a memória voltava vazia, e a 1ª pessoa esperava a leitura inteira (p95 de 94 s no
# Raio-X). Agora as cópias DIVIDIDAS (o dono "TODOS": o quadro, a lista e os tickets das concluídas) também moram no disco
# do servidor (`<pasta de dados do clone>/oscreator/garantias/`, que a ponte liga, como a dos catálogos), escritas ao lado
# e trocadas de uma vez (`canto_disco`), e voltam à memória no 1º uso depois do reinício com a idade que tinham. Daí em
# diante valem as regras de sempre: a recente abre direto; a vencida abre e relê por trás; e quem vê outro total no Fracttal
# não recebe a dividida (`_dono`, `_mesma_visao_da_velha`). A cópia de uma pessoa só (a visão restrita) fica só na memória.
# Sem pasta (os testes, o oem), só a memória, como antes.
_DISCO = {"pasta": None, "lido": False}
_DISCO_TRAVA = threading.Lock()
FORMATO_DISCO = 1
NO_DISCO = ("acomp", "acomp_linhas", "acomp_tk")
log = logging.getLogger(__name__)


def configurar_disco(pasta) -> None:
    """Onde mora a cópia em disco (`ponte.ligar_garantias`); None = só a memória."""
    with _DISCO_TRAVA:
        _DISCO.update(pasta=pasta or None, lido=False)


def _id(i):
    """A chave de OS que o JSON virou texto volta a número (os tickets são procurados pelo id da linha)."""
    try:
        return int(i)
    except (TypeError, ValueError):
        return i


def _para_o_disco(nome: str, v: dict, idade: float) -> dict:
    """A carga do arquivo. Os tickets das concluídas guardam a hora do relógio, não a do `monotonic` (que recomeça no
    reinício); o que é montado a cada tela (as chaves com `_`, como os `_cartoes`) não vai."""
    agora_m, agora = time.monotonic(), time.time()
    if nome == "acomp_tk":
        valor = {str(i): [agora - (agora_m - q), t] for i, (q, t) in list(v.items())}
    else:
        valor = {k: x for k, x in list(v.items()) if not str(k).startswith("_")}
        if isinstance(valor.get("tickets"), dict):
            valor["tickets"] = {str(i): t for i, t in valor["tickets"].items()}
    return {"formato": FORMATO_DISCO, "nome": nome, "salvo_em": agora - idade, "valor": valor}


def _do_disco(nome: str, carga) -> tuple:
    """(idade em s, valor como a memória guarda) de uma cópia lida. ValueError se ela não serve."""
    if not isinstance(carga, dict) or carga.get("formato") != FORMATO_DISCO or carga.get("nome") != nome:
        raise ValueError("a cópia não é a %s do formato %d" % (nome, FORMATO_DISCO))
    agora_m, agora = time.monotonic(), time.time()
    v = carga.get("valor")
    if not isinstance(v, dict):
        raise ValueError("a cópia %s não tem valor" % nome)
    if nome == "acomp_tk":
        v = {_id(i): (agora_m - max(0.0, agora - float(q)), t) for i, (q, t) in v.items()}
    elif isinstance(v.get("tickets"), dict):
        v = dict(v, tickets={_id(i): t for i, t in v["tickets"].items()})
    return max(0.0, agora - float(carga["salvo_em"])), v


def _carregar_disco() -> None:
    """No 1º uso depois do reinício, as cópias do disco voltam à memória (a que a memória já tem fica)."""
    if _DISCO["lido"] or not _DISCO["pasta"]:
        return
    with _DISCO_TRAVA:
        if _DISCO["lido"] or not _DISCO["pasta"]:
            return
        _DISCO["lido"] = True
        for nome in NO_DISCO:
            try:
                with open(os.path.join(_DISCO["pasta"], nome + ".json"), encoding="utf-8") as f:
                    idade, v = _do_disco(nome, json.load(f))
            except FileNotFoundError:
                continue
            except Exception:                           # noqa: BLE001 — a cópia que não serve fica de fora; a tela lê
                log.exception("Garantias: a cópia em disco %s não serve", nome)
                continue
            with rotas._MEMO_LOCK:
                rotas._MEMO.setdefault((nome, "TODOS"), (time.monotonic() - idade, v))


def _gravar_disco(*nomes) -> None:
    """As cópias (nome, "TODOS") que a memória tem agora vão ao disco; a que saiu da memória (`_esquecer`) sai do disco.
    Falha de disco vai ao log: a tela segue com a memória."""
    if not _DISCO["pasta"]:
        return
    with _DISCO_TRAVA:
        for nome in nomes:
            destino = os.path.join(_DISCO["pasta"], nome + ".json")
            try:
                with rotas._MEMO_LOCK:
                    v = rotas._MEMO.get((nome, "TODOS"))
                    carga = (_para_o_disco(nome, v[1], time.monotonic() - v[0]) if v and isinstance(v[1], dict)
                             else None)
                if carga is None:
                    if os.path.exists(destino):
                        os.remove(destino)
                    continue
                texto = json.dumps(carga, ensure_ascii=False, separators=(",", ":"), default=str)

                def escrever(tmp, texto=texto):
                    with open(tmp, "w", encoding="utf-8") as f:
                        f.write(texto)
                canto_disco.trocar_de_uma_vez(destino, escrever)
            except Exception:                           # noqa: BLE001
                log.exception("Garantias: a cópia em disco %s não foi gravada", nome)


def _quem() -> tuple:
    c = session.get("conta") or {}
    return (str(c.get("nome") or "").strip(), str(c.get("email") or "").strip())


def _dono(pessoa=None) -> str:
    """De quem é a cópia do quadro que esta pessoa vê (ver o topo): "TODOS" quando o Fracttal dá a ela o mesmo total
    de OS com a etiqueta CHAMADOS da cópia dividida; senão, ela mesma.
    - sem cópia dividida, ou abandonada (mais velha que VELHA_MAX: quem a usa relê a cada 3 min): "TODOS", e a leitura
      desta pessoa vira a de todos;
    - quem leu a lista (`_linhas`) já tem o total dela anotado: não confere de novo.
    Sem a etiqueta CHAMADOS no Fracttal o total é 0, para todos (a etiqueta é da empresa), e o quadro vazio é um só."""
    pessoa = pessoa or rotas._quem()
    idade, v = _guardado_com_idade(("acomp_linhas", "TODOS"))
    if not isinstance(v, dict) or idade >= VELHA_MAX:
        return "TODOS"
    de = (dt.date.today() - dt.timedelta(days=DIAS_BUSCA)).isoformat()
    ok = HS.mesma_visao(pessoa, ("acomp", "TODOS"), lambda: api.total_chamados(de), guardado=v.get("total") or 0)
    return "TODOS" if ok else pessoa


def _quem_le() -> str:
    """Quem está lendo o Fracttal: a pessoa da requisição ou, na releitura por trás, a do contexto da sessão."""
    if has_request_context():
        return rotas._quem()
    return sessao.email_atual() or sessao.email_do_jwt(sessao.jwt_atual()) or "?"


def _guardado(chave, ttl: float = None):
    """O que a memória do rotas tem nesta chave, sem buscar nada. Com `ttl`, só se ainda vale; sem, mesmo vencido (só
    para o que não muda, como o id de um nº de OS). None se nada."""
    _carregar_disco()
    with rotas._MEMO_LOCK:
        v = rotas._MEMO.get(chave)
    if not v or (ttl is not None and time.monotonic() - v[0] >= ttl):
        return None
    return v[1]


def _sessao_viva():
    """Leitura feita com a sessão morta NÃO vai para a memória. Os tickets engolem o erro de cada pedido (o `api` devolve
    None; a listagem também engolia até 21/10/2026, `api._lista_pela_metade`), e o quadro vazio ficaria guardado para a
    pessoa, mesmo depois de ela entrar de novo. Até 08/10 quem acusava era a busca da etiqueta, o 1º pedido de toda leitura; com a lista guardada para o
    quadro reaproveitar, o quadro pode nem passar por ela. JWT vencido sem renovação levanta aqui mesmo (sem pedido)."""
    api._rpc_headers()


def _conferir_sessao():
    if sessao.morta():
        raise api.SessionExpired("Sua sessão do Fracttal expirou ou foi encerrada. Faça login de novo.")


def _linhas(forcar: bool = False, pessoa=None) -> dict:
    """{"linhas", "quando", "total"}: as OS de acompanhamento do Fracttal, sem os tickets, na memória por TTL_QUADRO, e
    o total de OS com a etiqueta que o Fracttal deu (o que o `_dono` confere; 0 sem a etiqueta). O total fica anotado
    como a conferência de quem leu (`historico_store.anotar_total`): é a mesma conta do `api.total_chamados`. `pessoa`
    é o dono da cópia: vem de quem chama; sem ele, o de quem está na requisição (`_dono`)."""
    def _buscar():
        inicio = time.monotonic()
        hoje = aw.agora_brt()
        de = (dt.date.today() - dt.timedelta(days=DIAS_BUSCA)).isoformat()
        # da lista central de OS primeiro (31/10/2026, tarefa 3.3 do canto central): as OS da etiqueta, sem pedido nenhum,
        # quando quem lê passou na conferência dos 365 dias que o quadro lê (o "Todos" dela até a marca d'água da lista, sem a
        # etiqueta: rodada 2 da 3.3; no Atualizar e na releitura por trás, medida de novo), e só as que ela provou. A cópia do
        # quadro segue a de sempre (o dono, os 30 min, os tickets lidos à parte; a regra de 19/10 do `_dono` não muda). O total
        # da cópia é o do FRACTTAL de quem a monta (`total_chamados`, na chave do `_dono`), como no caminho de hoje, e não o da
        # lista (a sonda V1 da rodada 4: o da lista não tinha as OS de chamado novas que a faixa ainda não trouxe, e a restrita
        # com 2 a menos que ele, e 4 escondidas, caía na cópia "TODOS" pela folga de 19/10). Sem ele, o caminho de hoje.
        # O total é pedido a CADA montagem (`max_idade=0`, 1 pedido; a sonda V1b da revisão final): o guardado de 30 min era o de
        # quando a cópia anterior foi montada, e 10 min depois as OS de chamado novas já estavam no Fracttal e não no guardado
        # (5 em vez de 7); a restrita com 3 visíveis ficava a 2 da cópia e a folga de 19/10 a punha nela, com as 4 escondidas
        central = lista_central.garantias(de, _quem_le(), forcar=forcar)
        if central is not None:
            try:
                total, _idade, _pedido = HS.total_conferido(_quem_le(), ("acomp", "TODOS"), lambda: api.total_chamados(de),
                                                            max_idade=0)
            except Exception:           # noqa: BLE001 — sem o total do Fracttal, a cópia vem ao vivo (com o total dela)
                central = None
        if central is not None:
            linhas = [l for l in central["linhas"] if aw.eh_os3(l)]
            quando = dt.datetime.fromtimestamp(central["lido_em"], aw.BRT) if central["lido_em"] else hoje
            return _reaplicar({"linhas": linhas, "quando": quando.strftime("%d/%m/%Y %H:%M"), "total": int(total or 0)},
                              inicio)
        inf = {}
        linhas = [l for l in (api.list_chamados(de=de, info=inf, meta_ja=_fechadas_ja_lidas(pessoa or _dono())) or [])
                  if aw.eh_os3(l)]
        _conferir_sessao()
        total = int(inf.get("total") or 0)
        HS.anotar_total(_quem_le(), ("acomp", "TODOS"), total)
        return _reaplicar({"linhas": linhas, "quando": hoje.strftime("%d/%m/%Y %H:%M"), "total": total}, inicio)
    _carregar_disco()
    dono, leu = pessoa or _dono(), []

    def _ler():
        r = _buscar()
        leu.append(True)
        return r
    r = rotas._memo(("acomp_linhas", dono), TTL_QUADRO, _ler, forcar)
    if leu and dono == "TODOS":
        _gravar_disco("acomp_linhas")
    return r


_META = ("status_id", "tipo_tarefa", "event_date", "data_fim", "note", "inicio", "gatilho")


def _fechadas_ja_lidas(dono) -> dict:
    """{id: o que a leitura anterior trouxe} das OS FECHADAS da cópia deste dono, mesmo vencida: a releitura não relê as
    tarefas delas (`api.list_minhas_os(meta_ja=...)`, 20/10/2026). Concluída não volta e o Fracttal não aceita mais
    editar (a nota e o ticket não mudam); se ela voltou a outro status, a lista diz e as tarefas são relidas."""
    _idade, v = _guardado_com_idade(("acomp_linhas", dono))
    if not isinstance(v, dict):
        return {}
    return {l["id"]: {k: l.get(k) for k in _META} for l in v.get("linhas") or []
            if isinstance(l, dict) and l.get("id") is not None and l.get("status_id") in api.STATUS_FECHADOS}


def _tickets(linhas, hoje) -> dict:
    """{id: ticket} das OS que o quadro mostra (`aw.precisa_ticket`). O ticket é da OS (o mesmo para todos): o lido fica em
    ("acomp_tk", "TODOS"), na memória e no disco, e vale sem ir ao Fracttal o da concluída por TTL_TICKET_FIM e o da aberta
    com ticket por TTL_TICKET_COM; o resto vai ao Fracttal (8 de cada vez, `api.tickets_os3_em_massa`). A leitura que o
    Fracttal recusa fica com o último ticket lido (18/12/2026); sem nenhum, None = não li (o quadro tenta o que o Nexus
    registrou nas observações, `aw.montar_quadro`)."""
    _carregar_disco()
    ids = [l.get("id") for l in linhas if aw.precisa_ticket(l, hoje)]
    if not ids:
        return {}
    fechadas = {l.get("id") for l in linhas if l.get("status_id") == 3}
    chave, agora = ("acomp_tk", "TODOS"), time.monotonic()

    def vale(x, i):
        if i in fechadas:
            return agora - x[0] < TTL_TICKET_FIM
        return bool(str(x[1] or "").strip()) and agora - x[0] < TTL_TICKET_COM
    with rotas._MEMO_LOCK:
        v = rotas._MEMO.get(chave)
        antes = dict(v[1]) if v and isinstance(v[1], dict) else {}
    prontos = {i: antes[i][1] for i in ids if i in antes and vale(antes[i], i)}
    faltam = [i for i in ids if i not in prontos]
    lidos = api.tickets_os3_em_massa(faltam) if faltam else {}
    with rotas._MEMO_LOCK:
        v = rotas._MEMO.get(chave)
        meus = {k: x for k, x in (v[1] if v and isinstance(v[1], dict) else {}).items() if agora - x[0] < TTL_TICKET_FIM}
        meus.update({i: (agora, t) for i, t in lidos.items() if t is not None})
        rotas._MEMO[chave] = (agora, meus)
    if any(t is not None for t in lidos.values()):
        _gravar_disco("acomp_tk")
    out = dict(lidos)
    for i, t in lidos.items():                          # recusada: o último ticket lido desta OS, se havia um
        if t is None and i in antes and str(antes[i][1] or "").strip():
            out[i] = antes[i][1]
    out.update(prontos)
    return out


def _lembrar_ticket(wid, ticket) -> None:
    """O ticket que a página da OS ou o Raio X acabou de ler no Fracttal (18/12/2026): fica guardado como uma leitura do
    quadro e, se o quadro guardado mostra outro, entra nele na hora (`_ajustar`), sem ir ao Fracttal. None = não leu."""
    if ticket is None or not wid:
        return
    t, i = str(ticket).strip(), _id(wid)
    _carregar_disco()
    agora = time.monotonic()
    with rotas._MEMO_LOCK:
        v = rotas._MEMO.get(("acomp_tk", "TODOS"))
        meus = dict(v[1]) if v and isinstance(v[1], dict) else {}
        antes = meus.get(i)
        meus[i] = (agora, t)
        rotas._MEMO[("acomp_tk", "TODOS")] = (agora, meus)
        outro = any(isinstance(k, tuple) and k and k[0] == "acomp" and isinstance(x, dict)
                    and any(str(l.get("id")) == str(i) for l in x.get("linhas") or ())
                    and str((x.get("tickets") or {}).get(i) or "").strip() != t
                    for k, (_q, x) in rotas._MEMO.items())
    if outro:
        _ajustar(i, ticket=t)
    elif antes is None or antes[1] != t:
        _gravar_disco("acomp_tk")


def _dados(forcar: bool = False, pessoa=None) -> dict:
    """A lista das OS de acompanhamento + o ticket de cada uma, na memória por TTL_QUADRO, na cópia do dono (`_dono`).
    A lista é a de `_linhas`: se a tela de um chamado acabou de lê-la, o quadro só busca os tickets."""
    _carregar_disco()
    pessoa = pessoa or _dono()

    def _buscar():
        inicio = time.monotonic()
        _sessao_viva()
        hoje = aw.agora_brt()
        lv = _linhas(forcar, pessoa)
        tickets = _tickets(lv["linhas"], hoje)
        _conferir_sessao()
        return _reaplicar({"linhas": lv["linhas"], "tickets": tickets, "quando": lv["quando"]}, inicio)
    leu = []

    def _ler():
        r = _buscar()
        leu.append(True)
        return r
    r = rotas._memo(("acomp", pessoa), TTL_QUADRO, _ler, forcar)
    if leu and pessoa == "TODOS":
        _gravar_disco("acomp", "acomp_linhas")
    return r


# ── a gravação ajusta o quadro guardado (20/10/2026) ──────────────────────────────────────────────────────────────
# Até então cada gravação desta tela apagava o quadro da memória (`_esquecer`), e a volta ao quadro esperava o Fracttal.
# Agora a gravação põe na cópia o que ELA gravou (e o Fracttal aceitou): o ticket, o status depois de finalizar, o
# responsável. A releitura que começou antes da gravação e termina depois leva a gravação por cima (`_reaplicar`).
_AJUSTES: list = []        # (quando, id da OS, campos da linha, ticket), as últimas AJUSTES_MAX gravações
AJUSTES_MAX = 200
rotas.MEMO_FICA.update({"acomp", "acomp_linhas", "acomp_tk"})      # 30 min: o teto da memória os tira por último


def _com_ajuste(v: dict, wid, campos: dict, ticket):
    """A cópia `v` (o quadro de `_dados` ou a lista de `_linhas`) com a linha da OS `wid` ajustada, numa cópia nova (quem
    está montando a tela com a de antes não a vê mudar no meio); None se a OS não está nela."""
    linhas = v.get("linhas") or []
    alvo = next((l for l in linhas if str(l.get("id")) == str(wid)), None)
    if alvo is None:
        return None
    novo = {k: x for k, x in v.items() if k != "_cartoes"}           # os "outros chamados" montados são refeitos
    novo["linhas"] = [dict(l, **campos) if l is alvo else l for l in linhas]
    if ticket is not None and isinstance(v.get("tickets"), dict):
        novo["tickets"] = dict(v["tickets"])
        novo["tickets"][alvo.get("id")] = ticket
    return novo


def _ajustar(wid, campos=None, ticket=None) -> bool:
    """Põe a gravação na cópia guardada de todo mundo (e na do disco); True se a OS estava em alguma."""
    _carregar_disco()
    campos, achou = dict(campos or {}), False
    with rotas._MEMO_LOCK:
        _AJUSTES.append((time.monotonic(), wid, campos, ticket))
        del _AJUSTES[:-AJUSTES_MAX]
        for k, (q, v) in list(rotas._MEMO.items()):
            if not (isinstance(k, tuple) and k and isinstance(v, dict)):
                continue
            if k[0] in ("acomp", "acomp_linhas"):
                novo = _com_ajuste(v, wid, campos, ticket)
                if novo is not None:
                    rotas._MEMO[k] = (q, novo)                       # a idade fica: o ajuste não é uma leitura nova
                    achou = True
            elif k[0] == "acomp_tk":
                # o ticket gravado (ou lido agora) fica como a última leitura dele; sem ticket, a OS é lida de novo
                if ticket is not None:
                    v[_id(wid)] = (time.monotonic(), str(ticket).strip())
                else:
                    v.pop(_id(wid), None)
    _gravar_disco(*NO_DISCO)
    rotas._esquecer_preparo(wid)            # o detalhe lido antes da gravação (o mouse parado no cartão) também sai
    return achou


def _reaplicar(r: dict, inicio: float) -> dict:
    """A leitura que começou em `inicio`, com as gravações feitas desde então por cima."""
    with rotas._MEMO_LOCK:
        depois = [a for a in _AJUSTES if a[0] >= inicio]
    for _q, wid, campos, ticket in depois:
        r = _com_ajuste(r, wid, campos, ticket) or r
    return r


def _esquecer(wid=None):
    """Depois de gravar ticket ou finalizar: a próxima leitura do quadro vai ao Fracttal (de todo mundo), e o ticket
    guardado desta OS sai (da memória e do disco)."""
    _carregar_disco()
    with rotas._MEMO_LOCK:
        for k in [k for k in rotas._MEMO if isinstance(k, tuple) and k and k[0] in ("acomp", "acomp_linhas")]:
            rotas._MEMO.pop(k, None)
        if wid:
            for k, (_q, v) in rotas._MEMO.items():
                if isinstance(k, tuple) and k and k[0] == "acomp_tk" and isinstance(v, dict):
                    v.pop(wid, None)
        _ESQUECIDO["em"] = time.monotonic()
    _gravar_disco(*NO_DISCO)
    if wid:
        rotas._esquecer_preparo(wid)        # o detalhe lido antes da gravação (o mouse parado no cartão) também sai


# ── a releitura por trás (Levi, 09/10/2026) ─────────────────────────────────────────────────────────────────────────
_RENOVANDO: set = set()            # donos (`_dono`) com a releitura da cópia em andamento: uma por cópia
_RENOV_TRAVA = threading.Lock()
_ESQUECIDO = {"em": 0.0}           # quando uma gravação (`_esquecer`) tirou o quadro da memória pela última vez


def _em_segundo_plano(fn):
    """Onde a releitura roda: uma thread solta (os testes trocam para rodar quando querem)."""
    threading.Thread(target=fn, daemon=True, name="os-web-acomp-renovar").start()


def _guardado_com_idade(chave) -> tuple:
    """(idade em s, o que a memória guarda nesta chave), sem buscar nada. (None, None) se nada."""
    _carregar_disco()
    with rotas._MEMO_LOCK:
        v = rotas._MEMO.get(chave)
    return (time.monotonic() - v[0], v[1]) if v else (None, None)


def esquecer_se_no_quadro(wid) -> bool:
    """Gravação feita fora desta tela (o responsável trocado no card da OS ou na tela do chamado, 19/10/2026): se a OS
    está num quadro guardado, mesmo vencido, ele é ajustado com o responsável novo (20/10/2026: antes saía da memória, e
    a volta ao quadro relia o Fracttal). Quem chama é a rota do responsável (`rotas_os_acoes.api_responsavel`), cujo corpo
    traz o `id_personnel` e o `name` que o Fracttal acabou de aceitar; sem eles (fora de uma requisição), o quadro sai
    da memória, como antes. OS que não é de acompanhamento não custa a ninguém a releitura do quadro."""
    corpo = (request.get_json(silent=True) or {}) if has_request_context() else {}
    nome = " ".join(str(corpo.get("name") or "").split())
    if nome and corpo.get("id_personnel"):
        return _ajustar(wid, {"atribuido_a": nome, "id_atribuido": corpo.get("id_personnel")})
    with rotas._MEMO_LOCK:
        achou = any(isinstance(k, tuple) and k and k[0] in ("acomp", "acomp_linhas") and isinstance(v[1], dict)
                    and any(str(l.get("id")) == str(wid) for l in v[1].get("linhas") or [])
                    for k, v in rotas._MEMO.items())
    if achou:
        _esquecer(wid)
    return achou


def _esquecer_pessoa(pessoa):
    with rotas._MEMO_LOCK:
        for k in (("acomp", pessoa), ("acomp_linhas", pessoa)):
            rotas._MEMO.pop(k, None)


def _renovar_por_tras(pessoa) -> None:
    """Relê a cópia do quadro deste dono (`_dono`: "TODOS" ou a pessoa) fora da requisição, com a sessão de quem abriu
    no Fracttal: o JWT e o e-mail vão junto, porque a thread nasce sem o contexto da requisição e o `api` cairia no
    arquivo de token do app de mesa (ver `api._ExecutorComContexto`). São os mesmos pedidos que a tela faria na frente
    da pessoa, só que fora do caminho dela: nenhum a mais na cota do Fracttal.
    - erro do Fracttal (429, rede): fica a leitura anterior, e a próxima visita vencida tenta de novo;
    - sessão caída: a cópia sai da memória, e a próxima visita lê na frente (a de quem caiu volta ao login, como
      sempre);
    - gravação no meio (ticket, finalizar): a leitura começou antes dela e mostraria o quadro de antes, então sai."""
    with _RENOV_TRAVA:
        if pessoa in _RENOVANDO:
            return
        _RENOVANDO.add(pessoa)
    jwt, email = sessao.jwt_atual(), sessao.email_atual()
    liberada = lista_central.liberada()             # a marca do pedido (a lista central de OS), que a thread não leva

    def rodar():
        inicio = time.monotonic()
        try:
            with sessao.contexto(jwt, email), lista_central.liberacao(liberada):
                _dados(forcar=True, pessoa=pessoa)
            if _ESQUECIDO["em"] >= inicio:
                _esquecer_pessoa(pessoa)
        except api.SessionExpired:
            _esquecer_pessoa(pessoa)
        except Exception:               # noqa: BLE001 — o quadro segue com a leitura anterior, com a hora dela
            pass
        finally:
            with _RENOV_TRAVA:
                _RENOVANDO.discard(pessoa)
    _em_segundo_plano(_de_fundo("fundo:os-web-acomp-renovar", rodar))


def _de_fundo(nome: str, fn):
    """A releitura conta como FUNDO declarado no porteiro do Nexus (`nexus/casca/fracttal_conta.py`): espera a vez do fundo
    e cede a vaga a quem clica. Sem a declaração, a thread era clique, sem teto: no Raio-X de 03/11/2026, às 10h, foram 828
    pedidos ao Fracttal num minuto (a cota é 200 para a empresa toda), e o Acompanhamento, 1.851 pedidos em 49 cliques.
    Ninguém espera esta leitura (a tela mostra a cópia anterior). Sozinho (o oem), sem o contador, roda como antes."""
    try:
        from nexus.casca import fracttal_conta
    except Exception:                                   # noqa: BLE001 — sem o Nexus, sem o porteiro
        return fn
    return fracttal_conta.de_fundo(nome, fn)


def _ultimas(forcar: bool = False) -> tuple:
    """({nº: última observação}, {nº: quando foi finalizada}, {nº: status da última troca}, {nº: o ticket das
    observações, o da OS sem a subtarefa do ticket}, erro)."""
    try:
        if forcar:
            obs_store.listar(forcar=True)
        return (obs_store.ultima_por_os(), obs_store.finalizado_por_os(), obs_store.status_por_os(),
                obs_store.ticket_por_os(), obs_store.ticket_registrado_por_os(), "")
    except Exception as e:                              # noqa: BLE001 — sem o banco, o quadro sai; só o "dias sem" usa a chegada
        return {}, {}, {}, {}, {}, "Não consegui ler as observações no banco da Gridco (%s)." % str(e)[:120]


def _ler_quadro(forcar: bool = False, dono=None) -> tuple:
    try:
        return _dados(forcar, dono), None
    except api.FracttalError as e:
        if sessao.morta() or isinstance(e, api.SessionExpired):
            raise
        # o Atualizar que o Fracttal não respondeu fica com o quadro que já estava, com a hora dele (21/10/2026): a lista
        # pela metade não é guardada (`api._lista_pela_metade`). Até VELHA_MAX, como a abertura vencida
        idade, v = _guardado_com_idade(("acomp", dono or _dono()))
        if isinstance(v, dict) and idade < VELHA_MAX:
            return v, str(e)
        return {"linhas": [], "tickets": {}, "quando": ""}, str(e)


# Quem é o Responsável UFV de cada chamado (o supervisor da usina; Levi, 28/10/2026: "inclua o filtro Responsável UFV
# que é o supervisor da UFV"). O OS Creator não sabe: quem diz é o Nexus, pelo cadastro dele (o Responsável O&M da ficha
# da usina), e a ponte põe a função aqui ao criar o clone (`nexus/torres/chamados/ufv.py`). fn(cartões) -> {nº: nome}.
# Sozinho (o oem, o supervisório), sem a função: o filtro não aparece e o relatório não diz o supervisor.
RESPONSAVEL_UFV = None


def _com_responsavel_ufv(q: dict) -> None:
    cards = [c for col in q["colunas"].values() for c in col]
    ufv = {}
    if RESPONSAVEL_UFV is not None:
        try:
            ufv = RESPONSAVEL_UFV(cards) or {}
        except Exception:                               # noqa: BLE001 — sem o cadastro, o quadro sai sem o supervisor
            ufv = {}
    for c in cards:
        c["resp_ufv"] = str(ufv.get(c["folio"]) or "")
    q["opcoes"]["ufv"] = (sorted({c["resp_ufv"] for c in cards if c["resp_ufv"]}, key=aw._norm)
                          if RESPONSAVEL_UFV is not None else None)


# a Inspeção de garantia realizada sem administrativa viva ganha a dela (08/11/2026, `acomp_cadeia`; ligado desde então): a
# abertura do quadro a cria por trás, com a sessão de quem abriu (a credencial da empresa só lê), no máximo a cada
# ANDAR_A_CADA_S por processo: é o quadro que mostra essas OS, e a cota do Fracttal é da empresa
ANDAR_A_CADA_S = 10 * 60
_ANDOU = {"em": -1e9, "ultimo": None}


def _andar_junto() -> bool:
    if not acomp_cadeia.ligado():
        return False
    with _RENOV_TRAVA:
        if time.monotonic() - _ANDOU["em"] < ANDAR_A_CADA_S:
            return False
        _ANDOU["em"] = time.monotonic()
    jwt, email = sessao.jwt_atual(), sessao.email_atual()

    def rodar():
        try:
            with sessao.contexto(jwt, email):
                r = acomp_cadeia.criar_as_que_faltam()
            _ANDOU["ultimo"] = r
            if r.get("criadas"):
                log.info("Garantias: administrativas criadas para as Inspeções realizadas: %s", r["criadas"])
                _esquecer()                     # a próxima visita relê e mostra as novas em Chegaram
            for e in r.get("erros") or ():
                log.warning("Garantias: %s", e)
        except Exception:               # noqa: BLE001 — o quadro segue; a próxima abertura tenta de novo
            log.exception("Garantias: as administrativas que faltam não foram criadas")
    _em_segundo_plano(_de_fundo("fundo:os-web-acomp-cadeia", rodar))
    return True


def _montar(forcar: bool = False) -> dict:
    """O quadro como a tela mostra (o mesmo do Exportar relatório e do Exportar tabela)."""
    # as observações (banco da Gridco) vêm ao mesmo tempo que o Fracttal, e não depois dele (08/10/2026), e a conferência
    # de quem é a cópia (`_dono`) também
    with api._ExecutorComContexto(max_workers=1) as ex:
        f_obs = ex.submit(_ultimas, forcar)
        dono = _dono()
        idade, guardado = (None, None) if forcar else _guardado_com_idade(("acomp", dono))
        # vencido (30 min): abre com a leitura anterior e relê por trás, e a tela troca sozinha quando a nova chega
        # (`quadro_estado`). Mais velho que VELHA_MAX também (24/10/2026, Levi: a 1ª abertura do dia esperava ~40 s o
        # Fracttal), mas só para quem vê no Fracttal o mesmo total da cópia: a de ontem pode ser de outra visão. O
        # Atualizar lê na hora
        por_tras = guardado is not None and idade >= TTL_QUADRO and (idade < VELHA_MAX or _mesma_visao_da_velha(dono))
        if por_tras:
            d, erro = guardado, None
            _renovar_por_tras(dono)
        else:
            d, erro = _ler_quadro(forcar, dono)
        ultimas, fins, status, tickets_obs, tickets_reg, erro_obs = f_obs.result()
    try:
        tickets_pend = obs_store.ticket_pendente_por_os() if not erro_obs else {}
    except Exception:                                   # noqa: BLE001 — sem ele, o quadro mostra o da subtarefa
        tickets_pend = {}
    q = aw.montar_quadro(d["linhas"], d["tickets"], ultimas, aw.agora_brt(), fins, obs_lidas=not erro_obs,
                         status=status, tickets_obs=tickets_obs, tickets_reg=tickets_reg, tickets_pend=tickets_pend)
    _com_responsavel_ufv(q)
    _andar_junto()
    return {"q": q, "d": d, "erro": erro, "erro_obs": erro_obs, "por_tras": por_tras}


@bp.route("/chamados/acompanhamento")
@exige_sessao
def quadro():
    m = _montar(request.args.get("atualizar") == "1")
    return render_template("acomp.html", conta=_conta(), aba="criar", q=m["q"], quando=m["d"].get("quando") or "",
                           erro=m["erro"], erro_obs=m["erro_obs"], equipe=aw.equipe()[1], renovando=m["por_tras"],
                           status_geral=aw.STATUS_GERAL, pagina_os=_pagina_da_os(), admin=_admin_nexus(),
                           demandas=_demandas())


def _cartoes_do_quadro(q: dict) -> list:
    return [c for chave in ("chegou", "ticket", "fim") for c in q["colunas"][chave]]


def _observacoes():
    """Todas as observações do banco, com as edições e as exclusões (o relatório tira delas o histórico); None quando o
    banco não respondeu."""
    try:
        return obs_store.listar()
    except Exception:                                   # noqa: BLE001 — quem chama recusa o relatório
        return None


SEM_OBSERVACOES = ("Não consegui ler as observações no banco da Gridco agora: sem elas o relatório sairia sem o status "
                   "e sem as atualizações de cada chamado. Tente de novo em instantes.")


@bp.route("/chamados/acompanhamento/relatorio", methods=["POST"])
@exige_sessao
def relatorio():
    """O relatório dos chamados de garantia, para mandar ao cliente: desde 16/12/2026 a PÁGINA da analista de chamados
    (`relatorio_chamados.py`), um .html que abre sozinho, com o Exportar PDF e Excel dentro (Levi: "gerar relatórios
    exatamente nesse estilo aí [...] Dá para escolher qualquer cliente"). Uma página por cliente marcado; dois ou mais,
    num .zip; o "Todos os clientes" (`rc.VALOR_TODOS`) é uma página só, com a coluna Cliente. É o quadro que a tela
    mostra (sem ler o Fracttal de novo)."""
    from . import relatorio_chamados as rc
    clientes = list(dict.fromkeys(" ".join(str(x or "").split()) for x in (_corpo().get("clientes") or [])))
    clientes = [x for x in clientes if x]
    if not clientes:
        return _erro("Marque ao menos um cliente.")
    if rc.VALOR_TODOS in clientes:
        clientes = [None]
    # o relatório vai ao cliente: pela metade não sai (16/12/2026, a revisão: sem o banco das observações todo chamado
    # viraria "Sem status (novo)" e "Sem comentário registrado", e sem o Fracttal a página sairia vazia)
    m = _montar(False)
    cards = _cartoes_do_quadro(m["q"])
    if m["erro"] and not cards:
        return _erro("Não consegui ler o quadro no Fracttal agora (%s). Tente de novo em instantes." % m["erro"], 503)
    obs = None if m["erro_obs"] else _observacoes()
    if obs is None:
        return _erro(SEM_OBSERVACOES, 503)
    notas = {str(l.get("folio") or ""): l.get("note") or "" for l in m["d"].get("linhas") or []}
    hoje, logo = aw.agora_brt(), rc.logo_base64()
    arquivos = []
    for cli in clientes:
        d = rc.dados(cards, cli, hoje, obs, notas, m["d"].get("quando") or "")
        html = render_template("relatorio_chamados.html", d=d, logo=logo)
        arquivos.append(("Chamados em Garantia - %s - %s.html" % (rc.nome_de_arquivo(d["cliente"]),
                                                                  hoje.strftime("%d-%m-%Y")), html.encode("utf-8")))
    if len(arquivos) == 1:
        nome, corpo = arquivos[0]
        return send_file(io.BytesIO(corpo), mimetype="text/html", as_attachment=True, download_name=nome)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, corpo in arquivos:
            z.writestr(nome, corpo)
    buf.seek(0)
    return send_file(buf, mimetype="application/zip", as_attachment=True,
                     download_name="Chamados em Garantia - %s.zip" % hoje.strftime("%d-%m-%Y"))


@bp.route("/chamados/acompanhamento/tabela", methods=["POST"])
@exige_sessao
def tabela():
    """A tabela em Excel (Levi, 28/10/2026: "Em tabela, tem que ter a opção de Exportar tabela"): as linhas que a tela
    mostra com os filtros (os nºs vêm do navegador, na ordem dela), com as colunas da tabela e as que ajudam a planilha.
    O nº da OS de campo e o da inspeção entraram em 13/11/2026 (pedido da área de chamados: "a inspeção vinculada aparece
    nos cartões do quadro, mas não vem na exportação"), logo depois da OS: a cadeia que o cartão já lê da nota."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    folios = [str(x).strip() for x in (_corpo().get("folios") or []) if str(x).strip()]
    por = {c["folio"]: c for c in _cartoes_do_quadro(_montar(False)["q"])}
    linhas = [por[f] for f in folios if f in por]
    wb = Workbook()
    ws = wb.active
    ws.title = "Garantias"
    def num(v):
        v = str(v or "").strip()
        return int(v) if v.isdigit() else (v or None)
    ws.append(["OS", "Nº da OS de campo", "Nº da OS de inspeção", "Ativo", "Cliente", "Usina", "Responsável UFV",
               "Fornecedor", "Geral", "Status", "Ticket", "Situação", "Aberto há (dias)", "Sem atualização (dias)",
               "Responsável"])
    for c in linhas:
        ws.append([num(c["folio"]), num(c.get("os_campo")), num(c.get("inspecao")), c["ativo_nome"] or c["code"],
                   c["cliente"], c["usina"], c["resp_ufv"], c["marca"], c["geral"], c["status_ch"], c["ticket"],
                   c["situacao"], c["dias"], c["dias_sem"], c["responsavel"]])
    for x in ws[1]:
        x.font = Font(bold=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col, larg in zip("ABCDEFGHIJKLMNO", (9, 12, 13, 34, 18, 26, 24, 14, 11, 34, 26, 26, 12, 14, 24)):
        ws.column_dimensions[col].width = larg
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     as_attachment=True, download_name="Garantias - %s.xlsx" % aw.agora_brt().strftime("%d-%m-%Y"))


@bp.route("/chamados/acompanhamento/estado")
@exige_sessao
def quadro_estado():
    """A tela que abriu com a leitura anterior pergunta, de 5 em 5 s, se a nova já chegou (`acomp.js`): a hora da
    cópia de agora e se ela ainda está sendo relida. Não vai ao Fracttal (a conferência do `_dono` já está guardada)."""
    dono = _dono()
    _, v = _guardado_com_idade(("acomp", dono))
    with _RENOV_TRAVA:
        relendo = dono in _RENOVANDO
    return jsonify({"quando": (v or {}).get("quando") or "", "renovando": relendo})


def _mesma_visao_da_velha(dono) -> bool:
    """Quem abre vê no Fracttal o mesmo total de OS com a etiqueta CHAMADOS da cópia velha (mais de VELHA_MAX)? A cópia
    "TODOS" largada vale para quem chegar (`_dono`), e a de quem tem a visão restrita mostraria a outra pessoa o quadro
    errado (ou a dela, o de quem vê tudo). O total dela fica guardado por pessoa (`HS.mesma_visao`)."""
    _, v = _guardado_com_idade(("acomp_linhas", dono))
    if not isinstance(v, dict):
        return False
    de = (dt.date.today() - dt.timedelta(days=DIAS_BUSCA)).isoformat()
    return HS.mesma_visao(rotas._quem(), ("acomp", dono), lambda: api.total_chamados(de), guardado=v.get("total") or 0)


@bp.route("/em-breve/chamados")
@exige_sessao
def em_breve_antigo():
    """O hub apontava para o "em breve" até 27/09 — quem tiver a página aberta cai no quadro."""
    return redirect(url_for("os_web_acomp.quadro"))


def _linha_de(d: dict, folio: int):
    return next((l for l in d["linhas"] if str(l.get("folio")) == str(folio)), None)


def _nota_da_os(det: dict, linha: dict) -> str:
    for txt in (det.get("notas") or "", (linha or {}).get("note") or ""):
        if aw.MARCA_NOTA in str(txt):
            return str(txt)
    return str(det.get("notas") or (linha or {}).get("note") or "")


def _detalhe_enxuto(wid, pessoa=None) -> dict:
    """O detalhe da OS sem a solicitação, a OS pai e o cancelamento (`api.enxuta`): esta tela não mostra os três. O que
    o mouse parado sobre o cartão do quadro já pediu (`rotas.preparado`, 09/10/2026) vale, uma vez."""
    pronto = rotas.preparado(wid, "chamado", pessoa) if pessoa else None
    if pronto is not None:
        return pronto
    with api.enxuta("vinculos"):
        return api.get_os_detalhes(wid) or {}


def _os_mae(pai_id) -> dict:
    """O nº e o tipo da OS mãe ({folio, tipo}) para a cadeia da OS 3 que não a traz na nota. Fracttal que recusa: {} (a
    cadeia fica "—", a tela abre); a sessão morta sobe, como em qualquer leitura da tela."""
    try:
        with api.enxuta("vinculos"):
            return api.get_os_detalhes(pai_id) or {}
    except api.SessionExpired:
        raise
    except api.FracttalError:
        return {}


def _obs_do_os(folio) -> tuple:
    """(observações desta OS, erro) — do banco da Gridco."""
    try:
        return obs_store.do_os(folio), ""
    except Exception as e:                              # noqa: BLE001
        return [], "Não consegui ler as observações no banco da Gridco (%s)." % str(e)[:120]


def _lista_da_tela(dono) -> dict:
    """As linhas para a tela de um chamado, da cópia do `dono`: o quadro inteiro, se ainda vale; senão só as linhas
    (`_linhas`, sem os tickets). A tela só usa a linha desta OS e os "outros chamados" (nº, marca, ativo, chegada), e
    nada disso vem do ticket: reler os tickets de todas as OS só para abrir uma era o que levava 5,6 s com o quadro
    vencido.

    Vencida (3 min) e não velha demais (VELHA_MAX), a cópia serve NA HORA e se relê por trás, como no quadro (20/10/2026,
    Raio-X das 09:56: a tela de um chamado ficou 39 s relendo a lista, com as tarefas de todas as OS). O que muda na OS
    (a situação, o fim, o responsável) vem do detalhe, lido na hora (`_com_o_detalhe`)."""
    cheio = _guardado(("acomp", dono), TTL_QUADRO)
    if cheio is not None:
        return cheio
    linhas = _guardado(("acomp_linhas", dono), TTL_QUADRO)
    if linhas is not None:
        return linhas
    for chave in (("acomp", dono), ("acomp_linhas", dono)):
        idade, v = _guardado_com_idade(chave)
        if isinstance(v, dict) and idade < VELHA_MAX:
            _renovar_por_tras(dono)
            return v
    try:
        return _linhas(pessoa=dono)
    except api.FracttalError as e:
        if sessao.morta() or isinstance(e, api.SessionExpired):
            raise
        return {"linhas": [], "quando": ""}


def _com_o_detalhe(linha: dict, det: dict) -> dict:
    """A linha da lista (que pode ser da cópia de até VELHA_MAX, `_lista_da_tela`) com o que o detalhe da OS, lido agora,
    diz: a situação, o fim e o responsável. Responsável trocado: o id da lista sai, e a equipe é conferida pelo nome
    (`acomp_web.da_equipe`)."""
    out = dict(linha)
    if det.get("status_id"):
        out["status_id"] = det["status_id"]
        out["status"] = api.WO_STATUS.get(det["status_id"], out.get("status") or "")
    if det.get("data_fim"):
        out["data_fim"] = det["data_fim"]
    resp = " ".join(str(det.get("responsavel") or "").split())
    if resp and resp != " ".join(str(out.get("atribuido_a") or "").split()):
        out["atribuido_a"], out["id_atribuido"] = resp, None
    return out


def _wid_ja_lido(folio, dono):
    """O id da OS deste nº numa leitura anterior da cópia que a pessoa vê (a do `dono`), mesmo vencida (o id de um nº
    não muda). Com ele, o detalhe da OS vai ao Fracttal junto com a lista, e não depois dela."""
    for chave in (("acomp", dono), ("acomp_linhas", dono)):
        v = _guardado(chave)
        linha = _linha_de(v, folio) if v else None
        if linha and linha.get("id"):
            return linha["id"]
    return None


def _cartoes(d: dict, hoje) -> list:
    """Os cartões de todas as OS da leitura, para os "outros chamados" do mesmo ativo e da mesma OS de campo. Montados
    uma vez por leitura e guardados nela: ler de volta as notas de 80 OS custava ~0,2 s a cada chamado aberto, e o
    "outros" não mostra nada que mude de um minuto para o outro."""
    feitos = d.get("_cartoes")
    if feitos is None:
        tickets = d.get("tickets") or {}
        feitos = [aw.cartao(l, tickets.get(l.get("id"), ""), "", hoje) for l in d.get("linhas") or []]
        d["_cartoes"] = feitos
    return feitos


@bp.route("/chamados/acompanhamento/<int:folio>")
@exige_sessao
def detalhe(folio):
    """A tela de um chamado. A lista, o detalhe da OS e as observações vão ao mesmo tempo (Levi, 08/10/2026: "a tela que
    abre quando clica na OS está demorando"); o detalhe vem sem a solicitação e a OS pai, que esta tela não mostra."""
    pessoa = rotas._quem()
    with api._ExecutorComContexto(max_workers=2) as ex:
        f_obs = ex.submit(_obs_do_os, folio)
        dono = _dono(pessoa)
        talvez = _wid_ja_lido(folio, dono)
        f_det = ex.submit(_detalhe_enxuto, talvez, pessoa) if talvez else None
        d = _lista_da_tela(dono)
        linha = _linha_de(d, folio)
        wid = (linha or {}).get("id") or talvez or api._wo_id_por_folio(folio)
        if not wid:
            return render_template("erro.html", conta=_conta(), aba="criar",
                                   mensagem="Não achei a OS %s no Fracttal." % folio), 404
        det = None
        if f_det is not None and wid == talvez:
            det = f_det.result() or {}
            if det.get("folio") and str(det["folio"]) != str(folio):     # não deve acontecer: o id de um nº não muda
                det = None
        if det is None:
            det = _detalhe_enxuto(wid, pessoa)
        obs, erro_obs = f_obs.result()
    nota = _nota_da_os(det, linha)
    item = aw.item_do_ticket(det.get("subtarefas"))
    if item is not None:                    # o ticket lido agora vai ao quadro guardado (18/12/2026)
        _lembrar_ticket(wid, str(item.get("resposta") or "").strip())
    # o ticket gravado com o Fracttal fora (19/12/2026) vai à subtarefa agora, e até lá vale mais que ela
    pendente = obs_store.ticket_pendente(obs) if not erro_obs else ""
    if pendente:
        _levar_ticket_pendente(folio, wid, obs, item)
    # sem a subtarefa (ou com ela vazia), vale o ticket que a tela gravou nas observações (17/12/2026)
    ticket = pendente or str((item or {}).get("resposta") or "").strip() or obs_store.ticket_das_obs(obs)
    if linha is None:                                  # fora da lista (mais velha que DIAS_BUSCA): o mínimo do detalhe
        linha = {"id": wid, "folio": folio, "note": nota, "descricao": det.get("descricao"), "ativo": det.get("ativo"),
                 "status_id": 3 if det.get("data_fim") else 1, "atribuido_a": det.get("responsavel")}
    else:
        linha = _com_o_detalhe(linha, det)
    linha["criado_por"] = det.get("criado_por") or linha.get("criado_por") or ""     # Dados: "Criado por" (27/10/2026)
    hoje = aw.agora_brt()
    fim_tela = max((o["quando"] for o in obs if o["tipo"] == "finalizado"), default="")
    c = aw.cartao(dict(linha, note=nota), ticket, obs_store.ultima_atualizacao(obs), hoje, fim_tela,
                  status=_status_trocado(obs))
    n = aw.ler_nota(nota)
    # a OS 3 criada à mão sem a cadeia na nota (20/10/2026): a OS mãe do Fracttal entra no lugar. Só nesse caso há um
    # pedido a mais; a do App sempre traz a cadeia, e o id da mãe já vem no detalhe enxuto (`os_pai_id`)
    if not (n["os_campo"] or n["inspecao"]) and det.get("os_pai_id"):
        mae = _os_mae(det["os_pai_id"])
        c.update(aw.cadeia_pela_mae(n, mae.get("folio"), mae.get("tipo")))
    if not c["code"]:
        c["code"] = str(det.get("code") or "").strip()     # o ativo da própria OS, quando a nota não diz
    todos = _cartoes(d, hoje)
    # o local da falha (10/12/2026): o escolhido na tela; sem escolha, a sugestão pela nota, para confirmar
    local = al.escolhido(obs)
    sug = None if local is not None else al.sugerir(c, n, linha.get("descricao") or det.get("descricao") or "")
    return render_template("acomp_os.html", conta=_conta(), aba="criar", c=c, n=n, wid=wid, item=item, d=det,
                           local=local, sug_local=sug,
                           opcoes_local=al.opcoes(c, (local or sug or {}).get("locais") or ()),
                           outro_local=al.OUTRO,
                           tl=aw.linha_do_tempo(c, obs, n["historico"], _ajustes_hist(folio)), outros=aw.outros(c, todos),
                           canal=cs.CANAL.get(c["marca"], ""),
                           menos7=aw.menos_7d(n["data_falha"], hoje), copiar=aw.copiar_tudo(n["campos"]),
                           erro_obs=erro_obs, pode_gravar=ga.pode_gravar(), equipe=aw.equipe()[1],
                           opcoes_status=aw.STATUS_CHAMADO, pode_obs=_pode_mexer_obs().get("pode", True),
                           pagina_os=_pagina_da_os(),
                           # o modo "blocos" (11/11/2026): só o que é do chamado, dentro do Raio X da OS do Nexus
                           blocos=request.args.get("blocos") == "1")


def _status_trocado(obs):
    """O status da última troca entre as observações desta OS (None: nunca trocado)."""
    return next((str((o.get("extra") or {}).get("status") or "").strip() for o in reversed(obs or [])
                 if o.get("tipo") == "status"), None)


@bp.route("/chamados/acompanhamento/<int:folio>/preparar")
@exige_sessao
def preparar_chamado(folio):
    """O mouse parado sobre o cartão do quadro (Levi, 09/10/2026): o detalhe desta OS começa a ser lido por trás
    (`rotas.preparar`, enxuto, com o teto de lá). Só com o id que a cópia do quadro que a pessoa vê já leu (`_dono`):
    sem ele, nada, e o clique lê como sempre. O detalhe preparado segue sendo da pessoa (lido com a sessão dela)."""
    pessoa = rotas._quem()
    wid = _wid_ja_lido(folio, _dono(pessoa))
    return jsonify({"pedido": bool(wid) and rotas.preparar(pessoa, wid, "chamado")}), 202


# ── as três escritas ────────────────────────────────────────────────────────────────────────────────────────
def _corpo() -> dict:
    return request.get_json(silent=True) or {}


def _erro(msg, status=400):
    return jsonify({"erro": str(msg)}), status


def _sem_rede(e) -> bool:
    """O Fracttal fora do alcance do servidor: a conexão que nem abriu, a que caiu, o tempo esgotado. Não é a sessão vencida
    nem o Fracttal que respondeu recusando."""
    if isinstance(e, api.SessionExpired):
        return False
    return isinstance(e, (api.SemConexao, api.ConexaoCaiu)) or str(e).startswith("Erro de conexão")


def _os_da_copia(folio, wid) -> tuple:
    """(wid, detalhe mínimo) da OS pela lista central de OS guardada no servidor, sem pedido ao Fracttal; (None, None) se ela
    não tem a OS, ou tem com outro id. O detalhe traz só o que o status e o local conferem: o nº, a situação, o código do
    ativo e a nota (`da_copia`: a tela diz que a conferência foi pela cópia)."""
    import os_central
    r = os_central.atual().por_folio.get(str(folio))
    if r is None or (wid and int(r.id) != int(wid)):
        return None, None
    return int(r.id), {"folio": str(r.folio), "status_id": r.status_id, "code": r.code or "",
                       "notas": r.note or "", "da_copia": True}


def _os_conferida(folio: int, wid, copia_sem_rede: bool = False) -> tuple:
    """(wid, detalhe) — o id que o navegador mandou tem de ser o DESTA OS. Sem conferir, um id trocado gravaria o ticket
    na OS de outro chamado.

    `copia_sem_rede` (19/12/2026, o print do Status do chamado com "[Errno 101] Network is unreachable"): para o que grava SÓ
    no banco da Gridco (o status, o local da falha), o Fracttal fora do alcance não impede a gravação: a OS é conferida pela
    lista central guardada (`_os_da_copia`). Sem a OS nela, vale o erro do Fracttal."""
    try:
        wid = int(wid or 0)
    except (TypeError, ValueError):
        wid = 0
    try:
        wid = wid or api._wo_id_por_folio(folio)
        if not wid:
            return None, None
        det = _detalhe_enxuto(wid)                     # a conferência não usa a solicitação nem a OS pai
    except api.FracttalError as e:
        if not (copia_sem_rede and _sem_rede(e)):
            raise
        achado = _os_da_copia(folio, wid)
        if achado[0] is None:
            raise
        log.warning("Fracttal fora do alcance (%s): a OS %s foi conferida pela lista guardada", str(e)[:120], folio)
        return achado
    if str(det.get("folio") or "") != str(folio):
        return None, None
    return wid, det


AVISO_DA_COPIA = " O Fracttal não respondeu agora: conferi a OS pela lista guardada no Nexus."
TICKET_PENDENTE = ("O Fracttal não respondeu agora: o ticket ficou gravado nas observações do Nexus, já aparece no quadro e "
                   "vai para a subtarefa da OS %s no Fracttal sozinho, na próxima vez que alguém abrir este chamado.")


def _ticket_pendente(folio, wid, novo, det=None):
    """O ticket gravado com o Fracttal fora do alcance (19/12/2026): uma observação do tipo ticket com o nº e a marca
    `pendente_fracttal` no banco da Gridco. O quadro, a página e o Raio X o mostram por cima da subtarefa
    (`obs_store.ticket_pendente`), e a próxima abertura do chamado o leva ao Fracttal (`_levar_ticket_pendente`)."""
    obs, erro = _obs_do_os(folio)
    if erro:
        return _erro(erro + " O Fracttal também não respondeu: o ticket não foi gravado.", 502)
    antigo = obs_store.ticket_pendente(obs) or obs_store.ticket_registrado(obs)
    if antigo == novo and obs_store.ticket_pendente(obs):
        return jsonify({"ok": True, "ticket": novo, "mensagem": "O ticket já era este.", "aviso": ""})
    if not wid or not det:
        wid, det = _os_da_copia(folio, wid)
    nome, email = _quem()
    try:
        obs_store.adicionar(folio, aw.texto_ticket(novo, antigo), "ticket", ativo=(det or {}).get("code") or "",
                            quem=nome, email=email, extra={"ticket": novo, "pendente_fracttal": True})
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except (requests.RequestException, ValueError) as e:
        return _erro("O Fracttal não respondeu e o ticket não entrou no banco da Gridco: %s" % str(e)[:160], 502)
    if wid:
        _ajustar(wid, ticket=novo)
    return jsonify({"ok": True, "ticket": novo, "aviso": "", "pendente": True, "mensagem": TICKET_PENDENTE % folio})


def _levar_ticket_pendente(folio, wid, obs, item=None) -> str:
    """Leva ao Fracttal o ticket gravado com ele fora (`_ticket_pendente`), quando o chamado é aberto e o Fracttal responde.
    Devolve o nº levado, ou "" (nada pendente, ou não deu: fica para a próxima abertura). Só lê o Fracttal se HÁ pendente:
    a abertura de sempre não faz pedido a mais. A OS sem a subtarefa do ticket fecha a pendência só no banco (o nº já mora
    nas observações, como na `_ticket_nas_observacoes`). Gravar o mesmo valor de novo não muda nada no Fracttal: se a 1ª
    gravação chegou lá e só a resposta se perdeu, levar de novo é seguro."""
    pend = obs_store.ticket_pendente(obs)
    if not pend or not wid:
        return ""
    try:
        if item is None:
            item = aw.item_do_ticket((_detalhe_enxuto(wid) or {}).get("subtarefas"))
        com_subtarefa = bool(item and item.get("id_form_item") and item.get("id_tarefa"))
        if com_subtarefa and str(item.get("resposta") or "").strip() != pend:
            api.salvar_subtarefas(wid, item["id_tarefa"], [{"id_form_item": item["id_form_item"], "valor": pend,
                                                           "tipo": item.get("tipo_id") or 1}])
        nome, email = _quem()
        texto = ("Ticket %s levado ao Fracttal (gravado antes com o Fracttal fora do alcance)." % pend if com_subtarefa
                 else "Ticket %s fica nas observações (a OS não tem a subtarefa do ticket no Fracttal)." % pend)
        obs_store.adicionar(folio, texto, "ticket", quem=nome, email=email,
                            extra={"ticket": pend, "levado_ao_fracttal": com_subtarefa})
        _lembrar_ticket(wid, pend)
        return pend
    except Exception:                                   # noqa: BLE001 — a página abre; a próxima abertura tenta de novo
        log.warning("o ticket pendente da OS %s não foi ao Fracttal agora", folio, exc_info=True)
        return ""


def _anotar(folio, texto, tipo, det) -> str:
    """A anotação automática (ticket, finalizado). Falhar aqui NÃO desfaz o que já foi gravado no Fracttal: vira aviso."""
    nome, email = _quem()
    try:
        obs_store.adicionar(folio, texto, tipo, ativo=(det or {}).get("code") or "", quem=nome, email=email)
        return ""
    except Exception as e:                              # noqa: BLE001
        return "A anotação automática não entrou no banco da Gridco: %s" % str(e)[:160]


@bp.route("/api/acomp/sem_etiqueta")
@exige_sessao
def api_sem_etiqueta():
    """As OS de acompanhamento no nome de quem está logado sem a etiqueta CHAMADOS (17/12/2026, `aw.falta_etiqueta`): o
    número que o quadro mostra e o link do Histórico já filtrado nelas. Levi: "Ela abre o histórico, já vem filtrado, e ela
    coloca a etiqueta chamados [...] E aí vai aparecer para ela nas garantias." A leitura é a do Histórico (`rotas.ler_lista`:
    Atribuídas a mim, a janela do quadro, só em processo e em verificação, filtrados no Fracttal), a MESMA que o link abre:
    o clique não lê de novo. O quadro pede depois de abrir, e não espera por ela. Sem a leitura, não sai número (um número
    pela metade diria "nenhuma" a quem tem)."""
    hoje = aw.agora_brt().date()
    de, ate = (hoje - dt.timedelta(days=DIAS_BUSCA)).isoformat(), hoje.isoformat()
    try:
        lista, linhas, _info, erro = rotas.ler_lista("atribuidas", None, None, de, ate, [1, 2])
    except Exception as e:                              # noqa: BLE001 — o número é um aviso: sem ele, o quadro segue
        lista, linhas, erro = None, [], str(e)[:160]
    if erro or lista is None:
        return jsonify({"ok": False, "erro": erro or "sem a lista"})
    folios = [str(l.get("folio") or "") for l in linhas if aw.falta_etiqueta(l)]
    url = "/os/historico?" + urlencode([("modo", "atribuidas"), ("de", de), ("ate", ate),
                                        ("status", api.WO_STATUS[1]), ("status", api.WO_STATUS[2]),
                                        ("sem_etiqueta", "1")])
    return jsonify({"ok": True, "n": len(folios), "folios": folios, "url": url})


def _ticket_nas_observacoes(folio, wid, novo, det):
    """A OS sem a subtarefa do ticket no Fracttal (17/12/2026, a OS 20960, criada à mão sem o modelo; até aqui a gravação
    parava em "não tem a subtarefa do nº do ticket"). Levi: "Se não tiver subtarefa, vai entrar como observação, mas tem
    que entrar de alguma forma." O nº fica numa observação do tipo ticket no banco da Gridco, com ele em `extra.ticket`, e
    o quadro, a página do chamado e o Raio X o leem de lá (`obs_store.ticket_das_obs`). Aqui a observação É o registro:
    sem o banco, a gravação falha e diz."""
    obs, erro = _obs_do_os(folio)
    if erro:
        return _erro(erro, 502)
    antigo = obs_store.ticket_das_obs(obs)
    if antigo == novo:
        return jsonify({"ok": True, "ticket": novo, "mensagem": "O ticket já era este.", "aviso": ""})
    nome, email = _quem()
    try:
        obs_store.adicionar(folio, aw.texto_ticket(novo, antigo), "ticket", ativo=(det or {}).get("code") or "",
                            quem=nome, email=email, extra={"ticket": novo, "sem_subtarefa": True})
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except (requests.RequestException, ValueError) as e:
        return _erro("O ticket não entrou no banco da Gridco: %s" % str(e)[:160], 502)
    _ajustar(wid, ticket=novo)
    return jsonify({"ok": True, "ticket": novo, "aviso": "",
                    "mensagem": "Ticket gravado nas observações da OS %s (ela não tem a subtarefa do ticket no "
                                "Fracttal)." % folio})


@bp.route("/api/acomp/<int:folio>/ticket", methods=["POST"])
@exige_sessao
def api_ticket(folio):
    c = _corpo()
    novo = " ".join(str(c.get("ticket") or "").split())
    if not novo:
        return _erro("Escreva o nº do ticket ou do protocolo.")
    if len(novo) > 120:
        return _erro("O nº do ticket passa de 120 caracteres.")
    # O Fracttal fora do alcance (19/12/2026, o print com "[Errno 101] Network is unreachable"): o ticket fica no banco da
    # Gridco, pendente, e vai à subtarefa na próxima abertura do chamado (`_ticket_pendente`, `_levar_ticket_pendente`).
    try:
        wid, det = _os_conferida(folio, c.get("wid"))
    except api.FracttalError as e:
        if not _sem_rede(e):
            raise
        return _ticket_pendente(folio, c.get("wid"), novo)
    if not wid:
        return _erro("Não achei a OS %s no Fracttal." % folio, 404)
    item = aw.item_do_ticket(det.get("subtarefas"))
    if not item or not item.get("id_form_item") or not item.get("id_tarefa"):
        return _ticket_nas_observacoes(folio, wid, novo, det)
    antigo = str(item.get("resposta") or "").strip()
    if antigo == novo:
        return jsonify({"ok": True, "ticket": novo, "mensagem": "O ticket já era este.", "aviso": ""})
    try:
        api.salvar_subtarefas(wid, item["id_tarefa"], [{"id_form_item": item["id_form_item"], "valor": novo,
                                                       "tipo": item.get("tipo_id") or 1}])
    except api.FracttalError as e:
        if not _sem_rede(e):
            raise
        return _ticket_pendente(folio, wid, novo, det)
    _ajustar(wid, ticket=novo)                  # a volta ao quadro mostra o ticket sem reler o Fracttal (20/10/2026)
    aviso = _anotar(folio, aw.texto_ticket(novo, antigo), "ticket", det)
    return jsonify({"ok": True, "ticket": novo, "mensagem": "Ticket gravado na OS %s." % folio, "aviso": aviso})


@bp.route("/api/acomp/<int:folio>/status", methods=["POST"])
@exige_sessao
def api_status(folio):
    """Troca o status do chamado (27/10/2026, Levi: "Gostaria de poder mudar os status, pode ter essas opções"): uma
    linha no banco da Gridco, como as observações, com quem e quando; não vai ao Fracttal. Só da lista
    (`acomp_web.STATUS_CHAMADO`) ou "" (sem status), e só no chamado aberto: o finalizado fica com o que tinha."""
    c = _corpo()
    novo = " ".join(str(c.get("status") or "").split())
    if novo and novo not in aw.STATUS_CHAMADO:
        return _erro("Status fora da lista: %s." % novo)
    wid, det = _os_conferida(folio, c.get("wid"), copia_sem_rede=True)   # grava só no banco: o Fracttal fora não impede
    if not wid:
        return _erro("Não achei a OS %s no Fracttal." % folio, 404)
    if det.get("status_id") in (2, 3, 4):
        return _erro("O chamado da OS %s já foi finalizado: o status fica como estava." % folio)
    obs, erro = _obs_do_os(folio)
    if erro:
        return _erro(erro, 502)
    atual = aw.status_atual(_status_trocado(obs), aw.ler_nota(_nota_da_os(det, None)))
    if novo == atual:
        return jsonify({"ok": True, "status": novo, "mensagem": "O status já era este."})
    nome, email = _quem()
    try:
        obs_store.adicionar(folio, ("Status: %s" % novo) if novo else "Status retirado", "status",
                            ativo=det.get("code") or "", quem=nome, email=email, extra={"status": novo})
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except requests.RequestException as e:
        return _erro("O banco da Gridco não respondeu: %s" % str(e)[:160], 502)
    return jsonify({"ok": True, "status": novo,
                    "mensagem": "Status gravado." + (AVISO_DA_COPIA if det.get("da_copia") else "")})


@bp.route("/api/acomp/<int:folio>/local", methods=["POST"])
@exige_sessao
def api_local(folio):
    """Grava o local da falha (10/12/2026, Levi: "tem que ter a opção de escolher onde foi a falha"): uma linha no banco
    da Gridco, como o status, com quem e quando; não vai ao Fracttal. Um ou mais da lista (`acomp_local.LOCAIS`), o
    "Outro" com o texto, ou nenhum (retirado). No chamado aberto e no finalizado (completar o dado depois vale); na OS
    cancelada, não."""
    c = _corpo()
    try:
        locais, outro = al.limpar(c.get("locais") if isinstance(c.get("locais"), list) else [], c.get("outro"))
    except ValueError as e:
        return _erro(e)
    wid, det = _os_conferida(folio, c.get("wid"), copia_sem_rede=True)   # grava só no banco, como o status
    if not wid:
        return _erro("Não achei a OS %s no Fracttal." % folio, 404)
    if _status_int(det.get("status_id")) == 4:
        return _erro("A OS %s foi cancelada: o local da falha não se grava." % folio)
    obs, erro = _obs_do_os(folio)
    if erro:
        return _erro(erro, 502)
    atual = al.escolhido(obs)
    # o mesmo de antes não grava de novo; o do levantamento confirmado por uma pessoa grava, e vira escolha dela
    if atual is not None and (atual["locais"], atual["outro"], atual["por"]) == (locais, outro, "tela"):
        return jsonify({"ok": True, "texto": atual["texto"], "mensagem": "O local já era este."})
    nome, email = _quem()
    txt = al.texto(locais, outro)
    try:
        obs_store.adicionar(folio, ("Local da falha: %s" % txt) if locais else "Local da falha retirado", "local",
                            ativo=det.get("code") or "", quem=nome, email=email,
                            extra={"locais": locais, "outro": outro})
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except requests.RequestException as e:
        return _erro("O banco da Gridco não respondeu: %s" % str(e)[:160], 502)
    return jsonify({"ok": True, "texto": txt,
                    "mensagem": "Local da falha gravado." + (AVISO_DA_COPIA if det.get("da_copia") else "")})


# Quem pode editar e excluir as observações (29/10/2026, Levi: "qualquer um que é ADM ou do setor de chamados"): o
# Nexus decide e põe no pedido, `request.environ["os_web.obs_chamados"]` = {"pode": bool, "aviso": str}
# (`ponte.obs_chamados`). Sem a chave (o OS Creator sozinho, o oem), fica aberto, como a Área PCM.
OBS_CHAMADOS = "os_web.obs_chamados"
AVISO_OBS = "Editar e excluir observações em Garantias é do setor Performance e dos administradores do Nexus."


# Onde a OS abre na tela do chamado (09/11/2026, Levi: o mesmo desenho da página da OS da Engenharia, com os anexos, as
# tarefas e as subtarefas): o Nexus põe no pedido {"os": o começo do endereço da página, "volta": o começo da volta para
# o chamado} (`ponte.pagina_da_os`). Sem a chave (o OS Creator sozinho), a OS abre o card do OS Creator, como antes.
PAGINA_DA_OS = "os_web.pagina_da_os"


def _pagina_da_os():
    v = request.environ.get(PAGINA_DA_OS)
    return v if isinstance(v, dict) and v.get("os") else None


# A equipe de chamados pela tela (16/11/2026, `acomp_equipe`): só o administrador do Nexus escolhe a pessoa e passa as
# abertas para ela. O Nexus põe no pedido `request.environ["os_web.admin_nexus"]` (`ponte.encaminhar`); sem a chave (o OS
# Creator sozinho) ninguém troca por aqui, e a equipe segue a do .env.
ADMIN_NEXUS = "os_web.admin_nexus"
# a demanda de cada chamado (24/11/2026): {nº: {"texto", "tom"}}, posta pelo Nexus (`ponte.demandas_chamados`); sem a
# chave (o OS Creator sozinho), os cartões não dizem nada
DEMANDAS = "os_web.demandas_chamados"


def _demandas() -> dict:
    v = request.environ.get(DEMANDAS)
    return v if isinstance(v, dict) else {}


def _admin_nexus() -> bool:
    return request.environ.get(ADMIN_NEXUS) is True


# a Nova OS de acompanhamento (07/12/2026): o chamado que chegou por Teams ou WhatsApp, só com a OS de origem conferida no
# Fracttal (a regra e os motivos de recusa em `acomp_nova`)
@bp.route("/api/acomp/nova/conferir")
@exige_sessao
def api_nova_conferir():
    r = acomp_nova.conferir(request.args.get("os"))
    if r.get("erro"):
        return _erro(r["erro"], 422)
    return jsonify({k: v for k, v in r.items() if not k.startswith("_")})


@bp.route("/api/acomp/nova", methods=["POST"])
@exige_sessao
def api_nova():
    r = acomp_nova.criar(_corpo())
    if r.get("erro"):
        return _erro(r["erro"], 422)
    _esquecer()                                 # a próxima abertura do quadro relê e mostra a nova em Chegaram
    return jsonify(dict(r, mensagem="OS %s de acompanhamento criada, ligada à OS %s." % (r["folio"], r["origem"])))


@bp.route("/api/acomp/equipe")
@exige_sessao
def api_equipe():
    rid, nome = aw.equipe()
    return jsonify({"id": rid, "nome": nome, "pela_tela": acomp_equipe.atual() is not None, "lote": acomp_equipe.lote(),
                    "pode": _admin_nexus()})


@bp.route("/api/acomp/equipe", methods=["POST"])
@exige_sessao
def api_equipe_gravar():
    """Grava a pessoa da equipe de chamados e, com `passar`, troca o responsável dos chamados abertos do quadro para ela,
    por trás (o `acomp_equipe.passar`): a tela acompanha pelo GET."""
    if not _admin_nexus():
        return _erro("Só o administrador do Nexus troca a equipe de chamados.", 403)
    c = _corpo()
    try:
        reg = acomp_equipe.gravar(c.get("id_personnel"), c.get("nome"), quem=_quem()[0])
    except ValueError as e:
        return _erro(e)
    total = 0
    if c.get("passar"):
        cartoes = acomp_equipe.a_passar(_cartoes_do_quadro(_montar()["q"]), reg["nome"])
        total = len(cartoes)
        if cartoes and not acomp_equipe.comecar(total, reg["nome"]):
            return _erro("Já há uma passagem de chamados em andamento: espere ela terminar.", 409)
        if cartoes:
            jwt, email = sessao.jwt_atual(), sessao.email_atual()

            def rodar():
                with sessao.contexto(jwt, email):
                    r = acomp_equipe.passar(cartoes, reg["id"], api.mudar_responsavel)
                log.info("Garantias: %s de %s chamados passados para a equipe nova (%s erros)", r["feitas"], r["total"],
                         len(r["erros"]))
                _esquecer()                     # o quadro relê e mostra os nomes novos
            _em_segundo_plano(_de_fundo("fundo:os-web-acomp-equipe", rodar))
    _esquecer()
    return jsonify({"ok": True, "id": reg["id"], "nome": reg["nome"], "passar": total,
                    "mensagem": "A equipe de chamados agora é %s.%s" % (
                        reg["nome"], (" Passando %d chamado%s aberto%s para ela." % (total, "" if total == 1 else "s",
                                                                                     "" if total == 1 else "s"))
                        if total else "")})


def _pode_mexer_obs() -> dict:
    v = request.environ.get(OBS_CHAMADOS)
    return v if isinstance(v, dict) else {"pode": True, "aviso": ""}


def _obs_em_vigor(folio, id_obs):
    """A observação desta OS como a tela mostra (a excluída não está), ou None."""
    lista = obs_store.vigentes(obs_store.listar())
    return next((x for x in lista if x["id"] == str(id_obs) and x["os"] == str(folio)), None)


def _mexer_obs(folio, id_obs, tipo, texto):
    p = _pode_mexer_obs()
    if not p.get("pode", True):
        return _erro(p.get("aviso") or AVISO_OBS, 403)
    if str(id_obs).startswith("h-"):
        return _mexer_historico(folio, str(id_obs), tipo, texto)
    try:
        x = _obs_em_vigor(folio, id_obs)
    except Exception as e:                              # noqa: BLE001 — sem o banco, nada muda
        return _erro("Não consegui ler as observações no banco da Gridco: %s" % str(e)[:160], 502)
    if x is None:
        return _erro("Não achei esta observação na OS %s (já foi excluída?)." % folio, 404)
    if x["tipo"] not in obs_store.EDITAVEIS:
        return _erro("Só a observação escrita muda; a automática (ticket, status, finalizado) fica como está.")
    nome, email = _quem()
    try:
        obs_store.adicionar(folio, texto, tipo, ativo=x.get("ativo") or "", quem=nome, email=email,
                            extra={"de": x["id"]})
    except ValueError as e:
        return _erro(e)
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except requests.RequestException as e:
        return _erro("O banco da Gridco não respondeu: %s" % str(e)[:160], 502)
    atividade = _desfazer_atividade(folio, _corpo().get("wid"), x) if tipo == "exclusao" else {}
    return jsonify({"ok": True, "atividade": atividade})


def _mexer_historico(folio, chave, tipo, texto):
    """Edita ou exclui uma linha do histórico importado na nota da retroativa (29/10/2026, Levi: "não foi viu" no clique
    numa delas): a linha vem da nota da OS no Fracttal, que não muda; o ajuste fica no banco do Nexus, por cima dela
    (`chamados_obs_store.ajustes_do_historico`). A chave tem de estar na nota de agora e a linha não pode estar excluída."""
    try:
        wid = _wid_ja_lido(folio, _dono()) or api._wo_id_por_folio(folio)
        det = _detalhe_enxuto(wid) if wid else {}
    except api.FracttalError as e:
        if isinstance(e, api.SessionExpired):
            raise
        return _erro("Não consegui ler a OS %s no Fracttal: %s" % (folio, str(e)[:160]), 502)
    if not det or str(det.get("folio") or "") != str(folio):
        return _erro("Não achei a OS %s no Fracttal." % folio, 404)
    chaves = {aw.chave_do_historico(h) for h in aw.ler_nota(_nota_da_os(det, None))["historico"]}
    try:
        ajustes = obs_store.ajustes_do_historico(obs_store.listar(), folio)
    except Exception as e:                              # noqa: BLE001 — sem o banco, nada muda
        return _erro("Não consegui ler as observações no banco da Gridco: %s" % str(e)[:160], 502)
    if chave not in chaves or (ajustes.get(chave) or {}).get("tipo") == "exclusao":
        return _erro("Não achei esta linha no histórico da OS %s (já foi excluída?)." % folio, 404)
    nome, email = _quem()
    try:
        obs_store.adicionar(folio, texto, tipo, ativo=det.get("code") or "", quem=nome, email=email, extra={"de": chave})
    except ValueError as e:
        return _erro(e)
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except requests.RequestException as e:
        return _erro("O banco da Gridco não respondeu: %s" % str(e)[:160], 502)
    return jsonify({"ok": True})


def _ajustes_hist(folio) -> dict:
    try:
        return obs_store.ajustes_do_historico(obs_store.listar(), folio)
    except Exception:                                   # noqa: BLE001 — sem o banco, o histórico sai como veio na nota
        return {}


@bp.route("/api/acomp/<int:folio>/obs/<id_obs>/editar", methods=["POST"])
@exige_sessao
def api_obs_editar(folio, id_obs):
    """Edita uma observação escrita: uma linha nova (`edicao`); a original fica no banco."""
    return _mexer_obs(folio, id_obs, "edicao", _corpo().get("texto"))


@bp.route("/api/acomp/<int:folio>/obs/<id_obs>/excluir", methods=["POST"])
@exige_sessao
def api_obs_excluir(folio, id_obs):
    """Exclui uma observação escrita da tela: uma linha nova (`exclusao`); a original fica no banco."""
    return _mexer_obs(folio, id_obs, "exclusao", "Observação excluída")


@bp.route("/api/acomp/<int:folio>/obs", methods=["POST"])
@exige_sessao
def api_obs(folio):
    c = _corpo()
    nome, email = _quem()
    primeira = _primeira_obs(folio)
    try:
        reg = obs_store.adicionar(folio, c.get("texto"), "obs", ativo=str(c.get("ativo") or ""), quem=nome, email=email)
    except ValueError as e:
        return _erro(e)
    except ga.SemCredencial as e:
        return _erro(e, 403)
    except requests.RequestException as e:
        return _erro("O banco da Gridco não respondeu: %s" % str(e)[:160], 502)
    atividade = _iniciar_atividade(folio, c.get("wid"), _quando(reg.get("quando"))) if primeira else {}
    return jsonify({"ok": True, "entrada": dict(aw.entrada(reg), novo=True), "atividade": atividade})


# ── a atividade do chamado no Fracttal: começa no 1º comentário e termina na finalização (15/11/2026) ──────────────────
# Levi: "quando tivesse o primeiro comentário, a data e hora do primeiro comentário entraria como início da atividade do
# chamado, se tiver só um ativo"; no quiz, "fim na finalização" e "também os abertos". O 1º comentário escrito aqui liga o
# cronômetro da tarefa (o mesmo do Iniciar da página da OS), com a hora dele. O Finalizar encerra a atividade antes de
# concluir a OS; o chamado que chegou à finalização sem atividade (os abertos de antes desta regra) ganha o registro
# inteiro ali: início no 1º comentário, fim na finalização.
# O RISCO, dito ao Levi antes da escolha: no Fracttal a atividade é de quem a iniciou, só ela encerra, e a OS com atividade
# aberta não conclui (o `work_orders_recalculate` recusa; o caso da OS 10215, em `os_execucao.fechar_execucoes_abertas`).
# Se outra pessoa finalizar, o Finalizar diz de quem é a atividade em vez de tentar concluir.
def _primeira_obs(folio) -> bool:
    """Ainda não há comentário escrito nesta OS? Sem o banco, não (a atividade não começa por engano)."""
    try:
        return not any(x["tipo"] == "obs" and x["os"] == str(folio) for x in obs_store.vigentes(obs_store.listar()))
    except Exception:                                   # noqa: BLE001 — sem saber, não se inicia nada
        return False


def _primeiro_comentario(folio):
    """O datetime do 1º comentário escrito da OS (a versão em vigor), ou None."""
    try:
        qs = [_quando(x.get("quando")) for x in obs_store.vigentes(obs_store.listar())
              if x["tipo"] == "obs" and x["os"] == str(folio)]
    except Exception:                                   # noqa: BLE001
        return None
    qs = [q for q in qs if q is not None]
    return min(qs) if qs else None


def _quando(v):
    import datetime as _dt
    try:
        d = _dt.datetime.fromisoformat(str(v or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=aw.BRT)


def _tarefa_unica(det):
    """O id da tarefa da OS de UM ativo (uma tarefa), ou None: a regra é só para um ativo. Sai do detalhe que a conferência
    da OS já leu (`_os_conferida`), sem outro pedido: o `_ids_tarefas_da_os` lia também as imagens, e o Finalizar tem a
    guarda dos pedidos a mais (`test_finalizar_e_executar_sem_pedido_a_toa`)."""
    ts = [t for t in ((det or {}).get("tarefas") or []) if isinstance(t, dict) and str(t.get("id") or "").isdigit()]
    return int(ts[0]["id"]) if len(ts) == 1 else None


def _hora(d) -> str:
    return d.astimezone(aw.BRT).strftime("%d/%m às %H:%M") if d else ""


def _iniciar_atividade(folio, wid, quando) -> dict:
    """O 1º comentário liga a atividade da tarefa, com a hora dele. → {"ok", "mensagem"} ou {"aviso"}; {} quando não se
    aplica (várias tarefas, a atividade que já começou). Nunca levanta: o comentário já está gravado."""
    try:
        wid, det = _os_conferida(folio, wid)
        tid = _tarefa_unica(det) if wid else None
        if tid is None or quando is None:
            return {}
        if (api.execucao_atual(tid) or {}).get("estado") != "parada" or api.historico_execucao(tid):
            return {}                                   # já começou (pela página da OS, pelo App ou no Fracttal)
        res = api.iniciar_execucao(tid, quando)
        if not (isinstance(res, dict) and res.get("ok")):
            return {"aviso": "O comentário foi salvo, mas o Fracttal não iniciou a atividade: %s"
                             % str((res or {}).get("erro") or "sem resposta").replace("_", " ")[:160]}
        if (api.execucao_atual(tid) or {}).get("estado") != "rodando":
            return {"aviso": "O comentário foi salvo, mas a atividade não ficou em andamento no Fracttal. Confira na página "
                             "da OS."}
        lista_central.mudou(wid)
        return {"ok": True, "mensagem": "Atividade iniciada no Fracttal em %s (o 1º comentário)." % _hora(quando)}
    except api.SessionExpired:
        raise
    except Exception as e:                              # noqa: BLE001 — o comentário fica; a atividade, não
        log.warning("Garantias: a atividade da OS %s não iniciou no 1º comentário (%s)", folio, type(e).__name__)
        return {"aviso": "O comentário foi salvo, mas não consegui iniciar a atividade no Fracttal (%s)." % type(e).__name__}


# O COMENTÁRIO APAGADO (Levi, 15/11/2026: "quero que você pense também na possibilidade de quando o comentário for
# apagado"). Mexer na atividade rodando é o perigo que o App de Campo conhece (a tarefa órfã, com status de andamento e
# nenhuma execução, que travou fechamentos em 08/2026): o registro aberto não se edita sem encerrar. Por isso:
# - apagou o 1º comentário e ficaram outros: a atividade segue; na finalização, o início passa para o 1º comentário que
#   ficou valendo (o registro já encerrado se edita: `_inicio_pelo_comentario`);
# - apagou e não sobrou comentário: a atividade iniciada por ele é desfeita na hora, encerrada e apagada, e a tarefa volta a
#   "não iniciada" (provado no TESTE - PA em 15/11/2026, OS 19580: o `work_orders_tasks_execution_delete` no registro
#   encerrado deixa a tarefa NO_STARTED, sem execução; iniciar de novo e concluir funcionam depois). O próximo comentário
#   inicia de novo;
# - a atividade que não nasceu de comentário (o início não bate com a hora de nenhum) o Nexus não mexe.
def _comentarios(folio, so_em_vigor: bool) -> list:
    """Os datetimes dos comentários escritos da OS: os em vigor, ou todos os que já existiram (os apagados também)."""
    lista = obs_store.listar()
    linhas = obs_store.vigentes(lista) if so_em_vigor else lista
    qs = [_quando(x.get("quando")) for x in linhas if x.get("tipo") == "obs" and str(x.get("os")) == str(folio)]
    return sorted(q for q in qs if q is not None)


def _bate(d1, d2, folga=90) -> bool:
    return d1 is not None and d2 is not None and abs((d1 - d2).total_seconds()) <= folga


def _desfazer_atividade(folio, wid, apagado) -> dict:
    """O comentário `apagado` saiu: sem outro comentário em vigor, desfaz a atividade que ele iniciou. → {"mensagem"},
    {"aviso"} ou {} (nada a fazer). Nunca levanta: a exclusão já está gravada."""
    try:
        # pelo id, e não pela hora (dois comentários no mesmo segundo); a lista pode ainda não ter a exclusão recém-gravada
        restam = [x for x in obs_store.vigentes(obs_store.listar())
                  if x.get("tipo") == "obs" and str(x.get("os")) == str(folio) and x.get("id") != apagado.get("id")]
        if restam:
            return {}                                   # ficou comentário: o início se acerta na finalização
        wid, det = _os_conferida(folio, wid)
        tid = _tarefa_unica(det) if wid else None
        if tid is None:
            return {}
        regs = [e for e in (api.historico_execucao(tid) or []) if isinstance(e, dict) and e.get("id")]
        ini = _quando(regs[0].get("initial_date")) if len(regs) == 1 else None
        if ini is None or not any(_bate(ini, q) for q in _comentarios(folio, False)):
            return {}                                   # não nasceu de comentário (ou já houve outras): não mexe
        est = (api.execucao_atual(tid) or {}).get("estado") or "parada"
        if est == "pausada":
            api.retomar_execucao(tid)
        if est in ("rodando", "pausada"):
            api.finalizar_execucao(tid)
            if (api.execucao_atual(tid) or {}).get("estado") != "parada":
                abertas = api.execucoes_abertas(tid) or []
                dono = api._dono_execucao(abertas[0]) if abertas else ""
                return {"aviso": "A observação foi excluída, mas a atividade que ela iniciou segue no Fracttal%s: só quem "
                                 "a iniciou pode desfazê-la." % ((" no nome de %s" % dono) if dono else "")}
        res = api.excluir_execucao(regs[0]["id"])
        if not (isinstance(res, dict) and res.get("ok")) or api.historico_execucao(tid):
            return {"aviso": "A observação foi excluída e a atividade foi encerrada, mas o Fracttal não apagou o registro "
                             "dela. Confira na página da OS."}
        lista_central.mudou(wid)
        return {"mensagem": "Era o único comentário: a atividade que ele iniciou foi desfeita no Fracttal."}
    except api.SessionExpired:
        raise
    except Exception as e:                              # noqa: BLE001
        log.warning("Garantias: a atividade da OS %s não foi desfeita (%s)", folio, type(e).__name__)
        return {"aviso": "A observação foi excluída, mas não consegui desfazer a atividade no Fracttal (%s)."
                         % type(e).__name__}


def _inicio_pelo_comentario(folio, tid) -> None:
    """Na finalização, com a atividade encerrada: se ela nasceu de um comentário que foi apagado, o início passa para o
    1º comentário em vigor."""
    regs = [e for e in (api.historico_execucao(tid) or []) if isinstance(e, dict) and e.get("id")]
    if len(regs) != 1 or not _quando(regs[0].get("final_date")):
        return
    ini = _quando(regs[0].get("initial_date"))
    em_vigor = _comentarios(folio, True)
    if not em_vigor or _bate(ini, em_vigor[0], 60):
        return
    if not any(_bate(ini, q) for q in _comentarios(folio, False)):
        return                                          # não nasceu de comentário: não mexe
    api.editar_execucao(regs[0]["id"], em_vigor[0], _quando(regs[0].get("final_date")))


def _encerrar_atividade(folio, tid) -> dict:
    """Antes de concluir a OS: encerra a atividade em andamento ou, sem atividade nenhuma, lança o registro inteiro (do 1º
    comentário até agora). → {"mensagem"} ou {"erro"} (aí a OS não é concluída)."""
    import datetime as _dt
    est = (api.execucao_atual(tid) or {}).get("estado") or "parada"
    if est in ("rodando", "pausada"):
        res = {"ok": True}
        if est == "pausada":                            # a pausada não encerra: retoma antes (os_execucao)
            res = api.retomar_execucao(tid)
        if isinstance(res, dict) and res.get("ok"):
            res = api.finalizar_execucao(tid)
        if (api.execucao_atual(tid) or {}).get("estado") != "parada":
            abertas = api.execucoes_abertas(tid) or []
            dono = api._dono_execucao(abertas[0]) if abertas else ""
            return {"erro": "A atividade desta OS está em andamento%s, e só quem a iniciou pode encerrá-la no Fracttal: "
                            "peça para essa pessoa finalizar o chamado, ou encerrar a atividade pela página da OS."
                            % ((" no nome de %s" % dono) if dono else "")}
        try:
            _inicio_pelo_comentario(folio, tid)
        except api.SessionExpired:
            raise
        except Exception:                               # noqa: BLE001 — a atividade está encerrada; o início fica como era
            log.warning("Garantias: o início da atividade da OS %s não foi acertado ao comentário em vigor", folio)
        return {"mensagem": "A atividade foi encerrada."}
    if api.historico_execucao(tid):
        return {}                                       # a atividade já foi registrada e encerrada
    ini = _primeiro_comentario(folio)
    if ini is None:
        return {}                                       # sem comentário, como sempre: conclui sem registro
    agora = _dt.datetime.now(_dt.timezone.utc)
    ini = min(ini, agora)
    for n, passo in enumerate((lambda: api.iniciar_execucao(tid, ini), lambda: api.finalizar_execucao(tid))):
        r = passo()
        if not (isinstance(r, dict) and r.get("ok")):
            erro = str((r or {}).get("erro") or "sem resposta")
            # 27/11/2026 (a analista de chamados, OS 13987: "Mais um que não permite finalizar o chamado"): a tarefa das
            # OS de chamado antigas (de setembro) pede as validações de segurança do Fracttal para ligar o cronômetro, e
            # o Finalizar parava aí, sem concluir nunca. Recusado no 1º passo, nada foi iniciado: conclui sem o registro
            # da atividade, como o chamado sem comentário, e diz isso. Recusa no 2º passo segue erro (o cronômetro ficou
            # ligado e só quem o ligou o encerra).
            if n == 0 and "SECURITY_VALIDATIONS" in erro.upper().replace(" ", "_"):
                return {"aviso": "O Fracttal pede as validações de segurança para registrar a atividade desta OS (tarefa "
                                 "antiga): o chamado foi concluído sem o registro da atividade."}
            return {"erro": "O Fracttal não registrou a atividade do chamado: %s"
                            % erro.replace("_", " ")[:160]}
    regs = [e for e in (api.historico_execucao(tid) or []) if isinstance(e, dict) and e.get("id")]
    if regs:
        e = max(regs, key=lambda x: str(x.get("initial_date") or ""))
        lido = _quando(e.get("initial_date"))
        if lido is None or abs((lido - ini).total_seconds()) > 60:   # o Fracttal pôs agora no lugar do pedido
            api.editar_execucao(e["id"], ini, agora)
    return {"mensagem": "A atividade foi registrada de %s (o 1º comentário) até agora." % _hora(ini)}


def _status_int(v):
    try:
        return int(v) or None
    except (TypeError, ValueError):
        return None


def _status_depois_de_concluir(wid):
    """O status da OS no Fracttal (o cabeçalho, 1 pedido); None se não deu para ler."""
    try:
        return int(api._cabecalho_os(wid).get("id_status_work_order") or 0) or None
    except (api.FracttalError, TypeError, ValueError):
        return None


@bp.route("/api/acomp/<int:folio>/finalizar", methods=["POST"])
@exige_sessao
def api_finalizar(folio):
    wid, det = _os_conferida(folio, _corpo().get("wid"))
    if not wid:
        return _erro("Não achei a OS %s no Fracttal." % folio, 404)
    antes = _status_int(det.get("status_id"))
    if antes in (3, 4):
        return _erro("A OS %s já está %s no Fracttal." % (folio, api.WO_STATUS.get(antes, "fechada").lower()))
    tid = _tarefa_unica(det)                                     # a atividade do chamado (15/11/2026): só um ativo
    # em verificação, a atividade já foi feita e encerrada: o Finalizar só aprova (o Concluir do card)
    ativ = _encerrar_atividade(folio, tid) if tid is not None and antes != 2 else {}
    if ativ.get("erro"):
        return _erro(ativ["erro"])
    res = api.concluir_os_checado(wid)                           # o Concluir do card (os_detalhe.py:896)
    if isinstance(res, dict) and res.get("ok") is False:
        return _erro(res.get("msg") or "O Fracttal não concluiu a OS.")
    reg = lista_central.mudou(wid)              # a OS concluída entra na lista central na hora (31/10/2026; nunca derruba)
    # o quadro guardado leva o status que o Fracttal deu depois de concluir (em verificação ou concluída): o da releitura que
    # acabou de pôr a OS na lista central (o cabeçalho, lido agora), sem outro pedido; sem ela (a lista fora de uso, a releitura
    # que falhou ou passou do prazo), 1 pedido, aqui, e não a lista inteira na volta ao quadro. Sem status nenhum, o quadro não
    # chuta e sai da memória, como até 20/10/2026
    st = reg.status_id if reg is not None else _status_depois_de_concluir(wid)
    # 27/11/2026 (a analista de chamados, OS 17320: "está com o status em verificação 17/11, e precisa ser encerrado, porém
    # não tem o botão para concluir, e continua aparecendo no relatório que enviamos ao cliente"): a OS de chamado é
    # administrativa e ninguém a executa em campo; a verificação do Fracttal não tem o que conferir. O Concluir que caiu em
    # verificação vai mais uma vez (o Concluir de uma OS em verificação é a aprovação); a conta que não aprova deixa a OS
    # em verificação, e a tela diz isso em vez de anunciar o chamado encerrado.
    if st == 2 and antes != 2:
        try:
            api.concluir_os(wid)
        except api.SessionExpired:
            raise
        except api.FracttalError:                       # a conta que não aprova: a OS fica em verificação (abaixo)
            log.info("Garantias: a OS %s ficou em verificação; a conta não aprovou", folio)
        reg = lista_central.mudou(wid)
        st = reg.status_id if reg is not None else _status_depois_de_concluir(wid)
    if st == 2 and antes == 2:
        return _erro("O Fracttal manteve a OS %s em verificação: a sua conta não aprova a verificação no Fracttal. Peça a "
                     "quem aprova (o administrador do Fracttal) para finalizar o chamado." % folio)
    if st in (2, 3):
        _ajustar(wid, {"status_id": st, "status": api.WO_STATUS.get(st, "")})
    else:
        _esquecer(wid)
    # O card da OS avisa em vermelho quando a conclusão fica SEM data de fim — lá é defeito (o cronômetro não foi usado
    # numa OS de campo). Aqui é o esperado: ninguém executa a OS administrativa, e a data que vale é a da finalização,
    # que vai para o banco logo abaixo. Dizer isso é melhor que assustar a analista de chamados a cada chamado fechado.
    chk = (res or {}).get("data_fim") if isinstance(res, dict) else None
    sem_fim = bool((chk or {}).get("sem_fim")) if isinstance(chk, dict) else False
    nota = _anotar(folio, "Chamado finalizado", "finalizado", det)
    if st == 2:
        concluida = "a OS %s foi para a verificação no Fracttal, e a sua conta não a aprova: peça a quem aprova (o " \
                    "administrador do Fracttal) para concluí-la" % folio
    else:
        concluida = "a OS %s foi concluída no Fracttal" % folio
    avisos = [ativ.get("aviso") or "", "Sem registro de execução, o Fracttal deixa a data de fim vazia; o quadro usa a data "
              "desta finalização." if sem_fim and not ativ.get("mensagem") and not ativ.get("aviso") else ""]
    return jsonify({"ok": True, "mensagem": "Chamado finalizado: %s.%s" % (
                        concluida, (" " + ativ["mensagem"]) if ativ.get("mensagem") else ""),
                    "aviso": " ".join(a for a in avisos if a), "aviso_obs": nota})
