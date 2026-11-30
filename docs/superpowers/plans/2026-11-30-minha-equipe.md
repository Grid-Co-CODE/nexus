# Minha equipe e o Painel do responsável como entrada — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O responsável abre o Nexus no Painel dele e, pelo botão "Minha equipe", toca a semana da equipe: o kanban do Quadro do PCM só com as usinas dele (com arrastar para reprogramar), as OS pausadas, as rondas, o backlog, as pendências e onde cada técnico está agora.

**Architecture:** Uma rota nova na torre Campo (`/t/campo/responsaveis/equipe`) junta o que as telas donas já leem: o Quadro (`pcm.telas._ctx_quadro`, com um recorte pelas usinas do responsável), a Visão do responsável (`campo_resp.visao_responsaveis()`), o Mapa de equipe (`equipe_tela`) e a fila da Aprovação. As contas novas são funções puras num módulo só (`nexus/campo/minha_equipe.py`). O kanban, a janela da tarefa e a fila de reprogramação viram pedaços incluídos pelo Quadro e pela Minha equipe, com o mesmo `pcm-quadro.js`.

**Tech Stack:** Python 3 / Flask / Jinja2, JS sem framework, pytest (a partir da raiz do repositório), node para as funções puras do JS.

**Spec:** `docs/superpowers/specs/2026-11-30-minha-equipe-design.md`

## Global Constraints

- Tudo em pt-BR, inclusive comentários; comentário diz o **porquê**, citando o pedido do Levi com a data (padrão dos arquivos).
- Sem emoji na interface; severidade por cor (`--critico`, `--alerta`, `--ok`, `--mudo`); tema navy.
- Nenhum pedido ao Fracttal no pedido da página: só as cópias (`pcm.fonte.ler`, `fonte.ler_gestao`, `visao_responsaveis`, o diário do Mapa, `regras_app._FILA_CACHE`).
- LGPD da posição: `equipe_tela._registrar_acesso(srv, "abriu_mapa", None, None, agora)` ANTES de qualquer posição sair; sem o disco, nenhuma posição e a frase `SEM_REGISTRO`.
- Cliente (`session["via"] == "cliente"`) nunca vê posição nem a página.
- Reprogramar grava só `pcm.telas.pode_programar()` (administrador ou setor PCM); o resto monta a fila e copia (regra de 16/10/2026).
- Filtro digitável no padrão Nexus: `static/lista-sugestoes.js` (`data-lista="<id>"` + `<script type="application/json" id="<id>">`), nunca `<datalist>` nem `<select>` puro.
- Sem mexer no que o Quadro do PCM mostra hoje (os testes do Quadro conferem); o arrastar é o único comportamento novo lá.
- Teste dubla a fonte paga; o `conftest.py` recusa SunOp e PV Operation.
- Commit por tarefa, com o trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; nada de push até a tarefa final.

## Review Focus

- Usina do responsável cuja tarefa vem com o `cluster` vazio no Quadro (equipe fora do padrão "UF Região NN"): tem de aparecer na Minha equipe (o recorte é pela usina, não pela equipe). Teste na Task 4.
- Linha do Quadro cuja usina o `Ligador` não liga (nem de-para nem código do ativo): fica FORA da Minha equipe e a página diz quantas ficaram de fora ("N tarefas da semana sem usina do cadastro"). Teste na Task 4.
- Responsável sem nenhum técnico no piloto do Nexus Field, ou o serviço do Mapa sem chave: a coluna diz por quê, a página abre. Teste na Task 5.
- Arrastar para sábado/domingo (o motor e o robô só entendem seg a sex): não abre o Reprogramar e avisa. Teste na Task 2.
- Responsável pedido que não existe (`?responsavel=Fulano`), ou "Todos": a Minha equipe não abre com dado de outro; volta ao Painel com aviso. Teste na Task 6.

---

### Task 1: O kanban e a janela do Quadro em pedaços, com a equipe, o técnico e a usina no cartão

