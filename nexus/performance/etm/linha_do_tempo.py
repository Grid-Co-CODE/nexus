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

from .casos import _folio, _inteiro
from .diagnosticos import SEM_NOME
from .fluxo import NOME

BRT = timezone(timedelta(hours=-3))
PRAZO_S = 8
FONTES = ("comentarios_os", "marcas", "avulsos", "demandas")
NOME_DA_FONTE = {"comentarios_os": "os comentários das OS", "marcas": "as marcações das OS",
                 "avulsos": "os comentários avulsos da usina", "demandas": "as demandas da Caixa de entrada"}
ANTES = "Antes dos casos"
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
def _dia_txt(d: datetime, hoje: date) -> str:
    """O dia de Brasília, com o ano só quando é de outro ano que o de hoje: a régua ÚNICA das datas da linha do tempo (o
    passo e o cabeçalho do ciclo). Levi, 06/12/2026: a Timon 100 abriu em 19/12/2025 e o cabeçalho dizia "Ciclo 1 ·
    aberto em 19/12", que parece uma data no futuro; o passo do mesmo dia já dizia "19/12/2025"."""
    b = d.astimezone(BRT) if d.tzinfo else d
    return b.strftime("%d/%m") if b.year == hoje.year else b.strftime("%d/%m/%Y")


def _quando_txt(d: datetime, hoje: date) -> str:
    b = d.astimezone(BRT) if d.tzinfo else d
    return f"{_dia_txt(b, hoje)} {b:%H:%M}"


def _rotulo(cic, hoje: date) -> str:
    if cic.estado == "res":
        fim = _dia_txt(cic.resolvido_em or cic.mudou_em, hoje)
        if cic.resolvido_por == "migracao":
            return f"Ciclo {cic.n} · resolvido em {fim}, antes dos casos"
        return f"Ciclo {cic.n} · {_dia_txt(cic.aberto_em, hoje)} a {fim}"
    if cic.estado == "des":
        return f"Ciclo {cic.n} · {_dia_txt(cic.aberto_em, hoje)} a {_dia_txt(cic.mudou_em, hoje)}"
    return f"Ciclo {cic.n} · aberto em {_dia_txt(cic.aberto_em, hoje)}"


_QUEM_DA_ORIGEM = {"robo": "Robô", "conferencia": "Conferência"}
_DO_FRACTTAL = ("os_criada", "os_concluida", "os_cancelada", "filha_criada")


def _da_virada(p: dict) -> bool:
    """O passo que a virada gravou (o `migracao` e os `os_ligada` dela, todos na mesma hora). Levi, 05/12/2026: "Que
    porra é essa virada aí? [...] não tem porque tá aí." Não é desenhado; segue no livro e na dobra (é ele que diz em
    que estado o caso entrou)."""
    return p["tipo"] not in _DO_FRACTTAL and str((p.get("linha") or {}).get("origem") or "") == "migracao"


def _do_livro(p: dict, textos: dict, diagnosticos: dict) -> tuple[str, str, str]:
    """(o título, quem, o texto) de um passo do livro dos casos. `diagnosticos`: o catálogo ({id: nome})."""
    e, t, f = p["linha"], p["tipo"], p["os"]
    aberto = textos.get(str(e.get("id") or "").strip()) or {}
    quem = str((aberto.get("quem") or {}).get("nome") or "").strip() or \
        _QUEM_DA_ORIGEM.get(str(e.get("origem") or ""), "alguém")
    modo, de, para = str(e.get("modo") or ""), str(e.get("estado_de") or ""), str(e.get("estado_para") or "")
    if t == "confirmado":
        titulo = {"abrir": "confirmou o problema (a OS pai abre no Criar OS)",
                  "ligar": f"confirmou o problema com a OS {f}"}.get(modo, "confirmou o problema, sem OS")
    elif t == "os_ligada":
        titulo = f"ligou a OS {f} ao caso"
    elif t == "movido":
        titulo = f"moveu de {NOME.get(de, de)} para {NOME.get(para, para)}"
    elif t == "diagnostico":
        titulo = "diagnóstico: " + (diagnosticos.get(_inteiro(e.get("diagnostico_id"))) or SEM_NOME)
    elif t == "etm_escolhida":
        titulo = f"escolheu a ETM {str(e.get('etm_codigo') or '').strip()}"
    elif t == "problema":
        # o texto vai no título, uma linha só (até 120 caracteres): embaixo ficaria repetido; a cifra que não abriu
        # não inventa texto
        texto = str(aberto.get("texto") or "").strip()
        return (f"mudou o problema para: {texto}" if texto else "mudou o problema"), quem, ""
    else:
        titulo = {"apontado": "apontou o problema", "os_desligada": f"desligou a OS {f} do caso",
                  "comentario": "comentou no caso", "resolvido": "resolveu o caso", "reaberto": "reabriu o caso",
                  "sugerido": "o robô sugeriu o caso", "sinal": "sinal do robô", "descartado": "descartou o caso",
                  "conferencia_reprovou": "a conferência reprovou"}.get(t, t)
    return titulo, quem, str(aberto.get("texto") or "").strip()


