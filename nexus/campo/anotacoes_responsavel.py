"""Anotações do responsável (Minha equipe, 01/12/2026).

Levi, 01/12/2026: "eu queria que a gente conseguisse incluir atividades avulsas. E aí ela não precisa ser nada sério. Tipo
assim, o cara bota lá a equipe, a usina e um título só. Se ele quiser, ele coloca alguma observação também. E seria algo
mais de marcar para ele, tipo assim, chamar um técnico, ou coisas como [...] ajeitar o portão, e aí ele precisa se lembrar
também"; "ele bota um tema e uma anotação, e o dia e o turno"; "quando [...] ele estiver nesse turno [...] vai aparecer
[...] um lembrete para ele, daquela atividade [...] E aí depois se perde. Aí ele pode até ver um histórico".

O Nexus é a FONTE deste fato (nexus/dados/CLAUDE.md, "Como entra um dado novo"): o livro `nexus_anotacoes_responsavel` ·
`fato_evento_anotacao`, registrado no catálogo antes da 1ª gravação (regra 10), com a trava de livro que só cresce.
- **Grão:** 1 linha = 1 evento (`criou`, `editou`, `excluiu`) sobre 1 anotação (`anotacao_id`). Sem medida; só
  acrescenta; o estado de cada anotação é o do último evento (na ordem da gravação); `excluiu` a tira da faixa e do
  histórico (o banco não apaga: o evento fica).
- **Dimensões:** `data_id` (o dia de Brasília do evento) e o papel `data_id_anotacao` (o dia da anotação); `usina_id`
  (escolhida na tela, só das usinas do responsável: `usina_ligada_por` = "tela"); `equipe_id` quando a equipe digitada é
  o nome de UMA equipe do cadastro (`equipe_ligada_por` = "nome do cadastro"; senão vazio: regra 4, não liga = vazio);
  `responsavel_pessoa_id` (o dono da Minha equipe em que a anotação mora); `pessoa_id` + `pessoa_hmac` de quem fez o
  evento. O `turno` é o do Quadro do PCM (`manha`, `tarde`, `noite`).
- **Segurança (regra 8):** a API do banco tem leitura aberta. O título, a anotação, a equipe como foi digitada, a usina
  como estava e o nome de quem fez vão só CIFRADOS em `dados_cifrados` (o Cofre, a chave do cadastro), com o contexto da
  LINHA (`campo/anotacoes/<anotacao_id>/<id>`): copiado para outra linha, não abre. A tela mostra tudo (Levi, 19/11/2026:
  o dado sensível vai cifrado para o banco e quem tem acesso ao Nexus vê a informação completa).

A régua dos turnos é a do Quadro do PCM (`pcm.quadro.turno`: manhã 07–12, tarde 12–17, noite 17–07), no horário de
Brasília: a noite passa da meia-noite, então das 00:00 às 07:00 o turno de agora é a noite do dia ANTERIOR.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from datetime import date, datetime, timedelta, timezone

from ..dados import fatos as D
from ..dados import livros
from ..pcm import quadro as Q
from ..texto import sem_acento

log = logging.getLogger(__name__)

LIVRO, NOME_LIVRO, ABA = "nexus_anotacoes_responsavel", "Nexus · anotações do responsável", "fato_evento_anotacao"
CAB = ("id", "evento_em", "data_id", "anotacao_id", "evento", "data_id_anotacao", "turno", "usina_id",
       "usina_ligada_por", "equipe_id", "equipe_ligada_por", "responsavel_pessoa_id", "pessoa_id", "pessoa_hmac",
       "dados_cifrados")
EVENTOS = ("criou", "editou", "excluiu")
# os turnos do Quadro do PCM (`Q.TURNOS`: "manhã", "tarde", "noite"), com o código sem acento que vai ao banco
TURNOS = tuple((sem_acento(t), t) for t in Q.TURNOS)
ROTULO_TURNO = dict(TURNOS)
_ORDEM_TURNO = {c: i for i, (c, _r) in enumerate(TURNOS)}
# A régua de cada turno em minutos do dia, a do `Q.turno` (manhã 07–12, tarde 12–17, noite 17–07). Vai ao navegador, que
# confere o turno a cada minuto (Levi, 01/12/2026: o lembrete aparece no turno e "depois se perde"); o teste confere,
# minuto a minuto, que ela é a mesma do Quadro
REGUA = (("manha", 7 * 60, 12 * 60), ("tarde", 12 * 60, 17 * 60), ("noite", 17 * 60, 7 * 60))
_DO_QUADRO = {"Manhã": "manha", "Tarde": "tarde", "Noite": "noite"}
TITULO_MAX, ANOTACAO_MAX, EQUIPE_MAX = 120, 1000, 60
# o dia da anotação fica perto de hoje: a data errada por um ano (2025 no lugar de 2026) não some da faixa sem aviso
DIAS_MAX = 366
TTL_S = 60
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()       # o livro é trocado inteiro: duas anotações juntas não se apagam
_CACHE: dict = {}               # {"linhas": [...], "lido_em": time.time()}: a cópia curta da página
_RENOVANDO = {"thread": None}


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê, para a página mostrar."""


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _brt(iso) -> datetime | None:
    try:
        return datetime.fromisoformat(D._txt(iso).replace("Z", "+00:00")).astimezone(_BRT)
    except ValueError:
        return None


