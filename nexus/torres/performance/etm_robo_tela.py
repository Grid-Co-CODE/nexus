"""Performance › Validação de dados › OS automáticas (28/12/2026): as OS de ETM que o Nexus preparou, para o analista
conferir e abrir com um clique. Só o HTTP: a regra mora em `nexus/performance/etm/robo.py` e a criação da OS, em
`nexus/torres/oscreator/etm_robo.py` (o login do Fracttal só chega em `/os`).

- `GET /t/performance/etm/automaticas`: a lista pronta e as que ficaram sem OS, com o motivo. Abrir a aba pede a
  conferência nova por trás; a página mostra a última na hora.
- `GET /t/performance/etm/automaticas/estado.json`: o andamento da conferência, para a barra.
- `POST /t/performance/etm/automaticas/conferir`: confere tudo de novo agora.
"""
from datetime import datetime

from flask import current_app, jsonify, render_template

from ...auth.origem import de_outro_site
from ..engenharia import _quem_pode_etm
from . import TORRE, bp


def com_satelite(cfg) -> set:
    """As usinas que recebem irradiação de satélite no BD: a estação delas já se sabe parada ou não existe."""
    from ...performance import satelite_controle as SC
    return {x["usina_id"] for x in SC.vigentes(SC.ler(cfg)["decisoes"]) if x["usina_id"]}


@bp.route("/etm/automaticas")
def etm_os_automaticas():
    from ...performance.etm import leitura, retrato, robo as R
    from .etm_tela import _sem_quadro
    app = current_app._get_current_object()
    leitura.marcar_uso()
    leitura.pedir_releitura(app)
    R.pedir(app)
    r = retrato.retrato()
    aviso, falha = _sem_quadro(r)
    q = R.quadro(app.config, r, com_satelite(app.config)) if not aviso else {"lido": False, "listas": {}}
    if q["lido"]:
        b = retrato._base()
        for x in q["listas"]["prontas"]:
            x["responsavel"] = b.responsavel_da_usina(x["usina_id"])
        q["vivo_em"] = datetime.fromisoformat(q["vivo_em"]).astimezone(R.BRT) if q["vivo_em"] else None
    return render_template("performance/etm_robo.html", torre=TORRE, tela=TORRE.tela("etm"), q=q, aviso=aviso, falha=falha,
                           andamento=R.andamento(), pode=_quem_pode_etm()[0], regra=R)


@bp.route("/etm/automaticas/estado.json")
def etm_os_automaticas_estado():
    from ...performance.etm import robo as R
    return jsonify(R.andamento())


@bp.route("/etm/automaticas/conferir", methods=["POST"])
def etm_os_automaticas_conferir():
    from ...performance.etm import robo as R
    if de_outro_site():
        return jsonify({"erro": "Pedido de outra página: recusado."}), 403
    R.pedir(current_app._get_current_object(), forcar=True)
    return jsonify(R.andamento())
