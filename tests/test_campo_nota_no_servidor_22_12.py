"""A nota da verificação no servidor (22/12/2026, `nexus/campo/verificacao_os_nota.py`): as MESMAS regras de
`static/campo-verificacao-os-regras.js`, porque a nota agora decide a coluna da OS na Aprovação ("com a regra da nota C").

O teste roda os dois lados sobre as mesmas OS inventadas e compara nota, letra, situação e texto de cada critério e as
pendências citadas: mudar uma regra só num lado quebra aqui. Mais: a conta guardada por OS, o retrato que faz a devolvida
voltar ao quadro e o pedaço do índice de falhas. Nomes de mentira (repositório público)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nexus.campo import regras_app
from nexus.campo import verificacao_os as VO
from nexus.campo import verificacao_os_nota as VN
from nexus.campo import verificacao_os_registro as VR

REGRAS = Path(__file__).resolve().parents[1] / "nexus" / "static" / "campo-verificacao-os-regras.js"
TEC = "Fulano Pereira da Silva"
FALHA = {"id_failure_type": 1, "types_description": "Elétrica", "causes_description": "Fusível queimado",
         "detection_method_description": "Monitoramento de Condição Online (MCO)"}


@pytest.fixture(autouse=True)
def _limpo():
    antes = dict(regras_app._FILA_CACHE)
    VO.limpar(), VN.limpar(), VR.limpar(), VR.esquecer_fila()
    yield
    regras_app._FILA_CACHE.clear()
    regras_app._FILA_CACHE.update(antes)
    VO.limpar(), VN.limpar(), VR.limpar(), VR.esquecer_fila()


def _w(folio, tid=1, **k):
    return {"id_work_orders_tasks": tid, "id_work_order": int(folio), "wo_folio": folio, "groups_1_description": "Usina A",
            "groups_2_description": "SP Norte", "personnel_description": TEC, "requested_by": "Beltrano Abridor",
            "creation_date": "2026-12-01T10:00:00", "note": "", "task_note": "", "items_log_description": "Inversor 2",
            "code": "UA-INV2", "description": "Corretiva no inversor 2", "tasks_log_task_type_main": "Corretiva",
            "tasks_log_types_description": "Elétrica", "initial_date": "2026-12-09T13:00:00",
            "final_date": "2026-12-09T15:00:00", "real_duration": 7200, "duration": 3600,
            "review_date": "2026-12-09T15:05:00", "id_failure_type": None, "id_failure_cause": None,
            "id_failure_detection_method": None, **k}


def _s(tid, desc, valor, tipo=1, **k):
    return {"id_work_order_task": tid, "order_number": k.pop("ordem", 1), "description": desc, "value": valor,
            "id_task_form_item_type": tipo, "is_required": k.pop("obrig", False), **k}


def _det(subs=(), anexos=0, recursos=()):
    return {"v": VO.VERSAO, "chave": "x", "lido_em": 1.0, "subtarefas": list(subs), "recursos": list(recursos),
            "anexos": anexos, "por_tarefa": {"1": anexos}}


RELATO = (f"[09/12 15:00] {TEC}: Encontrado o fusível da string 3 queimado. Trocado o fusível e medido 780 V na string; o "
          "inversor voltou a gerar normalmente.")
RONDA = ("Checklist da ronda\nQualidade: 72%\nExtintor: Obstruída\nPortão: Não\nVegetação: Alta\nEPI: Danificado\n"
         "Observações: Falta sinalização na cabine, solicitar a placa ao HSEQ.\n")
# (a OS, as tarefas, a leitura dela, as pendências registradas)
CENAS = [
    ("100", [_w("100", note=RELATO, **FALHA)], _det([_s(1, "Descreva a atividade realizada", "Trocado o fusível da string 3")], 3), 0),
    ("101", [_w("101", note="Falta peça: aguardando o cliente enviar o fusível de 15 A para a troca.", real_duration=30)], _det(), 0),
    ("102", [_w("102", note="Falta peça: aguardando o cliente enviar o fusível de 15 A para a troca.", real_duration=30)], _det(), 1),
    ("103", [_w("103", note="Ok, feito.", **{**FALHA, "causes_description": None})], _det(anexos=1), 0),
    ("104", [_w("104", tasks_log_task_type_main="Preventiva", description="Preventiva MPM", task_note=RONDA)], _det(anexos=2), 0),
    ("105", [_w("105", tasks_log_task_type_main="Inspeção", description="Inspeção mensal"),
             _w("105", 2, tasks_log_task_type_main="Inspeção", real_duration=40000, duration=600)],
     _det([_s(1, "Observações", "ok"), _s(1, "Há pendências?", "Sim, falta a tampa da caixa", ordem=2),
           _s(1, "Cabo aterrado", "3", 4, ordem=3), _s(2, "Foto do quadro", "", 9, obrig=True, attachments_required=True),
           _s(2, "Relé rearmado", "true", 2, ordem=2)], 5), 0),
    ("106", [_w("106", tasks_log_task_type_main="Religamento", description="Religamento da cabine", id_failure_type=1,
                types_description="Comunicação", causes_description="Queda de energia",
                detection_method_description="MCO", note="Perda de sinal do mikrotik; reiniciado o switch e o sinal voltou.")],
     _det(anexos=1), 0),
    ("107", [_w("107", note="Normalização registrada pelo COS: 09/12 15:00 religado", final_date=None, real_duration=None)],
     _det(anexos=2), 0),
    ("108", [_w("108", tasks_log_task_type_main="Handover", description="Handover", note="Não há pendências.")],
     _det([_s(1, "Pendências encontradas", "Nenhuma"), _s(1, "Serviço executado", "Conferência geral da usina, sem anormalidade", ordem=2)], 2), 0),
    ("110", [_w("110", note=RELATO, **{**FALHA, "causes_description": None})], _det(anexos=1), 0),
    ("111", [_w("111", note=RELATO, real_duration=30)], _det(anexos=2), 0),
    ("109", [_w("109", note="Solicitar ao setor de suprimentos a compra do conector MC4. Necessário veículo com guincho.",
                **FALHA)], _det(anexos=2), 0),
]
NODE = r"""
const R = require(process.argv[1]); const c = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(c.map(x => { const o = R.montarOS(x.linhas, () => null)[0]; R.comDetalhe(o, x.det);
  R.avaliar(o, Array(x.pend).fill({os: o.folio}));
  return {nota: o.score, classe: o.classe, faltas: o.alertas,
          crit: Object.fromEntries(Object.entries(o.crit).map(([k, v]) => [k, {st: v.st, msg: v.msg}])),
          pend: o.pendDet.map(p => ({tipo: p.tipo, descricao: p.descricao, fonte: p.fonte, destino: p.destino}))}; })));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="sem node nesta máquina")
