# Visão do gestor (Usinas 360°), rodada 1 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uma tela "Visão do gestor" na Usinas 360°, só para administradores e gestores de contrato, no desenho do Painel do responsável: raio-x por usina (PR × OS, zeladoria, alertas com o ofensor da Análise), chamados em aberto, tarefas por semana com a gaveta por usina, e o quadro dos contratos, com o relatório em PDF e Excel.

**Architecture:** As contas são funções puras num módulo só (`nexus/campo/visao_gestor.py`), alimentadas pelas fontes que as telas donas já leem (a Visão do responsável, a Gestão PCM sem esperar, os chamados com a última observação do OS Creator, o Comando › Contratos). A tela mora em `nexus/torres/campo/gestor_tela.py` (rotas finas), com o template e um JS próprios; a gaveta da semana e o detalhe do ofensor chegam por pedaços depois da página. O item do menu aparece pela pessoa ser gestora no cadastro (o gancho do `setor_telas.acesso()`).

**Tech Stack:** Python 3 / Flask / Jinja2, JS sem framework, SVG desenhado no servidor, reportlab (o PDF do Painel) e openpyxl, pytest a partir da raiz.

**Spec:** `docs/superpowers/specs/2026-11-30-visao-do-gestor-design.md` (leia as três "Revisão da maquete": elas valem por cima do resto)

## Global Constraints

- Tudo em pt-BR, inclusive comentários; comentário diz o **porquê**, citando o pedido do Levi com a data (30/11/2026).
- Sem emoji; tema navy; severidade por cor (`--critico`, `--alerta`, `--ok`, `--mudo`); a estrutura e as classes do Painel do responsável (`pn-*`, `pn-kpi`, `pn-q`).
- Filtros digitáveis no padrão Nexus (`static/lista-sugestoes.js`), nunca `<select>` puro nem `<datalist>`.
- Nenhum pedido ao Fracttal e nenhuma espera de download no pedido da página: Gestão PCM só por `pcm.fonte.ler_gestao_sem_esperar`; a cascata da Análise (que lê o Fracttal na plataforma) só no clique.
- Sem dado não se inventa: o que a fonte não traz sai "—" ou "sem dado", nunca 0.
- Quem vê: administrador ou gestor de contrato no cadastro (`gestor_contrato_id` de usina mobilizada); o cliente nunca.
- As réguas (confirmadas pelo Levi): PR baixo = PR do mês abaixo do PR previsto; Ofensor não mapeado = PR baixo e nenhuma OS aberta de tipo corretiva, corretiva emergencial, religamento ou religamento remoto; Campo não executando = PR baixo e 5 ou mais OS (não tarefas) atrasadas; sujidade e vegetação = nota de 1 a 5, **1 verde, 2 amarelo, 3 ou mais vermelho**; chamado sem atualização há 10 dias ou mais em vermelho; contrato: a vencer em 7 dias, aniversário em 60 dias.
- Commit por tarefa, trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; push só na última tarefa; nunca `git add -A`; `docs/mockups/` não sobe.

## Review Focus

- Gestor sem nenhuma usina mobilizada, ou filtro que esvazia tudo: a tela abre com os quadros vazios e a frase do porquê, nunca 500. Teste na Task 7.
- A cópia da Gestão PCM ainda não está na memória (o Nexus acabou de subir): o quadro das semanas diz "carregando" e tenta de novo, sem travar a página. Teste na Task 3 (a função com `None`) e na Task 7 (a página).
- A tarefa da Gestão PCM cuja usina não liga ao cadastro: fica fora das contas e a gaveta diz quantas ficaram de fora. Teste na Task 3.
- O cliente do Contratos com nome diferente do cadastro (o "Thopen" × "THOPEN ENERGIA"): liga pela regra que o Comando › Contratos já usa, e o que não liga aparece como "sem contrato lido" no cartão, não some. Teste na Task 5.
- A plataforma fora (a cascata não responde, 502, tempo esgotado): o detalhe do ofensor diz "a Análise da usina não respondeu agora" e a linha segue. Teste na Task 6.

