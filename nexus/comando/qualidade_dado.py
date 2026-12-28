"""A falha provável de DADO na performance do mês, com as pistas da causa (29/11/2026).

Levi: "Eu gostaria que também no insight apontasse possíveis falhas de dados, tipo assim, o Guaratinguetá está com uma
meta de 255%. Isso é para ser impossível, né? Então a gente tem que entender qual é o problema aí. Se o cálculo do
registro mestre ali, o kWp está muito baixo, se a geração está muito alta, a gente tem que ter pistas, entendeu? E aí
isso vai dizer no Nexus Insights também, tem que ir pro negócio da usina."

O caso que motivou: a Guaratinguetá 5 em novembro de 2026 (parcial, 16 de 30 dias) com o PR em 255,0% e a meta em 80%.
195,1 MWh em 3,2 MWp é uma geração normal por kWp (3,8 kWh/kWp por dia), então o número errado é a irradiação medida
(23,9 kWh/m² em 16 dias, 1,5 por dia): a estação meteorológica.

A conta é PURA e só confere os números do mês entre si (o Gerencial publica a produção, a meta, o PR e a irradiação; a
potência é a do cadastro): PR = geração por kWp ÷ irradiação. Nada é recalculado para a tela: o que sai daqui vai ao
dossiê ("Possível falha de dado", com as pistas), e a IA diz na situação do Nexus IA Insights que o número está em
conferência pela Performance; o item de conferir o dado NÃO vai ao supervisor desde 09/12/2026 (Levi: "Isso é um problema
da performance e não do supervisor"; `diagnostico.tirar_da_performance`). As réguas abaixo são largas de propósito: só o
que não tem explicação física.
"""
from __future__ import annotations

PR_MAX = 100.0                    # acima disso a usina teria gerado mais que o sol entregou
ATINGIMENTO_MAX = 130.0           # meta batida em mais de 130%: acontece pouco; acima, a meta ou a geração estão erradas
PR_MIN_COM_SOL_ALTO = 50.0        # PR baixo com a irradiação alta demais: o sensor lendo a mais
RENDIMENTO_DIA = (1.5, 7.5)       # kWh por kWp por dia, o que uma usina no Brasil gera de pior a melhor
POA_DIA = (2.5, 8.5)              # kWh/m² por dia no plano dos módulos (o normal fica entre 4 e 7)
META_DIA_MIN = 2.0                # kWh por kWp por dia da meta: abaixo disso a meta é pequena para a usina
POA_DA_PREVISTA_MIN = 60.0        # a irradiação medida abaixo de 60% da prevista no mesmo período


def _n(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None          # NaN fica de fora


def _f(x: float, casas: int = 1) -> str:
    s = f"{x:,.{casas}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def pistas(meta: dict | None, kwp_kw: float | None) -> list[dict]:
    """[{"titulo", "pistas": [frases]}]: as falhas prováveis de dado do mês e o que aponta a causa. `meta` = a meta do mês
    da usina (`campo.responsaveis.metas`: prod_kwh, meta_kwh, atingimento, pr, pr_meta, ipoa, ipoa_meta, dias_cob);
    `kwp_kw` = a potência do cadastro em kWp. Sem os números, nada (sem dado não se inventa)."""
    m = meta or {}
    prod, meta_kwh, ating = _n(m.get("prod_kwh")), _n(m.get("meta_kwh")), _n(m.get("atingimento"))
    pr, ipoa, ipoa_meta = _n(m.get("pr")), _n(m.get("ipoa")), _n(m.get("ipoa_meta"))
    dias = _n(m.get("dias_cob"))
    kwp = _n(kwp_kw) if _n(kwp_kw) and _n(kwp_kw) > 0 else None
    dias = dias if dias and dias > 0 else None
    rend = prod / kwp / dias if prod is not None and kwp and dias else None
    poa = ipoa / dias if ipoa is not None and dias else None
    meta_rend = meta_kwh / kwp / dias if meta_kwh and kwp and dias else None

    def p_rendimento() -> list[str]:
        if not kwp:
            return ["Sem a potência no cadastro: não dá para conferir a geração por kWp."]
        if rend is None:
            return []
        if rend > RENDIMENTO_DIA[1]:
            return [f"A geração por kWp está alta demais ({_f(rend)} kWh/kWp por dia; o máximo plausível é "
                    f"{_f(RENDIMENTO_DIA[1])}): ou a geração está somada a mais (medidor em dobro, energia de outra "
                    f"usina, unidade trocada) ou a potência do cadastro ({_f(kwp, 0)} kWp) está baixa."]
        if rend < RENDIMENTO_DIA[0]:
            return [f"A geração por kWp está baixa demais ({_f(rend)} kWh/kWp por dia): ou falta geração na coleta ou "
                    f"a potência do cadastro ({_f(kwp, 0)} kWp) está alta."]
        return [f"A geração por kWp está normal ({_f(rend)} kWh/kWp por dia): a geração e a potência do cadastro "
                f"({_f(kwp, 0)} kWp) batem entre si."]

    def p_irradiacao() -> list[str]:
        out = []
        if poa is not None and poa < POA_DIA[0]:
            out.append(f"A irradiação medida está baixa: {_f(ipoa)} kWh/m² em {_f(dias, 0)} dias, {_f(poa)} por dia (o "
                       "normal no Brasil é 4 a 7): suspeita na estação meteorológica (sensor sujo ou desligado, horas "
                       "faltando, unidade trocada).")
        elif poa is not None and poa > POA_DIA[1]:
            out.append(f"A irradiação medida está alta demais: {_f(ipoa)} kWh/m² em {_f(dias, 0)} dias, {_f(poa)} por "
                       "dia (o normal no Brasil é 4 a 7): suspeita na estação meteorológica (sensor, unidade trocada).")
        if ipoa is not None and ipoa_meta and 100 * ipoa / ipoa_meta < POA_DA_PREVISTA_MIN:
            out.append(f"A irradiação medida é {round(100 * ipoa / ipoa_meta)}% da prevista para o período "
                       f"({_f(ipoa)} de {_f(ipoa_meta)} kWh/m²).")
        return out

    falhas = []
    if pr is not None and pr > PR_MAX:
        falhas.append({"titulo": f"PR de {_f(pr)}% é impossível (acima de 100% a usina teria gerado mais que o sol "
                                 "entregou)", "pistas": p_rendimento() + p_irradiacao()})
    elif pr is not None and pr < 0:             # 25/12/2026: uma usina com PR de -7497,2% passava por "rendeu menos"
        falhas.append({"titulo": f"PR de {_f(pr)}% é impossível (o PR nunca é negativo)",
                       "pistas": p_rendimento() + p_irradiacao()})
    if ating is not None and ating > ATINGIMENTO_MAX:
        ps = p_rendimento()
        if meta_rend is not None and meta_rend < META_DIA_MIN:
            ps.append(f"A meta está baixa para o tamanho da usina ({_f(meta_rend)} kWh/kWp por dia; o normal fica entre "
                      "3,5 e 5,5): a meta do mês pode ser de outra potência ou de outra usina.")
        falhas.append({"titulo": f"Meta batida em {_f(ating)}% é improvável", "pistas": ps})
    if (pr is not None and pr < PR_MIN_COM_SOL_ALTO and poa is not None and poa > POA_DIA[1]
            and not any(f["titulo"].startswith("PR de") for f in falhas)):
        falhas.append({"titulo": f"PR de {_f(pr)}% muito baixo por causa da irradiação medida",
                       "pistas": p_rendimento() + p_irradiacao()})
    return falhas
