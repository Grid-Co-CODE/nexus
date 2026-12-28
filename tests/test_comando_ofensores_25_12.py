"""A frase e os ofensores do prontuário, calculados pelo Nexus (25/12/2026).

Levi, sobre o Nexus IA Insights: "ele fala muito de dado, só que ele não dá o direcionamento resumido [...] Poderia ser
assim, a usina está com a meta mês 42%, em PR 80%, por causa disso, principais ofensores. Aí diz o que está parado em
ocorrências, quais são as tarefas atrasadas, o que está fora, o que de string está fora, o que de tracker está parado".
A frase da IA daquele dia errava a causa (dizia "1 inversor desligado" onde havia uma string fora): por isso quem diz a
relação entre a meta e o PR é a conta, e não a IA. Os números são os da usina daquele dia, com nomes inventados."""
from datetime import date

from nexus.comando import ofensores as OF

HOJE = date(2026, 12, 25)
IPOA = [8.51, 3.16, 4.72, 6.34, 1.97, 2.11, 3.98, 3.29, 1.13, 5.50]
GER = [37.5, 17.8, 27.8, 34.0, 12.6, 12.8, 21.8, 18.2, 6.5, 28.2, 5.2, 5.4, 14.0, 5.0, 5.1, 16.4, 18.6, 10.8, 8.3, 18.0]


def _serie(ipoa=IPOA, ger=GER, meta=38.71, ipoa_meta=8.65):
    return [{"dia": i + 1, "geracao_kwh": g * 1000, "meta_kwh": meta * 1000, "ipoa": ipoa[i] if i < len(ipoa) else None,
             "ipoa_meta": ipoa_meta, "pr": None, "pr_meta": None} for i, g in enumerate(ger)]


def _med(meta=("42%", "critico"), pr=("80,1%", "ok"), disp=("—", "neutro")):
    return [{"chave": "meta", "txt": meta[0], "cls": meta[1], "sub": ""},
            {"chave": "pr", "txt": pr[0], "cls": pr[1], "sub": "previsto 78,1%"},
            {"chave": "disp", "txt": disp[0], "cls": disp[1], "sub": "46,0 h paradas" if disp[0] != "—" else ""}]


def _st(**k):
    base = {"inversores": [{"inversor": "Inversor 2.8", "n": 1, "strings": ["Ipv15"], "desde": "01/12 07:00", "perda": "1.059,3 kWh"}],
            "trackers": [{"tracker": f"TRK{n}", "desde": "", "cronico": False} for n in (12, 14, 17, 29, 4)],
            "mes": {"strings": 10, "inversores": 2, "trackers": 268, "perda": "", "perda_strings": 1119.0,
                    "perda_trackers": 50720.0, "por_tracker": {"TRK17": 3019.0, "TRK14": 1902.0, "TRK4": 1859.0, "TRK12": 10.0}}}
    return dict(base, **k)


def _conta(serie=None, med=None, st="padrao", x=None, u=None, **k):
    u = {"meta": {}, "manutencao": {"atrasadas": 79, "atrasadas_os": 10, "maior_atraso": 60, "os_abertas": 14}, **(u or {})}
    x = {"usina": "Usina X", "tipologia": "Tracker", "mwp": 6.7, "estado": "normal", "os_cos": [], "os_abertas": 14, **(x or {})}
    return OF.calcular(u, x, _med() if med is None else med, _st() if st == "padrao" else st,
                       _serie() if serie is None else serie, HOJE, **k)


def _cel(r, chave):
    return next((c for c in r["celulas"] if c["chave"] == chave), None)


# ── a frase ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_pr_bom_e_meta_baixa_com_pouco_sol_a_causa_e_o_sol_ate_o_ultimo_dia_com_leitura():
    assert OF.plana(_conta()["frase"]) == (
        "A usina está com meta do mês em 42% e PR em 80,1%, até 20/12. O PR está bom e a meta está baixa porque faltou sol: "
        "até 10/12 veio 47% da irradiação prevista. Desde 11/12 a irradiação está sem leitura, e a geração caiu de 56% para "
        "28% da meta.")


