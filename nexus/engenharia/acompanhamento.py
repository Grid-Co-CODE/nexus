"""O acompanhamento dos ativos com sinal da Confiabilidade (Levi, 18/10/2026: "os membros de engenharia ou
administradores pegar aqueles ativos com sinal para acompanhar ou alguém da engenharia poder encaminhar para a pessoa
ver!"; "o que está sendo acompanhado sai de ativos com sinal e passam para em acompanhamento"). Desenho e decisões em
docs/superpowers/specs/2026-10-18-engenharia-acompanhamento-design.md.

O Nexus é a FONTE: livro `nexus_engenharia_acompanhamento`, registrado no catálogo antes da 1ª gravação (regra 10), com
duas abas gravadas sempre juntas (gravar sem uma a apagaria):
- `fato_acompanhamento_ativo`: 1 linha = 1 EVENTO sobre 1 acompanhamento de 1 ativo (`pegou`, `encaminhou`, `dados`,
  `comentario`, `encerrou`). Só acrescenta: nada se edita nem se apaga, e o estado de agora sai dos eventos, na ordem
  da gravação (o mesmo cuidado das Contestações: dois eventos no mesmo segundo ficam na ordem em que foram gravados).
- `dim_diagnostico`: o cadastro dos diagnósticos, como os motivos do PCM: excluir marca `excluido = sim` e o ID não
  volta. Antes da 1ª gravação vale o CADASTRO_INICIAL, que entra no banco junto com ela.

A API do banco tem LEITURA ABERTA (nexus/dados/CLAUDE.md, regra 8): quem fez (nome e e-mail), o nome de quem passou a
acompanhar e o texto do comentário vão só CIFRADOS (o Cofre, a chave do cadastro, como as Contestações); a pessoa liga
pelo código do e-mail (`pessoa_hmac`, `responsavel_hmac`). O ativo vai pelo código canônico e pelo `equipamento_id` da
dimensão de equipamento; a usina pelo `usina_id` que a Confiabilidade já liga ao cadastro (não liga = vazio).

Gravar troca o livro inteiro, relido do banco antes (leitura que falha não grava: gravaria por cima do que há), uma
gravação por vez neste processo (`_TRAVA`); `livros.publicar` confere a contagem depois. Duas máquinas gravando no mesmo
segundo ainda podem perder um evento: o mesmo risco aceito nos setores e nas Contestações.
"""
import collections
import json
import threading
import time
import unicodedata
import uuid
from datetime import date, datetime, timedelta, timezone

from flask import current_app

from ..cadastro import setor_ids as SID
from ..dados import livros
from ..dados.equipamento import canon, equipamento_id

LIVRO, NOME_LIVRO = "nexus_engenharia_acompanhamento", "Nexus · acompanhamento dos ativos da Engenharia"
ABA_DIAG, ABA_EVENTO = "dim_diagnostico", "fato_acompanhamento_ativo"
CAB_EVENTO = ("id", "registrado_em", "data_id", "acompanhamento_id", "evento", "codigo_ativo", "equipamento_id",
              "usina_id", "usina_ligada_por", "pessoa_hmac", "responsavel_hmac", "diagnostico_id",
              "data_id_inicio_analise", "data_id_fim_analise", "nivel_na_entrada", "falhas_30d_qtd", "falhas_7d_qtd",
              "dados_cifrados",
              # a OS de análise no Fracttal (29/10/2026: o Pegar e o Encaminhar criam a OS): no fim, como manda a regra das
              # colunas novas; o acompanhamento de antes fica sem ela (o quiz do Levi: "Ficam sem OS")
              "os_id", "os_folio",
              # o comentário que um evento editou ou apagou (30/10/2026: "tem que ter como apagar ou editar esse
              # comentário"): o livro só acrescenta, e o evento novo aponta o id do comentário
              "alvo_id")
CAB_DIAG = ("diagnostico_id", "nome", "descricao", "criado_em", "alterado_em", "excluido", "alterado_por_hmac")
EVENTOS = ("pegou", "encaminhou", "dados", "comentario", "encerrou", "comentario_editado", "comentario_apagado",
           "gerou_os")
COMECO = ("pegou", "encaminhou")          # os eventos que começam um acompanhamento (e trocam quem acompanha)
# a lista que o Levi começou no pedido ("comunicação, disjuntor"); o resto a Engenharia cadastra na tela
CADASTRO_INICIAL = (("Comunicação", ""), ("Disjuntor", ""))
TEXTO_MAX = 2000                          # o teto das atualizações das Contestações
# o setor de quem age, além do administrador, pelo setor_id (04/11/2026: pelo nome, renomear o setor tirava o poder dele)
SETOR = SID.ENGENHARIA
TTL_S = 60
# o piso das datas da análise: o começo das contas da Confiabilidade (o método do Power BI). Revisão final de 18/10/2026:
# "0202-10-15" (o ano com um dígito a menos, fácil de digitar no campo de data) virava um data_id de 7 dígitos, lido
# de volta como outra data, e o livro é para sempre
PISO = date(2025, 10, 20)
_BRT = timezone(timedelta(hours=-3))
_TRAVA = threading.Lock()
_CACHE: dict = {}


class Recusada(ValueError):
    """Nada foi gravado: o texto diz por quê, para a tela mostrar."""


def limpar() -> None:
    """Zera a cópia: quem acabou de gravar tem de se ver na próxima leitura."""
    _CACHE.clear()


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _txt(v) -> str:
    return "" if v is None else str(v).strip()


