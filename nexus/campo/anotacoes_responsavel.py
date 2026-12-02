"""Anotações do responsável (Minha equipe, 01/12/2026).

Levi, 01/12/2026: "eu queria que a gente conseguisse incluir atividades avulsas. E aí ela não precisa ser nada sério. Tipo
assim, o cara bota lá a equipe, a usina e um título só. Se ele quiser, ele coloca alguma observação também. E seria algo
mais de marcar para ele, tipo assim, chamar um técnico, ou coisas como [...] ajeitar o portão, e aí ele precisa se lembrar
também"; "ele bota um tema e uma anotação, e o dia e o turno"; "quando [...] ele estiver nesse turno [...] vai aparecer
[...] um lembrete para ele, daquela atividade [...] E aí depois se perde. Aí ele pode até ver um histórico".

O Nexus é a FONTE deste fato (nexus/dados/CLAUDE.md, "Como entra um dado novo"): o livro `nexus_anotacoes_responsavel` ·
`fato_evento_anotacao`, registrado no catálogo antes da 1ª gravação (regra 10), com a trava de livro que só cresce.
- **Grão:** 1 linha = 1 evento (`criou`, `editou`, `excluiu`) sobre 1 anotação (`anotacao_id`). Sem medida; só
  acrescenta; o estado de cada anotação é o do último evento (na ordem da gravação); `excluiu` a tira do kanban e do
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

Salvar na hora, gravar por trás (Levi, 02/12/2026: "está demorando muito para salvar as anotações. Acho que demorou uns 20
segundos [...] tem que ser meio que instantâneo"). O `livros.publicar` faz quatro idas ao banco (listar, conferir o "só
cresce", o sync-xlsx, reler), ~20 s, e o POST esperava todas. O padrão da casa não muda (`acrescentar` → `ler_conferido`
→ `publicar` com a conferência); muda QUANDO se grava:
- o POST valida, confere a permissão pela cópia da página (o livro mais as pendentes), põe a linha já cifrada na fila
  (`enfileirar`: memória E disco, `<NEXUS_DADOS>/anotacoes_responsavel/fila.json`) e volta na hora;
- a página lê o livro mais as pendentes (`linhas`), e a pendente leva a marca "gravando…";
- UM gravador por trás (`_gravador`, uma thread por vez) junta todas as pendentes num `acrescentar` só: relê, confere
  cada linha (`conferir_dono`, pelo livro relido) e publica uma vez. Erro de banco: tenta de novo com a espera de
  `ESPERAS_S`, sem perder nada. Recusada pela conferência: a linha sai da fila e vira o aviso de erro na Minha equipe do
  responsável dela (`avisos_de`); a nota some (não finge estar no banco);
- o reinício no meio não perde a nota: no boot (`retomar`, pelo `campo.instalar`) ou no 1º uso, o disco volta e o
  gravador recomeça. O disco só guarda as linhas cifradas, como vão ao banco (o aviso, com o texto cifrado).
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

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
# o dia da anotação fica perto de hoje: a data errada por um ano (2025 no lugar de 2026) não some do kanban sem aviso
DIAS_MAX = 366
TTL_S = 60
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()       # o livro é trocado inteiro: duas anotações juntas não se apagam
# {"g": {"linhas": [...], "lido_em": time.time()}, "gravado_em": time.time()}: a cópia curta da página e a hora da
# última gravação (a releitura que começou antes dela não troca a cópia de quem gravou)
_CACHE: dict = {}
_RENOVANDO = {"thread": None}
# a fila do gravador por trás: as pendentes ({"linha": a linha cifrada, "admin": o administrador que pediu}), os avisos
# das recusadas ({"id", "responsavel_pid", "cifrado"}), se o disco já foi lido e se o gravador está de pé
ESPERAS_S = (10, 30, 120, 600)  # a nova tentativa depois do erro de banco: 10 s, 30 s, 2 min e, daí em diante, 10 min
_TRAVA_FILA = threading.Lock()
_FILA: dict = {"carregada": False, "pendentes": [], "avisos": [], "rodando": False}
# os motivos da conferência de quem edita e exclui (no POST, pela cópia da página; no gravador, pelo livro relido)
SUMIU = "esta anotação não existe mais nesta Minha equipe"
SO_AUTOR = "só quem escreveu a anotação ou o administrador muda ou exclui"


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê, para a página mostrar."""