def test_a_nota_do_servidor_e_a_das_regras_do_navegador():
    entrada = [{"linhas": [VO.linha_contrato(w, d) for w in ts], "det": {"subtarefas": d["subtarefas"], "recursos": d["recursos"]},
                "pend": n} for _f, ts, d, n in CENAS]
    r = subprocess.run(["node", "-e", NODE, str(REGRAS)], input=json.dumps(entrada), capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    js = json.loads(r.stdout)
    py = [VN.avaliar(ts, d, n) for _f, ts, d, n in CENAS]
    for (folio, *_), a, b in zip(CENAS, py, js):
        assert {k: a["crit"][k]["st"] for k in a["crit"]} == {k: b["crit"][k]["st"] for k in b["crit"]}, folio
        assert {k: a["crit"][k]["msg"] for k in a["crit"]} == {k: b["crit"][k]["msg"] for k in b["crit"]}, folio
        assert (a["nota"], a["classe"], a["faltas"], a["pend"]) == (b["nota"], b["classe"], b["faltas"], b["pend"]), folio
    # as cenas passam pelas três letras, pelas quatro situações e por pendência com e sem registro
    assert {x["classe"] for x in py} == {"A", "B", "C"}
    assert {c["st"] for x in py for c in x["crit"].values()} == {"ok", "pa", "no", "na"}
    assert (py[1]["crit"]["pend"]["st"], py[2]["crit"]["pend"]["st"]) == ("no", "ok") and any(x["pend"] for x in py)


def test_sem_a_leitura_da_os_nao_ha_nota_e_a_conta_fica_guardada(monkeypatch):
    folio, ts, det, _n = CENAS[0]
    assert VN.da_os(folio, ts) is None                      # dado pela metade não vira nota menor que a verdadeira
    VO._DET[folio] = det
    contas = []
    original = VN.avaliar
    monkeypatch.setattr(VN, "avaliar", lambda *a, **k: contas.append(1) or original(*a, **k))
    a = VN.da_os(folio, ts)
    assert a["classe"] == "A" and VN.da_os(folio, list(ts)) is a and len(contas) == 1      # a mesma tarefa e a mesma leitura
    VN.da_os(folio, [dict(ts[0])])
    assert len(contas) == 2                                 # a fila relida traz outra tarefa: refaz
    VO._DET[folio] = dict(det)
    VN.da_os(folio, [ts[0]])
    assert len(contas) == 3                                 # a leitura nova também


def test_o_aquecimento_faz_a_nota_da_fila_e_esquece_a_os_que_saiu(app):
    for f, ts, det, _n in CENAS[:3]:
        VO._DET[f] = det
    regras_app._FILA_CACHE.update(linhas=[w for _f, ts, _d, _n in CENAS[:3] for w in ts])
    assert VN.aquecer(app) == 3 and set(VN._GUARDADA) == {"100", "101", "102"}
    regras_app._FILA_CACHE.update(linhas=CENAS[0][1])
    assert VN.aquecer(app) == 1 and set(VN._GUARDADA) == {"100"}


def test_o_retrato_diz_se_a_os_mudou_depois_da_decisao():
    folio, ts, det, _n = CENAS[0]
    sem_leitura = VN.retrato(folio, ts)
    VO._DET[folio] = det
    com = VN.retrato(folio, ts)
    assert not VN.mudou(com, VN.retrato(folio, [dict(w) for w in ts]))
    assert not VN.mudou(sem_leitura, com)                   # a leitura que chegou depois da decisão não é o técnico mexendo
    assert VN.mudou(com, VN.retrato(folio, [{**ts[0], "note": RELATO + " Foto anexada."}]))
    VO._DET[folio] = {**det, "anexos": 5, "por_tarefa": {"1": 5}}
    assert VN.mudou(com, VN.retrato(folio, ts))             # mais fotos
    assert not VN.mudou(None, com)                          # a decisão antiga, sem retrato, não volta sozinha


def test_o_pedaco_do_indice_de_falhas_so_tem_as_palavras_da_os():
    regras_app._FILA_CACHE.update(linhas=[_w("100", description="Corretiva fusível", **FALHA), _w("101", description="Troca do ventilador")])
    idx = VN.indice_de_falha([_w("300", description="Fusível da string")])
    assert idx == {"fusivel": {"Elétrica|Fusível queimado|Monitoramento de Condição Online (MCO)": 1}}


@pytest.mark.parametrize("texto,tipo", [("Comprar o fusível de 15 A", "Material"), ("Retorno sobre a vaga", "Outro")])
def test_o_tipo_da_pendencia_escrita_a_mao(texto, tipo):
    assert VN.tipo_da_pendencia(texto) in VR.TIPOS and (tipo == "Outro") == (VN.tipo_da_pendencia(texto) == "Outro")
