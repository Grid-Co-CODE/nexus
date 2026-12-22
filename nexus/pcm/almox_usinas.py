"""PCM → Almoxarifado → Usinas e almoxarifados (12/11/2026): o PCM marca, por usina, "sem almoxarifado", "compartilha" (usa o
almoxarifado da usina X) ou "próprio", e o App de Campo segue a marcação (o livro e o contrato em `nexus/dados/almox_usinas.py`).

O PCM: "Algumas usinas não tem almoxarifado ou compartilham os almoxarifados [...] poderia ter uma aba desse tipo no Nexus
pra gente ter essa noção"; o Levi: "Passa para o cadastro do nexus".

A lista: as usinas do cadastro que têm o local no Fracttal (o de-para `Fracttal · Classificação 1`), com o cliente do cadastro,
os almoxarifados que o Fracttal liga a cada uma (pela mesma de-para do Almoxarifado, `almoxarifado.montar`) e a marcação de
hoje, a do livro. A App Setting `ALMOX_COMPARTILHADOS` do App o Nexus não lê: a tela diz, no "!", que o par antigo dela segue
valendo para a usina não marcada.

As regras da marcação (`conferir`), relidas sob a trava da gravação:
- "compartilha" pede a dona, que não é a própria usina, nem uma usina "compartilha" (sem cadeia: a dona de uma não usa o de
  outra), nem uma "sem almoxarifado"; e a usina que é dona de outra não passa a compartilhar nem a "sem almoxarifado";
- a dona é do MESMO CLIENTE: pelo cliente do cadastro das duas usinas (`cliente_id`, a dimensão) e, quando uma delas não o
  tem, pelo 1º nó do local no Fracttal ("Cliente - Usina - UF"); a decisão guarda qual foi (`cliente_por`) e a tela diz;
- desmarcar tira a linha (a usina volta ao que o Fracttal e a App Setting dizem).
Quem pode programar (`telas.pode_programar`: administrador e setor PCM) marca e desmarca; quem só olha vê a lista. O POST de
outro site é recusado (`_de_outro_site`, a regra da casa).
"""
import re
import unicodedata
from urllib.parse import urlencode

from flask import abort, current_app, redirect, render_template, request, session

from ..dados import almox_usinas as AU
from ..prefixo import na_raiz
from . import almox_filtro

TELA = "/t/pcm/pecas/usinas"
ROTULO = {"sem_almoxarifado": "Sem almoxarifado", "compartilha": "Compartilha", "proprio": "Próprio"}
TOM = {"sem_almoxarifado": "alerta", "compartilha": "info", "proprio": "ok"}
SEM_MARCACAO = "sem_marcacao"


def _txt(v) -> str:
    return "" if v is None else " ".join(str(v).split())


def _norm(v) -> str:
    t = unicodedata.normalize("NFKD", _txt(v)).encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


def cliente_do_local(local) -> str:
    """O 1º nó do local no Fracttal: "Cliente - Usina 2 - PI" é o "Cliente". O "(sem Classificação 1) " da frente (o
    agrupamento do Fracttal para o ativo sem classificação) não é do cliente."""
    return re.sub(r"^\([^)]*\)\s*", "", _txt(local)).split(" - ")[0].strip()


# ── a lista ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def usinas_com_fracttal(b) -> dict:
    """{usina_id: {"id", "nome", "cliente_id", "cliente", "local", "locais"}}: as usinas do cadastro (não excluídas) com o local
    no Fracttal pela de-para. O `local` (o nome que vai ao livro, e por onde o App acha a usina) é o MESMO que os Técnicos por
    usina mandam ao App (`tecnicos_usina._fracttal`, o de `nome_no_fracttal`): nunca o "(sem Classificação 1) …" quando a
    usina tem o nome de verdade (a revisão de 12/11/2026, C1: o 1º em ordem alfabética era ele em 4 usinas reais, e a marcação
    não valeria no App). `locais` são todos, na mesma ordem."""
    from ..dados import fatos as D
    from .tecnicos_usina import _fracttal
    fr = _fracttal(b)
    out = {}
    for uid, ls in fr.items():
        u = b.por_id.get(uid)
        if not u or _txt(u.get("excluido")).lower() == "sim" or not ls:
            continue
        cid = D._id(u.get("cliente_id"))
        out[uid] = {"id": uid, "nome": _txt(u.get("nome")) or ls[0], "cliente_id": cid,
                    "cliente": _txt(b.nome_cliente.get(cid)) if cid else "", "local": ls[0], "locais": list(ls)}
    return out


