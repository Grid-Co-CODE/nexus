"""O que a tela dos casos de ETM mostra (Levi, 03/12/2026): o cartão, as colunas do quadro, os avisos do topo e os
filtros. PURA de propósito (sem Flask e sem ler o livro): quem chama passa o Retrato e os textos já abertos
(`livro.abrir`, `id` do evento -> dict), e o teste monta tudo com objetos simples.

Os dias são sempre os de Brasília (regra 7): um `mudou_em` de 01:30 UTC de 04/12 é de 03/12, e "hoje" é a `date` que o
chamador passa. Sem robô nesta entrega, o sinal sai da origem e do estado; a entrega 2 troca pela régua.
"""
import re
import unicodedata
from urllib.parse import urlencode
from datetime import date, datetime, timedelta, timezone

from . import fluxo
from . import onde as ON
from .diagnosticos import SEM_NOME
from .casos import _folio, _hora   # a mesma leitura de hora do `casos` (puro): a do Fracttal sem fuso é de Brasília
from .linha_do_tempo import _dia_txt

BRT = timezone(timedelta(hours=-3))
DIAS_RESOLVIDO = 30       # o Resolvido do quadro mostra só o que fechou nos últimos 30 dias (spec, seção 5)
DIAS_VERMELHO = 30        # o "quando" fica vermelho a partir de 30 dias de caso aberto (spec 8.6)
SEM_RESPONSAVEL = "Sem responsável"
SEM_ETM = "ETM sem cadastro no Fracttal"
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")

# (campo, rótulo, o "todos", o plural do "N selecionad..."), na ordem do painel; o mesmo desenho do `pcm.quadro`
CAMPOS_PAINEL = (("cli", "Cliente", "Todos os clientes", "clientes"), ("usina", "Usina", "Todas as usinas", "usinas"),
                 ("estado", "Estado", "Todos os estados", "estados"), ("origem", "Origem", "Todas as origens", "origens"),
                 ("regra", "Regra do robô", "Todas as regras", "regras"),
                 ("resp", "Responsável", "Todos os responsáveis", "responsáveis"),
                 ("mes", "Aberto em", "Qualquer mês", "meses"))

_ORIGEM = {"pessoa": "Pessoa", "fracttal": "Fracttal", "migracao": "Virada"}
_REGRA = {"pessoa": "Apontado", "fracttal": "OS do Fracttal", "migracao": "Antes dos casos"}


