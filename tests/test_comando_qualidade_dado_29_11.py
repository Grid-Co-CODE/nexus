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


def test_conferir_o_dado_e_da_performance_nao_do_supervisor():
    """09/12/2026, o Insights da Nobres 1 (Levi): "Pode tirar essas observações de 'Conferir geração', 'conferir PR' e
    'Conferir irradiação'. Isso é um problema da performance e não do supervisor". Até então (29/11/2026) a falha
    provável de dado ia no alto do "Tem que fazer" do supervisor; agora o pedido manda NÃO pôr, e o Nexus tira o que vier
    (o da IA e o "Conferir o dado:" que o Nexus punha), nas três listas. O que é do supervisor fica."""
    assert "NÃO ponha item de conferir" in DG.PEDIDO and "o PRIMEIRO item de tem_que_fazer é conferir o dado" not in DG.PEDIDO
    assert not hasattr(DG, "garantir_falha_de_dado")

    def it(t):
        return {"texto": t, "os": "", "os_tipo": "", "destino": None, "ver": "", "pedido": ""}
    sai = ["Conferir a geração e o PR com a Performance: PR de 63,8% contra 87,0% previsto está inconsistente",
           "Conferir o PR de 255,0% e a irradiação medida com a Performance",
           "Conferir o dado: PR de 255,0% é impossível",
           "Verificar a irradiação da estação com a Performance"]
    fica = ["Programar a ronda da usina, sem ronda há 9 dias", "Conferir os extintores vencidos da usina",
            "Cobrar a OS 12811 atrasada há 91 dias"]
    diag = {"situacao": "x", "tem_que_fazer": [it(t) for t in sai[:2] + fica[:2]],
            "pode_fazer": [it(sai[3]), it(fica[2])], "pendente": [it(sai[2])]}
    assert DG.tirar_da_performance(diag) == 4
    assert [x["texto"] for x in diag["tem_que_fazer"]] == fica[:2]
    assert [x["texto"] for x in diag["pode_fazer"]] == [fica[2]] and diag["pendente"] == []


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


def test_o_guardado_de_antes_sai_da_tela_sem_a_conferencia_do_dado():
    """O Insights já guardado (de hoje ou de antes de 09/12/2026, com o "Conferir o dado" do Nexus e o da IA) chega à tela
    sem esses itens: a correção vale na hora, sem esperar o diagnóstico da madrugada."""
    nexus = {"texto": "Conferir o dado: PR de 255,0% é impossível (acima de 100% a usina teria gerado mais que o sol "
                      "entregou)", "os": "", "os_tipo": "", "destino": {"tipo": "ver", "onde": "performance"},
             "ver": "performance", "pedido": ""}
    ia = {"texto": "Conferir a geração e o PR com a Performance: PR de 63,8% contra 87,0% previsto", "os": "",
          "os_tipo": "", "destino": None, "ver": "", "pedido": ""}
    ronda = {"texto": "Programar a ronda da usina, sem ronda há 9 dias", "os": "", "os_tipo": "", "destino": None,
             "ver": "rondas", "pedido": ""}
    d = {"ok": True, "gerado_em": "2026-12-09T00:19:00-03:00", "dia": "2026-12-09",
         "diag": {"situacao": "x", "tem_que_fazer": [nexus, dict(ia), dict(ronda)], "pode_fazer": [], "pendente": []}}
    t = DG.para_tela(d)["diag"]["tem_que_fazer"]
    assert [x["texto"] for x in t] == [ronda["texto"]]
    assert len(d["diag"]["tem_que_fazer"]) == 3          # o guardado não muda: só o que vai à tela