def _dia_de(data_id) -> date | None:
    t = D._txt(data_id).split(".")[0]
    try:
        return datetime.strptime(t, "%Y%m%d").date()
    except ValueError:
        return None


# ── a régua dos turnos ──────────────────────────────────────────────────────────────────────────────────────────
def turno_de(agora: datetime) -> tuple[date, str]:
    """(o dia, o turno) de agora no horário de Brasília, pela régua do Quadro (`Q.turno`). Das 00:00 às 07:00 é a noite
    do dia anterior: a anotação "segunda à noite" ainda vale às 02:00 da terça."""
    b = agora.astimezone(_BRT)
    turno = _DO_QUADRO[Q.turno(b.strftime("%H:%M"))]
    fim_da_noite = next(fim for c, _ini, fim in REGUA if c == "noite")
    dia = b.date() - timedelta(days=1) if turno == "noite" and b.hour * 60 + b.minute < fim_da_noite else b.date()
    return dia, turno


def fim_do_turno(dia: date, turno: str) -> datetime:
    """Quando o turno daquele dia acaba (Brasília): a manhã às 12:00, a tarde às 17:00, a noite às 07:00 do dia seguinte."""
    ini, fim = next((i, f) for c, i, f in REGUA if c == turno)
    d = dia + timedelta(days=1) if fim <= ini else dia
    return datetime(d.year, d.month, d.day, fim // 60, fim % 60, tzinfo=_BRT)


# ── o livro ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _ler_banco() -> list[dict]:
    """As linhas do livro, pela leitura conferida (a listagem incompleta sobe: quem grava por cima não apaga nada)."""
    from ..dados.conexao import banco
    base, sessao = banco()
    return livros.ler_conferido(base, sessao, LIVRO, (ABA,))[ABA]


def linhas(cfg) -> list[dict]:
    """As linhas do livro para a página. Nos testes, a leitura na hora. No ar, a cópia curta (`TTL_S`): vencida, a
    página serve a de antes e a leitura nova corre por trás (o padrão das cópias do PCM, `motivos.copia`); sem cópia
    nenhuma (logo depois de subir), a leitura é na hora, uma vez: a faixa não pode sumir calada. Quem grava troca a
    cópia pela lista que acabou de gravar (quem salvou vê a própria anotação)."""
    if cfg.get("TESTING"):
        return _ler_banco()
    g = _CACHE.get("g")
    if g is None:
        lidas = _ler_banco()
        _CACHE["g"] = {"linhas": lidas, "lido_em": time.time()}
        return lidas
    if time.time() - g["lido_em"] >= TTL_S:
        _renovar()
    return g["linhas"]


def _renovar() -> None:
    t = _RENOVANDO["thread"]
    if t is not None and t.is_alive():
        return
    from flask import current_app
    app = current_app._get_current_object()

    def rodar():
        with app.app_context():
            try:
                _CACHE["g"] = {"linhas": _ler_banco(), "lido_em": time.time()}
            except Exception:       # noqa: BLE001 — a página segue com a cópia de antes
                log.warning("Anotações do responsável: a cópia não renovou", exc_info=True)
    t = threading.Thread(target=rodar, name="nexus-anotacoes", daemon=True)
    _RENOVANDO["thread"] = t
    t.start()


def limpar() -> None:
    _CACHE.clear()


def _cofre(cfg):
    chave = cfg.get("NEXUS_CHAVE_CADASTRO")
    if not chave:
        raise Recusada("Este Nexus não tem a chave do cadastro (NEXUS_CHAVE_CADASTRO): a anotação vai cifrada, e sem "
                       "ela nada é gravado.")
    from ..cadastro.cifra import Cofre
    return Cofre(chave)


def _cofre_ou_nada(cfg):
    try:
        return _cofre(cfg)
    except Exception:           # noqa: BLE001 — sem a chave, as anotações saem sem o texto (e a página diz)
        return None


def contexto_cifra(anotacao_id: str, eid: str) -> str:
    return f"campo/anotacoes/{anotacao_id}/{eid}"


def _corpo(cofre, l: dict) -> dict | None:
    """O que foi cifrado na linha; None quando não abre (sem a chave, cifra de outra chave ou linha mexida)."""
    if cofre is None:
        return None
    try:
        return json.loads(cofre.decifrar(D._txt(l.get("dados_cifrados")),
                                         contexto_cifra(D._txt(l.get("anotacao_id")), D._txt(l.get("id")))))
    except Exception:           # noqa: BLE001
        return None


def estado(cfg, cruas: list[dict]) -> dict[str, dict]:
    """{anotacao_id: anotação}: o último evento de cada uma, na ordem da gravação (a hora e, no empate, a posição); a
    excluída sai. Cada anotação: id, usina_id, usina (como estava), equipe, titulo, anotacao, dia, turno, turno_rot,
    responsavel_pid, autor_hmac, autor, criada_em, editada_em, editada_por, legivel (o texto abriu com a chave)."""
    cofre = _cofre_ou_nada(cfg)
    notas: dict[str, dict] = {}
    for _i, l in sorted(enumerate(cruas), key=lambda p: (D._txt(p[1].get("evento_em")), p[0])):
        aid, ev = D._txt(l.get("anotacao_id")), D._txt(l.get("evento"))
        if not aid or ev not in EVENTOS:
            continue
        if ev == "excluiu":
            notas.pop(aid, None)
            continue
        corpo = _corpo(cofre, l)
        c = corpo or {}
        quando = _brt(l.get("evento_em"))
        n = notas.get(aid)
        if n is None:
            n = {"id": aid, "autor_hmac": D._txt(l.get("pessoa_hmac")).lower(), "autor": D._txt(c.get("quem")),
                 "criada_em": quando, "editada_em": None, "editada_por": ""}
        elif ev == "editou":
            n.update(editada_em=quando, editada_por=D._txt(c.get("quem")))
        turno = D._txt(l.get("turno"))
        n.update(usina_id=D._id(l.get("usina_id")), usina_txt=D._txt(c.get("usina")), equipe=D._txt(c.get("equipe")),
                 titulo=D._txt(c.get("titulo")), anotacao=D._txt(c.get("anotacao")), dia=_dia_de(l.get("data_id_anotacao")),
                 turno=turno if turno in ROTULO_TURNO else "", turno_rot=ROTULO_TURNO.get(turno, "sem turno"),
                 responsavel_pid=D._id(l.get("responsavel_pessoa_id")), legivel=corpo is not None)
        notas[aid] = n
    return notas


def _chave_ordem(n: dict):
    return (n.get("dia") or date.min, _ORDEM_TURNO.get(n.get("turno"), 9), n.get("criada_em") or datetime.min.replace(
        tzinfo=_BRT))


def faixa(notas, hoje: date) -> list[dict]:
    """As anotações de hoje em diante (a faixa no alto da programação), na ordem do dia e do turno."""
    return sorted((n for n in notas if n.get("dia") and n["dia"] >= hoje), key=_chave_ordem)


def lembrete(notas, agora: datetime) -> list[dict]:
    """As anotações do turno de agora (o dia e o turno de `turno_de`)."""
    dia, turno = turno_de(agora)
    return sorted((n for n in notas if n.get("dia") == dia and n.get("turno") == turno), key=_chave_ordem)


def historico(notas, agora: datetime) -> list[dict]:
    """As anotações cujo turno já acabou ("E aí depois se perde. Aí ele pode até ver um histórico"), da mais nova para a
    mais velha."""
    passadas = [n for n in notas if n.get("dia") and n.get("turno") and fim_do_turno(n["dia"], n["turno"]) <= agora]
    return sorted(passadas, key=_chave_ordem, reverse=True)


def pode_mexer(nota: dict, meu_hmac: str, admin: bool) -> bool:
    """Editar e excluir: o autor (pelo código do e-mail do login) ou o administrador, sempre com o login de pessoa (a
    senha de administrador não diz quem é a pessoa, e o evento leva quem fez)."""
    if not meu_hmac:
        return False
    return bool(admin) or (bool(nota.get("autor_hmac")) and nota["autor_hmac"] == meu_hmac.lower())


# ── validar e gravar ────────────────────────────────────────────────────────────────────────────────────────────
def _uma_linha(s) -> str:
    return " ".join(str(s or "").split())


def validar(form, usinas: list[dict], nomes_equipe: dict, hoje: date) -> dict:
    """Os campos do formulário, conferidos: {usina_id, usina, equipe, equipe_id, titulo, anotacao, dia, turno}. `usinas`
    são as do responsável (a linha da Visão: usina_id, usina); `nomes_equipe` = {equipe_id: nome} do cadastro."""
    # a usina é opcional (Levi, 02/12/2026: "pode soltar a usina obrigatória na nota"): em branco, a nota vai sem usina;
    # digitada, tem de ser uma das dele (o erro de digitação não vira, calado, uma nota sem usina)
    pedida = sem_acento(form.get("usina"))
    usina = next((u for u in usinas if pedida and sem_acento(u.get("usina")) == pedida), None)
    if pedida and usina is None:
        raise Recusada("Escolha a usina na lista ou deixe em branco: só as usinas deste responsável.")
    titulo = _uma_linha(form.get("titulo"))
    if not titulo:
        raise Recusada("Escreva o título da anotação.")
    if len(titulo) > TITULO_MAX:
        raise Recusada(f"O título passou de {TITULO_MAX} caracteres.")
    anotacao = "\n".join(_uma_linha(x) for x in str(form.get("anotacao") or "").strip().splitlines()).strip()
    if len(anotacao) > ANOTACAO_MAX:
        raise Recusada("A anotação passou de 1.000 caracteres.")
    equipe = _uma_linha(form.get("equipe"))[:EQUIPE_MAX]
    turno = D._txt(form.get("turno"))
    if turno not in ROTULO_TURNO:
        raise Recusada("Escolha o turno: manhã, tarde ou noite.")
    try:
        dia = date.fromisoformat(D._txt(form.get("dia")))
    except ValueError:
        raise Recusada("Escolha o dia da anotação.") from None
    if abs((dia - hoje).days) > DIAS_MAX:
        raise Recusada("Escolha o dia da anotação: até um ano antes ou depois de hoje.")
    # a equipe liga pelo nome de UMA equipe do cadastro, sem acento e sem caixa (regra 4: dois ou nenhum = vazio)
    ids = [i for i, nome in (nomes_equipe or {}).items() if equipe and sem_acento(nome) == sem_acento(equipe)]
    return {"usina_id": usina["usina_id"] if usina else None, "usina": (usina or {}).get("usina") or "", "equipe": equipe,
            "equipe_id": ids[0] if len(ids) == 1 else None, "titulo": titulo, "anotacao": anotacao, "dia": dia,
            "turno": turno}


def linha_do_evento(cfg, *, evento: str, anotacao_id: str, eid: str, agora: datetime, responsavel_pid: int,
                    pessoa_id, pessoa_hmac: str, quem: str, campos: dict | None = None, antes: dict | None = None) -> dict:
    """A linha do livro. `campos` (criou, editou) vem do `validar`; no `excluiu`, a linha repete o dia, o turno e a usina
    da anotação (`antes`) para o evento se ler sozinho, e cifra só quem excluiu."""
    if evento not in EVENTOS:
        raise Recusada("Evento desconhecido.")
    cofre = _cofre(cfg)
    c = campos or {}
    a = antes or {}
    if evento == "excluiu":
        corpo = {"quem": quem}
        dia, turno, usina_id, equipe_id = a.get("dia"), a.get("turno") or "", a.get("usina_id"), None
    else:
        corpo = {"titulo": c["titulo"], "anotacao": c["anotacao"], "equipe": c["equipe"], "usina": c["usina"],
                 "quem": quem}
        dia, turno, usina_id, equipe_id = c["dia"], c["turno"], c["usina_id"], c.get("equipe_id")
    return {"id": eid, "evento_em": agora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")), "anotacao_id": anotacao_id, "evento": evento,
            "data_id_anotacao": int(dia.strftime("%Y%m%d")) if dia else None, "turno": turno, "usina_id": usina_id,
            "usina_ligada_por": "tela" if usina_id else "", "equipe_id": equipe_id,
            "equipe_ligada_por": "nome do cadastro" if equipe_id else "", "responsavel_pessoa_id": responsavel_pid,
            "pessoa_id": pessoa_id, "pessoa_hmac": pessoa_hmac,
            "dados_cifrados": cofre.cifrar(json.dumps(corpo, ensure_ascii=False), contexto_cifra(anotacao_id, eid))}


def acrescentar(cfg, linha: dict, conferir=None) -> dict:
    """Relê o livro, confere (`conferir(linhas_lidas)`, que levanta `Recusada`: a permissão de quem edita vale pelo livro
    relido, não pela cópia da página) e grava com a linha nova. O mesmo `id` duas vezes (a janela enviada de novo) não
    grava outra. A cópia da página passa a ser a lista gravada."""
    token = cfg.get("GRIDCO_SQL_TOKEN")
    if not token:
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN): nada foi gravado.")
    from ..dados.conexao import banco
    base, sessao = banco()
    with _TRAVA:
        try:
            lidas = livros.ler_conferido(base, sessao, LIVRO, (ABA,))[ABA]
        except Exception as e:  # noqa: BLE001 — sem saber o que há no banco, nada se grava por cima
            raise Recusada(f"O banco não respondeu agora ({type(e).__name__}): nada foi gravado. Tente de novo.") from e
        if any(D._txt(l.get("id")) == linha["id"] for l in lidas):
            return linha
        if conferir:
            conferir(lidas)
        todas = [{c: l.get(c) for c in CAB} for l in lidas] + [linha]
        vazio = (lambda v: None if v in ("", None) else v)      # noqa: E731
        livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), [[vazio(l.get(c)) for c in CAB] for l in todas])},
                        base=base, token=token, sessao=sessao)
        _CACHE["g"] = {"linhas": todas, "lido_em": time.time()}
    return linha
