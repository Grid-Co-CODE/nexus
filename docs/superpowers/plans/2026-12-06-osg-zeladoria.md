# OS da zeladoria pelo link do terceiro: plano de construção

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o terceiro da zeladoria preenche, pelo link da OS no celular, a APR do dia, o EPI, o RDO e a justificativa
do dia sem trabalho; a Segurança e o HEAD acompanham num mural, liberam exceções e levam a linha do dia à nota do
Fracttal.

**Architecture:** tudo grava pelo `GravadorSSO` nos livros do SSO (APR, EPI e diário ganham colunas; um livro novo,
`nexus_sso_osg`, guarda os eventos). As regras ficam num módulo puro (`nexus/sso/osg.py`), testado sem Flask. O link é
rota pública do blueprint `sso` (`/t/sso/os/...`); as telas do HEAD e da Segurança são da torre Zeladoria; a nota vai
pela ponte do OS Creator (`/os/_nexus/...`), o único lugar onde chega a sessão do Fracttal.

**Tech Stack:** Python 3 / Flask, Jinja, JS sem framework, Pillow (EXIF), `itsdangerous` (o passe do link), pytest com
`tests/pg_falso.ApiPGFalsa`.

**Spec:** `docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`

## Global Constraints

- Repositório público: nenhum nome, CPF, telefone ou dado real em código, teste ou commit; fixtures fictícias.
- Cifra por padrão (`tabelas.coluna_cifrada`); em claro só `os_link`, `evento`, `motivo` (listas fechadas), datas, ids.
- CPF nunca em claro fora da presença cifrada: no evento vai como HMAC (`osg.cpf_hmac`); o aparelho guarda o passe, não
  o CPF.
- Rota pública só na lista consciente (`api.PUBLICAS` → `auth.ROTAS_PUBLICAS`); o teste
  `test_toda_rota_nao_publica_exige_login` cobra.
- Horário de Brasília (UTC-3) para "hoje"; funções recebem `agora`/`hoje` (nunca `datetime.now` dentro de `osg.py`).
- APR: dia do aparelho ao abrir; aceita até 36 h depois; nunca futuro. RDO e justificativa: até 7 dias para trás.
- Dias úteis: segunda a sexta menos `nexus.contratos.calendario.feriados(ano)`.
- pt-BR, sem emoji, cor só por token do `nexus.css`, explicação no "!" amarelo (`_explica.html`), 375 px sem rolar de lado.
- Endereço sempre por `url_for`/`na_raiz`/`nexusRota()`; endereço público pelo `api.endereco_publico()`.
- O `CLAUDE.md` do SSO e o da Zeladoria em dia no mesmo trabalho.

## Review Focus

1. APR aberta 07/12 às 23:50 sem sinal e enviada 08/12 às 09:00: conta como 07/12, marcada "enviada depois" (Task 2).
2. Dois da mesma equipe mandam APR no mesmo dia pelo mesmo link: as duas entram, o dia é um só (Task 2 e 3).
3. A OS é concluída no Radar com o link aberto: o envio volta "a OS fechou", e o rascunho fica no aparelho (Task 3).
4. CPF digitado com pontos, traço e espaço ("000.000.000-00 "): casa com a presença (Task 2).
5. O SSO ainda carregando (503) ou a gravação desligada: a página diz "tente em instantes" e não perde o que foi
   digitado (Task 3).

---

### Task 1: O esquema (colunas novas e o livro dos eventos)

**Files:**
- Modify: `nexus/sso/tabelas.py`, `nexus/sso/esquema.py`, `nexus/sso/leitura.py`, `nexus/dados/catalogo.py` (só se o
  laço dos livros do SSO não pegar o livro novo sozinho)
- Test: `tests/test_sso_osg_esquema.py`

**Interfaces:**
- Produces: `T.LIVRO_OSG = "nexus_sso_osg"`, `T.ABA_OSG = "fato_evento_osg"`, `T.COLUNAS_OSG`, `T.COLUNAS_NOVAS`,
  `T.EVENTOS = ("justificativa", "excecao_cpf", "excecao_apr", "prazo", "nota")`,
  `T.MOTIVOS = {"chuva": "Chuva", "folga": "Folga", "imprevisto": "Acidente ou imprevisto no trajeto",
  "aguardando_grid": "Aguardando liberação da Grid Co.", "outro": "Outro"}`.