---

### Task 1: Quem vê (o gancho do menu e o portão da tela)

**Files:**
- Modify: `nexus/torres/campo/__init__.py` (a `Tela("gestor", "Visão do gestor", ...)` logo depois da "responsaveis"), `nexus/auth/setor_telas.py` (`acesso()`: como o `ZA.aprovado`, a pessoa gestora ganha `campo/gestor`)
- Create: `nexus/torres/campo/gestor_tela.py` (por ora só `quem_ve_o_gestor()` e a rota `GET /t/campo/gestor` com a casca e a regra)
- Test: `tests/test_campo_visao_gestor_acesso_30_11.py`

**Interfaces:**
- Produces: `gestor_tela.quem_ve_o_gestor() -> dict` → `{"pode": bool, "aviso": str, "pessoa_id": int | None, "nome": str}`; `pode` = administrador, ou a pessoa do login (`visao.pessoa_do_login(email, nome)`) é `gestor_contrato_id` de alguma usina mobilizada; cliente (`via == "cliente"` ou Modo cliente) nunca. Endpoint `torre_campo.gestor` (`/t/campo/gestor`); sem poder → 403 com a regra ("A Visão do gestor é dos administradores e dos gestores de contrato do cadastro").
- Produces: `setor_telas.acesso()` inclui `"campo/gestor"` em `telas` para a pessoa gestora (a leitura do cadastro guardada no próprio pedido, como o resto do `acesso`; falhou, não inclui).

- [ ] **Step 1: Testes que falham** — `test_o_administrador_ve`, `test_o_gestor_do_cadastro_ve_e_ganha_o_item_do_menu` (fixture do cadastro com `gestor_contrato_id` da pessoa do login), `test_quem_nao_e_gestor_leva_403_com_a_regra`, `test_o_cliente_nunca`, `test_gestor_so_de_usina_nao_mobilizada_nao_ve`.
- [ ] **Step 2: Rodar** — `python -m pytest -q tests/test_campo_visao_gestor_acesso_30_11.py` → FAIL.
- [ ] **Step 3: Implementar** a tela, o gancho e o portão.
- [ ] **Step 4: Rodar** o arquivo e `python -m pytest -q tests/ -k "setor_telas or menu or acesso"` → PASS.
- [ ] **Step 5: Commit** `feat(campo): Visao do gestor - quem ve (administrador e gestor de contrato do cadastro) e o item do menu so para eles`

### Task 2: O raio-x por usina (contas puras)

**Files:**
- Create: `nexus/campo/visao_gestor.py`
- Modify: `nexus/campo/manutencao.py` (`tarefas_por_usina`: a saída por usina ganha `tipos_abertos: list[str]`, os `tipo_tarefa` distintos das OS abertas; nada mais muda)
- Test: `tests/test_campo_visao_gestor_raio_x_30_11.py`

**Interfaces:**
- Consumes: as linhas da Visão (`campo_resp.visao_responsaveis().dados["usinas"]`, cada uma com `usina_id`, `usina`, `cliente`, `equipe`, `gestor`, `metas` (`pr`, `pr_meta`), `manutencao` (`os_abertas`, `atrasadas_os`, `tipos_abertos`), `limpeza` (`sujidade`, `vegetacao`)).
- Produces: `TIPOS_QUE_MAPEIAM = ("corretiva", "corretiva_emergencial", "religamento", "religamento_remoto")`; `cor_da_nota(n: int | None) -> str` (`"ok"` 1, `"alerta"` 2, `"critico"` ≥3, `"neutro"` None); `raio_x(usinas: list[dict]) -> dict` → `{"linhas": [{"usina_id", "usina", "cliente", "equipe", "pr", "pr_meta", "pr_baixo": bool | None, "os_abertas", "atrasadas", "sujidade", "sujidade_cor", "vegetacao", "vegetacao_cor", "alerta": "ofensor" | "campo" | "" , "sem_dado": bool}], "n_pr_baixo", "n_ofensor", "n_campo", "os_abertas", "atrasadas"}`; ordem: as de PR baixo primeiro (a pior razão PR/previsto em cima), depois as outras, sem dado no fim.

