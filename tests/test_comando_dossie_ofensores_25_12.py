"""O dossiê da usina com a frase pronta, os ofensores, o último dia com dado e a OS de cada string fora (25/12/2026).

O diagnóstico daquele dia dizia "até ontem" com o último dado de cinco dias antes, e não tinha como saber se a string fora
já tinha OS de recomposição (Levi: "se a performance criou uma OS de recomposição de string, aí beleza")."""
from nexus.comando import diagnostico as DG
from nexus.comando import dossie as DS
from nexus.comando import ofensores as OF

OFENS = {"frase": "A usina está com **meta do mês em 42%** e **PR em 80,1%**, até 20/12.", "ult": "20/12",
         "celulas": [{"chave": "strings", "rot": "Strings fora", "valor": "1 agora", "sub": "Inversor 2.8", "perda": "", "abre": "strings"}]}


def _p(**k):
    return {"parecer": {"titulo": "Pede ação agora", "nivel": "critico", "frase": "x"}, "atencao": [], "em_dia": [], "ofensores": OFENS, **k}


def test_a_secao_do_parecer_abre_com_a_frase_pronta_e_traz_os_ofensores():
    ls = DS._parecer(_p(), False)
    assert ls[0] == "- Situação do mês, calculada pelo Nexus: A usina está com meta do mês em 42% e PR em 80,1%, até 20/12."
    assert "  - Strings fora: 1 agora; Inversor 2.8" in ls and OF.da_marca("\n".join(ls)).startswith("A usina está com meta")
    assert DS._parecer(_p(ofensores=None), False)[0].startswith("- Parecer:")


def test_a_janela_da_performance_diz_o_ultimo_dia_com_dado():
    painel = {"perf": {"periodo": "20 de 31 dias", "medidores": []}}
    t = "\n".join(DS._performance({}, {}, {}, _p(painel=painel)))
    assert "até 20/12, o último dia com dado" in t and "até ontem" not in t
    assert "até ontem" in "\n".join(DS._performance({}, {}, {}, {"painel": painel}))        # sem o dia, a regra de sempre
    assert "ÚLTIMO DIA COM DADO" in next(l for l in DS.COMO_LER if "JANELA" in l)


def _st(os_, trk=None):
    return {"inversores": [{"inversor": "Inversor 2.8", "n": 1, "strings": ["Ipv15"], "desde": "01/12 07:00", "perda": "9 kWh", "os": os_}],
            "trackers": [{"tracker": "TRK1", "desde": "", "cronico": False, "os": trk}],
            "mes": {"strings": 1, "inversores": 1, "trackers": 1, "perda": "9 kWh"}}


def _linhas(os_, abertas=("20170",), trk=None):
    return DS._strings({"strings": _st(os_, trk), "os_abertas": list(abertas)})


def test_cada_inversor_com_string_fora_diz_a_os_vinculada():
    def inv(*a, **k):
        return next(l for l in _linhas(*a, **k) if l.startswith("  - Inversor 2.8"))
    assert inv(["20170"]).endswith("; OS vinculada: 20170 (aberta)")
    assert inv(["20170", "9418"]).endswith("; OS vinculada: 20170 (aberta), 9418 (já fechada)")
    assert inv([]).endswith("; OS vinculada: nenhuma")
    assert "OS vinculada" not in inv(None)                                # sem a leitura dos vínculos não se sabe
    assert inv(["20170"], abertas=()).endswith("OS vinculada: 20170")     # sem as OS do dia não se diz fechada
    assert DG.strings_do_dossie("\n".join(_linhas(["20170"]))) == {"total": 1, "por_inversor": [1]}


def test_o_tracker_com_os_vinculada_diz_qual():
    assert any("TRK1 (OS 20170)" in l for l in _linhas([], trk=["20170"]))
    assert any(l.endswith(": TRK1") for l in _linhas([], trk=[]))