**Files:**
- Create: `nexus/templates/pcm/_quadro_kanban.html` (o `cartao_fama` e o bloco `.q-rolo` de `quadro.html:155-242`)
- Create: `nexus/templates/pcm/_quadro_janela.html` (a `aside.q-fila`, o `dialog.q-det` e o `div.q-aviso` de `quadro.html:303-339`)
- Modify: `nexus/templates/pcm/quadro.html` (inclui os dois pedaços no lugar)
- Modify: `nexus/pcm/quadro.py` (`montar`: o cartão leva `uid`, `tid`, `eq`, `tec`; a coluna leva `id` que já existe)
- Test: `tests/test_pcm_quadro_pedacos_30_11.py`

**Interfaces:**
- Produces: `templates/pcm/_quadro_kanban.html` usa as variáveis `q`, `url_todos` e, opcional, `mostrar_equipe` (bool). Cada `.q-col` ganha `data-dia="{{ c.id }}"`; cada `.q-cartao` ganha `data-usina-id="{{ k.uid or '' }}"`, `data-tec-id="{{ k.tid or '' }}"` e `draggable="true"`. Com `mostrar_equipe`, o cartão tem a linha `<div class="q-c-eq">{{ k.eq }} · {{ k.tec }}</div>` (o que faltar some, sem "·" sobrando).
- Produces: o cartão de `Q.montar(...)["colunas"][i]["cartoes"][j]` ganha `"uid": r.get("_uid")`, `"tid": r.get("_tid")`, `"eq": str(r.get("cluster") or "")`, `"tec": str(r.get("resp_os") or "")`.
- Produces: `templates/pcm/_quadro_janela.html` usa `destino`, `pode`, `sem`, `rodada`, `filtros`, `raiz` e, opcional, `volta_equipe` (str: o nome do responsável; vira `<input type="hidden" name="volta_equipe">` no formulário da fila).

- [ ] **Step 1: Write the failing tests** — `test_o_quadro_renderiza_igual_depois_dos_pedacos` (a página `/t/pcm/quadro` do fixture dos testes do Quadro tem os mesmos `q-cartao`, `q-col`, `q-fila`, `q-det` que antes; compare a contagem de cada classe e o texto dos cartões com o HTML antes da mudança, guardado no teste como as contagens: use o fixture que `tests/test_pcm_quadro*.py` já usa); `test_o_cartao_leva_usina_tecnico_e_equipe` (`Q.montar` com uma linha `{"_uid": 7, "_tid": 31, "cluster": "SP Norte 01", "resp_os": "Rafael Moura", ...}` dá cartão com `uid == 7, tid == 31, eq == "SP Norte 01", tec == "Rafael Moura"`; sem as chaves, `uid is None, tid is None, eq == "", tec == ""`); `test_a_coluna_e_o_cartao_tem_os_atributos_do_arrastar` (o HTML tem `data-dia="seg"` e `draggable="true"` e `data-usina-id=`); `test_a_linha_da_equipe_so_com_mostrar_equipe` (render do pedaço com `mostrar_equipe=True` tem `q-c-eq`; o Quadro do PCM não tem).
- [ ] **Step 2: Run** `python -m pytest -q tests/test_pcm_quadro_pedacos_30_11.py` — Expected: FAIL (chaves `uid`/`tid` ausentes, sem `data-dia`).
- [ ] **Step 3: Implement** — mover os blocos para os pedaços com `{% include %}` (o `cartao_fama` vai junto no `_quadro_kanban.html`); as 4 chaves no dicionário do cartão em `montar`; os atributos no HTML; CSS `.q-c-eq{font-size:11.5px;color:var(--mudo);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}` em `static/pcm.css`.
- [ ] **Step 4: Run** `python -m pytest -q tests/test_pcm_quadro_pedacos_30_11.py tests/ -k "quadro"` — Expected: PASS (os testes antigos do Quadro também).
- [ ] **Step 5: Commit** `refactor(pcm): o kanban e a janela do Quadro em pedacos, e o cartao com a usina, o tecnico e a equipe (para a Minha equipe)`