- [ ] **Step 1: Testes que falham** (valores exatos): `test_pr_baixo_sem_os_que_mapeia_e_ofensor` (PR 71,2 × 79,0, `tipos_abertos=["preventiva"]` → `"ofensor"`), `test_religamento_aberto_mapeia` (`["religamento_remoto"]` → `""`), `test_cinco_os_atrasadas_e_campo` (PR baixo, `atrasadas_os=5`, `["corretiva"]` → `"campo"`; com 4 → `""`), `test_sem_pr_ou_sem_previsto_fica_fora_dos_alertas` (`pr=None` → `alerta ""`, `sem_dado True`), `test_cor_da_nota` (1 ok, 2 alerta, 3 critico, 5 critico, None neutro), `test_a_ordem_do_raio_x`, `test_tipos_abertos_na_manutencao` (duas OS abertas, uma corretiva e uma preventiva → `["corretiva", "preventiva"]`).
- [ ] **Step 2: Rodar** → FAIL.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Rodar** o arquivo e `python -m pytest -q tests/ -k "manutencao or responsav"` → PASS.
- [ ] **Step 5: Commit** `feat(campo): o raio-x do gestor - PR x previsto, OS, zeladoria pela nota e os alertas de ofensor nao mapeado e campo nao executando`

### Task 3: As tarefas por semana (contas puras + a gaveta)

**Files:**
- Modify: `nexus/campo/visao_gestor.py`
- Create: `nexus/torres/campo/templates/campo/_gestor_semana.html` (a gaveta)
- Modify: `nexus/torres/campo/gestor_tela.py` (rota `GET /t/campo/gestor/semana?w=AAAA-Wnn&<filtros>` → a gaveta)
- Test: `tests/test_campo_visao_gestor_semanas_30_11.py`

**Interfaces:**
- Consumes: as tarefas da Gestão PCM (`pcm.fonte.ler_gestao_sem_esperar(cfg)`: `None` = ainda não leu; senão `.dados["tarefas"]`, cada uma com `os`, `tarefa`, `tipo`, `usina`, `cluster`, `cliente`, `criacao`, `dataProg`, `dataFinal`, `estado`, e o técnico quando o arquivo trouxer — confira em `nexus/pcm/gestao.py`), o ligador `b.lig.usina_do_fracttal(nome) -> int | None`.
- Produces: `situacao_da_tarefa(t: dict, hoje: date) -> str` → `"Executada"` (estado Finalizada), `"Em progresso"`, `"Pausada"`, `"Atrasada"` (dataProg < hoje, não finalizada, não pausada), `"No prazo"`; `semanas(tarefas: list[dict] | None, uids: set[int], usina_de: Callable, hoje: date, n: int = 8) -> dict` → `{"pronto": bool, "semanas": [{"w": "2026-W49", "rot": "W49", "de": "30/11", "ate": "06/12", "programadas", "criadas", "executadas"}], "sem_usina": int}` (a corrente por último; conta TAREFAS; semana ISO de segunda a domingo; cancelada não conta); `semana_detalhe(tarefas, uids, usina_de, w: str, hoje: date) -> dict` → `{"w", "rot", "de", "ate", "programadas", "criadas", "executadas", "taxa", "dias": [{"dia": "30/11", "programadas", "criadas", "executadas"}], "usinas": [{"usina_id", "usina", "programadas", "executadas", "tarefas": [{"os", "tarefa", "tipo", "tecnico", "programada": "02/12", "situacao"}]}], "sem_usina": int}` (usinas da que mais ficou para trás para a que menos).
- A gaveta (template): no topo a semana e as três contas numa linha; "O que cada cor conta" e "Dia a dia" em `<details>` FECHADOS; o corpo "Usina por usina" (cada usina um `<details>`, a 1ª aberta); a coluna "Programada" só com a data; a situação com a cor (Executada ok, Atrasada critico, Pausada alerta, No prazo mudo); a gaveta alarga para o nome inteiro (`min-width:420px; max-width:62vw`, nome sem quebra).

