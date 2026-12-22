"""O adaptador do estoque do Fracttal: a ÚNICA porta de leitura e gravação de estoque do inventário do almoxarifado
(Levi, 26/10/2026). A gravação, a régua e a curadoria só chamam os métodos daqui; nenhuma tela nem rotina fala
`inventories.*` direto. Isso vale por três razões que o passo 0 de 26/10 mostrou (`docs/superpowers/specs/2026-10-26-
inventario-almoxarifado-passo0.md`, com os métodos, os corpos e as respostas lidos da própria tela do Fracttal):

- O Fracttal responde HTTP 200 com `success: false` e a mensagem no corpo (caso real: desativar peça com saldo,
  `ASSET_CANNOT_BE_DESABLED_STOCK`), e o `_rpc_call` do OS Creator DEVOLVE isso em vez de levantar. Aqui toda resposta é
  conferida, e vira `Recusado` (um `ErroFracttal`: o único em que se sabe que nada foi feito). Lista que chega pela metade (página vazia antes do `total`) também é erro: número
  pela metade não vai para a tela.
- A cota de 200 pedidos por minuto é da EMPRESA inteira (os robôs e o App de Campo gastam dela): os pedidos do adaptador
  saem no máximo a 1 por segundo, no MESMO ritmo para todas as instâncias do processo (duas pessoas gravando juntas somam
  1 por segundo, não 2).
- O ajuste de saldo NÃO é um movimento por peça: é uma SESSÃO do almoxarifado (modo 2, "Ajuste de inventário"). Abre-se o
  modo, grava-se o saldo absoluto de cada peça e fecha-se com uma `description`; ao fechar, o Fracttal gera, por peça
  mexida, um par de movimentos do tipo 15 (saída do saldo antigo inteiro, entrada do novo). Gravar o mesmo número duas
  vezes dá o mesmo saldo (idempotente), e a referência `INVENTARIO-<h>-L<n>` da `description` é como se confirma, depois
  de uma resposta perdida, que o fechamento valeu. ENQUANTO O MODO ESTÁ ABERTO, O ALMOXARIFADO TRAVA Entradas, Saídas e
  Pedidos de compra: quem abre fecha no mesmo trabalho, e a retomada começa fechando o que ficou aberto.

O login do Fracttal é o de quem aprovou (a sessão do OS Creator do pedido): o JWT e o e-mail vivem só na memória desta
instância, nunca em arquivo nem em log. `estoque_da_sessao(app)` monta a instância no pedido; ela pode seguir numa thread
depois, porque guarda o login e não precisa mais do pedido.

`responsible_description` (o nome de quem fez o movimento, no histórico) NUNCA é guardado nem devolvido: é nome de pessoa, e
o repositório e a API de dados são compartilhados.
"""
from __future__ import annotations

import abc
import itertools
import math
import re
import threading
import time
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone

INTERVALO_S = 1.0           # um pedido por segundo (a cota de 200/min é da empresa)
PAGINA = 200                # o máximo que a tela do Fracttal pede
PAGINAS_MAX = 1000          # trava de segurança: uma lista que não acaba seria um laço contra a cota da empresa
TIMEOUT_S = 45              # o mesmo do `_rpc_call` do OS Creator
TIPO_PECA = 4               # `id_type_item` das peças (o que a tela de Peças e Suprimentos lista)
TIPO_AJUSTE = 15            # `id_movement_type` do "Ajuste de inventário" (o par que o fechamento da sessão gera)
# a Saída "Geral" que o PCM dava à mão com a OS (o `MovementTypes` da tela do Fracttal: 4 WORK_ORDER é a saída ligada a uma
# requisição, 5 GENERAL a geral; 1 a compra, 2 a devolução, 8 a transferência). PROVA PENDENTE no histórico de verdade
TIPO_SAIDA_GERAL = 5

# Os métodos do Fracttal que o passo 0 provou (um nome só por operação, para o teste e o leitor acharem).
LISTA = "inventories.warehouses_list"
SALDOS = "inventories.warehouses_items_stock"
LIGAR = "inventories.associate_warehouses_insert"
MUDAR_MODO = "inventories.warehouse_change_mode"
ATUALIZAR_ALMOX = "inventories.warehouse_update"
ATUALIZAR_LIGACAO = "inventories.warehouses_items_update"
FECHAR = "inventories.warehouse_finalize_mode"
HISTORICO = "inventories.movement_history_list_new"
CRIAR = "inventories.item_insert"
PECAS = "inventories.items_list"
UNIDADES = "companies.units_list"

# O Tipo e as duas Classificações da peça (provado no Fracttal de verdade em 12/11/2026: o `item_insert` com estes três ids
# grava os três, e o `items_list` os devolve iguais): o campo da peça (o id) e o da descrição, pelo nome que a casa usa. São
# os rótulos da tela de peças do Fracttal: Tipo, Classificação 1 (a criticidade: "1.Essencial", ...) e Classificação 2 (o
# Rank: "2. Rank A", ..., e "1.Avariado").
# A requisição de material (12/11/2026, item 6 da 2ª rodada; provado no TESTE - PA e lido de volta): o movimento OUTPUT_ORDER
# (`id_movement_type` 13) que a tarefa da OS gera no almoxarifado da usina; aprovar é o `outputs_orders_update`, e a saída
# LIGADA a ela (o tipo "Ordem de Serviço" da tela de Saídas, `outputs_insert` com o `id_movement_reference`) baixa o saldo e a
# leva sozinha à Entrega total (estado 5). O responsável da saída é a pessoa do `personnel.personnel_list` (pelo e-mail) com a
# descrição do `personnel.responsibles_list` (o mesmo `id`).
MOVIMENTOS = "inventories.movements_new_list"
DETALHES = "inventories.movements_details_list"
DECIDIR_REQUISICAO = "inventories.outputs_orders_update"
SAIDA = "inventories.outputs_insert"
# A peça "Controlado por serial" (22/12/2026; provado no almoxarifado de teste e desfeito): ela nasce com o controle ligado pelo
# `is_serial_control` do `item_insert`, e só ali (a que já teve movimento não liga mais, `SERIAL_CONTROL_ERROR`). No ajuste, o
# saldo só fecha com uma série por unidade: com a quantidade sozinha o `stock` entra, o fechamento é recusado
# (`ERROR_STOCK_MODE`) e o almoxarifado INTEIRO fica travado no modo 2. As séries entram e saem com o ajuste aberto
SERIES = "inventories.items_serials_stock_list"
INCLUIR_SERIE = "inventories.items_serials_insert"
TIRAR_SERIE = "inventories.items_serials_delete"
RESPONSAVEIS = "personnel.responsibles_list"
# o pessoal do Fracttal, com o e-mail (medido em 12/11/2026: a lista dos responsáveis NÃO tem a coluna `email`; a do pessoal
# tem o `account_email`, o da conta de login, e o `email`, com os MESMOS `id` da lista dos responsáveis)
PESSOAL = "personnel.personnel_list"
TIPO_REQUISICAO = 13
NAO_ENTREGUE, ENTREGA_PARCIAL, ENTREGA_TOTAL, CANCELADA = 3, 4, 5, 6
# A transferência entre almoxarifados (12/11/2026, PCM → Almoxarifado → Transferir): a MESMA chamada da saída (`outputs_insert`)
# com o tipo 8 (WAREHOUSE_TRANSFER) e o destino. O destino que exige aprovação da entrada (o `transfer_approval` dele na lista
# dos almoxarifados) o Nexus NÃO cobre: medido no Fracttal de verdade em 12/11/2026, nenhum dos 183 almoxarifados o tem ligado,
# e a aprovação não teria como ser provada; a transferência recusa antes de gravar. O Fracttal só transfere para o almoxarifado
# onde a peça já está vinculada: sem o vínculo, `ITEMS_NO_LINKED`.
TIPO_TRANSFERENCIA = 8
SEM_VINCULO_NO_DESTINO = ("a peça não está vinculada ao almoxarifado de destino no Fracttal (ITEMS_NO_LINKED): vincule-a antes "
                          "de transferir")
SALDO_NAO_DA = ("a quantidade passa do saldo da peça na origem no Fracttal (NEGATIVE_VALUE): releia o saldo e transfira no máximo "
                "o que há")
# a recusa da transferência vem com `message` nulo e o motivo em `data[0].message` (medido em 12/11/2026)
RECUSAS_DA_TRANSFERENCIA = {"ITEMS_NO_LINKED": SEM_VINCULO_NO_DESTINO, "NEGATIVE_VALUE": SALDO_NAO_DA}
_BRT = timezone(timedelta(hours=-3))

GRUPOS = {"tipo": ("id_group", "groups_description"), "classificacao_1": ("id_group_1", "groups_1_description"),
          "classificacao_2": ("id_group_2", "groups_2_description")}


class Limite(Exception):
    """HTTP 429: a cota de 200 pedidos por minuto da empresa acabou. Quem grava espera e tenta de novo, ou para."""


class SemLogin(Exception):
    """O login do Fracttal de quem aprovou falta, foi recusado ou expirou. Quem grava para; outra sessão continua."""


class SemResposta(ConnectionError):
    """A resposta do Fracttal não veio, ou veio de um jeito que não se lê: a rede caiu, o tempo acabou, o HTTP 5xx, a resposta
    que não é JSON (o `FracttalError` do `_rpc_chamar` do OS Creator, que é `Exception` pura) e qualquer outro erro no caminho
    do pedido. O pedido PODE ter sido feito. É `ConnectionError` de propósito: quem grava já trata o `OSError` de rede como a
    resposta incerta (`erros.resposta`, a gravação, as requisições). Caso que criou (a re-revisão do item 6, N2): o erro de rede
    de verdade escapava de todo o `requisicoes.py`, e a saída de resposta perdida não travava."""


class ErroFracttal(Exception):
    """O Fracttal não fez o que se pediu, ou respondeu o que não se entende: `success: false` (o `Recusado`, abaixo), a
    resposta sem corpo, sem o id, a lista pela metade. `mensagem` é o texto dele (um código, como
    `ASSET_CANNOT_BE_DESABLED_STOCK`) ou o nosso, e `metodo`, o RPC."""

    def __init__(self, mensagem: str, metodo: str = ""):
        super().__init__(f"{metodo}: {mensagem}" if metodo else mensagem)
        self.mensagem, self.metodo = mensagem, metodo


