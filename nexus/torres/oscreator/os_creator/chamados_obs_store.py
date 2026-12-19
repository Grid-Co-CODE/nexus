# -*- coding: utf-8 -*-
"""As observações da equipe de chamados sobre cada OS de acompanhamento (a OS 3), no banco da Gridco: workbook
`os_creator`, aba `chamados_obs`, UMA LINHA POR OBSERVAÇÃO.

Pedido do Levi em 27/09/2026: "ao clicar na OS abre uma tela onde ela vê todas as informações do chamado daquele ativo
e pode escrever observações, essas observações vão salvar o dia que a analista de chamados escreveu".

POR QUE NÃO NA NOTA DA OS: a nota da OS 3 é a cópia das respostas do técnico, montada pelo servidor do App (até 3.800
caracteres, de onde se abre o ticket no fornecedor). Misturar o diário ali estragaria as duas coisas — e editar a nota
troca o texto INTEIRO: duas pessoas escrevendo ao mesmo tempo, uma perde o que escreveu.

SÓ POST, NUNCA PUT: linha nova a cada vez é o que torna a escrita segura entre duas pessoas (não há linha para uma
sobrescrever a da outra) e o que mantém o histórico honesto. Desde 29/10/2026 a tela edita e exclui a observação escrita
(o administrador do Nexus ou o setor Performance), também por linha nova (`edicao`, `exclusao`): a original nunca muda, e a
tela mostra a versão em vigor (`vigentes`).

A DATA É DO SERVIDOR, em Brasília, carimbada na hora em que a linha é gravada — a pessoa não digita data. A planilha de
chamados tinha 3 datas digitadas no futuro (2027); aqui isso não acontece.
"""
import datetime as dt
import json
import threading
import time
import uuid

import gridco_abas as ga

WORKBOOK = "os_creator"
NOME_ABA = "chamados_obs"
# `extra` é JSON para o que vier depois: a aba não alarga depois de criada (ver gridco_abas.Aba.id)
COLUNAS = ["id", "quando", "os", "ativo", "tipo", "texto", "quem", "email", "extra"]
# "status" (27/10/2026): a troca do status do chamado pela tela (Testes em campo, Aguardando retorno do Fabricante...),
# uma linha por troca, com o status em `extra` e a frase no texto ("Status: Standby"), que o código de antes mostra como
# observação comum
# "local" (10/12/2026): o local da falha escolhido na tela (`os_web.acomp_local`), uma linha por escolha, a lista em
# `extra.locais` e o texto do "Outro" em `extra.outro`; vale a última
TIPOS = ("obs", "ticket", "finalizado", "status", "edicao", "exclusao", "local")
# Editar e excluir (29/10/2026, Levi: "gostaria de poder excluir a observação e editar a observação"; quem pode, o
# Nexus decide: o administrador ou o setor Performance) também só ACRESCENTAM: a linha `edicao` traz o texto novo e a
# `exclusao` some com a observação, as duas apontando a original em `extra.de`. A original nunca muda no banco; a tela
# mostra a versão em vigor (`vigentes`). Só a observação escrita muda; os automáticos (ticket, status, finalizado, local), não.
EDITAVEIS = ("obs",)
LIMITE_TEXTO = 2000
TTL = 60           # s: a leitura da aba inteira vale isto (a própria escrita já entra no cache na hora)
# Vencida, a leitura de antes sai NA HORA e a aba é relida por trás, uma releitura por vez (28/10/2026: o banco da Gridco
# levou 20,2 s com erro, 21,4 s e 0,8 s em três leituras seguidas; o quadro do Acompanhamento esperava isso a cada
# minuto, e no erro mostrava "Read timed out" e desligava o pulso e o status). Só a 1ª leitura, sem nada guardado,
# espera; a releitura que falha fica com a de antes.

ABA = ga.Aba(WORKBOOK, NOME_ABA, COLUNAS)
SemCredencial = ga.SemCredencial

_estado = {"lista": None, "lido": 0.0, "renovando": False}
_trava = threading.Lock()
BRT = dt.timezone(dt.timedelta(hours=-3))


