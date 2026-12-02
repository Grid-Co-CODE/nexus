"""O supervisor nas telas do PCM é o Responsável O&M do cadastro do Nexus (02/12/2026).

O caso: o PCM pediu "ajustar a base dos responsáveis para a nova listagem de supervisores de campo, ainda está a relação
antiga de supervisores", no Quadro da semana, nos Relatórios e nas Tarefas e OS. O Levi: "A gente já tem essa lista na base do
Nexus [...] É só ficar lendo a lista correta." A coluna "Responsável" das programações sai do motor, que desde 09/10/2026 lia
o Gestor de Contrato da AUXILIAR (o Responsável O&M tinha virado a região da vaga de Supervisor de Campo); o cadastro voltou a
ter a pessoa em cada usina (8 supervisores em 02/12/2026, nenhuma vaga) e, em 39 das 180 usinas em operação, ela não é o
gestor. A semana que já foi gerada carrega o nome velho na linha.

A regra: o Nexus troca, na memória e na hora de ler, o `responsavel` de cada linha pelo Responsável O&M da usina no cadastro
(o MESMO nome da Usinas 360 · Visão do responsável, `visao._Base.responsavel_da_usina`), achando a usina pelo nome do site no
Fracttal (o de-para do cadastro; as duas grafias de uma usina valem). A usina sem responsável no cadastro, ou que o de-para não
conhece, fica com o que veio. É o mesmo molde do nome do cliente (`clientes.py`): o arquivo do PCM e o que vai ao App não
mudam. Sem o banco, o mapa vem vazio e nada muda. (O `responsaveis.py` daqui é outra coisa: o Responsável UFV no livro de
técnicos por usina.)
"""
import logging
import time

from .clientes import norm

TTL_S = 600
ESPERA_FALHA_S = 300
SEM = "Sem responsável O&M"            # o `visao.SEM_RESPONSAVEL`: a usina sem a pessoa no cadastro não troca a linha
log = logging.getLogger("nexus.pcm")


def montar(base) -> dict[str, str]:
    """{nome do site no Fracttal normalizado: Responsável O&M da usina}, só pelo de-para do Fracttal."""
    from ..dados import fatos as D
    out = {}
    for d in getattr(base, "de_para", None) or ():
        chave = str(d.get("chave_externa") or "")
        uid = D._id(d.get("usina_id"))
        if "fracttal" not in norm(d.get("sistema")) or not chave or not uid:
            continue
        nome = base.responsavel_da_usina(uid)
        if nome and nome != SEM:
            out[norm(chave)] = nome
    return out


def mapa() -> dict[str, str]:
    """O mapa do app atual, numa cópia de 10 min. Vazio sem o banco: nada muda."""
    try:
        from flask import current_app
        guarda = current_app.extensions.setdefault("nexus_pcm_supervisores", {"ate": 0.0, "mapa": {}})
    except RuntimeError:                                    # fora do app
        return {}
    agora = time.monotonic()
    if agora < guarda["ate"]:
        return guarda["mapa"]
    try:
        from ..campo import visao
        m = montar(visao._Base())
    except Exception as e:      # noqa: BLE001 — sem o cadastro, as telas seguem com o nome do arquivo
        log.info("supervisor pelo cadastro: sem o banco (%s); fica o nome do arquivo do PCM", type(e).__name__)
        guarda.update(ate=agora + ESPERA_FALHA_S, mapa={})
        return {}
    guarda.update(ate=agora + TTL_S, mapa=m)
    return m


def versao(m: dict) -> int:
    return hash(frozenset(m.items())) if m else 0


def aplicar(dados, m) -> int:
    """Troca, na memória, o `responsavel` de cada objeto de `dados` que tem `usina` e `responsavel` pelo Responsável O&M da
    usina no cadastro. Devolve quantos trocou."""
    if not m:
        return 0
    n, pilha = 0, [dados]
    while pilha:
        x = pilha.pop()
        if isinstance(x, dict):
            if "responsavel" in x and isinstance(x.get("usina"), str):
                novo = m.get(norm(x["usina"]))
                if novo and novo != x.get("responsavel"):
                    x["responsavel"] = novo
                    n += 1
            pilha.extend(y for y in x.values() if isinstance(y, (dict, list)))
        elif isinstance(x, list):
            pilha.extend(y for y in x if isinstance(y, (dict, list)))
    return n
