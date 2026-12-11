"""A IA da Verificação de OS (o "Analisar com IA" do card, 11/12/2026).

O pedido é o `runAI` da página de verificação original, com o MESMO texto de instrução (`PROMPT`, copiado sem reescrever)
e o mesmo formato de resposta em JSON. O `dados` da OS é montado no navegador pelas regras copiadas
(`campo-verificacao-os-regras.js`, `dadosIA`), com a avaliação automática dentro; aqui ele é conferido e limpo:

- **sem nome de pessoa nem e-mail para o provedor** (a regra da Nexus IA): o técnico e quem abriu viram o papel ("técnico
  responsável", "quem abriu a OS") em todo o texto, o autor de cada linha do histórico ("[data] Nome: ...") sai, e todo
  e-mail vira "<e-mail>". O nome da usina e do cliente ficam (não são dado pessoal; a resposta precisa deles);
- tamanho com teto (`MAX_DADOS`), e só os campos do `dados` original passam.

A chamada é pela chave da Anthropic do Nexus (`ANTHROPIC_API_KEY`, a da Nexus IA) e entra no registro do mês dela, então
conta no MESMO teto (`NEXUS_IA_TETO_USD`): passou, o botão diz que o teto foi atingido. O modelo é o
`NEXUS_VERIFICACAO_OS_MODELO` (padrão: o que a comparação de 11/12/2026 recomendou, `MODELO_PADRAO`).
"""
from __future__ import annotations

import json
import logging
import re
import time

from ..comando import ia

log = logging.getLogger(__name__)

# A comparação de 11/12/2026 (20 OS reais, Fable como referência, depois Opus, Sonnet e Haiku): ver o relatório na
# seção da Verificação de OS do nexus/torres/campo/CLAUDE.md
MODELO_PADRAO = "claude-haiku-5-5"
PRECOS = {"claude-fable-5-2": (8.0, 40.0), "claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0),
          "claude-haiku-5-5": (0.10, 0.50)}           # US$ por milhão de tokens (entrada, saída), a tabela da Anthropic
ESFORCO = "medium"
MAX_SAIDA = 16000
MAX_DADOS = 60000                # caracteres do JSON da OS (a maior das 20 da comparação tinha ~9 mil)
TEMPO_S = 180

# O texto do `runAI` original, palavra por palavra (o `${JSON.stringify(dados)}` é o {dados})
PROMPT = """Você é o supervisor de O&M de usinas solares fotovoltaicas (geração distribuída) da Grid Co. e está verificando uma Ordem de Serviço (OS) do Fracttal antes de finalizá-la.

Tarefas:
1) Qualifique o CONTEÚDO da OS: o relato diz o que foi encontrado, o que foi feito e o resultado? Falha, causa e ação são coerentes entre si? Há evidências? Os tempos fazem sentido? A causa raiz foi tratada ou só o sintoma?
2) Escreva os textos FINAIS para o supervisor colar no Fracttal.
3) Identifique pendências que dependem de terceiros: do CLIENTE (material/peça a fornecer, autorização/liberação, acesso) ou de SETORES INTERNOS da Grid — Chamados (chamado com fabricante, garantia, RMA), HSEQ (EPI, segurança, NR-10, incidentes, meio ambiente), Suprimentos (ferramentas, instrumentos, sobressalentes), Frota (veículo), Engenharia, PCM, COS, TI / Telecom, RH.

Regras para os textos (obrigatórias):
- Textos PRONTOS e completos, em português técnico claro, na terceira pessoa e no passado ("Realizado...", "Identificado...").
- NUNCA use lacunas, "___", colchetes, "XX", "a definir" ou instruções ao leitor dentro do texto.
- Use SOMENTE informações presentes nos dados da OS (histórico/observações, respostas das subtarefas, instrução planejada, dados da falha, ativo, datas, duração, anexos, recursos). Reaproveite números, horários, códigos de ativo, proteções e respostas exatamente como aparecem.
- Se algo não estiver na OS, NÃO invente e NÃO deixe espaço no texto: escreva o texto só com o que existe e coloque a dúvida em "informacoes_faltantes", como pergunta objetiva para o técnico.
- Para tipo/causa/método de falha, sugira só quando os dados sustentarem; use a nomenclatura que já aparece na OS quando houver.

Dados da OS (JSON):
{dados}

Responda SOMENTE com um JSON válido neste formato:
{{"nota_conteudo": inteiro 0-10, "classificacao": "A"|"B"|"C" (A=pode finalizar, B=finalizar com ressalva, C=devolver ao técnico), "parecer": "1-2 frases",
 "pontos_fortes": ["..."], "lacunas": ["o que está fraco ou ausente no conteúdo"],
 "relato_sugerido": "texto final completo para o campo Observação/relato da OS",
 "sugestoes_campos": [{{"campo":"nome do campo no Fracttal (ex.: Observação, Tipo de falha, Causa da falha, Método de detecção, Duração real, resposta da subtarefa X)","valor_sugerido":"texto final pronto para colar","justificativa":"de onde na OS veio a informação"}}],
 "informacoes_faltantes": ["pergunta objetiva ao técnico sobre o que não consta na OS"],
 "mensagem_tecnico": "mensagem curta e cordial de WhatsApp para o técnico pedindo só o que falta (vazio se nada faltar)",
 "pendencias_cliente": [{{"tipo":"Material"|"Autorização"|"Acesso"|"Chamado"|"Segurança (HSEQ)"|"Documentação"|"Outro","responsavel":"Cliente" ou o nome do setor da Grid (Chamados, HSEQ, Suprimentos, Frota, Engenharia, PCM, COS, TI / Telecom, RH),"descricao":"...","item":"material/peça se houver","quantidade":"se houver","prioridade":"Alta"|"Média"|"Baixa"}}]}}"""