### Task 2: Arrastar o cartão para outro dia abre o Reprogramar com o dia escolhido

**Files:**
- Modify: `nexus/static/pcm-quadro.js`
- Test: `tests/test_pcm_quadro_arrastar_30_11.py` (roda node com `subprocess`, como os testes que já usam `raiz.QuadroLinha`)

**Interfaces:**
- Consumes: `data-dia` na `.q-col` e `draggable="true"` no `.q-cartao` (Task 1); `D.dias` (`[[id, nome], ...]`, seg a sex) do `#q-dados`.
- Produces: `QuadroLinha.diaDoArrasto(diaOrigem: string, diaDestino: string, diasValidos: string[]) -> {dia: string|null, aviso: string}` (pura, exportada para o node). `abrir(i, origem, opcoes)` aceita `opcoes = {dia: "qua"}`: o `<select>` do dia do Reprogramar já vem nele e o foco vai para o do turno.

- [ ] **Step 1: Write the failing test** — node: `diaDoArrasto("seg","qua",["seg","ter","qua","qui","sex"])` → `{dia:"qua", aviso:""}`; `("seg","seg",…)` → `{dia:null, aviso:""}` (soltou no mesmo dia: nada); `("seg","sab",…)` → `{dia:null, aviso:"Reprogramar só para dia útil: o motor e o robô do PCM entendem de segunda a sexta."}`; `("", "qua", …)` → `{dia:"qua", aviso:""}`.
- [ ] **Step 2: Run** `python -m pytest -q tests/test_pcm_quadro_arrastar_30_11.py` — Expected: FAIL (`diaDoArrasto` não existe).
- [ ] **Step 3: Implement** — a função pura; no navegador: `dragstart` guarda o índice do cartão e o dia da coluna de origem, `dragover` na `.q-col` com `preventDefault` e a classe `q-col--alvo`, `drop` chama `diaDoArrasto` e, com dia, `abrir(i, el, {dia})`; com aviso, `aviso(msg)`. Teclado não muda (o Enter segue abrindo a janela). O cartão FAMA não é arrastável.
- [ ] **Step 4: Run** o teste — Expected: PASS.
- [ ] **Step 5: Commit** `feat(pcm): arrastar o cartao para outro dia abre o Reprogramar com o dia escolhido (Levi, 30/11/2026: "a pessoa arrasta, ja vai preencher o dia")`

### Task 3: O Gravar da fila volta para a Minha equipe

**Files:**
- Modify: `nexus/pcm/telas.py` (`quadro_reprogramar` e `_ctx_reprogramar`), `nexus/templates/pcm/reprogramar.html`
- Test: `tests/test_pcm_reprogramar_volta_30_11.py`

**Interfaces:**
- Consumes: o campo `volta_equipe` do formulário (Task 1).
- Produces: com `volta_equipe` (texto até 160, sem quebra de linha), os redirecionamentos de "salvo" e "aplicado" vão a `na_raiz("/t/campo/responsaveis/equipe?") + urlencode({"responsavel": volta_equipe, "feito": ..., "n": ...})`; a confirmação da semana em curso (`reprogramar.html`) leva o campo adiante. Sem ele, tudo como hoje.

- [ ] **Step 1: Write the failing tests** — `test_o_gravar_nas_observacoes_volta_para_a_minha_equipe` (destino `nexus`, com `Q.salvar_no_nexus` dublado: `Location` termina em `/t/campo/responsaveis/equipe?responsavel=Ciclano+Chefe&feito=salvo&n=1`); `test_sem_volta_equipe_segue_no_quadro` (o mesmo POST sem o campo volta a `/t/pcm/quadro?`); `test_a_confirmacao_leva_a_volta_adiante` (destino `atual` sem `confirmo`: o HTML tem `name="volta_equipe" value="Ciclano Chefe"`).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** — `_volta_equipe(f) -> str` (limpa: `strip`, tira `\r\n`, corta em 160) e o desvio nos dois `redirect`; o campo escondido em `reprogramar.html`.
- [ ] **Step 4: Run** — Expected: PASS, e `python -m pytest -q tests/ -k "reprogram"` verde.
- [ ] **Step 5: Commit** `feat(pcm): o Gravar da fila volta para a Minha equipe quando veio de la`