def _do_fracttal(p: dict) -> tuple[str, str, str]:
    """(o título da OS, o status, o texto) do passo do Fracttal. Levi, 05/12/2026 (rodada 2): a linha é "DD/MM HH:MM ·
    OS N · <título da OS>" com o status ("criada", "concluída", "cancelada", "criada às HH:MM e cancelada", "filha
    criada") à direita, e o "Fracttal" saiu do "quem": o status já diz de onde veio."""
    o, t = p["linha"], p["tipo"]
    titulo_os = str(o.get("titulo") or "").strip() or "Sem o título na cópia do Fracttal"
    if t == "filha_criada":
        return titulo_os, "filha criada", f"Filha da OS {p['pai']}" if p.get("pai") else ""
    if t == "os_cancelada" and p.get("criada_em"):
        c, x = (d.astimezone(BRT) if d.tzinfo else d for d in (p["criada_em"], p["quando"]))
        quando = f"às {c:%H:%M}" if c.date() == x.date() else f"em {c:%d/%m}"
        return titulo_os, f"criada {quando} e cancelada", ""
    return titulo_os, {"os_criada": "criada", "os_concluida": "concluída", "os_cancelada": "cancelada"}[t], ""


def _antes_enxuto(antes: list[dict]) -> list[dict]:
    """O ciclo 0 com a OS criada e cancelada numa linha só: o passo da cancelada leva a hora da criada (`criada_em`) e o da
    criada sai. Levi, 04/12/2026, na gaveta da Marialva: três OS de teste abertas e canceladas no Fracttal em 24/06
    ("ACONTECE ISSO ISSO ISSO" no título) ocupavam seis linhas; ele escolheu juntar, não esconder (a história fica
    inteira). Só no "Antes dos casos": dentro de um ciclo, a OS cancelada é passo do caso."""
    canceladas = {p["os"] for p in antes if p["tipo"] == "os_cancelada" and p.get("os")}
    criadas = {p["os"]: p["quando"] for p in antes if p["tipo"] == "os_criada" and p.get("os") in canceladas}
    out = []
    for p in antes:
        if p["tipo"] == "os_criada" and p.get("os") in criadas:
            continue
        out.append({**p, "criada_em": criadas[p["os"]]} if p["tipo"] == "os_cancelada" and p.get("os") in criadas
                   else p)
    return out


def _passo(p: dict, textos: dict, hoje: date, diagnosticos: dict) -> dict:
    status = ""
    if p["tipo"] in _DO_FRACTTAL:
        (titulo, status, texto), quem = _do_fracttal(p), ""
    else:
        titulo, quem, texto = _do_livro(p, textos, diagnosticos)
    return {"iso": p["quando"].isoformat(), "quando": _quando_txt(p["quando"], hoje), "tipo": p["tipo"],
            "titulo": titulo, "quem": quem, "texto": texto, "status": status, "os": p["os"] or "", "url": ""}