def _int(v) -> int | None:
    """A API pode devolver tudo como texto ("5", "5.0", "20261018"): o número sai igual."""
    if v is None or _txt(v) == "":
        return None
    try:
        return int(float(_txt(v).replace(",", ".")))
    except ValueError:
        return None


def _sim(v) -> bool:
    return _norm(v) in ("sim", "1", "true", "verdadeiro")


def _dia(v) -> date | None:
    """`data_id` (AAAAMMDD) -> date."""
    n = _int(v)
    if not n:
        return None
    try:
        return datetime.strptime(str(n), "%Y%m%d").date()
    except ValueError:
        return None


def _id_dia(d: date | None) -> int | None:
    return int(d.strftime("%Y%m%d")) if d else None


def _quando(v) -> datetime | None:
    try:
        return datetime.fromisoformat(_txt(v).replace("Z", "+00:00")).astimezone(_BRT)
    except ValueError:
        return None


def _cofre():
    chave = current_app.config.get("NEXUS_CHAVE_CADASTRO")
    if not chave:
        raise Recusada("Este Nexus não tem a chave do cadastro (NEXUS_CHAVE_CADASTRO): sem ela nada vai cifrado")
    from ..cadastro.cifra import Cofre
    return Cofre(chave)


def _cofre_ou_nada():
    try:
        return _cofre()
    except Recusada:
        return None


def _ctx(eid) -> str:
    return f"banco/engenharia_acompanhamento/{eid}/dados"


def _banco():
    from ..dados import conexao
    return conexao.banco()


def _ler_banco(base: str, sessao) -> dict:
    """As duas abas lidas agora (uma listagem e duas leituras). Livro que ainda não existe = vazio. Erro sobe."""
    a = livros.abas(base, sessao, LIVRO)
    return {"eventos": livros._linhas(base, sessao, a[ABA_EVENTO]) if ABA_EVENTO in a else [],
            "diagnosticos": livros._linhas(base, sessao, a[ABA_DIAG]) if ABA_DIAG in a else []}


PRAZO_S = 8


class _Curta:
    """A sessão do banco com prazo curto: a Mesa e a Confiabilidade leem o livro no caminho do clique, e com a API da T.I.
    pendurada (auditoria de 08/11/2026) cada visita esperava minutos e 8 visitas paravam as 8 threads do Nexus."""

    def __init__(self, sessao):
        self._s = sessao

    def get(self, *a, **k):
        k["timeout"] = min(float(k.get("timeout") or PRAZO_S), PRAZO_S)
        return self._s.get(*a, **k)


def ler(forcar: bool = False) -> dict:
    """{"eventos", "diagnosticos" (as linhas cruas), "lido_em", "erro"}, guardado por 1 minuto. Leitura que falha
    devolve a última boa com o erro; sem nenhuma, vazio com o erro (a tela diz que não leu, e não "nenhum"). A falha
    também fica guardada pelo minuto: sem isso cada visita refazia as chamadas penduradas."""
    g = _CACHE.get("livro")
    if g and not forcar and time.time() - g["lido_em"] < TTL_S:
        return g
    f = _CACHE.get("falha")
    if f and not forcar and time.time() - f["em"] < TTL_S:
        return dict(g, erro=f["erro"], velha=True) if g else {"eventos": [], "diagnosticos": [], "lido_em": None,
                                                              "erro": f["erro"]}
    try:
        base, sessao = _banco()
        d = _ler_banco(base, _Curta(sessao))
    except Exception as ex:      # noqa: BLE001 — banco fora, rede: a tela diz e não deixa gravar
        erro = f"{type(ex).__name__}: {str(ex)[:160]}"
        _CACHE["falha"] = {"em": time.time(), "erro": erro}
        if g:
            return dict(g, erro=erro, velha=True)
        return {"eventos": [], "diagnosticos": [], "lido_em": None, "erro": erro}
    _CACHE.pop("falha", None)
    g = dict(d, lido_em=time.time(), erro="")
    _CACHE["livro"] = g
    return g


def diagnosticos(linhas: list[dict]) -> list[dict]:
    """O cadastro, pelo id: [{"id", "nome", "descricao", "excluido"}]. Livro sem cadastro = o CADASTRO_INICIAL."""
    if not linhas:
        return [{"id": i, "nome": n, "descricao": d, "excluido": False} for i, (n, d) in enumerate(CADASTRO_INICIAL, 1)]
    out = [{"id": _int(l.get("diagnostico_id")), "nome": _txt(l.get("nome")), "descricao": _txt(l.get("descricao")),
            "excluido": _sim(l.get("excluido"))} for l in linhas]
    return sorted((d for d in out if d["id"]), key=lambda d: d["id"])


def _linhas_do_cadastro(linhas: list[dict]) -> list[dict]:
    """As linhas da aba do cadastro como vão ao banco: as que há, ou o cadastro inicial na 1ª gravação."""
    if linhas:
        return linhas
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [{"diagnostico_id": d["id"], "nome": d["nome"], "descricao": d["descricao"], "criado_em": agora,
             "alterado_em": agora, "excluido": None, "alterado_por_hmac": None} for d in diagnosticos([])]


def _abre(cofre, l: dict) -> dict:
    if not cofre or not l.get("dados_cifrados"):
        return {}
    try:
        return json.loads(cofre.decifrar(_txt(l.get("dados_cifrados")), _ctx(_txt(l.get("id")))))
    except Exception:           # noqa: BLE001 — cifra de outra chave ou adulterada: sai sem nome nem texto
        return {}