- `COLUNAS_OSG = [("id","uuid"), ("os_link","text"), ("data","date"), ("evento","text"), ("motivo","text"),
  ("texto","text"), ("cpf_hmac","text"), ("ate","date"), ("prazo_fim","date"), ("por","text"),
  ("criado_em","timestamp with time zone")]`
- `COLUNAS_NOVAS = {"apr_submissoes": [("os_link","text"), ("aberta_em","timestamp with time zone")],
  "epi_submissoes": [("os_link","text")], "diario_registros": [("os_link","text"), ("avanco","text"),
  ("avanco_pct","integer"), ("pendencias","text"), ("fotos_datas","jsonb")]}`

- [ ] **Step 1: Write the failing tests** (`tests/test_sso_osg_esquema.py`, banco falso como em `test_sso_copia.py`):
  - `test_banco_sem_o_livro_osg_carrega_com_a_aba_vazia`: grava a cópia de `_partes()` (reaproveitar o molde de
    `test_sso_copia`), lê com `leitura.ler_banco` → `est["abas"]["fato_evento_osg"] == []` e
    `est["tipos"]["fato_evento_osg"]["evento"] == "text"`; nada de `CopiaAusente`.
  - `test_colunas_novas_entram_nos_tipos`: depois da leitura, `"os_link" in est["tipos"]["apr_submissoes"]`,
    `est["tipos"]["diario_registros"]["avanco_pct"] == "integer"`.
  - `test_evento_grava_e_volta_com_a_cifra_certa`: com um `GravadorSSO` carregado (como em `test_sso_api.py`), aplica
    `insert` em `fato_evento_osg` `{"os_link": "15872", "data": "2026-12-07", "evento": "justificativa", "motivo": "chuva",
    "texto": "Chuva forte", "por": "hmac"}`, `persistir()`; no banco falso `os_link`, `evento`, `motivo` em claro;
    `texto` e `por` com `Cofre.eh_cifrado`; relido igual.
  - `test_evento_fora_da_lista_e_recusado`: `evento="outra"` e `motivo="sol"` → `Recusa`.
  - `test_os_link_em_claro_e_numero_os_cifrado`: APR com `numero_os` e `os_link` → só `os_link` em claro.
  - Catálogo: `T.LIVRO_OSG` em `catalogo.LIVROS`, `"fato_evento_osg"` só cresce.
- [ ] **Step 2:** `python -m pytest tests/test_sso_osg_esquema.py -q` → falham (nomes não existem).
- [ ] **Step 3:** `tabelas.py`: as constantes acima; `fato_evento_osg` em `TABELAS`, `LIVROS`, `NOMES_LIVROS`
  ("SSO · OS da zeladoria pelo link"), `HISTORICO` e `SO_CRESCE`; `"os_link"` em `_CLARO`; `("fato_evento_osg", "evento")`
  e `("fato_evento_osg", "motivo")` em `_CLARO_POR_ABA`. `esquema.py`: `PADROES["fato_evento_osg"] = {"id": UUID,
  "criado_em": AGORA}`; `OBRIGATORIAS["fato_evento_osg"] = ("os_link", "data", "evento")`; `LISTAS` para `evento`
  (`T.EVENTOS`) e `motivo` (`set(T.MOTIVOS)`); `DA_GESTAO["fato_evento_osg"] = {"select", "insert"}`; fornecedor sem
  permissão (o link grava pelo servidor). `leitura.ler_banco`: o livro `T.LIVRO_OSG` ausente vira aba vazia com os tipos
  de `COLUNAS_OSG` e chave `"id"`; para cada aba de `COLUNAS_NOVAS`, a coluna que falta nos tipos entra.
- [ ] **Step 4:** a suíte do SSO passa: `python -m pytest tests/test_sso_osg_esquema.py tests/test_sso_copia.py
  tests/test_sso_api.py -q`.
- [ ] **Step 5: Commit** `feat(sso): o livro dos eventos da OS pelo link e as colunas novas da APR, do EPI e do diário`

