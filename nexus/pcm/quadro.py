"""Quadro da semana: a programação em colunas por dia e a reprogramação de tarefas (09/10/2026, Levi: "Eles tem essa
visão [...] no site de PCM, gostaria que tenhamos uma visão dessa no Nexus também e consigamos reprogramar tarefas").

É o quadro da aba Semana do painel do PCM (`novo.html` do gridco-pcm-data: `vSemana`, `cardHTML`, `abrirDet`, a fila
`rp*`), com as mesmas contas: colunas pelos dias que têm tarefa, cartões em ordem de horário (40 por coluna, os demais
contados), turno pela hora de início (manhã 07–12, tarde 12–17, noite 17–07), trajetória da tarefa pelas semanas do
arquivo (OS + os 60 primeiros caracteres da tarefa).

O processo do PCM (Levi com o programador do PCM, 09/10/2026): a programação nasce na quinta; o supervisor e o gestor de
contrato a olham e passam ao PCM; o PCM faz as alterações; no fim da sexta ela é gerada de novo e substitui a de
quinta. "O ideal é que inicie da meia-noite de sábado e finalize na sexta": **criadas após o plano** conta as OS criadas
do sábado 00:00 antes da segunda até a sexta da semana. O painel cortava na DATA da geração (ou na sexta anterior): a OS
criada na sexta, que a geração da sexta já levou, contava como depois do plano (W41: 685 pelo painel, 533 pelo sábado).

Reprogramar não mexe na semana na hora: vira linha de observação, na gramática do motor (a do `rpLinha` do painel, que
o robô do PCM também lê), e vai para onde a semana ainda muda (`destino`):
- **semana em curso** (de segunda a sexta dela): o `Observacoes_Semana_Atual.txt` do repositório do PCM, que o robô do
  PCM aplica na rodada seguinte (reposiciona e empurra as conflitantes, tira a OS, puxa das pendentes);
- **semana que o Nexus gera** e ainda não começou (rascunho do Nexus ou publicada por ele): as observações da semana no
  Nexus (as Observações da tela Gerar), que valem na próxima geração;
- **semana gerada no PC do PCM** que ainda não começou (a W42, a última antes do full Nexus): só "Copiar tudo", para
  colar no painel do PCM, como hoje.
"""
import json
import re
import threading
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from . import comparar as C, geracao, historico_banco as HB, insumos as I, observacoes as O, publicar as PB
from . import retiradas as R
from .semana import _norm

_BRT = timezone(timedelta(hours=-3))
_trava = threading.Lock()

TETO_CARTOES = 40            # por coluna, como o painel: o resto é contado ("+N não exibidas")
DIAS = ("seg", "ter", "qua", "qui", "sex", "sab", "dom")
NOMES_DIA = {"seg": "Segunda", "ter": "Terça", "qua": "Quarta", "qui": "Quinta", "sex": "Sexta", "sab": "Sábado",
             "dom": "Domingo"}
CURTO_DIA = {"seg": "Seg", "ter": "Ter", "qua": "Qua", "qui": "Qui", "sex": "Sex", "sab": "Sáb", "dom": "Dom"}
# Reprogramar só para dia útil: o motor e o robô do PCM só entendem seg a sex. O painel do PCM oferece "sáb", e a
# linha volta "dia não reconhecido" (programacao_v7 `_carregar_pins`, atualizacao_semanal `_parse_observacoes_atual`).
DIAS_REPROGRAMAR = O.DIAS
TURNOS = O.TURNOS
# Preventiva por sigla vai no "modo A" do motor: a sigla no campo de tarefas e o nome do equipamento no "só:"
SIGLAS = ("MPA", "MPS", "MPT", "MPM", "MPQ", "HANDOVER")
ESTADOS = ("Não iniciada", "Em progresso", "Pausada", "Finalizada")
TURNOS_CARTAO = ("Manhã", "Tarde", "Noite", "Sem horário")
FILTROS = ("equipe", "resp", "cliente", "tipo", "estado", "turno", "q")
REGISTRO = "reprogramacoes.jsonl"
CAB_ATUAL = "# Semana {semana}: reprogramação da semana em curso, gravada pelo Nexus"
_CAB_RE = re.compile(r"^#\s*Semana\s+(\d{4}-W\d{2})\b")
_RODADA_RE = re.compile(r"^\d{8}-\d{6}-\d{4}-W\d{2}(-[a-z0-9-]{1,60})?$")


class QuadroErro(RuntimeError):
    pass


def hoje() -> date:
    return datetime.now(_BRT).date()


# ── o que cada linha é ──────────────────────────────────────────────────────────────────────────────────────
def estado(r) -> str:
    """O estado da TAREFA em quatro, como o `_estado` do painel (o arquivo traz "Finalizados", "pausado"...)."""
    s = str(r.get("status_bd") or r.get("status") or "").lower()
    if "finaliz" in s or "conclu" in s:
        return "Finalizada"
    if "pausad" in s:
        return "Pausada"
    if "progress" in s or "execu" in s or "andamento" in s:
        return "Em progresso"
    return "Não iniciada"


def _minutos(h) -> int | None:
    m = re.match(r"^(\d{1,2}):(\d{2})", str(h or ""))
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def turno(h) -> str:
    """Manhã 07–12, tarde 12–17, noite 17–07 (a noite atravessa a meia-noite: é o resto)."""
    m = _minutos(h)
    if m is None:
        return "Sem horário"
    if 420 <= m < 720:
        return "Manhã"
    if 720 <= m < 1020:
        return "Tarde"
    return "Noite"


def dia_de(valor) -> str:
    """ "Terça-feira (13/10)" -> "ter"; sábado e domingo também (o painel ganhou coluna para eles)."""
    n = _norm(valor)
    return next((d for d in DIAS if n.startswith(d)), "")


def usina_curta(u) -> str:
    """ "Thopen - Inhapi 1 - AL" -> "Inhapi 1 - AL": o cliente sai da frente, como no painel."""
    p = str(u or "").split(" - ")
    return " - ".join(p[1:]) if len(p) > 1 else str(u or "")


def classe_tipo(tipo) -> str:
    """A cor do tipo no cartão (classe CSS `q-t--<classe>`)."""
    t = _norm(tipo)
    if t.startswith("corretiva"):
        return "corretiva"
    if t.startswith("religamento"):
        return "religamento"
    if t.startswith("mpa"):
        return "mpa"
    if t.startswith("mps"):
        return "mps"
    if t.startswith(("mpm", "mpq", "mpt", "mpw", "preventiva")):
        return "preventiva"
    if t.startswith("inspe"):
        return "inspecao"
    if t.startswith("handover"):
        return "handover"
    if t.startswith("zeladoria"):
        return "zeladoria"
    return "outro"


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _horas(v) -> str:
    v = round(_num(v), 1)
    return (("%d" % v) if v == int(v) else ("%.1f" % v).replace(".", ",")) + " h"


# ── a semana do PCM: sábado 00:00 a sexta ───────────────────────────────────────────────────────────────────
def janela_do_plano(semana: str) -> tuple[date, date]:
    """(o sábado antes da segunda, a sexta). O plano fecha no fim da sexta anterior; o que nasce do sábado em diante
    chegou depois dele."""
    seg = HB.segunda(semana)
    return seg - timedelta(days=2), seg + timedelta(days=4)


def criada_apos_o_plano(r, janela: tuple[date, date]) -> bool:
    """A `dataCriacao` do arquivo é a hora de Brasília sem fuso (as criações se concentram das 8h às 17h, com o vale
    do almoço ao meio-dia): a data dela basta."""
    d = str(r.get("dataCriacao") or "")[:10]
    return bool(d) and janela[0].isoformat() <= d <= janela[1].isoformat()


# ── a linha de observação (contrato com o motor e com o robô do PCM) ────────────────────────────────────────
def sigla(tipo) -> str | None:
    t = re.sub(r"-.*$", "", str(tipo or "").upper()).strip()
    return ("Handover" if t == "HANDOVER" else t) if t in SIGLAS else None


def chave_da_tarefa(tarefa) -> str:
    """ "[Grid Co.] - MPA - Caixa d'água" -> "Caixa d'água" (o que vai no "só:"). Vírgula e ";" quebrariam a linha."""
    s = re.split(r"\s[-–]\s", str(tarefa or ""))[-1].strip()
    return s.split(",")[0].split(";")[0].strip()


def nome_da_tarefa(tarefa) -> str:
    return str(tarefa or "").split(",")[0].split(";")[0].strip()