def estado(eventos: list[dict], hoje: dict | None = None) -> dict[str, dict]:
    """{acompanhamento_id: acompanhamento} a partir dos eventos, na ordem da gravação. Evento sem o começo dele no livro
    (um `dados` cujo `pegou` não está) fica fora: não há de quem nem de que ativo ele é.
    `hoje` = o `codigoHoje` da Confiabilidade ({código antigo: o de hoje}): o ativo pego antes de o PCM trocar o código dele
    continua sendo o mesmo (25/12/2026). Sem isso ele voltava a Ativos com sinal, sem dono, e quem o pegasse criaria outra OS."""
    cofre = _cofre_ou_nada()
    ordem = {id(e): i for i, e in enumerate(eventos)}
    linhas = sorted(eventos, key=lambda e: (_quando(e.get("registrado_em")) or datetime.min.replace(tzinfo=_BRT),
                                            ordem[id(e)]))
    out: dict[str, dict] = {}
    for l in linhas:
        aid, ev = _txt(l.get("acompanhamento_id")), _txt(l.get("evento"))
        if not aid or ev not in EVENTOS:
            continue
        a = out.get(aid)
        if a is None and ev not in COMECO:
            continue
        dados, q = _abre(cofre, l), _quando(l.get("registrado_em"))
        quem = dados.get("quem") or {}
        if a is None:
            a = out[aid] = {
                "id": aid, "cod": (hoje or {}).get(canon(l.get("codigo_ativo")), _txt(l.get("codigo_ativo"))),
                "equipamento_id": _int(l.get("equipamento_id")),
                "usina_id": _int(l.get("usina_id")), "usina_ligada_por": _txt(l.get("usina_ligada_por")),
                "responsavel": {"hmac": "", "nome": ""}, "encaminhado_por": "", "desde": q, "com_desde": q,
                "respondeu": False,
                "inicio": None,
                "fim": None, "diagnostico_id": None, "comentarios": [], "aberto": True, "encerrado_em": None,
                "nivel_entrada": _txt(l.get("nivel_na_entrada")), "falhas30_entrada": _int(l.get("falhas_30d_qtd")),
                "falhas7_entrada": _int(l.get("falhas_7d_qtd")), "os_id": None, "os_folio": ""}
        if _int(l.get("os_id")):
            # a OS de análise do Fracttal: a do evento que a criou (o Pegar ou o Encaminhar do ativo livre)
            a["os_id"], a["os_folio"] = _int(l.get("os_id")), _txt(l.get("os_folio")).split(".")[0]
        if ev in COMECO:
            resp = _txt(l.get("responsavel_hmac"))
            a["responsavel"] = {"hmac": resp, "nome": dados.get("responsavel") or ""}
            # desde quando ESTA pessoa acompanha (o "Com <pessoa> desde"); o `desde` é o começo do acompanhamento
            a["com_desde"] = q
            # quem pega já está mexendo; quem recebe de outra pessoa ainda não (a caixa "Encaminhados para você" da
            # Mesa do engenheiro, até a pessoa mexer no ativo: Levi, 18/10/2026)
            a["respondeu"] = _txt(l.get("pessoa_hmac")) == resp
            # encaminhar para si mesmo é assumir: não há "encaminhado por" você mesmo
            a["encaminhado_por"] = (quem.get("nome") or "") if ev == "encaminhou" and _txt(l.get("pessoa_hmac")) != resp else ""
        elif _txt(l.get("pessoa_hmac")) == a["responsavel"]["hmac"]:
            a["respondeu"] = True
        if _dia(l.get("data_id_inicio_analise")):
            a["inicio"] = _dia(l.get("data_id_inicio_analise"))
        if _txt(l.get("diagnostico_id")):
            # 0 = o "A definir" da tela: limpa o diagnóstico (o Levi, 18/10/2026); vazio = o evento não mexeu nele
            a["diagnostico_id"] = _int(l.get("diagnostico_id")) or None
        if ev == "comentario":
            a["comentarios"].insert(0, {"id": _txt(l.get("id")), "quando": q,
                                        "quando_txt": q.strftime("%d/%m/%Y às %H:%M") if q else "—",
                                        "nome": quem.get("nome") or quem.get("email") or "",
                                        "texto": dados.get("texto") or "", "hmac": _txt(l.get("pessoa_hmac")),
                                        "linha_nota": dados.get("linha_nota") or "", "editado": False})
        elif ev in ("comentario_editado", "comentario_apagado"):
            alvo = next((c for c in a["comentarios"] if c["id"] == _txt(l.get("alvo_id"))), None)
            if alvo and ev == "comentario_apagado":
                a["comentarios"].remove(alvo)
            elif alvo:
                alvo.update(texto=dados.get("texto") or alvo["texto"], editado=True,
                            linha_nota=dados.get("linha_nota") or alvo["linha_nota"])
        elif ev == "encerrou":
            a["fim"], a["aberto"], a["encerrado_em"] = _dia(l.get("data_id_fim_analise")), False, q
    return out


def aberto_de(acomps: dict[str, dict], cod, hoje: dict | None = None) -> dict | None:
    """O acompanhamento aberto do ativo (pelo código canônico), ou None. `hoje` = o mesmo do `estado`."""
    c = canon((hoje or {}).get(canon(cod), cod))
    return next((a for a in acomps.values() if a["aberto"] and canon(a["cod"]) == c), None)


