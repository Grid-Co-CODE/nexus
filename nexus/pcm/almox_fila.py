"""PCM → Almoxarifado → Minha fila (21/12/2026): a tela de entrada do Almoxarifado, com o que espera o PCM hoje.

O pedido do PCM, pela analista que usa a tela todo dia: "interface atual sobrecarregada"; "layout mais limpo, com fila de
tarefas do dia em destaque". A fila só JUNTA o que espera o PCM e leva à tela certa: nada se faz aqui, quem faz continua
sendo a tela de cada coisa (a regra do Nexus: o número de uma tela é o da tela dona dele).

De onde vem cada linha (nenhuma lê o Fracttal ao abrir):
- contagens esperando aprovação: o `revisao.resumo` (a cópia de 5 min que a tela principal já lê);
- itens da curadoria para decidir: `curadoria.quantas_pendem` (a regra das `pendencias`, sem montar os cartões);
- ajustes de cadastro pedidos pelo campo: os "Cadastro errado?" das contagens dos últimos `AJUSTES_DIAS` dias, do mesmo
  `revisao.resumo` (o pedido não tem "resolvido": o PCM corrige no Fracttal, e depois desse prazo ele sai da fila);
- requisições para o PCM aceitar: a ÚLTIMA leitura feita pela aba Requisições, com a hora (`requisicoes.fila_lembrada`): a
  lista só se lê com o login do Fracttal de uma pessoa, pela ponte;
- peças abaixo do mínimo: a conta da tela principal (`almoxarifado.montar`);
- usinas sem marcação de almoxarifado: `almox_usinas.montar`.
A curadoria e as usinas ficam em cópias de 5 min (`visao._ler`), como as outras contas da tela. A linha que
não se leu agora aparece sem número, e a linha com zero não aparece: a fila vazia diz que não há nada esperando.
"""
from __future__ import annotations

from ..campo import visao
from .inventario.revisao import AJUSTES_DIAS

CHAVE = ("pcm_almox_fila",)


def contas(cfg, inventario_lido: bool = True) -> dict:
    """`{"curadoria", "sem_marcacao"}`: cada um o número, ou None se não deu para ler agora. Duas cópias de 5 min
    (`visao._ler`), a da curadoria e a das usinas: a conta que falha não fica guardada, e a outra segue.

    `inventario_lido` falso (o `revisao.resumo` da abertura não leu o livro): a curadoria nem tenta. A tela lê o inventário
    UMA vez por abertura quando o banco está ruim (a regra de 30/10/2026, `revisao.resumo`), e a fila repetiria a leitura que
    acabou de falhar."""
    out = {"curadoria": None, "sem_marcacao": None}

    def da_curadoria():
        from .inventario import curadoria
        return {"curadoria": curadoria.quantas_pendem(cfg)}

    def das_usinas():
        from . import almox_usinas
        u = almox_usinas.montar(cfg, {})
        return {"sem_marcacao": u["contas"].get(almox_usinas.SEM_MARCACAO) if u.get("livro_lido") else None}

    for chave, calcular, ler in ((CHAVE + ("curadoria",), da_curadoria, inventario_lido), (CHAVE + ("usinas",), das_usinas, True)):
        if ler:
            g = visao._ler(chave, calcular)
            if not g.erro:
                out.update(g.dados or {})
    return out


def _abaixo(d: dict) -> tuple[int, str]:
    """(quantas peças abaixo do mínimo, "N de criticidade 1 · M de curva A") pela conta da tela principal."""
    abaixo = [x for x in d.get("reposicao") or [] if x.get("situacao") == "abaixo"]
    partes = []
    if d.get("tem_criticidade"):
        n = sum(1 for x in abaixo if x.get("crit_n") == 1)
        if n:
            partes.append(f"{n} de criticidade 1")
    if d.get("tem_curva"):
        n = sum(1 for x in abaixo if x.get("curva") == "A")
        if n:
            partes.append(f"{n} de curva A")
    return len(abaixo), " · ".join(partes)


def montar(d: dict, resumo: dict | None, c: dict, requisicoes: dict | None) -> list[dict]:
    """As linhas da fila, na ordem em que se age: `{"n", "titulo", "nota", "acao", "aba" ou "caminho", "onde"}`. `aba` é uma
    das partes da tela principal (troca no lugar); `caminho`, o resto do endereço depois de /t/pcm/pecas. `n` None = não deu
    para ler agora. `d`: a conta da tela principal; `resumo`: o `revisao.resumo`; `c`: as `contas`; `requisicoes`: a
    `requisicoes.fila_lembrada`."""
    linhas = []

    def linha(n, titulo, nota, acao, onde, **destino):
        if n is None or n:
            linhas.append({"n": n, "titulo": titulo, "nota": nota, "acao": acao, "onde": onde, **destino})

    esperando = (resumo or {}).get("esperando") or []
    quais = " · ".join(f"{e['almox']} ({e['dia']})" if e["dia"] else e["almox"] for e in esperando[:3])
    if len(esperando) > 3:
        quais += f" e mais {len(esperando) - 3}"
    linha(None if resumo is None else resumo["n"], "Contagens esperando aprovação", quais, "Revisar",
          "Inventário › Contagens", caminho="/inventario")
    linha(c.get("curadoria"), "Itens da curadoria para decidir", "peça fora do catálogo, genérica ou avariada sem cadastro",
          "Decidir", "Inventário › Curadoria", caminho="/inventario/curadoria")
    linha(None if resumo is None else resumo.get("ajustes"), "Ajustes de cadastro pedidos pelo campo",
          f"nome, fabricante ou modelo diferente da peça · últimos {AJUSTES_DIAS} dias", "Ver",
          "Inventário › Curadoria", caminho="/inventario/curadoria")
    if requisicoes is None:
        linhas.append({"n": None, "titulo": "Requisições para o PCM aceitar", "nota": "abra para ler a fila no Fracttal",
                       "acao": "Abrir", "onde": "Ações › Requisições", "caminho": "/requisicoes"})
    else:
        falhas = f" · {requisicoes['falhas']} com falha" if requisicoes.get("falhas") else ""
        linha(requisicoes["para_pcm"] + requisicoes.get("falhas", 0), "Requisições para o PCM aceitar",
              f"lido às {requisicoes['quando']}{falhas}", "Atender", "Ações › Requisições", caminho="/requisicoes")
    if d.get("estado") == "ok":
        n, nota = _abaixo(d)
        linha(n, "Peças abaixo do mínimo", nota, "Ver", "Estoque › Reposição", aba="reposicao")
    linha(c.get("sem_marcacao"), "Usinas sem marcação de almoxarifado", "próprio, compartilha ou sem almoxarifado",
          "Marcar", "Ações › Usinas e almoxarifados", caminho="/usinas")
    return linhas
