"""A falha provável de DADO no Nexus IA Insights (29/11/2026; `nexus/comando/qualidade_dado.py`).

Levi: "Eu gostaria que também no insight apontasse possíveis falhas de dados, tipo assim, o Guaratinguetá está com uma
meta de 255%. Isso é para ser impossível, né? Então a gente tem que entender qual é o problema aí. Se o cálculo do
registro mestre ali, o kWp está muito baixo, se a geração está muito alta, a gente tem que ter pistas, entendeu? E aí
isso vai dizer no Nexus Insights também, tem que ir pro negócio da usina."

O caso real: a Guaratinguetá 5 em novembro (parcial, 16 de 30 dias) com o PR em 255,0% e a meta em 80%: 195,1 MWh em
3,2 MWp é uma geração normal por kWp, então o número errado é a irradiação medida (a estação meteorológica). O Nexus
confere os números entre si, escreve no dossiê a falha e as pistas, a IA as leva ao Insights e, se não levar, o
Nexus põe o item."""
from nexus.comando import diagnostico as DG
from nexus.comando import qualidade_dado as QD

GUARATINGUETA_5 = {"prod_kwh": 195100, "meta_kwh": 244200, "atingimento": 79.9, "pr": 255.0, "pr_meta": 81.1,
                   "ipoa": 23.9, "ipoa_meta": 92.0, "dias_cob": 16}


def test_o_pr_impossivel_aponta_a_irradiacao():
    f = QD.pistas(GUARATINGUETA_5, 3200)
    assert len(f) == 1 and f[0]["titulo"].startswith("PR de 255,0% é impossível")
    p = " ".join(f[0]["pistas"])
    assert "A geração por kWp está normal (3,8 kWh/kWp por dia)" in p and "3.200 kWp" in p
    assert "A irradiação medida está baixa: 23,9 kWh/m² em 16 dias, 1,5 por dia" in p and "estação meteorológica" in p
    assert "26% da prevista" in p


def test_a_meta_impossivel_aponta_a_meta_ou_a_geracao():
    # a meta pequena para o tamanho da usina: a geração por kWp normal e a meta de 1,0 kWh/kWp por dia
    meta_baixa = {"prod_kwh": 64000, "meta_kwh": 16000, "atingimento": 400.0, "pr": 80.0, "pr_meta": 80.0, "ipoa": 80.0,
                  "dias_cob": 16}
    f = QD.pistas(meta_baixa, 1000)
    assert f[0]["titulo"].startswith("Meta batida em 400,0% é improvável")
    assert any("A meta está baixa para o tamanho da usina (1,0 kWh/kWp por dia" in x for x in f[0]["pistas"])
    # a geração alta demais por kWp: ou somada a mais, ou o kWp do cadastro baixo
    geracao_alta = {"prod_kwh": 160000, "meta_kwh": 64000, "atingimento": 250.0, "pr": 80.0, "pr_meta": 80.0,
                    "ipoa": 80.0, "dias_cob": 16}
    p = " ".join(QD.pistas(geracao_alta, 1000)[0]["pistas"])
    assert "A geração por kWp está alta demais (10,0 kWh/kWp por dia" in p and "potência do cadastro (1.000 kWp) está baixa" in p


def test_a_usina_normal_nao_tem_falha_e_sem_numero_nao_se_inventa():
    normal = {"prod_kwh": 64000, "meta_kwh": 66000, "atingimento": 97.0, "pr": 80.0, "pr_meta": 81.0, "ipoa": 80.0,
              "dias_cob": 16}
    assert QD.pistas(normal, 1000) == []
    assert QD.pistas(None, 1000) == [] and QD.pistas({}, None) == []
    # PR impossível sem a potência no cadastro: a falha sai, com a pista de que falta o kWp
    f = QD.pistas(dict(GUARATINGUETA_5), None)
    assert f and any("Sem a potência no cadastro" in x for x in f[0]["pistas"])


def test_o_dossie_escreve_a_falha_e_as_pistas():
    from nexus.comando import dossie as DS
    linhas = DS._performance({"mwp": 3.2}, {"meta": GUARATINGUETA_5}, {}, {})
    texto = "\n".join(linhas)
    assert "- Possível falha de dado: PR de 255,0% é impossível" in texto
    assert "  - Pista: A irradiação medida está baixa" in texto