def test_a_frase_da_tela_e_a_mesma_leitura_numa_linha():
    """O visual que o Levi escolheu ("usina ao lado"): a meta, o PR e a causa. O quanto de sol veio, a perda e o previsto
    são das células logo embaixo, e a frase inteira continua indo para a IA."""
    def r(**k):
        return OF.plana(_conta(**k)["resumo"])
    sol = _serie(ipoa=[8.6] * 20)
    ini = "Meta do mês em 42% e PR em 80,1%, até 20/12: "
    assert r() == ini + ("o PR está bom, e a meta está baixa porque faltou sol. Desde 11/12, sem leitura de irradiação, a "
                         "geração caiu de 56% para 28% da meta.")
    assert r(serie=_serie(ipoa=[4.0] * 20), med=_med(pr=("60,0%", "critico"))) == (
        "Meta do mês em 42% e PR em 60,0%, até 20/12: faltou sol e a usina rendeu menos que o previsto.")
    assert r(serie=sol, med=_med(pr=("60,0%", "critico"))).endswith(": não foi falta de sol, a usina rendeu menos que o previsto.")
    assert r(serie=sol, med=_med(meta=("101%", "ok"))).endswith("até 20/12: os dois dentro do esperado.")
    assert r(serie=sol, med=_med(meta=("101%", "ok"), pr=("60,0%", "alerta"))).endswith(
        ": a meta está em dia, mas a usina rendeu menos que o previsto.")
    assert "o que segura a meta é a disponibilidade em 83,0% (46,0 h paradas)." in r(
        serie=sol, med=_med(meta=("85%", "critico"), disp=("83,0%", "critico")))
    # 94% da meta com 99,0% de disponibilidade: um ponto parado não explica os seis que faltam
    assert "disponibilidade" not in r(serie=sol, med=_med(meta=("94%", "alerta"), disp=("99,0%", "alerta")))
    assert r(serie=sol) == ini + "o PR está bom e não foi falta de sol."
    assert "não dá para dizer se faltou sol." in r(serie=_serie(ipoa=[]), med=_med(pr=("—", "neutro")))
    assert "**42%**" in _conta()["resumo"] and "**faltou sol**" in _conta()["resumo"]
    # a geração que subiu no trecho sem irradiação não muda nada para quem lê: não entra (a frase da IA a diz)
    subiu = dict(ger=[10.0] * 10 + [30.0] * 10)
    assert "Desde" not in r(serie=_serie(**subiu)) and "subiu" in OF.plana(_conta(serie=_serie(**subiu))["frase"])


def test_o_pr_negativo_vai_para_a_conferencia():
    """25/12/2026, lendo a frase das 147 usinas: uma tinha PR de -7497,2%, e a tela dizia que ela "rendeu menos"."""
    r = _conta(u={"meta": {"prod_kwh": 300000, "meta_kwh": 590000, "atingimento": 51, "pr": -7497.2, "pr_meta": 78,
                           "ipoa": None, "ipoa_meta": 80, "dias_cob": 24}}, med=_med(pr=("-7497,2%", "critico")))
    assert "em conferência pela Performance: PR de -7.497,2% é impossível" in OF.plana(r["resumo"]) and "rendeu" not in r["resumo"]


def test_a_nota_da_celula_e_uma_linha_e_a_os_e_clicavel():
    r = _conta(x={"os_cos": [{"grupo": "critico", "motivo": "Inversor em falha", "ha": "há 3 dias", "os": "20494"}],
                  "estado": "critico"})
    assert "MWh perdidos no mês" in OF.nota(_cel(r, "trackers")) and "TRK" not in OF.nota(_cel(r, "trackers"))
    assert OF.nota({"chave": "sol", "sub": "até 20/12", "perda": ""}, "20/12") == ""        # o dia já está na frase
    assert OF.nota({"chave": "sol", "sub": "até 10/12, depois sem leitura", "perda": ""}, "20/12") == "até 10/12, depois sem leitura"
    cos = str(OF.nota(_cel(r, "cos")))
    assert 'data-pu-os="20494"' in cos and "OS <button" in cos and "Inversor em falha" in cos
    # a linha que não cabe fica só com a perda; a que cabe diz o inversor
    st = {"chave": "strings", "sub": "Inversor 2.8", "perda": "1,1 MWh perdido no mês"}
    assert OF.nota(st) == "Inversor 2.8; 1,1 MWh perdido no mês"
    assert OF.nota(dict(st, sub="Inversor 2.4, Inversor 2.8, Inversor 2.2 e mais 5")) == "1,1 MWh perdido no mês"
    assert OF.nota({"chave": "sol", "sub": "em 14 dias com leitura, até 21/12, depois sem leitura", "perda": ""}) == (
        "até 21/12, depois sem leitura")
    assert "&lt;b&gt;" in str(OF.nota({"chave": "cos", "sub": "<b>x</b>", "perda": ""}))


