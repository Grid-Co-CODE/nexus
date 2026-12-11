# De-para do Fracttal para a Verificação de OS (11/12/2026)

A Verificação de OS (a nota A/B/C, as sugestões de preenchimento, as pendências e as mensagens) foi escrita sobre o
**conector MCP** do Fracttal, que devolve CSV com nomes próprios. O Nexus lê o **REST** (`nexus/campo/fracttal.py`, só
GET, com a credencial do OS Creator), que devolve JSON com OUTROS nomes. Esta página é o de-para medido, campo a campo,
contra o contrato da lógica original. Nada aqui foi chutado: o que não vem no REST está escrito como "não vem".

**Como foi medido.** Em 11/12/2026, 09:30 (horário de campo, por isso só 7 GET no total), pelo `fracttal.ler` do próprio
Nexus: 5 tarefas da fila em revisão (`work_orders?id_status_work_order=2&limit=5`), as subtarefas de duas OS
(`work_orders_subtasks/?folio=`), 5 recursos (`wo_resources?limit=5`, depois `wo_resources?folio=`) e 5 anexos
(`work_orders_attachments?folio=`). Os nomes de pessoa e o endereço foram mascarados antes de qualquer gravação; o cru
não foi guardado. A fila inteira tinha **5.530 tarefas** em revisão na empresa nessa hora.

## Tarefas da OS (1 linha = 1 tarefa)

Fonte: a fila que a Aprovação de OS já relê em segundo plano (`aprovacao.py`, `work_orders?id_status_work_order=2`,
100 por página, 2 de uma vez). A Verificação **não pede a fila de novo**: lê a que está na memória.

| Contrato (MCP) | REST | Observação |
|---|---|---|
| `id` | `id_work_orders_tasks` | o id da tarefa |
| `id_work_order` | `id_work_order` | |
| `wo_folio` | `wo_folio` | texto ("22003") |
| `items_log_groups_1_description` | `groups_1_description` | a usina no formato "cliente - usina - UF"; liga ao cadastro pelo de-para "Fracttal · Classificação 1" (`visao.usinas_do_fracttal`) |
| `items_log_groups_2_description` | `groups_2_description` | o cluster ("UF Região 01"), o mesmo formato do `USINAS.cluster` da página original |
| `personnel_description` | `personnel_description` | **pessoal**: só na tela, nunca no banco nem no log; o nome vem com espaço sobrando |
| `requested_by` / `created_by` | `requested_by` / `created_by` | **pessoal**, idem; `code_create_by` é o código da pessoa (vazio em 2 de 5) |
| `creation_date` | `creation_date` | UTC com fuso (`+00:00`); a tela mostra em Brasília |
| `note` | `note` | a observação da OS; vazia nas 5 tarefas lidas (todas rondas) |
| `tasks_description` | **não vem** | o REST só tem `description`, o título da OS, igual em todas as tarefas dela (medido pela Aprovação em 29/10/2026 em 2.229 OS). Vale `description` para toda tarefa; a tarefa se distingue pelo `code` e pelo ativo |
| `task_note` | `task_note` | a instrução planejada; na ronda traz o resumo "Ronda AAAA-MM-DD — ... — qualidade N% — item: valor; ..." que o `parseRonda` lê |
| `items_log_description` / `items_description` | `items_log_description` | o ativo **com o endereço** da usina no fim: só na memória; o `ativoNome` da lógica corta o endereço antes de mostrar |
| `code` | `code` | o código do ativo ("CLI-USN100") |
| `items_log_parent_description` | `parent_description` | o caminho ("// cliente/ usina/ Cabine 1/ ...") |
| `tasks_types_main_description` | `tasks_log_task_type_main` | "Inspeção", "Corretiva", "Preventiva"...: é o que a lógica chama de tipo da OS |
| `tasks_types_description` | `tasks_log_types_description` | "Não Programada"... |
| `tasks_types_2_description` | `tasks_log_types_2_description` | "Zeladoria"... |
| `priorities_description` | `priorities_description` | **em inglês** ("MEDIUM"); a tela traduz |
| `done` | `done` | booleano de verdade (o MCP mandava "True" em texto; o `truthy` aceita os dois) |
| `initial_date` / `final_date` | `initial_date` / `final_date` | UTC |
| `date_maintenance` | `date_maintenance` | |
| `duration` | `duration` | segundos (o previsto) |
| `real_duration` | `real_duration` | segundos (o tempo no App, do início ao fim) |
| `failure_asset` | **não vem** | a lógica marca falha por `failure_asset` OU tipo corretiva/religamento. Sem o campo, vale o tipo e, além dele, a tarefa com algum de `id_failure_type`, `id_failure_cause`, `id_failure_detection_method` preenchido (quem preencheu um disse que houve falha; os que faltam são cobrados) |
| `types_description` | `types_description` | tipo de falha |
| `causes_description` | `causes_description` | causa |
| `detection_method_description` | `detection_method_description` | método de detecção |
| `severiry_description` | `severiry_description` | (sic, com o erro de grafia do Fracttal, nos dois) |
| `total_attachments_task` | **não vem** | conta dos anexos da tarefa (`id_work_order_task`) em `work_orders_attachments?folio=` |
| `total_attachments` | **não vem** | o `total` de `work_orders_attachments?folio=` (todos os anexos da OS, a APR incluída, como no MCP) |
| `form_items_total` / `form_items_done` | **não vem** | contados das subtarefas (total; respondidas = `value` preenchido). A lógica só usa quando a OS não tem subtarefa lida |
| `calendar_stop_assets_sec` | `real_stop_assets_sec` (sem ele, `stop_assets_sec`) | segundos de parada; vazios nas 5 lidas |
| `trigger_description` | `trigger_description` | "NO_SCHEDULE_TASK"... |

