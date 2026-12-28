"""Validação de dados (09/12/2026, Levi: "eu quero unir ETMs e coletas e montar um chamado validação de dados"): um item só
no menu da Performance com as abas das duas telas, a Coletas (Conversor e Furos de coleta) e as ETMs (Casos, Satélite e
Análise). As duas seguem telas de Base → Acessos como eram, com os mesmos endereços e marcas (`Tela.dentro_de`): quem
tinha uma, tem a mesma; ninguém ganhou nem perdeu aba. Este arquivo tem a porta do item (leva à 1ª aba que a pessoa
abre), a lista das abas da barra e o Excel das tabelas (`nexus/performance/tabela_xlsx.py`)."""
import io

from flask import jsonify, redirect, render_template, request, send_file, url_for

from ...auth import setor_telas as ST
from ...auth.origem import de_outro_site
from ...performance import tabela_xlsx as TX
from . import TORRE, bp

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# as abas, na ordem da barra: (a tela de Base → Acessos, o nome na barra, o endpoint)
ABAS = (("coletas", "Conversor", "torre_performance.coletas"),
        ("coletas", "Furos de coleta", "torre_performance.coletas_furos_tela"),
        ("etm", "Casos de ETM", "torre_performance.etm"),
        ("etm", "OS automáticas", "torre_performance.etm_os_automaticas"),
        ("etm", "Satélite", "torre_performance.etm_satelite"),
        ("etm", "Análise de ETM", "torre_performance.etm_analise"))


def _abre(tela_id: str) -> bool:
    a = ST.acesso()
    return a["tudo"] or f"performance/{tela_id}" in a["telas"]


@bp.app_template_global("abas_validacao")
def abas_validacao() -> list[dict]:
    """As abas que a pessoa abre, com a da página de agora marcada e o grupo (Coletas ou ETMs) para o fio entre eles."""
    out = []
    for tela_id, nome, endpoint in ABAS:
        if _abre(tela_id):
            out.append({"nome": nome, "url": url_for(endpoint), "atual": request.endpoint == endpoint, "grupo": tela_id})
    return out


@bp.route("/validacao")
def validacao():
    """O item do menu: a 1ª aba que a pessoa abre (o Conversor; sem a Coletas, os Casos de ETM)."""
    for tela_id, _nome, endpoint in ABAS:
        if _abre(tela_id):
            return redirect(url_for(endpoint))
    return render_template("tela.html", torre=TORRE, tela=TORRE.tela("validacao")), 403


@bp.route("/validacao/planilha", methods=["POST"])
def validacao_planilha():
    """A tabela que a página mandou, em .xlsx (o botão Excel das tabelas das abas)."""
    if de_outro_site():
        return jsonify(ok=False, texto="Pedido de outra página."), 403
    try:
        corpo, nome = TX.montar(request.get_json(silent=True))
    except ValueError as e:
        return jsonify(ok=False, texto=str(e)), 400
    return send_file(io.BytesIO(corpo), mimetype=XLSX, as_attachment=True, download_name=nome)
