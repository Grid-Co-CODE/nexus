# os_creator/os_web/acomp_nova.py
"""A Nova OS de acompanhamento: o chamado que chegou por fora do sistema (07/12/2026).

O pedido da equipe de chamados (a sugestão de 30/11/2026): parte das solicitações de garantia chega por Teams ou
WhatsApp, e o processo com o fabricante só começa depois que a OS de acompanhamento existe. O botão no topo do quadro de
Garantias abre um formulário curto e cria a administrativa na hora, para nada se perder e tudo entrar na triagem diária.
Decisão do Levi (07/12/2026): **só com OS**. A OS de origem (a OS do Fracttal em que a falha apareceu) é obrigatória e é
conferida ao vivo; sem ela, nada se cria. Nada de chamado avulso sem OS.

A conferência (`conferir`) recusa, com o motivo:
- a OS que não existe no Fracttal, ou que está cancelada;
- a OS que já é da cadeia do chamado: a Administrativa e, desde 14/12/2026, só a Inspeção DO CHAMADO (`recusa`), que
  ganha a administrativa dela sozinha quando é realizada (`acomp_cadeia`). A inspeção comum vale como origem;
- a OS de origem que já tem OS de acompanhamento viva (as filhas dela com a etiqueta CHAMADOS, lidas ao vivo, como o
  `acomp_cadeia` faz antes de criar);
- o ativo que já tem chamado em aberto (a foto do Nexus que o App e a Inspeção da web também leem, `chamado_aberto`). Na
  estrutura inteira de trackers, desde 29/12/2026, a tela pergunta se é outra falha, e o "sim" cria (`outra_falha`).
A criação (`criar`) confere tudo de novo no servidor, porque o corpo vem do navegador, e cria pelo mesmo caminho da
administrativa automática (`acomp_cadeia.gravar`): tipo Administrativa, etiqueta CHAMADOS, no nome da equipe de chamados,
filha da OS de origem e com a subtarefa do ticket.

A nota segue o formato que o quadro lê (`acomp_web.ler_nota`): a 1ª linha "[CHAMADO] Acompanhamento — <marca> · <tipo>",
a cadeia com a OS de origem como "OS de campo", a data da falha e, no cabeçalho, de onde veio a solicitação e o pedido
(o bloco "Na nota da OS" da tela). A linha do tempo do chamado diz que ele foi criado no Nexus (`acomp_web.linha_do_tempo`).
"""
from __future__ import annotations

import datetime as dt
import re

import api
import ativos_central
import chamado_insp_spec as ci
from chamado_garantia.acompanhamento import MARCA_NOTA, SUBTAREFA_TICKET, TETO_NOTA
from chamado_garantia.ativos import tipo_do_ativo
from chamado_garantia.regras import ETIQUETA as ETIQUETA_INSPECAO
from chamado_garantia.regras import ETIQUETA_ACOMPANHAMENTO, TIPO_TAREFA_ACOMPANHAMENTO, derivados

from . import acomp_cadeia
from . import acomp_web as aw
from . import insp_web
from .tradicional_web import BRT, agora_brt, data_brt

CANAIS = ("Teams", "WhatsApp", "E-mail", "Telefone", "Outro")
ROTULO_CANAL = aw.ROTULO_CANAL                  # o `acomp_web.cartao` acha o canal por este rótulo da nota
ROTULO_NEXUS = "Aberta pelo Nexus em"
ROTULO_PEDIDO = "Pedido"
TETO_PEDIDO = 500
A_CONFIRMAR = "A confirmar"                    # a marca que a pessoa ainda não sabe: a nota diz "marca a confirmar"

ERRO_SEM_OS = "Digite o nº da OS de origem: a OS do Fracttal em que a falha apareceu."
ERRO_CANAL = "Diga por onde a solicitação chegou."
ERRO_ATIVO = "Escolha o ativo do chamado entre os da OS de origem."
ERRO_MARCA = "Escolha o fornecedor do ativo (ou A confirmar)."
ERRO_DATA = "Data da falha inválida: confira o dia e a hora."
ERRO_DATA_FUTURA = "A data da falha não pode ser depois de agora."


