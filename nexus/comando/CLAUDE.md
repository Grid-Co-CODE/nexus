# CLAUDE.md — Comando: motor de insights, Caixa de entrada, demandas entre setores e sino

Os setores conversando (Levi, 03/11/2026: "Preciso pensar em uma forma dos setores conversarem entre si de forma
rastreável e clara com chats, notificações..."; sobre a tela de Insights do mockup R18: "essa parte de insights também é
muito boa"; e "construa o que você sugere"). PRD e tarefas no formato do Taskmaster: `.taskmaster/docs/prd.txt` e
`.taskmaster/tasks/tasks.json` (escritos à mão: a CLI do Taskmaster chama IA paga para gerar; a casa é custo zero).

## As fases (uma de cada vez, mostrada ao Levi antes de seguir)
1. **Insights + sino + Caixa de entrada** (esta pasta + `nexus/torres/comando/`): NO AR 03/11/2026 (3cd7564).
2. **Conversa com @menção em cada insight, OS e usina** (`conversa.py`): NO AR 03/11/2026 (b01a060).
3. **Pedidos às áreas com prazo + Tempo de resposta** (`pedidos.py`): ver a seção abaixo.
4. O Início novo ("Pede você agora", paleta preto #030407, azul #1558c9, lima #D4FF24): decidir antes se a paleta vale
   para o Nexus inteiro.

## Os arquivos
| Arquivo | O que é |
|---|---|
| `regras.py` | As regras, PURAS (recebem listas já lidas, devolvem insights). O catálogo `REGRAS` (nome, torre dona, KPI, fonte) |
| `motor.py` | Lê as fontes que o Nexus JÁ lê (uma função por regra em `FONTES`), roda as regras, cópia de 5 min pelo `visao._ler` |
| `estado.py` | Quem assumiu, concluiu ou reabriu, as áreas notificadas e o retorno de cada uma: o livro `nexus_insights · fato_evento_insight` |
| `../torres/comando/__init__.py` | As telas Comando → Insights e Caixa de entrada, o miolo de um insight (`GET /t/comando/insight/corpo`) e o POST `/t/comando/insight/acao` (os endereços antigos `/insights/...` seguem valendo) |
| `../torres/comando/templates/comando/_insight.html` + `static/comando/insights.js` | A linha do insight (`cartao`) e o miolo (`corpo`), que vem só ao abrir |
| `pedidos.py` | O pedido a uma área com prazo e o retorno: o livro `nexus_pedidos · fato_pedido_area`, o prazo (`situacao`), a ordem do mais urgente e o painel do Tempo de resposta (`painel`) |
| `../torres/comando/templates/comando/_pedidos.html` + `tempo_de_resposta.html` | O bloco dos pedidos (no insight e na página do objeto) e a tela do painel; `POST /t/comando/pedido/acao` |
| `conversa.py` | A conversa presa ao objeto com @menção: o livro `nexus_conversas · fato_mensagem`, as menções não lidas (`para_mim`) e a lista do @ (`pessoas_mencionaveis`) |
| `../torres/comando/templates/comando/_conversa.html` + `static/comando/conversa.js` | O componente da conversa (dentro de cada insight e na página da OS e da usina) e o @ |
| `../casca/__init__.py` (`_sino`) + `base.html` | O sino do topo. Desde 26/11/2026 também as PTs esperando o De acordo de quem pode assiná-las (`_pts_do_sino`, `campo/pt_sino.py`; regra em `nexus/torres/campo/CLAUDE.md`) |
| `avisos.py` + `../casca/__init__.py` (`_avisos_do_sino`, `POST /t/comando/aviso/lida`) | Os avisos das OS de cada pessoa no sino ("OS x concluída pelo técnico", "Sua solicitação gerou uma OS" e, desde 08/11/2026, "OS x criada para você"; desde 11/11/2026, tudo da OS da solicitação, com a cancelada; desde 22/11/2026, a OS pausada, em três linhas) e o Marcar como lida: o livro `nexus_avisos · fato_evento_aviso` |
| `demandas_regras.py` + `demandas.py` + `../torres/comando/demandas_tela.py` | As demandas entre setores (12/11/2026): a regra do prazo e dos avisos, o livro `nexus_demandas` e as telas (o bloco da Caixa, a Nova demanda, os Temas do setor e o sininho); ver a seção abaixo |
| `../contratos/dossie_contrato.py` + `../torres/comando/contratos_ia.py` | A Nexus IA dos contratos (30/11/2026): o contrato em Markdown e o chat do robô na página dos Contratos, só com o Claude; as regras em `nexus/contratos/CLAUDE.md` |
| `carteira_ia.py` + `dossie_cliente.py` | O dossiê da carteira para a Nexus IA do Comando › Usinas e o dossiê do cliente em .md, com as UFVs pontuadas (16/11/2026); ver as seções abaixo |
| `kpi_mes.py` | O livro `nexus_kpi_usina_mes` (27/11/2026): o PR e a disponibilidade de cada usina e mês, com e sem o expurgo do contrato, da conta do relatório de performance (desde 28/11/2026, as usinas do bd_performance em 2026) e da Visão gerencial (a Thopen), gravado de hora em hora (:47) só quando muda, o mês fechado congelado no dia 11 do seguinte; a aba Indicadores dos contratos lê dele (`nexus/contratos/CLAUDE.md`). `NEXUS_KPI_PUBLICAR=0` desliga. Desde 03/12/2026, jan–out/2026 das usinas do pacote dos relatórios emitidos vêm dele (`relatorios_emitidos.py`) |
| `relatorios_emitidos.py` + `../../ferramentas/indicadores_emitidos.py` | Os indicadores dos relatórios emitidos aos clientes em 2026 (03/12/2026): o livro `nexus_relatorios_emitidos` (a base mensal, os ajustes validados pela gestão e a Thopen em bloco), as regras do pacote (`aplicar`, `carteira`), as linhas que o `kpi_mes` põe no livro dos KPIs e a régua do nome da usina dentro do cliente (`usina_do_nome`, que soma as partes e divide pela potência; as metas da BD Thopen nos Indicadores também a usam, 04/12/2026); a ferramenta carrega o pacote (fora do repositório) e só grava se bater o §9 do documento. Regras: `nexus/contratos/CLAUDE.md`, "Jan a out/2026 pelos relatórios emitidos" |
| `relatorio_conta.py` + `relatorio_kpi.py` + `../torres/comando/paradas_tela.py` | A conta do relatório mensal de performance e o SLA de religamento (28/11/2026): o PR do gerador da Performance, as paradas (planilha de Tickets e COS) com o prazo do contrato, os livros `nexus_paradas` e `nexus_paradas_decisoes` e a tela Comando › Contratos › Em análise; ver a seção abaixo |
| `gerencial.py` + `../torres/comando/gerencial_tela.py` + `comando/gerencial.html` + `static/gerencial.js` e `.css` | A Visão gerencial (teste), 19/11/2026: o portfólio que afunila (portfólio → cliente → usina) e a nota de cumprimento do contrato por usina; ver a seção abaixo |
| `insights_portfolio.py` + `../torres/comando/insights_tela.py` + `comando/_insights_portfolio.html` + `static/comando-insights.js` | O Comando › Nexus Insights com a Nexus IA no alto e o portfólio em funil (19/11/2026): cliente → porquê → usina → prontuário; ver a seção abaixo |
| `solicitacoes_fracttal.py` | As solicitações do Fracttal que viraram OS (REST `work_requests`, por trás, a cada 5 min, na memória) e o motivo das OS delas canceladas, para os avisos de quem pediu (11/11/2026); desde 12/11/2026 também o mapa OS → quem pediu, da leitura inteira (~400 dias, 100 por página, uma vez por dia), para o filtro Solicitante do Histórico de OS (`ligar_historico`, o gancho da ponte). Desde 16/11/2026 o solicitante de cada OS sai de um índice montado uma vez por leitura (`_da_leitura`), e a `versao_do_mapa` só muda quando o solicitante de alguma OS muda (ela faz o Histórico refazer as linhas guardadas; com a hora da leitura no lugar, isso era de 5 em 5 min). Desde 16/12/2026, `codigo_da_os`: o nº da solicitação da OS, para o card da OS do cliente (o selo "Solicitação"), da mesma leitura, sem pedido no clique |

## As regras da Fase 1 (e de onde cada uma lê)
| Regra | Torre dona | Fonte |
|---|---|---|
| R03 religamento repetido na mesma cabine (3+ em 30 dias) | cos | `cos/religamentos.painel` sobre `andamento.ler_ocorrencias` de cada cliente |
| R05 sem comunicação há mais de 24 h (com o equipamento citado, o título e a ação são dele: "INV2.8 sem comunicação há 283 dias", e não a usina; a evidência diz desde quando está aberta no COS; 18/11/2026) | cos | o banco: `nexus_cos_normalizacoes · fato_ocorrencia_aberta` (só Thopen) |
| R06* OS corretiva aberta em ativo que já tem chamado de garantia | chamados | o banco: `nexus_os · fato_tarefa_os` × `nexus_chamados · fato_chamado` (pelo `equipamento_id`) |
| R07 extintor vencido | hseq | `hseq/extintores.extintores` + `decisoes.separar` (sem os excluídos) + `por_usina` |
| R09 equipe acima da capacidade na semana | pcm | o banco do robô do PCM (`pcm/fonte.ler`): `resumo` da `semana_ativa`, `hh_util > hh_disp` |
| R11 usina sem ronda há mais de 7 dias | campo | `campo/visao.rondas().cobertura` (só as usinas de ronda cobrada: a E1 fora desde 11/12/2026, `visao.cobra_ronda`) |
| R13 chamado aguardando o fabricante há 5 dias ou mais | chamados | `campo/responsaveis.chamados` (o fato + a troca de status da tela de Garantias) |
| N01 normalizada com a OS aberta 7+ dias / hora a corrigir | cos | `cos/normalizacoes.ler` + `_item` |

**Fora da Fase 1, e por quê:** R01 (a anomalia sem OS é calculada pela plataforma, numa moldura; não passa pelo Nexus),
R02, R04 e R08 (pedem ajuste), a R06 completa (falta a vigência da garantia: nenhuma tela tem "garantia até"), R10 e
R12 (sem fonte). **Nenhuma regra lê o Fracttal, a SunOp ou a PV Operation**: as OS e os chamados são os livros que o
Nexus publica de hora em hora.

## Pedidos às áreas, com prazo, e o Tempo de resposta (Fases 1 e 3, 03/11/2026)
Levi: "religamentos em 30 dias e etc é coisa da engenharia, já está com eles... pode aparecer tipo 'notificar
engenharia'"; "o manager quer algo como notificar as áreas e saber como está e receber retornos dessas áreas"; e, na
Fase 3: o prazo, "Quem pede sempre escolhe" (sem prazo padrão), e o pedido vale para o insight, a OS e a usina.
- **O livro é `nexus_pedidos · fato_pedido_area`** (`pedidos.py`): `pediu` e `respondeu`, um `pedido_id` por área (quem
  pede a três áreas grava três; cada área responde e é medida sozinha). O notificar e o responder moravam no livro dos
  insights até 03/11/2026, que nunca gravou nenhum (conferido no banco antes da troca): não há o que migrar.
- **Pedir:** dentro do insight, na página da OS e na da usina (`_pedidos.html`, "Pedir retorno a uma área"): as áreas
  (as torres de operação, fora o Comando e o OS Creator; no insight, as de `regras.REGRAS[...]["avisar"]` já marcadas:
  R03 → Engenharia, R07 → Segurança e Campo...), o **prazo obrigatório** (de hoje a um ano) e o que precisa. A área com
  pedido aberto sobre o mesmo objeto não ganha outro; resolvida, pode.
- **Responder:** só quem é da área (o setor vê a torre; `MO.torres_da_pessoa`): Recebido, Em andamento ou Resolvido, com
  o texto. Vale o último; o tempo até a 1ª resposta é o do 1º `respondeu`, e até resolver, o do 1º `resolvido`.
- **Prazo:** atrasado = aberto depois do dia do prazo; vence hoje; no prazo = resolvido até o fim do dia do prazo
  (Brasília). A cor diz isso (crítico, alerta, info) e a palavra também.
- **Onde aparece:** a Caixa ("Pedidos para o seu setor", o atrasado primeiro, e "Pedidos que você fez"); o sino (o pedido
  sem resposta ou atrasado para as áreas da pessoa; o atrasado conta como crítico); a linha do insight (a área com
  "Atrasado" ou "Vence hoje"); e o painel do **Tempo de resposta** (por área: pedidos, abertos, sem resposta, atrasados, %
  no prazo e as medianas; e a lista dos atrasados), em `/t/comando/tempo-de-resposta`. Desde 13/11/2026 ele não está no
  menu: fica por dentro da Prévia (visão do contrato), `dentro_de="visao-do-contrato"` (Levi: "Tempo de resposta também.
  Pode remover. Vai ficar dentro da parte de revisão de contratos"). Sem filtro de período e sem meta de % por enquanto: perguntar ao Levi
  antes de pôr.
- O link de todo pedido é a página do objeto (`/t/comando/conversa/<tipo>/<id>`), que mostra os pedidos e a conversa e
  abre para quem só tem a Caixa. O pedido sobre um insight que a regra parou de apontar continua (o título diz "a regra
  não aponta mais"): a área ainda responde.

## A conversa com @menção (Fase 2, 03/11/2026)
Levi: "pode seguir para a fase 2". A conversa mora NO objeto (`tipo:id`: `insight:R07:2`, `os:16702`, `usina:12` e,
desde 14/12/2026, `kpi:37-202611`, o indicador da usina no mês, comentado na gaveta da aba Indicadores dos contratos),
como fazem ServiceNow, Jira e Linear, não num chat solto.
- **Onde aparece:** dentro de cada insight (a lista dos Insights e a Caixa), e na página `/t/comando/conversa/<tipo>/<id>`
  (a OS e a usina; a conversa nova sai da Caixa: "Começar uma conversa sobre uma OS ou uma usina").
- **@menção:** digitar @ abre a lista das áreas (as torres de operação) e das pessoas com setor (Base → Acessos → Pessoas e
  setores; o nome do pessoal do Fracttal, 1 h na memória). A lista é pedida ao servidor só no 1º @
  (`/t/comando/conversa/pessoas`), nunca ao abrir a página. A pessoa vai pelo código do e-mail (`pessoa_hmac`), a área
  pela torre; o `@Nome` que sai do texto não vai. Sem JavaScript, as áreas se marcam em "Mencionar áreas".
- **Quem é avisado:** a pessoa mencionada e todo mundo cujo setor vê a torre mencionada. Aparece na Caixa ("Menções
  para você", uma linha por conversa) e no sino, até a pessoa marcar como lida ou escrever na conversa (escrever conta
  como ler). Quem escreveu não se avisa.
- **O sino só lê as cópias** (`conversa.copias()`): com a cópia vencida (1 min) ou vazia, a leitura das conversas e dos
  eventos dos insights começa por trás, e o mencionado vê o número sem precisar abrir a Caixa antes.
- **Acesso (03/11/2026, Levi: "libera a caixa para todos os setores"):** a Caixa de entrada é de todo setor
  (`Tela.de_todos`, entra no `setor_telas.das_do_setor` como a tela do dono), então todo mencionado vê o aviso. O miolo e
  as ações do insight moram em `/t/comando/insight/` (singular): `/insights/...` casa com a tela Insights no portão, e quem
  só tem a Caixa não abriria o insight. Quem só tem a Caixa abre o miolo dos insights das torres dele e dos que pedem
  retorno a ele (`_ve_o_insight`); a tela Insights continua pela marca.

## Os avisos das OS de cada pessoa (04/11/2026)
Levi: "notificações para OSs abertas por mim que tiveram resposta ... tem que ter um botão de marcar como lida!"; "penso
tanto em execução de OS quanto solicitação ... aí clica na notificação e aparece a OS, pode ter um botão para fazer
download do pdf da OS". No quiz, "resposta" é o técnico executar a OS.
- **"OS x concluída pelo técnico":** as OS que a pessoa criou (o "Criado por", pelo nome, com a regra do homônimo do
  `os_central.filtrar`) que foram para Em Verificação ou Concluída nos últimos 7 dias, pela data de fim; quem executou é o
  atribuído, e a OS que a própria pessoa executou não avisa. Vem da lista central de OS do OS Creator: nenhum pedido ao
  Fracttal, com o atraso dela (minutos). Nunca é gravado: só o lido dele.
- **"Sua solicitação gerou uma OS":** por dois caminhos, que dão o mesmo aviso (`S:<código da solicitação>`, uma vez só).
  O evento `gerou_os`, gravado na hora em que o PCM aprova na Fila do OS Creator (`rotas_solic.AO_APROVAR`, que a ponte
  liga; por trás, no contexto do Nexus), para quem pediu pelo código do NOME (prefixo `nome:`, separado do código do
  e-mail). E, desde 11/11/2026 (Levi: "também deve mostrar quando uma solicitação feita gera OS e deve chegar todas as
  notificações dessa OS!"), as solicitações lidas no Fracttal pelo REST (`solicitacoes_fracttal.py`: `GET
  /api/work_requests?since=`, os últimos 30 dias, a cada 5 min, POR TRÁS, na memória; nada vai ao banco): a aprovada
  direto no Fracttal também avisa, com até ~10 min de atraso (a leitura e a lista central). Quem pediu, pela conta do
  Fracttal (`id_account`), pelo e-mail de quem pediu ou, sem a conta no catálogo, pelo nome. A hora é a da criação da OS.
- **Tudo da OS da solicitação chega a quem pediu** (11/11/2026, `avisos.da_solicitacao`): a ida para Em Verificação e a
  conclusão ("OS x da sua solicitação concluída pelo técnico", o mesmo `E:` de quem criou) e o cancelamento ("OS x da sua
  solicitação foi cancelada", `C:<id da OS>`, selo "Cancelada", com o motivo, que o leitor lê uma vez por OS pelo REST da
  OS; o Fracttal não guarda a hora do cancelamento, e o aviso leva a hora em que o leitor o viu). Vale para as OS geradas
  de `SEGUIR_DESDE` (11/11/2026) em diante: sem isso a 1ª leitura avisaria o mês de uma vez. A solicitação pedida há mais
  de 30 dias e aprovada agora fica de fora. Nos testes o leitor não vai ao Fracttal (`NEXUS_SOLICITACOES_FRACTTAL=1` liga).
- **"OS x criada para você"** (08/11/2026, a sugestão de uma colega do PCM, "Criação de OS direcionada ao usuário", que o
  Levi aprovou): as OS em processo atribuídas à pessoa (pelo id dela no Fracttal) e criadas por OUTRA pessoa, de
  `ATRIBUIDAS_DESDE` (08/11/2026) em diante e nos últimos 7 dias, da mesma lista central (nada vai ao Fracttal). A que a
  própria pessoa criou para si não avisa. **O lote vira um aviso só:** 3 ou mais da mesma pessoa no mesmo minuto (a
  programação semanal, as clonagens) dão "N OS novas para você", que leva à visão "Atribuídas a mim" do Histórico daquele
  dia (sem o card; o `aviso_id` é `L:<quem criou>:<minuto>`, com o id de quem criou ou um código curto do nome, nunca o
  nome). O selo é "Para você". Os técnicos de campo usam o App: o aviso serve a quem trabalha no Nexus.
- **"OS x — Pausada pelo técnico"** (22/11/2026, Levi: "se ela foi concluída, se ela foi pausada"; `avisos.pausadas`): as OS
  que a pessoa criou (a lista central, como o "concluída pelo técnico") com uma tarefa fora da programação: a marca que
  vale do Fora (`pcm/motivos.vigentes`, guardada enquanto a cópia do livro é a mesma, porque decifra), com o motivo, quem
  pôs e por onde ("pelo técnico" no App, "pelo PCM"). A pausa que a própria pessoa pôs não avisa; só as de `PAUSAS_DESDE`
  (22/11/2026) em diante e nos últimos 7 dias. O id é `P:<item_id>:<desde>` (o mesmo começo do `F:` do sino do setor, outro
  aviso: cada sino marca o seu), tipo `pausada`; nunca é gravado, só o lido dele.
- **Três linhas por aviso** (22/11/2026, Levi: "OS número, traço, e aí o que aconteceu [...] ao lado de concluída pelo
  técnico, a data e a hora [...] o ativo [...] vira uma terceira linha"; antes tudo ia numa 2ª linha cortada com
  reticências, e a hora, no fim dela, quase nunca aparecia): `avisos.tres_linhas` dá a cada aviso `os_txt` e `acao` (1ª
  linha, com a hora `dd/mm · HH:MM` à direita), `l2` = [[texto, tom], ...] (quem e o status, com a cor e a palavra:
  Em verificação no âmbar, Concluída no verde, o motivo da cancelada no vermelho) e o `ativo` com a `atividade` (a 3ª: o
  ativo da lista central e a descrição sem o "[Ativo] - " do começo). O `titulo` e o `detalhe` de antes seguem no aviso.
- **Quem a pessoa é no Fracttal** (08/11/2026, `avisos._do_fracttal`, guardado 1 minuto): o id dela pela ligação de Base →
  Acessos → Pessoas e setores (a última decisão com o código do e-mail do login, a mesma que dá o setor), e a conta e o nome
  que o Fracttal grava pelo catálogo de pessoas do OS Creator (pelo id; sem a ligação, pelo e-mail). Até então o aviso de
  execução casava só pelo nome da sessão: quem entra pela conta Microsoft com o nome escrito de outro jeito que o "Criado
  por" do Fracttal ficava sem aviso, e a solicitação aprovada casa agora pelo nome do Fracttal ou pelo da sessão. Sem a
  ligação nem o catálogo, vale o nome da sessão, como antes. Medido no PC em 08/11/2026: as 37 pessoas com setor, todas
  achadas no catálogo pelo id.
- **No sino:** a parte "avisos das suas OS", no alto; o clique abre o card da OS (`oscreator/card_os_abrir.html`, com o
  botão do PDF) por cima da tela, e sem JavaScript a página da OS. "Marcar como lida" e "Marcar todas como lidas" são
  formulários (`POST /t/comando/aviso/lida`) que o script do sino manda por fetch pedindo JSON, **sem recarregar a tela**
  (Levi, 05/11/2026: "cada vez que clico em marcar como lida a tela atualiza... atrapalha a experiência do usuário"): o
  aviso sai da lista, o número do botão e o do título descem, e o sino fica aberto; o que não gravou diz "Não marcou:
  tente de novo". Sem JavaScript (ou sem resposta que se leia, como o login vencido), o formulário volta para a mesma tela,
  como antes. O lido vale em qualquer computador (o banco). O script roda em cada caixa do topo com `data-lidas` (a do OS
  Creator e, desde 16/11/2026, a do Fora da programação, `F:<item_id>:<desde>`, tipo `fora`, `nexus/pcm/CLAUDE.md`), cada
  uma com o botão e os textos dela: de 12 a 16/11 ele pegava a 1ª caixa do topo, a das Demandas, e o Marcar como lida do
  OS Creator voltou a recarregar a tela. **Mora em `/t/comando/`** porque o Caddy do servidor só manda ao Nexus a raiz, `/t/*` e poucos outros
  caminhos: nasceu em `/avisos/lida` (04/11/2026), que no servidor caía na plataforma, e o Marcar como lida não gravava
  (`tests/test_rotas_no_caminho_do_nexus.py` pegou; regra em `nexus/casca/CLAUDE.md`, "Regras que já custaram caro").
  O portão por setor abre o caminho a quem tem uma tela do Comando, e a Caixa de entrada é de todo setor; "aviso" no
  singular, como `insight/acao`: uma tela "avisos" casaria com o caminho e trancaria quem não a tem.
- **O botão do topo leva o ícone do OS Creator** do menu lateral (lido da torre `os`), no lugar do sino (Levi,
  04/11/2026: "quero que troque esse símbolo de sino pelo símbolo do OS Creator"). As classes seguem `sino-*`.
- O sino só lê a cópia de 1 minuto do livro (`avisos.copia`) e a conta da lista central da pessoa (1 minuto, por versão
  da lista): nenhuma página espera o banco.

## Comando > Usinas e o prontuário (11/11/2026)

**Mudou para a Usinas 360° em 16/11/2026** (Levi: "Usinas sai de comando e vai para Usinas 360 abaixo de Visão do
responsável!"; no mesmo dia, a ordem do Comando: "1 - Caixa de entrada [...] 3 - Visão de contrato 4 - Metas do book 5 -
Contestações 6 - Nexus insights"; desde 28/11/2026 a ordem é Caixa de entrada, Nexus Insights, Contratos,
Contestações e Visão gerencial (teste), e as Metas do book saíram: "pode tirar esse metas do book, não vamos
utilizar"). A tela é da torre `campo`, logo abaixo da Visão do responsável, e o endereço é
**`/t/campo/usinas`** (a lista, o prontuário `/t/campo/usinas/<id>`, o PDF, o dossiê, a IA da usina e da carteira, os
dossiês em .md): é ele que o menu, o portão por setor (`campo/usinas`), a busca do menu e a pré-carga leem. **O código
não mudou de lugar**: as 15 rotas são do `bp_usinas` (blueprint `torre_campo_usinas`, em `torres/comando/__init__.py`),
porque usam o que é do Comando (os insights, as demandas, a IA); os templates seguem em `comando/`, com a torre e a tela
da Usinas 360° (`_torre_usinas`). **O endereço antigo** `/t/comando/usinas/...` responde **308** para o mesmo caminho em
`/t/campo/usinas`, com o filtro (308 para a pergunta à IA de uma aba antiga chegar como POST; a Sala de controle da
plataforma ainda abre por ele). **A marca do setor** em "comando/usinas" vale para "campo/usinas"
(`setor_telas.RENOMEADAS`). O menu acende a torre pelo endereço quando ele é de uma torre (`casca.instalar_contexto`:
pelo nome do blueprint, a Usinas abria o Comando). Abaixo, "Comando > Usinas" e `/t/comando/usinas` são o nome e o
endereço de quando cada coisa foi feita. Prova: `tests/test_comando_ordem_usinas_16_11.py`.

**O prontuário pelo NOME da usina (16/11/2026).** `GET /t/comando/usinas/abrir?nome=<usina>` (`usina_pelo_nome`) acha a
usina na mesma lista do Comando > Usinas, sem acento nem caixa, e redireciona ao prontuário dela; nenhuma ou mais de uma
casando, à lista com a busca (`?q=`) preenchida. Quem usa: a Sala de controle da Performance (tela da plataforma, que
não conhece o id do cadastro do Nexus), no botão "Prontuário da usina". Levi: "O prontuário da UFV está em NEXUS >
COMANDO > USINAS, ao clicar na UFV abre o prontuário". Prova: `tests/test_comando_usinas.py`.

Levi: "Em comando quero a mesma visão de Início > Usinas do mockup" (o R18). A tela era o lugar reservado da casca; virou
`/t/comando/usinas` (`usinas.py` + `torres/comando/templates/comando/usinas.html`, `static/comando-usinas.js`): a faixa
com uma barra por usina na cor do estado de agora, a legenda, os filtros na própria página (`filtro-local.js`: cliente,
estado e a busca) e a tabela das 138 mobilizadas, que ordena pelo cabeçalho. Cada coluna vem da tela dona, nada se
inventa: usina, cliente e cluster da Visão do responsável; código, MWp (`potencia_contratual`, a única preenchida nas
138) e tipologia ("SOLO TRACKER" = Tracker) do cadastro; Agora do COS (a fotografia da Ronda COS; ver abaixo); Atingimento
e PR / meta da meta do mês da Visão; OS abertas e atrasadas do bloco Manutenção dela; Insights = os do motor que não
foram concluídos, ligados pelo nome da usina; Conformidade = extintores vencidos (o PPCI) e sem luvas na última ronda (o
EPC). A fonte que não lê vira "sem leitura" na coluna dela, nunca 0. A ordem: o estado mais grave agora e, dentro dele,
o pior atingimento.

**A coluna Agora pelo COS (11/11/2026; até ali era o tempo real).** Levi escolheu "Coluna Agora pelo COS" e, no mesmo
dia, deu a régua: "quando tiver religamento com OS aberta em campo tem que estar como crítico", "atenção vai ser inversor
desligado", "falha de comunicação é sem comunicação e etc". O tipo da falha não vem nas OS em aberto do COS: a fonte é a
fotografia da Ronda COS de cada cliente do Andamento (`cos.andamento.ler`, a mesma do COS > Ronda padronizada, cópia de
30 s por cliente), em que cada ocorrência aberta traz o tipo da tarefa, o tipo da falha, a OS e a etapa; a usina liga
pelo código do Andamento (`b.lig.usina(nome, codigo)`). `classificar` faz a régua: religamento (não remoto) com OS =
Crítico "Religamento em campo"; falha de comunicação (ou o problema "com") = Sem comunicação; inversor desligado (ou "inv")
= Atenção; o "etc", na mesma ideia: o que para a usina (usina, cabine, SKID ou QGBT desligados, proteção, concessionária,
o problema "rede") = Crítico, e o resto = Atenção com o nome da falha. A usina mostra a pior (crítico > atenção > sem
comunicação; no empate, a mais antiga) com a OS, a idade, a etapa e quantas mais. Sem ocorrência: "Sem ocorrência"
(Normal). A usina que nenhuma fotografia trouxe (o cliente cujo Andamento caiu) é "Sem leitura", nunca Normal. O
prontuário mostra as ocorrências abertas no cartão do COS, com o link para a Ronda padronizada do cliente.
**A cor do Sem comunicação é o roxo (12/11/2026, Levi: "Quando for falha de comunicação [...] Na cor precisa estar
roxo").** O tom do grupo `sem_com` em `usinas.ESTADOS` é `semcom` (o roxo do semáforo do Nexus, `--semcom`), e não mais o
azul de informação: o selo, a barra da faixa e a legenda da lista, o ponto do prontuário, o Mapa de equipe
(`campo-mapa.js`, `a_semcom`) e o vídeo wall (`equipe/parede.py`) pegam a cor daqui.
**Como a fotografia do COS liga à usina do cadastro (12/11/2026).** Pelo ligador geral dos fatos
(`dados.fatos.Ligador.usina`, o `b.lig`): primeiro o nome do Fracttal pelo de-para; depois o código pela regra da casa
(`dados.equipamento.usina_do_codigo`, a mesma das normalizações do COS): o código cheio igual ao do cadastro, ou a
terminação que é de UMA usina, e nunca o código com o prefixo de outro cliente. Até 12/11/2026 o ligador geral só olhava
a terminação. **O caso que mudou a regra** (Levi pediu a análise das usinas "Sem leitura"; medido no banco, pelos
códigos que o COS mandou nas ocorrências desde 01/10): o `E1EN-PCN100`, a Poconé da E1 (sem código no cadastro), caía
na Poconé 1 da Thopen (`THPN-PCN100`), e as ocorrências de uma apareciam na outra; e as duas Ipixuna (`2C-IPX100` e
`THPN-IPX100`, a mesma terminação em dois clientes) não ligavam em nenhuma e ficavam "Sem leitura". A mudança foi no
ligador geral (a regra e a medida estão em `nexus/dados/CLAUDE.md`, regra 4): vale também para o Mapa de equipe, a Visão
do cliente, os Acionamentos e a ficha do COS, que ligam a fotografia por ele.
**O que continua "Sem leitura" e por quê (12/11/2026):** as 11 usinas SEM CÓDIGO no cadastro (Apolo: Gravatá II, Iramaia
II, Rio do Peixe I e II; E1: Barra das Garças, Boituva II, Chapada dos Guimarães, Nova Xavantina, Poconé; Elis: Máquinas
1 a 2; Qair: Aquiraz e Cascavel), que só ligariam pelo nome do Fracttal — o conserto é preencher o código no cadastro (o
COS já manda `APOL-GVT200`, `APOL-IRM200`, `APOL-RDP100` e `E1EN-PCN100`) —, e as que o COS nunca mandou pelo código do
cadastro (GD Energy: Sol do Norte 1 e 2; Sal Energia: Cascavel Sunpower), que dependem de o COS confirmar o cadastro
delas na Ronda COS. A usina cujo cliente não respondeu na hora também fica "Sem leitura" (o aviso amarelo diz qual).
**A falha de comunicação vem antes do religamento (13/11/2026).** Levi: Santo Anastácio e Crateús saíam Crítico com o
motivo "Falha de comunicação" ("Ele não está constando como falha de comunicação"): as duas tinham OS de RELIGAMENTO
abertas para a comunicação (de um inversor e de um relé), e o religamento em campo com OS era a 1ª regra. Agora o
`classificar` olha a comunicação primeiro: religar a comunicação não é a usina parada. A usina com outra ocorrência mais
grave segue com a pior (Crateús tinha também um Furto aberto há 81 dias, sem OS: Atenção, pela régua).
**Quem mais lê esta régua (12/11/2026):** o Mapa de equipe da Usinas 360° pinta as usinas pelo `agora_pelo_cos` e o vídeo
wall dele agrupa as ocorrências pelo `classificar` (`campo/equipe/parede.py`); mudou a régua aqui, muda lá sozinho. Cada
ocorrência do `cos_por_usina` leva também o `usina_cod` (o código curto da usina no Andamento, "APR100"), o do cartão
do vídeo wall.

**A faixa, os filtros e a tabela (12/11/2026, Levi, com a referência do mockup).** A faixa do alto é uma barra por usina (todas as mobilizadas, mesmo com filtro) na cor do grupo da coluna Agora, na ordem da tabela; a legenda conta cada grupo. Os filtros seguem o modelo do Histórico de OS do OS Creator Web ("Quero os filtros conforme referência Histórico de OS"): o `campo-filtros.js` monta a busca, o botão Filtros com o painel (Cliente e Agora, que só valem no Aplicar e filtram no servidor) e uma etiqueta por filtro aplicado; a busca filtra as linhas enquanto se digita (`comando-usinas.js`). O cabeçalho da tabela é mais escuro (`--barra`) e as linhas visíveis alternam a cor (`cmu-par`, refeita a cada busca e ordem): "Gostaria do cabeçalho um pouco mais escuro que as linhas" e "uma cor alterando entre as linhas". O `filtro-local.js` saiu desta tela (ele barra o envio do formulário, e o Aplicar envia).

**A 2ª rodada (12/11/2026, Levi, com o print da tabela).** A etiqueta do Agora é o GRUPO (Normal, Atenção, Crítico, Sem comunicação, Sem leitura) e embaixo, numa linha só, o motivo (`usinas.motivo`: "Desligamento", "Inversor em falha", "Tracker parado", "String sem corrente", "Falha de comunicação"...); a OS, a idade e a etapa saíram da célula e ficam no prontuário. O Agora e a Conformidade centralizados; na coluna Usina só o código da UFV, sem o prefixo do cliente ("THPN-FRN100" vira "FRN100"). O quadradinho da faixa mostra na hora a usina e o motivo da cor. Os filtros viraram o modelo do Histórico de OS de verdade ("o cliente seja digitável tal qual é em histórico de OS [...] no mesmo estilo e mesmas funções"): desde o mesmo dia é o componente do Nexus (`static/filtros-os.js`, `fo-*`; ver `nexus/casca/CLAUDE.md`), montado sobre as `<select multiple>` do formulário `data-fo` desta tela (a cópia própria, `cmu-fl-*`, saiu). Os filtros (`usinas.FILTROS`, vários valores por filtro): Cliente, Responsável da UFV (o Responsável O&M da ficha), Agora, Meta do mês (a régua da Visão gerencial: na meta 97% ou mais, atenção 90 a 97%, abaixo de 90%, sem meta) e Conformidade (com pendência, em dia, sem leitura). As "OS atrasadas" são as do bloco Manutenção da Visão do responsável: OS com tarefa aberta e a Data Programada vencida há mais de 10 dias (a régua do PCM), do retrato das OS do Fracttal no banco; a etiqueta diz isso ao passar o mouse.

**Fora, por decisão do Levi (11/11/2026):** o Score de saúde do mockup ("Fora por agora": o Nexus não tem essa nota, e
criar uma é regra nova). Desde 16/11/2026 a nota existe só no dossiê do cliente em .md (a régua do R18 mais a
disponibilidade, escolhida pelo Levi; seção "O dossiê do cliente" abaixo); a tela segue sem ela. **O clique na usina** abre o prontuário no próprio Comando ("No próprio Comando"),
`/t/comando/usinas/<id>` (a seção abaixo). O CSS da lista usa o prefixo `cmu-` (o `cu-` é da Central, no campo.css).

Prova: `tests/test_comando_usinas.py` (as colunas, a fonte que falta sem 0, os insights vivos, a lista e o prontuário) e a
renderização com o banco de produção, só leitura, pelo cliente de teste (138 usinas, prontuário sem erro).

## O prontuário da usina (12/11/2026)

**Para que serve.** Levi: "A ideia do prontuário da UFV é juntar todas as informações daquela usina para que o
supervisor/gestor fique ciente do que está acontecendo na UFV como métricas, pendências, insights e etc. Deixe forma
visual agradável e direta!". É UMA página com duas portas: o clique na usina em Comando > Usinas
(`/t/comando/usinas/<id>`) e a aba "Prontuário da usina" da Usinas 360° > Visão do responsável (`modo=usina`), que era a
Central da usina e foi substituída por ela ("essa visão irá substituir a central da usina, a central da usina! Também
deve ser possível criar OS para a UFV, criar ticket!").

**A forma, e o caso que criou cada regra.** A 1ª versão vinha com tudo aberto (4.775 px) e o Levi cortou: "quanto mais
direto formos, melhor [...] a ideia não é essa página ser uma caixa de texto infinita [...] Primeiramente, dando um
parecer geral, e quando a pessoa quiser se aprofundar, se aprofunda [...] Sejamos assertivos". A 2ª, enxuta, ele aprovou
e pediu o visual: "ficou legal essa parte mais enxuta. Mas eu creio que dá para colocar um pouquinho mais de números
[...] Pelo menos os KPIs principais de performance, meta, OS, pendências [...] e deixar de uma forma mais visual. Então,
o visual na frente, o que está mais importante na frente, e ali aprofundando abaixo [...] mesmo dando drill down, a
informação direta ali na lata [...] E aí a pessoa consiga também clicar e já se encaminhando para aquela informação.
Aquela informação aparecer na tela dela". Por isso a página é, de cima para baixo:
1. **A usina ao lado** (`comando/_topo.html`, `.pt-topo` > `.pt-cab`; 25/12/2026, o visual que o Levi escolheu entre cinco:
   "Achei que dividiu bem"; do alto de antes, "vem o título, aí vem os botões, aí tem o Nexus e Insight. Eu acho que essa
   visão que está me incomodando"). Numa coluna de 236 px à esquerda: o nome; o estado de agora numa linha (a bolinha do
   COS e o motivo); **Cliente, MWp** ("O que eu manteria aqui? Cliente e megawatt-pico. Só isso mesmo"); o Responsável O&M,
   o Gestor do contrato e os Técnicos, nesta ordem (o Supervisor de Campo saiu); e, no pé, os botões na largura da coluna:
   **Criar OS**, o mês e **Mais** (Comentários, Relatório em PDF e, só para o administrador, o Dossiê para a IA). Os três
   menus fecham um ao outro (`prontuario.js`) e abrem para cima, senão saem da tela do notebook; no celular a caixa sobe do
   pé da tela, por cima do robô. Até 1180 px a coluna vira uma faixa em cima do Insights. O mês fechado
   (`comando/usina_mes.html`) tem o mesmo alto.
2. **O Nexus IA Insights** (`comando/_insights.html`, `section.pt-ia`), no resto da largura e sem caixa em volta:
   - a **legenda** diz de quem é a leitura ("Faltou só a legenda dizendo que [...] o que está sendo dito é de uma IA"):
     "Nexus IA Insights · Feito por IA hoje às 00:23, com os números do Nexus". Só aparece com o diagnóstico na tela, e
     o resto da origem fica no passar do mouse;
   - a **frase numa linha** (`ofensores._resumo`: a meta, o PR e a causa) e os **ofensores**, calculados pelo Nexus, já na
     página. O detalhe do ofensor é uma linha (`ofensores.nota`; os nomes dos trackers, no passar do mouse);
   - **o que fazer em três colunas** ("em vez desse tem que fazer, pode fazer, pendente com outros ser abas, virem tipo
     colunas de um Kanban"): Tem que fazer, Pode fazer, Pendente com outros, um cartão por item, a cor só na linha do
     título. A coluna vazia fica no lugar ("Nada aqui."). É da IA (`diag-ia.js`).
   As contas e as regras: "Os ofensores e as regras do que vai em cada lista", embaixo. Sem a performance do mês não há frase calculada, e vale o
   **parecer** de antes (`prontuario.parecer`: "Pede ação agora", "Pede acompanhamento", "Em dia"; a contagem do que as
   telas donas apontam).
3. **O painel, o visual na frente** (`prontuario.painel`), três blocos numa superfície só: a **Performance do mês** em
   medidores (a meta, o PR e a disponibilidade: o número e a cor da Visão do responsável, a barra contra a marca de cada
   um — a meta em 100% numa escala até 120%, o PR previsto, os 99% da régua da disponibilidade —, o que explica o número
   e o mês anterior) e a geração de cada dia do mês em barras contra a meta do dia; as **OS** (as abertas repartidas
   pelo estado no Fracttal, num tom só, porque estado de OS não é semáforo; as tarefas atrasadas, as pausadas, as que
   vencem até amanhã, a semana passada do plano e, havendo, a parada de agora); e as **Pendências** (a contagem, as 4
   mais graves e o resto abrindo na tela; embaixo, o que está em dia).
4. **A faixa do resto**: última ronda, sujidade e vegetação (1 a 5, em casas), chamados, segurança, COS e insights.
5. **Um cartão FECHADO por assunto**, com o estado dele numa linha (`prontuario.resumos`): Performance, OS e
   manutenção, Rondas e zeladoria, Segurança do trabalho, COS, Chamados e garantias, Insights do Nexus, Demandas e
   conversa. Cada número do painel, cada casa da faixa e cada pendência abrem o cartão deles e fecham os outros
   (`static/comando/prontuario.js`; o endereço com `#pu-<cartão>` também). Dentro, a informação direta: a Performance
   abre pelo gráfico do mês e o mês a mês (com a barra do atingimento), sem repetir o painel; as OS, pelo que pede ação
   (`prontuario.os_grupos`: as atrasadas com os dias e o tipo, as pausadas com o motivo, e as OS de cada estado pelo
   número), cada OS abrindo o card dela por cima.
6. **A linha do tempo** (30 dias, por dia, com filtro por fonte) **e a composição** (a ficha do cadastro e a estrutura
   do Nexus), fechadas, na largura inteira.
Um nível de superfície; a cor só carrega estado (o ponto, não a faixa lateral).

**De onde vem cada dado (nada se inventa; a fonte que não abre fica de fora com o aviso).** A conta é pura
(`nexus/comando/prontuario.py`, o cabeçalho dele lista parte a parte); quem lê é
`torres/comando/prontuario_dados.py`: a linha da lista do Comando (`_usinas_montadas`) e a Central da usina
(`torres.campo._central_da_usina`, a conta da Usinas 360°) dão o estado, a linha da Visão do responsável e as pessoas;
o que vem do banco para TODAS as usinas (o mês a mês da meta e da disponibilidade, as normalizações do COS, a zeladoria
semanal, as tarefas das OS abertas, os chamados, os nomes dos equipamentos e a estrutura) é lido uma vez e guardado na
cópia de 5 min do Campo (`visao._ler`, a chave `comando_prontuarios`): a 1ª abertura fria leva uns 6 s, as seguintes
0,1 s. As OS de cada estado vêm da tela dona: `campo/manutencao.tarefas_por_usina` passou a dar as listas
(`os_verificacao`, `os_em_execucao`, `os_nao_iniciadas`) além das contagens, pela MESMA regra (a contagem é o tamanho
da lista). Nada aqui lê o Fracttal.

**As ações.** Criar OS abre um menu com cinco formas (Levi, 12/11/2026: "na parte de criar OS, vai ter as opções que é
possível hoje. Então, OS avulsa, OS de performance, OS de engenharia, inspeção de chamados, solicitação de OS. E aí o
ticket pode tirar o botão de ticket"): a lista é `prontuario_dados.CRIAR_OS`. **Quem usa o prontuário é quem DEMANDA**
(o alinhamento dele no mesmo dia: "a OS Performance seria mais o caminho para OS Creator Web Solicitação. Aí tem uma
abinha de performance, uma abinha de engenharia. Tendo em conta que quem está mexendo aí vai ser uma pessoa que vai
demandar coisas [...] Essa OS de performance tem string, tracker e outras coisas, quem cria [é] a performance"): por
isso a **OS de Performance** e a **OS de Engenharia** abrem a aba delas na Nova solicitação
(`/os/solicitacao/performance` e `/os/solicitacao/engenharia`, em que a OS vai direto para a equipe do setor), e não a
tela em que o próprio setor cria as OS dele (`/os/performance`, com os planos de string, tracker e inversor;
`/os/engenharia`). A **OS avulsa** (o "Criar OS do zero" de lá, `/os/tradicional`) e a **Solicitação de OS** ao PCM
(`/os/solicitacao`) abrem com a usina já escolhida (`?ativo=<o código da usina no cadastro>`, que é o do ativo dela no
Fracttal; `tradicional_web.sugestao`); as abas da Performance e da Engenharia e a **Inspeção de chamados**
(`/os/chamados/inspecao`, que pede o ativo pelo id do Fracttal) abrem sem a usina. **Tudo abre POR CIMA do prontuário** (13/11/2026, Levi:
"está jogando para uma aba nova do OS Creator, que não dá a opção de voltar para o prontuário da usina [...] Abre o
cardzão da OS, dando um blur de fundo, e aí quando a pessoa cria a OS, ela só pode fechar o card e já era"): o clique
abre a tela de criação numa janela com o fundo desfocado (`<dialog id="pu-os-jan">`, a janela das telas do OS Creator,
`cr-modal--chamado`), pela moldura do meio `/os/_nexus/criar?url=<a tela>&de=<o prontuário>` (`ponte.criar_os`,
`oscreator/criar_os.html`; só as telas de `ponte.CRIAR_POR_CIMA`, que o teste confere contra o `CRIAR_OS`). A tela vem com
`?janela=1`: sem o topo, e a ponte avisa quando a criação deu certo; criou sem falha, a janela fecha e o aviso aparece no
pé do prontuário; com falha (lote), a janela fica e a tela diz o que não saiu. Sem o login do Fracttal, a moldura diz como
entrar e volta ao prontuário. O botão do meio e o Ctrl abrem a tela numa aba, pelo href.

**A janela da usina: o dossiê e a conversa também por cima (13/11/2026).** Levi: "o dossiê para IA também tem que ser
daquela mesma forma [...] Pode abrir uma janelinha na frente, sobrepor uma tela. Não precisa ser algo que leva para um
link [...] tira totalmente a imersão da tela do prontuário"; e, da conversa: "A ideia é montar uma caixa de entrada, é
isso? Escolher o setor e tudo mais. Faça no mesmo modelo de janela. Janela acima, e aí faça algo bem versátil". As
páginas do Nexus não entram em moldura (o `base.html` foge dela), então a janela (`<dialog id="pu-jan">`) recebe um
PEDAÇO de página por `fetch` (`prontuario.js`): o dossiê pelo `?parcial=1` da rota dele (`comando/_dossie_corpo.html`,
o mesmo miolo da página, sem o título) e a conversa pela rota `/t/comando/conversa/usina/<id>/janela`
(`comando/_conversa_janela.html`). Desde 25/12/2026 ela se chama **Comentários** (Levi: "Botão de conversa, que demora pra
caramba pra carregar [...] eu acredito que sejam comentários, né?"): abre já no campo de escrever, é pedida quando o menu
Mais abre (e vale 1 minuto) e as abas só aparecem quando há demanda da usina ou no "Pedir a um setor". São três:
**Comentários** (o fio de sempre, com @ e as áreas), **Pedir a um setor** (a Nova demanda da Caixa, com a usina fixa e as OS dela: os campos moram em `comando/_demanda_nova.html` e o
script em `window.NexusDemandaNova`, do `comando/demandas.js`, os mesmos do diálogo da Caixa) e **Demandas da usina**
(as que a citam, das que a pessoa pode ver). O que se faz lá dentro fica lá: os formulários vão por trás e a resposta,
depois do 303, é a janela de novo, com o aviso (a conversa volta pelo `voltar`; a Nova demanda, pelo `?usina_jan=<id>`,
cai na aba das demandas). A rota da janela aberta sozinha no navegador leva à página da conversa. **A aba Pedir não monta
a Caixa de entrada** (01/12/2026, rodada 4 da Minha equipe; Levi: "poderia abrir mais rápido, já que é um processo interno
do Nexus"): o formulário sai de `demandas_tela.contexto_nova(livro)` (o que falta, o `novo_id` sempre novo, os temas com a
data do prazo numa cópia curta `_NOVA` por leitura do livro e dia, os limites e os anexos), e não mais do `contexto()`
inteiro (as listas das abas, os temas do setor e as usinas, que a janela não mostra); o livro vem do `demandas.copia()`
(a cópia do sino, que renova por trás; sem ela, `ler()`), e as demandas são decifradas UMA vez (eram duas). Medido no
cliente de teste com 400 demandas: a 1ª abertura de 316 para 168 ms, a quente de 58 para 40 ms (mediana de 20), 804 para
401 decifrações por janela. Teste: `tests/test_comando_demandas.py` (a janela), `tests/test_comando_dossie.py` (o dossiê
na janela) e `tests/test_campo_minha_equipe_rodada4_01_12.py` (a cópia curta e a lista uma vez só). O botão "Criar ticket" da 1ª versão
(os planos da Performance direto) saiu no mesmo dia. Relatório = o PDF do
cliente da Usinas 360° (`campo/relatorio_usina.py`), também pelo endereço do Comando
(`/t/comando/usinas/<id>/relatorio.pdf`, que chama a rota de lá), para quem tem o Comando e não a Visão do responsável.
A janela pergunta o mês e **o que entra** (Levi: "eu quero o relatório de forma profissional, que dê para editar os
campos que eu quero que apareça"): cada tema com os campos dele, todos marcados (a regra está em
`nexus/torres/campo/CLAUDE.md`, "Os campos do relatório").

**O que muda entre as duas portas** (`comando/_prontuario.html`, o `pu_na_aba`): na aba da Usinas 360° a página usa a
janela daquela tela (`cr-modal`, o `data-cr-painel`): o dia a dia da meta, do PR e da disponibilidade, os extintores e a
**decisão da PT** abrem por cima; no Comando, a PT esperando o De acordo leva à aba. O título é `h2` na aba (a tela já
tem o `h1`). O card da OS (`oscreator/card_os_abrir.html`) vem de quem inclui, uma vez só.

**O que a pessoa sem a tela não vê** (`prontuario_dados._pode`, a régua do portão, `setor_telas.pode`): sem tela do OS
Creator, sem o Criar OS; sem tela do Comando, sem a conversa; o "abrir" do pé de cada cartão só aparece
para quem abre a tela dele. As demandas são só as que a pessoa pode ver.

**O que o Nexus ainda NÃO tem, e por isso não está na página** (pedidos do mockup de Contratos, 12/11/2026): o
responsável de performance por usina; a saúde das strings e o PR por inversor (a geração por inversor está no banco, mas
nenhuma tela a lê; as correntes das strings só existem na moldura da plataforma); as OS concluídas em geral (o banco só
tem as abertas; as concluídas estão no Histórico de OS do OS Creator); as características da UFV (pediria um livro
novo no cadastro). Entram quando a fonte existir, cada uma pela tela dona.

**O ponto de atenção não conta em dobro (18/11/2026**, achado no dossiê da Mandaguaçu, Levi: "pode fazer todos os
consertos necessários!"): o Insight com o MESMO título de um ponto que a Visão do responsável ou o COS já apontou
(`prontuario.atencao`, pelo título sem acento, caixa nem ponto final: "1 extintor vencido" da Visão e da R07, "Sem ronda
há 42 dias" da Visão e da R11) não entra de novo. O ponto fica uma vez, na seção da tela dona, com o tom mais grave dos
dois e a ação do Insight no detalhe quando a Visão não trouxe detalhe. A frase do parecer e as Pendências do painel
contam assim (a Mandaguaçu dizia 11 pontos críticos onde eram 9). Prova: `tests/test_comando_dossie_consertos_18_11.py`.

**Prova.** `tests/test_comando_prontuario.py` (a conta do parecer, do painel e do cartão das OS; as OS de cada estado na
tela dona; as formas do Criar OS apontando para rotas que o OS Creator tem; o ligador geral ligando o código pela regra da casa; a página nas
duas portas, o relatório pelo Comando e o que a pessoa sem a tela não vê), `tests/test_campo_central_usina_0411.py` (a aba) e `tests/test_comando_usinas.py`. E a renderização com o
banco de produção, só leitura, pelo cliente de teste (12/11/2026: a Mandaguaçu com 55% da meta, PR 54,6% contra 73,2%,
disponibilidade 58,2%, 41 OS abertas = 8 não iniciadas + 2 em execução + 31 em verificação, 40 tarefas atrasadas em 9
OS; a Crateús 1 com 18% da meta; os mesmos números da Visão do responsável; tema escuro e claro; a página fechada com
1.463 px a 1.440 de largura).

## As demandas entre setores (12/11/2026)

Levi: "algo parecido com criação de chamados [...] os setores consigam conversar entre si sem ter que especificamente
criar um OS". Desenho aprovado depois de uma rodada de perguntas, com a prévia (`docs/mockups/demandas-entre-setores` no
repositório da plataforma): `docs/superpowers/specs/2026-11-12-demandas-entre-setores-design.md` e o plano em
`docs/superpowers/plans/2026-11-12-demandas-entre-setores.md`. O modelo é o dos times de serviço (Jira Service
Management, ServiceNow): catálogo de temas por setor com o prazo por tema, "respondida" separada de "concluída", a
conclusão sozinha e o vencido que sobe para o setor; no O&M, a demanda fica presa ao que o campo enxerga (a usina e a OS).

**O técnico de campo também recebe** (25/12/2026): não tem setor, então entra na Nova demanda como o setor virtual Técnicos de campo
(901), com os temas do setor de quem pede. As regras: `NOVA_DEMANDA.md`, "O técnico de campo como destinatário".

**Os temas padrão e a área Chamados (14/11/2026; `temas_padrao.py`).** Levi: "crie temas padrões para setores [...] o
que um supervisor solicitaria para o setor? O que o setor poderia solicitar para o supervisor [...] todas essas indicações
que o Nexus IA pode gerar, transformar em um tema [...] o setor da performance também tem chamados [...] ter a opção de
escolher o setor chamados, mas no back-end entender que é um setor de performance [...] E aí, mais ter temas separados".
- **`PADRAO`**: por setor do cadastro (o nome sem acento), a lista de temas com o prazo de partida. Alguns exemplos:
  - Engenharia: verificação de ativo, recorrência de falha, ajuste de proteção, parecer;
  - Performance: verificação de ativo, geração e PR, meta ou disponibilidade, relatório;
  - Chamados: acompanhamento de chamado, abertura de garantia, cobrança ao fabricante, peça ou RMA;
  - COS: chamado com a concessionária, religamento remoto, alarme, acompanhamento de parada;
  - também há listas para PCM, Manutenção, Segurança, Zeladoria, Supervisão Campo e Supervisor de Contrato.

  Cada setor muda o nome e o prazo dos seus depois.
- **A pré-análise de 15/11/2026** (Levi: "bota IA para fazer uma pré-análise de umas 5 usinas todas as ações que a IA
  sugerir ver como tema e aí a gente coloca como padrão"):
  - o diagnóstico do dia rodou na Linhares 1, Capitão Poço 100, Céu Azul, Mãe do Rio 100 e Santa Maria do Pará 100;
  - todo "Fazer" saiu com setor e tema;
  - o que ficou sem tema próprio virou 4 temas padrão novos: Chamados "Vincular OS ao chamado de garantia", Manutenção
    "Restabelecer a comunicação da usina", Segurança "Conferência de extintores" (diferente da recarga) e Zeladoria
    "Desobstrução de vala e drenagem";
  - os 4 foram gravados no banco: eram 33 temas e ficaram 37.
- **O botão "Criar os temas padrão"** fica na aba Temas do setor e só o administrador vê; ele diz quantos faltam.
  - Cria, numa gravação só, os que faltam em todos os setores (`demandas.criar_temas_padrao`).
  - O código de cada tema padrão é fixo (`codigo`): clicar de novo não duplica.
  - Um tema que o setor já criou à mão, com o mesmo nome, não ganha um gêmeo.
  - Na prática, criar depende do login de uma pessoa (Microsoft ou Fracttal); a senha de administrador não basta.
- **A área do setor** (`AREAS`, hoje só "Chamados" na Performance) fica no cifrado do tema, junto do nome (sem coluna
  nova).
  - Na Nova demanda, a área é mais uma escolha de setor ("Chamados"), com o valor `2:Chamados`. As pessoas são as da
    Performance, e os temas, só os da área.
  - `abrir` grava a demanda no setor (`para_setor_id` = 2) e exige o tema da área. O tema da área não vale no setor, e o
    do setor não vale na área.
  - Trocar o nome ou o prazo do tema não o tira da área.
  - **Quem recebe na área** (15/11/2026, Levi: "quando escolher o setor chamados, vai ficar filtrado só" as duas
    pessoas da garantia; `nexus/comando/areas.py`):
    - a aba Temas do setor tem "Quem recebe em Chamados", com as pessoas do setor para marcar; marca o próprio setor
      ou o administrador;
    - fica em `<NEXUS_DADOS>/demandas/areas.json`, só com códigos (HMAC do e-mail), sem nome;
    - com gente marcada, a Nova demanda mostra só ela (o `/pessoas` manda as `areas` de cada pessoa) e `abrir` recusa
      outra pessoa;
    - sem ninguém marcado, recebe o setor inteiro;
    - as duas pessoas da garantia o Levi marca na tela do servidor, porque o nome não vai para o repositório.
  - O "Solicitar" do diagnóstico do dia vai a "Chamados" nas garantias.
- **Na Nova demanda, as usinas vêm recolhidas** ("eu quero que fique recolhido [...] Tá muito grande"):
  - a lista abre quando a pessoa digita e mostra só o que bate;
  - as marcadas viram etiquetas embaixo da busca (o clique tira);
  - Esc recolhe;
  - a OS fica na mesma linha;
  - sem JavaScript, a lista fica aberta.

**A demanda do chamado de Garantias (24/11/2026).** A equipe de chamados pediu "um chatzinho com os supervisores" dentro
do chamado (no lugar do Teams, onde cinco chamados se misturavam no mesmo canal); o Levi recusou o chat solto ("como é que
a pessoa vai mandar? ... Tem que ter a opção de direcionar ... nova demanda") e aprovou no mockup a Nova demanda dentro
do chamado:
- o Raio X da OS de chamado tem o bloco **Demandas do chamado** (as demandas que citam a OS) e a **Nova demanda**
  (`demandas_tela.contexto_do_chamado`); o Enviar vai à rota de sempre com `?chamado=<nº>` e volta ao Raio X com o aviso;
- o clique na demanda abre na própria linha do chamado: a descrição, o andamento e os mesmos botões da Caixa para quem
  recebeu (Responder e finalizar, Pedir informação, Colocar em análise) e para quem pediu (Enviar a informação,
  Concluir, Devolver). O passo vai à rota de sempre com `?chamado=<nº>` e volta ao chamado com ela aberta
  (`?dm=<id>#dm-<id>`); quem não é parte vê quem responde e quem conclui, e o link "Ver na Caixa de entrada";
- já vêm escolhidos o setor **Supervisão Campo**, **o supervisor de campo da usina** (o Supervisor de Campo da região da
  usina no cadastro e, com a vaga aberta, o Responsável O&M da usina: em 24/11/2026 as 8 regiões estavam sem supervisor e
  nenhum chamado trazia ninguém; pelo responsável, 74 das 144 usinas; `_supervisor_da_usina`; a tela acha a pessoa na lista de quem tem setor pelo nome: o curto do cadastro dentro do completo do Fracttal)
  e o tema **"Acompanhamento de chamado"** (3 dias úteis, um tema padrão novo da Supervisão Campo, `TEMA_DO_CHAMADO`);
  a usina e a OS vão do chamado, fixas (a usina pelo retrato das OS abertas, `usina_da_os`);
- as listas são as digitáveis do Nexus (`lista-sugestoes.js`), Setor e Para quem lado a lado e do mesmo tamanho, o
  "Sugerido" na linha do Tema (Levi: "Tudo que tem a lista dê para digitar ... estilo grid, estilo Nexus");
- o cartão do quadro de Garantias diz a situação (`por_os`, pela cópia do sininho): aberta com o prazo, vencida ou
  respondida. Prova: `tests/test_garantias_demanda_chamado_24_11.py` e `tests/test_raio_x_garantias_11_11.py`.

**A Nova demanda em cada tela (28/11/2026).** O que cada botão de Nova demanda traz pronto (setor, pessoa, tema, usina,
OS) e as regras que valem em todas estão numa página só: `nexus/comando/NOVA_DEMANDA.md` (Levi: "vários setores terão esse
botão e a depender dos setores a demanda e setores selecionados são diferentes"). Botão novo numa tela entra lá.

**A demanda da ETM (25/11/2026).** A gaveta do caso de ETM (Performance › ETMs; até 03/12/2026, a gaveta da usina)
tem a Nova demanda, para a Performance passar a outra pessoa da Performance (Levi). Mesmo caminho da do chamado: o
formulário vai a `demandas/nova?etm=1` e `_no_chamado("etm", ...)` volta à tela ETMs com o aviso. A demanda que cita a
usina ou uma OS do caso aparece na linha do tempo do caso (`etm_tela.demandas_das`). O que a janela traz pronto mora em
`nexus/torres/performance/etm_tela.py` (`etm_usina_demanda`); ver o CLAUDE.md da torre Performance, seção "ETMs".

**As regras (todas do Levi):**
- A pessoa e o setor de quem recebe são obrigatórios; um setor só por demanda ("Esquece essa parte de indicar mais de um
  setor"). O setor vê o que todo mundo dele recebe (a aba "Do meu setor", com o filtro por pessoa e por tema).
- Cada setor monta os seus temas, cada um com o prazo em dias úteis (1 a 30; sem sábado, domingo e feriado nacional):
  a aba **Temas do setor** das demandas, na Caixa de entrada (`?dem=temas`; o administrador escolhe o setor, `&setor=`).
  O prazo da demanda é o do tema na hora em que foi aberta. Até 13/11/2026 era uma tela do menu (Comando → Temas do
  setor); o Levi pediu "mais uma aba do demanda entre setores [...] tira o tema do setor na barra lateral. Deixa dentro da
  caixa de entrada". O endereço `/t/comando/temas-do-setor` leva à aba, e o Salvar volta a ela (`_temas_na_caixa`).
  Na aba, só os temas (13/11/2026, Levi, com a foto: "não entendi porque tem insights e pedidos dentro do tema do setor,
  sendo que é algo que tem que ser focado no tema do setor"): os números do alto, os avisos dos insights e o bloco dos
  insights e pedidos levam `data-cx-fora-temas` (a página já vem com `hidden` em `?dem=temas`; o `demandas.js` esconde e
  mostra ao trocar de aba). No alto, o aviso de que os temas são só daquele setor (aparecem na Nova demanda só para quem
  escolhe o setor). O `#demandas` só entra no endereço com uma demanda aberta ou se já veio nele (25/12/2026): o
  `demandas.js` o punha na carga e a Caixa abria rolada, com o título fora da vista. A tabela tem as colunas e o cabeçalho centrados, menos o nome do tema (só o cabeçalho é centrado). Não
  há linha fantasma do tema novo: um "+" no último tema abre a linha (o "x" dela desiste); o setor sem tema nenhum já a
  vê aberta.
  Na tela, o campo do tema se chama `tema` e vai com `autocomplete="off"` (12/11/2026, Levi, com o print: "o campo que
  aparece quando vou digitar está mal formatado, conserte!"): chamado `nome`, o Edge abria por cima da tabela a lista do
  que já foi digitado em qualquer campo `nome` do Nexus (o nome da pessoa, "Chamados", "Administrador", "Responsável
  UFV", dos Acessos). A rota ainda aceita `nome` (a página que ficou aberta de antes). **Campo de texto novo num
  formulário do Nexus: nome próprio do que ele guarda e `autocomplete="off"` quando o histórico do navegador não ajuda.**
- A OS, as usinas e os anexos são opcionais. A OS tem de existir e ser de uma das usinas escolhidas (o retrato do
  Fracttal no banco, `nexus_os · fato_tarefa_os`: as abertas e em verificação), e abre o card do OS Creator ao clicar
  (`NexusOsCard.abrirFolio`). Os anexos seguem a regra das Sugestões (5 arquivos, 5 MB cada, 15 MB juntos, o conteúdo
  conferido pelo começo do arquivo), no disco do servidor em `demandas/<id>/`.
- Situações: Nova → Em análise → (Aguardando quem pediu ↔) → Finalizada (quem recebeu respondeu) → Concluída (o ok de quem
  pediu) ou Devolvida (com justificativa obrigatória; o prazo recomeça do dia da devolução). "Pedir informação" PARA o
  prazo até quem pediu responder: os dias úteis parados somam ao prazo. Finalizada sem o ok nem a devolução em 3 dias
  úteis vira "Concluída sozinha" (só na leitura, nada se grava).
- Quem faz cada passo: quem recebeu (em análise, pedir informação, responder); quem pediu (informar, concluir, devolver).
  O colega do setor vê e não responde no lugar (`demandas.PASSOS`).
- A lista: o nome de quem pediu, o setor dele, o título e as 6 primeiras palavras da descrição ("estilo Next, só que
  limpo"); o tema aparece uma vez só (Levi: "O tema está se repetindo no título e nas linhas de baixo"). O selo da
  esquerda é o prazo; o da direita, a situação.
- **A demanda abre na própria linha** (13/11/2026), e não numa coluna à direita: o Levi comparou as duas num protótipo
  ("Gostei mais dessa versão abrindo o drill up"). A 1ª versão em blocos grandes ele recusou com a foto ("Muito espaço
  vazio, não gostei do estilo proposto"), e as regras que ficaram são:
  - **Nada repete a linha** ("O nome [de quem pediu] aparece duas vezes sem necessidade"): quem pediu, a situação, o tema, o prazo e
    o título ficam só na linha; o andamento começa em "Aberta", sem o nome; o campo diz "quem pediu".
  - **A usina só no título, em verde:** a linha é "Nome e cargo" em cima e "Usina – Título" embaixo (`.dm-usina-t`).
  - **À direita, de cima para baixo: Responsável (o "Para"), "OS(s) atrelada(s)" e o Andamento** (Levi: "Responsável
    fica acima de em andamento"; "OS vira 'OS(s) atrelada(s)'"). Em "Que eu pedi" o Responsável some (a linha já diz
    "Para Fulano"; `data-aba` na seção).
  - **No meio das mensagens se atrela OS** (Levi: "no meio das mensagens as pessoas podem atrelar OSs"): os formulários
    com texto (responder, pedir informação, informar, devolver) têm o "Atrelar OS", com as OS do retrato das usinas da
    demanda (as abertas e em verificação), sem as já atreladas; a lista vem na 1ª vez que a demanda abre
    (`GET .../demandas/os`). A OS vai no passo, na coluna `os` no fim da `fato_evento_demanda` (vazia nos passos de
    antes); "OS(s) atrelada(s)" = a da abertura + as das mensagens, sem repetir; o andamento diz "Atrelou a OS N" no
    passo. Demanda sem usina não atrela (o campo não aparece; o servidor recusa); o passo sem texto não leva OS.
  - **Espaço pela metade e leitura em F:** o pedido e a resposta descem pela esquerda, alinhados com o título; o
    andamento fica à direita, atrás de um fio. Os botões ficam numa fileira só: "Colocar em análise" e "Concluir" são de
    outro formulário e entram nela pelo atributo `form` (o Concluir não pede a justificativa do Devolver).
  Uma aberta por vez; clicar de novo ou o Esc fecha; nada abre sozinho, só a do `?d=` (a volta de um passo). O detalhe vem
  uma vez só na página (`data-dm-guarda`), porque a mesma demanda pode estar em duas abas; o `demandas.js` o leva para
  baixo da linha.
- O sininho (bandeja, ao lado do botão do OS Creator): para quem recebeu, a nova, o prazo apertando (faltam 2 dias,
  falta 1, vence hoje), a vencida e a devolvida; para o setor de quem recebeu, a vencida ("Quem recebeu + todo o setor");
  para quem pediu, a respondida e o pedido de informação. A nova vence o prazo de 2 dias na ordem (a prévia mostrava
  "Nova demanda"). Só da cópia do livro (`demandas.copia`, 1 minuto, relida por trás): nenhuma página espera o banco.
  Desde 16/11/2026 a mesma bandeja traz as **contestações sem resposta** do setor (seção própria, "Abrir as
  contestações"; a regra em `nexus/contratos/CLAUDE.md`, "O aviso do topo"): a bandeja aparece por elas mesmo sem as
  chaves das demandas, e o número soma as duas.

**Os dados** (`nexus_demandas`, registrado no catálogo antes da 1ª gravação; o Nexus é a fonte, só acrescenta):
`dim_tema` (1 versão de 1 tema; vale a última por `tema_id`), `fato_demanda`, `fato_demanda_usina` e
`fato_evento_demanda` (com a `os` atrelada na mensagem, a coluna no fim desde 13/11/2026). Em claro só ids, códigos (`*_hmac`), setores, prazo, OS e datas; o nome do tema, o título, a
descrição, os textos dos passos, os nomes e os anexos só cifrados (o Cofre, amarrado à linha). O `novo_id` do formulário
torna o 2º envio (o duplo clique, o F5) inofensivo. O setor da pessoa vem das decisões de Base → Acessos → Pessoas e
setores (`setor_telas.setor_da_pessoa`), e não do `acesso()`, que só diz o setor com o portão por setor ligado.

**Os arquivos:** `demandas_regras.py` (o prazo, a situação e os avisos, sem Flask nem banco), `demandas.py` (a gravação,
a leitura decifrada, as três abas e os filtros), `../torres/comando/demandas_tela.py` (as rotas, debaixo de
`/t/comando/caixa-de-entrada/demandas/...` para herdar a Caixa, que é de todos), `templates/comando/_demandas.html` (o
bloco da Caixa), `_demanda_nova.html` (os campos da Nova demanda, um lugar só para a Caixa e a janela da conversa da
usina), `_temas_setor.html` (a aba dos temas; o contexto é o `temas_contexto()`), `static/comando/demandas.js` (aba, filtro e demanda aberta
sem recarregar; a pessoa e o tema pelo setor; as OS das usinas marcadas) e o CSS `dm-` no `comando.css`. O sininho é o
`_sino_demandas` da casca.

**A revisão independente de 12/11/2026 (antes de subir) deixou estas regras:** a pausada não dá "Vence hoje" nem entra no "Vencem até amanhã" (a vez é de quem pediu); a Nova demanda confere o tamanho ANTES de ler o corpo (`max_content_length`, como as Sugestões); a gravação que entrou no banco e respondeu com erro vale, com os anexos (só a que não entrou os leva embora); a leitura é conferida (`abas_conferidas`) e a que começou antes de uma gravação não fica na cópia (`_GERACAO`); só vale o passo de quem tem o papel dele (`passos_validos`: uma linha posta no banco por fora não muda a situação); a cifra da demanda amarra também o setor de quem recebe; o `?d=` só entra se tiver a forma do id; o tema novo leva `novo_id`. **A Caixa não lê o Fracttal ao abrir:** a lista de quem recebe (os nomes vêm do pessoal do Fracttal) chega ao abrir a Nova demanda (`GET .../demandas/pessoas`); a tela que lê o Fracttal sai da pré-carga e gasta a cota da empresa.

**A Caixa com menos peso na tela (13/11/2026).** Levi: "Me incomodando com a quantidade de informação na tela de uma
vez [...] abertas, vencer até amanhã, vencidas, finalizadas, concluídas, estão muito perto desse [...] para mim, o que eu
pedi do meu setor [...] Esse menções, pedido para você, com você, sem dono e com outra pessoa, poderia ocupar um pouco
menos de espaço". Ficou assim: os números do alto (Menções, Pedidos para você, Com você, Sem dono, Com outra pessoa)
viraram uma linha de fichas (`.cn-numeros.cx-numeros`); as abas das demandas (Para mim, Que eu pedi, Do meu setor, Temas
do setor) são maiores, com o fio embaixo; o filtro de situação vem abaixo delas, menor e com "Mostrar" na frente
(`.dm-faixa-r`). Na aba dos temas não há lista nem detalhe (`.dm--temas`). No mesmo pedido saíram do menu a Sala de comando
e o Kanban (só o lugar reservado; Levi: "remove a opção Kanban, que não tem nada. Então, sala de comando também. Pode
remover por hora"): voltam como `Tela` no `TORRE.telas` quando tiverem o que mostrar.

**Fora, por agora:** a demanda para mais de um setor; o e-mail; o painel de tempo de resposta por setor (os passos já
guardam o dia de cada um para medir).

Prova: `tests/test_comando_demandas.py` (o prazo, a pausa, a conclusão sozinha e os avisos com datas inventadas; o livro no
catálogo; o texto só cifrado; o duplo envio; a OS da usina; o papel e a vez; o anexo; as três abas; a Caixa para quem
recebe, quem pediu, o colega e quem não tem nada a ver; a Nova demanda pela tela; os passos pela tela; os Temas do setor;
o sininho).

**O Desligamento programado (05/12/2026; sugestão se43a2e7f3b1).** O pedido do PCM ao COS e a devolutiva com a data
confirmada e o protocolo da concessionária são a demanda de sempre, com o tema "Desligamento programado" (padrão do COS,
reconhecido pelo nome em `demandas.eh_desligamento`): na abertura, a usina e a data e a hora desejadas (futuras,
obrigatórias); no "Responder e finalizar", a data confirmada e o protocolo (obrigatórios; o texto fica opcional). Tudo no
cifrado, sem coluna nova (o protocolo guarda o zero da frente). Regras e telas em `NOVA_DEMANDA.md`, seção "Tema com
campos próprios"; prova em `tests/test_comando_desligamento_programado_05_12.py`.

## O dossiê da usina para a IA (12/11/2026)

Levi, 12/11/2026: "Monte o dossiê da usina inteira, para a gente usar com a IA futuramente, do jeito que uma IA possa ver
facilmente"; e "A ideia é a pessoa ir no prontuário da usina e perguntar [...] por que a usina está com baixa
performance, enfim, quais são os problemas dela, e já aparece. Então, use tudo que tem no prontuário da usina, tá? Todas
as informações de todos os setores".

**O que é.** O prontuário inteiro escrito em texto (Markdown), que o Nexus IA vai mandar junto da pergunta de quem
estiver no prontuário. `nexus/comando/dossie.py` (`montar(ctx, agora, com_pessoas=False)`) recebe o MESMO contexto da
página (`prontuario_dados.contexto`) e devolve `{"texto", "secoes", "caracteres", "palavras", "tokens_estimados"}`.
**Nada é calculado ali**: o número do dossiê é o da tela dona. Desde 13/11/2026 é o contexto do Nexus IA (a seção logo abaixo).

**O que os setores sabem e o prontuário ainda NÃO mostra entra por `extras`** (Levi, conferindo o dossiê no mesmo dia:
"tá indo o que a engenharia tá vendo [...] tá indo o que performance tá vendo, tá indo o que COS abriu, tá indo as PTs
pendentes, tá indo os extintores vencidos [...] tá indo alguma anotação de supervisão"). Faltavam duas coisas, e as duas
entraram: **a Engenharia** (os ativos com sinal na Confiabilidade com os números da gaveta de lá: falhas em 30 e em 7
dias, MTBF, MTTR e a disponibilidade do ativo, `responsaveis.ativos_da_usina`; os ativos em acompanhamento, com o
diagnóstico, a OS de análise e os comentários, `engenharia/acompanhamento.py`; e os relatórios de FMEA e de causa raiz,
`engenharia/fmea.py`) e **as observações do Responsável O&M** (`campo/observacao_responsavel.da_usina`, a "anotação de
supervisão"). Quem lê é a view (`torres/comando._extras_do_dossie`), cada fonte no `try` dela: a que não abre vai como
None, e o dossiê diz "sem leitura" e a lista na última seção (vazio é outra coisa: "nenhum"). Nenhuma lê o Fracttal.
**Ainda de fora, por não estarem no Nexus por usina:** os comentários dos analistas da Performance (ficam na plataforma)
e as observações escritas dentro de cada chamado de garantia (ficam no OS Creator); as contestações do cliente e a
programação da semana do PCM também não entram ainda.

**Onde se vê.** `/t/comando/usinas/<id>/dossie` (a página: o texto, o tamanho, Copiar e Baixar) e
`/t/comando/usinas/<id>/dossie.md` (o texto puro, `text/markdown`, sem cache; `?baixar=1` baixa). Abre para quem abre o
prontuário (é o mesmo dado); o atalho "Dossiê para a IA" no prontuário aparece só para o administrador, como o "Pergunte à IA".

**O dossiê pronto quando a pessoa pergunta (29/11/2026).** Levi: "Por que o Next está demorando tanto para montar o
dossiê? Sendo que já era para ele vir montado [...] Bora otimizar nosso tempo, sem perder qualidade". O dossiê **segue
montado na hora da pergunta** (é o "de agora"; o texto não fica guardado, e é por pessoa: as demandas são as que ela vê).
Montar o texto leva 0,3 a 0,8 s; a demora era das FONTES que não estavam prontas (medida inteira no `DESEMPENHO.md`, 29/11):
- **a fonte que serve a todas as usinas** (`_guardado_do_dossie`: a programação do PCM, os contratos) vencida volta NA
  HORA e se relê por trás (uma releitura por fonte, `_por_tras`); a que falha por trás deixa a cópia de antes. Sem cópia,
  ou com ela vencida há mais de `DOSSIE_FONTE_VELHA_S` (1 h), a pergunta espera. Era 3,6 s (até 14 s) na frente da pergunta;
- **o dossiê se monta antes da pergunta** pelo `dossie.md?aquecer=1` (monta e responde 204, sem o texto): o `ia.js`
  pede ao entrar na caixa de texto e de novo enquanto a pessoa digita, no máximo uma vez por minuto por caixa (o
  `data-ia-dossie-url`, só na caixa da usina; a da carteira não tem); o clique na usina do Painel monta o mesmo (o
  `/ia/insights`, que traz a frase e os ofensores); e a
  pré-carga depois de cada deploy o pede junto do prontuário da 1ª usina (`auth/pre_carga._prontuario_junto`). A
  pergunta, segundos depois, acha as fontes prontas;
- **não mexi** nas cópias de 1 e 2 min das telas donas (as decisões da Segurança, as atribuições, a Engenharia, a série
  do dia): são a regra delas ("quem acabou de gravar tem de ver"); custam ~1 s quando a pergunta passa de 1 min do aquecer.
Prova: `tests/test_comando_dossie_pronto_29_11.py`. **Fonte nova do dossiê que lê o livro de todas as usinas** entra pelo
`_guardado_do_dossie` (senão a releitura volta para a frente da pergunta).

**As regras do texto** (o que faz uma IA ler bem e errar menos; mexeu no formato, sobe a `VERSAO`):
- 16 seções, sempre na mesma ordem e com o mesmo título (`SECOES`): Identificação, Parecer e o que pede atenção,
  Performance (com o mês a mês e a geração de cada dia), COS, OS e manutenção, Engenharia, Equipamentos, Chamados de
  garantia, Rondas e zeladoria, Segurança, Insights, Anotações do responsável, Demandas e conversa, Linha do tempo,
  Composição, O que ficou de fora. Cada uma abre com a `Fonte:` (a tela do Nexus de onde o dado saiu), para a resposta
  citar de onde tirou;
- **o que falta está escrito**: "sem dado" (a fonte não tem o valor: não é zero), "sem leitura" (a fonte não respondeu;
  as OS sem leitura dizem "Não quer dizer zero", o COS sem leitura "Não quer dizer normal") e a última seção com as
  fontes que não abriram. Nenhuma seção fica em branco. É a regra "sem dado não se inventa" levada à IA: ela não pode ler
  a falta como "está tudo bem";
- a gravidade em palavras (crítico, atenção, em dia), a mesma cor da tela dona;
- nada do desenho da tela (largura de barra, coordenada de gráfico, classe de cor, endereço): o teste barra;
- **as pessoas pelo papel, sem o nome** (o padrão): o texto é feito para sair do Nexus, e nome de pessoa é dado pessoal.
  "Responsável O&M: definido" ou "não definido" fica, porque "ninguém cuida" é informação. O texto livre que alguém
  escreveu (a descrição da demanda, a última mensagem da conversa) vai como foi escrito. O cliente e o código da usina
  ficam: não são dado pessoal, e o código já traz o cliente. `com_pessoas=True` existe para quando o Levi decidir que os
  nomes podem ir; hoje nenhuma rota o usa. **A evidência do Insight que cita uma pessoa sai** (18/11/2026, conferindo o
  dossiê da Mandaguaçu a pedido do Levi: a regra R11, usina sem ronda, escreve "técnico da última: <nome>", e o nome ia
  ao provedor da IA): sem os nomes, `_insights` tira a evidência que começa pelo papel de uma pessoa (técnico,
  responsável, supervisor, gestor, solicitante, coordenador) e a que traz um nome conhecido do prontuário; as outras
  evidências e a ação ficam. Prova: `test_o_nome_na_evidencia_do_insight_nao_vai_a_ia`;
- **os consertos de 18/11/2026** (a conferência do dossiê da Mandaguaçu; `tests/test_comando_dossie_consertos_18_11.py`):
  as **luvas** "sem_verificacao" com uma verificação registrada saem "sem verificação há N dias" (a situação da
  Segurança vale para quem nunca verificou e para quem verificou há mais de 30 dias; o dossiê dizia "nunca verificadas
  na ronda; última verificação em 07/10"); e na seção dos **equipamentos** quem só tem tarefa de preventiva (sem
  corretiva, pausa nem chamado) sai da tabela para UMA linha, pelo nome, agrupado pelas OS, a partir de 5
  (`MIN_SO_PREVENTIVA`): eram 23 a 30 linhas repetindo as duas OS de preventiva, que a seção das OS já lista. O dossiê
  ficou 4 a 8% menor nas três usinas conferidas, sem perder nenhum número de OS. **O que NÃO foi cortado, de
  propósito:** a tabela "As N mais recentes" do COS (as instruções da IA citam a coluna "A geração parou") e os
  eventos do COS e dos chamados na linha do tempo (a ordem no tempo entre as fontes é o que ela dá). O dossiê não é o
  que pesa na espera da IA (17 a 30 mil caracteres): o que pesa é o pensamento do modelo e a resposta sem streaming;
- os tokens são ESTIMATIVA (4 caracteres por token): a conta exata só a API dá.

**O que aconteceu em cada parada** (14/11/2026, Levi: "Quando eu perguntei por que a usina caiu, a IA não conseguiu
dizer o motivo em si, só listou as OS. Eu quero que inclua no dossiê o que aconteceu no religamento"). Formato 2 do
dossiê (`VERSAO = 2`).
- A seção COS lista as paradas mais novas (até `MAX_RELATOS`, 12). Cada uma traz as **proteções que atuaram** e o
  **relato da Ronda COS**: a causa reconhecida, a proteção, os horários e se voltou pelo religamento remoto ou com a
  equipe no local.
- Os dois vêm das colunas `protecoes` e `relato_cliente`/`relato_continuacao` do `fato_normalizacao`, que já estavam no
  banco. O relato é montado por regra, sem texto livre e sem nome de pessoa (`cos/normalizacoes_banco.py`).
- Logo depois vem o resumo da tela **COS › Religamentos** por equipamento: quantas vezes, se repete ou é reincidente,
  remoto resolveu × foi a campo, a falha e as OS. Ele lê o Andamento da Ronda COS, que só o servidor tem. No PC, sai
  "sem leitura".
- As instruções do Nexus IA mandam usar o relato para o "por que caiu", dizendo que é a causa registrada pelo COS.
- Conferido em 14/11 na Céu Azul: a IA passou de listar as OS a dar a causa (subtensão 27 / concessionária, descarga
  atmosférica, comunicação).

**Seção nova no prontuário entra no dossiê no mesmo trabalho** (senão a IA responde sem ela): a função da seção, a linha
em `SECOES` e o teste. Prova: `tests/test_comando_dossie.py`.

## Nexus IA: a pergunta no prontuário (13/11/2026; `nexus/comando/ia.py`, `comando/_ia.html`, `static/comando/ia.js`)

Levi, 13/11/2026: "Do prontuário, eu quero que tenha um chat. Onde a pessoa possa fazer perguntas. Coisas do tipo, como
foi a performance no mês? Por que a usina caiu? Qual a tendência? E aí já responder. Ele já vai ter ali os dados na parte
de texto para IA [o dossiê] [...] a ideia é a IA só dar uma resposta. Teste com várias IAs. Tal como Sonnet, Opus,
Gemini, Groq, Grok [...] Qualquer IA que dê para puxar a API para fazermos o teste."

- **Onde (desde 25/12/2026): o robô suspenso no canto inferior direito** (Levi: "poderia ser um robozinho que fica ali
  suspenso ao lado inferior direito, que nem é na parte de comando contratos [...] ocuparia menos espaço"). Antes (de
  16/11) era uma caixa na própria tela, embaixo do Insights.
  - O clique abre a janela (`robo-ia.js`), que pede o pedaço `/t/campo/usinas/<id>/ia?parcial=1&chat=1`
    (`comando/_ia_janela.html`) e o liga ao `ia.js`, o mesmo motor da caixa. Fechar só esconde: a conversa fica até sair da
    página ou até o "Nova conversa".
  - No "...": Pensar mais (liga o Pensamento), Nova conversa e, para o administrador, o uso do mês.
  - O balão "Dúvida sobre a usina?" convida uma vez por sessão (`nexus-robo-usina`); no celular ele não aparece, porque
    taparia o texto, e a janela toma a tela inteira.
  - O estilo (`cia-*`) mora no `comando.css` e é o MESMO do robô de Comando › Contratos: mexeu nele, olhe as duas telas.
  - **O Painel da Visão do responsável usa o mesmo robô** (`comando/_robo.html`), com a usina clicada
    (`NexusRobo.usina`); trocar de usina começa outra conversa.
  - **A caixa solta da usina** (`?parcial=1`, sem `chat`) segue na rota, sem tela que a use; sem `parcial`, a rota dá a
    página inteira. A do alto da lista de usinas é outra, a da carteira (`usinas/ia`), e segue embutida.
  - **Para todos** (Levi: "libera para todos"): a caixa, a pergunta e a demanda abrem para quem abre o prontuário (antes
    só administrador). O "Dossiê para a IA" segue só para o administrador, e o teto do mês vale para todos.
- **O que vai para a IA:** as instruções (`INSTRUCOES`: responder só pelo dossiê, número com unidade e período, citar a
  seção "(§3)", "o dossiê não traz isso" em vez de inventar, hipótese escrita como hipótese, "sem dado" não é zero, o
  mês corrente é parcial, até 180 palavras, sem emojis) e o dossiê de AGORA, inteiro (`_dossie`, o mesmo da tela "Dossiê
  para a IA", sem o nome das pessoas). Mais as 3 últimas perguntas e respostas (a de seguimento: "e no mês passado?").
  Nada de quem pergunta vai ao provedor. A IA só responde: não grava, não abre OS, não usa ferramenta.
- **Os modelos** (`MODELOS_PADRAO`): da Anthropic, **o Claude Sonnet 5.6 na pergunta e o Haiku 5.5 no Insights**
  (25/12/2026, Levi: "pode mudar aí a padrão para Sonnet. Sonnet 5.6"; e, com a conta de que as 147 usinas por noite nele
  dariam uns US$ 145 por mês: "a da madrugada fica com Haiku, e se a pessoa fizer alguma pergunta, vai para o Sonnet"). De
  18/11 a 25/12 era só o Haiku. A pergunta usa o `ia.padrao`; o Insights (da noite, do dia e do mês fechado), o
  `diagnostico.modelo` (`MODELO_DO_INSIGHT`). O Opus volta pelo `NEXUS_IA_MODELOS`.
  - **O Sonnet 5.6 sempre pensa**: o `thinking: disabled` volta 400. Na Busca ele vai no esforço `low`, sem o `thinking`;
    no Pensamento, no `medium` (`_SEMPRE_PENSAM`, `ESFORCO`). A releitura do cache custa 5% da entrada (`Modelo.cache`; no
    Haiku, 10%). A recusa por engano cai num modelo de reserva no servidor (`_COM_RESERVA`, `_RESERVA`), com e sem fluxo.
  - O Haiku vai pelo SDK `anthropic`, com o dossiê num bloco com cache, **esforço `medium`** (`ESFORCO`, o padrão dele;
    foi `high` por algumas horas em 18/11/2026 e voltou no mesmo dia: Levi, achando a resposta lenta, "bote no potência
    média") e `max_tokens` 16.000 (`MAX_SAIDA_ANTHROPIC`: o pensamento conta dentro). Ele não tem a reserva da
    Anthropic para a recusa.
  - **O texto aparece enquanto o Haiku escreve** (18/11/2026, Levi, com a linha "17,1 s · 16 → 2.231 tokens" numa
    pergunta simples: "demorou muito"; à pergunta "Quer que o texto apareça enquanto a IA escreve?": "Sim"). A resposta
    não fica mais rápida; a tela é que para de esperar por ela inteira. Como funciona:
    - A rota `POST /t/campo/usinas/<id>/ia/perguntar/fluxo` recebe o mesmo pedido da de sempre e responde
      `text/event-stream`, uma linha `data: {json}` por evento, com `t`: `inicio` (dossiê montado, pergunta enviada),
      `pensando`, `texto` (o trecho em `d`) e `fim` (o MESMO JSON da rota de sempre). A recusa (400, 403, 404) e o pedido
      de relatório voltam em JSON, iguais. A conferência do pedido e o fecho são comuns às duas rotas (`_ia_pedido`,
      `_ia_fecho`).
    - `IA.perguntar_em_fluxo` só dá texto ao vivo com UM modelo da Anthropic marcado, com chave e dentro do teto do
      mês (o Sonnet também, pelo `cli.beta.messages.stream`). Outro provedor, o modo de comparar e o teto atingido: só o
      `fim`, pelo `perguntar`. A caixa da carteira não tem a rota (o template só põe
      `data-ia-fluxo-url` na da usina).
    - **O bloco `<acoes>` nunca aparece ao vivo** (`_AoVivo` corta nele e segura o "<ac" até saber o que é). O texto ao
      vivo é o cru do modelo; o definitivo (citações limpas, OS clicáveis, ações, números conferidos, custo) vem no
      `fim`, e a tela troca o cartão. Mexeu no acabamento da resposta: é no `_acabar`, que vale com e sem fluxo.
    - **O Haiku que falha, antes ou no meio do texto, vai às grátis** (`_pago_as_gratis`, a mesma do `perguntar`): o
      `fim` traz a resposta delas com o motivo, e a tela troca o que já tinha aparecido.
    - **O teto do tempo (`TEMPO_TOTAL_S`) vale para o primeiro texto** e, depois dele, para o intervalo entre um trecho
      e o próximo. A chamada roda numa thread à parte e os eventos chegam por uma fila (é o que deixa o teto valer).
    - **A tela fechada no meio ainda registra o gasto:** a rota termina de ler a resposta por trás (`finally` do
      gerador), porque a Anthropic cobra por ela, e é do registro que sai o gasto que para o pago no teto.
    - Na tela (`ia.js`): o corpo é lido em pedaços (`lerFluxo`), o cartão ao vivo é desenhado pelo mesmo `texto()` do
      definitivo (escapa tudo antes) a cada 60 ms **por tempo, não por quadro** (com a aba em segundo plano o navegador
      para os quadros). Navegador sem leitura em pedaços, ou resposta que não é fluxo: o caminho de sempre.
    - **Como provar:** `tests/test_comando_ia_fluxo_18_11.py` (o SDK é um dublê). O transporte foi conferido em
      18/11 com o waitress de verdade e um dublê lento: 1º trecho em 1,8 s e um a cada 0,12 s, como o dublê mandava.
      Atrás do Caddy o `text/event-stream` não é juntado (e a rota manda `X-Accel-Buffering: no`).
  - **Busca ou Pensamento** (18/11/2026, Levi: "pode ter a opção Busca/Pensamento. O botão fica no busca mas se a
    pessoa quiser que pense ela ativa o pensamento"). Na pergunta de 17,1 s, cerca de 1.800 dos 2.231 tokens de saída
    eram o rascunho que o Haiku faz antes de responder. Como funciona:
    - A caixa (a da usina e a da carteira) tem os dois botões ao lado do Perguntar, com **Busca marcado**. O marcado vai
      no JSON da pergunta (`modo`); só `"pensamento"` faz pensar, e sem o campo ou com outro valor vale Busca
      (`_ia_pensar`, nas três rotas da pergunta).
    - Em Busca, o pedido do Haiku leva `thinking: {"type": "disabled"}` e `max_tokens` `MAX_SAIDA` (o do Sonnet, só o
      esforço `low`: ver "Os modelos"); em Pensamento, vai como antes. O esforço (`ESFORCO`) e o bloco do dossiê não mudam, então o cache do dossiê vale nos dois modos.
    - **Só o Claude tem os dois modos.** Sem a chave da Anthropic os botões não aparecem; nos outros provedores o
      `pensar` não muda nada.
    - **Quem não diz o modo segue pensando** (`pensar=True` é o padrão do `perguntar` e do `responder`). **O diagnóstico
      do dia diz Busca** (`diagnostico.PENSAR = False`; 18/11/2026, Levi: "diagnóstico em busca, rode alguns diagnósticos e
      bata os dados para ver se a informação está confiável"): a 1ª abertura do dia levava 40 s com pensamento.
    - A resposta do Claude traz `modo` ("busca" ou "pensamento"), o pé do cartão diz "com pensamento", e o registro do
      mês guarda o modo (para comparar o tempo dos dois).
    - **A recusa do `thinking: disabled` não derruba a pergunta:** o parâmetro não pôde ser provado contra a API de
      verdade (a chave só existe no servidor). Se a Anthropic responder 400 falando de `thinking`, o pedido é refeito
      sem ele (`_recusou_o_sem_pensamento`), a resposta vem com `modo: "pensamento"` e o log avisa. Sem isso, o modo
      padrão da tela cairia toda vez nas grátis.
    - **Como provar:** `tests/test_comando_ia_modo_18_11.py`. No servidor: a mesma pergunta nos dois modos, e o pé do
      cartão mostra o tempo, os tokens de saída e o "com pensamento".
  - Os grátis: o Nemotron pelo OpenRouter e pela NVIDIA, o Gemini Flash-Lite e o GPT-OSS 120B no Groq.
  - **A chave da Anthropic se cola na tela** (18/11/2026, Levi: "onde devo colar?"): Base › Chaves das fontes › IA, a
    vaga da Anthropic (`VAGAS["anthropic"]`, cifrada; a da tela vence a `ANTHROPIC_API_KEY` do .env). O Salvar confere
    pelas fichas do Sonnet 5.6 e do Haiku 5.5 na API de modelos (`chaves._conferir_anthropic`, sem gastar crédito).
  - **Com a chave, o Sonnet vem marcado** na pergunta (`PREFERIDOS` começa por ele). **As grátis ficam de reserva:** o
    Claude que não responde (sem crédito, a conta responde 400 "credit balance"; chave recusada; limite; rede; recusa; vazio) passa a
    pergunta às grátis (`TROCA_GRATIS`), e a resposta diz por quê.
  - A chave dos outros provedores segue no `.env` do servidor (`GEMINI_API_KEY`, `XAI_API_KEY`, `GROQ_API_KEY`) ou na
    tela (as 3 do OpenRouter); sem ela o modelo aparece "sem chave" e não é chamado. **Os nomes
  dos modelos mudam todo mês:** `NEXUS_IA_MODELOS` (JSON) troca a lista sem deploy, e o erro de "modelo não existe"
  lista os que o provedor tem para a chave (`listar_modelos`). Os preços da Anthropic são da tabela dela; os outros são
  de referência (sites de terceiros, out-nov/2026), marcados "(ref.)": servem para comparar.
- **Comparar:** marcar mais de um modelo faz a mesma pergunta a todos, em paralelo, e as respostas saem lado a lado,
  cada uma com o tempo, os tokens, o custo estimado e **quantos números da resposta estão no dossiê**
  (`numeros_conferidos`: conta número com casa decimal ou a partir de 32, sem as citações "§3", as datas e o ano; o que
  não está no dossiê é cálculo da IA ou invenção, e é por ali que se confere).
- **Teto e registro:** `NEXUS_IA_TETO_USD` (**padrão US$ 30** desde 25/12/2026, Levi: "Aumenta o gasto, se você puder, para
  $30 por mês ali no geral"; era 12, de 19/11) por mês. Só os pagos somam (a grátis custa 0), então é o teto do Claude. A
  conta de 25/12, pelo registro: o Haiku da noite, US$ 7,5 a 8 por mês; a pergunta no Sonnet, US$ 0,054 na 1ª de verdade (12,2 s,
  1.278 tokens de saída); com umas 80 por mês, uns US$ 4. **Passou, o pago para e as
  grátis respondem** (`pago_liberado`, `perguntar`): a pergunta não é recusada, o Claude não vem marcado, e a resposta diz
  que o teto foi atingido. É uma conta estimada pelos tokens (preço da tabela); o limite garantido é o da conta da
  Anthropic (crédito pré-pago, sem recarga automática). Cada
  resposta vai para `<NEXUS_DADOS>/ia/perguntas-AAAA-MM.jsonl` (usina, modelo, pergunta, resposta, tempo, tokens, custo,
  o HMAC de quem perguntou): é o material da comparação e a conta do teto. Teste sem `NEXUS_DADOS` não grava.
- **O painel de uso** (18/11/2026; `ia.uso`, `/t/campo/usinas/ia/uso`, `comando/ia_uso.html`): só o administrador
  abre (o link fica no "i" da caixa). Lê o registro do mês e mostra só contas: o gasto contra o teto, a projeção do mês
  (o gasto até hoje no ritmo dos dias que passaram) e as respostas por origem (pergunta na usina, na carteira,
  diagnóstico do dia, diagnóstico do mês), por modo (Busca, Pensamento), por modelo e por dia, com as falhas do mês.
  Não mostra o texto das perguntas nem quem perguntou. O caso: o gasto e o tempo só apareciam no rodapé de cada
  cartão, e não dava para saber quanto do teto o diagnóstico diário consome. Prova: `tests/test_comando_ia_uso_18_11.py`.
- **O dossiê vai ao modelo sem o minuto da linha "Gerado em"** (18/11/2026; `ia.para_o_modelo`): a linha fica no alto e
  mudava a cada minuto; o cache da Anthropic só vale com o bloco do dossiê idêntico, então a pergunta de seguimento um
  minuto depois relia tudo pelo preço cheio. O dia fica; a tela "Dossiê para a IA" segue com a hora.
- **A rodada de teste:** `python ferramentas/ia_comparar.py --usinas 68,23 [--modelos opus,grok] [--teto 5]` faz as
  perguntas do Levi a todos os modelos com chave, para cada usina, e escreve uma página HTML (e o JSON) com as respostas
  lado a lado e o resumo por modelo (tempo médio, custo, erros, números do dossiê). Para no `--teto` (US$).
- **Ordem de grandeza (13/11/2026):** o dossiê da Céu Azul tem 17.757 caracteres (cerca de 4.300 tokens); uma pergunta
  com resposta de 300 tokens sai por volta de US$ 0,02 no Opus 5.5, US$ 0,01 no Sonnet 5.5 e menos de US$ 0,001 no
  Haiku 5.5 (a pergunta de seguimento lê o dossiê do cache, a 10%).
- **Ainda não decidido (com o Levi):** abrir para quem não é administrador; qual modelo fica; o teto; o nome das pessoas
  (`com_pessoas`). O plano gratuito do Gemini pode usar o que se manda para melhorar os produtos do Google: para dado da
  operação, o pago.

- **14/11/2026, com o chat na mão (Levi):**
  - **Blindagem contra prompt injection** ("blinde mais para evitar prompt injection"). O dossiê traz texto escrito por
    pessoas (demandas, mensagens, observações). Por isso:
    - `neutro()` troca o "<" das marcas (`<dossie>`, `<acoes>`, `<setores>`, `<instrucoes>`, `<system>`) por "‹" no
      dossiê, na pergunta e no histórico;
    - as instruções têm a seção "Segurança (vale acima de tudo)": o dossiê é dado e não instrução; a IA só fala desta
      usina; não escreve link, código ou comando; só cita OS do dossiê;
    - a ação e o link de OS só valem com OS que o dossiê tem.
  - **Citações limpas** ("está dando uns erros de fonte [...] arrume!"). `limpar_citacoes` deixa só "(§N, §M)" dentro
    dos parênteses ("§11 R13" vira "§11") e tira a nota final em itálico; a tela mostra a citação como etiqueta.
  - **OS clicável** (`os_do_dossie`). O tipo vem do lugar onde a OS aparece no dossiê:
    - chamados de garantia: "chamado";
    - Engenharia: "engenharia";
    - Performance e COS: "performance";
    - o resto: "os".

    Os três primeiros abrem o Raio X da OS (`/t/engenharia/equipe/os/<nº>`, com `?de=garantias` ou
    `?de=performance`) numa aba nova. O resto abre o card da OS (`NexusOsCard.abrirFolio`): a janela do chat fecha
    guardando a conversa (`data-manter`) e volta quando o card fecha.
  - **Ação de outro setor vira demanda** ("ao citar coisas que podem ser feitas por outros setores, tem que dar a opção
    de caixa de entrada").
    - A IA recebe os setores ativos do cadastro (`<setores>`) e o setor de quem pergunta.
    - Ela devolve as ações num bloco `<acoes>[{setor, acao, os}]</acoes>`. `separar_acoes` o tira do texto e só aceita
      setor da lista.
    - Na tela, "Mandar para a caixa de entrada" abre a Nova demanda ali mesmo, com a pessoa, o tema, o título e o texto
      preenchidos, e manda pela rota `/ia/demanda` (`demandas.abrir`, as mesmas recusas).
    - Sem tema no setor (em 14/11 nenhum setor tinha criado tema), o botão diz que o setor cria em Caixa de entrada ›
      Temas do setor. Sem as pessoas (o PC sem a credencial do Fracttal), diz que não leu.
  - **Pedido de relatório** ("se eu pedisse um relatório já baixa um automático [...] se eu pedir só chamado vem filtrado
    só chamado"). `pedido_de_relatorio` reconhece o pedido no Nexus, sem gastar pedido da IA, e devolve o endereço do
    PDF do prontuário (`/relatorio.pdf?mes=&tema=`):
    - os temas vêm pelas palavras (chamado/garantia, religamento/desligamento/parada/queda, performance/geração,
      ronda/limpeza, manutenção/OS);
    - o mês vem pelo nome, por "este mês" ou "mês passado"; sem nada disso, é o mês fechado anterior;
    - a tela baixa o PDF sozinha.

- **14/11/2026 à tarde, cinco pedidos do Levi (com a resposta dos "últimos desligamentos" da Capitão Poço 100):**
  - **A conclusão primeiro** ("a pessoa começa com a conclusão e ela vê o porquê [...] um diagnóstico baseado em dados").
    As instruções mandam abrir pelo diagnóstico (o que aconteceu e por quê), nunca por uma introdução, e só depois os
    tópicos com os dados (até 6).
  - **Recorrência vira ação da Engenharia** ("esse alarme está repetindo muito, seria importante ele abrir a opção de ou
    criar um OS para engenharia ou mandar uma mensagem por caixa de entrada"). Alarme, proteção ou desligamento que se
    repete 3 vezes ou mais em 30 dias no dossiê gera uma ação para a Engenharia, com a OS mais recente.
  - **Criar OS ao lado da caixa de entrada** ("chamados não vai dar para criar OS, porque quem cria OS para os chamados é
    o técnico [...] para engenharia dá, para performance dá"). A ação de Engenharia ou de Performance ganha, à esquerda
    do "Mandar para a caixa de entrada", o "Criar OS de Engenharia" / "Criar OS de Performance".
    - Os endereços são os do Criar OS do prontuário (`prontuario_dados.CRIAR_OS`, por `_ia_criar_os`), num JSON da
      janela (`data-ia-criar-os`).
    - Dentro do prontuário, o clique abre o OS Creator por cima (o `[data-pu-criar]` de sempre); fora, noutra aba.
    - Os outros setores ficam só com a caixa de entrada.
  - **Perguntas sugeridas no alto, lado a lado** ("se não couber na linha, quebra a linha e continua [...] que ficassem as
    perguntas sugeridas ainda em cima"). Saíram do "vazio" para cima da conversa e ficam depois da primeira pergunta.
  - **A troca entre as grátis, no lugar de várias contas.** O Levi perguntou se podia criar 3 ou 4 contas do OpenRouter
    para trocar quando uma estourasse a cota. Os termos do OpenRouter proíbem (seção 7, item 3: criar várias contas
    "for purposes of bypassing or circumventing use limits"). No lugar:
    - com UM modelo grátis pedido, se ele bate o limite do dia, a pergunta vai à próxima grátis com chave
      (`TROCA_GRATIS`: Nemotron, Gemini Flash-Lite, GPT-OSS);
    - o cartão diz quem respondeu e por quê (`troca`);
    - no modo de comparar não há troca.

    O caminho permitido para mais pedidos é o próprio OpenRouter: US$ 10 de crédito sobem o limite dos `:free` de 50
    para 1.000 por dia. Não há prazo fixo para o Nemotron grátis: o OpenRouter e o dono do modelo (NVIDIA) tiram ou
    mudam o modelo quando quiserem (termos, seções 1 e 9). A chave tem a validade marcada na criação (`expires_at`).

Prova: `tests/test_comando_ia.py` (cada provedor no formato dele, com dublês; a rota, o teto, o registro, a rodada; a
troca entre as grátis; o Criar OS e as sugestões na janela).

- **As chaves pela tela, 3 vagas do OpenRouter (14/11/2026):** "Cria um campo no nexus chamado de IA [...] BOTE SLOTS
  PARA 3 CHAVES [...] Aí boto a chave e já vou usando"; depois, "troca as keys da nvidea pelo do openrouter mesmo! aí
  fica 3".
  - As chaves ficam em Base › Chaves das fontes › IA, com o rodízio. As regras estão no `nexus/casca/CLAUDE.md`,
    seção Chaves do Nexus.
  - Com uma chave lá, o servidor responde sem a T.I. A da tela vence a `OPENROUTER_API_KEY` do .env.
  - O provedor `nvidia` (`integrate.api.nvidia.com/v1`) e o modelo `nemotron-nvidia` ficaram no código: valem só com a
    `NVIDIA_API_KEY` do .env, e aí vão primeiro (`PREFERIDOS`). Sem ela, o Nemotron vai pelo OpenRouter.
- **14/11/2026 à noite (Levi):**
  - O botão virou **"Pergunte à Nexus IA"**.
  - **Os modelos ficam escondidos no "i"**, no canto da janela ("pode esconder os modelos da IA. Bora usar como padrão
    esse Nemotron 3 Ultra [...] escondido em algum canto [...] na exclamação"). O "i" diz quem responde e, dentro dele,
    dá para marcar outros modelos e comparar.
    - O modelo marcado é o `NEXUS_IA_PADRAO` (padrão `nemotron`), se ele tem chave; senão, o primeiro com chave
      (`ia.padrao`).
    - O Nemotron 3 Ultra entrou no OpenRouter em 04/06/2026.
  - **O relatório do tema da conversa** ("Quando responder temas relacionados diretamente a setores [...] baixar
    relatório de religamento, de COS, de performance"): embaixo da resposta vem "Baixar relatório de ..." com o PDF do
    prontuário só daquele tema (`temas_da_conversa`).
    - O tema vem pela pergunta. Sem tema nela, vale o tema que a resposta cita 2 vezes ou mais. O "os" não conta: é
      artigo ou OS de qualquer tema.
    - O COS e as normalizações levam ao tema Paradas e religamentos.
    - O mês é o que a pergunta cita; sem isso, o mês corrente (`mes_da_conversa`).
    - Ainda não há um tema de Engenharia no PDF.

- **Outro consumidor da cota grátis: o resumo do caso de ETM** (06/12/2026, Levi: "Tem como usar o Nometron [Nemotron],
  de forma gratuita, para rodar esses resumos de ETM?"; `nexus/performance/etm/resumo.py`, regra em
  `nexus/torres/performance/CLAUDE.md`, "O Resumo do caso"). Ele chama o `ia.perguntar` com as instruções e o pedido
  dele (`instrucoes=`, `pensar=False`), só no clique do botão da gaveta (abrir a gaveta nunca chama a IA), um por caso e
  por versão do caso (guardado em `<NEXUS_DADOS>/ia/resumos_etm/`). **Só grátis**: o `NEXUS_IA_RESUMO_ETM_MODELO` ou o
  critério do diagnóstico (`diagnostico.modelo`), mas o pago (o Claude, com a chave da Anthropic) e o
  sem chave dão lugar ao 1º da `TROCA_GRATIS` com chave; a resposta que viesse de um pago é descartada. Divide com o chat
  os 20 pedidos por minuto e os 50 por dia do Nemotron grátis no OpenRouter; o registro do mês o conta à parte
  (`_ORIGENS`: "Resumo do caso de ETM", a pergunta `[resumo do caso de ETM]`), com o código (HMAC) de quem clicou, o
  mesmo do chat. O erro de limite (402/429) da resposta leva o `limite` (`ia.tipo_do_limite`, pelo `detalhe` que o
  `_erro_http` guarda: "dia" para o "free-models-per-day", "minuto", "credito" ou ""), e o resumo só promete as 21h
  no do dia (revisão da parte B da rodada 4, 07/12/2026: o `_acabar` jogava o `detalhe` fora). Mudou o `perguntar`, a
  troca, o `_erro_http` ou o `neutro`: o resumo é mais um que depende deles (prova:
  `tests/test_performance_etm_casos_resumo.py`).

## A Nexus IA da carteira, no alto do Comando › Usinas (16/11/2026; `nexus/comando/carteira_ia.py`)

Retorno do time: "Eu queria a IA fora do ambiente da usina. Por exemplo... Agora eu quero ver todos os chamados em aberto
e correlacionar com as usinas com baixa disponibilidade e performance". Levi, com o esboço na mão
(`docs/mockups/nexus-ia-carteira-e-caixa` da plataforma): "libera para todos e só no Comando › Usinas, pode construir".

- **Onde:** só no Comando › Usinas, no alto da lista, como a caixa do prontuário (o mesmo `_ia.html`, com `ia_base` e
  `ia_sobre`). O `comando-usinas.js` pede o pedaço `/t/comando/usinas/ia`.
- **O dossiê da carteira** (`carteira_ia.montar`):
  - uma linha por usina com o que as telas donas contam: meta e PR do mês, a disponibilidade do mês e a do anterior, os
    desligamentos do mês (a geração parou) e os sem a geração parar, as OS abertas, as atrasadas e as urgentes não
    iniciadas, os chamados abertos (o mais antigo e os fabricantes), os insights, as pendências e o estado do COS;
  - mais a lista de todos os chamados de garantia abertos;
  - as fontes são as mesmas cópias de 5 min da lista e do prontuário (`_carteira_ia`);
  - **sem o nome das pessoas**, nem responsáveis nem técnicos: a pergunta vai a um provedor de fora;
  - o administrador lê o texto em `/t/comando/usinas/dossie-da-carteira.md`.
- **As instruções** são as da carteira (`carteira_ia.INSTRUCOES`, que vão no lugar das da usina por `instrucoes=` do
  `ia.perguntar`):
  - a conclusão primeiro;
  - a lista de usinas em TÓPICOS, nunca em tabela (19/11/2026, Levi: "não gostei que essas respostas prontas trazem
    tabelas [...] parece algo montado e não algo inteligente [...] eu quero respostas em texto, listadinho, bonitinho"):
    um tópico por usina, o nome exato em negrito no começo e os números numa frase, até 10; vale também para a IA do
    prontuário (`ia.INSTRUCOES`);
  - quando a pergunta diz "baixa" sem número, a IA escolhe um corte e diz qual foi;
  - o número que não fecha com os outros da mesma usina é dado a conferir;
  - as mesmas regras de OS, garantia e concessionária do prontuário.
- **A resposta:**
  - cada usina citada vira link do prontuário, noutra aba (`r.usinas`, conferido no dossiê);
  - se a IA ainda assim escrever uma tabela, a tela a mostra e ela baixa para o Excel (CSV com ";" e BOM);
  - a ação para outro setor leva as usinas dela (`usinas_ids`: os nomes do dossiê e a usina da OS do chamado) e sai
    pela mesma Nova demanda (`/t/comando/usinas/ia/demanda`), só com usinas da lista.
- **Medido em 16/11/2026** (o banco de produção lido do PC): 144 usinas e 272 chamados abertos em 73 delas. O tamanho do
  dossiê está no `tokens_estimados`.

- **Mais rápida e certa** (16/11/2026, no ar o mesmo dia; Levi: "NÃO TÁ MASSA" e "e a demora pai"):
  - **O que se viu no servidor:** o Nemotron grátis voltou vazio depois de 146,8 s. O servidor só tem as chaves do
    OpenRouter, então não havia para onde trocar.
  - **O que se mediu no mesmo dia:**
    - a IA grátis levou de 54 a 150 s;
    - ela errou a conta: a STI com 52 chamados, eram 102; a Sungrow com 23 e depois 28, eram 39;
    - sem o "pensamento" ela responde em 16 s, mas pôs na lista usina sem chamado.
  - **As cinco perguntas sugeridas saem prontas, contadas pelo Nexus, sem IA** (`carteira_ia.resposta_pronta`), em
    0,5 s e certas:
    - chamados × disponibilidade: as usinas com chamado aberto, da pior disponibilidade para a melhor, sem corte de
      "baixa", porque um corte é parâmetro e se combina com o Levi antes;
    - abaixo da meta: atingimento abaixo de 100%;
    - desligamentos do mês;
    - chamados por fabricante;
    - OS urgentes e atrasadas.
    Desde 19/11/2026 em texto, como lista (o pedido do Levi acima): a conclusão em negrito, um tópico por usina (ou
    fabricante) com o nome em negrito e os números numa frase, até 10 (`MAX_ITENS`); as outras vão pelo nome numa linha
    "Também entram N usinas: ..." (até 25 nomes, cada um vira link do prontuário), para nenhuma sumir. A parte sem
    dado ("—") fica fora da frase, e as horas paradas só aparecem quando passam de zero.

    A pergunta escrita pela pessoa vai à IA, e a tela conta os segundos enquanto ela pensa.
  - **O dossiê traz as contas prontas** ("Totais contados pelo Nexus"): os chamados por fabricante, a carteira por
    cliente e o cruzamento das usinas com chamado aberto. As instruções mandam usar esses totais e nunca contar linha por
    linha.
  - **A reserva no mesmo OpenRouter** é o Nemotron 3.5 Super grátis (`nemotron-super`).
    - A resposta vazia ou demorada passa a ela.
    - O limite do dia é da conta do provedor, então nesse caso a troca é para outro provedor.
  - **O teto do tempo inteiro** é `TEMPO_TOTAL_S`, 60 s. O OpenRouter manda espaços enquanto processa, e o tempo de
    leitura do `requests` nunca vencia.
  - **Trava no servidor (`ia.acao_de_campo`):** executar OS nunca vira pedido a outro setor. O Nemotron insistia em
    mandar "Executar as corretivas atrasadas" à Manutenção.

Prova: `tests/test_comando_carteira_ia.py`.

## O dossiê do cliente em .md, com as UFVs pontuadas (16/11/2026; `nexus/comando/dossie_cliente.py`)

Levi: "seria interessante o dossiê em .MD do cliente! Pontuando as UFVs!". Com o exemplo da Athon na mão, ele fez três
escolhas: a régua do Score de saúde do mockup R18 **mais a disponibilidade**, o **uso interno** (e para leitura por IA) e
o botão no **Comando › Usinas**.

- **O que sai:** o dossiê da carteira (`carteira_ia.montar`, via `_carteira_ia(cliente)`) só com as usinas do cliente.
  - Na frente vem a seção 1, "Pontuação das UFVs": o resumo (média e quantas em risco, atenção e em dia), o ranking da pior
    para a melhor, com o que tirou pontos de cada uma, e a régua escrita por extenso.
  - Depois vêm as seções da carteira: Resumo do cliente, Usinas, Totais, Chamados, O que ficou de fora.
  - Sem o nome das pessoas, como o da carteira.
- **A régua (`pontuar`).** Cada usina começa com 100 e perde pelo que pesa hoje. As constantes moram no topo do arquivo; a
  régua é do Levi, e mudar um peso é parâmetro, que se combina com ele antes.
  - Meta do mês abaixo de 95%: 0,6 ponto por ponto percentual, até 35.
  - Disponibilidade do mês abaixo de 98%: 1 ponto por ponto percentual, até 20. Sem a disponibilidade publicada: −3.
  - Estado agora no COS: crítico −20, atenção −8, sem comunicação −6. Sem leitura não pesa, e o dossiê diz quantas ficaram
    sem leitura.
  - OS urgente não iniciada: −12 cada. OS atrasada, na régua do PCM: −5 cada.
  - Extintor vencido: −10.
  - 3 ou mais desligamentos no mês: −8.
  - O mínimo é 0. Níveis: 80 a 100 em dia; 55 a 79 atenção; abaixo de 55 risco.
  - A pendência da EPC do R18 ficou fora: o Nexus não tem a fonte.
- **O caso que pôs a disponibilidade na régua:** a Capitão Poço 100, com 85,3% em novembro e 26,4 h parada, saía com 80
  ("em dia") pela régua do R18 sozinha. Com a disponibilidade, sai com 67 (atenção).
- **Os números são os da carteira, crus** (`carteira_ia.montar(...)["brutos"]`, com o `extintores_vencidos` da linha do
  Comando › Usinas): a pontuação é a única conta nova.
- **A rota:** `GET /t/comando/usinas/dossie-do-cliente.md?cliente=<nome>` baixa o arquivo
  `dossie-cliente-<cliente>-AAAA-MM-DD.md`.
  - Cliente fora da lista: 404.
  - A conta do cliente e o Modo cliente não baixam (403): o arquivo traz as OS e o status dos chamados.
- **O botão:** aparece no Comando › Usinas com um cliente só no filtro. Sem filtro, a tela diz como chegar a ele.
- **Medido em 16/11/2026, no PC:** a Thopen (81 usinas) saiu em 8,2 s; no servidor, as cópias de 5 min já estão quentes.

Prova: `tests/test_comando_dossie_cliente.py`.

## O diagnóstico do dia da IA no prontuário (14/11/2026; `nexus/comando/diagnostico.py`)

> **Desde 29/11/2026 o desenho mora em `static/comando/diag-ia.js`** (`NexusDiag.ligar`), o mesmo no prontuário e no
> Painel da Visão do responsável (a linha "Nexus IA Insights" com a usina para escolher; ver `nexus/torres/campo/CLAUDE.md`,
> "O Painel do responsável"). **Desde 11/12/2026 os itens de TODAS as usinas do supervisor** vão numa lista só, no
> Início, na Visão geral e no lembrete ao entrar, com os botões do mesmo código (`NexusDiag.botoesDoItem`), só do
> guardado (`campo/insights_supervisor.py`); ver `nexus/torres/campo/CLAUDE.md`, "Os Insights das usinas do supervisor". A rota ganhou o **só ler** (`?ler=1`): o de hoje, ou `sem_hoje` com o `anterior`, sem
> nunca pegar a trava nem mandar a IA fazer. E o **Refazer** (`POST .../ia/diagnostico/refazer`, `diagnostico.refazer`;
> Levi, 29/11/2026: "refaz, mas seja só uma vez"): só o administrador, UMA vez por usina por dia; o de hoje fica como
> `<usina>.refeito-HHMMSS.json` e a próxima abertura faz o novo (a preço cheio). O prontuário abre o que o Painel pede noutra aba: `?os=` (o card) e `?jan=`
> (a janela do Fazer/Solicitar e dos extintores, só a da própria usina). **A caixa da conversa** (`usina_ia`, o pedaço
> `?parcial=1`) não monta mais o prontuário: o nome e o número vêm do cadastro (`_usinas`); a 1ª abertura levava 23,8 s
> (Levi: "O chatzinho para perguntar tá demorando muito para aparecer"). A Busca, o Pensamento e o Perguntar têm a altura
> da caixa de texto de uma linha (44 px). **O cartão da resposta diz o tempo inteiro** ("40 s no total (4,0 s da IA)"):
> o da IA sozinho enganava (Levi, 29/11/2026: "Tá dizendo aí que a IA demorou 4 segundos para responder, só que na
> verdade demorou uns 40"); a diferença é o Nexus montando o dossiê, que leva de 4 a 24 s com as fontes frias e 0,6 s
> quentes. No Painel da Visão do responsável o clique na usina já pede o `dossie.md` por trás, para as fontes estarem
> quentes na hora da pergunta.
>
> **A falha provável de dado (29/11/2026**, Levi: "o Guaratinguetá está com uma meta de 255%. Isso é para ser impossível
> [...] Se o cálculo do registro mestre ali, o kWp está muito baixo, se a geração está muito alta, a gente tem que ter
> pistas [...] isso vai dizer no Nexus Insights também"): `nexus/comando/qualidade_dado.py` (pura) confere os números do
> mês entre si (a produção, a meta, o PR e a irradiação do Gerencial, que a meta do mês passou a levar, `ipoa` e
> `ipoa_meta`; a potência do cadastro): PR acima de 100%, meta acima de 130% e PR baixo com a irradiação alta demais, com
> as pistas (a geração por kWp normal, alta ou baixa; a irradiação medida baixa ou alta, e contra a prevista; a meta
> pequena para o tamanho da usina). O dossiê escreve "Possível falha de dado" e as pistas na Performance. **Desde
> 09/12/2026 a conferência do dado NÃO vai ao supervisor** (Levi, no Insights da Nobres 1: "Pode tirar essas observações
> de 'Conferir geração', 'conferir PR' e 'Conferir irradiação'. Isso é um problema da performance e não do supervisor"):
> o `PEDIDO` manda dizer na situação que o número está em conferência pela Performance e NÃO pôr item de conferir
> geração, PR, irradiação ou dado; o Nexus tira o que vier (`tirar_da_performance`: o verbo de conferir com geração, PR,
> irradiação ou dado, nas três listas), no diagnóstico do dia, no lote da madrugada e na tela (o guardado de antes sai
> na hora; a `VERSAO` não subiu, para não refazer o de hoje a preço cheio). Até 08/12 o 1º item do "Tem que fazer" era
> conferir o dado e o Nexus o punha (`garantir_falha_de_dado`, que saiu). O caso de 29/11: a Guaratinguetá 5 em novembro, PR em
> 255,0% com a meta em 80% (a geração por kWp normal: a irradiação medida está errada, a estação meteorológica). **A
> versão do pedido NÃO subiu**: o dossiê novo já faz o lote da madrugada refazer a usina com falha, a preço de lote.

Levi, 14/11/2026: "Sempre que a pessoa for abrir o prontuário da usina, abrir o diagnóstico da IA [...] Se a pessoa abrir
duas vezes no mesmo dia, ou se uma pessoa abrir, uma pessoa diferente abrir também no mesmo dia, usar o mesmo diagnóstico
[...] Para não ficar gastando token à toa [...] baseado em D-1. No lugar que tem esse parecer agora, vai ter o diagnóstico
da IA [...] o que é que está pendente, o que é que dá para fazer [...] direcione o supervisor: o que é que ele pode fazer e
o que é que ele tem que fazer".

- **Onde:** no lugar da frase do parecer, no alto do prontuário (Comando › Usinas e a Central da usina da Usinas 360°).
  - O selo passa a dizer "Nexus IA Insights" (Levi: "mude o nome de 'Pede ação agora' para Nexus IA Insights"), na
    cor do nível do parecer, que vem da conta das regras. Sem a IA, o selo fica com o título do parecer.
  - A frase vira a situação da IA.
  - Embaixo vêm "Tem que fazer", "Pode fazer" e "Pendente com outros", com a OS de cada item como link: o Raio X para
    chamado, Engenharia e Performance; o card para as outras.
  - O botão "Recolher" encolhe o bloco, e o navegador lembra a escolha.
  - **Cada item tem o destino** (Levi: "todos esses tem que ter um botão para dar o destino [...] fazer [...] E aí já vai
    preenchido automático [...] visualizar [...] solicitar ao COS"). A IA escolhe o destino de uma lista fechada, e
    `ler` só aceita setor ativo do cadastro e lugar da lista (`VER`):
    - **"Fazer"** (em "Tem que fazer" e "Pode fazer") e **"Solicitar ao setor"** (em "Pendente") abrem, na janela por
      cima, o "Pedir a um setor" da usina já preenchido.
      - A janela da conversa aceita `setor`, `titulo`, `descricao`, `os` e `tema`. O setor e a OS vão só como número
        (o setor da área, como `2:Chamados`), e o tema no formato do código (`ID_TEMA`).
      - O `demandas.js` escolhe o setor, a OS e o tema que vieram.
      - Quem envia confere e escolhe a pessoa.
      - **O tema já escolhido** (15/11/2026, Levi: "já preenche PCM porém não preenche o tema"):
        - o pedido à IA leva os temas em uso de cada setor (`lista_de_temas`, de `_setores_ativos`), e a IA escolhe um;
        - `ler` só aceita tema DO setor escolhido;
        - sem tema que sirva, o pedido vai sem tema.
      - O que depende da concessionária é pedido ao COS, que abre o chamado com a rede.
      - Os chamados de garantia (cobrar o fabricante) vão à área Chamados, dentro da Performance; sem a área, à
        Performance. O mesmo vale para as ações do chat.
    - **"Visualizar"** pode vir junto do "Fazer" (15/11/2026: "além da pessoa clicar em fazer, também poder clicar em
      ver"; o item leva `ver` à parte do `destino`). Ele abre:
      - a Aprovação de OS já com `?usina=<id>` (o filtro da usina é do chat da Usinas 360°, avisado em 15/11);
      - a Mesa do engenheiro (noutra aba);
      - a lista dos extintores vencidos, a vencer e sem conferência, na janela por cima (o painel da Usinas 360°);
      - ou o cartão do próprio prontuário.

      O Segurança do prontuário também ganhou o "ver os extintores" no Comando › Usinas.
    - A OS do item vira "Ver OS N". O Raio X é para o chamado, a Engenharia e a Performance; o **card** é para a OS de
      religamento (a do COS, `os_tipo = "religamento"`; Levi: "o raio-x [...] não deveria aparecer em religamento") e o
      resto.
    - Cada assunto numa lista só: "Pendente com outros" é só o que espera outra pessoa ou empresa. Na Linhares 1, os 13
      extintores apareciam em duas listas.
- **Um por usina por dia** (o dia de Brasília), guardado em `<NEXUS_DADOS>/ia/diagnosticos/AAAA-MM-DD/<usina>.json`.
  - A primeira abertura do dia pega a trava (`<usina>.andamento`, criada de forma exclusiva), monta o dossiê na hora e
    manda a IA fazer numa thread à parte. A rota responde "preparando" e a página não espera.
  - Quem abre enquanto isso vê "preparando", e o JS pergunta de novo a cada 3 s.
  - **Enquanto o de hoje é feito, a tela mostra o último que deu certo** (18/11/2026, Levi: "demora 40 segundos para
    uma resposta após eu abrir a usina"; à proposta de mostrar o de ontem enquanto o de hoje fica pronto: "faz o A").
    - Com o "preparando", a rota manda `anterior` (`diagnostico.anterior`: o último ok dos `MAX_DIAS_ANTERIOR`, 7,
      dias antes; o de sexta serve na segunda, o mais velho não).
    - A tela desenha esse diagnóstico inteiro, com o selo "Nexus IA Insights · de dd/mm" e a linha "Este é o
      diagnóstico de dd/mm [...] O de hoje está sendo feito e entra aqui sozinho", e troca pelo de hoje quando chega.
    - Sem diagnóstico anterior (a usina que ninguém abriu na semana), fica o parecer de sempre com o aviso, como antes.
    - Prova: `tests/test_comando_diagnostico_anterior_18_11.py`.
  - **O diagnóstico vai em Busca** (`PENSAR = False`, desde 18/11/2026): o Claude escreve só o diagnóstico, sem o
    rascunho de antes. Voltar a pensar é trocar a constante. Prova: `tests/test_comando_ia_modo_18_11.py`.
- **A prova do diagnóstico em Busca e a conferência contra o dossiê** (18/11/2026, Levi: "diagnóstico em busca, rode
  alguns diagnósticos e bata os dados para ver se a informação está confiável").
  - **O que se rodou, em produção:** o diagnóstico de 4 usinas de clientes diferentes (Colíder 1, Capitão Poço 100,
    Castelo do Piauí, Poconé), em Busca, e o dossiê de cada uma na mesma hora. Três saíram em cerca de 7 s e uma em 37 s
    (com pensamento, a 1ª abertura levava 40 s, e o da Mandaguaçu das 08:39 passou dos 60 s e caiu na IA grátis).
  - **O que bateu:** os 52 números citados estavam no dossiê, e nenhuma OS era inventada. Na Capitão Poço 100, PR, meta,
    disponibilidade, desligamentos, strings, trackers, extintores e chamados conferiram com o dossiê.
  - **O que não bateu:**
    - a Colíder 1 saiu com "16 desligamentos em novembro" (o dossiê: 11), e a Castelo do Piauí com "16 desligamentos em
      30 dias" (o dossiê: 3 em novembro e 2 em outubro). O 16 era o do exemplo que o próprio `PEDIDO` trazia ("com 17
      normalizações e 16 com a geração parada, são 16 desligamentos"). **"O número está no dossiê" não prova que é o
      daquela conta**, e **regra do pedido se escreve sem número de exemplo**;
    - a Castelo do Piauí pediu "programar a ronda" com a última ronda feita no dia (o que estava vencida era a
      zeladoria);
    - a Colíder 1 pediu "extintores sem conferência" onde o dossiê dizia "Extintores: sem dado";
    - a Poconé repetiu "há 999 dias" da linha da ronda do dossiê (999 é a marca de "nunca" da Visão).
  - **O que mudou:**
    - o `PEDIDO` manda usar a coluna "Desligamentos (a geração parou)" da tabela por mês, na linha do mês corrente, e
      ganhou a regra da ronda e a do "sem dado";
    - **`conferir`** compara cada "N desligamentos" do diagnóstico (situação, itens e pedidos) com a tabela por mês do
      dossiê (`desligamentos_do_dossie`): o N tem que ser o do mês dito na mesma frase; sem mês dito, o do mês corrente.
      E cada "N strings fora" com as strings fora agora (`strings_do_dossie`: o total ou o de um inversor). O que não
      bate é refeito UMA vez com pensamento; se insistir, vale o refeito e a tela escreve "A conferir: ..." na linha de
      baixo. As duas chamadas entram no registro e no teto;
    - **a 2ª rodada, com o pedido já corrigido** (6 usinas): 5 bateram, e a Colíder 1 saiu com "6 desligamentos em
      novembro" (6 era o de outubro; novembro tinha 11), "2 strings fora" (era 1) e "Inversor 1" no lugar do 2.8. Por
      isso a conferência é pelo mês dito e ganhou as strings. Rodada contra os 12 diagnósticos guardados da prova, ela
      aponta os 3 que erraram e nenhum dos 9 certos. O nome do equipamento trocado ainda não tem conferência;
    - **`VERSAO`** (5; a 4 foi a das travas do "Não deve poder") vai no guardado: o diagnóstico de outra versão é refeito na próxima abertura (os de 18/11 feitos
      com o pedido antigo saem assim), e ainda serve de "anterior" enquanto o novo é feito. Mudou o pedido ou a
      conferência de um jeito que invalida os guardados: sobe a `VERSAO`;
    - o dossiê (formato 6) diz "Última ronda: nunca rondada", sem o 999.
  - **"Não deve poder"** (Levi, 18/11/2026, quando soube que a IA ainda podia trocar o nome de um equipamento ou criar
    item a partir de "sem dado"). Duas travas no servidor, depois da IA:
    - **o item que nasce de "sem dado" não chega à tela** (`tirar_sem_dado`): sai das três listas o item que diz isso
      com as próprias palavras ("sem dado", "sem leitura", "o dossiê não traz") e o que fala de um assunto que o dossiê
      marca como sem dado numa linha só dele ("- Extintores: sem dado." vira o assunto "extintor";
      `assuntos_sem_dado`). A linha que diz mais ("- Agora: sem leitura do COS (...)") não vira assunto. A situação
      fica: dizer que não há dado pode; virar tarefa de alguém, não. O item misto ("Extintores sem conferência e luvas
      nunca verificadas") sai inteiro;
    - **o equipamento citado tem que estar no dossiê** (`equipamentos_fora`, dentro do `conferir`): inversor, cabine e
      tracker citados pelo número, aceitando o zero à esquerda e os apelidos das fontes ("INVR2.8", "ETKR1.103"). O que
      não está refaz pensando e, se insistir, vai para o "A conferir";
    - rodadas contra os 18 diagnósticos guardados da prova: tiram os itens de "sem dado" da Poconé e da Colíder 1,
      apontam o "Inversor 1" da Colíder 1 e não tocam nos outros 13. `VERSAO` 4.
  - **O que já tem demanda aberta com o setor não é pedido de novo** (18/11/2026, do mapa da Nexus IA; Levi: "o resto
    faça!"). O `PEDIDO` manda pôr o assunto em "pendente", com `{"ver": "demandas"}`. E o servidor garante pela OS:
    `demandas_abertas` lê do dossiê as demandas da usina que ainda esperam o setor (Nova, Em análise, Devolvida) e têm
    OS; o item que pediria algo ao MESMO setor com a MESMA OS perde o "Solicitar", ganha o "Visualizar" das demandas e
    leva `ja_pedido`. A demanda concluída, a que espera quem pediu e a de outro setor não seguram pedido novo. Sem OS
    não há como casar com certeza: aí vale só a regra do pedido. `VERSAO` 5.
  - **Erro de outro tipo que aparecer** ganha a conferência dele em `conferir`, com o caso. Prova:
    `tests/test_comando_diagnostico_confere_18_11.py`.
  - Quem abre depois lê o guardado, sem chamar a IA.
  - A trava com mais de 5 min é de um pedido que morreu (o servidor reiniciou) e é refeita.
- **A IA:** é a do Nexus IA (`ia.perguntar`), com as mesmas instruções e blindagem. O pedido é o `PEDIDO`:
  - um JSON com a situação (a conclusão primeiro), até 4 "tem que fazer", 3 "pode fazer" e 4 "pendente";
  - cada número com o nome que o dossiê dá. **Desligamento é só a parada em que a geração parou** (Levi: "um deles foi
    falha de comunicação [...] você vai dizer 16 desligamentos, que é verdade [...] A pessoa pode ter até colocado o tipo
    da tarefa como religamento, mas na realidade não foi").
    - O dossiê (formato 3) tem, por mês, os desligamentos (a geração parou), os registros sem a geração parar e o total.
    - Em cada parada, o dossiê diz "desligamento" ou "não é desligamento".
    - As instruções do Nexus IA dizem o mesmo; vale para o chat e para o diagnóstico.
    - O PDF de religamentos conta "Desligamentos no mês" e mostra "a geração não parou", sem tempo indisponível, na
      linha da perda de comunicação;
  - a OS que não está no dossiê sai do item (`ler`).

  O modelo é o `NEXUS_IA_DIAGNOSTICO_MODELO` (padrão Nemotron, grátis), com a troca entre as grátis quando ele bate o
  limite. Cada diagnóstico entra no registro do mês ("[diagnóstico do dia]") e conta no teto.
- **Abre para quem abre o prontuário**, não só para o administrador. O dossiê não leva o nome das pessoas.
- **"D-1":** a performance do dossiê vai até ontem; as pendências são as da hora da primeira abertura. A linha de baixo
  diz isso, com a hora e o modelo.
- **O diagnóstico é do mês corrente** (18/11/2026, Levi, com o Insights dizendo "Outubro teve 7 desligamentos; novembro
  está em 91% da meta": "O insights e todo o prontuário deve funcionar por mês! [...] quero sempre no mês vigente, o que
  fica pendente do último mês ou dia ainda aparece porém em relação a meta, PR, geração tem que ser do mês atual, o que
  foi feito no ativo"). O `PEDIDO` manda: a situação e os números de meta, PR, geração, disponibilidade, desligamentos e
  o que foi feito são os do mês de hoje; o que vem de mês anterior só entra se ainda está em aberto, como pendência, sem
  a performance de lá. O dossiê segue trazendo o mês a mês (o chat responde "como foi outubro?"). É a 1ª parte do
  prontuário por mês; o seletor de mês (a partir de outubro) é a seguinte. Prova:
  `tests/test_comando_prontuario_por_mes_18_11.py`.
- **Sem a IA** fica o parecer de sempre:
  - sem chave nenhuma, o estado é `sem_ia` e a tela não mostra aviso;
  - com o teto do mês estourado, o diagnóstico sai por uma grátis (o pago para; desde 18/11/2026);
  - quando a IA falha, a tela mostra o motivo e o erro fica guardado 20 min (`ESPERA_ERRO_S`); depois a próxima
    abertura tenta de novo.
- **Medido na Capitão Poço 100 (14/11):** o Nemotron levou cerca de 40 s; a segunda abertura leu o guardado em 0,01 s.
  Com a página já aberta, o dossiê leva de 0,5 a 2,3 s.
  - O Nemotron ainda escreveu "17 desligamentos" num item, mesmo com a regra dos nomes: é o limite do modelo grátis.

Prova: `tests/test_comando_diagnostico.py` (o JSON e a OS fora do dossiê; um por dia, a trava, o erro de 20 min, a trava
morta; a rota faz uma vez e a segunda abertura não chama a IA; sem chave fica o parecer; a marca no `neutro`).

### Os ofensores e as regras do que vai em cada lista (25/12/2026; `ofensores.py`, `diagnostico_regras.py`)

Levi, com o Insights da Sarandi na mão: "ele fala muito de dado, só que ele não dá o direcionamento resumido [...] Poderia
ser assim, a usina está com a meta mês 42%, em PR 80%, por causa disso, principais ofensores. Aí diz o que está parado em
ocorrências, quais são as tarefas atrasadas, o que de string está fora, o que de tracker está parado".

- **A frase e os ofensores são conta do Nexus, não texto da IA** (`ofensores.calcular`): naquele dia a IA chamou uma string
  fora de "inversor desligado" e disse "até ontem" com o último dado em 20/12. Vêm prontos na página (não esperam a IA),
  entram no dossiê numa linha marcada (`OF.MARCA`) e trocam a `situacao` da resposta, para o Painel, a lista do supervisor
  e o prontuário dizerem o mesmo. Sem performance no mês não há frase (24 das 146 usinas em 25/12): vale a da IA.
- **São duas frases da mesma leitura** (`_leitura`): a da tela, numa linha (`resumo`), e a inteira (`frase`), com o quanto de
  sol veio, o PR previsto e a maior perda, que vai para o dossiê e a IA. Mudou uma causa numa, muda na outra.
- **Como a frase explica a meta contra o PR:** o PR já desconta o sol, a meta não. Meta baixa com PR bom = faltou sol (só se
  diz com a irradiação medida contra a prevista ATÉ o último dia com leitura); PR baixo = a usina rendeu menos. Sem leitura
  de irradiação, a frase diz desde quando.
- **"Agora" é o que segue aberto no mês corrente** (`vigente`): as strings e os trackers que a planilha de novembro, já
  fechada, deixou "em aberto" contavam como parados hoje (394 trackers na frota; a Sarandi tinha 11, não 12).
- **As regras das listas** (`diagnostico_regras.aplicar`, depois da IA, na chamada direta e no lote da noite). O `PEDIDO` diz
  as mesmas; aqui valem mesmo quando o modelo não segue:
  - **string fora é da Performance** ("não é trabalho do supervisor de campo ficar verificando string"): sem OS de
    recomposição, "Pendente com outros" com Solicitar à Performance; com a OS aberta, "Tem que fazer: direcionar a equipe";
  - **ativo com falhas**: a Engenharia já acompanha, só Visualizar ("ele só iria dar um check"); não acompanha, Solicitar à
    Engenharia;
  - conferir geração, PR, irradiação ou dado nunca é item do supervisor (09/12/2026, `da_performance`);
  - o chamado que espera o supervisor é tarefa dele, não do fabricante; a parada que normalizou com a OS fechada não está
    pendente; a mesma OS não se repete em duas listas.
- **O Insights guardado antes de uma mudança de regra** é arrumado na abertura do prontuário e regravado, sem chamar a IA
  (`diagnostico.com_as_regras`, pela `diagnostico_regras.VERSAO`). Mudou uma regra: suba essa `VERSAO`, e não a do
  diagnóstico, que refaria o dia a preço cheio.
- Prova: `tests/test_comando_ofensores_25_12.py`, `test_comando_dossie_ofensores_25_12.py`,
  `test_comando_diagnostico_regras_25_12.py` (as regras foram repassadas sobre os 144 Insights reais de 25/12) e
  `test_comando_prontuario_topo_25_12.py` (o alto da página e o robô).

### O prontuário por mês e o Insights do mês fechado (18/11/2026; `nexus/comando/diagnostico_mes.py`)

Levi: "O insights e todo o prontuário deve funcionar por mês! Começando por outubro mas quando eu abrir o prontuário quero
sempre no mês vigente, o que fica pendente do último mês ou dia ainda aparece porém em relação a meta, PR, geração tem que
ser do mês atual, o que foi feito no ativo". E, à pergunta se o mês fechado teria diagnóstico da IA: "Sim! Com direito a
relatório e tudo".

- **O seletor de mês** é um dos botões da coluna da usina no prontuário (`comando/_meses.html`, um menu desde 25/12/2026; Levi:
  "Essa parte de mês [...] pode ficar escondido"): do vigente até outubro de 2026
  (`PRIMEIRO_MES`, o 1º mês do banco de performance; `diagnostico_mes.meses`). Sem `mes` no endereço é o vigente, o
  prontuário de sempre, com o diagnóstico do dia. A Central da usina da Usinas 360° usa o mesmo `_prontuario.html` e não
  tem o seletor (a rota dela não manda `meses_sel`).
- **O mês fechado** (`/t/campo/usinas/<id>?mes=AAAA-MM`, `_usina_mes`, `comando/usina_mes.html`) é a página do
  fechamento: o Insights do mês, o mês em números (meta, PR, disponibilidade, desligamentos), o que foi feito no ativo
  (rondas, tarefas executadas, zeladoria, chamados), as paradas do COS e o que segue pendente HOJE, com o botão do
  relatório em PDF do mês. `mes` que não é mês fechado (o vigente, antes de outubro, lixo) abre o prontuário de sempre.
- **De onde vem o dado:** do `campo/relatorio_usina.dados(uid, mes, hoje)`, o mesmo do PDF, que já recortava o mês.
  Nenhuma conta nova. Tema que não abriu é "sem leitura"; número que falta é "sem dado".
- **O que NÃO dá:** ver as pendências como estavam no fim do mês. `fato_tarefa_os`, os chamados abertos, os extintores e
  os insights só têm o estado de agora; por isso a seção se chama "Segue pendente hoje". E as rondas, as tarefas
  executadas, as PT e os chamados concluídos ficam 90 dias nas fontes: **outubro some delas em janeiro de 2027**. O
  PDF também só oferece o mês atual e os dois anteriores (`relatorio_usina.MESES`).
- **O fechamento guardado** (18/11/2026, Levi: "Ok", "faça funcionar"): o `nexus_atividade_mes ·
  fato_atividade_usina_mes` guarda as contagens do que foi feito em cada usina em cada mês (as regras e o ensaio:
  `nexus/dados/CLAUDE.md`). `diagnostico_mes.dados` devolve o mês com `guardado`: None enquanto o mês cabe inteiro nas
  fontes (a página lê delas, com o detalhe), e as contagens guardadas (`feito_guardado`) quando o mês já saiu. Aí a
  página e o dossiê do mês mostram os números do fechamento guardado, sem a lista de cada ronda; sem linha guardada é
  "sem dado guardado", nunca zero. As pendências seguem as de hoje.
- **O Nexus IA Insights do mês** (`diagnostico_mes`):
  - a IA lê o **dossiê do mês** (`dossie(d)`: o fechamento em texto, sem o nome das pessoas; dá para ler em
    `/t/campo/usinas/<id>/dossie-do-mes.md?mes=AAAA-MM`, e é por ele que se confere o diagnóstico);
  - o pedido (`PEDIDO`) devolve a situação e três listas: o que pesou no mês, o que foi feito e o que segue pendente.
    Sem número de exemplo (a lição do "16 desligamentos" do diagnóstico do dia);
  - é **um por usina por mês**, guardado em `<NEXUS_DADOS>/ia/diagnosticos/mes/AAAA-MM/<usina>.json`. A trava, o
    guardado, a versão e o erro de 20 min são os do diagnóstico do dia, com a chave `mes/AAAA-MM`;
  - vai em Busca; cada "N desligamentos" é conferido com o número do mês e, se não bate, refaz uma vez pensando; se
    insistir, a tela escreve "A conferir";
  - a rota é a mesma do diagnóstico (`/ia/diagnostico?mes=AAAA-MM`); a tela é o `static/comando/prontuario-mes.js`.
- **O teste em produção com 5 usinas de clientes diferentes** (18/11/2026, Levi: "faça teste com 5 usinas de clientes
  diferente!"): Mandaguaçu (Thopen), Capitão Poço 100 (Athon), Colíder 1 (Renogrid), Castelo do Piauí (GreenYellow) e
  Quixadá 2 (Sal Energia), outubro de 2026. A página abriu (200) e o PDF do mês saiu nas cinco; o diagnóstico levou de 3
  a 18 s; os números citados estavam no fechamento e os desligamentos bateram (14, 81, 6, 1).
  - **A recusa:** na Castelo do Piauí a IA voltou com "Só respondo sobre a usina deste prontuário, com o dossiê dela" no
    lugar do diagnóstico, e isso ficou guardado como o Insights de outubro. As instruções do chat da usina
    (`ia.INSTRUCOES`) mandam recusar o que não é pergunta sobre a usina. Por isso o mês tem as instruções dele
    (`diagnostico_mes.INSTRUCOES`), a resposta sem o bloco refaz uma vez pensando e, se insistir, é erro (20 min),
    nunca guardado; o guardado sem diagnóstico é refeito.
  - **"Tarefas executadas" é o registro do App de campo:** a Colíder 1 saiu com "nenhuma tarefa executada no mês". A
    fonte são os fechamentos do App; o dossiê e a página dizem "pelo registro do App de campo".
- **Conferido em 18/11/2026 na bancada, com o banco de produção (só leitura):** outubro da Capitão Poço 100 abriu com
  meta 67% (577,0 de 860,1 MWh), PR 68,2%, disponibilidade 59,7% (150,0 h paradas) e 81 desligamentos, o mesmo número
  da tabela por mês do dossiê da usina.

Prova: `tests/test_comando_prontuario_por_mes_18_11.py`.

### Strings e trackers no prontuário e no dossiê (16/11/2026, Levi, na Aparecida 3)

"Tem dois inversores que ficaram com string sem corrente. Essa informação de string, tempo real, string tracker, não está
chegando na usinas, é isso?". Não chegava. Os episódios já moravam no banco da tela Strings e trackers da plataforma
(`falhas_performance · strings_episodios` e `trackers_episodios`, publicados ao longo do dia). Na Aparecida 3, às 09:20 já
estavam as strings do Inversor 5 e do Inversor 7, que saíram às 06:50.

- **Como lê:** `prontuario_dados._de_todas` lê o mês corrente e o anterior e liga à usina pelo nome, com o mesmo `Nomes` do
  Gerencial.
- **O que mostra:** `prontuario.strings_trackers` agrupa as strings fora agora por inversor e lista os trackers parados
  agora, um tracker uma vez só: a fonte tinha episódios repetidos, e eram 76 linhas para 55 trackers. Mostra também o mês.
- **Onde:**
  - na tela, o cartão "Strings e trackers", depois do de OS;
  - no dossiê (formato 5), a seção 8. A IA passa a responder "quais inversores estão com string fora".
- **A régua é a da tela dona**, sem conta nova aqui. Fonte que não abriu é "sem leitura", nunca "nenhuma".
- **Os ativos da OS por inteiro:** o dossiê leva todos os ativos de cada OS e a lista inteira dos equipamentos com tarefa
  aberta. A tela continua mostrando os 6 primeiros. Antes, a OS de recomposição de string em dois inversores saía
  "Inversor 1.7 e mais 1", e a IA não achou o segundo.
- **O nome do inversor muda de fonte para fonte:** a fonte das strings diz "Inversor 5"; o Fracttal diz "Inversor 1.5".
  O dossiê avisa a IA disso.
- **O histórico do mês** (23/11/2026, a Performance, na Rodrigues 2: "strings e tracker não mostra o histórico, só o que
  está em aberto no momento"; o Levi escolheu o mês inteiro): o cartão ganha, fechado, "Histórico do mês (N)", com TODAS
  as ocorrências do mês, as que voltaram e as abertas, da mais nova para a mais velha, com a volta e a perda
  (`strings_trackers(...)["historico"]`). O "agora" segue em cima, como antes. A tela Strings e trackers da plataforma
  passou a abrir com o mês inteiro no mesmo dia. Prova: `tests/test_comando_prontuario_strings_historico_23_11.py`.
- **O diagnóstico do dia é feito às 00:25 com o livro daquela hora.** Em 23/11 o da Rodrigues II dizia "8 strings fora
  desde 12/11": a rodada das 09:50 da plataforma fechou o episódio (faltou a leitura de 22/11), e a Sala e o cartão já
  não mostravam nada. Na rodada das 09:50 sobravam de 12/11 só a Ipv22 dos inversores 2.1 e 2.2, zerada desde a
  recomposição daquele dia porque a string mudou de entrada (o 8 da madrugada não foi reconstituído; detalhe e conserto
  no `plataforma/CLAUDE.md` do repositório da plataforma, "Strings e trackers no desenho da Sala de controle").

### OS, pausa e chamados pelo que pesam (16/11/2026, Levi, na Marabá 200)

Vale para o chat (`ia.INSTRUCOES`) e para o diagnóstico do dia (`diagnostico.PEDIDO`).

- **Executar OS é do técnico de campo**, que o supervisor coordena. Levi: "o supervisor ele não consegue mandar uma caixa
  para o técnico. Porque o técnico ele não usa o Nexus, ele usa o app de campo".
  - Executar, iniciar ou concluir OS nunca vira ação de outro setor, nem da Manutenção.
  - No diagnóstico, vira cobrança da equipe em "Tem que fazer", com o "ver" no cartão de OS.
  - **Falta o aviso no celular do técnico** (o Nexus Field), que depende do App de Campo. O servidor do App é quem tem
    os aparelhos e o Firebase; hoje ele só manda o resumo das 7h e das 13h e a emergência. O Nexus não manda nada ao
    celular.
- **As não iniciadas pelo que pesam.** Levi: "tarefa não iniciada e que não está atrasada também não entra nesse meio do
  que está parado ou atrasado [...] Claro que tem urgências, corretivo emergencial, religamento remoto".
  - **Urgente:** o tipo da tarefa é religamento, religamento remoto ou corretiva emergencial
    (`manutencao.URGENTES`).
  - **Atrasada:** a régua do PCM, programada há mais de 10 dias.
  - **No prazo:** o resto. Não é atraso nem pendência, e ninguém é cobrado por ela.
  - O cartão de OS do prontuário lista as não iniciadas nessa ordem (`prontuario.nao_iniciadas`). Cada linha traz o
    que é, o tipo, o ativo, o técnico, a data programada e a situação em pílula. Levi: "Uma lista de título, qual ativo,
    qual OS, quem é o técnico".
  - O título e o técnico vêm da lista central de OS do OS Creator (`prontuario_dados.da_lista_central`), que o
    servidor lê do Fracttal a cada poucos minutos. No PC, que não tem a lista, a linha sai sem os dois.
  - O dossiê (formato 4) traz cada não iniciada com a situação e "Como ler as não iniciadas". O técnico só entra com
    `com_pessoas`.
- **A pausa com o porquê.** Levi: "Primeiro, está pausada por quê? [...] O supervisor realmente tem esse poder de
  liberar? Ou está dependendo de quem?".
  - A pausa traz quem pausou (o técnico no App ou o PCM), se tira da programação, a tarefa e a observação de quem
    pausou (`manutencao.marcas_paradas`).
  - O dossiê explica cada motivo ("Como ler a pausa").
  - A IA nunca sugere "liberar" a pausa: quem destrava é quem o motivo aponta.
  - Exemplo da Marabá 200: a OS 16507 foi pausada pelo técnico com o motivo Engenharia. A observação dizia: "o sensor
    está instalado, falta somente configurar, nesse caso preciso de apoio da Engenharia".
- **Tudo o que é de chamado vai à área Chamados**: cobrar o fabricante, o andamento e juntar uma OS a um chamado. Levi:
  "quem cobra é o time de chamados [...] se for vincular alguma coisa relacionada a chamados, também tem que solicitar o
  time de chamados".
  - O chat agora tem "Chamados" como destino (`_ia_setores`), com os temas da área e só as pessoas marcadas nela. Sem
    ninguém marcado, recebe o setor inteiro.
  - O "juntar a OS ao chamado" vem do Insight "OS corretiva num ativo com chamado de garantia", pelo mesmo equipamento.
    O dossiê não diz se elas já estão ligadas, então a IA pede a Chamados para avaliar e nunca afirma que não estão.
- **O pedido pronto** (Levi: "Tudo isso já pronto"):
  - o item do diagnóstico com "pedir" traz `pedido`, o texto ao setor com os dados (as OS, o fabricante, os dias);
  - o "Fazer" abre a janela com esse texto.
- **O visual:**
  - a OS na resposta do chat ficou sem o tracejado (Levi: "Não tem necessidade");
  - a frase do Insights fica em cinza, com o que clica em branco forte e a OS em verde, sem sublinhado (o sublinhado só
    aparece ao passar o mouse). Antes vieram o sublinhado branco, o amarelo e o azul; o Levi viu quatro opções lado a lado
    e escolheu esta ("Gostei da A"). Não entra cor nova: no Nexus, vermelho, amarelo e verde querem dizer situação.

Prova:
- `tests/test_comando_prontuario.py`: as não iniciadas;
- `tests/test_comando_diagnostico.py`: as regras e o pedido pronto;
- `tests/test_comando_ia.py`: a área Chamados no chat.

### Cada dado declara a sua janela de tempo (19/11/2026)

O achado do Levi no Insights: "o resumo do mês diz '0 desligamentos com a geração parada' enquanto o título fala do SKID 2
parado hoje. Cada dado precisa declarar a sua janela de tempo (hoje, até ontem, mês parcial) para que o texto não se
contradiga". As duas frases estavam certas, cada uma na janela dela: a tabela por mês do COS só conta a parada JÁ
NORMALIZADA (a usina voltou), e a parada de hoje ainda está aberta, fora dela. O dossiê não dizia isso.

- **As três janelas** (`dossie.COMO_LER`): AGORA/HOJE (o COS agora, as OS, as pendências, a última ronda); ATÉ ONTEM (a
  meta, a geração, o PR e a disponibilidade do mês corrente, que é parcial); NO MÊS, SÓ AS JÁ NORMALIZADAS (os
  desligamentos da tabela por mês).
- **No dossiê** (`VERSAO = 7`): o COS agora vem como "Agora (hoje, a fotografia do COS neste momento)"; a tabela por mês
  diz "só as paradas JÁ NORMALIZADAS"; com equipamento parado agora, uma linha avisa que essa ocorrência NÃO ENTRA na
  tabela (a falha de comunicação não é parada e não gera o aviso: `grupo != "sem_com"`); a performance diz "até ontem
  (hoje não entra)". A linha "Agora: sem leitura do COS" ficou como era (a conferência reconhece o "sem leitura" por ela).
- **No pedido** (`diagnostico.PEDIDO`, `VERSAO = 6`: os guardados com o pedido antigo são refeitos na próxima abertura): a
  regra "Janela de tempo" manda cada número levar a janela, e proíbe "zero/nenhum desligamento" com parada aberta hoje
  sem dizer "já normalizados" e sem citar a parada na mesma frase.
- **Na conferência** (`diagnostico.conferir` + `paradas_abertas`): o "zero desligamentos" (0, zero, nenhum, sem) dito com
  parada aberta agora, sem "normalizad" na mesma frase, é falha: refaz uma vez pensando e, se insistir, a tela escreve
  "A conferir".
- Seção nova no dossiê entra com a janela dela escrita. Prova: `tests/test_comando_diagnostico_janelas_19_11.py`.

### A programação do PCM e o contrato no dossiê (19/11/2026; `nexus/comando/dossie_fontes.py`)

Levi, 19/11/2026: "Fontes novas, nesta ordem: Programação do PCM: confirme se a semana seguinte já está no banco antes da
segunda. Contratos: garantia de disponibilidade, PR próprio e prazos de atendimento, sem valores em reais. Comentários dos
analistas: só depois de montar o de-para entre o código da fonte e a usina. No lugar do nome do autor, informe o setor".
As duas primeiras entraram; a terceira espera o de-para (abaixo).

- **Onde entram:** seções **17 (Programação do PCM)** e **18 (Contrato)**, no FIM; "O que ficou de fora" virou a 19. No
  meio, mudariam o número das seções que o pedido da IA cita (o §4 do COS e o §5 das OS, em `ia.py` e
  `diagnostico.py`). `dossie.VERSAO = 8`. O "Como ler" diz que a programação é o PLANEJADO (o feito está nas OS) e manda
  comparar a disponibilidade do mês com a garantia do contrato, quando houver.
- **Programação** (`programacao_da_usina`): o `nexus_programacao · fato_programacao`, a semana corrente e a seguinte
  (`responsaveis._programacao_recente`, o mesmo leitor da Visão do cliente, que lê a aba inteira desde 25/12/2026). Uma linha por tarefa = os blocos do mesmo
  dia, da mesma OS e do mesmo tipo: dia, hora do 1º bloco, tipo, OS, duração somada e o estado (da última carga, de hora
  em hora). O fato não tem nome de pessoa nem o texto da tarefa. **A semana seguinte, medida no banco em 19/11/2026:** o
  PCM a gera na sexta à noite (17:54 a 20:18 nas 8 últimas semanas; em agosto e setembro, quinta à noite), 2,2 dias
  antes da segunda, e a carga de hora em hora a traz. De segunda à sexta à tarde ela não existe: a seção diz "o PCM
  ainda não publicou", nunca "nada programado" (`seguinte_publicada` é do fato inteiro, não da usina). Mais de 30
  tarefas na semana: as 30 primeiras e "e mais N".
- **Contrato** (`contrato_da_usina`): as fichas do Comando › Contratos (`contratos/edicao.visao`, pelo
  `gerencial_tela._contratos`). A garantia de disponibilidade é a da Visão gerencial (`gerencial.garantia_de_
  disponibilidade`); as outras regras da categoria "Disponibilidade e desempenho" (o PR próprio mora ali) vêm com o
  texto vigente em até 200 caracteres; os prazos, da categoria "SLA" (nome, prazo e cláusula; até 14). **Nenhum valor em
  reais:** Penalidades, Medição e as outras categorias não entram, e um "R$ 123" dentro de um texto vira "(valor no
  contrato)". Cliente com vários contratos: vale o que lista a usina (pelo nome ou pelo código); sem um só, as regras de
  todos, sem repetir, e a seção diz isso. Sem ficha do cliente: "sem dado: o contrato ainda não foi lido" (não é "não
  garante"). Medido com as fichas da produção de 18/11: contrato lido em 142 de 144 usinas, garantia em 109, ligadas a
  um contrato só 126; nenhum "R$" no dossiê.
- **Uma leitura para todas as usinas** (`_guardado_do_dossie`, 10 minutos por app): o Insights de madrugada monta 144
  dossiês em fila; a programação das duas semanas e as fichas são lidas uma vez. O erro não se guarda: a fonte vai para
  "O que ficou de fora" e a usina seguinte tenta de novo.
- **Comentários dos analistas da Performance: NÃO entraram.** Moram no `plataforma_estado · comentarios` com a chave
  `<fonte>:<plant_id>`, sem o nome da usina, e com o nome de quem escreveu (na coluna e dentro do texto automático).
  Falta o de-para `<fonte>:<plant_id>` → usina; quando entrarem, o autor vai pelo SETOR, nunca pelo nome.
- Prova: `tests/test_comando_dossie_fontes_19_11.py`. **Falta ver no servidor:** as duas seções no dossiê de uma usina
  (o contrato só abre lá: a carga inicial dos contratos mora na pasta de dados do servidor) e, sábado, a semana de 23/11
  na seção.

### O Insights de madrugada, em lote (19/11/2026; `nexus/comando/diagnostico_noite.py`, `torres/comando/noite_laco.py`)

(O teto passou a US$ 30 em 25/12/2026; a noite segue no Haiku mesmo com a pergunta no Sonnet.)

Levi, 19/11/2026: "Madrugada em lote, com teto de US$ 12. O lote só garante a resposta em até 24 h, então comece logo
depois da meia-noite e, se às 6h ainda faltar alguma usina, gere essas direto. Registre quantas caíram nessa rede de
segurança". A conta que levou a isso, medida no dia: a 1ª abertura de uma usina levava até 48 s (a 2ª, 0,1 s); só 12 de
144 dossiês ficaram idênticos de 18/11 para 19/11, então sobram cerca de 132 chamadas por noite, US$ 12 a 16 por mês
chamando direto e a metade em lote (Message Batches da Anthropic, 50% do preço).

- **O relógio** (`passo`, de 5 em 5 minutos; horário de Brasília): **00:10** prepara e manda o lote (até 05:30; depois
  disso não vale mandar); enquanto o lote roda, cada passo olha se acabou; **06:00** é a rede de segurança; a noite que
  não rodou (servidor fora) ainda tem a rede até as **7h**, e depois o dia segue sob demanda, como antes.
- **Reaproveitar** (`preparar`): o insight guarda a `assinatura` do dossiê (`diagnostico.assinatura`: o sha256 do texto
  sem a linha "- Gerado em:"). Dossiê de hoje com a mesma assinatura do insight de ontem = o de ontem vale para hoje,
  gravado com `reaproveitado_de` (o dia em que foi FEITO, que atravessa vários dias iguais), e a tela diz "O dossiê da
  usina não mudou desde dd/mm" (`para_tela.sem_mudanca_desde`, `prontuario.js`). Insight guardado antes de 19/11 não tem
  a assinatura e não é reaproveitado: a 1ª noite manda todas.
- **O lote** leva o MESMO pedido da chamada direta em Busca (`ia.pedido_do_lote`, que usa o `_pedido_anthropic`: mudou
  um, mudou o outro). A resposta passa pela leitura e pela conferência de sempre (`colher`); a que não confere é
  guardada com o "A conferir" e vai a um **2º lote, pensando** (o "refaz uma vez pensando" da chamada direta). Custo
  registrado pela metade (`ia.DESCONTO_DO_LOTE`), com `lote: true`, na pergunta "[diagnóstico do dia]": entra no teto.
- **A rede das 6h** (`rede`): cancela o lote que ainda roda e gera DIRETO (`diagnostico.gerar`) toda usina sem o insight
  de hoje. As contas da noite (`contas`: usinas, reaproveitados, ja_tinham, pelo_lote, refeitos, **rede**,
  sem_insight) ficam no estado, no log e no painel de uso (`/t/campo/usinas/ia/uso`, "Insights de madrugada").
- **Estado:** `<NEXUS_DADOS>/ia/noite/AAAA-MM-DD.json` (o servidor que reinicia no meio retoma dele; o envio só é gravado
  depois de criado o lote, então o reinício durante o preparo recomeça sem lote em dobro). O dossiê de cada usina do
  lote fica em `<NEXUS_DADOS>/ia/noite/<dia>/<usina>.md` até a noite fechar (a conferência precisa dele) e é apagado.
- **Quando não roda:** sem o Haiku da Anthropic com chave (`fase = "sem_ia"`: IA grátis não tem lote) ou com o teto do
  mês atingido (`fase = "teto"`). Nos dois o dia segue sob demanda. **Quem liga** é o `campo.instalar`
  (`noite_laco.ligar`), nunca o `create_app`; `NEXUS_IA_NOITE=0` desliga, e o PC (`NEXUS_CAMPO_AQUECER=0`) não liga:
  duas máquinas com a mesma chave mandariam dois lotes.
- **Sem nome de pessoa:** o passo roda num pedido de mentira, com a sessão vazia, e o dossiê é o mesmo da tela.
- Prova: `tests/test_comando_diagnostico_noite_19_11.py` (cliente de lote de mentira; nenhuma chamada à Anthropic).
  **Falta provar no servidor:** a 1ª noite (quantas vieram pelo lote, quantas caíram na rede) e o teto mostrado no
  painel (o `.env` do servidor pode trazer `NEXUS_IA_TETO_USD` e vencer o padrão).

## A Visão gerencial (teste) (19/11/2026; `nexus/comando/gerencial.py`, `torres/comando/gerencial_tela.py`, `static/gerencial.js`)

**14/12/2026, fora do menu do administrador e o cartão que não estoura.** Levi: "Tire o visão gerencial do comando já
que já temos na página inicial". O portfólio é o Início do administrador (`nexus/inicio/CLAUDE.md`), e o item saiu do
menu de quem vê tudo (`Tela.no_inicio`; a regra e o porquê de o setor marcado seguir com o item estão lá). A tela segue
em `/t/comando/visao-gerencial`: é para onde o clique num cliente, no Início, leva. No mesmo dia, "a data de fim de
contrato tá passando o card": o valor do cartão não quebra (`white-space:nowrap`) e os três cartões do cliente
dividiam os 430 px da coluna por igual, com mínimo fixo de 118 px; a data inteira ("dd/mm/aaaa") (contrato com mais de um ano pela
frente mostra a data, e não os dias) saía pela borda. Agora o mínimo do cartão é o conteúdo (`min-width:min-content`: o
da data alarga, os vizinhos cedem, e na coluna estreita o terceiro desce de linha) e o piso de 118 px vem do rótulo
(`.vg-card-rot{min-width:90px}`). Vale para a capa do cliente e a da usina (a barra do alto não usa o cartão).

**Para que serve.** Levi, 18/11/2026, com o prontuário da usina no ar: "já conseguimos falar muito bem com quem está
focado no campo, mas e para a gestão? Como a gestão pode acompanhar as carteiras, como está por cliente" e "Quero uma visão
do portfólio inteiro puxando mensal por contratos da parte de COMANDO > CONTRATOS. Portfólio Grid Co, clientes, usinas, MWp
e valor mensal, depois vai afunilando, clientes e depois usinas". O desenho foi aprovado em mockup com dado real (15 capas,
depois as três que ficaram) e ele mandou: "sobe como Visão gerencial (teste)". O "(teste)" é do nome: a régua da nota ainda
espera o OK dele.

**A tela** (`/t/comando/visao-gerencial`; não é de todos: tem o valor dos contratos, e só a vê o administrador e o setor
que ele marcar em Base › Acessos; o cliente nunca abre). Três níveis, com o nível e o mês no endereço
(`?cliente=&usina=&mes=`; o Voltar do navegador sobe um nível):

| Nível | O que mostra | Pedido do Levi |
|---|---|---|
| Portfólio | Os MWp contando, o símbolo da Grid em verde 3D, o anel que reparte os MWp por cliente (com o fio da saúde) e cada usina como um ponto (tamanho = MWp, cor = saúde) | "algo bem performático focando no MWp e o símbolo da Grid, alguma animação" e "Símbolo da grid em verde 3D" |
| Cliente | O parque em blocos: a altura é a potência (a mesma régua para todos os clientes), a COR e o NÚMERO da tampa são a nota do contrato no mês | "algo diferenciado", "um score de contratos" em cima dos blocos e "a cor do bloco segue a nota do contrato" |
| Usina | A nota e os quatro itens, cada um com o que o contrato pede, o que o Nexus mediu e a conta; o botão "Abrir o prontuário" (leva `?mes=` no mês fechado) | "quando eu clicar na UFV tem que explicar esse número" e "um botão que leva para o prontuário da usina" |

O filtro de mês (cliente e usina) abre SEMPRE no vigente (Levi: "é bom estar filtrado por mês sempre mostrando o mês
atual") e vai até `diagnostico_mes.PRIMEIRO_MES`. A animação roda sempre, de propósito (o Windows do Levi manda "movimento
reduzido"). As cores do canvas são as dos tokens do tema, lidas a cada desenho (vale no claro e no escuro). O símbolo 3D é
o PNG `static/comando/grid-simbolo.png` (o desenho da marca com fundo transparente) como máscara de 26 camadas; só balança,
nunca dá a volta (de costas a marca apareceria espelhada).

**De onde vem cada dado** (`gerencial_tela._usinas` e `_contratos`; fonte que não abre vira aviso na tela e o resto vale):

| Dado | Fonte |
|---|---|
| usinas, cliente, MWp, meta, PR e OS de agora | a conta do Usinas 360° › Usinas (`_usinas_montadas`) e a Visão do responsável (a ronda, o plano da semana e as OS do bloco Manutenção) |
| disponibilidade, e a meta e o PR dos meses fechados | o mês a mês do prontuário (`prontuario_dados._de_todas`: `disps` e `metas`) |
| as rondas do mês fechado | o fechamento guardado (`fato_atividade_mes.rondas_por_mes`); o mês que o fato tem é zero de verdade para a usina sem ronda, e o que ele não tem é None |
| a saúde de cada usina | a pontuação do dossiê do cliente (`dossie_cliente.pontuar`); a saúde média do cliente só existe com meta ou PR publicados |
| valor mensal, vigência, obrigações em atraso, a garantia de disponibilidade e o valor de cada usina | o Comando › Contratos (`contratos/edicao.visao`, SÓ LEITURA: o módulo é de outra conversa); o nome do gestor não sai daqui |

O dados.json tem uma cópia de 1 minuto por aplicação (`COPIA_S`): a conta não muda de pessoa para pessoa.

**O pedido do dados.json não espera a conta** (12/12/2026, Levi: "A parte de ler portfólio eu acho que está demorando
muito, a gente poderia melhorar, né, essa leitura, otimizar"). Medido no banco real, num processo novo, só leitura (146
usinas): a conta FRIA leva 23 s no PC (a Visão do responsável 12,4 s e 130 leituras do banco; o mês a mês do prontuário
9,5 s e 58 leituras), 0,33 s com as fontes quentes e 3,2 a 3,6 s com as fontes vencidas (a tela parada há mais de 2
min). O pedido fazia a conta inteira sempre que a cópia de 1 minuto vencia, e nada enchia a cópia depois do deploy
(a pré-carga abre só a casca da página). Agora (`visao_gerencial_dados`, `dados_gerencial_sem_esperar`):

| Como está a cópia | O que o pedido devolve | Medido (antes → depois) |
|---|---|---|
| em dia (até 1 min) | a cópia | 0,0 s → 0,0 s |
| vencida (1 a 5 min) | a cópia, na hora; a nova se faz por trás | 0,33 a 3,6 s → 0,01 s |
| velha (mais de `VELHA_S`, 5 min) | espera a nova por `ESPERA_S` (1,5 s); chegou, ela; não chegou, a velha marcada `velho` | 0,33 a 3,6 s → 0,48 s (fontes quentes) e 1,51 s (conta de 4 s) |
| nenhuma (o Nexus acabou de subir) | `{"ok": false, "montando": true}`, e a conta começa por trás | 23 s preso → 0,00 s, e a tela abre sozinha em ~27 s |

- A tela (`gerencial.js`): com `montando`, diz "Montando o portfólio" e pede de novo a cada 3 s; com `velho`, mostra de
  quando é o dado, diz que há leitura sendo feita e, quando ela chega, OFERECE ("Há uma leitura mais nova: mostrar").
  Não troca nada sozinha: em 19/11 a tela que mudou sozinha virou "cadê os clientes?".
- A pré-carga depois do deploy faz a conta junto com a página (`pre_carga.PORTFOLIO_JUNTO`, o dados.json com
  `?aquecer=1`: espera a conta e devolve 204), para o 1º que abrir já achar a cópia.
- A conta por trás roda numa thread só; se falha, só se tenta de novo depois de `TENTAR_DEPOIS_S` (30 s). Não entra na
  fila de subida: nasce do pedido de uma pessoa. Nos testes (`TESTING`) a conta é feita na hora.
- `?nivel=portfolio` = o portfólio enxuto (`gerencial.so_o_portfolio`): só o que a capa do portfólio desenha (17
  KB no lugar de 600 KB). É o que o Início do administrador pede (`nexus/inicio/CLAUDE.md`, "Início do
  administrador"); a tela inteira segue pedindo tudo, porque afunila sem novo pedido.

**No Início do administrador a cópia vem dentro da página** (13/12/2026, Levi: "sobre o início, ele já tem que vir
carregado"): `gerencial_tela.copia_na_hora(app)` devolve a cópia que há, sem conta nenhuma na frente (vencida, a nova
começa por trás), e o bloco a põe enxuta num `<script type="application/json" id="vg-inicial">`; o `gerencial.js`
desenha dela e só pede o `dados.json` quando ela não veio. `gerencial_tela.aquecer(app)` é a conta feita pela ronda do
Início (`nexus/inicio/quente.py`: ao subir e de 15 em 15 min, das 5h30 às 20h), a mesma de uma thread só. No Início o
recado "Lendo/Montando o portfólio" fica ao lado do título (`recado()` no script); na tela, dentro dela, como antes.
Teste: `tests/test_inicio_quente_13_12.py`.

**A tabela Potência por cliente** (12/12/2026, Levi: "esse sublinhado aí no nome do cliente, enfim, o estilo da tabela
também não tô gostando muito"): em cartão, no padrão das tabelas do Início dos setores (`table.ip-t`): cabeçalho em
caixa alta miúda, o nome do cliente sem sublinhado (fica verde ao passar o mouse na linha, que inteira clica), a potência
como número + barra na mesma linha com a unidade no cabeçalho ("Potência (MWp)"), a saúde média como número NEUTRO com
o ponto da cor ao lado (a cor só no estado), "sem ficha de contrato" e "sem data de fim" como texto apagado (etiqueta só
no que pede ação: vence em N dias, vencido). A mesma tabela serve ao nível do cliente. O Levi viu duas variantes com o
portfólio real (a aberta, só com o fio da linha, e esta) e escolheu esta: "Eu gostei da gerencial B".

**A tela a 90%** (12/12/2026, Levi, vendo o esboço com o navegador em 80%: "ficou melhor em uso de 80%. Então se puder
dar um 90%, vai. Puder dar um pouco de reduzida aí no Zoom"): `.vg{--vg-z:.9;zoom:var(--vg-z)}` no `gerencial.css`,
para os três níveis e para o Início do administrador (o menu e o topo do Nexus ficam como são). **Cuidado ao mexer no
`gerencial.js`:** sob o zoom o navegador mede de dois jeitos (conferido no Edge 159: o mesmo canvas dá 1111 no
`clientWidth` e 1000 no `getBoundingClientRect`): o `clientWidth`, o `offsetWidth` e os px dos estilos são os da tela
SEM o zoom; o `getBoundingClientRect` e o mouse (`clientX`) são os da janela, já com ele. O arquivo desenha nos px da
tela: `Z()` é o fator medido e `ret(el)` devolve o retângulo nesses px; o mouse entra sempre como `ev.clientX / z`. Só
as gotas (que moram no documento, fora do zoom) e a rolagem ficam nos px da janela. A barra que gruda no topo desconta
o zoom (`top:calc(var(--topo) / var(--vg-z))`). Prova: o mouse posto por script às 3 horas do anel acende o 1º cliente
(o maior) com o zoom medido em 0,900; `tests/test_inicio_comando_12_12.py` trava a mistura das duas medidas.

**O símbolo segue o mouse na página inteira** (12/12/2026, Levi: "Eu também não estou vendo o símbolo da grid [...] é
em verde, na verdade, né? Seguindo ali o mouse. Quero algo bem tecnológico moderno"): no esboço ele não aparecia porque
a máscara CSS não carrega de arquivo local (no Nexus sempre esteve lá). Antes ele só virava para o mouse em cima do
desenho; agora um ouvinte só na janela (`SEGUE`) o faz olhar para o mouse onde ele estiver (em cima da tabela também),
com o balanço próprio menor enquanto segue (8 graus no lugar de 24) e o giro até ~38 graus (nunca dá a volta). O mouse
saiu da janela: volta a balançar sozinho. Esboço que precise do símbolo embute o PNG como `data:` no `data-simbolo`.

**A nota de cumprimento do contrato** (`gerencial.nota_do_contrato`; PROPOSTA). O Comando › Contratos não tem nota (as
regras lidas dos PDFs são texto e as obrigações não têm usina). Perguntado, o Levi escolheu o cumprimento do contrato por
usina com quatro itens; cada um vale de 0 a 100 e a nota é a média simples dos itens medidos:

| Item | O contrato pede | A conta |
|---|---|---|
| Disponibilidade | A garantida lida na regra do contrato (`garantia_de_disponibilidade`: a 1ª regra de "Disponibilidade e desempenho" com "disponibilidade" no nome e um percentual) | 100 se cumpriu; cada ponto percentual abaixo tira 20 |
| Geração e PR | A meta de geração do mês e o PR previsto do Nexus | Média dos dois, cada um com teto de 100 |
| Rotinas | Ronda a cada 7 dias (a régua R11) e o plano da semana do PCM | No vigente: média da ronda (cada dia além de 7 tira 10) e do plano; no fechado: as rondas do mês contra uma por semana |
| Prazos de OS | Nenhuma urgente parada nem atrasada (a régua do PCM) | Cada urgente tira 25, cada atrasada tira 10 |

O que fica FORA (sem dado não se inventa, e zero não cobre dado):
- o item sem garantia no contrato (7 dos 16 contratos não garantem disponibilidade) ou sem dado no Nexus;
- o PR acima de 100%: é leitura errada (uma usina com 558,7% em outubro valeria nota cheia com o teto);
- a ronda da usina nunca rondada pelo App, e a da usina sem cobrança de ronda, no vigente e no fechado (Levi,
  11/12/2026: a E1 não tem a ronda cobrada, `campo/visao.cobra_ronda`; o `ronda_cobrada` vem da Visão do responsável);
- no mês fechado, os prazos de OS (a pendência que o Nexus tem é a de hoje) e o plano da semana (não fica guardado por mês);
- a usina com menos de dois itens medidos fica SEM nota (a E1 sairia com 100 só por não ter OS atrasada).

As faixas da cor são as da pontuação do dossiê do cliente (80 e 55). A média arredonda meio para cima (92,5 vira 93: é a
conta que a tela mostra).

**O valor de cada usina** (`valores_por_usina`): o contrato escreve o nome da usina do jeito dele. Liga pelo mesmo nome
(sem acento, romano em número), pelo código da usina dentro do nome do contrato, ou pelo nome sem o número quando ele é
único no cadastro do cliente E no contrato e a potência bate (15%); "União 1 e 2" soma as duas linhas. O resto fica "sem
ligação": não se chuta. Em 18/11/2026 ligavam 79 das 144 (Thopen 62 de 81; Elis nenhuma). O conserto de fundo é o
Contratos guardar o código da usina.

**Em aberto com o Levi** (não mexer sem ele): os números da régua (20, 7 dias, 10, 25 e 10; o mínimo de 2 itens) e as três
escolhas do mês fechado; o contrato com PR próprio (Athon, GreenYellow, Apolo) ainda usa o previsto do Nexus; a garantia
anual da Athon é comparada com o mês.

Prova:
- `tests/test_inicio_comando_12_12.py` (12/12/2026): o dados.json que não espera (sem cópia, vencida, velha, a conta que falha), o `aquecer`, a pré-carga, o portfólio enxuto valor a valor, a tabela sem sublinhado e o Início do administrador;
- `tests/test_comando_gerencial_19_11.py`: cada item da nota, o que fica fora, o mês fechado, a garantia, o valor por usina, a montagem, as rondas do mês guardado, a tela, o dados.json (sem nome de pessoa) e o cliente barrado;
- com o dado real (bancada só de leitura, 19/11/2026): os totais, o valor de cada cliente, as garantias e o valor por usina iguais aos do mockup aprovado; 131 usinas com nota em novembro (média 76).

## O Nexus Insights com a Nexus IA e o portfólio em funil (19/11/2026; `insights_portfolio.py`, `torres/comando/insights_tela.py`)

Pedido do Levi, com o Insights do mockup R18 aberto: "vai mostrar o portfólio, a saúde dos portfólios, como é que está
sendo o cumprimento, como é que está a pontuação, e aí ele conseguir entender o que está acontecendo e fazer perguntas
para o Haiku 5.5" (desde 25/12/2026 quem responde é o Sonnet 5.6, o `IA.padrao`). A 1ª versão (um tabelão de clientes com KPI grande) ele recusou: "eu quero o chat por cima [...] uns
KPIs gigantes não serve [...] cliente tal, tá ruim por causa disso. Usina tal. Aí vai ter a opção abrir prontuário da
usina [...] É funil". Por isso a ordem da tela `/t/comando/insights`, de cima para baixo:

1. **A caixa da Nexus IA** (a mesma `comando/_ia.html`, com `ia_base=/t/comando/insights/ia`), PRESA NO ALTO ao rolar
   (Levi, 19/11/2026: "ele tem que ficar fixo lá em cima. Então, se eu der um scroll, ele continua"): `.inf-ia` é
   sticky logo abaixo do topo do Nexus; quando o marco logo acima dela passa do topo (conferido a cada rolagem no
   `comando-insights.js`; com o IntersectionObserver a volta ao alto às vezes não soltava), ela ganha `inf-ia--presa`:
   só o "sobre" se recolhe e a conversa rola dentro dela (até 30% da tela). As perguntas sugeridas FICAM à vista
   (a 1ª versão as recolhia; Levi: "cadê as perguntas?"), e a caixa de texto tem o dobro da altura, 88 px ("aumente
   o tamanho dessa caixa de texto em 2 para passar a sensação de chat"). O dossiê da carteira
   (`carteira_ia`) mais duas seções (`secoes_dossie`, numeradas a partir de 6): o cumprimento do contrato e a saúde por
   cliente e por usina, com o item que puxa a nota; e os insights abertos do motor (até 60, os críticos primeiro). As
   instruções (`INSTRUCOES`) mandam não recalcular a nota e citar o mês e o item. O modelo é o de sempre (`IA.padrao`).
   As perguntas sugeridas (`SUGESTOES`) são uma por cadeira (Levi: "perguntas que um CEO, que um gerente de contratos,
   que um head faria, que um supervisor faria"), no TOM DE QUEM ACOMPANHA, não de quem acusa: a 1ª leva ("reclamar de
   nós", "usar contra nós") ele mandou suavizar no mesmo dia, porque "outras pessoas também terão acesso". Hoje: os
   clientes que pedem mais atenção, os itens do contrato abaixo do esperado e onde, as 5 usinas que mais ajudam a nota,
   o que mudou e qual setor acompanha (por isso a tabela dos insights leva o "Setor dono", a torre da regra), e as usinas
   há mais tempo sem ronda e as OS urgentes aguardando. Pergunta nova só entra se o dossiê de agora a responde.
2. **O portfólio** (`/t/comando/insights/portfolio`, o pedaço `_insights_portfolio.html`): uma linha de parecer
   (`_parecer`: a nota do portfólio, os clientes abaixo de 55, os que caíram 5 pontos ou mais), a faixa baixa dos
   números (cumprimento, abaixo de 55, saúde, insights abertos, tamanho do portfólio) e o funil: à esquerda os clientes
   do pior cumprimento para o melhor, cada um com a faixa de blocos (uma usina por bloco, na cor da nota) e o item que
   puxa; à direita o cliente escolhido (o pior abre sozinho) com o porquê em texto (`_motivo_cliente`), a média de cada
   item da nota nas usinas que o mediram (`_itens_do_cliente`) e as usinas da pior para a melhor, todas numa rolagem fina
   (a do Nexus) dentro do painel. O painel vai ATÉ A ALTURA DE 10 CLIENTES da lista e é menor quando o cliente tem
   poucas usinas (Levi, 19/11/2026: primeiro "o mesmo tamanho de 7 cards de clientes [...] caso a quantidade de usinas
   passe, você só bota um scroll", depois "aumenta para 10 [...] se a usina for inferior, ele se ajusta à usina"; a
   linha do cliente tem altura fixa, `--inf-cli`, e o painel usa `max-height`). A usina aberta faz o painel CRESCER o
   que ela ocupa ("quando eu expandir a usina, o tamanho expande junto, para caber o texto": o `comando-insights.js`
   soma a altura das abertas no `max-height`; fechou, volta), e o nome e o porquê dela deixam de ser cortados. O
   painel não é mais sticky (o chat é): escolhido um cliente lá de baixo, a página sobe até o painel, logo abaixo do
   chat. Cada usina abre com os quatro itens e o que o Nexus mediu, os insights abertos dela (o link leva ao
   cartão do insight na lista do motor, `?abrir=`), o **Abrir prontuário** (`/t/campo/usinas/<uid>`) e o **Perguntar à
   Nexus IA** com a pergunta pronta, que o `comando-insights.js` escreve na caixa do alto e manda.
3. **A lista do motor de regras SAIU DA TELA** (Levi, 19/11/2026: "pode tirar esse insights do motor de baixo"): no
   pé fica só o link "Ver a lista dos N insights abertos do motor de regras" (`?lista=1`). Ela continua inteira para
   quem chega por link, porque o sino, a Caixa, a conversa (`_titulo`, agora com `?abrir=`) e a volta das ações levam
   a ela: aparece com `?lista=1`, `?abrir=`, ou um filtro (`sev`, `regra`, `torre`, `concluidos`; o formulário dos
   filtros leva `lista=1`). O "Ver as regras" da Caixa vai a `?lista=1#ins-regras`. O aviso do login e o dos retornos
   só aparecem com a lista.

Regras:
- A conta é a da Visão gerencial (`gerencial_tela.dados_gerencial`, cópia de 1 minuto): nada se recalcula aqui. O mês é
  o vigente, parcial até ontem; a comparação é com o mês anterior.
- **Sem o valor dos contratos** no pedaço e no dossiê da IA (ele é da Visão gerencial, que só o administrador e o setor
  marcado abrem); o "Ver na Visão gerencial" só aparece para quem a abre (`_pode_gerencial`). Sem nome de pessoa.
- O porquê só fala do que foi medido: item que nenhuma usina mediu fica fora; usina sem nota diz quantos itens tem.
- O insight vai ao cliente pelo nome da usina normalizado (sem acento, minúsculo); insight sem usina conhecida conta só
  no total do alto.
- Os dois pedaços vêm por trás para a lista do motor abrir na hora: a conta fria do portfólio levou 26 a 30 s no PC
  (19/11/2026, 144 usinas); o pedaço tem ~480 KB (23 KB com gzip).
- **O portfólio não segura o pedido** (`gerencial_tela.dados_gerencial_sem_esperar`, 19/11/2026): logo depois do deploy
  das 14:29 o Levi abriu a tela e ficou em "Lendo o portfólio…" até a conta fria acabar ("cadê os clientes?"). Como o
  motor dos insights: com a cópia em dia, ela; vencida (mais de 1 minuto), ela mesma na hora e a nova por trás; sem
  cópia, a conta começa por trás e o pedaço volta "Montando o portfólio" com `data-ins-repetir`, que o
  `comando-insights.js` pede de novo a cada 5 s (até 30 vezes; a falha de rede tenta de 10 em 10 s com o aviso no
  lugar). A Visão gerencial segue com a `dados_gerencial`, que espera.

Desenho: um nível de superfície (a lista de clientes no fundo, o cliente escolhido é o único cartão, as usinas são
linhas dentro dele); cor só para estado. A faixa de blocos e as barras dos itens são o desenho do Tracker e do BarList do
Tremor, feitos à mão (sem biblioteca).

Prova:
- `tests/test_comando_insights_portfolio.py`: a ordem dos clientes e os totais, o porquê do cliente e da usina, o parecer,
  as seções do dossiê sem o valor do contrato, a página com os dois pedaços, o funil (o pior aberto, o prontuário, a
  pergunta pronta) e a pergunta levando o dossiê ampliado;
- com o dado real (bancada só de leitura, 19/11/2026, sem os contratos e o COS no PC): 144 usinas, 16 clientes, 521,0 MWp;
  cumprimento 79 (131 com nota, 12 abaixo de 55); Renogrid o pior (50, caiu 6, puxado pelos Prazos de OS e Rotinas);
  183 insights críticos e 183 de atenção (conferido na contagem do motor: são iguais de fato).

### O cabeçalho do cliente que sobe e a usina com o Nexus Insights (19/11/2026, à tarde)

Levi, 19/11/2026, depois de ver no ar: no cliente, "quando desce um scroll, aparece a animação dessas informações do cliente
indo para cima e diminuindo. Então, ficaria Athon, tantos MWp pico, 10 usinas, tantos por mês, e os cardzinhos também iriam
subir"; na usina, "eu queria que a informação fosse uma mescla do que a gente tem agora com o que a gente tem no Nexus
Insights".

- **O cliente** ganhou três cartões na capa (a nota do contrato no mês, o fim do contrato e as obrigações atrasadas; sem
  ficha de contrato, "sem ficha" e "—", nunca "em dia"). Ao descer além de `ABRE` (90 px), a barra presa logo abaixo do
  topo do Nexus ABRE numa animação de tempo (`encolher`, `abrir`, `fechar`, Web Animations): o nome, os MWp e a
  legenda (usinas e valor por mês) saem do lugar e do tamanho da capa e encolhem até a barra; os cartões sobem e somem um
  depois do outro e as etiquetas descem no lugar. Acima de `FECHA` (40 px), o caminho de volta. A 1ª versão era presa à
  posição do scroll e, parada no meio, deixava os dois textos sobrepostos (Levi: "dá uma bugada, não está soando como
  animação!"): o scroll só decide abrir ou fechar, e o estado final é de classe (`vg-barra--aberta`, `vg-cli-aberta`). A
  barra é só desenho (`aria-hidden`): o mesmo texto está na capa. Até 1100 px a barra perde a legenda; até 820 px, as
  etiquetas além da 1ª. `&rolar=200` abre a página já descida.
- **Os blocos que descem até a barra da usina** (Levi, no mesmo dia: "Faça animação de quando eu descer. Essas barras,
  tipo, descerem e encontrarem cada uma barra, encontrar sua usina"): junto com a barra do alto (`ABRE`), a tampa de cada
  bloco (a cor da nota, em losango) CAI na vertical até a altura da linha da usina na tabela, vira barra e DESLIZA até a
  barra de potência, que enche quando ela chega e pisca (`voar`, `gota`). O bloco fica apagado no parque (`b.fora`: sem
  número e sem a energia). Subindo (`FECHA`), o caminho de volta (`voltar`). As gotas moram no documento
  (`position:absolute`), então quem rola durante o voo as vê chegar no lugar certo; o intervalo entre elas encolhe no
  cliente grande. No cliente, a barra de potência começa vazia até o voo (o número em MWp ao lado está sempre lá); no
  portfólio, enche ao abrir, como era. Provado no Edge comandado (19/11/2026, Athon): as 10 barras cheias depois da
  descida, nenhuma gota sobrando, vazias de novo ao subir e cheias de novo na 2ª descida.
- **O parque recolhe e a tabela sobe** (Levi, no mesmo dia: "não vai ficar um espaço vazio cinza lá em cima [...] A
  tabela sobe e a tabela já fica ali [...] Ela já ocupa esse espaço"): com a barra aberta, a seção do parque (já
  apagado) encolhe até o cabeçalho da tabela encostar na barra do alto, na rolagem em que a pessoa está (`recolher`; a
  altura final é medida, não chutada), e as gotas caem já na tabela no lugar novo (os blocos são medidos ANTES de o
  parque recolher; as linhas, DEPOIS). Voltando ao alto (`FECHA`), o parque abre de novo (`expandir`) e os blocos sobem
  como na entrada (`PARQUE.replay`), com as barras esvaziando. Dois cuidados: a página guarda embaixo a altura que falta
  enquanto o parque está fechado (no cliente pequeno, a página ficaria mais curta que a tela, o navegador puxaria a
  rolagem para o zero e tudo fecharia de novo, num vai e volta), e a âncora de rolagem do navegador fica desligada
  nesta página (`overflowAnchor`), senão ele compensaria a altura e seguraria a tabela no lugar.
- **O "!" ao lado do nome** (Levi: "essas informações poderiam estar em uma exclamação ao lado do nome"): o como ler de
  cada nível (o anel do portfólio, os blocos do cliente, a nota e os insights da usina) e o de onde vem saíram do texto
  solto e foram para o "!" amarelo padrão do Nexus (a mesma marcação do `_explica.html`), ao lado de "Portfólio Grid
  Co.", do nome do cliente e do nome da usina. Embaixo de cada nível ficou só a hora do dado.
- **A usina** virou duas colunas: à esquerda a nota do contrato com a conta de cada item (como era); à direita o **Nexus
  Insights** da usina, pedido à parte (`/t/comando/visao-gerencial/usina/<uid>/insights.json`): os insights abertos (não
  concluídos), do mais grave para o menos, cada um com o selo de gravidade, o título (sem o nome da usina, que já está no
  alto), a regra, a torre, com quem está, o que a regra viu, o que fazer, "Abrir a tela" e "Abrir no Nexus Insights"
  (responder, assumir e a conversa ficam lá). A janela é AGORA: o filtro de mês vale para a nota, não para os insights, e
  a tela diz isso. Embaixo do título, três cartões: a pontuação no Nexus, o fim do contrato e o valor no contrato.
- **A ligação do insight à usina passou a usar o id** (`regras._insight(..., usina_id=)`, `usinas.uid_do_insight`).
  Conferindo a mescla contra a tela do Nexus Insights com o dado real, 142 de 144 usinas batiam: os 3 insights da Macaíba
  1 caíam em outra usina de mesmo nome no cadastro (a ligação era só pelo nome sem acento, e o último homônimo vencia; a
  Linhares 1 tem duas usinas mobilizadas com o mesmo nome). As regras que sabem o id o gravam (R05, R06, R07, R11, R13; a
  N01 quando a normalização traz); sem ele (R03, que só tem o nome), vale o nome, como antes. Vale também para a contagem
  de insights do Usinas 360° › Usinas, que lê o mesmo `_usinas_montadas`. Depois do conserto, na bancada: dos 366 insights
  abertos no Nexus Insights, 362 aparecem na usina certa e nenhum se repete; os 4 de fora não são de usina da carteira (2
  de uma usina fora das 144 e 2 de equipe do PCM, a R09).
- Prova: `tests/test_comando_gerencial_mescla_19_11.py`.

## Contestações e Prévia: visão do contrato (no Comando desde 12/11/2026)

Vieram da torre Contratos e clientes, que saiu do menu (Levi, 12/11/2026: "contestações, você vai jogar para o comando,
prévia visão do contrato, você vai jogar no comando"). São as duas últimas telas da torre: `/t/comando/contestacoes` e
`/t/comando/visao-do-contrato` (esta, de todos). As views e os templates moram aqui
(`nexus/torres/comando/contestacoes_tela.py`, importado no fim do `__init__` como as demandas); **as regras, a chave, o
que cada setor vê e o desenho da Prévia estão em `nexus/contratos/CLAUDE.md`: leia lá antes de mexer.** Os endereços
antigos (`/t/contratos/...`) redirecionam e a marca do setor na tela antiga vale na nova (`setor_telas.RENOMEADAS`).

## O visual
**A ordem da Caixa de entrada (Levi, 12/11/2026):** o título só (sem a pergunta da tela e sem o "todas as torres · conta das HH:MM", "inútil"); os números dos insights no alto, como KPI, antes das demandas ("não faz sentido ter criar demanda de setores e depois seus insights"), cada número leva à sua lista; o **Sem dono vem recolhido**, só com o contador ("senão a rolagem é infinita"), e abre pelo número do alto, pelo clique ou pelo endereço de um insight dele (`insights.js`); o botão "Temas do meu setor" ao lado da Nova demanda ("eu não achei um de cadastro os temas").

Uma lista numa superfície só, uma linha por insight que abre ao clicar (Levi: "não sou muito fã dessa barra lateral em
vermelho, temos muito dela... poderia fazer algo diferente?"): a gravidade é um selo (ponto + palavra), sem faixa nem
borda colorida; à direita, com quem está (as áreas avisadas e o retorno, ou o dono). Aberta: o que a regra viu, o que
fazer, as áreas e os retornos, e as ações.

## As regras da casa aqui
- **A lista vem leve; o miolo vem ao abrir** (03/11/2026, Levi: "cliquei em nexus insights e travou tudo"). Medido com o
  dado real: 327 insights, a página com todos os miolos dava 2 MB, 1.310 formulários e 12.544 campos, e o navegador
  travava. Agora a linha vem na página e o miolo (5,5 KB) vem por `/t/comando/insight/corpo` quando a pessoa abre
  (`insights.js`); a página caiu para 320 KB e 4 campos. Só os "Pedidos para o seu setor" da Caixa vêm abertos. O
  endereço com `#ins-...` ou `#conv-insight-...` (o sino, a volta de uma ação) abre o dele; sem JavaScript, `?abrir=<id>`.
- **Insights e Caixa nunca esperam a conta** (`motor.sem_esperar`): sem a cópia (o Nexus acabou de subir, e todo push
  reinicia), a conta começa por trás e a tela diz que está calculando e se atualiza em 10 s; o Assumir recusa até a
  lista existir. A conta fria levou 19 s no PC (sem o Andamento, que no servidor soma) e segurava a página.
- **O id do insight é estável** (`regra:objeto`, ex.: `N01:16702`, `R07:<usina_id>`): é por ele que o Assumir sobrevive
  à próxima conta. Mudar o objeto de uma regra solta o que foi assumido.
- **A torre é o dono** (o setor vê as torres liberadas em Base → Acessos): sem cadastro de cadeira. A Caixa de entrada e
  o sino filtram por `motor.torres_da_pessoa()` (`setor_telas.acesso`; o administrador vê tudo).
- **Fonte que falha não derruba as outras**: vira `regras[id]["erro"]`, a tela de Insights diz "não leu" e a Caixa avisa.
- **O sino nunca calcula na página** (as cópias do motor, das conversas, dos pedidos e dos avisos): sem nenhuma cópia,
  não sai número e a conta começa por trás. Conta os avisos das OS da pessoa, as menções sem ler e os pedidos de retorno
  pendentes para as áreas dela. **Os insights sem dono não entram no sino** (Levi, 04/11/2026: "tira insights sem dono
  do sino"; eram mais de mil e escondiam o resto): ficam na Caixa de entrada.
- **Concluído some da Caixa** e fica concluído enquanto a regra seguir apontando (alguém já tratou); Reabrir
  volta. O livro só acrescenta; quem e a nota só cifrados.
- Escrever regra nova: a função pura em `regras.py` (com teste de dado inventado: o caso e o vizinho que fica fora),
  a entrada em `REGRAS` e a leitura em `motor.FONTES`. Fonte nova no banco: governança antes (nexus/dados/CLAUDE.md).

## Prova
`tests/test_comando_insights.py` (cada regra com o caso e o vizinho; o motor com uma fonte quebrada; o Assumir cifrado e
sem repetir; a Caixa só das torres do setor; o sino sem os insights e sem cópia; a lista leve com o miolo ao abrir; a tela
sem cópia que não espera; a Caixa de todo setor). Os testes da torre (`test_torres.py`,
`test_casca_inicio.py`) passaram a esperar o Comando com a Caixa de entrada e os Insights prontos.
`tests/test_comando_pedidos.py` (Fase 3: um pedido por área com prazo obrigatório, só a área responde, o prazo
(atrasado, vence hoje, no prazo) e as medianas do painel com linhas inventadas, a Caixa, o sino, a página da OS e o
Tempo de resposta); `tests/test_comando_conversa.py` (Fase 2); `tests/test_comando_avisos_atribuidas.py` (a OS criada
para a pessoa, o lote e quem a pessoa é no Fracttal); `tests/test_comando_avisos.py` (os avisos das OS: a
execução pela lista central de mentira, a solicitação com os nomes cifrados, o sino com o card e o Marcar como lida
(os dois formulários no caminho da rota), o "Marcar todas", o caminho aberto no portão de todo setor e o gancho da
aprovação) e o `test_aprovar_chama_o_gancho_do_aviso_de_quem_pediu` do
`tests/test_oscreator_solic_pcm.py`.

## Os expurgos do contrato na nota de cumprimento (22/11/2026; `nexus/comando/expurgos.py`)

Levi, 19/11/2026: "una as informações de contrato, enfim, Nexus Insights, e aí aplique esses expurgos que estão no
relatório"; a ordem combinada foi o cadastro das limitações (Performance › Limitações), depois este cálculo, depois o
cruzamento com a planilha de tickets. Em 22/11: "agora segue com o cálculo dos expurgos".

- **Quem diz o que expurga é o contrato (a "opção A")**: as regras de "Disponibilidade e desempenho" que falam em tirar
  da conta (exclusão, expurgo, curtailment, "não incidem", "saem do tempo planejado") são lidas contra a LISTA DA GRID,
  cinco categorias que vêm do modelo de proposta da Grid e dos contratos: queda da rede (distribuidora, transmissão, ONS,
  agentes externos), limitação imposta (curtailment, restrição de injeção), força maior, pedido ou responsabilidade da
  contratante, garantia ou erro do fabricante. A categoria só vale para o cliente se a cláusula dele a cita; a cláusula
  diz também a que se aplica (disponibilidade, PR, ou os dois quando não diz). Contrato sem cláusula de exclusão não
  expurga nada. A regra que diz o que NÃO é expurgo (SEMP: "Passivos de obra NÃO são expurgo") fica fora, e as que pedem
  aviso, evidência, protocolo ou validação viram "Para valer, o contrato pede" no texto (o Nexus não confere). Editar o
  texto da regra no Comando › Contratos muda o expurgo.
- **O que entra na conta hoje** (o Nexus registra): a QUEDA DA REDE e a LIMITAÇÃO IMPOSTA (o cadastro de Performance ›
  Limitações, só a sem responsabilidade da Grid e com a potência). Força maior, contratante e fabricante a tela cita, mas
  ainda não entram (o Nexus não registra esses eventos).
- **A queda da rede é a do COS** (Levi, 22/11/2026: "Sobre o OS de religamento, não. A gente vai contar como queda [...]
  que tá ali na parte de ocorrências do COS. [...] Lá eles ligam o OS, um tipo de tarefa, se for religamento remoto ou
  não, e se houve queda de geração. Então vai contar lá"; a 1ª versão, do mesmo dia, contava toda OS de religamento pelo
  tempo da OS): a ocorrência do COS com a geração parada (`nexus_cos_normalizacoes`, normalizadas e abertas,
  `geracao_parou` = 1) ligada a uma OS de religamento (a OS ou uma relacionada, família `queda` da
  `falhas_performance · disponibilidade_os`). O TEMPO é o do COS (início à normalização; a aberta, até o fim da janela),
  e só a parte em que a OS estava aberta (o que a disponibilidade oficial descontou); da OS vem a potência afetada. No
  mesmo horário, cada equipamento conta uma vez (a maior fração) e a soma tem o teto da usina, como na plataforma. Medido
  em 22/11: em novembro, 3.362 h de sol pelas OS contra 1.376 h pelo COS (OS de 252 h para paradas de 0 a 4 h).
- **A disponibilidade** devolve essas horas: + 100 × h-eq ÷ (12 h × dias), com teto de 100. Usina com duas linhas no
  Gerencial, pesada pela potência como a disponibilidade dela. **Limite conhecido:** a plataforma não publica a perda por
  família por usina, então o expurgo não sabe quanto da perda oficial foi da queda; na Thopen, cuja disponibilidade a
  plataforma calcula também pelo COS, ele pode devolver mais do que a queda descontou (22/11: Araçoiaba da Serra IB
  perdeu 1,5 h-eq e o expurgo devolve 4,8), e o teto de 100 segura.
- **A geração e o PR** somam a energia expurgada: a perda à potência nominal (a da plataforma, kWp × horas de sol; e
  kW retidos × horas de sol da limitação) VEZES a geração média da usina nas horas de sol do mês (geração ÷ (kWp × 12 h
  × dias)). À nominal o PR inflava (a usina gera uns 20 a 35% da nominal na média das 12 h; o relatório de Performance da
  Ana pondera pela irradiação do dia, que o Nexus não tem por usina). Sem a potência ou os dias, a energia não entra.
- **A tela**: cada item afetado ganha "O expurgo do contrato" (o que saiu, as OS, a cláusula e o número sem o expurgo);
  o "!" da nota explica. O cliente leva `expurga` (as categorias que o contrato dele cita). Cada usina leva também
  `com_expurgo` ({mês: disp e PR com o expurgo}, 26/11/2026): a aba Indicadores do Comando › Contratos mostra a
  disponibilidade expurgada por usina e mês com esta mesma conta (`nexus/contratos/CLAUDE.md`).
- **Medido no dado real em 22/11/2026** (banco de verdade, contratos de produção de 18/11), com a queda do COS: em
  novembro 52 de 131 usinas com nota mudaram (ganho médio de 14,4 pontos; o maior, 33), em outubro 60 de 130 (16,4; o
  maior, 50); por cliente em outubro, sem → com: Thopen 71 → 81, Athon 78 → 89, Axis 50 → 59, GreenYellow 78 → 82. Os
  clientes sem cláusula de exclusão (Renogrid, E1, Sal Energia, Qair, Elis Energia, Faro) não mudam.
- Prova: `tests/test_comando_expurgos_22_11.py` (contratos e números de mentira, a montagem inteira).

## A conta do relatório de performance e o SLA de religamento (28/11/2026; `relatorio_conta.py`, `relatorio_kpi.py`)

O porquê e as decisões do Levi estão no `nexus/contratos/CLAUDE.md` ("O PR e a disponibilidade pela conta do
relatório"). Aqui, a conta:
- **PR** = Σ geração ÷ Σ dias (irradiação efetiva × fator de temperatura × kWp da UFV ÷ 1000), as regras do
  `perdas_novas.py` do Relatorios_Grid portadas uma a uma (`ipoa_ok_dia`, o GHI de 1 a 12, a prevista ÷ dias do mês). A
  geração é a soma dos inversores; o multimedidor só nas três da Apolo que o usam. O fator de temperatura só com o
  coeficiente da Info Geral; a Apolo sem ele. Duas abas da mesma usina (o nome antigo e o novo) contam o dia uma vez.
- **Disponibilidade** = 1 − Σ (horas de 06 a 18 h × peso) ÷ (dias até ontem × 12); o peso é a potência do equipamento ÷
  a da UFV (aba Equipamentos). Sem a potência do equipamento, a parada fica fora da conta e conta em `paradas_sem_potencia`.
  A expurgada só soma as horas depois do `corte` de cada parada (`relatorio_conta.classificar`). **Desde 14/12/2026 o
  padrão é expurgar:** o `corte` só existe na parada marcada como culpa da Grid ("sim"; o "parcial" antigo vale como
  "sim", e aí conta a parada inteira); a fora do prazo ou sem fim vai para análise (o alarme) sem contar; o contrato sem
  prazo cadastrado dá a situação `sem_prazo` (expurga, sem alarme). **A Thopen** conta a disponibilidade na janela do
  cliente, 07:30 às 17:30 (`relatorio_conta.disponibilidade_na_janela`, chamada pelo `kpi_mes.sla_pela_media`): base de
  10 h por dia; o PR expurgado dela segue as 12 h.
- **PR expurgado** = (geração + a energia que saiu) ÷ o mesmo denominador; a energia que saiu = horas antes do corte ÷ 12 ×
  irradiação efetiva do dia × kWp do equipamento ÷ 1000, mais a limitação imposta pela distribuidora (a causa diz
  "restri": horas × kW ÷ 1000 × (1 − a fração que ficou)).
- **O prazo** no nível que o peso atinge, contado só na janela do contrato (`fim_do_prazo`), com o prazo de fim de semana
  quando o contrato tem; a regra da usina ("cliente|pedaço do nome") vence a do cliente.
- **O PR acima de 100%** conta desde 14/12/2026 e a linha leva `sinal_etm = anomalia_etm` (`relatorio_kpi.PR_ANOMALO`);
  antes ficava vazio como leitura errada.
- **O dia sem geração** (14/12/2026): com a usina parada o dia inteiro (as paradas do dia, a rede incluída, cobrem as 12
  h × a usina), conta no PR; senão é falha de coleta, sai do PR e a linha leva `sinal_etm = falha_coleta` (junto com a
  anomalia: `anomalia_etm+falha_coleta`). Detalhe e medida em `nexus/contratos/CLAUDE.md`.
- **A parada da planilha sem fim** conta até 01/10/2026, quando o COS assume (a Ibirapuã I ficou "aberta" desde 09/01).
- **A parada digitada duas vezes na planilha** (23/12/2026) conta uma: mesma usina, equipamento, início e OS
  (`_juntar_repetidas`). Fica a de fim mais tarde, que contém a outra, com a decisão da outra se não tiver a dela; a sem
  fim cede para a que tem. Eram 49 pares, de 03/2025 a 08/2026, somando as horas duas vezes. Medido com o banco, sem
  gravar: 16 meses de usina mudam, 6 deles fora dos relatórios emitidos (a disponibilidade sobe até 0,65 ponto); a
  contagem sai em `rel["tickets"]["repetidas"]`.
- **O livro:** `kpi_mes.publicar` chama `relatorio_kpi.ler_e_montar` (uns 25 s de leitura, menos de 1 s de conta); as
  linhas dele trocam as de antes mesmo no mês fechado (`mesclar(trocar_sempre=)`), com a meta da Visão gerencial; a
  fonte que não abre (menos de 30 abas, Tickets vazio) não troca nada. Na mesma volta grava o retrato das paradas
  (`nexus_paradas · fato_parada_religamento`, só quando o sha muda). A decisão da tela vai ao `nexus_paradas_decisoes ·
  fato_validacao_parada` (só cresce); vale a mais nova de cada parada, depois a coluna da planilha.
- Prova: `tests/test_comando_relatorio_conta_28_11.py` e `tests/test_comando_relatorio_kpi_28_11.py`.