CAMPOS = ("os", "usina", "cluster", "cliente", "tipo_os", "tecnico_responsavel", "aberta_por", "criada_em", "anexos_total",
          "historico_e_observacoes_da_os", "tarefas", "recursos_utilizados", "avaliacao_automatica")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
# o autor de uma linha do histórico da OS: "[10/12 14:30] Nome Sobrenome: texto" (o mesmo corte do `relatoTxt` original)
_AUTOR = re.compile(r"^(\s*\[[^\]\n]*\])\s*[^:\n\[\]]{2,60}:\s*", re.M)
_LACUNA = re.compile(r"\s*\[[^\]]*(a definir|preencher|completar|inserir|informar)[^\]]*\]\s*", re.I)


class Recusada(ValueError):
    """Nada foi pedido ao provedor: o texto diz por quê."""


def sem_nomes(dados: dict) -> dict:
    """O `dados` só com os campos do original e sem nome de pessoa nem e-mail (ver o cabeçalho)."""
    if not isinstance(dados, dict):
        raise Recusada("Os dados da OS não vieram.")
    d = {k: dados.get(k) for k in CAMPOS if k in dados}
    nomes = []
    for campo, papel in (("tecnico_responsavel", "técnico responsável"), ("aberta_por", "quem abriu a OS")):
        nome = " ".join(str(d.get(campo) or "").split())
        if nome:
            nomes.append((nome, papel))
            # o primeiro nome sozinho também ("Olá, Fulano"): só com 4 letras ou mais, para não trocar sílaba de palavra
            primeiro = nome.split(" ")[0]
            if len(primeiro) >= 4:
                nomes.append((rf"\b{primeiro}\b", papel))
        d[campo] = papel if nome else ""
    nomes.sort(key=lambda x: -len(x[0]))

    def limpar(v):
        if isinstance(v, str):
            t = _EMAIL.sub("<e-mail>", _AUTOR.sub(r"\1 ", v))
            for nome, papel in nomes:
                t = re.sub(nome if nome.startswith(r"\b") else re.escape(nome), papel, t, flags=re.I)
            return t
        if isinstance(v, list):
            return [limpar(x) for x in v]
        if isinstance(v, dict):
            return {k: limpar(x) for k, x in v.items()}
        return v
    d = limpar(d)
    if len(json.dumps(d, ensure_ascii=False)) > MAX_DADOS:
        raise Recusada("A OS é grande demais para a análise (mais de 60 mil caracteres).")
    return d


def montar_prompt(dados: dict) -> str:
    # as chaves duplas do modelo de resposta viram simples ANTES de entrar o JSON da OS (que pode ter "{{" no texto)
    return PROMPT.replace("{{", "{").replace("}}", "}").replace("{dados}", json.dumps(dados, ensure_ascii=False))


def ler_resposta(texto: str) -> dict:
    """O JSON da resposta, como o original lia (o primeiro {...} do texto), com as lacunas tiradas dos textos prontos
    (`semLacunas`). Sobe ValueError se não é JSON."""
    m = re.search(r"\{[\s\S]*\}", texto or "")
    val = json.loads(m.group(0) if m else texto)
    if not isinstance(val, dict):
        raise ValueError("a resposta não é um objeto JSON")

    def sem_lacunas(x):
        return re.sub(r"\s{2,}", " ", re.sub(r"_{2,}", "", _LACUNA.sub(" ", x))).strip() if isinstance(x, str) else x
    val["relato_sugerido"] = sem_lacunas(val.get("relato_sugerido"))
    for s in val.get("sugestoes_campos") or []:
        if isinstance(s, dict):
            s["valor_sugerido"] = sem_lacunas(s.get("valor_sugerido"))
    return val