def agora_brt() -> dt.datetime:
    return dt.datetime.now(BRT).replace(microsecond=0)


def _linhas() -> list:
    """As linhas cruas — o ÚNICO ponto que vai à rede na leitura (os testes trocam só este)."""
    return ABA.linhas()


def _de_linha(l: dict):
    r = ABA.registro(l)
    if not (str(r.get("id") or "").strip() and str(r.get("quando") or "").strip() and str(r.get("os") or "").strip()):
        return None
    try:
        extra = json.loads(r.get("extra") or "{}")
    except (TypeError, ValueError):
        extra = {}
    tipo = str(r.get("tipo") or "obs").strip()
    return {"id": str(r["id"]).strip(), "quando": str(r["quando"]).strip(), "os": str(r["os"]).strip(),
            "ativo": str(r.get("ativo") or "").strip(), "tipo": tipo if tipo in TIPOS else "obs",
            "texto": str(r.get("texto") or ""), "quem": str(r.get("quem") or "").strip(),
            "email": str(r.get("email") or "").strip(), "extra": extra if isinstance(extra, dict) else {}}


def _em_segundo_plano(fn):
    """Onde a releitura roda: uma thread solta (os testes trocam para rodar quando querem)."""
    threading.Thread(target=fn, daemon=True, name="chamados-obs-reler").start()


def _reler():
    try:
        _ler()
    except Exception:                                   # noqa: BLE001 — fica a leitura de antes; a próxima visita tenta
        pass
    finally:
        with _trava:
            _estado["renovando"] = False


def listar(forcar: bool = False) -> list:
    """Todas as observações, da mais antiga à mais nova. Vencida, sai a de antes e a aba é relida por trás; levanta só
    sem nada guardado (ou no `forcar`) e o banco sem responder."""
    with _trava:
        if _estado["lista"] is not None and not forcar:
            if time.time() - _estado["lido"] >= TTL and not _estado["renovando"]:
                _estado["renovando"] = True
                _em_segundo_plano(_reler)
            return list(_estado["lista"])
    return _ler()


def _ler() -> list:
    vistos, lista = set(), []
    for l in _linhas():
        x = _de_linha(l)
        if x and x["id"] not in vistos:               # o id é o que impede o clique duplo de virar duas entradas
            vistos.add(x["id"])
            lista.append(x)
    lista.sort(key=lambda x: x["quando"])
    with _trava:
        _estado.update(lista=lista, lido=time.time())
    return list(lista)


def vigentes(lista) -> list:
    """As observações como a tela mostra: a editada com o texto da última edição (`editada_em`, `editada_por`; a data dela
    continua a de quando foi escrita), sem a excluída e sem as linhas de edição e exclusão. Edição ou exclusão que aponta
    uma automática (ou uma que não existe) não vale."""
    por_id = {x["id"]: x for x in lista}
    edicoes, excluidas = {}, set()
    for x in lista:                                     # da mais antiga à mais nova: a última edição vence
        if x["tipo"] not in ("edicao", "exclusao"):
            continue
        de = str((x.get("extra") or {}).get("de") or "")
        alvo = por_id.get(de)
        if not alvo or alvo["tipo"] not in EDITAVEIS:
            continue
        if x["tipo"] == "edicao":
            edicoes[de] = x
        else:
            excluidas.add(de)
    out = []
    for x in lista:
        if x["tipo"] in ("edicao", "exclusao") or x["id"] in excluidas:
            continue
        e = edicoes.get(x["id"])
        out.append(dict(x, texto=e["texto"], editada_em=e["quando"], editada_por=e["quem"]) if e else x)
    return out


def ajustes_do_historico(lista, folio) -> dict:
    """{chave da linha do histórico da nota: {"tipo", "texto", "quando", "quem"}} da última edição ou exclusão de cada
    linha desta OS (29/10/2026: o histórico importado da retroativa edita e exclui como as observações; a chave é
    `acomp_web.chave_do_historico`, "h-..."). A exclusão vence a edição."""
    alvo, out = str(folio).strip(), {}
    for x in lista:
        de = str((x.get("extra") or {}).get("de") or "")
        if x["tipo"] not in ("edicao", "exclusao") or x["os"] != alvo or not de.startswith("h-"):
            continue
        if (out.get(de) or {}).get("tipo") == "exclusao":
            continue
        out[de] = {"tipo": x["tipo"], "texto": x["texto"], "quando": x["quando"], "quem": x.get("quem") or ""}
    return out