def codigo(usuario) -> str | None:
    """O código da pessoa do login (o mesmo do App e dos setores), ou None sem e-mail ou sem a NEXUS_PESSOA_HMAC."""
    from ..cadastro.ligacao_campo import codigo_da_pessoa
    email = str((usuario or {}).get("email") or "").strip().lower()
    return codigo_da_pessoa(current_app.config.get("NEXUS_PESSOA_HMAC"), email) if email else None


def pode_agir(setor: dict | None, admin: bool) -> bool:
    """Pega, encaminha, salva, comenta e mexe no cadastro: o administrador e quem é do setor Engenharia."""
    return bool(admin) or (setor or {}).get("id") == SETOR


def _quem(usuario, pode: bool, o_que: str, dono: str = "da Engenharia") -> dict:
    # `dono`: o setor que age, no texto da recusa (as ETMs são da Performance desde 24/11/2026)
    if not pode:
        raise Recusada(f"Só quem é {dono} ou administrador {o_que}")
    email = str((usuario or {}).get("email") or "").strip().lower()
    if not email:
        raise Recusada("Entre com o seu login (Microsoft ou Fracttal) para acompanhar: a senha de administrador não "
                       "diz quem é a pessoa")
    cod = codigo(usuario)
    if not cod:
        raise Recusada("Este Nexus não tem a chave do código da pessoa (NEXUS_PESSOA_HMAC)")
    if not current_app.config.get("GRIDCO_SQL_TOKEN"):
        raise Recusada("Este Nexus não tem a chave de gravação do banco (GRIDCO_SQL_TOKEN)")
    return {"email": email, "nome": " ".join(str((usuario or {}).get("nome") or "").split()) or email, "hmac": cod}


def _evento(cofre, evento: str, quem: dict, aid: str, ativo: dict, *, responsavel: dict | None = None,
            inicio: date | None = None, fim: date | None = None, diagnostico_id: int | None = None,
            texto: str = "", entrada: dict | None = None, os: dict | None = None, alvo_id: str | None = None,
            linha_nota: str = "") -> dict:
    """Uma linha do fato. `ativo` = {"cod", "usina_id", "usina_ligada_por"}; `entrada` = a foto do sinal, só no evento
    que começa o acompanhamento ({"nivel", "nFalha", "n7"}); `os` = a OS de análise que o Fracttal acabou de criar
    ({"id", "folio"})."""
    eid = uuid.uuid4().hex[:12]
    agora = datetime.now(timezone.utc)
    dados = {"quem": {"nome": quem["nome"], "email": quem["email"]}}
    if responsavel:
        dados["responsavel"] = responsavel["nome"]
    if texto:
        dados["texto"] = texto
    if linha_nota:
        dados["linha_nota"] = linha_nota       # a linha que foi para a nota da OS: editar e apagar a acham por ela
    cod = canon(ativo.get("cod"))
    entrada = entrada or {}
    return {"id": eid, "registrado_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "data_id": int(agora.astimezone(_BRT).strftime("%Y%m%d")), "acompanhamento_id": aid, "evento": evento,
            "codigo_ativo": cod, "equipamento_id": equipamento_id(cod), "usina_id": _int(ativo.get("usina_id")),
            "usina_ligada_por": _txt(ativo.get("usina_ligada_por")) or None, "pessoa_hmac": quem["hmac"],
            "responsavel_hmac": responsavel["hmac"] if responsavel else None, "diagnostico_id": diagnostico_id,
            "data_id_inicio_analise": _id_dia(inicio), "data_id_fim_analise": _id_dia(fim),
            "nivel_na_entrada": _txt(entrada.get("nivel")) or None, "falhas_30d_qtd": _int(entrada.get("nFalha")),
            "falhas_7d_qtd": _int(entrada.get("n7")),
            "dados_cifrados": cofre.cifrar(json.dumps(dados, ensure_ascii=False), _ctx(eid)),
            "os_id": _int((os or {}).get("id")), "os_folio": _txt((os or {}).get("folio")) or None,
            "alvo_id": alvo_id}


def _reler() -> dict:
    """O livro relido do banco agora, sem a cópia: gravar sobre uma leitura velha apagaria o que outra pessoa gravou.
    O cadastro vazio só vale no livro que ainda não existe (a 1ª gravação leva o CADASTRO_INICIAL). Com o livro no
    banco, a aba que não veio é leitura incompleta: o inicial tem as mesmas 2 linhas, passava pela contagem da trava e
    desfazia o diagnóstico já mexido (auditoria da trava, 18/10/2026)."""
    base, sessao = _banco()
    lido = _ler_banco(base, sessao)
    if not lido["diagnosticos"] and livros.existe(LIVRO, base=base, token=current_app.config["GRIDCO_SQL_TOKEN"],
                                                  sessao=sessao):
        raise livros.GravacaoRecusada(f"{LIVRO}: o cadastro dos diagnósticos não veio na leitura do banco; não gravo "
                                      "por cima (tente de novo em instantes)")
    return lido


def _publicar(eventos: list[dict], diags: list[dict]) -> None:
    base, sessao = _banco()
    dg = _linhas_do_cadastro(diags)
    livros.publicar(LIVRO, NOME_LIVRO, {ABA_DIAG: (list(CAB_DIAG), [[d.get(c) for c in CAB_DIAG] for d in dg]),
                                        ABA_EVENTO: (list(CAB_EVENTO), [[e.get(c) for c in CAB_EVENTO] for e in eventos])},
                    base=base, token=current_app.config["GRIDCO_SQL_TOKEN"], sessao=sessao)
    limpar()