- [ ] **Step 1: Testes que falham**: `test_conta_tarefas_e_nao_os` (uma OS com 3 tarefas programadas na semana → 3), `test_semana_iso_e_as_8_ultimas`, `test_atrasada_e_no_prazo` (dataProg 30/11, hoje 02/12, não finalizada → "Atrasada"; dataProg 04/12 → "No prazo"; pausada com dataProg passada → "Pausada"), `test_cancelada_nao_conta`, `test_tarefa_sem_usina_fica_fora_e_e_contada`, `test_sem_a_copia_ainda_nao_esta_pronto` (`tarefas=None` → `pronto False`), `test_a_gaveta_recolhe_as_contas_e_o_dia_a_dia` (o HTML tem dois `<details` sem `open` antes de "Usina por usina").
- [ ] **Step 2: Rodar** → FAIL.
- [ ] **Step 3: Implementar.**
- [ ] **Step 4: Rodar** → PASS.
- [ ] **Step 5: Commit** `feat(campo): as tarefas por semana do gestor - programadas, criadas e executadas por semana ISO e a gaveta usina por usina`

### Task 4: Chamados em aberto (contas puras)

**Files:**
- Modify: `nexus/campo/visao_gestor.py`
- Test: `tests/test_campo_visao_gestor_chamados_30_11.py`

**Interfaces:**
- Consumes: os chamados de cada usina na régua do quadro "Chamados abertos" do Painel (`painel_responsavel.chamados` / `u["chamados"]`), a última observação de cada OS (`nexus/torres/oscreator/os_creator/chamados_obs_store.ultima_por_os() -> {os: data}`).
- Produces: `chamados(usinas: list[dict], ultimas: dict, hoje: date) -> dict` → `{"n", "n_usinas", "sem_atualizacao_10", "grupos": [{"usina_id", "usina", "cliente", "equipe", "itens": [{"os", "equipamento", "status", "aberto_ha": int, "atualizado_ha": int, "atualizado_cor": "critico" | ""}]}]}`; atualizado = a última observação, sem ela a abertura; 10 dias ou mais → `"critico"`; o mais antigo primeiro.

- [ ] **Step 1: Testes que falham**: `test_atualizado_pela_ultima_observacao`, `test_sem_observacao_vale_a_abertura`, `test_dez_dias_sem_atualizacao_fica_vermelho`, `test_o_mais_antigo_primeiro`.
- [ ] **Step 2–4: Rodar (FAIL) → Implementar → Rodar (PASS).**
- [ ] **Step 5: Commit** `feat(campo): os chamados em aberto do gestor com a ultima atualizacao do OS Creator`

### Task 5: O quadro dos contratos (contas puras)

**Files:**
- Modify: `nexus/campo/visao_gestor.py`
- Test: `tests/test_campo_visao_gestor_contratos_30_11.py`

**Interfaces:**
- Consumes: o Comando › Contratos (`torres/comando/contratos_tela._base()` e `contratos/controle.com_datas(dados, hoje)`, a `edicao` aplicada como a tela faz; os contratos com cliente, vigência, aniversário, pasta; as obrigações com tipo, descrição, vencimento, status, entrega; os adicionais com resposta, BM e NF), e a ligação cliente do contrato ↔ cliente do cadastro que o Comando › Contratos já usa (ache-a: `contratos_tela._fontes_da_ligacao`/`dossie_fontes.contrato_da_usina`; não crie outra).
- Produces: `contratos(dados: dict | None, clientes: set[str], hoje: date) -> dict` → `{"pronto": bool, "atrasados", "a_vencer_7", "adicionais_sem_nf", "aniversarios_60", "cartoes": [{"cliente", "n_usinas", "vigencia_ate", "aniversario_em": int | None, "url_contrato", "url_pasta", "itens": [{"o_que", "quando", "situacao": "entregue" | "a vencer em N dias" | "atrasado N dias" | "sem data", "cor"}], "sem_contrato_lido": bool}]}`; os itens = as obrigações de tipo Entregável e Medição do mês (e as atrasadas de antes), mais "Adicionais: N aprovados sem NF"; nada que o Contratos não guarda (sem data de aprovação do BM, sem NF da mensalidade).