def _agora() -> datetime:
    return datetime.now(timezone.utc)


# as costuras dos testes: o disparo do gravador por trás e a espera da nova tentativa. Os testes trocam estas duas, nunca
# o `threading` e o `time` do processo inteiro (o padrão do `gestor_tela._disparar` / `_agora`)
_esperar = time.sleep


def _disparar(fn, nome: str) -> None:
    threading.Thread(target=fn, daemon=True, name=f"nexus-anotacoes-{nome}").start()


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
    """A cópia da página: as linhas do livro e, depois delas, as pendentes da fila (com `_pendente`, que o `estado` lê
    para a marca "gravando…"; a que o livro já tem não entra duas vezes)."""
    livro = _do_livro(cfg)
    ids = {D._txt(l.get("id")) for l in livro}
    return livro + [l for l in pendentes(cfg) if D._txt(l.get("id")) not in ids]


def _do_livro(cfg) -> list[dict]:
    """As linhas do livro. Nos testes, a leitura na hora. No ar, a cópia curta (`TTL_S`): vencida, a página serve a de
    antes e a leitura nova corre por trás (o padrão das cópias do PCM, `motivos.copia`); sem cópia nenhuma (logo depois
    de subir), a leitura é na hora, uma vez: as notas não podem sumir caladas. Quem grava troca a cópia pela lista que
    acabou de gravar."""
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
        inicio = time.time()
        with app.app_context():
            try:
                lidas = _ler_banco()
            except Exception:       # noqa: BLE001 — a página segue com a cópia de antes
                log.warning("Anotações do responsável: a cópia não renovou", exc_info=True)
                return
        # o gravador publicou durante esta leitura: a cópia dele já tem a nota que acabou de sair da fila, e esta, mais
        # velha, a apagaria da página até a próxima releitura (02/12/2026: a fila sai e a página lê só a cópia)
        if _CACHE.get("gravado_em", 0.0) >= inicio:
            return
        _CACHE["g"] = {"linhas": lidas, "lido_em": time.time()}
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
    responsavel_pid, autor_hmac, autor, criada_em, editada_em, editada_por, legivel (o texto abriu com a chave) e
    gravando (o último evento dela ainda está na fila: a nota não finge estar no banco)."""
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
                 responsavel_pid=D._id(l.get("responsavel_pessoa_id")), legivel=corpo is not None,
                 gravando=bool(l.get("_pendente")))
        notas[aid] = n
    return notas


def _chave_ordem(n: dict):
    return (n.get("dia") or date.min, _ORDEM_TURNO.get(n.get("turno"), 9), n.get("criada_em") or datetime.min.replace(
        tzinfo=_BRT))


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


def conferir_dono(cfg, aid: str, pid: int, meu: str, admin: bool):
    """A conferência de quem edita e exclui (`conferir(linhas)`, que levanta `Recusada` com `SUMIU` ou `SO_AUTOR`): a
    anotação existe, é da Minha equipe `pid` e quem pede é o autor ou o administrador. O POST a roda na cópia da página
    (o livro mais as pendentes); o gravador, de novo, no livro relido na hora de gravar."""
    def conferir(lidas):
        n = estado(cfg, lidas).get(aid)
        if n is None or n.get("responsavel_pid") != pid:
            raise Recusada(SUMIU)
        if not pode_mexer(n, meu, admin):
            raise Recusada(SO_AUTOR)
    return conferir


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


def _titulo_de(cofre, linha: dict, linhas_do_livro: list[dict]) -> str:
    """O título da anotação da `linha` (para o aviso da recusada): o da própria linha; no `excluiu`, que só cifra quem
    excluiu, o do último evento daquela anotação que o tem."""
    t = D._txt((_corpo(cofre, linha) or {}).get("titulo"))
    if t:
        return t
    aid = D._txt(linha.get("anotacao_id"))
    for l in reversed(linhas_do_livro):
        if D._txt(l.get("anotacao_id")) == aid:
            t = D._txt((_corpo(cofre, l) or {}).get("titulo"))
            if t:
                return t
    return "sem título"


def acrescentar(cfg, novas: list) -> tuple[list[dict], list[tuple[dict, str, str]]]:
    """Grava as linhas `novas` ([(linha, conferir ou None)]) numa publicação só, pelo padrão da casa: relê o livro UMA
    vez (a leitura conferida), confere cada linha na ordem (`conferir(linhas)`, com o livro relido mais as aceitas antes
    dela: a edição da nota criada na mesma leva passa) e publica o livro com todas as aceitas (`livros.publicar`, que
    confere antes e depois). O mesmo `id` que o livro já tem (a janela enviada de novo; a gravação que o banco fez e não
    confirmou) conta como gravado, sem outra linha. A cópia da página passa a ser a lista gravada.
    Devolve (gravadas, recusadas: [(linha, o motivo, o título)]). A leitura ou a gravação que falha SOBE: nada foi
    gravado, e quem chama tenta de novo (a recusa da conferência é só a do `conferir`)."""
    token = cfg.get("GRIDCO_SQL_TOKEN")
    if not token:
        raise RuntimeError("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN)")
    from ..dados.conexao import banco
    base, sessao = banco()
    with _TRAVA:
        lidas = livros.ler_conferido(base, sessao, LIVRO, (ABA,))[ABA]
        ids = {D._txt(l.get("id")) for l in lidas}
        gravadas, recusadas, aceitas = [], [], []
        for linha, conferir in novas:
            if D._txt(linha.get("id")) in ids:
                gravadas.append(linha)
                continue
            if conferir:
                try:
                    conferir(lidas + aceitas)
                except Recusada as e:
                    recusadas.append((linha, str(e), _titulo_de(_cofre_ou_nada(cfg), linha, lidas + aceitas)))
                    continue
            aceitas.append(linha)
            ids.add(D._txt(linha.get("id")))
        if aceitas:
            todas = [{c: l.get(c) for c in CAB} for l in lidas + aceitas]
            vazio = (lambda v: None if v in ("", None) else v)      # noqa: E731
            livros.publicar(LIVRO, NOME_LIVRO, {ABA: (list(CAB), [[vazio(l.get(c)) for c in CAB] for l in todas])},
                            base=base, token=token, sessao=sessao)
            _CACHE["g"] = {"linhas": todas, "lido_em": time.time()}
            _CACHE["gravado_em"] = time.time()
    return gravadas + aceitas, recusadas


# ── a fila do gravador por trás (Levi, 02/12/2026: "tem que ser meio que instantâneo") ────────────────────────────
def arquivo_da_fila(cfg) -> Path | None:
    """O arquivo da fila, na pasta de dados do Nexus (a das outras cópias em disco); o teste sem pasta própria = None
    (só a memória: nunca a pasta de verdade)."""
    from ..cadastro.ligacoes import pasta_dados
    try:
        return pasta_dados(cfg) / "anotacoes_responsavel" / "fila.json"
    except RuntimeError:
        return None


def _gravar_disco(cfg) -> None:
    """A fila inteira ou nada (rascunho na mesma pasta + `os.replace`, com folga para o Windows, que recusa a troca
    enquanto o antivírus está com o arquivo aberto). Só as linhas cifradas e os avisos cifrados. Chamar com a trava."""
    arq = arquivo_da_fila(cfg)
    if arq is None:
        return
    arq.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{arq.name}.", suffix=".tmp", dir=str(arq.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pendentes": _FILA["pendentes"], "avisos": _FILA["avisos"]}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        for tentativa in range(5):
            try:
                os.replace(tmp, arq)
                break
            except PermissionError:
                if tentativa == 4:
                    raise
                time.sleep(0.05)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _carregar(cfg) -> None:
    """No 1º uso depois de subir, as pendentes e os avisos do disco voltam para a memória (o reinício no meio não perde a
    nota). O arquivo que não abre fica guardado ao lado (`.ilegivel`) e a fila começa vazia: sem isto, a próxima nota
    gravaria por cima dele. Chamar com a trava."""
    if _FILA["carregada"]:
        return
    _FILA["carregada"] = True
    arq = arquivo_da_fila(cfg)
    if arq is None or not arq.exists():
        return
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        _FILA["pendentes"] = [p for p in d.get("pendentes") or [] if isinstance(p, dict) and p.get("linha")]
        _FILA["avisos"] = [a for a in d.get("avisos") or [] if isinstance(a, dict)]
    except (OSError, ValueError, AttributeError):
        log.exception("Anotações do responsável: a fila em disco não abriu; guardada em %s.ilegivel", arq)
        try:
            os.replace(arq, arq.with_name(arq.name + ".ilegivel"))
        except OSError:
            log.exception("Anotações do responsável: nem guardar a fila que não abriu deu certo")


def esquecer_fila() -> None:
    """Tira a fila da memória, como um reinício (os testes); o disco fica."""
    with _TRAVA_FILA:
        _FILA.update(carregada=False, pendentes=[], avisos=[], rodando=False)


def _app():
    from flask import current_app, has_app_context
    return current_app._get_current_object() if has_app_context() else None


def pendentes(cfg) -> list[dict]:
    """As linhas que esperam a gravação, na ordem, com `_pendente` (cópias: quem lê não mexe na fila). Com pendentes e o
    gravador parado (o 1º uso depois do reinício), o gravador volta."""
    with _TRAVA_FILA:
        _carregar(cfg)
        out = [dict(p["linha"], _pendente=True) for p in _FILA["pendentes"]]
        acordar = bool(out) and not _FILA["rodando"]
    if acordar and _app() is not None:
        _acordar(_app())
    return out


def enfileirar(cfg, linha: dict, *, admin: bool = False) -> None:
    """Põe a linha (já cifrada, pelo `linha_do_evento`) na fila: na memória e no disco, e acorda o gravador. A janela
    enviada de novo (o mesmo `id` na fila) não entra duas vezes; a que o livro já tem, o gravador não grava de novo. O
    disco que falha tira a linha da memória e sobe: o POST diz que não gravou (nada some calado)."""
    if not cfg.get("GRIDCO_SQL_TOKEN"):
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN): nada foi gravado.")
    with _TRAVA_FILA:
        _carregar(cfg)
        if not any(p["linha"].get("id") == linha["id"] for p in _FILA["pendentes"]):
            _FILA["pendentes"].append({"linha": {c: linha.get(c) for c in CAB}, "admin": bool(admin)})
            try:
                _gravar_disco(cfg)
            except Exception:
                _FILA["pendentes"].pop()
                raise
    _acordar(_app())


def retomar(app) -> None:
    """No boot (`campo.instalar`): as pendentes do disco voltam e o gravador recomeça, sem esperar a 1ª página."""
    with _TRAVA_FILA:
        _carregar(app.config)
    _acordar(app)


def _acordar(app) -> None:
    """Põe o gravador de pé, se há pendentes e nenhum gravador rodando (um por vez: o que já roda pega as novas na volta
    seguinte do laço). Fora da trava: nos testes, o disparo roda o gravador na hora."""
    if app is None:
        return
    with _TRAVA_FILA:
        if _FILA["rodando"] or not _FILA["pendentes"]:
            return
        _FILA["rodando"] = True
    try:
        _disparar(lambda: _gravador(app), "gravador")
    except Exception:           # noqa: BLE001 — a thread não subiu: sem isto o gravador ficaria "rodando" para sempre
        log.exception("Anotações do responsável: o gravador não subiu")
        with _TRAVA_FILA:
            _FILA["rodando"] = False


def _conferir_da_fila(cfg, p: dict):
    """A conferência da pendente na hora de gravar: a criação não confere; a edição e a exclusão, pela `conferir_dono`,
    com quem pediu (o código do e-mail da linha) e se era o administrador (guardado na fila)."""
    l = p["linha"]
    if D._txt(l.get("evento")) == "criou":
        return None
    return conferir_dono(cfg, D._txt(l.get("anotacao_id")), D._id(l.get("responsavel_pessoa_id")),
                         D._txt(l.get("pessoa_hmac")), bool(p.get("admin")))


def _aviso(cfg, linha: dict, motivo: str, titulo: str) -> dict:
    """O aviso da recusada, para a Minha equipe do responsável da linha. O texto leva o título: vai cifrado ao disco."""
    texto = f'A anotação "{titulo}" não foi gravada: {motivo}.'
    eid = D._txt(linha.get("id"))
    cofre = _cofre_ou_nada(cfg)
    return {"id": eid, "responsavel_pid": D._id(linha.get("responsavel_pessoa_id")),
            "cifrado": cofre.cifrar(texto, f"campo/anotacoes/aviso/{eid}") if cofre else ""}


def avisos_de(cfg, pid) -> list[str]:
    """Os avisos das anotações recusadas na gravação da Minha equipe `pid`, uma vez (como o erro do salvar na sessão: a
    página mostra, com o ×, e o seguinte não traz de novo)."""
    with _TRAVA_FILA:
        _carregar(cfg)
        meus = [a for a in _FILA["avisos"] if a.get("responsavel_pid") == pid]
        if not meus:
            return []
        _FILA["avisos"] = [a for a in _FILA["avisos"] if a.get("responsavel_pid") != pid]
        try:
            _gravar_disco(cfg)
        except Exception:       # noqa: BLE001 — o aviso sai na tela mesmo assim; o disco o traria de novo no reinício
            log.warning("Anotações do responsável: a fila em disco não foi regravada", exc_info=True)
    cofre = _cofre_ou_nada(cfg)
    out = []
    for a in meus:
        try:
            out.append(cofre.decifrar(a["cifrado"], f"campo/anotacoes/aviso/{a['id']}"))
        except Exception:       # noqa: BLE001 — sem a chave, o aviso sai sem o título (nunca some calado)
            out.append("Uma anotação não foi gravada (a conferência recusou na hora de gravar).")
    return out


def _gravador(app) -> None:
    """O gravador por trás: enquanto há pendentes, grava TODAS num `acrescentar` só. Deu certo: as gravadas e as
    recusadas saem da fila e do disco, e cada recusada vira um aviso. Erro de banco (a leitura, a gravação, a trava do
    livro que só cresce, a contagem que não bateu): nada sai da fila, e ele tenta de novo depois de `ESPERAS_S`."""
    falhas, parou_certo = 0, False
    try:
        while True:
            with _TRAVA_FILA:
                lote = [dict(p) for p in _FILA["pendentes"]]
                if not lote:
                    _FILA["rodando"] = False
                    parou_certo = True
                    return
            cfg = app.config
            try:
                with app.app_context():
                    gravadas, recusadas = acrescentar(cfg, [(p["linha"], _conferir_da_fila(cfg, p)) for p in lote])
                    avisos = [_aviso(cfg, l, motivo, titulo) for l, motivo, titulo in recusadas]
            except Exception as e:  # noqa: BLE001 — o banco fora: a fila espera, nada se perde
                espera = ESPERAS_S[min(falhas, len(ESPERAS_S) - 1)]
                falhas += 1
                log.warning("Anotações do responsável: %d na fila não gravaram (%s); nova tentativa em %d s",
                            len(lote), type(e).__name__, espera, exc_info=True)
                _esperar(espera)
                continue
            falhas = 0
            for l, motivo, _t in recusadas:
                log.warning("Anotações do responsável: a linha %s (%s) foi recusada na gravação: %s",
                            l.get("id"), l.get("evento"), motivo)
            feitas = {D._txt(l.get("id")) for l in gravadas} | {D._txt(l.get("id")) for l, _m, _t in recusadas}
            with _TRAVA_FILA:
                _FILA["pendentes"] = [p for p in _FILA["pendentes"] if D._txt(p["linha"].get("id")) not in feitas]
                _FILA["avisos"].extend(avisos)
                try:
                    _gravar_disco(cfg)
                except Exception:   # noqa: BLE001 — já está no banco: o disco velho só regravaria o mesmo id, que não duplica
                    log.warning("Anotações do responsável: a fila em disco não foi regravada", exc_info=True)
    finally:
        if not parou_certo:
            with _TRAVA_FILA:
                _FILA["rodando"] = False