def pegar(ativo: dict, usuario, pode: bool, os: dict | None = None, hoje: dict | None = None) -> dict:
    """A pessoa do login começa a acompanhar o ativo, com o início da análise em hoje. `ativo` = o item de sinais da
    Confiabilidade no formato {"cod", "usina_id", "usina_ligada_por", "nivel", "nFalha", "n7"}; `os` = a OS de análise
    que a ponte acabou de criar no Fracttal ({"id", "folio"}; sem ela, o acompanhamento só no Nexus)."""
    quem = _quem(usuario, pode, "pega um ativo para acompanhar")
    cofre = _cofre()
    if not canon(ativo.get("cod")):
        raise Recusada("Ativo sem código")
    with _TRAVA:
        lido = _reler()
        ab = aberto_de(estado(lido["eventos"], hoje), ativo.get("cod"), hoje)
        if ab:
            raise Recusada(f"Este ativo já está com {ab['responsavel']['nome'] or 'outra pessoa'}")
        nova = _evento(cofre, "pegou", quem, uuid.uuid4().hex[:12], ativo, responsavel=quem,
                       inicio=datetime.now(_BRT).date(), entrada=ativo, os=os)
        _publicar(lido["eventos"] + [nova], lido["diagnosticos"])
    return nova


def _ativo_de(a: dict) -> dict:
    return {"cod": a["cod"], "usina_id": a["usina_id"], "usina_ligada_por": a.get("usina_ligada_por")}


def _do_livro(lido: dict, acompanhamento_id) -> dict:
    """O acompanhamento aberto, ou a recusa: não achado, ou encerrado (encerrado fica só para ler)."""
    a = estado(lido["eventos"]).get(_txt(acompanhamento_id))
    if not a:
        raise Recusada("Não achei este acompanhamento: recarregue a página")
    if not a["aberto"]:
        raise Recusada("Este acompanhamento já foi encerrado: fica só para ler")
    return a


def encaminhar(ativo: dict, para_hmac: str, usuario, pode: bool, pessoas: list[dict], os: dict | None = None,
               hoje: dict | None = None) -> dict:
    """Passa o ativo para uma pessoa da Engenharia (`pessoas`, de `pessoas_da_engenharia`). Ativo livre: começa o
    acompanhamento com quem recebeu, o início em hoje (e `os`, a OS de análise criada no nome dela). Ativo acompanhado:
    troca quem acompanha (para si mesmo = assumir); a OS dele, se tem, a ponte já passou para quem recebe."""
    quem = _quem(usuario, pode, "encaminha um ativo")
    para = next((p for p in pessoas or [] if p.get("hmac") and p["hmac"] == _txt(para_hmac)), None)
    if not para:
        raise Recusada("Escolha uma pessoa da Engenharia para encaminhar")
    cofre = _cofre()
    if not canon(ativo.get("cod")):
        raise Recusada("Ativo sem código")
    resp = {"hmac": para["hmac"], "nome": para.get("nome") or ""}
    with _TRAVA:
        lido = _reler()
        ab = aberto_de(estado(lido["eventos"], hoje), ativo.get("cod"), hoje)
        if ab and ab["responsavel"]["hmac"] == resp["hmac"]:
            raise Recusada(f"Este ativo já está com {ab['responsavel']['nome'] or resp['nome']}")
        if ab and os:
            # a OS nova foi criada para o ativo LIVRE e ele ganhou dono no meio (revisão de 29/10/2026): passar o
            # acompanhamento da outra pessoa perderia a OS nova e diria o contrário
            raise Recusada(f"Este ativo ganhou dono ({ab['responsavel']['nome'] or 'outra pessoa'}) enquanto a OS era "
                           "criada: recarregue a página")
        if ab:
            nova = _evento(cofre, "encaminhou", quem, ab["id"], _ativo_de(ab), responsavel=resp)
        else:
            nova = _evento(cofre, "encaminhou", quem, uuid.uuid4().hex[:12], ativo, responsavel=resp,
                           inicio=datetime.now(_BRT).date(), entrada=ativo, os=os)
        _publicar(lido["eventos"] + [nova], lido["diagnosticos"])
    return nova


def _data(v, campo: str) -> date | None:
    """A data do <input type="date"> (AAAA-MM-DD); vazio = None; o resto é recusado."""
    t = _txt(v)
    if not t:
        return None
    try:
        d = datetime.strptime(t, "%Y-%m-%d").date()
    except ValueError:
        raise Recusada(f"Data inválida no {campo}: escolha no calendário do campo") from None
    if d < PISO:
        raise Recusada(f"Data inválida no {campo}: antes de {PISO:%d/%m/%Y}, o começo das contas da Confiabilidade")
    return d