- [ ] **Step 1: Testes que falham**: `test_entregavel_a_vencer_atrasado_e_entregue`, `test_sem_vencimento_e_sem_data`, `test_adicionais_aprovados_sem_nf`, `test_aniversario_em_60_dias`, `test_cliente_sem_contrato_lido_aparece_assim`, `test_so_os_clientes_do_filtro`.
- [ ] **Step 2–4: Rodar (FAIL) → Implementar → Rodar (PASS).**
- [ ] **Step 5: Commit** `feat(campo): os contratos do gestor - entregaveis e BM do mes, adicionais sem NF e o aniversario, pelo Comando Contratos`

### Task 6: O ofensor detalhado (a cascata da Análise da usina, no clique)

**Files:**
- Modify: `nexus/torres/campo/gestor_tela.py` (rota `GET /t/campo/gestor/ofensor/<int:usina_id>` → o pedaço)
- Create: `nexus/torres/campo/templates/campo/_gestor_ofensor.html`
- Test: `tests/test_campo_visao_gestor_ofensor_30_11.py`

**Interfaces:**
- Consumes: a plataforma por `NEXUS_PLATAFORMA_URL`/`NEXUS_PLATAFORMA_TOKEN` e `nexus/performance/ponte.enviar(**ponte.montar_pedido(url, token, "GET", "/api/cascata?usina=<nome>&ano=&mes=", [], None, None))` (o padrão de `nexus/campo/visao_cliente.py:~446`); a resposta de `plataforma/app.py::_cascata_usina` (`possivel`, `geracao`, `perda_ipoa`, `perda_trk`, `perda_rede`, `perda_equip`, `nao_explicado`, `abertos`, `fracttal_ok`, `fracttal_erro`).
- Produces: o pedaço com "Da Análise da usina (mês): N MWh abaixo do possível", as linhas irradiação (externo), trackers parados, desligamentos (rede · equipamento), **Não explicado (o ofensor não mapeado)** em vermelho, os ofensores em aberto e o link "abrir a Análise da usina"; a plataforma fora/sem leitura → "A Análise da usina não respondeu agora (…)." Cópia de 10 min por usina e mês.

- [ ] **Step 1: Testes que falham** (a ponte dublada): `test_a_cascata_vira_o_detalhe`, `test_a_plataforma_fora_diz_e_nao_quebra`, `test_sem_url_da_plataforma_diz`, `test_quem_nao_ve_o_gestor_leva_403`.
- [ ] **Step 2–4: Rodar (FAIL) → Implementar → Rodar (PASS).**
- [ ] **Step 5: Commit** `feat(campo): o ofensor nao mapeado detalhado pela cascata da Analise da usina, no clique`

### Task 7: A página

**Files:**
- Modify: `nexus/torres/campo/gestor_tela.py` (a rota `/t/campo/gestor` monta tudo)
- Create: `nexus/torres/campo/templates/campo/gestor.html`, `nexus/static/visao-gestor.js`
- Modify: `nexus/static/campo.css` (as classes `vg-*` da maquete `docs/mockups/visao-do-gestor/visao-do-gestor.html`, sem os dados de exemplo)
- Test: `tests/test_campo_visao_gestor_30_11.py`