### Task 4: As contas da Minha equipe (funções puras)

**Files:**
- Create: `nexus/campo/minha_equipe.py`
- Test: `tests/test_campo_minha_equipe_contas_30_11.py`

**Interfaces:**
- Consumes: `Q.estado(r)`, `Q._num(v)` de `nexus/pcm/quadro.py`; as linhas da Visão (`campo_resp.visao_responsaveis().dados["usinas"]`, cada uma com `usina_id`, `usina`, `responsavel`, `equipe`, `ronda`, `manutencao`).
- Produces (todas puras, sem Flask):
  - `usinas_do_responsavel(usinas: list[dict], responsavel: str) -> list[dict]` — as linhas com `u["responsavel"] == responsavel`.
  - `recortar_semana(sem: dict, uids: set[int], usina_de: Callable[[str, str], int | None], pessoa_de: Callable[[str], int | None]) -> tuple[dict, int]` — (cópia de `sem` com `rows` e `pendentes` só das usinas `uids`, cada linha com `_uid` e `_tid`; quantas linhas da semana ficaram sem usina do cadastro). `usina_de(usina_texto, codigo)` é `lambda t, c: b.lig.usina(t, c)[0]`; `pessoa_de(nome)` sai do mapa `ligacao_cadastro.mapas()["pessoa"]` (o mesmo do `dados/programacao.py`).
  - `horas(rows: list[dict]) -> dict` — `{"programadas", "abertas", "pausadas", "finalizadas"}` em horas (float, 1 casa) e `{"n_programadas", "n_abertas", "n_pausadas", "n_finalizadas", "n_nao_iniciadas", "n_em_progresso"}`; abertas = "Não iniciada" + "Em progresso".
  - `pausadas(rows: list[dict], usinas: list[dict], hoje: date) -> list[dict]` — uma por OS: `{"os", "usina_id", "usina", "tarefa", "tecnico", "motivo", "dias", "origem"}`; as do Quadro em "Pausada" (motivo "pausada no Fracttal") e as `manutencao.todas_paradas` (o motivo e o "por <quem>" de lá); a OS nas duas fica uma vez, com o motivo da parada. A mais antiga em cima.
  - `rondas_pela_falta(usinas: list[dict]) -> list[dict]` — `{"usina_id","usina","situacao","dias","ultima","tecnico"}`; ordem: `situacao == "nunca"` primeiro, depois `dias` do maior para o menor, depois "sem_dado".
  - `backlog(itens: list[dict], uids: set[int], usina_do_fracttal: Callable[[str], int | None]) -> list[dict]` — os itens do Radar de Backlog (`pcm/acompanhamento/dados.backlog`) das usinas `uids`, o mais velho em cima.
  - `pendencias(usinas: list[dict], em_verificacao: list[dict]) -> list[dict]` — `{"os","usina_id","usina","situacao" ("Atrasada"|"Em verificação"),"dias","texto"}`; as atrasadas de `manutencao.todas_atrasadas` e as OS em verificação (o formato de `campo/verificacao.oss`) das usinas da lista.
  - `equipes(rows: list[dict], usinas: list[dict]) -> list[str]` — os `cluster` não vazios das linhas ∪ as `equipe` das usinas (fora `visao.SEM_EQUIPE`), em ordem sem acento.