def lista_para_o_app(usinas: dict) -> list[dict]:
    """A lista das usinas por cliente que o App lê (`AU.ABA_LISTA`, 23/11/2026; o Levi: "O Nexus publica"), de onde ele tira a
    dona do "compartilha" que o técnico declara. O `grupo_cliente` segue a regra da dona (`mesmo_cliente`): o cliente do
    cadastro ("cliente:<id>"); sem ele, o cliente do cadastro das outras usinas do mesmo 1º nó do local no Fracttal, quando
    é um só; e, sem nenhum, o próprio nó ("local:<nó sem acento>"). A dona que o técnico escolhe o PCM ainda confere ao
    confirmar (`conferir`): a lista só ajuda a escolher."""
    por_no: dict[str, set] = {}
    for u in usinas.values():
        if u.get("cliente_id"):
            por_no.setdefault(_norm(cliente_do_local(u["local"])), set()).add(u["cliente_id"])
    out = []
    for u in usinas.values():
        no = _norm(cliente_do_local(u["local"]))
        cid = u.get("cliente_id") or (next(iter(por_no[no])) if len(por_no.get(no) or ()) == 1 else None)
        out.append({"usina_id": u["id"], "usina": u["local"], "cliente_id": u.get("cliente_id"),
                    "grupo_cliente": f"cliente:{cid}" if cid else f"local:{no}"})
    return AU.lista_norm(out)


def fora_da_lista(b, usinas: dict, marcadas: dict) -> list[dict]:
    """As usinas marcadas no livro que saíram da lista (a revisão, I2): excluídas do cadastro, sem o local no Fracttal no de-para
    ou fora do cadastro. Seguem no livro que o App lê, com o nome de antes, e contam na regra sem cadeia: a tela as mostra à
    parte, com o Desmarcar."""
    out = []
    for uid, m in sorted(marcadas.items()):
        if uid in usinas:
            continue
        u = b.por_id.get(uid)
        porque = ("fora do cadastro" if not u else "excluída do cadastro" if _txt(u.get("excluido")).lower() == "sim"
                  else "sem o local no Fracttal no de-para")
        out.append({"id": uid, "nome": _txt((u or {}).get("nome")) or m.get("usina") or f"usina {uid}", "porque": porque,
                    "situacao": m["situacao"], "rotulo": ROTULO.get(m["situacao"], m["situacao"]),
                    "tom": TOM.get(m["situacao"], "neutro"), "usina": _txt(m.get("usina")),
                    "dona": _txt(m.get("usina_dona")), "marcada_em": _quando(m.get("atualizado_em"))})
    return out


def almoxarifados_por_usina(b) -> tuple[dict, bool]:
    """({usina_id: [nomes dos almoxarifados]}, lido): o que o Fracttal liga a cada usina, pela mesma conta da tela do
    Almoxarifado (a de-para do local do almoxarifado). Sem o ciclo do App lido agora, ({}, False): a tela diz que não leu."""
    por, lido = almox_ids_por_usina(b)
    return {uid: sorted(set(a.values())) for uid, a in por.items()}, lido