def _de_fora(f: dict, hoje: date) -> list[dict]:
    """Os itens das fontes como passos (sem hora não há lugar no ciclo: não se inventa)."""
    out = []

    def poe(q, tipo, titulo, quem, texto, os_="", url=""):
        if q is not None:
            out.append({"_q": q, "iso": q.isoformat(), "quando": _quando_txt(q, hoje), "tipo": tipo, "titulo": titulo,
                        "quem": quem, "texto": texto, "status": "", "os": os_, "url": url})
    for c in f.get("comentarios_os") or []:
        titulo = f"finalizou a OS {c['os']} pela Performance" if c.get("fim") else f"comentou na OS {c['os']}"
        poe(c.get("quando"), "comentario_os", titulo, c["nome"], c["texto"], c["os"])
    for m in f.get("marcas") or []:
        poe(m.get("quando"), "marca", f"OS {m['os']}: {m['rotulo']}", m["nome"], "", m["os"])
    for a in f.get("avulsos") or []:
        poe(a.get("quando"), "avulso", "comentou na usina (sem OS)", a["nome"], a["texto"])
    for d in f.get("demandas") or []:
        texto = " · ".join(x for x in (d.get("tema"), d.get("situacao"), d.get("ultimo")) if x)
        poe(d.get("quando"), "demanda", f"demanda para {d.get('para') or 'alguém'}: {d.get('titulo') or ''}",
            d.get("de") or "alguém", texto, d.get("os") or "", d.get("caixa") or "")
    return out


def montar(caso, fontes: dict, textos: dict, hoje: date | None = None, diagnosticos: dict | None = None) -> list[dict]:
    """Os blocos da linha do tempo, o ciclo mais novo primeiro e o ciclo 0 ("Antes dos casos") no fim, só se tem passo:
    `{"ciclo", "rotulo", "voltou_em" (o dia em que o caso voltou, do ciclo 2 em diante), "passos"}`; em cada bloco o passo
    mais novo primeiro: `{"iso", "quando", "tipo", "titulo", "quem", "texto", "status", "os", "url"}` (`url`: o link da
    demanda na Caixa de entrada; `status`: só no passo da OS do Fracttal, que leva o título da OS em `titulo` e nenhum
    `quem`). Os passos da virada (origem "migracao") não entram (Levi, 05/12/2026). Os passos do caso ficam no ciclo em
    que a dobra os pôs; os de fora entram no ciclo cujo 1º passo veio antes deles (o que é de antes do 1º ciclo vai ao
    ciclo 0). `diagnosticos`: o catálogo do retrato ({id: nome}); sem ele, os 4 do app de ETM."""
    from .diagnosticos import catalogo
    hoje = hoje or datetime.now(BRT).date()
    diagnosticos = diagnosticos if diagnosticos is not None else catalogo([])
    inicios = [c.passos[0]["quando"] if c.passos else c.aberto_em for c in caso.ciclos]
    # o 1º passo de cada ciclo (a virada inclusive) diz onde entra o que vem de fora; desenhar, a virada não se desenha
    blocos = {0: [(p["quando"], p["ordem"], _passo(p, textos, hoje, diagnosticos)) for p in _antes_enxuto(caso.antes)
                  if not _da_virada(p)]}
    for c in caso.ciclos:
        blocos[c.n] = [(p["quando"], p["ordem"], _passo(p, textos, hoje, diagnosticos)) for p in c.passos
                       if not _da_virada(p)]
    for i, x in enumerate(_de_fora(fontes or {}, hoje)):
        q = x.pop("_q")
        n = next((c.n for c, ini in zip(reversed(caso.ciclos), reversed(inicios)) if ini <= q), 0)
        blocos[n].append((q, 10 ** 9 + i, x))         # o de fora, no mesmo minuto, depois do passo do caso
    out = []
    for c in reversed(caso.ciclos):
        out.append({"ciclo": c.n, "rotulo": _rotulo(c, hoje),
                    "voltou_em": _dia_txt(c.aberto_em, hoje) if c.n >= 2 else None,
                    "passos": [x for _q, _o, x in sorted(blocos[c.n], key=lambda t: (t[0], t[1]), reverse=True)]})
    if blocos[0]:
        out.append({"ciclo": 0, "rotulo": ANTES, "voltou_em": None,
                    "passos": [x for _q, _o, x in sorted(blocos[0], key=lambda t: (t[0], t[1]), reverse=True)]})
    return out