- [ ] **Step 1: Write the failing tests** (valores exatos):
  - `test_o_recorte_e_pela_usina_e_nao_pela_equipe`: linhas `{"usina":"Thopen - Altair - SP","codigo":"A1","cluster":""}` (uid 1) e `{"usina":"Thopen - Outra - SP","codigo":"B1","cluster":"SP Norte 01"}` (uid 2); `uids={1}` → fica só a 1ª, com `_uid == 1`; a de cluster vazio NÃO some.
  - `test_a_linha_sem_usina_do_cadastro_fica_fora_e_e_contada`: `usina_de` devolve None para uma linha → `rows` sem ela e o 2º valor do retorno == 1.
  - `test_as_horas_por_estado`: duas "Finalizada" de 2,0 e 3,5; uma "Pausada" de 4,0; uma "Não iniciada" de 1,5 e uma "Em progresso" de 2,0 → `programadas 13.0, abertas 3.5, pausadas 4.0, finalizadas 5.5, n_abertas 2`.
  - `test_pausadas_juntam_quadro_e_paradas_uma_vez_por_os`: OS "19533" no Quadro "Pausada" e em `todas_paradas` com motivo "aguardando peça", `desde` = hoje-2 → uma linha só, `motivo == "aguardando peça"`, `dias == 2`.
  - `test_rondas_pela_falta`: usinas com ronda `nunca`, `dias` 11, `dias` 2, sem dado → ordem `["nunca", 11, 2, "sem_dado"]`.
  - `test_backlog_so_das_usinas_dele`: dois itens, `usina_do_fracttal` liga um a uid 1 e outro a 9 → fica o de uid 1.
  - `test_pendencias_atrasadas_e_em_verificacao`.
  - `test_equipes_juntam_quadro_e_cadastro_sem_repetir`.
- [ ] **Step 2: Run** `python -m pytest -q tests/test_campo_minha_equipe_contas_30_11.py` — Expected: FAIL (módulo não existe).
- [ ] **Step 3: Implement** o módulo (só funções puras; o `hoje` vem de fora).
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(campo): as contas da Minha equipe (o recorte da semana pelas usinas do responsavel, as horas, as pausadas, as rondas pela falta, o backlog e as pendencias)`

### Task 5: Onde a equipe está agora (a coluna e a rota que a atualiza)

**Files:**
- Modify: `nexus/torres/campo/equipe_tela.py` (função nova `posicoes_do_responsavel`)
- Create: `nexus/torres/campo/templates/campo/_minha_equipe_onde.html`
- Modify: `nexus/torres/campo/__init__.py` (rota `responsaveis_equipe_onde`)
- Test: `tests/test_campo_minha_equipe_onde_30_11.py`

**Interfaces:**
- Consumes: `_quem_ve()`, `_servico_da_tela()`, `_equipe(srv, agora)`, `_supervisores_por_equipe(b)`, `_linhas(...)`, `_grupos`, `_resumo`, `_registrar_acesso`, `_percurso_do_dia`, `SEM_REGISTRO`, `MR.coordenadas()` (todos de `equipe_tela.py`).
- Produces: `posicoes_do_responsavel(responsavel_pid: int | None) -> dict` → `{"pode": bool, "aviso": str, "linhas": list, "resumo": list, "hora": "HH:MM"}`; as linhas são as do `_linhas` só dos técnicos das equipes em que `responsavel_pid` é Responsável O&M (`_supervisores_por_equipe`), cada uma com `q_ponto` (o link do percurso, como no Mapa) e `usina_id` (o `s["usina_perto"][0]` quando a situação é `na_usina`, senão None). Grava `abriu_mapa` antes; sem registro: `{"pode": False, "aviso": SEM_REGISTRO, "linhas": []}`.
- Produces: `GET /t/campo/responsaveis/equipe/onde?responsavel=<nome>` → o pedaço `_minha_equipe_onde.html` (`Cache-Control: no-store`); `responsavel` que não existe → 404.

- [ ] **Step 1: Write the failing tests** (o serviço do Mapa dublado como nos `tests/test_equipe_*.py`):
  - `test_so_os_tecnicos_das_equipes_do_responsavel` (dois técnicos, um de cada equipe; só o da equipe dele aparece).
  - `test_grava_o_registro_antes_de_mostrar` (o registro tem `abriu_mapa` depois da chamada).
  - `test_sem_registro_nenhuma_posicao` (o `acrescentar` levanta `OSError` → `linhas == []` e o aviso é `SEM_REGISTRO`).
  - `test_o_cliente_nao_ve` (`via="cliente"` → `pode False`, nenhuma linha).
  - `test_na_usina_leva_o_id_da_usina` (situação `na_usina` com `usina_perto=(7, 300)` → `usina_id == 7`; `deslocamento` → None).
  - `test_a_rota_devolve_o_pedaco_e_nao_guarda_copia`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** a função (o filtro é o `_no_filtro` com `{"supervisor": pid, "equipe": None, "sup_de": ...}`), o pedaço (uma `li.me-tec` por técnico: ponto na cor do `s["tom"]`, nome, equipe, o rótulo da situação, o lugar, a hora, `data-tec-id`, `data-usina-id`, e o link "percurso" pelo `url_for('torre_campo.equipe', **l["q_ponto"])`) e a rota.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(campo): onde a equipe do responsavel esta agora, com o registro da LGPD antes de qualquer posicao`