def test_o_insights_sempre_traz_a_conferencia_do_dado():
    dossie = "## 3. Performance\n- Possível falha de dado: PR de 255,0% é impossível (acima de 100% a usina teria gerado mais que o sol entregou).\n"
    assert "Possível falha de dado" in DG.PEDIDO
    # a IA esqueceu: o Nexus põe o item no alto do "Tem que fazer", com o Visualizar da Performance
    diag = {"situacao": "Usina em dia.", "tem_que_fazer": [{"texto": "Programar a ronda", "os": "", "os_tipo": "",
                                                            "destino": None, "ver": "", "pedido": ""}],
            "pode_fazer": [], "pendente": []}
    assert DG.garantir_falha_de_dado(diag, dossie) is True
    t = diag["tem_que_fazer"][0]
    assert t["texto"].startswith("Conferir o dado: PR de 255,0% é impossível") and t["ver"] == "performance"
    # a IA já disse: nada muda
    diag2 = {"situacao": "x", "tem_que_fazer": [{"texto": "Conferir o dado da irradiação com a Performance", "os": "",
                                                 "os_tipo": "", "destino": None, "ver": "", "pedido": ""}],
             "pode_fazer": [], "pendente": []}
    assert DG.garantir_falha_de_dado(diag2, dossie) is False and len(diag2["tem_que_fazer"]) == 1
    # sem falha no dossiê, nada
    assert DG.garantir_falha_de_dado(diag2, "## 3. Performance\n- PR: 80%\n") is False


def test_a_meta_do_mes_leva_a_irradiacao(monkeypatch):
    from nexus.campo import responsaveis as R
    from nexus.campo import visao
    linhas = [{"mes_id": 202611, "usina": "Alfa", "prod_kwh": 100, "meta_kwh": 120, "atingimento_pct": 83.3,
               "pr_pct": 80.0, "pr_meta_pct": 81.0, "ipoa_kwh_m2": 90.5, "ipoa_meta_kwh_m2": 95.0,
               "dias_cobertos_qtd": 16, "dias_mes_qtd": 30}]
    monkeypatch.setattr(visao, "_livro", lambda livro, aba: linhas)

    class Nomes:
        def usina(self, nome):
            return (1, "nome") if nome == "Alfa" else (None, None)
    out, _info = R.metas(Nomes(), 202611)
    assert out[1]["ipoa"] == 90.5 and out[1]["ipoa_meta"] == 95.0


def test_a_conferencia_do_dado_nao_se_repete():
    """29/11/2026, o 1º Insights da Guaratinguetá 5 com a falha: a IA pôs "Conferir o PR de 255,0% e a irradiação medida
    com a Performance" e o Nexus pôs também "Conferir o dado: PR de 255,0% é impossível", porque o item da IA não tinha a
    palavra "dado". O item da IA que fala do mesmo número (255) já cobre a falha; e na tela o item do Nexus que ficou
    repetido no guardado sai."""
    dossie = "- Possível falha de dado: PR de 255,0% é impossível (acima de 100% a usina teria gerado mais que o sol entregou).\n"
    ia = {"texto": "Conferir o PR de 255,0% e a irradiação medida com a Performance: a irradiação está em 22% da prevista.",
          "os": "", "os_tipo": "", "destino": None, "ver": "", "pedido": ""}
    diag = {"situacao": "x", "tem_que_fazer": [dict(ia)], "pode_fazer": [], "pendente": []}
    assert DG.garantir_falha_de_dado(diag, dossie) is False and len(diag["tem_que_fazer"]) == 1
    # o guardado de antes da correção, com os dois: a tela mostra só o da IA
    nexus = {"texto": "Conferir o dado: PR de 255,0% é impossível (acima de 100% a usina teria gerado mais que o sol "
                      "entregou)", "os": "", "os_tipo": "", "destino": {"tipo": "ver", "onde": "performance"},
             "ver": "performance", "pedido": ""}
    d = {"ok": True, "gerado_em": "2026-11-29T01:00:00-03:00", "dia": "2026-11-29",
         "diag": {"situacao": "x", "tem_que_fazer": [nexus, dict(ia)], "pode_fazer": [], "pendente": []}}
    t = DG.para_tela(d)["diag"]["tem_que_fazer"]
    assert [x["texto"][:15] for x in t] == ["Conferir o PR d"]
