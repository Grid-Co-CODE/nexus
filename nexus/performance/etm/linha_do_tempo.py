"""A linha do tempo do caso de ETM na gaveta (Levi, 03/12/2026: um caso por usina, para sempre, com ciclos; "a linha do
tempo com a OS, os comentários e a história de volta quando o caso volta").

Junta duas coisas. Os passos do próprio caso (o livro `nexus_etm_casos` e os do Fracttal, já dobrados pelo `casos.montar`,
cada um no ciclo em que a dobra o pôs) e o que mora em outros livros, lido no clique por `fontes`:
- `comentarios_os`: os comentários nas OS do caso (`os_acompanhamento`, o mesmo do comentário da Engenharia, que vai à nota);
- `marcas`: as marcações das OS de ETM (o diagnóstico, o status pós-OS, a etiqueta, o finalizado: `marcas`);
- `avulsos`: os comentários avulsos da usina, sem OS (`comentarios`, 26/11/2026; o comentário novo vai para o caso);
- `demandas`: as demandas da Caixa de entrada que citam uma OS do caso ou a usina (`etm_tela.demandas_das`).

Até 03/12/2026 isso era o "Chat da usina" (`GET /etm/usina/comentarios`), que saiu com a gaveta do caso (R6 do plano).

Cada fonte tem o seu prazo de 8 s (`PRAZO_S`, o mesmo das leituras curtas dos livros) e corre na sua thread: a que falha ou
não responde volta vazia com o motivo em `erro_<fonte>`, e o resto vem (a API do banco pendurada num livro não segura a
gaveta inteira). As threads levam o contexto do pedido (`contextvars.copy_context`, como o `_ExecutorComContexto` do OS
Creator): os leitores usam o `current_app`. NÃO é um `with ThreadPoolExecutor`: a saída do `with` espera todas as threads,
e a fonte pendurada seguraria a gaveta além do prazo.

`montar` é pura: recebe o caso, as fontes e os textos já abertos (`livro.abrir`, como no `vista.cartao`).
"""
import contextvars
import logging
import threading
import time
from datetime import date, datetime, timedelta, timezone

from .casos import _folio, _hora as _hora_br, _inteiro, _so_o_dia
from .diagnosticos import SEM_NOME
from .fluxo import NOME
from . import onde as ON

BRT = timezone(timedelta(hours=-3))
PRAZO_S = 8
FONTES = ("comentarios_os", "marcas", "avulsos", "demandas")
NOME_DA_FONTE = {"comentarios_os": "os comentários das OS", "marcas": "as marcações das OS",
                 "avulsos": "os comentários avulsos da usina", "demandas": "as demandas da Caixa de entrada"}
# o bloco do que veio antes do 1º ciclo (Levi, 06/12/2026, estilo A: era "Antes dos casos"; é o histórico da usina no
# Fracttal, com "antes do caso · N OS" ao lado)
HISTORICO = "Histórico no Fracttal"
_MIN = datetime.min.replace(tzinfo=timezone.utc)


class _SemLeitura(RuntimeError):
    """O livro não tem leitura nenhuma (nem a de antes): "nenhum comentário" seria mentira."""


# ── o que é do caso ───────────────────────────────────────────────────────────────────────────────────────────────────
def wid_da_os(r, folio: str) -> int | None:
    """O id da OS no Fracttal: o da cópia; senão o `os_id` que o clique gravou no livro (a OS ligada à mão que a cópia das
    filhas ainda não leu)."""
    w = _inteiro((r.oss.get(folio) or {}).get("wid"))
    if w:
        return w
    for e in reversed(r.eventos):
        if _folio(e.get("os_folio")) == folio and _inteiro(e.get("os_id")):
            return _inteiro(e.get("os_id"))
    return None


def folios_do_caso(caso, r) -> tuple[set[str], dict[str, str]]:
    """(o nº de toda OS que passou pelo caso, em qualquer ciclo e no de antes; {id da OS: nº}). Os comentários de uma OS
    concluída num ciclo passado continuam na história dele."""
    folios = {p["os"] for p in caso.antes if p.get("os")}
    for c in caso.ciclos:
        folios |= {p["os"] for p in c.passos if p.get("os")}
        folios |= set(c.pais) | {f for fs in c.filhas.values() for f in fs}
    wids = {}
    for f in folios:
        w = wid_da_os(r, f)
        if w:
            wids[str(w)] = f
    return folios, wids


