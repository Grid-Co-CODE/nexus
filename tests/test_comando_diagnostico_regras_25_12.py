"""As regras do Levi sobre o que vai em cada lista do Nexus IA Insights (25/12/2026), aplicadas pelo Nexus depois da IA.

"Essa parte de verificar string fora do inversor é um trabalho da performance [...] se a performance criou uma OS de
recomposição de string, aí beleza [...] seria direcionar a equipe [...] Aí dá para colocar essa parte do verificar string
como pendente para os outros [...] solicitar à performance"; "se a engenharia já estiver acompanhando, show de bola [...]
Se não, aí ele poderia [...] solicitar à engenharia". E os erros que o dossiê daquele dia desmentia: o chamado que esperava
o supervisor saiu como "aguardando o fabricante", a parada de 02/11 já normalizada saiu como pendente e a mesma OS saiu em
duas listas."""
from nexus.comando import diagnostico as DG
from nexus.comando import diagnostico_regras as RG

SETORES = [{"setor_id": 7, "nome": "Performance", "temas": [{"tema_id": "p0", "nome": "Análise de geração e PR"}, {"tema_id": "p1", "nome": "Verificação de ativo"}]},
           {"setor_id": 9, "nome": "Engenharia", "temas": [{"tema_id": "e1", "nome": "Análise de recorrência de falha"}]},
           {"setor_id": 13, "nome": "Chamados", "temas": []}]

DOSSIE = """# Dossiê da usina Exemplo

## 1. Identificação

- Usina: Exemplo
- Código: EXP100

## 2. Parecer e o que pede atenção

- Situação do mês, calculada pelo Nexus: A usina está com meta do mês em 42% e PR em 80,1%, até 20/12. O PR está bom.

## 4. COS

- Agora (hoje, a fotografia do COS neste momento): nenhuma ocorrência aberta.

As 2 mais recentes:
| Início | Tipo | Tempo fora | A geração parou | Voltou em | OS | Fora do escopo de O&M |
| --- | --- | --- | --- | --- | --- | --- |
| 02/11 06:00 | Inversor em falha (atenção) | 5 h | sim | 02/11 11:00 | 18280 | não |
| 14/10 12:10 | Inversor desligado (atenção) | 1 h 40 min | sim | 14/10 13:50 | 18670 | não |

## 5. OS e manutenção

- OS abertas: 3
- OS 16343; há 60 d · handover
- OS 18670; "[Tracker 4.100] - Verificação de Tracker Parado"; corretiva · Tracker 4.100 · atrasada há 46 d

## 6. Engenharia

- Ativos com sinal de falha nos últimos 30 dias: 0 em crítico, 2 em atenção e 1 só em monitoramento
  - Tracker 4.100 Brametal (EXP100-ETKR4.100), Tracker [atenção]: 2 falhas em 7 dias; falhas em 30 dias: 2; em 7 dias: 2
  - Tracker 14.100 Brametal (EXP100-ETKR14.100), Tracker [atenção]: 2 falhas em 7 dias; falhas em 30 dias: 2; em 7 dias: 2
  - Cabine 1 (EXP100-CABN1), Cabine [em dia]: 1 falha; falhas em 30 dias: 1; em 7 dias: 0
- Ativos em acompanhamento pela Engenharia: nenhum nesta usina.

## 8. Strings e trackers

- Strings fora agora: 1, em 1 inversores
  - Inversor 2.8: 1 strings (Ipv15), fora desde 01/12 07:00, perda até agora 1.059,3 kWh; OS vinculada: nenhuma

## 9. Chamados de garantia

- Chamados abertos: 1

| OS | Equipamento | Fabricante | Componente | Situação | Aberto há | Status no fabricante |
| --- | --- | --- | --- | --- | --- | --- |
| 19984 | Estrutura Trackers | Brametal | Estrutura Trackers | aberto | 36 dias | Aguardando retorno do Supervisor |

## 10. Rondas e zeladoria
"""