def folio_limpo(v) -> str:
    """O nº da OS como a pessoa digitou ('OS 12.345', ' 12345 '): só os dígitos."""
    return re.sub(r"\D", "", str(v or ""))[:9]


def texto_limpo(v, teto: int) -> str:
    """Uma linha só e sem o '·' (o `ler_nota` separa um rótulo do outro por ele), cortada no teto."""
    s = " ".join(str(v or "").replace("·", "-").split())
    return s[:teto].strip()


QUAL_ORIGEM = "A OS de origem é a OS em que a falha apareceu (corretiva, preventiva, inspeção ou outra)."
TITULO_INSPECAO_DO_CHAMADO = "inspecao para chamado"     # `chamado_garantia.regras.titulo`, sem acento e em minúsculas


def eh_inspecao_do_chamado(det: dict) -> bool:
    """A OS é a Inspeção DE UM CHAMADO (a 2ª OS da cadeia), e não uma inspeção comum? Pela etiqueta "Aguardando Garantia"
    ou pelo título "[Ativo] - Inspeção para chamado <marca>", os dois com que ela nasce no App e na web
    (`chamado_garantia.regras.montar`). Os dois, porque a etiqueta pode sair à mão quando a garantia anda; o título fica."""
    nomes = {aw._norm(e.get("nome") if isinstance(e, dict) else e) for e in det.get("etiquetas") or ()}
    return (aw._norm(ETIQUETA_INSPECAO) in nomes
            or TITULO_INSPECAO_DO_CHAMADO in aw._norm(det.get("descricao")))


def recusa(det: dict, folio: str) -> str:
    """O motivo de a OS não servir de origem, ou ''. `det` é o `get_os_detalhes` dela.

    A cadeia do chamado (desde 14/12/2026, o caso da equipe de chamados: uma OS de Inspeção em que o técnico viu que vai
    precisar de garantia, e o botão recusava "é Inspeção"): a Administrativa sempre; a Inspeção, só a DO CHAMADO
    (`eh_inspecao_do_chamado`), que ganha a administrativa dela sozinha quando é realizada (`acomp_cadeia`). A inspeção
    comum vale, como a corretiva e a preventiva. O "Abrir chamado" do card segue com o `insp_web.pai_de_origem` inteiro: lá
    a OS que nasce é outra Inspeção, e a inspeção da inspeção é o caso de 25/11/2026."""
    if str(det.get("status_id") or "") == "4":
        return "A OS %s está cancelada no Fracttal. %s" % (folio, QUAL_ORIGEM)
    tipo = det.get("tipo")
    if insp_web.pai_de_origem(tipo):
        return ""
    tipos = {aw._norm(t) for t in str(tipo or "").split("/") if t.strip()}
    if aw._norm(TIPO_TAREFA_ACOMPANHAMENTO) in tipos:
        return "A OS %s é %s, que já é da cadeia do chamado. %s" % (folio, tipo, QUAL_ORIGEM)
    if eh_inspecao_do_chamado(det):
        return ("A OS %s é a Inspeção de um chamado de garantia, que já é da cadeia do chamado: a OS de acompanhamento dela "
                "nasce sozinha quando ela é realizada. %s" % (folio, QUAL_ORIGEM))
    return ""


def ativos_da_os(det: dict, cat: list) -> list:
    """Os ativos das tarefas da OS de origem que estão no catálogo, sem repetir e na ordem das tarefas: [{code, nome,
    tipo, asset}]. A preventiva traz um por sistema; a corretiva, um."""
    por_code = {str(a.get("code") or "").strip(): a for a in cat or () if isinstance(a, dict) and a.get("code")}
    codes = [str(t.get("code") or "").strip() for t in det.get("tarefas") or () if isinstance(t, dict)]
    codes = [ativos_central.codigo_atual(c) for c in codes or [str(det.get("code") or "").strip()]]
    out, vistos = [], set()
    for c in codes:
        a = por_code.get(c)
        if not c or c in vistos or a is None:
            continue
        vistos.add(c)
        out.append({"code": c, "nome": insp_web.nome_ativo(a) or c, "tipo": a.get("tipo") or tipo_do_ativo(c),
                    "asset": a})
    return out