def _datas_do_salvar(inicio: str, fim: str, diagnostico_id: str, hoje: date) -> tuple:
    """(início, fim, diagnóstico) do formulário, com as regras do salvar: o encerrar com a OS no Fracttal confere as
    mesmas antes de ir lá (concluir a OS não volta)."""
    ini = _data(inicio, "início da análise")
    if not ini:
        raise Recusada("Escolha o início da análise")
    f = _data(fim, "fim da análise")
    diag = _int(diagnostico_id)          # None (vazio) = manter; 0 = o "A definir" (limpa); n = o diagnóstico
    if ini > hoje:
        raise Recusada("O início da análise não pode ser depois de hoje")
    if f and f > hoje:
        raise Recusada("O fim da análise não pode ser depois de hoje")
    if f and f < ini:
        raise Recusada("O fim da análise não pode ser antes do início")
    if f and not diag:
        raise Recusada("Para encerrar, escolha o diagnóstico")
    return ini, f, diag


def conferir_encerrar(acompanhamento_id: str, inicio: str, fim: str, diagnostico_id: str, usuario, pode: bool,
                      hoje: date | None = None) -> dict:
    """O encerrar de um acompanhamento com OS, conferido ANTES do Fracttal (a OS concluída não volta), pelas mesmas
    regras do salvar e sem gravar nada. → {"inicio", "fim", "diagnostico" (o nome, que responde a subtarefa), "acomp"}."""
    _quem(usuario, pode, "muda um acompanhamento")
    ini, f, diag = _datas_do_salvar(inicio, fim, diagnostico_id, hoje or datetime.now(_BRT).date())
    lido = ler(forcar=True)
    if not lido.get("lido_em"):
        raise Recusada("Não consegui ler os acompanhamentos agora: nada foi encerrado; tente de novo em instantes")
    a = _do_livro(lido, acompanhamento_id)
    d = next((x for x in diagnosticos(lido["diagnosticos"]) if x["id"] == (diag or a["diagnostico_id"])
              and not x["excluido"]), None)
    if not d:
        raise Recusada("Este diagnóstico não existe no cadastro (ou foi excluído): escolha outro")
    return {"inicio": ini, "fim": f, "diagnostico": d["nome"], "acomp": a}


def salvar(acompanhamento_id: str, inicio: str, fim: str, diagnostico_id: str, usuario, pode: bool,
           hoje: date | None = None) -> dict:
    """Muda o início e o diagnóstico (evento `dados`) ou, com o fim, encerra (evento `encerrou`, que exige o
    diagnóstico: o fim da análise é o dia em que ela terminou, decisão do Levi de 18/10/2026)."""
    quem = _quem(usuario, pode, "muda um acompanhamento")
    ini, f, diag = _datas_do_salvar(inicio, fim, diagnostico_id, hoje or datetime.now(_BRT).date())
    cofre = _cofre()
    with _TRAVA:
        lido = _reler()
        a = _do_livro(lido, acompanhamento_id)
        limpa = diag == 0
        novo = None if limpa else (diag or a["diagnostico_id"])
        if diag and diag != a["diagnostico_id"] and not any(
                d["id"] == diag and not d["excluido"] for d in diagnosticos(lido["diagnosticos"])):
            raise Recusada("Este diagnóstico não existe no cadastro (ou foi excluído): escolha outro")
        if not f and ini == a["inicio"] and novo == a["diagnostico_id"]:
            raise Recusada("Nada mudou")
        nova = _evento(cofre, "encerrou" if f else "dados", quem, a["id"], _ativo_de(a), inicio=ini, fim=f,
                       diagnostico_id=0 if limpa else novo)
        _publicar(lido["eventos"] + [nova], lido["diagnosticos"])
    return nova


def texto_do_comentario(texto) -> str:
    texto = "\n".join(" ".join(l.split()) for l in str(texto or "").strip().splitlines()).strip()
    if not texto:
        raise Recusada("Escreva o comentário antes de salvar")
    if len(texto) > TEXTO_MAX:
        raise Recusada(f"O comentário passou de {TEXTO_MAX} caracteres")
    return texto


def comentar(acompanhamento_id: str, texto: str, usuario, pode: bool, linha_nota: str = "") -> dict:
    """Um comentário, com a data e a hora de agora e quem escreveu. Qualquer um da Engenharia escreve (o Levi não quis
    "só quem acompanha escreve", 18/10/2026); desde 30/10/2026 quem escreveu (ou o administrador) edita e apaga, por
    eventos novos (`editar_comentario`, `apagar_comentario`). `linha_nota` = a linha que foi para a nota da OS."""
    quem = _quem(usuario, pode, "comenta um acompanhamento")
    texto = texto_do_comentario(texto)
    cofre = _cofre()
    with _TRAVA:
        lido = _reler()
        a = _do_livro(lido, acompanhamento_id)
        nova = _evento(cofre, "comentario", quem, a["id"], _ativo_de(a), texto=texto, linha_nota=linha_nota)
        _publicar(lido["eventos"] + [nova], lido["diagnosticos"])
    return nova


def comentario_para_mudar(acompanhamento_id: str, comentario_id: str, usuario, pode: bool, admin: bool = False,
                          lido: dict | None = None) -> dict:
    """O comentário que vai ser editado ou apagado, conferido ANTES de mexer na nota da OS: o acompanhamento aberto, o
    comentário existe e é de quem pede (ou quem pede é administrador). → o comentário do `estado`."""
    quem = _quem(usuario, pode, "muda um comentário")
    lido = lido or ler(forcar=True)
    a = _do_livro(lido, acompanhamento_id)
    c = next((c for c in a["comentarios"] if c["id"] == _txt(comentario_id)), None)
    if not c:
        raise Recusada("Não achei este comentário (foi apagado?): recarregue a página")
    if c["hmac"] != quem["hmac"] and not admin:
        raise Recusada("Só quem escreveu o comentário (ou o administrador) edita ou apaga")
    return c


