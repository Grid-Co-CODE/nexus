"""O Mural de rondas (Rondas → Mural, `?aba=mural`): as usinas sem ronda há 7 dias ou mais, por supervisor.

Pedido do Levi (28/12/2026): "usinas sem rondas a mais de 7 dias e usinas sem rondas técnico e supervisor de campo
responsável e supervisor de contrato"; "plotar uma visão de Kanban por supervisor de campo e por supervisor de contrato. E
aí conseguir cobrar cada um ali individualmente".

Só contas: nada daqui lê o banco nem o pedido. Recebe as linhas de `visao.rondas()["cobertura"]` (só as usinas de ronda
COBRADA: a E1 já ficou fora), que são da memória que as outras telas usam: nenhuma muda aqui. Quem filtra é a rota
(`torres/campo/__init__.py`, `rondas`).

Supervisor de campo = o Responsável O&M da ficha da usina, e Supervisor de contrato = o Gestor de contrato dela: a mesma
definição do Almoxarifado dos supervisores (`torres/campo/almox_supervisor.PAPEIS`). O `supervisor_campo` da linha é o da
REGIÃO, e em 28/12/2026 estava "vaga" em todas: não serve para cobrar ninguém."""
from __future__ import annotations

from collections import Counter
from datetime import date

from . import visao

# a faixa e o piso dela em dias, da pior para a melhor (999 = nunca teve ronda); abaixo da última, a usina está em dia
FAIXAS = (("nunca", 999), ("30", 30), ("14", 14), ("7", visao.DIAS_SEM_RONDA_ALERTA))
# o agrupamento: (o rótulo, a chave da pessoa na linha da cobertura, como a cobertura escreve a usina sem ela)
PAPEIS = {"campo": ("Supervisor de campo", "responsavel", visao.SEM_RESPONSAVEL),
          "contrato": ("Supervisor de contrato", "gestor", visao.SEM_GESTOR)}
VISOES = ("quadro", "lista")
# o que a busca olha na planilha: o mesmo do `data-busca` da tela (`_rondas_mural.html`, `alvo_de`)
CAMPOS_DA_BUSCA = ("usina", "cliente", "cidade", "uf", "equipe", "tecnico", "campo", "contrato")
# o título da lista na mensagem de cobrança, com as palavras dos números da tela
_O_QUE = {"": f"sem ronda há {visao.DIAS_SEM_RONDA_ALERTA} dias ou mais", "nunca": "que nunca tiveram ronda",
          "30": "sem ronda há 30 dias ou mais", "14": "sem ronda de 14 a 29 dias", "7": "sem ronda de 7 a 13 dias"}


def faixa_de(linha) -> str:
    """"nunca", "30", "14" ou "7"; vazio = em dia (menos de 7 dias). O nunca é o do registro inteiro (`nunca`), como no
    resto das Rondas: a usina com ronda, mas sem o dia dela, também tem 999 dias, e fica na faixa de 30."""
    if linha.get("nunca", linha["dias"] >= 999):
        return "nunca"
    return next((f for f, piso in FAIXAS[1:] if linha["dias"] >= piso), "")


def _limpo(v) -> str:
    """Sem o espaço que não quebra (U+00A0) que o cadastro tem em alguns nomes: o cartão cortava a última letra."""
    return " ".join(str(v or "").split())


def _dono(c, por) -> tuple[str, bool]:
    """(o supervisor da usina no papel, se falta): o "sem" leva o nome que o mural dá ao papel, não o da ficha."""
    rotulo, chave, sem = PAPEIS[por]
    nome = c.get(chave) or sem
    return (f"Sem {rotulo.lower()}", True) if nome == sem else (nome, False)


def _linha(c) -> dict:
    # o técnico responsável é o da ficha da usina; só 59 das 92 usinas do mural o tinham em 28/12/2026, e a reserva são os
    # da equipe, ditos como tais. Nunca quem fez a última ronda (o `tecnico` da cobertura): ele pode nem ser da usina
    da_ficha = c.get("tecnico_da_usina") or ""
    tecnicos = [da_ficha] if da_ficha else list(c.get("tecnicos") or [])
    (campo, sem_campo), (contrato, sem_contrato) = _dono(c, "campo"), _dono(c, "contrato")
    os_ = c.get("ultima_os")
    return {"usina_id": c["usina_id"], "usina": _limpo(c["usina"]), "cliente": _limpo(c.get("cliente")),
            "cidade": c.get("cidade") or "", "uf": c.get("uf") or "", "equipe": c.get("equipe") or "",
            "dias": c["dias"], "faixa": faixa_de(c), "ultima": c.get("ultima"),
            "tecnico": ", ".join(tecnicos), "tecnico_da_equipe": bool(tecnicos) and not da_ficha, "tecnicos": tecnicos,
            "campo": campo, "contrato": contrato, "sem_campo": sem_campo, "sem_contrato": sem_contrato,
            "ultima_os": os_ and {k: os_.get(k) for k in ("os", "data", "tipo", "tecnico")}}