def _i(texto, os_="", destino=None, ver="", **k):
    return {"texto": texto, "os": os_, "os_tipo": "os" if os_ else "", "destino": destino, "ver": ver, "pedido": "", **k}


def _diag(tem=(), pode=(), pend=()):
    return {"situacao": "A usina tem 1 inversor desligado agora.", "situacao_os": {}, "tem_que_fazer": list(tem),
            "pode_fazer": list(pode), "pendente": list(pend)}


def _textos(d, lista):
    return [x["texto"] for x in d[lista]]


def test_a_frase_da_ia_da_lugar_a_calculada_pelo_nexus():
    d = _diag()
    RG.aplicar(d, DOSSIE, SETORES)
    assert d["situacao"] == "A usina está com meta do mês em 42% e PR em 80,1%, até 20/12. O PR está bom."
    # o dossiê sem a frase pronta (sem a performance do mês): fica a da IA
    d = _diag()
    RG.aplicar(d, "# Dossiê\n", SETORES)
    assert d["situacao"] == "A usina tem 1 inversor desligado agora."


def test_string_fora_sem_os_sai_do_supervisor_e_vai_para_a_performance():
    d = _diag(tem=[_i("Verificar a string fora do Inversor 2.8 (Ipv15), parada desde 01/12, com perda de 1.059,3 kWh.", ver="performance")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert not any("string" in t.lower() for t in _textos(d, "tem_que_fazer") + _textos(d, "pode_fazer"))
    s = [x for x in d["pendente"] if "string" in x["texto"].lower()]
    assert len(s) == 1 and s[0]["texto"] == "String fora no Inversor 2.8, ainda sem OS de recomposição: Ipv15 fora desde 01/12"
    assert s[0]["destino"] == {"tipo": "pedir", "setor_id": 7, "setor": "Performance", "tema_id": "p1", "tema": "Verificação de ativo"}
    assert "Exemplo (EXP100)" in s[0]["pedido"] and "Inversor 2.8" in s[0]["pedido"] and s[0]["ver"] == ""


def test_string_com_os_de_recomposicao_aberta_e_direcionar_a_equipe():
    dossie = DOSSIE.replace("OS vinculada: nenhuma", "OS vinculada: 20170 (aberta)")
    d = _diag(pend=[_i("String fora no Inversor 2.8 aguardando a Performance")])
    RG.aplicar(d, dossie, SETORES)
    assert "Direcionar a equipe para a recomposição de string: OS 20170, Inversor 2.8" in _textos(d, "tem_que_fazer")
    assert not any("string" in t.lower() for t in _textos(d, "pendente"))
    # a IA já disse, com a OS: não se repete
    d = _diag(tem=[_i("Cobrar a equipe pela OS 20170, recomposição de string do Inversor 2.8", "20170")])
    RG.aplicar(d, dossie, SETORES)
    assert sum("string" in t.lower() for t in _textos(d, "tem_que_fazer")) == 1


def test_os_de_recomposicao_aberta_e_nao_vinculada_tambem_vale():
    dossie = DOSSIE.replace('"[Tracker 4.100] - Verificação de Tracker Parado"; corretiva · Tracker 4.100',
                            '"[Inversor 2.8] - Recomposição de String"; corretiva · Inversor 2.8')
    d = _diag()
    RG.aplicar(d, dossie, SETORES)
    assert any("recomposição de string: OS 18670" in t for t in _textos(d, "tem_que_fazer"))


def test_a_os_ja_fechada_nao_serve_e_a_performance_e_chamada():
    d = _diag()
    RG.aplicar(d, DOSSIE.replace("OS vinculada: nenhuma", "OS vinculada: 20170 (já fechada)"), SETORES)
    assert any("a OS 20170 já fechou e a string segue fora" in t for t in _textos(d, "pendente"))


def test_sem_saber_dos_vinculos_nao_se_afirma_que_nao_ha_os():
    d = _diag(tem=[_i("Verificar a string fora do Inversor 2.8")])
    RG.aplicar(d, DOSSIE.replace("; OS vinculada: nenhuma", ""), SETORES)
    t = " ".join(_textos(d, "pendente"))
    assert "String fora no Inversor 2.8: Ipv15 fora desde 01/12" in t and "sem OS" not in t


def test_o_ativo_que_a_engenharia_nao_acompanha_e_pedido_a_ela():
    d = _diag(pode=[_i("Conferir a demanda de Tracker 4.100 e 14.100 em acompanhamento pela Engenharia, com 2 falhas em 7 dias cada.",
                       ver="engenharia", destino={"tipo": "ver", "onde": "engenharia"})])
    RG.aplicar(d, DOSSIE, SETORES)
    assert _textos(d, "pode_fazer") == []
    e = [x for x in d["pendente"] if "Engenharia" in x["texto"]]
    assert [x["texto"] for x in e] == ["Tracker 4.100 Brametal e Tracker 14.100 Brametal com falhas repetidas: a Engenharia ainda não acompanha"]
    assert e[0]["destino"]["setor"] == "Engenharia" and "2 em 7 dias" in e[0]["pedido"]


def test_o_ativo_ja_acompanhado_pela_engenharia_e_so_visualizar():
    dossie = DOSSIE.replace("pela Engenharia: nenhum nesta usina.", "pela Engenharia: 2 em aberto e 0 já encerrados\n"
                            "  - EXP100-ETKR4.100; em análise\n  - EXP100-ETKR14.100; em análise")
    d = _diag(pode=[_i("Pedir à Engenharia a análise dos Trackers 4.100 e 14.100", destino={"tipo": "pedir", "setor_id": 9, "setor": "Engenharia"})])
    RG.aplicar(d, dossie, SETORES)
    assert d["pode_fazer"][0]["destino"] == {"tipo": "ver", "onde": "engenharia"} and d["pode_fazer"][0]["ver"] == "engenharia"
    assert not any("Engenharia" in t for t in _textos(d, "pendente"))


def test_o_chamado_que_espera_o_supervisor_e_dele():
    d = _diag(pend=[_i("Chamado de garantia da estrutura de tracker (OS 19984, Brametal) aberto há 36 dias, aguardando retorno do fabricante.",
                       "19984")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert not any("19984" in t for t in _textos(d, "pendente"))
    c = [x for x in d["tem_que_fazer"] if x["os"] == "19984"]
    assert len(c) == 1 and c[0]["texto"] == ("Responder ao chamado da OS 19984 (Estrutura Trackers, Brametal): aberto há 36 dias, "
                                             "espera o retorno do supervisor")
    assert c[0]["ver"] == "chamados" and c[0]["os_tipo"] == "chamado"


def test_varios_chamados_esperando_o_supervisor_sao_um_item_so():
    linha = "| 19984 | Estrutura Trackers | Brametal | Estrutura Trackers | aberto | 36 dias | Aguardando retorno do Supervisor |"
    d = _diag()
    RG.aplicar(d, DOSSIE.replace(linha, linha + "\n" + linha.replace("19984", "20001").replace("36 dias", "50 dias")), SETORES)
    assert "Responder aos 2 chamados que esperam o supervisor: OS 20001 e 19984, o mais antigo há 50 dias" in _textos(d, "tem_que_fazer")


def test_a_parada_ja_normalizada_nao_esta_pendente():
    d = _diag(pend=[_i("Desligamento de 02/11 (Inversor em falha, 5 h) com OS 18280, sem registro de conclusão no dossiê.", "18280")],
              tem=[_i("Cobrar a OS 18670 da parada de 14/10, ainda aberta", "18670")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert not any("18280" in t for t in _textos(d, "pendente"))
    assert any("18670" in t for t in _textos(d, "tem_que_fazer"))          # a OS da parada que segue aberta fica


def test_a_mesma_os_nao_aparece_em_duas_listas():
    d = _diag(tem=[_i("Cobrar a equipe a execução das 10 OS atrasadas, a começar pela OS 16343 (handover, há 60 dias)", "16343", ver="os")],
              pend=[_i("Pausa automática da OS 16343 (6h sem registro no App), pausada desde 21/12.", "16343")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert not any("16343" in t for t in _textos(d, "pendente"))


def test_acompanhar_a_meta_nao_e_tarefa_do_supervisor():
    assert DG.da_performance("Acompanhar a meta do mês em 42% contra 90% do contrato, lembrando que dezembro segue parcial.")
    assert not DG.da_performance("Acompanhar a supressão vegetal com a Zeladoria")


def test_inversor_desligado_com_o_cos_sem_ocorrencia_vai_para_a_conferencia():
    d = _diag(tem=[_i("Religar o inversor 2.8, desligado agora")])
    d["situacao"] = ""
    assert any("inversor parado" in f for f in DG.conferir(d, DOSSIE, "2026-12-25"))
    d["tem_que_fazer"] = [_i("Ler o relato do inversor 1.13, que ficou desligado em 14/10 e já normalizou")]
    assert not any("inversor parado" in f for f in DG.conferir(d, DOSSIE, "2026-12-25"))


def test_o_pedido_a_ia_leva_as_regras_novas():
    t = DG.PEDIDO
    for trecho in ("calculada pelo Nexus", "String fora", "Aguardando retorno do Supervisor", "a Engenharia já acompanha", "Direcionar a equipe"):
        assert trecho in t, trecho
    assert "vai até ontem (D-1)" not in t


def test_a_mesma_os_com_outra_acao_ou_com_pedido_a_um_setor_nao_sai():
    """A prova nos 144 Insights de 25/12/2026: "Abrir OS de causa raiz para os 15 religamentos" cita a mesma OS da
    cobrança da equipe e é outra ação; "cobrar o fabricante" com o botão de Chamados também."""
    chamados = {"tipo": "pedir", "setor_id": 13, "setor": "Chamados"}
    d = _diag(tem=[_i("Cobrar a equipe a OS 18670", "18670")], pode=[_i("Abrir a OS de causa raiz para os religamentos", "18670")],
              pend=[_i("Cobrar a peça do fabricante", "18670", chamados), _i("OS 18670 aguardando execução", "18670")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert _textos(d, "pode_fazer") == ["Abrir a OS de causa raiz para os religamentos"]
    assert "Cobrar a peça do fabricante" in _textos(d, "pendente") and "OS 18670 aguardando execução" not in _textos(d, "pendente")


def test_muitas_os_de_recomposicao_cabem_numa_linha():
    invs = "".join(f"  - inversor 4.{n}: 1 strings (3), fora desde 01/12 07:00, perda até agora 9 kWh; OS vinculada: {o} (aberta)\n"
                   for n, o in ((1, 20493), (2, 20493), (3, 18374), (4, 20172)))
    dossie = DOSSIE.replace("  - Inversor 2.8: 1 strings (Ipv15), fora desde 01/12 07:00, perda até agora 1.059,3 kWh; OS vinculada: nenhuma\n", invs)
    d = _diag()
    RG.aplicar(d, dossie, SETORES)
    assert "Direcionar a equipe para a recomposição de string: OS 20493, 18374 e 20172, em 4 inversores" in _textos(d, "tem_que_fazer")


def test_o_fabricante_que_ja_esta_no_nome_do_equipamento_nao_se_repete():
    d = _diag()
    RG.aplicar(d, DOSSIE.replace("| Estrutura Trackers | Brametal |", "| Tracker 4.300 Brametal | Brametal |"), SETORES)
    assert any("(Tracker 4.300 Brametal): aberto" in t for t in _textos(d, "tem_que_fazer"))


def test_o_pedido_a_engenharia_sobre_o_ativo_vai_para_pendente_com_o_texto_dele():
    eng = {"tipo": "pedir", "setor_id": 9, "setor": "Engenharia"}
    t = "Pedir à Engenharia a análise de recorrência: 18 desligamentos em dezembro e o Tracker 4.100"
    d = _diag(tem=[_i(t, destino=eng, pedido="x")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert t in _textos(d, "pendente") and t not in _textos(d, "tem_que_fazer")
    assert not any("ainda não acompanha" in x for x in _textos(d, "pendente"))         # o assunto já está dito


def test_o_que_depende_da_engenharia_sem_ninguem_acompanhando_ganha_o_pedido():
    t = "Reincidência de religamento da usina: depende da análise da causa raiz pela Engenharia"
    d = _diag(pend=[_i(t)], pode=[_i("Religamentos da usina em acompanhamento pela Engenharia")])
    RG.aplicar(d, DOSSIE, SETORES)
    x = next(x for x in d["pendente"] if x["texto"] == t)
    assert x["destino"]["setor"] == "Engenharia" and t in x["pedido"] and "Exemplo (EXP100)" in x["pedido"]
    assert _textos(d, "pode_fazer") == []                                               # a afirmação falsa sai


def test_o_que_espera_um_terceiro_nao_sai_por_repetir_a_os_nem_por_a_parada_ter_voltado():
    d = _diag(tem=[_i("Cobrar a equipe a OS 18670", "18670")],
              pend=[_i("Retorno do fabricante sobre o chamado da OS 18670", "18670"),
                    _i("Retorno da concessionária sobre o chamado da parada de 02/11", "18280")],
              pode=[_i("Ver a análise de causa da parada da OS 18280", "18280")])
    RG.aplicar(d, DOSSIE, SETORES)
    assert "Retorno do fabricante sobre o chamado da OS 18670" in _textos(d, "pendente")
    assert "Retorno da concessionária sobre o chamado da parada de 02/11" in _textos(d, "pendente")
    assert _textos(d, "pode_fazer") == ["Ver a análise de causa da parada da OS 18280"]


def test_muitas_strings_do_mesmo_inversor_nao_viram_uma_lista_de_nomes():
    d, base = _diag(), "1 strings (Ipv15), fora desde 01/12"
    RG.aplicar(d, DOSSIE.replace(base, "5 strings (ST 05, ST 06, ST 07, ST 10, ST 11), fora desde 01/12"), SETORES)
    assert "5 strings fora no Inversor 2.8, ainda sem OS de recomposição: desde 01/12" in _textos(d, "pendente")
    d = _diag()
    RG.aplicar(d, DOSSIE.replace(base, "1 strings (4), fora desde 24/12"), SETORES)       # a fonte que só numera a string
    assert "String fora no Inversor 2.8, ainda sem OS de recomposição: string 4 fora desde 24/12" in _textos(d, "pendente")


def test_o_guardado_de_antes_das_regras_e_arrumado_na_abertura_sem_chamar_a_ia(tmp_path, monkeypatch):
    """O de 25/12 já estava feito quando as regras subiram: a abertura do prontuário o arruma e regrava, sem gasto."""
    cfg = {"NEXUS_DADOS": str(tmp_path)}
    monkeypatch.setattr(DG.IA, "perguntar", lambda *a, **k: (_ for _ in ()).throw(AssertionError("chamou a IA")))
    velho = DG.registro(1, "2026-12-25", {"ok": True}, _diag(tem=[_i("Verificar a string fora do Inversor 2.8")]), [])
    velho.pop("regras")
    DG.gravar(cfg, velho)
    novo = DG.com_as_regras(cfg, DG.guardado(cfg, 1, "2026-12-25"), DOSSIE, SETORES)
    assert "Verificar a string fora do Inversor 2.8" not in _textos(novo["diag"], "tem_que_fazer")
    assert novo["diag"]["situacao"].startswith("A usina está com") and novo["ts"] == velho["ts"]
    assert DG.guardado(cfg, 1, "2026-12-25")["regras"] == RG.VERSAO
    assert DG.registro(1, "2026-12-25", {"ok": True}, _diag(), [])["regras"] == RG.VERSAO
