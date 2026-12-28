"""O Mural de rondas (Rondas → Mural, `?aba=mural`): as usinas sem ronda há 7 dias ou mais, por supervisor.

Pedido do Levi (28/12/2026): "usinas sem rondas a mais de 7 dias e usinas sem rondas técnico e supervisor de campo
responsável e supervisor de contrato"; "plotar uma visão de Kanban por supervisor de campo e por supervisor de contrato. E
aí conseguir cobrar cada um ali individualmente". No mesmo dia, as duas visões: o Dashboard (onde atacar primeiro, sujidade ×
vegetação e as sem ronda no mês por supervisor de contrato) e o Kanban.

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
# o que o filtro `faixa` aceita: cada número dos KPIs. As atrasadas ("atr") são as três faixas de quem já teve ronda; com as em
# dia ("dia") e as que nunca tiveram, somam todas as cobradas (Levi, 28/12/2026: "os números têm que bater")
ATRASADAS = ("7", "14", "30")
RECORTES = ("dia", "nunca", "atr", *ATRASADAS)
# o agrupamento: (o rótulo, a chave da pessoa na linha da cobertura, como a cobertura escreve a usina sem ela)
PAPEIS = {"campo": ("Supervisor de campo", "responsavel", visao.SEM_RESPONSAVEL),
          "contrato": ("Supervisor de contrato", "gestor", visao.SEM_GESTOR)}
VISOES = ("painel", "quadro")          # o Dashboard, que é o padrão, e o Kanban
# o índice de prioridade, de 0 a 100: a régua do painel de rondas que o Levi mandou em 28/12/2026 ("Eu gostei dessa parte de
# onde atacar primeiro"). 45 pontos do atraso (cheio em 30 dias), 27,5 de cada nível (1 = nada, 5 = tudo) e 2,5 por sensor
# de irradiância sujo, até dois
PONTOS_ATRASO, DIAS_DO_ATRASO, PONTOS_NIVEL, PONTOS_SENSOR = 45, 30, 27.5, 2.5
NIVEIS = (1, 2, 3, 4, 5)
# o que a busca olha na planilha: o mesmo do `data-busca` da tela (`_rondas_mural.html`, `alvo_de`)
CAMPOS_DA_BUSCA = ("usina", "cliente", "cidade", "uf", "equipe", "tecnico", "campo", "contrato")
# o título da lista na mensagem de cobrança, com as palavras dos números da tela
_O_QUE = {"": f"sem ronda há {visao.DIAS_SEM_RONDA_ALERTA} dias ou mais", "nunca": "que nunca tiveram ronda",
          "atr": f"com a ronda atrasada, de {visao.DIAS_SEM_RONDA_ALERTA} dias ou mais",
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


def indice(dias, sujidade=None, vegetacao=None, sensores=0) -> int:
    """O índice de prioridade da usina. Sem leitura de sujidade e vegetação, só o atraso pontua (e a tela diz "—")."""
    niveis = sum((n - 1) / 4 * PONTOS_NIVEL for n in (sujidade, vegetacao) if n)
    pontos = min(dias, DIAS_DO_ATRASO) / DIAS_DO_ATRASO * PONTOS_ATRASO + niveis + min(sensores, 2) * PONTOS_SENSOR
    return min(100, int(pontos + 0.5))


def _dono(c, por) -> tuple[str, bool]:
    """(o supervisor da usina no papel, se falta): o "sem" leva o nome que o mural dá ao papel, não o da ficha."""
    rotulo, chave, sem = PAPEIS[por]
    nome = c.get(chave) or sem
    return (f"Sem {rotulo.lower()}", True) if nome == sem else (nome, False)


def _linha(c, leitura=None) -> dict:
    # o técnico responsável é o da ficha da usina; só 59 das 92 usinas do mural o tinham em 28/12/2026, e a reserva são os
    # da equipe, ditos como tais. Nunca quem fez a última ronda (o `tecnico` da cobertura): ele pode nem ser da usina
    da_ficha = c.get("tecnico_da_usina") or ""
    tecnicos = [da_ficha] if da_ficha else list(c.get("tecnicos") or [])
    (campo, sem_campo), (contrato, sem_contrato) = _dono(c, "campo"), _dono(c, "contrato")
    os_, lei = c.get("ultima_os"), leitura or {}
    suj, veg = lei.get("sujidade"), lei.get("vegetacao")
    return {"usina_id": c["usina_id"], "usina": _limpo(c["usina"]), "cliente": _limpo(c.get("cliente")),
            "cidade": c.get("cidade") or "", "uf": c.get("uf") or "", "equipe": c.get("equipe") or "",
            "dias": c["dias"], "faixa": faixa_de(c), "ultima": c.get("ultima"),
            "tecnico": ", ".join(tecnicos), "tecnico_da_equipe": bool(tecnicos) and not da_ficha, "tecnicos": tecnicos,
            "campo": campo, "contrato": contrato, "sem_campo": sem_campo, "sem_contrato": sem_contrato,
            "ultima_os": os_ and {k: os_.get(k) for k in ("os", "data", "tipo", "tecnico")},
            "sujidade": suj, "vegetacao": veg, "leitura": lei.get("data"),
            "indice": indice(c["dias"], suj, veg, len(lei.get("sensores_sujos") or ()))}


def _por_faixa(linhas) -> dict:
    n = Counter(x["faixa"] for x in linhas)
    return {f: n[f] for f, _piso in FAIXAS}


def cobranca(coluna, por="campo", faixa="", hoje: date | None = None, recorte=()) -> str:
    """A mensagem pronta para colar na conversa com a pessoa da coluna, com as usinas que a coluna mostra. Só texto: o Nexus
    não envia nada, e telefone e e-mail não entram. A coluna sem dono não tem a quem cobrar: vazio. Com filtro, a mensagem
    diz qual (`recorte`): "2 (de 2 com ronda cobrada)" de um cliente só, sem isso, leria como tudo o que a pessoa deve.
    Das em dia não há o que cobrar: vazio também.
    Uma linha "- ..." por usina, na ordem dos cartões: é por ela que o campo-rondas.js corta quando há busca."""
    if coluna["sem_dono"] or faixa == "dia":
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


def _por_dono(linhas, por, carteira) -> list[dict]:
    """[{nome, sem_dono, n, carteira, usinas}] de cada supervisor: quem deve mais primeiro, a sem dono por último."""
    dele = {}
    for x in linhas:
        dele.setdefault(x[por], []).append(x)
    grupos = [{"nome": nome, "sem_dono": xs[0]["sem_" + por], "n": len(xs), "carteira": carteira[nome], "usinas": xs}
              for nome, xs in dele.items()]
    return sorted(grupos, key=lambda g: (g["sem_dono"], -g["n"], visao._norm_nome(g["nome"])))


def _matriz(linhas) -> dict:
    """Quantas usinas em cada par de níveis: uma linha por vegetação (o 5 em cima), uma casa por sujidade."""
    n = Counter((x["vegetacao"], x["sujidade"]) for x in linhas if x["vegetacao"] and x["sujidade"])
    com = sum(n.values())
    return {"linhas": [{"vegetacao": v, "casas": [n[v, s] for s in NIVEIS]} for v in reversed(NIVEIS)],
            "com": com, "sem": len(linhas) - com, "maior": max(n.values(), default=0)}


def montar(cobertura, por="campo", faixa="", ver="", hoje: date | None = None, recorte=(), *, cliente="", leituras=None,
           sujidade=0, vegetacao=0) -> dict:
    """O mural das usinas de ronda cobrada recebidas (já filtradas, menos por cliente e por nível, que são daqui). Valor
    fora da lista cai no padrão. `leituras`: {usina_id: a última leitura de sujidade e vegetação} (`responsaveis.limpeza`).
    - `cobradas`, `em_dia`, `atrasadas`, `total` (as pendentes: nunca e atrasadas) e `faixas` não olham a faixa escolhida (são os números do alto, que a escolhem); do mesmo jeito,
      `clientes` não olha o cliente escolhido e a `matriz` não olha os níveis: escolher um não esconde os outros;
    - `colunas` (uma por supervisor, quem deve mais primeiro, a sem dono por último) e `lista` são as pendentes (ou as
      em dia, quando se escolhe esse número); a `carteira` da coluna são todas as usinas cobradas da pessoa, com e sem ronda em dia;
    - `prioridade`: todas as cobradas, em dia inclusive, pelo índice (a em dia com mato alto passa na frente da atrasada);
    - `sem_30`: as sem ronda há 30 dias ou mais, sempre por supervisor de contrato (Levi: "a gente pode separar por
      supervisor de contrato");
    - `recorte`: os filtros que já cortaram a `cobertura`, por extenso ("cliente Thopen"). A carteira é a de dentro deles, e
      a tela e a cobrança dizem isso."""
    por = por if por in PAPEIS else "campo"
    ver = ver if ver in VISOES else VISOES[0]
    faixa = faixa if faixa in RECORTES else ""
    leituras = leituras or {}

    def do_nivel(x):
        return (not sujidade or x["sujidade"] == sujidade) and (not vegetacao or x["vegetacao"] == vegetacao)

    def da_faixa(x):
        return not faixa or (x["faixa"] in ATRASADAS if faixa == "atr" else x["faixa"] == ("" if faixa == "dia" else faixa))

    def na_lista(x):
        """As pendentes; as em dia só entram quando a pessoa escolhe o número delas."""
        return da_faixa(x) and bool(x["faixa"] or faixa == "dia")
    de_todos = [_linha(c, leituras.get(c["usina_id"])) for c in cobertura]
    do_cliente = [x for x in de_todos if not cliente or x["cliente"] == _limpo(cliente)]
    linhas = [x for x in do_cliente if do_nivel(x)]
    # a pior primeiro (nunca = 999, na frente); no empate, o nome sem acento, para "Água" não cair depois do Z
    por_atraso = sorted(linhas, key=lambda x: (-x["dias"], visao._norm_nome(x["usina"])))
    todas, lista = [x for x in por_atraso if x["faixa"]], [x for x in por_atraso if na_lista(x)]
    faixas = _por_faixa(todas)
    colunas = _por_dono(lista, por, Counter(x[por] for x in linhas))
    for c in colunas:
        c["faixas"], c["cobranca"] = _por_faixa(c["usinas"]), cobranca(c, por, faixa, hoje, recorte)
    por_cliente = [x for x in de_todos if do_nivel(x) and x["cliente"]]
    deve = Counter(x["cliente"] for x in por_cliente if na_lista(x))
    carteira = Counter(x["cliente"] for x in por_cliente)
    nomes = set(deve) | ({_limpo(cliente)} if cliente else set())
    return {"por": por, "ver": ver, "faixa": faixa, "papel": PAPEIS[por][0], "recorte": list(recorte), "cobradas": len(linhas),
            "em_dia": len(linhas) - len(todas), "atrasadas": sum(faixas[f] for f in ATRASADAS),
            "total": len(todas), "faixas": faixas, "colunas": colunas, "lista": lista,
            "clientes": [{"nome": n, "n": deve[n], "carteira": carteira[n], "escolhido": n == _limpo(cliente)}
                         for n in sorted(nomes, key=lambda n: (-deve[n], visao._norm_nome(n)))],
            "prioridade": sorted((x for x in linhas if da_faixa(x)),
                                 key=lambda x: (-x["indice"], -x["dias"], visao._norm_nome(x["usina"]))),
            "matriz": _matriz([x for x in do_cliente if da_faixa(x)]), "sujidade": sujidade, "vegetacao": vegetacao,
            "sem_30": _por_dono([x for x in lista if x["faixa"] in ("nunca", "30")], "contrato",
                                Counter(x["contrato"] for x in linhas))}