def _por_faixa(linhas) -> dict:
    n = Counter(x["faixa"] for x in linhas)
    return {f: n[f] for f, _piso in FAIXAS}


def cobranca(coluna, por="campo", faixa="", hoje: date | None = None, recorte=()) -> str:
    """A mensagem pronta para colar na conversa com a pessoa da coluna, com as usinas que a coluna mostra. Só texto: o Nexus
    não envia nada, e telefone e e-mail não entram. A coluna sem dono não tem a quem cobrar: vazio. Com filtro, a mensagem
    diz qual (`recorte`): "2 (de 2 com ronda cobrada)" de um cliente só, sem isso, leria como tudo o que a pessoa deve.
    Uma linha "- ..." por usina, na ordem dos cartões: é por ela que o campo-rondas.js corta quando há busca."""
    if coluna["sem_dono"]:
        return ""

    def quem(x):
        if not x["tecnicos"]:
            return "sem técnico no cadastro"
        rotulo = "técnico" if len(x["tecnicos"]) == 1 else "técnicos"
        return f"{rotulo}{' da equipe' if x['tecnico_da_equipe'] else ''}: {x['tecnico']}"

    def ha(x):
        return ("nunca teve ronda" if x["faixa"] == "nunca" else "ronda sem data no registro" if x["dias"] >= 999
                else f"{x['dias']} dias sem ronda")
    linhas = [f"- {x['usina']}{' (' + x['cliente'] + ')' if x['cliente'] else ''}: {ha(x)}; {quem(x)}" for x in coluna["usinas"]]
    return "\n".join([f"Olá! Rondas pendentes em {hoje or visao._agora().date():%d/%m/%Y}.",
                      f"{PAPEIS[por][0]}: {coluna['nome']}", *([f"Recorte: {'; '.join(recorte)}"] if recorte else []),
                      f"Usinas {_O_QUE[faixa]}: {coluna['n']} (de {coluna['carteira']} com ronda cobrada)", "",
                      *linhas, "", "Por favor, confirme a data prevista de cada ronda."])


def montar(cobertura, por="campo", faixa="", ver="quadro", hoje: date | None = None, recorte=()) -> dict:
    """O mural das usinas de ronda cobrada recebidas (já filtradas). Valor fora da lista cai no padrão.
    - `cobradas`, `total` e `faixas` não olham a faixa escolhida (são os números do alto, que a escolhem);
    - `colunas` (uma por supervisor, quem deve mais primeiro, a sem dono por último) e `lista` são só da faixa; a
      `carteira` da coluna são todas as usinas cobradas da pessoa, com e sem ronda em dia;
    - `recorte`: os filtros que já cortaram a `cobertura`, por extenso ("cliente Thopen"). A carteira é a de dentro deles, e
      a tela e a cobrança dizem isso."""
    por = por if por in PAPEIS else "campo"
    ver = ver if ver in VISOES else VISOES[0]
    faixa = faixa if faixa in dict(FAIXAS) else ""
    linhas = [_linha(c) for c in cobertura]
    # a pior primeiro (nunca = 999, na frente); no empate, o nome sem acento, para "Água" não cair depois do Z
    todas = sorted((x for x in linhas if x["faixa"]), key=lambda x: (-x["dias"], visao._norm_nome(x["usina"])))
    lista = [x for x in todas if not faixa or x["faixa"] == faixa]
    carteira, dele = Counter(x[por] for x in linhas), {}
    for x in lista:
        dele.setdefault(x[por], []).append(x)
    colunas = [{"nome": nome, "sem_dono": xs[0]["sem_" + por], "n": len(xs), "carteira": carteira[nome],
                "faixas": _por_faixa(xs), "usinas": xs} for nome, xs in dele.items()]
    colunas.sort(key=lambda c: (c["sem_dono"], -c["n"], visao._norm_nome(c["nome"])))
    for c in colunas:
        c["cobranca"] = cobranca(c, por, faixa, hoje, recorte)
    return {"por": por, "ver": ver, "faixa": faixa, "papel": PAPEIS[por][0], "recorte": list(recorte), "cobradas": len(linhas),
            "total": len(todas), "faixas": _por_faixa(todas), "colunas": colunas, "lista": lista}