### Task 2: As regras (módulo puro)

**Files:**
- Create: `nexus/sso/osg.py`
- Test: `tests/test_sso_osg_regras.py`

**Interfaces** (todas puras; `hoje: date`, `agora: datetime` com fuso):
- `so_digitos(v) -> str`
- `selo(chave: str, numero: str) -> str` — HMAC-SHA256 de `"osg:" + numero`, base32 minúsculo, 10 caracteres;
  `selo_confere(chave, numero, selo) -> bool` (`hmac.compare_digest`).
- `cpf_hmac(chave: str, cpf: str) -> str` (sobre `so_digitos(cpf)`).
- `os_do_radar(abas_radar: dict, numero: str) -> dict | None` — de `ordens_servico` sem `excluido` e
  `so_digitos(numero) == numero`: `{"numero", "usina", "servico", "empresa" (fornecedor_texto), "data" (date|None),
  "data_fracttal" (date|None, de `fracttal`), "concluida_em" (date|None), "aberta": status not in ("concluida",
  "cancelada")}`.
- `servico_epi(texto: str) -> str | None` — roçag/supress → `rocagem`; poda → `poda_quimica`; limpeza/lavagem →
  `limpeza_modulos`; sem acento e sem caixa.
- `presenca_aprovada(abas_sso: dict, cpf: str) -> dict | None` — `iv_presencas` com `status_aprovacao == "aprovado"` e
  CPF igual pelos dígitos.
- `cpf_liberado(eventos: list, numero: str, hmac_cpf: str, hoje: date) -> dict | None` — `excecao_cpf` da OS com
  `ate >= hoje`.
- `apr_recusa(data_apr: date, aberta_em: datetime, agora: datetime, liberadas: set[date]) -> str | None` — `None` aceita;
  data de `aberta_em` em BRT tem de ser `data_apr` (ou `data_apr in liberadas`); `aberta_em <= agora + 5 min`;
  `agora - aberta_em <= 36 h` (liberada não tem teto); `data_apr <= agora` em BRT.
- `rdo_recusa(data: date, hoje: date, dias_apr: set[date], dias_rdo: set[date]) -> str | None` — não futuro; até 7
  dias; precisa de APR naquele dia; um RDO por dia.
- `justificativa_recusa(data: date, hoje: date, dias_apr: set[date], dias_justificados: set[date]) -> str | None`.
- `dias(os_: dict, aprs: list, rdos: list, epis: list, eventos: list, hoje: date) -> list[dict]` — do início (o mais
  cedo entre `data`, `data_fracttal` e a 1ª APR) ao fim (`concluida_em` ou `hoje`); por dia `{"data", "util",
  "estado": "verde"|"amarelo"|"azul"|"vermelho"|"cinza", "apr": int, "rdo": int, "epi": int, "motivo",
  "liberada": bool, "depois": bool, "pelo_site": bool, "foto_outro_dia": bool}`. Casa as linhas por `os_link` e, sem ele,
  pelos dígitos do `numero_os` (essas com `pelo_site`). Fim de semana e feriado sem nada: `cinza`.
- `contagens(dias: list, eventos: list) -> dict` — `{"desde_inicio", "completos", "justificados", "vazios",
  "prazo_previsto", "prazo_atual"}` (prazo dos eventos `prazo`, o primeiro e o último).
- `linha_da_nota(dia: dict) -> str` — `"[07/12/2026] APR ok (3 assinaturas) · RDO: avanço 40%; pendências: ... ·
  Fotos: 6"` ou `"[05/12/2026] Sem atividade: Chuva (texto)"`; sem nome de pessoa.
- `data_da_foto(conteudo: bytes) -> date | None` — EXIF `DateTimeOriginal` pelo Pillow; qualquer erro → `None`.