def linha(os_id, dia: str, turno_: str = "", tarefa: str = "", tipo: str = "", codigo: str = "") -> str | None:
    """A linha que reprograma, a mesma do `rpLinha` do painel do PCM (e do `linha` de `static/pcm-quadro.js`):

        15269; não                                   a OS sai da semana (sempre a OS inteira)
        15269; sem: [Grid Co.] - MPM - Trafo         só ESTA tarefa sai da semana (dia "sem"; 15/10/2026)
        15269; qua  /  15269; qua; ; tarde           a OS inteira no dia (e no turno)
        15269; qua; MPM; tarde; só: Transformador    preventiva por sigla: só a tarefa daquele equipamento
        15289; ter; Inhapi: vedação dos postes       as outras: o nome da tarefa (até a 1ª vírgula)

    O "sem:" é o campo do motor e do robô do PCM que tira da semana as tarefas da OS cujo nome contém a palavra; aqui a
    palavra é o nome da tarefa até a 1ª vírgula (a vírgula separa palavras no "sem:"). O painel do PCM só tirava a OS
    inteira: Levi, 15/10/2026, "quando o PCM tenta tirar da semana uma tarefa aparece uma notificação de tirar todas
    as tarefas da OS, isso não pode acontecer".

    Com `codigo` (19/10/2026), a SUBTAREFA: a tarefa só naquele ativo, "nome @ CÓDIGO" no lugar do nome
    (`16739; sem: [GreenYellow] - MPT - Inversor @ MCB100-INVR2.7`). O robô e o motor do PCM casam o nome e o código
    (`_casa_tarefa` deles); só pelo nome, tirar ou mover UM dos 15 inversores da OS 16739 levava os 15.

    None quando a tarefa não tem nome que o motor reconheça (a linha viraria a OS inteira)."""
    os_s = str(os_id).strip()
    cod = str(codigo or "").strip()

    def no_ativo(nome: str) -> str:
        return f"{nome} @ {cod}" if cod else nome

    if dia == "não":
        return f"{os_s}; não"
    if dia == "sem":
        nome = nome_da_tarefa(tarefa)
        return f"{os_s}; sem: {no_ativo(nome)}" if nome else None
    if not tarefa:
        return f"{os_s}; {dia}; ; {turno_}" if turno_ else f"{os_s}; {dia}"
    sig = sigla(tipo)
    if sig:
        ch = chave_da_tarefa(tarefa)
        partes = [os_s, dia, sig, turno_, f"só: {no_ativo(ch)}" if ch else ""]
    else:
        nome = nome_da_tarefa(tarefa)
        if not nome:
            return None
        partes = [os_s, dia, no_ativo(nome), turno_]
    return "; ".join(v for i, v in enumerate(partes) if i < 3 or v)


def _token(s) -> tuple[str, str]:
    """ "nome @ CÓDIGO" -> (nome, código), normalizados; sem "@", (nome, "")."""
    s = str(s or "")
    if "@" in s:
        n, _, c = s.rpartition("@")
        return _norm(n), _norm(c)
    return _norm(s), ""


def legivel(s) -> str:
    """ "nome @ CÓDIGO" como a tela diz: "nome (ativo CÓDIGO)"."""
    s = str(s or "")
    if "@" not in s:
        return s
    n, _, c = s.rpartition("@")
    return f"{n.strip()} (ativo {c.strip()})" if n.strip() else f"ativo {c.strip()}"


def tarefas_por_os(sem: dict | None) -> dict[int, list[tuple[str, str]]]:
    """{OS: [(tarefa, código do ativo)]} da semana (agenda e pendentes), para a mescla separar o "sem:" de uma tarefa
    em todos os ativos quando UMA subtarefa dela volta para um dia."""
    out: dict[int, list[tuple[str, str]]] = {}
    for r in ((sem or {}).get("rows") or []) + ((sem or {}).get("pendentes") or []):
        os_s = str(r.get("os_id") or "").strip()
        if os_s.isdigit():
            par = (str(r.get("tarefa") or ""), str(r.get("codigo") or "").strip())
            if par not in out.setdefault(int(os_s), []):
                out[int(os_s)].append(par)
    return out


def _so_sem(regra: dict) -> bool:
    """A linha que só tira tarefas da semana ("OS; sem: ..."), sem dia, tarefa, turno nem "só:"."""
    return (regra.get("tipo") == "fixar" and bool(regra.get("sem")) and not regra.get("dias")
            and not regra.get("tarefas") and not regra.get("so") and not regra.get("turno"))


def _alvo(regra: dict):
    if regra.get("tipo") == "fora":
        return (regra["os"], "fora")
    if _so_sem(regra):
        return (regra["os"], "sem")
    if regra.get("tipo") == "fixar":
        return (regra["os"], tuple(_norm(t) for t in regra.get("tarefas") or []),
                tuple(_norm(s) for s in regra.get("so") or []))
    return None


def _volta(palavra: str, regra: dict):
    """Quanto da palavra do "sem:" a linha por tarefa põe de volta num dia: "tudo", o código do ativo (a linha põe UMA
    subtarefa de uma palavra que tirava a tarefa em todos os ativos) ou None. Na OS de plano a linha diz a tarefa pelo
    "só:" (o campo de tarefas leva a sigla, que todas as tarefas do plano têm: sem "só:", a linha é "o resto do plano",
    e o motor tira o "sem:" antes dela); na comum, pelo nome. A subtarefa ("nome @ CÓDIGO", 19/10/2026) só volta pela
    linha do mesmo ativo ou da tarefa em todos os ativos."""
    pn, pc = _token(palavra)
    if regra.get("so"):
        alvos = [(_token(s), True) for s in regra["so"]]
    else:
        alvos = [(_token(t), False) for t in regra.get("tarefas") or [] if not sigla(t)]
    for (tn, tc), do_so in alvos:
        if not (tn in pn or (not do_so and pn in tn)):
            continue
        if pc and tc and pc != tc:
            continue
        return "tudo" if (pc or not tc) else tc
    return None


def _sem_menos_o_ativo(palavra: str, os_id: int, cod: str, ativos: dict | None) -> list[str]:
    """A palavra do "sem:" que tirava a tarefa em todos os ativos, menos o ativo `cod` que voltou para um dia: uma
    subtarefa por ativo que continua fora. Sem saber os ativos da semana, a palavra sai inteira (a regra de antes)."""
    pn, _ = _token(palavra)
    out = []
    for t, c in (ativos or {}).get(int(os_id), []):
        if c and pn in _norm(t) and _norm(c) != cod:
            w = f"{nome_da_tarefa(t)} @ {c}"
            if w not in out:
                out.append(w)
    return out


def _unicas(palavras) -> list[str]:
    vistas, out = set(), []
    for p in palavras:
        if _norm(p) not in vistas:
            vistas.add(_norm(p))
            out.append(p)
    return out


def mesclar(texto: str, novas: list[str], ativos: dict | None = None) -> tuple[str, dict]:
    """Junta as linhas novas ao texto das observações, sem duplicar ordem para a mesma OS:
    - a linha nova substitui a que já havia para o MESMO alvo (a OS, as tarefas e o "só:");
    - "OS; não" tira todas as linhas daquela OS (a OS sai inteira);
    - a OS inteira num dia tira as linhas por tarefa dela, o "não" e o "sem:" (mudou de ideia);
    - uma linha por tarefa tira o "não" da OS e, do "sem:", a tarefa que ela põe de volta num dia;
    - "OS; sem: ..." (tirar UMA tarefa, 15/10/2026) não mexe nas outras linhas da OS: junta as tarefas tiradas da OS
      numa linha só, a última da OS (o motor guarda só o "sem:" da última linha da OS que tem um, e o robô do PCM soma
      todos: assim os dois tiram as mesmas), levando também o "sem:" escrito à mão numa linha de dia.
    A subtarefa ("nome @ CÓDIGO", 19/10/2026) é um alvo próprio: as subtarefas da mesma tarefa em dias diferentes
    convivem, e a que volta para um dia sai do "sem:" sozinha. Quando o "sem:" tirava a tarefa em TODOS os ativos e só
    uma volta, ele passa a listar uma subtarefa por ativo que continua fora (`ativos`: `tarefas_por_os` da semana).
    O resto (usinas, comentários, outras OS) fica igual e na mesma ordem. Devolve (texto, {novas, saem})."""
    linhas = (texto or "").replace("\r\n", "\n").split("\n")
    while linhas and not linhas[-1].strip():
        linhas.pop()
    originais = set(linhas)
    saem = []

    def sai(l: str, nova: str) -> None:
        if l in originais and l not in saem and l.strip() != nova.strip():
            saem.append(l)

    for nova in novas:
        r = O.ler_linha(nova)
        alvo = _alvo(r)
        if alvo is None:
            raise QuadroErro(f"linha que o motor não entende: {nova}")
        da_os = [O.ler_linha(l) for l in linhas]
        if _so_sem(r):
            palavras = [p for x in da_os if x.get("os") == r["os"] and x.get("tipo") == "fixar" for p in x.get("sem") or []]
            nova = f"{r['os']}; sem: " + ", ".join(_unicas(palavras + list(r["sem"])))
            fica = []
            for l, x in zip(linhas, da_os):
                if x.get("os") == r["os"] and _so_sem(x):
                    sai(l, nova)
                else:
                    fica.append(l)
            linhas = fica + [nova]
            continue
        inteira = r["tipo"] == "fora" or not (r.get("tarefas") or r.get("so"))
        fica = []
        for l, x in zip(linhas, da_os):
            if x.get("os") != r["os"] or x.get("tipo") not in ("fora", "fixar"):
                fica.append(l)
            elif inteira or x["tipo"] == "fora" or _alvo(x) == alvo:
                sai(l, nova)
            elif _so_sem(x):
                resto = []
                for p in x["sem"]:
                    v = _volta(p, r)
                    if v is None:
                        resto.append(p)
                    elif v != "tudo":
                        resto.extend(_sem_menos_o_ativo(p, x["os"], v, ativos))
                if resto == list(x["sem"]):
                    fica.append(l)
                    continue
                sai(l, nova)
                if resto:
                    fica.append(f"{x['os']}; sem: " + ", ".join(resto))
            else:
                fica.append(l)
        linhas = fica + [nova]
    return "\n".join(linhas).strip("\n") + "\n", {"novas": list(novas), "saem": saem}