def do_os(folio) -> list:
    alvo = str(folio).strip()
    return [x for x in vigentes(listar()) if x["os"] == alvo]


def conta_como_atualizacao(x: dict) -> bool:
    """A carga do levantamento de 10/12/2026 (o local da falha lido das notas, `extra.por` = "levantamento") não é
    atualização do chamado: gravada de uma vez nos 129 chamados de tracker abertos, zeraria o "há N dias sem
    atualização" e apagaria o pulso de todos. A escolha de uma pessoa conta, como o status."""
    return not (x.get("tipo") == "local" and (x.get("extra") or {}).get("por") == "levantamento")


def ultima_atualizacao(obs) -> str:
    """Quando da última entrada que conta como atualização (`conta_como_atualizacao`); "" sem nenhuma."""
    return max((x["quando"] for x in obs or () if conta_como_atualizacao(x)), default="")


def ultima_por_os() -> dict:
    """{nº da OS: quando da última entrada} — a régua da cobrança ("há N dias sem atualização")."""
    out = {}
    for x in vigentes(listar()):
        if conta_como_atualizacao(x):
            out[x["os"]] = max(out.get(x["os"], ""), x["quando"])
    return out


def finalizado_por_os() -> dict:
    """{nº da OS: quando foi finalizada pela tela}. A OS de acompanhamento é concluída sem registro de execução, e aí o
    Fracttal deixa a data de fim VAZIA — sem esta data o card finalizado não diria quando, nem sairia do quadro."""
    out = {}
    for x in listar():
        if x["tipo"] == "finalizado":
            out[x["os"]] = max(out.get(x["os"], ""), x["quando"])
    return out


def status_por_os() -> dict:
    """{nº da OS: o status da última troca} — "" quando a última troca foi para "sem status". OS nunca trocada não
    aparece (aí vale o "Status atual" da nota da retroativa, `acomp_web.status_atual`)."""
    out = {}
    for x in listar():
        if x["tipo"] == "status":
            st = (x.get("extra") or {}).get("status")
            out[x["os"]] = str(st if st is not None else "").strip()
    return out


def ticket_das_obs(obs) -> str:
    """O nº do ticket que mora nas observações ("" sem nenhum): o da última entrada do tipo ticket com o nº em
    `extra.ticket`, a que a tela grava quando a OS não tem a subtarefa do ticket no Fracttal (17/12/2026, a OS 20960, criada
    à mão sem o modelo; Levi: "Se não tiver subtarefa, vai entrar como observação, mas tem que entrar de alguma forma"). A
    anotação do ticket gravado na subtarefa não traz o nº no `extra`: ali quem diz é o Fracttal."""
    return next((str(x["extra"]["ticket"]).strip() for x in sorted(obs or (), key=lambda x: x.get("quando") or "",
                                                                    reverse=True)
                 if x.get("tipo") == "ticket" and str((x.get("extra") or {}).get("ticket") or "").strip()), "")


def ticket_por_os() -> dict:
    """{nº da OS: o ticket das observações} (`ticket_das_obs`), para o quadro usar quando a subtarefa não diz."""
    por_os = {}
    for x in listar():
        if x["tipo"] == "ticket" and str((x.get("extra") or {}).get("ticket") or "").strip():
            por_os.setdefault(x["os"], []).append(x)
    return {k: ticket_das_obs(v) for k, v in por_os.items()}


def _ticket_da_entrada(x: dict) -> str:
    """O nº que uma entrada do tipo ticket registrou: o `extra.ticket` (a OS sem a subtarefa, 17/12/2026) ou o do texto
    que a tela escreve (`acomp_web.texto_ticket`: "Ticket registrado: X" ou "Ticket alterado: A → X")."""
    e = str((x.get("extra") or {}).get("ticket") or "").strip()
    if e:
        return e
    t = str(x.get("texto") or "").strip()
    if t.startswith("Ticket alterado:") and " → " in t:
        return t.rsplit(" → ", 1)[1].strip()
    if t.startswith("Ticket registrado:"):
        return t.split(":", 1)[1].strip()
    return ""