def _mudar_comentario(evento: str, acompanhamento_id, comentario_id, usuario, pode, admin, texto="",
                      linha_nota="") -> dict:
    quem = _quem(usuario, pode, "muda um comentário")
    cofre = _cofre()
    with _TRAVA:
        lido = _reler()
        comentario_para_mudar(acompanhamento_id, comentario_id, usuario, pode, admin, lido=lido)
        a = _do_livro(lido, acompanhamento_id)
        nova = _evento(cofre, evento, quem, a["id"], _ativo_de(a), texto=texto, alvo_id=_txt(comentario_id),
                       linha_nota=linha_nota)
        _publicar(lido["eventos"] + [nova], lido["diagnosticos"])
    return nova


def editar_comentario(acompanhamento_id: str, comentario_id: str, texto: str, usuario, pode: bool,
                      admin: bool = False, linha_nota: str = "") -> dict:
    return _mudar_comentario("comentario_editado", acompanhamento_id, comentario_id, usuario, pode, admin,
                             texto=texto_do_comentario(texto), linha_nota=linha_nota)


def apagar_comentario(acompanhamento_id: str, comentario_id: str, usuario, pode: bool, admin: bool = False) -> dict:
    return _mudar_comentario("comentario_apagado", acompanhamento_id, comentario_id, usuario, pode, admin)


def gerar_os(acompanhamento_id: str, os: dict, usuario, pode: bool) -> dict:
    """O acompanhamento aberto antes da OS de análise (os de antes de 29/10/2026) ganha a OS que a ponte acabou de
    criar no nome de quem acompanha (Levi, 30/10/2026: "Para as que foram acompanhadas e não tem OS quando a pessoa for
    comentar deve aparecer 'gerar OS'")."""
    quem = _quem(usuario, pode, "gera a OS de um acompanhamento")
    cofre = _cofre()
    with _TRAVA:
        lido = _reler()
        a = _do_livro(lido, acompanhamento_id)
        if a.get("os_id"):
            raise Recusada(f"Este acompanhamento já tem a OS {a['os_folio']}: recarregue a página")
        nova = _evento(cofre, "gerou_os", quem, a["id"], _ativo_de(a), os=os)
        _publicar(lido["eventos"] + [nova], lido["diagnosticos"])
    return nova


# ── o cadastro dos diagnósticos (como o Cadastro de motivos do PCM) ───────────────────────────────────────────────────
NOME_MIN, NOME_MAX, DESCRICAO_MAX = 2, 60, 300
SEM_NOME = "(sem nome no Fracttal)"


def _nome_diag(nome) -> str:
    n = " ".join(str(nome or "").split())
    if not NOME_MIN <= len(n) <= NOME_MAX:
        raise Recusada(f"O nome do diagnóstico tem de ter de {NOME_MIN} a {NOME_MAX} caracteres")
    if "@" in n:              # vai em claro, e a API do banco tem leitura aberta (como o nome do setor)
        raise Recusada("O nome do diagnóstico não pode ter e-mail: o banco tem leitura aberta")
    return n


def _descricao(descricao) -> str:
    d = " ".join(str(descricao or "").split())
    if len(d) > DESCRICAO_MAX:
        raise Recusada(f"A descrição passou de {DESCRICAO_MAX} caracteres")
    if "@" in d:
        raise Recusada("A descrição do diagnóstico não pode ter e-mail: o banco tem leitura aberta")
    return d


def _repetido(linhas: list[dict], nome: str, fora=None) -> None:
    if any(_norm(l.get("nome")) == _norm(nome) and not _sim(l.get("excluido")) and _int(l.get("diagnostico_id")) != fora
           for l in linhas):
        raise Recusada(f"O diagnóstico {nome} já existe")


def _linha_do_cadastro(linhas: list[dict], diagnostico_id) -> dict:
    l = next((l for l in linhas if _int(l.get("diagnostico_id")) == _int(diagnostico_id)), None)
    if not l:
        raise Recusada("Não achei este diagnóstico: recarregue a página")
    if _sim(l.get("excluido")):
        raise Recusada("Este diagnóstico foi excluído")
    return l


def _gravar_cadastro(mudar, usuario, pode: bool) -> dict:
    """Relê o livro, muda a aba do cadastro e grava as duas abas (os eventos como estavam)."""
    quem = _quem(usuario, pode, "mexe no cadastro dos diagnósticos")
    with _TRAVA:
        lido = _reler()
        linhas = [dict(l) for l in _linhas_do_cadastro(lido["diagnosticos"])]
        agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        alvo = mudar(linhas)
        alvo.update(alterado_em=agora, alterado_por_hmac=quem["hmac"])
        alvo.setdefault("criado_em", agora)
        _publicar(lido["eventos"], linhas)
    return alvo


def criar_diagnostico(nome: str, descricao: str, usuario, pode: bool) -> dict:
    n, d = _nome_diag(nome), _descricao(descricao)

    def mudar(linhas):
        _repetido(linhas, n)
        # o ID é o maior + 1, contando os excluídos: um ID nunca volta (os acompanhamentos antigos apontam para ele)
        nova = {"diagnostico_id": max((_int(l.get("diagnostico_id")) or 0 for l in linhas), default=0) + 1,
                "nome": n, "descricao": d or None, "excluido": None}
        linhas.append(nova)
        return nova
    return _gravar_cadastro(mudar, usuario, pode)