# ── a semana que o quadro mostra ────────────────────────────────────────────────────────────────────────────
def _os(v) -> str:
    try:
        return str(int(float(v)))
    except (TypeError, ValueError):
        return str(v or "").strip()


def _eh_zeladoria(tipo) -> bool:
    return _norm(tipo).startswith("zeladoria")


def tem_zeladoria(sem: dict) -> bool:
    return any(_eh_zeladoria(r.get("tipo")) for r in (sem.get("rows") or []) + (sem.get("pendentes") or []))


_INDICE_TIPO: dict = {"tarefas": None, "tipo": None}


def _indice_de_tipo(tarefas: list) -> dict:
    """{(OS, tarefa normalizada): tipo} das tarefas da Gestão PCM, feito uma vez por leitura dela (19/10/2026: o Quadro
    normalizava as milhares de tarefas a cada visita). A leitura da Gestão PCM é a mesma lista enquanto vale a cópia
    dela (`fonte.ler_gestao`); lista nova, índice novo."""
    g = _INDICE_TIPO
    if g["tarefas"] is tarefas and g["tipo"] is not None:
        return g["tipo"]
    tipo: dict[tuple[str, str], str] = {}
    for t in tarefas:
        if isinstance(t, dict):
            tipo.setdefault((_os(t.get("os")), _norm(t.get("tarefa"))), str(t.get("tipo") or "").strip())
    g.update(tarefas=tarefas, tipo=tipo)
    return tipo


def tipo_do_fracttal(sem: dict, tarefas: list[dict] | None) -> tuple[dict, int]:
    """O tipo "Zeladoria" que a planilha traz e o Fracttal não confirma volta a ser o tipo do Fracttal (15/10/2026).

    Até a W42 o motor marcava zeladoria pelo NOME da tarefa ("roça" casava com "troca") e a planilha grava esse rótulo
    no tipo. Levi, com o cartão da OS 15290 ("Vargem Grande: troca de módulos danificados", Corretiva no Fracttal):
    "Zeladoria ainda está aparecendo em corretivas na parte de PCM do Nexus". O motor corrigido (zeladoria pelo tipo,
    PCM `fd39672`) não grava mais isso; esta troca acerta as semanas já geradas. O tipo vem das tarefas do Fracttal da
    Gestão PCM (`gestao_pcm.json`), pela OS e pelo nome da tarefa; a tarefa que o Fracttal não tem fica como veio.
    Devolve (semana, quantas linhas mudaram); a semana que entrou não muda."""
    if not tarefas or not tem_zeladoria(sem):
        return sem, 0
    tipo = _indice_de_tipo(tarefas)
    n = 0

    def troca(lst):
        nonlocal n
        out = []
        for r in lst:
            if _eh_zeladoria(r.get("tipo")):
                tp = tipo.get((_os(r.get("os_id")), _norm(r.get("tarefa"))))
                if tp and not _eh_zeladoria(tp):
                    r = dict(r, tipo=tp)
                    n += 1
            out.append(r)
        return out

    novo = dict(sem, rows=troca(sem.get("rows") or []), pendentes=troca(sem.get("pendentes") or []))
    return novo, n


def _hora(v) -> str:
    if v in (None, ""):
        return ""
    if isinstance(v, (time, datetime)):
        return v.strftime("%H:%M")
    return str(v).strip()[:5]


def _cliente(ativo) -> str:
    """O `_extrair_cliente` do robô do PCM: "Cliente - Usina - UF" -> "Cliente"."""
    s = str(ativo or "").strip()
    if not s or "{" in s or "}" in s or " - " not in s:
        return ""
    return s.split(" - ", 1)[0].strip()


_CACHE_RASCUNHO: dict = {}


def semana_do_rascunho(caminho: Path, semana: str) -> dict:
    """A `saida/sombra.xlsx` de uma rodada como semana do quadro, nas chaves do `banco_dados.json` (as do
    `gerar_pcm_json.py` do robô). A planilha não traz o que o robô busca no Fracttal depois (criação, relatório,
    status da OS): o cartão sai sem isso. Guardada pela data do arquivo (ler ~1 MB leva ~1 s)."""
    from . import clientes, supervisores
    chave = (str(caminho), caminho.stat().st_mtime_ns)
    feito = _CACHE_RASCUNHO.get(chave)
    if feito is not None:
        clientes.aplicar(feito, clientes.mapa())     # o cliente pelo nome do cadastro (nexus/pcm/clientes.py)
        supervisores.aplicar(feito, supervisores.mapa())   # o supervisor pelo cadastro (nexus/pcm/supervisores.py)
        return feito
    blocos, pend = C.linhas_da_planilha(caminho)
    rows = [{"cliente": _cliente(b.get("Ativo (Usina)")), "usina": str(b.get("Ativo (Usina)") or "").strip(),
             "cluster": str(b.get("Equipe") or "").strip(), "tipo": str(b.get("Tipo") or "").strip(),
             "dia": str(b.get("Dia") or "").split("(")[0].strip(), "os_id": _os(b.get("OSs ID")),
             "codigo": str(b.get("Código Equipamento") or "").strip(), "tarefa": str(b.get("Tarefa") or ""),
             "responsavel": str(b.get("Responsável") or "").strip(),
             "criticidade": str(b.get("RPN/Prioridade") if b.get("RPN/Prioridade") is not None else ""),
             "etiquetas": str(b.get("Etiquetas") or ""), "status": str(b.get("Estado Tarefa (antes)") or ""),
             "duracao": _num(b.get("Duração (h)")), "h_ini": _hora(b.get("Hora Início")), "h_fim": _hora(b.get("Hora Fim")),
             "desloc": _num(b.get("Desloc (h)")), "reprog": str(b.get("Reprogramada") or ""),
             "vezes": int(_num(b.get("Nº vezes programada")) or 1), "termo": str(b.get("Termografia") or ""),
             "paralelo": str(b.get("Paralelo (terceirizada)") or "")} for b in blocos]
    pendentes = [{"os_id": _os(p.get("OSs ID")), "usina": str(p.get("Ativo") or "").strip(),
                  "cliente": _cliente(p.get("Ativo")), "cluster": str(p.get("Equipe") or "").strip(),
                  "tarefa": str(p.get("Tarefa") or ""), "tipo": str(p.get("Tipo") or "").strip(),
                  "duracao": _num(p.get("Duração (h)")), "motivo": str(p.get("Motivo") or "")} for p in pend]
    seg = HB.segunda(semana)
    out = {"week": semana, "num": seg.isocalendar()[1], "rows": rows, "pendentes": pendentes,
           "dates": {d: (seg + timedelta(days=i)).strftime("%d/%m") for i, d in enumerate(DIAS[:5])},
           "label": f"Semana {seg.isocalendar()[1]} · {seg.strftime('%d/%m')} a {(seg + timedelta(days=4)).strftime('%d/%m/%Y')}"}
    if len(_CACHE_RASCUNHO) > 8:
        _CACHE_RASCUNHO.clear()
    _CACHE_RASCUNHO[chave] = out
    clientes.aplicar(out, clientes.mapa())
    supervisores.aplicar(out, supervisores.mapa())
    return out


def pasta_da_rodada(config, rid: str) -> Path | None:
    """A pasta de uma rodada pelo id, também as de prova ("-foto..."), que a lista da tela Gerar não mostra."""
    if not _RODADA_RE.match(rid or ""):
        return None
    p = geracao.pasta_trabalho(config) / "geracoes" / rid
    return p if (p / "status.json").is_file() and (p / "saida" / "sombra.xlsx").is_file() else None