def test_o_que_pesa_na_frase_abre_a_performance_e_o_resto_sai_escapado():
    h = str(OF.html("A **meta em 42%** < 97% & só"))
    assert h == 'A <a href="#pu-perf" data-pu-abre="perf">meta em 42%</a> &lt; 97% &amp; só'
    assert "**meta do mês em 42%**" in _conta()["frase"] and "**faltou sol**" in _conta()["frase"]


def test_o_sol_veio_e_o_pr_esta_baixo_a_usina_rendeu_menos_e_diz_a_maior_perda_medida():
    r = _conta(serie=_serie(ipoa=[8.6] * 20), med=_med(meta=("70%", "critico"), pr=("60,0%", "critico")))
    t = OF.plana(r["frase"])
    assert "Os dois estão baixos porque a usina rendeu menos que o previsto: veio 99% da irradiação prevista, e o PR previsto era 78,1%." in t
    assert "A maior perda medida é a dos trackers parados, com 50,7 MWh no mês." in t
    assert "faltou sol" not in t


def test_faltou_sol_e_o_pr_tambem_esta_baixo_sao_as_duas_causas():
    t = OF.plana(_conta(med=_med(pr=("60,0%", "critico")))["frase"])
    assert "faltou sol e a usina rendeu menos que o previsto" in t and "Até 10/12 veio 47%" in t and "PR previsto era 78,1%" in t


def test_meta_e_pr_dentro_do_esperado():
    t = OF.plana(_conta(serie=_serie(ipoa=[8.6] * 20), med=_med(meta=("101%", "ok")))["frase"])
    assert t == "A usina está com meta do mês em 101% e PR em 80,1%, até 20/12. Os dois estão dentro do esperado."


def test_a_meta_foi_batida_com_o_pr_baixo():
    t = OF.plana(_conta(serie=_serie(ipoa=[9.6] * 20), med=_med(meta=("101%", "ok"), pr=("60,0%", "alerta")))["frase"])
    assert "A meta está em dia, mas a usina rendeu menos que o previsto: veio 111% da irradiação prevista, e o PR previsto era 78,1%" in t


def test_o_pr_quase_no_previsto_nao_e_render_menos():
    """A Iramaia II de 25/12/2026: PR de 72,9% contra 73,0% previsto não é "rendeu menos"; a Cedro 1, 73,1% contra 75,4%,
    rendeu "um pouco menos"."""
    def frase(pr):
        return OF.plana(_conta(serie=_serie(ipoa=[8.6] * 20), med=_med(meta=("101%", "ok"), pr=(pr, "alerta")))["frase"])
    assert "Os dois estão dentro do esperado." in frase("78,0%") and "rendeu um pouco menos que o previsto" in frase("76,0%")
    assert "a usina rendeu menos que o previsto" in frase("75,0%")


def test_a_celula_so_diz_falta_de_sol_quando_a_meta_esta_baixa():
    # a Vargem Grande 1: 86% do sol previsto com 130% da meta
    assert _cel(_conta(med=_med(meta=("130%", "ok"))), "sol")["rot"] == "Sol"


def test_uma_tarefa_por_os_nao_repete_o_numero():
    def os_(n, em):
        c = _cel(_conta(u={"manutencao": {"atrasadas": n, "atrasadas_os": em, "maior_atraso": 16}}), "os")
        return c["valor"], c["sub"]
    assert os_(2, 2) == ("2", "a mais antiga há 16 dias") and os_(1, 1) == ("1", "há 16 dias")