def ticket_registrado(obs) -> str:
    """O último nº de ticket que o Nexus registrou nas entradas `obs` de UMA OS ("" sem nenhum). É o que o quadro mostra
    quando o Fracttal recusa a leitura da subtarefa e o quadro nunca leu o ticket dela (18/12/2026: a 17480, com o ticket
    gravado pelo Nexus em 27/10, aparecia "Sem ticket"). Lido e vazio no Fracttal, vale o Fracttal (`montar_quadro`)."""
    for x in sorted(obs or (), key=lambda x: x.get("quando") or "", reverse=True):
        if x.get("tipo") == "ticket":
            t = _ticket_da_entrada(x)
            if t:
                return t
    return ""


def ticket_pendente(obs) -> str:
    """O nº gravado com o Fracttal fora do alcance que ainda não foi à subtarefa da OS ("" sem nenhum; 19/12/2026, o print do
    Ticket no fornecedor com "[Errno 101] Network is unreachable"). É pendente enquanto a ÚLTIMA entrada do tipo ticket da OS
    for a que a tela gravou sem o Fracttal (`extra.pendente_fracttal`): levar ao Fracttal (`levado_ao_fracttal`) ou gravar
    outro ticket por lá depois fecha a pendência. Enquanto pendente, ele vale mais que o da subtarefa, que é o de antes."""
    ultima = None
    for i, x in enumerate(obs or ()):
        if x.get("tipo") == "ticket" and (ultima is None or (x.get("quando") or "", i) >= ultima[0]):
            ultima = ((x.get("quando") or "", i), x)
    extra = (ultima[1].get("extra") or {}) if ultima else {}
    return str(extra.get("ticket") or "").strip() if extra.get("pendente_fracttal") else ""


def ticket_pendente_por_os() -> dict:
    """{nº da OS: `ticket_pendente`}, só as que têm, para o quadro."""
    por_os = {}
    for x in listar():
        if x["tipo"] == "ticket":
            por_os.setdefault(x["os"], []).append(x)
    return {k: t for k, t in ((k, ticket_pendente(v)) for k, v in por_os.items()) if t}


def ticket_registrado_por_os() -> dict:
    """{nº da OS: `ticket_registrado`}, para o quadro."""
    por_os = {}
    for x in listar():
        if x["tipo"] == "ticket":
            por_os.setdefault(x["os"], []).append(x)
    return {k: t for k, t in ((k, ticket_registrado(v)) for k, v in por_os.items()) if t}


def adicionar(os_folio, texto: str, tipo: str = "obs", ativo: str = "", quem: str = "", email: str = "",
              extra: dict = None, agora: dt.datetime = None, id_: str = "") -> dict:
    """Grava UMA observação, com a data e a hora do servidor. → o registro gravado."""
    texto = str(texto or "").strip()
    if not texto:
        raise ValueError("Escreva a observação antes de salvar.")
    if len(texto) > LIMITE_TEXTO:
        raise ValueError("A observação passa de %d caracteres." % LIMITE_TEXTO)
    if tipo not in TIPOS:
        raise ValueError("Tipo de observação desconhecido: %s." % tipo)
    if not str(os_folio or "").strip():
        raise ValueError("Sem o número da OS.")
    reg = {"id": (id_ or uuid.uuid4().hex[:12]), "quando": (agora or agora_brt()).isoformat(),
           "os": str(os_folio).strip(), "ativo": str(ativo or "").strip(), "tipo": tipo, "texto": texto,
           "quem": str(quem or "").strip(), "email": str(email or "").strip(), "extra": dict(extra or {})}
    ABA.inserir(dict(reg, extra=json.dumps(reg["extra"], ensure_ascii=False)))
    with _trava:
        if _estado["lista"] is not None and all(x["id"] != reg["id"] for x in _estado["lista"]):
            _estado["lista"].append(reg)
            _estado["lista"].sort(key=lambda x: x["quando"])
    return reg
