"""As siglas do campo no Pedir com IA (Levi, 16/12/2026): "estação meteorológica o pessoal chama de ETM. Inversor chamam
de INV. Tracker, TRK [...] Transformador, aí chamam de trafo [...] E quando não entender, tá tudo bem também, pedir para a
pessoa escrever ali." A IA recebe a lista; o Nexus põe a sigla por extenso antes de casar com o catálogo, e o equipamento
que nem a usina conhece vira o pedido de escrever por extenso. O OpenRouter e o Fracttal são de mentira; nomes inventados."""
import datetime as dt

from test_oscreator_pedir_com_ia_15_11 import RESPOSTA, ia  # noqa: F401  (fixture)
from test_oscreator_solic_engenharia import USINA, cli  # noqa: F401  (fixture)

from os_web import solic_ia as IA
from os_web import solic_siglas as SIG


def test_a_sigla_vira_o_nome_por_extenso():
    assert SIG.expandir("INV 2.1") == "inversor 2.1"
    assert SIG.expandir("inv2.1 e TRK15") == "inversor 2.1 e tracker 15"          # colada no número
    assert SIG.expandir("trocar o óleo do trafo 1") == "trocar o óleo do transformador 1"
    assert SIG.expandir("a ETM parou") == "a estação meteorológica parou"
    assert SIG.expandir("DJ do INV 1.1") == "disjuntor do inversor 1.1"
    # o que não é a sigla fica como está: palavra maior, código de ativo, código de usina, MT (também é Mato Grosso)
    assert SIG.expandir("inventário do tracker") == "inventário do tracker"
    assert SIG.expandir("CPP100-INVR2.2") == "CPP100-INVR2.2"
    assert SIG.expandir("TPP100 em MT") == "TPP100 em MT"
    assert SIG.expandir("") == "" and SIG.expandir(None) == ""


def test_o_pedido_leva_a_ia_as_siglas_que_achou():
    assert SIG.achadas("INV 2.1 e o trafo, inv 3") == [("INV", "inversor"), ("trafo", "transformador")]
    assert SIG.achadas("inspeção no inversor 1.1") == []
    assert IA.mensagem("olhar o INV 2.1") == ("olhar o INV 2.1\n\n(Siglas do campo neste pedido: INV = inversor.)")
    assert IA.mensagem("inspeção no inversor 1.1") == "inspeção no inversor 1.1"          # sem sigla, o pedido puro
    sistema = IA.instrucoes("pcm", [], {"Cliente X": [USINA]}, dt.date(2026, 12, 16))
    assert "ETM: estação meteorológica" in sistema and "trafo: transformador" in sistema and "TRK: tracker" in sistema
    assert "escrever por extenso" in sistema                     # a regra do que a IA não entende: perguntar, não chutar


def test_a_ia_que_devolve_a_sigla_ainda_acha_o_ativo(ia):
    ia.resposta["j"] = dict(RESPOSTA, ativo="INV 1.1", tipo="INV")
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "inspeção no INV 1.1 da usina teste 1"}).get_json()
    assert f["ativo"]["id"] == 2 and f["tipo"] == "Inversor" and f["pronta"]
    assert "(Siglas do campo neste pedido: INV = inversor.)" in ia.pedidos[-1]["usuario"]


def test_o_tracker_acha_o_tipo_estrutura_trackers():
    tipos = [{"sigla": "Estrutura Trackers", "nome": "Estrutura Trackers"}, {"sigla": "NCU", "nome": "NCU"},
             {"sigla": "Inversor", "nome": "Inversor"}]
    assert IA.tipo_da_pista("tracker 15", tipos) == "Estrutura Trackers"
    assert IA.tipo_da_pista(SIG.expandir("TRK 15"), tipos) == "Estrutura Trackers"
    assert IA.tipo_da_pista("limpeza dos módulos", tipos) == ""


def test_o_equipamento_que_ninguem_conhece_pede_para_escrever(ia):
    """Levi: "quando não entender, tá tudo bem também, pedir para a pessoa escrever ali"."""
    ia.resposta["j"] = dict(RESPOSTA, ativo="XPTO 2", tipo="")
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "olhar o XPTO 2 da usina teste 1"}).get_json()
    assert f["ativo"] is None and not f["pronta"] and f["avisos"] == []
    assert f["perguntas"] == ['Não entendi o equipamento "XPTO 2": escreva o nome dele por extenso (ex.: inversor 2.1, '
                              'tracker 15, transformador 1).']
    # o mesmo número noutro ativo ("1.1" do Inversor 1.1) não vira opção: a palavra é que não foi entendida
    ia.resposta["j"] = dict(RESPOSTA, ativo="XPTO 1.1", tipo="")
    h = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "olhar o XPTO 1.1 da usina teste 1"}).get_json()
    assert h["ativo"] is None and h["perguntas"][0].startswith('Não entendi o equipamento "XPTO 1.1"')
    assert len(h["perguntas"]) == 1
    # o equipamento que a usina tem, com um número que não existe, segue com o aviso de sempre
    ia.resposta["j"] = dict(RESPOSTA, ativo="inversor 8.2")
    g = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "inversor 8.2 da usina teste 1"}).get_json()
    assert g["avisos"] == ['Ativo "inversor 8.2" não encontrado na Usina Teste 1.']


def test_o_tracker_casa_pelo_numero_que_o_campo_fala():
    """Na prova no catálogo de verdade (16/12/2026) nenhum tracker casava: o número leva no fim o do código da usina
    ("Tracker 15.200" na TIM200) e às vezes o zero à esquerda ("Tracker 01.200"), e o campo diz "TRK 15"."""
    trackers = ["TST200-ETKR15.200 — Tracker 15.200 Marca", "TST200-ETKR01.200 — Tracker 01.200 Marca",
                "TST200-ETKR150.200 — Tracker 150.200 Marca", "TST100-ETKR1.12.100 — Tracker 1.12.100 Marca"]
    assert IA.escolher(SIG.expandir("TRK 15"), trackers)[0] == trackers[0]
    assert IA.escolher(SIG.expandir("trk1"), trackers)[0] == trackers[1]
    assert IA.escolher("tracker 1.12", trackers)[0] == trackers[3]
    assert IA.escolher("tracker 99", trackers)[0] is None
    # o número inteiro continua valendo, e sem o código da usina no nome nada encurta
    assert IA.escolher("tracker 15.200", trackers)[0] == trackers[0]
    assert IA.nota("tracker 15", "Tracker 15.200 Marca") == 0
    assert IA.nota("inversor 2.1", "Inversor 2.3") == 0


def test_o_que_a_ia_nao_entendeu_vem_primeiro(ia):
    ia.resposta["j"] = dict(RESPOSTA, cliente="", usina="", ativo="", faltou='Não entendi "ZZT": pode escrever por extenso?')
    f = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "olhar o ZZT"}).get_json()
    assert f["perguntas"][0] == 'Não entendi "ZZT": pode escrever por extenso?' and len(f["perguntas"]) > 1
    # a outra pergunta da IA só entra quando o Nexus não tem nenhuma (como antes)
    ia.resposta["j"] = dict(RESPOSTA, cliente="", usina="", ativo="", faltou="Qual usina?")
    g = ia.post("/os/api/solic/ia/preencher", json={"setor": "pcm", "texto": "olhar"}).get_json()
    assert "Qual usina?" not in g["perguntas"] and g["perguntas"]