def _norm(s) -> str:
    """Sem acento nem caixa: "fernandopolis" acha "Fernandópolis"."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _dia(d: datetime) -> date:
    """O dia de Brasília; sem fuso, a hora já é de Brasília (a mesma régua do `casos`)."""
    return (d.astimezone(BRT) if d.tzinfo else d).date()


def _dd_mm(d: datetime, hoje: date) -> str:
    """O dia do "Resolvido em" (cartão, Lista e gaveta), com o ano só quando é de outro ano: a régua da linha do tempo
    (`linha_do_tempo._dia_txt`). Levi, 06/12/2026: a data de outro ano sem o ano parece do futuro (o "aberto em 19/12"
    da Timon 100, lido a 06/12/2026)."""
    return _dia_txt(d, hoje)


def _dias(d: datetime, hoje: date) -> int:
    return max((hoje - _dia(d)).days, 0)


def _em_dias(n: int) -> str:
    return "hoje" if n == 0 else "1 dia" if n == 1 else f"{n} dias"


def _pai_corrente(cic, r) -> str:
    """O folio da OS pai corrente do ciclo ("" sem OS): a ABERTA de maior `criada_iso`; sem aberta, a de maior
    `criada_iso`. Nunca a ordem de entrada (C1/R25 da revisão final, 04/12/2026): no caso migrado o R15 põe as concluídas
    a conferir no ciclo DEPOIS das abertas, e o `pais[-1]` dava ao cartão, ao responsável (também filtro) e à gaveta a OS
    de setembro já concluída. A OS sem `criada_iso` na cópia fica atrás; o nº desempata (o Fracttal numera em ordem)."""
    if not cic.pais:
        return ""

    def chave(f: str) -> tuple:
        o = r.oss.get(f) or {}
        criada = _hora(o.get("criada_iso"), BRT)
        return _aberta(o), criada is not None, criada or datetime.min.replace(tzinfo=BRT), int(f) if f.isdigit() else 0
    return max(cic.pais, key=chave)


def _etm(cic, caso, r) -> str:
    """Spec 4.1: o Confirmar só grava `etm_escolhida` quando o analista digitou, então o ciclo muitas vezes não tem ETM.
    A cadeia: as do ciclo; os códigos das OS pai que são ETM da usina; a única ETM da usina; senão o aviso."""
    if cic.etms:
        return ", ".join(cic.etms)
    da_usina = r.etms_da_usina.get(caso.usina_id) or []
    codigos = []
    for f in cic.pais:
        cod = str(r.oss.get(f, {}).get("codigo") or "").strip()
        if cod in da_usina and cod not in codigos:
            codigos.append(cod)
    if codigos:
        return ", ".join(codigos)
    return da_usina[0] if len(da_usina) == 1 else SEM_ETM


def _sinal(cic) -> tuple[str, str]:
    if cic.estado == "res":
        return "ok", "Normal"
    if cic.estado == "des":
        return "des", fluxo.NOME["des"]
    if cic.estado == "sug":
        return "info", "Apontado"
    return ("ale", "Em OS") if cic.pais else ("info", "Sem OS")


def _texto_do(textos: dict, eid: str) -> str:
    return str((textos.get(eid) or {}).get("texto") or "").strip() if eid else ""


def problema(cic, textos: dict) -> str:
    """O problema que uma pessoa escreveu no ciclo: o `problema` (05/12/2026), senão o texto de quem apontou; "" sem
    nenhum (o título da OS não é o problema: é o derivado, que só a `_frase` usa)."""
    return _texto_do(textos, cic.problema_id) or _texto_do(textos, cic.apontado_id)


def _frase(cic, pai: dict, textos: dict, hoje: date) -> str:
    if cic.estado == "res":
        quando = _dd_mm(cic.resolvido_em or cic.mudou_em, hoje)
        return (f"Resolvido em {quando} (antes dos casos)" if cic.resolvido_por == "migracao"
                else f"Resolvido em {quando} pelo analista")
    # o problema escrito vale no lugar do derivado, no cartão, na lista e na gaveta (Levi, 05/12/2026)
    return problema(cic, textos) or str(pai.get("titulo") or "").strip() or "Sem OS no ciclo"


def cartao(caso, r, textos: dict, hoje: date) -> dict:
    """O cartão de um caso (o ciclo atual). `dias` (desde que o caso abriu; no Resolvido, desde o resolvido) fica para a
    ordem das colunas e o "Mais antigo" do topo (`avisos`)."""
    cic = caso.atual
    res = cic.estado == "res"
    topo = _pai_corrente(cic, r)
    pai = (r.oss.get(topo) or {}) if topo else {}
    sinal, palavra = _sinal(cic)
    nome = r.usina(caso.usina_id)
    # o dia em que o caso ENTROU na coluna (o "N entraram hoje"); o Resolvido migrado tem aberto_em = mudou_em = a
    # virada, DEPOIS da conclusão: o dia do resolvido sai do `resolvido_em`
    entrou = (cic.resolvido_em or cic.mudou_em) if res else cic.mudou_em
    # a idade do cartão é a do CASO ABERTO, não a do tempo na coluna (I3/R28 da revisão final, 04/12/2026; spec 8.6:
    # "há quanto tempo o caso está aberto"): contada da coluna, todo caso migrado dizia "hoje" no dia da virada, nada
    # ficava vermelho e o cartão e a gaveta ("Aberto há") discordavam. O ciclo migrado começa na OS mais antiga dele
    # (`casos`). O Resolvido conta do resolvido (os 30 dias da coluna) e o Descartado, do descarte (os "N descartados
    # em 30 dias" do pé do Sugerido)
    desde = entrou if res or cic.estado == "des" else cic.aberto_em
    dias = _dias(desde, hoje)
    etm = _etm(cic, caso, r)
    # o que não é UM código encolhe no pé do cartão (etm.css): o aviso e a lista de ETMs (revisão da rodada 3: com
    # "X-ESTM1, X-ESTM2" inteiro, o "N OS" cortava no meio a 1440 px)
    etm_encolhe = etm == SEM_ETM or ", " in etm
    return {"caso_id": caso.caso_id, "estado": cic.estado, "os_topo": f"OS {topo}" if topo else "Sem OS",
            "sinal": sinal, "sinal_palavra": palavra, "regra": _REGRA.get(cic.origem, ""), "voltou": caso.voltou,
            "usina": nome.get("usina") or "", "cliente": nome.get("cliente") or "", "frase": _frase(cic, pai, textos, hoje),
            "etm": etm, "etm_encolhe": etm_encolhe, "n_os": len(cic.pais), "responsavel": str(pai.get("responsavel") or "").strip(),
            "quando": f"em {_dd_mm(desde, hoje)}" if res else _em_dias(dias),
            "quando_mal": not res and cic.estado != "des" and dias >= DIAS_VERMELHO,
            "novo_hoje": _dia(entrou) == hoje, "origem": _ORIGEM.get(cic.origem, ""),
            "mes": f"{MESES[_dia(cic.aberto_em).month - 1]}/{_dia(cic.aberto_em).year}", "dias": dias,
            # onde está o problema (Levi, 07/12/2026, rodada 5), no texto curto da lista: "IPOA · GHI"; "" = não apontado
            "onde": ON.curto(cic.onde)}


def colunas(cartoes: list[dict], hoje: date) -> list[dict]:
    """As cinco colunas do quadro. O descartado não é coluna; o Resolvido só tem o que fechou nos últimos 30 dias. Sem o
    subtítulo de quem age (Levi, 06/12/2026: "Pode tirar a informação das OSs filhas"; tirar só a do Em tratamento
    desalinharia as colunas, e o "Entenda esta tela" já explica cada uma)."""
    por = {e: [] for e in fluxo.COLUNAS}
    for k in cartoes:
        if k["estado"] in por and (k["estado"] != "res" or k["dias"] <= DIAS_RESOLVIDO):
            por[k["estado"]].append(k)
    maior = max((len(v) for v in por.values()), default=0)
    out = []
    for e in fluxo.COLUNAS:
        lista = sorted(por[e], key=lambda k: k["dias"], reverse=e != "res")   # o aberto há mais tempo em cima; o Resolvido, o mais novo
        n = len(lista)
        out.append({"id": e, "nome": fluxo.NOME[e], "n": n, "unidade": "caso" if n == 1 else "casos",
                    "novas": sum(1 for k in lista if k["novo_hoje"]), "pico": n > 0 and n == maior,
                    "largura": round(n / maior * 100) if maior else 0, "cartoes": lista})
    return out


def avisos(cartoes: list[dict]) -> list[dict]:
    """Os selos ao lado do título, só o que pede ação (Levi, 06/12/2026: "Essa página inicial quase metade é de mera
    formalidade [...] Ali tem 57 casos abertos e logo abaixo tem 64 casos. [...] alguém perguntou isso? [...] bota em
    paralelo com o título 'ETMs' só as informações diretas"). Saíram a frase do parecer e a conta embaixo da barra; as
    contas são as MESMAS do parecer de antes, sobre os casos em andamento (nem o resolvido nem o descartado): as sugestões
    que esperam o analista e os casos que voltaram, só com N > 0, e o mais antigo pela abertura (I3/R28), vermelho como o
    "quando" do cartão (`quando_mal`). Nenhuma contagem total de casos ou de usinas. Texto puro: o template escapa.
    `{"tipo": "sug" | "volta" | "antigo", "texto", "tom"}`; o do mais antigo leva o `caso_id` (o selo abre o caso)."""
    abertos = [k for k in cartoes if k["estado"] not in ("res", "des")]
    if not abertos:
        return []
    out = []
    sug = sum(1 for k in abertos if k["estado"] == "sug")
    if sug:
        out.append({"tipo": "sug", "tom": "info",
                    "texto": f"{sug} {'sugestão espera' if sug == 1 else 'sugestões esperam'} o analista"})
    volt = sum(1 for k in abertos if k["voltou"])
    if volt:
        out.append({"tipo": "volta", "tom": "ale",
                    "texto": "1 voltou depois de resolvido" if volt == 1 else f"{volt} voltaram depois de resolvidos"})
    velho = max(abertos, key=lambda k: k["dias"])
    out.append({"tipo": "antigo", "texto": f"Mais antigo: {velho['usina']}, {_em_dias(velho['dias'])}",
                "tom": "crit" if velho["quando_mal"] else "", "caso_id": velho["caso_id"], "usina": velho["usina"]})
    return out


def valor(cartao: dict, campo: str) -> str:
    """O valor do cartão em cada campo do painel ("" = sem valor, que nenhum filtro lista)."""
    return {"cli": cartao["cliente"], "usina": cartao["usina"], "estado": fluxo.NOME.get(cartao["estado"], ""),
            "origem": cartao["origem"], "regra": "Sem regra do robô", "resp": cartao["responsavel"] or SEM_RESPONSAVEL,
            "mes": cartao["mes"]}[campo]


def filtros_da_url(args) -> tuple[dict[str, set[str]], str]:
    """Os filtros repetidos da URL (`estado=A&estado=B`) e a busca `q` à parte."""
    filtros = {}
    for campo, *_ in CAMPOS_PAINEL:
        escolhidos = {v.strip() for v in args.getlist(campo) if str(v).strip()}
        if escolhidos:
            filtros[campo] = escolhidos
    return filtros, str(args.get("q") or "").strip()


def _busca(cartoes: list[dict], q: str) -> list[dict]:
    termo = _norm(q)
    if not termo:
        return list(cartoes)
    return [k for k in cartoes if termo in _norm(" ".join(
        (k["usina"], k["cliente"], k["os_topo"], k["responsavel"], k["frase"])))]


def filtrar(cartoes: list[dict], filtros: dict[str, set[str]], q: str) -> list[dict]:
    return [k for k in _busca(cartoes, q)
            if all(valor(k, campo) in escolhidos for campo, escolhidos in filtros.items() if escolhidos)]


def _chave_mes(m: str) -> tuple:
    mes, _, ano = m.partition("/")
    return (-int(ano), -(MESES.index(mes) + 1)) if mes in MESES and ano.isdigit() else (0, 0)


def painel(cartoes: list[dict], filtros: dict[str, set[str]], q: str) -> dict:
    """O `#qf_dados` do painel de filtros, no formato do `pcm.quadro.painel_filtros`: as linhas levam só a busca (ela só
    muda pelo servidor) e a página recontém a cascata ao marcar. Cada linha tem o índice do valor de cada campo em
    `valores` (-1 = sem valor); o escolhido que a busca não tem vai ao fim, porque a tela não esconde o filtro que vale."""
    linhas = _busca(cartoes, q)
    campos = [c[0] for c in CAMPOS_PAINEL]
    valores = {}
    for campo in campos:
        tem = {valor(k, campo) for k in linhas} - {""}
        if campo == "estado":
            lista = [fluxo.NOME[e] for e in fluxo.ESTADOS if fluxo.NOME[e] in tem]
        elif campo == "mes":
            lista = sorted(tem, key=_chave_mes)
        else:
            lista = sorted(tem, key=_norm)
        lista += [v for v in sorted(filtros.get(campo) or (), key=_norm) if v not in lista]
        valores[campo] = lista
    indice = {c: {v: i for i, v in enumerate(lst)} for c, lst in valores.items()}
    return {"campos": campos, "valores": valores,
            "linhas": [[indice[c].get(valor(k, c), -1) for c in campos] for k in linhas], "fora": []}


_DATA_DO_CAMPO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


def data_do_incidente(o: dict) -> str:
    """A data do incidente da OS no formato do campo do Tradicional (`AAAA-MM-DDTHH:MM`, Brasília): o `evento_local` da
    cópia (`os_equipe._cartao`). Fora desse formato (a cópia sem a data do incidente), "": sem dado não se inventa, e o
    campo começa em agora."""
    s = str((o or {}).get("evento_local") or "").strip()
    return s if _DATA_DO_CAMPO.fullmatch(s) else ""


def criar_os_url(etm_codigo: str, observacao: str, pai: dict | None = None) -> str:
    """O endereço do Criar OS aberto com o ETM, o problema escrito e, se há, a OS pai (Levi, 03/12/2026: o caso de ETM
    abre a OS com o sinal já escrito). Passa pelo `/os/_nexus/ir`, que leva a consulta inteira para a tela; o
    `/os/_nexus/criar` corta tudo menos o `ativo` e perderia a observação.

    A filha leva a data do incidente da pai (`pai["data"]`, Levi, 06/12/2026: "no que está em OS-filha tem que puxar a
    data do incidente certinho"), a mesma régua do "Criar OS" da página da OS (24/10/2026); o Tradicional a põe no campo
    (`tradicional_web.data_sugerida`). Sem ela, ou torta, nada vai."""
    # importado aqui: o `na_raiz` pede o Flask, e este módulo é puro e testável sem ele
    from ...prefixo import na_raiz
    q = {"ativo": etm_codigo, "observacao": observacao}
    if pai:
        q.update({"os_pai": pai["wid"], "os_pai_folio": pai["os"]})
        data = str(pai.get("data") or "").strip()
        if _DATA_DO_CAMPO.fullmatch(data):
            q["data"] = data
    return na_raiz("/os/_nexus/ir") + "?" + urlencode({"url": "/os/tradicional?" + urlencode(q)})


# ── a gaveta do caso (03/12/2026) ─────────────────────────────────────────────────────────────────────────────────────
# O que a gaveta mostra além do cartão: os fatos, as OS do ciclo com as filhas embaixo da pai, as ações que ESTA pessoa
# pode NESTE estado (spec 4.2 e 8.1) e o Criar OS já preenchido. A rota junta a linha do tempo (`linha_do_tempo`). O
# comentário vai sempre ao caso (Levi, 06/12/2026: "o 'Comentar em' não importa [...] Deixe só comentário mesmo"): a
# gaveta não lista mais as OS para comentar nelas.
_FECHADAS = ("Concluída", "Cancelada")           # o `casos.CONCLUIDA`/`CANCELADA` (o `os_equipe.STATUS_OS` da cópia)


def _aberta(o: dict) -> bool:
    """A OS lida na cópia e ainda aberta no Fracttal: a que o Concluir no Fracttal fecha."""
    st = str((o or {}).get("status") or "").strip()
    return bool(st) and st not in _FECHADAS


def _da_filha(o: dict) -> bool:
    """A OS pai que pode ganhar uma OS filha: a aberta OU a Concluída, nunca a Cancelada (Levi, 06/12/2026: "ou até no
    que está concluído também dá para criar o OS-filha, certo?"; antes, só a aberta). A sem status na cópia fica sem: sem
    dado não se inventa."""
    st = str((o or {}).get("status") or "").strip()
    return bool(st) and st != "Cancelada"


def _etm_do_caso(cic, etms: list[str], r) -> str:
    """O código para o Criar OS: o escolhido no ciclo, senão o de uma OS pai que é ETM da usina, senão a única ETM dela;
    a usina com 2+ ETMs e nenhuma escolhida fica sem (a gaveta pede a escolha antes)."""
    if cic.etms:
        return cic.etms[-1]
    for f in cic.pais:
        cod = str((r.oss.get(f) or {}).get("codigo") or "").strip()
        if cod in etms:
            return cod
    return etms[0] if len(etms) == 1 else ""


def acoes_da_pessoa(estado: str, pais: list, etms: list[str], etms_do_ciclo: list[str], *, pode: bool,
                    pessoa: bool) -> list[str]:
    """As ações que a gaveta oferece (spec 8.1): o setor Performance e o administrador fazem o que o estado deixa; quem
    tem a tela e é de fora só comenta, e comentar pede a pessoa do login (o administrador da senha não tem a quem atribuir).
    O POST confere de novo: a lista só tira da tela o botão que seria recusado."""
    out = []
    if pode:
        if estado == "sug":
            out.append("confirmar")
        elif estado in ("abe", "tra", "con"):
            out.append("ligar_os")
            if pais:
                out.append("desligar_os")
            if len(etms) >= 2 and any(e not in etms_do_ciclo for e in etms):
                out.append("etm")
            out += ["diagnostico", "resolver", "mover"]
        elif estado == "res":
            out.append("reabrir")
        if estado in ("sug", "abe", "tra", "con"):
            out.append("problema")          # o lápis do "O problema" (05/12/2026), no caso em andamento
            out.append("onde")              # os botões do "Onde está" (07/12/2026): quem edita o problema edita o onde
    if pessoa:
        out.append("comentar")
    return out


def _de_para(o: dict) -> tuple[str, str]:
    """(quem pediu, o responsável) da OS, para o "de X para Y" da lista de OS da gaveta (Levi, 05/12/2026). Quem pediu é
    o `solicitante` (o `requested_by` do Fracttal) e, sem ele, o `criado_por` (`created_by`); o responsável é o
    `responsavel` da cópia de ETM e, nas filhas e nas ligadas (o `os_equipe._cartao`), o `pessoa` (os dois são o
    `personnel_description`). O que falta fica "" e a gaveta não mostra: sem dado não se inventa."""
    def uma(v):
        return " ".join(str(v or "").split())
    return uma(o.get("solicitante")) or uma(o.get("criado_por")), uma(o.get("responsavel")) or uma(o.get("pessoa"))


# ── o endereço de cada OS na gaveta (revisão da rodada 4, 07/12/2026) ─────────────────────────────────────────────────
# A página da OS das ETMs (`/t/performance/etm/os/N`) lê a OS no Fracttal e, se ela não é de ETM, manda para a da
# Engenharia, que lê de novo: duas leituras na cota de 200 por minuto da empresa. Desde a rodada 4 esse é o caminho de
# todo cartão de filha do Fluxo, do "Abrir a OS" dos três pontos e do Raio X ao lado da gaveta. Quando a cópia já diz
# que a OS NÃO é de ETM, o link vai direto à página da Engenharia; quando não sabe, fica o caminho de sempre.
def fora_da_etm(r, f: str, eh_etm=None) -> bool:
    """A cópia diz que a OS `f` não é de ETM: ela não está na cópia de ETM, está numa das outras (a das filhas ou a das
    ligadas) e TODO ativo dela tem o código conferido fora da lista das ETMs (`eh_etm(codigo) is False`, a mesma regra
    do `_codigo_da_etm` da página com a lista lida). Sem a lista (`eh_etm` None ou devolvendo None), sem a OS ou sem
    ativo: False (não se chuta, fica o caminho de sempre)."""
    if not f or eh_etm is None:
        return False
    if any(_folio(o.get("os")) == f for o in (getattr(r, "copia", None) or {}).get("oss") or []):
        return False
    o = (getattr(r, "oss", None) or {}).get(f)
    if not o:
        return False
    ativos = o.get("ativos") or [{"codigo": o.get("codigo")}]
    vistos = [eh_etm(a.get("codigo")) for a in ativos if a.get("codigo")]
    return bool(vistos) and all(v is False for v in vistos)


def url_da_os(r, f: str, eh_etm=None) -> str:
    """O endereço da página da OS na gaveta: o da Engenharia para a OS que a cópia diz não ser de ETM (`fora_da_etm`),
    senão o das ETMs (que confere e, se for o caso, redireciona)."""
    from ...prefixo import na_raiz
    if fora_da_etm(r, f, eh_etm):
        return na_raiz(f"/t/engenharia/equipe/os/{f}")
    return na_raiz(f"/t/performance/etm/os/{f}")


def gaveta(caso, r, textos: dict, hoje: date, *, pode: bool, pessoa: bool, eh_etm=None) -> dict:
    """O JSON da gaveta sem a linha do tempo. `fatos` é um dict (a ordem de mostrar é da página: o `jsonify` ordena as
    chaves). `eh_etm`: o `leitura.eh_etm` (o código é de ETM?), para o endereço de cada OS (`url_da_os`); sem ele, todas
    vão pela página das ETMs."""
    from .linha_do_tempo import wid_da_os
    k = cartao(caso, r, textos, hoje)
    cic = caso.atual
    est = cic.estado
    etms = list(r.etms_da_usina.get(caso.usina_id) or [])
    etiquetas = [{"texto": k["sinal_palavra"], "tom": k["sinal"]}]
    if caso.voltou:
        etiquetas.append({"texto": f"Voltou {caso.voltou}×", "tom": "volta"})
    # o nome pelo catálogo do livro (05/12/2026: os 4 do app de ETM e os que as pessoas acrescentam na gaveta). O id que o
    # catálogo não conhece leva o nome VAZIO no JSON (a etiqueta diz "sem nome"): com o "sem nome" no JSON, a janela do
    # Resolver vinha preenchida com ele e oferecia "Adicionar «sem nome»" (revisão da rodada 2, 05/12/2026)
    diagnostico = ({"id": cic.diagnostico_id, "nome": r.diagnosticos.get(cic.diagnostico_id) or ""}
                   if cic.diagnostico_id else None)
    if diagnostico:
        etiquetas.append({"texto": "Diagnóstico: " + (diagnostico["nome"] or SEM_NOME), "tom": ""})
    n_filhas = sum(len(fs) for fs in cic.filhas.values())
    n_pais = len(cic.pais)
    os_txt = "Nenhuma" if not n_pais else f"{n_pais} {'pai' if n_pais == 1 else 'pais'}" + (
        f" · {n_filhas} {'filha' if n_filhas == 1 else 'filhas'}" if n_filhas else "")
    fatos = {"Estado": fluxo.NOME.get(est, est), "ETM": k["etm"], "OS": os_txt,
             "Responsável": k["responsavel"] or SEM_RESPONSAVEL}
    mal = []
    if est == "res":
        fatos["Resolvido em"] = _dd_mm(cic.resolvido_em or cic.mudou_em, hoje)
    else:
        dias = _dias(cic.aberto_em, hoje)
        fatos["Aberto há"] = "menos de 1 dia" if dias == 0 else _em_dias(dias)
        if est != "des" and dias >= DIAS_VERMELHO:
            mal.append("Aberto há")

    def os_(f: str, pai: bool) -> dict:
        o = r.oss.get(f) or {}
        wid = wid_da_os(r, f)
        de, para = _de_para(o)
        d = {"folio": f, "wid": wid, "status": str(o.get("status") or "").strip(),
             "titulo": str(o.get("titulo") or "").strip(), "url": url_da_os(r, f, eh_etm),
             "concluir": bool(pai and pode and wid and _aberta(o)), "de": de, "para": para}
        if pai:
            d["filhas"] = [os_(x, False) for x in cic.filhas.get(f) or []]
        return d
    oss = [os_(f, True) for f in cic.pais]
    criar = None
    etm = _etm_do_caso(cic, etms, r)
    if pode and est in ("abe", "tra", "con") and etm:
        usina = k["usina"]
        escrito = problema(cic, textos)
        criar = {"pai": criar_os_url(etm, f"Caso de ETM · {usina}" + (f": {escrito}" if escrito else "")),
                 "filha": {o["folio"]: criar_os_url(etm, f"Caso de ETM · {usina} · filha da OS {o['folio']}",
                                                    pai={"wid": o["wid"], "os": o["folio"],
                                                         "data": data_do_incidente(r.oss.get(o["folio"]))})
                           for o in oss if o["wid"] and _da_filha(r.oss.get(o["folio"]) or {})}}

    # o Fluxo da OS (Levi, 06/12/2026: "estilo de card, seta, linha"): as pais da mais antiga para a mais nova, pela
    # `criada_iso` da cópia (a seta desce nessa ordem); a sem data fica no fim, o nº desempata (o Fracttal numera em ordem)
    def antiga(f: str) -> tuple:
        criada = _hora((r.oss.get(f) or {}).get("criada_iso"), BRT)
        return criada is None, criada or datetime.min.replace(tzinfo=BRT), int(f) if f.isdigit() else 0
    return {"caso_id": caso.caso_id, "usina": k["usina"], "cliente": k["cliente"], "estado": est,
            "estado_nome": fluxo.NOME.get(est, est), "frase": k["frase"], "origem": k["origem"], "voltou": caso.voltou,
            "etiquetas": etiquetas, "fatos": fatos, "mal": mal, "etms": etms, "etms_do_ciclo": list(cic.etms),
            "acoes": acoes_da_pessoa(est, cic.pais, etms, cic.etms, pode=pode, pessoa=pessoa),
            "oss": oss, "fluxo": sorted(cic.pais, key=antiga), "diagnosticos": [[i, n] for i, n in r.diagnosticos.items()],
            "diagnostico": diagnostico, "criar_os": criar,
            # o problema que uma pessoa escreveu (o campo do lápis começa nele) e se foi escrito à mão (o título "O
            # problema" no lugar de "O que foi apontado")
            "problema": problema(cic, textos), "problema_escrito": bool(_texto_do(textos, cic.problema_id)),
            # onde está o problema (Levi, 07/12/2026, rodada 5): os códigos dos canais, na ordem dos botões, e o texto
            # curto (o mesmo da lista; o dossiê do resumo também o leva)
            "onde": list(cic.onde), "onde_texto": ON.curto(cic.onde)}


# ── os três pontos das linhas de OS da linha do tempo (rodada 4, Levi, 06/12/2026) ──────────────────────────────────────
# "no histórico do Fractal, ao passar o mouse em cima da OS, mostrasse os 3 pontos [...] E aí a parte de concluir, e
# criar o S-filha": as ações saíram da lista "OS do caso" (que virou o Fluxo da OS, só de leitura) e foram para o menu
# de cada linha de OS. A regra é da OS, não do bloco em que a linha caiu: a OS pai do caso migrado nasceu antes da virada
# e a linha dela está no "Histórico no Fracttal" (ciclo 0), mas ela é pai do ciclo corrente (`g.oss`) e as ações dela
# precisam estar em algum lugar. O que é de outro ciclo, ou de antes do caso sem ser pai dele, só abre.
# Uma linha só por OS leva as ações (revisão da rodada 4, 07/12/2026): a pai com linha no Histórico E no ciclo corrente
# ganhava o menu completo nas duas, e dois lugares do Concluir com o mesmo nº (o Concluir aberto no Histórico pulava para
# a linha do ciclo na releitura). As ações vão na linha do ciclo corrente; a do Histórico só as leva se a OS não tiver
# linha no ciclo (o caso migrado). Toda outra linha da mesma OS fica com o "Abrir a OS".
def menu_da_os(g: dict, folio: str, *, do_caso: bool) -> list[str]:
    """Os itens do menu de uma linha de OS, na ordem de mostrar: "abrir" (toda linha, todos que veem a gaveta),
    "concluir" (a pai do ciclo aberta no Fracttal, para quem pode: o `concluir` da gaveta), "filha" (a pai do ciclo com
    o Criar OS filha montado: quem pode, no Aberto, Em tratamento ou Em conferência, com a OS aberta ou Concluída) e
    "desligar" (a pai, para quem pode: o `desligar_os` das ações). `do_caso`: a linha está no ciclo corrente ou no
    Histórico no Fracttal (a linha de um ciclo anterior só abre). Sem o nº, nada."""
    if not folio:
        return []
    itens = ["abrir"]
    o = next((x for x in g.get("oss") or [] if x.get("folio") == folio), None) if do_caso else None
    if o is None:
        return itens
    if o.get("concluir"):
        itens.append("concluir")
    if ((g.get("criar_os") or {}).get("filha") or {}).get(folio):
        itens.append("filha")
    if "desligar_os" in (g.get("acoes") or []):
        itens.append("desligar")
    return itens


def pendurar_menus(g: dict, blocos: list[dict], ciclo_atual: int, *, r=None, eh_etm=None) -> list[dict]:
    """Cada linha de OS da linha do tempo (`tipo` "os") ganha o `menu` (`menu_da_os`) e o `url_os` (a página da OS, a do
    Raio X ao lado da gaveta e do "Abrir a OS", por `url_da_os`). As ações de uma OS vão numa linha só: a 1ª do ciclo
    corrente; sem nenhuma lá, a 1ª do Histórico no Fracttal (ciclo 0); as outras dela só abrem. Muda os blocos no lugar e
    os devolve."""
    linhas = [(b.get("ciclo"), p) for b in blocos for p in b.get("passos") or [] if p.get("tipo") == "os"]
    # a ordem de quem leva as ações: o ciclo corrente antes do Histórico; dentro de cada um, a ordem da tela
    vez = sorted(range(len(linhas)), key=lambda i: (0 if linhas[i][0] == ciclo_atual else 1, i))
    com_acoes: set[str] = set()
    for i in vez:
        ciclo, p = linhas[i]
        f = p.get("os") or ""
        menu = menu_da_os(g, f, do_caso=ciclo in (ciclo_atual, 0) and f not in com_acoes)
        if len(menu) > 1:
            com_acoes.add(f)
        p["menu"] = menu
        p["url_os"] = url_da_os(r, f, eh_etm) if f else ""
    return blocos