def mudar_diagnostico(diagnostico_id: int, nome: str, descricao: str, usuario, pode: bool) -> dict:
    n, d = _nome_diag(nome), _descricao(descricao)

    def mudar(linhas):
        l = _linha_do_cadastro(linhas, diagnostico_id)
        _repetido(linhas, n, fora=_int(diagnostico_id))
        l.update(nome=n, descricao=d or None)
        return l
    return _gravar_cadastro(mudar, usuario, pode)


def excluir_diagnostico(diagnostico_id: int, usuario, pode: bool) -> dict:
    def mudar(linhas):
        l = _linha_do_cadastro(linhas, diagnostico_id)
        l["excluido"] = "sim"
        return l
    return _gravar_cadastro(mudar, usuario, pode)


def pessoas_da_engenharia() -> list[dict]:
    """[{"hmac", "nome", "fid"}]: quem é do setor Engenharia hoje (a última decisão de cada pessoa do Fracttal, livro
    `nexus_setores`), com o código do e-mail; o nome vem do pessoal do Fracttal (guardado 1 h, só na memória e na tela).
    O `fid` (o id do Fracttal) liga a pessoa às OS dela na Mesa (29/10/2026). Os nomes primeiro, em ordem; quem está sem
    nome no Fracttal, no fim."""
    from ..cadastro import fracttal_pessoal as FP
    from ..cadastro import setores as S
    st = S.ler(*_banco())
    sid = next((s["setor_id"] for s in S.ativos(st.get("setores") or []) if s["setor_id"] == SETOR), None)
    if sid is None:
        return []
    ultima = {}
    for d in sorted(st.get("decisoes") or [], key=lambda x: str(x.get("decidida_em") or "")):
        ultima[str(d.get("fracttal_id"))] = d
    nomes = {str(p.get("id")): p.get("nome") for p in (FP.ler_pessoal().get("pessoas") or [])}
    out = [{"hmac": d["pessoa_hmac"], "nome": nomes.get(fid) or SEM_NOME, "fid": fid} for fid, d in ultima.items()
           if d.get("setor_id") == sid and d.get("pessoa_hmac")]
    return sorted(out, key=lambda p: (p["nome"] == SEM_NOME, _norm(p["nome"])))


# ── a separação das abas da Confiabilidade ───────────────────────────────────────────────────────────────────────────
NIVEL_ORDEM = {"critico": 0, "atencao": 1, "monitorar": 2}


def _depois_do_fim(fim: date) -> datetime:
    """00:00 de Brasília do dia seguinte ao fim: o dia do fim conta como analisado."""
    return datetime.combine(fim + timedelta(days=1), datetime.min.time(), tzinfo=_BRT)


def separar(sinais: list[dict], acomps: dict[str, dict], falhas_em: dict[str, list[dict]]) -> dict:
    """As três listas das abas, casando pelo código canônico (o Fracttal e o livro escrevem o mesmo ativo de jeitos
    diferentes):
    - "sinal": os ativos com sinal sem acompanhamento aberto; o que tem acompanhamento encerrado só fica se falhou depois
      do fim do último (decisão do Levi: "só volta se falhar depois do fim"), e leva `ja` (o diagnóstico e o fim);
    - "aberto": [{"acomp", "ativo" (o sinal de agora ou None: o acompanhamento não depende do sinal), "novas" (as falhas
      depois da gravação do começo)}], quem tem falha nova primeiro, depois o nível e o mais antigo;
    - "encerrado": [{"acomp", "ativo", "voltou" (a 1ª falha depois do fim, ou None)}], o encerrado mais novo primeiro."""
    nunca = datetime.min.replace(tzinfo=_BRT)
    abertos, encerrados = {}, collections.defaultdict(list)
    for a in acomps.values():
        if a["aberto"]:
            abertos[canon(a["cod"])] = a
        else:
            encerrados[canon(a["cod"])].append(a)
    sinal_de = {canon(s["cod"]): s for s in sinais}

    def voltou(a):
        if not a.get("fim"):
            return None
        marco = _depois_do_fim(a["fim"])
        return next((f["quando"] for f in falhas_em.get(canon(a["cod"]), []) if f["quando"] >= marco), None)

    sinal = []
    for s in sinais:
        c = canon(s["cod"])
        if c in abertos:
            continue
        if encerrados.get(c):
            ultimo = max(encerrados[c], key=lambda a: a.get("encerrado_em") or nunca)
            if voltou(ultimo) is None:
                continue
            sinal.append(dict(s, ja={"diagnostico_id": ultimo["diagnostico_id"], "fim": ultimo["fim"]}))
        else:
            sinal.append(dict(s, ja=None))
    aberto = [{"acomp": a, "ativo": sinal_de.get(c),
               "novas": [f for f in falhas_em.get(c, []) if a.get("desde") and f["quando"] > a["desde"]]}
              for c, a in abertos.items()]
    aberto.sort(key=lambda x: (-len(x["novas"]), NIVEL_ORDEM.get((x["ativo"] or {}).get("nivel"), 3),
                               x["acomp"].get("desde") or nunca))
    encerrado = [{"acomp": a, "ativo": sinal_de.get(c), "voltou": voltou(a)} for c, lista in encerrados.items()
                 for a in lista]
    encerrado.sort(key=lambda x: x["acomp"].get("encerrado_em") or nunca, reverse=True)
    return {"sinal": sinal, "aberto": aberto, "encerrado": encerrado}