**Interfaces:**
- Consumes: Tasks 1–6.
- Produces: a página no desenho aprovado — cabeçalho (nome do gestor, "Gestor de contrato · N usinas · N clientes · N equipes"); filtros digitáveis Gestor de contrato (abre no gestor do login; "Todos" = a carteira; o administrador sem usina abre em Todos), Cliente, Equipe, busca; "Gerar relatório" à direita; três números no alto (Ofensor não mapeado, Campo não executando, OS em aberto · atrasadas) — **sem número de chamados no alto**; linha 1: Raio-x (2/3, colunas centralizadas menos a Usina; o clique no "Ofensor não mapeado" abre embaixo da linha o pedaço da Task 6) e Chamados em aberto (1/3, com as colunas "Aberto há" e "Atualizado"); linha 2: "OS por semana" na largura toda (SVG do servidor: um grupo de 3 colunas por semana, o número em cada coluna, "W49" e "30/11 a 06/12" embaixo, setas para semanas anteriores; o clique abre a gaveta da Task 3); linha 3: Contratos (um cartão por cliente, Abrir contrato e Pasta).
- Cada fonte no `try` dela (a que falha vira o aviso do quadro); a página nunca espera a Gestão PCM (sem a cópia: "carregando", e o JS tenta de novo em 15 s).

- [ ] **Step 1: Testes que falham**: `test_a_pagina_do_gestor` (os quadros, as colunas Sujidade e Vegetação, a classe de centralização, sem KPI de chamados), `test_abre_nas_usinas_do_gestor_e_todos_mostra_a_carteira`, `test_gestor_sem_usina_e_filtro_vazio_nao_quebram`, `test_a_gestao_pcm_ainda_nao_lida_diz_carregando`, `test_uma_fonte_que_falha_vira_aviso_no_quadro`, `test_os_filtros_sao_digitaveis` (`data-lista`, nenhum `<select>`).
- [ ] **Step 2–4: Rodar (FAIL) → Implementar → Rodar (PASS)**, mais `python -m pytest -q tests/ -k "gestor or responsav or prefixo or larguras"`.
- [ ] **Step 5: Commit** `feat(campo): Visao do gestor - a pagina (raio-x, chamados, tarefas por semana e contratos)`

### Task 8: Gerar relatório (PDF e Excel)

**Files:**
- Modify: `nexus/torres/campo/gestor_tela.py` (rotas `/t/campo/gestor/relatorio.pdf` e `/t/campo/gestor/relatorio.xlsx`, com os filtros da tela)
- Create: `nexus/campo/gestor_relatorio.py` (o PDF no padrão do `nexus/campo/painel_relatorio.py`)
- Test: `tests/test_campo_visao_gestor_relatorio_30_11.py`

**Interfaces:**
- Consumes: as mesmas contas da página (Tasks 2–5) com os filtros.
- Produces: um PDF só com o resumo (os três números), o raio-x, os chamados, as semanas e os contratos, e os filtros aplicados escritos no topo; o Excel com duas abas, "Raio-x" e "Chamados" (as colunas da tela). O botão "Gerar relatório" oferece os dois.

- [ ] **Step 1: Testes que falham**: `test_o_pdf_abre_e_traz_os_quadros` (`%PDF`, texto extraído com os títulos), `test_o_excel_abre_com_as_duas_abas` (openpyxl lê; cabeçalhos certos), `test_os_filtros_valem_no_relatorio`.
- [ ] **Step 2–4: Rodar (FAIL) → Implementar → Rodar (PASS).**
- [ ] **Step 5: Commit** `feat(campo): o relatorio da Visao do gestor em PDF e Excel, com os filtros da tela`

### Task 9: Documentar, medir, subir e conferir no ar

- [ ] **Step 1:** `nexus/torres/campo/CLAUDE.md` (a seção da Visão do gestor: para que serve, quem vê, de onde vem cada número, as réguas e quem as ditou, como provar) e `DESEMPENHO.md` (a medida fria e quente pelo método de lá).
- [ ] **Step 2:** a suíte inteira (`python -m pytest -q -p no:cacheprovider`) verde, fora a falha conhecida de outra sessão.
- [ ] **Step 3:** `git fetch` + `git rebase origin/main` + `git push origin HEAD:main`; esperar o `/saude`; conferir no ar só com GET (a página de um gestor e de um administrador, a gaveta, o ofensor, o PDF) e abrir no Edge do Levi.