- [ ] **Step 1: Write the failing tests** com `AGORA = datetime(2026, 12, 8, 9, 0, tzinfo=BRT)`:
  - `test_selo_confere_so_o_proprio_numero`: `selo_confere(k, "15872", selo(k, "15872"))` e não para `"15873"`.
  - `test_cpf_com_mascara_casa_com_a_presenca` (Review Focus 4): presença `"000.000.000-00"` aprovada, busca
    `" 00000000000 "` → acha; pendente → `None`.
  - `test_apr_sem_sinal_conta_no_dia_que_abriu` (Review Focus 1): `data_apr=07/12`, `aberta_em=07/12 23:50 BRT`,
    `agora=08/12 09:00` → `None`; e em `dias` o 07/12 sai com `depois=True`.
  - `test_apr_retroativa_recusada_e_liberada_aceita`: `data_apr=05/12`, `aberta_em=08/12 08:00` → texto de recusa; com
    `liberadas={date(2026,12,5)}` → `None`.
  - `test_apr_de_mais_de_36h_recusada` e `test_apr_futura_recusada`.
  - `test_duas_aprs_no_mesmo_dia_sao_um_dia` (Review Focus 2): `dias` com 2 APRs em 07/12 → um item, `apr == 2`.
  - `test_rdo_sem_apr_do_dia_recusado`, `test_rdo_de_8_dias_atras_recusado`, `test_segundo_rdo_do_dia_recusado`.
  - `test_estados_do_dia`: APR+RDO verde; só APR amarelo; justificativa azul; útil sem nada vermelho; sábado sem nada
    cinza; feriado de 25/12 cinza.
  - `test_linha_pelo_site_conta`: APR sem `os_link` com `numero_os="OS 15872"` → conta, `pelo_site=True`.
  - `test_servico_epi`: "Supressão Vegetal" → `rocagem`; "Poda química" → `poda_quimica`; "Lavagem" →
    `limpeza_modulos`; "Drenagem" → `None`.
  - `test_linha_da_nota_sem_nome` (o texto não traz o `responsavel` da APR).
  - `test_data_da_foto`: JPEG gerado no teste com EXIF de 2026-12-06 → `date(2026, 12, 6)`; bytes ruins → `None`.
- [ ] **Step 2:** `python -m pytest tests/test_sso_osg_regras.py -q` → falham.
- [ ] **Step 3:** implementar `nexus/sso/osg.py` com as assinaturas acima.
- [ ] **Step 4:** os testes passam.
- [ ] **Step 5: Commit** `feat(sso): as regras da OS pelo link - selo, CPF, APR do dia, RDO, justificativa e os dias`

### Task 3: O link do terceiro (rotas públicas e a página)

**Files:**
- Create: `nexus/sso/osg_rotas.py` (as rotas no `bp` do `sso`, importado onde o `api.py` registra as dele),
  `nexus/sso/templates/sso/osg.html`, `nexus/static/sso/osg.js`, `nexus/static/sso/osg.css`
- Modify: `nexus/sso/api.py` (`PUBLICAS` com as rotas novas)
- Test: `tests/test_sso_osg_link.py` (o app de teste e o gravador falso como em `tests/test_sso_api.py`; o Radar
  com uma OS fictícia no estado da zeladoria)

**Interfaces:**
- Consumes: Task 1 (abas e colunas), Task 2 (todas as regras).
- Produces (rotas, todas debaixo de `/t/sso/os/<numero>/<selo>`; selo errado → 404 sem dizer por quê):
  - `GET ""` → a página (`osg.html`), sem dado pessoal no HTML.
  - `POST "/entrar"` `{cpf}` → `{"passe", "nome", "liberado_ate"}`; sem integração e sem liberação → 403
    `{"erro", "integracao": "<endereço do site do SSO>"}`. O passe: `URLSafeTimedSerializer` com a chave do Nexus,
    sal `"sso-osg"`, conteúdo `{"n": numero, "c": cpf_hmac, "nome": nome}`, vale 30 dias; vai no cabeçalho
    `X-OSG-Passe`.
  - `GET "/dia"` → `{"os": {numero, usina, servico, empresa, aberta}, "hoje", "dias": dias(...)[-14:],
    "epi_pendente", "apr_hoje", "liberadas"}` (sem nomes).
  - `POST "/apr"`, `"/epi"`, `"/rdo"`, `"/justificar"` → `{"ok": true}` ou 4xx `{"erro"}`. O servidor põe `usina`,
    `numero_os` e `os_link` (do Radar), `empresa_contratada`/`empresa` (do Radar), `responsavel` (nome da presença),
    `aberta_em` (do corpo), e passa a linha por `regras._do_fornecedor` antes do `g.aplicar(..., interno=True)`; o
    `/rdo` lê `data_da_foto` dos arquivos já enviados (do disco do SSO) e grava `fotos_datas`.
  - Fotos e assinaturas: o mesmo `/t/sso/api/arquivo` do site (o `_origem_ok` já aceita o próprio Nexus).