def rodada_ok(config, rid: str) -> dict | None:
    """O status de uma rodada que terminou bem (também as de prova), com a semana dela; None se não serve ao quadro."""
    p = pasta_da_rodada(config, rid)
    if not p:
        return None
    try:
        st = json.loads((p / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if st.get("estado") != "ok" or not geracao.SEMANA_RE.match(st.get("semana") or ""):
        return None
    return dict(st, id=rid)


def rascunhos(config, dia: date | None = None) -> list[dict]:
    """A geração mais recente de cada semana que ainda não começou (rodada terminada, sem as de prova). A da semana em
    curso fica de fora: em 09/10, a sombra da W41 de 02/10 aparecia como rascunho da semana que o campo já fazia."""
    dia = dia or hoje()
    out = {}
    for st in geracao.ultimas(config, 40):
        w = st.get("semana") or ""
        if st.get("estado") != "ok" or not geracao.SEMANA_RE.match(w) or HB.segunda(w) <= dia:
            continue
        if w not in out and pasta_da_rodada(config, st["id"]):
            out[w] = {"semana": w, "rodada": st["id"], "quando": st.get("fim") or st.get("inicio") or "",
                      "publicada": bool(st.get("publicacao"))}
    return sorted(out.values(), key=lambda r: r["semana"])


def nexus_gera(config, semana: str) -> bool:
    """O Nexus gerou (rodada terminada) ou publicou esta semana: as observações dela no Nexus valem."""
    return any(st.get("semana") == semana and st.get("estado") == "ok" for st in geracao.ultimas(config, 40))


def destino(semana: str, fonte: str, gera_no_nexus: bool, dia: date | None = None) -> dict:
    """Para onde vai a reprogramação desta semana: {"id": atual | nexus | copiar | None, "texto": o porquê}."""
    dia = dia or hoje()
    seg = HB.segunda(semana)
    sex = seg + timedelta(days=4)
    if dia > sex:
        return {"id": None, "texto": "A semana já acabou: reprogramar vale para a semana em curso e as próximas."}
    if fonte == "publicada" and seg <= dia:
        return {"id": "atual", "texto": "Semana em curso: as linhas vão para os ajustes da semana em curso no repositório "
                                        "do PCM, que o robô do PCM aplica na rodada seguinte (até 15 minutos)."}
    if fonte == "rascunho" or gera_no_nexus:
        return {"id": "nexus", "texto": f"As linhas vão para as observações da {semana} no Nexus (Observações, na tela "
                                        "Gerar) e valem na próxima geração da semana."}
    return {"id": "copiar", "texto": "Esta semana foi gerada no PC do PCM: copie as linhas e cole no painel do PCM, "
                                     "como hoje. A partir da semana que o Nexus gerar, elas ficam gravadas aqui."}


# ── o quadro ────────────────────────────────────────────────────────────────────────────────────────────────
# o valor de cada filtro numa linha da semana
_DO_FILTRO = {"equipe": lambda r: str(r.get("cluster") or "").strip(),
              "resp": lambda r: str(r.get("responsavel") or "").strip(),
              "cliente": lambda r: str(r.get("cliente") or "").strip(),
              "tipo": lambda r: str(r.get("tipo") or "").strip(),
              "estado": lambda r: estado(r),
              "turno": lambda r: turno(r.get("h_ini"))}


def opcoes(rows: list[dict], filtros: dict | None = None) -> dict:
    """{filtro: [(valor, tarefas)]}: as opções de cada filtro contadas com os OUTROS filtros aplicados (Levi,
    09/10/2026: "Os filtros tem que se auto filtrar também, pelo o que vi nenhum tem relação alguma com outro"):
    escolhida a equipe, o Responsável e o Cliente só listam os dela. O filtro não conta a si mesmo, para dar para
    trocar de equipe sem limpar o resto. A opção escolhida fica na lista mesmo com 0 (a tela não esconde o filtro que
    está valendo)."""
    filtros = filtros or {}
    out = {}
    for campo, valor_de in _DO_FILTRO.items():
        conta = Counter(valor_de(r) for r in filtrar(rows, {k: v for k, v in filtros.items() if k != campo}))
        conta.pop("", None)
        ordem = {"estado": ESTADOS, "turno": TURNOS_CARTAO}.get(campo)
        valores = [v for v in ordem if conta.get(v)] if ordem else sorted(conta, key=_norm)
        for escolhido in sorted(varios(filtros.get(campo)), key=_norm):
            if escolhido not in valores:
                valores.append(escolhido)
        out[campo] = [(v, conta.get(v, 0)) for v in valores]
    return out


def opcoes_com_outras(rows: list[dict], outras: list[dict], filtros: dict | None = None) -> tuple[dict, dict]:
    """As `opcoes` das tarefas com os valores que só as `outras` linhas têm (as OS da FAMA, `fama_quadro`), e a conta delas
    à parte: ({filtro: [(valor, tarefas)]}, {filtro: {valor: outras}}). O número de cada opção continua sendo o das
    tarefas (revisão de 11/11/2026: somadas, a OS da FAMA virava "tarefa" na lista); a mesma ordem e a mesma regra do
    escolhido sempre na lista."""
    filtros = filtros or {}
    op, fora = opcoes(rows, filtros), opcoes(outras, filtros)
    out, contas = {}, {}
    for campo, lst in op.items():
        f = {v: n for v, n in fora[campo] if n}
        contas[campo] = f
        tarefas = dict(lst)
        valores = {v for v, n in lst if n} | set(f)
        ordem = {"estado": ESTADOS, "turno": TURNOS_CARTAO}.get(campo)
        lista = [v for v in ordem if v in valores] if ordem else sorted(valores, key=_norm)
        for escolhido in sorted(varios(filtros.get(campo)), key=_norm):
            if escolhido not in lista:
                lista.append(escolhido)
        out[campo] = [(v, tarefas.get(v, 0)) for v in lista]
    return out, contas


# Os campos do painel de filtros (16/11/2026, o modelo A do Histórico de OS): (campo, rótulo, o "todos" e o plural do
# "N selecionad..."), na ordem da tela. Equipe e Situação são femininas, como "3 selecionadas" da Usina no Histórico.
CAMPOS_PAINEL = (("equipe", "Equipe", "Todas", "selecionadas"), ("resp", "Responsável", "Todos", "selecionados"),
                 ("cliente", "Cliente", "Todos", "selecionados"), ("tipo", "Tipo", "Todos", "selecionados"),
                 ("estado", "Situação", "Todas", "selecionadas"), ("turno", "Turno", "Todos", "selecionados"))


def painel_filtros(rows: list[dict], outras: list[dict], filtros: dict | None = None) -> dict:
    """O que o painel de filtros precisa para recontar a cascata na página, enquanto a pessoa marca (16/11/2026): com o
    Aplicar do modelo A, nada vai ao servidor até o fim, e a lista montada pelo servidor diria as contas do que já estava
    aplicado (escolhida a RN Sul 01 no painel, o Tipo seguiria oferecendo o que só a SP Leste 02 tem). Vão as linhas da
    semana com a busca aplicada (ela vale para todos os filtros e só muda pelo servidor), uma por tarefa, em números: o
    índice do valor de cada campo em `valores` (-1 = sem valor, que nenhum filtro lista). `fora` são as `outras` (as OS da
    FAMA), contadas à parte como no `opcoes_com_outras`. Os `valores` de cada campo são todos os da busca, na ordem do
    `opcoes`, e mais os escolhidos que ela não tem (a tela não esconde o filtro que vale): a página só esconde e reconta."""
    filtros = filtros or {}
    so_busca = {"q": filtros.get("q")}
    linhas, fora = filtrar(rows, so_busca), filtrar(outras or [], so_busca)
    valores = {}
    for campo, valor_de in _DO_FILTRO.items():
        tem = {valor_de(r) for r in linhas + fora} - {""}
        ordem = {"estado": ESTADOS, "turno": TURNOS_CARTAO}.get(campo)
        lista = [v for v in ordem if v in tem] if ordem else sorted(tem, key=_norm)
        for escolhido in sorted(varios(filtros.get(campo)), key=_norm):
            if escolhido not in lista:
                lista.append(escolhido)
        valores[campo] = lista
    indice = {c: {v: i for i, v in enumerate(lst)} for c, lst in valores.items()}

    def _numeros(r):
        return [indice[c].get(valor_de(r), -1) for c, valor_de in _DO_FILTRO.items()]
    return {"campos": list(_DO_FILTRO), "valores": valores, "linhas": [_numeros(r) for r in linhas],
            "fora": [_numeros(r) for r in fora]}


# Vários valores por filtro (27/10/2026, Levi: "nos filtros também quero poder escolher mais de uma opção"): cada um aceita
# valores, separados por "|" no valor (a tela manda `equipe=A&equipe=B`, e o `telas._ctx_quadro` junta). O "|" não
# aparece em equipe, responsável, cliente, tipo, situação nem turno; os links e a fila de reprogramação levam o valor
# junto como sempre levaram.
SEP = "|"


def varios(v) -> set[str]:
    """Os valores escolhidos de um filtro (vazio = sem filtro)."""
    return {x.strip() for x in str(v or "").split(SEP) if x.strip()}


def filtrar(rows: list[dict], f: dict) -> list[dict]:
    termo = _norm(f.get("q"))
    eq, rp, cl, tp, es, tu = (varios(f.get(k)) for k in ("equipe", "resp", "cliente", "tipo", "estado", "turno"))
    out = []
    for r in rows:
        if eq and str(r.get("cluster") or "").strip() not in eq:
            continue
        if rp and str(r.get("responsavel") or "").strip() not in rp:
            continue
        if cl and str(r.get("cliente") or "").strip() not in cl:
            continue
        if tp and str(r.get("tipo") or "").strip() not in tp:
            continue
        if es and estado(r) not in es:
            continue
        if tu and turno(r.get("h_ini")) not in tu:
            continue
        if termo and termo not in _norm(" ".join(str(r.get(c) or "") for c in ("os_id", "usina", "tarefa", "cluster",
                                                                                "codigo"))):
            continue
        out.append(r)
    return out


def filtrar_pendentes(pend: list[dict], f: dict) -> list[dict]:
    """As pendentes têm cliente, usina, equipe e tipo; responsável, situação e turno não existem nelas."""
    termo = _norm(f.get("q"))
    eq, cl, tp = (varios(f.get(k)) for k in ("equipe", "cliente", "tipo"))
    out = []
    for p in pend:
        if eq and str(p.get("cluster") or "").strip() not in eq:
            continue
        if cl and str(p.get("cliente") or "").strip() not in cl:
            continue
        if tp and str(p.get("tipo") or "").strip() not in tp:
            continue
        if termo and termo not in _norm(" ".join(str(p.get(c) or "") for c in ("os_id", "usina", "tarefa", "cluster"))):
            continue
        out.append(p)
    return out


def _chave(r) -> str:
    return f"{r.get('os_id') or ''}\u0000{str(r.get('tarefa') or '')[:60]}"


def _indices(semanas: list[tuple[str, list[dict]]]) -> list[tuple[str, dict]]:
    """[(semana, {chave: linha})], do mais antigo para o mais novo; a mesma chave duas vezes na semana: vale a última,
    como o `Map.set` do painel."""
    out = []
    for wk, rows in sorted(semanas, key=lambda x: x[0]):
        idx = {}
        for r in rows:
            idx[_chave(r)] = r
        out.append((wk, idx))
    return out


def trajetoria(r, indices, atual: str) -> list[dict]:
    k = _chave(r)
    tl = []
    for wk, idx in indices:
        o = idx.get(k)
        if o is None:
            continue
        tl.append({"w": "S" + wk.split("-W")[-1] if "-W" in wk else wk, "d": CURTO_DIA.get(dia_de(o.get("dia")), ""),
                   "ini": o.get("h_ini") or "", "fim": o.get("h_fim") or "", "st": estado(o),
                   "v": int(_num(o.get("vezes"))), "ativa": wk == atual})
    return tl


def _d(v) -> str:
    x = str(v or "")
    return f"{x[8:10]}/{x[5:7]}/{x[:4]}" if len(x) >= 10 and x[4] == "-" else ""


def _item(r, pend: bool, tl: list[dict], dia_data: dict) -> dict:
    """O que a janela da OS mostra (chaves curtas, como o `_linha` do painel: vai uma por cartão na página). Campo
    vazio não vai: a janela pula a linha sem valor, e as 1.697 pendentes da W41 pesavam 1 MB com as chaves vazias."""
    d = dia_de(r.get("dia"))
    x = {"os": str(r.get("os_id") or ""), "ss": str(r.get("solic_orig") or ""), "t": str(r.get("tarefa") or ""),
            "uc": usina_curta(r.get("usina")), "cli": str(r.get("cliente") or ""),
            "cl": str(r.get("cluster") or ""), "resp": str(r.get("responsavel") or ""),
            "ros": str(r.get("resp_os") or ""), "tp": str(r.get("tipo") or ""), "tc": classe_tipo(r.get("tipo")),
            "etq": _etiquetas(r.get("etiquetas")), "st": estado(r) if not pend else "",
            "d": NOMES_DIA.get(d, ""), "data": dia_data.get(d, ""), "ini": str(r.get("h_ini") or ""),
            "fim": str(r.get("h_fim") or ""), "h": _horas(r.get("duracao")), "desl": _num(r.get("desloc")),
            "rol": int(_num(r.get("vezes"))), "rep": _norm(r.get("reprog")) == "sim", "cod": str(r.get("codigo") or ""),
            "cri": str(r.get("criticidade") or ""), "dcri": _d(r.get("dataCriacao")), "dprog": _d(r.get("dataProgramada")),
            "dfim": _d(r.get("dataFinal")), "sp": str(r.get("statusPai") or ""), "nova": str(r.get("nova_os") or ""),
            "par": str(r.get("paralelo") or ""), "termo": str(r.get("termo") or ""),
            "rol_txt": str(r.get("rolagem") or ""), "rel": str(r.get("relatorio") or "")[:600],
            "mot": str(r.get("motivo") or ""), "pend": pend, "tl": tl if len(tl) > 1 else [],
            # a preventiva da usina em que a FAMA também tem preventiva na semana (`fama_quadro.marcar_repeticao`)
            "frep": bool(r.get("fama_rep"))}
    return {k: v for k, v in x.items() if k in ("os", "t") or v not in ("", None, [], False, 0)}


def _etiquetas(v) -> str:
    """O campo vem como JSON do Fracttal ('[{"description": ...}]'); o painel mostra só as descrições."""
    t = str(v or "").strip()
    if not t or t == "nan":
        return ""
    try:
        j = json.loads(t)
    except ValueError:
        return t
    if isinstance(j, list):
        return " | ".join(str((o or {}).get("description") or "") for o in j if isinstance(o, dict) and o.get("description"))
    return ""


TETO_PENDENTES = 150         # acima disso a lista de pendentes só abre a pedido (a W41 tinha 1.697: 3 MB de página)


def montar(sem: dict, publicadas: list[dict], filtros: dict, todos: bool = False,
           mostrar_pendentes: bool | None = None, outras_opcoes: list[dict] | None = None,
           sem_prog: dict | None = None, folgas: dict | None = None) -> dict:
    """O quadro de uma semana. `sem`: {week, rows, pendentes, dates, ...}; `publicadas`: as semanas do arquivo do App
    (para a trajetória). As contas do cabeçalho de cada dia saem do conjunto FILTRADO, como no painel (senão o
    cabeçalho diria 289 com 4 cartões na coluna); as colunas, dos dias que a semana inteira tem. As pendentes vão
    linha a linha só até TETO_PENDENTES ou a pedido (`mostrar_pendentes=True`); as tarefas de cada OS (o "a OS inteira
    (N tarefas)" da janela) vão uma vez por OS, em `oss`, e não em cada cartão. `outras_opcoes`: linhas que não são da
    programação mas aparecem no quadro e passam pelos mesmos filtros (as OS da FAMA, `fama_quadro`): entram só nas
    listas dos filtros, com a conta delas à parte (`opcoes_fora`), nunca nas contas das tarefas. `sem_prog`: {dia:
    motivo} dos dias sem programação das observações (20/12/2026): o dia aparece mesmo vazio, com o motivo. `folgas`:
    {dia: [{nome, motivo}]} das folgas de responsável (21/12/2026): o cabeçalho do dia diz quem está de folga."""
    rows = sem.get("rows") or []
    week = sem["week"]
    janela = janela_do_plano(week)
    tem_criacao = any(r.get("dataCriacao") for r in rows)
    sel = filtrar(rows, filtros)
    pend = filtrar_pendentes(sem.get("pendentes") or [], filtros)
    seg = HB.segunda(week)
    dia_data = {d: (sem.get("dates") or {}).get(d) or (seg + timedelta(days=i)).strftime("%d/%m")
                for i, d in enumerate(DIAS)}

    # trajetória: as semanas publicadas até esta (um rascunho entra por cima da publicada da mesma semana)
    sems = [(s["week"], s.get("rows") or []) for s in publicadas if s.get("week") and s["week"] < week]
    sems.append((week, rows))
    indices = _indices(sems)
    # as tarefas de cada OS na semana (agenda e pendentes): o "O que" da janela. `n` = em quantas linhas o nome
    # aparece; `cods` = os ativos dela, [código, linhas] (19/10/2026: a janela tira e move a SUBTAREFA, a tarefa
    # naquele ativo; pelo nome, os 15 inversores da OS 16739 saíam juntos)
    por_os: dict[str, list[dict]] = {}
    for r, eh_pend in [(r, False) for r in rows] + [(p, True) for p in sem.get("pendentes") or []]:
        lst = por_os.setdefault(str(r.get("os_id") or ""), [])
        t = str(r.get("tarefa") or "")
        cod = str(r.get("codigo") or "").strip()
        x = next((x for x in lst if x["t"] == t), None)
        if x is None:
            lst.append({"t": t, "tp": str(r.get("tipo") or ""), "pend": eh_pend, "n": 1, "cods": [[cod, 1]]})
        else:
            x["n"] += 1
            c = next((c for c in x["cods"] if c[0] == cod), None)
            if c is None:
                x["cods"].append([cod, 1])
            else:
                c[1] += 1
    for lst in por_os.values():
        for x in lst:
            x["cods"].sort(key=lambda c: c[0])

    itens: list[dict] = []
    oss: dict[str, list[dict]] = {}

    def _novo_item(r, pend_):
        os_s = str(r.get("os_id") or "")
        if sum(len(x["cods"]) for x in por_os.get(os_s, [])) > 1:      # mais de uma subtarefa
            oss[os_s] = por_os[os_s]
        itens.append(_item(r, pend_, trajetoria(r, indices, week) if not pend_ else [], dia_data))
        return len(itens) - 1

    presentes = {dia_de(r.get("dia")) for r in rows} | set(sem_prog or {})
    por_dia: dict[str, list[dict]] = {}
    for r in sel:
        por_dia.setdefault(dia_de(r.get("dia")), []).append(r)
    mx = max([len(por_dia.get(d, [])) for d in DIAS if d in presentes] or [0]) or 1
    colunas = []
    for d in DIAS:
        if d not in presentes:
            continue
        todos_d = sorted(por_dia.get(d, []), key=lambda r: (_minutos(r.get("h_ini")) is None,
                                                             _minutos(r.get("h_ini")) or 0))
        mostra = todos_d if todos else todos_d[:TETO_CARTOES]
        cartoes = []
        for r in mostra:
            cartoes.append({"i": _novo_item(r, False), "os": str(r.get("os_id") or ""), "t": str(r.get("tarefa") or ""),
                            "uc": usina_curta(r.get("usina")), "tp": str(r.get("tipo") or ""),
                            "tc": classe_tipo(r.get("tipo")), "st": estado(r), "ini": str(r.get("h_ini") or ""),
                            "tur": turno(r.get("h_ini")), "h": _horas(r.get("duracao")),
                            "rep": _norm(r.get("reprog")) == "sim", "rol": int(_num(r.get("vezes"))),
                            "frep": bool(r.get("fama_rep")),
                            # a usina, o técnico e a equipe no cartão (Levi, 30/11/2026: "vai estar escrito ali qual é a
                            # equipe"): a Minha equipe põe _uid/_tid na linha antes; no Quadro do PCM ficam vazios
                            "uid": r.get("_uid"), "tid": r.get("_tid"),
                            "eq": str(r.get("cluster") or ""), "tec": str(r.get("resp_os") or ""),
                            # a linha, para a Minha equipe filtrar no navegador (11/12/2026); o template não a lê
                            "_r": r})
        n = len(todos_d)
        colunas.append({"id": d, "nome": NOMES_DIA[d], "data": dia_data[d], "n": n,
                        "horas": _horas(sum(_num(r.get("duracao")) for r in todos_d)),
                        "novas": sum(1 for r in todos_d if criada_apos_o_plano(r, janela)) if tem_criacao else None,
                        "carga": round(100.0 * n / mx, 1), "pico": n == mx and n > 0, "cartoes": cartoes,
                        "ocultos": n - len(mostra),
                        "sem_prog": d in (sem_prog or {}), "sem_mot": (sem_prog or {}).get(d, ""),
                        "folgas": (folgas or {}).get(d, [])})

    mostra_pend = (len(pend) <= TETO_PENDENTES) if mostrar_pendentes is None else mostrar_pendentes
    grupos: dict[str, list[dict]] = {}
    for p in (pend if mostra_pend else []):
        grupos.setdefault(str(p.get("usina") or "Sem usina"), []).append(p)
    pendentes = []
    for u in sorted(grupos, key=_norm):
        lst = [{"i": _novo_item(p, True), "os": str(p.get("os_id") or ""), "t": str(p.get("tarefa") or ""),
                "tp": str(p.get("tipo") or ""), "h": _horas(p.get("duracao")), "mot": str(p.get("motivo") or ""),
                "_r": p}
               for p in grupos[u]]
        pendentes.append({"usina": u, "uc": usina_curta(u), "itens": lst})

    op, op_fora = opcoes_com_outras(rows, list(outras_opcoes), filtros) if outras_opcoes else (opcoes(rows, filtros), {})
    return {"colunas": colunas, "itens": itens, "oss": oss, "pendentes": pendentes, "pend_mostradas": mostra_pend,
            "total": len(sel), "total_semana": len(rows),
            "sem_dia": sum(1 for r in sel if not dia_de(r.get("dia"))),
            "pend_total": len(sem.get("pendentes") or []), "pend_sel": len(pend),
            "horas": _horas(sum(_num(r.get("duracao")) for r in sel)), "tem_criacao": tem_criacao,
            "novas": sum(1 for r in sel if criada_apos_o_plano(r, janela)) if tem_criacao else None,
            "janela": janela, "opcoes": op, "opcoes_fora": op_fora,
            "painel": painel_filtros(rows, list(outras_opcoes or []), filtros)}


# ── a fila que volta da página ──────────────────────────────────────────────────────────────────────────────
def linhas_da_fila(sem: dict, itens: list, voltam: dict | None = None) -> tuple[list[str], list[str]]:
    """(linhas, problemas) dos itens da fila que a página mandou: {os, tarefa, dia, turno}. O tipo e a tarefa vêm da
    SEMANA, não da página: só entra OS e tarefa que a semana tem (agenda ou pendentes), e nenhum texto livre chega ao
    arquivo que o motor e o robô do PCM leem. Dia "sem" = tirar da semana só aquela tarefa (pede a tarefa). As linhas
    saem já mescladas entre si (`mesclar`): as tarefas tiradas da mesma OS numa linha só.

    `voltam` (17/12/2026, Tarefas e OS): {OS: item} das retiradas na criação da semana que podem voltar
    (`retiradas.por_os`). O item da fila com `volta` traz a retirada de volta num dia: a OS e as tarefas vêm do item
    das observações, não da página (`retiradas.linhas_de_volta`)."""
    tarefas: dict[str, dict[str, str]] = {}
    cods: dict[tuple[str, str], set] = {}            # os, tarefa -> os ativos dela na semana (a subtarefa, 19/10/2026)
    for r in (sem.get("rows") or []) + (sem.get("pendentes") or []):
        os_r, t_r = str(r.get("os_id") or "").strip(), str(r.get("tarefa") or "")
        tarefas.setdefault(os_r, {}).setdefault(t_r, str(r.get("tipo") or ""))
        cods.setdefault((os_r, t_r), set()).add(str(r.get("codigo") or "").strip())
    linhas, problemas, vistos = [], [], {}
    for it in itens if isinstance(itens, list) else []:
        if not isinstance(it, dict):
            continue
        os_s = str(it.get("os") or "").strip()
        dia = str(it.get("dia") or "").strip()
        tur = str(it.get("turno") or "").strip()
        tarefa = str(it.get("tarefa") or "")
        codigo = str(it.get("codigo") or "").strip()
        if it.get("volta"):
            v = (voltam or {}).get(os_s)
            if v is None:
                problemas.append(f"OS {os_s[:12] or '(vazia)'}: não está entre as retiradas desta semana que podem voltar")
            elif dia not in DIAS_REPROGRAMAR:
                problemas.append(f"OS {os_s}: dia inválido ({dia[:12] or 'vazio'}); use segunda a sexta")
            elif tur and tur not in TURNOS and tur != "manha":
                problemas.append(f"OS {os_s}: turno inválido")
            else:
                for l in R.linhas_de_volta(v, dia, {"manha": "manhã"}.get(tur, tur)):
                    if l not in linhas:
                        linhas.append(l)
            continue
        if not os_s.isdigit() or os_s not in tarefas:
            problemas.append(f"OS {os_s[:12] or '(vazia)'}: não está nesta semana")
            continue
        if dia not in DIAS_REPROGRAMAR and dia not in ("não", "sem"):
            problemas.append(f"OS {os_s}: dia inválido ({dia[:12] or 'vazio'}); use segunda a sexta")
            continue
        if dia in ("não", "sem"):
            tur = ""
        if tur and tur not in TURNOS:
            tur = {"manha": "manhã"}.get(tur, "")
            if not tur:
                problemas.append(f"OS {os_s}: turno inválido")
                continue
        if dia == "não":
            tarefa = ""
        elif dia == "sem" and not tarefa:
            problemas.append(f"OS {os_s}: para tirar uma tarefa, diga qual (a OS inteira sai pelo \"não\")")
            continue
        elif tarefa and tarefa not in tarefas[os_s]:
            problemas.append(f"OS {os_s}: a tarefa não está nesta semana")
            continue
        if not tarefa:
            codigo = ""
        elif codigo and codigo not in cods.get((os_s, tarefa), ()):
            problemas.append(f"OS {os_s}: o ativo {codigo[:40]} não tem essa tarefa nesta semana")
            continue
        l = linha(os_s, dia, tur, tarefa, tarefas[os_s].get(tarefa, ""), codigo)
        if l is None:
            problemas.append(f"OS {os_s}: a tarefa não tem nome que o motor reconheça; reprograme a OS inteira")
            continue
        alvo = (os_s, tarefa, codigo)
        if alvo in vistos:                 # a mesma tarefa (no mesmo ativo) duas vezes na fila: vale a última
            linhas.remove(vistos[alvo])
        vistos[alvo] = l
        linhas.append(l)
    return (mesclar("", linhas, tarefas_por_os(sem))[0].splitlines() if linhas else []), problemas


# ── gravar ──────────────────────────────────────────────────────────────────────────────────────────────────
def registrar(config, item: dict) -> None:
    """O registro de quem reprogramou o quê (um JSON por linha, na pasta de trabalho do PCM)."""
    p = geracao.pasta_trabalho(config) / REGISTRO
    with _trava:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def gravadas(config, semana: str, n: int = 12) -> list[dict]:
    p = geracao.pasta_trabalho(config) / REGISTRO
    try:
        linhas = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for l in reversed(linhas):
        try:
            x = json.loads(l)
        except ValueError:
            continue
        if x.get("semana") == semana:
            out.append(x)
            if len(out) >= n:
                break
    return out


def salvar_no_nexus(config, semana: str, linhas: list[str], quem: str, ativos: dict | None = None,
                    ordem: dict | None = None) -> dict:
    """As linhas entram nas observações da semana no Nexus (o texto que a tela Gerar mostra e o motor recebe). `ordem`: a
    ordem do dia da visão Por cluster (`quadro_cluster.ordem_valida`), que vai à parte (`insumos.salvar_ordem`); no
    registro ela é um comentário, para "Já gravadas" dizer em que turnos."""
    trab = geracao.pasta_trabalho(config)
    texto, herdada = I.observacoes_efetivas(trab, semana)
    res = {"saem": []}
    if linhas:
        novo, res = mesclar(texto, linhas, ativos)
        I.salvar_observacoes(trab, semana, novo, autor=f"quadro da semana · {quem}")
    if ordem:
        I.salvar_ordem(trab, semana, ordem, autor=f"quadro da semana · {quem}")
        for k in ordem:
            eq, d, t = k.rsplit("|", 2)
            linhas = linhas + [f"# ordem das atividades: {eq}, {NOMES_DIA[d].lower()}, {TURNOS_CARTAO[int(t)].lower()}"]
    registrar(config, {"quando": datetime.now(_BRT).isoformat(timespec="seconds"), "quem": quem, "semana": semana,
                       "destino": "nexus", "linhas": linhas, "saem": res["saem"]})
    return dict(res, herdada_de=herdada)


def semana_do_cabecalho(texto: str) -> str | None:
    for l in (texto or "").splitlines():
        if l.strip():
            m = _CAB_RE.match(l.strip())
            return m.group(1) if m else None
    return None


def novo_texto_atual(texto: str, semana: str, linhas: list[str], apagar_sem_semana: bool = False,
                     ativos: dict | None = None) -> tuple[str, dict]:
    """O `Observacoes_Semana_Atual.txt` depois de juntar as linhas. O arquivo vale para qualquer semana que estiver em
    curso: linha que ficou da semana passada se aplicaria à nova. Por isso o Nexus escreve a semana no cabeçalho e,
    quando o cabeçalho é de outra semana, o que estava lá sai. Sem cabeçalho (gravado pelo painel do PCM), fica, a não
    ser que a pessoa peça para apagar."""
    sem_cab = semana_do_cabecalho(texto)
    corpo = (texto or "").replace("\r\n", "\n").split("\n")
    if sem_cab:
        i = next(i for i, l in enumerate(corpo) if l.strip())
        corpo = corpo[:i] + corpo[i + 1:]
    saem_semana = []
    if (sem_cab and sem_cab != semana) or (not sem_cab and apagar_sem_semana):
        saem_semana = [l for l in corpo if l.strip()]
        corpo = []
    mesclado, res = mesclar("\n".join(corpo), linhas, ativos)
    final = CAB_ATUAL.format(semana=semana) + "\n" + mesclado.lstrip("\n")
    return final, dict(res, saem_outra_semana=saem_semana, semana_antes=sem_cab)


def ler_atual(config) -> dict:
    """O `Observacoes_Semana_Atual.txt` do repositório do PCM agora: {texto, sha, existe, semana, erro, repo}."""
    tok, de_onde = PB.token(config)
    repo, ramo = PB.repositorio(config)
    out = {"repo": repo, "ramo": ramo, "token": de_onde, "texto": "", "sha": "", "existe": False, "semana": None,
           "erro": ""}
    if not tok:
        out["erro"] = PB.SEM_TOKEN
        return out
    try:
        lido = PB._ler(PB._sessao(config), tok, repo, ramo, PB.OBS_ATUAL)
    except Exception as ex:      # noqa: BLE001 — rede, GitHub fora: a tela diz
        out["erro"] = f"não consegui ler o repositório do PCM ({type(ex).__name__})"
        return out
    if lido:
        out.update(existe=True, sha=lido.get("sha") or "", texto=lido["bytes"].decode("utf-8", errors="replace"))
        out["semana"] = semana_do_cabecalho(out["texto"])
    return out


def aplicar_na_semana_em_curso(config, semana: str, linhas: list[str], quem: str, sha_visto: str,
                               apagar_sem_semana: bool = False, ativos: dict | None = None) -> dict:
    """Grava as linhas no `Observacoes_Semana_Atual.txt` do repositório do PCM (o PUT do `publicar.py`) e confere
    relendo. `sha_visto` é o do arquivo que a pessoa conferiu na tela: se o arquivo mudou desde então (o painel do PCM
    grava no mesmo arquivo), não grava."""
    if not linhas:
        raise QuadroErro("nenhuma linha para gravar")
    with PB._trava:
        tok, de_onde = PB.token(config)
        if not tok:
            raise QuadroErro(PB.SEM_TOKEN)
        repo, ramo = PB.repositorio(config)
        s = PB._sessao(config)
        atual = PB._ler(s, tok, repo, ramo, PB.OBS_ATUAL)
        if ((atual or {}).get("sha") or "") != (sha_visto or ""):
            raise QuadroErro("o arquivo de ajustes da semana em curso mudou desde que você abriu a confirmação; "
                             "confira de novo")
        texto = atual["bytes"].decode("utf-8", errors="replace") if atual else ""
        novo, res = novo_texto_atual(texto, semana, linhas, apagar_sem_semana, ativos)
        dados = novo.encode("utf-8")
        commit = PB._gravar(s, tok, repo, ramo, PB.OBS_ATUAL, dados,
                            f"chore: Nexus reprograma a semana em curso ({semana}, {len(linhas)} "
                            f"{'linha' if len(linhas) == 1 else 'linhas'})")
        lido = PB._ler(s, tok, repo, ramo, PB.OBS_ATUAL)
        if not lido or PB._sha256(lido["bytes"]) != PB._sha256(dados):
            raise QuadroErro(f"o repositório não tem o arquivo enviado (commit {commit}); confira no GitHub")
    registrar(config, {"quando": datetime.now(_BRT).isoformat(timespec="seconds"), "quem": quem, "semana": semana,
                       "destino": "atual", "linhas": linhas, "saem": res["saem"],
                       "saem_outra_semana": res["saem_outra_semana"], "commit": commit, "token": de_onde})
    return dict(res, commit=commit, texto=novo)


# ── a tela de reprogramações da semana em curso (19/10/2026) ────────────────────────────────────────────────
# O programador do PCM, sobre a reprogramação gravada pelo Quadro: "ainda tá meio que fantasma pra mim, sem poder editar".
# A fila do Quadro só ACRESCENTA linhas; a tela /t/pcm/quadro/reprogramacoes mostra o arquivo inteiro, cada linha editável
# e removível, e grava o arquivo como a pessoa deixou (só o PCM e o administrador, `telas.pode_programar`).
LINHA_MAX = 300
LINHAS_MAX = 400
_TURNO_FRASE = {"MANHA": "de manhã", "TARDE": "à tarde", "NOITE": "à noite"}


def linhas_do_atual(texto: str) -> list[str]:
    """As linhas do `Observacoes_Semana_Atual.txt` sem o cabeçalho do Nexus e sem as vazias, na ordem."""
    corpo = [l.strip() for l in (texto or "").replace("\r\n", "\n").split("\n") if l.strip()]
    return corpo[1:] if corpo and semana_do_cabecalho(texto) else corpo


def _problema(l: str) -> str | None:
    """O que impede a linha de ir ao arquivo que o robô do PCM aplica na semana em curso (None = vai)."""
    if len(l) > LINHA_MAX:
        return f"linha longa demais (até {LINHA_MAX} caracteres)"
    if any(ord(c) < 32 for c in l):
        return "linha com caractere de controle"
    r = O.ler_linha(l)
    if r["problema"]:
        return r["problema"]
    if r["tipo"] == "comentario":
        return None
    if r["tipo"] not in ("fora", "fixar"):
        # texto livre e "@usina" (regra da geração da semana): o robô da semana em curso só aplica linha de OS
        return "o robô da semana em curso só lê linha de OS (comece pelo número: 15269; qua) ou comentário com #"
    if r["tipo"] == "fixar" and not r["dias"] and not r["sem"]:
        return 'falta o dia (seg a sex), o "não" ou o "sem: tarefa"'
    return None


def _anula(antes: str, depois: str) -> bool:
    """A linha `depois` (mais abaixo, da mesma OS) anula ou corta a `antes`? A regra da mescla do Quadro (`mesclar`)."""
    try:
        return antes in mesclar(antes, [depois])[1]["saem"]
    except QuadroErro:
        return False


def problemas_das_linhas(linhas: list[str]) -> dict[int, str]:
    """{índice: o problema} das linhas como a pessoa deixou na tela. Além da linha que o robô não entende: a repetida e
    a que outra linha da mesma OS, mais abaixo, anula. A fila do Quadro mescla e nunca grava as duas; editadas à mão,
    o motor e o robô do PCM leriam cada um de um jeito (o motor fica com o "sem:" da ÚLTIMA linha da OS, o robô soma
    todos)."""
    linhas = [str(l or "").strip() for l in linhas]
    out: dict[int, str] = {}
    lidas = []
    for i, l in enumerate(linhas):
        p = _problema(l)
        if p:
            out[i] = p
        lidas.append(None if p else O.ler_linha(l))
    vistas: dict[str, int] = {}
    for i, l in enumerate(linhas):
        chave = " ".join(l.split()).casefold()
        if i not in out and chave in vistas:
            out[i] = f"linha repetida (igual à {vistas[chave] + 1})"
        vistas.setdefault(chave, i)
    for i, r in enumerate(lidas):
        if i in out or not r or r["tipo"] == "comentario":
            continue
        for j in range(i + 1, len(linhas)):
            x = lidas[j]
            if j in out or not x or x.get("os") != r["os"]:
                continue
            if _so_sem(r) and _so_sem(x):
                out[i] = (f"as tarefas tiradas da OS {r['os']} vão numa linha só ({r['os']}; sem: "
                          + ", ".join(_unicas(list(r["sem"]) + list(x["sem"]))) + "): o motor só lê a última")
                break
            if _anula(linhas[i], linhas[j]):
                out[i] = f"a linha {j + 1} (OS {r['os']}) anula esta: deixe uma das duas"
                break
    return out


def descrever(l: str, sem: dict | None) -> dict:
    """A linha em palavras para a tela: {tipo, os, o_que, usina, aviso}. A usina e o aviso vêm da SEMANA em curso
    (agenda e pendentes): a OS que a semana não tem, o robô não tem o que mover."""
    r = O.ler_linha(l)
    out = {"tipo": r["tipo"], "os": "", "o_que": "", "usina": "", "aviso": ""}
    if r["tipo"] == "comentario":
        out["o_que"] = "Comentário: o robô não aplica"
        return out
    if r["tipo"] not in ("fora", "fixar"):
        return out
    os_s = str(r["os"])
    out["os"] = os_s
    if r["tipo"] == "fora":
        out["o_que"] = "Tira da semana a OS inteira"
    elif _so_sem(r):
        out["o_que"] = "Tira da semana só: " + "; ".join(legivel(p) for p in r["sem"])
    elif r["dias"]:
        nomes = [O.NOMES_DIA[d].lower() for d in r["dias"]]
        quando = "na " + (", ".join(nomes[:-1]) + " e " + nomes[-1] if len(nomes) > 1 else nomes[0])
        tur = _TURNO_FRASE.get(O._sem_acento(r.get("turno") or "").upper())
        if r["so"]:
            alvo = ", ".join(legivel(s) for s in r["so"]) + (f" ({', '.join(r['tarefas'])})" if r["tarefas"] else "")
        else:
            alvo = ", ".join(legivel(t) for t in r["tarefas"]) or "A OS inteira"
        out["o_que"] = f"{alvo} {quando}" + (f", {tur}" if tur else "")
        if r["sem"]:
            out["o_que"] += "; tira da semana: " + "; ".join(legivel(p) for p in r["sem"])
    if sem:
        r0 = next((x for x in (sem.get("rows") or []) + (sem.get("pendentes") or [])
                   if str(x.get("os_id") or "").strip() == os_s), None)
        if r0:
            out["usina"] = str(r0.get("usina") or "").strip()
        else:
            n = str(sem.get("week") or "").rpartition("W")[2].lstrip("0")
            out["aviso"] = f"esta OS não está na semana {n} (nem nas pendentes): o robô não tem o que mover"
    return out


def regravar_semana_em_curso(config, semana: str, linhas: list[str], quem: str, sha_visto: str) -> dict:
    """Grava o `Observacoes_Semana_Atual.txt` INTEIRO como a pessoa deixou na tela de reprogramações (linhas editadas,
    tiradas e novas), com o cabeçalho da semana em curso. A mesma conferência do `aplicar_na_semana_em_curso`: o sha
    que a pessoa viu (mudou no meio: não grava), relê e confere o sha256. Linha com problema (`problemas_das_linhas`):
    nada vai. Igual ao que está lá: nenhum commit. Devolve {mudou, commit, entram, saem, texto}."""
    linhas = [str(l or "").strip() for l in linhas if str(l or "").strip()]
    if len(linhas) > LINHAS_MAX:
        raise QuadroErro(f"linhas demais (até {LINHAS_MAX})")
    ruins = problemas_das_linhas(linhas)
    if ruins:
        raise QuadroErro("; ".join(f"linha {i + 1}: {p}" for i, p in sorted(ruins.items())))
    novo = CAB_ATUAL.format(semana=semana) + "\n" + "".join(l + "\n" for l in linhas)
    with PB._trava:
        tok, de_onde = PB.token(config)
        if not tok:
            raise QuadroErro(PB.SEM_TOKEN)
        repo, ramo = PB.repositorio(config)
        s = PB._sessao(config)
        atual = PB._ler(s, tok, repo, ramo, PB.OBS_ATUAL)
        if ((atual or {}).get("sha") or "") != (sha_visto or ""):
            raise QuadroErro("o arquivo de ajustes da semana em curso mudou desde que você abriu a tela; abra de novo e "
                             "confira")
        texto = atual["bytes"].decode("utf-8", errors="replace") if atual else ""
        antes = linhas_do_atual(texto)
        if texto.replace("\r\n", "\n") == novo:
            return {"mudou": False, "commit": "", "entram": [], "saem": [], "texto": novo}
        dados = novo.encode("utf-8")
        commit = PB._gravar(s, tok, repo, ramo, PB.OBS_ATUAL, dados,
                            f"chore: Nexus edita a reprogramação da semana em curso ({semana}, {len(linhas)} "
                            f"{'linha' if len(linhas) == 1 else 'linhas'})")
        lido = PB._ler(s, tok, repo, ramo, PB.OBS_ATUAL)
        if not lido or PB._sha256(lido["bytes"]) != PB._sha256(dados):
            raise QuadroErro(f"o repositório não tem o arquivo enviado (commit {commit}); confira no GitHub")
    entram = [l for l in linhas if l not in antes]
    saem = [l for l in antes if l not in linhas]
    registrar(config, {"quando": datetime.now(_BRT).isoformat(timespec="seconds"), "quem": quem, "semana": semana,
                       "destino": "atual", "acao": "edicao", "linhas": entram, "saem": saem, "commit": commit,
                       "token": de_onde})
    return {"mudou": True, "commit": commit, "entram": entram, "saem": saem, "texto": novo}