def custo(modelo: str, entrada: int, saida: int) -> float:
    pe, ps = PRECOS.get(modelo, PRECOS[MODELO_PADRAO])
    return round((entrada * pe + saida * ps) / 1e6, 6)


def pedido(modelo: str, dados: dict, esforco: str = ESFORCO) -> dict:
    """O pedido ao SDK (o mesmo na tela e na comparação dos modelos): pensamento adaptativo (o único que o Fable 5.2 e o
    Opus 5.5 aceitam) e o esforço dito (na tela, `ESFORCO`)."""
    return dict(model=modelo, max_tokens=MAX_SAIDA, thinking={"type": "adaptive"}, output_config={"effort": esforco},
                messages=[{"role": "user", "content": montar_prompt(dados)}])


def chamar(cliente, modelo: str, dados: dict, esforco: str = ESFORCO) -> dict:
    """Uma chamada: {ok, analise | erro, entrada, saida, custo_usd, ms, servido_por}. O Opus, o Sonnet e o Fable vão com a
    reserva do servidor para a recusa por engano (`fallbacks: "default"`), como a Nexus IA faz."""
    import anthropic
    p = pedido(modelo, dados, esforco)
    t0 = time.monotonic()
    try:
        with (cliente.beta.messages.stream(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **p)
              if modelo != "claude-haiku-5-5" else cliente.messages.stream(**p)) as s:
            r = s.get_final_message()
    except anthropic.RateLimitError:
        return {"ok": False, "erro": "limite de uso da Anthropic atingido; tente em alguns minutos."}
    except anthropic.APIStatusError as e:
        return {"ok": False, "erro": f"a Anthropic recusou o pedido ({e.status_code})."}
    except anthropic.APIConnectionError:
        return {"ok": False, "erro": "sem conexão com a Anthropic."}
    ms = int((time.monotonic() - t0) * 1000)
    u = r.usage
    out = {"entrada": u.input_tokens or 0, "saida": u.output_tokens or 0, "ms": ms, "servido_por": r.model,
           "parou": r.stop_reason}
    out["custo_usd"] = custo(modelo, out["entrada"], out["saida"])
    if r.stop_reason == "refusal":
        return {**out, "ok": False, "erro": "o modelo recusou analisar esta OS."}
    texto = "\n".join(b.text for b in r.content if getattr(b, "type", "") == "text").strip()
    try:
        return {**out, "ok": True, "analise": ler_resposta(texto), "texto": texto}
    except ValueError:
        return {**out, "ok": False, "erro": "a resposta não veio em JSON.", "texto": texto}


def modelo(cfg) -> str:
    m = str(cfg.get("NEXUS_VERIFICACAO_OS_MODELO") or "").strip()
    return m if m in PRECOS else MODELO_PADRAO


def analisar(cfg, dados: dict, *, usina_id=None, quem: str = "") -> dict:
    """O "Analisar com IA" do card. Confere a chave e o teto do mês da Nexus IA, limpa o `dados`, chama e registra o
    gasto no registro do mês (o mesmo teto)."""
    k = ia.chave(cfg, "anthropic")
    if not k:
        raise Recusada("Este Nexus não tem a chave da Anthropic (ANTHROPIC_API_KEY).")
    if not ia.pago_liberado(cfg):
        raise Recusada(f"O teto do mês da Nexus IA (US$ {ia.teto(cfg):.2f}) foi atingido.")
    limpos = sem_nomes(dados)
    import anthropic
    m = modelo(cfg)
    r = chamar(anthropic.Anthropic(api_key=k, timeout=TEMPO_S, max_retries=1), m, limpos)
    ia.registrar(cfg, usina_id, f"Verificação de OS {limpos.get('os') or ''}".strip(),
                 [{"id": m, "ok": r.get("ok"), "texto": r.get("texto") or "", "erro": r.get("erro") or "",
                   "ms": r.get("ms"), "entrada": r.get("entrada"), "saida": r.get("saida"),
                   "custo_usd": r.get("custo_usd") or 0, "modo": "verificacao-os"}], quem, 0)
    r.pop("texto", None)
    return r
