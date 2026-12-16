"""A Análise das usinas (a tela é da plataforma, na moldura) pede ao Nexus quem responde por cada usina.

Levi, 16/12/2026, conversando com a Gabriela (Performance): "inclui filtro de supervisor de campo [...] precisa ter isso".
O supervisor de campo e o gestor de contrato estão no cadastro do Nexus (a usina → a equipe → a região de campo → o
Supervisor de Campo; o Gestor de contrato na própria usina, `usinas.gestor_contrato_id`), e os nomes das pessoas vão
cifrados para o banco (a API do db_performace lê sem senha): só o Nexus os lê. A tela da plataforma pede daqui, pela mesma
origem, como a Sala de controle pede o COS (`sala_tela.py`), e junta pelo usina_id que a plataforma acha no Registro
mestre e no de-para (`_au_uids` no app.py de lá). Só leitura, da mesma cópia de 5 minutos das telas de campo
(`visao._ler`); quem abre é quem tem a tela "Análise das usinas" (o caminho fica debaixo dela, `setor_telas.pode`).
"""
from ...campo import visao
from . import bp
from .coletas_tela import _json


def responsaveis_por_usina():
    """{"por_uid": {usina_id (texto): {"usina", "regiao_campo", "supervisor_campo", "coordenador_campo", "gestor"}},
    "estrutura_publicada"} de TODAS as usinas do cadastro (a Análise mostra as do Gerencial, mobilizadas ou não). O
    supervisor sai "Vaga" quando a região não tem ninguém e "Sem região de campo" quando a equipe não tem região; o
    gestor, "Sem gestor de contrato" quando a usina não tem."""
    def calcular():
        b = visao._Base()
        por = {}
        for uid in b.por_id:
            o = b.onde(uid)
            sup, coord = o.get("supervisor_campo") or "", o.get("coordenador_campo") or ""
            por[str(uid)] = {"usina": o.get("usina") or "",
                             "regiao_campo": o.get("regiao_campo") or visao.SEM_REGIAO,
                             "supervisor_campo": "Vaga" if sup == visao.VAGA else (sup or visao.SEM_REGIAO),
                             "coordenador_campo": "Vaga" if coord == visao.VAGA else coord,
                             "gestor": o.get("gestor") or visao.SEM_GESTOR}
        return {"por_uid": por, "estrutura_publicada": bool(b.estrutura_publicada)}
    return visao._ler(("analise_responsaveis",), calcular)


@bp.route("/analise-das-usinas/responsaveis")
def analise_responsaveis():
    """→ {"por_uid", "estrutura_publicada", "lido_em"} ou {"erro"} (503, o cadastro não respondeu)."""
    g = responsaveis_por_usina()
    if g.erro and not (g.dados or {}).get("por_uid"):
        return _json({"erro": "o cadastro do Nexus não respondeu: " + g.erro}, 503)
    return _json({**(g.dados or {}), "lido_em": g.lido_em})