class Recusado(ErroFracttal):
    """O "não" com todas as letras: o Fracttal respondeu `success: false` (HTTP 200), e nada foi feito. É o único
    `ErroFracttal` em que se sabe isso: a resposta sem corpo ou sem o id (`criar_peca`) pode ter vindo DEPOIS de o Fracttal
    criar. Caso da revisão de 27/10/2026: a curadoria soltava a reserva do código em qualquer `ErroFracttal`, e o "sem o id"
    deixaria a nova tentativa escolher outro código, com a peça do primeiro já criada no catálogo do cliente."""


# ── as regras que o adaptador e o Fracttal de mentira dividem ──────────────────────────────────────────────────────────
def instante(valor) -> datetime:
    """Uma data ISO (a `date_create` do Fracttal, o "Contada em" do App) como instante com fuso. Sem fuso, é UTC: o App
    grava o "Contada em" em UTC. ValueError se não for data."""
    if isinstance(valor, datetime):
        d = valor
    else:
        s = str(valor or "").strip()
        if s.endswith(("Z", "z")):
            s = s[:-1] + "+00:00"            # o `fromisoformat` só aceita o Z a partir do Python 3.11
        try:
            d = datetime.fromisoformat(s)
        except ValueError:
            raise ValueError(f"data fora do formato ISO: {valor!r}") from None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def validar_quantidade(valor, o_que: str = "saldo") -> float:
    """O número que vai ao estoque do Fracttal: finito e não negativo. Contagem negativa ou NaN gravada como saldo
    absoluto estragaria o estoque da empresa inteira, e o Fracttal não impede. ValueError."""
    try:
        n = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"{o_que} não é número: {valor!r}") from None
    if not math.isfinite(n) or n < 0:
        raise ValueError(f"{o_que} precisa ser um número finito e não negativo: {valor!r}")
    return n


def validar_nivel(valor, o_que: str) -> float | None:
    """Mínimo ou máximo da régua: None fica None (não muda); o resto, como a quantidade."""
    return None if valor is None else validar_quantidade(valor, o_que)


def _id(valor) -> int:
    try:
        return int(str(valor).strip())
    except ValueError:
        raise ValueError(f"id do Fracttal precisa ser número: {valor!r}") from None


def _numero_lido(valor, onde: str, metodo: str) -> float | None:
    """O número de uma linha do Fracttal. Nulo e vazio são "não informado" (None), NUNCA 0: o saldo que o Fracttal não
    disse não é saldo zero. Texto que não é número é erro, não vazio (número pela metade não vai para a tela)."""
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    try:
        n = float(valor)
    except (TypeError, ValueError):
        raise ErroFracttal(f"{onde} ilegível: {valor!r}", metodo) from None
    if not math.isfinite(n):
        raise ErroFracttal(f"{onde} ilegível: {valor!r}", metodo)
    return n


def _inteiro(valor) -> int | None:
    """O id ou o tipo de uma linha do histórico como número; vazio ou ilegível é None (quem usa decide o que a dúvida vale)."""
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None


def _no_corpo(n: float):
    """O saldo como a tela o manda (`stock: 5`): inteiro quando é inteiro."""
    return int(n) if n.is_integer() else n


def _nivel_no_corpo(n: float) -> str:
    """A régua como a tela a manda (`"min_stock_level": "2"`, texto) e como a prova de 26/10 gravou."""
    return str(int(n)) if n.is_integer() else repr(n)


def _norm(texto) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.casefold().split())


def classificacoes_das_pecas(linhas) -> dict[str, list[tuple[str, str]]]:
    """As opções do Tipo e das duas Classificações a partir das linhas da lista de peças: `{campo: [(id, descrição)]}`, os
    pares distintos, sem os vazios (o id que não é número ou a descrição em branco), em ordem de descrição. Sai das PEÇAS, e
    não do `groups_1_list` do Fracttal, que mistura as classificações dos ATIVOS (nomes de usina; 12/11/2026). O mesmo id com
    duas descrições fica com a primeira."""
    vistos: dict[str, dict[str, str]] = {c: {} for c in GRUPOS}
    for l in linhas:
        if not isinstance(l, dict):
            continue
        for campo, (cid, cdesc) in GRUPOS.items():
            i, desc = _inteiro(l.get(cid)), " ".join(str(l.get(cdesc) or "").split())
            if i is not None and desc:
                vistos[campo].setdefault(str(i), desc)
    return {c: sorted(v.items(), key=lambda p: (_norm(p[1]), p[0])) for c, v in vistos.items()}


def _sim(v) -> bool:
    return v is True or str(v).strip().lower() in ("1", "true", "t", "sim", "yes")


def requisicao_da_linha(l: dict) -> dict:
    """Uma linha do `movements_new_list` (a requisição) como a casa a usa. Só o que a tela e o aceite precisam; o
    `accounts_log_name` (o nome de quem aprovou ou recusou no Fracttal) vai em `decidida_por` para a tela do PCM e NUNCA é
    guardado (nem no livro, nem em arquivo, nem em log): é nome de gente. `aprovada` é o `approved` lido como sim ou não; a
    recusada é a não aprovada COM a `approval_date` (provado em 12/11/2026)."""
    def txt(c):
        return " ".join(str(l.get(c) or "").split())

    def num(c):
        n = _inteiro(l.get(c))
        return "" if n is None else str(n)
    return {"id": num("id"), "folio": txt("folio_source"), "os": txt("document"), "data": txt("date"),
            "criada_em": txt("date_create"), "id_almox": num("id_warehouse_source"), "almox_codigo": txt("warehouses_source_code"),
            "almox_nome": txt("warehouses_source_description"), "estado": _inteiro(l.get("id_movement_state")),
            "aprovada": _sim(l.get("approved")), "comentario": txt("approved_comment"),
            "decidida_em": "" if txt("approval_date").lower() in ("", "none", "null") else txt("approval_date"),
            "decidida_por": txt("accounts_log_name"), "id_tarefa": num("id_work_orders_tasks"),
            "n_pecas": _inteiro(l.get("number_details")), "pecas_texto": txt("items_log_description")}


def _ate(desde_dias: int, agora) -> datetime:
    return instante(agora or datetime.now(timezone.utc)) - timedelta(days=desde_dias)


def _velha(r: dict, corte: datetime) -> bool:
    """A requisição criada antes do corte (a lista vem da mais nova à mais velha: dali em diante, só mais velhas). A data
    ilegível não é velha: segue lendo."""
    try:
        return instante(r["criada_em"]) < corte
    except ValueError:
        return False


def conta_valida(conta: dict | None) -> tuple[int, str]:
    """(id_accounts, accounts_log_name) de quem decide: os dois, sempre (sem eles o "aprovado por" fica vazio no Fracttal,
    provado em 12/11/2026). ValueError sem um deles: nada vai."""
    conta = conta or {}
    nome = " ".join(str(conta.get("nome") or "").split())
    if not str(conta.get("id") or "").strip() or not nome:
        raise ValueError("sem a conta do Fracttal de quem decide (o id e o nome): nada foi enviado")
    return _id(conta["id"]), nome


def comentario_valido(comentario) -> str:
    texto = " ".join(str(comentario or "").split())
    if not texto:
        raise ValueError("o comentário é obrigatório (o Fracttal o exige)")
    return texto


def responsavel_valido(responsavel: dict | None) -> dict:
    """O responsável do Fracttal (`{"id", "descricao"}`) de quem grava o movimento: os dois, sempre. ValueError sem um deles:
    nada vai sem dono (a saída da requisição e a transferência)."""
    resp = responsavel or {}
    if not str(resp.get("id") or "").strip() or not str(resp.get("descricao") or "").strip():
        raise ValueError("sem o responsável do Fracttal: o movimento não vai sem dono")
    return resp


def _aprovada(valor) -> bool | None:
    """O `approved` de um movimento: None quando ele não diz (a entrada de transferência PENDENTE é a de `approved` nulo, como
    a tela de Entradas do Fracttal a reconhece), senão sim ou não."""
    if valor is None or str(valor).strip().lower() in ("", "none", "null"):
        return None
    return _sim(valor)


