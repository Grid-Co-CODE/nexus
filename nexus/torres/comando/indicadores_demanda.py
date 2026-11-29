"""O "Pedir a um setor" da gaveta da aba Indicadores dos contratos (28/11/2026).

Levi, 28/11/2026, com a gaveta do PR aberta: "a opção de enviar uma caixa de entrada para uma área que nem é feito em
chamados > raio x de OS > Nova Demanda. Com regras de OS claro!". É a Nova demanda da Caixa de entrada, a mesma do Raio X
do chamado e da usina das ETMs: a janela pede os dados aqui (`contratos/demanda.json`), o formulário vai à rota de sempre
(`/t/comando/caixa-de-entrada/demandas/nova?contrato=<cliente>`, com todas as recusas do `demandas.abrir`) e volta à aba
Indicadores do contrato com o aviso. O que muda por linha da aba é só o que vem sugerido (`SUGESTAO`): o setor, o tema e,
na Supervisão Campo, o supervisor da usina. A regra de cada tela que tem esse botão: `nexus/comando/NOVA_DEMANDA.md`.

**As regras de OS** (as da Caixa, conferidas de novo no servidor ao gravar): a OS é opcional; só entra OS aberta ou em
verificação da usina da célula (o retrato do Fracttal no banco, `nexus_os · fato_tarefa_os`); a célula do contrato
inteiro não leva usina e, sem usina, não leva OS. Na disponibilidade e no PR, a OS de uma parada do mês que ainda está
aberta vem escolhida.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from flask import abort, jsonify, request

from . import bp

# por linha da aba: (o setor, o nome do tema que vem escolhido); sem esse tema no setor, vai sem tema e quem pede escolhe
SUGESTAO = {
    "pr": ("PERFORMANCE", "Análise de geração e PR"), "pr_exp": ("PERFORMANCE", "Análise de geração e PR"),
    "disp": ("SUPERVISAO_CAMPO", "Informação de campo"), "disp_exp": ("SUPERVISAO_CAMPO", "Informação de campo"),
    "MPM": ("PCM", "Programação de manutenção"), "MPS": ("PCM", "Programação de manutenção"),
    "MPA": ("PCM", "Programação de manutenção"),
    "rocada": ("ZELADORIA", "Roçada e vegetação"), "lavagem": ("ZELADORIA", "Limpeza de módulos"),
}
_CLIENTE = re.compile(r"^[\w .&()\-/]{1,80}$", re.UNICODE)


def volta_do_contrato(cliente: str) -> str:
    """O endereço da aba Indicadores do contrato (o hash da página), para a volta da Nova demanda."""
    from ...prefixo import na_raiz
    return na_raiz("/t/comando/contratos"), "#/c/" + quote(cliente, safe="") + "/indicadores"


def cliente_valido(cliente: str) -> bool:
    return bool(_CLIENTE.match(cliente or ""))


@bp.route("/contratos/demanda.json")
def contratos_demanda():
    """`?cliente=&uid=&linha=&mes=`: o que a janela da Nova demanda da gaveta precisa (a chave do formulário, os setores,
    as pessoas, os temas, a sugestão da linha, a usina e as OS dela)."""
    from ...cadastro import setor_ids as SID
    from ...comando import demandas as D
    from ...comando import relatorio_kpi as RK
    from ...prefixo import na_raiz
    from . import _codigo, _meu_hmac
    from .contratos_tela import _so_interno
    from .demandas_tela import _supervisor_da_usina
    _so_interno()
    cliente, linha, uid_txt, mes = (request.args.get(k, "") for k in ("cliente", "linha", "uid", "mes"))
    if not cliente_valido(cliente) or linha not in SUGESTAO:
        abort(404)
    falta = D.faltam_chaves()
    if falta:
        return jsonify({"erro": "As demandas não gravam neste servidor (falta " + ", ".join(falta) + ")."}), 503
    meu = _meu_hmac()
    if not meu:
        return jsonify({"erro": "Para pedir, entre com a sua conta da Grid (Microsoft ou Fracttal)."}), 403
    uid = int(uid_txt) if uid_txt.isdigit() else None
    try:
        temas = D.temas()
        pessoas = [p for p in D.pessoas_com_setor() if p["hmac"] != meu]
        oss = D.os_das_usinas([uid]) if uid else []
    except Exception as e:      # noqa: BLE001 — o banco fora: a janela diz, nada é enviado
        import logging
        logging.exception("Contratos · Indicadores: a Nova demanda não abriu")
        return jsonify({"erro": f"Não consegui ler o banco agora ({type(e).__name__}). Tente de novo em instantes."}), 503
    from ...campo import visao
    b = visao._Base()
    # o nome de cada setor pelo cadastro de setores (o mesmo do Raio X do chamado); sem ele, o das pessoas
    try:
        from ...auth import setor_telas as ST
        from ...dados.conexao import banco
        nome_setor = {x["setor_id"]: x["nome"] for x in (ST._setores_no_clique(*banco()).get("setores") or [])}
    except Exception:            # noqa: BLE001 — sem os nomes, os setores saem pelo das pessoas ou pelo número
        nome_setor = {}
    for p in pessoas:
        nome_setor.setdefault(p["setor_id"], p.get("setor_nome") or f"Setor {p['setor_id']}")
    setores = {}
    for t in temas:
        valor = f"{t['setor_id']}:{t['area']}" if t.get("area") else str(t["setor_id"])
        setores.setdefault(valor, t.get("area") or nome_setor.get(t["setor_id"]) or f"Setor {t['setor_id']}")
    sid = getattr(SID, SUGESTAO[linha][0])
    tema = next((t for t in temas if t["setor_id"] == sid and not t.get("area")
                 and RK.norm(t.get("nome")) == RK.norm(SUGESTAO[linha][1])), None)
    # a OS de uma parada do mês que ainda está no retrato (aberta ou em verificação) vem escolhida
    os_parada = ""
    if uid and linha in ("pr", "pr_exp", "disp", "disp_exp") and len(mes) == 7:
        try:
            from ...contratos import gaveta as GV
            ps = GV.paradas_do_mes(visao._livro(RK.LIVRO_PARADAS, RK.ABA_PARADAS), {uid}, mes, visao._agora().replace(tzinfo=None))
            abertas = {str(o["os"]) for o in oss}
            os_parada = next((p["os"] for p in reversed(ps) if p.get("os") and p["os"] in abertas), "")
        except Exception:       # noqa: BLE001 — sem o retrato das paradas, a OS fica para quem pede escolher
            os_parada = ""
    base, hash_ = volta_do_contrato(cliente)
    dia = lambda n: f"{n} {'dia útil' if n == 1 else 'dias úteis'}"   # noqa: E731
    return jsonify({
        "codigo": _codigo(), "novo_id": D.novo_id("d"),
        "acao": na_raiz("/t/comando/caixa-de-entrada/demandas/nova") + "?contrato=" + quote(cliente, safe=""),
        "volta": base + hash_,
        "setores": [{"valor": v, "nome": n} for v, n in sorted(setores.items(), key=lambda kv: kv[1].lower())],
        "pessoas": [{"hmac": p["hmac"], "nome": p["nome"], "setor_id": p["setor_id"]}
                    for p in sorted(pessoas, key=lambda p: p["nome"].lower())],
        "temas": [{"tema_id": t["tema_id"], "setor": (f"{t['setor_id']}:{t['area']}" if t.get("area") else str(t["setor_id"])),
                   "nome": f"{t['nome']} ({dia(t['prazo_dias_uteis'])})"} for t in temas],
        "sugestao": {"setor": str(sid), "tema_id": (tema or {}).get("tema_id") or "",
                     "pessoa": _supervisor_da_usina(b, uid) if (uid and sid == SID.SUPERVISAO_CAMPO) else ""},
        "usina": [uid, (b.por_id.get(uid) or {}).get("nome") or f"usina {uid}"] if uid else None,
        "oss": [{"os": str(o["os"]), "rot": f"OS {o['os']} · {o.get('tipo') or 'sem tipo'} · {o.get('status') or ''}".strip(" ·")}
                for o in oss],
        "os_sugerida": os_parada,
        "limites": {"titulo": D.TITULO_MAX, "texto": D.TEXTO_MAX}})
