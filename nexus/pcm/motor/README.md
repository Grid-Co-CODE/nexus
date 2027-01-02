# Motor da programação semanal (cópia)

Estes quatro arquivos são uma cópia **idêntica** do motor do PCM, tirada do repositório
`fillipefigueiro-source/gridco-pcm-data` no commit `4b0d9ee` (13/11/2026, a corretiva respeita os 70% do dia e o que
não couber vira pendência; antes, `cb8239c` (23/10/2026, o preenchimento respeita o dia fixo da usina,
sobre o `8d84669`, a MPM da última semana do mês pelos dias livres; antes, `bfbc76c` (19/10/2026, a subtarefa `nome @ CÓDIGO`), `0560d5d`
(16/10/2026, a carga de 70% já na W43), `6215ceb` e
`fdad64e` de 16/10,
`bd4f673` e `fd39672` de 15/10, `3ce6205` de 09/10 e `8ee58d9` de 30/09):

| Arquivo | O que faz |
|---|---|
| `programacao_v7.py` | o gerador (motor v9): escolhe, ordena e distribui as tarefas da semana |
| `fonte_bd_api.py` | lê as ordens e tarefas do Fracttal |
| `gerar_bd_via_api.py` | lê as ordens e tarefas do Fracttal |
| `fora_da_programacao.py` | lê o `Fora_da_programacao.json` do Nexus (16/10/2026): o que fica fora da programação |

O `gerar_bd_via_api.py` é o do `31aa38f` (09/11/2026: o 406/429 do Fracttal é limite da empresa, não endereço
errado, e não troca de base), trazido em 24/11/2026 pela conferência das cópias (`nexus/pcm/copias_pcm.py`),
que o achou atrás do PCM. Conferido pelo hash (SHA-256 da cópia com CRLF):

| Arquivo | Hash |
|---|---|
| `programacao_v7.py` | `ca926713c059…` (01/01/2027: o turno fixado pelo PCM; **ainda não levado ao repositório do PCM**, que está no `81cc21e0ab00…` de 21/12/2026) |
| `fonte_bd_api.py` | `b81d2c394d67…` |
| `gerar_bd_via_api.py` | `9ba396a7874d…` (do `31aa38f`, 09/11/2026) |
| `fora_da_programacao.py` | `91f9a81140c0…` |

## O turno fixado pelo PCM (01/01/2027)

`OS; dia; tarefas; turno` nas observações, que a visão Por cluster do Quadro passou a escrever a cada cartão arrastado:
- **tarde:** o relógio do dia pulava para as 13h e a manhã da equipe ficava vazia. Agora a tarefa fixada à tarde fica
  numa reserva do dia (`DayCtx.reservas`) e as outras preenchem a manhã em volta; a janela da MPA à noite e a cascata
  contam o fim de tudo (`fim_ocupado`);
- **noite** (fora da MPA): a tarefa era procurada no expediente depois das 18h, nunca cabia e ia para as pendências.
  Agora vai ao slot noturno, como a MPA, e a equipe só começa às 14h do dia seguinte;
- as fixadas de manhã entram antes das sem turno, que a ocupavam.

Sem turno fixado, a semana sai idêntica à do motor anterior (conferido na W49 inteira). Prova:
`tests/test_pcm_motor_turno_01_01.py`.

## Os dias sem programação (20/12/2026)

`@sem programação qui = motivo` nas observações da semana (o programador do PCM, para o 24/12 coletivo): o
`_carregar_pins` enche `DIAS_SEM_PROGRAMACAO` ({dia 0..4: motivo}) e o `_is_feriado_para_equipe` devolve True para o
dia, como um feriado nacional: nenhuma equipe programa nele, e o resto do motor já respeita o `is_holiday`. Entra no
`OBS_ENTENDIDAS`; dia que não se reconhece vai ao `OBS_PROBLEMAS`. Aceita "programacao" sem acento. A mesma mudança vai ao
repositório do PCM. Prova: `tests/test_pcm_dias_sem_programacao_20_12.py`.

**A folga de um responsável (21/12/2026):** a mesma linha com o nome depois do dia,
`@sem programação ter @Nome, @Outro = motivo` (sem nome, ou com `@todos`/`@all`, vale para todos, como acima). O
`_carregar_pins` enche `RESP_SEM_PROGRAMACAO` ({responsável normalizado: {dia: motivo}}) e o `_resp_de_folga(usina, dia)`
compara com o `_resolver_responsavel` da usina (a coluna Responsável da planilha). Quem o consulta: o
`_usina_pode_no_dia` (o dia da usina na `assign_days_to_usinas` e o passe de preenchimento), a MPA noturna (sem dia útil
fora da folga, pendência com o motivo) e a coleta de geração. O pin do PCM (OS com dia fixo) não é barrado. Depois de o
cadastro carregar, o `_conferir_responsaveis_da_folga` põe no `OBS_PROBLEMAS` o nome que não existe na coluna
Responsável. Prova: `tests/test_pcm_folga_responsavel_21_12.py`.

## Nenhuma tarefa forçada acima do dia (30/11/2026)

**Nenhuma tarefa forçada acima do dia** (30/11/2026, reunião do PCM; Levi: "se lotou um dia, passa pro próximo e vai passando pro próximo. E se não caber na semana, tem que explicar o motivo"): a coleta de geração no dia programado, a OS com dia fixo nas observações (modo A) e a MPM da última semana do mês não entram mais com `[EXCEDE HH]`. O dia cheio passa ao seguinte da semana (nunca antes do dia pedido) e, sem folga até sexta, a tarefa vai à `_Pendentes` com o motivo escrito ("Coleta de geração: do dia programado (ter) até sexta...", "Dia fixo pelo PCM (qua) sem folga...", "Sem folga (70% do dia) nos dias em que a usina pode ser atendida (qua)..."). A zeladoria saiu da grade no mesmo dia. Exceções que continuam: a janela da noite da MPA e a OS nova do robô no meio da semana (a cascata do mesmo dia, regra de 16/10). Prova: `tests/test_pcm_motor_sem_excede_30_11.py` e a W49 pela foto.

## A zeladoria fora da grade (30/11/2026)

Reunião do PCM: a zeladoria (o TIPO da tarefa no Fracttal, `is_zeladoria`: roçada, verificação, inspeção) ocupava ~200 h
da programação e distorcia os indicadores do time e da empresa: ia "paralela na segunda", empilhada desde as 07h30, e
daí as OS às 23h15, meia-noite e 2h da manhã (era também o que levava uma equipe a 24 h na grade); são longas (8 h, 2 h)
e ficavam abertas de 3 a 5 semanas, porque duram o serviço inteiro e a equipe não abre nem fecha direito. Agora não
entra na grade nem nas pendências; o resumo conta quantas ficaram fora ("Zeladoria (fora da grade)"), e no App de
Campo ela aparece em acompanhamento. A FAMA segue a mesma regra (a roçada e a limpeza de módulos dela são Zeladoria,
`fama_motor.TIPO_NO_MOTOR`). No repositório do PCM (`dec1650`; a regra de nenhuma tarefa forçada no `7e7a50e`), o mesmo motor e o robô do meio da semana (`atualizacao_semanal`,
STEP A2), que não inclui zeladoria como OS nova. Prova: `tests/test_pcm_motor_zeladoria_fora_30_11.py`.

## A coleta de geração no dia da data programada e o `--semana` (24/11/2026)

Reunião do PCM: quem programa escolhe o dia da coleta de dados de geração pela presença do time na usina, em geral
no começo do mês, para coletar o mês anterior; o motor escolhia o dia sem olhar a data e adiantava a coleta (a W49
começa na segunda 30/11). Agora a tarefa com "coleta" e "geração" no texto (`eh_coleta_de_geracao`; fora a coleta
de óleo e a "coleta e análise de dados", que só em 8% cai no começo do mês) e com a Data Programada de segunda a
sexta da semana (`_dia_da_coleta`) cai nesse dia, nunca antes: dia cheio, forçada com [EXCEDE HH]; feriado, o próximo
dia útil da semana; sem ele, pendência (entra na próxima como atrasada, pelo carry-over). A atrasada e a de sábado não
prendem dia. O pin das observações da OS vence. Prova: a W41 real, pela foto de 02/10, com o motor de antes e o novo
(`gerar_semana_foto --semana 2026-W41 --foto ... --contra`): as 48 coletas da semana no dia programado, nenhuma antes,
21 forçadas (todas com data na segunda), 26 outras tarefas empurradas para depois pela coleta e 8 a menos nas
pendências; e `tests/test_pcm_motor_coleta.py`.

No mesmo commit, o `--semana`: o laço lia o próprio "--semana" como valor, a leitura falhava e o motor gerava SEMPRE
a semana da próxima segunda, qualquer que fosse a pedida (a W41 pela foto saía a de 30/11). Agora vale o argumento
seguinte. Na geração de todo dia (a próxima semana) nada muda.

## Por que uma cópia, e não um motor novo

O Nexus precisa gerar a **mesma** semana que o PCM gera, para a comparação linha a linha provar que pode
substituir. Reescrever o motor tornaria a comparação inútil.

**Não edite estes arquivos.** Mudança de regra entra no repositório do PCM e é copiada de novo. Enquanto os dois
sistemas rodarem juntos, as duas cópias precisam ser iguais.

## O que mudou em 13/11/2026 (`4b0d9ee`): a corretiva respeita os 70% do dia

Levi: "até 70% das horas semanais [...] essas 44 horas têm que ser divididas de segunda a sexta. E aí o resto é
resolvido"; "regra que tem em um tem que ter em outro" (no dia em que as OS da FAMA entraram no programador). A
corretiva sem folga no dia da usina era forçada ([EXCEDE HH]) no primeiro dia dela, no passe 1 do `schedule_team`. Na
W47 simulada com a foto do Fracttal de 11/11 e as OS da FAMA, uma equipe ficou com 28,5 h na segunda e a sexta vazia, e
o Fracttal sozinho já tinha 48 linhas forçadas. Agora a corretiva entra primeiro, até a capacidade do dia; sem folga,
tenta os outros dias da usina e os dias livres (passe 4) e, sem folga em nenhum, vira pendência ("Não couberam na
semana"). A MPM do fim do mês (passe 5) e a OS que a observação manda pôr no dia seguem forçadas como eram. Junto, o
`alloc_diurno` devolvia "completa" a tarefa cortada pela capacidade do dia: ela saía da lista e o resto sumia (nem na
agenda, nem nas pendências), com a linha dizendo a duração inteira; agora só é completa a que coube inteira. Na mesma
W47: 0 linhas [EXCEDE HH] (eram 48 do Fracttal e 106 da FAMA), nenhuma equipe da FAMA acima de 6,15 h no dia, as OS da
FAMA de segunda a quinta (a sexta é feriado) e o que não coube nas pendências. Prova:
`tests/test_pcm_motor_fim_do_mes.py::test_a_corretiva_respeita_os_70_por_cento_do_dia` (nada some: agenda mais pendências
é a semana pedida).

## O que mudou em 23/10/2026 (`8d84669` e `cb8239c`): a MPM da última semana do mês pelos dias livres

Levi: "o programador da w44 jogou a maioria das tarefas para segunda-feira sem distribuir corretamente, corrija". A
semana com o dia 30 ou 31 (`ULTIMA_SEMANA_MES`) dá à MPM prioridade de corretiva, e o `schedule_team` a FORÇAVA no dia
da usina já no passe 1. A usina ganha os dias pela soma das horas (`distribute_days`), e a OS de MPM com 29 subtarefas
de 10 min soma 5 h (um dia) mas ocupa 12 h na agenda, porque cada tarefa leva os 15 min de troca (`GAP_BETWEEN_OS`).
Resultado na W44 publicada: 193 MPM com [EXCEDE HH], a segunda até as 23 h e a sexta quase vazia (393 tarefas na
segunda, 79 na sexta).

- **Passe 1:** a MPM do fim do mês (`_mpm_fim_do_mes`) entra antes das preventivas, como antes, mas sem forçar. A
  corretiva segue forçada.
- **Sobra:** vai para os dias livres pelo passe de preenchimento, como em qualquer semana.
- **Passe 5:** só a MPM que não coube em dia nenhum entra forçada ([EXCEDE HH]), no dia da própria usina que termina
  mais cedo. Continua sem virar pendência, e usina sem dia na semana segue para pendência, como antes.
- **O preenchimento respeita o dia fixo** (`cb8239c`): o passe de preenchimento escolhia a usina só pela carga e a punha
  em qualquer dia livre, contra o "@usina X = dias" das observações e o feriado municipal. Já acontecia antes (98 linhas
  fora do dia fixo na W44), mas com a sobra da MPM passando por ele subiu para 137 (a Santa Bárbara 1, fixada na quarta,
  ganhou 14 tarefas na sexta). Agora ele só escolhe usina que pode receber o dia (`_usina_pode_no_dia`, a mesma conta da
  atribuição dos dias): nenhuma tarefa de dia fora do dia fixo; o que sobra fora dele é MPA da noite e zeladoria, que
  têm regra própria.

Com a foto do Fracttal de 23/10 (`gerar_semana_foto --semana 2026-W44`):

| | Seg | Ter | Qua | Qui | Sex | MPM [EXCEDE HH] |
|---|---|---|---|---|---|---|
| Antes | 438 | 356 | 223 | 159 | 107 | 312 |
| `8d84669` | 337 | 320 | 250 | 189 | 176 | 162 |
| `cb8239c` | 327 | 316 | 255 | 176 | 178 | 179 |

As 179 que sobram são usinas com um dia só (equipe de 5 usinas: um dia para cada, a regra de uma usina por dia),
muitas em dia encurtado pela MPA à noite (acaba às 15:30), e com mais MPM do mês do que cabe nesse dia. Medido também
deixar essa sobra ir para a folga dos outros dias da equipe, quebrando a regra de uma usina por dia: baixava só para
144 (de 162), e não entrou. Das 179, as de dia fixo nas observações (Santa Bárbara 1, Caxambu 1) estouram no dia que o
PCM escolheu. Prova: `tests/test_pcm_motor_fim_do_mes.py`, que tira o `schedule_team` do arquivo pelo `ast`.

## O que mudou em 19/10/2026 (`bfbc76c`): a subtarefa, `nome @ CÓDIGO`

O programador do PCM tirou da semana UM inversor da OS 16739 e saíam os 15: o `sem:`, o campo de tarefas e o "só:"
casavam só pelo nome. A palavra pode ser `nome @ CÓDIGO do ativo` e casa só a tarefa com aquele código (exato, sem
caixa) cujo nome contém o nome; sem `@`, como sempre. No motor, `_casa_tarefa` (usada por `_tarefa_excluida`,
`_tarefa_matches_pin` e o "só:" do modo A); no robô (`atualizacao_semanal.py`, fora desta cópia), a mesma função no
STEP A2 (a tarefa tirada não volta como OS nova) e no A3 (exclusões, pins e pendentes). O Quadro do Nexus grava a
subtarefa assim. O `test_subtarefa_o_motor_e_o_nexus_casam_igual` prende o motor e o `geracao.casa_tarefa` do Nexus.
Prova do robô na planilha real da W43 (OS 15968, 12 QGBTs): só o QGBT1 saiu e só o QGBT2 foi para a quarta; as linhas
só por nome deram a planilha idêntica, célula a célula, à do robô de antes.

## O que mudou em 16/10/2026 (`6215ceb` e `0560d5d`): carga máxima do dia a 70%

Levi, 16/10/2026: "carga máxima no programador de sexta de 70% HH por dia". `CARGA_MAX_DIA = 0.70` no
`programacao_v7.py`: o dia útil (`USEFUL_DAY_MIN`) e o dia com MPA (`MPA_DAY_USEFUL_MIN`) passam de 80% para 70% das
8,8 h líquidas (422 → 369 min, 7 → 6,15 h por equipe e dia), já na W43, que o PCM regera pelo Nexus em 16/10 à noite
(o `0560d5d` só corrige o comentário, que dizia W44); a janela da noite segue em 80%. A
conferência do Nexus (`comparar.py`) usa a mesma conta, presa por teste. No mesmo commit, só no robô do PCM (que o
Nexus não copia): a tarefa de sexta não muda mais de dia (rolagem desligada, cascata da OS nova só no mesmo dia).

## O que mudou em 16/10/2026 (`fdad64e`): fora da programação pelo Nexus

Levi, 16/10/2026: os motivos das tarefas (o que "tira da programação": Aguardando Material, Aguardando Cliente...) e
"Quando a OS estiver atrelada como responsável para alguém do time de backoffice, desconsiderar para a programação da
semana". O Nexus grava o `Fora_da_programacao.json` (`nexus/pcm/motivos.py`) na pasta da rodada e na raiz do repositório
do PCM; o `fora_da_programacao.py` lê com a mesma regra do Nexus (OS, código do ativo e nome; a marca do ativo vence a da
OS; o backoffice pelo nome sem acento e sem caixa: o teste de contrato do Nexus roda este arquivo).

- **No motor** (`programacao_v7.py`, junto das OS "não" das observações): a tarefa com motivo que tira e a OS do
  backoffice saem da lista antes de montar a semana, também as fixadas nas observações; o log diz quantas
  (`[FORA DA PROGRAMAÇÃO]`). Sem o arquivo, nada muda.
- **No robô** (`atualizacao_semanal.py`, fora desta cópia): o STEP A2 não inclui como OS nova; o STEP A3b apaga da
  semana em curso (agenda e `_Pendentes`) a tarefa com motivo que tira; a OS do backoffice já na semana fica. O
  `gerar_pcm_json.py` manda o `codigo` da pendente.
- **Prova** (W43, a mesma foto): sem marcas, agenda e pendentes idênticas às do motor `bd4f673` (1.629 e 736, coluna a
  coluna); com 3 marcas que tiram, 1 que não tira e os 11 nomes do backoffice, saíram as 3 tarefas e as 33 tarefas de 33
  OS do backoffice, e a que não tira ficou. No robô, na planilha real da W42: o A3b tirou exatamente as 4 linhas
  marcadas. Detalhe no `nexus/pcm/CLAUDE.md`, seção dos motivos.

## O que mudou em 15/10/2026 (`fd39672` e `bd4f673`)

Levi, 15/10/2026: "as tarefas estão vindo com horas previstas para a mesma quantidade de horas da OS. Por exemplo, a
OS 15596 de Elias Fausto, a OS toda tem 25 Horas, porém por tarefa está somando 25 horas por tarefa [...] O mesmo está
acontecendo com a OS 14331" e "gostaria que o tipo zeladoria só puxasse quando o tipo de tarefa fosse de fato
zeladoria, não só pelo nome".

- **Duração da TAREFA, não da OS** (`fonte_bd_api._duracao_da_tarefa`, aplicada no `df_semanal`, também no cache): a
  view `work_orders` do Fracttal devolve em `duration` a duração da OS repetida em cada tarefa (o defeito que o
  `enriquecer_com_duracoes_subtarefas` corrige pelo RPC, que pede o JWT e não roda no `df_semanal`). Nas OS de mais de
  uma tarefa, a duração passa a ser a da tarefa (`tasks_duration`, a coluna "Total de Horas"); sem ela, a da OS
  dividida pelas tarefas. OS de uma tarefa não muda (em 113 o Fracttal guarda na tarefa outro valor, para os dois
  lados). No retrato de 14/10: 15596 = 43 tarefas que somam 25 h (antes 1.075 h); 14331 = 4 × 1,5 h (antes 4 × 6 h);
  tarefas abertas 176.427 h → 13.189 h.
- **A hora da tarefa vale para todo tipo, também nas MPx** (`estimate_h`, `bd4f673`; Levi: "Tem que ser de acordo
  com nova regra"): as horas fixas por sigla da calibração de 31/07 (MPM 1,1 h, MPA 4 h...) só valem para a tarefa
  sem duração no Fracttal (`_estimate_h_sem_fracttal`), e saiu o piso de 1 h das preventivas; o teto de 8 h continua.
  Antes, a 15596 saía com 43 × 4 h = 172 h; agora 25 h, a da OS. No Fracttal a MPM típica tem 10 min (a calibração
  dizia 1,1 h pela execução real): se o campo levar mais que o plano, o conserto é no plano do Fracttal.
- **Zeladoria pelo TIPO** (`programacao_v7.is_zeladoria`, que agora recebe o "Tipo de tarefa"): pelo nome,
  "limpeza" pegava corretiva ("Corretiva - Limpeza de ventoinha de inversor": 82 abertas) e "roça" sem acento casava
  com "troca" e "Sorocaba": das 186 tarefas abertas que o nome marcava, 150 não eram do tipo Zeladoria (113
  corretivas). Zeladoria vai paralela na segunda, fora da capacidade da equipe; o resto agora ocupa a equipe.
- **Prova** (`ferramentas/gerar_semana_foto.py`, W43, a mesma foto de 14/10 15:06 com o motor antes e depois): o maior
  dia de uma equipe caiu de 24,2 h para 10,3 h; a 14331 de 24 h (4 tarefas na segunda) para 6 h; zeladoria
  terceirizada de 31 para 18 linhas; agenda 1.622 h → 1.598 h. Com a hora da tarefa também nas MPx (`bd4f673`, a
  mesma foto): a 15596 cabe inteira (43 tarefas na agenda, 25 h; antes 10 na agenda e 33 pendentes); agenda 1.052 →
  1.586 linhas e 1.598 → 1.133 h; pendentes 2.255 → 651 h; dias acima da capacidade 11 → 8. Testes:
  `tests/test_pcm_motor_regras.py`.
- **No robô do PCM** (`atualizacao_semanal.py`, a cada 15 min, fora desta cópia): OS nova com duração implausível
  (vazia ou acima de 8 h) usa a fixa da sigla, como a promoção de pendentes já fazia; a mesma tarefa deslocada de novo
  só atualiza o motivo na `_Pendentes`, sem linha nova (na W42 a 15596 chegou a 660 pendentes, 480 do mesmo inversor,
  15 mil horas) (`fd39672`); e o STEP A2 (OS nova) não reincorpora o que o `Observacoes_Semana_Atual.txt` tira ("não" e
  "sem:"): o A3 apaga, mas roda depois, e a cada rodada a OS tirada voltava e deslocava o que estivesse no horário (às
  12:24 a 15596 deslocou 19 tarefas e mandou 9 para as pendentes) (`bd4f673`). A 1ª rodada com o `fd39672` (12:24) deixou
  a W42 do App com 1.516 h de pendentes (eram 20.955 h) e 15 linhas de 8 h ou mais (eram 695).

## Como o Nexus roda (`nexus/pcm/geracao.py`)

- **Processo:** um subprocesso com o mesmo Python do Nexus.
- **Pasta de trabalho:** uma por rodada, em `C:\GridcoAuto\nexus\pcm\geracoes\`, fora do OneDrive. Leva os insumos do
  Nexus, a AUXILIAR do cadastro, o histórico de antes da semana, tirado do banco (`historico_banco.py`), e o
  `Fora_da_programacao.json` (os motivos e o backoffice, do banco: `motivos.materializar`).
- **Ambiente próprio:**
  - a credencial do Fracttal, a mesma do OS Creator, sem login;
  - `FRACTTAL_BASE_URL` com `/api/`;
  - 1 pedido por segundo;
  - nenhuma variável `NEXUS_*`.
- **Com a foto** (`geracao.gerar_com_foto`, `ferramentas/gerar_semana_foto.py`): os caches que o motor gravou na pasta
  do PCM vão para a rodada, os TTLs (`PROG_API_TTL_MIN`, `PROG_HIST_TTL_H`, `GESTAO_ATIVOS_TTL_H`) ficam em ~100 anos, a
  credencial vai VAZIA (o `carregar_env` do `gerar_bd_via_api` usa `setdefault`: a variável vazia também barra um
  `.env` achado no caminho) e o `FRACTTAL_BASE_URL` aponta para uma porta fechada. O motor lê a foto; se tentar o
  Fracttal, falha.
- **Saída:** a planilha fica em `saida/sombra.xlsx` e é comparada com a `Programação Semana NN.xlsx` oficial.
- **Conferido em 23/10/2026:** sem o CR do Windows, os quatro arquivos são iguais aos do repositório do PCM no commit
  `cb8239c`. O hash da tabela acima é o da cópia com CRLF.
- **O que mudou em `3ce6205` (09/10/2026):** a W42 do PC do PCM quebrou na quinta (08/10 21:46, `ValueError: cannot
  convert float NaN to integer` no RPN dinâmico): a AUXILIAR atualizada naquele dia tinha 67 usinas sem MWp, e o motor
  guardava o vazio como NaN. O motor passou a ler o porte da coluna `POTÊNCIA CONTRATUAL (MWp)` (vazio e zero não
  entram) e o responsável da coluna `Gestor de Contrato` (o RESPONSÁVEL O&M virou a região da vaga). A AUXILIAR do
  Nexus (`auxiliar.py`) escreve as duas colunas.