def almox_ids_por_usina(b) -> tuple[dict, bool]:
    """({usina_id: {id do almoxarifado: nome}}, lido): a mesma ligação da `almoxarifados_por_usina`, com o ID de cada
    almoxarifado (21/12/2026: o Andamento do inventário cruza a contagem, que vem pelo ID, com a usina)."""
    from . import almoxarifado
    try:
        d = almoxarifado.montar().dados or {}
    except Exception:       # noqa: BLE001 — só enfeita a lista: sem ele, "não lido agora"
        return {}, False
    if d.get("estado") != "ok":
        return {}, False
    por: dict[int, dict] = {}
    vistos = set()
    for l in d.get("linhas", []):
        if l.get("usina_id"):
            por.setdefault(int(l["usina_id"]), {})[str(l["id_almox"])] = _txt(l.get("almox"))
            vistos.add(str(l["id_almox"]))
    por_nome: dict[str, list] = {}
    for uid, u in b.por_id.items():
        por_nome.setdefault(_norm(u.get("nome")), []).append(uid)
    for c in d.get("por_almoxarifado", []):
        donos = por_nome.get(_norm(c.get("usina"))) or []
        if str(c.get("id")) not in vistos and len(donos) == 1:      # o cartão sem saldo, pelo nome da usina (só o único)
            por.setdefault(donos[0], {})[str(c["id"])] = _txt(c.get("nome"))
    return por, True