### Task 6: A página Minha equipe

**Files:**
- Modify: `nexus/pcm/telas.py` (`_ctx_quadro(cfg, args, erro=None, recorte=None)`: `recorte(sem) -> sem` aplicado logo depois do `_tipo_do_fracttal`; sem ele, nada muda)
- Modify: `nexus/torres/campo/__init__.py` (rota `responsaveis_equipe`)
- Create: `nexus/torres/campo/templates/campo/minha_equipe.html`, `nexus/static/minha-equipe.js`
- Modify: `nexus/static/campo.css` (as classes `me-*` da maquete `docs/mockups/minha-equipe/minha-equipe.html`, sem os nomes de exemplo)
- Test: `tests/test_campo_minha_equipe_30_11.py`

**Interfaces:**
- Consumes: Tasks 1, 3, 4 e 5; `campo_resp.visao_responsaveis()`; `pcm.fonte.ler_gestao(cfg).dados["tarefas"]` com `pcm.acompanhamento.dados.abertas/backlog`; `_verificacao_das(...)` (`torres/campo/__init__.py:711`); `visao._Base().lig`.
- Produces: `GET /t/campo/responsaveis/equipe?responsavel=<nome>[&equipe=<nome>][&q=][&semana=][&feito=&n=]`. Sem `responsavel`, o do login (`_responsavel_do_login`); "Todos", vazio ou nome que não é responsável → `redirect` ao Painel com `?aviso=minha_equipe` (o Painel diz "Escolha um responsável para abrir a Minha equipe"). O contexto do template tem o do Quadro (`q`, `dados`, `destino`, `pode`, `sem`, `rodada`, `filtros`, `ok`) mais `responsavel`, `equipes` (Task 4), `horas`, `pausadas`, `rondas`, `backlog`, `nao_couberam` (as pendentes do recorte), `pendencias`, `sem_usina` (o nº da Task 4), `onde` (Task 5), `mostrar_equipe=True`, `volta_equipe=responsavel`.
- O JS `minha-equipe.js`: o campo de equipe com `data-lista="me-equipes"` (`["Todas as equipes", ...equipes]`) aplica na hora (troca o `?equipe=` e recarrega; "Todas as equipes" tira o parâmetro); o clique numa `li.me-tec` marca os `.q-cartao` com `data-usina-id` igual ao `data-usina-id` dela, ou, sem usina, os de `data-tec-id` igual (classe `q-cartao--marca`, e `me-tec--ativo` na linha); clicar de novo desmarca; a cada 120 s, `fetch` do `/onde` troca a lista (mantendo a marca).