Vêm no REST e a lógica original não usava: `labels` (as etiquetas da OS: a Aprovação tira PERFORMANCE, CHAMADOS e
ENGENHARIA), `review_date` (quando a OS entrou em revisão), `task_status`, `id_personnel`, `id_item`.

## Subtarefas (1 linha = 1 resposta do formulário da tarefa)

`work_orders_subtasks/?folio=<folio>`, 100 por página. A mesma leitura que o pré-filtro da Aprovação já faz por trás
(`prefiltro_fundo._ler_meta`).

| Contrato (MCP) | REST | Observação |
|---|---|---|
| `id_work_order_task` | `id_work_order_task` | |
| `order_number` | `order_number` | |
| `description` | `description` | a pergunta |
| `value` | `value` | a resposta, sempre texto |
| `id_task_form_item_type` | `id_task_form_item_type` | 1 texto, 2 sim/não, 4 aprovado/alerta/falha, 6 localização, 9 foto validada |
| `is_required` | `is_required` | booleano |
| `done` | **não vem** | a nota não usa |
| `attachments_required` | **não vem** | também medido em 15/10/2026 na OS 13061 (`nota_fracttal.py`). Sem ele, o "sem foto obrigatória" do checklist não dispara |
| `num_attachments` | **não vem** | contado dos anexos cuja descrição começa pelo nome do campo (o App põe os 80 primeiros caracteres; casam os 60 primeiros, a regra de `prefiltro.fotos_faltando`) |
| `unit_description` / `units_code` | `unit_description` / `units_code` | |
| `task_form_item_group_description` | `group` | vazio nas lidas |

## Recursos (1 linha = 1 recurso lançado numa tarefa)

`wo_resources?folio=<folio>` filtra pela OS (medido: sem filtro, 44 linhas de várias OS; com `folio=`, só as da OS).

| Contrato (MCP) | REST | Observação |
|---|---|---|
| `id_work_orders_tasks` | `id_work_orders_tasks` | |
| `description` | `description` | o item ("Inversor ... { código }") |
| `type_description` | `type_description` | **em inglês** ("INVENTORY"); a tela traduz |
| `qty` | `qty` | inteiro |

## Anexos (fora do contrato original; o REST precisa deles para a nota de fotos)

`work_orders_attachments?folio=<folio>`, 100 por página: `description` (o nome; nas fotos do App, "campo · GPS lat,lon
· hora"), `value` (o arquivo no S3), `type`, `id_work_order_task`, `wo_folio`. Não traz data (medido em 28/10/2026).

## Quantos pedidos

- A fila: **0 pedido novo** (a da Aprovação de OS).
- Cada OS: subtarefas e anexos (2 GET, os mesmos do pré-filtro) e recursos (1 GET), lidos uma vez e guardados.
- Tudo pelo `fracttal.ler`: só GET, no máximo 4 por segundo e 4 ao mesmo tempo, o porteiro da cota da empresa, e em
  segundo plano 5 s e 10 s de espera depois de um 406/429.