def marcas_do_ativo(a: dict, cat: list) -> dict:
    """{marcas, sugerida}: a lista do tipo do ativo (sem processo escrito para o tipo, todas as conhecidas) e a marca
    reconhecida no ativo ou nos irmãos dele (`insp_web.marcas`, a mesma regra da Inspeção)."""
    m = insp_web.marcas(a["asset"], a["tipo"], cat)
    lista = list(m.get("marcas") or []) or list(ci.marcas_para(""))
    sugerida = m.get("sugerida") or ci.marca_do_ativo(a["asset"]) or ""
    return {"marcas": lista, "sugerida": sugerida if sugerida in lista else ""}


def montar(origem: dict, ativo: dict, marca: str, data_falha: dt.datetime, canal: str, pedido: str,
           agora: dt.datetime) -> dict:
    """O que a OS de acompanhamento leva ({titulo, nota, tipo_tarefa, etiqueta, subtarefas}), no formato do
    `montar_acompanhamento` do pacote, com a OS de origem no lugar da OS de campo e sem a Inspeção."""
    marca = str(marca or "").strip()
    der = derivados({"tipo": ativo["tipo"]}, data_falha, hoje=agora)
    linhas = ["%s — %s · %s" % (MARCA_NOTA, marca or "marca a confirmar", ativo["tipo"]),
              "OS de campo: %s · Inspeção: - · Ativo: %s" % (origem["folio"], ativo["code"]),
              "Data da falha: %s · Menos de 7 dias: %s" % (der.get("data_falha", "-"), der.get("menos_7d", "-")),
              "%s: %s · %s: %s" % (ROTULO_CANAL, canal, ROTULO_NEXUS, agora.astimezone(BRT).strftime("%d/%m/%Y %H:%M"))]
    if pedido:
        linhas.append("%s: %s" % (ROTULO_PEDIDO, pedido))
    return {"titulo": ("[%s] - Acompanhamento de chamado %s" % (ativo["nome"][:60], marca)).strip(),
            "nota": "\n".join(linhas)[:TETO_NOTA],
            "tipo_tarefa": TIPO_TAREFA_ACOMPANHAMENTO,
            "etiqueta": ETIQUETA_ACOMPANHAMENTO,
            "subtarefas": [{"description": SUBTAREFA_TICKET, "id_task_form_item_type": 1, "is_required": False,
                            "attachments_required": False}]}


# ── ao vivo ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _chamado_aberto(code):
    try:
        from . import chamado_aberto
        return chamado_aberto.do_ativo(code)
    except Exception:                           # noqa: BLE001 — sem a foto, a conferência ao vivo das filhas segue valendo
        return None


def _trava(a: dict, ab: dict) -> tuple:
    """(o motivo da recusa, a pergunta, os chamados) do ativo com chamado em aberto: a estrutura inteira pergunta, o resto
    recusa."""
    from . import chamado_aberto
    det = chamado_aberto.detalhes(a["code"], ab)
    if chamado_aberto.estrutura_inteira(a["asset"]):
        return "", insp_web.pergunta_outra_falha(det), det
    return insp_web.erro_chamado_aberto(ab, det), "", det