def nomes_da_usina(r, uid: int, etms: dict) -> list[str]:
    """Os nomes da usina no Fracttal (o das ETMs dela e o das OS de ETM que ligam a ela): o comentário avulso foi gravado
    pela chave do nome com que a tela antiga mostrava a usina, e a Nova demanda procura as OS pelo mesmo nome."""
    nomes = [etms[c] for c in r.etms_da_usina.get(uid, []) if etms.get(c)]
    if r.usina_da_os is not None:
        nomes += [o["usina"] for o in r.copia.get("oss") or []
                  if o.get("usina") and _inteiro(r.usina_da_os(o)[0]) == uid]
    return list(dict.fromkeys(nomes))


# ── as fontes de fora do caso ─────────────────────────────────────────────────────────────────────────────────────────
def _motivo(lido: dict) -> str:
    return (lido.get("erro") or "sem leitura").split(":")[0]


def _hora(v) -> datetime | None:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=BRT)
    try:
        d = datetime.fromisoformat(str(v or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=BRT)


def _das_os(eventos: list[dict], folios: set[str], wids: dict, chave) -> tuple[list[dict], dict[str, str]]:
    """As linhas cruas das OS do caso (pelo id da OS ou pelo nº) e o nº de cada id que elas trazem."""
    folio_do = dict(wids)
    linhas = []
    for l in eventos or []:
        oid, f = chave(l.get("os_id")), _folio(l.get("os_folio"))
        if (oid and oid in folio_do) or (f and f in folios):
            linhas.append(l)
            if oid and f:
                folio_do.setdefault(oid, f)
    return linhas, folio_do


def _comentarios_os(folios: set[str], wids: dict) -> tuple[list[dict], int]:
    from ...engenharia import os_acompanhamento as O
    from ...torres.performance.etm_tela import COMENTARIO_FIM
    lido = O.ler()
    if not lido.get("lido_em"):
        raise _SemLeitura(_motivo(lido))
    linhas, folio_do = _das_os(lido["eventos"], folios, wids, O.chave_da_os)
    out, ilegiveis = [], 0
    for oid, e in O.estado(linhas).items():
        for ev in e["eventos"]:
            if ev["evento"] != "comentario":
                continue
            if not ev["texto"]:         # a cifra de outra chave (ou sem a chave): conta, para a gaveta dizer
                ilegiveis += 1
                continue
            fim = ev["texto"].startswith(COMENTARIO_FIM)
            out.append({"quando": ev["quando"], "os": folio_do.get(oid, ""), "nome": ev["nome"] or "alguém",
                        "texto": ev["texto"][len(COMENTARIO_FIM):] if fim else ev["texto"], "fim": fim})
    out.sort(key=lambda c: c["quando"] or _MIN, reverse=True)
    return out, ilegiveis


def _marcas(folios: set[str], wids: dict) -> tuple[list[dict], int]:
    from ...torres.engenharia import _rotulo_da_marca
    from . import marcas as M
    lido = M.ler()
    if not lido.get("lido_em"):
        raise _SemLeitura(_motivo(lido))
    from ...engenharia import os_acompanhamento as O
    linhas, folio_do = _das_os(lido["eventos"], folios, wids, O.chave_da_os)
    out = [{"quando": ev["quando"], "os": folio_do.get(oid, ""), "nome": ev["nome"] or "alguém",
            "rotulo": _rotulo_da_marca(ev)} for oid, e in M.estado(linhas).items() for ev in e["eventos"]]
    return out, 0


def _avulsos(usina: dict) -> tuple[list[dict], int]:
    from . import comentarios as EC
    lido = EC.ler()
    if not lido.get("lido_em"):
        raise _SemLeitura(_motivo(lido))
    itens, ilegiveis = EC.da_usina(lido["eventos"], usina.get("nomes") or [], usina.get("id"))
    return [dict(c, quando=_hora(c.get("iso"))) for c in itens], ilegiveis


def _demandas(usina: dict, folios: set[str]) -> tuple[list[dict], int]:
    from ...torres.performance.etm_tela import demandas_das
    return [dict(d, quando=_hora(d.get("iso"))) for d in demandas_das(folios, usina.get("id"))], 0


def fontes(usina: dict, folios: set[str], wids: dict | None = None) -> dict:
    """O que os outros livros dizem do caso. `usina` = {"id": usina_id do cadastro, "nomes": [os nomes no Fracttal]};
    `folios` = os nº das OS do caso; `wids` = {id da OS no Fracttal: nº}. Devolve uma lista por fonte (`FONTES`), um
    `erro_<fonte>` por fonte ("" = leu) e `ilegiveis` (os comentários cuja cifra não abriu)."""
    folios = {str(f).strip() for f in folios or () if str(f).strip()}
    wids = {str(k): str(v) for k, v in (wids or {}).items()}
    leitores = {"comentarios_os": lambda: _comentarios_os(folios, wids), "marcas": lambda: _marcas(folios, wids),
                "avulsos": lambda: _avulsos(usina), "demandas": lambda: _demandas(usina, folios)}
    fios = {}
    for nome, ler in leitores.items():
        caixa: dict = {}

        def roda(ler=ler, caixa=caixa):
            try:
                caixa["ok"] = ler()
            except Exception as e:          # noqa: BLE001 — a fonte fora vira o erro dela; as outras seguem
                caixa["erro"] = e
        t = threading.Thread(target=contextvars.copy_context().run, args=(roda,), daemon=True,
                             name=f"etm-linha-{nome}")
        t.start()
        fios[nome] = (t, caixa)
    fim = time.monotonic() + PRAZO_S
    out: dict = {"ilegiveis": 0}
    for nome, (t, caixa) in fios.items():
        t.join(max(0.0, fim - time.monotonic()))
        out[nome], out[f"erro_{nome}"] = [], ""
        if t.is_alive():
            logging.warning("Casos de ETM: %s não responderam em %s s", NOME_DA_FONTE[nome], PRAZO_S)
            out[f"erro_{nome}"] = f"sem resposta em {PRAZO_S:g} s"
        elif "erro" in caixa:
            e = caixa["erro"]
            if isinstance(e, _SemLeitura):
                out[f"erro_{nome}"] = str(e)
            else:
                logging.error("Casos de ETM: %s não vieram (%s: %s)", NOME_DA_FONTE[nome], type(e).__name__, str(e)[:160])
                out[f"erro_{nome}"] = type(e).__name__
        else:
            out[nome], il = caixa["ok"]
            out["ilegiveis"] += il
    return out


def erros(f: dict) -> dict[str, str]:
    """A frase de cada fonte que não veio, para a gaveta dizer em cima da linha do tempo."""
    return {n: f"{NOME_DA_FONTE[n][0].upper()}{NOME_DA_FONTE[n][1:]} não vieram agora ({f[f'erro_{n}']})."
            for n in FONTES if f.get(f"erro_{n}")}


# ── a montagem por ciclo ──────────────────────────────────────────────────────────────────────────────────────────────
def _br(d: datetime) -> datetime:
    return d.astimezone(BRT) if d.tzinfo else d


def _dia_txt(d: datetime, hoje: date) -> str:
    """O dia de Brasília, com o ano só quando é de outro ano que o de hoje: a régua ÚNICA das datas da linha do tempo (o
    passo, o cabeçalho do ciclo e o fio da OS) e do "Resolvido em" do cartão e da gaveta (`vista._dd_mm`). Levi,
    06/12/2026: a Timon 100 abriu em 19/12/2025 e o cabeçalho dizia "Ciclo 1 · aberto em 19/12", que parece uma data no
    futuro; o passo do mesmo dia já dizia "19/12/2025"."""
    b = _br(d)
    return b.strftime("%d/%m") if b.year == hoje.year else b.strftime("%d/%m/%Y")


def _quando_txt(d: datetime, hoje: date) -> str:
    b = _br(d)
    return f"{_dia_txt(b, hoje)} {b:%H:%M}"


def _cabecalho(cic, hoje: date) -> tuple[str, str]:
    """("Ciclo N", a data em tom baixo ao lado). Estilo A (Levi, 06/12/2026): o nome em destaque e a data apagada."""
    if cic.estado == "res":
        fim = _dia_txt(cic.resolvido_em or cic.mudou_em, hoje)
        if cic.resolvido_por == "migracao":
            return f"Ciclo {cic.n}", f"resolvido em {fim}, antes dos casos"
        return f"Ciclo {cic.n}", f"{_dia_txt(cic.aberto_em, hoje)} a {fim}"
    if cic.estado == "des":
        return f"Ciclo {cic.n}", f"{_dia_txt(cic.aberto_em, hoje)} a {_dia_txt(cic.mudou_em, hoje)}"
    return f"Ciclo {cic.n}", f"aberto em {_dia_txt(cic.aberto_em, hoje)}"


_QUEM_DA_ORIGEM = {"robo": "Robô", "conferencia": "Conferência"}
_DO_FRACTTAL = ("os_criada", "os_concluida", "os_cancelada", "filha_criada")


def _da_virada(p: dict) -> bool:
    """O passo que a virada gravou (o `migracao` e os `os_ligada` dela, todos na mesma hora). Levi, 05/12/2026: "Que
    porra é essa virada aí? [...] não tem porque tá aí." Não é desenhado; segue no livro e na dobra (é ele que diz em
    que estado o caso entrou)."""
    return p["tipo"] not in _DO_FRACTTAL and str((p.get("linha") or {}).get("origem") or "") == "migracao"


def _do_livro(p: dict, textos: dict, diagnosticos: dict) -> tuple[str, str, str, list[str]]:
    """(o que fez, quem, o texto, os destaques) de um passo do livro dos casos. `diagnosticos`: o catálogo ({id: nome}).
    Estilo A (Levi, 06/12/2026, "faz do jeito A"): a linha é "<quem> <verbo> ..." e o texto embaixo; os `destaques` são
    os trechos do "o que fez" que a página põe em negrito (os estados do moveu, o nome do diagnóstico)."""
    e, t, f = p["linha"], p["tipo"], p["os"]
    aberto = textos.get(str(e.get("id") or "").strip()) or {}
    quem = str((aberto.get("quem") or {}).get("nome") or "").strip() or \
        _QUEM_DA_ORIGEM.get(str(e.get("origem") or ""), "alguém")
    modo, de, para = str(e.get("modo") or ""), str(e.get("estado_de") or ""), str(e.get("estado_para") or "")
    texto, destaques = str(aberto.get("texto") or "").strip(), []
    if t == "confirmado":
        titulo = {"abrir": "confirmou o problema (a OS pai abre no Criar OS)",
                  "ligar": f"confirmou o problema com a OS {f}"}.get(modo, "confirmou o problema, sem OS")
    elif t == "os_ligada":
        titulo = f"ligou a OS {f} ao caso"
    elif t == "movido":
        destaques = [NOME.get(de, de), NOME.get(para, para)]
        titulo = f"moveu o caso de {destaques[0]} para {destaques[1]}"
    elif t == "diagnostico":
        destaques = [diagnosticos.get(_inteiro(e.get("diagnostico_id"))) or SEM_NOME]
        titulo = f"definiu o diagnóstico {destaques[0]}"
    elif t == "etm_escolhida":
        titulo = f"escolheu a ETM {str(e.get('etm_codigo') or '').strip()}"
    elif t == "problema":
        # o texto embaixo, como no painel A ("mudou o problema para" / o texto); a cifra que não abriu não inventa texto
        titulo = "mudou o problema para" if texto else "mudou o problema"
    elif t == "problema_onde":
        # onde está o problema (Levi, 07/12/2026, rodada 5: "Pessoa A apontou o problema em GHI e IPOA"): os canais vêm
        # das colunas 1/0 em claro, e os nomes em negrito; o limpar diz que tirou. Sem texto embaixo (o espelho cifrado
        # dos canais não é texto de ninguém)
        canais = ON.da_linha(e)
        destaques = [ON.NOME[c] for c in canais]
        titulo = f"apontou o problema em {ON.frase(canais)}" if canais else "tirou a marcação de onde está o problema"
        if ON.sem_colunas(e):
            # sem as quatro colunas e sem o espelho que abre (sem o Cofre aqui): ilegível, não "tirou" (revisão de
            # 07/12/2026; a dobra também não mexe no apontado)
            titulo = "apontou onde está o problema (canais ilegíveis aqui)"
        texto = ""
    else:
        titulo = {"apontado": "apontou o problema", "os_desligada": f"desligou a OS {f} do caso",
                  "comentario": "comentou no caso", "resolvido": "resolveu o caso", "reaberto": "reabriu o caso",
                  "sugerido": "sugeriu o caso", "sinal": "sinalizou o caso", "descartado": "descartou o caso",
                  "conferencia_reprovou": "reprovou o caso"}.get(t, t)
    return titulo, quem, texto, destaques


def _passo(p: dict, textos: dict, hoje: date, diagnosticos: dict) -> dict:
    titulo, quem, texto, destaques = _do_livro(p, textos, diagnosticos)
    return {"iso": p["quando"].isoformat(), "quando": _quando_txt(p["quando"], hoje), "tipo": p["tipo"],
            "titulo": titulo, "quem": quem, "texto": texto, "status": "", "os": p["os"] or "", "url": "",
            "destaques": destaques}


# ── a OS do Fracttal: uma linha por OS em cada bloco (estilo A, Levi, 06/12/2026) ────────────────────────────────────
_FIM_DO_STATUS = {"Concluída": "concluida", "Cancelada": "cancelada"}     # o `casos.CONCLUIDA`/`CANCELADA`
_FIM_DO_PASSO = {"os_concluida": "concluida", "os_cancelada": "cancelada"}


def _dias_txt(n: int) -> str:
    return "1 dia" if n == 1 else f"{n} dias"


def _duracao(a: datetime, b: datetime, so_o_dia: bool = False) -> str:
    """O tempo do meio do fio: minutos abaixo de 1 h ("2 min"), horas abaixo de 1 dia, arredondadas ("3 h"), e dias de
    calendário de Brasília a partir de 1 dia ("7 dias", a mesma conta do "Aberto há" do cartão). O fim só com o dia (o
    `fim_iso` sem a hora) só sabe dias; o fim antes do começo é dado torto, e não se inventa um tempo."""
    if so_o_dia:
        n = (_br(b).date() - _br(a).date()).days
        return _dias_txt(n) if n >= 1 else ""
    s = (b - a).total_seconds()
    if s < 0:
        return ""
    if s < 60:
        return "menos de 1 min"
    if s < 3600:
        return f"{int(s // 60)} min"
    if s < 86400:
        h = int(s / 3600 + 0.5)
        # de 23h30 a 23h59 o arredondamento dava "24 h" (revisão da rodada 3): ali já é "1 dia"
        return _dias_txt(1) if h >= 24 else f"{max(1, h)} h"
    return _dias_txt((_br(b).date() - _br(a).date()).days)


def _fim_da_os(o: dict) -> tuple[datetime | None, bool]:
    """(o fim da OS, se é só o dia). A regra do `casos._quando_fim` SEM o último recurso dele: o `fim_iso` da cópia é só o
    DIA, e a `atividade_iso` do mesmo dia dá a hora; sem `fim_iso`, a `atividade_iso`. Sem nenhum dos dois o fim fica sem
    hora: a dobra põe a conclusão na hora da criada (precisa de uma ordem), mas no fio isso seria um "0 min" inventado."""
    fim, ativ = _hora_br(o.get("fim_iso"), BRT), _hora_br(o.get("atividade_iso"), BRT)
    if fim and _so_o_dia(o.get("fim_iso")):
        if ativ and _br(ativ).date() == fim.date():
            return ativ, False
        return fim, True
    return (fim or ativ), False


def _linha_da_os(folio: str, ps: list[dict], oss: dict, hoje: date, agora: datetime) -> dict:
    """A linha de UMA OS num bloco: os passos do Fracttal dela ali (criada, concluída, cancelada, filha criada) viram um.
    Levi, 06/12/2026 ("faz do jeito A"): na gaveta da Timon 100 eram 10 linhas para 5 OS, a criada e a concluída de cada
    uma longe uma da outra. A linha fica na hora do 1º passo dela no bloco; o título e o status ATUAL vêm da cópia da OS
    (o `oss` do retrato, o mesmo do Fluxo da OS; sem ela, a linha que o passo carregou); o fio vai da abertura ao
    fim, com a duração no meio: a aberta até "hoje" com a idade, a cancelada até o cancelamento. A abertura vem da cópia
    (o bloco que só tem a conclusão mostra o fio inteiro), senão do passo de criada do bloco. Sem hora de um lado, só o
    outro: sem dado não se inventa."""
    primeiro = ps[0]
    o = (oss or {}).get(folio) or primeiro.get("linha") or {}
    status = str(o.get("status") or "").strip()
    abriu = _hora_br(o.get("criada_iso"), BRT) or next(
        (x["quando"] for x in ps if x["tipo"] in ("os_criada", "filha_criada")), None)
    fim_tipo = _FIM_DO_STATUS.get(status) or ("aberta" if status else next(
        (_FIM_DO_PASSO[x["tipo"]] for x in ps if x["tipo"] in _FIM_DO_PASSO), ""))
    fim, so_o_dia = _fim_da_os(o) if fim_tipo in ("concluida", "cancelada") else (None, False)
    if fim is None:
        fim_em = ""
    elif so_o_dia:
        fim_em = _dia_txt(fim, hoje)
    elif abriu and _br(fim).date() == _br(abriu).date():
        fim_em = f"{_br(fim):%H:%M}"
    else:
        fim_em = _quando_txt(fim, hoje)
    if abriu and fim:
        duracao = _duracao(abriu, fim, so_o_dia)
    elif abriu and fim_tipo == "aberta":
        duracao = _duracao(abriu, agora)
    else:
        duracao = ""
    # a frase inteira do fio, com as datas com o ano: o `title` (e o que o leitor de tela lê junto com as pontas)
    partes = [f"criada em {_br(abriu):%d/%m/%Y %H:%M}"] if abriu else []
    if fim:
        verbo = "concluída" if fim_tipo == "concluida" else "cancelada"
        partes.append(f"{verbo} em {_br(fim):%d/%m/%Y}" + ("" if so_o_dia else f" {_br(fim):%H:%M}") +
                      (f" ({duracao})" if abriu and duracao else ""))
    elif abriu and fim_tipo == "aberta":
        partes.append(f"aberta há {duracao}" if duracao else "aberta")
    fio = "; ".join(partes)
    titulo = str(o.get("titulo") or "").strip() or str((primeiro.get("linha") or {}).get("titulo") or "").strip()
    return {"iso": primeiro["quando"].isoformat(), "quando": _quando_txt(primeiro["quando"], hoje), "tipo": "os",
            "titulo": titulo or "Sem o título na cópia do Fracttal", "quem": "", "texto": "", "status": status,
            "os": folio, "url": "", "destaques": [],
            "filha_de": next((x["pai"] for x in ps if x["tipo"] == "filha_criada" and x.get("pai")), ""),
            "abriu_em": _quando_txt(abriu, hoje) if abriu else "", "fim_em": fim_em, "fim_tipo": fim_tipo,
            "duracao": duracao, "fio": fio[:1].upper() + fio[1:]}


def _bloco(passos: list[dict], textos: dict, hoje: date, agora: datetime, diagnosticos: dict,
           oss: dict) -> list[tuple]:
    """(hora, ordem, passo) de um bloco: os passos das pessoas um a um (menos os da virada) e uma linha por OS do
    Fracttal, na hora do 1º passo dela no bloco."""
    out, por_os = [], {}
    for p in passos:
        if p["tipo"] in _DO_FRACTTAL:
            por_os.setdefault(p.get("os") or f"#{p['ordem']}", []).append(p)
        elif not _da_virada(p):
            out.append((p["quando"], p["ordem"], _passo(p, textos, hoje, diagnosticos)))
    for f, ps in por_os.items():
        ps.sort(key=lambda x: (x["quando"], x["ordem"]))
        out.append((ps[0]["quando"], ps[0]["ordem"],
                    _linha_da_os("" if f.startswith("#") else f, ps, oss, hoje, agora)))
    return out


def _linhas_que_faltam(c, inicio: datetime, blocos: dict, oss: dict, hoje: date, agora: datetime) -> None:
    """A OS pai do ciclo corrente sem NENHUMA linha no ciclo nem no Histórico no Fracttal ganha uma no ciclo (rodada 4,
    Levi, 06/12/2026): as ações da OS (Concluir, Criar OS filha, Desligar) moram nos três pontos da linha dela, e a lista
    "OS do caso", que as tinha, virou o Fluxo da OS. É a OS ligada à mão ainda aberta (a dobra só traz a conclusão da
    ligada) ou a que concluiu antes do 1º passo do caso (a corretiva do inversor ligada depois). A linha fica na hora em
    que ela foi ligada ao ciclo; sem esse passo, no começo do ciclo. O resto (título, status, fio) é o da cópia, como em
    toda linha de OS."""
    tem = {x["os"] for n in (0, c.n) for _q, _o, x in blocos.get(n) or [] if x.get("tipo") == "os"}
    for f in c.pais:
        if not f or f in tem:
            continue
        q = next((p["quando"] for p in c.passos if p["tipo"] == "os_ligada" and str(p.get("os") or "") == f), None) or inicio
        passo = {"quando": q, "ordem": -1, "tipo": "no_ciclo", "os": f, "pai": "", "linha": {}}
        blocos[c.n].append((q, -1, _linha_da_os(f, [passo], oss, hoje, agora)))


def _de_fora(f: dict, hoje: date) -> list[dict]:
    """Os itens das fontes como passos (sem hora não há lugar no ciclo: não se inventa)."""
    out = []

    def poe(q, tipo, titulo, quem, texto, os_="", url="", **extra):
        if q is not None:
            out.append({"_q": q, "iso": q.isoformat(), "quando": _quando_txt(q, hoje), "tipo": tipo, "titulo": titulo,
                        "quem": quem, "texto": texto, "status": "", "os": os_, "url": url, "destaques": [], **extra})
    for c in f.get("comentarios_os") or []:
        titulo = f"finalizou a OS {c['os']} pela Performance" if c.get("fim") else f"comentou na OS {c['os']}"
        poe(c.get("quando"), "comentario_os", titulo, c["nome"], c["texto"], c["os"])
    for m in f.get("marcas") or []:
        poe(m.get("quando"), "marca", f"marcou a OS {m['os']}: {m['rotulo']}", m["nome"], "", m["os"])
    for a in f.get("avulsos") or []:
        poe(a.get("quando"), "avulso", "comentou na usina (sem OS)", a["nome"], a["texto"])
    for d in f.get("demandas") or []:
        texto = " · ".join(x for x in (d.get("tema"), d.get("situacao"), d.get("ultimo")) if x)
        # a `demanda` leva o título, o tema, a situação e o último passo em campos separados: o resumo do caso monta a
        # linha dela sem nome de pessoa (o `texto` acima tem o nome de quem deu o último passo; revisão da parte B da
        # rodada 4, 07/12/2026), e os `nomes` (quem pediu, quem recebeu, quem deu o último passo) são apagados de todo
        # texto do dossiê
        poe(d.get("quando"), "demanda", f"mandou uma demanda para {d.get('para') or 'alguém'}: {d.get('titulo') or ''}",
            d.get("de") or "alguém", texto, d.get("os") or "", d.get("caixa") or "",
            demanda={"titulo": d.get("titulo") or "", "tema": d.get("tema") or "", "situacao": d.get("situacao") or "",
                     "ultimo_rotulo": d.get("ultimo_rotulo") or "", "ultimo_texto": d.get("ultimo_texto") or "",
                     "ultimo_quando": d.get("ultimo_quando") or "",
                     "nomes": [n for n in (d.get("de"), d.get("para"), d.get("ultimo_nome")) if n]})
    return out


def montar(caso, fontes: dict, textos: dict, hoje: date | None = None, diagnosticos: dict | None = None, *,
           oss: dict | None = None, agora: datetime | None = None) -> list[dict]:
    """Os blocos da linha do tempo, o ciclo mais novo primeiro e o ciclo 0 ("Histórico no Fracttal") no fim, só se tem
    passo: `{"ciclo", "nome" ("Ciclo N"), "sub" (a data, em tom baixo), "voltou_em" (o dia em que o caso voltou, do ciclo
    2 em diante), "passos"}`; em cada bloco o passo mais novo primeiro.

    O passo de uma pessoa (ou de uma fonte): `{"iso", "quando", "tipo", "titulo" (o que fez), "quem", "texto",
    "destaques", "status": "", "os", "url"}` (`url`: o link da demanda na Caixa de entrada; a demanda leva também a
    `demanda`: {titulo, tema, situacao, ultimo_rotulo, ultimo_texto, ultimo_quando, nomes}). A OS do Fracttal é UMA
    linha por bloco (`tipo` "os", `_linha_da_os`): `{"os", "titulo", "status" (o atual, da cópia), "filha_de", "abriu_em",
    "fim_em", "fim_tipo" ("concluida", "cancelada", "aberta" ou ""), "duracao", "fio" (a frase inteira)}` além dos
    campos de sempre. Os passos da virada (origem "migracao") não entram (Levi, 05/12/2026). Os passos do caso ficam no
    ciclo em que a dobra os pôs; os de fora entram no ciclo cujo 1º passo veio antes deles (o que é de antes do 1º ciclo
    vai ao ciclo 0). A OS pai do ciclo corrente sem linha nenhuma ganha uma no ciclo (`_linhas_que_faltam`): é onde
    moram as ações dela. `diagnosticos`: o catálogo do retrato ({id: nome}); sem ele, os 4 do app de ETM. `oss`: as OS
    do retrato (folio → a OS); `agora`: a hora da idade da OS aberta."""
    from .diagnosticos import catalogo
    agora = agora or datetime.now(BRT)
    if agora.tzinfo is None:          # sem fuso é Brasília, a régua das horas sem fuso do Fracttal (revisão da rodada 3)
        agora = agora.replace(tzinfo=BRT)
    hoje = hoje or _br(agora).date()
    diagnosticos = diagnosticos if diagnosticos is not None else catalogo([])
    inicios = [c.passos[0]["quando"] if c.passos else c.aberto_em for c in caso.ciclos]
    # o 1º passo de cada ciclo (a virada inclusive) diz onde entra o que vem de fora; desenhar, a virada não se desenha
    blocos = {0: _bloco(caso.antes, textos, hoje, agora, diagnosticos, oss)}
    for c in caso.ciclos:
        blocos[c.n] = _bloco(c.passos, textos, hoje, agora, diagnosticos, oss)
    for i, x in enumerate(_de_fora(fontes or {}, hoje)):
        q = x.pop("_q")
        n = next((c.n for c, ini in zip(reversed(caso.ciclos), reversed(inicios)) if ini <= q), 0)
        blocos[n].append((q, 10 ** 9 + i, x))         # o de fora, no mesmo minuto, depois do passo do caso
    if caso.ciclos:
        _linhas_que_faltam(caso.ciclos[-1], inicios[-1], blocos, oss, hoje, agora)

    def em_ordem(n):
        return [x for _q, _o, x in sorted(blocos[n], key=lambda t: (t[0], t[1]), reverse=True)]
    out = []
    for c in reversed(caso.ciclos):
        nome, sub = _cabecalho(c, hoje)
        out.append({"ciclo": c.n, "nome": nome, "sub": sub,
                    "voltou_em": _dia_txt(c.aberto_em, hoje) if c.n >= 2 else None, "passos": em_ordem(c.n)})
    if blocos[0]:
        passos = em_ordem(0)
        n_os = sum(1 for x in passos if x["tipo"] == "os")
        out.append({"ciclo": 0, "nome": HISTORICO, "sub": "antes do caso" + (f" · {n_os} OS" if n_os else ""),
                    "voltou_em": None, "passos": passos})
    return out