- [ ] **Step 1: Write the failing tests**:
  - `test_a_minha_equipe_do_responsavel` (fixture da Visão dos testes do Painel + o Quadro dublado com uma semana de linhas de duas usinas, uma dele e uma de outro): 200; só o cartão da usina dele; `q-c-eq`; os títulos "OS pausadas", "Últimas rondas", "Backlog", "Pendências", "Onde a equipe está agora"; `data-lista="me-equipes"`; o `#q-dados`, o `#q-det` e o `pcm-quadro.js`; `name="volta_equipe" value="<nome>"` quando `pode`.
  - `test_todos_ou_sem_responsavel_volta_ao_painel` (`?responsavel=*` e `?responsavel=Fulano` → 302 para `/t/campo/responsaveis?` com `aviso=minha_equipe`).
  - `test_o_filtro_de_equipe` (`?equipe=SP Norte 02` → só os cartões dessa equipe; as horas mudam junto).
  - `test_as_horas_no_alto` (os valores da Task 4 aparecem formatados com vírgula: "13,0 h").
  - `test_a_semana_sem_usina_do_cadastro_avisa` (a linha não ligada → "1 tarefa da semana sem usina do cadastro").
  - `test_o_portao_e_o_da_visao_do_responsavel` (quem não abre `campo/responsaveis` leva 403 na rota nova).
  - `test_o_quadro_do_pcm_nao_mudou` (`_ctx_quadro` sem `recorte` devolve os mesmos `q["total"]` e `q["horas"]` de antes para o fixture do Quadro).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** a rota (lendo cada fonte no `try` dela: a que falha vira um aviso no bloco, como `_ler_fonte`), o template (a grade da maquete: kanban + blocos à esquerda, coluna à direita, o cabeçalho com as horas em `pn-kpi`, o "Abrir no Quadro da semana" com `equipe=` de cada equipe e o "Pedir a um setor" pelo `_demanda_nova.html`/`demandas.js` — o "Pedir" de cada linha preenche `usinas[]` e `os`), o JS e o CSS.
- [ ] **Step 4: Run** `python -m pytest -q tests/test_campo_minha_equipe_30_11.py tests/ -k "quadro or responsav"` — Expected: PASS.
- [ ] **Step 5: Medir** a 1ª abertura fria e a quente com o método do `DESEMPENHO.md` (num processo novo, o `.env` do Nexus, o Fracttal recusado). Alvo: quente abaixo de 1 s. Anotar os números no `DESEMPENHO.md`.
- [ ] **Step 6: Commit** `feat(campo): Minha equipe - o kanban da semana so com as usinas do responsavel, as pausadas, as rondas, o backlog, as pendencias e onde a equipe esta agora`

### Task 7: O Painel sem a barra, com os botões

**Files:**
- Modify: `nexus/torres/campo/templates/campo/responsaveis.html:108-142`, `nexus/torres/campo/__init__.py` (`responsaveis`: o `aviso=minha_equipe`), `nexus/static/campo.css` (`.cn-filtros .pn-acoes{margin-left:auto;display:flex;gap:8px}` no lugar do `margin-left:auto` do `.pn-exportar`)
- Modify (as asserções da barra): `tests/test_campo_painel_responsavel.py`, `tests/test_campo_responsaveis.py`, `tests/test_campo_visao.py`, `tests/test_campo_central_responsavel.py`, `tests/test_campo_central_supervisor.py`
- Test: `tests/test_campo_painel_botoes_30_11.py`

**Interfaces:**
- Consumes: a rota `torre_campo.responsaveis_equipe` (Task 6).
- Produces: nenhum `cn-seg` na página. Dentro de `<div class="pn-acoes">`, na ordem: no `painel`, "Visão em tabela" (`url(modo='geral', ...)`), "Minha equipe" (ou "Equipe" quando `responsavel != responsavel_logado`; só com um responsável), "Baixar dossiê", "Exportar relatório"; no `geral`, "Painel" e "Minha equipe" (com um responsável); no `cartoes` (Todos), "Painel" e "Visão em tabela". O modo de quem é responsável logado não muda (a regra de 12/10/2026).

