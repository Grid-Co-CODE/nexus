"""Performance › ETMs › Análise (04/12/2026): a planilha de análise de ETM da Engenharia dentro do Nexus.

Sugestão de um engenheiro da Engenharia (16/11/2026, "Planilha de Análise de ETMs"), e o Levi, em 04/12/2026: "Inclua
essa sugestão [...] identifica o objetivo [...], desenha, sobe". Só o HTTP; a leitura e as contas moram em
`nexus/performance/etm_analise.py` (puro). Fica num módulo à parte, importado no fim do `__init__` da torre, como o
`etm_satelite_tela`, e é uma página própria com a barra de abas das ETMs (as quatro do app, Satélite e Análise).

- `GET /t/performance/etm/analise`: a entrada (subir o .csv/.txt ou colar) e o lugar do resultado.
- `POST /t/performance/etm/analise/processar`: o arquivo (`arquivo`) ou o texto (`texto`) com as escolhas da tela
  (`ghi`, `poa`, `poari`, `ordem`, `de`, `ate`, `hora_de`, `hora_ate`, `dia`, `usina`) → o JSON da análise. O navegador
  guarda o arquivo e o manda de novo a cada troca de coluna, de filtro ou de dia: as contas ficam só em Python (uma
  conta, testável), e nada fica no servidor entre um pedido e outro. Desde a revisão de 04/12/2026 o navegador manda
  o arquivo comprimido (gzip, uma vez só; o logger de 12 MB subia 12 MB por clique), e o texto colado vai do mesmo
  jeito, como `arquivo` com `colado=1`: a leitura abre o gzip (`analise.descomprimir`, com teto) e o colado volta a ser
  texto, igual ao que chega no campo `texto`.

Quem tem a tela das ETMs vê e usa (o caminho fica debaixo de `performance/etm`, `setor_telas`): é só leitura e conta.
Nada é gravado, nada vai ao banco, ao Fracttal nem a fonte paga.
"""
import logging

from flask import jsonify, render_template, request

from ...auth.origem import de_outro_site
from . import TORRE, bp
from .etm_satelite_tela import _usinas_com_coordenada


@bp.route("/etm/analise")
def etm_analise():
    from ...performance import etm_analise as A
    usinas, _por_id, erro_cad = _usinas_com_coordenada()
    nomes = [u["nome"] + (f" · {u['cliente']}" if u["cliente"] else "") for u in usinas]
    return render_template("performance/etm_analise.html", torre=TORRE, tela=TORRE.tela("etm"), usinas=nomes,
                           erro_cadastro=erro_cad, faixa=(A.FAIXA_MIN, A.FAIXA_MAX),
                           limites={"poa_critico": A.POA_ABAIXO_CRITICO, "poa_alerta": A.POA_ABAIXO_ALERTA,
                                    "congelado": A.CONGELADO_CRITICO, "buraco_h": A.BURACO_CRITICO_S // 3600})


@bp.route("/etm/analise/processar", methods=["POST"])
def etm_analise_processar():
    from ...performance import etm_analise as A
    if de_outro_site():
        return jsonify({"ok": False, "erro": "Pedido de outra página: recusado."}), 403
    f = request.files.get("arquivo")
    p = request.form
    colado = p.get("colado") == "1"
    nome = ""
    if f is not None and f.filename:
        entrada, nome = f.read(), ("" if colado else f.filename)
    else:
        entrada = p.get("texto") or ""
    if not entrada or (isinstance(entrada, str) and not entrada.strip()):
        return jsonify({"ok": False, "erro": "Cole o texto da ETM ou suba um arquivo .csv ou .txt."}), 400
    try:
        if colado and isinstance(entrada, bytes):
            # o colado comprimido volta a ser o texto colado (sem codificação a dizer, como o do campo `texto`)
            entrada = A.decodificar(A.descomprimir(entrada))[0]
        r = A.analisar(entrada, ghi=p.get("ghi"), poa=p.get("poa"), poari=p.get("poari"), ordem=p.get("ordem"),
                       de=p.get("de", ""), ate=p.get("ate", ""), hora_de=p.get("hora_de", ""),
                       hora_ate=p.get("hora_ate", ""), dia=p.get("dia", ""), usina=p.get("usina", ""), arquivo=nome)
    except A.Ilegivel as e:
        return jsonify({"ok": False, "erro": str(e), "linha": e.linha}), 400
    except A.Recusada as e:
        return jsonify({"ok": False, "erro": str(e), "linha": None}), 400
    except Exception as e:      # erro do Nexus: a pessoa lê uma frase, o registro guarda o porquê
        logging.exception("análise de ETM: erro ao processar")
        return jsonify({"ok": False, "erro": f"Não deu para analisar agora por um erro do Nexus ({type(e).__name__}); "
                                             "o motivo ficou no registro do servidor."}), 500
    return jsonify({"ok": True, **r})