def test_sem_nenhuma_leitura_de_irradiacao_nao_se_diz_que_faltou_sol():
    t = OF.plana(_conta(serie=_serie(ipoa=[]), med=_med(pr=("—", "neutro")))["frase"])
    assert "sem leitura de irradiação" in t and "não dá para dizer se faltou sol" in t and "faltou sol:" not in t
    assert "PR sem dado" in t


def test_o_sol_veio_o_pr_esta_bom_e_a_meta_esta_baixa_aponta_a_disponibilidade_quando_ela_caiu():
    t = OF.plana(_conta(serie=_serie(ipoa=[8.6] * 20), med=_med(meta=("85%", "critico"), disp=("83,0%", "critico")))["frase"])
    assert "não foi falta de sol" in t and "disponibilidade em 83,0% (46,0 h paradas)" in t


def test_o_numero_impossivel_vai_para_a_conferencia_da_performance_e_ninguem_da_a_causa():
    r = _conta(u={"meta": {"prod_kwh": 195100, "meta_kwh": 244000, "atingimento": 80, "pr": 255.0, "pr_meta": 80, "ipoa": 23.9,
                           "ipoa_meta": 80, "dias_cob": 16}}, x={"mwp": 3.2}, med=_med(meta=("80%", "critico"), pr=("255,0%", "ok")))
    t = OF.plana(r["frase"])
    assert "em conferência pela Performance" in t and "faltou sol" not in t and "PR está bom" not in t


def test_sem_a_performance_do_mes_nao_ha_frase_pronta():
    assert _conta(serie=[], med=_med(meta=("—", "neutro"), pr=("—", "neutro")))["frase"] == ""


# ── os ofensores ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_as_cinco_celulas_na_ordem_com_o_numero_de_agora_e_a_perda_do_mes():
    r = _conta()
    assert [c["chave"] for c in r["celulas"]] == ["sol", "trackers", "strings", "cos", "os"]
    assert (_cel(r, "sol")["rot"], _cel(r, "sol")["valor"], _cel(r, "sol")["sub"]) == (
        "Falta de sol", "47% do previsto", "até 10/12, depois sem leitura")
    t = _cel(r, "trackers")
    # os nomes na ordem da perda do mês (o maior primeiro), três na tela e o resto na conta
    assert (t["valor"], t["sub"], t["perda"]) == ("5 agora", "TRK17, TRK14, TRK4 e mais 2", "50,7 MWh perdidos no mês")
    s = _cel(r, "strings")
    assert (s["valor"], s["sub"], s["perda"]) == ("1 agora", "Inversor 2.8", "1,1 MWh perdido no mês")
    assert (_cel(r, "cos")["valor"], _cel(r, "cos")["sub"]) == ("Nada parado", "nenhuma aberta no COS")
    assert (_cel(r, "os")["valor"], _cel(r, "os")["sub"]) == ("79 em 10 OS", "a mais antiga há 60 dias")


def test_usina_sem_tracker_nao_tem_a_celula_dos_trackers():
    r = _conta(x={"tipologia": "Solo fixo"}, st=_st(trackers=[], mes={"strings": 0, "trackers": 0, "perda_strings": 0, "perda_trackers": 0}))
    assert _cel(r, "trackers") is None and len(r["celulas"]) == 4


def test_a_fonte_que_nao_abriu_diz_sem_leitura_e_nunca_zero():
    r = _conta(st=None, x={"estado": "sem_leitura", "os_abertas": None})
    for chave in ("trackers", "strings", "cos", "os"):
        assert _cel(r, chave)["valor"] == "Sem leitura"


def test_a_ocorrencia_parada_diz_o_motivo_e_a_falha_de_comunicacao_nao_e_parada():
    par = {"grupo": "atencao", "motivo": "Inversor em falha", "ha": "há 3 h", "os": "12345", "os_rotulo": "OS 12345"}
    com = {"grupo": "sem_com", "motivo": "Falha de comunicação", "ha": "há 2 dias", "os": ""}
    c = _cel(_conta(x={"os_cos": [par, com]}), "cos")
    assert c["valor"] == "1 parada agora" and c["sub"] == "Inversor em falha há 3 h, OS 12345"
    c = _cel(_conta(x={"os_cos": [com]}), "cos")
    assert c["valor"] == "Nada parado" and c["sub"] == "1 sem comunicação"