- [ ] **Step 1: Write the failing tests** — `test_sem_a_barra` (`cn-seg` fora nos três modos); `test_os_botoes_de_cada_tela` (a ordem dos rótulos dentro de `pn-acoes` em cada modo, exatamente as listas acima); `test_minha_equipe_ou_equipe` (o responsável logado vê "Minha equipe"; o administrador no Painel de outro, "Equipe"); `test_o_aviso_da_minha_equipe_sem_responsavel`.
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** e ajustar as asserções antigas da barra nos 5 arquivos de teste (trocar a procura do `cn-seg` pela dos botões; nenhuma outra asserção muda).
- [ ] **Step 4: Run** `python -m pytest -q tests/ -k "responsav or central or visao"` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(campo): o Painel sem a barra Por responsavel/Painel/Visao geral - os botoes Visao em tabela e Minha equipe a esquerda do Exportar (Levi, 30/11/2026)`

### Task 8: O responsável cai no Painel na 1ª abertura do Nexus

**Files:**
- Modify: `nexus/templates/base.html` (o bloco `{% block primeira_abertura %}{% endblock %}` ANTES do script que marca a aba), `nexus/templates/inicio.html`, `nexus/casca/__init__.py` (`inicio`: o `painel_url`)
- Test: `tests/test_inicio_painel_do_responsavel_30_11.py`

**Interfaces:**
- Consumes: `_responsavel_logado_pelo_cadastro()` (`torres/campo/__init__.py:1795`), `setor_telas.pode("/t/campo/responsaveis", setor_telas.liberadas_do_menu())`.
- Produces: toda página marca `sessionStorage.setItem("nexus.aberto", "1")` (script do `base.html`, num `try`); o Início, só com `painel_url`, tem ANTES dessa marca: `if (!sessionStorage.getItem("nexus.aberto")) { sessionStorage.setItem("nexus.aberto", "1"); location.replace(<painel_url>); }`. `painel_url = na_raiz("/t/campo/responsaveis")` quando a pessoa (com `usuario`, sem `via == "cliente"`) é responsável e abre a tela; senão `""`.

- [ ] **Step 1: Write the failing tests** — `test_o_inicio_do_responsavel_leva_ao_painel` (sessão com `usuario` do responsável do fixture: o HTML do Início tem `location.replace("/t/campo/responsaveis")` e ele vem ANTES de `sessionStorage.setItem("nexus.aberto"` do `base.html`); `test_o_inicio_de_quem_nao_e_responsavel_nao_redireciona`; `test_o_administrador_pela_senha_nao_redireciona`; `test_o_cliente_nao_redireciona`; `test_toda_pagina_marca_a_aba` (uma página qualquer, `/t/campo/responsaveis`, tem a marca e não tem o `location.replace`).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement**.
- [ ] **Step 4: Run** — Expected: PASS; `python -m pytest -q tests/ -k "inicio or base"` verde.
- [ ] **Step 5: Commit** `feat(casca): o responsavel cai no Painel dele na 1a abertura do Nexus (so a 1a pagina da aba; atualizar nao redireciona)`

### Task 9: Documentar, conferir no ar e subir

**Files:**
- Modify: `nexus/torres/campo/CLAUDE.md` (a seção da Visão do responsável: os botões, a Minha equipe, a 1ª abertura), `nexus/pcm/CLAUDE.md` (o arrastar e os pedaços do Quadro, o `recorte`, a volta da fila), `DESEMPENHO.md` (a medida da Task 6)

- [ ] **Step 1:** Escrever nos `.md` o que o código não diz (para que serve, de onde vem cada número, a regra e o pedido que a criou, como provar), corrigindo o que mudou (a barra saiu).
- [ ] **Step 2:** Suíte inteira: `python -m pytest -q -p no:cacheprovider` — Expected: verde, fora a falha conhecida de outra sessão (`test_comando_ordem_usinas_16_11`).
- [ ] **Step 3:** Commit dos `.md`; `git fetch` + `git rebase origin/main` + `git push origin HEAD:main`; esperar o `/saude` com o commit; conferir no ar só com GET (login pela variável, sem exibir): a Minha equipe de um responsável (200, cartões, a coluna com o registro), o Painel sem a barra, o Início com o `location.replace` para um responsável.