def conferir(folio_digitado) -> dict:
    """A OS de origem conferida ao vivo no Fracttal. → {"ok": True, "origem", "ativos", "canais", "data_falha"} ou
    {"erro"}: o motivo em uma frase. SessionExpired passa (a rota manda ao login)."""
    folio = folio_limpo(folio_digitado)
    if not folio:
        return {"erro": ERRO_SEM_OS}
    det = api.get_os_detalhes_por_folio(folio)
    if not det:
        return {"erro": "Não achei a OS %s no Fracttal. Confira o número." % folio}
    motivo = recusa(det, folio)
    if motivo:
        return {"erro": motivo}
    cat = list(api.load_assets_cached() or [])
    ativos = ativos_da_os(det, cat)
    if not ativos:
        return {"erro": "O ativo da OS %s (%s) não está no catálogo do Fracttal que o Nexus lê: a OS de acompanhamento "
                        "precisa de um ativo." % (folio, det.get("ativo") or det.get("code") or "sem ativo")}
    vivas = acomp_cadeia._vivas_ao_vivo(det.get("id_work_order"))
    if vivas is None:
        return {"erro": "Não consegui conferir no Fracttal se a OS %s já tem OS de acompanhamento. Tente de novo." % folio}
    if vivas:
        return {"erro": "A OS %s já tem a OS de acompanhamento %s: siga por ela no quadro." % (folio, ", ".join(vivas))}
    for a in ativos:
        ab = _chamado_aberto(a["code"])
        a["aberto"], a["pergunta"], a["_det"] = _trava(a, ab) if ab and (ab.get("inspecao") or ab.get("adm")) else ("", "", [])
    livres = [a for a in ativos if not a["aberto"]]
    if not livres:
        return {"erro": ativos[0]["aberto"]}
    inc = insp_web.iso_para_brt(det.get("event_date"))
    status = api.WO_STATUS.get(int(det.get("status_id") or 0), "") if str(det.get("status_id") or "").isdigit() else ""
    return {"ok": True,
            "origem": {"folio": folio, "id": det.get("id_work_order"), "tipo": det.get("tipo") or "",
                       "titulo": str(det.get("descricao") or "")[:90], "status": status,
                       "usina": ", ".join(det.get("usinas") or ()), "incidente": inc.strftime("%d/%m/%Y %H:%M") if inc else ""},
            "ativos": [dict({k: a[k] for k in ("code", "nome", "tipo", "aberto", "pergunta")}, **marcas_do_ativo(a, cat))
                       for a in ativos],
            "canais": list(CANAIS), "data_falha": insp_web.para_input(inc or agora_brt()),
            "_ativos": ativos}


def criar(corpo: dict) -> dict:
    """Confere de novo (o corpo vem do navegador) e cria. → {"ok": True, "folio", "id_work_order", "origem", "aviso"}
    ou {"erro"}. SessionExpired passa."""
    corpo = corpo or {}
    canal = str(corpo.get("canal") or "").strip()
    if canal not in CANAIS:
        return {"erro": ERRO_CANAL}
    try:
        falha = data_brt(corpo.get("data_falha")) if corpo.get("data_falha") else None
    except ValueError:
        return {"erro": ERRO_DATA}
    agora = agora_brt()
    if falha is None:
        return {"erro": ERRO_DATA}
    if falha > agora + dt.timedelta(minutes=5):
        return {"erro": ERRO_DATA_FUTURA}
    c = conferir(corpo.get("os"))
    if c.get("erro"):
        return c
    ativo = next((a for a in c["_ativos"] if a["code"] == str(corpo.get("ativo") or "").strip()), None)
    if ativo is None:
        return {"erro": ERRO_ATIVO}
    if ativo["aberto"]:
        return {"erro": ativo["aberto"]}
    if ativo["pergunta"] and corpo.get("outra_falha") is not True:
        return {"erro": "Esta estrutura já tem chamado em aberto. Confira de novo a OS de origem e confirme que é outra falha.",
                "pergunta": ativo["pergunta"]}
    marca = str(corpo.get("marca") or "").strip()
    marca = "" if marca == A_CONFIRMAR else marca
    if marca and marca not in marcas_do_ativo(ativo, list(api.load_assets_cached() or []))["marcas"]:
        return {"erro": ERRO_MARCA}
    rid, nome = aw.equipe()
    if not rid:
        return {"erro": "A equipe de chamados não está escolhida (o botão Equipe, do administrador): sem ela a OS não "
                        "tem no nome de quem nascer."}
    d = montar(c["origem"], ativo, marca, falha, canal, texto_limpo(corpo.get("pedido"), TETO_PEDIDO), agora)
    if ativo["pergunta"]:
        d["nota"] = ("%s\n%s: %s" % (d["nota"], insp_web.ROTULO_OUTRA_FALHA, insp_web.quais_abertos(ativo["_det"])))[:TETO_NOTA]
    r, avisos = acomp_cadeia.gravar(ativo["asset"], d, c["origem"]["id"], rid, nome)
    acomp_cadeia.na_lista(r)
    return {"ok": True, "folio": str(r.get("wo_folio") or ""), "id_work_order": r.get("id_work_order"),
            "origem": c["origem"]["folio"], "aviso": "; ".join(avisos)}