def test_nada_atrasado_e_nada_fora_dizem_nenhuma():
    r = _conta(u={"manutencao": {"atrasadas": 0, "atrasadas_os": 0, "maior_atraso": None}},
               st=_st(inversores=[], trackers=[], mes={"strings": 0, "trackers": 0, "perda_strings": 0, "perda_trackers": 0}))
    assert _cel(r, "os")["valor"] == "Nenhuma" and _cel(r, "strings")["valor"] == "Nenhuma"
    assert _cel(r, "trackers")["valor"] == "Nenhum" and _cel(r, "trackers")["perda"] == ""


def test_as_linhas_do_dossie_levam_a_frase_pronta_e_os_ofensores():
    r = _conta()
    ls = OF.linhas_do_dossie(r)
    assert ls[0] == OF.MARCA + OF.plana(r["frase"]) and "**" not in "\n".join(ls)
    assert any(l.startswith("  - Trackers parados: 5 agora; TRK17") for l in ls)
    assert OF.da_marca("\n".join(["# Dossiê"] + ls)) == OF.plana(r["frase"])
    assert OF.da_marca("# Dossiê sem a linha") == ""


# ── o "agora" das strings e dos trackers ─────────────────────────────────────────────────────────────────────────────
def test_o_em_aberto_do_mes_que_ja_fechou_nao_esta_parado_agora():
    """O episódio aberto no fim de novembro fica "em aberto" para sempre na folha de novembro; se seguiu, dezembro abre
    um igual. Medido em 25/12/2026: 394 trackers contavam como parados agora só pela folha de novembro."""
    from nexus.comando import prontuario as PR
    ep = {"strings": [{"mes": "2026-11", "inversor": "Inversor 1", "string": "3", "saiu": "2026-11-20 06:00", "situacao": "em aberto",
                       "perda_kwh": 9, "vigente": False}],
          "trackers": [{"mes": "2026-11", "tracker": "TRK1", "parou": "2026-11-20 06:00", "situacao": "em aberto", "perda_kwh": 5, "vigente": False},
                       {"mes": "2026-12", "tracker": "TRK2", "parou": "2026-12-20 06:00", "situacao": "em aberto", "perda_kwh": 7, "vigente": True},
                       {"mes": "2026-12", "tracker": "TRK2", "parou": "2026-12-02 06:00", "voltou": "2026-12-03 06:00", "situacao": "voltou a girar",
                        "perda_kwh": 100, "vigente": True}]}
    st = PR.strings_trackers(ep, HOJE)
    assert [t["tracker"] for t in st["trackers"]] == ["TRK2"] and st["inversores"] == []
    assert st["mes"]["perda_trackers"] == 107 and st["mes"]["por_tracker"] == {"TRK2": 107} and st["mes"]["perda_strings"] == 0


def test_a_os_vinculada_na_tela_strings_e_trackers_acompanha_o_inversor():
    from nexus.comando import prontuario as PR
    ep = {"strings": [{"mes": "2026-12", "inversor": "Inversor 1", "string": s, "saiu": "2026-12-20 06:00", "situacao": "em aberto",
                       "perda_kwh": 9, "vigente": True} for s in ("3", "4")], "trackers": []}
    # sem a leitura dos vínculos não se sabe: nunca "sem OS"
    assert PR.strings_trackers(ep, HOJE)["inversores"][0]["os"] is None
    # a OS da falha de antes (a que já voltou) não é a desta
    ep["vinculos"] = {("strings", "Inversor 1"): [(20261220, 20170), (20261221, 20170), (20261201, 9418)]}
    assert PR.strings_trackers(ep, HOJE)["inversores"][0]["os"] == ["20170"]
    assert PR.strings_trackers(dict(ep, vinculos={}), HOJE)["inversores"][0]["os"] == []