- Na página: passos na ordem (APR → EPI no 1º dia → RDO; "Não houve trabalho hoje?"), dias anteriores com o que falta,
  o formulário da APR com as listas de `apr-opcoes.js` do pacote (copiar só as listas, sem dado pessoal), o quadro de
  assinatura no molde da PT (`campo/pt_assinar.html`), rascunho por formulário no `localStorage` (chave por OS e dia)
  apagado só depois do `ok`, e o erro dito na tela.

- [ ] **Step 1: Write the failing tests:**
  - `test_selo_errado_404` e `test_pagina_abre_sem_dado_pessoal` (o HTML não contém o nome da presença fictícia).
  - `test_entrar_sem_integracao_bloqueia`, `test_entrar_aprovado_devolve_passe`, `test_entrar_liberado_passa`.
  - `test_apr_grava_com_os_link_e_dados_do_radar` (a linha no estado tem `os_link == "15872"`, a usina e a empresa do
    Radar, o `responsavel` da presença).
  - `test_rdo_antes_da_apr_recusado`, `test_justificar_grava_evento`.
  - `test_os_concluida_recusa_envio` (Review Focus 3): muda o status no Radar → `/apr` 409 "a OS fechou".
  - `test_sso_carregando_responde_503_com_mensagem` (Review Focus 5).
  - `test_passe_de_outra_os_recusado`.
  - O teste `test_toda_rota_nao_publica_exige_login` segue passando.
- [ ] **Step 2:** rodar → falham.
- [ ] **Step 3:** implementar rotas, página, JS e CSS.
- [ ] **Step 4:** `python -m pytest tests/test_sso_osg_link.py tests/test_sso_api.py -q` e o teste das rotas públicas
  passam.
- [ ] **Step 5: Commit** `feat(sso): o link da OS para o terceiro - APR do dia, EPI, RDO e o dia justificado`

### Task 4: OS em campo (a tela do HEAD)

**Files:**
- Modify: `nexus/torres/zeladoria/__init__.py` (a `Tela("os-campo", "OS em campo", "Que OS de zeladoria estão em
  campo, e qual o link de cada uma?", ...)` e as rotas)
- Create: `nexus/torres/zeladoria/templates/zeladoria/os_campo.html`
- Test: `tests/test_zeladoria_os_campo.py`

**Interfaces:**
- Consumes: `osg.os_do_radar`, `osg.selo`, o estado do Radar (`nexus.zeladoria.leitura.estado`), o gravador do SSO.
- Produces: `GET /t/zeladoria/os-campo` (as OS abertas do Radar com número: usina, serviço, fornecedor, Copiar link,
  Mandar no WhatsApp com o telefone do fornecedor casado pelo nome no `fornecedores` do Radar, o prazo);
  `POST /t/zeladoria/os-campo/prazo` `{numero, inicio, fim, motivo}` → evento `prazo`. Só setor ZELADORIA ou admin.

- [ ] **Step 1:** testes: a OS aberta aparece com o link do `endereco_publico()` e o selo certo; a concluída não
  aparece; o prazo grava o evento; sem login → vai ao login.
- [ ] **Step 2:** rodar → falham. **Step 3:** implementar. **Step 4:** passam.
- [ ] **Step 5: Commit** `feat(zeladoria): OS em campo - o link de cada OS para o terceiro e o prazo previsto`

### Task 5: O mural da Segurança e as exceções

**Files:**
- Modify: `nexus/torres/zeladoria/__init__.py` (`Tela("seguranca-os", "Segurança das OS", "Cada OS em campo teve APR e
  RDO em cada dia, ou a justificativa?", ...)`)
- Create: `nexus/torres/zeladoria/templates/zeladoria/seguranca_os.html`, `nexus/static/zeladoria/seguranca_os.js`
- Test: `tests/test_zeladoria_seguranca_os.py`