def _quando(iso) -> str:
    from datetime import datetime, timedelta, timezone
    try:
        d = datetime.fromisoformat(_txt(iso).replace("Z", "+00:00"))
    except ValueError:
        return ""
    return d.astimezone(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y às %H:%M")


def mesmo_cliente(u: dict, dona: dict) -> tuple[bool, str]:
    """(é do mesmo cliente, por onde): pelo cliente do cadastro quando as duas o têm; senão, pelo 1º nó do local no Fracttal."""
    if u.get("cliente_id") and dona.get("cliente_id"):
        return u["cliente_id"] == dona["cliente_id"], AU.CLIENTE_POR[0]
    return _norm(cliente_do_local(u["local"])) == _norm(cliente_do_local(dona["local"])), AU.CLIENTE_POR[1]


def _opcoes_de_dona(u: dict, usinas: dict, marcadas: dict) -> list[dict]:
    """As usinas que podem ser a dona desta: do mesmo cliente, outra, nem "compartilha" nem "sem almoxarifado"."""
    out = []
    for d in usinas.values():
        if d["id"] == u["id"] or (marcadas.get(d["id"]) or {}).get("situacao") in (AU.COMPARTILHA, "sem_almoxarifado"):
            continue
        if mesmo_cliente(u, d)[0]:
            out.append({"id": d["id"], "nome": d["nome"]})
    return sorted(out, key=lambda x: _norm(x["nome"]))


def _nome_de(usinas: dict, marcadas: dict, nomes_cadastro: dict | None, uid) -> str:
    if uid in usinas:
        return usinas[uid]["nome"]
    return _txt((nomes_cadastro or {}).get(uid)) or _txt((marcadas.get(uid) or {}).get("usina")) or f"usina {uid}"


def montar(cfg, args, b=None) -> dict:
    """O que a tela mostra: as usinas (com o Fracttal e a marcação), as marcadas que saíram da lista, os filtros de cliente e
    de situação e o que falta ler. Sem nenhuma leitura boa do livro (`livro_lido` falso), nada de número nem de selo: a
    marcação de cada usina não se sabe (a revisão, M4)."""
    from ..campo import visao
    b = b or visao._Base()
    usinas = usinas_com_fracttal(b)
    almox, almox_lido = almoxarifados_por_usina(b)
    est = AU.ler(cfg)
    marcadas = est["marcadas"]
    nomes_cadastro = {uid: _txt(u.get("nome")) for uid, u in b.por_id.items()}
    f_sit = _txt(args.get("situacao"))
    f_sit = f_sit if f_sit in ROTULO or f_sit == SEM_MARCACAO else ""
    linhas = []
    for u in sorted(usinas.values(), key=lambda x: (_norm(x["cliente"] or cliente_do_local(x["local"])), _norm(x["nome"]))):
        m = marcadas.get(u["id"])
        sit = m["situacao"] if m else SEM_MARCACAO
        cliente = u["cliente"] or cliente_do_local(u["local"])
        dona_id = (m or {}).get("usina_dona_id")
        dona = usinas.get(dona_id) if dona_id else None
        donas_de = sorted(_nome_de(usinas, marcadas, nomes_cadastro, x) for x, l in marcadas.items()
                          if l.get("usina_dona_id") == u["id"])
        # o nome que está no livro é o do Fracttal de hoje? (a revisão, I1: o App acha a usina por ele)
        velho = bool(m) and (_txt(m.get("usina")) != u["local"]
                             or bool(dona and _txt(m.get("usina_dona")) != dona["local"]))
        linhas.append({**u, "cliente_txt": cliente, "situacao": sit, "rotulo": ROTULO.get(sit, "Sem marcação"),
                       "tom": TOM.get(sit, "neutro"),
                       "dona": dona["nome"] if dona else (_nome_de(usinas, marcadas, nomes_cadastro, dona_id) if dona_id else ""),
                       "dona_id": dona_id, "marcada_em": _quando((m or {}).get("atualizado_em")), "nome_velho": velho,
                       "almoxarifados": almox.get(u["id"], []), "dona_de": donas_de,
                       "opcoes_dona": _opcoes_de_dona(u, usinas, marcadas), "marcada_ov": _txt((m or {}).get("atualizado_em")),
                       "f_cliente": cliente, "f_usina": u["nome"],
                       "busca": _norm(" ".join((u["nome"], cliente, *almox.get(u["id"], []))))})
    # as linhas vêm todas (o filtro é da página, 22/12/2026); a aberta pelo endereço já chega com as de fora escondidas
    f_barra = almox_filtro.barra(args, linhas)
    for x in linhas:
        x["oculta"] = not almox_filtro.passa(x, f_barra) or (bool(f_sit) and x["situacao"] != f_sit)
    contas = {s: sum(1 for uid in usinas if (marcadas.get(uid) or {}).get("situacao") == s) for s in AU.SITUACOES}
    contas[SEM_MARCACAO] = sum(1 for uid in usinas if uid not in marcadas)
    # a lista das usinas que o App mostra no "compartilha" (23/11/2026) está velha? (o cadastro mudou desde a última marcação)
    lista_velha = bool(usinas) and est.get("lido_em") is not None and est.get("lista", []) != lista_para_o_app(usinas)
    return {"lista_velha": lista_velha, "linhas": linhas, "n_usinas": len(usinas), "f_barra": f_barra, "filtro": {"situacao": f_sit},
            "contas": contas, "almox_lido": almox_lido, "erro_livro": est["erro"],
            "livro_lido": est.get("lido_em") is not None, "fora": fora_da_lista(b, usinas, marcadas), "rotulo": ROTULO}


# ── a marcação ────────────────────────────────────────────────────────────────────────────────────────────────────────
def conferir(usinas: dict, marcadas: dict, uid: int, situacao: str, dona_id: int | None,
             nomes_cadastro: dict | None = None) -> tuple[dict | None, dict]:
    """(a usina, a dona) se a marcação vale; senão `AU.Recusada` com o porquê. `situacao` vazia = desmarcar, que vale também para
    a usina marcada que saiu da lista (a revisão, I2). Todas as linhas do livro contam na regra sem cadeia, as de fora da lista
    também."""
    u = usinas.get(uid)
    if not u:
        if not situacao and uid in marcadas:
            u = {"id": uid, "nome": _nome_de(usinas, marcadas, nomes_cadastro, uid)}
        else:
            raise AU.Recusada("Essa usina não está na lista (sem o local no Fracttal no cadastro): recarregue a página. Nada "
                              "foi gravado.")
    donas_desta = sorted(_nome_de(usinas, marcadas, nomes_cadastro, x) for x, l in marcadas.items()
                         if l.get("usina_dona_id") == uid)
    if not situacao:
        return u, {}
    if situacao not in AU.SITUACOES:
        raise AU.Recusada("Situação que não existe: recarregue a página. Nada foi gravado.")
    if situacao in (AU.COMPARTILHA, "sem_almoxarifado") and donas_desta:
        raise AU.Recusada(f"{u['nome']} é a dona do almoxarifado de {', '.join(donas_desta)}: ela não pode "
                          f"{'compartilhar o de outra' if situacao == AU.COMPARTILHA else 'ficar sem almoxarifado'}. Mude "
                          "aquelas antes. Nada foi gravado.")
    if situacao != AU.COMPARTILHA:
        if dona_id:
            raise AU.Recusada("A usina dona só vale em Compartilha: escolha Compartilha ou tire a dona. Nada foi gravado.")
        return u, {}
    if not dona_id:
        raise AU.Recusada("Compartilha pede a usina dona do almoxarifado. Nada foi gravado.")
    if dona_id == uid:
        raise AU.Recusada("A usina não compartilha o próprio almoxarifado: escolha outra usina, ou Próprio. Nada foi gravado.")
    dona = usinas.get(dona_id)
    if not dona:
        raise AU.Recusada("A usina dona não está na lista (sem o local no Fracttal no cadastro). Nada foi gravado.")
    sit_dona = (marcadas.get(dona_id) or {}).get("situacao")
    if sit_dona == AU.COMPARTILHA:
        raise AU.Recusada(f"{dona['nome']} já usa o almoxarifado de outra usina: sem cadeia, escolha a dona dela. Nada foi "
                          "gravado.")
    if sit_dona == "sem_almoxarifado":
        raise AU.Recusada(f"{dona['nome']} está marcada sem almoxarifado: não pode ser a dona. Nada foi gravado.")
    igual, por = mesmo_cliente(u, dona)
    if not igual:
        raise AU.Recusada(f"{dona['nome']} é de outro cliente (conferido pelo {por}): a dona tem de ser do mesmo cliente. "
                          "Nada foi gravado.")
    return u, {**dona, "cliente_por": por}


def marcar(cfg, usinas: dict, uid: int, situacao: str, dona_id: int | None, pessoa_hmac: str,
           nomes_cadastro: dict | None = None) -> str:
    """Grava a marcação (ou a desmarcação, `situacao` vazia) sob a trava, com as regras conferidas sobre o livro relido, e renova
    o nome do local de todas as linhas (`AU.trocar` com os `local` de agora). A mesma marcação não grava outra decisão (a
    revisão, M2): só renova os nomes, se mudaram, ou diz "Nada mudou". O texto para a tela; `AU.Recusada` com o porquê."""
    feito = {}

    def mudar(marcadas):
        u, dona = conferir(usinas, marcadas, uid, situacao, dona_id, nomes_cadastro)
        feito.update(u=u, dona=dona)
        atual = marcadas.get(uid)
        if not situacao:
            if not atual:
                raise AU.Recusada(f"{u['nome']} já está sem marcação. Nada foi gravado.")
            return None, uid, AU.decisao(uid, AU.DESMARCADA, pessoa_hmac=pessoa_hmac)
        if atual and atual["situacao"] == situacao and atual.get("usina_dona_id") == (dona.get("id") or None):
            feito["igual"] = True
            return atual, uid, None
        nova = AU.linha(uid, u["local"], situacao, dona.get("id"), dona.get("local", ""), pessoa_hmac)
        return nova, uid, AU.decisao(uid, situacao, dona.get("id"), dona.get("cliente_por", ""), pessoa_hmac)
    try:
        AU.trocar(cfg, mudar, nomes={x: v["local"] for x, v in usinas.items()}, lista=lista_para_o_app(usinas))
    except AU.Recusada as ex:
        if str(ex) == AU.NADA_MUDOU:
            raise AU.Recusada(f"Nada mudou: {feito['u']['nome']} já está marcada assim. Nada foi gravado.") from None
        raise
    u, dona = feito["u"], feito["dona"]
    if feito.get("igual"):
        return f"{u['nome']} já estava marcada assim: os nomes do Fracttal no livro foram atualizados."
    if not situacao:
        return f"{u['nome']} ficou sem marcação: o App segue o Fracttal e a App Setting para ela."
    if situacao == AU.COMPARTILHA:
        return (f"{u['nome']} marcada: usa o almoxarifado de {dona['nome']} (o mesmo cliente, conferido pelo "
                f"{dona['cliente_por']}).")
    return f"{u['nome']} marcada: {ROTULO[situacao].lower()}."


def _em_ordem(pedidos: list[tuple]) -> list[tuple]:
    """As que deixam de compartilhar primeiro e as que passam a compartilhar por último: quem troca a dona e as dependentes na
    mesma gravação não esbarra na regra sem cadeia por causa da ordem das linhas."""
    return sorted(pedidos, key=lambda p: p[1] == AU.COMPARTILHA)


def _tela_sem_dados(args, ex: Exception) -> dict:
    """O `montar` vazio de quando a tela não montou: nada de número nem de selo, a marcação parada e o erro no aviso."""
    return {"lista_velha": False, "linhas": [], "n_usinas": 0, "f_barra": almox_filtro.barra(args),
            "filtro": {"situacao": _txt(args.get("situacao"))}, "contas": {}, "almox_lido": False, "livro_lido": False, "fora": [],
            "rotulo": ROTULO, "erro_livro": f"A tela não montou ({type(ex).__name__}: {str(ex)[:300]})."}


def registrar(bp) -> None:
    from . import telas
    from .inventario import quem

    @bp.route("/pecas/usinas", endpoint="almox_usinas")
    def almox_usinas():
        """A aba Usinas e almoxarifados: a lista (todos que veem o Almoxarifado) e a marcação (quem pode programar)."""
        cfg = current_app.config
        aviso, pode = session.pop("pcm_almox_usinas_aviso", None), telas.pode_programar()
        try:
            return render_template("pcm/almox_usinas.html", d=montar(cfg, request.args), pode=pode, aviso=aviso)
        except Exception as ex:      # noqa: BLE001 — a tela diz o erro em vez do 500 (01/12/2026)
            # no ar a tela dava 500 em todo filtro e no PC abria: sem o erro na tela não havia como saber o que só o
            # servidor tinha. Abre sem número nem selo, como o livro que não se leu, com o tipo e a mensagem do erro
            current_app.logger.exception("Usinas e almoxarifados: a tela não montou")
            return render_template("pcm/almox_usinas.html", d=_tela_sem_dados(request.args, ex), pode=pode, aviso=aviso)

    @bp.route("/pecas/usinas/marcar", methods=["POST"], endpoint="almox_usinas_marcar")
    def almox_usinas_marcar():
        if telas._de_outro_site():
            abort(403)
        if not telas.pode_programar():
            abort(403)
        f = request.form
        uid = AU._int(f.get("usina"))
        _gravar(f, [(uid, _txt(f.get("situacao")), AU._int(f.get("dona")))])
        # a confirmação da declaração do técnico (23/11/2026) volta ao Inventário, com o aviso lá
        if f.get("voltar") == "inventario":
            session["pcm_inventario_aviso"] = session.pop("pcm_almox_usinas_aviso", None)
            return redirect(na_raiz("/t/pcm/pecas/inventario"), code=303)
        return _de_volta(f, uid)

    @bp.route("/pecas/usinas/marcar-varias", methods=["POST"], endpoint="almox_usinas_marcar_varias")
    def almox_usinas_marcar_varias():
        """O Salvar da tela (22/12/2026): grava todas as linhas que mudaram, uma marcação de cada vez, com as mesmas regras do
        `marcar`. A que não passa não segura as outras: o aviso diz as gravadas e o porquê de cada recusada."""
        if telas._de_outro_site():
            abort(403)
        if not telas.pode_programar():
            abort(403)
        f = request.form
        ids = [i for i in (AU._int(x) for x in _txt(f.get("usinas")).split(",")) if i]
        _gravar(f, [(i, _txt(f.get(f"situacao-{i}")), AU._int(f.get(f"dona-{i}"))) for i in dict.fromkeys(ids)])
        return _de_volta(f, ids[0] if len(ids) == 1 else None)

    def _gravar(f, pedidos: list[tuple]) -> None:
        """Grava os `pedidos` (usina, situação da tela, dona) e deixa o aviso na sessão."""
        from ..campo import visao
        cfg, feitas, recusas = current_app.config, [], []
        try:
            if not pedidos or not all(p[0] for p in pedidos):
                raise AU.Recusada("Diga a usina. Nada foi gravado.")
            pessoa = quem.do_pedido()
            hmac_ = quem.colunas(cfg, pessoa).get("pessoa_hmac", "")
            if pessoa.get("email") and not hmac_:
                # a pessoa com e-mail sem o código: sem a NEXUS_PESSOA_HMAC no servidor, a marcação iria sem quem marcou (a
                # revisão, M6; os Técnicos por usina recusam igual). A senha de administrador não tem e-mail e marca sem pessoa
                raise AU.Recusada("Este Nexus não tem a NEXUS_PESSOA_HMAC: a marcação iria sem quem marcou. Nada foi gravado.")
            b = visao._Base()
            usinas, nomes = usinas_com_fracttal(b), {x: _txt(u.get("nome")) for x, u in b.por_id.items()}
        except (AU.Recusada, ValueError) as ex:
            session["pcm_almox_usinas_aviso"] = {"texto": str(ex), "ok": False}
            return
        for uid, sit, dona in _em_ordem(pedidos):
            sit = "" if sit == SEM_MARCACAO else sit
            try:
                feitas.append(marcar(cfg, usinas, uid, sit, dona if sit == AU.COMPARTILHA else None, hmac_, nomes))
            except (AU.Recusada, ValueError) as ex:
                recusas.append(str(ex))
        if len(pedidos) == 1:
            texto = (feitas or recusas)[0]
        else:
            texto = " ".join(([f"{len(feitas)} de {len(pedidos)} usinas gravadas."] if feitas else []) + recusas)
        session["pcm_almox_usinas_aviso"] = {"texto": texto, "ok": not recusas}

    def _de_volta(f, uid):
        filtro = {"cliente": _txt(f.get("cliente")), "usina": _txt(f.get("filtro_usina")), "situacao": _txt(f.get("filtro_situacao"))}
        query = urlencode({k: v for k, v in filtro.items() if v})
        return redirect(na_raiz(TELA + (f"?{query}" if query else "") + (f"#u-{uid}" if uid else "")), code=303)

    @bp.route("/pecas/usinas/lista", methods=["POST"], endpoint="almox_usinas_lista")
    def almox_usinas_lista():
        """Publica a lista das usinas por cliente para o App (23/11/2026) quando o cadastro mudou desde a última marcação: a
        tela avisa e mostra o botão. Quem pode programar; outro site, 403. Não grava marcação nem decisão."""
        if telas._de_outro_site():
            abort(403)
        if not telas.pode_programar():
            abort(403)
        from ..campo import visao
        try:
            n = AU.publicar_lista(current_app.config, lista_para_o_app(usinas_com_fracttal(visao._Base())))
            texto, ok = f"Lista do App atualizada: {n} usinas, com o cliente de cada uma.", True
        except AU.Recusada as ex:
            texto, ok = ("A lista do App já estava em dia." if str(ex) == AU.NADA_MUDOU else str(ex)), str(ex) == AU.NADA_MUDOU
        session["pcm_almox_usinas_aviso"] = {"texto": texto, "ok": ok}
        return redirect(na_raiz(TELA), code=303)