def _quando_do_corpo(agora) -> tuple[str, str]:
    """(o dia de Brasília, a hora UTC como o `toISOString` da tela) do movimento que se manda."""
    quando = instante(agora or datetime.now(timezone.utc))
    return (quando.astimezone(_BRT).strftime("%Y-%m-%d"),
            quando.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{quando.microsecond // 1000:03d}Z")


# ── a transferência: o corpo capturado na tela do Fracttal ────────────────────────────────────────────────────────────────
# Capturado na tela (Saídas → novo → Transferência de almoxarifado) e reenviado pelo RPC em 12/11/2026, nos dois almoxarifados
# de teste, lido de volta e desfeito (o saldo 2→1 na origem e 0→1 no destino, no mesmo pedido: sem aprovação). Mora só nestas
# duas funções e no dicionário de referência do teste (`CORPO_DE_REFERENCIA`, em `tests/test_pcm_inventario_transferencia.py`).
# Não provado: o custo diferente de zero (a prova foi com custo 0) e a peça com controle de série ou de lote (recusada antes).
def _linha_da_transferencia(linha_saldo: dict, qtd: float, uid: str) -> dict:
    """A linha da peça, campo a campo da tela, a partir da linha da peça no `warehouses_items_stock` da ORIGEM (guardada crua
    pelo `ler`): o `id_item` é o da peça no catálogo (não o da ligação), a `description` da linha vai no `items_description`
    (idêntica, com os quatro espaços antes da chave), o `stock` é o saldo lido na hora e o custo é o `unit_cost` da linha
    (`total_cost` = quantidade × custo). Os fixos são os da tela."""
    custo = _numero_lido(linha_saldo.get("unit_cost"), "unit_cost", SALDOS) or 0
    q = _no_corpo(float(qtd))
    return {"id": uid, "qty": q, "unit_cost": _no_corpo(float(custo)), "total_cost": _no_corpo(float(qtd) * float(custo)),
            "id_taxes": 1, "tax_name": "Exempt", "item_tax_rate": 0, "serial_numbers": [], "stock": linha_saldo.get("stock"),
            "id_item": _id(linha_saldo["id_item"]), "items_description": str(linha_saldo.get("description") or ""),
            "units_description": str(linha_saldo.get("units_description") or ""),
            "unit_cost_company": _no_corpo(float(custo)), "qty_max": 0,
            "is_serial_control": _sim(linha_saldo.get("is_serial_control")),
            "is_lot_control": _sim(linha_saldo.get("is_lot_control"))}


def _corpo_da_transferencia(uid: str, id_origem, id_destino, nome_destino: str, linha: dict, responsavel: dict,
                            documento: str, nota: str, agora=None) -> dict:
    """O `outputs_insert` da transferência, na ordem da tela: o tipo 8 (WAREHOUSE_TRANSFER) no estado 2 ("RETURN"), sem
    requisição, o destino com o nome, o responsável, o dia de Brasília e a hora UTC, o `document` (o Fracttal o TROCA pelo
    folio do destino, "MOV-1", mas a tela exige o campo) e a nota na `description` (a referência do PCM e o código do Nexus:
    é por ela que a resposta perdida se confere). O `id` e o `idInternal` são o mesmo uuid novo."""
    dia, hora = _quando_do_corpo(agora)
    return {
        "id": uid, "id_movement_reference": None, "is_from_work_order": False, "folio_source": "", "symbol": "R$",
        "currency_code": "BRL", "id_movement_type": TIPO_TRANSFERENCIA, "movements_types_description": "WAREHOUSE_TRANSFER",
        "movements_states_description": "RETURN", "id_movement_state": 2, "id_warehouse_target": _id(id_destino),
        "id_warehouse_source": _id(id_origem), "id_responsible": _id(responsavel["id"]),
        "responsible_description": str(responsavel["descricao"]), "date": dia, "date_create": hora,
        "document": str(documento or ""), "id_third_party": None, "third_parties_name": "", "id_cost_center": None,
        "warehouses_target_description": str(nome_destino or ""), "costs_center_description": "",
        "description": str(nota or ""), "status_display": "", "items": [linha], "idInternal": uid}


def controle_da_linha(linha_saldo: dict | None) -> str:
    """O controle da peça no Fracttal: "lote", "serial" ou "" (nenhum). O de lote vence: o Nexus não lança lote nenhum."""
    linha = linha_saldo or {}
    return "lote" if _sim(linha.get("is_lot_control")) else "serial" if _sim(linha.get("is_serial_control")) else ""


def serie_ou_lote(linha_saldo: dict | None) -> bool:
    """A peça com controle de série ou de lote (a tela do Fracttal pede os números de série ou o lote na transferência, e isso
    não foi provado): o Nexus recusa antes de gravar."""
    return bool(controle_da_linha(linha_saldo))


def mapa_das_pecas(linhas) -> dict[str, dict[str, str]]:
    """O Tipo e as Classificações de cada peça pelo CÓDIGO (sem espaço, em maiúsculas): `{código: {campo: descrição}}`, só
    com os campos que a peça tem. É de onde sai o Rank (a Classificação 2, "2. Rank A") das requisições e o voto das parecidas
    da Curadoria: a "Curva ABC" do catálogo do App vem vazia para os Ranks do Fracttal (o `_almox_curva` do App só aceita a
    letra sozinha; a revisão do item 3, 12/11/2026), e a peça do Fracttal é a fonte. O código que aparece em mais de uma peça (a
    lista traz as inativas também) fica com a 1ª; com Classificações 2 DIFERENTES, sem a Classificação 2: a curva desconhecida,
    e o automático não trata como B uma peça que também é A (a revisão do item 6, M6)."""
    out: dict[str, dict[str, str]] = {}
    ranks: dict[str, set] = {}
    for l in linhas:
        if not isinstance(l, dict):
            continue
        codigo = "".join(str(l.get("code") or "").split()).upper()
        if not codigo:
            continue
        g = {}
        for campo, (_cid, cdesc) in GRUPOS.items():
            desc = " ".join(str(l.get(cdesc) or "").split())
            if desc:
                g[campo] = desc
        out.setdefault(codigo, g)
        ranks.setdefault(codigo, set()).add(g.get("classificacao_2", ""))
    for codigo, vistos in ranks.items():
        if len(vistos) > 1:
            out[codigo].pop("classificacao_2", None)
    return out


def numeros_da_os(os_) -> list[str]:
    """Os números da OS para procurar no histórico: cada número do texto, sem os zeros à esquerda ("OT-4522" é a 4522,
    "018524" é a 18524, "OT-2026-4522" procura o 2026 e o 4522); sem dígito nenhum, o texto inteiro. Com mais de um número,
    qualquer um que case trava (a re-revisão 2 do item 6, N6: na dúvida, uma recusa a mais para o PCM conferir, nunca uma
    saída em dobro)."""
    alvo = str(os_ or "").strip()
    numeros = [n.lstrip("0") or "0" for n in re.findall(r"[0-9]+", alvo)]
    if numeros:
        return list(dict.fromkeys(numeros))
    return [alvo] if alvo else []


def primeira_com_a_os(movimentos, os_, ids_itens) -> dict | None:
    """O 1º movimento (`{"id_item", "referencia", "documento", "tipo", "folio", "quando"}`) de uma das peças que é a Saída Geral
    da OS: a saída GENERAL (tipo 5) com o número da OS no `documento` ou na `referencia`. `{"folio", "quando"}` ou None. A regra
    que o adaptador e o falso dividem.
    - O número vale colado em letra ("OS4522", "OT-4522", "ref 4522/2026"), com zeros à esquerda dos dois lados ("OS 018524"
      é a 18524) e nunca dentro de outro número (14522, 45221): a fronteira é só por dígito (a re-revisão do item 6, C1:
      "OS4522" passava, e a saída saía em dobro). O `document` da requisição com mais de um número procura cada um
      (`numeros_da_os`).
    - Só a saída GENERAL conta (ruling do coordenador, a re-revisão, N1): a saída ligada (4, WORK_ORDER: a do Nexus ou a da tela
      "Ordem de Serviço") é de OUTRA requisição da mesma OS, que esta não entregou; a compra, a devolução, a transferência e o
      ajuste não tiram a peça pela OS. A linha que vem SEM o tipo conta: na dúvida, a OS na referência basta, para não dar
      saída em dobro (o pior que acontece é uma recusa a mais para o PCM conferir)."""
    alvos = numeros_da_os(os_)
    ids = {str(i) for i in ids_itens or () if str(i).strip()}
    if not alvos or not ids:
        return None
    padroes = [re.compile(rf"(?<![0-9])0*{re.escape(a)}(?![0-9])") if a.isdigit()
               else re.compile(rf"(?<![0-9A-Za-z]){re.escape(a)}(?![0-9A-Za-z])") for a in alvos]
    for m in movimentos:
        if m.get("tipo") not in (TIPO_SAIDA_GERAL, None) or str(m.get("id_item") or "") not in ids:
            continue
        textos = (str(m.get("documento") or ""), str(m.get("referencia") or ""))
        if any(p.search(t) for p in padroes for t in textos):
            return {"folio": str(m.get("folio") or ""), "quando": m.get("quando")}
    return None


def corpo_dos_grupos(grupos: dict | None) -> dict:
    """Os campos do Tipo e das Classificações para o `item_insert`: só os que vieram (o vazio não vai), como número.
    `grupos` é `{campo: id}` pelos nomes da casa (`GRUPOS`); campo que não é dos três é erro de quem chama."""
    corpo = {}
    for campo, valor in (grupos or {}).items():
        if campo not in GRUPOS:
            raise ValueError(f"campo que a peça não tem: {campo!r} (vale {', '.join(GRUPOS)})")
        if valor is not None and str(valor).strip():
            corpo[GRUPOS[campo][0]] = _id(valor)
    return corpo


def _traduzir(erro: Exception) -> Exception | None:
    """O erro do `_rpc_chamar` do OS Creator como o adaptador o diz: `SemLogin`, `Limite` ou, no resto, a `SemResposta` (o
    pedido pode ter sido feito); None só para o `OSError`, que já é a resposta incerta da casa e segue como veio.
    O adaptador não importa o `api.py` (só está no caminho depois que o clone sobe): lê o que ele escreve nos erros,
    e o `test_o_marcador_de_sessao_morta_e_o_do_api_de_verdade` cai se o `api.py` mudar. Sessão morta: o marcador
    `session_expired` da `SessionExpired` (HTTP 401/403 ou USER_NOT_LOGIN no corpo) e, sem marcador, as duas frases do
    `_login_jwt` e do `_rpc_headers` (sem JWT na sessão, e JWT vencido que não renovou). Limite: "HTTP 429"."""
    texto = str(erro)
    if getattr(erro, "session_expired", False) or "não está logado no Fracttal" in texto \
            or "JWT do login do Fracttal expirou" in texto:
        return SemLogin(texto)
    if "HTTP 429" in texto:
        return Limite(texto)
    if isinstance(erro, OSError):
        return None
    return SemResposta(f"o Fracttal não respondeu como se espera ({type(erro).__name__}): {texto}")


class Ritmo:
    """O ritmo dos pedidos ao Fracttal: o relógio e a trava de UM só lugar, que todas as instâncias dividem (`RITMO`). A
    cota de 200/min é da empresa: se cada instância tivesse o relógio dela, duas pessoas gravando ao mesmo tempo (cada uma
    com o login e a instância dela) pediriam 2 por segundo. Reserva o próximo segundo livre sob trava e espera por ele fora
    da trava. Conta do INÍCIO de um pedido ao início do outro: o Fracttal que levou 1,5 s já pagou o intervalo.
    É por processo (o Nexus roda num só, com threads) e só dos pedidos do adaptador: os do OS Creator e os dos robôs não
    passam por aqui. O relógio e o `dormir` são injetáveis para o teste não esperar de verdade."""

    def __init__(self, relogio=time.monotonic, dormir=time.sleep, intervalo: float = INTERVALO_S):
        self._relogio, self._dormir, self._intervalo = relogio, dormir, intervalo
        self._trava, self._proximo = threading.Lock(), 0.0

    def esperar(self) -> None:
        with self._trava:
            agora = self._relogio()
            inicio = max(agora, self._proximo)
            self._proximo = inicio + self._intervalo
        if inicio > agora:
            self._dormir(inicio - agora)


RITMO = Ritmo()             # o da empresa: toda `EstoqueFracttal` sem ritmo próprio usa este


# ── o contrato ─────────────────────────────────────────────────────────────────────────────────────────────────────────
class Estoque(abc.ABC):
    """O que a gravação, a régua e a curadoria esperam do estoque. A `EstoqueFracttal` (o Fracttal de verdade) e a
    `EstoqueFalso` (`tests/estoque_falso.py`) cumprem o mesmo contrato, com as mesmas assinaturas (o teste confere).

    Todo id é texto (`id_almox`, `id_item`, a ligação). Erros: `Limite` (429), `SemLogin` (login faltando, recusado ou
    expirado), `ErroFracttal` (o Fracttal recusou, com a mensagem dele), `ValueError` (o pedido não faz sentido e nem
    foi ao Fracttal: peça não ligada, número ruim). A rede, o tempo e o HTTP 5xx são `OSError` (a `SemResposta` do
    adaptador, ou o `ConnectionError` do falso): a resposta pode ter se perdido DEPOIS do Fracttal gravar, e quem grava
    confere antes de repetir."""

    @abc.abstractmethod
    def modo(self, id_almox: str) -> int:
        """O `mode` do almoxarifado: 0 normal, 2 ajuste de inventário, 3 inventário físico."""

    @abc.abstractmethod
    def abrir_ajuste(self, id_almox: str) -> None:
        """Abre a sessão de ajuste (modo 2). O almoxarifado trava Entradas, Saídas e Pedidos de compra até fechar."""

    @abc.abstractmethod
    def gravar_saldo(self, id_almox: str, id_item: str, para: float) -> None:
        """Grava o saldo ABSOLUTO da peça, com a sessão aberta. Idempotente. ValueError se a peça não está ligada."""

    @abc.abstractmethod
    def fechar_ajuste(self, id_almox: str, referencia: str) -> str:
        """Fecha a sessão com a `referencia` na `description` dos movimentos (o `finalize`) e depois volta ao modo 0
        (`voltar_ao_normal`). Devolve o `folio_return` do Fracttal como texto ('' se ele não disse). SÃO DOIS PEDIDOS: se
        o 2º falhar, o fechamento JÁ VALEU (os movimentos existem) e o almoxarifado fica em modo 2 ("fechamento feito,
        modo 0 pendente"): a recuperação é só `voltar_ao_normal`, nunca um segundo `fechar_ajuste`."""

    @abc.abstractmethod
    def voltar_ao_normal(self, id_almox: str) -> None:
        """Põe o almoxarifado no modo 0 (`warehouse_update`), liberando Entradas, Saídas e Pedidos de compra. É o 2º passo
        do `fechar_ajuste` e, sozinho, a recuperação do fechamento cujo modo 0 falhou. Só para o que o Nexus abriu: nunca
        para o modo 3 (inventário físico, de outra pessoa)."""

    @abc.abstractmethod
    def ler(self, id_almox: str) -> dict[str, dict]:
        """As peças ligadas ao almoxarifado: `{id_item: {"saldo", "minimo", "maximo", "ligacao", "codigo", "unidade",
        "criticidade"}}`. Saldo, mínimo e máximo são número ou None (o Fracttal não disse: nunca 0); a `unidade` é o
        `units_description` da linha (UNIDADE, METRO, MASSA) e a `criticidade` o `groups_1_description` ("1.Crítico",
        "2.Necessário", ...), os dois vazios quando ele não diz. A peça nunca ligada não vem."""

    @abc.abstractmethod
    def ligar(self, id_almox: str, id_item: str) -> str:
        """Liga a peça ao almoxarifado (saldo e régua em 0). Devolve a ligação."""

    @abc.abstractmethod
    def achar_movimento(self, id_almox: str, referencia: str, desde_iso: str | None = None) -> str | None:
        """O `folio` do movimento mais novo cuja `description` é exatamente a `referencia`, ou None. É como a retomada
        confirma que um fechamento cuja resposta se perdeu valeu. Com `desde_iso` (ISO UTC, o "Contada em" ou o começo da
        gravação), só olha os movimentos dessa data em diante e para na primeira linha mais velha: o "não achei" não lê o
        histórico inteiro da cota que é de todos."""

    @abc.abstractmethod
    def mexidas_desde(self, id_almox: str, desde_iso: str, ignorar_referencia: str | None = None,
                      ignorar_prefixo: str | None = None) -> set[str] | None:
        """Os `id_item` com movimento a partir de `desde_iso` (o "Contada em", ISO UTC), sem os movimentos cuja
        `description` é a `ignorar_referencia` (o ajuste da própria contagem) ou começa pelo `ignorar_prefixo` (todas as
        sessões de uma contagem, `INVENTARIO-<h>-`: a gravação abre uma por lote, e a 2ª do mesmo lote leva
        `-S<k>`). None = o Fracttal não diz."""

    @abc.abstractmethod
    def ultimo_movimento(self, id_almox: str) -> int | None:
        """O `id_movements` do movimento mais novo do almoxarifado (numérico e crescente, provado em 27/10/2026), ou None se
        ele não tem nenhum. É o marco que a gravação guarda logo ANTES de abrir a sessão: na retomada, o que tem id maior
        veio depois dele, sem depender do relógio (`ajustes_depois`)."""

    @abc.abstractmethod
    def ajustes_depois(self, id_almox: str, depois_de: int | None, desde_iso: str,
                       ignorar_prefixo: str | None = None) -> set[str] | None:
        """Os `id_item` dos movimentos de AJUSTE de inventário (tipo 15) com `id_movements` maior que `depois_de` (o marco
        do `ultimo_movimento`; None = todos), sem os cuja `description` começa pelo `ignorar_prefixo` (as sessões da própria
        contagem). Entrada e saída comuns não contam: com o modo de ajuste aberto elas não acontecem, então a que aparece é de
        antes da abertura (a prova de 27/10/2026 parou uma retomada por uma do mesmo segundo). `desde_iso` só põe fim à
        leitura (o histórico vem do mais novo ao mais velho; o que é mais velho que isto não tem id maior que o marco). O
        movimento sem o id ou sem o tipo legível conta (o sem a peça, como ''): na dúvida, a retomada para. None = o Fracttal
        não diz."""

    @abc.abstractmethod
    def definir_regua(self, id_almox: str, id_item: str, minimo: float | None, maximo: float | None) -> None:
        """Muda o mínimo e o máximo da peça no almoxarifado, só o que não é None. Fora da sessão de ajuste; não mexe em
        saldo nem gera movimento."""

    @abc.abstractmethod
    def controle(self, id_almox: str, id_item: str) -> str:
        """"serial", "lote" ou "" (`controle_da_linha`), da linha do saldo que o `ler` guardou (sem ela, lê): a gravação
        pergunta peça a peça depois de ler, e não gasta um pedido por peça. ValueError se a peça não está ligada."""

    @abc.abstractmethod
    def linhas_de_serie(self, id_almox: str, id_item: str) -> dict[str, dict]:
        """As séries da peça no almoxarifado, `{série: a linha como o Fracttal a devolve}`: é a linha inteira que a saída leva no
        `serial_numbers` (22/12/2026)."""

    @abc.abstractmethod
    def series(self, id_almox: str, id_item: str) -> dict[str, str]:
        """As séries da peça no almoxarifado: `{série: id da série no Fracttal}` (o id é o que o `tirar_serie` pede)."""

    @abc.abstractmethod
    def incluir_serie(self, id_almox: str, id_item: str, serie: str) -> None:
        """Põe a série na peça do almoxarifado, com o ajuste aberto. A que já existe no Fracttal é `Recusado`
        (`ITEM_SERIAL_DUPLICATED`). Não é idempotente: quem repete depois de uma resposta perdida lê as `series` antes."""

    @abc.abstractmethod
    def tirar_serie(self, id_serie: str) -> None:
        """Tira a série (o id que as `series` deram), com o ajuste aberto."""

    @abc.abstractmethod
    def criar_peca(self, codigo: str, nome: str, unidade: str = "UNIDADE", descricao: str = "",
                   grupos: dict | None = None, serial: bool = False) -> str:
        """Cria a peça (tipo 4) no catálogo do Fracttal. Devolve o id do item. `descricao` vai no `description` do
        `item_insert` (o campo que a tela do passo 0 manda vazio); sem ela, vazio. **Ninguém a usa** (revisão final de
        31/10/2026): a resposta do `item_insert` traz o `description` como "<nome>    { CODE }", um campo de exibição, e não foi
        provado o que escrevê-lo faz com o catálogo do cliente; a curadoria não manda o fabricante, o modelo e a série por aqui
        (a tela lembra de completá-los no Fracttal). `grupos` (12/11/2026): `{campo: id}` do Tipo e das Classificações
        (`GRUPOS`), só os que vieram; o vazio não vai (`corpo_dos_grupos`). `serial` (22/12/2026): a peça nasce "Controlado por
        serial"; é a única hora, porque o Fracttal não liga o controle na peça que já teve movimento."""

    @abc.abstractmethod
    def requisicoes(self, desde_dias: int = 90, agora=None) -> list[dict]:
        """As requisições de material da empresa inteira (o `movements_new_list` do tipo 13, página a página da mais nova),
        criadas nos últimos `desde_dias`, como `requisicao_da_linha`."""

    @abc.abstractmethod
    def reler_requisicao(self, id_requisicao: str, desde_dias: int = 90, agora=None) -> dict | None:
        """A requisição de agora (a mesma lista, até achá-la ou passar do corte), ou None."""

    @abc.abstractmethod
    def pecas_da_requisicao(self, id_requisicao: str) -> list[dict]:
        """As linhas do `movements_details_list` da requisição, COMO VÊM (`id_item`, `id_item_original`, `code`, `qty`,
        `qty_pending`, `items_description`, `units_description`, ...): a saída ligada as manda de volta assim."""

    @abc.abstractmethod
    def aprovar_requisicao(self, id_requisicao: str, comentario: str, conta: dict) -> None:
        """Aprova (`outputs_orders_update` com `approved: true`, o comentário e a conta de quem decide, `{"id", "nome"}`).
        Só com a requisição ainda não entregue (estado 3): depois, o Fracttal responde `STATE_CHANGED` (`Recusado`)."""

    @abc.abstractmethod
    def recusar_requisicao(self, id_requisicao: str, comentario: str, conta: dict) -> None:
        """Recusa (`approved: false`, com o comentário obrigatório e a conta), sem saída. PROVA PENDENTE no Fracttal de
        verdade: o corpo é o do aprovar com o `false`, lido no script da tela."""

    @abc.abstractmethod
    def saida_da_requisicao(self, requisicao: dict, pecas: list[dict], responsavel: dict, agora=None) -> str:
        """A saída LIGADA à requisição (`outputs_insert`, o corpo capturado da tela em 12/11/2026): baixa o saldo e leva a
        requisição sozinha à Entrega total. `requisicao` é a da `requisicao_da_linha`, `pecas` as linhas do
        `pecas_da_requisicao` (vão como vieram) e `responsavel` o `{"id", "descricao"}` do `responsavel`. Devolve o id da saída.
        O saldo que não dá (o almoxarifado não aceita estoque negativo) é `Recusado`."""

    @abc.abstractmethod
    def saida_com_a_os(self, id_almox: str, os_: str, ids_itens: list[str], desde_iso: str) -> dict | None:
        """O 1º movimento do histórico do almoxarifado, desde `desde_iso`, de uma das peças `ids_itens` com o número da OS
        `os_` no `document` ou na `description` (a Saída "Geral" que o PCM dava à mão; a revisão do item 6, C1): `{"folio",
        "quando"}`, ou None. O ajuste de inventário não conta. Onde a Saída Geral grava a OS é PROVA PENDENTE: por isso os dois
        campos."""

    @abc.abstractmethod
    def transferir(self, id_origem: str, id_destino: str, nome_destino: str, id_item: str, qtd: float, responsavel: dict,
                   documento: str, nota: str, agora=None) -> dict:
        """Transfere `qtd` da peça da origem ao destino (`outputs_insert` do tipo 8; o corpo capturado, em
        `_corpo_da_transferencia`): a linha da peça sai da linha do saldo da origem. `nota` vai na `description` (o código do
        Nexus, por onde `achar_transferencia` confere a resposta perdida) e `documento` no `document` (que o Fracttal troca pelo
        folio do destino). Vale na hora: o saldo da origem cai e o do destino sobe. Devolve `{"id", "folio_origem",
        "folio_destino"}` (o `data.id`, o `folio_source` e o `folio_target`). As recusas do Fracttal (`RECUSAS_DA_TRANSFERENCIA`)
        são `Recusado` com a frase em português; a quantidade que não é maior que zero, a origem igual ao destino, a nota vazia, o
        responsável sem o id ou a descrição, a peça que não está ligada à origem e a de série ou lote são ValueError, e nada
        vai."""

    @abc.abstractmethod
    def serie_ou_lote(self, id_almox: str, id_item: str) -> bool:
        """A peça tem controle de série ou de lote no almoxarifado (o `is_serial_control` ou o `is_lot_control` da linha do
        saldo, a guardada pelo `ler`; sem ela, lê). ValueError se a peça não está ligada."""

    @abc.abstractmethod
    def achar_transferencia(self, id_almox: str, codigo: str, desde_iso: str) -> dict | None:
        """O movimento de transferência (tipo 8) mais novo do histórico do almoxarifado, desde `desde_iso`, com o `codigo` do
        Nexus na `description` (SÓ nela: o `document` o Fracttal troca pelo folio do destino): `{"id", "folio", "documento",
        "quando"}` (o `id_movements`, o `folio`, que é o da origem, e o `document`, que é o folio do destino), ou None. A mesma
        linha aparece no histórico da origem e no do destino (medido em 12/11/2026): procurar num só basta. A linha sem o tipo
        conta (na dúvida, o código basta)."""

    @abc.abstractmethod
    def almoxarifados(self) -> list[dict]:
        """A lista dos almoxarifados da empresa no Fracttal, lida agora (`warehouses_list`, o corpo medido em 12/11/2026: 183
        linhas numa página de 200), cada um como `{"id", "codigo", "nome", "local", "ativo", "modo", "exige_aprovacao"}`: o
        `code`, a `description`, o `location_description` como veio ("// Cliente/ Cliente - Usina - UF/ "), o `active` (o que
        não vem é ativo), o `mode` (None se não vem: quem transfere recusa) e o `transfer_approval` (o que não vem é não). É a
        lista da Transferir: o livro Saldo da varredura do App só tem os almoxarifados com peça, e o destino típico é o novo,
        vazio."""

    @abc.abstractmethod
    def responsavel(self, email: str) -> dict | None:
        """O responsável do Fracttal com este e-mail: `{"id", "descricao"}` (a pessoa do `personnel.personnel_list` pelo e-mail,
        com a descrição da linha de mesmo `id` do `personnel.responsibles_list`, como a tela a manda na saída, "<nome>
        {<código>}"), ou None. Nada dele é guardado fora da memória."""

    @abc.abstractmethod
    def classificacoes(self) -> dict[str, list[tuple[str, str]]]:
        """As opções do Tipo e das duas Classificações das peças: `{campo: [(id, descrição)]}` (`classificacoes_das_pecas`
        sobre a lista de peças inteira, as páginas que houver)."""

    @abc.abstractmethod
    def pecas_com_grupos(self) -> list[dict]:
        """A lista de peças inteira (`items_list`, tipo 4, as páginas que houver), cada linha só com o `code` e os seis
        campos do Tipo e das Classificações (`GRUPOS`). Uma leitura dá as opções (`classificacoes_das_pecas`) e o mapa por código
        (`mapa_das_pecas`); a cópia de 1 h é a da `classificacao.guardadas`."""

    @abc.abstractmethod
    def codigos(self, sigla: str) -> list[str]:
        """Os códigos `SP-<sigla>-NNN` que já existem no catálogo (ativas ou não: o código é de quem o usou primeiro)."""

    @abc.abstractmethod
    def achar_peca(self, codigo: str) -> str | None:
        """O id do item do catálogo cujo código é exatamente `codigo` (sem caixa), ou None. É como a curadoria cadastra sem
        duplicar: o `criar_peca` pode ter criado a peça e perdido a resposta, e a nova tentativa procura o código que ela
        reservou antes de criar de novo."""

    @abc.abstractmethod
    def peca(self, codigo: str) -> dict | None:
        """A peça de código exatamente `codigo` (sem caixa) como `{"id", "nome"}`, ou None. O `nome` é o `field_1` da linha da
        lista de peças (vazio se o Fracttal não o diz). A curadoria confere o nome antes de ligar a decisão à peça que achou
        pelo código reservado: o código que outra pessoa usou depois não pode virar a peça desta contagem."""


# ── o de verdade ───────────────────────────────────────────────────────────────────────────────────────────────────────
class EstoqueFracttal(Estoque):
    """O estoque do Fracttal pelo RPC da própria tela. `chamar(metodo, params) -> dict` é o `_rpc_chamar` do OS Creator já
    dentro da sessão de quem aprovou (`estoque_da_sessao`, `_SessaoDoClone.chamar`); os testes passam um gravador no lugar.

    O ritmo é o da empresa (`RITMO`, de todas as instâncias). Os testes dão o `ritmo` deles, ou o `relogio`, o `dormir` e o
    `intervalo` (que montam um `Ritmo` só desta instância), para não esperar de verdade. `pagina` é o `limit` dos pedidos.
    Uma instância serve uma gravação de cada vez: guarda as ligações lidas (peça × almoxarifado) para gravar o saldo e a
    régua sem ler o almoxarifado a cada peça (uma leitura são alguns pedidos de 1 s)."""

    def __init__(self, chamar, *, relogio=None, dormir=None, intervalo: float | None = None, pagina: int = PAGINA,
                 ritmo: Ritmo | None = None):
        if pagina < 1:
            raise ValueError("a página precisa ter ao menos 1 linha")
        if ritmo is None and (relogio is not None or dormir is not None or intervalo is not None):
            ritmo = Ritmo(relogio or time.monotonic, dormir or time.sleep, INTERVALO_S if intervalo is None else intervalo)
        self._chamar_rpc, self._ritmo, self._pagina = chamar, ritmo, pagina
        self._ligacoes: dict[str, dict[str, str]] = {}      # almoxarifado -> {id_item: ligação}
        self._linhas_saldo: dict[str, dict[str, dict]] = {}  # almoxarifado -> {id_item: a linha do saldo como veio}
        self._unidades: dict[str, tuple[int, str]] | None = None
        self._pai: int | None | bool = False                 # o pai das peças do catálogo; False = ainda não lido

    # o pedido: o ritmo, a tradução dos erros e o `success`
    def _esperar(self) -> None:
        (self._ritmo if self._ritmo is not None else RITMO).esperar()      # o do módulo, buscado a cada pedido

    def _rpc(self, metodo: str, params: dict) -> dict:
        self._esperar()
        try:
            r = self._chamar_rpc(metodo, params)
        except Exception as e:                            # noqa: BLE001 — limite, login e a resposta incerta (`_traduzir`)
            traduzido = _traduzir(e)
            if traduzido is None:
                raise
            raise traduzido from e
        if not isinstance(r, dict):
            raise ErroFracttal("o Fracttal respondeu sem corpo", metodo)
        if r.get("success") is False:
            # o motivo pode vir no `message` ou, com ele nulo, no `data[0].message` (a recusa da transferência, 12/11/2026)
            dados = r.get("data")
            do_dado = (dados[0].get("message") if isinstance(dados, list) and dados and isinstance(dados[0], dict)
                       else dados.get("message") if isinstance(dados, dict) else None)
            raise Recusado(str(r.get("message") or do_dado or "o Fracttal recusou o pedido"), metodo)
        return r

    def _linhas(self, metodo: str, base: dict):
        """As linhas de uma lista do Fracttal, página a página, na ordem dele; o `start` anda o que a página trouxe, até
        o `total`. É um gerador: quem para de olhar (achou o que queria, passou da data) não paga as páginas seguintes."""
        start = 0
        for _ in range(PAGINAS_MAX):
            r = self._rpc(metodo, {**base, "page": start // self._pagina + 1, "limit": self._pagina, "start": start})
            try:
                total = int(r.get("total"))
            except (TypeError, ValueError):
                total = None
            dados = r.get("data")
            if dados is None:
                dados = []                                    # sem linhas; se o `total` diz que há, é erro logo abaixo
            elif not isinstance(dados, list):
                raise ErroFracttal(f"o Fracttal mandou `data` que não é lista ({type(dados).__name__})", metodo)
            if not dados:
                if total is not None and start < total:
                    # Caso reproduzido na revisão: `ler` devolvia 1 peça de `total: 5`, e `data: null, total: 120` virava
                    # `{}`. Lista curta passando por inteira iria para a tela e para a conta do que "não mexeu".
                    raise ErroFracttal(f"a lista veio vazia com {start} de {total} linhas lidas", metodo)
                return
            yield from dados
            start += len(dados)
            # com o `total`, a última página é a que o fecha; sem ele, a que veio mais curta que o pedido
            acabou = start >= total if total is not None else len(dados) < self._pagina
            if acabou:
                return
        raise ErroFracttal(f"a lista não acaba em {PAGINAS_MAX} páginas", metodo)

    @staticmethod
    def _id_do_dado(r: dict, metodo: str) -> str:
        d = r.get("data")
        if not isinstance(d, dict) or d.get("id") is None:
            raise ErroFracttal("o Fracttal não devolveu o id", metodo)
        return str(d["id"])

    def _ligacao_de(self, id_almox, id_item) -> int:
        """A ligação (o `id` da linha do saldo) da peça no almoxarifado: a da última leitura ou `ligar`; sem ela, lê de
        novo uma vez (a peça pode ter sido ligada por fora). ValueError se continua sem."""
        chave, item = str(_id(id_almox)), str(id_item)
        mapa = self._ligacoes.get(chave)
        if mapa is None or item not in mapa:
            self.ler(id_almox)
            mapa = self._ligacoes.get(chave, {})
        if item not in mapa:
            raise ValueError(f"a peça {item} não está ligada ao almoxarifado {id_almox}")
        return _id(mapa[item])

    # o modo e a sessão de ajuste
    def _almoxarifado(self, id_almox: str) -> dict:
        """A linha do almoxarifado na lista dos almoxarifados do Fracttal (o `mode`, o `transfer_approval`, ...)."""
        alvo = _id(id_almox)
        base = {"filter": [], "sort": [], "is_tree": False, "node": None}
        for l in self._linhas(LISTA, base):
            if isinstance(l, dict) and str(l.get("id")) == str(alvo):
                return l
        raise ErroFracttal(f"o almoxarifado {id_almox} não está na lista do Fracttal", LISTA)

    def modo(self, id_almox: str) -> int:
        modo = _numero_lido(self._almoxarifado(id_almox).get("mode"), "mode", LISTA)
        if modo is None:
            # é a conferência da trava (o almoxarifado em ajuste ou em inventário físico não aceita movimento):
            # vazio nunca é "0 = normal"
            raise ErroFracttal(f"o almoxarifado {id_almox} veio sem o `mode`", LISTA)
        return int(modo)

    def almoxarifados(self) -> list[dict]:
        base = {"filter": [], "sort": [], "group": {"property": ""}, "is_tree": False, "node": None}
        out = []
        for l in self._linhas(LISTA, base):
            if not isinstance(l, dict) or _inteiro(l.get("id")) is None:
                continue
            modo = _numero_lido(l.get("mode"), "mode", LISTA)
            out.append({"id": str(_inteiro(l["id"])), "codigo": " ".join(str(l.get("code") or "").split()),
                        "nome": " ".join(str(l.get("description") or "").split()),
                        "local": str(l.get("location_description") or ""),
                        "ativo": l.get("active") is None or _sim(l.get("active")),
                        "modo": None if modo is None else int(modo), "exige_aprovacao": _sim(l.get("transfer_approval"))})
        return out

    def abrir_ajuste(self, id_almox: str) -> None:
        """Os dois pedidos que a tela faz, nessa ordem: muda o modo e atualiza o almoxarifado."""
        alvo = _id(id_almox)
        self._rpc(MUDAR_MODO, {"id_warehouse": alvo, "mode": 2})
        self._rpc(ATUALIZAR_ALMOX, {"id": alvo, "mode": 2})

    def gravar_saldo(self, id_almox: str, id_item: str, para: float) -> None:
        n = validar_quantidade(para, "saldo")
        self._rpc(ATUALIZAR_LIGACAO, {"id": self._ligacao_de(id_almox, id_item), "stock": _no_corpo(n)})

    def fechar_ajuste(self, id_almox: str, referencia: str) -> str:
        """Fecha com a `referencia` na `description` e só então volta ao modo 0: o fechamento que o Fracttal recusa
        deixa o almoxarifado como está, e a retomada o vê aberto. Se o fechamento valeu e o modo 0 falhou, o erro sobe
        daqui e o almoxarifado fica em modo 2 com os movimentos já gerados: a recuperação é só `voltar_ao_normal`, nunca
        um segundo fechamento. Sem `folio_return` na resposta ('' no retorno), o fechamento valeu mesmo assim: quem
        confere procura o movimento pela referência."""
        alvo, ref = _id(id_almox), str(referencia or "").strip()
        if not ref:
            raise ValueError("o fechamento precisa da referência: é por ela que se confirma que valeu")
        r = self._rpc(FECHAR, {"id_warehouse": alvo, "description": ref})
        self.voltar_ao_normal(alvo)
        d = r.get("data")
        folio = d.get("folio_return") if isinstance(d, dict) else None
        return "" if folio is None else str(folio)

    def voltar_ao_normal(self, id_almox: str) -> None:
        self._rpc(ATUALIZAR_ALMOX, {"id": _id(id_almox), "mode": 0})

    # o saldo, a ligação e a régua
    def ler(self, id_almox: str) -> dict[str, dict]:
        base = {"filter": [], "sort": [], "is_tree": False, "node": None, "id_warehouse": _id(id_almox)}
        lido, ligacoes, cruas = {}, {}, {}
        for l in self._linhas(SALDOS, base):
            if not isinstance(l, dict) or l.get("id_item") is None or l.get("id") is None:
                raise ErroFracttal("linha de saldo sem a peça ou sem a ligação", SALDOS)
            item = str(l["id_item"])
            lido[item] = {"saldo": _numero_lido(l.get("stock"), "stock", SALDOS),
                          "minimo": _numero_lido(l.get("min_stock_level"), "min_stock_level", SALDOS),
                          "maximo": _numero_lido(l.get("max_stock_level"), "max_stock_level", SALDOS),
                          "ligacao": str(l["id"]), "codigo": str(l.get("code") or ""),
                          # a régua (Task 8) arredonda por ela: METRO e MASSA aceitam duas casas, UNIDADE é inteira
                          "unidade": str(l.get("units_description") or "").strip(),
                          # a coluna Crit. da aprovação (27/10/2026): o grupo 1 da peça no Fracttal é a criticidade dela
                          "criticidade": str(l.get("groups_1_description") or "").strip()}
            ligacoes[item] = str(l["id"])
            cruas[item] = dict(l)                         # a linha da transferência sai dela (`_linha_da_transferencia`)
        self._ligacoes[str(_id(id_almox))] = ligacoes
        self._linhas_saldo[str(_id(id_almox))] = cruas
        return lido

    def ligar(self, id_almox: str, id_item: str) -> str:
        r = self._rpc(LIGAR, {"id_warehouse": _id(id_almox), "id_item": _id(id_item), "location": "", "stock": 0,
                              "min_stock_level": 0, "max_stock_level": 0, "reorder_level": 0})
        ligacao = self._id_do_dado(r, LIGAR)
        self._ligacoes.setdefault(str(_id(id_almox)), {})[str(id_item)] = ligacao
        return ligacao

    def definir_regua(self, id_almox: str, id_item: str, minimo: float | None, maximo: float | None) -> None:
        mn, mx = validar_nivel(minimo, "mínimo"), validar_nivel(maximo, "máximo")
        if mn is not None and mx is not None and mn > mx:
            raise ValueError(f"o mínimo ({minimo}) não pode passar do máximo ({maximo})")
        corpo = {}
        if mn is not None:
            corpo["min_stock_level"] = _nivel_no_corpo(mn)
        if mx is not None:
            corpo["max_stock_level"] = _nivel_no_corpo(mx)
        if not corpo:
            return                                        # nada a mudar: nem pedido
        self._rpc(ATUALIZAR_LIGACAO, {"id": self._ligacao_de(id_almox, id_item), **corpo})

    # o histórico de movimentos
    def _historico(self, id_almox: str, desde: datetime | None = None):
        """Os movimentos do almoxarifado do mais novo ao mais velho, só com o que o adaptador usa. O resto da linha (e com
        ele o `responsible_description`, o nome de quem movimentou) sai aqui e não vai a lugar nenhum. Com `desde`, para na
        primeira linha mais velha (a lista é ordenada por `date_create`: o resto é mais velho ainda e a cota é de todos);
        a linha de data ilegível não para nada e segue como mexida."""
        base = {"sort": [{"property": "date_create", "direction": "desc"}], "is_tree": False, "node": None,
                "id_warehouse": _id(id_almox)}
        for l in self._linhas(HISTORICO, base):
            if not isinstance(l, dict):
                continue
            if desde is not None:
                try:
                    if instante(l.get("date_create")) < desde:
                        return
                except ValueError:
                    pass
            yield {"folio": str(l.get("folio") or l.get("id_movements") or ""), "id_item": str(l.get("id_item") or ""),
                   "quando": l.get("date_create"), "referencia": str(l.get("description") or "").strip(),
                   "documento": str(l.get("document") or "").strip(),
                   "id": _inteiro(l.get("id_movements")), "tipo": _inteiro(l.get("id_movement_type")),
                   "estado": _inteiro(l.get("id_movement_state")), "aprovada": _aprovada(l.get("approved"))}

    def achar_movimento(self, id_almox: str, referencia: str, desde_iso: str | None = None) -> str | None:
        alvo = str(referencia or "").strip()
        if not alvo:
            raise ValueError("sem a referência, qualquer movimento sem descrição seria o achado")
        desde = instante(desde_iso) if desde_iso else None
        for m in self._historico(id_almox, desde):
            if m["referencia"] == alvo:
                return m["folio"]
        return None

    def ultimo_movimento(self, id_almox: str) -> int | None:
        """O maior id da 1ª página do histórico (um pedido só), e não o da 1ª linha: no mesmo instante (o par saída e entrada
        de um fechamento) a ordem por `date_create` não diz qual veio antes. A linha sem o id é erro: sem ele não há marco,
        e a gravação não abre a sessão."""
        maior, n = None, 0
        for m in self._historico(id_almox):
            if m["id"] is None:
                raise ErroFracttal("movimento sem o `id_movements`: não há como marcar o mais novo", HISTORICO)
            maior = m["id"] if maior is None else max(maior, m["id"])
            n += 1
            if n >= self._pagina:
                break                                     # a 1ª página basta: as outras são mais velhas
        return maior

    def ajustes_depois(self, id_almox: str, depois_de: int | None, desde_iso: str,
                       ignorar_prefixo: str | None = None) -> set[str] | None:
        prefixo = str(ignorar_prefixo).strip() if ignorar_prefixo else None
        achados = set()
        for m in self._historico(id_almox, instante(desde_iso)):
            if prefixo and m["referencia"].startswith(prefixo):
                continue
            if m["tipo"] is not None and m["tipo"] != TIPO_AJUSTE:
                continue                                  # entrada e saída comuns: não com o modo aberto
            if m["id"] is not None and depois_de is not None and m["id"] <= depois_de:
                continue                                  # de antes da abertura
            achados.add(m["id_item"])                     # sem a peça, '' (o conjunto não fica vazio: a retomada para)
        return achados

    def mexidas_desde(self, id_almox: str, desde_iso: str, ignorar_referencia: str | None = None,
                      ignorar_prefixo: str | None = None) -> set[str] | None:
        """O histórico vem do mais novo ao mais velho (ordenado por `date_create`): lê até passar da data e para. A
        linha com data ilegível conta como mexida (na dúvida, vira conflito para o PCM olhar, e não ajuste por cima)."""
        corte = instante(desde_iso)
        ignorar = str(ignorar_referencia).strip() if ignorar_referencia else None
        prefixo = str(ignorar_prefixo).strip() if ignorar_prefixo else None
        mexidas = set()
        for m in self._historico(id_almox, corte):
            if (ignorar and m["referencia"] == ignorar) or (prefixo and m["referencia"].startswith(prefixo)):
                continue
            if m["id_item"]:
                mexidas.add(m["id_item"])
        return mexidas

    # o catálogo de peças
    def _unidade(self, nome: str) -> tuple[int, str]:
        """O `id_unit` e o nome da unidade, de `companies.units_list` (lida uma vez por instância). Casa sem acento e sem
        caixa pela descrição ou pelo código da unidade."""
        if self._unidades is None:
            unidades = {}
            for u in self._linhas(UNIDADES, {"filter": [], "sort": [], "is_tree": False, "node": None}):
                if isinstance(u, dict) and u.get("id") is not None:
                    descricao = str(u.get("description") or u.get("name") or u.get("code") or "")
                    for campo in ("description", "name", "code"):
                        if u.get(campo):
                            unidades.setdefault(_norm(u[campo]), (_id(u["id"]), descricao))
            self._unidades = unidades
        achada = self._unidades.get(_norm(nome))
        if achada is None:
            raise ErroFracttal(f"a unidade {nome!r} não existe no Fracttal", UNIDADES)
        return achada

    def _pai_das_pecas(self) -> int | None:
        """O local debaixo do qual as peças do catálogo moram na árvore de Ativos (o "Almoxarifado" do Fracttal): o
        `id_parent` mais comum da 1ª página das peças, lido uma vez por instância; o nulo não conta. None: nenhuma tem pai.

        Por quê (25/11/2026): uma pessoa do PCM viu as peças da Curadoria "caindo direto no ativo, ao invés de cair no peças
        e suprimentos". O `item_insert` sem o `id_parent` põe a peça na RAIZ da árvore de Ativos (a tela do Fracttal faz o
        mesmo, e a pessoa arrastava a peça depois); as 715 peças do catálogo estavam todas debaixo do mesmo local. Provado no
        Fracttal de verdade em 26/11/2026: com o `id_parent`, a peça nasce debaixo dele. Lido do catálogo, e não escrito
        aqui: se o PCM mudar as peças de lugar, a nova vai junto."""
        if self._pai is False:
            contagem: dict[int, int] = {}
            linhas = self._linhas(PECAS, {"filter": [], "sort": [], "is_tree": False, "node": 0, "id_type_item": TIPO_PECA})
            for l in itertools.islice(linhas, self._pagina):    # uma página: o gerador não pede a seguinte
                pai = l.get("id_parent") if isinstance(l, dict) else None
                if pai not in (None, "", 0, "0"):
                    try:
                        contagem[_id(pai)] = contagem.get(_id(pai), 0) + 1
                    except ValueError:
                        continue
            self._pai = max(contagem, key=contagem.get) if contagem else None
        return self._pai

    def criar_peca(self, codigo: str, nome: str, unidade: str = "UNIDADE", descricao: str = "",
                   grupos: dict | None = None, serial: bool = False) -> str:
        codigo, nome, descricao = str(codigo or "").strip(), str(nome or "").strip(), str(descricao or "").strip()
        if not codigo or not nome:
            raise ValueError("a peça precisa de código e de nome")
        extra = corpo_dos_grupos(grupos)                 # antes de qualquer pedido: o id ruim nem vai
        id_unit, descricao_da_unidade = self._unidade(unidade)
        pai = self._pai_das_pecas()
        if pai is not None:
            extra["id_parent"] = pai                     # debaixo do local das peças, e não na raiz de Ativos
        r = self._rpc(CRIAR, {
            "id_type_item": TIPO_PECA, "field_1": nome, "code": codigo, "id_unit": id_unit,
            "units_description": descricao_da_unidade, "active": True, "description": descricao, "is_serial_control": bool(serial),
            "is_lot_control": False, "visible_to_all": False, "ids_batch": [], "associate_warehouses": [],
            "associate_third_parties": [], "attached": [], "files": [], "custom_fields": [], **extra})
        return self._id_do_dado(r, CRIAR)

    def classificacoes(self) -> dict[str, list[tuple[str, str]]]:
        return classificacoes_das_pecas(self.pecas_com_grupos())

    def pecas_com_grupos(self) -> list[dict]:
        base = {"filter": [], "sort": [], "is_tree": False, "node": 0, "id_type_item": TIPO_PECA}
        campos = ("code",) + tuple(c for par in GRUPOS.values() for c in par)
        return [{k: l.get(k) for k in campos} for l in self._linhas(PECAS, base) if isinstance(l, dict)]

    # a requisição de material (12/11/2026)
    def _requisicoes(self, desde_dias: int, agora):
        corte = _ate(desde_dias, agora)
        base = {"id_movement_type": TIPO_REQUISICAO, "sort": [{"property": "id", "direction": "desc"}], "is_tree": False,
                "node": None}
        for l in self._linhas(MOVIMENTOS, base):
            if not isinstance(l, dict):
                continue
            r = requisicao_da_linha(l)
            if _velha(r, corte):
                return                                    # da mais nova à mais velha: o resto é mais velho (a cota é de todos)
            yield r

    def requisicoes(self, desde_dias: int = 90, agora=None) -> list[dict]:
        return list(self._requisicoes(desde_dias, agora))

    def reler_requisicao(self, id_requisicao: str, desde_dias: int = 90, agora=None) -> dict | None:
        alvo = str(_id(id_requisicao))
        return next((r for r in self._requisicoes(desde_dias, agora) if r["id"] == alvo), None)

    def pecas_da_requisicao(self, id_requisicao: str) -> list[dict]:
        return [dict(l) for l in self._linhas(DETALHES, {"id_movement": _id(id_requisicao)}) if isinstance(l, dict)]

    def _decidir_requisicao(self, id_requisicao, aprovar: bool, comentario, conta) -> None:
        id_conta, nome = conta_valida(conta)
        self._rpc(DECIDIR_REQUISICAO, {"id": _id(id_requisicao), "approved": aprovar,
                                       "approved_comment": comentario_valido(comentario), "id_accounts": id_conta,
                                       "accounts_log_name": nome})

    def aprovar_requisicao(self, id_requisicao: str, comentario: str, conta: dict) -> None:
        self._decidir_requisicao(id_requisicao, True, comentario, conta)

    def recusar_requisicao(self, id_requisicao: str, comentario: str, conta: dict) -> None:
        self._decidir_requisicao(id_requisicao, False, comentario, conta)

    def saida_da_requisicao(self, requisicao: dict, pecas: list[dict], responsavel: dict, agora=None) -> str:
        """O corpo é o que a tela do Fracttal mandou, campo a campo (capturado em 12/11/2026); nada inventado: o `id` e o
        `idInternal` são o mesmo uuid novo, a `date` é o dia de Brasília e o `date_create` a hora de agora em UTC, como o
        `toISOString` da tela."""
        if not pecas or not all(isinstance(p, dict) for p in pecas):
            raise ValueError("a saída precisa das peças da requisição")
        resp = responsavel_valido(responsavel)
        dia, hora = _quando_do_corpo(agora)
        u = str(uuid.uuid4())
        r = self._rpc(SAIDA, {
            "id": u, "idInternal": u, "id_movement_reference": _id(requisicao["id"]), "is_from_work_order": True,
            "id_movement_type": 4, "movements_types_description": "WORK_ORDER", "id_movement_state": 2,
            "movements_states_description": "RETURN", "id_warehouse_source": _id(requisicao["id_almox"]),
            "id_warehouse_target": None, "id_responsible": _id(resp["id"]), "responsible_description": str(resp["descricao"]),
            "date": dia, "date_create": hora, "document": str(requisicao.get("os") or ""), "folio_source": "", "symbol": "R$", "currency_code": "BRL",
            "id_third_party": None, "third_parties_name": "", "id_cost_center": None, "warehouses_target_description": "",
            "costs_center_description": "", "description": "", "status_display": "", "items": [dict(p) for p in pecas]})
        return self._id_do_dado(r, SAIDA)

    def saida_com_a_os(self, id_almox: str, os_: str, ids_itens: list[str], desde_iso: str) -> dict | None:
        return primeira_com_a_os(self._historico(id_almox, instante(desde_iso)), os_, ids_itens)

    # a transferência entre almoxarifados (12/11/2026)
    def transferir(self, id_origem: str, id_destino: str, nome_destino: str, id_item: str, qtd: float, responsavel: dict,
                   documento: str, nota: str, agora=None) -> dict:
        n = validar_quantidade(qtd, "quantidade")
        if n <= 0:
            raise ValueError("a quantidade da transferência precisa ser maior que zero")
        if str(_id(id_origem)) == str(_id(id_destino)):
            raise ValueError("a origem e o destino são o mesmo almoxarifado")
        if not str(nota or "").strip():
            raise ValueError("a transferência precisa da nota com o código do Nexus: é por ela que se confere a resposta perdida")
        resp = responsavel_valido(responsavel)
        origem, item = str(_id(id_origem)), str(id_item)
        linha = self._linha_crua(origem, item)
        if serie_ou_lote(linha):
            raise ValueError("a peça tem controle de série ou de lote no Fracttal: a transferência pelo Nexus não a cobre")
        uid = str(uuid.uuid4())
        corpo = _corpo_da_transferencia(uid, origem, id_destino, nome_destino, _linha_da_transferencia(linha, n, str(uuid.uuid4())),
                                        resp, documento, nota, agora)
        try:
            r = self._rpc(SAIDA, corpo)
        except Recusado as ex:
            claro = next((t for k, t in RECUSAS_DA_TRANSFERENCIA.items() if k in ex.mensagem.upper()), None)
            if claro:
                raise Recusado(claro, SAIDA) from ex
            raise
        d = r.get("data") if isinstance(r.get("data"), dict) else {}
        return {"id": self._id_do_dado(r, SAIDA), "folio_origem": str(d.get("folio_source") or ""),
                "folio_destino": str(d.get("folio_target") or "")}

    def _linha_crua(self, id_almox, id_item) -> dict:
        """A linha do saldo como o Fracttal a deu ao último `ler` deste almoxarifado (lê se falta). ValueError sem a peça."""
        a, item = str(_id(id_almox)), str(id_item)
        if item not in self._linhas_saldo.get(a, {}):
            self.ler(a)
        linha = self._linhas_saldo.get(a, {}).get(item)
        if linha is None:
            raise ValueError(f"a peça {item} não está ligada ao almoxarifado {id_almox}")
        return linha

    def serie_ou_lote(self, id_almox: str, id_item: str) -> bool:
        return serie_ou_lote(self._linha_crua(id_almox, id_item))

    # a peça controlada por serial (22/12/2026)
    def controle(self, id_almox: str, id_item: str) -> str:
        return controle_da_linha(self._linha_crua(id_almox, id_item))

    def series(self, id_almox: str, id_item: str) -> dict[str, str]:
        return {serie: str(l["id"]) for serie, l in self.linhas_de_serie(id_almox, id_item).items()}

    def linhas_de_serie(self, id_almox: str, id_item: str) -> dict[str, dict]:
        base = {"filter": [], "sort": [], "is_tree": False, "node": None, "id_warehouse": _id(id_almox), "id_item": _id(id_item)}
        out = {}
        for l in self._linhas(SERIES, base):
            if isinstance(l, dict) and _sim(l.get("waiting_delete")):
                continue                                     # tirada neste ajuste, à espera do fechamento
            serie = str(l.get("description") or "").strip() if isinstance(l, dict) else ""
            if not serie or l.get("id") is None:
                raise ErroFracttal("linha de série sem a série ou sem o id", SERIES)
            out[serie] = dict(l)
        return out

    def incluir_serie(self, id_almox: str, id_item: str, serie: str) -> None:
        s = str(serie or "").strip()
        if not s:
            raise ValueError("a série está vazia")
        uid = str(uuid.uuid4())                              # o corpo da tela: a linha nova vai com o id e o idInternal dela
        self._rpc(INCLUIR_SERIE, {"id": uid, "description": s, "id_warehouse": _id(id_almox), "id_item": _id(id_item),
                                  "idInternal": uid})

    def tirar_serie(self, id_serie: str) -> None:
        self._rpc(TIRAR_SERIE, {"id": _id(id_serie)})

    def achar_transferencia(self, id_almox: str, codigo: str, desde_iso: str) -> dict | None:
        alvo = str(codigo or "").strip().upper()
        if not alvo:
            raise ValueError("sem o código do Nexus, qualquer transferência seria a achada")
        for m in self._historico(id_almox, instante(desde_iso)):
            if m["tipo"] not in (TIPO_TRANSFERENCIA, None):
                continue
            if alvo in m["referencia"].upper():
                return {"id": str(m["id"]) if m["id"] is not None else "", "folio": m["folio"], "documento": m["documento"],
                        "quando": m["quando"]}
        return None

    def responsavel(self, email: str) -> dict | None:
        """Medido no Fracttal de verdade em 12/11/2026 (só leitura), o caso que criou: a lista dos responsáveis (174 linhas)
        NÃO tem a coluna `email` (os campos são `id`, `description`, `active`, ...), e a versão de antes, que a procurava ali,
        nunca achava ninguém: o Aceitar das requisições recusava todo mundo com o "não achei você". Quem tem o e-mail é o
        pessoal (`personnel.personnel_list`, os mesmos `id`):
        1. a pessoa cujo `account_email` (o da conta de login; 165 de 174 o têm, nenhum repetido) é o e-mail, sem caixa e sem
           espaço; para na página que acha;
        2. sem nenhuma, a de `email` igual, mas só se UMA linha o tiver (3 e-mails se repetem: duas ou mais é "não achei", não
           se escolhe uma pessoa no chute);
        3. a `descricao` é a `description` da linha de mesmo `id` da lista dos responsáveis ("Nome  {63}", às vezes "{}"; o pedido
           é o da tela de Saídas, com o `noShowDisabled`), para na página que acha; sem a linha, ou com ela vazia, "não achei"."""
        def limpo(v) -> str:
            return "".join(str(v or "").split()).lower()
        alvo = limpo(email)
        if not alvo:
            raise ValueError("sem o e-mail, qualquer responsável seria o achado")
        pela_conta, pelo_email = None, []
        for l in self._linhas(PESSOAL, {"filter": [], "sort": [], "is_tree": False, "node": None}):
            if not isinstance(l, dict) or _inteiro(l.get("id")) is None:
                continue
            if limpo(l.get("account_email")) == alvo:
                pela_conta = l
                break
            if limpo(l.get("email")) == alvo:
                pelo_email.append(l)
        pessoa = pela_conta or (pelo_email[0] if len(pelo_email) == 1 else None)
        if pessoa is None:
            return None
        pid = str(_inteiro(pessoa["id"]))
        base = {"filter": [], "sort": [], "is_tree": False, "node": None, "noShowDisabled": True}
        for l in self._linhas(RESPONSAVEIS, base):
            if isinstance(l, dict) and str(_inteiro(l.get("id"))) == pid:
                descricao = str(l.get("description") or "").strip()
                return {"id": pid, "descricao": descricao} if descricao else None
        return None

    def codigos(self, sigla: str) -> list[str]:
        sigla = str(sigla or "").strip()
        if not sigla:
            raise ValueError("a sigla da usina não pode ser vazia")
        prefixo = f"SP-{sigla}-".upper()
        base = {"filter": [], "sort": [], "is_tree": False, "node": 0, "id_type_item": TIPO_PECA}
        return [str(l["code"]) for l in self._linhas(PECAS, base)
                if isinstance(l, dict) and l.get("code") and str(l["code"]).upper().startswith(prefixo)]

    def peca(self, codigo: str) -> dict | None:
        """Pede a lista de peças com o filtro do código (`code =`, o mesmo `filter` que o `api.py` do OS Creator usa nas
        listas do Fracttal) e CONFERE a linha que volta: o filtro que o Fracttal ignorasse devolveria o catálogo inteiro (o
        `api.py` anota esse caso com o `id_parent_wo`), e o código parecido (SP-CAB-0130) não é o procurado. Para na primeira
        página que acha: a cota é de todos. O filtro `code =` e o `field_1` (o nome) nas linhas da lista de peças ainda não
        foram provados contra o Fracttal de verdade (o passo 0 só listou os códigos); a conferência da linha vale de qualquer
        jeito, e a prova com o App (Task 10) confirma."""
        alvo = str(codigo or "").strip()
        if not alvo:
            raise ValueError("sem o código, qualquer peça seria a achada")
        base = {"filter": [{"operator": "=", "property": "code", "value": alvo}], "sort": [], "is_tree": False, "node": 0,
                "id_type_item": TIPO_PECA}
        for l in self._linhas(PECAS, base):
            if isinstance(l, dict) and l.get("id") is not None and str(l.get("code") or "").strip().upper() == alvo.upper():
                return {"id": str(l["id"]), "nome": str(l.get("field_1") or "").strip()}
        return None

    def achar_peca(self, codigo: str) -> str | None:
        achada = self.peca(codigo)
        return None if achada is None else achada["id"]


# ── a sessão do pedido ─────────────────────────────────────────────────────────────────────────────────────────────────
class _SessaoDoClone:
    """O `_rpc_call` do OS Creator dentro da sessão de UMA pessoa. Guarda o JWT e o e-mail só aqui, na memória. O `api.py`
    do OS Creator lê o JWT do contexto da requisição (`os_web.sessao.contexto`): cada pedido entra no contexto e sai dele,
    e o token que o `api` renovar no meio (ele renova quando falta menos de 1 minuto) só existe dentro daquele pedido;
    sem guardá-lo aqui, cada pedido seguinte renovaria de novo, e o desktop o escreveria em arquivo (isto aqui nunca)."""

    def __init__(self, os_api, os_sessao, jwt: str, email: str):
        self._api, self._sessao, self._jwt, self._email = os_api, os_sessao, jwt, email

    def chamar(self, metodo: str, params: dict):
        # `_rpc_chamar` e não `_rpc_call`: o `_rpc_call` classifica pelo NOME do método (leitura é "_list", "get",
        # "details" ou "load_"; o resto é gravação de OS) e, a cada "gravação", limpa a memória das leituras de OS do
        # processo inteiro. `warehouses_items_stock` e toda gravação de estoque caem nesse "resto": cada pedido do
        # adaptador esvaziaria o cache de card do OS Creator de todo mundo (o card voltaria a ler o Fracttal). Nenhum
        # pedido daqui toca numa OS, e é o mesmo POST e os mesmos erros, sem essa limpeza. O `api.py` não é editado para
        # isso. Buscado a cada pedido: o teste troca o que quiser.
        with self._sessao.contexto(self._jwt, self._email):
            try:
                return self._api._rpc_chamar(metodo, params, TIMEOUT_S)
            finally:
                novo = self._sessao.jwt_novo()
                if novo:
                    self._jwt = novo

    def __repr__(self) -> str:
        return "<sessão do Fracttal (o login fica só na memória)>"


def _estoque_do_clone(app, jwt: str, email: str, **ritmo) -> EstoqueFracttal:
    """A `EstoqueFracttal` com o login dado, pelo `api` do clone do OS Creator. `ritmo`: o relógio, o `dormir`, o
    intervalo e a página (os testes trocam; a produção usa os padrões)."""
    from ...torres.oscreator import ponte
    ponte.clone(app)                                 # põe o `api` do clone no sys.path e costura a sessão dele
    import api as os_api                             # noqa: E402 — o `api` do clone do OS Creator
    from os_web import sessao as os_sessao           # noqa: E402
    return EstoqueFracttal(_SessaoDoClone(os_api, os_sessao, jwt, email).chamar, **ritmo)


def estoque_da_sessao(app) -> EstoqueFracttal:
    """O estoque com o login do Fracttal de quem está no pedido (a sessão do OS Creator, o cookie `os_sessao` que o login do
    Nexus pelo Fracttal abre). SemLogin se não há: quem entra pela senha de administrador não tem login no Fracttal, e a
    gravação precisa dele. Chamar DENTRO do pedido; a instância pode seguir numa thread depois."""
    from ...torres.oscreator import ponte
    s = ponte.sessao_do_os(app)
    jwt = str(s.get("jwt") or "")
    if not jwt:
        raise SemLogin("sem o login do Fracttal nesta sessão (quem entra pela senha de administrador não tem)")
    return _estoque_do_clone(app, jwt, str((s.get("conta") or {}).get("email") or ""))