**Interfaces:**
- Consumes: `osg.dias`, `osg.contagens`, `osg.cpf_hmac`, `arquivos.assinadas` (os links das fotos), o gravador.
- Produces: `GET /t/zeladoria/seguranca-os` (uma linha por OS aberta, 14 colunas de dias, as contagens, filtros de
  fornecedor, usina, serviço e "só com vermelho"; a legenda e o "como se conta" no "!");
  `GET /t/zeladoria/seguranca-os/<numero>/<data>` (o que foi enviado no dia: APR, EPI, RDO, fotos assinadas, "foto de
  outro dia", "enviada depois", "pelo site"); `POST .../liberar-cpf` `{numero, cpf, dias (1-7), motivo}` → evento
  `excecao_cpf` com `ate`; `POST .../liberar-apr` `{numero, data, motivo}` → evento `excecao_apr`; o "Remarcar prazo"
  da linha usa o `POST /t/zeladoria/os-campo/prazo` da Task 4. Quem vê: setor
  ZELADORIA, admin, e o setor da Segurança depois de ganhar a tela em Base → Acessos.

- [ ] **Step 1:** testes: as cores de um dia de cada tipo na página; a gaveta do dia traz a foto com `?a=`; liberar CPF
  grava o HMAC (nunca o CPF) e o `/entrar` do link passa a aceitar; liberar APR deixa o `/apr` daquele dia passar uma
  vez; quem não tem a tela recebe 403.
- [ ] **Step 2:** falham. **Step 3:** implementar. **Step 4:** passam.
- [ ] **Step 5: Commit** `feat(zeladoria): o mural Segurança das OS - os dias de cada OS, as exceções e o detalhe do dia`

### Task 6: Levar à nota da OS

**Files:**
- Modify: `nexus/torres/oscreator/ponte.py` (rota `POST /os/_nexus/osg/nota`), `seguranca_os.html` (o botão e a
  contagem do que espera)
- Test: `tests/test_osg_nota.py`

**Interfaces:**
- Consumes: `osg.linha_da_nota`, `osg.dias`, os eventos `nota`; da ponte, `sessao_do_os`, `os_equipe.ler_os(folio)` e
  `_acrescentar_na_nota(os_api, regra, o, linhas)` (o caminho do comentário da Engenharia, `ponte.py:1170-1215`).
- Produces: `POST /os/_nexus/osg/nota` `{numero}` → escreve as linhas dos dias fechados que não têm evento `nota`, em
  ordem de data, e grava um evento `nota` por dia com a linha; `{"ok", "levadas"}`; sem sessão do Fracttal → 401 com o
  `login`, como o comentário.

- [ ] **Step 1:** testes com o `_acrescentar_na_nota` trocado por um falso: leva só os dias sem evento `nota`; o
  segundo clique não repete; Fracttal fora → 502 e nenhum evento gravado.
- [ ] **Step 2:** falham. **Step 3:** implementar. **Step 4:** passam.
- [ ] **Step 5: Commit** `feat(zeladoria): levar os dias da OS à nota do Fracttal pelo mural`

### Task 7: Prova e documentação

**Files:**
- Modify: `nexus/sso/CLAUDE.md` (seção "A OS pelo link"), `nexus/torres/zeladoria/CLAUDE.md` (as duas telas),
  `CLAUDE.md` da raiz (a linha da Zeladoria e a do SSO na tabela)

- [ ] **Step 1:** suíte inteira com teto de memória: `python -m pytest -q` (com o `.env`), tudo verde.
- [ ] **Step 2:** cópia de prova (`python ferramentas/subir_copia_de_prova.py --porta 5170`, `NEXUS_SSO_GRAVA=1`,
  `NEXUS_DADOS` de rascunho): o link de uma OS do Radar real (só leitura do banco), CPF fictício liberado pelo mural,
  APR com assinatura, EPI, RDO com foto, justificativa, o mural com as cores e a gaveta; tudo a 375 px e no computador,
  nos dois temas.
- [ ] **Step 3:** os três `CLAUDE.md` em dia.
- [ ] **Step 4: Commit** `docs(sso, zeladoria): a OS pelo link do terceiro e o mural da Segurança`
