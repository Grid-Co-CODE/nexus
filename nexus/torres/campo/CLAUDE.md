# CLAUDE.md — torre Usinas 360° (o id `campo`)

**O nome (05/11/2026):** a torre se chamava "Campo · App". Levi, pelo Scrum master: "Quero ideias de nomes
alternativos para o campo 'Campo app'. Como ele engloba pendências e visão geral do supervisor queria que tivesse um
nome mais aberto, até para botar a visão do cliente também junto!"; depois, "Usinas 360°" e "Mande!". Só o nome que
aparece mudou (`TORRE.nome`, a descrição do Início e os textos das telas que diziam o nome): o id `campo`, o
`/t/campo`, as chaves `campo/<tela>` dos Acessos e os livros ficaram, para nenhum link, favorito, acesso ou teste de
rota quebrar. No menu, logo abaixo de Comando (`ordem=5`; no mesmo dia: "usina 360 abaixo de Comando"), e a
Zeladoria logo abaixo de Chamados (`ordem=55`). O Nexus não tem busca no menu: nada a normalizar no "°".
Abaixo, "Campo · App" é o nome de quando cada coisa foi feita.

**A Usinas (a lista das usinas e o prontuário) entrou aqui em 16/11/2026** (Levi: "Usinas sai de comando e
vai para Usinas 360 abaixo de Visão do responsável!") e é o 1º item desde 22/12/2026: o endereço é
`/t/campo/usinas` e a chave `campo/usinas`, mas o código e os templates ficaram no Comando (o `bp_usinas` de
`nexus/torres/comando/__init__.py`); a regra e a prova estão no `nexus/comando/CLAUDE.md`, seção "Comando > Usinas e o
prontuário".

A visão do Nexus sobre o trabalho de campo. **Nenhuma tela abre o painel do App nem aponta para o Azure** (Levi,
05/10/2026: "quero parar de referenciar o Azure e ter uma visão nossa!"): todas leem o banco do Nexus (API db_performace).
Leia também o `CLAUDE.md` da raiz e, antes de pôr dado novo no banco, o `nexus/dados/CLAUDE.md` (PRIORIDADE 0).

## Regra: tudo em paralelo (Levi, 04/10/2026)

"Por hora todas as decisões para o Nexus são paralelas, não deve afetar o funcionamento atual." Nada aqui escreve no
App nem no Fracttal. Devolver OS e encaminhar ponto continuam no App. Sem link para o painel do App e sem
"Abrir no App". **A OS aparece só com o número, sem "#"** (Levi, 05/10: "Em OS tira esse #").

**Exceções: a decisão da PT** (Levi, 05/10: "Técnico faz APR e PT -> Chega no PG -> Atualiza para os steakholders ->
Atualiza na aprovação de PT -> Supervisor faz -> Fica salvo!"; ver "Aprovação de PT no Nexus" abaixo) **e a
Aprovação de OS** (desde 05/11/2026 o quadro por fatos, com o Aprovar no cartão e em lote: o Concluir do OS Creator, com
o login do Fracttal de quem clica, como no OS Creator Web; ver "Aprovação de OS").

## As telas

**A ordem do menu (22/12/2026, a lista do Levi):** Usinas (a que abre ao clicar na torre), Visão do responsável, Visão do
gestor, Aprovação de OS, Almoxarifado, Mapa de equipe, Rondas, Ranking de pontos, Clima e risco e Guia do App. A Central
de atenção e a Verificação de OS estavam na lista e saíram no mesmo dia, com o "pode construir" dele: a 1ª entrou na Visão
do responsável, a 2ª na Aprovação. O 11º da lista dele repetia o Mapa de equipe e o Clima e risco não aparecia: ficou
nesse lugar. As telas só do cliente seguem entre si na ordem de antes (Visão do cliente, Chamados, Rondas). Tela nova
entra onde o Levi disser, e a ordem está cravada em `tests/test_campo_ordem_menu_22_12.py`.

| Tela | De onde vem | Quem calcula |
|---|---|---|
| **Visão do responsável** (12/10/2026) | o **Painel** (28/10/2026, a tela inicial de um responsável: seis quadros, ver "O Painel do responsável" abaixo) e três blocos: Performance (meta do Gerencial publicada, diário da disponibilidade, sinais da Confiabilidade), Acompanhamento (Central e PT, a limpeza das Rondas, chamados de `nexus_chamados`, extintores do HSEQ) e, desde 18/10/2026, Manutenção (as tarefas das OS do Fracttal em `nexus_os`, os motivos do PCM, a programação). A aba Ranking das equipes saiu em 09/11/2026 (abaixo) | `campo/responsaveis.py` (junta; cada número é da tela dona), `campo/manutencao.py` (a conta do bloco Manutenção e das Pendências de OS do Painel) |
| **Visão do cliente** (05/11/2026) — **só do cliente desde 09/11/2026** (`Tela.so_do_cliente`: o Comando do cliente e do Modo cliente; sai do menu da Grid e da lista dos setores da Grid em Base → Acessos, e o endereço leva a Grid à Visão do responsável) | o tempo real da plataforma (a Entrada, pela ponte só de leitura) + o Gerencial (a meta, a mesma linha da Visão do responsável) + o quadro de Garantias (os chamados de equipamento, desde 16/12/2026; antes, os da distribuidora) + `fato_tarefa_os` (as OS) + `fato_programacao` (a próxima visita) | `campo/visao_cliente.py` (junta; nenhuma conta nova, ver "Visão do cliente" abaixo) |
| **Chamados** (16/12/2026) — só do cliente (`so_do_cliente`; a Grid vai à tela dona, Chamados › Garantias) | a cópia do quadro de Garantias que o OS Creator guarda (a TODOS) + as observações da equipe no banco | `campo/chamados_do_cliente.py` (o conteúdo do `relatorio_chamados.dados`; ver "O Modo cliente sem setores" abaixo) |
| **Mapa de equipe** (08/11/2026) | os pontos de posição que o celular do técnico (Nexus Field) manda às três rotas públicas `/t/campo/equipe/...` + o cadastro (técnicos de campo ativos, coordenada das usinas) + a malha do IBGE (só para a cidade) | `campo/equipe/` (as réguas, os pontos, a situação, os deslocamentos; ver "Mapa de equipe" abaixo) |
| ~~Ocorrências~~ (18/10/2026, **SAIU em 15/11/2026**) | — (os endereços levam à Caixa de entrada do Comando) | o livro `nexus_ocorrencias` e `campo/ocorrencias.py` ficam (ver "Ocorrências com plano de ação" abaixo) |
| ~~Central de atenção~~ (05/10/2026, **SAIU em 22/12/2026**) | — (o endereço leva à Visão do responsável, com o filtro) | a conta `visao.atencao` fica: serve à Visão, ao Início, à Minha equipe, à R11 e aos e-mails |
| Aprovação de OS (quadro por fatos desde 05/11/2026) | fila de verificação do Fracttal INTEIRA (só GET) + nota e fechamento do livro do App + os anexos das OS (1 GET por OS, lido por trás, e as fotos pelo S3) + as respostas e o GPS de cada foto (a leitura rápida: 2 GET por OS, sem baixar foto) + o tempo de execução da tarefa (`real_duration`, na própria fila) + o Responsável O&M da usina (cadastro); aprovar é o Concluir do OS Creator, no cartão ou em lote | `campo/prefiltro.py` (as colunas) sobre a conta pronta das regras copiadas do App; `campo/prefiltro_fundo.py` (as fotos e a leitura rápida) |
| ~~Verificação de OS~~ (11/12/2026, **entrou na Aprovação em 22/12/2026**) | a mesma fila + 3 GET por OS lidos por trás (anexos, subtarefas, recursos) + o livro `nexus_verificacao_os` | `campo/verificacao_os_nota.py` (a nota no servidor), `campo/verificacao_os.py` (a leitura), `campo/verificacao_os_registro.py` (o livro), `campo/verificacao_os_ia.py` (a IA). Ver "A Verificação dentro da Aprovação" |
| **Almoxarifado** (21/12/2026) | o andamento do inventário do PCM (`pcm/inventario/andamento.py`) + o saldo do Almoxarifado do PCM (`pcm/almoxarifado.montar`) + o cadastro (de quem é cada usina e o técnico) | nenhuma conta nova: `torres/campo/almox_supervisor.py` só recorta e soma por cliente e por supervisor. Ver a seção "Almoxarifado" abaixo |
| Permissões de trabalho → **em Segurança · HSEQ > APR e PT desde 09/10/2026** (`/t/hseq/apr-pt`; `/t/campo/pt` leva para lá). O código continua aqui (`pagina_pt`, a aprovação `/t/campo/pt/<número>`, os PDFs da PT e da APR); a regra de lá está em `nexus/torres/hseq/CLAUDE.md` | `fato_pt` (+ `pt_app_campo` para o texto) | `visao.pts` (conta nossa) |
| Rondas | `fato_ronda` (App, checklist da carga única, avulsa) + usinas mobilizadas do cadastro + `fato_fechamento` (última OS da usina) + a validação por foto (só sujidade e vegetação) | `visao.rondas` (conta nossa) |
| Ronda avulsa (`/t/campo/rondas/avulsa`) | lançada à mão no Nexus, com o login do Fracttal | `campo/ronda_avulsa.py` |
| **Ranking de pontos** (13/10/2026) | `ranking_app_campo` (o placar do ciclo, que o App publica) | **o App** (`_ciclo_v2`); o Nexus só mostra (ver "Ranking de pontos" abaixo) |
| ~~Rotas do dia~~ | saiu do menu em 12/11/2026 (era o lugar reservado, com um aviso para programador); volta quando existir (programação do PCM + localização das usinas). O endereço leva à Visão do responsável | — |

**Saíram em 08/10/2026: Ordens de serviço, Imagens da ronda e Ranking** (Levi: "ordens de serviço e imagens da ronda e
ranking são redundantes"): a nota do fechamento está na Aprovação e na Triagem, a comparação por região, equipe e
supervisor no Painel das Rondas, as fotos no histórico da usina. Saíram do menu, com rota, template, `campo/ordens.py`,
`visao.ranking` e os testes delas; `/t/campo/os` e `/imagens` levam à Visão do responsável (`TELAS_QUE_SAIRAM`, para quem guardou o
endereço). O `/ranking` voltou em 13/10/2026 com OUTRA tela, o Ranking de pontos (abaixo); a comparação por região e
equipe não voltou. O `_gestao_os` (a conta da antiga Ordens) saiu da cópia das regras do App na recópia de 09/10
(ver "As contas copiadas do App").

**Saíram em 09/11/2026: Zeladoria e Triagem de qualidade** (Levi, pelo Scrum master: "Exclua o campo 'Zeladoria' pois
já temos como uma página"; "Pode excluir o campo triagem de qualidade também, fica redundante pois aprovação de OS traz
isso e muito mais"). `/t/campo/zeladoria` (e a gaveta `/zeladoria/usina/<id>`) leva à torre Zeladoria > Criticidade (a
vegetação e a sujidade pela última ronda); `/t/campo/triagem`, à Aprovação de OS. As contas ficam: `campo/zeladoria.py`
é a da Zeladoria no banco (`zeladoria_banco.py`, a aba Zeladoria do 5080) e `campo/triagem.py` segue testada, sem tela.
Os serviços de terceiros do App (`visao.zeladoria`) ficaram sem tela junto com a Zeladoria.

**O Responsável UFV que entrou abre filtrado no nome dele** (Levi, 09/11/2026: "Se o usuário do nexus for algum
responsável por usina sempre que ele for acessar essas telas serão filtradas no nome dele"): a Visão do responsável, a
Aprovação e as Ocorrências já faziam; as Rondas passaram a fazer. É a
ficha das usinas (`usinas.responsavel_om_id`, `_responsavel_logado_pelo_cadastro`); o filtro continua trocável, o
"Todos" vai como "*" (os links da tela o levam adiante: sem ele, o próximo clique voltaria ao padrão) e quem não é
responsável de usina (o administrador, o coordenador) abre em todas. Prova: `tests/test_campo_filtro_responsavel_0911.py`.

**As Rondas no Nexus Pocket (27/12/2026; `rondas_pocket_tela.py`, conta em `nexus/pocket/rondas.py`).** Quatro rotas só de leitura
debaixo de `/t/campo/rondas/pocket`, para o portão conferir a marca das Rondas: a lista (as últimas e as usinas sem ronda), as de
uma usina, uma ronda e as fotos dela. A chave é o `ronda_id` do fato, e não a OS: a ronda sem OS e a avulsa não têm número. Sem
filtro, quem é responsável, supervisor de campo ou gestor recebe as dele, como na tela. As fotos custam um pedido ao Fracttal: só
com a ronda aberta. O `visao.resposta_da_ronda` deixa de achar o checklist de parte das rondas; o Pocket contorna no
`pocket.rondas.checklist`, e as telas do computador seguem com a falta. Prova: `tests/test_pocket_rondas_27_12.py`.

Fora daqui: a "APR e PT" da torre HSEQ responde outra pergunta (OS de risco sem APR ou PT assinada).

## Ranking de pontos (13/10/2026)

Levi: "Quero que traga o ranking de pontos dos técnicos para o Nexus. Cria uma seção de Ranking de Pontos no App de
Campo!". É o placar do CICLO do App: a régua de 01/09/2026 revista em 30/09 (`_ciclo_v2` no `function_app.py`; o App
Setting `PLACAR_V2` diz se é ela que o técnico vê), a mesma da aba "Ranking por colaborador" do painel do App.

**Revisão de desenho (15/11/2026**, Levi: "segue com Ranking e Ocorrências"): saiu o número **"Líder"** (repetia os pontos
do 1º lugar do pódio, logo acima; ficam Classificados, Fora do ciclo e Média do mês) e a **procedência ficou num lugar
só**: o "calculado em" no canto; a hora em que o Nexus leu o livro foi para o "!" do título (até ali era também a barra
"livro do ranking do App · lido às"). **O e-mail do pódio FICA:** o RH paga o prêmio pelo e-mail (Fillipe Figueiró,
03/11/2026); a auditoria de 12/11 propunha tirar sem saber disso. Prova: `test_campo_ranking_ocorrencias_desenho_15_11.py`.

- **Quem calcula é o App, e o Nexus não recalcula** (`visao.ranking_pontos`, `campo/ranking.html`): o App publica o
  placar no livro `ranking_app_campo` (aba `Ranking`), de hora em hora aos :25, junto com os outros livros: 1 linha =
  1 técnico × 1 ciclo (o corrente e o anterior), com quem está FORA DO CICLO (o motivo, sem posição). Recalcular já deu
  errado aqui: a nota do coletor batia com a do painel do App em 14% das tarefas (05/10).
- **O ciclo do dia 20 ao 19** (App v362, pedido do Levi de 19/11/2026): o "Mês" segue AAAA-MM e é o NOME do ciclo, o mês
  em que ele termina (2026-11 = 20/10 a 19/11; 2026-12 = 20/11 a 19/12; até 2026-10, o mês do calendário); as datas vêm
  nas duas últimas colunas dos dois livros, "Início do ciclo" e "Fim do ciclo" (AAAA-MM-DD, dias de Brasília). A tela
  rotula "Ciclo de novembro (20/10 a 19/11)" (`_rotulo_do_ciclo`; o filtro vira "Ciclo") e abre no ciclo que tem o dia
  de hoje (`_ciclo_corrente`: vira no dia 20, não no dia 1; no dia 20, até a publicação dos :25, fica o mais novo do
  livro). Nada é recalculado. Os dias 20 a 31/10 contam em outubro e em novembro (decisão do Levi, só nesta virada): o
  "!" diz isso pelas datas que o App publicou (`_dias_nos_dois_ciclos`, sem data no código). O livro de antes da v362,
  sem as colunas, segue pelo mês, como antes. A corrida do campeão (set, out e nov) fecha em 19/11 e é do App.
- **Pessoa só pelo HMAC do e-mail** (`Técnico (HMAC)`, a API é de leitura aberta); o nome sai do cadastro do App na hora,
  e código sem dono fica "—" (a tela diz quantas linhas vieram sem nome), nunca o código.
- **O nome é o "Nome padrão" do cadastro, e o pódio traz o e-mail** (03/11/2026, Fillipe Figueiró: o 3º de outubro saiu
  com o nome curto igual ao de outro técnico, e o pódio vira pagamento no Caju). O `livros_app.pessoas_por_codigo` dá o
  `nomePadrao` do cadastro e, só na falta dele, o nome completo, que o `nome_curto` corta no primeiro e no último nome
  (o nome longo de um técnico virava o nome curto de outro). Vale para toda tela do Campo que acha a
  pessoa pelo código do App. O e-mail vai no pódio (`rk-email`) e no título da célula do nome nas tabelas.
- **A região é a de MAIS fechamentos do técnico no mês**, e quem diz é o App (a v320, 03/11; até a v319 era a do último
  fechamento: um técnico fez quase tudo na SP Leste 02 e saiu na SP Leste 05, onde fechou 3 tarefas).
- **As colunas são um contrato**: a tela lê pelo NOME, e `tests/test_campo_ranking_pontos.py` (`COLUNAS_DO_APP`) tem a
  mesma lista do `NEXUS_COLUNAS["ranking"]` do App, na ordem dele. A régua do mês (piso, teto, anulação, teto das
  rondas, mínimos, bônus) vem nas oito colunas depois do "Calculado em", e o "Como o App calcula" da tela usa esses números. Coluna nova
  só no FIM, dos dois lados.
- **O inventário do almoxarifado é uma parcela do total** (App v368, 22/11/2026; regra do Levi do mesmo dia): a coluna
  "Inventário (pts)", a última do livro, e o "Total (pts)" já a inclui. Vale 50 pontos por almoxarifado contado no mês
  do calendário, para quem enviou a contagem, por fora do teto das rondas e dos bônus, desde 20/11/2026 (o ciclo de
  dezembro); a recontagem pedida pelo PCM tira os 50 até ser enviada, e o App lê esse estado do nosso
  `nexus_almoxarifado_inventario · fato_evento_inventario`. A tela mostra a parcela (pódio "N de inventário", coluna
  "Inventário", o termo no "!") só no ciclo em que alguém a tem: sem ela, tarefas + rondas + bônus não fechavam o total.
  Prova: `tests/test_campo_ranking_inventario_22_11.py`.
- **Tela:** o mês (o corrente e o anterior) e a região que o App escreve; o pódio (os três primeiros), os números, a
  classificação e o "Fora do ciclo". Com uma região escolhida, a posição continua a do mês inteiro ("3º lugar no
  mês"): é a que o técnico vê no App. Desde 18/10/2026 (Levi: "a classificação é mensal, estamos no mês de outubro") a
  tela fala do mês ("Classificação de outubro de 2026", o filtro "Mês"; o App chama o mês de ciclo); o "Fora do ciclo"
  fica com o nome do App e a explicação no mouse, montada da régua que ele publicou ("O que significa fora do ciclo?
  quero que apareça a explicação ao passar o mouse nesse nome"); e o pódio é o das olimpíadas ("1°, 2° e 3° lugar quero
  estilo podium das olimpíadas"): o 1º no meio e no degrau mais alto, o 2º à esquerda, o 3º à direita, em ouro, prata e
  bronze (`--ouro`, `--prata`, `--bronze`); a página segue 1º, 2º e 3º para quem lê a tela.
- **As OS que não pontuaram cheio (18/10/2026)** (Levi: "Quando tiver OSs devolvidas ou anuladas quero que dê para
  clicar na linha e mostre qual foi a OS e o motivo!"): a linha da pessoa com devolvida, abaixo do piso ou anulada abre a
  lista do mês, com a OS, a tarefa, a situação, a nota, os pontos, o motivo e quando foi registrada. Abre na
  classificação **e no "Fora do ciclo"** (19/10/2026: no 1º livro, 12 dos 17 técnicos de outubro com lista estavam fora,
  e a linha deles não abria). A OS vai em verde e abre o card do OS Creator pelo número (`NexusOsCard.abrirFolio`; Levi,
  18/10/2026: "ao citar uma OS tem que ficar verde grid e deve ser possível clicar e ver o card da OS"). Quem lista é o
  **App**, no livro `ranking_tarefas_app_campo · Tarefas` (fato `ranking_tarefas` no catálogo; no banco desde a v287,
  19/10/2026, e o número de linhas por situação bate com as colunas do placar): pelo banco não fecha (a sessão do App,
  18/10/2026: o extrato do App não vai ao banco e a anulação depende da ordem por pontos; em outubro, 17 devolvidas nos
  fechamentos contra 43 no placar). O motivo é o do App: o texto da devolução pelo painel (a feita direto no Fracttal,
  quase todas hoje, vem "Devolvida no Fracttal: o motivo não passou pelo App."), o porquê da nota, ou "anulada por N
  tarefa(s) abaixo do piso no mês"; o "Registrado em" chega em UTC e a tela mostra em Brasília. Sem o livro, a linha diz
  que a lista ainda não chegou do App. A regra do "fora do
  ciclo" no mouse é a que a sessão do App confirmou: menos tarefas registradas que o mínimo (contam todas, inclusive as
  devolvidas e as de 0 ponto; ronda não), ou, tendo o mínimo, cumprimento abaixo do mínimo (só os dias já vencidos; sem
  nada programado, 0%). Régua em `sombra` no App = aviso de que o técnico ainda vê a pontuação de antes.
  Sem o livro, a tela diz que o ranking ainda não chegou.
- **A quantidade em cima e o "!" do título (29/10/2026).** Levi estranhou "280 rondas" e "2.000 tarefas" no mês:
  eram os pontos em cima.
  - **Tarefas e Rondas:** em cima vem quantas (tarefas registradas, rondas); embaixo, os pontos ("2.736 pts · 70
    contam", "280 pts · no teto"). Pedido dele: "acho bom botar primeiro a quantidade real e abaixo vir os pontos".
  - **O "!" ao lado do título** (`como_ler()`, `.rk-info`) explica cada coluna com a régua do mês, uma métrica por
    linha, com um fio entre elas ("separe os tópicos em linhas"). Fechado ao abrir a tela, abre por cima e fecha no
    clique fora e no Esc. O "Como o App calcula" do pé da tela foi para dentro dele.
  - **As contas citadas são as do App:**
    - tarefa = `max(0, nota - 60)` com nota no piso e GPS;
    - pontualidade = início até o programado + 30 min (`PONTUAL_GRACE_MIN`), uma marca por OS por dia, só nas OS da
      programação; a OS sem horário na programação conta como fora do horário (o `bool(None)` do App) e não soma
      ponto.
    Mudou lá, muda o texto aqui.
  - **Em aberto:** tirar da pontualidade a OS sem horário programado, que é decisão do Levi (medir antes).
- **O lado do App é o pacote** `C:\GridcoBuild\app-campo-docs\_propostas\ranking-pontos-nexus\` (`LEIA.md`,
  `aplicar.py --conferir`, o `.diff` contra a v262 que casa também na v263, e o teste do App). Enquanto o App não
  publicar com ele, o livro não existe e a tela diz isso; nada aqui depende da ordem.
- **Prova:** `tests/test_campo_ranking_pontos.py` (18 desde 29/10/2026; 7 mutações pegas na 1ª versão, uma delas a
  coluna com nome errado, e 2 em 29/10: os pontos de volta em cima e o "!" fora do título). No navegador, com o
  banco falso dos testes: escuro, claro, região e 390 px. A prévia de 29/10 usou os números reais de outubro do
  livro.

## Ocorrências com plano de ação (18/10/2026): SAIU em 15/11/2026

Levi, 15/11/2026: "mandei capar novas ocorrências mesmo, vai ser substituída por caixa de entrada em comando" e "tem que
matar esse caminho de ocorrências!". Saíram a tela (menu, lista, quadro, página da ocorrência, nova e os formulários), a
etiqueta "N ocorrências" no nome da usina na Visão geral, a seção "Ocorrências abertas pelo campo" do prontuário e a
conta da Central da usina (`central_usina.ocorrencias`). **Todo endereço antigo** (`/t/campo/ocorrencias` e
`/t/campo/ocorrencias/...`, GET e POST) **leva à Caixa de entrada do Comando** com 303, e nada se grava
(`ocorrencias_tela.py`, só isso). Os problemas da usina vão como demanda pela Caixa (as demandas entre setores).

**Ficam, porque é dado:** o livro `nexus_ocorrencias` (no banco e no catálogo, `fato_evento_ocorrencia`) e a conta dele
(`nexus/campo/ocorrencias.py`, com os testes da conta em `tests/test_campo_ocorrencias.py`). Em 15/11 eram 0 ocorrências
em produção. O desenho antigo está em `docs/superpowers/specs/2026-10-18-ocorrencias-plano-de-acao-design.md` e no git.
Prova: `test_campo_ranking_ocorrencias_desenho_15_11.py`.

## Zeladoria (26/10/2026)

Levi, com o modelo "Rondas Sujidade e Vegetação" (um HTML de visão do cliente): "Quero algo nesses padrões para a parte
de zeladoria da seção campo app do nexus. deixe no estilo do Nexus porém nesse padrão! a evolução por usina deve ser por
cliente!". A tela de antes (os serviços de terceiros que o App registra, `zeladoria_app_campo`) estava vazia desde
05/10 e ficou no fim, recolhida. A conta é `nexus/campo/zeladoria.py`; a rota, `zeladoria` e `zeladoria_usina` (a
gaveta) em `__init__.py`.

- **Sem fonte nova.** A leitura de vegetação e de sujidade é a das Rondas, pela regra da aba Sujidade e vegetação
  (`zeladoria.leituras`, a mesma de `visao.sujidade_vegetacao`): o texto da OS de ronda no Fracttal
  (`ronda_checklist.respostas`), o checklist do fato (a carga das rondas sem OS, a avulsa), e a validação por foto do dia
  no lugar das rondas daquele dia. A zeladoria feita e a programada são as tarefas do tipo Zeladoria do `nexus_os ·
  fato_tarefa_os` (as abertas e as finalizadas de 90 dias, as mesmas da Visão do responsável). Nada escreve.
- **As três tarefas de zeladoria são conhecidas pelo texto** (`TAREFAS_DE_ZELADORIA`): o fato guarda a tarefa como
  `tarefa_chave` (sha1 do texto normalizado, `fatos.tarefa_chave`), e as chaves das três do plano foram achadas pelos
  textos do `banco_dados.json` do PCM: "Acompanhamento - Limpeza de Módulos (Termografia se aplicável)" (atende a
  sujidade), "Acompanhamento - Supressão Vegetal" e "Acompanhamento - Poda Química" (atendem a vegetação). Medido em
  26/10/2026: 76 tarefas de zeladoria no fato, 36 de limpeza, 33 de supressão e 7 de poda, uma linha por OS; 18 usinas
  com limpeza feita em 90 dias, 26 com supressão, 3 com poda. **O PCM renomear a tarefa no Fracttal muda a chave**: a
  tarefa cai em "Outra tarefa de zeladoria" e não atende recomendação nenhuma até o texto novo entrar na lista.
- **Semana** = segunda a domingo (`2026-W43`, a do PCM). A evolução mostra as 8 semanas (as do modelo) que terminam na
  semana escolhida; o filtro oferece a corrente e as 4 anteriores (`SEMANAS_NO_FILTRO`, a janela que o checklist de 90
  dias ainda cobre). A semana corrente fica "em andamento" (célula vazia com contorno, não o tracejado de "sem leitura").
  **Semana com mais de uma leitura** (`REGRA_DA_SEMANA`): a última, como a aba Sujidade e vegetação e a Visão do
  responsável (medido em 26/10: 206 usina×semana com 2 ou mais leituras em 9 semanas; a última abaixo da maior em 27 na
  sujidade e 28 na vegetação). **Decisão do Levi (26/10/2026): a última** (a outra opção era a pior da semana).
- **A evolução por cliente** (`por_cliente`): os clientes em ordem alfabética, recolhíveis (o nome, ou "Recolher os
  clientes"); a linha do cliente diz, em cada semana, quantas usinas ficaram acima de 3 sobre quantas tiveram leitura.
  Dentro do cliente, o nível mais alto na ÚLTIMA leitura primeiro (pela semana escolhida, na segunda-feira a ordem virava
  a alfabética). Vegetação ou Sujidade no seletor (`modulo=`). Cor da célula = a régua da aba Sujidade e vegetação em tom
  de fundo (1 e 2 verde, 3 azul, 4 âmbar, 5 vermelho); a dica da célula traz as leituras da semana.
- **Situação por usina:** a última leitura até o fim da semana escolhida (na corrente, até hoje), com a seta para a
  anterior; leitura com 7 dias ou mais (a régua de ronda pendente, `DIAS_SEM_RONDA_ALERTA`) com a data em âmbar. A ordem
  é a criticidade das Rondas (`visao.criticidade`). Colunas: usina (cliente · UF), leitura, vegetação, sujidade, vala,
  sensores, última supressão (supressão ou poda), última limpeza e a recomendação.
- **Recomendação** (`recomendacoes`): vegetação acima de 3 na última leitura pede supressão vegetal; sujidade acima de 3,
  limpeza de módulos. A situação no Fracttal: "feita" (tarefa do tipo terminada DEPOIS da leitura, inclusive a OS em
  verificação; a feita antes não conta), "aberta" (programada ou em execução; a programada vencida diz "atrasada") ou
  "sem_os". **Sem as OS no banco** (o fato vazio ou a leitura que falhou), "sem_dado" e o aviso: a tela não acusa falta
  de OS que ela não viu. O prazo conta da leitura (`PRAZO_DIAS`: nível 5 imediato, nível 4 em até 7 dias, os do modelo;
  **decisão do Levi, 26/10/2026**; as outras opções eram sem prazo ou 7 e 14 dias); vencido sem a feita = "atrasada
  N d". A fila das Recomendações traz as não feitas, o nível 5 primeiro, sem OS antes de aberta, a leitura mais antiga
  antes.
- **Os números de cima** (sobre cliente, usina, região de campo e gestor; a situação não, é o que eles contam): com
  leitura na semana, vegetação acima de 3, vegetação média, sujidade acima de 3, sujidade média e recomendações sem OS;
  os de contagem filtram a tabela (`situacao=`). O modelo tinha altura média em cm e perda estimada em %: o App não mede
  nenhum dos dois (o nível é de 1 a 5 pela foto de referência), e a tela mostra a média dos níveis no lugar.
- **A gaveta** (o clique na linha, na célula ou na recomendação; `/zeladoria/usina/<id>`, carregada no clique): os seis
  fatos, as 8 semanas nos dois campos, a recomendação, as leituras da semana clicada (sem a célula, a semana da última
  leitura), a zeladoria do Fracttal da usina e o botão das fotos da última ronda com OS (o `ronda_fotos` das Rondas: o
  Fracttal só é lido no clique). Sessão vencida recarrega a página (o portão leva ao Entrar), como a gaveta da Engenharia.
- **Filtros:** semana, cliente, usina, situação, região de campo e gestor de contrato (o supervisor entra filtrado, como
  nas Rondas). **Decisão do Levi (26/10/2026)**, como o limiar acima de 3 (o modelo dizia "nível ≥ 3": seriam 57
  usinas na vegetação e 46 na sujidade, 103 recomendações, contra 30, 21 e 51); a semana padrão é a corrente.
- **Medido na bancada em 26/10/2026** (o banco real e as respostas como a produção as tinha, sem ir ao Fracttal): 131
  usinas mobilizadas de 13 clientes, 21 com leitura na W44 (segunda-feira) e 69 na W43; vegetação acima de 3 em 30
  usinas (6 no nível 5), sujidade em 21 (5 no nível 5); 51 recomendações, 40 sem OS, 10 com OS aberta, 1 feita. Página:
  481 KB (40 KB com gzip), 0,07 s com a conta das Rondas pronta; a gaveta, 4,5 KB em 0,02 s.
- **No banco, para o dashboard do cliente** (26/10/2026, Levi: "agora faz a mesma tela no dashboard do cliente"; a
  decisão dele, pelo chat do Dashboard Thopen: o Nexus publica a visão pronta e o 5080 só mostra, agrupando pela
  carteira): `zeladoria_banco.py` grava `nexus_zeladoria · zeladoria_semana` (1 linha = usina × semana com leitura, 12
  semanas, a recomendação e a situação da zeladoria em palavras do cliente, sem nome) e `atualizacao`, de hora em hora,
  só no servidor (o PC sobe com `NEXUS_CAMPO_AQUECER=0` e não relê o checklist) e só com o checklist inteiro e novo. O
  contrato e as recusas estão no `nexus/dados/CLAUDE.md` (linha "Zeladoria para o dashboard do cliente"). **No ar:**
  1ª gravação em 27/10/2026 às 08:48 (687 linhas, os totais iguais aos da tela) e a aba Zeladoria do 5080 lendo desde
  09:02 (PerformancePainel `e648dc1`, conferida pelo chat do Dashboard Thopen com os mesmos números). Das 131 usinas,
  80 têm a linha "BD_Thopen · Dados Gerais Usinas" no de-para (a que o 5080 usa para o nome): só a Ouro Branco, das 81
  da Thopen, não tem.
- **Prova:** `tests/test_campo_zeladoria_semanal.py` (as semanas, as leituras pela regra da aba com a validação por foto,
  a última × a pior, as três tarefas e as situações, a feita antes × depois da leitura, a aberta, o "sem_dado", a conta
  da tela com a semana passada, a evolução por cliente e a ordem, a situação, os números, a fila, a tela e a gaveta com o
  banco falso; mutações 5/5).

## As explicações das telas (05/11/2026)

Em todas as telas da torre (Usinas 360°), "De onde vem", "Como ler", "Entenda esta tela" e afins moram no "!" amarelo ao lado do
título (`explica` de `nexus/templates/_explica.html`, o padrão do Nexus): Aprovação de OS, PT, a
decisão da PT, Ranking, Triagem, Zeladoria, Responsáveis e Rondas. Fica fora dele o que muda com o dado (a nota do
Ranking com as linhas sem nome, os avisos de dado faltando, as usinas sem data de mobilização da Visão do responsável). A
legenda do semáforo dos cartões (`cr-rk-leg`) e a das cores da Zeladoria (`zl-legenda`) ficam junto do que colorem.

## De onde vem o dado

**Os livros que o próprio App grava no banco** (Levi, 05/10: "operador faz ronda > após ronda input é dado na API do PG
> Nexus lê"). O timer `nexus_workbooks_sync` do App (v226, aos :25 de cada hora) sobe `fechamentos_app_campo` (90 dias:
nota do painel, observação, GPS no início e no fim, pontualidade), `pt_app_campo`, `zeladoria_app_campo` e
`decisoes_app_campo`; o v210 já subia `rondas_app_campo`. 1ª carga (05/10 13:40): 2.488 fechamentos, 120 PT, 122
decisões, 766 rondas, zeladoria vazia.

- **Pessoa só como HMAC do e-mail.** O Nexus calcula o mesmo código para cada e-mail do cadastro do App
  (`identidades.json`, `NEXUS_CAMPO_IDENTIDADES`) e troca pelo nome na hora (`livros_app.pessoas_por_codigo`). Precisa
  de `NEXUS_PESSOA_HMAC` no `.env` daqui, a mesma do App Setting. Sem ela, o App não manda nada e a fonte das regras
  copiadas volta ao livro do coletor.
- **O técnico das rondas pelo código** (passo 2 do Kimball, lado do Nexus, 08/10/2026): o App vai trocar a coluna
  `Técnico` (nome em claro, na API de leitura aberta) do `rondas_app_campo` por `Técnico (HMAC)` (pacote
  `C:\GridcoBuild\app-campo-docs\_propostas\rondas-tecnico-hmac\LEIA.md`). O Nexus aceita as DUAS, inclusive misturadas
  no mesmo livro (uma leitura no meio do `sync-xlsx` pega linha com o cabeçalho velho e com o novo):
  `livros_app.nome_do_tecnico` traduz o código pelo `pessoas_por_codigo`, como nos outros livros, para a fonte das
  regras copiadas (`fonte_pg._do_app("rondas")`) e para a tela; o `fato_ronda` liga a pessoa pelo HMAC primeiro. Código
  sem dono fica sem nome, nunca o código na tela. Sem `NEXUS_PESSOA_HMAC` a tela não quebra e diz quantas rondas ficaram
  sem o nome do técnico. **Ordem:** este código no servidor ANTES do App publicar o pacote.
- **As telas leem o FATO** (passo 4 do Kimball, Levi, 08/10/2026; `visao._fato`): Rondas, Central de atenção e PT tiram
  a contagem e a ligação (`usina_id`, `pessoa_id`, `data_id`) do fato conformado (`nexus_fatos` · `fato_ronda`,
  `fato_pt`, `fato_fechamento`). Antes a tela refazia a ligação a cada conta com um `Ligador` dela e lia o checklist da
  carga única à parte: duas regras para a mesma conta. O que o fato não tem (veredito, pendências, observação, horários,
  o texto das falhas e da situação da OS, tarefa e motivo da PT, a região escrita pelo App) vem do livro cru, juntado
  pela chave do fato: a ronda do App pelo `Início` (`ronda_id = sha1("app|"+Início)`), a avulsa pelo `ronda_id` dela,
  a PT pelo `pt_linha_id` (Número + Código do ativo), o fechamento pelo `fechamento_id` (`fatos.chave_fechamento`).
  O fato do banco vale quando a `qualidade` dele diz que saiu da MESMA versão do livro do App que a API tem agora
  (`origem_atualizada_em` = `updated_at`; na ronda, também nenhum lançamento de avulsa depois da carga) e a carga não
  falhou nele. Senão a tela monta o fato NA HORA com a mesma função da carga (`carga.montar_ronda`, `montar_pt`,
  `montar_fechamento`, o mesmo `carga.ligador` e a mesma tradução da pessoa, `carga.mapas_das_linhas`; sem o
  `equipamento_id`, que a tela não usa) e diz no topo, discretamente: "fato_ronda calculado na hora; o banco ainda não
  tem" ou "o banco tem a carga das 15:40, de antes do livro do App das 15:50". Por que a versão: o App regrava as
  rondas aos :50 e a carga roda aos :40; o fato velho atrasaria "Rondas finalizadas hoje" em até ~50 min. Em 08/10 o
  banco só tem o `fato_fechamento` (do código antigo do servidor, usado das :40 às :25); ronda e PT saem na hora até o
  servidor rodar o código novo. Livro com a mesma ronda duas vezes (grão quebrado) não vira número em dobro: a tela
  mostra o fato anterior do banco com aviso ou, sem ele, diz o erro.
  **Prova (08/10, banco real só por GET, as MESMAS respostas para o código de antes e o de depois, hora congelada; 368
  páginas: as 6 abas de Rondas, os filtros e os 40 clusters em 7, 14 e 30 dias, o histórico das 128 usinas, a Central
  em 3 visões × 2 abas × 3 períodos, a PT nas 3 visões e no histórico de 7, 30 e 90 dias, as 47 PT esperando):** indicadores, Sem
  ronda, Quem ronda (cluster e pessoa), Painel, Central por equipe e por supervisor e PT iguais valor a valor, salvo três
  diferenças, todas da ligação do fato: (1) uma ronda de 876 tem a "Data" do App em 06/10 e o início em 07/10 às 09:09
  de Brasília: pela regra 7 do `nexus/dados` (o dia é o de Brasília do início) é de 07/10; muda a última ronda daquela
  usina (2 → 1 dia) e a observação da pendência dela na Central; (2) uma ronda de 05/10 estava sem OS na carga única
  do checklist (06/10) e ganhou OS depois: o fato casa a resposta pelo `Início`, e a tela antes só olhava a carga única
  para ronda SEM OS; sem o texto da OS lido do Fracttal, a Sujidade ganha a leitura dela (1 usina a mais com leitura em
  7 e 14 dias; em 30, a usina troca a leitura de 16/09 pela de 05/10); com a OS lida, vale o texto da OS, como antes;
  (3) o técnico ligado ao cadastro aparece pelo "Nome padrão" da ficha (192 das 874 rondas de usina mobilizada mudam de
  grafia; no livro, 79 grafias viram 54 pessoas) e Quem ronda agrupa por `pessoa_id`: os números de 7, 14 e 30 dias
  não mudaram. O fato do banco
  (`fato_fechamento` do servidor) e o montado na hora deram as mesmas 368 páginas. **Desempenho:** tela quente igual
  (10 telas somadas, mediana de 60 pedidos, 5 rodadas: 114 a 153 ms antes, 110 a 142 ms depois); a conta fria, que o
  `manter_quente` faz em segundo plano, gasta +20 a +40 ms de CPU (decifrar o cadastro para ligar a pessoa e montar o
  fato) e, com o fato no banco, lê também `/api/workbooks`, a `qualidade` e o fato.
- **Usina, pessoa e dia vêm do fato, que liga pelo `Ligador`** da camada de dados (`nexus/dados/fatos.py`): de-para "Fracttal ·
  Classificação 1" (a parte depois de " · "), de reserva o código da usina dentro do código do ativo (só se for
  único). A base das telas são as **usinas mobilizadas**: status `OPERAÇÃO` E data de
  mobilização já passada (Levi, 05/10: "tem usina que nem mobilizada está"; medido: das 177 em OPERAÇÃO, 49 sem data
  de mobilização e nenhuma delas com ronda pelo App; as 107 com ronda têm a data). A PT não passa por esse filtro: PT
  esperando decisão aparece sempre. A **cobrança** de ronda usa um recorte delas, as de **ronda cobrada** (seção "Ronda
  não cobrada: a E1" abaixo). Onde a tela mostra a usina, mostra **Equipe, Estado e Região do Brasil** do
  cadastro (e, da estrutura de O&M de 10/2026, a região de campo e o gestor de contrato: seção própria abaixo), nunca a
  "Região" que o App escreve (Levi: "uma hora é '-' outra é o nome da UFV, outra é o nome do
  cluster"). A **região do Brasil sai da UF** (`visao.REGIAO_DA_UF`), não da coluna `regiao` do cadastro: medido em
  05/10, ela diz "Sudeste" para Alto Paraná 1 e 2 (PR), "Nordeste" para Ponto Belo 1 (ES), está vazia em Aquiraz e
  Cascavel (CE) e mistura "Centro Oeste" com "Centro-Oeste". Conserto da coluna é no cadastro. Pessoa aparece pelo
  **"Nome padrão" da ficha** do cadastro, pelo `pessoa_id` do fato (desde 08/10); sem ficha, pelo nome resumido do que
  o livro traz (`visao.nome_curto`: primeiro e último nome). A equipe da tela é a da USINA no cadastro, não o
  `equipe_id` do fato (que é o papel "registro", a equipe que o App anotou). A Aprovação de OS liga a usina do Fracttal (Classificação 1) ao cadastro pelo de-para (`visao.usinas_do_fracttal`). Região que o App
  escreve e o cadastro não tem (medido em 05/10: "MT Sul 02", 15 fechamentos; "Grid Co.", 1) vai para "fora do
  cadastro", não some. Conserto é no cadastro.
- **O que o livro ainda não traz:** a situação da OS no Fracttal, as durações do Fracttal, a aprovação e a avaliação (o
  App guarda de madrugada, `_enriquecer_qlog`, e não manda). Ficam desconhecidas, não aproximadas (com a duração do
  celular o "tempo vs. previsto" dava 5.726%; com a situação pela revisão do painel, 402 de 447 "em verificação"); a
  Triagem não acusa demora nem divergência de supervisor por isso. Para ter: o App mandar essas colunas (mudança no App).
- **Os serviços de terceiros do App estão vazios de verdade:** em 90 dias o App não registrou nenhuma etapa de zeladoria (`zeladoria_app_campo`). Desde 26/10/2026 eles ficam no fim da tela Zeladoria, recolhidos, com o aviso.

## As contas nossas (`nexus/campo/visao.py`)

As constantes ficam no topo do arquivo; cada função diz a regra no docstring.

### Mural de rondas (28/12/2026; `campo/mural_rondas.py`, `campo/_rondas_mural.html`, `?aba=mural`)

Levi: "usinas sem rondas a mais de 7 dias e usinas sem rondas técnico e supervisor de campo responsável e supervisor de
contrato"; "plotar uma visão de Kanban por supervisor de campo e por supervisor de contrato. E aí conseguir cobrar cada um
ali individualmente [...] algo que não fuja do padrão do Nexus". No mesmo dia: "O padrão seria abrir no mural"; "quero
duas visões do mural. Mural visão dashboard e visão Kanban [...] mais minimalista [...] numa visão só". É a aba que abre
nas Rondas, no mesmo miolo. O Dashboard veio de um painel de rondas que o Levi mandou (artifact).
O cliente vê este Dashboard, só com as usinas dele e sem as pessoas (29/12/2026): "Rondas", nas versões do cliente.
- **Quem entra:** a usina de ronda COBRADA (a E1 fora) sem ronda há `DIAS_SEM_RONDA_ALERTA` dias ou mais (7, a régua do
  resto do Nexus), ou que nunca teve. As faixas são nunca, 7 a 13, 14 a 29 e 30 ou mais, e a cor é a da tabela
  "Usinas sem ronda": vermelho de 14 dias em diante, amarelo antes. Nenhuma conta nova: sai de `visao.rondas()["cobertura"]`.
- **De quem é:** supervisor de campo = o Responsável O&M da ficha (`responsavel_om_id`); supervisor de contrato = o Gestor
  de contrato (`gestor_contrato_id`), como no Almoxarifado. O Supervisor de Campo da REGIÃO não serve: em 28/12 estava vago
  nas 92 usinas pendentes. Técnico = o da ficha (`tecnico_om_id`); sem ele, ou se ele já saiu (2 usinas em 28/12), os da
  equipe, escritos como "Equipe: ...", e nunca quem fez a última ronda, que pode nem ser da usina.
- **Dashboard** (`ver` vazio, o padrão; `ver=lista`, de antes, cai nele), tudo numa tela: **Onde atacar primeiro** (todas
  as usinas cobradas, em dia inclusive, pelo índice), **Sujidade × vegetação** (5 × 5; a casa é um filtro, `sujidade=` e
  `vegetacao=`) e **Sem ronda nos últimos 30 dias** (sempre por supervisor de contrato, a pedido dele). A "Cobertura das
  rondas" do painel ficou de fora ("para mim não serve"), e os critérios moram no "!".
- **O índice** (`mural_rondas.indice`, 0 a 100, a régua do painel dele): 45 do atraso (cheio em 30 dias), 27,5 de cada nível
  (1 = nada, 5 = tudo) e 2,5 por sensor de irradiância sujo, até dois. Os níveis são os da Visão do responsável
  (`responsaveis.limpeza()`: a última leitura em 90 dias). Sem leitura, só o atraso conta e a tela mostra "—"; com a leitura
  fora do ar, o recado diz isso. Só o Mural paga essa conta: as Rondas e os Trackers não a leem.
- **Kanban** (`ver=quadro`, `por=campo|contrato`): uma coluna por pessoa, quem deve mais primeiro, "Sem supervisor" por
  último. Agrupa pessoas, não estados: não se arrasta. No celular a pessoa vem fechada e abre no toque.
- **Os clientes ao lado dos Filtros** (`mural.clientes`): quantas pendentes em cada um; o clique filtra e o de novo tira. O
  número não olha o cliente escolhido (senão os outros sumiriam), mas segue os demais filtros. A matriz faz o mesmo com os
  níveis. O escolhido não ganha etiqueta embaixo (`data-fo-sem-etiqueta`, `filtros-os.js`): já está aceso ali.
- **Os KPIs fecham com o filtro** (28/12/2026; Levi filtrou 16 usinas, viu 7, 4 e 3 e não achou o resto: "os números têm que
  bater de acordo com os filtros"): Em dia + Nunca tiveram ronda + Atrasadas = as usinas à vista, e 7 a 13 + 14 a 29 + 30 ou
  mais, nessa ordem, = as Atrasadas. A busca por texto é do navegador e não refaz os números.
- Os números (`faixa=`: `dia`, `nunca`, `atr`, `7`, `14`, `30`) e os Filtros valem nas duas visões, e o Baixar planilha leva a lista à vista (no Dashboard, todas as
  cobradas; no Kanban, as pendentes).
- **Copiar cobrança:** a mensagem pronta com as usinas à vista na coluna. Só copia: o Nexus não envia nada nem grava que
  cobrou. Sem telefone nem e-mail. A mensagem nunca mostra um pedaço como se fosse tudo: com filtro, ganha a linha
  "Recorte: ..."; com a busca, o `campo-rondas.js` tira as linhas escondidas e escreve "2 de 18 (só as da busca ...)". O
  corte conta com uma linha "- " por usina na ordem dos cartões: mudou o texto em `cobranca`, confira o script.
- **O filtro do login** (`_papeis_das_rondas`): quem tem um papel só vê as usinas dele nos dois agrupamentos (o supervisor
  de contrato, por campo, vê quem ele cobra), e quem é só gestor abre por contrato. Quem é responsável de umas usinas e
  gestor de outras abriria vazio com os dois juntos: vale o do agrupamento de agora. O formulário manda todas as listas,
  com o nome que o login marcou; o parâmetro que só repete o login não conta como escolha e sai dos links das abas e dos
  agrupamentos. Sem isso, um Aplicar e a troca de aba abriam o mural vazio ou com as usinas de outro gestor.
- **O voltar da página da usina** leva ao mural como ele estava, pelo Referer (`_volta_ao_mural`).
- **Medido em 28/12/2026** (banco real): 90 a 92 de 135 usinas (a ronda feita na manhã tira a usina), 9 que nunca tiveram;
  9 supervisores de campo e 4 de contrato; 59 das 92 com técnico na ficha.
- Prova: `tests/test_campo_mural_rondas_28_12.py`, `tests/test_campo_mural_dashboard_28_12.py` e as fotos (1440x900,
  1536x695, 1100 e 375 px, escuro e claro).

### Ronda não cobrada: a E1 (11/12/2026)

Levi: "Gostaria que o app parasse de cobrar ronda de usinas da E1, tanto nos indicadores quanto no app de campo." O App
de Campo muda no repositório dele; aqui, o Nexus.
- **A regra é do cliente, num lugar só:** `visao.CLIENTES_SEM_COBRANCA_RONDA = ("E1",)` e `visao.cobra_ronda(cliente,
  *nomes)`. O cliente é o do cadastro (`cadastro_nexus · clientes` pelo `cliente_id` da usina; lá está escrito **"E1"**,
  `cliente_id` 15), comparado sem acento nem caixa, e mais nada: o corte do "Energia" do fim saiu em 14/12/2026 (quem
  chama passa o nome do cadastro, e o contrato leva o nome do Registro mestre na carga). Só a usina sem
  cliente cai na reserva: um nome dela no formato "E1 - Cidade - UF" (o do de-para do Fracttal; no cadastro o nome é
  só "Poconé"). Nunca pela cidade nem pelo código do ativo: a Thopen tem a "Poconé 1" (`THPN-PCN100`). Vale para a
  usina que entrar depois. Em 11/12/2026, no banco real: 44 usinas da E1 no cadastro, 12 mobilizadas, todas sem nenhuma
  ronda pelo App; a conta nova e a antiga lado a lado deram a cobertura de 146 para 134 usinas, o nunca teve de 21
  para 9, o sem ronda há 7 dias ou mais de 71 para 59 e as pendências da Central de 83 para 71 (saíram só as 12 da
  E1); as 1.773 rondas feitas e os dias de cada usina cobrada, iguais.
- **`_Base.ronda_cobrada`** = as mobilizadas cuja ronda é cobrada (o formato de `mobilizadas`). Para SÓ a cobrança da
  ronda curta e da longa; extintores, EPI (a luva conferida na ronda, `hseq/epi.py`, segue em `mobilizadas` e com a
  régua de 7 dias) e inventário continuam cobrados.
- **Cobrança** (usa só as cobradas): `rondas()["cobertura"]` (o total e as cobertas do indicador, o Sem ronda, o
  Nunca teve, o painel por cluster e por dimensão, a regra R11 do Comando, a cobertura da versão do cliente);
  `atencao()` (`pendentes` e `usinas`: os cartões, o % feitas e o kanban da Central); na Visão do responsável a linha
  da não cobrada leva `ronda.cobrada = False`, sem `tipo` e sem o 999 (`responsaveis.montar`, com a última ronda que
  vem em `atencao()["usinas_sem_cobranca"]`): sem alerta, a coluna Ronda em cinza ("Ronda não cobrada nesta usina"),
  fora do Painel (`painel_responsavel.ronda_cobrada`), da Minha equipe ("sem cobrança de ronda"), do e-mail de
  pendências e da nota do gerencial (`ronda_cobrada` no `gerencial.nota_do_contrato`, mês vigente e fechado). O
  prontuário e o dossiê da IA dizem "ronda não cobrada".
- **O que NÃO é cobrança segue com todas as mobilizadas:** `rondas()["todas"]` (a ronda feita na E1 fica nos Registros
  e no histórico da usina) e `rondas()["mobilizadas"]` (a mesma linha da cobertura para toda mobilizada, com `cobrada`):
  a sujidade e a vegetação (`responsaveis.limpeza`), a leitura semanal da zeladoria gravada no banco
  (`zeladoria_banco._dados`), os filtros e a busca das Rondas e o nome da usina na página dela. Trocar a `cobertura`
  pela `mobilizadas` (ou o contrário) num leitor muda o número dele: confira qual dos dois ele é.
- Prova: `tests/test_campo_ronda_sem_cobranca_e1_11_12.py` (a Poconé da E1 e a Poconé 1 da Thopen, as duas há 30 dias
  sem ronda: só a da Thopen é cobrada; a ronda da E1 segue na lista; o EPI não muda).
- **A cópia dos livros** (`_livro`, 2 min) e o **`carregar(pares)`** (17/10/2026): põe na cópia, com UMA listagem do
  banco e as leituras em paralelo, os livros pedidos que faltam. Cada `livros.ler` pede de novo a lista de todas as
  tabelas (~0,6 s): a tela que lê vários livros chama o `carregar` antes (Técnicos por usina do PCM: 11,6 s → 3,3 s).
  **A cópia que ninguém pede há 10 min sai da memória** (`PRAZO_LIVRO_S`, `podar_livros`, no laço de cada minuto do
  `manter_quente`; 03/12/2026): o Raio-X mostrou 219 entradas que nunca saíam, embora a cópia só valha 2 min. As
  fontes de dados são relidas pelos laços a cada <= 5 min e nunca chegam ao prazo; nada muda para quem usa. O prazo
  fica bem acima dos 2 min (a tela de E-mails lê as abas logo depois do `carregar`). Prova:
  `tests/test_campo_livros_prazo_03_12.py`.
  **A cópia vencida do livro que não mudou não é relida** (`_ainda_vale`, `_MARCAS`, `_marca_provada`; 04/12/2026): vencidos
  os 2 min, a cópia é conferida pela marca do livro (o `updated_at` do `/api/workbooks`, um pedido só, guardado 2 min);
  igual à da leitura, segue valendo sem ler as páginas; diferente, relê. A marca é lida ANTES das linhas. Só nos livros
  de marca provada (os `nexus_*`, o `cadastro_nexus`, os do App de ronda, PT e fechamento e os BDs); os outros relêem
  como antes. O caso: o Raio-X de 03/12 mostrou 1,86 GB por hora pedidos ao banco, com os equipamentos (31 mil linhas)
  relidos ~14 vezes por hora sem mudar. Prova: `tests/test_campo_livro_sem_reler_04_12.py`.
  **Desde 19/10/2026 as páginas também vão juntas:** a listagem diz quantas linhas cada aba tem, e as páginas de todas
  as abas pedidas saem no mesmo grupo de 6 (o `dim_equipamento`, 23 páginas, era lido uma depois da outra). A aba que
  cresceu depois da listagem segue página a página até a incompleta; a que encolheu para na 1ª incompleta; `(livro,
  None)` é a 1ª aba do livro. A mesma listagem enche o `_ciclo` das abas de cada livro (`_abas_dos_fatos`). Conferido
  no banco real: 20 abas, 48 mil linhas, iguais linha a linha à leitura de sempre. Prova:
  `tests/test_campo_pre_leitura_19_10.py`.
- **Rondas** (05/10; **no padrão de tela do Nexus desde 23/12/2026**, DESIGN.md, seção 5). Levi, sobre a de antes: "esses
  KPIs [...] ocupam muito espaço"; "você tem que dar um scroll gigante para ir para a próxima página. E tem escrito assim,
  próximas 1, 2, 3. Não dá para entender"; "Aqui o sistema ele não é para itens, não. São para as pessoas de campo que
  querem facilidade". Vendo o esboço: "achei muito melhor essa versão". A 1440x900 a página tinha 20.517 px, com 6 rondas
  à vista; agora cabe na tela, com 13. De cima para baixo:
  - **Cinco números que filtram a lista** (`_kpis.html`), escondidos até o clique no botão KPIs, nas três abas (Levi,
    28/12/2026: "Então a pessoa clica, aparece lá, para não tomar tanto espaço"; a escolha segue ao trocar de aba ou de
    filtro, e some ao recarregar a página): Rondas feitas (`dia=hoje`), Cobertura (`cob=sem`), Qualidade média
    (`nota=baixa`), Duração média (`dur=longa`) e Rápidas demais (`dur=curta`, a única em cor). O clique de novo tira. O
    `ind=` e o `aba=sem` de link antigo viram o filtro que eram. O pendente não é número daqui (12/11/2026: "Rondas fica só
    com o que foi feito"): quantas nunca tiveram ronda está no "!", com o link da Visão do responsável.
  - **Uma busca só** (`q`: usina, técnico, equipe, OS, cliente ou cidade; cada palavra, sem acento), que filtra enquanto se
    digita. Sem ronda com o nome, ela oferece a página da usina (o "Buscar por usina" de 03/11 virou isto; o
    `/rondas/buscar-usina?nome=` segue valendo para link antigo).
  - **O botão Filtros do Histórico de OS** (`filtros-os.js`): Mostrar (as rondas ou as usinas sem ronda), Dia, Usina,
    Cliente, Equipe, Responsável O&M, Duração, Qualidade, Pendência, Região do Brasil, Região de campo e Gestor. Os três que
    vêm do login têm o "sem filtro" em `*`.
  - **As abas Mural | Rondas | Trackers**, à esquerda da busca. O endereço sem `aba` abre o Mural (seção "Mural de rondas",
    acima); a lista das rondas é `aba=registros`. O link guardado de antes, com filtro de ronda feita (`cob`, `dia`, `dur`,
    `nota`, `pend`, `ind`), segue abrindo as Rondas (`_aba_das_rondas`). Os trackers são das mesmas rondas: as que a
    Performance mandou o técnico olhar, com quantos ele respondeu. Levi: "são separados mesmo [...] Eu achei bom".
  - **A lista em páginas do tamanho da tela** (`paginas-lista.js`), uma linha por ronda (38 px), sem avatar nem barra, cor
    só no que pede ação, ordem no cabeçalho. As linhas vêm TODAS no HTML (423 em 23/12: 528 KB, 0,2 s com a conta quente);
    passando de ~1.500, a página tem de vir do servidor. No celular cada ronda é um cartão (as células `c1` a `c5`).
  - **A troca é no lugar** (`campo-rondas.js`): o que se clica é um endereço de verdade; o script o busca e troca só o
    `[data-rd-vivo]`; se a busca falhar, o navegador vai ao endereço. A conta é sempre a do servidor.
  - **Baixar planilha** = a lista que está na tela, com os filtros e a busca; com as usinas sem ronda à vista, são elas.
    As colunas das rondas não mudaram (início, fim, estado e região inclusive).
  - **O período é fixo em 30 dias** (`DIAS_RONDAS`, 03/11/2026: "Tire os filtros de dias"). O Painel, a Sujidade e vegetação
    e o Quem ronda saíram em 03/11; o endereço de cada um cai nas Rondas, e as contas seguem no `visao` (`comparativos`,
    `sujidade_vegetacao`, `_por_cluster`), que outras telas usam. O aviso das usinas sem data de mobilização saiu em
    23/12 (Levi, na Visão: "é um problema de outro setor"); a regra não mudou: sem a data, fora da cobertura.
  - O mouse na duração mostra "Iniciou às 07:00 · terminou às 08:00 (Brasília)" numa dica fixa na tela.
  - **A linha abre a barra lateral da ronda** (03/11/2026: "Tira esse
    botão 'Fotos' ao clicar na linha já abre uma barra lateral mostrando tudo da ronda, a barra pode representar 1/3 do
    tamanho da tela. Ficará do lado direito! Não irá mais abrir abaixo da linha"): `_ronda_gaveta.html`, 1/3 da tela à
    direita (a tela inteira abaixo de 900 px), sem véu (a tabela segue clicável; a linha aberta fica marcada). Fecha no Esc, no × e, desde 23/12/2026, no clique fora
    dela (Levi: "se eu clicar fora ela não some, seria interessante se eu clicasse fora ela sumisse"): outra ronda troca o
    que está nela, e a foto ampliada, a OS por cima e um texto selecionado de dentro para fora não a fecham. Ela busca o pedaço `_ronda_detalhe.html` (rota `rondas_detalhe`, `/rondas/usina/<id>/ronda?os=&data=&ini=`: a
    ronda pela OS e, sem OS, pelo dia e pela hora do início, no `historico_usina`): quem fez, quando (início e fim em
    Brasília, duração), nota, veredito, OS, trackers, o checklist, as pendências e as fotos, que vêm depois pela rota das
    fotos da OS (o 429 do Fracttal tenta sozinho em 1 minuto). **Enxuta no mesmo dia** ("Checklist pode ficar mais
    simples. Sujidade, Vegetação, Vala de Drenagem, Sensores. Tente aproveitar melhor o espaço e focar nas imagens";
    "aproveite mais o espaço para ter mais espaço vertical e melhor aproveitamento horizontal"): sem a faixa de cima (o ×
    no canto), os dados em grade de três colunas (rótulo em cima, valor embaixo), o checklist numa linha de quatro,
    centralizado ("centralize as colunas cabeçalho e valores"; rótulo e valor nas linhas de uma subgrid, para o "Vala de
    drenagem" que quebra em duas linhas não desalinhar o valor dele dos outros) e as
    fotos com o resto do espaço (miniaturas de ~130 px que enchem a largura, só na barra: a grade das outras telas não
    muda); o "Ver o histórico da usina" saiu ("deixe completo"). **A OS da barra abre o card da OS** ("quero que a OS
    seja clicável"): o do OS Creator, pelo número (`NexusOsCard.abrirFolio`, o clone acha o id), como na Visão do
    responsável e no Ranking; o `card_os_abrir.html` entra no fim do `_ronda_gaveta.html`, DEPOIS do script da barra,
    para o Esc com o card aberto fechar só o card. "A OS não tem fotos anexadas" com a ronda completa no App não é o
    técnico: conferir no Fracttal se a tarefa da OS está Não iniciada e com o resumo vazio, que é o fechamento da OS da
    ronda que não rodou no servidor do App (OS 18407, 03/11/2026: a OS nasceu da fila e a leitura seguinte foi adiada
    pela reserva da cota da v317; as fotos ficaram no servidor do App). A
    coluna Fotos e a linha que abria embaixo saíram dos Registros e do histórico da usina; a caixa que amplia a foto
    (`_ronda_fotos_caixa.html`) segue, com o botão, na Zeladoria, no EPI e nos Extintores. **A foto tem zoom desde
    23/12/2026** (`static/foto-zoom.js`, em todas essas telas; Levi: "que nem eu dou quando eu abro o anexo lá do OS
    Creator Web"): clique aproxima no ponto e volta, arrastar anda, roda do mouse, pinça, − 100% + e as teclas. A conta é
    cópia da do visor de lá (`os_acoes.js`) e o `test_ronda_foto_zoom_2312.py` compara as duas: mudou uma, muda a outra. A
    foto fica acima da barra lateral (até ali a barra cobria o lado direito dela).
  - Prova: `test_campo_rondas_padrao_2312.py`, `test_paginas_lista_js.py` e as fotos (1440x900, 1366x640, 1920x1000, 800 e
    390 px, escuro e claro), com os números iguais aos da tela de antes no mesmo minuto (423, 86%, 96%, 63 min, 17).
  - Cobertura = usinas de ronda cobrada (a E1 fora, 11/12/2026) com ronda no período ÷ essas usinas; o mouse no número
    diz de quantas e compara com o período anterior de mesmo tamanho. Duração = fim − início carimbados pelo aparelho (0 a 8 h; fora disso, sem duração; o livro não
    traz a pausa). **Veredito = o `_veredito_ronda` do App, na mesma ordem, com os limites dele** (`LIMIARES_PADRAO`:
    60/85/95 e 10 min); o GPS só aparece como a falha "sem GPS". "Ronda longa pendente" é pendência para o App
    (vira Atenção). Medido em 08/10, 30 dias: 527 rondas, cobertura 83% (106 de 128), qualidade 96%, duração média
    47 min; 7 dias: 149 rondas, 66% (84 de 128).
  - **Nunca tiveram ronda** (08/10: "em KPIs coloque mais um, quantas usinas nunca tiveram ronda";
    `visao._registro_da_cobertura`): usina mobilizada sem nenhuma ronda em TODO o registro do Nexus, não só no período:
    o livro de rondas do App, as avulsas e a carga `nexus_rondas_checklist`. O "!" diz quantas são e desde quando vai o
    registro (a data mais antiga das três). Medido em 08/10: registro desde 11/08/2026; 19 de 128 mobilizadas nunca
    tiveram ronda (igual à conta antiga "999 dias": a carga só tem rondas que o livro também tem).
  - **Sem ronda** (08/10: "troque por uma tabela chamada 'Sem ronda' que mostrará usina, equipe, técnicos, supervisor e
    última OS feita na usina (para conseguir rastrear a última vez que o técnico foi lá)"; **desde 03/11/2026 um filtro**,
    o "Mostrar", `cob=`: "Sem ronda some e vira um filtro de registros"): as mobilizadas sem ronda no
    período (padrão), há 7 dias ou mais (`cob=atrasadas`) ou nunca (`cob=nunca`), a mais esquecida primeiro (mais dias
    sem ronda; no empate, a última OS mais antiga). Colunas: Usina (link ao histórico), Cidade, Equipe, Técnicos (colaboradores
    de campo não desligados da equipe, nome curto decifrado; sem a chave do cadastro, só quantos são), Região de campo
    (o Supervisor de Campo no mouse), Gestor de contrato, **Última OS na usina** e Última ronda (há quantos dias, o dia e quem fez). A última OS é a última de QUALQUER tipo
    fechada pelo App na usina, do livro `fechamentos_app_campo` ligado pelo `Ligador` (`visao._ultima_os_por_usina`):
    número, dia, tipo e quem fez. **Limite:** só o que passou pelo App, e o livro guarda 90 dias; OS fechada direto no
    Fracttal não aparece ("sem OS pelo App"). Medido em 08/10: 113 de 128 mobilizadas têm a última OS; sem ronda em
    30 dias, 22 (18 com a última OS); em 7 dias, 44 (36); das 19 que nunca tiveram ronda, há usina com OS do App de 2
    dias antes (o técnico foi lá e não fez ronda). 6 usinas em equipe sem técnico no cadastro. Ler o livro de
    fechamentos deixou a conta fria da tela ~3,6 s mais longa (2.907 linhas, medido do PC); ela é feita em segundo
    plano (`manter_quente`) e a tela quente responde em 0,01 a 0,2 s.
  - **Painel** (08/10) **saiu em 03/11/2026** (Levi: "Tire o painel, ele não serve"). A conta (`visao.comparativos`,
    Índice das rondas = 60% da nota das rondas + 40% cobertura) segue no visao, provada em
    `test_painel_compara_regiao_equipe_cliente_regiao_de_campo_e_gestor`.
  - **Ronda sem OS, o motivo em português** (`visao.motivo_sem_os`; Levi, 05/10: "não entendi essa observação, minha
    conta fracttal já está conectada"): o App cria a OS de ronda com a conta Fracttal do TÉCNICO; "Conecte sua conta
    Fracttal" é a mensagem do App para o técnico. Medido em 05/10: 114 de 771 rondas (90 dias) sem OS por isso (os
    cinco técnicos com mais somavam 74). O App tenta 5 vezes, uma por
    minuto, e desiste (`RONDA_OS_FILA_MAX`, `_MAX_H` 24 h): a ronda antiga não ganha OS quando o técnico conecta depois.
  - **Ronda sem OS por regra do cliente** (15/12/2026, App v424). A equipe que atende a Élis não tem conta no Fracttal
    da Grid, e o App pedia a conexão para abrir a ronda (a supervisão da equipe: "Só preciso que eles façam as rondas").
    O Levi liberou a ronda SEM OS para esse cliente, com as informações no banco, compactas, "mas que dê para abrir a
    foto". O App grava a ronda no livro `rondas_app_campo · OS de ronda` sem OS, com a "Situação da OS" = "Sem OS
    (regra do cliente)" e o "Ativo da usina no Fracttal". O domínio é `sem_os_cliente` (`dados/dominios.py`). No
    `visao._rondas_ligadas`, essa ronda é FEITA: `sem_os` falso, `sem_os_cliente` verdadeiro, sem a pendência "sem OS
    no Fracttal" e fora do indicador "sem OS". O teste olha também o texto do livro, porque o fato do banco gravado
    antes do domínio novo traz a situação vazia. As listas, a barra lateral e o card da Visão do responsável mostram
    "sem OS (regra do cliente)" em cinza, com o porquê no `title`. O `motivo_sem_os` devolve o texto como está. A
    falha de verdade ("Não criada — Conecte sua conta Fracttal") segue sendo pendência.
  - **Usina, Responsável O&M e equipe** (Levi, 13/10/2026: "deve dar para filtrar cliente, usina, responsável
    e equipe!"; desde 03/11/2026 no painel dos Filtros): três listas ao lado da de cliente (`usina=` pelo id do cadastro; `responsavel=` é o Responsável O&M da
    ficha da usina, o mesmo da Central, com "Sem responsável O&M" e `*` = todos; `equipe=` virou lista, no lugar do
    filtro que só vinha do clique no Painel). Filtram as rondas E a base da cobertura (os sete indicadores e as seis
    abas, inclusive a Sem ronda e o CSV). A lista de usinas encolhe com os outros filtros (as mobilizadas e as que
    tiveram ronda que passam por eles; a escolhida fica sempre). Prova: `tests/test_campo_rondas_filtros_1310.py` (três
    mutações pegas).
  - **Filtro por cliente** (Levi, 05/10: "a cobertura das rondas das UFVs do cliente. Essas usinas tem que bater com
    as mesmas do registro mestre!"): o cliente vem de `usinas.cliente_id` → `clientes.nome` do `cadastro_nexus`
    (`_Base.nome_cliente`), nunca do nome da usina no livro. Filtra as rondas E a base da cobertura; com cliente
    escolhido aparece a faixa "cobertura das rondas: N%, X de Y usinas mobilizadas do cliente no cadastro". Medido em
    05/10: as 128 mobilizadas têm cliente; Thopen 61 de 80 (76%) em 30 dias.
  - **Quem ronda por cluster** (05/10 e 08/10) **saiu em 03/11/2026** (Levi: "Pode tirar quem ronda também! Menos é
    mais!"). A conta (`visao._por_cluster`, os pendentes de cada técnico pela regra da Central) segue no visao, provada
    em `test_quem_ronda_mostra_quais_sao_as_pendentes_e_abre_em_blocos`.
  - **Histórico da usina** (`/rondas/usina/<usina_id>`, `visao.historico_usina`; desde 03/11/2026 também pelo Buscar
    por usina). **03/11/2026:** a evolução vem dos **últimos 30 dias** (o filtro de mês da 1ª rodada saiu no mesmo dia:
    "Quando clica na usina deixa os últimas 30 dias, melhor que por mês"; sem leitura no período, diz isso; uma leitura
    só fica no meio), os números ficam juntos numa faixa, o "De onde vem" (do fim da página e do canto) virou a
    exclamação amarela ao lado do nome ("conforme segurança > extintores"), e a linha da ronda abre a barra lateral,
    como nos Registros; a tabela segue com os 90 dias. Levi, 05/10: "quando clicarmos no
    nome da usina já aparece o histórico de rondas com data e sujidade e vegetação"): o nome da usina é link nas abas
    Registros, Sujidade e Sem ronda e nos pendentes do Quem ronda. Todas as rondas do livro (90 dias), a mais recente
    primeiro, com sujidade (número só com a cor da fonte, como na aba),
    vegetação, vala e sensores da OS (em verificação e aprovadas dos 90 dias; OS ainda não lida aparece "não lida",
    ronda sem OS fica "—"), e a evolução em gráfico quando há duas leituras ou mais. Passar o mouse (ou o foco do teclado) num ponto
    mostra a OS, quem fez, o dia com a hora (início e fim) e os dois níveis (Levi, 06/10). A data do eixo vai em meia
    fonte e, com muitas rondas, uma a cada tantos pontos (a última sempre; Crateús, 25 rondas, encavalava); o texto entra por
    `textContent`, nunca como HTML, porque vem do livro do App.
    **Fotos** (`nexus/campo/ronda_fotos.py`; a rota só abre OS que as rondas conhecem, 404 para as outras, para não gastar a cota do Fracttal, 08/11/2026; Levi, 06/10: "ao clicar no botão aparecer os anexos, separando vegetação e
    sujidade, aparece pequeno e se eu clicar expande!"; 08/10: "quero que tenha como clicar em um botão de fotos que
    nem no histórico da usina", então também na aba Registros, pelo MESMO componente `_ronda_fotos_caixa.html`, que as
    duas páginas incluem; ronda sem OS ou avulsa fica sem botão, com o porquê no `title`; medido em 08/10: 288 botões
    nas 300 linhas de 30 dias): o botão Fotos de cada ronda com OS carrega os anexos da OS no
    Fracttal (1 pedido por OS, guardado 20 min, e a lista vencida sai a cada gravação; o link assinado fica no servidor e o Nexus entrega a imagem). Separação
    pela descrição que o App escreve ("Sujidade dos módulos — 4", "Altura da vegetação — 5"); as demais vêm **abertas,
    por tipo** (sensores, vala, infraestrutura, pragas/dejeto/trincado, zonas, capa), cada tipo com o título no nível
    de Sujidade e Vegetação e o nome curto do item embaixo da miniatura. Eram um "Demais fotos da ronda" recolhido (06/10:
    "deixe recolhido, quando expandir quero que mostre por tipo"); desde 05/11/2026, abertas ("Ao clicar na ronda tire
    esse 'demais fotos' quero tudo expandido"). A etiqueta da resposta ("limpo") mora na própria foto (`cn-foto-img`) e a
    legenda fica embaixo: presa a 24 px do fim do cartão, ela caía em cima da legenda quando a barra lateral esticava o
    cartão para quadrado ("O texto não está encaixando onde deveria encaixar, conserte!"); na barra, a foto é que fica
    quadrada e o cartão cresce com a legenda (`tests/test_campo_ronda_fotos_0511.py`). A 1ª
    foto o App descreve como a capa da ronda. Miniatura de 240 px pelo Pillow (medido em 06/10: 7 a 14 kB contra 182 a
    690 kB a foto inteira), feitas em paralelo assim que a grade é pedida; a mesma foto pedida duas vezes baixa uma vez
    (a chave de "em andamento" leva a cache: com a mesma chave a miniatura esperava por si mesma 60 s). Clicar amplia,
    com setas dentro do grupo e Esc. OS sem anexo existe (15055: as fotos não subiram); ronda sem OS: fotos só no App.
    **Ampliar rápido (13/10/2026, Levi: "pré carrega bem pequeno porém na hora de ver expandido demora muito"):** a
    memória guardava só 40 fotos inteiras e a ronda tem 45 a 50; o `preparar` baixava todas para as miniaturas e, na
    última, as primeiras (sujidade, vegetação) já tinham saído: ampliar ia ao Fracttal (S3) a cada clique. Agora a
    ampliada é a **versão de tela** (`tela`: lado maior 1.600 px, JPEG progressivo; a inteira com `?original=1`), feita
    pelo `preparar` logo depois das miniaturas; as três (inteira, tela, miniatura) ficam **em disco**
    (`dados/cache_fotos_ronda`, pelo arquivo do Fracttal sem a assinatura do link: sobrevive ao reinício de cada deploy;
    passou de 6.000 arquivos, saem os mais antigos; nos testes, só a memória: app com `TESTING` não liga o disco, e o
    `test_campo_instalar` dubla o `configurar`, senão as fotos falsas iam para a `dados/` de verdade do PC) e o endereço
    leva a versão do arquivo (`?v=`), que o navegador guarda 7 dias. A caixa pede a anterior e a próxima, e a ampliada da
    miniatura em que o mouse passa.
    **Fracttal recusou (429):** o pedaço vem com `data-erro` e o botão "Tentar de novo"; a linha não fica "carregada"
    (fechar e abrir busca de novo) e, aberta, tenta sozinha em 1 minuto (Levi: "atualmente só fica nessa mensagem até
    não sei quando").
    **Fotos da ronda SEM OS, do App** (15/12/2026, App v424; ver a regra do cliente acima). O livro de rondas traz duas
    colunas no fim, preenchidas só na linha sem OS:
    - a "Referência das fotos" (20 hex, opaca; o nome do arquivo no App tem o e-mail, e a API do banco tem leitura
      aberta, então só a referência vem);
    - as "Fotos da ronda" (o rótulo de cada foto, na ordem, separados por " | ").

    A visão lê as duas pelo `visao._fotos_do_app` e guarda `fotos_ref`, `fotos_data` (a coluna "Data") e
    `fotos_rotulos`. O índice é a POSIÇÃO no texto: o rótulo vazio vira "Foto N" e nunca encolhe a lista. Valem para
    TODA ronda sem OS que traga a referência; a com OS segue pelo Fracttal.

    As rotas são `/t/campo/rondas/app/<ref>/<data>/fotos` (o MESMO `_ronda_fotos.html`, com `app` no lugar de `os_`)
    e `.../foto/<i>` (`?mini=1`, `?original=1`, `?v=`). Elas só abrem a ronda que as rondas lidas conhecem; a outra dá
    404, para a rota não virar atalho para pedir qualquer referência ao App.

    O `ronda_fotos.RondaApp(ref, data, rotulos)` entra onde as funções pedem `os_`. A lista sai dos rótulos (nenhum
    pedido ao App); grupos, miniatura, tela, memória e disco são os da OS (a chave da memória é `app:<ref>:<data>`).
    Cada foto vem pela rota assinada do App: `GET <origem do App>/api/rondas/foto-nexus?ref&data&i&ts&assinatura`,
    com K = HMAC-SHA256(NEXUS_PESSOA_HMAC, "nexus:campo:fotos-ronda") e assinatura = HMAC(K, "ref|data|i|ts"),
    válida por 5 min. A origem é a do NEXUS_APP_RELATOS_URL (ou o padrão do `casca.relatos_app`). O
    `configurar_app` relê a chave a cada pedido da rota, porque o `preparar` baixa fora do pedido.

    O que acontece em cada caso:
    - o App devolve 404: a foto dá 404;
    - o App recusa (401) ou está fora: 502, e a grade pede de novo;
    - sem a NEXUS_PESSOA_HMAC: o pedaço diz "as fotos ficam no App", sem erro e sem pedido.

    O tipo vem pelo começo do rótulo, como na OS: "Pragas (depois)" cai em pragas, com o nome curto "Pragas, depois".
    O EPI da Segurança (as luvas) ainda só lê a ronda com OS. Prova: `tests/test_campo_ronda_sem_os_cliente_15_12.py`
    (os 7 testes falham no main anterior).
  - **As rondas feitas saíram da Central de atenção** (Levi, 05/10: "na parte de atenção quero só o que for pendente"):
    na aba Registros, o filtro de pendência (Sem OS no Fracttal, Evidência incompleta) e a coluna Pendências.
  - **Sujidade e vegetação** (Levi, 05/10: "é importante!"; `nexus/campo/ronda_checklist.py`; **a aba saiu em
    03/11/2026**: "também é redundante pois os registros já mostram"; a leitura segue no histórico da usina, na Zeladoria
    e na Visão do responsável): o livro de rondas não
    traz o checklist, mas o App escreve cada resposta no texto da OS de ronda no Fracttal ("Sujidade dos módulos: 2;
    Altura da vegetação: 3; Sujidade da vala de drenagem: Parcial; Piranômetro IPOA ...: Limpo"). As listagens do REST
    trazem esse texto em lote: as em verificação já estão na fila da Aprovação; as aprovadas (que não mudam mais)
    ficam em `<pasta de dados>/campo/rondas_aprovadas.json` (fora do git; no PC, `C:\GridcoAuto\nexus`). A primeira
    leitura vai até 90 dias (e, se o Fracttal recusar no meio, continua da página em que parou); depois, a cada 10 min
    no máximo, só o que foi aprovado depois da última leitura completa menos 3 dias (1 a 2 páginas), com 0,5 s entre
    páginas. **Por quê (06/10):** antes era tudo ou nada, ~30 páginas a cada reinício e a cada 30 min; no reinício das
    10:09 o 429 descartou a leitura inteira e Matões 200 mostrou "—" em OS aprovadas que tinham a resposta (15055:
    sujidade 2, vegetação 3, vala obstruída). A tela agora diz quando a leitura falhou ou não terminou
    (`_aviso_checklist.html`). Nada disso vai para o banco. **Ronda sem OS** (não há texto da OS para ler): as de
    11/08 a 06/10 vêm da carga única `nexus_rondas_checklist` (06/10, ver `nexus/dados/CLAUDE.md`), ligadas à ronda
    por `usina_id` + `inicio` (`visao._checklist_sem_os`, `resposta_da_ronda`). Por usina: a
    última leitura no período e a anterior (a seta); nível 1 a 5, acima de 3 pede ação (o `alerta_acima` do App);
    distribuição por nível; vala, sombreamento e sensores sujos. O caminho limpo é o App mandar essas colunas no livro
    de rondas (mudança no App).
    **A tabela (08/10):** colunas Data, Técnico, Usina, Equipe, Região (do Brasil, pela UF), Tipo (curta/longa e o selo
    Avulsa: era uma marca solta sob a data), Sujidade, Vegetação, Sombreamento, Vala, Sensores, OS e **Status**, nessa
    ordem (a pedida pelo Levi; o Status entrou no fim). O número de sujidade e vegetação vai **só com a cor da fonte**
    (`cn-nivel-txt`; 1-2 verde, 3 azul, 4 âmbar, 5 vermelho; vale também no histórico da usina). **Ordem = o mais
    crítico primeiro** ("não fique ordenado pela data e sim pelo que está mais crítico, um balanço entre vegetação,
    sujidade, vala e sensores"; `visao.criticidade`): nível 5 vale 5, nível 4 vale 3, nível 3 vale 1 (sujidade e
    vegetação); vala obstruída 4 (o "suja" do formulário de 07/10 da avulsa também vale 4 no `visao.PESO_VALA`; desde
    08/10 a avulsa usa o "Obstruída" do App), parcial 2; cada sensor sujo 2; o sombreamento não
    pesa (1 resposta em 804 rondas lidas, texto livre). Assim vegetação 5 + vala obstruída (9) vem antes de sujidade 5
    sozinha (5), e tudo no 4 (6) antes de uma vala só obstruída (4). Empate: o maior nível, depois a mais recente. O
    **Status** diz o porquê na cor da gravidade: Vegetação/Sujidade muito alta e Vala obstruída (vermelho), Vegetação/
    Sujidade alta, Vala parcial e Sensor sujo (IPOA...) (âmbar), Sombreamento (azul); sem nada, "Sem alerta". **Os
    botões de filtro saíram** ("se a pessoa quiser ordenar ela clica na coluna que ordena e já era!"): `sv=` não filtra
    mais. Medido em 08/10 (30 dias): 98 de 128 usinas com leitura; nota de 0 a 12 (2 usinas com 10, 1 com 12); Status:
    vala parcial 38, vala obstruída 12, sujidade alta 12, muito alta 7, vegetação alta 10, muito alta 5, sensor sujo 1;
    33 sem alerta. Conferido com a conta antiga sobre a mesma leitura (7, 14 e 30 dias): as mesmas linhas e o mesmo
    resumo; muda só a ordem.
  - **Validação por foto** (Levi, 08/10/2026; `visao.validacoes_por_foto`): a linha do livro da avulsa com
    `origem = "validacao_foto"` (a criticidade revisada por um colega a partir das fotos das rondas do App, importada
    de planilha: ver "Importação da validação por foto" abaixo). **Não é ronda:** fica fora do `fato_ronda`, de
    Registros, cobertura, Quem ronda, Painel, duração e dos indicadores. Entra só na Sujidade e vegetação e no Histórico
    da usina, como a leitura daquela usina naquele dia, em nome de quem validou, com o selo **Validada por foto**
    (`title`: níveis revisados pela foto, não é ronda nova; e qual ronda ela revisou). Havendo ronda no mesmo dia na
    mesma usina, vale o validado para a usina (é a leitura da aba e o ponto da evolução) e a linha da ronda no histórico
    leva a marca **revisada** (`title` com quem validou e os níveis validados). Duas validações da mesma usina no mesmo
    dia: vale a última lançada. A avulsa sem `origem` (ou com `origem` vazia) continua ronda avulsa, e conta.
- **Ronda avulsa** (Levi, 07/10/2026: "a pessoa loga pelo fractal dela ... não terá imagens, só informações da
  tabela, salva nome da pessoa, data e hora e diz que foi avulso, quando passa o mouse em cima de avulso explica o que
  é"; `nexus/campo/ronda_avulsa.py`, botão "+ Ronda avulsa" na aba Registros). Quem entrou com o login do Fracttal
  lança usina mobilizada, data (até 30 dias atrás, nunca no futuro), início e fim (até 8 h), tipo, sujidade e
  vegetação 1 a 5, vala, sombreamento, os três sensores e um comentário livre opcional (até 1.000 caracteres). Com a
  senha geral do Nexus não lança (não dá para saber quem fez). **Conta na cobertura** (decisão do Levi, 07/10) e
  entra na Sujidade e vegetação; não tem nota (sem foto nem GPS), então o veredito é "—", nunca o "Não está bom" de
  nota zero, e não é a pendência "sem OS no Fracttal". O selo **Avulsa** tem `title` com `EXPLICACAO` (mouse e foco
  do teclado) na tabela, no histórico da usina e na sujidade. A mesma pessoa não lança duas vezes a mesma usina no
  mesmo início. Errou: anula (só quem lançou, pelo código do e-mail) e lança de novo; a anulação é OUTRA linha, que só
  aponta a anulada (`anula_id`, quem anulou e quando; sem dia nem usina: com eles, um COUNT por usina e dia no livro
  aberto contava 2 para uma ronda anulada), e o banco não apaga. No banco (`nexus_rondas_avulsas · fato_ronda_avulsa`,
  ver `nexus/dados/CLAUDE.md`) só IDs: nome e e-mail cifrados em `quem_cifrado`, comentário em `comentario_cifrado`
  (Cofre com `NEXUS_CHAVE_CADASTRO`), pessoa como `pessoa_id` + `pessoa_hmac`. **Precisa das duas chaves no `.env`:**
  sem `NEXUS_PESSOA_HMAC` ou sem `NEXUS_CHAVE_CADASTRO` o lançamento é recusado com o motivo na tela (07/10: o servidor
  ainda não tem a `NEXUS_PESSOA_HMAC`). O livro que ainda não existe lê vazio (conferido no banco real em 07/10 e 08/10).
  - **Domínio do App** (08/10, decisão 3 do Levi, antes da 1ª gravação do livro; spec Kimball, seção 9): a vala tem as
    opções do App (`dominios.VALA_OPCOES`: Limpa, Parcial, Obstruída, Não se aplica), com "escolha" de saída (antes o
    "Limpa" ia marcado sem ninguém escolher); o "Suja" de 07/10 não existia no App e não somava com "Obstruída". Cada
    sensor (IPOA, albedômetro, GHI) tem três estados, com **"Não verifiquei" marcado de saída**, que vai VAZIO ao banco;
    "Limpo" e "Sujo" vão como a palavra (`dominios.SENSOR_ROTULO`). O formulário de 07/10 gravava 0 para o sensor não
    marcado, que contava como limpo sem ninguém ter olhado. A palavra também separa as duas formas no livro: um Nexus
    que subiu antes desta mudança (o local da 5070, por exemplo) grava o 1/0 de 07/10 até ser reiniciado, e
    `dominios.sensor_avulsa` lê esse 0 como não verificado. O sombreamento continua sim/não com o "não"
    marcado de saída (a auditoria não o apontou).
  - **Importação da validação por foto** (Levi, 08/10: "Use esse arquivo em excel para subir as rondas avulsas dessas
    usinas, utilize a data de vegetação e sujidade, escolha a data mais recente entre as duas, suba no nome de ...";
    `ferramentas/importar_avulsas_planilha.py <planilha> --pessoa "<nome>" --comentario "<texto>" [--gravar]`, ensaio
    por padrão; a pessoa e o texto vão por argumento: o repositório é público). Cada linha da planilha vira UM
    lançamento pelo MESMO caminho da tela (`montar_linha` + `acrescentar`), com `origem = "validacao_foto"`, que não é
    ronda realizada (fora do `fato_ronda` e da cobertura; as telas a mostram como níveis validados pela foto). Usina pelo
    de-para "Fracttal · Classificação 1" com o texto EXATO (a que não casa sai na lista "fora", dizendo com qual usina
    casaria pelo nome normalizado: o conserto é no cadastro); data = a mais recente entre as datas das fotos de
    sujidade e de vegetação, nunca no futuro, sem o limite de 30 dias; "Sem foto" = vazio; vala, sombreamento,
    sensores e tipo vazios; início = a data às 00:00 de Brasília. A pessoa é achada no cadastro pelo nome ou nome
    padrão (decifrados na memória); se não for exatamente UMA ficha com e-mail, para. Idempotente (mesma usina, data,
    pessoa e origem já válida = pula) e, depois de gravar, relê e bate linha a linha (níveis, datas, origem, pessoa,
    cifras decifrando, nada em claro, as linhas que já estavam no livro continuam). **1º ensaio (08/10, a planilha
    de criticidade validada das rondas Thopen):** 63 linhas, 61 casam (as 2 de fora têm no de-para do Fracttal dois
    espaços que a planilha não tem: "Thopen - Belo Jardim  1 - PE" e "Thopen - Saturnino 1  - RJ"), datas de 20/08 a
    06/10 (3 com as duas datas diferentes), 60 com sujidade e 61 com vegetação; **não gravou**: a pessoa pedida não tem
    ficha no cadastro (0 fichas pelo nome e nenhuma com o sobrenome). Para gravar: a ficha entrar no cadastro, rodar de
    novo com `--gravar`.
- **Cache quente** (Levi, 06/10: "O carregamento das abas está sendo muito lento... O certo seria carregar e ficar
  carregado no cache!"; `visao._ler`, `manter_quente`): medido em 06/10, frias, Central 4,6 s, Rondas 3,0 s, Ranking
  3,1 s (13, 7 e 8 leituras do banco; o Ranking saiu em 08/10); quentes, < 0,05 s. Agora: ao subir, as contas principais são feitas (3,8 s,
  por trás); a cópia vencida (5 min) volta na hora e se refaz em segundo plano; a cada minuto, o que alguém usou nas
  últimas 2 h é refeito antes de vencer; o mesmo livro do banco é lido uma vez por ciclo (2 min). Medido: abas em
  0,01 a 0,13 s, também com as cópias vencidas. Só lê o banco do Nexus (nada de Fracttal), então fica **sempre ligado,
  em toda máquina** (09/10/2026, `nexus/campo/instalar`): o `NEXUS_CAMPO_AQUECER=0` desliga só as leituras do Fracttal
  ao subir (fila da Aprovação, rondas aprovadas, OS de falha e Quadro da equipe da Engenharia). Até 09/10 a chave
  desligava as duas coisas, e o PC, que sobe com ela em 0, ficava sem: a 1ª visita à Central depois de cada reinício
  levava 9,7 s e a hora da leitura era a do clique (Levi, 09/10: "quando clico em Central de atenção ... a hora fica
  praticamente a hora que cliquei").
  Medido no PC depois, na 1ª visita de cada aba, 45 s após subir: Central 0,09 s, Rondas 0,19 s, PT 0,07 s, Zeladoria
  0,01 s, com a hora da pré-carga. Prova: `tests/test_campo_instalar.py`.
- **Quem entra já vem filtrado** (Levi, 06/10: "Quando um supervisor logar, o filtro supervisor já fica para a pessoa
  automaticamente, mas ela pode mudar o filtro se quiser"): no login pelo Fracttal (`nexus/auth/__init__.py`),
  `visao.papel_no_campo` acha a pessoa no cadastro (`pessoa_do_login`: pelo e-mail da ficha; sem ele, pelo nome
  completo, curto ou o do e-mail, só quando é de UMA pessoa) e guarda o PAPEL dela em `supervisor_padrao`
  ({pessoa_id, nome, papel, regioes ou gestor}; `papel_da_pessoa`, nesta ordem): **Coordenador de Campo** = todas as
  regiões (sem filtro); **Supervisor de Campo** = a região dele (a 1ª pela ordem, se cobrir mais de uma); **Gestor de
  contrato** = as usinas dele (o filtro de gestor). Central, PT, Rondas e Aprovação usam `_regiao_campo()` e
  `_gestor()`: sem filtro na URL, o do papel; "Todas"/"Todos" vai como `*`. Sessão de antes (o nome do supervisor em
  texto) não vale como papel. Medido em 06/10: nenhum dos supervisores de então tinha e-mail no cadastro; o e-mail do
  Fracttal na ficha é o caminho seguro (o nome só vale se for de UMA pessoa).
- **PT:** fila "aguardando" da mais antiga para a mais nova; espera = da criação à decisão; parada = mais de 2 h.
- **A PT da APR do dia** (App v246; para todos desde a v256, 10/10/2026): uma APR e uma PT por técnico, OS e dia; o
  App manda no livro de PT a tarefa "APR do dia AAAA-MM-DD" e o ativo vazio (29 das 315 PT em 11/10). O `visao.pts`
  completa com as tarefas da OS no Fracttal (`nexus/campo/apr_dia.py`): as feitas no dia da APR (iniciadas ou finalizadas
  nele), sem nenhuma as abertas no dia, sem nenhuma todas; o equipamento sai do colchete do nome da tarefa ("[Cabine 2] -
  ..."; no "[Grid Co.] - MPM - X", o X). Fonte: o `gestao_pcm.json` da Gestão PCM (`pcm/fonte.ler_gestao`, o mesmo cache),
  porque 25 das 29 OS eram do fim de semana, fora da programação. A linha mostra a 1ª tarefa (+ quantas mais), os
  equipamentos embaixo (desde 23/11/2026 sem o "APR do dia dd/mm" na linha: "tá matando", Levi); o detalhe lista as
  tarefas com o estado. OS que ainda não chegou ao arquivo
  fica como o App mandou, com o dia marcado. Levi, 11/10: "aparece como 'APR do dia'? sendo que está ligado a atividade de
  um ativo no fractal".
- **"Esperando o De acordo" é a MESMA tela da Central > Permissões de trabalho** (Levi, 05/10): as duas incluem
  `templates/campo/_pt_esperando.html` (a Central pede o Por responsável, uma linha por pessoa desde 16/11/2026, e a
  tabela; a APR e PT, desde 23/11/2026, só a tabela, com a coluna Responsável UFV no lugar da região,
  `coluna_responsavel`). A tabela é a enxuta de 23/11/2026 (`pt-enxuta`, 7 colunas: Espera, OS, Usina com o
  equipamento, Região ou Responsável com a equipe, Técnico, APR com as NÃO, e o Assinar com o PDF da APR; a linha abre o
  detalhe). Mudou uma, mudou a outra (os testes conferem as duas).
- **A usina da PT pela OS** (23/11/2026): a PT que o App não liga a uma usina do cadastro ganha a da OS no
  `nexus_os · fato_tarefa_os` (`visao._usina_pela_os`, lido só quando falta), e o texto cru perde o cliente e a UF
  (`visao.nome_da_usina_crua`). Caso: "Transformador 1" e "Thopen · Thopen - Pharmas - PR" na coluna Usina.
- **Tela de PT** (Levi, 05/10; desde 24/10/2026 a regra está em `nexus/torres/hseq/CLAUDE.md`, "APR e PT"): abas
  "Esperando o De acordo" e "Histórico" (todas as decididas, de 20 em 20, por situação), só em tabela desde
  23/11/2026. Filtros de cliente, usina e Responsável UFV, de vários valores, no padrão do Histórico de OS
  (`static/filtros-os.js`), com a conta de cada opção, nas abas. Na tabela: só o número da OS, em verde Grid, no lugar do número da PT (abre a aprovação); Equipamento no
  lugar do Estado; Espera na última coluna; clicar na linha abre o detalhe (PT, equipamento, equipe, região de campo
  com o Supervisor de Campo, gestor de contrato,
  atividades críticas com sim/não/NA, respostas NÃO, 1º aviso, decisão e motivo). O cartão inteiro leva à tabela
  da equipe, com a faixa de quem ela é (região de campo e Supervisor de Campo, técnicos, PT esperando e paradas).
- **PDF e assinatura do técnico pelo Fracttal, sem App e sem Azure** (`nexus/campo/pt_fracttal.py`, 05/10):
  - **PDF** (Histórico e aprovação): no De acordo o App gera o PDF com as duas assinaturas e anexa na tarefa
    ("Permissão de Trabalho <número>"). O REST de anexos (credencial do OS Creator) traz o link já assinado (24 h); o
    Nexus baixa e entrega (`/t/campo/pt/<n>/pdf`), o link não vai ao navegador. Medido: PT-15457-0510-1751, 26,9 KB em
    1,8 s. PT não autorizada não tem PDF.
  - **Assinatura do técnico ao lado de "A PT"**: a da APR (`filled_by_signature`), pelo RPC
    `tasks.work_order_offline_ptw_download` com o login do Fracttal (OS Creator) de quem olha; caminho de arquivo se
    assina com `companies.s3_object_get`. A tarefa da PT sai do REST da OS (a única, ou a de mesma descrição; duas
    candidatas = não chuta). Guardada 1 h em memória, nunca no banco. **Sem prova com login real ainda** (os testes
    usam o RPC falso): o Levi entra com o login dele e abre uma PT.
  - **A tarefa da PT (13/10/2026, PT-15067-1310-1106, "não achei a tarefa desta PT na OS do Fracttal"):** o REST de
    work_orders traz o nome da tarefa em `description` ("[Grid Co.] - MPM - QGBT"); o `tasks_description` vem VAZIO, e
    por ele nenhuma PT de OS com mais de uma tarefa achava a sua. A preventiva tem uma tarefa por ativo com a mesma
    descrição (a OS 15067: 21 tarefas, QGBT 1, 2 e 3 iguais, só o 3 finalizado, o da PT; a PT diz só "QGBT", sem
    código). `pt_fracttal.tarefas_candidatas`: o código do ativo (quando a linha da PT tem), a única da OS, ou as de
    mesma descrição com a finalizada primeiro (depois a em andamento); a assinatura vem da 1ª candidata que a tiver (no
    máximo 4 pedidos com o login de quem olha, `assinatura_das_candidatas`).
- **A assinatura da APR feita no App** (26/10/2026, Levi: "Como tem a mensagem 'o Fracttal não entregou a APR desta
  tarefa'? sendo que a APR nem mais via fractall é, é via app de campo"): a APR do App não fica no formulário de
  Compliance do Fracttal, então o caminho do formulário dizia "não entregou". Agora a rota da assinatura tenta primeiro
  o PDF que o App anexa na OS (o mesmo do Baixar APR, `pt_fracttal.apr_pdf`) e tira dele a imagem PNG da página da
  "Assinatura" (`assinatura_do_pdf`, com o `pypdf`; a foto da equipe é JPEG), pela credencial da empresa, sem pedir o
  login de quem olha; a legenda diz "(App)". Só sem esse PDF (a APR de antes da v251) vale o formulário, com o login.
  Guardada 1 h em memória, nunca em disco nem no banco. Medido em 26/10 nas OS 16982 e 16866: o PDF tem 3 páginas e
  duas imagens (a foto, 900 × 1200 JPEG, e a assinatura, ~660 × 240 PNG RGBA).
- **A Central de atenção SAIU em 22/12/2026** (Levi: "creio que coisas como [...] central de atenção são coisas que já temos
  em visão do responsável"; comparadas as duas no banco real: as 74 rondas pendentes estavam todas na Visão, mas 10 das 32
  PT esperando e o aviso das 49 usinas sem data de mobilização só existiam lá). Os dois foram ANTES para a Visão do
  responsável (ver "O que veio da Central de atenção"); só depois a tela saiu. `/t/campo/atencao` leva à Visão com
  `responsavel`, `cliente`, `equipe` e `q`. Saíram com ela o kanban, os cartões por equipe, região, gestor e responsável
  (`visao.por_*`, `visao.kanban`) e o CSS; a tabela das PT (`_pt_esperando.html`) é só da APR e PT.
  - **O que é "pendente" não mudou** (`visao.atencao`, Levi, 05/10): usina mobilizada que nunca teve ronda, sem ronda há 7
    dias ou mais, ou com a ronda longa pendente pela última ronda (o App repete o aviso em toda ronda curta).
  - Todas as colunas e cabeçalhos das tabelas do campo **centralizados** (Levi, 05/10).
  - **No cartão, do cadastro de pessoas** (`visao._Base._time`): o ícone de homem de capacete com o número de
    técnicos (colaborador de campo da equipe que não está Desligado: os 28 sem status estão todos em equipes sem
    nenhum Ativo) e, da estrutura de O&M de 10/2026, o código da equipe, a região de campo dela e o Supervisor de Campo
    (o "Nome padrão" da ficha, decifrado com `NEXUS_CHAVE_CADASTRO`; sem a chave, "Supervisor <id>"; ninguém = "vaga").
    O "supervisor" de antes (o `supervisor_id` dos técnicos, que na prática é o gestor de contrato) saiu das telas. O
    Levi pediu emoji; é ícone desenhado, pela regra sem emoji na interface. **Filtros de região de campo e de gestor**
    ao lado da região do Brasil. Embaixo da barra, número em cima e o que ele é embaixo ("feitas", "pendentes",
    "total"), para um leigo ler. Medido em 05/10: SP Oeste 03, PI Leste 01, MS Leste 01 sem técnico no cadastro.
  - Os filtros (status) são só a palavra colorida, sem fundo (`.cn-st`). "Detalhe" virou "Observação"; "O quê" virou
    "Status"; a coluna "Quem" saiu. **Nota baixa de fechamento não entra:** é a fila da Aprovação, e o fechamento
    aprovado direto no Fracttal nunca tem decisão no painel, o que dava ponto falso.
- Cópia de 5 min por tela; banco fora do ar = a tela avisa "Não consegui ler o banco do Nexus" e não some. Nos testes,
  sem `app.extensions["nexus_dados_sessao"]`, nunca vai à rede.

## A revisão de desenho da Usinas 360° (12/11/2026)

Levi: "Web design guidelines em todas as páginas do usinas 360°. Vamos procurar hierarquias, ver onde dá para enxugar
informação repetida e deixar mais bonito!". A auditoria olhou as dez telas como estavam em produção, pelas Web
Interface Guidelines (vercel-labs/web-interface-guidelines) e por três perguntas: o que a pessoa vê primeiro, o que se
repete e o que dá para tirar. Depois de ver a auditoria e a prévia da 1ª tela: "Segue pai". **As regras que saíram dela
valem para toda tela daqui:**

1. **A resposta da tela vem primeiro**, não no pé em letra pequena (a pergunta da Visão é "onde focar primeiro").
2. **Cor só no que pede ação.** Se todo cartão tem a borda vermelha, ela não separa ninguém. Em barra de triagem, só o
   "focar" é cheio; "acompanhar" e "em dia" são apagados.
3. **Cada número tem uma tela dona**; as outras mostram o total e levam até lá.
4. **Rótulo é cabeçalho de coluna**, não texto repetido em cada cartão; a legenda das cores, uma vez por tela.
5. **Um nível de superfície** (nada de caixa dentro de caixa).
6. **Procedência e texto técnico moram no "!"** da tela.
7. **Régua nova se pergunta ao Levi**; a revisão só REARRUMA o que as réguas de sempre já dizem.

A ordem combinada: (1) ajustes técnicos e Rotas do dia fora do menu; (2) Visão do responsável, as três abas; (3) Central
de atenção e Rondas juntas (cada número com a sua tela dona); (4) Aprovação de OS (a página manda as 1.325 OS de uma
vez, 3,2 MB); (5) Ranking e Ocorrências. Uma tela por vez. **Feito até aqui (1ª entrega, 12/11/2026):**

- **Ajustes técnicos:** "…" nas mensagens de carregamento das fotos da ronda; o ponto do gráfico de evolução com o foco
  do teclado à vista; `color-scheme` por tema e `theme-color` (casca: `nexus.css` e `base.html`); `text-wrap: balance`
  no título e na pergunta.
- **Rotas do dia saiu do menu** (`TELAS_QUE_SAIRAM`): era o lugar reservado e mostrava "Para construir esta tela, crie a
  view em nexus/torres/campo/".
- **Visão do responsável > todos é uma TABELA EM BLOCOS** (`_responsaveis_todos.html`, `.rs-*` no `campo.css`,
  `static/responsaveis-todos.js`; 23/12/2026, no lugar do quadro com as barras da triagem de 12/11, que o Levi achou
  feio: "o amarelo ele tá meio opaco [...] um cinza do nada, dá pra entender [...] nada, um monte de número"). O esboço
  que ele aprovou, com o que mudou nas duas voltas:
  - **Uma linha por Responsável O&M, da pior meta do mês para a melhor** (`por_responsavel`; "Sem responsável O&M" sempre
    no fim, em qualquer ordem). Cada área é um bloco separado, com a faixa e o fundo da cor dela ("bota um destaque maior
    entre as áreas [...] se eu não tivesse lido com bastante atenção, eu não perceberia"): Performance (meta em barra, com
    o traço nos 100%; abaixo da meta; paradas agora), Acompanhamento (rondas pendentes, PT paradas, extintores vencidos)
    e Manutenção (tarefas atrasadas). As cores das áreas não são as do semáforo. **Sem ícone nas áreas e com a ponta
    quase reta** (`--rs-ponta`, 6 px): "tira esses ícones e deixa um pouquinho mais quadrado, sem ser 100% quadrado".
  - **Pendências, a última coluna** (`soma()["pendencias"]`): paradas agora + rondas pendentes + PT paradas + extintores
    vencidos + tarefas atrasadas, a soma do que está à vista. Abaixo da meta fica de fora (é resultado). A OS de parada
    com a tarefa atrasada conta nas duas colunas, e por isso duas vezes no total (4 das 21 em 23/12/2026).
  - **Os cliques:** o número leva às usinas dele na Visão geral (`filtro`); a linha, ao Painel da pessoa; Paradas agora
    (no alto ou na linha) abre a lista na janela, com há quantos dias; os outros números do alto põem o pior em cima.
  - **A conta é só a do servidor:** a busca (enquanto digita) e o Cliente pedem a página e trocam os pedaços
    `data-rs-parte`, sem recarregar e sem perder a ordem. Escolher um Responsável no filtro abre o Painel dele.
  - A faixa vermelha "Parada agora" não aparece aqui (é o 1º número); segue no Painel e na Visão geral. Chamados, tarefas
    pausadas por pessoa, disponibilidade e semana passada ficam nas usinas da pessoa.
  - **Prova:** `tests/test_campo_responsaveis_todos_2312.py` (cada número é o da `soma`; o total é a soma da linha; a
    ordenação com dois andares de cabeçalho). Com o banco de verdade, só leitura, em 23/12/2026: os totais iguais aos do
    esboço (21, 89,1%, 70, 30, 684), sem rolar a 1440x900 e sem nome cortado a 1366.
- **A Parada agora numa linha** (ver "O bloco Manutenção, a Limpeza e a faixa Parada agora").
- **Prova:** `tests/test_campo_design_360_1211.py`; na bancada com o banco de verdade só para leitura, nos dois temas e
  a 500 px.

**2ª entrega (12/11/2026, as outras duas abas da Visão do responsável):**

- **Painel:** a Parada agora é a mesma linha das outras abas (era o bloco vermelho com TODAS em texto corrido, 18 na
  visão de todos); a lista inteira abre no clique, então a regra dele segue valendo (Levi, 28/10/2026: "não podemos
  deixar nada de fora"). Os dois números do alto (PTs pendentes, OSs em verificação) ficam com a altura deles
  (`.pn-topo` com `align-items:flex-start`; antes esticavam vazios até a altura do bloco). **Não mexi** no que é decisão
  dele no Painel: a página 20% menor (`zoom:.8`), o título com o nome da pessoa, as 6 linhas por quadro com rolagem.
  **A faixa fechada na altura dos dois números** (29/11/2026, Levi: "as paradas agora, quando são só uma linha, não está
  do mesmo tamanho de OS sem verificação e PTs pendentes, tem que estar [...] mais simetria"): medido no Edge, 58 px os
  números e 44 a faixa. Uma medida só, `--pn-topo-alto` (58 px) no `.pn-topo`, cravada nos números e na faixa fechada
  com a borda dentro (o `zoom:.8` arredonda a borda de 1 px e a faixa ficava meio pixel mais alta); aberta, ela cresce
  para baixo com a lista. Prova: `tests/test_campo_painel_parada_simetria_29_11.py` e a medida no Edge (46,39 px os três
  depois do zoom).
- **Visão em tabela:** o número do grupo sem caixa (desde 25/12/2026, no alto da coluna dele), e na lista só o crítico e a
  atenção têm cor: toda célula colorida escondia o problema.
- **Rondas:** a faixa ficou com os cinco números do que foi FEITO; o "Nunca tiveram ronda" (pedido dele de 08/10/2026) e
  a "Usina mais atrasada" saíram da faixa, e uma linha leva à Visão do responsável (`rd-pend`; à Central até 22/12/2026). A Qualidade e o Veredito seguem em
  duas colunas: a auditoria dizia que repetiam, mas não repetem (a mesma qualidade de 95% dá "Atenção" numa ronda e
  "Muito bom" em outra, porque o veredito olha também a duração e as pendências).
- **Prova:** `tests/test_campo_design_360_central_rondas_1211.py`; na bancada com o banco de verdade, nos dois temas.

## Visão do responsável (12/10/2026)

Levi: "Precisamos criar uma visão que os supervisores irão usar, uma visão que ele olha as usinas, as metas, os
problemas, onde ele deve focar, no que ele deve deixar. No caso seria separado por responsável". Depois do 1º desenho:
"aposte em um formato reduzido que quando eu expanda aparece mais informações / Separe a visão em dois blocos (...)
Seria interessante também incluir os extintores", aprovado no protótipo com "só tira a parte de Tempo do COS". E: "O
nexus é um ambiente centralizado e precisamos ter os dados se conversando!". `/t/campo/responsaveis`, a 1ª tela do
Campo. Conta em `nexus/campo/responsaveis.py`.

- **A 1ª abertura depois de cada deploy e a pré-leitura** (Levi, 19/10/2026: "as vezes abre rápido e as vezes é um
  parto para abrir"): a conta fica pronta na memória (`visao._ler`, 5 min, renovada por trás) e a tela abre em 0,01 s,
  também depois de 1, 2 e 5 min parada (medido). A demora era só a conta fria: o servidor reinicia a cada push no Nexus
  (12 a 22 vezes por dia útil na semana de 12/10; 38 no dia 18/10), a memória zera, e a pré-carga só passa 5 min depois
  de subir (a cota do Fracttal, `auth/pre_carga.py`). Quem abria antes disso esperava a conta inteira: 26 s com a
  Central, as Rondas e as PT já prontas e 46 s sem elas, no banco real, com as abas lidas uma a uma (23 a 27 listagens
  do banco, ~0,5 s cada) e as páginas uma depois da outra. Agora a conta começa pela **pré-leitura**
  (`responsaveis.pre_leitura` → `visao.carregar`): as abas das fontes (22 em 14/12/2026) numa listagem só, com as páginas em paralelo;
  a programação do PCM aproveita a mesma listagem. Medido duas vezes, cada par na mesma hora e no mesmo banco:
  **44,6 s → 15,2 s** e **38,1 s → 18,5 s** (o banco lento, na carga das 11:10), com a conta igual (131 usinas). Falhou a pré-leitura, cada fonte lê a sua, como antes. **Fonte nova que lê um livro pelo
  `_livro` entra na `pre_leitura`** (o `test_a_pre_leitura_cobre_as_fontes` cobra; o livro das OS pausadas entrou na
  conta em 10/12/2026 sem entrar nela, o teste ficou vermelho e só a suíte inteira de 14/12 mostrou: fonte nova na
  Visão = rodar o `tests/test_campo_pre_leitura_19_10.py` antes de subir). O resto da espera fria é o banco
  (as 62 páginas, 8 a 12 s com ele lento) e a Manutenção (a programação do PCM e os motivos, ~5 s).
  **O filtro também não espera o banco** (Levi, 19/10/2026: "quando eu já filtrei o responsável e vou filtrar o cliente
  carrega de novo ... e acaba demorando"): cada filtro é um pedido novo e a conta vem da memória, mas o pedido relia as
  duas cópias curtas quando venciam (quem olhava a tela mais de um minuto antes de filtrar): as ocorrências abertas
  (1 min) e o de-para dos sites do Fracttal (2 min). Medido no banco real, trocando o cliente: depois de 1 min parado
  0,97 s → 0,02 s, depois de 2 min 1,47 s → 0,04 s, sem nenhuma leitura no pedido (o site agora vem na conta; as
  ocorrências voltam na hora e se releem por trás). Prova: `tests/test_campo_filtro_responsavel_19_10.py`.
- **O Nexus travado de 19/10/2026 e as três travas contra a avalanche** (Levi: "o nexus travou foi tudo não carrega
  nada"; das 14:47 às 14:55 até o /saude estourava 40 s, e o Raio-X das 15:06 mostrou duas Visões do responsável frias
  calculando juntas, presas lendo o banco, e o Desempenho esperando a listagem dele). O banco mora no mesmo servidor
  (app.gridco.com.br; a máquina com carga 3,8 de 4 núcleos), e tudo que o Nexus pede a ele junto vira fila:
  1. **A decisão de PT e a ronda avulsa zeravam TODAS as contas do Campo** (`visao.limpar()`, desde 05/10 e 08/10):
     cada tela voltava do zero na visita seguinte, todas juntas. Agora sai só o que mudou (`visao.esquecer_pt`,
     `esquecer_ronda`): a decisão relê só a conta das PT e os livros dela (a decisão do Nexus aparece na página pelo
     `decisao_pt.da_pt`, e o livro do App só muda quando o App a processa); a avulsa refaz as Rondas na hora (quem
     lançou se vê) e deixa a Central e a Visão do responsável com a cópia, refeitas por trás (`_VENCIDAS`).
  2. **Uma conta fria por tela** (`visao._fria`): quem chega enquanto ela roda (outra pessoa, quem recarregou a página,
     a renovação por trás) espera a mesma, até `ESPERA_S` (60 s; depois, a tela diz que a conta está sendo feita). As
     contas guardadas não se pedem em círculo (a Visão usa a Central, as PT e as Rondas; a Central usa as PT).
  3. **Teto de páginas do banco no processo inteiro** (`VAGAS_BANCO` = 6, no `carregar`): antes eram 6 por conta.
  Medido no banco real, três aberturas frias da Visão ao mesmo tempo: o que estava no ar fazia 3 contas, 238 pedidos ao
  banco (até 18 juntos) e levava 52 s; agora 1 conta, 80 pedidos (no máximo 6 juntos), 18 s. Prova:
  `tests/test_campo_sem_avalanche_19_10.py`.
- **Três blocos, uma lista** (desde 18/10/2026 na Visão geral, que tirou Onde focar; seção própria abaixo):
  **Performance** (meta, PR, disponibilidade; os ativos falhando como etiqueta no nome), **Manutenção** (seção própria
  abaixo) e **Acompanhamento** (rondas, limpeza, PT, chamados, extintores). Acima, a faixa **Parada agora**. Cada usina
  é uma linha compacta com os valores coloridos pela régua; clicar abre o detalhe dos três blocos (`<details>`, sem
  script), com os títulos no centro e sem os links das telas donas no fim (Levi, 18/10/2026: "Esses links no final com
  palavras em verde grid pode tirar, a ideia é resolver a maior parte por essa tela"): o que se resolve dali abre por
  cima, na janela de fundo desfocado (o dia a dia, os ativos, a PT, o card da OS, o card da ronda). Cada bloco tem a própria triagem (focar = crítico ou PT parada; acompanhar = só
  atenção; em dia) e **todas as usinas viram linha, inclusive as em dia** (Levi, 13/10/2026: "Tem que aparecer todas as
  usinas do responsável inclusive as que estão em dia"). **A ordem de cada bloco** (o clique no nome do bloco ordena por
  ela; "Ordene da pior meta para a melhor em performance e em acompanhamento ordene pelas rondas"): a Performance pela
  meta do mês, da pior para a melhor, sem meta no fim (`ordem_da_meta`); a Manutenção pelo nível e pelas atrasadas
  (`ordem_da_manutencao`); o Acompanhamento pela ronda, a pior em cima (`ordem_da_ronda`: nunca teve; sem ronda há 7
  dias ou mais, mais dias primeiro; longa pendente; em dia, a mais antiga primeiro; sem dado). As réguas de cada alerta
  ficam no "!" amarelo ao lado do título (o `explica` de `_explica.html`, desde 05/11/2026; de 18/10 a 05/11 ficavam
  atrás de um "!" abaixo da tabela), fechado ao abrir a tela, com a hora da leitura (a caixa "Gerencial, Confiabilidade
  (...) lido às" do canto do cabeçalho saiu no mesmo dia; Levi: "pode ficar nos disclaimers"); até que
  dia vai a disponibilidade e o que ficou fora do de-para foram para lá em 23/12/2026 (Levi: "esse disclaimer aí pode
  tirar, disclaimer de baixo, não faz sentido"). No pé só aparece o livro que não chegou, e só quando não chega.
- **Nenhum indicador refeito com régua nova.** Cada número vem da tela dona, pela MESMA fonte que o Nexus já usa, e cada
  alerta usa a régua de lá (`REGUAS`, mostradas na nota da tela, por bloco).
  - Meta do mês: `nexus_performance · fato_meta_usina_mes`, o `_gerencial_payload` da plataforma publicado pelo worker
    do servidor (`plataforma/gerencial_publicar.py`). < 90% crítico, < 97% atenção (o `atgTag` da Visão gerencial); PR
    abaixo do previsto, atenção. **O número anômalo** (Levi, 18/10/2026: "apenas sinalize que o número está anômalo e o
    dado pode estar errado, temos que sinalizar pela plataforma e não ficar travando a construção!"): a plataforma marca
    a coluna `anomalia` do fato com códigos de `dominios.ANOMALIA_META` (`meta_baixa`, `meta_alta`: a régua única que o
    Levi escolheu na plataforma, a meta do mês fora de 2 a 8 kWh por kWp por dia; `geracao_impossivel`: dia tirado da
    conta pelo filtro de geração acima da potência × 12 h, o da Ibirapuã II); a Visão mantém o número e a cor e põe
    "anômalo" ao lado, com a frase na dica e no detalhe. Código desconhecido aparece como "número anômalo (a plataforma sinalizou)", nunca some.
    Caso que criou: Santo Anastácio e Álvares Machado com 217% e 331% em 10/2026 (a meta de outubro baixa no BD_Thopen). Usina com duas linhas no Gerencial (Santarém 1 e 2): produção e meta somam,
    atingimento refeito sobre a soma, PR pesado pela meta.
  - Disponibilidade: `falhas_performance · disponibilidade_dia`; o mês é a média dos dias fechados (a régua de lá é
    `12 h × dias`); duas usinas do Gerencial na mesma do cadastro, pesadas pela potência. < 80% crítico, < 99% atenção.
    Provado em 12/10: 129 de 130 usinas iguais à tela da plataforma.
  - Ativos: os `sinais` da Engenharia › Confiabilidade (`engenharia._dados()`), o nível de lá; "monitorar" não alerta.
  - Rondas e PT: `visao.atencao(14)` e `visao.pts()`. **PT parada de HOJE = "agora"** (topo do foco: técnico parado no
    campo); parada de dias anteriores = crítico "sem decisão desde DD/MM" (33 de 34 eram de 1 a 6 dias atrás em 12/10).
  - **Chamados: `nexus_chamados · fato_chamado`** (abaixo), o mesmo dado do quadro Acompanhamento de chamados: em aberto
    com o fabricante = atenção; o nome do equipamento pela dimensão de equipamento. **Até 12/10 vinham da planilha de
    tickets** (mais de 1.000 "abertos", sem fim desde junho, contra 18 do quadro): o Levi pediu a troca.
  - Extintores: a conta do HSEQ (`nexus/hseq/extintores.py`): vencido = crítico; vence em 30 dias ou sem conferência há
    mais de 30 dias = atenção (a "sem conferência" só alerta se nada venceu nem vai vencer: o mesmo extintor não alerta
    duas vezes).
  - **O Tempo do COS saiu** no protótipo aprovado (12/10): a régua continua na tela do COS.
- **A usina do nome** (`Nomes`, para a meta e a disponibilidade): o de-para publicado dos sistemas de nome, depois o nome
  do cadastro, por fim o Fracttal ou o código. Nome sem acento, sem caixa, romano vira número. Nome de duas usinas não
  liga. Medido em 12/10 com o Gerencial: 139 de 161 ligam; as 22 que sobram não estão mobilizadas.
- **Cartões por responsável** (o padrão de quem não é responsável): os dois blocos, cada um com a triagem e os números
  do grupo (meta, abaixo da meta, disponibilidade; rondas, PT paradas, chamados, extintores vencidos). Responsável O&M
  = `usinas.responsavel_om_id`, o mesmo da Central.
- **O responsável que entra pelo Fracttal vai direto para o Painel dele** (Levi, 12/10/2026: "caso a pessoa que logue
  seja algum desses responsáveis não vai aparecer por responsável, já vai direto para Onde Focar!"; Onde focar virou a
  Visão geral em 18/10/2026, e o Painel passou a ser a tela inicial em 28/10/2026): `_responsavel_do_login`
  (guardado em `session["responsavel_padrao"]`) marca o filtro nele, a tabela de todos (`modo=cartoes`, o "Por responsável") não abre e o `modo=cartoes` do
  endereço não vale para ele (o Ranking das equipes, desde 18/10/2026, ele vê, com as equipes dele); o filtro continua (para olhar as usinas de quem ele estiver cobrindo; "Todos" mostra as
  de todos, ainda na Visão geral). Quem não é responsável (admin, coordenador) segue com os cartões; o clique no cartão
  de um responsável abre o Painel dele.
- **Esperando o De acordo é só PT** (Levi, 12/10: "na verdade esperando de acordo é só PT então mostra só PT"): o rótulo
  é "PT".
- **As janelas por cima da tela** (Levi, 12/10/2026: "precisamos mostrar para o supervisor de onde está vindo!"; "ao
  clicar aparece um card sobrepondo a tela dando um blur de fundo"). O valor da Performance (Meta, PR, Disp.) e o "dia a
  dia" do detalhe abrem um `<dialog>` (fundo `--veu` com `backdrop-filter: blur`), com o pedaço de página da rota
  `/t/campo/responsaveis/usina/<usina_id>/<meta|pr|disp>` (`responsaveis_painel`, template `_resp_painel.html`, sem a
  moldura; o script da tela busca e põe no `<dialog>`). **Nunca um 500 cru** (13/10/2026: no servidor recém-subido, no
  9ec8fe3, toda janela da Meta dava "HTTP 500" e a mesma versão abria no PC com o mesmo banco; sem o texto do erro não
  havia como achar a diferença): o que quebra ao montar vira, dentro da janela, "Não consegui montar esta janela" com o
  tipo e o texto do erro, e o traceback vai ao log (`nexus.campo`); a leitura que falha diz também o texto do erro.
  - **Meta**: a tabela do dia a dia (geração da meta, geração real, diferença, % do dia) e o total = a soma dos dias
    contra a meta dos mesmos dias (a conta do Gerencial). Fonte: `nexus_performance · fato_desempenho_usina_dia`. As
    linhas são os dias que o **Gerencial** conta no atingimento, com a geração dele (`ger_dia` do `_gerencial_payload` da
    plataforma, 13/10/2026), e a meta do dia exata dele (a do mês ÷ os dias do mês): fecha nas 135 usinas com série
    (produção, dias e %, provado com o Gerencial de outubro). Até 13/10 a geração vinha do PR diário e não fechava em 78
    de 131 (a Thopen pula o dia com POA até 0,3: Indaiatuba 5 dias e 87% contra 12 dias e 66%; o BD_Performance escreve
    0 no dia em branco: Castelo do Piauí 31 dias e 54,9% contra 9 e 189,1%). O dia só do PR diário (geração vazia) não
    entra na tabela. A janela só mostra o mês corrente (no mês fechado o Gerencial cobra o mês inteiro). E o porquê de
    cada dia (Levi, 13/10/2026: "na tabelinha da meta por dia você adicione o POA DEF e a disponibilidade!"): o POA do
    dia (o da série; vazio quando o sensor não leu) e a disponibilidade do dia fechado (`disp_diaria`, o mapa da janela
    da Disponibilidade; vazia até o dia fechar ou na usina fora do Gerencial › Disponibilidade), na régua 99/80 dela. No
    total, o POA é a soma dos dias da tabela e a disponibilidade é a do mês (o mesmo número da coluna Disp.).
  - **PR**: "essa mesma visão do PAINEL NOC > HISTÓRICO > PR > PR DIÁRIO EXPANDIDO PORÉM UMA MELHORIA": as barras da
    geração com a linha do POA (eixo da direita) e as metas tracejadas e, embaixo, a curva do PR com a meta. SVG montado no
    servidor (`nexus/campo/responsaveis_graficos.py`, sem biblioteca, como o resto do Nexus); a barra pela meta do dia
    (97/90, a régua do Gerencial); dia sem valor quebra a linha; a dica de cada dia no `<title>` da coluna. A barra é a
    geração do Gerencial; o POA e o PR, os do PR diário (o dia com POA até 0,3 fica com barra e sem PR).
  - **Disponibilidade**: o mapa diário da usina (a legenda do Gerencial › Disponibilidade: 100% sem evento, 99–100,
    95–99, 80–95, 50–80, abaixo de 50) e as OS que formaram o valor (`falhas_performance · disponibilidade_os`, publicada
    com o diário): OS, tipo, o que parou, início, fim, duração (do início ao fim), horas de sol (as que contam, da OS no
    mês: as mesmas em cada usina dela) e perda. **A perda é a da OS NESTA usina** (a régua do Gerencial: kWp afetado ×
    horas de sol, sem a irradiação), e o total da janela é a perda da usina no Gerencial. **Desde 15/10/2026 a
    disponibilidade é só do Fracttal, isolada da geração** (Levi: "a geração não deve afetar a disponibilidade"): a OS
    aberta conta, e a nota da janela diz isso; até ali a geração "desmentia" dias e a OS podia ficar com 0. Até 13/10/2026
    a plataforma repartia a perda da OS de duas usinas pela potência (setembro: 47.893 kWh na usina errada entre
    Rodrigues 1 e 2).
  - **PT**: a OS da PT no detalhe abre a PT por cima para aprovar sem sair da tela (Levi: "não tirar a pessoa da tela pois
    ela vai ter que voltar para ver mais usinas"): `/t/campo/responsaveis/pt/<numero>?ativo=&volta=`
    (`responsaveis_pt`, `_resp_pt.html`), a mesma linha e a mesma decisão da tela da PT, assinada com o login do
    Fracttal; o `volta` (só /t/campo/) traz de volta à Visão com os filtros. A página do Nexus não abre em iframe
    (`base.html` sai do iframe): por isso o pedaço de página, e o script da tela busca a assinatura e quem assina. É o
    mesmo card que o Levi pediu de novo em 18/10/2026 ("Em PT, quando tiver, quero a mesma solução do card com blur para
    a pessoa conseguir assinar a PT alí mesmo!"): De acordo e Não autorizo, com o login do Fracttal. Desde 26/11/2026 o
    De acordo é o card de assinar (`pt_assinar`, com o desenho) e o `de` dele é o `volta`, nunca o endereço do pedaço; e
    o pedaço pedido como página (`Sec-Fetch-Dest: document`) vira esse card. O caso (04/12/2026): o Voltar do card
    depois de assinar abria o pedaço cru, sem moldura nem estilo, e dois supervisores mandaram o print.
  - **Ronda e Limpeza** (Levi, 18/10/2026: "Deixe a informação da última ronda apenas em limpeza pois está redundante";
    "ao clicar na última ronda aparece um card sobreposto sobre a tela com um blur de fundo mostrando como foi a última
    ronda, fotos, data, quem fez"): a data da ronda aparece uma vez só. Se a leitura da Limpeza é da última ronda, a
    data fica na Limpeza ("ronda de 07/10"); se a última ronda veio sem a limpeza, fica na Ronda ("última ronda em
    15/10"). A data abre o card da ronda: `/t/campo/responsaveis/usina/<id>/ronda?os=&data=` (`_resp_ronda`,
    `_resp_ronda.html`), a ronda do histórico da usina (o mesmo do Rondas › usina) pela OS ou, sem OS, pelo dia: data e
    hora, quem fez, tipo, qualidade, sujidade, vegetação, vala, sensores, pendências e as fotos da OS no Fracttal (o
    pedaço `ronda_fotos_os`, pedido pela janela só quando ela abre; a miniatura amplia dentro do card, porque a caixa de
    foto das Rondas ficaria por baixo da janela). Na cópia de prova as fotos não vêm (a trava recusa o pedido de token do
    Fracttal) e o card mostra o "Tentar de novo" de sempre.
  - **Ativos falhando** (Levi, 13/10/2026: "Para esses ativos falhando da engenharia, conseguimos criar uma visão?"):
    a etiqueta "N ativo(s) crítico(s)/em atenção" da linha e o "ver os ativos" do detalhe abrem a janela `ativos`
    (`ativos_da_usina`): os sinais da Engenharia › Confiabilidade da usina em crítico e atenção (os mesmos do detalhe,
    na régua de lá; os em monitorar só contados), a **linha do tempo das OS dos 30 dias** (ativo × dia: a OS de falha
    cheia, a de serviço vazada, o número quando há mais de uma no dia) e, de cada ativo, o que a gaveta de lá mostra: o
    porquê, falhas em 30 e 7 dias, o P90 da família, MTBF, MTTR, a disponibilidade do ativo e as últimas OS (link do
    Fracttal). Lê o que a Confiabilidade já leu (`engenharia._dados()`), sem ler o Fracttal de novo e sem mexer no cache
    de lá; a data da OS vem sem o ano ("13/10 09:30": `_dia_da_os` põe o ano de hoje, ou o anterior se cair no futuro).
  - **Observação do responsável** (Levi, 13/10/2026: "um campo para Observação do Responsável ... ficará salvo o dia e
    hora, só os responsáveis podem comentar, incluindo responsáveis de outras usinas ... para caso de férias! ... salvo
    em algum canto do Nexus para posteriormente poder juntar esse comentário para relatórios"): embaixo da tabela da
    Meta, a lista (a mais nova em cima: quem, dia e hora; "cobrindo" quando quem escreveu não era o responsável da
    usina) e o campo para escrever. Grava em `nexus_observacoes · fato_observacao_responsavel`
    (`nexus/campo/observacao_responsavel.py`, o mesmo caminho da ronda avulsa): no BANCO, para o PC e o servidor
    gravarem e lerem o mesmo livro; o texto e o nome só cifrados (o Cofre da chave do cadastro), a pessoa por
    `pessoa_id` + `pessoa_hmac`, `do_responsavel` sim/não. **Quem escreve:** quem entrou pelo Fracttal e é Responsável
    O&M de alguma usina, em qualquer usina; o administrador pela senha não escreve. A gravação devolve a janela da
    Meta de novo (o script da tela envia sem sair da janela; recusa volta com o motivo e o texto digitado); pedido de
    outro site é 403 (a régua da moldura; o lançar e o anular da ronda avulsa também, desde 08/11/2026). O formulário leva um `novo_id`: enviar de novo depois de um erro tardio (gravou e falhou na conferência) não duplica. Para relatório: `para_relatorio(de, ate)` decifra no Nexus. O livro nasce na
    1ª observação de um responsável (registrado no catálogo antes). Nada se edita nem se apaga.
  - Sem o dado no banco (a série ou as OS antes da 1ª publicação; a usina sem aba no BD), a janela diz por quê.
- **Isolamento** (regra 13): cada fonte em `_ler_fonte`; a que falha volta vazia e a tela diz qual. Sem o livro da meta
  ou o dos chamados (antes da 1ª publicação), a tela avisa e não cobra por eles.
- Custo: cópia de 5 min por `visao._ler`, refeita em segundo plano. Fria, medida no banco real em 18/10/2026 (PC, com
  as fontes novas da Manutenção e da Limpeza): ~24 s antes de ler a programação do fim; as partes: cadastro 3,2 s,
  Central 4,0 s, Rondas (a Limpeza) 4,6 s, chamados 4,7 s, a programação inteira 4,4 s (agora 1,3 s, do fim), a conta da
  Manutenção 3,1 s. NÃO entra no aquecimento do `manter_quente` (a conta chama a Confiabilidade, que pede a releitura das
  OS de falha ao Fracttal, e o PC sobe com `NEXUS_CAMPO_AQUECER=0`).
- Prova: `tests/test_campo_responsaveis.py` e `tests/test_campo_manutencao.py`. Protótipo e ensaio com o banco real:
  `create_app()` + `app_context()`, `os_falhas.pedir_releitura` desligado e `responsaveis.visao_responsaveis()` (fora do
  repositório: o resultado tem nome de responsável). A tela inteira sem senha no navegador: o `test_client` com
  `session_transaction` (`logado` e `admin`), a trava da cópia de prova (`subir_copia_de_prova.instalar_trava`: nada
  que não seja GET sai) e o HTML salvo com o `static` ao lado, servido por `python -m http.server` (18/10/2026).

### O que veio da Central de atenção (22/12/2026)

- **A PT esperando em usina que a Visão não lista** (`responsaveis.pts_fora`: sem data de mobilização, fora de operação ou
  sem ligação com o cadastro). A Visão monta uma linha por usina MOBILIZADA, e a PT das outras sumia: em 22/12/2026, 10 de
  32, a mais velha há 27 dias. **PT esperando sempre aparece**, porque esconder deixa o técnico parado no campo. Entra na
  conta das PT do responsável da ficha (e só nela: triagem e números das usinas não mudam), na lista do Painel com o porquê
  e, na Visão geral, no botão "N PT fora da lista", que abre todas. A sem usina no cadastro é do "Sem responsável
  O&M", que ganha cartão mesmo sem usina nenhuma.
- **O aviso das usinas em operação sem data de mobilização veio e SAIU em 23/12/2026** (Levi: "Isso daqui é um problema de
  outro setor"): quem conserta é quem cuida do cadastro, e o jeito de avisar esse setor ainda vai ser combinado. Não pôr de
  volta aqui. A conta (`visao._Base.sem_mobilizacao`) fica, e o pé das Rondas ainda a mostra.
- **De onde sai o responsável** (Levi perguntou em 23/12/2026 se era o setor de Base → Acessos): **só da ficha da usina**
  (`usinas.responsavel_om_id`). O setor decide que telas a pessoa abre, nunca de quem é a usina: em 23/12/2026 havia
  responsável em quatro setores diferentes, e gente da Supervisão de Campo sem usina nenhuma.
- **Prova:** `tests/test_campo_visao_sem_central_22_12.py`.

### O Painel do responsável (28/10/2026)

Levi: "com base no que já temos no acompanhamento do responsável quero uma tela feita mesmo para o responsável que não
seja um tabelão. Então eu escolheria o responsável, vai ter o nome do responsável como [título] e mostrará: Usinas abaixo
da performance, chamados abertos, PTs pendentes, Ranking das equipes do maior para menor, acompanhamento de rondas! (...)
uma tela inicial claro, se for para se aprofundar aí é outro nível". A aba **Painel** (`modo=painel`), a conta em
`nexus/campo/painel_responsavel.py` (pura) e o bloco `{% if modo == 'painel' %}` do `responsaveis.html`.

**O Nexus IA Insights, entre os filtros e os KPIs (29/11/2026**, Levi: "Quero trazer esse Nexus IA Insights de Usinas >
Prontuário usinas para Usinas 360° · Visão do responsável [...] uma não anula a outra, elas vão coexistir trazendo o mesmo
resultado, vai servir para guiar o supervisor e ele não ter que ficar abrindo a mesma aba"). **Uma linha só, e o
clique na usina** (no mesmo dia saíram a 1ª versão, um bloco por usina: "ficou muita poluição [...] Deixa uma linha
assim, escrita Nexus IA Insights. Clique na usina [...] E aí o cara vai lá, clica e carrega o insight"; e a 2ª, com um
campo para digitar a usina: "eu não quero essa barra de pesquisar [...] ele vai clicar na usina e usinas abaixo da
performance, que não é usinas abaixo da performance, né? É todas as usinas"): a linha diz "Clique na usina em Usinas
ordenadas pela performance" e o **clique na linha da usina daquele quadro** (que passou a se chamar **Usinas ordenadas
pela performance**, eram todas as usinas) carrega embaixo da linha o Insights de hoje dela, como o prontuário pede (um
clique de quem quer ver, uma usina por vez); a usina fica marcada e a tela sobe até o Insights. O **dia a dia da meta**,
que era o clique da linha, fica no Insights da usina clicada (o botão "Dia a dia da meta" ao lado do nome; Levi: "A
parte do dia a dia não deve ficar aparecendo nas usinas ordenadas pela performance [...] para ver o dia a dia a pessoa
tem que clicar"). Só no Painel de UM
responsável (`insights_ia` na rota); no de todos, a linha não aparece e o clique segue abrindo o dia a dia da meta.
**Com o Insights vêm a conversa com a IA e o dossiê** (29/11/2026, Levi: "senti falta do chat, de eu conseguir perguntar
para IA coisas específicas ali da usina. E também conseguir baixar o dossiê [...] ao lado esquerdo de exportar
relatório"). A conversa é o **robô do canto, o mesmo do prontuário** (`comando/_robo.html` e `robo-ia.js`; 25/12/2026,
Levi: "até o pergunte para IA também tem que estar do mesmo jeito"; até então, uma caixa embaixo do Insights): nasce
escondido, o clique na usina diz de qual ele fala (`NexusRobo.usina`), e trocar de usina começa outra conversa. Ele fica
fora do `.pn-pagina` para não encolher com os 80% da tela. O "Baixar dossiê" fica à esquerda do "Exportar relatório",
apagado até o clique numa usina, que passa a baixar o `dossie.md` dela.
**É o mesmo alto do prontuário** (25/12/2026, Levi: "Essa visão aí do prontuário de insights ofensores tem que aparecer
também ali na visão do responsável [...] no mesmo estilo também"): o pedaço `comando/_topo.html` com `no_painel`, a usina
ao lado e o Insights com a frase, os ofensores e as três colunas. Mexeu nele, muda nas duas telas; aqui o único botão da
coluna é o Dia a dia da meta. No clique ele entra só com o nome, as três colunas chegam na hora
(`/t/campo/usinas/<id>/ia/diagnostico`, o guardado do dia) e a coluna da usina, a frase e os ofensores logo depois
(`/ia/insights`, `NexusDiag.completar`): com as fontes frias, a conta leva de 4 a 24 s. O desenho é do
`static/comando/diag-ia.js` (o `comando.css` entra na página só com o Insights). O que se faz abre o prontuário da usina
noutra aba, já no lugar: o cartão (`#pu-<cartão>`, também o do ofensor) e a janela do Fazer/Solicitar e dos extintores (`?jan=`, só a da
própria usina); o card da OS abre ali mesmo (o `card_os_abrir.html` da página). A rota tem também o **só ler**
(`?ler=1`: o de hoje ou o último, sem nunca mandar a IA fazer), para tela que mostre muitas usinas de uma vez. Prova:
`test_o_nexus_ia_insights_de_cada_usina_no_painel`, `test_a_usina_escolhida_carrega_o_insights_de_hoje`,
`test_o_insights_e_um_codigo_so_no_prontuario_e_no_painel`, `test_a_frase_e_os_ofensores_da_usina_clicada_sao_os_do_prontuario`
e `test_o_so_ler_do_painel_nunca_manda_a_ia_fazer`.
O clique na usina também **monta o dossiê dela por trás** (é o que o `/ia/insights` faz antes da conta), para a pergunta à IA
achar as fontes prontas (29/11/2026, "já era para ele vir montado"; a regra em `nexus/comando/CLAUDE.md`, "O dossiê pronto
quando a pessoa pergunta").

**As Pendências de OS no lugar do Ranking das equipes (09/11/2026**, Levi: "Em Visão do responsável > Painel deve ter um
acompanhamento de pendências de OSs com OSs e motivos!"; `painel_responsavel.pendencias_os`): as listas INTEIRAS do bloco
Manutenção (`manutencao.por_usina`: `todas_atrasadas` e `todas_paradas`; a linha da Visão geral corta em 5), por usina, a
da pendência mais antiga primeiro. A atrasada (programada há mais de 10 dias e não feita, a régua do PCM) diz os dias e o
tipo; a pausada (tirada da programação por um motivo do PCM ou justificada no App) diz o motivo, há quantos dias e quem.
O número do quadro é o das OS (a OS com duas tarefas pendentes conta uma vez); a OS abre o card por cima (`.cr-os`); o
"ver todas" é a Visão geral com `manut.atrasadas`. Nenhuma régua nova. O relatório em PDF troca o tema também
(`painel_relatorio`: "Pendências de OS", com a tabela usina, OS, situação, motivo e dias). As frases de 28/10 abaixo que
falam do Ranking contam a história do quadro que saiu.
**O link do e-mail semanal da Segurança** abre aqui (03/11/2026, Levi: "tem que ser o nexus > campo app > painel (filtrado
no responsável)"): `/t/campo/responsaveis?r=<número da pessoa>&modo=painel`. O `r` vira o responsável pelo
`responsaveis_por_pessoa` da visão (o livro do e-mail fica na API compartilhada e não leva o nome); o número de quem não
é responsável não filtra nada. Prova: `test_o_link_do_email_da_seguranca_abre_o_painel_pelo_numero_da_pessoa`.

- **A tela inicial de um responsável:** é o padrão quando há um escolhido (pelo login do Fracttal, pelo cartão do
  responsável ou pelo filtro); sem escolha, quem não é responsável segue nos cartões e o responsável logado com "Todos"
  na Visão geral, como antes. O `modo=painel` com "Todos" mostra o painel de todas as usinas. O título é o nome do
  responsável, com as usinas, os clientes e as equipes embaixo.
- **Nenhum número novo, nenhuma régua nova:** cada quadro reorganiza o que a Visão já calcula por usina (`montar`) e o
  Ranking (`ranking_equipes.cartoes`, sobre as mesmas usinas). A meta é a régua da Visão gerencial (97/90), a ronda a
  da Central (7 dias), a cor da cobertura a das Rondas (80/50, o `cor_pct` do Painel delas) e a nota a do App (85/70).
- **O desenho (4ª rodada, 29/10/2026):** cinco quadros com a **mesma altura** ("Padronize o tamanho do card para todas
  as modalidades": `--pn-card` fixo, o número guarda o lugar de duas linhas e a lista encolhe e rola se faltar lugar) e
  as **PT num número à esquerda da faixa "Parada agora"** ("PTs pendentes pode ficar como um KPI que quando o
  supervisor clicasse ele veria quais são as PTs, não precisa ser algo aberto toda hora"; e "faça caber ao lado esquerdo
  de parado agora"; ao ver o 1º botão, "que botão escroto é esse? melhore o design": o ícone num quadrado com a cor
  da situação, o rótulo, o número e a seta). O botão `data-pn-pts` (no `.pn-topo`, com a faixa) abre a lista
  `#pn-pts-lista` na janela, e a PT dela abre a decisão ali mesmo. O espaço que as PT deixaram foi para a
  **Performance, com duas colunas de largura** ("Aproveita o espaço para dar um destaque nas usinas abaixo da
  performance"): 1ª linha, a Performance e os Chamados; 2ª, o Ranking, as Rondas e os Extintores. Os números ficaram
  diretos: "N chamados em aberto", "N equipes", "N extintores vencidos e M a vencer"; saíram a barra das Rondas e o
  aviso do Ranking ("os supervisores não são crianças!"). A **página do Painel é 20% menor** ("reduza a fonte de toda a página em 20%": o
  `zoom:.8` nos filhos de `.pn-pagina`, o cabeçalho, as abas, os filtros, a faixa e os quadros na mesma proporção;
  as janelas por cima ficam no tamanho de sempre). Até 820 px volta a `zoom:1` (25/12/2026): no celular a letra ficava miúda, e
  os números do alto vêm um por linha, na largura da tela.
- **Cada quadro com o total e a lista inteira:**
  - Usinas abaixo da performance: todas as usinas, da pior meta para a melhor, sem meta no fim; em colunas, a meta do
    mês (a barra e o número), o PR contra o previsto e a disponibilidade, com a cor que a Visão já dá na linha da usina
    (`linha_performance`, nenhuma régua nova); depois da disponibilidade, a **última sujidade e vegetação** (Levi,
    29/10/2026: "em performance mostre última sujidade e vegetação de todas as usinas. Pode aparecer depois de
    disponibilidade": a leitura que a Visão já tem, `responsaveis.limpeza`, a conta das Rondas em 90 dias, na régua
    delas, `visao.criticidade`: o 5 crítico, o 4 atenção; a data da leitura na dica). Os números do topo numa linha só, cada um com o rótulo ("tem um espaço
    grande, dá para fazer o texto caber melhor na parte de performance"): abaixo de 97%, abaixo de 90%, a meta do
    grupo, na meta e sem meta publicada.
  - Chamados abertos **por usina** (2ª rodada, Levi: "pode só botar o nome da UFV uma vez e dizer qual os ativos daquela
    UFV"): a usina do chamado mais antigo primeiro, o nome dela preso no alto enquanto os ativos rolam; cada ativo sem a
    marca ("Não precisa mostrar a marca do ativo": `responsaveis.nome_do_ativo`, medido nos 184 ativos dos chamados
    abertos: "Inversor 1.7", "Estrutura de Trackers", "Usina inteira") com o **status do chamado** ("Seria bom mostrar
    o status do chamado": o da tela de Garantias, no fato desde 28/10/2026, ver `nexus/dados/fato_chamado.py`; a troca
    feita na tela depois da última publicação vale por cima, lida de `os_creator · chamados_obs`) e os dias. Concluído
    não entra ("As concluídas não mostra"); os em verificação só na contagem.
  - PTs pendentes (no número à esquerda da faixa "Parada agora"; a lista na janela): todas; a parada de hoje primeiro, depois as paradas de
    outros dias, depois as que esperam há menos de 2 h. O número diz só "PTs esperando o De acordo" (2ª rodada: "pode
    enxugar o texto").
  - Ranking das Equipes - <mês> (2ª rodada: "sempre o mês vigente"; a conta passou ao mês, ver "O Ranking das
    equipes"): todas as equipes das usinas, **pela posição** do ranking de todas (3ª rodada: "O ranking também tem que
    ordenar por posição aqui o 4° lugar está acima do 2°, não faz sentido!": a nota da tela é arredondada, e no empate
    de 98 a 98 o nome punha a 4ª em cima; agora decide o desempate do ranking); as usinas sem equipe no fim.
  - Acompanhamento de rondas: todas as usinas de ronda cobrada (a E1 fica fora desde 11/12/2026,
    `painel_responsavel.ronda_cobrada`) na ordem que o Levi pediu (29/10/2026: "priorize a que nunca teve
    ronda, depois sem ronda a 7 dias ou mais, depois longa pendente depois as em dia"; é a `ordem_da_ronda`, conferida
    nos 8 responsáveis), a sem ronda com mais dias primeiro, as em dia no fim (a barra colorida saiu em
    29/10/2026: "Tire essa barra colorida de acompanhamento de rondas"). O número é o das usinas **sem ronda há 7 dias ou mais, somadas as que nunca tiveram**
    ronda pelo App (2ª rodada: "o número do KPI deve falar quantas usinas estão sem ronda a 7 dias ou mais"; decisão
    dele: "Somar as que nunca tiveram"); embaixo, no formato dos números da Performance ("gostei, faça algo
    parecido com a parte de rondas"), as que nunca tiveram ronda, as em dia e as longas pendentes, numa linha.
  - Extintores vencidos (o 6º, Levi no mesmo dia: "quero que mostre também as usinas com extintores vencidos daquele
    supervisor"): só as usinas com vencido, a com mais vencidos primeiro, o pior extintor e os a vencer na linha (a
    conta do HSEQ que a Visão já lê). A linha abre a janela da usina `painel=extintores` (vencidos, a vencer, sem
    conferência). Na janela (3ª rodada): a **última ronda de extintores** ao lado do nome da usina ("acrescentado
    última ronda de extintores da UFV ao lado do nome": a conferência mais recente dos extintores dela, a "última
    conferência" do HSEQ) e o **relatório da usina em PDF e em Excel, o mesmo do Segurança · HSEQ** ("que nem acontece
    na parte de segurança": os links levam a `/t/hseq/extintores/relatorio.pdf|.xlsx?usina=&cliente=`, com o nome e o
    cliente como a Segurança os escreve, guardados em `responsaveis.extintores` como `rel_usina`/`rel_cliente`; o setor
    Supervisão Campo abre as telas da Segurança, conferido nos Acessos em 28/10). Os botões ficam no alto da janela.
- **Nada fica de fora, 6 por vez** (Levi, ao ver a 1ª versão com 5 linhas e "e mais N": "poderia ter um scroll para o
  que não cabe no card, scroll alá Nexus (...) Tem que ter todas as usinas e equipes daquele supervisor, não podemos
  deixar nada de fora"; e, ao ver o quadro com a metade da tela: "Ficou mt grande! Limite de 6 em 6 com um scroll"): a
  lista mostra 6 linhas (`--pn-linha`, altura fixa) e rola por dentro, na barra de rolagem do Nexus; a faixa "Parada
  agora" também mostra todas no Painel (nas outras visões, as 6 mais antigas). Conferido na bancada com o banco real
  (28/10): nos 8 responsáveis, a Performance e as Rondas trazem exatamente as usinas do título (as Rondas, desde
  11/12/2026, menos as da E1, sem cobrança de ronda).
- **O outro nível:** o "ver todas" de cada quadro abre a Visão geral com o filtro dele (`perf.abaixo_meta`,
  `acomp.chamados`, `acomp.pts`, `acomp.rondas`, `acomp.ext`) ou o Ranking; cada linha abre a janela que a Visão já
  tem: o dia a dia da meta, a PT para decidir, o motivo da nota da equipe, a última ronda, os extintores da usina. O
  **chamado abre a tela dele de Garantias por cima** (2ª rodada: "Não deve direcionar, apenas sobrepor a tela como uma
  meio que janela dando um blur de fundo"): o `<dialog id="cr-chamado">` (o mesmo fundo desfocado das outras janelas)
  com a moldura `/os/_nexus/chamado/<nº>` (`ponte.chamado_os`), que traz a MESMA tela do OS Creator numa moldura dentro
  dela (assim ela se vê embutida, sem o cabeçalho e as abas do OS Creator); sem o login do Fracttal, a moldura diz como
  entrar e volta ao Painel. O **"← Acompanhamento" da tela do chamado abre o quadro no supervisor do Painel** (3ª
  rodada: "gostaria que já viesse com o supervisor filtrado"): no clique do chamado, o Painel guarda o Responsável UFV
  nos filtros que o quadro relê NESTA aba (`sessionStorage["acomp.filtros"].ufv`, o `acomp.js` do OS Creator, sem
  mexer na cópia); o Responsável UFV do quadro é o Responsável O&M da ficha da usina, o mesmo do Painel. Com "Todos",
  o filtro do supervisor sai. O setor Supervisão Campo tem telas do OS Creator (o portão por setor abre `/os/...` só a
  quem tem uma: conferido nos Acessos em 28/10).
- **OSs em verificação** (6ª rodada, 29/10/2026: "ao lado de PTS PENDENTES quero um 'OSs em verificação' irá contar as
  OSs em verificação que não tem etiqueta da performance, chamados, engenharia e não foi criada por ninguém do time do
  COS. Pense em como fazer isso sem pesar todo carregamento"): o número à direita das PT, a lista na janela.
  - **A regra** (`campo/verificacao.py`):
    - **A fila:** a da Aprovação de OS, relida em segundo plano e guardada (`regras_app._FILA_CACHE`).
    - **A usina:** a do cadastro, pelo nome do Fracttal, a MESMA ligação da Aprovação (`visao.usinas_do_fracttal`).
    - **A OS:** junta as tarefas dela. O título, a criação e o técnico são da OS; os ativos são os `id_item` distintos.
    - **A espera:** é a da tarefa terminada há mais tempo, como a Aprovação conta (a cor é a régua dela, 7 e 30 dias).
    - **Fica de fora só a de chamado** (a etiqueta CHAMADOS no `labels`). Levi, 29/12/2026: "tem que mostrar todas as OSs em
      aberto exceto chamados!". Até aí saíam também PERFORMANCE, ENGENHARIA e as criadas pelo COS: 436 das 939 da fila
      desse dia, e um responsável perguntou pelas OS mais antigas das usinas dele. Não recolocar esses filtros.
    - **Quem é do COS** (`criadores_cos`) segue no pré-filtro e no "Criado por (setor)" da Aprovação de OS.
  - **Sem pesar o Painel:**
    - O número chega por `fetch` depois da página: `/t/campo/responsaveis/verificacao?so=n`, em JSON.
    - A lista é o pedaço da mesma rota (`_resp_verificacao.html`), aberto pelo `data-cr-painel` de sempre.
    - Medido na bancada com a fila real (6.550 tarefas): o número em 0,5 s e a lista em 0,1 s.
    - Fila ainda não lida no servidor: "—", e a página pede de novo em 30 s.
  - **As colunas** (as do pedido): OS (abre o card do OS Creator), Criação, Título, Ativos, Técnico, Cliente, Usina,
    Sem conclusão, o Concluir e o PDF, este ao passar o mouse na linha.
  - **Concluir e PDF:** são os do OS Creator, com a sessão do Fracttal da pessoa.
    - O Concluir é `POST /os/api/os/<id>/concluir`, irreversível, com a confirmação antes. Desde 07/12/2026 ele recusa a OS
      com tarefa sem o início ou sem o fim do registro de execução (vale também para o Aprovar da Aprovação de OS; o recado
      vem do servidor, a regra no README do OS Creator, "A OS só fecha com o registro de execução"). O PDF é `POST /os/api/os/pdf`
      e depois o download; desde 21/12/2026 a OS com muitas fotos responde "andando" e a tela pergunta de novo a cada 3 s
      (`pedirPdf`, também na Aprovação de OS; README do OS Creator, "O PDF com todas as fotos").
    - Sem a sessão do Fracttal (401), a janela manda entrar no Fracttal pelo OS Creator.
    - **"Concluída" só com o ok do OS Creator** (revisão de 05/11/2026, achado na Aprovação por fatos, que usa a mesma
      rota): `r.ok && !r.redirected && r.j.ok === true`, com a frase da rota (`mensagem`), em âmbar quando o `aviso`
      (um booleano: fechou sem a data de fim) vem ligado. Antes, a sessão do Nexus vencida (12 h, ou o Sair noutra aba)
      fazia o portão responder 302 para /entrar, o fetch seguia, recebia 200 em HTML e a tela dizia "OS X concluída."
      sem nada ter ido ao Fracttal; e o aviso saía como "concluída. true". Redirecionado: "A sua sessão do Nexus acabou:
      recarregue a página e entre de novo." Resposta sem JSON sem redirecionar (09/11/2026, com o chat OS Creator: o PDF
      da OS 8159 dizia "sessão acabou" quando o servidor não respondeu a tempo): "O servidor não respondeu a tempo", que
      no Concluir manda conferir no Fracttal (pode ter gravado) e no PDF diz que nada foi gravado. A Aprovação de OS
      segue a mesma regra.
    - **Nexus fora do ar não é "o Fracttal recusou"** (08/12/2026, OS 9040: o push de outro chat reiniciou o Nexus no meio
      do lote e o proxy devolveu por 1 a 2 min uma página 502/504 que não é JSON; a tela parou o lote dizendo que o
      Fracttal recusou). A recusa de verdade chega como JSON com o texto do Fracttal em `erro` (`_erro_fracttal`, 502
      JSON) e é mostrada como vem; `RECUSA` ("O Fracttal recusou agora") só sobra para 429/5xx em JSON sem `erro`. Sem
      JSON com status 0, 502, 503, 504 ou 520 a 524, ou JSON 503 com `ocupado` (o teto de threads, `casca/teto_os.py`),
      `aprovar` devolve `'nexus_fora'`. Aprovação avulsa: só a frase no cartão, sem repetir. **No lote:** espera 60 s com a
      contagem em texto (`data-apq-espera-ms` na `.apq-quadro` muda o tempo, só a bancada usa), CONFERE a OS pela rota
      `conferir` (`saiu`: conta como aprovada e segue) e só se ela não saiu aprova de novo, UMA vez; `'nexus_fora'`
      outra vez para o lote ("O Nexus não respondeu de novo: confira a OS no Fracttal"). Nunca se aprova a mesma OS
      duas vezes sem a conferência no meio, porque aprovar não tem volta. Prova na bancada (fila
      real de 29/10): o Concluir depois do /sair deu o aviso da sessão, e a resposta simulada da rota (com e sem o
      aviso, o erro e sem o ok) deu a frase certa em cada caso. No ar (05/11/2026, 15:11 de Brasília, e4df64a): o POST
      sem sessão na produção volta 302 para /entrar e, seguido, 200 em HTML (o caso do defeito), e a página no ar traz o
      script novo. A OS de TESTE - PA não aparece nesta lista (não é usina da Visão), então o Concluir de verdade pela
      tela pediria uma OS de cliente: não foi feito; a mesma rota respondendo `ok: true` com o status 3 lido de volta foi
      provada no Fracttal pela Aprovação de OS (OS 18630, acima).
    - A OS concluída, ou mudada no card, sai da fila guardada pela conferência da Aprovação
      (`/t/campo/aprovacao/<id>/conferir`: só sai o que o Fracttal confirma).
  - **Exemplo:** na bancada, um responsável com 26 usinas tinha 212 esperando; ficaram de fora 69 por etiqueta e 95
    criadas pelo COS.
- **O relatório em PDF** (6ª rodada: "Botão de baixar relatório: ao extremo lado direto da mesma linha dos filtros (...)
  em PDF com basicamente o que tem focado no que falta para o supervisor (...) um resumo no início e depois
  aprofunda!"). O botão "Exportar relatório" fica na ponta direita dos filtros, só no Painel. A rota é
  `/t/campo/responsaveis/relatorio.pdf`, com os filtros da tela (`campo/painel_relatorio.py`, reportlab como o relatório
  dos extintores).
  - **O dado é o do Painel:** o `montar`, a faixa "Parada agora" e as OSs em verificação. Nada é recalculado.
  - **A ordem:**
    1. a faixa com o nome;
    2. o resumo com os 8 números;
    3. "O que cobrar primeiro", em frases, nesta ordem: o parado, o vencido, o que falta (abaixo de 90%, sem ronda,
       extintores, OSs, o chamado mais antigo, a equipe de menor nota);
    4. o detalhe de cada quadro, só o que falta: as usinas abaixo da meta, as paradas, as PT, as OSs em verificação,
       os chamados, as rondas que faltam (nunca, 7 dias ou mais, longa pendente), os extintores vencidos e o ranking.
  - **Os temas (7ª rodada, 30/10: "a pessoa possa marcar o tema que ela quer levar, as vezes não quer algo, tem que
    ter a opção de tirar"):** o Exportar abre uma janela com os 8 temas de `painel_relatorio.TEMAS`, todos marcados,
    "Marcar todos · Tirar todos" e o Baixar PDF (trava, com o aviso, sem nenhum marcado). Os marcados vão como `tema`
    repetido no endereço; o tema tirado sai do resumo, de "O que cobrar primeiro" e do detalhe, e o PDF diz no topo
    quais temas leva. Sem `tema` (ou só valores que não existem) o PDF sai inteiro, como o link antigo. As OSs em
    verificação só são montadas se o tema estiver marcado.
- **Prova da 6ª e da 7ª rodada:** `tests/test_campo_verificacao_painel.py` (a junção das tarefas, as etiquetas e o COS,
  a rota do número e da lista, o script do Concluir e do PDF, o PDF do relatório, o placar da equipe, o ativo limpo, as
  partes da nota com o peso e o que fazer, e os temas tirados do resumo e das frases).
- **Prova:** `tests/test_campo_painel_responsavel.py` (a ordem e a completude de cada quadro, o nome do ativo, o número
  das rondas, os extintores, o padrão de quem entra, o "Todos", o CSS das 6 linhas com a rolagem e da janela do
  chamado), `tests/test_dados_fato_chamado_status.py` (o status no fato) e `tests/test_oscreator_chamado_por_cima.py`
  (a moldura). Conferido na bancada com o banco real (28/10, 2ª rodada, com o status que a publicação nova grava): nos
  8 responsáveis e em "Todos", cada número igual às linhas do quadro (todos: 254 chamados em 63 usinas, 47 sem status;
  71 usinas sem ronda há 7 dias ou mais, 14 nunca; 36 usinas com extintor vencido).

### O bloco Manutenção, a Limpeza e a faixa "Parada agora" (18/10/2026)

Um supervisor montou um painel próprio (planilha, robô do Fracttal, WhatsApp) porque a Visão não mostrava a manutenção
das usinas dele. Levi, 18/10/2026: o objetivo é os responsáveis largarem os painéis próprios e usarem só o Nexus,
"pegando tudo do Fracttal ou Nexus, sem fontes externas!". Desenho e decisões:
`docs/superpowers/specs/2026-10-18-visao-responsavel-manutencao-design.md`.

- **De onde vem:** as tarefas das OS do Fracttal no banco (`nexus_os · fato_tarefa_os`, lidas pelo próprio Nexus de
  hora em hora: `nexus/campo/tarefas_os.py` e `nexus/dados/CLAUDE.md`), os motivos do Fora da programação do PCM
  (`motivos.vigentes`, decifrados na conta: a marca guarda a usina e a tarefa cifradas), as OS de chamado
  (`nexus_chamados`), a programação (`nexus_programacao`, a aba INTEIRA desde 25/12/2026, `programacao_semanas.py`: as
  semanas se misturam no banco, e lida do fim a Visão do cliente mostrava a próxima visita de 27 das 36 usinas; na memória
  ficam só as linhas da semana passada em diante), as OS de parada abertas (`falhas_performance · disponibilidade_os`) e a limpeza
  das Rondas (`visao.sujidade_vegetacao`, a última leitura em 90 dias, sem pedir releitura ao Fracttal). A única fonte
  externa é a programação (cópia do `banco_dados.json` do PCM), e o bloco diz isso.
- **O que conta (`nexus/campo/manutencao.py`, puro):** OS abertas = OS não finalizadas, em processo e em verificação;
  no detalhe, as que esperam a aprovação: TODA OS em verificação, com as tarefas feitas ou não (é a fila da Aprovação;
  a revisão de 18/10/2026 achou que só a tarefa ainda aberta contava, e a OS que o técnico terminou sumia). No detalhe,
  uma linha por situação (Levi, 18/10/2026: "separe por linha, o que está dependendo de aprovação e o que não foi
  iniciado"): esperando a aprovação, **não iniciada** (OS em processo sem nenhuma tarefa em progresso, pausada no App ou
  feita), **pausada pelo técnico** e em execução; as quatro somam as abertas. **Pausada pelo técnico (10/12/2026)**: a
  OS com tarefa viva pausada no Fracttal e NENHUMA em progresso (a tarefa pausada com marca do PCM segue nas Paradas). O
  caso: um supervisor, "to com essa OS pausada pelo operador, mas na visão do supervisor consta como em
  execução [...] assim como outras OS" (a 15919, parada desde 09/10 esperando peça, e a 18307, esperando equipe, caíam
  em "em execução" porque a pausada está no `_COMECOU`). **A pausa do App É a do Fracttal** (Levi, 10/12: "se está
  pausada pelo técnico, tem que pausar também no Fracttal"): o App, o Fracttal web e o OS Creator Web chamam o mesmo
  `wo_tasks_execution_pause`, com o motivo do catálogo e a nota. O Fracttal não tem OS "pausada" (só Em Processo, Em
  Verificação, Concluída e Cancelada): a pausa mora no cronômetro da TAREFA, com o motivo e a nota no trecho PAUSED. O
  porquê, o desde e quem pausou chegam pelo livro `pausas_app_campo · Pausadas` (`campo/pausas_app.py`), que o App
  publica de hora em hora, uma linha por tarefa PAUSED, com o motivo CIFRADO pelo contrato da v342 com a info
  `nexus-app-campo/motivo-pausa/v1` e o dado associado `campo/pausa/<id da tarefa>`. Desde a v416 do servidor o motivo
  vem do registro da pausa NO FRACTTAL (o que o cliente vê; antes, da auditoria do App, que só tinha as pausas feitas
  nele: 95 de 198 em 10/12); Origem `app` (o técnico no App), `auto` (a pausa automática do App, 6 h sem registro) ou
  `fracttal` (pausada ou repausada no Fracttal web ou no OS Creator Web), e o título do aviso diz quem ("Pausada pelo
  técnico", "automaticamente pelo App", "no Fracttal"). A pausa da OS é a mais antiga com motivo; sem o livro ou sem
  motivo, "pausada sem motivo registrado". Aparece na linha OS abertas e no
  bloco "Pausadas pelo técnico" da Visão, no prontuário (a barra, entre a em execução e a em verificação, no mesmo tom de
  cinza; e o grupo com o ponto âmbar), na Minha equipe (OS pausadas, a marca do PCM vence), no painel do responsável e no
  card da OS (o aviso acima do banner, `os_web/pausa_da_os.py`, com a hora em que o App conferiu). A tela do cliente
  (`os_do_cliente`, `visao_cliente`) segue dizendo "em execução" na OS, de propósito: o que o cliente lê fica para o
  Levi decidir (a tarefa pausada já aparece como "pausada" no card do cliente). Prova:
  `tests/test_campo_pausas_app_10_12.py`. A não iniciada é um link para o Quadro da semana com o
  cliente e a usina filtrados ("filtrando o cliente com o nome da usina pesquisada"): a busca vai pelo site do Fracttal
  do de-para ("Cliente - Usina - UF", o nome do arquivo do PCM; `sites_fracttal`, feito na conta da tela desde
  19/10/2026, e não no pedido), e sem ele, ou com o provisório
  "(sem Classificação 1) ...", pelo nome do cadastro. Medido em 18/10/2026: 72 dos 80 links acham tarefa na semana ou nas
  que não couberam. **Atrasada é a régua do PCM** (Levi: "Régua do PCM: +10 dias"; o
  `DIAS_ALERTA` do robô da Gestão PCM): tarefa aberta com a Data Programada há MAIS de 10 dias, contada por tarefa, como
  o PCM conta. Ficam fora de OS abertas e atrasadas, para nada contar duas vezes: o backoffice (decisão do Levi: o
  supervisor não age sobre elas), a tarefa com motivo do recorte do painel (motivo que tira ou justificativa do App:
  conta em Pausadas), a OS do `fato_chamado` (conta em Chamados), a Zeladoria (no detalhe, e a etiqueta "zeladoria vencida" no nome) e o Teste. Vencem até
  amanhã só informa. A marca casa com a tarefa pela OS, o código canônico (código vazio = todos os ativos da OS) e a
  `tarefa_chave`. **Semana** = a semana passada, FECHADA, pela conta do Fechamento do PCM (linhas do plano finalizadas
  ÷ linhas do plano): na semana corrente a rolagem da noite tira da agenda o que não foi feito (vai às pendentes, fora
  do fato) e o "até hoje" saía inflado; o dia de hoje até agora (as linhas cujo `hora_inicio` passou) só informa.
  Zeladoria: a próxima programada, a vencida e a última feita (tipo de tarefa Zeladoria no Fracttal).
- **As réguas** (`REGUAS`, bloco manut, e as decisões do Levi de 18/10): qualquer OS de parada aberta (usina inteira
  ou equipamento) é crítico e vai para a faixa; tarefa atrasada é atenção, e crítico quando a mais antiga passa do
  **limite de quem olha**; tarefa parada, semana passada abaixo de 85% e zeladoria vencida são atenção. A ordem do
  bloco: o nível; dentro dele, parada, mais tarefas atrasadas, mais paradas, a semana mais baixa.
- **O limite** (Levi: "o supervisor decide, começa com 30 dias mas pode alterar"; "no navegador dele"): o campo do
  bloco manda `?limite=`, e a rota grava o cookie `nexus_resp_limite` (1 ano, no caminho do prefixo); sem o parâmetro
  vale o cookie; sem os dois, 30. Número fora de 10 a 365 vai ao mais perto; texto vale 30 (`limite_do_pedido`). Como o
  nível depende de quem olha, ele sai NO PEDIDO (`com_manutencao`, cópias rasas: a cópia de 5 min é comum a todos).
- **A Limpeza** (Acompanhamento): "S2 V5" na cor do achado mais grave da régua das Rondas (nível 5 ou vala obstruída é
  crítico; nível 4, vala parcial ou sensor sujo é atenção); no detalhe, sujidade, vegetação, vala, sensores e o dia da
  ronda. A **faixa Parada agora**: as OS de parada abertas nas usinas DO FILTRO, a mais antiga primeiro. Desde 12/11/2026
  (a revisão de desenho), fora do Painel ela é UMA linha: o total, a mais antiga e o "ver as N", que abre a lista inteira
  ali mesmo (`<details class="cr-parada">`; antes, 6 em texto corrido num bloco vermelho e "e mais N"). No Painel segue
  com todas à vista até a vez dele na revisão.
- **Avisos:** sem o `nexus_os` no banco, "As OS do Fracttal ainda não chegaram ao banco" e o bloco não cobra por elas;
  a última leitura do Fracttal desta máquina que falhou ou se recusou a gravar (`tarefas_os.estado()`, lido no pedido)
  aparece no topo, com o motivo e de quando são as OS que valem. A foto das OS diz o dia quando não é de hoje
  (`foto_das_os`, pelo `gerado_em` da qualidade, gravado por qualquer máquina) e, passada de 2 h, avisa ("As OS da tela
  são da leitura de 17/10 às 09:10"): a tela dizia só a hora, e a foto de ontem passava por de hoje. Sem os motivos do
  PCM (nenhuma cópia boa) ou com marca que não abre com a chave desta máquina, a tela avisa: essas tarefas contam como
  atrasadas, não como paradas. **Provado em 18/10/2026:** a semana passada (W41) da Visão, pela cópia do banco, bate com
  o "Por cliente" do Fechamento do PCM, cliente a cliente (958 linhas do plano, 958 com usina; só a grafia do nome do
  cliente difere entre o arquivo do PCM e o cadastro).
- **O card da OS:** o item de OS do detalhe usa a chave `os_card` (`{"wid", "folio"}`) e abre o card do OS Creator
  (`oscreator/card_os_abrir.html`; sem o id, pelo número). **Nunca `numero`**: no template, `numero` vira o botão da PT.
- **Prova:** `tests/test_campo_manutencao.py` (as regras num dia fixo) e os testes do bloco em
  `tests/test_campo_responsaveis.py` (a tela, o limite e o cookie, o cookie com lixo, a faixa com o filtro, o aviso sem
  o fato, a leitura que falhou, o card da OS, o motivo que tira das atrasadas, os cartões com os três blocos, a
  programação lida do fim, como era até 25/12/2026). Na tela, com o dado real (18/10/2026, só GET): 8.737 tarefas, 334 OS abertas, 1.023 tarefas
  atrasadas, 19 paradas, a semana passada (W41) em 52%, 31 OS de parada abertas; 60 usinas em Focar, 35 em Acompanhar e
  36 em dia com o limite de 30; a 1920, 1536, 1440, 1366, 1024 e 375 px, escuro e claro, sem rolagem lateral.

### O Ranking das equipes saiu (09/11/2026)

Levi, pelo Scrum master: "Pode remover o ranking das equipes de 'Visão do Responsável'". Saíram a aba (`modo=ranking`, o
endereço guardado abre o Painel), o quadro do Painel, a janela da equipe (`/responsaveis/equipe`, o motivo da nota da
equipe), a régua (`campo/ranking_equipes.py`) e a leitura das notas do App na conta de 5 min da Visão
(`responsaveis.ranking_fonte`), com os testes deles. A régua de 18/10/2026 (60% qualidade + 40% cobertura, o período do
mês vigente) está no histórico do git e no desenho `docs/superpowers/specs/2026-10-18-visao-responsavel-ranking-equipes-design.md`.
A leitura da "Composição da nota" do App, que era da janela da equipe, foi para `campo/nota_app.py` (a Aprovação usa).
O **Ranking de pontos** (o placar do ciclo do App, tela própria) é outra coisa e continua.

### Os chamados de garantia no banco (`nexus_chamados · fato_chamado`, 12/10/2026)

- O quadro **Acompanhamento de chamados** (OS Creator, `/os/chamados/acompanhamento`; no Nexus, Chamados › Garantias)
  lê o Fracttal AO VIVO com a sessão de quem entrou: é nele que a analista de chamados escreve o ticket e finaliza. Quem
  só CONTA chamados lê o fato, publicado por `nexus/campo/chamados_acompanhamento.py` (o fato puro e as regras:
  `nexus/dados/fato_chamado.py`).
- O que entra: as OS de acompanhamento de chamado (a "OS 3" do chamado de garantia: tipo Administrativa, a marca
  "[CHAMADO] Acompanhamento — fabricante · componente" na nota; a mesma regra do quadro, `acomp_web.eh_os3`) em
  processo (`aberto`), em verificação (`verificacao`) e concluídas nos últimos 90 dias (`concluido`). Cancelada fora.
  Medido em 12/10/2026: 17 em processo e 1 em verificação.
- **Limite**: a API REST do Fracttal (a credencial do Nexus) NÃO traz a subtarefa do ticket (os endpoints de subtarefa
  dão 400 e o `completed_percentage` fica 0): "aguardando ticket" × "com o fabricante" só no quadro.
- Fora da carga de hora em hora de propósito (aquela não toca no Fracttal). Laço próprio no `campo.instalar`: 1ª volta 2
  min depois de subir, depois aos :50. Grava a máquina que chegar primeiro (regra 11: a última gravação do livro tem de
  ter mais de 50 min). `NEXUS_CHAMADOS_PUBLICAR=0` desliga numa máquina. Fracttal que devolve 0 com o livro cheio não
  apaga o livro. A leitura vai pela paginação conferida das tarefas das OS (`tarefas_os._paginas`: o total, a página repetida, a recusa), e a leitura pela metade não troca o livro (auditoria de 08/11/2026: uma página sem `data` no meio virava "fim da lista" e o livro ficava com menos chamados). Enquanto o servidor não atualiza, quem publica é o Nexus do PC.
- Sem pessoa e sem a nota (regra 8): o fabricante e o componente saem da marca (categorias).
- Prova: `tests/test_campo_chamados_acompanhamento.py`.

### A Visão geral, no lugar de Onde focar (18/10/2026)

Levi: "uma visão onde unifica todas as usinas", com os KPIs dos três blocos que, ao clicar, "já filtra as usinas em
atenção daquele bloco"; "centralize o cabeçalho e todas as colunas exceto Usina"; e, no mesmo dia, "A IDEIA É QUE A VISÃO
GERAL SEJA UMA MELHORIA DO ONDE FOCAR, ENTÃO PODE TIRAR O ONDE FOCAR", "AO CLICAR NO BLOCO EM VISÃO GERAL DESTAQUE AS
COLUNAS DAQUELE BLOCO E ORDENE DE ACORDO COM AQUELE BLOCO" e "deixe mais adaptável". Desenho:
`docs/superpowers/specs/2026-10-18-visao-responsavel-visao-geral-design.md`.
- **A barra de abas SAIU em 30/11/2026** (Levi: "tirar esse botão de visão do responsável, porque tem por responsável,
  painel e visão geral [...] acrescentar do lado desse exportar relatório, sempre do lado esquerdo [...] exportar
  relatório a gente deixa do direito"): nenhum `cn-seg` na Visão do responsável. A troca de visão são BOTÕES no grupo
  `div.pn-acoes` (na ponta direita da linha dos filtros; `.cn-filtros .pn-acoes{margin-left:auto}`, o `campo-filtros.js`
  só move os selects e a busca para o painel Filtros, o grupo fica na barra). Por modo, nesta ordem: **Painel** =
  "Visão em tabela" (a Visão geral, com o responsável e o cliente), "Minha equipe"/"Equipe", "Baixar dossiê", "Exportar
  relatório"; **Visão geral** = "Painel", "Minha equipe"/"Equipe"; **cartões** (Todos, só quem não é responsável) =
  "Painel" (o de todos, `responsavel=*`) e "Visão em tabela" (a Visão geral de todos). Com "Todos" no filtro e quem olha NÃO é responsável, o Painel e a Visão geral ganham "Por responsável" (`ph-users`, o primeiro do grupo, volta a `modo=cartoes`: nenhuma entrada se perde); o responsável logado nunca o vê. A "Minha equipe" (rota
  `responsaveis_equipe`) só existe com UM responsável escolhido: o rótulo é "Minha equipe" quando ele é o logado e
  "Equipe" para o de outro. A Minha equipe aberta sem responsável volta para cá com `aviso=minha_equipe` e o recado
  "Escolha um responsável para abrir a Minha equipe" (só enquanto não há responsável). Onde focar saiu: escolhido o
  responsável (ou o responsável logado), o padrão é o Painel; o endereço antigo `modo=foco` abre a Visão geral. A regra do
  modo (o logado nunca vê os cartões) não mudou. Prova: `tests/test_campo_painel_botoes_30_11.py`.
- **O desenho de 25/12/2026** (Levi: "divide certinho performance, manutenção, acompanhamento, que nem está no painel
  [...] Dividido bonitinho"; "tem um campo gigante ocupando a tela, dizendo qual supervisor que está filtrado ali. E tem
  outro dizendo quantos está parado [...] poderia ficar ali em paralelo com o título"; "esses KPIs [...] precisam ser tão
  grandes assim?"): o título é o nome do responsável (ou "Todos os responsáveis"), e as paradas ficam ao lado dele, numa
  linha que abre a lista por cima da página (o macro `paradas_agora`, o mesmo do Painel). Saíram a faixa do nome, os três
  cartões de KPI, a frase de instrução, o mapa e o checklist. A 1ª usina subiu de 816 para 394 px do topo (1631 px de
  largura, com um filtro). O que recorta a lista (o número clicado, a ordem, a equipe) são etiquetas com ×, na linha das
  do `campo-filtros.js`.
- **O limite das atrasadas** ("Focar tarefa atrasada há mais de N dias") mora no painel Filtros: o número com
  `data-fs-campo` e o padrão em `data-padrao` (o `campo-filtros.js` aceita número desde 25/12/2026).
- **O filtro de Cliente** lista só os clientes das usinas do responsável escolhido (Levi, 18/10/2026: "O filtro de
  cliente deve filtrar de acordo com o responsável"); o cliente que não é dele deixa de valer, e a tela não esvazia.
- **A lista em quatro blocos separados** (Usina, Performance, Manutenção e Acompanhamento), as cores e a ponta da tabela
  de todos (`--rs-*`): em cima, o nome da área, o "focar" e o "acompanhar"; embaixo dele, um número por coluna, o MESMO do
  resumo (`soma`), e as usinas do filtro da tela com as colunas na ordem do Levi: Meta, PR / prev. e Disp.; OS abertas,
  Atrasadas, Pausadas e Semana (a passada); Ronda, Limpeza (sem número do grupo), PT, Chamados e Extintores. As células são
  os `valores` de cada bloco; o valor da Performance abre o dia a dia; a etiqueta de cada bloco (parada, ativos) vai no
  nome; ao abrir, o detalhe (o macro `det_bloco`) segue embaixo da área dele. "Pausadas" (o nome do Levi) é a tarefa fora
  da programação; "parada" fica para a usina parada.
- **O clique:** o nome da área (a faixa inteira dele: "deve ser possível clicar no bloco (...) inteiro, e não só no
  título"; o link cobre a faixa pelo `::after`, sem sublinhar: "Tire esse underline dos blocos"; o sinal é o fundo dela) ORDENA a lista pela régua do bloco (`bloco=perf`: a pior meta;
  `manut`: `ordem_da_manutencao`; `acomp`: a pior ronda) e destaca as colunas dele (`lista_geral`, `bloco_geral`);
  clicar de novo volta à ordem geral (a do foco). O "focar", o "acompanhar" e cada número FILTRAM ("funcionará como filtro os KPIs do bloco"; `filtro=`; `FILTROS_GERAL` guarda a condição de
  cada um, a MESMA que conta o número no `soma`, nenhuma régua nova: o "Abaixo da meta: 80" mostra as 80 usinas) e se
  marcam com um fio verde, MAS a lista segue na ordem do foco (revisão de 18/10/2026: "PT esperando" ordenado pela ronda
  jogava a PT parada hoje para o fim, contra a regra da tela). Chave que não existe é ignorada; número zero não é link;
  o OS abertas filtra as usinas com OS em processo ou em verificação (`manut.os`); o × limpa. O filtro e o bloco seguem quando se troca o responsável, o cliente ou a busca; tirar o
  responsável pela etiqueta fica na Visão em tabela, e o cartão de um responsável abre sem filtro. A bolinha da linha é o nível do
  bloco destacado (sem bloco, o da usina); a zeladoria vencida (fora das colunas) vai como etiqueta no nome.
- **A largura:** quem decide é a largura da LISTA, e não a da janela (`container: visao-tabela`; o menu recolhido dá uns
  160 px a mais): acima de 900 px, os quatro blocos com todas as colunas (até 1100 px, a letra um ponto menor); até 900
  px, os números do grupo no alto, um bloco por área, e cada usina num cartão, com as etiquetas P, M e A na cor do nível de
  cada bloco e o alerta principal (a do bloco que ordena, com contorno).
- **O destaque do bloco** (Levi, 18/10/2026: "esse destaque em azul tá feio (...) Mude para um verde grid com uma
  transparência de 70% pegando cabeçalho e célula pegando a área do bloco toda!"; visto na tela, "o verde está muito
  forte, deixe 1/3 do que está" e "tem que ser uma cor só destacando a área inteira (...) discreto mas que mostre!"): uma
  área `--faixa-verde` (o verde Grid a 10% já misturado na superfície, opaco), que desde 25/12/2026 é o fundo do bloco que
  ORDENA a lista, do número do grupo à última usina (`data-bloco`). O número que filtra não pinta o bloco: se marca sozinho.
- **O centro das colunas:** tudo no centro, menos a Usina, à esquerda.
- **Prova (18/10/2026, o banco real só lido):** 131 usinas; o clique em Manutenção pôs as críticas da Manutenção em cima,
  com as colunas realçadas; a 1920, 1440, 1300 e 375 px, nos dois temas, sem rolagem de lado. Na mesma noite, o bloco
  inteiro: o clique no vazio do cartão ordena e cada um dos 12 números leva ao filtro dele (OS abertas: 2.697 OS em 127
  usinas, a lista com as 127); a faixa verde a 1440 e 1300 px nos dois temas, fora a 375 px.

### O mapa das usinas: SAIU da Visão em tabela em 25/12/2026

Levi: "E mapa, eu não entendi por que tem essa visão de mapa". O `?ver=mapa` guardado abre a lista. O DESENHO segue
(`nexus/campo/mapa_responsaveis.py`: o contorno do IBGE e a projeção de `performance/clima/mapa.py`, no servidor), porque a
Minha equipe, o mapa de equipe e o Início do cliente o usam. A regra dele vale para todos: **a coordenada nunca vira
texto** (o navegador recebe o x e o y do desenho), e a usina sem coordenada vai para uma lista, com o motivo.

### A aba da usina da Visão do responsável: SAIU em 16/11/2026 (a Central de 04/11, o prontuário de 12/11)

**O que vale hoje (16/11/2026).** Levi: "Tire a opção de prontuário da Visão do Responsável, no painel na parte de
performance vai ter a opção 'ver prontuário' e vai para a parte de UFV". A aba "Prontuário da usina" (`modo=usina`)
saiu: o endereço guardado (`?modo=usina&usina=<id>`) leva (302) ao prontuário do Comando > Usinas
(`/t/comando/usinas/<id>`; sem usina, à lista). Cada usina do quadro **Performance do Painel** ganhou o **"Ver
prontuário"** (`a.pn-pront`, ao lado da linha, que segue abrindo o dia a dia da meta), que abre a página da usina no
Comando > Usinas pelo endereço de hoje: o chat do Comando vai mover a tela para `/t/campo/usinas` e o antigo segue
valendo (308). No prontuário do Comando, a PT esperando o De acordo levava à aba ("Decidir na Usinas 360°"): agora
leva à página da PT (`pt_aprovar`). Saíram com a aba: a busca à direita das abas, a janela desta tela sobre o
prontuário (o `pu_na_aba` do `_prontuario.html` não é mais ligado por ninguém) e o CSS `.cu-topo`, `.cu-busca`,
`.cu-vazio`. **Ficam:** a conta da Central (`_central_da_usina` + `central_usina.py`), que o prontuário do Comando usa,
e as rotas `responsaveis/usina/<id>/<painel>` (as janelas do Painel e da Visão geral) e `.../relatorio.pdf`. Prova:
`test_campo_prontuario_sai_da_visao_16_11.py`; os testes da conta da Central rodam no prontuário do Comando
(`test_campo_central_usina_0411.py`).

**O que valeu de 12/11 a 16/11/2026.** Levi: "essa visão irá substituir a central da usina". A aba (`modo=usina`) se chama
"Prontuário da usina" e mostra a MESMA página do Comando > Usinas (`comando/_prontuario.html`; a forma, as fontes e as
regras estão em `nexus/comando/CLAUDE.md`, seção "O prontuário da usina"). O que é DAQUI e segue: a busca com todas as
usinas, à direita das abas; a conta da Central (`_central_da_usina` + `central_usina.py`: a linha da Visão no limite de
quem olha, os técnicos de hoje, as ocorrências, as pendências da Segurança, os chamados finalizados no mês, as PT
esperando o De acordo e o gráfico da geração), que alimenta o prontuário; o relatório do cliente em PDF; e a janela
desta tela (`cr-modal`), em que o dia a dia, os extintores e a decisão da PT abrem por cima do prontuário. A view monta
o prontuário com a Central já calculada (`prontuario_dados.contexto(uid, cu=central, ...)`); se a montagem cair, a aba
avisa e a busca segue. **Saíram com a Central** (as rodadas abaixo ficam como história do que cada pedido criou): os
quadros abertos e a marca de situação das pendências (2ª rodada), a faixa dos oito números em subgrade (3ª rodada, 1),
o quadro Chamados em linhas (3ª, 8: no prontuário é o cartão Chamados e garantias, que só mostra a lista que tem
chamado) e o número da PT abrindo a lista do Painel (3ª, 9: no prontuário cada PT esperando o De acordo fica no cartão
da Segurança e abre a decisão direto). O CSS `.cu-numeros`, `.cu-baixar` e `.cu-pe` saiu; o resto do `.cu-*` (o
cabeçalho, as pessoas, a grade, o quadro, o relatório) o prontuário usa.

Levi: "Como temos uma visão para os supervisores em Central do Responsável podemos ter como pesquisar a usina e ter uma
central de informações daquela usina, performance, disponibilidade, sujidade, pendências, chamados, PTs etc"; "inclua
junto da central dos responsáveis, como aba alternativa". Decisões dele (04/11/2026): a aba no Campo · App (`modo=usina`,
ao lado de Ranking das equipes); o **mês corrente** na performance, na disponibilidade e no histórico de chamados e de PT;
nas **pendências**, as rondas, as OS atrasadas e pausadas, as ocorrências abertas e a Segurança; a busca com **todas** as
usinas mobilizadas, para quem abre a Visão (sem o filtro de responsável, de cliente e da busca da lista, que somem na aba).
- **Nenhuma conta nova.** A usina é a MESMA linha da Visão (`montar` + `com_manutencao`, no limite das atrasadas de quem
  olha): a faixa de números (meta, PR × previsto, disponibilidade, limpeza, ronda, chamados, PT, OS atrasadas) e as linhas
  do detalhe (`det_linhas`, o miolo do `det_bloco` da Visão geral) com os mesmos botões: o dia a dia, os ativos, o card da
  ronda, o card da OS, a janela da PT, os extintores. O que a linha não traz vem da tela dona
  (`nexus/campo/central_usina.py`): os técnicos de hoje (PCM › Técnicos por usina, `atribuicoes.atuais`), as ocorrências
  abertas (`ocorrencias.estado` + `ordenar`, com o cofre), as pendências da Segurança (`hseq._pendencias`, a conta da Mesa,
  só as linhas da usina), os chamados finalizados no mês (`responsaveis.chamados_finalizados`, o fato do quadro
  Acompanhamento de chamados pelo dia do fim) e as PT esperando o De acordo na lista do Painel
  (`painel_responsavel.pts([u])`).
- **A busca** saiu com a Central da usina (o `_busca_usina.html` foi apagado em 23/12/2026, sem tela que o usasse). No endereço antigo, o `nome` acha a usina pela regra das Rondas (`CU.achar`: o
  nome igual sem acento nem caixa, ou o único que contém).
- **A fonte que não abre fica de fora com o aviso** ("Não consegui ler ..."); o resto da página vale. Os links para
  Ocorrências, Mesa da Segurança e Rondas só aparecem para quem abre essas telas (`setor_telas.liberadas_do_menu`).
- **Extintores (achado da Central, 04/11/2026):** a Visão contava o livro do App cru, e a Mesa, o HSEQ e o Comando, com as
  exclusões e as edições da Segurança. `responsaveis.extintores` agora passa pelo `decisoes.separar`: as duas telas dão o
  mesmo número.
- **Prova (04/11/2026, bancada só leitura com o banco real):** a Coração 1 e 2 com 102% da meta, PR 100,1% (previsto
  74,4%), disponibilidade 100,0%, S3 V3, ronda longa pendente, 7 OS atrasadas (a mais antiga há 72 dias), sem luvas desde
  03/11, a PT 15688 De acordo; a busca com 131 usinas, "coracao" leva à usina; a janela do PR e o card da OS abrem; a 375
  px uma coluna, sem rolagem de lado. Testes: `tests/test_campo_central_usina_0411.py`.
- **2ª rodada (04/11/2026):** "Deixar a lista de 'buscar usina' já no estilo nexus" (a lista aberta em grade que entrou
  aqui saiu na 3ª rodada: só o campo). "Melhore o visual dos cards, está simples demais e as linhas estão muito
  coladas": o cabeçalho com as pessoas em selos (as iniciais, o papel e o nome), o quadro com o ícone num selo verde, as
  linhas separadas por um fio com 13 px de respiro, o ponto da situação nas pendências (`det_linhas(..., marca=)`, a cor
  da régua da Visão) e a contagem nas linhas de chamados. Só `.cu-*`: a Visão geral não muda.
- **Os campos do relatório (12/11/2026, Levi, no prontuário):** "eu quero o relatório de forma profissional, que dê para
  editar os campos que eu quero que apareça". Cada bloco do PDF é um CAMPO (`relatorio_usina.CAMPOS`: o resumo em
  frases; os números do mês, o gráfico, a tabela do dia a dia e os eventos de disponibilidade; as rondas; as tarefas
  executadas, as OS em aberto e a zeladoria; os chamados do mês e os em aberto hoje). A janela do relatório mostra cada
  tema com os campos dele, todos marcados; o tema liga e desliga os dele, e sem campo nenhum o Baixar trava. O pedido
  leva `campo` repetido (`campos_do_pedido`): o campo desligado não se desenha e o tema sem campo ligado não abre
  seção; os números sozinhos ficam no alto, sem a seção da Performance; o resumo só fala dos temas que têm campo
  ligado (`temas_dos_campos`). **Sem `campo` no endereço sai o PDF de sempre**
  (todos os campos dos temas), e o campo de um tema que não foi pedido não esvazia o relatório. Continua valendo: PT,
  Segurança e nomes de técnicos não entram (o PDF é do cliente).
- **Paradas e religamentos, e os temas recolhidos (14/11/2026, Levi):** "Na parte de relatório, eu não vi a opção de
  religamentos [...] Tem que ter religamentos [...] tem que vir recolhido por setores [...] do jeito que tá vindo
  expandido, tá meio feio".
  - O tema novo `religamentos` ("Paradas e religamentos"), logo depois da Performance, tem dois campos:
    - `religamentos_lista`: a tabela das paradas do mês (início, tipo, tempo fora, proteções, OS e o que aconteceu);
    - `religamentos_protecoes`: as proteções que mais atuaram, com a contagem.
  - O dado é o `fato_normalizacao` do banco (a Ronda COS, `_religamentos_do_mes`), pelos mesmos leitores do prontuário
    (`PR.instante`, `PR.tipo_cos`, `PR.fora_txt`).
  - O desenho (14/11/2026, Levi: "achei meio feinho, mal formatado [...] um negócio explicando religamento, bonitinho
    mesmo"): uma frase que explica o religamento (remoto, a distância; ou no local, com a equipe de campo) e quatro
    números (paradas no mês e quantas com a geração parada; religamentos remotos; no local; a proteção que mais atuou).
  - A tabela tem tudo centralizado, menos o corpo do "O que aconteceu" (o cabeçalho dele também é centralizado). As
    colunas, nesta ordem ("Parada fica na frente"): a Parada, o Período, o Tempo indisponível (solar), as Proteções (o
    número, sem a fase: 27ABC conta como 27), a OS e "O que aconteceu".
  - **O tempo indisponível é o do período solar, das 6h às 18h** (`minutos_solares`; 14/11/2026, Levi: "tem que ser
    calculado em período solar [...] De 6 da manhã às 6 da tarde [...] tempo indisponível [...] entre parênteses
    solar").
    - Soma, dia a dia, o pedaço da parada dentro da janela. Exemplo: de 02/11 21:40 a 03/11 08:51 dá 2 h 51 min; a
      parada só de noite dá 0 min.
    - Fica em horas mesmo passando de um dia (`_h_min`): 3 dias inteiros são 36 h solares, não "1 d 12 h".
    - O rodapé das fontes explica a regra quando a tabela está no PDF.
  - O Período vem em duas pílulas de cantos redondos: a hora da parada no fundo vermelho-pastel e a da volta no
    verde-pastel ("no horário que saiu, fica um pastelzinho vermelho. No horário que voltou, um pastelzinho verde").
    A volta é o início mais o tempo fora. A frase do alto explica as cores (`_pilula`, `PILULA_PARADA`,
    `PILULA_VOLTA`). O sublinhado colorido da primeira versão não agradou.
  - **A Parada é o destaque, e "O que aconteceu" só completa** ("no usina desligada de dia tal a tal hora [...] já diz o
    período [...] Não precisa repetir quando voltou"). `relato_partes` separa o relato da Ronda COS, que é feito de
    frases-modelo fixas:
    - a 1ª frase dá o rótulo da Parada, com o equipamento ("Inversor 7.1 desligado"; várias cabines viram "Cabines 1,
      2 e 4", `_rotulo_curto`);
    - a Parada tem o fundo claro da cor dela: a usina inteira em crítico, uma parte em alerta, sem a geração parada em
      neutro;
    - na célula ficam só a causa, como voltou (em verde, sem a hora: "Voltou a funcionar após o reset do relé e o
      religamento no local") e o que sobra (o chamado com a concessionária, "sem impacto na geração");
    - a hora da volta e o "Normalizada em" saem.

    Medido nas 1.830 normalizações do banco em 14/11: todas deram rótulo; o que não é frase-modelo (texto escrito à
    mão, 1 caso cada) fica inteiro no fim. Sem relato, a linha diz que ele não veio.
  - O nome das proteções (`PROTECAO_NOME`) é o que o COS escreve no relato, por exemplo 27 subtensão, 59 sobretensão e
    47 sequência de fase.
  - **As "Proteções que mais atuaram" vêm logo depois dos números, antes da tabela** ("deve vir para cima [...] Depois
    dos KPIs vem esse gráfico"). **Uma linha por combinação de proteções**, com uma barra verde, até 6 linhas
    (`_contagem_combinacoes`). Levi: "para esse caso aí de ser 2 ao mesmo tempo, incluir uma linha [...] bota 27 e 59
    [...] subtensão e sobretensão [...] as paradas bota 3".
    - Cada parada entra numa linha só: a 27 sozinha, a 59 sozinha, a 27 e 59 juntas. Assim as linhas somam as paradas
      com a geração parada. Sem nota embaixo do gráfico ("esse textinho aí debaixo do gráfico [...] pode tirar").
    - O número do alto ("Proteção que mais atuou") continua contando todas as paradas em que a proteção atuou, sozinha
      ou junto com outra.
    - Na Capitão Poço em novembro: 27 sozinha em 7 paradas, 59 sozinha em 3, 27 e 59 em 3, sem proteção em 3; somam 16.
      O número do alto diz que a 27 atuou em 10.
  - **"Sem proteção atuada"** ("destaque também as sem proteção [...] Quando for desligamento") vem numa linha à parte,
    em âmbar (`sem_protecao`). Conta os desligamentos com a geração parada sem proteção registrada, como o inversor ou
    a cabine que caiu. A perda de comunicação e a manutenção programada ficam fora.
  - O resumo do mês não fala das paradas: o número do alto da seção já diz ("é a mesma coisa que se repete no KPI";
    14/11/2026). O rodapé das fontes traz só as fontes dos temas que entraram no PDF (`FONTES`): no PDF só de
    religamentos, só o COS ("Não sei porque você botou meta, PR, gerencial"). A linha era uma só para o relatório
    inteiro, e o Gerencial era a fonte real da Performance, não um dado inventado.
  - Na janela, cada tema é uma linha com a caixa de marcar e "N campos", recolhido (`<details>`); quem quiser abre e
    escolhe campo por campo. O tema continua ligando e desligando os campos dele (`[data-pu-rel-grupo]`).
- **O relatório da usina para o cliente (2ª rodada):** "é interessante que dê para baixar um relatório da usina também!
  Algo bem profissional para o cliente!". O "Baixar relatório" do cabeçalho abre a janela do mês e dos temas (a do
  Painel: "Tem que poder escolher que nem é no painel"); a rota `responsaveis_usina_relatorio`
  (`/responsaveis/usina/<id>/relatorio.pdf?mes=&tema=`) monta o PDF em `nexus/campo/relatorio_usina.py`. Decisões do
  Levi: o **mês escolhido, o anterior (fechado) de início**, o corrente sai parcial até ontem (os três últimos meses: as
  rondas, os chamados e as tarefas ficam 90 dias no banco); os temas Performance e disponibilidade, Rondas e limpeza,
  Manutenção e Chamados de garantia, todos marcados; **PT, Segurança e nomes de técnicos não entram** (são internos). O
  dado é o das telas donas: a meta, o PR e o dia a dia do Gerencial e a disponibilidade com os eventos (os leitores das
  janelas), as rondas do mês (`historico_usina`), as tarefas feitas pelo App (`fato_fechamento`, sem as devolvidas), as OS
  abertas (`fato_tarefa_os`, a regra do bloco Manutenção) e os chamados (`fato_chamado`). O PDF: a faixa navy com o logo
  e o mês, os quatro números com a cor da régua, o resumo em frases, o gráfico da geração do dia contra a meta e as
  tabelas; o evento de disponibilidade da usina que junta duas do Gerencial (Coração 1 e 2) diz a parte
  (`os_disponibilidade` leva a `usina` do Gerencial). Prova: o de outubro da Coração 1 e 2 (671,4 MWh, 72% da meta, PR
  101,9%, 99,1%, 4 eventos, 5 tarefas, 0 ronda no mês: a usina só tem a ronda de 03/11 nos 90 dias) em 0,9 s.
- **3ª rodada (05/11/2026), nove pedidos do Levi:**
  1. "Nesses KPIS quero campos separados por linhas invisíveis separando cabeçalho e valor / quero que centralize
     horizontal e verticalmente": cada número da faixa ocupa três linhas da grade (o nome, o valor, o complemento), as
     MESMAS em todos (`grid-template-rows:subgrid`), cada pedaço no meio da casa; o complemento longo quebra parelho
     (`text-wrap:balance`).
  2. e 3. O cabeçalho da Visão (todas as abas) sem a caixa "lido às" do canto: a hora da leitura foi para o "!" amarelo
     ao lado do título, que outra frente do mesmo dia pôs como padrão do Nexus (`_explica.html`, acima, na Visão do
     responsável).
  4. "Quando não tem nenhum usina não precisa amontoar um monte de card de usinas, deixa só a parte de pesquisar
     mesmo!": a lista aberta em grade da 2ª rodada saiu (e o `busca_aberta` do `_busca_usina.html` com ela); a lista
     abre no foco, por cima, como nas Rondas.
  5. "Quero o 'Buscar usinas' do lado direito paralelizando com os botões a visão dos responsáveis!": a busca fica na
     linha das abas, à direita (`.cu-topo`); abaixo de 700 px, embaixo das abas, na largura toda.
  6. "Quando clicar em baixar relatórios: escolher qual o mês!": a janela do relatório pergunta primeiro "Qual mês?",
     com os três meses em botões (o anterior marcado), e depois "Quais temas?".
  7. "Quero que o gráfico de geração também apareça na visão do responsável > central da usina": o gráfico da janela do
     PR (a mesma macro, `campo/_graficos.html` · `geracao`) no quadro da Performance, do mesmo leitor
     (`serie_diaria` + `responsaveis_graficos.geracao`); sem a série no banco, o quadro fica sem ele. Na meia largura os
     eixos crescem e o valor em cima de cada barra sai (encavalava; o valor do dia fica na dica da coluna). Achado no
     caminho: o eixo de passo 2,5 escrevia "2" e "8" nas marcas 2,5 e 7,5 (0 casa); agora o eixo com marca quebrada leva
     uma casa em todas (`_casas`), na janela do PR também.
  8. "SE NÃO TIVER VERIFICAÇÃO OU CONCLUSÃO NÃO PRECISA APARECER NA TELA": no quadro Chamados só aparece a linha que tem
     chamado (a dos abertos também, pela mesma regra); sem nenhum, uma frase só.
  9. "o KPI de PT já tem a informação, ao clicar no KPI aparece o mesmo card que aparece em visão do responsável >
     painel": o quadro da PT saiu (com ele, as "Pedidas no mês" e o `central_usina.pts_do_mes`); o número da PT abre na
     janela a lista do Painel, da mesma macro (`lista_pts`), só da usina.
  Prova (05/11/2026, bancada só leitura com o banco real): a Altair e a Nova Xavantina 2 a 1440 px e a 375 px (sem
  rolagem de lado; a exclamação no celular presa à tela), a PT de 29 d 22 h na janela do número, o relatório com
  outubro marcado.

### A Minha equipe (30/11/2026)

As **Retiradas na criação da semana** (19/12/2026): o bloco do Quadro do PCM (`pcm/_retiradas.html`), abaixo do kanban (a área `ret` da `.me-grade`), só com as OS das usinas do responsável (`ME.retiradas_dele`); o Voltar grava pela fila do Quadro e volta para cá. A regra está em `nexus/pcm/CLAUDE.md`, "As retiradas na criação".

**A visão Por cluster** (02/01/2027; a regra, a fila e a ordem do dia estão em `nexus/pcm/CLAUDE.md`, "O Quadro Por
cluster"): o seletor Semana | Por cluster ao lado de Filtros troca o kanban pela grade de dias e turnos de cada cluster,
só com as usinas do responsável. O que é desta página:
- os filtros (equipe, usina, busca) seguem no navegador: `minha-equipe.js` `aplicar()` passa a regra dele ao
  `QuadroCluster.pagina.filtrar`; com filtro aparecem todos os clusters que têm o que ele pede, sem filtro valem as
  críticas. O link do seletor leva o filtro de agora;
- marcar um técnico na coluna abre os clusters com OS da usina dele ou dele (`abrirDe`) e marca os cartões;
- as anotações, que no kanban ficam no topo do dia, ficam numa faixa acima dos clusters; "Não couberam" sai da faixa dela
  porque cada cluster traz as suas em "Fora da semana neste cluster" (o pedaço recebe `ver=cluster` para saber disso);
- **as semanas no topo** (`semanas_da_revisao`, nas duas visões): a que vale e o rascunho da próxima, que o supervisor
  revisa na sexta (antes, só com o `rodada=` escrito no endereço). As antigas ficam no Quadro; com uma só, não aparece;
- a janela da OS pede os itens em `/t/campo/responsaveis/equipe/os` (a conta do `pcm.telas.quadro_os` debaixo do portão
  da Visão do responsável, que é o que o supervisor tem).

Levi, 30/11/2026: "Kanban da programação semanal do quadro da semana do PCM [...] vai estar escrito ali qual é a equipe
[...] a pessoa pode filtrar por equipe. E embaixo desse Kanban aí pode ter OS pausadas, últimas rondas, backlog,
pendências da equipe. Na coluna lateral, uma coluna de localização da equipe"; "clicando ali no onde a equipe está agora
[...] vai marcar as OS desse lugar na programação semanal"; "Dinamismo e garanta que o back-end está bom". Desenho:
`docs/superpowers/specs/2026-11-30-minha-equipe-design.md` (seção 3); maquete aprovada: `docs/mockups/minha-equipe/`.

- **Onde:** `GET /t/campo/responsaveis/equipe?responsavel=<nome>[&equipe=<nome>...][&usina=<nome>][&q=][&semana=|&rodada=][&feito=&n=][&inteira=1]`
  (`torre_campo.responsaveis_equipe`; a montagem em `minha_equipe_tela.py`, a página em `campo/minha_equipe.html`, o JS
  em `static/minha-equipe.js`, o CSS `me-*` no fim do `campo.css`). Desde 11/12/2026 o padrão é a página LEVE e o "Não
  couberam", os blocos e o Fora vêm no pedaço `GET /t/campo/responsaveis/equipe/blocos` (`responsaveis_equipe_blocos`);
  `inteira=1` é a página com tudo, a do formulário sem JavaScript (seção "A página leve e o pedaço"). Debaixo de `/t/campo/responsaveis/`: herda o portão da
  Visão do responsável (quem não a abre leva 403; o cliente, o 403 do portão dele e um `abort(403)` de reserva). Sem
  `responsavel`, o do login (`_responsavel_do_login`, como o Painel); "Todos" (`*`), vazio ou nome que não é Responsável
  O&M de ninguém voltam ao Painel com `?aviso=minha_equipe` (a página nunca abre com o dado de outro). O título é "Minha
  equipe" para o próprio responsável logado e "Equipe" para quem olha a de outro. `Cache-Control: no-store` (a posição
  dos técnicos está na página).
- **Nenhuma regra de dado nova.** Cada bloco vem da tela dona, cada fonte no `try` dela (`_fonte`, a regra do
  `campo_resp._ler_fonte`): a que falha vira "Não consegui ler <fonte> agora (<erro>)" no bloco dela, nunca um 500.
  1. **Kanban:** o Quadro do PCM (`pcm.telas._ctx_quadro(..., recorte=...)`; com o recorte, o "Zeladoria" das semanas
     antigas troca pelo tipo do Fracttal pela cópia da Gestão PCM na memória, `ler_gestao_sem_esperar`, e não espera o
     download de 14,9 MB do GitHub: sem cópia, fica o tipo da planilha; revisão final de 30/11/2026) recortado pela USINA do cadastro
     (`minha_equipe.recortar_semana`: `visao._Base().lig.usina(texto, código)` e o técnico pelo mapa nome -> pessoa do
     fato da programação, `ligacao_campo.mapas_de` com as linhas que a Visão já leu, guardado enquanto a lista de pessoas
     for a mesma). Nunca pelo `responsavel` da linha (é o gestor de contrato desde 09/10/2026) nem pelo `cluster`
     (pode vir vazio). Desde 11/12/2026 o Quadro monta a semana INTEIRA dele (sem a equipe, a usina e a busca, com
     `todos` e `pend`) e a equipe, a usina e a busca valem por cima pela marca de cada cartão (`ME.passa`, seção "Os
     filtros no navegador" abaixo); com o recorte, o filtro do gestor que entrou não entra e as OS da FAMA ficam fora (o cartão dela não traz a usina do cadastro: apareceriam as de
     outros). O cartão é o do Quadro com a linha da equipe e do técnico (`mostrar_equipe`, `.q-c-eq`), 128 px de altura
     SÓ nesta página (`.me-pagina .q-cartao`; o Quadro do PCM segue com 112). O clique abre a janela do Quadro e o arrastar
     para outro dia abre o Reprogramar no dia (o `pcm-quadro.js`, o mesmo das duas telas; na semana só de consulta, a
     que já acabou, soltar avisa "Esta semana é só para consulta" e nada abre); o Gravar da fila leva `volta_equipe` e
     volta para cá com a frase do Quadro (`feito`/`n`), na MESMA semana (`semana`/`rodada`) e com a equipe e a busca
     (`pcm.telas._url_da_equipe`; revisão final de 30/11/2026: só com o responsável, voltava na semana padrão, a frase
     dizia outra semana e o `D.feito` limpava a fila errada). A confirmação da semana em curso leva a equipe e a busca
     adiante e o Voltar dela diz "Voltar à Minha equipe". A linha que o cadastro não liga sai; a contagem (a da
     semana inteira: não é de responsável nenhum) fica no "!" do título e vira o aviso do administrador no sino (item
     10), nunca texto solto na página (rodada 3, 01/12/2026).
  2. **As horas saíram** (rodada 3, 01/12/2026; Levi: "não faz sentido estar em hora, não. Não agrega em nada esse valor
     aí. Na verdade, só ocupa espaço visual"): a fileira Programadas / Abertas / Pausadas / Finalizadas (`me-kpis`) e a
     conta dela (`minha_equipe.horas`) não existem mais.
  3. **OS pausadas:** as "Pausada" do Quadro e as `manutencao.todas_paradas` da Visão, uma por OS
     (`minha_equipe.pausadas`); o tom é o do Painel (pausada = neutro). A equipe vale, a busca NÃO (revisão final de
     30/11/2026: a metade do Quadro seguia a busca e a da Visão não). Desde 11/12/2026 a lista leva todas as dele e a
     marca (`el_pausada`) diz as equipes: as das linhas do Quadro dela (`eq_quadro`) e, se a Visão também a tem, as da
     usina, para ela passar quando passava uma das duas metades.
     **O menu da linha** (rodada 4, 01/12/2026; Levi: "ao passar o mouse poderia aparecer os 3 pontos aqui, que ele clica
     e manda voltar para a programação [...] algo parecido com o que acontece na parte de PCM fora da programação"): o
     botão `.me-mais-b` (o ícone Phosphor `dots-three`, o mesmo desenho do `.fp-mais-b` do PCM) fica com `opacity:0` e
     aparece ao passar o mouse na linha, ao focar com o teclado (opacity, e não visibility: o Tab o alcança) e sempre na
     tela de toque; só para quem `pode_marcar()`. O menu abre na própria linha, logo abaixo e à direita (a lista rola por
     dentro e cortaria um menu solto), um por vez; Esc fecha e devolve o foco. Com motivo marcado (o do PCM ou a
     justificativa do App), o "Voltar para a programação" da tabela do Fora (item 8): a mesma rota, a mesma permissão e a
     mesma confirmação, com os itens da OS (`itens`: a marca da parada leva o `item` dela desde a rodada 4,
     `manutencao.marcas_paradas`; uma linha por OS, então com duas tarefas marcadas vão os dois). Pausada no Fracttal
     (sem motivo para tirar), o **Justificar** (14/12/2026; um supervisor não conseguia justificar a OS que o técnico
     pausou, porque ela não estava na semana do PCM e não tinha cartão nem janela): o motivo do cadastro e a observação,
     gravados pela OS (`codigo` vazio) em todas as tarefas abertas dela, tiradas da semana ou, fora dela, da Gestão PCM
     (`pcm.telas.tarefas_da_os` e `justificar_os`, rota `/responsaveis/equipe/pausada/justificar`, a permissão do Voltar),
     e a frase "Ou retome a OS pelo App ou pelo Fracttal"; sem o cadastro dos motivos, só a frase. Não escreve a nota da
     OS no Fracttal (a janela do Quadro escreve). A
     seta do Pedir continua. A cópia da Visão leva até 5 min para saber do "Voltar": a cada abertura a lista confere os
     itens com o livro de agora (`motivos.ids_vigentes`, pela cópia do livro que o próprio "Voltar" atualiza; nos testes,
     a leitura direta) e a parada cujo motivo saiu não volta (a OS também pausada no Fracttal fica, como "pausada no
     Fracttal").
  4. **As rondas vão em cada técnico** (rodada 3; Levi: "últimas rondas vai ficar ali junto dos técnicos"; "Conseguir
     direcionar quais técnicos estão piores em relação a rondas"): o bloco Últimas rondas saiu; a régua dele
     (`rondas_pela_falta` e as cores: nunca e sem ronda em vermelho, longa pendente em âmbar, em dia em verde) mora no
     indicador de cada técnico da coluna (item 7).
  5. **Backlog:** o Radar de Backlog do Acompanhamento PCM (`acompanhamento.dados.abertas` + `backlog`, mais de 25 dias)
     pela cópia da Gestão PCM que já está na memória (`fonte.ler_gestao_sem_esperar`: a página não espera o GitHub; sem
     cópia ainda, "Lendo a Gestão PCM"), ligado pela usina do Fracttal (`lig.usina_do_fracttal`). A conta sobre as ~14 MB
     de tarefas só se refaz quando a cópia muda ou o dia vira. A ligação pela usina do Fracttal também fica no `_fonte`
     do bloco (o de-para que estoura é o aviso do Backlog, não um 500). O "Não couberam na semana" saiu daqui em
     01/12/2026 para a faixa debaixo do kanban (item 9). O `title` do cabeçalho diz a regra; a OS daqui não se repete nas
     Tarefas atrasadas (item 6). **O filtro de tipo** (rodada 4, 01/12/2026; Levi: "Tem muita zeladoria em backlog
     administrativa [...] E ficar mostrando sem essas administrativas e zeladoria [...] se ele quiser ver, ele vai lá e
     filtra"): o campo pequeno "Tipo" logo abaixo do cabeçalho do bloco, a lista digitável do Nexus (`data-lista="me-tipos"`,
     nunca `<select>`) com "Sem administrativa e zeladoria" (o padrão ao abrir), "Todos os tipos" e um nome por tipo do
     bloco (`minha_equipe.tipos_do_backlog`: o `tipo` do Radar, o do Fracttal, sem acento e sem caixa, "ZELADORIA" é a
     "Zeladoria"). Cada OS leva `data-tipo` e, a administrativa e a zeladoria, `data-me-adm` (`adm_ou_zeladoria`: o tipo
     que começa com "administrativa" ou "zeladoria", sem acento e sem caixa; os nomes reais do Fracttal são
     "Administrativa" e "Zeladoria"). É no navegador (`minha-equipe.js`): ao abrir vale o padrão, a escolha na lista ou o
     Enter esconde e mostra ali mesmo e o número do cabeçalho acompanha; nenhuma à vista, a frase diz (com o padrão, "Só
     administrativa e zeladoria no Backlog..."). Sem JavaScript, mostra todas (o campo vem vazio, "Todos os tipos").
  6. **Tarefas atrasadas** (rodada 3, 01/12/2026, no lugar das Pendências; Levi: "tem coisa em verificação e tem outras
     coisas que só estão atrasadas. Seria interessante trocar por tarefas atrasadas [...] E essas em verificação aí, tem
     que sair"; "Pendências, você compara com o backlog e vê o que realmente é necessário"). Tarefa a tarefa, pela MESMA
     régua de "Atrasada" da Visão do gestor (`visao_gestor.situacao_da_tarefa`: programada antes de hoje e não
     finalizada nem pausada; a pausada fica nas OS pausadas; a cancelada sai, `_cancelada`), sobre as tarefas da Gestão
     PCM pela cópia SEM ESPERAR (`ler_gestao_sem_esperar`; sem cópia, "Lendo a Gestão PCM", nunca "nenhuma"; a Gestão
     que não abre é o aviso do bloco, como no Backlog). A conta de
     todas as usinas (`minha_equipe.atrasadas_da_gestao`) roda na mesma passada e com a mesma chave do Radar de Backlog
     (`_RADAR`: a cópia da Gestão e o dia); a página só recorta (`tarefas_atrasadas`): as usinas dele e SEM a tarefa
     cuja OS já está no Backlog (o Radar inteiro); a equipe, a usina e a busca (OS, as duas grafias da usina, tarefa,
     equipe: o `busca` de cada linha) valem pela marca, no navegador e no `hidden` do servidor (11/12/2026).
     A divisão: Tarefas atrasadas = o que venceu e precisa ir a campo agora; Backlog = a OS velha (o `title` de cada
     cabeçalho diz). A usina liga pelo de-para do Fracttal (`lig.usina_do_fracttal`, como a Visão do gestor e o Backlog).
     Cada linha: OS · usina (o card), a tarefa, "programada em dd/mm", "N d" à direita e o Pedir; a mais atrasada em
     cima. **O Em verificação saiu inteiro**: o pedaço `_minha_equipe_verif.html`, o `forma=lista` da rota
     `responsaveis_verificacao` (que segue só a do Painel, com a tabela dele), o `_so_a_usina` e o JS que a pedia.
  7. **Onde a equipe está agora:** `equipe_tela.posicoes_do_responsavel` (seção do Mapa de equipe; a linha da LGPD
     `abriu_mapa` vai antes, ao montar a página e a cada releitura), montada por `minha_equipe_tela.coluna` na página E no
     pedaço relido a cada 2 min (a mesma conta). Rodada 3 (01/12/2026):
     - **o técnico sem o Nexus Field aparece**: `posicoes_do_responsavel` devolve `sem_field` (os técnicos de campo das
       equipes dele fora do piloto, só nome e equipe; a pessoa de teste do piloto, nunca), e a coluna os mostra no estado
       "sem Nexus Field", sem posição, sem hora e sem percurso;
     - **as usinas de cada técnico** são as da atribuição do PCM no Nexus (Técnicos por usina, `pcm.atribuicoes`, papel
       `executa`, as que valem hoje; Levi: "a regra é o nexus"), a mesma fonte da Visão do responsável
       (`visao.equipes_das_usinas`), qualquer que seja o responsável da usina. Sem atribuição, as usinas DELE (do
       responsável) da equipe do técnico, e o `title` do indicador diz "sem atribuição no Nexus: as usinas da equipe X"; a
       atribuição que não abre vira a mesma volta, com o erro no `title`;
     - **o indicador** (`minha_equipe.rondas_do_tecnico`): "2 usinas sem ronda · 1 com a longa pendente" (nunca + sem
       ronda; longa pendente; com a unidade desde a rodada 4, era "2 sem ronda · 1 longa"),
       "rondas em dia", "sem dado de ronda" ou, só com usina da E1, "sem cobrança de ronda" (a usina sem cobrança de
       ronda fica fora, 11/12/2026), na cor da régua; é um `<details>` (abre com clique e teclado) com a lista
       das usinas dele e a última ronda, cada uma levando às Rondas da usina. O clique nele não marca as OS do técnico
       (`minha-equipe.js` ignora `.me-tec-rondas`);
     - **a ordem** (`minha_equipe.ordenar_tecnicos`): pelo estado de posição, na ordem dos grupos do Mapa de equipe
       (`equipe_tela.GRUPOS`: sem permissão, sem sinal, em deslocamento, na usina, parado fora de usina, sem posição) e o
       "sem Nexus Field" no fim; dentro do estado, quem tem mais usina sem ronda primeiro, depois mais longa pendente,
       depois o nome. Escolhida a ordem em vez de um botão "ordenar pelas rondas": a lista já aponta quem está pior.
  8. **Fora da programação** (01/12/2026; Levi: "eu também quero que apareça as OS que estão fora da programação"): as
     linhas do painel PCM › Fora da programação (motivo que tira da programação e as justificativas do App, menos as
     finalizadas no Fracttal) das usinas dele; a equipe e a usina escolhidas valem pela marca de cada linha (a busca não). NÃO está no Quadro da semana (lá é o
     "Não couberam na semana", a faixa debaixo do kanban, item 9). A conta é a do painel, `pcm.telas.linhas_fora` (saiu do `_ctx_fora`,
     que não pode ser chamado daqui: consome o aviso da sessão); a Gestão PCM nunca é esperada
     (`_gestao_tarefas(cfg, esperar=False)`, a cópia na memória): sem ela, a finalizada não tem como sair e o bloco diz
     "Sem a Gestão PCM agora: pode haver tarefa já finalizada na lista." A usina da linha (o texto da marca ou da Gestão
     PCM) liga pelo mesmo `lig.usina` do recorte da semana; a que não liga sai e o bloco diz quantas
     (`minha_equipe.fora_da_programacao`). O livro dos motivos que não abriu (sem nenhuma leitura boa) é o aviso do bloco,
     nunca "Nenhuma tarefa". Cada linha: OS · usina (o card), a tarefa, o motivo ("do App" e quem justificou), os dias e o
     Pedir; a mais antiga em cima; o link "Abrir o Fora da programação". **A conta roda POR TRÁS** (`_FORA`,
     `_contar_fora` numa thread, uma por vez): o `linhas_fora` decifra o livro e refaz o histórico de cada linha, e no ar,
     logo depois de subir em 01/12/2026, a página ia de 0,6 s a 23 s entre uma abertura e outra com essa conta e a
     releitura do livro (cópia de 1 min) dentro do pedido. Desde então o pedido lê o livro pela cópia da memória
     (`M.copia`, a do aviso do topo, que renova por trás) e serve a última conta pronta; sem nenhuma ainda, o bloco diz
     "Lendo o Fora da programação"; a conta que falha sem nenhuma boa antes é o aviso do bloco. A conta se refaz quando o
     livro muda (quantas decisões e a última), o cadastro dos motivos muda, a cópia da Gestão PCM muda ou o dia vira. Nos
     testes (`TESTING`) a conta é na hora.
     **Em TABELA desde a rodada 3** (Levi, 01/12/2026: "pode ser uma tabela abaixo, explicando a OS, qual é o nome da
     tarefa e o motivo dela ter ficado fora"): saiu da grade dos blocos e é a `section.me-fora`, DEPOIS da grade (a
     largura toda da página, abaixo dos blocos e da coluna). Colunas: OS (o card), Usina, Tarefa, Motivo ("do App ·
     quem" quando veio do App), Desde (dd/mm, do `desde_txt` do painel, e "N d") e a ação. `table-layout:fixed` com as
     larguras por coluna e o texto que quebra (`overflow-wrap:anywhere`): nada rola de lado; abaixo de 760 px cada linha
     vira um bloco. **"Voltar para a programação"** (Levi: "tem um jeito do supervisor fazer voltar para a programação,
     tá certo? Tanto como o PCM faz, ele tem que ter esse poder"): é o "Tirar motivo" do PCM. O "tirar" saiu do
     `fora_marcar` para `pcm.telas.tirar_motivo(cfg, item)` (lê a marca que vale do banco, `M.marcar(cfg, alvo, None,
     "", _usuario(), origem="painel")`, publica pelo `_publicar_arquivo` e devolve o aviso), chamado pelas DUAS rotas;
     a origem é "painel" porque o livro não conhece outra (`motivos.ORIGENS`). A rota daqui é
     `POST /t/campo/responsaveis/equipe/fora/voltar` (`responsaveis_equipe_fora_voltar` -> `minha_equipe_tela.voltar`),
     debaixo do portão da Visão do responsável (o supervisor que não abre o painel do PCM também tira), com o MESMO
     `pode_marcar()` (administrador, setor PCM, Responsáveis UFV) e o MESMO `_de_outro_site()` (os dois do
     `pcm.telas`): quem não pode leva 403, e o botão só aparece para quem pode. A rota aceita um `item` ou vários (a linha
     da OS pausada manda os da OS, item 3), até 20, e a frase não se repete. O formulário leva o `item`, o
     responsável e a semana e os filtros (`v_semana`, `v_rodada`, `v_equipe`, `v_usina`, `v_q`); a volta é sempre a
     Minha equipe (caminho fixo, só a query, cada valor até 80 caracteres) com a frase de sempre ("Motivo tirado da OS
     N." ou o erro) na sessão (`minha_equipe_fora_aviso`, só desta página). Antes de enviar, a confirmação "A tarefa
     volta para a programação na próxima geração." (o `onsubmit`, como o painel do PCM). O motivo do App também se
     tira. A cópia `_FORA` reflete na abertura seguinte: o item tirado sai da cópia na hora (no servidor a conta roda
     por trás, e a abertura logo depois do Voltar serviria a conta de antes, com a tarefa ainda lá) e a decisão nova muda
     a chave (quantas decisões e a última), então a conta inteira se refaz por trás.
     Os blocos (rodada 3) são três lado a lado: OS pausadas, Tarefas atrasadas e Backlog (a grade de 3 colunas do
     `campo.css`; 2 abaixo de 1180 px).
  9. **Não couberam na semana, À VISTA em cartões cinza** (01/12/2026; Levi: "eu queria aquele não couberam na semana,
     que fica lá no quadro da semana do PCM [...] pode ser uma barra com cada cardzinho OS dessa, cinza [...] e aí se o
     supervisor quiser, ele consegue incluir na semana"). Até então era um `<details class="me-pend">` FECHADO no fim do
     Backlog, que ele não achou. Agora é a faixa `section.me-nc` logo abaixo do kanban, na largura dele (a área `nc` da
     grade); sem nenhuma dele, a página não a desenha. O dado não mudou: as pendentes do Quadro das usinas dele; desde
     11/12/2026 vão TODAS (`pend=1` no Quadro) e a equipe, a usina e a busca (a das pendentes: OS, usina, tarefa,
     equipe, sem o código do ativo) valem pela marca (`ME.pendentes_filtradas`); nenhuma passando, a faixa fica
     escondida. O título diz "N tarefas de M usinas · H h" do que passa; acima do `TETO_PENDENTES` (do que passa, como
     antes), o link "veja no Quadro da semana". Os cartões numa linha só que rola de lado (`.me-nc-rolo`, grid em coluna com `overflow-x:auto`).
     O cartão é o `.q-cartao` do kanban (mesma largura, pela `--nc-cols` = número de dias do kanban, e mesmas letras),
     cinza: fundo da superfície e borda tracejada; nele, "OS N · usina", a tarefa em até 2 linhas, o tipo e as horas e o
     motivo (se houver). O corpo (`data-abrir`) abre a janela do Quadro. **Incluir na semana**, dois jeitos, os dois só
     põem na FILA (nada grava sem o Gravar da barra): (a) ARRASTAR o cartão (`draggable` + `data-pend`) para um dia do
     kanban: o `pcm-quadro.js` aceita no mesmo drop do kanban (`arrastando.pend`) e chama `inserirPend` = `inserir(os,
     tarefa, dia, "", código)`, com o turno do motor (o `inserir` aceita sem turno; o controle chama o vazio de "turno do
     motor"), o mesmo aviso do Inserir e o dia escrito no controle do cartão; dia que não é útil e a semana de consulta
     avisam (`diaDoArrasto`); (b) o botão "Incluir na semana" (`data-me-incluir`, `minha-equipe.js`) mostra no cartão o dia,
     o turno e o Inserir do `q-tpl-pend` (o `pcm-quadro.js` os põe em `.me-nc-ctr`, escondido) e leva o foco ao dia. Na
     fila, o `marcar()` do Quadro põe `q-na-fila` pelo `data-os`: o cartão fica verde, com a borda cheia e a etiqueta "na
     fila". Sem `destino` (a semana que já acabou), o cartão não arrasta nem tem o botão. O `.me-marcando` (a marca do
     técnico) não esmaece a faixa: ela não é a programação. O Quadro do PCM não muda: lá a linha da pendente não tem
     `draggable`, e o Inserir dela passou a chamar o mesmo `inserirPend` (o mesmo aviso). Prova no Edge `--headless=new`
     (01/12/2026, o HTML do cliente de teste com 13 cartões cinza e o CSS e o JS locais, px da tela com o `zoom:.8`): a
     1280, 1440 e 1920 px os 13 cartões numa linha só (um só `top`), a faixa rola (825/3411, 1025/4277, 1625/6877 px) e a
     página não estoura; o cartão cinza 204,0 x 102,4 contra 203,7 x 102,4 do kanban (257,3 / 257,1; 417,3 / 417,1), as
     mesmas letras (9,6 e 10 px); o drop na terça deixou a fila com 1 item (19600, ter, turno do motor), o aviso "OS
     19600 → ter · 1 na fila", a barra com o Gravar e o cartão verde com "na fila", sem abrir a janela; o Incluir abriu
     os controles (foco no Dia, o vizinho não cresceu) e o Inserir pôs o 2º (qui, manhã); o cartão do kanban arrastado
     seguiu abrindo o Reprogramar com o dia; o clique no corpo abriu a janela da OS. Testes:
     `tests/test_campo_minha_equipe_nao_couberam_01_12.py`.
  10. **O aviso do administrador** (rodada 3, 01/12/2026; Levi, sobre "N tarefas da semana sem usina do cadastro… Base →
     Ligações": "Isso aí tem que chegar de notificação para mim. Não tem que estar na parte de equipe"). O encaixe é o
     sino das Notificações do topo (`base.html`, o mesmo das demandas e do Fora ao setor): `casca._sino_admin`, só com
     `session["admin"]` (nem o cliente, nem o Modo cliente), uma linha "N tarefas da semana sem usina do cadastro" que
     leva a `/t/base/ligacoes`. Nenhuma conta nova: o número é o `sem_usina` que o recorte da semana já conta (o mesmo
     para todo responsável), guardado pela Minha equipe em `_SEM_USINA` a cada abertura da semana que vale (sem
     `semana`/`rodada` no endereço) e lido por `minha_equipe_tela.sem_usina_da_semana()`; vale no dia em que foi contado
     e sai sozinho quando zera. Ressalva: o número é o da última abertura da Minha equipe no dia (ninguém abriu, nenhum
     aviso). No "!" da página a mesma linha aparece, com o link.
- **O "!" ao lado do título** (rodada 3; Levi: "poderia estar facilmente como uma exclamação ao lado da palavra
  equipes, que nem a gente já adota esse sistema de disclaimer"): a linha `cn-sub` (responsável · equipes · semana ·
  origem) saiu e virou o "!" amarelo do Nexus (`_explica.html`, um `<details>` com `aria-label` "Sobre esta página", que
  abre com o teclado), com o responsável e as equipes, a semana com os dias e a origem, a frase "só as usinas em que ele
  é o Responsável O&M" e, havendo, a linha das tarefas sem usina do cadastro com o link para Base → Ligações.
- **O filtro de usina** (01/12/2026; Levi: "eu quero um filtro para a usina, com a lista no estilo grid"): o campo
  "Usina" logo depois da Equipe, o mesmo componente (`data-lista="me-usinas"`, "Todas as usinas" e as usinas dele pelo
  nome; nunca `<select>`), parâmetro `usina=`. Casa pelo nome do cadastro, sem acento e sem caixa, só com as usinas dele
  (`minha_equipe.usina_pedida`); "Todas as usinas" ou vazio tiram. O nome que não é dele sai do filtro e o campo diz "A
  usina X não é deste responsável: a página mostra todas." A usina vale em TUDO: o kanban (com as anotações), as
  pausadas, o "Não couberam", os blocos (Tarefas atrasadas, Backlog) e a tabela do Fora da programação, pela marca de
  cada elemento (desde 11/12/2026 o `recorte` da semana NÃO recorta mais para ela: a página leva todas as usinas dele e
  esconde as outras); a coluna dos técnicos não filtra (como sempre: são os técnicos das equipes dele). Os dias do
  kanban são os da semana dele mesmo com a usina escolhida: o dia sem tarefa dela diz "Nenhuma tarefa com esses
  filtros." (até 11/12/2026 o dia sumia). A lista de equipes NÃO encolhe: sai das linhas de todas as usinas dele.
  Usina e equipe somam. O "Abrir no Quadro da semana" segue sem a usina (o Quadro não filtra por usina); o "mostrar
  todas" (`url_todos`) a leva; a volta do Gravar da fila não a leva (só a equipe e a busca, como antes). O JS
  (`filtroDigitavel`) é o mesmo para as duas listas: escolher aplica, Enter vale pela lista, nenhuma = "Nenhuma usina
  dele com esse nome."
- **A equipe escolhida vale nos blocos também** (o desenho: "a página volta com a equipe, as horas e as contas refeitas"):
  as usinas dela no cadastro e as que ela tem na semana do PCM (a equipe da linha pode não ser a da ficha da usina;
  `ME.equipes_por_usina`, a marca de cada linha dos blocos). A busca vale no kanban, nas "Não couberam na semana" (as
  pendentes do próprio Quadro) e nas Tarefas atrasadas (rodada 3: "com os filtros de equipe, usina e busca"); as
  pausadas, o Radar de Backlog, o Fora e as anotações não a seguem.
- **O filtro de equipe** é a lista digitável do Nexus (`lista-sugestoes.js`, `data-lista="me-equipes"`, a lista
  `["Todas as equipes", ...]` de `minha_equipe.equipes`: o `cluster` do Quadro e a `equipe` do cadastro). Escolher aplica
  na hora, no navegador (desde 11/12/2026; "Todas as equipes" tira); o texto digitado com Enter vale pela lista (a igual
  sem acento e sem caixa, ou a 1ª que começa com ele; nenhuma: "Nenhuma equipe com esse nome"). No servidor (o endereço,
  o recarregar, o formulário sem JavaScript) e no Aplicar, "Todas as equipes" tira o
  filtro, `equipe=` repetido e "A|B" (o `Q.SEP`, que a volta do Gravar leva) valem as duas, e a grafia da lista vale
  ("sp norte 02" acha "SP Norte 02"). A equipe que não é das usinas dele (o texto digitado e não confirmado, que o Enter
  na busca mandava junto e deixava o quadro vazio com "0,0 h") sai do filtro e o campo diz "A equipe X não é das usinas
  deste responsável" (`_so_as_dele`; a semana se refaz sem ela; sem a semana do PCM, não se confere). O campo junta as
  escolhidas com "|", nunca ", " (revisão final de 30/11/2026). "Abrir no Quadro da semana" leva a semana e as
  equipes dele (ou as escolhidas) em `equipe=` repetido.
- **Só o texto necessário e a coluna na linha dos cartões** (01/12/2026; Levi: "o alinhamento de onde a equipe está. Não
  está na mesma linha dos cards da programação semanal. Eu também estou achando muito texto pequeno solto [...] Se a
  gente já tiver informação, não precisa ficar repetindo"). Acima da semana: a linha "N tarefas · clique na tarefa..."
  saiu (o número está em "Programadas"); só volta, curta, quando a busca ou a usina estreitam a semana ("2 de 4 tarefas
  na Altair", `recorte_n`), e o "clique e arraste" é o `title` da semana; o aviso da linha sem usina do cadastro ficou
  mais curto. Na coluna: a frase de baixo do título virou o `title` do cabeçalho, a contagem por situação saiu (a lista
  diz), a hora foi ao canto do cabeçalho (desde a rodada 3 só "HH:MM", com "Atualizado às" no `title`; o pedaço relido traz `data-me-onde-hora` e o JS copia), o Mapa
  de equipe e a LGPD viraram ícones (o aviso "Último ponto do Nexus Field; cada abertura fica registrada (LGPD)" fica no
  `aria-label`/`title` do ícone: não some). Os avisos de falha ficam. A grade: `grid-template-areas` "topo ." / "kanban
  lado" / "nc lado" / "blocos lado" (o "nc" é a faixa do Não couberam, item 9; vazia, não ocupa nada); os avisos da semana na faixa `me-topo` (só da esquerda; a grade não tem espaço entre linhas,
  então vazia ela não ocupa nada) e a coluna irmã da semana, começando na linha dela (o topo da coluna no topo do
  kanban). Os cabeçalhos dos dias têm a mesma altura em todos os dias pela grade dos dias (rodada 4: `subgrid`, a 1ª
  linha do `.q-quadro` é a dos cabeçalhos, do tamanho do mais alto, e a 2ª a dos cartões; as colunas dos dias ficam com a
  mesma altura). Até a rodada 3 era uma altura cravada (`--me-cab-h`, 104 px, e 136 com a linha "criadas após o plano",
  a classe `me-cab-novas`), que saiu: "N tarefas criadas após o plano" quebra em duas linhas na coluna estreita (a 1280
  e a 1440 px) e não cabia. **O cabeçalho da coluna da equipe não segue essa altura** (rodada 3, Levi: "ele estendeu ali
  o cabeçalho e ficou enorme. Não tá legal. Deixa a linha fina que separa a primeira equipe do título, deixa mais
  perto"): é uma linha só (o título, a hora pequena e os dois ícones), a linha fina logo abaixo e o 1º técnico logo
  depois (o corpo com 4 px de respiro em cima). Medidas: "Prova da rodada 3" e "Rodada 4" abaixo.
- **Prova da rodada 3** (01/12/2026, Edge `--headless=new` com perfil próprio, sem janela; o HTML do cliente de teste
  com o CSS e o JS locais; px da tela com o `zoom:.8` da página; a 1280, 1440 e 1920 px, os mesmos números): o cabeçalho
  da coluna tinha 83,2 px (104 de CSS, o `--me-cab-h`) e passou a 31,4, numa linha só (o título de 201,5 a 217,5 e a hora
  e os ícones de 202,6 a 216,4, o título sem corte); o topo da coluna = o topo do kanban = o topo da 1ª coluna do dia
  (230,5 a 1280; 193,3 a 1440 e 1920); o 1º técnico foi de 285,5 (a linha do 1º cartão) para 228,9, 3,2 px abaixo da
  linha fina (225,7); os três blocos no mesmo `top`; a tabela do Fora sem rolagem lateral (`scrollWidth` = `clientWidth`
  na tabela, 1165/1365/1965, na seção e na página, 1244/1404/1884), a linha de 42,2 / 35 / 35 px com a ação numa linha
  e a de tarefa longa de 56,7 / 56,7 / 41,7 px (quebra, não rola). Com a coluna da ação a 17% o botão quebrava em duas
  linhas e a linha ia a 75 px: foi para 24%.
- **Rodada 4 (01/12/2026): o mesmo espaço entre tudo, os dias e a coluna fixos na rolagem, os números com a unidade.**
  - **Um espaço só** (Levi: "a mesma margem que está lateral, entre um Kanban e outro ali da semana, a gente bota essa
    margem embaixo também [...] Tanto vertical quanto horizontal"): o `--me-vao` (10 px, o `gap` das colunas dos dias,
    que o `.me-pagina .q-quadro` passa a ler dele) entre o kanban e o Não couberam, entre ele e os blocos, entre os
    blocos, entre os blocos e a tabela do Fora e entre o kanban e a coluna da equipe; o `padding-bottom` de 6 px do rolo
    saiu (somava ao vão). Eram 18 (6 + 12), 16, 14, 16 e 16 px.
  - **Os dias e a coluna fixos** (Levi: "quando a pessoa for scrollando, eu quero que onde a equipe está agora fique
    fixo"; "eu queria que ficasse fixo o cabeçalho ali da semana [...] ele pelo menos vê quantas tarefas são"): o
    `.q-col-cab` é `sticky` logo abaixo da barra do Nexus enquanto a coluna dele passa (fundo da superfície, acima dos
    cartões); a coluna da equipe é `sticky` um vão abaixo da barra, com `max-height` da janela, e a lista rola por dentro
    (o cabeçalho dela fica). O que matava o sticky dos dias era o `overflow-x:auto` do `.q-rolo` (o rolo de lado do
    Quadro, ancestral do cabeçalho): SÓ nesta página ele vira `overflow:visible`, e as colunas encolhem para caber
    (`minmax(0,1fr)`, sem o `min-width` de 206 px por dia; o cartão cinza do Não couberam acompanha, mínimo de 120 px). Até
    760 px volta o rolo de lado com a coluna mínima (e o cabeçalho não gruda). O `zoom:.8` do `.pn-pagina` multiplica o
    `top` e o `vh` de quem está dentro dele (medido: `top:100px` caiu a 80 px da tela), daí o `--me-topo` (a barra de 60
    px ÷ 0,8) e o `100vh / .8`; o `top:12px` de antes caía a 9,6 px da tela, DEBAIXO da barra. O Quadro do PCM não muda.
  - **Os números com a unidade** (Levi: "E esse 28 é o quê? [...] A pessoa não deve ficar tentando adivinhar 71 o quê
    [...] bota tarefas ali no mesmo tamanho de fonte do horas programadas, do lado [...] E branco"): no cabeçalho do dia,
    "**28** tarefas" (o número grande e a unidade `.q-col-un` na fonte de "horas programadas", 12 px, na cor `--tinta`) e
    "9 tarefas criadas após o plano", no `_quadro_kanban.html` (vale no Quadro do PCM: `nexus/pcm/CLAUDE.md`); "+N
    tarefas não exibidas"; o número de cada bloco com a unidade dele (OS pausadas e Backlog em "OS", Tarefas atrasadas e
    Fora da programação em "tarefas", o macro `numero`, `.me-n-un`); as rondas do técnico em usinas (item 7).
  - **Prova** (01/12/2026, Edge `--headless=new` com perfil próprio, sem janela; o HTML do cliente de teste, com 9 a 11
    cartões por dia, e o CSS e o JS locais; px da tela com o `zoom:.8`): a 1280, 1440 e 1920 px, todos os vãos com 8 px
    (10 de CSS): entre os dias, kanban → Não couberam, → blocos, entre os blocos, → Fora e kanban → coluna (antes: 8;
    29,4 a 1280 com a barra de rolagem lateral e 14,4 nas outras; 12,8; 11,2; 12,8; 12,8). Rolada a página (331/293/293
    px), o cabeçalho do 1º e do último dia em 60 (a barra do Nexus vai até 60) e a coluna em 68 (antes: o cabeçalho em
    -99,5 e a coluna em 9,6, debaixo da barra); rolada mais 400 px, o cabeçalho acompanha o fim da coluna dele e a coluna
    segue em 68. O kanban sem rolagem lateral (o rolo 855/855, 1055/1055, 1655/1655; antes, a 1280, 1030 em 849) e a
    página também; a coluna do dia com 130,4 / 162,4 / 258,4 px (antes 158,4 com rolagem lateral a 1280). O cabeçalho do
    dia cabe (123,3 px com "2 tarefas criadas após o plano" em duas linhas a 1280 e 1440; 110,5 a 1920); a unidade com
    12 px, como "horas programadas", na cor rgb(233, 238, 246) (o `--tinta`), na linha do número. O "⋯", pelo mouse do
    Edge (protocolo de depuração): opacidade 0, 1 no hover da linha e no foco; o clique abre o menu dentro da linha, à
    direita, com o foco em "Voltar para a programação"; Esc fecha e devolve o foco; a pausada no Fracttal mostra a frase,
    sem botão. O Backlog com 5 OS (3 de administrativa e zeladoria) abre com 2 à vista e "2 OS" no cabeçalho.
- **A marca do técnico:** o clique (ou Enter/espaço) numa `li.me-tec` marca os `.q-cartao` da usina dela
  (`data-usina-id`, quando o técnico está na usina) ou, fora de usina, os do técnico (`data-tec-id`): `q-cartao--marca`
  no cartão, `me-tec--ativo` e `aria-pressed` na linha, os outros cartões esmaecidos; clicar de novo desmarca; sem OS do
  lugar na semana, o aviso do Quadro diz. A marca sobrevive à releitura e acompanha o técnico que mudou de lugar. O
  clique no indicador das rondas (`.me-tec-rondas`) só abre a lista dele; o técnico sem o Nexus Field marca as OS dele
  (`data-tec-id`).
- **A releitura da coluna** (a cada 2 min): SÓ com a aba à vista (`visibilityState`), e uma vez ao voltar para a aba depois
  de mais de 2 min. Cada leitura grava uma linha de LGPD: a aba esquecida aberta não pode encher o registro. A leitura
  que falha (404 do nome que saiu da Visão, rede, login vencido) mantém a lista e diz "não consegui atualizar agora",
  nunca "não existe".
- **Pedir a um setor** (`nexus/comando/NOVA_DEMANDA.md`): só com login de pessoa; sem ele (a senha de administrador), os
  botões ficam apagados com o motivo no `title` ("Pedir a um setor exige o login de pessoa (Microsoft ou Fracttal)").
  O "Pedir" de cada linha abre a janela da usina do prontuário (`/t/comando/conversa/usina/<id>/janela?aba=pedir&os=<nº>`)
  por cima, com o envio por trás e a volta na própria janela; o do alto traz os campos da Caixa de entrada
  (`/t/campo/responsaveis/equipe/pedir`, o `_demanda_nova.html` com o `demandas_tela.contexto`) e o Enviar vai à rota de
  sempre com `?equipe=` (`demandas_tela._no_chamado`), que volta para cá com `?ok=`/`?erro=`. A gravação é sempre o
  `demandas.abrir`. **Mais rápido** (rodada 4, 01/12/2026; Levi: "poderia abrir mais rápido, já que é um processo interno
  do Nexus"): (1) a janela da usina não monta mais a Caixa de entrada inteira para a aba Pedir (o formulário sai de
  `demandas_tela.contexto_nova`, com os temas numa cópia curta) e decifra as demandas uma vez só, pela cópia do livro
  (`nexus/comando/CLAUDE.md`); (2) a seta pede a janela ao passar o mouse (depois de 120 ms, para o mouse que só cruza a
  lista) ou ao focar, e o clique usa o que já chegou: a cópia vale 60 s e serve UMA vez (o formulário leva o `novo_id`
  dele: dois envios do mesmo formulário viram uma demanda só). A janela fecha no clique no véu só quando ele começa
  (pointerdown) E termina fora da caixa dela: o `ev.target === jan` sozinho fechava também com o arrasto que começa dentro
  e solta fora (escolher uma opção, selecionar um texto). Provado pelo mouse do Edge sem janela: antes, começar dentro e
  soltar no véu fechava, e começar no véu e soltar dentro também; agora só o clique inteiro no véu fecha.
- **A OS das listas** abre o card dela por cima (`.cr-os`, o mesmo do Painel).
- **Provar:** `tests/test_campo_minha_equipe_30_11.py` (o recorte, o filtro, as horas, a linha sem usina, a volta ao
  Painel, o portão, o Quadro do PCM igual sem o recorte, o Pedir com e sem pessoa, a volta da demanda, a revisão final:
  a Gestão PCM sem esperar, a semana pedida, o Backlog que falha, a busca fora das pausadas, as cores, a equipe que não
  é dele e o "|" no campo, e
  `test_o_pedido_da_pagina_nao_le_o_fracttal`: o `ler_pessoal` e o `_verificacao_das` que estouram e não são chamados); a rodada de
  01/12/2026 (o filtro de usina, o Fora da programação com e sem a Gestão PCM e o que falha, o painel do PCM igual, o
  texto necessário e a ordem da grade) em `tests/test_campo_minha_equipe_01_12.py`; o Não couberam
  à vista em `tests/test_campo_minha_equipe_nao_couberam_01_12.py`; as contas em
  `tests/test_campo_minha_equipe_contas_30_11.py`; a coluna em `tests/test_campo_minha_equipe_onde_30_11.py` (com o
  `sem_field`); a rodada 3 (sem as horas e sem o `cn-sub`, o "!", as Ligações no sino só do administrador, as rondas por
  técnico com o sem Field e a ordem, sem o Em verificação, as Tarefas atrasadas pela régua do gestor sem o Backlog, a
  tabela do Fora com o Voltar só para quem pode, o 403 e o tirar do PCM igual) em
  `tests/test_campo_minha_equipe_rodada3_01_12.py`; a rodada 4 (as unidades no cabeçalho dos dias, no Quadro do PCM, nos
  blocos e nas rondas, o filtro de tipo do Backlog, o menu das pausadas com e sem motivo e só para quem pode, o "Voltar"
  com dois itens e a pausada que sai na hora, a regra do CSS do vão e do sticky, a janela do Pedir sem a Caixa, a cópia
  curta, o pré-carregamento e o fechar no véu) em `tests/test_campo_minha_equipe_rodada4_01_12.py`; os filtros no
  navegador (11/12/2026: a regra do JS igual à do servidor no node, a marca de cada parte, a página com a equipe que leva
  as outras escondidas, os dias com a usina, as anotações, o formulário sem JavaScript, os links e as voltas) em
  `tests/test_campo_minha_equipe_filtro_local_11_12.py`; os testes que contam o que a página mostra com um filtro
  contam o que está à vista (`_visivel`, em `test_campo_minha_equipe_30_11.py`). O JS foi
  conferido no navegador (30/11/2026) com o app dos testes servido local: a marca por usina e por técnico, o teclado, a
  releitura (a marca seguiu o técnico que entrou na usina), a releitura que falha, o filtro (a escolha e o digitado com
  Enter), a janela da tarefa, as duas janelas do Pedir e o card da OS. A volta do Gravar: `tests/test_pcm_reprogramar_volta_30_11.py`;
  o soltar na semana de consulta: `tests/test_pcm_quadro_arrastar_30_11.py`.
- **Tempo** (os números de hoje: seção "A página leve e o pedaço", 11/12/2026). Os da 1ª versão (`DESEMPENHO.md`,
  30/11/2026; alvo: quente abaixo de 1 s): medido no banco real, num processo novo, com o
  Fracttal recusado, a Minha equipe do responsável de mais usinas (33): fria 3,05 s (9 pedidos; a Visão já calculada),
  quente 0,39 s e 0,14 s; 628 KB, 200 cartões; a coluna de posições 0,02 s; 0 pedidos ao Fracttal. Depois disso, a
  revisão final tirou o único caminho que esperava o GitHub (o tipo do Fracttal pela Gestão PCM, item 1 acima). O Fora
  da programação (01/12/2026), medido no cliente de teste com um livro de motivos de mentira: o `linhas_fora` leva 0,4 a
  1,0 s com 1.000 decisões (112 linhas no painel) e 3,2 a 6,0 s com 3.000 (383 linhas), a cada chamada (é o custo de
  toda abertura do painel do PCM também, que não mudou); com a cópia curta (`_FORA`), 1 a 5 ms. A conta que volta
  quando o livro muda (uma justificativa nova) roda por trás desde 01/12/2026 (acima): nenhuma abertura a paga. A
  janela do Pedir (rodada 4), no cliente de teste com 400 demandas, num processo novo cada: a 1ª abertura de 316 para
  168 ms, a quente de 58,1 para 39,6 ms (mediana de 20), 2 para 1 lista e 804 para 401 decifrações por janela. No banco
  real não deu para medir: o `.env` local não tem o `GRIDCO_SQL_TOKEN`, e a janela sem ele não lê o livro das demandas.

#### Os filtros no navegador, sem recarregar (11/12/2026)

Levi, 11/12/2026: "Em visão do responsável > Equipe: Os filtros recarregam a página ao invés de só mostrar os dados
filtrados, corrija!". Até então escolher a Equipe ou a Usina, ou dar Enter na Busca, mandava o formulário (GET) e o
servidor remontava a página inteira.

- **O navegador tem tudo do responsável.** O `montar` pede ao Quadro a semana inteira dele SEM a equipe, a usina e a
  busca, com todos os cartões e todas as que não couberam (`args_quadro` com `todos=1` e `pend=1`), e os blocos com todas
  as usinas dele (desde 11/12/2026 a página leve traz o kanban e o pedaço traz o "Não couberam", os blocos e o Fora:
  seção "A página leve e o pedaço"). O filtro do endereço vira a marca de cada elemento: o que não passa sai com o
  atributo `hidden`. Sem JavaScript, a página inteira (`inteira=1`, o formulário GET segue; a regra
  `.me-pagina [hidden]{display:none !important}` do `campo.css` garante que a classe com `display` não desfaz o
  `hidden`); com ele, o navegador estreita OU alarga o filtro sem pedir nada (a página aberta com uma equipe, por um
  link, pelo recarregar ou pela volta do Gravar, tem as outras escondidas).
- **A marca** (`nexus/campo/minha_equipe.py`): cada parte filtrável leva `data-me-f` (o tipo), `data-usina-id`,
  `data-equipe` (as chaves, "|" entre elas) e, onde a busca vale, `data-busca` (o texto já na chave); o cartão do kanban e
  o cartão cinza levam `data-h` (as horas) e o cartão, `data-nova` (criada após o plano). Quem passa é `ME.passa`, a MESMA
  regra que o `static/minha-equipe-filtro.js` repete (`MinhaEquipeFiltro.passa`); um teste roda as duas no node com os
  mesmos casos. A régua: a usina pelo id do cadastro; a equipe por qualquer uma das do elemento, pela chave do Quadro
  (`pcm.semana._norm`: sem acento, sem caixa); a busca por pedaço do texto, na mesma chave, sem os espaços das pontas e
  até 160 caracteres. O que cada parte leva: o cartão do kanban, a equipe da linha (`cluster`) e a busca do Quadro (OS,
  usina, tarefa, equipe, código do ativo); o cartão cinza, a busca das pendentes (sem o código); as Tarefas atrasadas, as
  equipes da usina e a busca delas (OS, as duas grafias da usina, tarefa, equipe); o Backlog e o Fora, as equipes da usina
  (`ME.equipes_por_usina`: a do cadastro e as da semana do PCM, a conta do `da_equipe` de antes), sem busca; as OS
  pausadas, as equipes das linhas do Quadro dela e, se a Visão também a tem, as da usina (`el_pausada`), sem busca; a
  anotação, a usina e a equipe DELA, sem busca.
- **Mudou de propósito:** (1) a equipe casa pela chave (era a grafia exata da lista, depois de o servidor trocar a pedida
  pela da lista: o mesmo, menos a equipe escrita de dois jeitos no PCM, que agora casa com os dois); (2) a usina escolhida
  não tira mais os dias do kanban (o dia sem tarefa dela fica com "Nenhuma tarefa com esses filtros."); (3) as anotações
  seguem a usina e a equipe delas; (4) a OS pausada que está no Quadro E na Visão mostra a tarefa e o técnico do Quadro
  também quando só a metade da Visão passa no filtro (antes a linha vinha só com o que a Visão tinha); (5) a lista de
  tipos do Backlog é a de todas as dele; (6) a volta do "Voltar para a programação" e das anotações leva a equipe junta
  pelo "|" (com duas, o `f.get` lia só a 1ª).
- **Os números** saem do que passa, no servidor (`kanban_filtrado`, `pendentes_filtradas`, `n_vis`) e no navegador (a
  mesma conta): o "N tarefas", as horas e as criadas após o plano de cada dia, a barra de carga, o teto de cartões por dia
  sobre o que passa (`Q.TETO_CARTOES`, o "+N não exibidas", que no navegador mostra ali mesmo e põe `todos=1` na URL), o
  resumo do "Não couberam" (e o teto dele, `Q.TETO_PENDENTES`), o número e a frase de vazio de cada bloco e do Fora, e a
  linha "N de M tarefas" (as linhas sem dia vão à parte no `me-filtro`, `sem_dia`). As horas no JS somam como o `sum` do
  Python (a compensada) e arredondam como o `round` (o empate para o par): o teste confere.
- **A URL** acompanha com `history.replaceState` (a equipe junta pelo "|", a usina, a busca e o "mostrar todas"; sai o
  aviso do Gravar e o `ok`/`erro`, como a página nova fazia). **Os links e as voltas** passam a levar o filtro de agora: o
  "Abrir no Quadro da semana" e o "veja no Quadro da semana" (`data-me-quadro`, as equipes escolhidas ou todas as dele;
  sem a usina, como antes), o "+N não exibidas", o × de cada etiqueta e o Limpar, os `v_*` dos formulários de volta
  (`data-me-volta`: o "Voltar para a programação" e as anotações) e os `f_equipe`/`f_q` do Gravar da fila. O "Pedir a um
  setor" do alto não leva filtro (a volta da Caixa de entrada é só com o responsável: `demandas_tela._no_chamado`).
- **O Aplicar e o Enter na busca** aplicam o que está nos campos pela régua do servidor (a equipe e a usina iguais às
  dele; a que não é dele sai do filtro com o mesmo aviso). A busca filtra a cada letra.
- **Arrastar e Incluir:** o cartão escondido não arrasta nem entra na fila (está fora da tela); o `pcm-quadro.js` liga
  todos ao abrir, e o que volta à vista funciona. A marca do técnico conta só os cartões à vista.
- **Desempenho** (Edge `--headless=new`, perfil próprio, 1440 px; o HTML do cliente de teste com 304 cartões, 21 que
  não couberam, as notas e os blocos, servido em 127.0.0.1): o filtro no JS leva 4 a 12 ms (mediana; máximo 17 ms).
  Esconder aparece no 1º quadro em 25 a 36 ms; mostrar de volta tudo (o caso mais pesado: a busca apagada, o Limpar, a
  equipe de volta a "Todas") em 50 a 61 ms (máximo 88), a busca letra a letra em 12 ms (máximo 56). Para chegar lá: o
  cartão fora da vista não é desenhado (`content-visibility:auto` no `.q-cartao[data-cartao]`, a altura de 128 px
  reservada), nada é escrito sem mudar (o mesmo texto escrito de novo já obriga o leiaute) e o que volta à vista nas
  listas que rolam por dentro entra em duas vezes (`aos_poucos`: os 8 primeiros de cada lista já, o resto depois do
  quadro seguinte; `data-me-revelando` enquanto falta). Sem isso, mostrar de volta 200 cartões levava ~110 a 146 ms.
  O servidor: a página passa a ter sempre todos os cartões dele (no cliente de teste, 625 KB com 304 cartões, contra
  423 KB com o teto de 40 por dia e 237 KB com uma equipe; a renderização de 150 a 230 ms, contra 73 a 206 ms); cada troca
  de filtro deixou de custar uma página inteira. No ar, a do responsável de mais usinas foi a 1,8 MB e 1,2 a 11 s: daí a
  página leve (seção seguinte).
- **Prova** (11/12/2026): o HTML de cada filtro como o servidor o manda, sem JavaScript e com ele, é IGUAL ao da página
  aberta sem filtro e filtrada no navegador (o que está à vista em cada dia, os números, o "Não couberam", os blocos, o
  Fora, as etiquetas, a URL, os links e as voltas), em 6 casos (usina, equipe, busca, equipe+usina sem nenhuma, equipe+
  busca, "mostrar todas"), sem navegar (`performance.getEntriesByType('navigation')` e um marcador em `window`). O código
  antigo e o novo dão o mesmo valor a valor (o servidor) em 42 casos e 756 campos. Testes:
  `tests/test_campo_minha_equipe_filtro_local_11_12.py`.

#### A página leve e o pedaço (11/12/2026)

Os filtros no navegador (acima) levaram a página do responsável de mais usinas (33 usinas, 472 cartões) de ~660 KB / 0,7 s
para 1,8 MB / 1,2 a 11 s no ar; no PC, com o banco real, ela saía em 0,17 a 0,23 s: o que pesava era o tamanho e o que
se monta nela. Medido por parte: o kanban 664 KB, os blocos 456 KB, o q-dados 377 KB, o "Não couberam" 179 KB.

- **Três saídas da mesma conta** (`minha_equipe_tela.montar`):
  - a página **leve** (o padrão): o topo, o kanban, a coluna da equipe e, no lugar do "Não couberam", dos três blocos e
    do Fora, o título de cada um com "Carregando…" (`aguarde`, `data-me-carregando`, `carregando` nos pedaços). A conta
    dos blocos e do Fora (`_blocos`) nem roda;
  - o **pedaço** (`GET /t/campo/responsaveis/equipe/blocos`, `montar(pedaco=True)`, o pedaço
    `campo/_minha_equipe_pedaco.html`): essas partes, as MESMAS da página inteira com o filtro do endereço (os pedaços
    `_minha_equipe_nc.html`, `_minha_equipe_blocos.html` e `_minha_equipe_fora.html`, e os macros em
    `_minha_equipe_macros.html`, servem as duas). Debaixo do mesmo portão, `no-store`; não pede a posição dos técnicos (a
    linha da LGPD é da página e da releitura da coluna) nem consome os avisos da página; o nome que não é de responsável,
    404. Leva a lista de tipos do Backlog (`#me-tipos`) e os itens da janela dos cartões do "Não couberam"
    (`data-me-q-itens`: os números deles, os itens em colunas e as tarefas das OS deles);
  - a página **inteira** (`inteira=1`): a de antes, com tudo. É a do formulário sem JavaScript (o `hidden` `inteira`; com
    JavaScript o formulário nem vai) e a do `<noscript>` da leve (um `meta refresh`); o × das etiquetas, o Limpar, o
    "mostrar todas" e a volta do "Voltar para a programação" (`v_inteira`) a mantêm.
- **O pedaço na página:** o pedido sai num `<script>` no começo da página (`window.nexusMePedaco`), antes de o navegador
  ler o kanban; o `minha-equipe.js` põe cada parte no lugar da dela (`data-me-parte`), liga os cartões do "Não couberam" na
  janela e na fila (`QuadroPagina.ligarPendentes`, do `pcm-quadro.js`: os itens entram no fim da lista e o `data-pend`
  passa a apontar para eles, porque a semana pode ter mudado entre os dois pedidos), liga o campo do tipo do Backlog
  (`listaSugestoesLigar`, que não fecha a lista aberta: a pessoa pode estar escolhendo a equipe) e aplica o filtro de
  AGORA, o escolhido antes de o pedaço chegar também. Se falhar, cada parte diz "Não consegui ler … agora (erro):
  recarregue a página para tentar de novo", nunca "nenhuma". O `data-me-pedaco` da raiz diz em que pé está (carregando,
  pronto, falhou).
- **Sem repetição** (só a leve, `me_leve`): o cartão do kanban não leva o `title` igual ao texto (usina, equipe, tarefa),
  o `aria-label`, o `draggable`/`role`/`tabindex`, o selo de motivo vazio (o `pcm-quadro.js` o cria quando a janela
  marca um motivo) nem o `data-busca` que dá para refazer (`k.me.refeita`: do item da janela, do número da OS e do texto
  da usina no PCM, o `usinas_busca` do `me-filtro`; `minha_equipe.busca_do_item` e `MinhaEquipeFiltro.buscaDe`, iguais
  no node); o cartão de usina com outro texto no PCM leva a busca dele. O `minha-equipe.js` põe tudo de volta ao abrir.
  O q-dados vai em colunas (`minha_equipe.itens_compactos`: o nome de cada campo uma vez, os textos repetidos num
  dicionário, sem os campos que nenhuma janela lê, `CAMPOS_SEM_USO`, sem os itens do "Não couberam" e sem os espaços do
  `tojson`); o `pcm-quadro.js` decodifica (`QuadroLinha.itensDe`, igual ao `itens_de`). E o recuo entre as tags sai
  (`_sem_recuo`; nenhuma parte da página é `pre`). O Quadro do PCM não muda (byte a byte, fora o código aleatório de cada
  pedido) e a página inteira também não, fora o `inteira` que ela leva adiante.
- **Medido** (PC, banco real, o responsável de mais usinas, 34 usinas e 479 cartões, quente, mediana de 9; `DESEMPENHO.md`):
  antes 1.815 KB e 156 ms; a leve 586 KB (o kanban 373 KB, o q-dados 136 KB) e 127 ms; o pedaço 673 KB e 103 ms, pedido
  depois; a inteira 1.804 KB e 164 ms. **Ressalva:** o pedaço refaz o Quadro da semana (`_ctx_quadro`, para o "Não
  couberam" e as pausadas); somados os dois pedidos, o servidor trabalha mais por abertura, mas a página chega antes e o
  pedaço vem por trás.
- **Prova** (11/12/2026, Edge `--headless=new` com perfil próprio, sem janela; o cliente de teste com o pedaço atrasado
  2 s): a página abre com "Carregando…" e o pedaço chega; a equipe escolhida antes de ele chegar vale nele (o que fica à
  vista em cada parte e os números iguais aos da página inteira com o mesmo filtro); a busca depois também; o cartão
  cinza abre a janela da OS dele e, arrastado para a terça, entra na fila; nenhuma navegação (uma entrada de navegação, o
  marcador em `window` intacto, um pedido ao pedaço); o pedaço que falha diz em cada parte, sem "nenhuma"; sem
  JavaScript o `<noscript>` leva à página inteira. Testes: `tests/test_campo_minha_equipe_peso_11_12.py` (os de antes
  leem a página inteira: `_html` com `inteira=1`).

#### Anotações do responsável e a barra de filtros compacta (01/12/2026)

Levi, 01/12/2026: "eu queria que a gente conseguisse incluir atividades avulsas. E aí ela não precisa ser nada sério [...]
o cara bota lá a equipe, a usina e um título só. Se ele quiser, ele coloca alguma observação também [...] chamar um
técnico, ou coisas como [...] ajeitar o portão [...] a gente pode incluir como notas do supervisor, que ficaria em cima na
parte da programação [...] mostrando só o título. E aí, quando ele clica, aparece mesmo um formatinho de nota, de um bloco
de notas"; "Nessa parte de filtro de equipe usina, a gente deixa pequenininho, para ficar no mesmo estilo do histórico de
OS Creator, e aí a gente abre espaço para um botão"; "quando [...] ele estiver nesse turno [...] vai aparecer [...] ao lado
direito, extremo lado direito, [...] um lembrete para ele, daquela atividade [...] E aí depois se perde. Aí ele pode até
ver um histórico". Levi, 02/12/2026 (a faixa saiu): "eu queria não que ela aparecesse uma barra em cima dos dias. Eu queria
que ela entrasse, entre aspas, na programação semanal e ela ficasse ali no topo [...] E o cara pode ir lá e ver e excluir
se quiser [...] Fica na mesma estrutura do Kanban"; "depois de excluir a anotação, apareceu a anotação excluída, e aí
ficou lá, não sumiu essa notificação. Bora tomar cuidado para não deixar muita coisa ocupando espaço à toa".

- **Onde:** o livro e as contas puras em `nexus/campo/anotacoes_responsavel.py`; o contexto da página e as rotas em
  `nexus/torres/campo/minha_equipe_notas.py` (registrado no fim do `__init__` da torre); os pedaços
  `campo/_minha_equipe_notas.html` (o aviso do salvar e as três janelas), `_minha_equipe_notas_cartao.html` (o cartão
  da nota no kanban), `_minha_equipe_notas_lembrete.html` (o cabeçalho) e `_minha_equipe_notas_historico.html`; o CSS e
  o JS em arquivos próprios (`static/minha-equipe-notas.css`, `minha-equipe-notas.js`: o resto da página muda em
  paralelo). No `minha_equipe_tela.py` só entram as chaves `notas` (`MN.contexto`, com a semana e o kanban da página),
  `me_notas_por_dia` (o `notas.por_dia`, que o kanban lê) e `me_barra` (`MN.barra`, os endereços do × de cada etiqueta e
  do Limpar).
- **O dado:** o Nexus é a fonte, `nexus_anotacoes_responsavel · fato_evento_anotacao` (`nexus/dados/CLAUDE.md`): 1 linha =
  1 evento (`criou`, `editou`, `excluiu`) sobre 1 anotação; só acrescenta; vale o último evento de cada `anotacao_id` e o
  `excluiu` a tira do kanban e do histórico. Em claro só os ids, o evento, o dia (`data_id_anotacao`) e o turno; o título,
  a anotação, a equipe digitada, a usina como estava e quem fez só em `dados_cifrados` (Cofre, contexto da linha). A
  cópia da página (`AR.linhas`) é o livro MAIS as pendentes da fila (abaixo): o livro por uma cópia de 1 min (vencida,
  serve a de antes e relê por trás; sem cópia nenhuma, lê na hora uma vez, para as notas não sumirem caladas; a
  releitura que começou antes de uma gravação não troca a cópia de quem gravou), e as pendentes depois dele. O gravador
  troca a cópia pela lista que acabou de gravar. O livro que não abre é o aviso entre a barra e a grade ("Não consegui
  ler as anotações do responsável agora"), nunca um 500.
- **Salvar na hora, o livro grava por trás (02/12/2026).** Levi: "está demorando muito para salvar as anotações. Acho que
  demorou uns 20 segundos para salvar uma coisa que é pouco dado, simples, e é um processo interno [...] tem que ser
  meio que instantâneo". O `livros.publicar` faz quatro idas ao banco (listar os livros, conferir o "só cresce", o
  `sync-xlsx` com `replace=true`, reler e contar), ~20 s, e o POST esperava todas. O padrão da casa NÃO mudou
  (`acrescentar` → `ler_conferido` → `publicar` com a conferência); mudou QUANDO se grava:
  - **O POST** (salvar e excluir) valida (`AR.validar`), confere a permissão pela cópia da página (o livro mais as
    pendentes: a nota criada há pouco já se edita), monta a linha cifrada (`linha_do_evento`) e a põe na fila
    (`AR.enfileirar`), e volta na hora com "Anotação salva." / "Anotação excluída.". Sem o `GRIDCO_SQL_TOKEN` ou com o
    disco que falha, o POST diz que não gravou (nada entra calado). Medido no cliente de teste com o `publicar` dublado em
    20 s: de 20.031 ms para 21 ms (o 1º; a mediana de 15, 1 ms).
  - **A fila:** na memória E em `<NEXUS_DADOS>/anotacoes_responsavel/fila.json` (escrita atômica: rascunho na mesma
    pasta + `os.replace`), só com as linhas já cifradas, como vão ao banco, e se quem pediu era o administrador. O
    reinício no meio não perde a nota: no boot (`AR.retomar`, pelo `campo.instalar`) ou no 1º uso, o disco volta e o
    gravador recomeça. O arquivo que não abre fica ao lado (`fila.json.ilegivel`) e a fila começa vazia. O mesmo
    `novo_id` duas vezes não entra duas (nem na fila, nem no livro).
  - **Um gravador só** (a thread `nexus-anotacoes-gravador`, uma por vez; a que roda pega as novas na volta seguinte):
    junta TODAS as pendentes num `AR.acrescentar` (relê UMA vez, confere cada linha na ordem pelo livro relido mais as
    aceitas antes dela, publica uma vez). Deu certo: as gravadas saem da fila e do disco e a cópia é a lista gravada.
    Erro de banco (a leitura, o `publicar`, a trava do livro que só cresce, a contagem que não bateu): nada sai da fila,
    e ele tenta de novo depois de 10 s, 30 s, 2 min e, daí em diante, 10 min (`AR.ESPERAS_S`). Recusada pela conferência
    (`AR.conferir_dono`: a nota que outro Nexus excluiu, ou a permissão): a linha sai da fila sem ir ao banco e vira o
    aviso de erro na Minha equipe do responsável da linha ('A anotação "<título>" não foi gravada: <motivo>.', o
    `pcm-aviso--critico` com o ×, uma vez, como o erro do salvar; no disco, o texto cifrado). Nada de dado inventado: a
    nota pendente leva a marca "gravando…" no cartão (`mn-cartao--gravando`, `mn-c-grav`) até o banco a ter, e a
    recusada some.
  - **As costuras dos testes** são as do `gestor_tela`: `AR._disparar(fn, nome)` (o disparo da thread) e `AR._esperar(s)`
    (a espera da nova tentativa); nunca o `threading` nem o `time` do processo. Nos testes, o gravador roda na hora,
    dentro do POST (fixture `gravador`), e a seção 10 segura o disparo para ver a pendente.
  - **O que fica igual:** o PC e o servidor gravam o mesmo livro, cada um com a fila dele; a corrida entre os dois (cada
    um relê e troca o livro inteiro) é a de antes.
- **O formulário** (o botão "Anotações do responsável", ícone `note-pencil`, na barra): uma `dialog` `cr-modal` com a
  Usina (opcional desde 02/12/2026, Levi: "pode soltar a usina obrigatória na nota"; digitável, só as dele:
  `data-lista="mn-nota-usinas"`; sem usina, o cartão e o lembrete mostram só a equipe, o título e o turno), a Equipe (digitável e editável; escolher a usina a
  PREENCHE com a equipe da usina no cadastro, pelo mapa `mn-usina-equipe` que o JS lê), o Título (obrigatório, até 120),
  a Anotação (opcional, até 1.000), o Dia (`type=date`, hoje) e o Turno em botões (`manhã`, `tarde`, `noite`, os do Quadro:
  `Q.TURNOS`; o de agora marcado; nunca `<select>`). O servidor confere tudo de novo (`AR.validar`: a usina, se digitada, tem
  de ser dele, sem acento e sem caixa; o dia até um ano de hoje). A equipe liga ao `equipe_id` só quando é o nome de UMA equipe
  do cadastro (regra 4). O envio leva um `novo_id`: a janela enviada duas vezes não grava duas. Salvar e Excluir voltam à
  Minha equipe com os filtros (`v_*`, como o "Voltar para a programação") e a frase de sempre ("Anotação salva." /
  "Anotação excluída." / o erro) na sessão (`minha_equipe_notas_aviso`, só desta página), entre a barra e a grade. No pé
  do formulário, o "Histórico das anotações".
- **Quem:** a rota mora debaixo de `/t/campo/responsaveis/equipe/notas/...` (o portão da Visão do responsável). Gravar
  exige o login de pessoa (Microsoft ou Fracttal), como o "Pedir a um setor": sem ele a janela abre com os campos
  apagados e "Anotar exige o login de pessoa (Microsoft ou Fracttal)", e o POST é recusado. As anotações são do
  responsável da PÁGINA (`responsavel_pessoa_id`): quem vê a Minha equipe dele vê as dele. Editar e excluir: o autor (o
  código do e-mail do login) ou o administrador, conferido no POST pela cópia da página (o livro mais as pendentes) e de
  novo pelo gravador no livro RELIDO na hora de gravar (desde 02/12/2026; a recusa ali vira o aviso de erro). O cliente
  leva 403 (o portão dele e a guarda da rota, também no Modo cliente); o POST de outro site, 403 (`de_outro_site`).
- **No kanban (02/12/2026; a faixa acima dos dias saiu):** cada anotação da semana mostrada é um cartão NO TOPO da coluna
  do dia dela, antes das tarefas, na ordem do dia, do turno e de quando foi criada (a semana inteira, também os dias que
  já passaram: o kanban é a semana). É o cartão do kanban (a largura, as letras e as linhas `.q-c-*`) com cara de nota:
  o acento âmbar (a faixa da esquerda, a borda e o fundo do `.pcm-aviso--alerta`), o `note-pencil` e "Anotação" no lugar
  do número, o título em negrito (até duas linhas), usina · equipe (só o que houver, sem o "·" sobrando) e o turno; a
  altura é a do conteúdo (60 px de tela contra os 102 da tarefa). A do turno de agora fica destacada (a borda inteira e o
  fundo mais forte; o JS confere a cada minuto). É um `<button>` sem `data-cartao`, `data-os` nem `draggable`: não
  arrasta, não entra na fila do Quadro e o "N tarefas" do dia segue só das tarefas.
  - **Como entra sem mexer no Quadro do PCM:** o `pcm/_quadro_kanban.html` (o mesmo kanban do Quadro) tem um
    `{% if me_notas_por_dia %}` no topo de cada coluna; só a Minha equipe define a variável (`{dia da coluna: [notas]}`,
    pela coluna e não pela data porque o kanban só conhece o `c.id`), e o Quadro do PCM renderiza igual.
  - **A semana e o dia sem coluna** (`MN.no_kanban`): a nota de fora da semana mostrada não entra (fica no histórico; a
    do futuro aparece quando a semana dela for a mostrada). O dia sem coluna (o sábado e o domingo, ou o dia sem tarefa
    nenhuma, que o Quadro não desenha) vai no topo da última coluna antes dele (sem nenhuma antes, da primeira), com o
    dia escrito no cartão ("sáb 10/10").
  - **Os filtros** (11/12/2026, o brief de "os filtros filtram na hora"): a nota segue a usina e a equipe DELA (a
    escrita na nota; `ME.el_nota`, `data-usina-id`/`data-equipe` no cartão): a usina escolhida esconde a de outra usina
    e a sem usina; a equipe escolhida, a de outra equipe e a sem equipe. A busca não vale na nota (ela não tem OS). O
    lembrete do cabeçalho (o turno de agora) não filtra. Até 11/12/2026 nenhum filtro escondia nota.
  - O clique abre o bloco de notas (papel pautado no navy, a margem em verde): o título, usina · equipe · dia · turno, a
    anotação inteira, quem escreveu e quando (e quem editou), e o Editar e o Excluir (com a confirmação) só para quem
    pode. O `mn-dados` leva as notas de ontem em diante (o lembrete) e as do kanban (o clique).
  - Os cartões do dia ficam juntos no alto da coluna (`.me-pagina .q-cartoes{align-content:start}`): a grade dos dias
    (`subgrid`) estica a área dos cartões das colunas mais curtas, e a grade de dentro repartia a sobra; na prova de
    02/12/2026 a nota da terça media 94 px no lugar de 60 e as tarefas da segunda ficavam a 20 px uma da outra.
- **Os avisos da página (02/12/2026):** todo aviso de SUCESSO da Minha equipe ("Anotação salva.", "Anotação excluída.",
  o ok do Gravar da fila e o do "Voltar para a programação", a Nova demanda que voltou) leva `data-me-some` e sai sozinho
  em ~4 s (`minha-equipe-notas.js`, um lugar só), sem animação (o Windows dele tem o movimento reduzido), e o espaço
  volta; com o mouse em cima ou o foco dentro (o link "Ver nas observações da semana" do Gravar), espera a pessoa sair.
  O que veio pelo endereço diz no `data-me-url` os parâmetros que o trouxeram (`ok` da Nova demanda; `feito n commit` do
  Gravar), que o `history.replaceState` tira na hora: recarregar não traz o aviso de volta. O de ERRO fica (precisa ser
  lido), segue no `role="alert"` e fecha no × (`data-me-aviso-x`, à direita), que também tira o `erro` do endereço. O
  aviso de leitura que falhou ("Não consegui ler...") e o dos motivos não são de ação: ficam como eram.
- **O lembrete:** no extremo direito do cabeçalho (`.cn-cab`, à direita do título), a anotação cujo dia e turno são os de
  agora; com mais de uma, "+N". **A régua dos turnos é a do Quadro do PCM** (`pcm.quadro.turno`: manhã 07–12, tarde
  12–17, noite 17–07; `AR.REGUA`, que um teste confere minuto a minuto contra o `Q.turno`), no horário de Brasília: das
  00:00 às 07:00 o turno de agora é a NOITE DO DIA ANTERIOR (a anotação "terça à noite" ainda lembra às 02:00 da
  quarta). O navegador confere o turno a cada minuto e ao voltar para a aba (a régua e as anotações de ontem em diante
  vão no `mn-dados`), sem pedir nada ao servidor: o turno passa, o lembrete some ("depois se perde").
- **O histórico:** o link "Histórico das anotações" (no pé do formulário do botão da barra; a faixa saiu) abre a janela
  com o pedaço
  `GET .../notas/historico?responsavel=`: as anotações cujo turno já acabou (`AR.fim_do_turno`), da mais nova para a mais
  velha, inteiras; a excluída não está.
- **A barra de filtros compacta:** o padrão do Histórico de OS do Nexus (os `fo-*` do `nexus.css`, o mesmo visual do
  `filtros-os.js`), mais baixa (32 px de CSS): o Painel, a busca com a lupa (`fo-campo fo-busca`), o botão **Filtros**
  com quantos estão aplicados e o painel suspenso com a Equipe e a Usina, e à direita o "Abrir no Quadro da semana", as
  Anotações e o "Pedir a um setor". Embaixo, uma etiqueta por filtro aplicado (o × tira só aquele: `me_barra`; desde
  11/12/2026 as duas etiquetas ficam sempre na página, escondidas quando não valem, e o × e o Limpar tiram ali mesmo).
  Os campos seguem a lista digitável (`data-lista`, com os mesmos `id`, `name` e avisos; escolher aplica na hora pelo
  `minha-equipe.js`) e o Aplicar aplica o que foi digitado pela régua do servidor (no navegador; sem JavaScript, envia). O `filtros-os.js` não serve aqui porque monta o painel com
  `<select>` escondidas (a Minha equipe nunca tem `<select>`): o painel é um `<details>` do servidor, que abre sem script
  e com o teclado, fecha com Esc e com o clique fora (`minha-equipe-notas.js`) e fica aberto quando há o aviso da equipe
  ou da usina que não é dele.
- **O caso que criou a regra do véu:** na prova headless, escolher a usina na lista (o `mousedown` na opção, que some na
  hora) e soltar sobre o campo de baixo dava um `click` com o alvo na própria `dialog` (o ancestral comum), e o
  `ev.target === jan` fechava o formulário no meio. O véu só fecha o clique que COMEÇA e termina fora da caixa. A lista de
  sugestões (que mora no `body`) entra na janela enquanto ela está aberta: com a `dialog` modal, o resto da página fica
  inerte e a lista ficaria atrás dela.
- **Provar:** `tests/test_campo_minha_equipe_notas_01_12.py` (criar, editar, excluir, o envio repetido, o texto cifrado
  na linha e o contexto da linha, a nota no topo da coluna do dia, antes da 1ª tarefa, sem arrastar e fora das contas,
  só com usina · equipe · título · turno, só da semana mostrada e só do responsável da página, o sábado na última coluna
  antes dele, o Quadro do PCM sem nota, sem a faixa, o histórico na janela, o aviso de sucesso marcado para sumir e o de
  erro com o ×, a usina
  que não é dele, o título e os limites, o autor ou o administrador, sem login de pessoa, o cliente com o portão e sem
  ele, o POST de outro site, a régua minuto a minuto, o lembrete no turno e fora dele com a noite que passa da
  meia-noite, o histórico, o mapa usina → equipe, a barra sem `<select>` com o botão e as etiquetas, o painel aberto pelo
  aviso, o livro no catálogo, o livro que não abre; e, desde 02/12/2026, salvar na hora: o POST abaixo de 300 ms com o
  `publicar` dublado em 20 s e o gravador numa thread de verdade, a pendente com o "gravando…" e depois no banco; a
  pendente que sobrevive ao reinício pelo 1º uso e pelo `retomar`, só cifrada no disco; o banco fora, a trava do "só
  cresce" e a contagem que não bateu tentando de novo (10, 30, 120 s) sem perder; a recusada que vira o aviso de erro da
  Minha equipe dela, uma vez, e some; criar, editar e excluir pendentes numa publicação só). **Prova headless de 01/12/2026** (Edge `--headless=new`, perfil
  próprio, sem janela; o app dos testes servido em 127.0.0.1 com o banco de mentira e uma pessoa de teste; px da tela com
  o `zoom:.8`; a 1280, 1440 e 1920 px): as duas anotações criadas pela janela (a lista de usinas dentro da janela, o
  clique de verdade na opção, a equipe preenchida "SP Norte 01"), a faixa com 34 px de altura, os grupos "Hoje" e "qua
  02/12" e a do turno de agora em âmbar, o lembrete com a borda direita igual à do cabeçalho (1238 / 1398 / 1878), a
  barra numa linha com 26 px (busca e Filtros 25,6), nenhum `<select>`, sem rolagem lateral, o painel de 432 px que fecha
  com Esc, o bloco de notas com a anotação de duas linhas, quem e quando e o Editar e o Excluir, o lembrete que abre a
  mesma nota, o histórico, e nenhum erro de JavaScript. **Prova headless de 02/12/2026** (a mesma montagem; o relógio da
  página na quarta 07/10/2026 09:30, o do fixture): a nota no topo da coluna, antes da tarefa, com a MESMA largura dela
  a 1280 / 1440 / 1920 px (218 / 271,4 / 431,4) e 60,4 px de altura (a tarefa, 102,4); as duas da quarta e a de sexta
  ("sex 09/10") no topo da quarta, a do turno de agora destacada, nenhuma com `draggable`, o cabeçalho "1 tarefa", a fila
  vazia, sem rolagem lateral; o clique de verdade no cartão abre o bloco de notas com a anotação de duas linhas, quem e
  quando, Editar e Excluir; o Excluir com a confirmação volta com "Anotação excluída." (38 px), que sai 4,02 s depois do
  DOMContentLoaded, e a grade sobe 45,9 px (de 246 para 200,1); o `?ok=` sai da URL na hora, o aviso some em 4,5 s e não
  volta ao recarregar; o `?erro=` segue com 38 px passados 5 s, e o × (à direita) o fecha e tira o `erro` da URL; nenhum
  erro de JavaScript.

### O checklist dos Insights do supervisor: SAIU em 25/12/2026

Era o teste de 11/12/2026 (a janela "Para hoje nas suas usinas" ao entrar, o bloco "Nas suas usinas hoje" no Início e o
"Nexus IA Insights de hoje nestas usinas" na Visão em tabela, com um check por item). Levi, depois de usar: "ainda assim
não é muito útil. Pode tirar". O que fazer em cada usina segue no "Nexus IA Insights" do Painel e do prontuário. Não
voltar com lista de check nem com janela que abre sozinha sem ele pedir. Prova:
`tests/test_campo_mapa_responsaveis.py::test_o_mapa_e_o_checklist_sairam_da_visao_em_tabela`.

## Visão do cliente (05/11/2026)

**Só do cliente desde 09/11/2026** (Levi, pelo Scrum master: "O 'visão do cliente' pode tirar pois já temos no modo cliente
do nosso menu"): `Tela.so_do_cliente` tira a tela do menu da Grid (`montar_menu(cliente=...)`) e da lista dos setores da
Grid em Base → Acessos; a rota leva quem é da Grid fora do Modo cliente à Visão do responsável. Para o cliente e para o
administrador no Modo cliente é o Comando deles (`casca._vista_cliente`); desde 23/12/2026 a porta de entrada é o Início do
cliente, com o mapa (seção "O Início do cliente").
A escolha do cliente (a fase 1, abaixo) não abre mais para a Grid; a conta (`campo/visao_cliente.py`) é a mesma.

**O próprio cliente na tela (07/11/2026, o acesso dos clientes; regras em `nexus/casca/CLAUDE.md`, seção Acessos):** a
tela é `Tela.do_cliente`, a única que o setor Clientes pode ver. Com a sessão de cliente (`session["via"] == "cliente"`),
o cliente vem de `session["cliente_id"]`, NUNCA do `?cliente=` (o de outro é ignorado), sem a escolha, sem o detalhe
técnico dos erros e com a pergunta na voz dele. Mexeu na tela: o que aparece aqui o cliente vê (nada de nome de técnico,
custo, horas, comentário interno nem causa antes da Engenharia).

De onde veio: a sugestão "Visão do cliente" (Início → Sugestões, 04/11/2026, com o mockup). O Levi decidiu a **fase 1**
("Sim, fase 1"; "cuida, começa e já vai cuidando"): a tela para a Grid (COS, PCM e Performance), com o login de hoje, em
Usinas 360° › Visão do cliente (`/t/campo/cliente`), para responder o cliente em segundos, sem abrir cinco telas. A fase 2
(o cliente entra com o login dele e vê a mesma síntese, só do `cliente_id` dele) e a fase 3 (a equipe saiu da base, a
hora prevista de chegada, pelo App) estão FORA.

- **O recorte é o `cliente_id` da usina** (o cadastro do Nexus): "contrato" não existe como entidade, e a fase 2 filtra
  pelo mesmo campo. A conta é feita por cliente, no servidor, e já sai **sem o que é interno**: nada de nome ou telefone
  de técnico, custo, horas, comentário interno da OS nem causa de falha (a plataforma diz o sintoma, não a causa). O teste
  `test_a_sintese_nao_leva_nada_interno` trava as chaves que saem. O lugar da usina é só a cidade, **sem o nome da
  equipe**: o PCM avisou (05/11/2026) que ele pode ser o de uma pessoa (`test_o_nome_da_equipe_nao_sai`).
- **Nenhuma conta nova; cada número é o da tela dona**:
  - Status: o tempo real da plataforma (`/api/entrada/tempo-real`) pela ponte SÓ DE LEITURA (`ler_tempo_real`, guardado
    2 min): a plataforma serve o que já montou e não fala com a API PV (a SunOp é paga). A resposta sem o
    `X-Nexus-Leitura-Ok: 1` não vale. A leitura é uma só para a Visão do cliente, o App e o Nexus Pocket: por isso espera 20 s,
    e não 150 (a plataforma presa prendia os três), e devolve também o `fonte_id` e o `strings_ts` (a hora da cor; 27/12/2026). Usina que o
    tempo real não traz é "Sem leitura", nunca parada; a da SunOp pausada (`fonte_pausada`; 27/12/2026) também, e não "Sem
    comunicação", que o cliente leria como defeito dele. À noite a plataforma manda status ok com a causa "Sem sol (fora da
    janela solar)": aqui fica "Sem sol", nunca "Gerando" (na bancada às 18:15, as 10 usinas da Athon). A última leitura de
    outro dia leva a data ("04/11 22:43"; sem ela, parecia de hoje).
    A RenoGrid (SolarEdge) manda a hora em UTC, com "Z" no fim: o `ler_tempo_real` a põe em Brasília para todas as telas.
  - Performance do mês: o Gerencial, a mesma linha da Visão do responsável (`meta.prod_kwh` e `meta_kwh`). O do cliente é
    a **soma** da geração sobre a soma da meta, não a média dos % (a usina grande pesa mais).
  - Chamados de equipamento (desde 16/12/2026; até lá eram os chamados na distribuidora, do Andamento da Ronda COS):
    os chamados de garantia em andamento das usinas do cliente, do quadro de Garantias (`campo/chamados_do_cliente.py`),
    e quantos com o fabricante. Os concluídos saíram do Comando em 22/12/2026 (estão na tela Chamados). Ver "O Modo
    cliente sem setores" e "O Comando com o mapa de bolinhas".
  - OS em aberto (o nome desde 16/12/2026; era "Ordens de serviço"): `fato_tarefa_os` pela régua do quadro "OS e manutenção" da Visão (`manutencao.tarefas_por_usina`): fora o
    backoffice, o Teste, a zeladoria e as OS de chamado. O número é o que **ainda vai ser feito** (a fazer + em
    execução); a concluída que espera a conferência da Grid fica à parte, porque na bancada a Athon tinha 382 de 422 em
    conferência: o número do cliente não pode ser a nossa fila de aprovação.
  - Próxima visita (só a coluna da tabela e o detalhe desde 16/12/2026; o número de cima saiu): a programação do PCM (`fato_programacao`, a semana corrente e a próxima), o bloco não finalizado
    mais cedo de hoje em diante; de hoje, só o que ainda vai começar (o bloco das 09:00 visto às 18:00 já foi feito ou
    está em execução, não é "a próxima"). O código de plano do PCM ("MPA") vira "preventiva (MPA)".
- **Fonte que não respondeu = "sem leitura", nunca 0**, com o aviso amarelo no topo dizendo qual; o resto da tela vale.
  No PC o Andamento não está ligado (os chamados ficam "sem leitura"); no servidor está.
- A ordem da tabela: quem pede atenção primeiro (parada, sem comunicação, com perda, sem leitura; depois mais chamados,
  pior %, mais OS a fazer). As sem pendência (gerando ou sem sol, sem chamado, sem OS a fazer e % ≥ 90) ficam dobradas
  em "+ N usinas sem pendência". A cor da performance é a régua do Gerencial: ≥ 97% verde, ≥ 90% amarelo, abaixo vermelho.
- No menu, logo depois das Ocorrências (a Visão do responsável e as Ocorrências ficam juntas, regra do teste delas). Sem
  o cadastro (o banco fora), a tela abre com o aviso, como as outras do Campo, nunca o erro 500.
- Acesso: a tela é `campo/cliente` em Base › Acessos; tela nova nasce fechada para os setores (só o administrador vê) e
  quem libera para COS, PCM e Performance é o Levi.

Prova (05/11/2026): `tests/test_campo_visao_cliente_0511.py` (13 testes; e 11 quebras de propósito na conta, todas pegas:
média no lugar da soma, sem sol vira gerando, sem leitura vira zero, chamado leva tudo, ordem invertida, dispensado
entra, visita já feita conta, OS de chamado entra, visita de hoje que já passou, tipo sem normalizar, conferência conta
como aberta) e a bancada só leitura com o banco real e o tempo real de produção: a Thopen (81 usinas, 80 com o status
igual ao da Entrada; a que a Entrada não trouxe, "Sem leitura") e a Athon (10 usinas, 101,4%), a 1440 px e a 375 px (a
tabela desliza dentro do quadro; a página não rola de lado).

**O detalhe da usina** (a entrega 2, 05/11/2026, como no mockup): o painel ao lado da tabela (a partir de 1280 px; abaixo
dela na tela estreita, e a página desce até ele sem ficar sob o topo fixo). Abre na primeira usina que pede atenção; o
clique na linha troca o painel sem recarregar e o endereço guarda a escolha (`&usina=`, que só vale para usina DESTE
cliente; a de outro cliente volta para a primeira). Todos os painéis vêm na página (escondidos), da mesma conta: nenhuma
leitura a mais por clique. O painel tem:
- o status e a última leitura do monitoramento; as **paradas abertas** (as OS de parada da disponibilidade, a mesma
  fonte da faixa "Parada agora" da Visão: o escopo, desde quando, o tipo e a OS; sem o código do ativo); a próxima visita;
- **Hoje**, a linha do dia, só com o que a fonte guarda COM HORA: a parada que começou hoje, o chamado aberto na
  distribuidora (o envio; sem envio, quando foi registrado) e o protocolo, os blocos de hoje da programação (um por hora e
  tipo, com a situação pelas tarefas do bloco: em execução, feita, pausada, **não iniciada** quando a hora passou sem
  começar, ou programada; na bancada da Athon, às 18:50, o bloco das 09:00 dizia "programada"). A OS aberta hoje vai no
  fim com "hoje" (o fato das OS guarda o dia, não a hora), e a que já está em conferência diz "aberta e concluída" (na
  bancada, duas OS de religamento abertas no dia já estavam concluídas);
- (até 16/12/2026; desde então, os chamados de equipamento, ver "O Modo cliente sem setores") os chamados na
  distribuidora de 30 dias, com o protocolo (ou "sem protocolo ainda"), a distribuidora, a UC, quando
  abriu e a situação. **Um protocolo de várias UCs é um item só, com as UCs** (`chamados_agrupados`), e na linha do dia
  uma linha só com "· N UCs": em produção (05/11/2026, Mandaguaçu) a COPEL deu um protocolo para as 4 UCs e o painel
  repetia a mesma linha 4 vezes. A contagem da tabela e do topo segue por chamado, como a tela Acionamentos;
- as OS a fazer com a situação, e a contagem das concluídas em conferência.

Defeito achado e corrigido na entrega 2: o instante do Andamento vem com fuso, e a ordem dos chamados usava o
`datetime.min` sem fuso: um chamado sem `criado_em` derrubava a leitura inteira dos chamados ("sem leitura" na tela).

Prova da entrega 2 (05/11/2026): 23 testes no mesmo arquivo e 21 quebras de propósito, todas pegas (as 12 da entrega 1,
com a equipe de volta ao lugar, e 9 do detalhe: parada, chamado e protocolo de outro dia no dia, o envio ignorado, o
bloco que passou como programada, a OS concluída como só aberta, o bloco "feita" com uma tarefa só, o código do ativo e
a ordem sem fuso); a bancada com o banco real a 1440 px (a tabela de 6 colunas cabe ao lado do painel: 711 px por
dentro do quadro) e a 375 px (sem rolagem de lado; o clique desce ao painel).

### O Modo cliente sem setores e com os números no desenho das Garantias (16/12/2026)

Levi, olhando o Modo cliente da Athon: "eu também não quero que a gente se apegue à divisão de setores [...] A gente vai
mostrar tudo como se fosse uma sessão só"; "os KPIs, eu quero que eles sejam mais diretos. Estilo ali, garantias do setor
de chamados"; "eu tô vendo vários KPIs com estilo diferente, padroniza"; "o nome da usina está repetindo 2 vezes, Capitão
Poço, aí embaixo tem Capitão Poço /PA". O esboço aprovado é local (`docs/mockups/modo-cliente-16-12/` do Projeto API PV).

- **O menu** (`casca._vista_cliente`): cada tela do cliente é um item, na ordem das torres, com o ícone próprio
  (`_ICONE_DO_CLIENTE`); não há mais grupo por setor (Segurança, PCM).
- **Os números** (`.vc-numeros > .vc-num`, em `static/campo.css`): uma faixa só, com divisória, rótulo em caixa alta,
  o número e a nota ao lado — o desenho do topo das Garantias (OS Creator `chamados.css`; a cópia do Nexus é a
  `.kb-kpis`). As seis telas do cliente usam a mesma marcação; o ícone de cada número saiu (escondido no CSS).
- **O Comando**: a usina aparece uma vez, com a UF ao lado (`uf()` em `cliente.html`); a cidade saiu, porque o nome da
  usina já é o da cidade.
- **Os chamados de equipamento** (16/12/2026, Levi: "Troca os chamados na distribuidora por chamados mesmo, chamados em
  equipamentos. E eu quero também uma parte só de chamados para o cliente [...] Na parte de chamados a gente colocou um
  relatório novo, onde ao clicar na usina já aparece todo o histórico de status, comentários. Tenta trazer um pouco
  dessa visão para o cliente"), `campo/chamados_do_cliente.py`:
  - **a fonte** é a cópia do quadro de Garantias que o OS Creator guarda (a TODOS do `rotas_acomp`, a mesma do Início
    do setor Chamados), remontada pela função da tela (`acomp_web.montar_quadro`) com as observações do banco. Nada vai
    ao Fracttal. Sem a cópia (ninguém abriu Garantias desde que o servidor subiu), "sem leitura" com o aviso, nunca 0;
  - **a usina** do cartão: o cartão traz a usina CURTA do Fracttal ("Timon 1"), que não é o nome do cadastro ("Timon
    100"). Liga pelo nome inteiro do Fracttal ("Athon - Timon 1 - MA", o de-para "Fracttal · Classificação 1"), que vem
    do catálogo de ativos (`ativos_central.atual().por_codigo`) pelo código do ativo do cartão; sem ele, pelo "Cliente -
    Usina" e pelo nome curto. O cliente só vê os cartões que ligaram a usina DELE. **Desde 22/12/2026 a primeira ligação
    é pelo número da OS** (`usinas_por_os`, o fato `nexus_chamados · fato_chamado`); o nome só vale para a OS nova demais
    para estar no fato;
  - **no Comando**: o número "Chamados de equipamento" (em andamento e com o fabricante), a coluna
    Chamados e o detalhe da usina (OS, equipamento, fornecedor, há quantos dias, status), que leva à tela com o histórico
    daquele chamado aberto (`/t/campo/chamados?os=`). Os chamados na distribuidora saíram do Comando do cliente (o
    `chamados` vazio; a conta do Andamento segue no código, para a Grid);
  - **a tela Chamados** (`/t/campo/chamados`, `campo/chamados_cliente.html`, só do cliente): o conteúdo do relatório que
    a analista manda por e-mail (`relatorio_chamados.dados`). **Desde 29/12/2026 é um dashboard no molde das Rondas dele**
    (Levi: "Quero uma visão de chamados parecido com o de rondas"), montado por `chamados_do_cliente.mural`:
    - os números: em andamento, que se abre em quem está com o chamado (`QUEM`; os três de sempre aparecem com 0, "Em
      espera" e "Recebidos" só com chamado), e os concluídos em 90 dias. Eles fecham com a lista e **nunca olham o
      filtro**, porque são o filtro (`?ver=fim`, `?com=`, `?faixa=`, no próprio endereço: o portão do cliente só abre ele);
    - a lista, do mais antigo ao mais novo (nos concluídos, do mais novo ao mais antigo); o quadro "Com quem × dias em
      aberto" (`FAIXAS`, até 30, 60, 90 e mais), com o contorno no que espera o cliente; e as últimas atualizações. Com até
      três chamados o lado some: a lista já diz tudo;
    - o clique abre a **barra lateral das Rondas** com o ticket do fornecedor, a OS de campo e a inspeção (que abrem o card
      da OS) e o histórico **em ordem crescente**. O conteúdo já vem na página, num `<template id="cli-ch-<os>">`
      (`data-detalhe="#..."` no `_ronda_gaveta.html`): abre na hora e não pede nada ao servidor;
    - `?os=` (do Comando) vence os filtros e abre a barra daquele chamado, na chegada só (`data-rg-abrir`).
    Sem o responsável interno. A usina sai com o nome do cadastro. Prova: `tests/test_clientes_chamados_mural_29_12.py`. **Abre junto com o Comando** (Levi, 16/12/2026: "Também não incluiu a parte de chamados. Tem que
    incluir"): `setor_telas.JUNTO_DE_NO_CLIENTE` dá `campo/chamados` ao setor Clientes quando `campo/cliente` está
    liberado e ninguém decidiu a tela dos Chamados; desmarcar em Base › Acessos grava a decisão, e ela vale.
- **O card inteiro da OS** (16/12/2026, Levi: "ao clicar na OS deveria aparecer o card da OS, de acordo com o OS Creator
  [...] todas as informações, as subtarefas, os horários, as etiquetas, os responsáveis, quem criou, os anexos"): ver "A
  OS só leitura" abaixo. A regra de 08/11 (sem quem fez e sem comentário) mudou com este pedido.
- **As linhas por usina em colunas** (16/12/2026, Levi nos Extintores: "a usina, a quantidade de extintores e o status
  está tudo muito junto. Tem muito espaço sobrando ali no meio"): o resumo do `details.cli-us` é uma grade (usina,
  quantidade, situação, a última data) alinhada a um cabeçalho (`.cli-us-cab`), nos Extintores e no Almoxarifado; na
  tela estreita volta ao corrido.
- **O Comando, números** (16/12/2026): "OS em aberto" diz o que conta ("por concluir": programadas sem início e em
  execução; "As já concluídas não entram", porque o cliente lia "abertas" como as centenas do histórico); a "Próxima
  visita" saiu dos números ("não faz diferença alguma, já que já tem uma coluna falando a mesma coisa").
- **Ainda não feito (pedido no mesmo dia, segue no esboço):** a tela de Ocorrências no formato das Ocorrências do COS
  (Levi: "mostra como tá, que nem tá na parte de ocorrências ali do COS") e o mapa das usinas no Comando.

Prova (16/12/2026): `tests/test_clientes_chamados_os_16_12.py` (a tela Chamados só com o do cliente e o histórico; o
Comando; sem a cópia do quadro; a Grid vai à tela dona; o card montado sem o GPS e sem o link; a OS de outro cliente
custa um pedido e não abre, nem pela guarda; a tela da OS e o anexo pelo Nexus) e `test_campo_visao_cliente_0511.py`.

### O cliente olhando a tela (08/11/2026, entrega 1 das versões do cliente)

Levi: "Gostaria que tivesse um filtro de mês!" e "todas as OSs fossem clicáveis para visualização porém não terá a opção
de editar nada da OS, dessa forma sendo possível até ver sem acessar o fractall". Decidido: o mês **no topo, vale para
todas**; as telas sensíveis (Mapa de equipe, FMEA, Incidentes) ganham **versão do cliente**; a ordem é a da Operação.

- **O mês** (`setor_telas.mes_do_cliente`, o seletor do topo da casca; ver `nexus/casca/CLAUDE.md`). Na Visão do cliente
  ele muda **só a performance** (a meta do mês pelo `campo_resp.metas`); o status, os chamados, as OS e a próxima visita
  são de agora, e a tela diz isso num aviso, porque o Andamento guarda 30 dias e o retrato das OS só as abertas: mostrar
  um mês passado com eles seria inventar ("sem dado não se inventa").
- **A OS só leitura** (`/t/campo/cliente/os/<n>`). **Desde 16/12/2026, o card do OS Creator, sem nenhuma ação**
  (`campo/_os_card.html`, `static/os-card.css`, a conta em `campo/os_completa.py`). O Levi mandou o exemplo do card
  (`card-os-exemplo.html`, o guia técnico): "Esse é o estilo [...] não coloca esses botões de baixo. Fluxo, enviar para
  verificação, concluir, cancelar e abrir chamado [...] E fazer OS também em cima, tira [...] Só quero fechar, a PDF e qual
  foi a solicitação caso tenha". Saíram também o "trocar" do responsável, o "editar" das etiquetas e das notas e o
  "Incluir anexo"; o teste confere que nenhuma ação aparece. O que fica, com as regras de conta do card: o cabeçalho (OS,
  tipo, status na cor do Fracttal, PDF, Solicitação), o banner (usina, ativos, código, o "Feito" em bateria), datas do
  evento e do fim, atribuídos, quem criou, a duração ("2h 30m", do evento ao fim), a criação, as etiquetas (a cor só quando
  é hexadecimal: vai para o style), título, notas, as tarefas (a situação pela execução: Finalizada, Iniciada, Pausada,
  Não iniciada; tipo, programada, execução, tempo e técnico) com as subtarefas e a resposta, os anexos e o registro (tipo,
  classificação, criticidade). A OS pai não vem no REST e não aparece. **Os dois quadros de anexos abrem a galeria** (25/12/2026,
  OS 22051: "Eu não consigo abrir nenhum dos dois"), e o tipo do anexo sai dos primeiros bytes (`os_completa.anexo`): o
  armazenamento do Fracttal diz `binary/octet-stream` para tudo, e a foto baixava sem extensão.
  - **Abre numa janela** por cima da tela do cliente (`static/cliente-os.js`, carregado pela casca só com `vista_cliente`):
    o clique no link da OS pede a rota com `?parcial=1` (só o card) e o X, o fundo, o Esc e o Fechar voltam. Com Ctrl, o
    botão do meio ou sem JS, o link abre a página, onde o Fechar volta ao `?volta=`. A janela que não recebe o card (o
    Fracttal fora: 409; de outro cliente: 404) vai para a página, que explica.
  - **De onde vem:** o REST do Fracttal com a credencial do Nexus (`campo.fracttal.ler`, o porteiro da cota):
    `work_orders?wo_folio=` primeiro e, SÓ se a OS for de usina do cliente (o Ligador pela `groups_1_description` e o
    código, o mesmo do `fato_tarefa_os`), as subtarefas e os anexos: 3 pedidos por card, guardado 5 min por nº. A
    solicitação, da leitura das solicitações que o Nexus já faz por trás (`solicitacoes_fracttal.codigo_da_os`); a que
    ainda não foi lida fica sem o selo, nunca com um número inventado.
  - **Os anexos:** o REST liga todo anexo à tarefa; o da subtarefa é o que tem o nome dela (os 60 primeiros caracteres,
    a regra da Verificação de OS) e aparece dentro dela; os outros ficam em "Anexos da OS". O link assinado (vale 24 h)
    não vai ao navegador: passa pelo Nexus (`/anexo/<i>`; imagem e PDF abrem na aba, o resto baixa). A localização (a
    subtarefa do tipo Localização e o GPS que o App grava na descrição da foto) não vira texto.
  - **O PDF** (`/pdf`) é o do OS Creator (`os_web/os_pdf.py`), montado com o que o card leu, sem a seção dos Recursos
    (traz custo; `m["recursos"] = False`, o PDF da Grid segue igual) e com as fotos baixadas pelo Nexus (60 s; a que
    passar sai "não veio"). O botão diz "Gerando o PDF..." até ele chegar.
  - Sem o Fracttal agora, o MESMO card (janela e página) com o retrato `fato_tarefa_os` (`campo/os_do_cliente.py` →
    `os_completa.do_banco`, `c.resumo`): usina, ativos, situação de cada um, abertura, programação e conclusão, o aviso
    de que o resto não carregou e sem o PDF. O cartão antigo de 08/11 saiu (Levi, 16/12/2026: "essa tela ridícula aqui
    de feia"). OS de usina de outro cliente ou inexistente = 404 "não achamos", também no desenho do card. `?volta=` só aceita `/t/...`. Toda OS que o cliente vê
    numa tela linka para cá.
- **Rondas** (`campo/versao_cliente.rondas` e `.mural`, `campo/rondas_cliente.html`; a tela `rondas` tem `do_cliente=True`):
  **o Dashboard do Mural desde 29/12/2026** (Levi: "Gostei desse mural viu, bota essa visão para o cliente, sem o
  kanban"). Os números que fecham e filtram, a lista por prioridade, a sujidade × vegetação e as sem ronda no mês, só das
  usinas dele. Antes era uma linha por usina, com 5.400 px de altura no maior cliente.
  - **A conta é a do Mural da Grid** (`mural_rondas.montar`, a mesma cobertura e a mesma leitura de sujidade e vegetação):
    o número que o cliente vê é o que a Grid vê no Mural filtrado por ele. `versao_cliente.mural` devolve uma lista FECHADA
    de campos: o Mural traz supervisor, técnico, equipe e última OS, e nada disso é do cliente. Campo novo na tela dele
    entra ali, de propósito.
  - **Os números e a matriz são as macros do `_rondas_mural.html`**; a lista é do `_rondas_usinas.html` (a das Rondas do técnico, desde 29/12), porque a da Grid
    leva à página da usina (`/t/campo/rondas/usina/...`, 403 para ele). Mudou o Mural da Grid, abra a tela do cliente.
  - **A linha** traz as luvas isolantes, as observações (vala e sensores sujos) e a OS da última ronda, e abre a barra
    lateral dela (22/12/2026, ver "Os nove pedidos"), em `/t/campo/cliente/ronda/...`, que o portão só abre com as Rondas
    marcadas. O checklist é o da OS (`visao.resposta_da_ronda`); sem ele a célula é "—", nunca um nível inventado.
  - **O mês do topo** vale só para a frase ao lado do título ("N rondas em dezembro, em X de Y usinas"), que é o
    número do cartão do Início; o resto é de hoje, e o "!" diz isso.
  - **Até três usinas** (7 dos 17 clientes): só os números e a lista; a matriz seria um quadro de zeros. **Cliente sem
    ronda cobrada** (a E1): só as rondas feitas, sem números, atraso nem índice. Leitura que falhou: o aviso, sem zeros.
  - Fora: Kanban, supervisor, técnico, nota de qualidade, duração, clientes, planilha e a cobrança.
  - **Conferido em 29/12/2026** com o banco real, nos 17 clientes: em dia + nunca + atrasadas = as linhas da lista, as três
    faixas = as atrasadas, e a matriz = as usinas lidas. Prova: `tests/test_clientes_rondas_mural_29_12.py`.

Prova: `tests/test_clientes_acesso.py` (o cartão da OS 901 abre e o da 902, de outro cliente, dá 404; o mês escolhido
no topo; as Rondas só das usinas dele e a sub-rota 403) e a prévia local na porta 5215.

**Entrega 2 (10/11/2026, Levi pelo Scrum master: "pode dar o cartão verde para a visão do cliente").** Quatro telas de
outras torres ganharam `do_cliente=True` e a versão do cliente, todas com a conta em `campo/versao_cliente.py` (funções
puras, que recebem o dado já lido da tela da Grid) e a mesma regra: a usina vem da sessão, só leitura, sem nome de
pessoa, custo, horas nem comentário interno; tudo montado no servidor, porque o portão do cliente só abre o endereço
exato da tela (as sub-rotas que o JS das telas da Grid busca dão 403).

- **Quadro da semana** (`/t/pcm/quadro`, `pcm/quadro_cliente.html`, `versao_cliente.quadro`): as OS que a programação
  publicada pôs no mês do topo, por usina e por OS (data, tipo, nº de tarefas, situação). **Desde 16/12/2026 a tela é
  o Kanban do PCM** (Levi: "Quadro da semana eu quero conforme tá no PCM, como Kanban. E aí a pessoa pode filtrar a
  usina"; `versao_cliente.kanban`): uma coluna por dia (sábado e domingo só com cartão), um cartão por OS no dia com a
  situação no selo do Quadro (`q-st--`), o tipo, a usina e o título da primeira tarefa sem o "[Cliente] - "; a semana
  pelo `?semana=<segunda ISO>` entre as publicadas que tocam o mês do topo (padrão: a de hoje), e o filtro da usina
  digitável, no navegador. **Desde 02/01/2027, também Por cluster** (`versao_cliente.por_cluster`, o seletor ao lado da
  semana; padrão Semana): um bloco por cluster, Manhã, Tarde e Noite por dia, um cartão por OS no turno, na ordem em que a
  equipe faz e contada só entre as OS dele. Entram, só nessa visão, o nome do cluster, o turno, a ordem e o nível (P0 a
  P3); responsável, técnico, horas, RPN, observação, motivo e o que não coube seguem de fora
  (`tests/test_quadro_cluster_responsavel_e_cliente.py`). Os números de cima seguem os do mês (`quadro`), mais o total da semana mostrada. A usina da linha do
  `banco_dados.json` ("Thopen - Altair 1 - SP") liga pelo `campo.responsaveis.Nomes` (a ligação da Visão do cliente).
  A tarefa que rolou de semana conta uma vez, com o estado da mais nova. O arquivo guarda só **4 semanas**: o mês com
  dia útil antes da mais antiga leva o aviso "a programação guarda as semanas a partir de ...". Medido em 10/11/2026 com
  o arquivo real: 127 dos 138 nomes ligam; os que não ligam (Colíder 1 e 2 da RenoGrid, Pharmas da Thopen, Apolo, E1,
  Qair) somem do cliente até ganharem de-para no Nexus.
- **Extintores** (`/t/hseq/extintores`, `hseq/extintores_cliente.html`, `versao_cliente.extintores`): os extintores de
  cada usina (local, classe, peso, validades, última conferência, a situação e o status da TST de agora). O mês conta as
  conferências feitas nele e as validades que vencem nele (o livro guarda só a última conferência de cada extintor).
  Fora: quem conferiu, técnicos, responsável, a informação do técnico, fotos, relatórios, não reconhecidos e botões.
- **EPI e EPC**: deixou de ser tela do cliente em 22/12/2026 (Levi: "EPI e EPC pode entrar na parte de rondas com o sim
  ou não direto!"). As luvas isolantes são uma coluna das Rondas e um dado da barra lateral de cada ronda, pelo
  `por_ronda` de `hseq.epi.luvas`. O endereço antigo dá 403 ao cliente.
- **Almoxarifado** (`/t/pcm/pecas`, `pcm/almoxarifado_cliente.html`, `versao_cliente.almoxarifado`): o saldo de agora
  das peças no almoxarifado de cada usina (1 almoxarifado = 1 usina no Fracttal) e as saídas lançadas nas OS no mês.
  Fora: custo, valor, criticidade, curva, avariadas, recusas e o inventário.
- **Laudos MPS/MPA** (Engenharia) ficou fora: a tela é só o lugar reservado da casca, sem rota nem dado de laudo (o
  `engenharia.json` é a Confiabilidade). Fazer a versão do cliente pede antes a tela da Grid e a fonte (decisão do Levi).

Prova: `tests/test_clientes_versoes_entrega2.py` (a conta de cada uma, a tela logado como cliente sem os campos da Grid
e as sub-rotas 403) e a prévia local na porta 5216.

### Os nove pedidos do Modo cliente (22/12/2026)

Levi, com a foto do menu da Apolo. O esboço aprovado é local (`docs/mockups/modo-cliente-22-12/` do Projeto API PV).

- **Ocorrências** (`/t/cos/normalizacoes`, `cos/ocorrencias_cliente.html`, `versao_cliente.ocorrencias`): o formato da tela
  do COS, com as em andamento no alto. Abre junto com o Comando (`setor_telas.JUNTO_DE_NO_CLIENTE`) até alguém decidir em
  Base > Acessos. Sem operador, técnico, texto do turno, conferência nem CSV; o aviso de fonte fora não diz qual cliente.
  - **A ligação** é `versao_cliente.usina_do_cos`: o código do cadastro e, sem ele, o item-raiz da usina no catálogo do
    Fracttal. **O caso que criou a regra:** as 4 usinas da Apolo não têm código no cadastro (21 das mobilizadas não têm), e a
    tela dizia "nenhuma ocorrência" com 41 no banco. Usa a DESCRIÇÃO do item-raiz: a `usina` dele sai do fim do código, que
    dois clientes repetem (`E1EN-PCN100` e `THPN-PCN100`). A descrição traz o endereço da usina atrás do nome, e o corte é o
    do catálogo (`ativos_foto._nome_no_caminho`); sem ele nenhuma ligava por aqui (27/12/2026: 140 das 210 usinas; com ele, 206).
  - A usina que não liga por nenhum dos dois sai pelo nome em "Sem leitura das ocorrências", nunca como sem ocorrência. O mesmo vale
    para o cliente de quem o COS nunca registrou nada (27/12/2026): ligar pelo Fracttal não quer dizer que o COS acompanha. O cartão do Início dele diz o mesmo, e não "0 em andamento".
- **Comando:** todas as usinas numa tabela só, quem precisa de atenção primeiro; e o **mapa** (`static/cliente-mapa.js`,
  `inicio_cliente.mapa`; desde 23/12/2026 mora no Início do cliente), com a posição já no plano do desenho, nunca a latitude e a longitude. A usina sem coordenada, ou com
  a de outro estado (a Goytacazes 1, do RJ, tem no cadastro uma do Ceará: 1 de 175), fica fora do desenho e é dita embaixo.
  A leitura que falhou não diz mais "não há usina ligada ao seu acesso".
- **Chamados:** o clique na linha abre os comentários, do mais antigo ao mais novo; o número da OS abre o card.
- **Rondas:** o clique na usina abre a barra lateral das Rondas da Grid (`_ronda_gaveta.html` com `do_cliente`), com o
  checklist, as luvas, as fotos e as outras rondas da usina. Rotas `/cliente/ronda/<usina>/<chave>` (e `/fotos`,
  `/foto/<i>`): a usina é conferida contra a sessão, a chave é opaca, e a capa da ronda não vai, porque a descrição dela
  traz a nota de qualidade, que avalia o técnico.
- **Almoxarifado e Extintores:** Excel e PDF de cada usina (`campo/cliente_relatorio.py`, `?formato=xlsx|pdf` na própria
  tela, que é o endereço que o portão abre). A letra do PDF só tem o cp1252: o "CO₂" da classe vai como "CO2".
- **Menu lateral:** fundo discreto no item aberto (o Levi recusou o desenho de placa solar e escolheu este).

Prova: `tests/test_clientes_nove_pedidos_22_12.py`.

### A disponibilidade e os filtros das Ocorrências do cliente (22/12/2026)

Levi, no mesmo dia: "traz um gráfico de disponibilidade. Uma coluna de disponibilidade. Em ocorrências, aí traz o gráfico
da disponibilidade, baseado nas ocorrências"; "quero mais filtros"; "que seja possível exportar para Excel".

- **A conta** (`campo/disponibilidade_cliente.py`) é a do relatório de KPIs (`comando/relatorio_kpi`), só que com as
  ocorrências abertas dentro: horas de sol (Thopen 7h30 às 17h30, os outros 6h às 18h) menos as paradas, pesadas pela
  potência do que parou, sem a falha da distribuidora, até ontem. Medida em nov/2026: 118 de 134 usinas iguais ao livro dos
  KPIs (0,1 ponto) e 114 de 134 a 1 ponto do Gerencial; onde difere do livro, bate com o Gerencial.
- **O peso.** A usina que junta plantas da planilha (Ipixuna 1 e 2, Santarém 1 e 2) soma a potência de todas; com a 1ª só, o
  inversor pesava o dobro (o relatório ainda tem isso). A cabine que a `Equipamentos` não traz é a soma dos inversores dela,
  e o "Inversor 2" de quem não numera por cabine é o 1.2 do COS (Aparecida 3). A parada que continua sem potência fica fora
  da conta, e quantas são só a Grid lê, no Modo cliente: quem completa o cadastro é ela.
- **O Comando** mostra o número do relatório emitido, quando o mês tem um; sem ele, o das ocorrências (de outubro/2026 em
  diante) e, antes, o livro dos KPIs. **O gráfico das Ocorrências é sempre calculado** e diz isso no mês emitido: em
  out/2026, 65 de 131 usinas diferem mais de 1 ponto do emitido.
- **A tela** (`static/cliente-ocorrencias.js`): os filtros são da página, e a regra é a mesma do servidor
  (`versao_cliente.filtrar_ocorrencias`, que faz o Excel): mudou uma, muda a outra. O filtro da usina vale também para o
  gráfico; os outros, só para a lista.
- **O gráfico abre por usina**, da pior para a melhor, e o clique numa delas mostra os dias, com o valor em todos (Levi: "se
  a pessoa clica na usina aí sim aparece por dia"). O clique É o filtro da usina: a lista, os números e o Excel vão junto, e
  por isso o filtro tem também a usina sem ocorrência no mês. O clique num dia mostra as ocorrências abertas nele.
- **A cor do gráfico** é um verde da marca escurecido (`--cli-disp-pronta`), que se separa do vermelho para quem tem
  daltonismo. A régua do Gerencial (99% e 80%) pintava o mês inteiro de âmbar na média de 90 usinas.
- **A usina em operação assistida** (todas as ocorrências com `fora_do_escopo_oem`) fica sem número, e a tela diz o nome
  dela. O caso: a Nova Iguaçu saía com 100% num mês com 10 dias desligada. O relatório também não dá número a ela.
- **A ocorrência do grupo Pharmas** (`THPN-PHS100`, que não é usina no cadastro) vale para as Pharmas 2, 3 e 4.
- **Número da OS** (`.vc-os`) em verde Grid, sem sublinhado, em todas as telas do cliente; **tabelas centralizadas**, menos a
  coluna Usina das Ocorrências.

Prova: `tests/test_clientes_disponibilidade_22_12.py`.

### O Comando com o mapa de bolinhas, os chamados pelo banco e o celular (22/12/2026)

(Desde 23/12/2026 o mapa está no Início do cliente, abaixo, e não no Comando.)

Levi, na mesma tarde, com a foto do Comando da Thopen: "as bolinhas, coloca ali que nem tá no mapa do COS"; "esses KPIs
também dá para reduzir [...] essa parte de concluída. Eu não vejo necessidade de aparecer"; "Chamados é muito importante";
"tem que ser responsivo e quero um botão de 'visualizar como celular' para administradores".

- **Mapa** (`static/cliente-mapa.js`): uma bolinha por usina, com o desenho do monitoramento do COS (losango vermelho =
  parada, anel âmbar com aviso = sem comunicação ou com perda, anel verde = gerando, cinza = sem leitura), sobre os
  estados no estilo que ele aprovou. As que caem no mesmo lugar se afastam em espiral, com um fio até o lugar de verdade
  (`afastar`). O nome das paradas e da escolhida aparece sempre; o das outras, com o zoom, ou todos em até 15 usinas
  (`nomes`). Passar o mouse diz usina, situação e performance; clicar abre o detalhe; Tab e setas andam pelas usinas.
- **Números:** quatro, numa faixa baixa: status, performance, chamados em andamento e OS em aberto. Sem concluído.
- **Chamados não somem mais calados.** Dois buracos achados na conferência de 22/12: (1) sem o catálogo de ativos na
  memória, o cartão ligava só pelo nome, e só 88 de 160 da Thopen e 0 de 76 da Athon achavam a usina, sem aviso nenhum:
  agora liga pelo número da OS, no fato; (2) sem a cópia do quadro de Garantias a tela dizia "sem leitura", com os cartões
  no banco: agora vêm do fato (`_do_banco`), e a tela avisa quando os comentários antigos não vieram.
  - Conta de conferência (22/12, no fato): Thopen 157 em andamento em 46 usinas, Athon 72, Renogrid 29.
- **Celular** (`static/cliente-celular.js`, o fim do `campo.css`): até 820 px a linha de toda tabela do cliente vira um
  cartão (`.cli-cartoes`), com o nome da coluna em cima de cada campo, lido do cabeçalho; o campo vazio não ocupa lugar
  (menos no Comando). Tabela nova do cliente nasce com `class="cli-cartoes ..."` e a regra de quem é o título e o selo
  (o teste recusa a tabela sem a classe). As Ocorrências e os Chamados abrem de 30 em 30, com o "Mostrar mais".
  - O detalhe da usina abre por cima da lista, com o "Voltar às usinas", que é também o voltar do aparelho.
  - O Quadro da semana mostra um dia por vez, começando no de hoje.
- **Visualizar como celular** (`static/ver-celular.js`): só o administrador no Modo cliente. A tela em que ele está, de
  verdade, num aparelho de 390 por 844. O Nexus nunca fica em moldura (o `base.html` toma a janela); a exceção é a moldura
  de nome `nexus-celular` e da mesma origem. Lá dentro (`data-celular`) somem os botões que o cliente não tem.
- **A OS que não carregou** (sem o Fracttal e sem o retrato no banco) diz isso, e não "Não achamos esta OS".

Prova: `tests/test_clientes_celular_mapa_22_12.py`; medido a 390, 768, 1440 e 1690 px nos dois temas: nenhuma tela do
cliente passa da largura.

### O Início do cliente (23/12/2026)

Levi: "eu quero que abra com a visão do mapa que tem comando [...] quando estiver carregando, aparece o logo da grid. E aí vai
carregar esse mapa. E sabe esses botões laterais? [...] Ele vai aparecer como cartões suspensos [...] assim que a pessoa clica
[...] a barra lateral, ela se forma"; "o mapa da usina e as informações ali do cliente"; vendo o esboço: "tudo assim que tá
contando ali tem que aparecer no mapa [...] só tem que aparecer as que estão em operação, claro. De acordo com o registro
mestre"; "seria interessante ficar fixo ali, do lado esquerdo"; "gostei do jeito que ficou". O esboço é local
(`docs/mockups/cliente-inicio-23-12/` do Projeto API PV; tem dado de verdade, nunca commitar).

- **Onde mora:** o `/` do cliente (`casca.inicio` → `cliente_tela.pagina_do_inicio`, `campo/inicio_cliente.html`,
  `static/cliente-inicio.css` e `.js`). A página abre na hora, sem número; os números vêm de `/t/campo/cliente/inicio`
  (`campo/inicio_cliente.py`), guardados 1 min por cliente, mês e telas, e a volta ao Início já nasce com a cópia. Vale
  enquanto o cliente tem o Comando (`setor_telas.tem_inicio_do_cliente`). **O mapa saiu do Comando**, que no
  mesmo dia passou a se chamar **Minhas usinas** (Levi: "Troca o nome. Comando por minhas usinas"): o nome está em
  `casca._vista_cliente` (o menu e o cartão do Início) e no alto de `campo/cliente.html`.
- **Nenhuma conta nova:** o número do cartão sai da função que a tela dele usa (`ocorrencias_do_cliente`, `rondas_do_cliente`,
  `quadro_do_cliente`, `almoxarifado.do_cliente`, `extintores_do_cliente`): o cartão e a tela nunca discordam. Tela nova do
  cliente ganha a conta em `inicio_cliente.CARTOES`; sem ela o cartão aparece sem número.
- **Toda usina contada está no mapa**, com um desenho por situação (parada, com perda, sem comunicação, gerando, sem leitura),
  e o clique na situação mostra quais. A que não tem posição no cadastro é dita pelo nome. **O caso:** a Ibipeba, mobilizada
  em 01/12/2026 e ainda sem monitoramento, fica "sem leitura", nunca parada; o Levi viu e deixou assim.
- **O movimento é todo `element.animate`**: o Windows dele está sem animação, e o `nexus.css` zera `transition` e `animation`
  nesse modo. A abertura inteira (símbolo, logo, mapa) só na 1ª vez de cada acesso (`sessionStorage`); tecla ou clique pula.
- **O cartão vira o item do menu:** os cartões voam até os lugares medidos do menu de verdade, a página é pedida no meio do
  voo e o "Carregando" (`cliente-casca.js`, no `base.html`) segura a tela até a próxima pintar. O caminho de volta desfaz.
  - **Sem `speculationrules`:** o navegador espera só 1 s pela página adiantada e depois a pede outra vez (medido); a tela
    lenta era montada duas vezes no servidor.
- **O painel nunca encosta nos cartões** (`caber`): em tela baixa os nomes embaixo de cada situação abrem no clique e, se
  ainda não couber, o painel aperta. O caso: a Athon, 10 usinas, a 1366 por 650.
- **Tema claro:** o topo continua navy (regra da casa) e por isso fica opaco; no escuro ele é transparente sobre o mapa.

Prova: `tests/test_clientes_inicio_23_12.py`; no navegador, com o Windows sem animação, a Apolo, a Athon e a Thopen de 390 a
1905 px, nos dois temas: abertura, situações, ida, volta, o Voltar, leitura lenta, leitura que falha e menu recolhido.

## Mapa de equipe (08/11/2026)

**O que é e quem pediu.** Ver onde está cada técnico que tem o Nexus Field e abrir a rota dele até uma usina. Pedido do
Levi em 08/11/2026 (a ideia estava na fila desde 21/10): "identificar onde o técnico está e qual seria a melhor rota
para ele, claro que vamos avisar que estamos pegando esses dados e será tudo respeitado, mas essa informação é
essencial", e só dentro da LGPD. A coleta é da casca Android (repositório do Nexus Field; desenho em
`docs/superpowers/specs/2026-11-08-mapa-de-equipe-design.md` de lá); o dado vem para cá e a tela é o **Mapa de equipe**
(`/t/campo/equipe`), na Usinas 360°. O plano está em
`docs/superpowers/plans/2026-11-08-mapa-de-equipe.md`.

**Estado:** no ar desde 08/11/2026 (Nexus `36b19a9`), gravação ligada no servidor em 09/11/2026. **Desde 17/11/2026 a
coleta vale para quem instalou o app** (Levi: "Quero que os técnicos que apareçam no mapa sejam os mesmos que instalaram o
app e não só os que botei no piloto!").
- **Coletados** (`aparelhos.coletados`, `servico.coletados`): o piloto, mais quem tem o app, menos quem o administrador
  tirou (a última decisão dele é sair, `piloto_fora`); depois, a mesma conferência de técnico de campo ativo.
- **"Tem o app"** são três fontes:
  - a chave do aparelho ativa;
  - o próprio pedido da chave, quando vem de dentro do Nexus Field (o `app` `NexusField/...` no corpo;
    `coleta_vale(..., pelo_app=True)`, 26/11/2026). Caso que criou: o livro do App só sai de hora em hora, e quem
    instalava e abria pela primeira vez recebia `coleta: false`; a casca só pergunta de novo 6 h depois, e sem a chave
    não vinham o termo, a trava nem a coleta (cinco técnicos assim em 26/11). O Levi: "a gente não está mais no modo
    piloto [...] Tem que receber a chave, né?";
  - o livro do App `aparelhos_nexus_field_app_campo · Aparelhos` (`campo/field_aparelhos.py`, o mesmo da coluna Nexus
    Field de Base > Acessos), casado pelo código do e-mail de cada ficha (`_ler_com_app`, cópia de 5 min).
- Sem o livro do App (fora ou sem a `NEXUS_PESSOA_HMAC`), vale o piloto e as chaves: a coleta nunca para por isso.
- O registro do celular usa a mesma regra: quem abre o Nexus Field ganha a chave e a coleta já na primeira abertura.
- **Na tela**, o bloco do administrador virou "Coleta do Nexus Field", com os botões "Parar a coleta" e "Ligar a coleta":
  - parar grava a saída no livro do piloto;
  - ligar serve a quem ainda não aparece como instalado e à pessoa de teste.
- O termo da LGPD continua no próprio app, que só coleta depois de aceito.
- Prova: `test_quem_instalou_o_app_registra_e_e_coletado_sem_estar_no_piloto` (rotas) e
  `test_quem_instalou_o_app_e_coletado_e_a_saida_do_administrador_vale` (regra). **10/11/2026:** o ponto exato para todos e o Ver percurso (ver "O ponto exato e o
percurso" abaixo), pedido do Levi pela sessão Nexus Field; sobe com o OK dele.

### As peças

| Peça | Onde | O que faz |
|---|---|---|
| Réguas e nomes | `campo/equipe/__init__.py` | a trava (6h a 22h), as guardas (7 dias os pontos; 183 dias os deslocamentos e os acessos), o raio (1 km), o sem sinal (30 min), o teto de 200 pontos, os cabeçalhos dos livros. Um número ou nome muda aqui e só aqui |
| Conferir o login Microsoft | `campo/equipe/token_ms.py` | o ID token que a PÁGINA do App manda ao registrar o celular, pela assinatura (RS256, JWKS da Microsoft, diretório e público da Grid) |
| Chaves dos aparelhos | `campo/equipe/aparelhos.py` | a chave própria de cada aparelho (só o hash vai ao banco), quem é coletado, o piloto |
| Pontos | `campo/equipe/pontos.py` | valida o ponto, filtra a janela NA HORA DO TÉCNICO, cifra a coordenada (Cofre) e guarda o dia em disco cifrado |
| Deslocamentos | `campo/equipe/deslocamentos.py` | fecha "saiu da usina A, chegou na B" dos pontos, sem coordenada na saída |
| Situação e desenho | `campo/equipe/situacao.py` | a situação de cada técnico pelo último ponto, o desenho do mapa e o do percurso (só x/y), a UF pelo contorno do IBGE, o link da rota |
| Cidade | `campo/equipe/municipios.py` | a cidade de quem está parado fora de usina e os municípios de fundo do percurso (`na_caixa`), pela malha do IBGE do ESTADO inteiro |
| Piloto | `campo/equipe/piloto.py` | grava quem entra e quem sai do piloto (`nexus_equipe_piloto`) |
| Chuva no ponto | `campo/equipe/chuva.py`, `radar_cores.csv` | o maior eco do radar a até 5 km da usina, pela tabela cor → dBZ da RainViewer, e a régua da chuva (painel da usina, 01/12/2026); puro |
| Painel do vídeo wall | `campo/equipe/parede.py` | as ocorrências abertas da Ronda COS por grupo (a régua de Comando > Usinas), um cartão por usina, os números de cima e o rodapé; puro |
| Eventos do dia | `campo/equipe/eventos.py` | a primeira posição, as saídas e chegadas, o sem sinal e o sem permissão de hoje, dos pontos, no formato que outra tela pode ler |
| Registro da LGPD | `campo/equipe/acessos.py` | quem abriu o mapa, a rota, o percurso (com o período) ou o resumo dos deslocamentos |
| Expediente | `campo/equipe/expediente.py` | o expediente de cada aparelho (casca 1.3.0), o ponto fora dele, e quem está "Fora do expediente" (17/12/2026) |
| Ciência do termo | `campo/equipe/ciencias.py` | a versão e o instante da ciência do termo, pelo jornal e o gravador ao `nexus_equipe_ciencias` (17/12/2026) |
| Jornal das filas | `campo/equipe/jornal.py` | os eventos de chave e os acessos esperando o gravador, cifrados em disco (`equipe/fila_*.jsonl`): o reinício antes da rodada não perde nada |
| Estado do processo | `campo/equipe/servico.py` | junta chaves, diário, piloto e cadastro por trás das rotas; nada daqui grava no banco |
| Gravador em lote | `campo/equipe/gravador.py` | a cada 5 min leva ao banco o que está nas filas e no diário, e apara o jornal |
| Rotas e tela | `torres/campo/equipe_tela.py`, `templates/campo/equipe.html`, `static/campo.css` (bloco `eq-*`) | as três rotas do celular, o mapa, o Abrir rota, o piloto, o filtro por supervisor e equipe, o botão Usinas (só as usinas, no mesmo mapa, a lista pelo Agora e o painel da usina) e o Incluir clima (o clima por usina, pelo `clima.mapa.montar` na vista deste mapa) |

### De onde vem o dado: o contrato com o Nexus Field

Base `https://app.gridco.com.br`. As três rotas são PÚBLICAS (`auth.ROTAS_PUBLICAS`, de propósito: quem chama é o celular,
sem a sessão do Nexus) e só aceitam a chave do aparelho ou o login Microsoft conferido.

- **`POST /t/campo/equipe/aparelho`** (chamada pela PÁGINA do App dentro da casca; CORS só para
  `https://gridco-campo-mw.azurewebsites.net`, em toda resposta dela, senão a página não separa o 401 do 503).
  `Authorization: Bearer <ID token Microsoft>`, corpo `{aparelho, app}`. Resposta `200 {coleta: true, chave}` (32 bytes
  em base64url; um par pessoa + aparelho tem uma chave só, a nova revoga a velha), `200 {coleta: false}`, `401` token
  inválido, `503` Microsoft ou banco fora (inclusive o piloto, os técnicos ou o cadastro sem nenhuma leitura boa),
  servidor sem configuração ou máquina que não grava. A página só pede a chave quando o aparelho não tem uma ou depois
  de um 401.
- **`POST /t/campo/equipe/posicoes`** (chamada pelo nativo, app aberto ou fechado). `Authorization: Bearer <chave>`, corpo
  `{aparelho, fuso, pontos: [{t, lat, lon, prec, vel, mov}]}`. `t` em milissegundos UTC; **`fuso` são os minutos que se
  somam ao UTC para dar a hora do celular** (Brasília -180, Mato Grosso -240); `mov` diz se a própria leitura está em
  deslocamento (sempre vem). **Até 200 pontos e 64 KB por lote.** Sem a localização precisa ou sem a notificação fixa à
  vista (o sentido desde 09/11/2026, pela casca: o pedido do "o tempo todo" saiu do app, que só pede "durante o uso"), o
  nativo manda `{aparelho, fuso, permissao: "sem", pontos: []}` (no máximo um a cada 30 min), para o mapa separar quem
  está sem a permissão no celular de quem não abriu o app. O aparelho que o Android mata (falta de memória, tirar dos
  recentes, Forçar parada) para até a próxima abertura e aparece como sem sinal, sem o "sem". Resposta `200 {aceitos, coleta}` (`coleta: false` faz a casca parar até a próxima carga), `401` chave
  inválida ou revogada (a casca apaga a chave e para), `413` lote grande, `400` corpo fora do contrato, `503`.
- **`POST /t/campo/equipe/aparelho/revogar`** (nativo, no Sair): `Authorization: Bearer <chave>`, `{aparelho}`, `204`.
- **Os `ajustes` do celular (10/11/2026, a casca 1.2.2):** cada lote de `/posicoes` (e o aviso `permissao: "sem"`) leva
  `"ajustes": {"termo": "4" | ... | null, "localizacao": "precisa" | "aproximada" | "sem", "tempoTodo", "bateriaSemRestricao",
  "notificacao"}` (os três últimos booleanos), só depois do termo aceito. A 1.2.1 e as de antes não mandam o campo: o
  contrato segue compatível, e o lote nunca cai por ele (o torto não vale e não apaga o que se sabia). É o **Celular
  pronto** do Piloto da coleta (Levi, pela sessão Nexus Field: "tem como sabermos qual o técnico não aceitou tudo? no caso
  de aceitar tudo e tirar a restrição da bateria"; `campo/equipe/celulares.py`): **"Celular pronto"** com os cinco (o termo
  na versão atual `TERMO_ATUAL`, a localização precisa, o "Permitir o tempo todo", a bateria sem restrição e a
  notificação); senão **"Falta:"** e o que falta, nas palavras da casca; o lote sem o campo, **"Versão antiga do app"**;
  a chave emitida sem lote, **"Não aceitou o termo ou não abriu o app"**; sem chave, **"Nunca abriu o app"**. Mora no disco
  da pasta de dados (`equipe/celulares.json`, cifrado com a chave do cadastro, como o diário), **não no banco**: é a
  configuração do aparelho, e o reinício não a apaga; grava só quando muda. Mudou o termo na casca, muda o `TERMO_ATUAL`
  no mesmo trabalho. **Parte 2 (10/11/2026, a casca 1.2.3):** o 6º campo `inicioAutomatico` (true, false ou null; null =
  não é Xiaomi/Redmi/POCO ou não se sabe): só o false entra no "Falta:" ("Início automático"); o caso, no celular do Levi
  pelo cabo, é o Android barrando o app depois de atualizar sem o Início automático do HyperOS. E o termo vale pela
  VERSÃO, número e não menor que o `TERMO_ATUAL` (a ordem da subida não importa). **O `TERMO_ATUAL` é "5" desde
  10/11/2026**, quando a 1.2.3 (versionCode 32) saiu: o celular ainda na 1.2.2 (termo "4") mostra "Falta: termo novo"
  até atualizar e aceitar. **Desde 17/12/2026 os ajustes aceitam o `termoEm`** (a casca 1.3.0; ver "Quem vê o quê e o
  expediente"), e o termo da 1.3.0 só vale com ele preenchido. **O `TERMO_ATUAL` passa a "6" só quando a sessão Nexus
  Field avisar que a 1.3.0 está publicada.**
- **Os códigos são o que a casca faz com eles.** Só o **401 apaga a chave** no celular. **Qualquer 5xx é como sem rede**: a
  fila e a chave ficam, e a casca tenta de novo. Por isso o banco fora ou o servidor sem configuração respondem **503, nunca
  401**, e nenhuma resposta é 500 (o que quebrar vira 503 e o log leva só o TIPO do erro). A casca confirmou o contrato
  (fuso, `permissao: "sem"`, chave só sem chave ou depois de 401, 5xx não apaga, 200 pontos e 64 KB). **O que a casca faz
  com cada resposta (09/11/2026, cf64b52 do nexus-field):** 401 apaga a chave e para; 5xx, 403, 404, 405, 408, 429, 3xx e
  sem rede guardam a fila e a chave; **qualquer outro 4xx (400, 413, 422...) tira o lote da fila e ele se perde**: mudar o
  contrato de um jeito que devolva 400 apaga posições, então avise a sessão Nexus Field antes. O 200 só confirma o lote
  com o `coleta` booleano (sem ele, a casca manda de novo): o reenvio não duplica, porque o id do ponto é da pessoa e do
  instante (`pontos._ponto_id`) e o diário guarda um por id. Os pontos podem chegar até 24 h atrasados (a fila do celular
  guarda até 1000): o servidor aceita até 7 dias para trás, dentro da janela da hora do técnico.

### As regras e o caso que criou cada uma

- **O expediente, com as 22h só de trava (17/12/2026, a versão 6 do termo; até ali, da 1ª abertura até as 22h).** A
  coleta vale do Iniciar expediente ao Encerrar expediente na casca 1.3.0; a janela das 6h às 22h na hora do técnico
  (o `fuso` do lote; técnico em Mato Grosso tem a dele) segue como trava nas duas pontas. Ver "Quem vê o quê e o
  expediente (17/12/2026)", abaixo.
- **7 dias os pontos, 6 meses os deslocamentos e o registro de acessos (08/11, LGPD, decisão do Levi; os 6 meses desde a
  versão 6 do termo, 17/12/2026: era 1 ano os deslocamentos e sem prazo os acessos).** O Nexus nunca usa nem mostra ponto com mais de
  7 dias, mesmo antes da limpeza. O diário em disco **se poda sozinho** (`Diario.podar`, ao carregar e na virada do dia de
  Brasília: fica hoje e os 6 dias de antes, e o ponto mais velho que sobra tem menos de 7 dias), com ou sem o gravador;
  até a revisão final de 08/11/2026 só o gravador limpava, e sem o `NEXUS_EQUIPE_GRAVA=1` a trilha ficaria para sempre.
  O recálculo dos deslocamentos corta o ponto pelo INSTANTE (o arquivo do dia mais velho ainda tem ponto de mais de 7
  dias). Quem apaga do banco é a T.I. (`docs/mapa-equipe-pedido-ti.md`).
- **O reinício não perde a chave, a revogação nem o registro da LGPD (revisão final de 08/11/2026).** A gravação é a cada
  5 min e todo push reinicia o servidor: a chave emitida pouco antes sumia (o celular recebia 401 e parava), a revogação
  se perdia (a chave velha, que o livro conhece, voltava a valer) e a linha da LGPD desaparecia. As duas filas moram num
  jornal cifrado em disco (`campo/equipe/jornal.py`, `flush` + `fsync` antes de responder); no boot ele volta à fila e às
  chaves junto com o livro do banco, e a publicação boa o apara (o id que o banco já tem não entra de novo). O disco que
  falha responde 503 e nada muda; no mapa e na rota, sem o registro gravado a tela não abre.
- **Sem sinal = 30 minutos sem ponto.** A coleta pode ser cortada pelo Android em celular com economia de bateria; o mapa
  mostra o buraco e não o esconde.
- **Na usina = a até 1 km da coordenada (raio confirmado pelo Levi, 08/11)**, a usina mais perto se mais de uma couber.
  Está em `RAIO_USINA_KM`.
- **"Hoje" é o dia de Brasília.** O ponto de ontem não diz onde o técnico está agora: com o expediente aberto, "sem
  posição hoje" (a hora dele ainda aparece); fora do expediente, "Fora do expediente", sem a hora.
- **Deslocamento só dentro do mesmo dia de Brasília** (decisão da construção): sair de A às 17h e chegar em B às 7h do dia
  seguinte viraria uma viagem de 14 h que não existiu. Voltar à mesma usina não é deslocamento, e o id é um hash do
  trecho, então recalcular o mês não duplica linha.
- **A última posição de cada técnico vai ao mapa no lugar exato, em toda situação (10/11/2026, decisão do Levi que trocou
  a de 08/11).** De 08 a 09/11 o parado fora de usina (a casa, o hotel) nunca ia ao mapa nem tinha rota, e a distância
  dele ia em km inteiro. O Levi, pela sessão Nexus Field, depois de ver que o trajeto de teste de 09/11 chegou inteiro
  ao banco e o mapa não mostrou nada: "Isso precisa ser visual, se tem dados de localização tem
  que estar mostrando no nexus" e "mostra só o ponto de localização e caso a pessoa queira, consegue ver o percurso que
  aquela pessoa fez em determinado período de dias e horas!". Agora (`situacao.situacao`): `no_mapa` = há um ponto de
  HOJE no expediente; o parado fora de usina no cinza (`--mudo`), o sem permissão no vermelho (o último ponto de hoje, de antes de
  negar), o sem sinal no âmbar, qualquer que fosse a base. **O ponto de outro dia não vai mais ao mapa (17/12/2026, a
  versão 6 do termo; de 10/11 a 17/12 ia só com o contorno, `velho`)**: fica no Ver percurso; o `velho` segue falso. O painel sem técnico escolhido é um grupo por situação, só os que têm alguém. A
  distância volta a ter a casa decimal. O termo do Nexus Field passa à versão 2 (todos aceitam de novo), com o texto novo
  da sessão Nexus Field.
- **O Abrir rota sai do último ponto de HOJE em qualquer situação (10/11/2026), menos do "sem permissão"**: quem negou a
  localização não tem a posição mandada ao Google. O ponto de outro dia também não dá rota (não é de onde o técnico sai
  hoje); a rota recusada é 404 com o texto `NAO_HA_ROTA`.
- **Identidade só pelo e-mail exato da ficha.** O registro do aparelho acha a pessoa pelo e-mail do token, sem o nome tirado
  do e-mail e sem desempate: um funcionário de nome igual poderia registrar um celular como técnico do piloto. E-mail de
  duas fichas = ninguém. Ficha excluída não conta. Técnico sem e-mail no cadastro fica de fora até o cadastro ter o e-mail.
- **401 é só "esta chave/este token não vale"; 503 é "não sei".** O banco que não respondeu, o livro das chaves ilegível no
  boot e a Microsoft fora respondem 503: o 401 faria a casca apagar a chave e parar até a próxima abertura do App. O
  mesmo vale para o `coleta: false`, que também para a casca: **sem nenhuma leitura boa do piloto, dos técnicos de campo
  ou do cadastro (a pessoa do e-mail), a rota responde 503** (`servico.BancoFora`), e não coleta false (revisão final de
  08/11/2026: depois de um reinício com o banco piscando, todo celular do minuto seguinte parava até a próxima abertura).
  O piloto lido e vazio é "ninguém", não falha; o cadastro que volta sem ficha nenhuma, ou sem técnico nenhum, é falha.
- **O teto da Microsoft só liga com o download que falhou de verdade e não vale com a cópia de 24 h das chaves.** Sem o
  JWKS e sem a cópia, a rota responde 503 e não tenta de novo antes de 60 s. Com a cópia, o `kid` conhecido confere na
  hora e o desconhecido relê pelo teto próprio do `token_ms` (no máximo uma releitura a cada 5 min); e um token forjado
  com `kid` desconhecido NÃO liga o teto (seria um jeito de segurar os registros de todos em 503).
- **O ID token é conferido pela assinatura** (aqui, e não no login do Nexus): lá o token chega direto do endpoint da
  Microsoft numa conexão conferida; aqui vem do navegador, numa rota pública, e sem a assinatura um token forjado registraria
  um aparelho no nome de um técnico e poria posições falsas no mapa. O `alg` é conferido ANTES de tocar em chave (só RS256);
  o token de acesso do Graph é recusado (401), e o token com `scp` também (o token de acesso de uma API do próprio App
  teria o `aud` certo; o ID token nunca traz `scp`; o `roles` fica, porque o ID token pode trazê-lo).
- **O IBGE baixa o estado inteiro e nunca recebe a posição** (Levi: "Faça puxar uma API do IBGE"). Só a sigla da UF vai
  ao IBGE; o ponto no polígono roda aqui. A malha fica 30 dias no disco (`pasta_dados/equipe/ibge/<UF>.json`); o IBGE fora
  deixa só a UF no painel, e o mapa não quebra.
- **Tolerância de 20 km para a praia (`FOLGA_UF_KM`) — PENDENTE de confirmação do Levi.** O contorno simplificado do IBGE
  põe ponto de praia no mar (medido: Boa Viagem a 0,4 km, Pajuçara a 0,1 km, Copacabana a 3,9 km). Fora de todo polígono, o
  ponto fica com a borda mais perto até 20 km; vale para o estado e o município. O Levi pediu para ser consultado antes de
  parâmetro novo: leve a ele e corrija aqui o valor decidido.
- **Abrir rota sem a coordenada na página.** O botão leva a `GET /t/campo/equipe/rota`, que monta o link do Google Maps no
  servidor (origem no técnico, destino na usina) e redireciona (302); a coordenada só sai no clique, para o Google. Só o
  Google Maps: o link do Waze só recebe o destino e a rota sairia de quem clica, não do técnico. A rota recusa pedido vindo
  de outro site (`Sec-Fetch-Site`), registra o acesso ANTES do redirecionamento e vai com `no-store` e
  `Referrer-Policy: no-referrer`. O link leva 5 casas (~1 m; a 6ª é o centímetro).
- **A coordenada na página: só de quem o mapa mostra, depois do registro** (Levi, 11/11/2026, "Pode trocar", com o mapa
  de verdade abaixo). Até então a regra era "a página e o JSON nunca têm a lat/lon" (o x/y do desenho, que com 3 casas já
  era a posição exata: projeção não é anonimização). Agora, com o mapa base no servidor, o JSON `#eq-dados` leva a
  coordenada (5 casas) SÓ dos técnicos que o mapa desenha (o piloto, o filtro, com ponto nos 7 dias), SÓ para quem vê a
  tela (`_quem_ve`) e SÓ depois de gravado o "abriu_mapa"/"abriu_percurso"; no Usinas, nenhum técnico. O que protege é
  quem pode ver e o registro de quem viu, e o mapa de ruas é nosso (nenhum terceiro recebe a posição nem a região
  olhada). Sem o mapa base (ou com `?mapa=desenho`), a página volta à regra de antes: o x/y do desenho e nenhuma
  coordenada (o teste segue procurando os dígitos no HTML). O termo do Nexus Field (v2 em diante) já avisa o técnico de
  que o ponto exato aparece.
- **Quem abriu é achado pelo e-mail exato da ficha** (`servico.pessoa_do_email`, revisão final de 08/11/2026), como no
  registro do aparelho: o `pessoa_do_login` acha pelo nome tirado do e-mail, e a trilha da LGPD gravaria o homônimo. Sem a
  ficha do e-mail, `pessoa_id` vazio e o código HMAC identifica.
- **A pré-carga nunca abre o Mapa de equipe** (`pre_carga.SEM_PRE_CARGA`): ela abre as telas com uma sessão interna de
  administrador, e cada abertura grava uma linha na trilha da LGPD.

### Quem vê o quê e o expediente (17/12/2026, a versão 6 do termo)

**O pedido.** O jurídico reprovou o termo da versão 5 do Nexus Field e mandou a 6 (o pedido #978 do Jurídico, na
Intranet). **O parecer não vem para este repositório, que é público: aqui só o comportamento.** O Levi passou a mudança
pela sessão Nexus Field em 17/12/2026; nada sobe sem o OK dele no chat do Mapa de equipe. Desfaz o "liberado para todo
mundo" de 27/11/2026.

**Quem vê o quê** (`equipe_tela.NIVEL_DO_SETOR`, pelo id do setor; `_quem_ve` devolve o `nivel` e o `_equipe` recorta
os técnicos em TODA rota que mostra técnico: o mapa, o vídeo wall, a rota, o percurso, o painel da usina e a coluna da
Minha equipe; o menu é só o atalho):

| Quem | Vê |
|---|---|
| COS (5) e Supervisor de Contrato (12, `SID.SUPERVISOR_CONTRATO`) | `tudo`: todos os técnicos, a posição de agora e o percurso dos 7 dias |
| Supervisão Campo (6) | `equipe`: só os técnicos das equipes em que a pessoa é o Responsável O&M de uma usina (`_do_guarda_chuva`, a regra da Minha equipe); sem saber quem é, ninguém |
| PCM (9) e Performance (2) | `resumo`: só o resumo dos deslocamentos entre usinas dos últimos 7 dias (`_tela_resumo`, `equipe_resumo.html`, "abriu_resumo" no registro), sem posição, sem percurso, sem rota; o painel da usina sem os técnicos mais perto |
| Administrador | tudo, com o registro de cada acesso |
| Os outros setores da Grid (Engenharia, Zeladoria, Segurança, Manutenção, Chamados...) | `usinas`: só o Usinas, sem técnico (Levi, 17/12/2026: "Agora o resto só fica vendo as usinas mesmo, não vê técnico não"); a tela abre direto nele, sem o botão Técnicos; o painel da usina sem os técnicos mais perto; nada vai ao registro (não há dado pessoal) |
| Sem setor no Nexus, o setor que não se lê e o cliente | nada (403) |

A tela segue `de_todos` (o menu é de todo setor da Grid); o que cada um vê é da rota. Os donos (`do_setor`) são os
cinco setores com nível. O setor "Responsáveis UFV" (10) não existe mais no ar (conferido em 17/12/2026 em Base ›
Acessos: nenhuma pessoa): quem responde por usina está na Supervisão Campo, e o guarda-chuva dela é justamente o
Responsável O&M da ficha. Os rótulos "Responsável UFV" das outras telas (Central de atenção, PT, HSEQ, e-mails,
planilhas; 62 arquivos) são o campo da ficha da usina e ficaram como estão.

**O expediente** (`campo/equipe/expediente.py`). A coleta vale do Iniciar ao Encerrar expediente; as 22h na hora do
técnico são só a trava. Sem encerramento por inatividade, sem intervalo, sem justificativa. O contrato da casca 1.3.0 no
`POST /t/campo/equipe/posicoes` (combinado com a sessão Nexus Field), em TODO lote, também no aviso sem permissão e no
de encerramento (`pontos: []`, sempre com o `fuso`):

    "expediente": {"n": <inteiro >= 1>, "inicio": <ms UTC>, "fim": <ms UTC ou null>, "por": "tecnico" | "trava" | "sair" | null}
    "ajustes": {..., "termoEm": <ms UTC da ciência ou null>}

- O corpo antigo segue valendo (a 1.2.x não manda os campos). **O campo torto nunca vira 400** (o 400 apaga o lote na
  casca): vale como se não tivesse vindo. O `termoEm` torto vale como null e não derruba os outros ajustes.
- O lote fora de ordem: por pessoa e aparelho vale o `n` maior (o número do aparelho, que sobe a cada Iniciar e nunca
  volta); no mesmo `n`, o que tem `fim` vence o aberto. **Pelo `n`, não pelo `inicio`**: depois de a rede acertar o
  relógio do celular, o expediente mais novo pode ter o `inicio` menor (o caso da sessão Nexus Field, 17/12/2026: o A
  "às 14:00" com o relógio 4 h adiantado, fechado pela casca, e o C às 10:21). Sem o `n` (ausente ou torto, nunca 400),
  pelo `inicio`; entre aparelhos da mesma pessoa, também pelo `inicio`. O lote de `n` menor não mexe no estado, e os
  pontos dele valem. O `fim` pode passar um pouco das 22h; a régua das 6h às 22h segue sobre cada ponto.
- O ponto fora de [inicio, fim] cai, sem folga.
- O que a casca faz (a sessão Nexus Field, 17/12/2026, com os cinco corpos de exemplo gerados pelo código dela, que são
  a prova em `test_equipe_lgpd_v6_17_12.py`): `"expediente": null` = a conta que nunca iniciou um expediente (o aviso
  "sem" antes do primeiro Iniciar): o lote vale como sem o campo, e o técnico está fora (a marca `nova` do
  `Expedientes`: o último lote veio da casca nova). Depois do Encerrar, os lotes seguintes levam o mesmo expediente com
  o `fim`; o encerramento com mais de 200 pontos vem em vários lotes com o mesmo `fim`. Os encerramentos por enviar (até
  10 na casca) chegam antes dos lotes do expediente novo, um lote por expediente, do mais antigo ao mais novo, cada um
  com o SEU expediente: **o ponto confere contra o expediente do próprio lote**, nunca contra o último guardado (o dia
  sem sinal com manhã e tarde chega junto, e a manhã não cai pela tarde). A repetição de um encerramento antigo depois
  do novo (o 200 que se perdeu) não reabre, não volta o último ponto e não muda a permissão (`Expedientes.anotar`
  devolve "atrasado"). O `fim` igual ao `inicio` vale (a trava fechando o expediente aberto com a data errada). O
  Iniciar só existe das 6h às 22h na hora do celular: nenhum `inicio` vem antes das 6h.
- O estado mora no disco (`equipe/expedientes.json`, cifrado, como o `celulares.json`), não no banco.
- **"Fora do expediente"** (`situacao`, a chave `fora_expediente`, cinza): o último expediente tem `fim`, ou é de outro
  dia, ou passou das 22h (ou é antes das 6h) na hora do técnico, ou a casca nova nunca iniciou; na casca antiga, sem
  ponto hoje. Sem ponto no mapa, sem
  hora, sem usina perto, sem rota; o Ver percurso segue. O sem permissão com o expediente aberto continua "sem permissão".
- **A ordem da subida: o Nexus antes da casca 1.3.0.** O `celulares.ler` de antes recusava a chave desconhecida, e o
  `termoEm` zeraria o Celular pronto de todo mundo.

**A ciência do termo** (`campo/equipe/ciencias.py`, livro `nexus_equipe_ciencias · fato_ciencia_termo`, só cresce): uma
linha quando a versão ou o instante da ciência muda, por pessoa e aparelho (o id é o hash dos quatro; o mesmo par em
todo lote não vira linha). Vai pelo jornal cifrado em disco e o gravador a cada 5 min.

**As guardas de 6 meses** (`GUARDA_DESLOC_DIAS` e `GUARDA_ACESSOS_DIAS` = 183): a régua está no código, mas **a poda
está desligada de propósito**: quem apaga do banco é a T.I., e a carta (`docs/mapa-equipe-pedido-ti.md`, seção "A guarda
de 6 meses") **não foi mandada**: o Levi quer guardar uma cópia arquivada além dos 6 meses, e isso espera o jurídico.
**Liga quando o Levi mandar a carta à T.I.** Nada passa dos 6 meses antes de maio de 2027.

**Fica para depois (espera o jurídico):** o Abrir rota (o link do Google Maps em `situacao.url_da_rota`); nada mudou nele.

**Prova:** `tests/test_equipe_lgpd_v6_17_12.py` (o contrato, o expediente, a ciência, a situação),
`test_quem_ve_o_que_pela_versao_6_do_termo` e `test_a_supervisao_campo_ve_so_o_guarda_chuva_dela` (`test_equipe_tela.py`).

### O mapa de verdade (11/11/2026)

Levi, com o guia e a prévia do Willian (`GUIA-PARA-O-NEXUS.md`, 11/11/2026): "Quero que utilize essa referência para completar
nosso mapa, só tenho alguns pontos que você deve considerar 1 - Pode tirar a opção 3D, não deve ter pois é muito pesada e sem
necessidade 2 - Quero que apareça só Brasil 3 - Quero em estilo Nexus". Esta é a fase 1 do guia (o mapa); a 2 (o roteador
próprio, "quem está mais perto" pela estrada) e a 3 (o percurso casado com a estrada) pedem uma instância do OSRM no servidor
e não foram feitas.

- **O mapa base é NOSSO** (o guia, LGPD item 2: nenhum bloco de terceiro vê a região que o COS olha). Um PMTiles do Brasil
  (os dados do OpenStreetMap no esquema do Protomaps v4, ODbL), recortado do build diário do Protomaps pela
  `ferramentas/mapa_base_brasil.py` (lê por pedaço só os blocos do Brasil; 2,39 GB até o zoom 14 no build 20261110). O guia
  sugere gerar com o Planetiler a partir do extrato da Geofabrik, mas o Planetiler só se baixa pelos arquivos de release do
  GitHub, que a rede da Grid derruba; o Protomaps entrega o mundo pronto no mesmo formato. O arquivo não cabe no git: sobe
  em **Base > Mapa base** (`nexus/torres/base/mapa_base_tela.py`, só administrador; escolha do Levi, "Upload pelo Nexus"),
  em partes de 8 MB conferidas pelo SHA-256 de cada uma, retomando de onde parou, e o servidor confere o arquivo inteiro
  (o SHA-256 que a ferramenta imprimiu, o cabeçalho do PMTiles v3, blocos MVT, as faixas dentro do tamanho) antes de trocar
  o que estava no ar (`campo/equipe/mapa_base.py`; mora em `<dados>/mapa/brasil.pmtiles`). A rota
  `/t/campo/equipe/mapa-base.pmtiles` o serve por pedaço (HTTP Range, 206) a quem vê o Mapa de equipe.
- **Sem o arquivo, o desenho dos estados de antes** (o SVG do servidor, o zoom pelo viewBox): o deploy não depende do
  upload, e `?mapa=desenho` força o desenho (o navegador sem WebGL também pode usá-lo; a tela avisa).
- **O MapLibre GL 4.7.1 e o pmtiles 3.2.1 moram em `static/vendor/`** (nada de CDN), as fontes dos rótulos (Noto Sans,
  OFL; só as faixas 0-255, 256-511 e 8192-8447) em `static/mapa/fontes/`, e o contorno do Brasil do IBGE (países, mínima)
  em `static/clima/ibge-brasil-minima.geojson`.
- **Só o Brasil**: o recorte só tem o Brasil, a câmera não sai dele (`maxBounds`) e o resto do mundo fica coberto pela
  máscara (um retângulo do mundo com o contorno do IBGE como buraco), **opaca, na cor do fundo** (12/11/2026, Levi: "tem
  como mostrar só Brasil?"; com 90% o satélite do mundo e os vizinhos do recorte apareciam apagados por baixo; o mar
  de fora do contorno também some). A divisa do Brasil pulsa de leve em verde Grid **só no vídeo wall** (o pedido de
  11/11); na tela o litoral brilha parado, no visual do COS (abaixo).
- **Sem 3D**: sem inclinação, sem giro, sem terreno e sem prédio em pé (`maxPitch: 0`, `dragRotate: false`).
- **Mapa | Satélite (12/11/2026**, Levi: "Quero a visão de mapa e satélite"; a escolha dele entre as fontes: "Esri
  (ArcGIS)"). A imagem é o World Imagery da Esri (`ibasemaps-api.arcgis.com`, blocos raster de 256 px até o zoom 19,
  com o crédito que a licença pede), e só aparece com a chave **`NEXUS_ESRI_CHAVE`** em Base > Chaves ("Mapa de equipe:
  satélite"; criada pelo Levi em developers.arcgis.com, conta ArcGIS Location Platform, acesso a Basemaps). **A chave
  vai ao navegador** (o bloco é pedido direto à Esri), então ela é **restrita por referenciador a app.gridco.com.br** no
  painel da Esri. **O botão fica sempre à vista** (Levi, 12/11/2026, sem a chave cadastrada: "CADÊ A OPÇÃO
  MAPA/SATÉLITE??"; até ali, sem a chave o botão nem aparecia): sem a chave, o Satélite abre o aviso `eq-sat-falta` com
  o que falta, e o administrador ganha o link "Cadastrar a chave" (`torre_base.chaves_nexus`, que leva à aba Nexus das
  Chaves). O zoom fica à esquerda e os focos e o fundo à direita numa faixa só (`eq-topo-mapa`), que quebra de linha
  em vez de se cobrir no mapa estreito. No satélite saem os preenchimentos do nosso mapa (terra, mata, uso,
  água, prédio) e as rodovias ficam finas; a máscara fora do Brasil, as divisas, os nomes, as usinas e os técnicos
  continuam, e a grade de 5 graus sai. **A tela sempre abre no Mapa** (17/12/2026, Levi: "deixa esse estilo padrão e com
  opção de mudar para satélite"; de 15/11 a 17/12 a escolha ficava no navegador, `nexus.equipe.base`): o clique no
  Satélite vale até a próxima abertura. LGPD: a Esri recebe o bloco da região olhada, não a posição de técnico.
- **Estilo Nexus**: o estilo do mapa é montado no navegador a partir dos tokens do `nexus.css` (`campo-mapa.js`, `paleta`),
  sem cor escrita no script (o teste procura hex e rgb no código), nos dois temas; a troca de tema refaz o estilo (a que
  acontece no meio do carregamento fica para o fim dele). O vídeo wall tem a paleta neutra dele (`D.tv`).
- **O visual do mapa do Monitoramento do COS (17/12/2026**, Levi, no mapa de `/t/cos/monitoramento`: "Esse estilo de
  mapa também ficou bem legal vamos usar ele e satélite, só to achando meio pesado, veja se tem como otimizar"). O de lá
  é um canvas desenhado à mão (`static/cos/monitoramento-v4-mapa.js`); aqui o mesmo visual é montado no MapLibre
  (`paleta` com `cos: true`, fora do vídeo wall): o Brasil num verde bem leve sobre o `--fundo` (`mistura(fundo, verde,
  0,075)`, 0,1 no claro), a água quase da cor da terra, **sem a mata e sem o casco das vias**; o litoral que brilha em três
  faixas largas e apagadas (`brasil-brilho-0..2`, com `line-blur`) por baixo da linha firme de 2,2 px (`brasil-borda`); a
  grade de 5 em 5 graus (`grade`, um GeoJSON feito no navegador); a divisa dos estados cheia e fina na cor do texto
  apagada; a **sigla** do estado (`siglaUf`, o nome do mapa base trocado pela sigla) do zoom 3 ao 7; as rodovias a
  partir do zoom 5 e as cidades do 6, discretas. **Leve**: parado, o mapa não redesenha nada. Medido na bancada (Edge
  sem janela, 10 s parado, 17/12/2026): o mapa do COS gasta 320 a 480 ms de CPU por segundo (redesenha 60 vezes por
  segundo, o tempo todo); o Mapa de equipe de antes gastava ~300 ms/s (o pulso da divisa, uma transição de 1,3 s a cada
  1,3 s, o fazia redesenhar sem parar: 60 quadros/s); o de agora, ~16 ms/s e 0 quadro parado.
- **O que o mapa mostra** (tudo do servidor, no JSON `#eq-dados` de `equipe_tela._dados_do_mapa`): as usinas uma a uma
  (nunca agrupadas), no ponto do COS que cresce com o zoom, e os técnicos no último ponto, na cor da situação (o de outro dia
  só no contorno; o escolhido com o anel branco e o halo escuro); o clique no técnico abre o percurso do dia. O clima em
  coordenadas (`clima.mapa.montar(geo=True)`: a área do aviso do INMET, o tracejado do que vai começar, os focos e o anel
  no foco a até 5 km de uma usina). A dica do mouse diz o nome, a equipe ou o cliente, a situação, o Agora do COS e o
  clima, com o motivo.
- **A cor da usina é o "Agora" de Comando > Usinas (12/11/2026**, Levi: "Quero as cores das usinas de acordo com o
  tempo real, OS Abertas do setor COS, as regras estão em 'Comando > Usinas' pode pegar as cores de lá!"; trocou a cor
  da ocorrência aberta da Usinas 360°, de 11/11). A MESMA leitura e a MESMA régua de lá: a fotografia da Ronda COS de
  cada cliente do Andamento (`cos.andamento`, a cópia de 30 s), casada com a usina pela ligação do cadastro
  (`comando.usinas.cos_por_usina`), e `comando.usinas.agora_pelo_cos` (religamento em campo = crítico; usina, cabine,
  skid, QGBT, proteção, concessionária ou rede = crítico; inversor = atenção; comunicação = sem comunicação; sem OS =
  normal; a usina que a fotografia não trouxe = sem leitura) no tom de lá: normal verde, atenção amarelo, crítico
  vermelho, sem comunicação cinza, sem leitura só o contorno. **Sem anel em volta** (Levi, 12/11/2026: "TIRE ESSA
  BORDA ENORME DAS UFVs em vermelho!": o anel vermelho que pulsava em volta da crítica e da de clima "agir" saiu).
  Sem a fonte do Andamento ligada, a usina fica sem
  cor (nunca "normal"). Mudou a régua em Comando > Usinas, muda aqui sozinha (é a mesma função). Com o Incluir clima, a
  cor é o nível do alerta de clima, e o selo "!" diz que o COS tem crítico ou atenção. O Usinas sem o COS segue cheio no
  verde.
- **Dois focos: Foco técnico | Foco usina (12/11/2026**, Levi: "Quero ter dois focos, foco técnico e focos usina, dessa
  forma dá para focar melhor"). No canto de cima à direita do mapa dos técnicos. **As cores de cada foco** (Levi, no
  mesmo dia: "No foco técnico todas as UFVs ficam sem cor exceto desligamento e o resto fica cinza. No modo usina os
  técnicos ficam cinzas e o foco é na usina!"). Foco técnico (o padrão): o técnico grande, na cor da situação; as usinas
  menores e mais claras, **todas cinza menos a parada** (o crítico do Agora, "desligamento"), com o nome a partir do zoom
  9,5; o nível do clima, quando o Incluir clima está ligado, fica (foi pedido de propósito). Foco usina: as usinas na cor
  do Agora, 1,25 vez maiores e com o nome a partir do zoom 6,5; **os técnicos cinza**, pequenos, meio apagados e sem as
  iniciais. A conta é pura (`corNoFoco`, testada no node): cada usina leva os dois ícones (`icone` e `icone_t`) e o foco
  só troca qual vale. **A tela sempre abre no Foco técnico** (17/12/2026, Levi: "sempre abrir focado nos técnicos mas
  quando mudar para usina vai ter esses pontos"; até ali o último foco ficava no navegador); o vídeo wall guarda o dele
  (`nexus.equipe.foco.tv`). Nada muda no servidor.
- **O círculo do técnico é maior e as iniciais aparecem sempre (12/11/2026**, Levi: "o nome dos técnicos não aparece
  pq os cards estão muito pequenos, aumente um pouco o tamanho do circulo dos técnicos"): raio de 10 px no Brasil
  inteiro a 14 px de perto, as iniciais em 11 px em todo zoom.
- **O zoom anda o dobro (12/11/2026**, Levi: "Quero o zoom um pouco mais rápido, pelo menos o dobro"): a roda com o
  dobro da taxa do MapLibre (`setWheelZoomRate(1/200)`, `setZoomRate(1/45)`), e os botões + e − andam 2 níveis.
- **O mapa é mais alto (12/11/2026**, Levi: "Pode aumentar a altura do mapa, até para quando for expandir o percurso
  caber mais para cima!"): `--eq-alt` = `clamp(620px, 100vh − 140px, 1600px)` (era 520 / 100vh − 256 / 1500).
- **O percurso se anima (12/11/2026**, Levi: "Cliquei em percurso e não aparece a animação da referência"; a referência
  é a prévia do Willian). Ao abrir, a câmera voa até o percurso e a linha se desenha do começo ao fim em ~8 s; a linha
  tem o degradê do apagado (o começo) ao verde (o fim), setas no sentido do caminho, e o último trecho andando corre em
  "formigas" (o traço que anda). A barra da reprodução, na gaveta, logo abaixo do resumo: tocar/pausar, o controle do
  tempo (arrastar volta o percurso até aquela hora, com o ponto "agora" e a hora no mapa) e a velocidade (×120, ×480,
  ×1200). Cada ponto vai com o instante (`t`, segundos UTC) no JSON do percurso. Os marcos de
  `eventos.do_percurso` seguem no mapa com a hora ("16:50 · Saiu da UFV Altair").
- **A usina é o ponto do COS (17/12/2026**, Levi, no mapa do Monitoramento do COS: "gostei muito do estilo dos pontos de
  usinas, vamos usar!"; de 11/11 a 17/12 era o losango arredondado): `pontoCos` desenha os ícones `u-<cor>` e
  `u-<cor>-!` (os mesmos nomes, então as camadas e os cliques não mudaram). A que está bem: o ponto com o brilho em
  volta (raio × 3,2) e o miolo vazado; a de atenção, a sem comunicação (o roxo cheio) e o clima "atenção": o ponto com o
  "!" ao lado; a crítica e o clima "agir": o losango vermelho com o "!" branco e o brilho; a sem leitura e a neutra: só o
  aro; o cinza do Foco técnico: o ponto pequeno. O selo "!" do COS (com o clima) é o "!" vermelho ao lado. **Sem o pulso e
  sem a flutuação de lá.** A legenda (`.eq-leg-usina`) é o mesmo ponto.
- **O roxo forte e a gaveta (13/11/2026**, Levi): a sem comunicação pinta com o roxo CHEIO (`--semcom-cheio`, token novo nos dois temas;
  "um roxo mais forte"; o `--semcom` segue sendo o do texto das etiquetas), também na faixa do cartão do vídeo wall; o
  **Ver todos os técnicos** fica no ALTO da gaveta, antes do nome ("não precisa ficar rolando para acessar"); e o percurso
  que não é de hoje diz de que dia é ("Percurso de 11/11, não de hoje: é o último dia com posição"): o clique na pessoa
  sem posição hoje abre o último dia dela (a regra de 10/11), e a lista só tinha as horas.
- **A escala e os créditos (13/11/2026**, Levi, pela sessão Nexus Field): a escala com a borda inteira ("tá sem a borda
  de cima. Isso deixou muito estranho": o MapLibre a desenha só com os lados e o fundo) e os créditos do mapa ("de onde
  está vindo os dados", no "i") **sempre recolhidos** ("Deixa essa exclamação sempre recolhida"): o MapLibre os abre no
  começo e só recolhe no primeiro arrasto; o `recolherCreditos` do `campo-mapa.js` recolhe uma vez, quando eles chegam
  com as fontes, e daí em diante o "i" abre e fecha no toque.
- Os botões de sempre (+, −, Ir ao percurso, Brasil) e a escala; o resto da tela (Técnicos | Usinas, Incluir clima,
  Filtros, os painéis) não mudou.
- **Prova**: `tests/test_mapa_base.py` (a subida em partes, o 409/400/413/507, o que não confere não troca o que está no
  ar, o 206) e `tests/test_equipe_mapa_ml.py` (o desenho sem o arquivo, a coordenada só de quem aparece, sem 3D, o
  satélite só com a chave, o Usinas sem técnico, o percurso e o clima em coordenadas, a cor do Agora pelo COS, os dois
  focos, o zoom, a reprodução, a altura, o script sem cor própria). Na bancada (`perc_bancada.py` com o arquivo de
  verdade): Brasil, rua (São Paulo no zoom 14,5), percurso (o voo, o desenho, a reprodução no meio), clima, os dois focos,
  as cores do Agora (simuladas no navegador: a bancada não tem o Andamento), o satélite (Campinas no zoom 13) e o
  celular (375 px, sem rolagem de lado), e o tema claro.

### A barra do Nexus Field (23/11/2026)

**Para que serve.** Gestão de quem do time de campo já está com o Nexus Field pronto. O Levi: "eu queria que tivesse uma
barra aqui embaixo já. Do mapa que vai estar contando o percentual de técnicos [...] quais deles já estão com o Nexus
Field instalado e com todas as autorizações e quais não estão [...] uma visão que só os administradores veem.
Administradores e supervisores responsáveis de usina."

**Onde e o quê.** Logo abaixo do mapa, só no Técnicos (o Usinas e o vídeo wall não a têm), antes do bloco da Coleta do
Nexus Field. Mostra o percentual com o celular pronto, "N de M técnicos de campo", quantos instalaram, a barra no semáforo
(verde pronto, âmbar instalou e falta liberar, vermelho não instalou) e, fechado, "Ver quem é quem", com o que falta de
cada um nas palavras do Piloto (`celulares.situacao`).

**As regras (escolhas do Levi, 23/11/2026, por pergunta):**
- **Quem conta:** todo técnico de campo ativo do cadastro (`pessoas_de_campo`, a mesma lista do mapa), coletado ou não; a
  pessoa de teste fica fora.
- **Quem vê** (`equipe_tela._ve_adesao`): o administrador e o supervisor, que no cadastro de hoje é o Responsável O&M de
  uma usina (`usinas.responsavel_om_id`; as regiões, que tinham o Supervisor de Campo, estão sem supervisor desde
  13/11/2026), achado pelo e-mail exato da ficha (`pessoa_do_email`). COS, PCM e Performance veem o mapa e não a barra;
  o coordenador de campo não entrou.
- **Segue o filtro** de supervisor e equipe do mapa ("neste filtro" no texto).
- **Os três grupos** (`celulares.adesao`): **pronto** = "Celular pronto"; **instalou, falta liberar** = tem a chave do
  aparelho, está no livro do App (`aparelhos_nexus_field_app_campo`) ou o celular já mandou os ajustes, e algo falta (o
  "Falta:", a versão antiga, o termo não aceito; quem só está no livro do App aparece como "ainda não se registrou no
  Nexus", ou "coleta parada pelo administrador" se ele a tirou); **não instalou** = nada disso.
- O livro do App fora não derruba a barra: ela conta pelas chaves e pelos ajustes e diz que o livro não veio
  (`Servico.com_app`).

Prova: `tests/test_equipe_adesao_field_23_11.py`. Na bancada (`perc_bancada.py`, 10 técnicos falsos): 2 de 10 prontos
(20%), 5 faltando, 3 sem o app.

### O redesenho do mapa e o vídeo wall em três colunas (26/11/2026)

**Para que serve e quem pediu.** O Levi pediu o Mapa de equipe "do zero": os botões arredondados, o clima mais visual
("você pode estar azul, mais chuva, quando tiver fortalecendo, ficar uma região mais vermelha"), o percurso mais rápido
ao clicar no técnico ("Demorou um pouco para mostrar o percurso") e mais espaço para a linha do tempo ("está cortando muita
tela"). Ele deixou as decisões comigo ("tome as próprias decisões e me mande um protótipo"); o protótipo (na bancada,
`perc_bancada.py` + `prototipo_mapa_equipe.html`, fora do repositório) foi aprovado com "ok sobe". O vídeo wall seguiu a
referência do COS (a sugestão 10, "Videowall do COS: ocorrências, mapa e timeline em três colunas", do Fillipe, 08/11/2026),
com os pedidos dele em cima: "do lado esquerdo [...] as usinas com problema agora, e aí tem quanto tempo, e do lado direito
[...] os eventos de hoje focados nas ocorrências [...] do COS [...] técnico na usina"; "tem que ser que caiba exatamente a
figura do Brasil e não vai ficar sendo necessário dar zoom"; "a cada 20 segundos vai mudar [...] alarmes, chuva e
equipes"; "pode até clicar e dar um zoom automático. Mas é importante ter um botão para voltar pro mapa".

**O que subiu nesta parte (a 1ª de duas):**
- **A chuva do radar** (`equipe_tela.equipe_radar_lista` e `equipe_radar_bloco`; `campo-mapa.js`, "a chuva do radar"): os
  quadros das últimas 2 h da RainViewer (grátis, sem chave; em 26/11/2026 com eco sobre SP, Goiânia e Curitiba), do azul
  (fraca) ao vermelho (forte), debaixo da máscara de fora do Brasil. **O navegador nunca pede à RainViewer**: o Nexus busca e
  repassa (`/t/campo/equipe/radar.json` e `/t/campo/equipe/radar/<caminho>`), como o mapa base (nenhum terceiro vê a região
  olhada). Só quem vê o mapa (`_quem_ve`); o caminho é conferido pela forma do bloco do radar (`_RADAR_CAMINHO`: o Nexus não
  repassa outra coisa); a lista fica 2 min e cada bloco 15 min em memória (no máximo 3.000). Fonte fora = 503 e o mapa
  segue. Na tela, o botão **Chuva agora** liga e desliga (começa ligado; a escolha fica no navegador), com a barra de
  reprodução no pé do mapa; só o quadro da vez fica visível (o oculto não pede bloco), mais transparente de perto (o radar
  vai só até o zoom 7). **O endereço do bloco** (`blocoDoRadar`) monta o molde `{z}/{x}/{y}` FORA do `new URL()`: até
  27/11/2026 ele passava por dentro, o URL() codificava as chaves (`%7Bz%7D`), todo bloco dava 404 e a chuva nunca
  apareceu (só a escala); achado na bancada. Prova: `tests/test_equipe_radar_26_11.py` e
  `test_o_bloco_do_radar_leva_o_molde_sem_codificar`.
- **O percurso aparece inteiro na hora**: a câmera vai em 0,5 s e o traço já vem desenhado (até ali, 1,8 s de voo e ~8 s
  de traço se desenhando, a prévia de 12/11); a reprodução segue na barra, para quem quiser tocar.
- **Técnicos | Usinas e os botões do mapa em pílulas arredondadas**; a gaveta do técnico escolhido mais larga
  (`eq-corpo--sel`, até 540 px).
- **O vídeo wall em três colunas** (`campo/equipe_tv.html`; a conta em `campo/equipe/parede.py`, pura):
  - **esquerda:** as usinas com problema agora (o painel de 12/11), cada cartão com o técnico ligado à ocorrência
    (`tecnicos_nas_usinas`): **na usina** = a situação do mapa (a última posição a até 1 km), "desde" a última chegada do dia
    (o primeiro ponto do dia já na usina conta); **a caminho** = em deslocamento, com o destino da programação e a chegada
    prevista da última saída;
  - **meio:** o mapa com o **Brasil inteiro fixo** (sem arrastar nem zoom de mão; reenquadra quando a tela muda), a
    contagem pelo Agora de Comando > Usinas (`contagem`: críticas, em atenção, sem comunicação, normais), o tipo que **gira
    a cada 20 s** (`GIRO_TV_S`: **Usinas**, onde abre, com a usina em bolinha na cor do Agora e o técnico menor; Chuva, o **último quadro
    do radar, parado** (27/11/2026, Levi: "esse GIF aí do clima, não precisa não, deixa sempre no último": só ele é pedido,
    sem o tocar e sem a barra do tempo; fica a hora e a escala, que diz **Chuva** fraca/forte, e ao lado a chave dos
    **avisos do INMET**: amarelo Perigo potencial, laranja Perigo, vermelho Grande perigo, tracejado o que ainda vai
    começar) e os avisos do INMET, que **se explicam no mouse** (27/11/2026, Levi: "essas linhas aí, elas querem dizer
    tipo perigo, né? Mas o que?": `dicaAviso` mostra o evento e o nível, o que o nível quer dizer, quando vale, o que é e
    o que pode acontecer na usina, o texto do `clima.explica` que o `clima.mapa._geo` põe em cada área; a área do aviso
    futuro ganhou um preenchimento quase transparente, `avisos-area`, só para o mouse achar), por isso o
    vídeo wall lê o clima sempre, sem levar o `clima=1` aos links; Equipes, o foco no técnico), a barrinha do giro, as
    **Equipes em deslocamento** (`deslocamentos`) com a rota tracejada até a usina de destino; o **clique** (o zoom vai
    ao 15 na usina e ao 14 no técnico, `ZOOM_USINA`/`ZOOM_TECNICO`, 27/11/2026: "zoom maior para a gente conseguir ver
    ali a parte da usina"; na tela, o clique na usina também vai ao 15; e o **+ e o − sempre à vista no canto de cima, à
    direita, do mapa**, `tvZoomBotao`, um nível por toque pelo centro, param o giro como o clique, e o − que chega ao
    Brasil inteiro devolve o mapa de sempre; Levi: "botões de dar zoom ou não dar, né, no canto superior direito") numa
    usina, num
    cartão ou num evento dá o zoom com o resumo (o estado, o motivo e o técnico na usina ou a caminho), para o giro, e o
    **Brasil inteiro** volta pelo botão ou sozinho em 45 s; o **Sair** fica sempre à vista no alto do mapa (o do topo só
    aparecia ao mexer o mouse: "Eu não encontrei esse botão");
  - **direita:** as **ocorrências mais recentes do COS** (`ocorrencias_recentes`; 27/11/2026, Levi: "mostrar as
    ocorrências atuais, as que aconteceram agora, as ocorrências mais recentes do COS, e aí mostrar se o técnico chegou,
    se ele está chegando, se ele está em deslocamento"): cada ocorrência aberta, da mais nova para a mais velha, com a
    abertura, há quanto tempo, o grupo e a falha, a última nota do COS com a hora, a OS e o técnico ligado a ela (na
    usina desde, ou a caminho com a chegada prevista; só quem tem o Nexus Field, e a coluna diz isso no pé). A 1ª
    versão (26/11) era uma linha do tempo de eventos (abertura, nota, técnico chegou e saiu) e saiu: "está mostrando
    quem chegou, quem não chegou, quem deixou de chegar". **Não rola sozinha** ("não precisa ficar rolando automático
    não [...] pode até scrollar com um scroll invisível"): a mais nova fica em cima e o resto rola na mão.
    **Duas visões** (27/11/2026, Levi: "Visão técnico, visão ocorrências, do lado direito [...] para a gente ter essas
    duas opções"): os botões **Ocorrências** (onde abre) e **Técnicos** no alto da coluna trocam sem recarregar, e a
    escolha fica no navegador (a tela se relê a cada 2 min). A dos técnicos (`visao_tecnicos`) é cada técnico do Nexus
    Field numa lista só, **pelo horário**, com a hora na lateral como as ocorrências (27/11/2026, Levi: "Tem que ser de
    acordo com o horário mesmo [...] Não separe por tema. Faça que nem nas ocorrências"): a hora é a do último
    acontecimento do dia (a chegada na usina em que está, a saída de quem está em deslocamento, a saída da última usina
    ou o início do dia de quem está parado fora); quem está sem sinal ou sem posição vale pelo último ponto (o mesmo do
    texto: a marca do sinal perdido sai meia hora depois), "dd/mm HH:MM" quando é de outro dia; sem ponto nenhum, vai
    para o fim com "—". Cada um traz a situação (o selo), onde está (a usina e desde quando, o destino e a chegada
    prevista, a cidade) e a ocorrência aberta da usina dele (o grupo do cartão); o clique dá o zoom na usina, ou na
    posição do técnico quando não há usina ligada.
    O cabeçalho da coluna é só o título com a fonte ("Ocorrências mais recentes COS", "Técnicos agora Nexus Field") e os
    dois botões: sem rótulo em cima, sem "da mais nova para a mais antiga", sem hora e sem resumo (27/11/2026, Levi: "não
    precisa explicar da mais nova para a mais antiga [...] Bote só ocorrências mais recentes COS. E os botões, acabou"). O
    seletor não encolhe nem quebra linha (`.eqtv-tipo` nowrap; quem cede é o título): com o título comprido o `.cn-seg`
    empilhava "Ocorrências" sobre "Técnicos" ("dá essa bugada violenta").
  - **O nome da usina vai com "em"/"de", sem artigo** (27/11/2026, Levi: "na União, na Rio do Peixe, na Araputanga, não.
    Em Araputanga, em Matões, em Saturnino"): `situacao.com_prep` ("em Araputanga desde", "chegou em Matões", "saiu de
    Saturnino", "a 0,3 km de União"); só o nome que começa por UFV ou Usina leva "na"/"da". Vale para a visão dos
    técnicos, os eventos do dia e o "a X km de" do mapa. A linha do tempo do percurso segue "Entrou na UFV X" (o nome
    ganha o "UFV" na frente, e aí o artigo é o certo).
  - **27/11/2026, os ajustes do Levi:** abre com o foco nas usinas ("Eu quero que abra focado nas usinas [...] as usinas
    poderiam ficar com bolinha redonda, né? E as equipes um pouquinho menores"): o tipo Alarmes virou **Usinas**, a usina
    é a bolinha (`usinas-bola`, maior quanto mais grave; o losango fica para a tela) e o título é "Usinas, alarmes e
    equipes"; **o que cada cor engloba vai junto da contagem**, no alto do mapa e curto (`parede.CONTAGEM`: o número, o
    rótulo e "usina desligada, rede ou religamento", "inversor, tracker ou string", "o COS não enxerga a usina", "sem
    ocorrência aberta", "o COS não trouxe a usina"; a régua de `comando.usinas.classificar` em palavras, mudou lá, muda
    aqui). A 1ª versão do mesmo dia pôs a legenda num bloco à parte, acima do mapa, e o Levi: "deixou o mapa pequeno [...]
    o foco principal é o mapa". E o mapa acompanha o tamanho da caixa (`ResizeObserver`), porque na bancada o desenho
    ficava com metade dela.
  - Prova: `tests/test_equipe_videowall_26_11.py`.

**A 2ª parte:** o percurso aberto sem recarregar a página subiu em 27/11/2026 (`1f4086c7`, `abrirNoLugar` no
`campo-mapa.js`); o painel da usina na visão Usinas, em 01/12/2026 (ver "O painel da usina" logo abaixo).

### O painel da usina (01/12/2026)

**Para que serve.** Na visão Usinas, o clique numa usina (no mapa ou na lista) mostra, sem sair do mapa, o que está
acontecendo nela e quem pode ir: o Agora do COS, as ocorrências abertas, o aviso do INMET, a chuva agora e os técnicos
mais perto. Era a 2ª parte do redesenho de 26/11/2026 (o protótipo aprovado com "ok sobe" já trazia o painel). Desenho:
`docs/superpowers/specs/2026-12-01-painel-da-usina-mapa-equipe-design.md`; plano: `docs/superpowers/plans/2026-12-01-painel-da-usina.md`.

**As decisões do Levi (01/12/2026, por pergunta):**
- **Técnicos mais perto:** só a posição de HOJE, os 5 mais perto (`PERTO_N`), em linha reta. Ficam fora o "sem
  permissão" e o ponto de outro dia (a regra do Abrir rota: ponto velho não diz onde o técnico está) e a pessoa de teste.
  Pela estrada, só com o OSRM (as fases 2 e 3 do guia, não feitas).
- **Chuva agora:** o MAIOR eco do radar a até 5 km da usina (`RAIO_CHUVA_KM`, o raio dos focos de queimada), no último
  quadro, com a hora dele. Régua em dBZ (`chuva.REGUA`): abaixo de 20 sem chuva; 20 a 29 fraca; 30 a 39 moderada; 40 a
  49 forte; 50 ou mais muito forte.
- **LGPD:** os técnicos aparecem ao abrir o painel, e cada abertura grava "abriu_mapa" com a usina (`usina_id`) ANTES de
  ler qualquer posição. Sem o registro gravado, o painel abre sem os técnicos e diz por quê. A lista do Usinas segue sem
  gravar nada (não há dado pessoal nela). Nenhuma coordenada de técnico vai à página no Usinas (só nome, situação e km).

**De onde vem cada pedaço** (`equipe_tela._painel_da_usina`; cada um que não lê diz que não leu, e o resto vale):
- **O Agora e as ocorrências:** a MESMA fotografia da Ronda COS que pinta a usina (`_cos_por_usina`, a régua de Comando >
  Usinas) e que o vídeo wall lista (`parede.da_usina`, os itens de `ocorrencias_recentes` com a etapa). Sem a fotografia,
  ou sem a usina nela: "O COS não trouxe esta usina agora", e não "nenhuma ocorrência".
- **O aviso do INMET:** o aviso que cobre a usina no desenho em coordenadas do clima (`clima.mapa._geo`, lido sempre,
  como o vídeo wall, sem depender do `clima=1`): o em vigor antes do que vai começar, o mais grave primeiro, com o
  evento, o nível, o que quer dizer, quando vale e o que pode acontecer na usina. O nível do Clima e risco (foco, risco
  de fogo) vai numa linha à parte quando não é "sem alerta".
- **A chuva:** `campo/equipe/chuva.py` (puro) lê os blocos do radar que o Nexus já repassa ao mapa (`_bloco_do_radar`, a
  mesma cópia de 15 min da rota do bloco; `_radar_quadros`, a de 2 min da lista), no zoom 7, e transforma a cor de cada
  pixel em dBZ pela tabela pública da RainViewer (`radar_cores.csv`, a coluna Universal Blue de
  `rainviewer_api_colors_table.csv`). Medido em 01/12/2026: a API pública IGNORA o esquema de cor pedido e devolve sempre o
  Universal Blue, e 100% dos pixels de um bloco com chuva casaram com a tabela. A cor fora da tabela (o radar que mudou
  de cores) é erro (`CorForaDaTabela`), nunca "sem chuva"; o raio perto da borda lê o bloco vizinho.
- **Os técnicos:** `_linhas` (a mesma situação do mapa dos técnicos) e `mais_perto` (puro); o clique abre o percurso do
  dia dele no Técnicos.

**Na tela:** o painel entra no `.eq-lado` no lugar da lista (`?ver=usinas&usina=<id>`), com "Ver todas as usinas" no
alto; a troca é no lugar, sem recarregar (o `usina` é livre no `trocaNoLugar`), e o clique na usina no mapa chama a mesma
troca. A câmera vai à usina (zoom 9, sem afastar) e a escolhida ganha o anel claro com o halo (`usinas-sel`, como o
técnico escolhido). A lista do Usinas sai agrupada pelo Agora (crítico, sem comunicação, atenção, normal, sem leitura;
`ORDEM_AGORA`), com o motivo na linha de cada usina; sem a fotografia do COS, pelo nome, como antes. Estilo: bloco
`eq-pu-*` do `campo.css`.

**Tempo (bancada, 01/12/2026):** 1,4 s com as cópias quentes; a primeira abertura, com o clima frio, ~19 s.

**Prova:** `tests/test_equipe_painel_usina_01_12.py` (a tabela cor → dBZ, a régua, o raio e a borda do bloco, a cor fora
da tabela; as ocorrências da usina; o registro antes da posição, os mais perto de hoje sem o sem permissão nem o ponto
velho, no máximo 5 e sem a pessoa de teste, sem o registro, a usina que não existe, o aviso, a chuva e o radar fora, a
lista pelo Agora, sem o COS, quem vê; a troca no lugar e o JSON do mapa com a usina escolhida).

### As barras por inversor na parede de 6 telas (02/12/2026)

**Para que serve e quem pediu.** Levi, 02/12/2026: o Monitoramento com alarme "ficou legal", mas numa tela só (a de CIMA,
à direita); na de BAIXO, à direita, "os gráficos de barra por inversor [...] todas menos essas que estão com algum problema
[...] por cliente [...] vai ficar atualizando a cada 7 segundos, 7,5 segundos"; e "A primeira tela, tenta fazer tudo caber,
e aí caso não caiba, em 7,5 segundos também se atualiza". A tela das barras foi a escolha dele por pergunta ("Inferior
direita": a coluna da esquerda segue com as Ocorrências e os Técnicos).

- **Onde:** só na parede de 6 telas (`?tv=1&telas=6`, `_monitoramento_tv(b, com_barras=seis)`); a de 1 tela segue só com o
  Monitoramento com alarme e nem lê os inversores ao vivo.
- **De onde:** os inversores ao vivo da MESMA leitura da tela Monitoramento do COS (`andamento.ler_ao_vivo`: SCADA
  `/api/nexus/geracao/scada`, SunOP e SolarEdge, as cópias de 2 s e 15 s), casados com a usina pelo id do cartão (o `pid`).
  Uma fonte fora: as usinas dela entram sem as barras ("sem a leitura dos inversores agora"); nenhuma: o aviso no alto.
- **A conta** é a das barras da tela do COS (`cos/monitoramento.barras`, a cópia em Python do `barrasDaUsina` do
  `static/cos/inversores.js`): a fração da nominal (todos com nominal) ou o kW, a mediana dos que estão gerando (a linha
  tracejada) e a cor do estado da Ronda COS. As usinas são as SEM alarme (`sem_alarme_com_barras`, o complemento de
  `alarmes`), os clientes em ordem alfabética.
- **Compacto para caber** (só nas 6 telas): o cliente numa linha só (o nome, a conta e o total por tipo), o cartão do
  alarme sem a curvinha e mais estreito, as barras mais baixas.
- **As páginas de 7,5 s** nos DOIS painéis (`data-eqtv-paginas="7.5"`, `paginar`, cada um no seu passo) e a página ENCHE:
  o cliente que não cabe continua na página seguinte, cortado entre os cartões, com "Cliente X (continuação)" no alto
  (`data-eqtv-continua`); o título do cliente nunca fica sozinho no pé. Até 02/12 eram 10 s, e o cliente que não cabia
  pulava inteiro para a página seguinte (a página sobrava pela metade). Medido na bancada (dados de exemplo, 49 usinas com
  alarme e 71 sem): o alarme em 5 páginas, a página 2 com 547 dos 570 px.
- Prova: `tests/test_equipe_videowall_monitoramento_01_12.py` (as barras pela nominal e pelo kW, a mediana, o complemento
  por cliente, a usina sem leitura ao vivo, a rota só nas 6 telas e as três fontes lidas).

### O vídeo wall redesenhado (01/12/2026, à noite)

**Para que serve e quem pediu.** O Levi, olhando o vídeo wall no ar, pediu de uma vez (e aprovou o exemplo da bancada com
"Eu aprovo", tirando só o quadro de deslocamento): os focos de fora do país não aparecem; o aviso do INMET só com as
linhas; "Clima" no lugar de "Chuva"; as bolinhas das usinas redesenhadas; o mapa neutro, com o satélite só no zoom; sem
o giro; as colunas trocadas; e, no lugar de "Usinas com problema agora", a visão do **Monitoramento** só com o que tem
alarme, por cliente, nas 2 telas da direita.

- **O clima por baixo da máscara** (`campo-mapa.js`, `nossas`): os avisos, os focos e os anéis entram ANTES da camada
  `fora` (a máscara cheia do mundo fora do Brasil). Caso: "tá pegando uns pontos de um possível incêndio fora do país [...]
  pontos vermelhos no fundo preto". Vale também na tela.
- **O aviso só com as linhas** (`avisos-linha`, `preenche`): o contorno na cor do nível (cheio o que vale agora, tracejado
  o que vai começar) e o preenchimento SÓ no laranja (Perigo, 0,2) e no vermelho (Grande perigo, 0,28); o amarelo (Perigo
  potencial) fica só na linha. Até ali, todo aviso em vigor tinha o mesmo véu de 0,24 ("uma sombra amarelada e umas
  linhas [...] Deixa só as linhas [...] para mostrar ali o que tá laranja, o que não tá"). Vale também na tela.
- **"Clima" no lugar de "Chuva"** no vídeo wall (o tipo `clima`: o radar, os avisos e os focos; "Nem sempre é chuva, né?
  Às vezes tem incêndio também"). A escala do radar segue dizendo "Chuva" (ela é da chuva).
- **O mapa neutro e o satélite no zoom** (só no vídeo wall): a paleta da TV é cinza (`paleta`, `if (D.tv)`: a terra sem
  a mata verde, as vias e divisas cinza; o verde só na borda do Brasil), e o fundo é `auto`: o satélite da Esri entra do
  zoom 8 ao 9,5 (`ZOOM_SAT`) e não pede bloco abaixo do 8. Até ali a TV era fixa no satélite e o Brasil inteiro ficava
  verde ("O mapa todo verde [...] essa visão de satélite a gente pode ter quando for dar zoom. Mas quando não for dar zoom,
  fica uma cor neutra"). Os botões Mapa | Satélite ainda trocam na mão. Na bancada não há a chave da Esri: o satélite só
  se vê no ar.
- **As bolinhas** (`usinas-bola`): a crítica grande, com o fio claro (`--papel`); a atenção e a sem comunicação médias; a
  normal pequena, apagada e sem contorno; a sem leitura só o aro cinza. Sem anel pulsando (a regra de 12/11 segue).
- **Sem giro**: o tipo (Usinas, Clima, Equipes) e o zoom ficam até alguém mudar ("tira esse negócio de ciclo [...] Eu quero
  conseguir clicar e ficar fixo ali"); saíram o giro de 20 s, a barrinha dele e a volta sozinha ao Brasil em 45 s. A
  visão de abertura pode vir no endereço (`?tipo=clima` ou `?tipo=equipes`). A releitura dos dados de 2 em 2 min segue.
- **As colunas trocadas** (só o CSS; o HTML na mesma ordem): na de 1 tela, as ocorrências e os técnicos à esquerda, o
  mapa no meio e o Monitoramento à direita; na de 6, as ocorrências (em cima) e os técnicos (embaixo) nas 2 telas da
  esquerda e o Monitoramento nas 2 da direita.
- **O Monitoramento com alarme** (`_monitoramento_tv`, `cos/monitoramento.alarmes`; regras em `nexus/torres/cos/CLAUDE.md`,
  "Só as com alarme"): a MESMA leitura da tela Monitoramento do COS (o kW ao vivo do SCADA Grid e do SunOP pelo
  Andamento), só as usinas com alarme, por cliente. Os números são os que o Levi pediu ("Usina parada, comunicação,
  inversor fora"): Paradas (vermelho), Sem comunicação e Inversor fora (amarelo), Sem leitura nova (cinza), o total de
  usinas com alarme sobre as monitoradas e o "gerando agora"; cada usina conta UMA vez, no alarme mais grave. Cada
  cliente traz o total dele (as usinas, quantas com alarme, de que tipo, o kW), em ORDEM ALFABÉTICA ("Tenta mostrar um
  total por cliente. E aí a gente vai por ordem alfabética"). O que não cabe vira **páginas de 10 s** que recomeçam
  (`paginar` no `campo-videowall.js`: a página quebra entre clientes, e o cliente maior que a tela entre cartões; cada
  página esconde o pedaço que é da seguinte, `eqtv-fora`). O cartão da usina leva ao zoom no mapa pelo código curto do
  cadastro. Sem a fonte do Andamento ligada, o painel diz. O painel das ocorrências por grupo (`eqtv-cos`) saiu do
  vídeo wall; a ocorrência do COS segue nas Ocorrências mais recentes.
- **O grupo "Rede" virou causa dentro das Paradas** (`parede.py`): "O que é rede? Rede também tem a ver com comunicação" (é
  a falta de energia da concessionária, que para a usina). `grupo()` devolve "parada" e `da_concessionaria()` diz a
  causa; a ocorrência mais recente lê "Sem energia da concessionária: ...". O "Inversor fora" das ocorrências virou
  "Inversor ou string" (no ar, em 01/12/2026, a maioria eram falhas de string com o inversor ligado). Os números do painel
  das ocorrências (`montar`: `total` e um por grupo, a Paradas com "N na usina · N sem energia da concessionária") ficaram
  prontos, mas o painel saiu do vídeo wall.
- **O quadro "Equipes em deslocamento"** no canto do mapa saiu ("Não precisa dessa informação porque eu já tenho técnicos
  agora. E está sempre puxando o último ponto"); a rota tracejada até a usina de destino segue no mapa.
- Prova: `tests/test_equipe_videowall_monitoramento_01_12.py` e os testes do vídeo wall de antes, atualizados. Na bancada
  (dados de exemplo no Monitoramento, `mon_falso.py` no scratchpad), medido: as páginas trocam sem cartão cortado.

### O vídeo wall de 6 telas (01/12/2026)

**Para que serve.** A parede do COS com 6 telas, 3 em cima e 3 embaixo, num PC com 6 saídas de vídeo. Levi, 01/12/2026:
"uma vista para 6 telas [...] o mapa é em 3x2 [...] o mapa pegaria as 2 do meio. As 2 da direita ficariam ali pelas
ocorrências mais recentes e localização dos técnicos, e a da esquerda ficaria o que está em aberto".

- **Onde:** `?tv=1&telas=6` (o botão "6 telas" ao lado do Vídeo wall no Mapa de equipe). A mesma rota, o mesmo portão, o
  mesmo registro da LGPD e os mesmos dados do vídeo wall de 1 tela, que segue igual sem o `telas=6`.
- **A grade 3 x 2 exata** (`.eqtv-seis` no `campo.css`): cada coluna 1/3 da largura, cada linha metade da altura, SEM
  espaço entre as células; cada painel leva a margem dentro da própria tela, e nada cai na emenda. Esquerda (as 2 telas)
  = as usinas com problema agora (o painel do COS, rolando sozinho); meio (as 2 telas) = o mapa, com o título e o
  relógio no alto (o cabeçalho de cima atravessaria as 3 telas); direita em cima = as ocorrências mais recentes do COS,
  embaixo = os técnicos agora, as DUAS à vista (sem os botões de troca e sem a escolha guardada no navegador). O
  cabeçalho e as duas listas são macros do `equipe_tv.html`: a de 1 tela e a de 6 usam o mesmo HTML.
- **As letras** seguem a altura da parede (2 telas): `--eqtv-f` 1,1 vh, 24 px numa parede de 5760 x 2160 (2,2% da
  altura de cada tela).
- **A página ocupa a parede numa janela só.** Num PC com 6 saídas, o Edge em tela cheia cobre um monitor só: quem abre a
  janela por cima das 6 é o `Video wall Nexus.exe` da bandeja (`ferramentas/videowall/`, ver o CLAUDE.md de lá).
- Medido na bancada em 5760 x 2160: esquerda 46 a 1874 px (tela 0 a 1920), mapa 1966 a 3794 (1920 a 3840),
  ocorrências 30 a 1050 de altura e técnicos 1110 a 2130 na coluna da direita; a página não rola; 11 dos 24 cartões de
  uma vez na esquerda (o resto rola sozinho).
- Prova: `tests/test_equipe_videowall_seis_01_12.py`.

### O vídeo wall (12/11/2026)

Levi, com o mockup do COS ("COS · Ocorrências abertas · Usinas com problema agora"): "Prepare um modo vídeo wall que apareça
informações como no anexo 1 do lado esquerdo do mapa!". As escolhas dele no mesmo dia (perguntadas, por serem filtro e
parâmetro): **todas as ocorrências abertas, agrupadas**; a tela se atualiza **a cada 2 minutos**; a lista que não cabe
**rola sozinha, devagar**.

- **Onde:** o botão **Vídeo wall** na barra do Mapa de equipe (só no Técnicos e só com o mapa base) abre, em outra aba,
  `/t/campo/equipe?tv=1` (com o filtro e o clima de agora). É a MESMA rota: o mesmo portão, o mesmo `_quem_ve` e o mesmo
  registro da LGPD ("abriu_mapa", antes de a página sair); o vídeo wall não abre técnico nem percurso (o `tecnico` do
  endereço é ignorado). Sem o mapa base, o `?tv=1` é ignorado e a tela é a de sempre.
- **O desenho** (`campo/equipe_tv.html`, `static/campo-videowall.js`, bloco `eqtv-*` do `campo.css`): sem a casca do Nexus,
  como o modo TV do Mapa de risco (`performance/mapa_tv.html`, o modelo): título, relógio de Brasília, o prazo da sessão
  de quem abriu (`moldura._prazo_da_tv`) e as letras pela ALTURA da tela (`--eqtv-f`, o mesmo desenho em 1080p e em 4K).
  À esquerda o painel do COS; à direita o mapa de verdade inteiro (o mesmo parcial da tela, `campo/_equipe_mapa_ml.html`).
  O Sair, o zoom, os focos e o fundo aparecem ao mexer o mouse e somem em 4 s. O foco começa em **Foco usina** (o painel
  é das usinas; a escolha do vídeo wall fica à parte, `nexus.equipe.foco.tv`). **O satélite é fixo no vídeo wall (27/11/2026**, Levi: "Deixa fixo em
  modo satélite"; sem o botão Mapa | Satélite, `fundoBase` no `campo-mapa.js`). Até ali valia a opção A de 15/11/2026 (o
  satélite só até a próxima recarga), porque a cota grátis da Esri é de 2 milhões de imagens por mês e a TV recarregava a
  página a cada 2 min: presa no satélite, a Full HD gastaria ~760 mil e a 4K ~2,2 milhões, e o satélite pararia para
  todos até o mês seguinte (a conta está sem cartão: não cobra, para). Agora a TV se relê no lugar e recarrega a página
  uma vez por hora (ver "A releitura"): o satélite do Brasil inteiro baixa ~24 vezes por dia, mais o zoom dos cliques.
- **O painel** (`parede.montar`): a MESMA fotografia da Ronda COS que pinta as usinas (`_cos_por_usina`), na régua de
  Comando > Usinas (`classificar`), em cinco grupos, na ordem do mockup: **Usina parada** (o crítico), **Inversores
  desligados**, **Rede concessionária** (o crítico com o problema `rede` do placar da própria Ronda COS, ou a falha de
  concessionária; o religamento de uma usina que a rede derrubou também é dela), **Sem comunicação** e **Outras
  ocorrências** (furto, outra corretiva). **Uma usina é um cartão**, no grupo da pior ocorrência dela (a parada, a rede,
  o inversor, as outras e a comunicação, nessa ordem; no empate, a mais antiga), com "e mais N" quando há outras; no
  grupo, a mais antiga primeiro. O cartão: o código curto do Andamento (`usina_cod`), o nome e o MWp do cadastro, a
  falha (e o equipamento), a última nota da Ronda COS com a hora, a OS (ou "ainda sem OS"), há quanto tempo ("12 min",
  "2 h 12", "1 d 4 h", "6 d") e a etapa (esperando alguém = âmbar; técnico acionado = azul; identificada = vermelho).
  Em cima: Abertas e um número por grupo; embaixo: as usinas sem ocorrência aberta e as sem leitura do COS. Só as
  usinas do mapa (com coordenada) entram, para os números baterem com ele. O PR médio de hoje do mockup ficou FORA: o
  Nexus não tem o PR do dia (sem dado não se inventa). Sem a fotografia, o painel diz "Sem a leitura do COS" e o mapa segue.
- **A releitura, no lugar desde 27/11/2026**: a cada 2 minutos (`RECARREGA_TV_S`) o `campo-videowall.js` pede a mesma
  página por trás e troca só os dados: a coluna do COS (números, cartões e rodapé), a contagem e as equipes em
  deslocamento do mapa, o prazo da sessão e as duas listas da direita (a visão escolhida e a rolagem da mão ficam); os
  dados do mapa (usinas, técnicos, rotas, o zoom de cada usina, o clima) vão ao `campo-mapa.js` pelo evento
  `eqtv:dados`, e a chuva só troca se veio um quadro mais novo. O mapa, o satélite, o zoom e a vez do giro ficam. **A
  recarga inteira é uma por hora** (`RELEITURAS_ATE_RECARREGAR`, depois de conferir o `/saude`), e pega o JS e o CSS de uma
  subida; a troca que quebra recarrega na hora. Com o Nexus fora, fica com o que tem e diz desde quando. Sem JavaScript, o
  `<meta refresh>`. **Cada releitura continua um "abriu_mapa"** no registro da LGPD (~30 por hora com a TV ligada: é a
  mesma rota). A sessão que cai leva ao Entrar (`_confere_sessao_js`).
- **A lista rola** (`campo-videowall.js`): uma altura da caixa a cada 25 s, parando 5 s em cima e embaixo; roda também
  com os efeitos de animação do Windows desligados (sem ela, a lista ficaria cortada).
- **Prova:** `tests/test_equipe_parede.py` (os grupos, a duração, o cartão da pior, a ordem, sem o COS; a rota sem a
  casca, o painel, o refresh de 120 s, o registro da LGPD, o botão, sem o mapa base). Na bancada (`perc_bancada.py`, com
  a fotografia do COS FALSA só nela): 1920 x 1080, 24 cartões rolando, o mapa colorido, os controles ao mexer o mouse.

### O filtro suspenso (10/11/2026)

Levi: "Quero que o visual dos filtros de todas as seções do usinas 360° tenha a estrutura de filtros usando como
referência os filtros de histórico de OS, um filtro suspenso e simples". É o modelo A do Histórico do OS Creator Web
(a barra com a visão, a busca e o botão **Filtros** com quantos estão aplicados; as listas num **painel suspenso que só
vale no Aplicar**, fechar sem aplicar descarta; **uma etiqueta por filtro aplicado**, e o × tira só aquele), que as
Rondas tinham no próprio template de 03/11 a 23/12/2026 (as classes `rd-*`; hoje elas usam o `filtros-os.js`). **As outras telas ganham o mesmo pelo
`static/campo-filtros.js`**: o formulário leva `data-fs` (Central de atenção, Ocorrências, Mapa de equipe, Visão do
responsável, Aprovação de OS e Ranking de pontos) e o script, posto logo depois dele, monta o botão, o painel e as
etiquetas com as `<select>` que já estão no formulário (o rótulo é o da tela; o `onchange` de cada uma sai). O HTML do
servidor e as regras de cada filtro não mudam, e sem o script a tela segue como era. O padrão de cada lista é a 1ª opção
(ou `data-padrao`); a lista com `data-fs-fora` fica na barra (o **mês** do Ranking, que é o período da tela); a lista sem
`name` filtra na própria página e vale na hora (o cliente da Aprovação). **No Mapa de equipe a barra é uma linha só** (Levi, 10/11/2026: "Filtros
pode ficar do lado dos botões de técnico e usina, pense que precisamos aproveitar ao máximo o espaço na tela, essa
informação de Lida em x horas pode ficar na exclamação do mapa de equipe!"): o Técnicos | Usinas, os filtros (com as
etiquetas) e o resumo ficam na `eq-barra`, e o "Lido às" saiu do cabeçalho e mora no "!" do título. **A busca da barra
entra no mesmo campo**
(Levi, no mesmo dia: "o campo buscar e as cores também tem que estar no mesmo padrão viu!"): o script a põe no
`rd-campo rd-busca` (a lupa, a mesma borda, o mesmo fundo e a mesma altura do botão Filtros) e ANTES do botão, como no
Histórico de OS; as cores são as do filtro das Rondas (os tokens do Nexus: o verde no lugar do azul do OS Creator). A Visão do cliente fica de fora (a única lista
dela é o próprio cliente, o assunto da tela). Prova: `tests/test_campo_filtro_suspenso.py` e a bancada (aplicar, a
etiqueta, tirar pela etiqueta).

### O ponto exato e o percurso (10/11/2026)

Pedido do Levi pela sessão Nexus Field (ver a 1ª regra acima). **Ver percurso**, na gaveta do técnico escolhido:
- **Abre no lugar, sem recarregar a página (27/11/2026**, Levi: "Quando eu clico no técnico, ele atualiza o link para
  depois atualizar o percurso, não, ele atualiza o percurso direto"): o clique no técnico (no mapa, na lista, nos eventos,
  no "Ver todos os técnicos" e no Ver percurso com outro período) pede a MESMA rota por trás (`abrirNoLugar`; o registro
  da LGPD é o de sempre, no servidor) e troca só o painel ao lado, a barra do zoom e o percurso no mapa, com a câmera
  direto nele; o endereço muda (`pushState`) e o Voltar do navegador volta no lugar. Só quando o endereço novo é o mesmo
  mapa com outro técnico, período ou painel (`trocaNoLugar`); outro filtro, o clima, o Usinas e o vídeo wall seguem pelo
  link de sempre, e a resposta sem o painel (a sessão que caiu, um erro) também. **A lista dos técnicos abre o percurso
  do dia** (o mesmo `q_ponto` do ponto do mapa; até ali abria só a ficha); quem não tem posição abre só a ficha. Prova:
  `tests/test_equipe_tv_e_percurso_27_11.py`.
- **O período em dias e horas de Brasília** (`?tecnico=<id>&de=AAAA-MM-DDTHH:MM&ate=...`, os dois `datetime-local` do
  formulário, lado a lado desde 12/11/2026, Levi: "podem facilmente ficar lado a lado, assim evitaria gastar mais
  espaço"; o filtro vai junto). O formulário já vem com o dia da última posição do técnico, das 6h às 22h (ou até agora),
  com o `min` nos 7 dias e o `max` em agora. **Fica dentro da guarda:** o início antes dos 7 dias vai para o limite e a tela
  diz ("o início foi para ..."); o fim depois de agora vira agora; o período torto (texto, dia que não existe, só um dos
  dois) ou ao contrário é dito na gaveta, sem 500, e o painel de sempre abre (o registro é o `abriu_mapa` de sempre, porque
  nenhum percurso foi visto). Só do técnico que o painel abre (no piloto e no filtro).
- **De onde vem:** `Servico.percurso` lê o diário de 7 dias deste processo (o mesmo que recebe e grava: o desenho supõe UM
  processo), só da pessoa, no período fechado [de, até], na ordem do instante; o ponto com mais de 7 dias nunca entra.
- **O mapa inteiro primeiro, e a pessoa aproxima** (Levi, 10/11/2026, depois de ver o percurso no recorte dele: "pode
  mostrar o mapa inteiro primeiro, e aí a pessoa pode ir dando zoom e mostrando as cidades e municípios de forma leve e
  fluída, pode estudar como os setores fazem"). O percurso é desenhado no MESMO recorte do mapa dos técnicos
  (`situacao.vista_do_mapa`) e o zoom é do `static/campo-percurso.js`, no modelo do Mapa de risco da Performance
  (`clima-mapa.js`): troca só o `viewBox`; a roda, o arrasto e os dois dedos seguem na hora; os botões (+, -, **Ir ao
  percurso**, **Mapa inteiro**) levam a vista andando (curto com os efeitos de animação do Windows desligados: encurta,
  não some). **O texto e os pontos são escritos em pixels da TELA** (Levi, 11/11/2026, com a imagem do percurso: "mesmo
  eu dando um zoom os municípios ficam bem pequenos, tem que ser responsivo!"): o desenho é mais alto que largo e o
  cartão é largo, então a escala de verdade saía da altura e os 14 px do texto viravam 7. Desde então a vista tem a
  proporção do CARTÃO (o mapa inteiro fica no meio dela) e o script diz no `--eq-un` quantas unidades do desenho valem
  um pixel da tela (a largura da vista sobre a do palco, refeita pelo `ResizeObserver`): o CSS escreve
  `calc(var(--eq-fs) * var(--eq-un))` (de 12,5 px no celular a 14 px na tela larga, por `clamp`, sem largura de quebra nova) e escala o ponto pelo mesmo
  número. Os nomes que se cobrem saem da frente quando a vista assenta (`arrumar`: fica a hora, depois o município do
  percurso, a sigla e o vizinho). **O mesmo zoom vale no mapa dos técnicos e no das usinas** (`data-eq-mapa`; o desenho
  manda `km` e `min`, a menor vista de `VISTA_MIN_MAPA_KM` = 8 km): o ponteiro só é preso depois de andar 3 px, então o
  clique no ponto do técnico continua abrindo o percurso e o que foi arrasto não abre nada; no mapa inteiro a roda para
  baixo rola a página. **O que aparece em cada zoom vem do servidor, por NÍVEL** (`data-n` em cada ponto, hora e
  município): um nível é uma largura da vista em km (`NIVEIS_KM` = 1.200, 500, 150, 40 e 8; 0 = o mapa inteiro). O 1º e o
  último ponto aparecem sempre; os do meio e as horas, no primeiro nível em que ficam longe o bastante dos vizinhos já
  mostrados (`_niveis`: 1,2% da largura da vista para o ponto, 4% para a hora; parado no mesmo lugar, o ponto só no
  último nível e a hora só na lista); o contorno dos municípios e o nome dos do percurso (espaçados, 9%) a partir da
  vista de 500 km (`NIVEL_CIDADES`; com 250 km o percurso de 261 km da bancada, enquadrado, não mostrava cidade
  nenhuma), e o nome dos vizinhos um nível depois. A menor vista é de 1,5 km (`VISTA_MIN_KM`). No mapa inteiro uma
  unidade vale ~4 km: os pontos vão com 3 casas (~4 m) e os municípios com 2 (`_fino`, `_caminho_fino`), senão a linha
  serrilharia de perto. Os municípios são só os da caixa do percurso com folga (metade do lado, no mínimo 0,3 grau): o
  mapa inteiro com todos pesaria a página.
- **O clique na pessoa no mapa já abre o percurso, e o mouse diz quem é** (Levi, 10/11/2026: "Quero que ao clicar na
  pessoa no mapa já apareça o percurso e ao passar o mouse o nome da pessoa e a equipe!"). O link do ponto leva o período
  do dia da última posição dela, das 6h às 22h ou até agora (`equipe_tela._percurso_do_dia`; sem posição ou com menos de
  um minuto de período, abre só a gaveta): cada clique é uma abertura de percurso no registro da LGPD. A dica
  (`static/campo-equipe.js`, o `.eq-dica`) mostra o nome, a equipe e a situação, lidos dos `data-eq-*` do link, com o
  mouse e com o foco do teclado; o `<title>` do ponto saiu (a dica o substitui; o `aria-label` do link diz o mesmo). A
  lista do painel (Técnico e Rotas) segue abrindo a gaveta.
- **A lista da gaveta conta o percurso por usina** (Levi, 11/11/2026: "O percurso do técnico deve ser mais generalista
  por exemplo 'Chegou na UFV X', 'Saiu da Usina X', 'Chegou na UFV X'"; antes, de 10/11, era ponto a ponto agrupado:
  "de 10:28 a 16:38 parado"). `eventos.do_percurso`, pela MESMA regra dos eventos do dia (a usina é o raio de 1 km, a
  saída é o último ponto nela, a chegada o 1º ponto na outra). O trecho andando fica implícito. O nome ganha "UFV" na
  frente quando o do cadastro não diz UFV nem Usina.
- **A lista é uma LINHA DO TEMPO: Entrou, Saiu, Voltou (13/11/2026**, Levi, com a lista da Matões 200 cheia de "Chegou
  na UFV X, depois de 2 min de deslocamento" / "Saiu da UFV X, depois de 3 h 24 na usina": "Tá com muito texto. Eu
  queria mais essa visão de linha do tempo mesmo [...] Entrou, saiu, voltou"). Cada linha do `do_percurso` traz, além
  do `texto` (a frase curta, a do marco no mapa: "Entrou na UFV X", "Saiu da UFV X", "Voltou à UFV X", "Começou na UFV
  X" / "Começou em deslocamento", "Em <cidade>", "Parado fora de usina", "Terminou em deslocamento"), as partes
  `acao`, `lugar`, `detalhe` (o tempo, curto: "40 min de deslocamento", "1 h 30 na usina", "14 min fora") e `repete`
  (o lugar é o da linha de cima). **Voltou** = chegar de novo à usina de onde acabou de sair; o detalhe é o tempo fora.
  A gaveta (`.eq-tl`) desenha a hora (com "até HH:MM" no trecho), um fio com a marca (cheia na entrada e no começo,
  vazada na saída, pequena no resto), a ação em negrito, o lugar SÓ quando muda e o detalhe em letra pequena. O tempo
  na usina só aparece quando a chegada está no período; o deslocamento conta da saída da usina anterior (ou do lugar
  do início), nunca da parada no caminho.
- **Fora de usina, uma linha por cidade: "Em <cidade>" (12/11/2026**, Levi, com a lista repetindo "Parado em
  Guaratinguetá": "deixa bem simples e direto, 'Em garatinguetá' se ele ficou o dia todo vai aparecer só isso o dia
  todo!"; de 11/11 a 12/11 era uma linha "Parado em <cidade>" por parada). As paradas seguidas na mesma cidade viram UMA
  linha "Em <cidade>", do primeiro ao último ponto dela; o andar entre elas não quebra a linha, e o começo ou o fim do
  período andando entram nela quando o ponto é da mesma cidade (a cidade só é lida nos pontos parados e nas duas
  pontas, `municipios`). Parada sem cidade conhecida: "Parado fora de usina". Quem passou o dia todo numa cidade tem uma
  linha só. Prova: `tests/test_equipe_eventos.py` (`test_quem_fica_na_cidade_o_dia_todo_tem_uma_linha_so`).
- **O losango da usina cresce com o zoom** (Levi, 11/11/2026: "O quadrado da UFV continua do mesmo tamanho mesmo eu
  dando zoom"): o `--eq-uz` do `campo-percurso.js` é a raiz quarta do zoom (2x com 16x, 3x com 81x), até 3,2 vezes o
  tamanho do mapa inteiro. O texto e o ponto do técnico seguem do mesmo tamanho na tela.
- **A gaveta** traz o resumo (quantos pontos, de quando a quando, a distância em linha reta somada entre os pontos), o
  "Passou por" com os municípios na ordem e o "Fechar o percurso". Período sem ponto: "Nenhum ponto de <nome> neste
  período", e o mapa de sempre.
- **Cada abertura do percurso vai ao registro da LGPD ANTES de a trilha ser lida** (`abriu_percurso`, o técnico e o período
  em `periodo_de`/`periodo_ate`, colunas novas do `nexus_equipe_acessos`); sem o registro gravado, 503 e nada abre. A fila
  em disco com linhas de antes das colunas (8 colunas) vai ao banco com o período vazio (`gravador._acrescentar` completa a
  linha): sem isso a publicação travaria e as linhas voltariam à fila para sempre.
- **Ritmo e economia:** o celular manda a cada 2 min em deslocamento e mais espaçado parado; o Nexus recebe, não pede.

### As melhorias da bancada (Levi, 08/11/2026)

O Levi viu a tela na bancada: "Gostei bastante! ... inclua também essas melhorias".

- **Filtro por supervisor e por equipe** ("Opção de filtrar por supervisor ou equipe"). Dois selects no alto
  (`?supervisor=<pessoa_id>&equipe=<equipe_id>`, só algarismos, até 12), que enviam na troca (sem JavaScript, o botão
  Filtrar, como o cliente da Visão do cliente). **O supervisor lista TODOS os Responsáveis O&M das usinas do cadastro**
  (23/11/2026, Levi: "lista todos os supervisores no filtro": até ali só os de quem estava no piloto, e o supervisor cujo
  time ainda não instalou o Nexus Field não via os 0% dele na barra do Nexus Field); **a equipe lista só as de quem o mapa
  mostra** (técnico de campo ativo E no piloto). Os nomes são os do cadastro: a equipe de `cadastro_nexus · equipes`; o
  supervisor decifrado da ficha. **Os supervisores do técnico são os Responsáveis O&M das usinas da equipe dele**
  (`usinas.equipe_id` + `usinas.responsavel_om_id`, `_supervisores_por_equipe`; escolha do Levi em 23/11/2026,
  "Responsável O&M da usina"). Até 23/11 era o Supervisor de Campo da região da equipe (`regioes_campo.
  supervisor_campo_id`), mas as Regiões saíram da Base em 13/11/2026 e as 8 do cadastro estão sem supervisor: o filtro de
  produção estava vazio. Medido em 23/11/2026: 9 Responsáveis O&M; das 80 equipes com técnico, 78 têm um só, 1 tem dois
  (o técnico aparece nos dois) e 1 nenhum (só no "Todos"; 1 técnico). O filtro vale para os pontos, as listas, o resumo e o painel do
  escolhido (o técnico de fora do filtro não abre), e vai junto em todo link de técnico e no "Ver todos". **O id que não está
  nas opções (não existe, a equipe de quem está fora do piloto, vem torto) não filtra: mostra todos, sem erro.** Os dois juntos
  valem juntos (sem ninguém, a tela diz "Nenhum técnico do piloto neste filtro."). Não filtra o controle do piloto (é quem
  o administrador põe e tira da coleta) nem as usinas do Abrir rota (o técnico pode ir à usina de outra equipe; estreitar
  seria regra nova, a perguntar ao Levi).
- **O anel do técnico escolhido é branco** ("Ao clicar no técnico o círculo que fica em volta do técnico ser branco, esse
  verde não está dando contraste!"). Anel de 4 px no `--eq-anel` e, atrás do ponto, o `.eq-halo` de 8 px no `--eq-halo`: sobram
  2 px escuros por fora, que o deixam visível no claro (o branco sobre o cartão cinza some). Cor fixa no CSS é proibida
  (`test_tema`): os dois apontam para o `--papel` (#fff) e o `--papel-tinta`, o par que o Nexus mantém igual nos dois temas.
  O escolhido é desenhado por último (dois técnicos na mesma usina caem no mesmo lugar). Prova: o teste do contraste de
  componente (3:1) nos dois temas, pelos tokens do `nexus.css`.
- **O botão Técnicos | Usinas mostra só as usinas** (Levi, 11/11/2026: "esse botão usinas poderia mostrar só as usinas
  no mapa"). `?ver=usinas` é o MESMO mapa do Técnicos (`situacao.desenho` sem ponto de técnico), com as usinas em
  operação do cadastro em destaque (`eq-u--dest`, o nome e o "cliente · UF" na dica) e a lista delas no painel ao lado.
  De 08/11 a 10/11/2026 este botão trazia a tela inteira do Mapa de risco da Performance para dentro desta (o pedido de
  08/11: "quando clica em usinas aparece os alertas das UFVs"); o clima passou ao botão Incluir clima, abaixo (desde 24/11/2026 o Mapa de risco da Performance saiu, e o endereço
  dele abre aqui com `?ver=usinas&clima=1`). `?ver=tecnicos` (o padrão; qualquer outro valor também)
  é a tela de sempre. **Nada de técnico no Usinas**: o serviço das posições nem sobe, o filtro de supervisor e equipe e
  o piloto somem, e a abertura **não grava "abriu_mapa"** na trilha da LGPD: não há dado pessoal ali. Sem o clima pedido
  a página nem vai às fontes do clima. Quem vê é o mesmo `_quem_ve` do mapa (os três níveis e os administradores, desde 17/12/2026), conferido
  antes do botão. A usina é um **losango** nos três desenhos e o técnico é o círculo: com o clima os dois usam as cores
  do semáforo, e a forma é que os separa.
- **O Incluir clima** (Levi, 11/11/2026: 'poderia ter um botão "incluir clima" se apertar vai recolher a barra lateral
  esquerda e vai mostrar os climas os alertas, tanto por usina ou por técnico, por mais que mostre os técnicos os avisos
  tem que ser por usina'). O botão da barra liga e desliga o `?clima=1` e guarda o que está aberto (o Usinas, o técnico,
  o percurso, o painel, o filtro: `_q_do_clima`); o `clima=1` segue em todo link da tela (vai no `filtro.q`; o
  `filtro.tem` é que diz se há filtro de técnico de verdade). Com ele: **(1) o menu do Nexus recolhe** (a página põe
  `menu-recolhido` na raiz, só nela: a preferência guardada em `nexus.menu` não é tocada, e tirar o clima devolve o menu
  como estava); **(2) o desenho ganha o clima**: a área de cada aviso do INMET, os focos da última hora do INPE (o anel
  no foco a até 5 km de uma usina) e cada usina na cor do nível do alerta dela; **(3) um painel à esquerda do mapa lista
  os alertas POR USINA** (`eq-clima`): a conta por nível, o Agir agora e a Atenção em linha (quem pede ação primeiro), o
  Acompanhar recolhido (costuma ser a maioria e afogaria o resto) e as fontes com a hora de cada leitura. Nome de
  técnico nenhum nele, também no Técnicos. **Regra nenhuma copiada**: `_clima` chama o `clima.mapa.montar` do Mapa de
  risco (as mesmas fontes, o mesmo cache, a mesma regra de nível) com a `vista_propria` daqui (`situacao.vista_do_mapa`,
  a do mapa ou a do percurso aberto), e a usina, o aviso e o foco saem nas unidades deste desenho; a camada de fundo é
  a dos avisos (as de calor nem são lidas). **A honestidade é a de lá**: a fonte fora é dita ("O clima não inclui"), a
  fonte lida mas fora do dia também ("Fonte fora do dia"), e com uma fonte sem leitura a usina que ficaria sem alerta
  fica cinza ("Sem leitura completa"), nunca verde. Sem o cadastro do clima o painel diz por quê e o mapa dos técnicos
  segue; se o `montar` quebrar, a tela avisa e segue sem o clima. As cores dos níveis são as do semáforo do Nexus
  (`TOM_DO_NIVEL`). O clima não muda a trilha da LGPD: o Técnicos grava como sempre e o Usinas não grava.
- **O cartão do mapa e os painéis têm a mesma altura** (Levi, 11/11/2026: "a barra lateral tem que ser do mesmo tamanho
  da barra do mapa, pode aumentar a altura do card do mapa e deixa ele com mais qualidade, quero mais cores da grid nesse
  mapa! Talvez a linha dos mapas poderia ficar pulsando levemente em verde grid"). No computador (≥ 1180 px) o cartão do
  mapa, o painel ao lado e o do clima têm a altura da janela (`--eq-alt` = 100vh menos o cabeçalho, no mínimo 520 px) e
  o que não cabe rola dentro de cada um; estreito, o mapa vem primeiro e os painéis descem. O desenho ocupa o palco
  inteiro (`eq-palco`). O verde da Grid está no fundo do cartão, nas divisas, nas usinas e na linha do percurso
  (`--eq-verde`, que escurece no tema claro). **As divisas pulsam de leve**: o contorno dos estados é redesenhado por
  cima numa camada própria (`eq-brilho`, um `<use>` do grupo `#eq-ufs`, que herda as variáveis dela: sem terra, a divisa
  verde), e só a OPACIDADE dessa camada anima, sem redesenhar o mapa a cada quadro. O Nexus para toda animação com os
  efeitos do Windows desligados (o caso do Levi); esta foi pedida por ele, e uma regra própria a mantém (o mesmo trato do
  cartão parado da Engenharia). A legenda embaixo do mapa é só a chave das cores e das formas; o como aproximar está no
  "!" do título.

### Os eventos do dia (10/11/2026)

Pedido do Levi pela sessão Nexus Field, com a imagem do quadro "COS · Timeline, Eventos do dia": "Quero que apareça tipo
ocorrências: Algo nesse estilo". **No painel AO LADO do mapa, à direita, que abre neles** (Levi, no mesmo dia: "A parte
de eventos deve ficar ao lado do mapa do lado direito essa visão de técnico e rotas pode ficar em uma botão do eventos
como 'Técnico e Rotas' ... vai até o limite do mapa e vai tendo a barra de rolagem"): o botão **Técnico e Rotas** leva à
lista de técnicos de antes (`?painel=tecnicos`, com o botão "Eventos do dia" de volta); o técnico escolhido abre a gaveta
dele (o "Ver todos os técnicos" volta à lista). No computador (≥ 1180 px) o painel tem a altura do cartão do mapa
(`--eq-alt`, acima) e a lista rola dentro dele (`.eq-lado--ev`); no celular a lista rola numa altura própria (60vh). Os eventos de hoje dos técnicos que a tela mostra (piloto e filtro), do mais novo ao mais
velho: a hora, o ponto colorido na linha do tempo, o cartão "<técnico> · <o que aconteceu>" com a origem "Nexus Field" e a
etiqueta (abaixo do texto, no painel estreito); no alto a faixa "Agora" e o resumo ("2 deslocamentos · 1 chegada ·
..."). O clique abre o percurso do dia do técnico (o sem permissão, o painel dele), com o filtro. A regra mora em `campo/equipe/eventos.py`, **sem régua nova**: a usina é o raio de 1 km, a saída da
usina é o último ponto nela e a chegada o 1º ponto na outra (a regra dos deslocamentos), o sem sinal é 30 min, e
andando/parado é o `mov` do celular. Os eventos: primeira posição do dia (na usina, na cidade ou "fora de usina"); saiu
da usina; saiu do lugar do início do dia (os pontos parados do começo; a parada no meio do caminho não vira evento);
chegou na usina, com a duração desde a última saída; sem sinal (na hora em que virou, "desde" o último ponto; não com o
sem permissão); sem permissão (na hora do aviso, se hoje). **"Saiu de casa" não existe** (seria dedução: pode ser o
hotel; "sem dado não se inventa", 06/11): é "saiu de <cidade>", ou "de um ponto fora de usina" sem a malha do IBGE.
**O destino (10/11/2026, Levi: "Pode subir o destino do técnico"):** a saída diz "para <usina>; chegada prevista
HH:MM". O destino é o próximo bloco de HOJE da programação do PCM da equipe do técnico ainda não feito, numa usina
diferente da que ele deixa (`eventos._destino`); a programação é a das telas do PCM (`pcm.fonte.ler`, o
`banco_dados.json` do App, a semana ativa e só se for a de hoje; o `cluster` do bloco = o nome da equipe do cadastro; a
usina pelo de-para do Fracttal, `tecnicos_usina._fracttal`; `equipe_tela._programa_do_dia`). **A chegada prevista é a
régua do motor do PCM**: a distância em linha reta do ponto da saída até a usina / 70 km/h x 1,2 (`TRAVEL_KMH` e
`TRAVEL_FACTOR` de `pcm/motor/programacao_v7.py`, copiados em `eventos.VELOCIDADE_KMH`/`FATOR_ROTA`; o teste lê o motor e
avisa se mudar lá): nenhum número novo. A chegada diz "programada às HH:MM" (o 1º bloco da usina hoje). A gaveta do
técnico mostra o Destino enquanto ele não chegou em usina depois da última saída. Sem programação (sábado, domingo, a
semana da virada ainda não publicada, a fonte fora do ar) a saída vai sem destino; a usina do bloco sem coordenada (ou
sem de-para) vai pelo nome, sem a chegada prevista. O evento é um
dict com `instante` (UTC), `hora`, `pessoa_id`, `tipo`, `texto`, `rotulo`, `tom`, `usina_id`, `destino_usina_id`,
`destino` e `chegada_prevista`, sem coordenada: o
videowall do COS pode ler os mesmos (`eventos.da_equipe`), pela área dele.

### Quem vê

**Todo setor da Grid e os administradores, desde 27/11/2026** (Levi: "Quero o mapa de equipe liberado para todo mundo";
a Tela é `de_todos`, como a Caixa de entrada; até ali eram só os setores **PCM, COS, Performance, Supervisão Campo e
Responsáveis UFV**, que seguem como os donos da tela em Base → Acessos). Quem está sem setor no Nexus, ou cujo setor não
se lê, não vê; sem a `NEXUS_PESSOA_HMAC`, só o administrador. É conferido **dentro de cada rota** (`_quem_ve`), além do
portão por setor da Tela. Sessão de cliente: 403 (o cliente nunca vê a posição de técnico). **O aviso ao técnico** (quem
vê a posição dele, no App e no Nexus Field) dizia os cinco setores: com a liberação, o texto de lá tem de dizer "todos os
setores da Grid" (é do chat do App e do Nexus Field). Quem põe o técnico no piloto é só o administrador
(`POST /t/campo/equipe/piloto`, na própria tela). Cada abertura do mapa, de cada rota e de cada percurso (com o período) vai ao registro da LGPD
(`nexus_equipe_acessos`, quem abriu só pelo código HMAC do e-mail). O nome do técnico aparece na tela e nunca vai ao banco
nem ao log.

### Como ligar

Nada liga sozinho; tudo inerte sem a configuração (as rotas respondem 503).
- `NEXUS_CHAVE_CADASTRO` (a do cadastro; sem ela não há técnico nem usina para casar).
- `NEXUS_EQUIPE_MS_CLIENT_ID` e `NEXUS_EQUIPE_MS_TENANT_ID` em Base → Chaves: o ID do aplicativo do App de Campo e o ID do
  diretório da Grid no Entra ID (os GUIDs não são segredo mas ficam fora do repositório público).
- `NEXUS_EQUIPE_GRAVA` = 1 **numa máquina só** (o PC e o servidor não gravam juntos): liga o gravador em lote. Nunca em
  teste. **Desde 09/11/2026 pela tela Base → Chaves → Nexus** (pedido da sessão Nexus Field: a variável só existia no
  `.env` do servidor, que o Levi não alcança): o chaves.json é da máquina (a pasta de dados), então gravada na tela do
  servidor ela vale só lá; a da tela vence a do `.env` ("0" desliga mesmo com o `.env` em 1; Apagar volta ao `.env`); a
  conferência aceita só 1 ou 0. **Vale sem reiniciar:** `gravador.ativo` lê a chave a cada pedido das rotas (a cópia de
  30 s do chaves.json, zerada ao gravar) e o laço do gravador sobe em toda máquina e confere a cada rodada (desligado, só
  dorme). O administrador vê na própria tela (o bloco do piloto) se a gravação está ligada nesta máquina. **Liga ANTES de
  alguém entrar no piloto**: as três rotas do celular respondem 503 ("o Mapa de equipe não grava nesta máquina") onde
  ela não vale, porque quem recebe tem de ser quem grava. **A guarda de 7 dias no banco é da T.I.** (o Nexus não apaga
  livro do banco: `so_cresce`, regra do nexus/dados): sem a limpeza dela, os pontos ficam no banco além dos 7 dias do
  aviso ao técnico. O Levi decidiu em 09/11/2026 ligar no mesmo dia, para o piloto de 1 ou 2 técnicos, com a carta da
  limpeza indo à T.I. junto: o primeiro ponto completa 7 dias em 16/11, então a limpeza tem de rodar até 15/11 (conferir).
  A variável do `.env` (`config.OPCIONAIS`) continua valendo como reserva.
- **O desenho supõe UM processo do Nexus no servidor**: as chaves ativas, o diário, as filas e as cópias do piloto moram
  na memória dele (e no disco da pasta de dados). Dois processos (dois workers) teriam chaves diferentes e respostas
  diferentes para o mesmo celular.
- O piloto: o administrador escolhe os técnicos na própria tela. Padrão: ninguém é coletado. **Pessoa de teste
  (09/11/2026, pedido do Levi pela sessão Nexus Field: testar com o próprio usuário, que não é técnico de campo):** no
  fim do controle do piloto, o administrador põe no piloto qualquer pessoa do cadastro (pelo pessoa_id; as que não são
  técnicas de campo nem estão excluídas), sem mexer no vínculo dela. A decisão leva `teste` = 1 no livro do piloto
  (a coluna nova; as de antes valem 0, e a 1ª regravação as escreve com 0); a coleta dela vale sem o cadastro de campo
  (`aparelhos.piloto_teste`, `servico.Piloto.teste`); o painel a mostra com a marca "teste" e o resumo e a conta do
  piloto não a contam. A identidade do celular continua pelo e-mail exato da ficha.
- Os livros: ver `nexus/dados/CLAUDE.md`. A limpeza do banco é pedido à T.I.: `docs/mapa-equipe-pedido-ti.md`.

### Como provar

`tests/test_equipe_catalogo.py` (o dado no catálogo antes de existir), `test_equipe_token.py` (a assinatura, o `alg`, o
diretório, o prazo, o 401 e o 503), `test_equipe_aparelhos.py` (a chave só como hash, o piloto, o evento),
`test_equipe_pontos.py` (a janela na hora do técnico, a cifra, o diário, os 7 dias), `test_equipe_deslocamentos.py`,
`test_equipe_rotas.py` (o contrato das três rotas, os códigos, o CORS, os limites, a chave e a revogação que sobrevivem
ao reinício sem gravação, o 503 sem leitura boa e na máquina que não grava), `test_equipe_gravador.py` (a união, o que
nunca encolhe o banco, a fila que volta, o jornal aparado, o corte pelo instante), `test_equipe_situacao.py`,
`test_equipe_municipios.py` (IBGE injetado, nunca a rede), `test_equipe_celular_pronto.py` (os ajustes do lote, o que
falta, o reinício que relê do disco, o Piloto), `test_equipe_eventos.py` (os eventos do dia pela regra
dos deslocamentos, sem "casa", o sem sinal e o sem permissão, a ordem e o resumo), `test_equipe_percurso.py` (o percurso do período no serviço,
os 7 dias, o período no registro até o livro, a linha da fila de antes da coluna, os municípios só do disco) e
`test_equipe_tela.py` (quem vê, a rota, o registro pelo
e-mail exato, o piloto, nenhuma coordenada na página nem no JSON, a pré-carga que não abre o mapa; desde a bancada de
08/11/2026, o filtro por supervisor e equipe, o anel branco pelo contraste nos dois temas e o botão Usinas: nenhum
técnico e nenhum "abriu_mapa"; desde 11/11/2026, o Usinas só com as usinas, o Incluir clima nos dois modos (o `montar`
na vista daqui, o menu recolhido, os alertas por usina, o clima em todo link, a fonte fora que não pinta de verde), a
altura do painel, o texto na escala da tela e o pulso das divisas; desde 10/11/2026, o ponto de todos,
o de outro dia com o contorno e sem rota, e o Ver percurso: a ordem, a hora, o período torto, o registro e o 503).
Cada regra de segurança foi provada por quebra de propósito. A bancada só leitura (um técnico falso mandando um lote
pelo `test_client`, o mapa a 1440 px e 375 px sem rolagem de lado) é o passo final da prova.

- **Novo consumidor das posições: a coluna da Minha equipe (30/11/2026).** Levi: "na coluna lateral, uma coluna de localização da equipe"; "onde minha equipe está agora". `equipe_tela.posicoes_do_responsavel(pessoa_id)` devolve `{pode, aviso, linhas, resumo, hora, sem_field}` dos técnicos das equipes em que a pessoa é Responsável O&M (o `sem_field`, desde 01/12/2026: os técnicos de campo dessas equipes fora do piloto, só pessoa_id, nome e equipe, sem posição nenhuma, para a coluna mostrar as rondas deles) (`_supervisores_por_equipe` + `_no_filtro`), reusando `_quem_ve`, `_equipe` e `_linhas`, sem copiar regra. Grava `abriu_mapa` ANTES de devolver qualquer posição (sem o disco, `SEM_REGISTRO` e nenhuma linha); sem responsável escolhido não há posição. Quem vê é quem vê o Mapa (todo setor da Grid e o administrador; o cliente, nunca). A rota `GET /t/campo/responsaveis/equipe/onde?responsavel=<nome>` (`responsaveis_equipe_onde`, `Cache-Control: no-store`, 404 para nome que não é responsável) devolve o pedaço `_minha_equipe_onde.html`; cada abertura é uma linha de LGPD, então a coluna que se relê a cada 2 min enche o registro por quem a deixa aberta. Só rótulo, lugar e o link do percurso saem: coordenada nunca.

## Estrutura de O&M de 10/2026: região de campo e gestor de contrato (08/10/2026)

Levi, 08/10, sobre a "Nova Estrutura O&M Equipe": "pode adaptar, deixa as vagas preparadas". O antigo "Supervisor de
O&M" virou duas figuras: o **Supervisor de Campo** (1 por região de campo; lidera as equipes da região e aprova e fecha
as OS) e o **Supervisor PM** = o Gestor de contrato do BD_Operações (cliente, contrato, SLA), por usina. As pessoas que
eram "supervisor" (o `supervisor_id` dos técnicos) são, na prática, os gestores de contrato. Cadastro:
`nexus/cadastro/CLAUDE.md`.
- **De onde vem** (`visao._Base`): `cadastro_nexus` · `regioes_campo` (nome, base, `supervisor_campo_id`,
  `coordenador_campo_id`, `ordem`), `equipes.regiao_campo_id` e `equipes.codigo`, e `usinas.gestor_contrato_id`. A
  região da usina é a da EQUIPE dela; o gestor é da USINA. Nome de pessoa só pela ficha (`b.nomes`); ninguém = "vaga"
  (`VAGA`), desenhado no azul tracejado (`.cn-vaga`), nunca como erro.
- **Antes da publicação** (o banco sem a aba `regioes_campo`; ela entra quando o Levi publicar o cadastro): a tela não
  quebra, diz "Estrutura de campo ainda não publicada" (`_aviso_estrutura.html`), tudo cai em "Sem região de campo" e
  **só um administrador aprova OS** (o filtro e os cartões de gestor já valem: o gestor está no banco desde 07/10).
  **Ordem:** publicar o cadastro antes do (ou junto com o) push deste código; senão, até publicar, só admin aprova.
- **Filtros** (`_filtros_papeis.html`, Central, PT, Rondas e Aprovação): "Região de campo" (as regiões na ordem da
  estrutura, com o supervisor: "Nordeste 02 · vaga") e "Gestor de contrato (Supervisor PM)"; parâmetros
  `regiao_campo=` e `gestor=` (`*` = todas). O de região do Brasil (`regiao=`) continua, com o rótulo "Região do
  Brasil".
- **Cartões** (`_cartoes_papeis.html`): por região de campo (Supervisor de Campo, Coordenador, base, equipes com o
  código) e, pela alternância, por gestor de contrato. Somas conferidas iguais às dos cartões por equipe.
- **Quem aprova** (`_Base._aprovador`, a mesma para a tela e o portão): Supervisor de Campo da região; vaga aberta =
  Coordenador de Campo da região; sem os dois, ou usina sem região, ou estrutura não publicada = só administrador.
  Administrador aprova sempre. O texto do botão apagado e o do 403 dizem quem aprova aquela OS.
- **Prova:** `test_campo_regiao_e_gestor.py`, `test_campo_aprovacao_supervisor.py`, `test_campo_visao.py` (o
  papel no login) e `test_campo_rondas_pedido_0810.py` (Painel e Sem ronda); mutações (coordenador aprovando com
  supervisor no cargo, gestor aprovando, vaga que não passa ao coordenador, supervisor que não entra filtrado) acusadas.
- **Falta:** a ficha do Supervisor de Campo e do Coordenador com o e-mail do Fracttal (é como o login acha a pessoa); o
  App de Campo ainda escreve a "Região" dele (a equipe), sem a região de campo.

## Aprovação de PT no Nexus (05/10/2026)

A OS da PT (verde) abre `/t/campo/pt/<número>?ativo=<código do ativo>`: a linha da PT (tarefa, ativo, técnico,
atividades da APR com sim/não/NA, respostas NÃO, falta, forçada) e a decisão dela. **A decisão é por linha** (decisão 4
do Levi, 11/10/2026): o App decide cada PT × ativo à parte, e a PT de 3 ativos tem 3 linhas e 3 decisões. Todo link à
tela e todo formulário de decidir levam a linha (`ativo` no link, `codigo` no formulário; "" = a linha sem ativo, como a
da APR do dia); a tela da PT de mais de uma linha lista as outras para trocar (`visao.pt_linhas`). **Sem a linha** (link
ou formulário de antes, ou um código que a PT não tem), a PT de uma linha abre a dela e a de mais de uma **só lista os
equipamentos para escolher**, sem formulário; o `decidir` sem a linha também só aceita a PT de uma linha. Na de mais,
escolher a 1ª seria chutar a qual ativo a decisão vale (revisão adversarial de 11/10/2026: a tela abria calada a 1ª e
o formulário mandava o código dela, por fora da recusa do `decidir`).
- **Quem assina: a pessoa da entrada do Nexus** (a conta Microsoft, desde 20/11/2026; Levi: "Por qual motivo a PT,
  para assinar a PT, você tem que entrar no Fracttal, sendo que é uma coisa exclusiva do app de campo?" e "assinar PT só
  com a entrada do Nexus"). O App confirmou (v363) que não usa nada da conta do Fracttal de quem assina: aplica com o
  token do técnico que pediu e lê só o código do e-mail (`decidida_por_hmac`); o segundo login travava quem assinava pelo
  celular. De 05/10 a 20/11 foi o login do Fracttal do OS Creator ("utilize o login do fractal do OS Creator Web que já
  dá certo!"), quando o Nexus entrava pelo Fracttal. As rotas seguem em `/os/_nexus/...` (`assinatura.py`): `quem` (a
  pessoa da sessão do Nexus, `quem_decide`) e `pt/<n>/decidir` (POST; a coluna `login` diz "Nexus (conta Microsoft)").
  A senha de administrador não tem e-mail: não assina, e a tela diz para entrar com a conta Microsoft. O login do
  Fracttal fica só para ver a assinatura do técnico na APR de antes do App (`assinatura-tecnico`, `voltar`);
  pedido de outro site leva 403 ("Origem recusada."), pela régua da moldura da Performance, a mesma dos POST da Base
  e dos Acessos (`assinatura._de_outro_site`: o `Sec-Fetch-Site` do navegador, só `same-origin`; sem ele, o `Origin`).
  **Não comparar o `Origin` com o `request.host`**: no servidor da T.I. o Nexus não recebe o endereço público no Host,
  e até 30/10/2026 toda decisão pelo navegador levava 403 (uma Responsável UFV, no 1º dia do card de assinar; o mesmo
  POST com `Origin: https://app.gridco.com.br` dava 403 em produção). Prova:
  `test_a_decisao_passa_atras_do_proxy_que_troca_o_host` (falha com a regra antiga).
- **A ida e a volta do login levam a linha** (revisão adversarial de 11/10/2026: só com o número no `next`, quem abria
  a linha do 2º equipamento sem a sessão do Fracttal voltava do login para a 1ª, com o código dela no formulário, e o
  clique seguinte decidia o outro equipamento; num Não autorizo, o App pausaria a tarefa errada). `_login(número,
  código)` põe a linha no `next` (`/os/_nexus/pt/<n>/voltar?ativo=<código>`, que o `_destino_local` do clone aceita) e
  o `voltar` devolve a ela. Levam a linha: o `decidir` sem login (o `codigo` do formulário), o "entre com o seu login do
  Fracttal" da tela (montado no servidor) e o da assinatura do técnico (`assinatura-tecnico?ativo=`, na tela e no
  detalhe da lista do HSEQ). Prova: `test_a_volta_do_login_do_fracttal_traz_a_mesma_linha_da_pt`.
- **Debaixo do `/nexus`** (porta única, 10/10/2026; o servidor até a fase 4, hoje na raiz; com o prefixo, endereço cru cai na
  plataforma de Performance): o `volta` do formulário de decidir é o `request.full_path` da tela, SEM o prefixo;
  `assinatura._volta` confere sem ele (`sem_raiz`) e devolve com ele (`na_raiz`). O `next` do login do OS Creator
  (`_login`) vai sem o prefixo (é o caminho que o clone entende) e o endereço do login, com ele. A aprovação de OS chama
  o clone com `request.url_root` (o cookie que o clone renovar fica no `/nexus/os`). Todo redirecionamento à lista
  (`TELA_PT`) passa pelo `na_raiz`. Prova: `tests/test_prefixo_sair_fracttal.py` e `tests/test_prefixo.py`.
- **Fica salvo:** `nexus_pt_decisoes · fato_decisao_pt` (`nexus/campo/decisao_pt.py`; registrado no `catalogo.py` como
  `decisao_pt`, com o contrato). Grão: 1 linha = 1 decisão sobre 1 linha da PT: as colunas de 05/10 e o `codigo_ativo`
  (o Código do ativo da linha no `pt_app_campo`) e a **`assinatura`** no fim. Pessoa só como HMAC do e-mail
  (`decidida_por_hmac`, o mesmo código do App); motivo mascarado. **Assinatura** (prova do contrato, 11/10/2026: sem ela o
  App v257 leu as duas decisões e não aplicou nenhuma): HMAC-SHA256 com a `NEXUS_PESSOA_HMAC` do texto
  `decisao_pt|pt|codigo_ativo|os|decisao|decidida_em|decidida_por_hmac|motivo` (`decisao_pt.assinatura`, a mesma conta do
  `_nexus_pt_assinatura` do App; mudou num, muda no outro). O primeiro que decide a linha vale: linha que já tem decisão
  do Nexus, ou que o livro do App já mostra decidida, recusa — **menos quando o App recusou a decisão do Nexus**: o App
  escreve no `pt_app_campo` "Decisão do Nexus" = recusada, "Decisão do Nexus em" e "Motivo da recusa"; se nenhuma decisão
  daqui for mais nova que a recusa, a tela mostra o porquê e libera uma decisão nova (`decisao_pt.recusada_pelo_app`). A
  aba `decisoes` de antes (nunca gravada) não é lida.
- **O clique salva na hora; o livro grava por trás** (15/12/2026; um supervisor pelo Teams: "a aprovação de APR é muito
  lenta, o que fazer pra melhorar?", o card parado em "Enviando..."). Medido: o clique levava de 4 a 16 s na mediana de
  cada hora e até 66 s (o uso por hora, `nexus_oscreator_uso_2026_12`, rota `/os/_nexus/pt/<id>/decidir`), porque
  esperava a gravação do livro inteiro de decisões (785 linhas; 6 a 13 s entre a assinatura chegar ao App e a decisão)
  e a releitura de todas as PTs (`visao.esquecer_pt`, 1,2 a 3 s). Agora o `decidir` confere na cópia de 5 min do livro
  do App (a linha que não está nela relê uma vez), confere quem pode e o primeiro que decide no livro **e na fila**,
  manda a assinatura ao App (0,4 s), põe a decisão na fila (memória e `<NEXUS_DADOS>/pt_decisoes/fila.json`) e volta.
  UM gravador (`_gravador`, numa thread; nos testes, dentro do POST) junta a fila numa publicação só: relê o livro de
  decisões conferido, confere de novo cada uma na cópia de 5 min do livro do App (`_conferir_na_gravacao`: a linha
  ainda esperando e sem decisão do Nexus), publica e entrega ao App por trás (`pt_entrega.entregar_por_tras`), sempre o
  banco antes do App. **O gravador não relê o livro do App nem espera a entrega**: na 1ª versão (no ar às 15:30 de
  15/12) ele relia as PTs a cada leva e esperava o App responder (~2,7 s); a volta ficou em ~14 s e o técnico esperava
  22 a 26 s nas assinaturas em sequência (antes, 3 a 14 s). A linha que o painel do App decidiu há menos de 5 min passa
  e o App a descarta (vale a do painel). Banco fora: nada sai
  da fila, e ele tenta de novo em 10 s, 30 s, 2 min e depois de 10 em 10 min; a decisão que o banco gravou e não
  confirmou é reconhecida pela linha, hora, quem e o quê (`_chave`) e não duplica; o reinício no meio não perde (o boot
  chama `decisao_pt.retomar`). A recusada na gravação (o painel do App decidiu a linha entre o clique e a gravação) sai
  da fila e vira um aviso para quem assinou, uma vez, nas telas da PT (`avisos_de`, `_aviso_pt`). Enquanto está na
  fila, a decisão já conta (`decisoes_com_fila`: o card, as "outras" e o sino), e o card diz "Gravando no banco"; quem
  pode decidir não se confere de novo na gravação (a fila não guarda e-mail nem nome). As travas: `_TRAVA_DECIDIR` (o
  clique, e o gravador ao tirar da fila: sem ela, a decisão gravada e tirada da fila entre a leitura do livro e a da fila
  sumia das duas e uma 2ª decisão da linha passava) antes da `_TRAVA_FILA`; a `_TRAVA` (a publicação) nunca junto. O
  tempo que o técnico espera a decisão não muda. Prova: `tests/test_campo_pt_gravador_15_12.py` (7 testes, falham contra
  o código de antes).
- **Quem pode decidir** (Levi, 09/10/2026): o Supervisor de Campo da região da usina (com a vaga aberta, o
  Coordenador), o gestor de contrato da usina, o COS **só no plantão, de sexta 18h a segunda 6h de Brasília e no feriado nacional inteiro** (o feriado desde 21/11/2026, Levi: "Sim, feriado conta como plantão"; o do calendário do Nexus, `decisao_pt.feriados_do_plantao`, sem o ponto facultativo, Carnaval e Corpus Christi: "Não, só feriado nacional"; as mesmas datas no aviso do App; 14/11/2026,
  Levi: "O pessoal do COS pode dar o de acordo a partir de sexta-feira, 6 horas da noite, até segunda, 6 horas da manhã.
  Passou disso, só com o supervisor"; vale o setor COS da pessoa do login em Base → Acessos, pelo código do e-mail, ou o
  vínculo COS da ficha: as 11 pessoas do setor COS não têm ficha, e até ali nenhuma conseguia assinar;
  `decisao_pt.cos_no_plantao`) e um administrador do Nexus
  (`decisao_pt.aprovadores` / `pode_decidir`, conferido no `decidir`; a recusa diz quem pode). **Desde 30/10/2026, o
  Responsável UFV da ficha da usina** (`usinas.responsavel_om_id`, papel "responsável UFV", o 1º da lista de quem
  pode): é a quem o App manda o aviso e a assinatura da PT desde a v314 (30/10, 04:39Z). A pessoa é a do login
  do Fracttal, achada no cadastro pelo e-mail ou pelo nome de UMA pessoa. **Quem pediu a PT nunca a decide**, nem sendo
  administrador: `pode_decidir` compara o código do e-mail de quem assina com o `solicitante_hmac` da linha e, desde
  11/10/2026, também a pessoa do cadastro (`solicitante_pessoa_id`: quem tem um e-mail no Microsoft e outro no Fracttal
  passava)
  (`visao.pts`, o `Solicitante (HMAC)` do `pt_app_campo`, o mesmo código que o App compara). É a regra do painel do App
  desde a 1ª PT real (28/09/2026, aprovada pelo próprio técnico, que também era administrador); o App descarta calado
  a decisão de quem pediu e, como só a 1ª decisão de cada linha vale, a de outra pessoa gravada depois também nunca
  chegaria ao campo (revisão adversarial de 11/10/2026: a supervisora que pediu dava o De acordo, o Nexus dizia
  "salva", o gestor de contrato era recusado com "já tem decisão" e o técnico ficava esperando). Prova:
  `test_quem_pediu_a_pt_nao_a_decide`.
- **Quem aplica é o App, a partir da v257** (pronta numa cópia do middleware; o deploy é do Levi): um timer de 2 em 2
  minutos lê `nexus_pt_decisoes · fato_decisao_pt` (GET aberto) e aplica como o painel dele (o mesmo status, a validade
  de 7 dias a partir da decisão, o PDF anexado no De acordo e a pausa no Não autorizo). As regras dele: (1) vale a 1ª
  decisão de cada PT × `codigo_ativo` (a mais antiga do livro; as outras nunca são aplicadas), decisão aplicada não se
  desfaz e, se o painel decidiu antes, vale a do painel; (2) a linha é achada pela PT, pelo `codigo_ativo` e pela OS, e
  tem de ser uma só; (3) quem pediu a PT não a decide; (4) decisão com mais de 7 dias não é aplicada; (5) **quem pode
  decidir o App NÃO confere** (não tem os papéis da estrutura de O&M): a única trava é o `pode_decidir` do Nexus. Por
  isso o Nexus recusa, antes de gravar, o que o App descartaria e já se sabe na hora (a linha, quem pediu, a 1ª
  decisão): decisão gravada que o App descarta trava a linha aqui e deixa o técnico esperando. Até a v257 entrar no ar, a
  tela diz: "O App ainda não lê esta decisão".
- **O Nexus entrega a decisão ao App** (08/12/2026, `campo/pt_entrega.py`): desde 04/12 o banco só responde aos IPs
  liberados, e o App (plano Linux de consumo do Azure) sai por IPs fora até da lista que o Azure publica: o timer acima
  levava 403 em toda passada, com token ou sem, e a PT assinada aqui ficava "aguardando" no App, com o técnico esperando
  e a PT na lista do responsável (um Responsável UFV mandou o print em 07/12: "as PT estão assinadas e não saem da
  lista"). Liberar IP não resolve; o Nexus chamar o App funciona. Contrato v1 (a porta da assinatura, `X-Nexus-Chave`):
  `POST <base>/app/nexus/pt/decisoes` com `{"versao": 1, "linhas": [...]}`, todas as decisões do livro dos últimos 8
  dias, nas colunas do livro e na ordem dele (o App aplica com o mesmo `_nexus_pt_aplicar` do timer, e a 1ª decisão de
  cada linha é a mesma que ele leria); 200 `{"ok": true, "resumo"}`. Vai pelo gravador por trás, logo depois de gravar no
  banco (sem segurar o clique, esperando o App até 60 s; a entrega que falha não desfaz a decisão) e, de 10 em 10 min, enquanto alguma decisão da janela tem
  a linha da PT ainda "aguardando" no livro do App e não foi recusada por ele. Ausente, a chave `NEXUS_PT_DECISAO_APP`
  (Base → Chaves do Nexus) vale ligada; 0 desliga numa máquina. Prova: `tests/test_campo_pt_entrega.py`.

### O card de assinar a PT (30/10/2026)

Pedido do Levi, pelo chat do App de Campo: "a parte de abrir PT e assinar no e-mail automático deve encaminhar para o
Nexus para eles assinarem por lá ... um layout próprio como se fosse um card no meio da tela dando um blur no fundo e o
supervisor pode assinar, ao assinar ele vê também se tem mais alguma aberta para alguma usina dele".
- **O endereço é contrato com o App** (não muda): `/t/campo/pt/<número>/assinar?ativo=<Código do ativo>` (rota
  `pt_assinar`, template `pt_assinar.html`), o botão do e-mail de PT aguardando da v315, atrás de um interruptor do
  App. O `ativo` vem sempre (vazio = a linha sem ativo); sem ele, a PT de mais de uma linha só lista os equipamentos,
  como a tela da PT. Debaixo do `/nexus` também abre (`https://app.gridco.com.br/nexus/t/campo/...`).
- **O card**: por cima do Nexus desfocado (o véu e o blur da janela da Visão do responsável), uma superfície só, feito
  para o celular (no estreito o card desce até o fim e o fundo rola; botões e linhas com 44 px). Mostra quem pediu,
  quando e há quanto espera, a OS, a tarefa, a usina, o ativo, as atividades críticas e os itens marcados NÃO.
- **Os itens NÃO**: a coluna `Itens NÃO` no fim do `pt_app_campo` (pedida ao App em 30/10: os títulos dos itens
  respondidos NÃO, separados por "; ", sem texto livre; `visao.pts` → `itens_nao`). Sem ela, a contagem
  (`Respostas NÃO`), como antes.
- **A decisão é a de sempre** (`/os/_nexus/pt/<n>/decidir`, com a pessoa da entrada do Nexus desde 20/11/2026): o
  formulário leva `volta` (o card, sem o prefixo) e `card=1`. O Não autorizo pede o motivo antes (o 1º clique abre a
  caixa).
- **O De acordo pede a assinatura desenhada** (26/11/2026, Levi, depois de saber que um operador do COS "só clica e já
  aprova direto": "o certo é ter a assinatura do técnico e a assinatura dele"; "todas as PTs têm que pedir assinatura").
  Até a v364 o painel do Azure exigia o desenho; desde que a decisão veio para o Nexus, o PDF levava só o nome. O card
  tem o quadro (dedo, caneta ou mouse; papel claro nos dois temas) e o De acordo só sai com ele assinado
  (`assinatura_png`, `campo/pt_desenho.py`): o Nexus guarda a imagem cifrada no disco (`<dados>/pt_assinaturas/`, a
  chave do cadastro, o número e o código do ativo de contexto; nunca no banco, que tem leitura aberta) e, com
  o 1 em Base → Chaves do Nexus ("PT: mandar a assinatura do De acordo ao App", `NEXUS_PT_ASSINATURA_APP`; o .env vale sem ela), a manda ao App antes de gravar a decisão (`POST <base>/app/nexus/pt/<n>/assinatura-
  aprovador`, contrato v1 proposto ao App em 26/11; o App recusou ou não respondeu = nada grava). A espera é de até 45 s (`ASSINATURA_TIMEOUT_S`) e o botão diz "Enviando...": em 09/12/2026, no pico da manhã, a rota levou 20 s três vezes (gravou lá) e o Nexus, com os 6 s da lista de relatos, desistia antes ("o App não respondeu (TimeoutError)"; um Responsável UFV mandou o print). A conexão que cai ANTES de o App receber (o `URLError`, `relatos_app.SemConexao`) se tenta de novo sozinha, até 3 vezes em ~20 s (`TENTATIVAS`, `PAUSAS_S`, `ORCAMENTO_S`); a resposta que demora não se repete (o App pode ter gravado). O aviso diz o motivo em palavras ("a conexão com o App caiu", "não achou o endereço do App", "não abriu a tempo"): em 16/12/2026 o servidor perdia conexões de saída desde as 08:55 (o Fracttal também, "Connection reset by peer"), nenhuma assinatura chegou ao App e o card dizia só "(URLError)". O App a desenha no
  quadro "Aprovação" do PDF. As outras telas que decidiam (o detalhe da APR e PT, a tela da PT e a Visão do
  responsável) levam ao card pelo "Assinar o De acordo"; o Não autorizo segue nelas. Prova:
  `tests/test_campo_pt_desenho.py`.
- **Ou por imagem** (05/12/2026, sugestão de 27/11 nas Sugestões do Início: "aceitar o anexo de uma assinatura em tipo
  de imagem, em tamanho pre-definido"): o "Enviar imagem" do quadro (PNG ou JPG, até 15 MB) põe a assinatura no MESMO
  quadro de 600 x 200, no navegador: o papel sai transparente pelo limiar de Otsu (no meio do patamar, para o PNG de
  dois tons), a assinatura é recortada, centralizada com margem e pintada na tinta do quadro; foto sem traço ou de fundo
  escuro (mais de 35% de tinta) é recusada com o que fazer. Daí é o caminho do desenho (o mesmo `assinatura_png`, a
  mesma cifra, o mesmo contrato com o App, que não muda, e o mesmo PDF); o Nexus guarda só, dentro da cifra, `como` ela
  veio (`assinatura_como`: desenho ou imagem). A imagem não fica guardada para as próximas PTs. Prova: os testes da
  imagem em `tests/test_campo_pt_desenho.py`; o recorte, no navegador (foto bege com ruído, PNG transparente, foto
  escura recusada).
- **A volta depois de assinar** (30/11/2026, um supervisor: "toda PT que eu assino ele volta pro Início, aí preciso
  voltar lá, botar o filtro de novo"): todo link que abre o card leva a tela de onde se veio no `de` (a APR e PT com o
  filtro, a Central, a lista do celular, a tela da PT, a Visão do responsável e o sino). Vindo da APR e PT ou da lista
  do celular (`VOLTA_DIRETA`, as que mostram o "salvo"), assinar volta direto para elas, com o filtro; de outra tela, o
  card fica com o salvo e as outras PTs, e o "Voltar" leva à tela de antes. Sem `de` (o link do e-mail), o "Fechar" vai
  ao Início, como antes. Endereço de fora não vira volta (`_de_seguro`). Prova: `tests/test_campo_pt_volta.py`.
- **A PT no sino do topo** (26/11/2026, Levi: "além de receber o e-mail, ele também tem que receber notificação no
  Nexus"): as linhas que a pessoa do login pode decidir agora (`decisao_pt.assinaveis`, sem o administrador por ser
  administrador), a parada há mais de 2 h em vermelho, o clique no card de assinar (`campo/pt_sino.py`,
  `casca._pts_do_sino`). A conta decifra o cadastro (cerca de 1 s por pessoa com as 68 PTs de 26/11): fica numa cópia
  de 90 s por pessoa e se refaz por trás. Prova: `tests/test_campo_pt_sino.py`.
- **Quem pode** é conferido com a pessoa da sessão do Nexus (a conta Microsoft; o e-mail é o mesmo do Fracttal, que o
  portão de setor já usa). Quem não pode lê o porquê, sem botão; quem o Nexus não acha no cadastro lê também que falta o
  e-mail na ficha. **A ficha do Responsável UFV precisa do e-mail** (o do Fracttal): sem ele o Nexus não gera o código
  da pessoa, o laço de hora em hora (`pcm/responsaveis.py`) não a põe no livro de atribuições e o App manda o aviso da
  PT a quem estava antes ou ao COS. Caso de 26/11/2026: duas fichas de responsáveis (57 usinas) sem e-mail, criadas no
  servidor; o e-mail foi posto na ficha DO SERVIDOR e publicado pelo "Publicar no banco" de lá (publicar do PC apagaria
  as duas, que o cadastro do PC não tem).
- **Depois** (assinada, decidida antes ou sem permissão): "Outras PTs esperando nas suas usinas", da mais antiga para a
  mais nova, cada uma no próprio card (`decisao_pt.assinaveis`: as linhas esperando que a pessoa pode decidir, sem as
  que o Nexus já decidiu, menos a que o App recusou). Sem nenhuma: "Nenhuma outra PT esperando nas suas usinas".
- **O link fixo para o celular** (20/11/2026, Levi: "pode fazer um link específico para aprovação de PTs e APRs via
  celular?", depois de uma Responsável UFV não conseguir abrir o App no celular para o De acordo de uma PT de preventiva
  anual): `/t/campo/pt/assinar` (rota `pt_assinar_lista`, template `pt_assinar_lista.html`), para salvar no celular. O
  mesmo card, com as PTs esperando que a pessoa da sessão pode decidir (`decisao_pt.assinaveis`, da mais antiga para a
  mais nova), cada uma abrindo o card de assinar dela. Sem nenhuma, diz isso. Para o COS fora do plantão, diz o plantão
  e quem assina. Para quem o Nexus não acha no cadastro, diz o que fazer. A APR não tem aprovação: o técnico assina no
  App, e ela aparece dentro da PT. Conferido a 375 px e no computador (22 PTs na lista do administrador, em 20/11).
- **A PT que acabou de nascer**: o App publica o livro antes do e-mail (v315), mas a cópia do Nexus é de 5 min; o card
  que não acha a PT relê o livro na hora, no máximo uma vez por minuto (`_RELIDA_PT`).
- Prova: `tests/test_campo_pt_assinar.py`. Bancada de 30/10 (dados reais, só leitura, decisão só na memória): 39 PT
  esperando, 38 com o Responsável UFV na ficha; De acordo e Não autorizo de ponta a ponta, a lista das outras, e o
  celular a 375 px sem rolagem lateral.

## As contas copiadas do App (`nexus/campo/regras_app.py`)

Aprovação e Triagem usam a lógica do App copiada, não refeita, para o número bater com o painel dele.
- `ferramentas/extrair_regras_campo.py` copia do `function_app.py` do App o fecho das funções das rotas
  `gestao/supervisao/fila` e `gestao/prioridades` e as duas réguas da nota. **Atenção e PT saíram da cópia em 05/10**
  (717 linhas a menos): agora são contas nossas. **A `gestao/os` (`_gestao_os`) saiu das raízes em 09/10**, um dia
  depois da tela Ordens de serviço: levou junto só os dois tetos dela; o `test_campo_livros_app.py` prova o livro de
  fechamentos pela Triagem. A cópia leva só a lógica (`ast.unparse`, sem comentários: o repositório é público e os
  comentários do App citam colegas pelo nome).
- `tests/test_campo_regras_app.py` compara cada função com o App pela árvore do código. Falhou = o App mudou: rode o
  extrator e confira a tela. Em 05/10 o v230 mudou `_qualidade_v2` (GPS do início vale como prova); recopiado, código
  `68d4d468251f7d6a`.
- **06/10, App v235 (código `e41fbad895cc8ff4`):** o teste acusou 15 nomes novos no fecho (`_varredura_carregar`,
  `_aplicar_varredura`, `_DONOS`, `_pessoal_fx`, `VARREDURA_CONTAINER`...). Todos vinham de UMA linha nova do
  `_fila_bruta`: antes de ler o Fracttal, ele pega a fila que o relógio do App guarda a cada 5 min no blob do Azure
  para todas as cópias dele. Copiar arrastava o cliente do blob (que abre a conexão do App) e a tabela `fxpessoal`.
  Decisão: `_varredura_carregar` entrou em `FORA` e o Nexus responde `False`, que é o que o App faz numa cópia sem
  armazenamento ("cada cópia lê sozinha, como antes"); o Nexus já relê a própria fila em segundo plano. A assinatura
  dela no App fica em `ASSINATURAS_TROCADAS`. O v235 também mudou:
  - **o relógio da fila:** o `_fila_bruta` mede a idade por `_FILA_CACHE["t"]` (segundos desde 1970), não mais pelo
    `ts` em datetime. O `aprovacao.py` passou a gravar e ler `t` (e `ts` igual, como o App). Sem isso, cada visita da
    Aprovação achava a fila velha e relia as 55 páginas do Fracttal na hora da tela (7 testes acusaram).
  - **página recusada tenta de novo** (`_fx_wo_paralelo`), em vez de jogar a fila inteira fora por uma página. Desde o
    v236: 2 rodadas, UMA espera por rodada (a maior que as recusas pediram, de 5 a 30 s) e depois todas as páginas
    recusadas de novo (no v235 eram 5 s por página, até 60 s somados). No Nexus isso só roda na releitura em segundo
    plano, por cima das esperas do `fracttal.py` (5 s e 10 s); o `Recusado` do Nexus não diz a espera, então o App
    espera 5 s por rodada.
  - Conferido com o banco real, cópia antiga × nova sobre a mesma leitura: Triagem (7, 30 e 90 dias), Ordens com a
    nota de cada OS (2.564 OS em 90 dias, nota média 79) e o veredito das 783 rondas da tela Rondas iguais, valor a
    valor. A fila da Aprovação (balde `_triagem`) não foi lida de verdade: pediria as 55 páginas no horário de campo;
    a função é a mesma árvore de código (o teste confere).
- **09/10, App v256 (código `92772066214dff23`, o mesmo que o `/api/health` do App mostrava às 17:40; o que mudou no
  fecho veio até a v255, a v256 não mexeu nele):** o teste acusou três nomes novos no fecho, `_VARR`, `FxLimite` e `VARREDURA_ESPERA_S`, todos puxados pelo `_fx_wo_paralelo` (v236 e v243), que
  o Nexus chama direto (`aprovacao._reler`). Atrás dessa 1ª asserção havia mais: `SUP_CAP_BACKLOG`, `_qualidade_v2`,
  `_rondas_os_pares` e a `_varredura_carregar` do App (a trocada). Decisão: **as três entram na cópia.** São um
  dicionário, uma subclasse do `ApiError` e uma constante lida do ambiente; nada de Azure (o `_VARR["cli"]` só é
  preenchido pelo `_blob_varredura`, que fica fora do fecho). Só agem no modo `paciente` do relógio do App, que o Nexus
  não usa, e o `fx` do Nexus levanta `fracttal.Recusado`, nunca `FxLimite`. Trocar o `_fx_wo_paralelo` por um nosso
  seria reinterpretar a regra.
  - **O teto da fila:** `SUP_CAP_BACKLOG` foi de 6.000 para 20.000 (v243). O `/api/health` do App dizia, em 09/10 às
    17:22, 6.177 tarefas em verificação; a cópia do v235 lia 6.000. O corte leva o FIM da lista, e com
    `sort=final_date` o Fracttal a devolve da mais recente para a mais antiga (medido na fila real às 18:06: a 1ª linha
    de hoje, a 6.000ª de 02/06; o comentário do App diz que o corte leva as mais recentes, a medida diz o contrário):
    **sumiam da Aprovação do Nexus as mais ANTIGAS**, 175 das 178 tarefas cortadas com 30 dias ou mais, e 18 OS
    paradas há 30 dias ou mais. Prova: `test_fila_de_mais_de_6_mil_tarefas_vem_inteira` (com a cópia velha, 6.000
    contra 6.177).
  - `_varredura_carregar` continua `False`: a do App passou a conferir o blob no máximo a cada 30 s e a trazer o teto
    do relógio, mas sem armazenamento o `_varredura_props` dela devolve None, e ela, `False`. Assinatura nova em
    `ASSINATURAS_TROCADAS`.
  - `_qualidade_v2` (`gps_ronda`, v241) e `_rondas_os_pares` (`respostas`): parâmetro novo, com padrão que mantém o
    resultado; o Nexus chama sem eles.
  - Conferido com o banco real só por GET, as mesmas respostas para as duas cópias: Triagem de 7, 30 e 90 dias igual
    valor a valor (913, 2.243 e 3.168 OS). Aprovação com a fila real lida UMA vez fora do horário de campo (09/10,
    18:02: 6.178 tarefas em 16,8 s, as mesmas 6.178 do `/api/health` do App) e o relógio da conta congelado: cópia
    velha × nova sobre a mesma fila iguais valor a valor nas cinco visões (cartões por região de campo e por gestor, o
    CSV, `idade=30-` e `ver=Sem cadastro`): 2.235 OS, 6.134 tarefas (as 44 sem `final_date` a conta do App não conta),
    661 prontas, 505 pedem olho, 1.069 fora do App, 784 paradas há 30 dias. A velha com o teto de 6.000 mostrava 2.217
    OS, 5.956 tarefas e 766 paradas. O script ficou fora do repositório (ver o fim deste arquivo).
- **15/10, App v269 (código `024648983354f613`, o mesmo do `/api/health` do App às 00:40; a pasta já tinha até a v274,
  que não mexe no fecho):** o teste acusou `_foto_campo_descrita`, nome novo puxado pelo `_contar_fotos`. A v269
  (14/10) mudou a régua da nota em quatro pontos: a foto de campo vale como descrita pela `nota` que o App novo manda à
  parte (o "campo — nota" cortado em 80 caracteres levava a nota inteira em campo longo); `_v2_pede_foto` lê também o
  `fotoReq`, que é como o celular manda (antes a foto pedida nunca disparava); o "não se aplica" não pede foto; e TODO
  campo de texto preenchido conta como observação, não só os com "observ" ou "coment" no nome. Decisão: recópia
  inteira, nada em `FORA` (nada de Azure). **As telas não mudam:** só `_qualidade_os` e `_qualidade_v2` alcançam o
  que mudou, e no Nexus só o `nota_fracttal.py` (o coletor aposentado) as chama; o fecho das raízes da Aprovação e da
  Triagem (74 nomes) é a mesma árvore de código na cópia velha e na nova. Elas mostram a nota que o App grava, e essa
  segue a régua nova sozinha. No `nota_fracttal.py` o item ganhou o `fotoReq` do tipo 9: o `work_orders_subtasks` do
  REST não traz o `attachments_required` (medido em 15/10, 1 GET fora do horário de campo), e a spec do fabricante
  mora numa tabela do App (o porquê na docstring dele).
- **03/11, App v317 (código `3451c2ca3893f6eb`, o mesmo da pasta `app-campo-v317`):** o teste acusou só a assinatura
  do `fx` (as 80 copiadas iguais). A v317 pôs no `fx` do App a reserva da cota para os registros dos técnicos: a leitura
  de fundo é adiada (levanta `FxLimite`) quando a cota está na reserva, cada pedido é contado, e o 429 só espera e tenta
  de novo no pedido crítico. Decisão: **o substituto fica.** É controle de ritmo do processo do App, não conta: o pedido,
  a resposta e o `ApiError` são os mesmos; o Nexus tem o próprio teto (`casca/fracttal_conta.py`: 150 dos 200/min, 90 no
  fundo, sobrando 50 para o App e os robôs) e o `fx` dele segue levantando `fracttal.Recusado`, nunca `FxLimite`.
  Recópia pelo extrator: muda só o cabeçalho, a assinatura e dois imports da biblioteca padrão que a cópia não usa.
- **13/11, App v353 (código `1d90c968dbc08416`):** o teste acusou a `_fx_wo_paralelo` e a assinatura do `fx`. No App, a
  leitura de fundo adiada pela reserva dos técnicos passou a dizer quanto esperar (`FxLimite.adiada` e `espera`), e a
  `_fx_wo_paralelo` paciente espera só isso e tenta até 8 voltas (eram 4 de 60 s). Decisão: recópia; **o substituto do
  `fx` fica** (o do Nexus nunca levanta `FxLimite`, e a cópia lê o `adiada` com `getattr`, valor padrão). No Nexus o
  que muda é só a releitura da fila da Aprovação em segundo plano (`aprovacao.py`, `paciente=True`): com o Fracttal
  recusando, ela insiste até 8 voltas de 60 s em vez de 4. As telas não mudam.
- **22/11, App v368 (código `408ab23a2b7df88c`):** o teste acusou a `_rondas_os_pares`. No App ela ganhou o parâmetro
  `trackers=False`, que pede a coluna `trackers` da ronda (o livro por tracker e as respostas avulsas do "Ver
  trackers"). Decisão: recópia (Levi, 22/11/2026: "pode fazer as duas e subir"). Quem chama dentro da cópia não passa
  o parâmetro: a leitura e as telas (Aprovação e Triagem) não mudam.
- Trocados pelo Nexus no fim do arquivo gerado: `_tabela` e `tabela_qlog` (leem pela fonte do Nexus, `tabelas.py`),
  `tabela` (a dos tokens do Fracttal: só a partição `cadastro`; `tok` e `pt` recusadas), `fx` (Fracttal só GET,
  `fracttal.py`), `ident` (`pessoas.ident`) e `_varredura_carregar` (sempre `False`: sem blob do App).
- O código do App que vale é o da pasta `App_Campo\middleware` do SharePoint. Para saber se é o que está no ar: o
  `codigo` do `/api/health` do App (aberto, só números) tem de ser igual ao `CODIGO_APP` que o extrator grava na
  cópia. O mesmo `/api/health` diz, em `varredura.status`, quantas tarefas o Fracttal tem em verificação (`"2"`) e se
  o teto cortou.
- O cartão "Tempo vs. previsto" do App mostra "+66%", mas a conta é real ÷ previsto: no Nexus sai "66% do previsto".

## Sem Azure, sem coletor

- Nenhum módulo importa o SDK do Azure (`tests/test_campo_regras_app.py` trava). A leitura do Storage do App por SAS foi
  feita e removida em 04/10. Chave do Storage no ambiente não liga nada.
- **O coletor do Fracttal está APOSENTADO** (05/10) e **saiu do código em 08/11/2026**: gastava a cota de 200/min da
  empresa inteira para chegar a uma nota que batia com a do painel do App em só 14% das tarefas (11,8 pontos de
  diferença média). Ficam a LEITURA do livro `campo_nexus` (`banco_campo.ler_tudo`, a reserva da fonte sem a chave HMAC; com o livro
  retirado do banco, pedido de 27/12/2026, ela vem vazia e a tela volta ao App)
  e o `contexto_do_tecnico` em `coletor.py` (o `fonte_pg` decifra o nome com ele); a escrita, o laço, a ferramenta
  `coletar_campo.py` e o `NEXUS_CAMPO_COLETOR` saíram. Religar seria código novo: nunca no horário de campo, uma máquina
  só, e nunca o nome do técnico nem o endereço da usina em claro (o `items_log_description` do Fracttal traz o endereço).
- A Aprovação de OS lê a fila do Fracttal (55 páginas, ~5.500 tarefas, 0,5 s entre pedidos), mas **a tela nunca
  espera** (Levi, 05/10: "fica carregando infinito"; o log mostrava a leitura de 1 min ou mais e, à noite, 4 a 26
  páginas recusadas com 429, e cada visita recomeçava do zero). `aprovacao.py` relê em segundo plano, uma leitura por
  vez, quando a fila tem mais de 10 min; mostra a última fila boa e quando foi lida; depois de recusa, 5 min sem
  tentar. A cópia do App nunca relê na hora da tela (`FILA_TTL_S` vai para "sempre" a cada visita). Medido em 05/10:
  a visita responde em 0,01 s. Não abra essa tela em teste no horário de campo.
  - **Sem rajada e sem reler a cada deploy (13/10/2026)**: com o deploy automático, cada push reinicia o servidor. A
    releitura saía em 6 de uma vez (no teto de 4 por segundo do `fracttal.py`: ~60 páginas em ~15 s, acima dos 200 por
    minuto da empresa: o 429 do App, do OS Creator e das fotos), ao subir e a cada 10 min com alguém em Rondas ou
    Aprovação. Agora sai `paciente` (2 de uma vez, 1 min de pausa depois de uma recusa), e a última fila boa fica em
    `dados/campo/fila_aprovacao.json.gz` (com a hora da leitura; a OS aprovada pelo Nexus sai dela também): o boot a
    põe na memória em toda máquina, sem Fracttal, e o `aquecer` só relê se ela tem mais de 10 min. Prova:
    `tests/test_subida_sem_rajada_13_10.py`.
  - **O gargalo** (Levi, 05/10: "por que demora se o histórico do OS Creator carrega tão rápido?"): o REST do Fracttal
    entrega no máximo 100 tarefas por pedido (limit=1000 devolve 99) e a fila tem ~5.500, então são 55 páginas de
    ~1,1 s; até 05/10 saíam uma por vez com 0,5 s de folga (~90 s). O histórico do OS Creator pergunta outra coisa: o RPC
    com o login da pessoa, com período e "criado por" filtrados no servidor (poucas OS). Agora `fracttal.py` deixa 4
    pedidos ao mesmo tempo, no máximo 4 por segundo, e em segundo plano tenta de novo depois de um 429 (5 s, 10 s); a
    fila é lida ao subir o Nexus (`aprovacao.aquecer`, 20 s depois; `NEXUS_CAMPO_AQUECER=0` desliga; desde 16/11/2026 a
    conta e a releitura do boot entram na fila de subida, uma tarefa de aquecimento por vez, e o pré-filtro e as
    contas do `manter_quente` também: `nexus/casca/CLAUDE.md`, "A fila de subida"). Medido: fila
    inteira em ~20 s.
  - **A fila INTEIRA, sem período** (Levi, 08/10: "não deve ter filtro 'OS fechadas nos X dias' ... ficar preso nessa
    visão é foda"): a conta do App (`aprovacao.fila_toda`; a cópia devolve 200 linhas por chamada e as páginas são
    juntadas) só conta por janela, e `aprovacao.FILA_INTEIRA` = 3650 dias (o teto do `_janela`) pega toda OS em
    verificação. **Contada por OS** (05/10: "ele não consegue aprovar uma tarefa em si, e sim uma PT ou uma OS";
    `_por_os`): a espera é a da tarefa mais antiga, a nota é a pior. A criação é o `creation_date` da OS, que vem na mesma
    linha do REST; datas em Brasília (o Fracttal fala UTC). Medido em 05/10 (90 dias): 1.827 OS e 4.736 tarefas.
  - **O quadro por fatos (05/11/2026)** (Levi, 04/11: "No nexus, em campo app crie uma aba de aprovação de OS. Pode fazer
    por cima da aba Aprovação de OS, refaça com essas regras e deixe algo bem fácil e dinâmico para os supervisores!"; no
    quiz: todos os supervisores veem; "uma a uma pelo card, tem que ter um botão de aprovar logo após todo o score e
    avisos, deve ser possível também aprovar mais que uma de uma vez!"; três colunas). A lista por usina, os seis
    indicadores e a barra da idade (18/10) saíram; o endereço velho (`ver=`, `por=`, `balde=`, `idade=`, `vista=`) abre
    o quadro. Desenho: `docs/superpowers/specs/2026-11-05-aprovacao-por-fatos-design.md`.
    - **As colunas** (`nexus/campo/prefiltro.py`, `classificar`; medidas nas 30 OS de 26/10, relatório "Pré-filtro da
      Verificação: fatos primeiro"). **Não OK**: foto anexada mais de `NEXUS_PREFILTRO_HORAS_TARDE` (24) h depois do
      último fechamento da OS no App; pegou 4 devolvidas e nenhuma aprovada. A anexação é o `Last-Modified` do arquivo no
      S3 (o REST de anexos não dá data); o fechamento, em cada linha do `qualidadelog` da OS, a maior entre a hora do
      celular (`dev_ts`) e a da chegada no servidor (`server_ts`), e a última das linhas (`fechado_app` na conta pronta;
      sem ela, a anexação não é julgada). A chegada conta porque o celular sem sinal sobe o fechamento e as fotos juntos
      dias depois (era Não OK falso). Só as fotos das tarefas do App são julgadas, pelo id da tarefa: na OS mista, a tarefa
      fechada fora do App tem as fotos anexadas na hora dela. Também **Não OK** (as regras de 05/11/2026, abaixo): tarefa
      do App executada em menos de 2 min com foto, e 2 ou mais respostas vazias na mesma tarefa. **Em dúvida**: foto
      repetida (dHash de 256 bits dos 75% de
      cima, SEM o carimbo do App, que muda a cada anexo; diferença até `NEXUS_PREFILTRO_DIF` 12; captura de tela, sem
      "GPS " na descrição, só até `NEXUS_PREFILTRO_DIF_PRINT` 4, porque telas parecidas enganam), tarefa fechada fora do
      App, foto que não abriu no Nexus (upload cortado), uma resposta vazia por tarefa, GPS fora do Brasil ou longe das
      outras fotos, campo com foto faltando. **Pronta**: nenhum fato. A OS fica na pior coluna; um fato com fotos ou
      respostas ainda por ler já a põe na coluna pior, com "Faltam ... por ler"; sem fato e sem as duas leituras, ela fica
      em **Ainda conferindo** (abaixo do quadro: aprova pelo cartão, não entra no lote; o cartão diz o que falta). A OS
      **fechada inteira fora do App não espera foto nenhuma** (05/11/2026): as fotos não mudam a coluna dela (Em dúvida
      pela tarefa fora do App; a foto atrasada só se mede contra o fechamento no App); **mas espera as respostas** (desde
      a regra da resposta vazia, que vale para ela e a põe em Não OK): até a leitura rápida passar, "Faltam as respostas
      por ler" e fora do lote. A regra do App de antes
      (já devolvida, foto divergente, ronda com pendência; `aprovacao.motivos`) virou só aviso, sem mudar a coluna.
      **A nota do App abaixo de 80 é motivo de Em dúvida desde 09/11/2026** (Levi, pelo Scrum master: "Em OS 8159
      aprovação de OS diz que está aprovado porém a OS tem nota 50 no app (...) tem que ter 'motivo da nota abaixo de
      80'"; até ali era aviso e a OS caía em Pronta): o aviso `nota` é o motivo em destaque do cartão, com o porquê, os
      critérios em que a tarefa perdeu pontos pela "Composição da nota" que o App grava (`campo/nota_app.py`; a
      composição do fechamento da OS com a MESMA nota, o mais novo: `aprovacao._composicao_de`). Sem a composição no
      livro, diz "o App não guardou a composição desta nota". A ronda fica de fora (a nota dela vem com as falhas).
      "Menos de 5 min no App" e "subtarefas respondidas" não separaram na medição de 26/10 e ficaram de fora.
    - **As quatro regras de 05/11/2026** (Levi: "Tempo curto, resposta vazia, GPS fora da usina, foto faltando / consegue
      adicionar"; "pode seguir!"; `prefiltro._regras_rapidas`), medidas nas 30 OS da medição de 26/10 relidas do Fracttal
      em 05/11 (só GET, fora do horário de campo; o cru fica fora do git). No código final, das 15 devolvidas 3 vão a Não
      OK e 6 a Em dúvida; das 15 aprovadas, NENHUMA a Não OK e 4 a Em dúvida.
      - **Tempo curto** (Não OK): tarefa do App com `real_duration` (o tempo do início ao fim no App, em segundos, na linha
        da fila: `x["exec_s"]` em `aprovacao.fila_toda`) abaixo de `NEXUS_PREFILTRO_MIN_EXEC_S` (120) e com foto
        anexada. 0 ou sem dado não julga. Pegou 2 devolvidas (10 s com 9 fotos; 59 s), nenhuma aprovada. O "Execução
        (min)" do livro do App NÃO serve: inteiro em minutos e 0 em 40% das 400 últimas linhas (medido em 05/11).
      - **Resposta vazia** (`prefiltro.respostas_vazias`): obrigatória de texto (tipo 1 e 6 do Fracttal) respondida só com
        "N/A", "na", "ok", "sim", "positivo", "feito", "realizado", "x", só pontuação, ou com o nome da tarefa; "Não se
        aplica" marcado não conta. **Não OK com 2 ou mais NA MESMA tarefa**, Em dúvida com uma por tarefa: a MPM aprovada de
        13 tarefas tinha um "N/A" em cada uma de 3 (contada por OS, caía em Não OK); a devolvida, quatro "N/A" numa só.
        O "menos de 12 caracteres" do desenho saiu: pegava resposta boa (número de série, "Motor", "QGBT"). Vale para a
        OS fora do App (as respostas estão no Fracttal). 6 devolvidas e 2 aprovadas com alguma.
      - **GPS** (Em dúvida): a foto do App com o GPS (o que o App grava na descrição: "campo · GPS lat,lon · hora") fora
        do Brasil (a caixa do mapa de risco) ou a mais de `NEXUS_PREFILTRO_GPS_KM` (5) km da MEDIANA das fotos do App da
        OS. **Não contra o ponto da usina no cadastro**: em 7 das 30 OS todas as fotos davam de 12 a 2.058 km dele, com as
        fotos batendo com a tarefa (o ponto do cadastro é que está errado; vale a revisão do cadastro). A 2 km, uma usina
        grande aprovada caía (fotos a 2,02 km da mediana). Pegou 2 devolvidas (uma foto a 199 km; fotos a 18 km) e 1
        aprovada (todas as 329 fotos em Bogotá). A coordenada nunca vira texto na tela: só a distância.
      - **Foto faltando** (Em dúvida; `prefiltro.fotos_faltando`): campo cuja pergunta diz "mínimo N fotos" com menos
        fotos do campo. A foto é do campo pelo nome que o App põe nela (os 80 primeiros caracteres do campo; casam os 60
        primeiros). Só nas tarefas do App (a anexada pelo Fracttal não diz o campo). 2 devolvidas e 2 aprovadas: sinal
        fraco, por isso só Em dúvida. O "tipo 9" (campo de foto) não apareceu nas 30 OS.
    - **A leitura rápida, por trás** (`prefiltro_fundo.conferir_meta`, thread `nexus-prefiltro-respostas`, declarada de
      fundo no porteiro, aberta junto com a das fotos em `pedir_conferencia`): de cada OS do escopo, a lista de anexos e
      as respostas (`work_orders_subtasks/?folio=`), 2 GET e nenhuma foto baixada; guarda o id (o mesmo da leitura das
      fotos), o campo e o GPS de cada foto, as respostas vazias e os campos com foto faltando. Separada da das fotos de
      propósito: medido no Raio-X em 05/11, 21:33, a thread das fotos passa o tempo todo baixando do S3 ("esperando a
      rede", 0,3 OS por minuto), e as quatro regras não precisam de imagem. Lê também a OS fechada inteira fora do App.
      Mesma ordem, releitura, espera depois do 429 e teto por volta da das fotos; `META_V` muda quando a conta muda (a
      OS de versão velha é relida). Memória e `dados/campo/prefiltro_meta.json.gz` (gravada como a das fotos, abaixo).
    - **Fora do pré-filtro** (abaixo do quadro, com o motivo; aprova pelo cartão; **não entra na conta** das OS
      esperando, Levi 05/11/2026: "O que tiver fora do pré filtro não é contabilizado"): religamento, pelo tipo ou pela
      tarefa, e a etiqueta PERFORMANCE (Levi, 04/11: "religamento remoto ou religamento real não entra, nem OSs com
      etiqueta de performance!"); a etiqueta CHAMADOS e as OS criadas pelo COS, como nas OSs em verificação do Painel.
      **A ENGENHARIA entra no pré-filtro** (Levi, 05/11/2026: "Engenharia entra no pré filtro"; `prefiltro.ETIQUETAS_FORA`
      olha todas as etiquetas da OS); no Painel ela segue de fora (`verificacao.etiqueta_fora`, a regra de 29/10). Com
      isso a leitura de fundo passa a conferir também as OS da Engenharia (um GET por OS). Quem é do COS vem da última
      conta (`verificacao.cos_guardado`, a da volta).
    - **As fotos, por trás** (`nexus/campo/prefiltro_fundo.py`): depois de cada releitura da fila (`aprovacao._reler`) e
      no boot com a fila do disco (`_preparar`), uma thread `nexus-prefiltro` declarada de fundo no porteiro confere as
      OS do escopo sem fatos (ou cujas tarefas mudaram), a mais nova primeiro: UM GET de anexos por OS no Fracttal
      (`work_orders_attachments?folio=`, 100 por página) e as imagens pelo S3, fora da cota de 200/min; no máximo
      `NEXUS_PREFILTRO_POR_VOLTA` (150) OS por volta e `NEXUS_PREFILTRO_PAUSA_S` (2) s entre elas (também depois de um
      erro). **O 429** (o Fracttal recusou pela cota) espera `ESPERA_RECUSA_S` (60 s) e segue com a próxima OS; com
      `RECUSAS_POR_VOLTA` (5) recusas seguidas a volta para e guarda o que leu (até 05/11/2026 parava na 1ª e só voltava
      na releitura da fila, 10 min depois). **Só o que muda a coluna** (05/11/2026, "Tem 730 OSs conferindo fotos, veja
      se travou algo para seguir"; medido em produção: 72 OS conferidas em 90 min, com 522 OS fechadas inteiras fora do
      App, 2.664 tarefas, uma com 66, na fila de leitura na frente das 728 feitas pelo App): a OS sem tarefa do App não é
      lida, e na OS mista só as fotos das tarefas do App são baixadas (a repetida entre uma foto do App e uma de fora não
      é mais vista; a OS mista já é Em dúvida pela tarefa fora do App). Quem é do App vem da conta pronta da fila
      (`aprovacao.tarefas_do_app`, sem refazer a conta); sem ela, lê como antes. **A OS conferida é relida** (revisão de 05/11/2026): ela é lida
      minutos depois de entrar na verificação, e a foto anexada dias depois só existe depois; relê uma vez quando a janela
      de 24 h desde o fim no Fracttal fecha e, depois, uma vez por dia enquanto espera, baixando só as fotos novas (o id é
      o caminho no S3). As OS novas passam na frente das relidas. Foto que não baixou deixa a OS sem fatos (meia leitura
      nunca vira Pronta); três falhas seguidas e ela espera 6 h. Foto que baixou e não abre fica "não abriu", sem hash.
      Fica o hash, a hora de anexação e o campo, nunca os bytes. **Sem miniatura** desde 05/11/2026 (Levi: "nem
      precisa mostrar a foto de cara não... pode mostrar o nome das fotos e se a pessoa clicar ela vai abrir o card da
      OS"): a imagem ainda é baixada, porque a repetida compara a própria imagem (a mesma foto em dois campos ganha nome
      e carimbo diferentes), mas não se guarda miniatura e a rota `/t/campo/aprovacao/foto/<id>` saiu; as miniaturas de
      antes (`dados/campo/prefiltro_fotos/`) saem quando a OS deixa a fila.
      Memória e `dados/campo/prefiltro.json.gz`, gravada durante a volta no máximo a cada 2 min (`GRAVAR_A_CADA_S`) e
      sempre no fim dela (cada push reinicia o servidor; desde 02/12/2026: era a cada 10 OS, e com os fatos em 108 MB e a
      leitura rápida em 44 MB cada gravação custava 3,3 s e 1,6 s de processador, a `nexus-prefiltro-respostas` a 95% de
      um núcleo no Raio-X; o texto agora vai ao compactador de uma vez, 0,9 s e 0,5 s; prova:
      `tests/test_campo_prefiltro_gravacao_02_12.py`); a volta carrega o
      disco antes de ler, a OS que sai da fila sai dali com as miniaturas e a fila vazia (soluço) não apaga nada. Medido
      nas 476 fotos da medição: 10 ms de CPU e 144 KB por foto, 16 fotos por OS. **Onde roda** (`prefiltro_fundo.ligado`):
      `NEXUS_PREFILTRO` decide quando dito (0 desliga); sem ele, segue o `NEXUS_CAMPO_AQUECER` (o servidor lê, o PC não;
      a cópia de prova põe 0). **A visita só lê memória** (nem Fracttal, nem banco, nem S3).
    - **O cartão** (2ª rodada, 05/11/2026: o modelo do cartão do Quadro da equipe da Engenharia, "porém com o botão
      aprovar"; a coluna e o cartão com o fio na cor da coluna, o cartão na superfície 2), nesta ordem: no topo a OS em
      **verde Grid, sem sublinhado** ("tire esse underline estranho!") e os dias; logo abaixo o **motivo da coluna em
      destaque** (`apq-motivo`: "Sempre destacar o motivo de estar em dúvida ou não OK! tem que estar bem visual e
      acessível"): o fundo e o fio na cor, o ícone e a mensagem na cor da coluna, sem repetir o nome da coluna (3ª rodada:
      "tire esse 'EM DÚVIDA' da OS deixe só a mensagem em laranja"), com os fatos que puseram a OS ali
      (`prefiltro.TIPOS_DO_MOTIVO`: tarde, tempo, vazia, repetida, gps, foto faltando, não abriu, fora do App e, desde
      09/11/2026, a nota do App abaixo de 80); em Fora do pré-filtro e Ainda conferindo (o que falta ler: as fotos, as
      respostas e o GPS), o
      mesmo bloco, neutro; depois a tarefa (a 1ª, "e mais N") com a nota do App ao lado (pequena; "Fora do App" sem ela);
      a linha de baixo com quantas tarefas, a UFV e o cliente (o ativo já vem no título: "não precisa repetir o nome do
      ativo abaixo, ao invés disso bote a quantidade de tarefas"); os outros avisos (a regra do App, as fotos por ler); e
      o pé com o técnico (as iniciais), quando as fotos foram conferidas e, na ponta direita, o **Aprovar** pequeno. A
      caixa de marcar é a do Nexus (o fundo da superfície e o fio; marcada, o verde com o visto), não a nativa, branca no
      tema escuro. **A barra lateral** (3ª rodada: "clica no número da OS ou no próprio card da OS e abre uma barra
      lateral detalhando qual é a pendência, em que tarefa é (...) poupa informação inicial e vai aprofundando"): o
      número e o cartão (fora da caixa e dos botões; o Enter também) abrem a barra das Rondas (`rd-gaveta`, 1/3 da tela à
      direita), que busca `/t/campo/aprovacao/<id>/detalhe` (`_aprovacao_detalhe.html`, só memória, 404 fora da fila):
      a OS, a coluna, a UFV e o responsável; cada fato com a prova (a hora do fechamento no App e cada foto atrasada com o
      campo, a tarefa e a hora de anexação; os pares repetidos; as tarefas fechadas fora do App; a tarefa e o tempo do
      tempo curto; cada resposta vazia com o campo e a tarefa; a foto longe com a distância; o campo com "N de M fotos");
      as tarefas da OS (pelo App com a nota e os avisos do App, ou fora do App); e o estado das fotos e das respostas. O número de cada foto e o "Abrir o card da
      OS" abrem o card do OS Creator (`NexusOsCard.abrir`, status "Em Verificação"), onde as fotos estão; o "Baixar o PDF
      da OS" é o do OS Creator (`POST /os/api/os/pdf`, o mesmo das OSs em verificação do Painel; Levi: "Quero o botão de
      baixar o PDF da OS!"); o Aprovar da barra é o do cartão. Logo depois do score e dos avisos vem o **Aprovar** = o Concluir do OS Creator (`POST /os/api/os/<id>/concluir` com
      `{folio}`, a rota do Painel do responsável e do OS Creator Web: status 3 + recalculate + reconferência da data de
      fim), com o login do Fracttal de quem clica; IRREVERSÍVEL, pede confirmação; o 401 vira "Entre no OS Creator com a
      sua conta do Fracttal". Aprovada só com `ok: true` na resposta: sem a sessão do Nexus, o portão dá 302 para /entrar
      e o fetch recebe 200 em HTML, que NÃO é aprovada ("A sua sessão do Nexus acabou"). A conferência
      (`POST /t/campo/aprovacao/<id>/conferir`: só sai da fila guardada o que o Fracttal já não tem em verificação, 1
      pedido de leitura; ninguém esconde OS da fila) tira o cartão, e a cópia da fila em disco é regravada uma vez por vez
      (`aprovacao._regravar`: a que chega durante outra só marca que falta). A leitura (a fila de verificação, a hora em
      que foi lida, as notas do App e quantas OS tiveram as fotos conferidas) fica no "!" amarelo do título, não no canto
      (Levi, 05/11/2026: "pode deixar no disclaimer da exclamação em amarelo").
    - **O lote**: caixa de marcar só em Pronta e Em dúvida (não na OS com "Faltam ... por ler", que pode virar Não OK),
      "Selecionar todas" por coluna e "Aprovar as marcadas (N)", com a confirmação que diz quantas e de que coluna. Uma OS
      a cada 4 s (`PAUSA_LOTE_MS`: cada aprovação custa 5 a 7 pedidos ao Fracttal), com o andamento; para no que se
      repetiria em todas (401 do Fracttal, 403, 429 e 5xx, a sessão do Nexus e 3 erros seguidos), e o outro erro fica no
      cartão e o lote segue. O quadro é montado na visita e não muda sozinho na frente da pessoa.
    - **Prova no Fracttal de verdade (05/11/2026)**: a OS 18630 (TESTE - PA, TESTE100-CHSC1), criada pela rota da OS
      tradicional com 3 fotos (duas iguais), posta em Em Verificação e lida numa cópia local do código novo (a fila só com
      ela, sem ler a fila inteira no horário de campo): caiu em Em dúvida com "Foto repetida: p03 é a mesma imagem de p01"
      (as duas miniaturas baixadas do S3) e "fechada fora do App"; o Aprovar do cartão concluiu, a conferência tirou o
      cartão e o REST leu de volta o status 3. Para pôr uma OS de teste em verificação: a OS "já realizada" com
      `to_in_review` nasce Em Processo (o Fracttal ignora calado); vale `api.mudar_status_os(wid, 2)` na sessão de quem
      entrou (rota de prova só da cópia).
    - **Pendente** (05/11/2026): o veredito no banco (o fato `fato_prefiltro_os`, a medida da sombra contra a decisão do
      supervisor; a Task 6 do plano); e, para as capturas de tela do mesmo layout (que só mudam os números), um hash maior
      (32×32), a medir nas 30 OS antes de mudar a regra.
    - **Filtros**: o Responsável O&M da usina vai ao servidor (`responsavel=`, "*" = todos; quem entrou pelo Fracttal e é
      responsável já vem nele, `_responsavel_logado_pelo_cadastro`; o responsável e o cliente vêm do cadastro pela usina
      do Fracttal, `visao.usinas_do_fracttal`). **Todos os filtros vão ao servidor desde 15/11/2026** (com 30 cartões por
      seção, o filtro na página só enxergaria os 30): o cliente (`cliente=`) no painel Filtros; a busca (`q=`: OS, UFV,
      cliente, responsável e técnico, sem acento) responde enquanto se digita, pela rota `aprovacao/cartoes` (300 ms
      depois da última tecla; o endereço e o link do CSV acompanham). **Usina e técnico também vão ao servidor (15/11/2026**, Levi, pelo chat do Comando: "tem que
      ter o filtro de usina [...] Também tem que ter o filtro do técnico, que seria quem executou a OS [...] a ideia seria
      já vir filtrado na usina correta"): `usina=` é o id do cadastro (o de `/t/comando/usinas/<id>`; o "Aprovar N OS em
      verificação" do prontuário manda `?usina=<id>`), ligado pela usina do Fracttal (`por_nome` leva o `usina_id`);
      `tecnico=` é o nome de quem executou ALGUMA tarefa da OS. A usina pedida no endereço abre com o responsável em
      Todos (o responsável do login cortaria a usina de outro); a usina sem OS na fila abre vazia, com o nome do cadastro
      na lista. O nome repetido na lista leva o cliente (em produção há duas "Linhares 1": a da Axis, id 27, e a da
      Thopen, id 96). O total diz o recorte ("na Usina X", "executadas por Y"). Prova: `test_campo_aprovacao_filtros_15_11.py`.
    - **Tipo de tarefa e Etiqueta, e a barra no padrão do Histórico de OS (25/11/2026**, o Otávio, pelo Levi: "Tipo por
      Handouver, MPA/MPS [...] e também de quem solicitou, por exemplo: Performance, COS etc ---> Para esse sei que o
      pessoal usa uma etiqueta"; o Levi: "no estilo histórico de os do os creator web, com o mesmo estilo e
      funcionalidade"). O formulário passou do cartão suspenso (`data-fs`, `campo-filtros.js`) ao componente do Histórico
      (`data-fo`, `static/filtros-os.js`, regra em `nexus/casca/CLAUDE.md`): a busca na barra, o painel com as listas
      digitáveis, o Aplicar e as etiquetas. Os dois filtros novos são **de marcar** (`<select multiple>`, `?tipo=` e
      `?etiqueta=` repetidos), no servidor como os outros: a OS entra se ALGUMA tarefa dela tem um dos tipos marcados
      (e uma das etiquetas), comparados sem acento e sem caixa. O tipo é o `tasks_log_task_type_main` e a etiqueta o
      `labels` das linhas do Fracttal que a fila já guarda (`regras_app._FILA_CACHE`, as do pré-filtro;
      `_tipos_e_etiquetas`): **nenhum pedido novo ao Fracttal**. As opções são o que a fila inteira tem, na grafia do
      Fracttal. A OS com a etiqueta PERFORMANCE ou CHAMADOS segue "Fora do pré-filtro" (a regra de 04/11): o filtro só a
      acha lá. O `_url` da torre passou a levar todos os valores de um filtro de marcar (o CSV levava só o 1º). **O plano
      da preventiva** (o Levi, testando no mesmo dia: "pesquisei por MPA e não filtrou nada"; escolha dele, "No Tipo e na
      busca"): no Fracttal o tipo é só "Preventiva" (221 OS na fila de 25/11/2026) e o MPM, MPT, MPQ, MPS e MPA vêm no
      nome da tarefa. O Tipo de tarefa mostra "Preventiva MPA", "Preventiva MPS"... (o código `MP` + uma letra como palavra
      inteira no nome; sem código, "Preventiva"; `_tipo_da_tarefa`), e a busca passou a procurar também o nome das
      tarefas, no começo de uma palavra ("MPA" acha "MPA - Limpeza" e não "Limpar"). A OS com Etiqueta PERFORMANCE ou
      CHAMADOS conta zero no total do quadro (ela fica no "Fora do pré-filtro", que não entra na conta). **Criado por
      (setor)** (o Levi, no mesmo dia: "criado por, aí bota entre parênteses setor, aí performance, engenharia, chamados e
      assim por diante"; o COS do Otávio não é etiqueta no Fracttal): lista de marcar `?criado=` com o setor de quem criou
      a OS (`code_create_by`, e sem ele o `created_by`) no livro `nexus_setores`. Sai da mesma conta que acha o COS
      (`verificacao.criadores_cos`, feita pela leitura de fundo e guardada 10 min; ela passou a guardar o setor de toda
      pessoa com setor, `setor_por_codigo`/`setor_por_nome`, e `setor_do_criador` lê): a visita não lê nada. Quem criou
      sem setor no Nexus não entra em opção nenhuma. Prova: `test_campo_aprovacao_tipo_etiqueta_25_11.py`.
    - **As fotos citadas aparecem na barra lateral (16/11/2026**, Levi: "Aprovação de OS quando tiver algo que cita
      Fotos tem que carregar as fotos!"): em cada fato que cita foto (foto tarde, repetida, que não abriu, GPS longe), a
      miniatura de cada uma (`loading="lazy"`) com o nome embaixo, que segue abrindo o card; a miniatura abre a foto
      inteira por cima da tela (`dialog#apq-foto-grande`), NÃO numa aba: conferido em produção em 17/11, o S3 do
      Fracttal manda a foto como "binary/octet-stream" (o `<img>` reconhece; a aba nova baixaria o arquivo). A
      barra abre só da memória, como antes; cada imagem vem da rota `aprovacao/<id_wo>/foto/<id>`, que lê a lista de
      anexos da OS no Fracttal (1 pedido, guardado 10 min por OS, `prefiltro_fundo.endereco_da_foto`) e leva (302) ao
      arquivo no S3; só foto da OS da fila e só https; o Fracttal fora dá 503 e a barra segue. O endereço e a imagem não
      se guardam (o id é o caminho no S3; o resto do endereço pode mudar). O cartão do quadro segue sem foto (05/11/2026:
      "nem precisa mostrar a foto de cara"). Prova: `test_campo_aprovacao_fotos_16_11.py`.
    - **O desenho de 15/11/2026** (Levi, "desenho: Ok" às duas réguas recomendadas na revisão da Usinas 360°): **30 OS
      por seção de cada vez** (`POR_VEZ`; as três colunas, Ainda conferindo e Fora do pré-filtro), com o **Ver mais** no
      pé da coluna, que pede os próximos 30 à rota `aprovacao/cartoes?secao=&de=` (o cartão é o mesmo,
      `campo/_aprovacao_cartao.html`, sem repetir o que já está na página). Até ali a página mandava a fila inteira: em
      15/11, 2.175 cartões, 3,48 MB, de 3 a 6 s para montar. O número da seção é o TOTAL do recorte (não os 30); a OS que
      sai (aprovada e conferida) desconta um do número, do total e do começo do Ver mais. "Selecionar todas" virou
      **Selecionar as mostradas**. **A idade sem cor** (a fila ia de 70 a 177 dias: qualquer limite pintava quase tudo;
      a mais antiga vem primeiro), no cartão e na barra lateral. **O Aprovar verde cheio só na Pronta**; nas outras
      colunas e no Fora, de contorno (no cartão e na barra lateral). Prova: `test_campo_aprovacao_desenho_15_11.py`.
      CSV (leva os filtros do servidor): OS, dias, criação, fim, Responsável O&M, usina, cliente, técnicos, tarefas, nota do App,
      a coluna ("Fora do pré-filtro (motivo)") e os motivos. No celular as colunas deslizam de lado dentro do quadro.
      Prova: `test_campo_aprovacao_responsavel.py`, `test_campo_aprovacao_visual_0511.py` (a 2ª rodada),
      `test_campo_aprovacao_gaveta_0511.py` (a 3ª), `test_campo_prefiltro.py`, `test_campo_prefiltro_fundo.py` e
      `test_campo_prefiltro_sinais_0511.py` (as quatro regras de 05/11 e a leitura rápida).
  - **A conta pronta (18/10/2026, "Está demorando muito para carregar")**: a regra do App sobre a fila inteira leva uns
    3,5 s só de conta (medido em 18/10 com uma fila falsa de 5.500 tarefas), mais a leitura das notas no banco, e a
    cópia de 5 min (`leitura.ler`) vencia entre uma releitura e outra: quase toda visita pagava, e cada filtro de região
    fazia a sua. Agora `aprovacao.fila_toda` guarda a conta da fila inteira até a fila mudar (`_PRONTA`, pela hora da
    leitura), feita logo depois da releitura e ao subir com a fila do disco (`_preparar`), e a tela filtra sobre ela. A OS
    que sai da fila (`tirar_da_fila`) sai da conta pronta também, e fica anotada por 20 min para a releitura que começou antes não a devolver ao quadro (08/11/2026). Prova: `test_a_visita_nao_refaz_a_conta_da_fila`.
  - **A conta do App em pedaços (16/11/2026, desempenho)**: a regra copiada devolve no máximo 200 linhas por chamada e
    percorre a fila INTEIRA em cada uma, e a `fila_toda` a chamava uma vez por página. Medido com a fila de verdade
    (6.511 tarefas, 33 páginas): 215 mil passagens por tarefa e 7,7 s de processador com tudo quente (23 s frio); no
    reinício das 21:13 de 16/11 a conta do boot (`nexus-fila-conta`) usou um núcleo inteiro por 22 s. A regra copiada
    não se edita: `aprovacao._linhas_da_fila` faz UMA chamada sobre a fila inteira (o resumo, os baldes, a janela) e
    entrega a fila à regra em pedaços de uma página (`_PEDACO`), cada tarefa uma vez, sem as repetidas (vale a 1ª, como
    na regra), juntando as linhas na ordem dela (a espera, a maior primeiro; sem data, no fim; o empate na ordem da
    fila). O que a regra relia a cada chamada (o cadastro, as notas, as rondas) vale pela conta inteira (`_DA_CONTA`).
    As duas marcas são da thread que faz a conta (contextvars): outra thread e qualquer chamada fora da conta veem a
    fila inteira e leem como sempre. As quatro funções da cópia são embrulhadas por fora (`_embrulhar_a_copia`: ao
    importar a `aprovacao`, antes de cada conta inteira e depois de a `leitura.limpar_cache` recarregar a cópia, que
    volta sem o embrulho; a suíte inteira pegou isso em 16/11, quando o teste novo só passava sozinho); o arquivo da
    cópia não muda, e o teste de fidelidade compara o arquivo. **Se o total em
    pedaços não bater com o que a própria regra contou na fila inteira, vale o caminho de antes, página a página, e o
    log avisa** (a regra do App mudou de um jeito que os pedaços não acompanham: por exemplo, uma conta que dependa de
    outras tarefas da fila). Na fila de verdade: as mesmas 6.425 linhas, na mesma ordem, com o mesmo resumo, em 0,4 s
    (de 7,7 s); a `fila_toda` inteira, 0,5 s. Prova: `tests/test_campo_aprovacao_em_pedacos_16_11.py` (a regra de
    verdade sobre 450 tarefas de mentira, com repetida, sem data e fora da janela).
  - **A conta sem refazer o que não muda (05/11/2026, desempenho)**: a 1ª visita depois do deploy esperou 97 s (o Raio-X:
    "trabalhando" na `/t/campo/aprovacao`, 15 presos em 24 h). A cópia da regra devolve 200 linhas por chamada e a conta
    junta ~28 páginas; a cada página a fonte (`fonte_pg._do_app`) remontava o registro do App inteiro e as rondas, e cada
    visita que chegava com a conta em curso fazia outra ao lado. Agora a fonte monta cada tabela uma vez por leitura dos
    livros (a hora deles invalida), uma conta por vez (`_CONTA`: quem chega espera a em curso e leva a pronta), e o boot
    com a fila do disco velha começa a conta enquanto a releitura anda (as fotos esperam a fila relida). Medido no PC,
    fila de 5.500 tarefas sobre o registro e o cadastro reais: a conta fria de 6,5 s para 3,3 s. O que sobra é a regra
    copiada refeita por página (o laço da fila e o par das rondas): não se edita aqui. Prova:
    `tests/test_campo_aprovacao_conta_rapida.py`.
  - **O portão do Aprovar do Nexus saiu (18/10/2026, Levi: "pode tirar a rota antiga!")**: de 08/10 a 18/10 o Aprovar
    chamava `POST /os/_nexus/aprovacao/<id>/aprovar`, que só deixava o Supervisor de Campo da região da usina ou um
    administrador; a rota, o `aprovar_os.py` e a conta de quem aprova por região saíram do servidor. Desde então aprova
    quem o Fracttal deixar, pelo Concluir do OS Creator (o do cartão, acima). O papel de quem entrou pelo Fracttal, que as
    outras telas usam para vir filtradas, mora em `papel.py`. **Até 08/10 o script desta tela não rodava** (um
    `confirm()` com quebra de linha dentro da string): um teste roda `node --check` no script.
    **Cuidado com a cota:** cada reinício do Nexus relê a fila (55 páginas; as rondas aprovadas vêm do arquivo desde 06/10); em 05/10, com
    muitos reinícios seguidos, o Fracttal passou a recusar (429). Em desenvolvimento, `NEXUS_CAMPO_AQUECER=0`.

## Peças em `nexus/campo/`

- `visao.py`: as contas nossas (acima), sobre os fatos (`_fato`, `_rondas_ligadas`, `pts`, `_ultima_os_por_usina`) e
  a validação por foto (`validacoes_por_foto`). `decisao_pt.py`: a decisão da PT no banco (acima).
- `responsaveis.py`: a Visão do responsável (acima): `Nomes`, um leitor por fonte, os alertas e a linha de cada bloco,
  `montar`, `bloco`, `soma`, e os leitores das janelas (`serie_diaria`, `tabela_meta`, `disp_diaria`,
  `os_disponibilidade`); desde 18/10/2026, a Limpeza (`limpeza`), as paradas abertas (`paradas_abertas`) e o bloco
  Manutenção (`manutencao_fonte`, `alertas_manutencao`, `linha_manutencao`, `com_manutencao`, `limite_do_pedido`).
- `central_usina.py`: a Central da usina (04/11/2026, acima; desde 12/11/2026 a conta que alimenta o prontuário da
  usina, a página da aba): a busca, os técnicos, as ocorrências e a Segurança da
  usina escolhida; o resto é a linha dela na Visão.
- `visao_cliente.py`: a Visão do cliente (05/11/2026, acima): o recorte por `cliente_id`, o status pelo tempo real,
  as OS, os chamados e a próxima visita por usina, os 5 números e a ordem; a leitura do tempo real pela ponte.
- `os_do_cliente.py`: a OS do cliente pelo retrato `fato_tarefa_os` (08/11/2026); desde 16/12/2026 só a reserva do card
  quando o Fracttal não responde.
- `os_completa.py`: o card do OS Creator para o cliente (16/12/2026), pelo REST do Fracttal, com a conferência da usina
  antes das subtarefas e dos anexos, e o PDF do OS Creator sem os Recursos.
- `chamados_do_cliente.py`: os chamados de equipamento do cliente (16/12/2026), pela cópia do quadro de Garantias.
- `versao_cliente.py`: as contas das versões do cliente das telas (08/11/2026, acima; hoje as Rondas), funções puras.
- `equipe/` (Mapa de equipe, 08/11/2026, acima): `__init__.py` (réguas e livros), `token_ms.py`, `aparelhos.py`, `pontos.py`,
  `deslocamentos.py`, `situacao.py`, `municipios.py`, `piloto.py`, `acessos.py`, `jornal.py`, `servico.py` e
  `gravador.py`. As rotas e a tela ficam em `torres/campo/equipe_tela.py`.
- `relatorio_usina.py`: o relatório da usina em PDF para o cliente (04/11/2026, acima): os meses, os temas, os dados
  das telas donas e o PDF (reportlab, a paleta e a fonte dos outros relatórios).
  `manutencao.py`: a conta pura do bloco Manutenção. `tarefas_os.py`: o laço que lê as tarefas das OS do Fracttal e
  grava o `nexus_os` (acima); desde 31/10/2026 é também o leitor de OS que a lista central do OS Creator usa (as mesmas
  funções e a mesma paginação, e a volta entrega a ela as abertas que leu; regra no `nexus/dados/CLAUDE.md`). `responsaveis_graficos.py`: a geometria dos gráficos das janelas (SVG).
  `chamados_acompanhamento.py`: os chamados de garantia no banco (acima). `ocorrencias.py`: as ocorrências com plano
  de ação (o livro `nexus_ocorrencias`, acima). `zeladoria.py`: a Zeladoria (acima), pura: as leituras, a zeladoria
  do Fracttal pelas três tarefas, as recomendações, a evolução por cliente, a situação, os números e a fila.
- `livros_app.py`, `fonte_pg.py`, `tabelas.py`: os livros do App no formato que as regras copiadas consultam
  (`query_entities`, `get_entity`); erro de leitura fica anotado e vira aviso.
- `aprovacao.py`, `triagem.py`: as telas pelas regras copiadas (`aprovacao.os_na_fila` e `tirar_da_fila` servem à
  conferência da OS que o card aprovou, `aprovacao_conferir`). `leitura.py`: cópia de 5 min e `limpar_cache()` (que também
  recarrega a cópia das regras); a entrada vencida sai a cada leitura (a chave da fila leva a hora da leitura: sem a poda, cada releitura deixava uma chave que ninguém lia de novo; auditoria de 08/11/2026).
- `pessoas.py`: `identidades.json` e a tabela dos tokens só na partição `cadastro`.
- `coletor.py` e `banco_campo.py`: o que sobrou do coletor, que saiu do código em 08/11/2026 (`coletor.py` ficou só com o
  `contexto_do_tecnico`; `banco_campo.py`, só com a leitura do livro `campo_nexus`).
- `fracttal.py` e o **porteiro do Fracttal** (31/10/2026): cada pedido do `ler` tira a vez no porteiro do Nexus ANTES de
  pegar uma das 4 `_VAGAS` (`fracttal_conta.reservar_vez()`), e os laços do Campo que leem o Fracttal por trás se
  declaram fundo no alvo da thread (`fracttal_conta.de_fundo`: `nexus-tarefas-os-banco`, `nexus-chamados-banco`,
  `nexus-fila-fracttal` e `nexus-ronda-checklist`); laço novo que lê o Fracttal se declara do mesmo jeito, senão conta
  como clique. Regras em `nexus/casca/CLAUDE.md`, "Pedidos ao Fracttal: o contador e o porteiro".

Telas: `templates/campo/*.html` + `static/campo.css`; filtros pela URL.

Prova: `tests/test_torre_campo.py` (nenhuma tela com Azure, moldura ou "Abrir no App"), `test_campo_responsaveis.py`
(a Visão do responsável), `test_campo_ocorrencias.py` (as ocorrências com plano de ação), `test_campo_visao_cliente_0511.py` (a Visão do cliente), `test_campo_chamados_acompanhamento.py` (os chamados no banco), `test_campo_visao.py` (as
contas nossas, a Central em três visões e a aprovação da PT com o login do OS Creator, banco falso), `test_campo_ronda_avulsa.py` (lançar, cobertura, selo, recusas, anulação, catálogo; 08/10: vala do App, sensor em três estados, anulação sem dia nem usina, o caminho de gravação que a importação usa), `test_campo_importar_avulsas.py` (a importação da validação por foto com planilha sintética: de-para exato, data mais recente, "Sem foto", a pessoa que tem de ser uma ficha com e-mail, gravação, conferência linha a linha, idempotência, fora do fato de ronda), `test_campo_rondas_pedido_0810.py` (Rondas de 08/10: colunas e dica da duração, Fotos na tabela, nunca tiveram ronda, Sem ronda, criticidade, Quem ronda em blocos com as pendentes, Painel), `test_campo_sujidade.py`, `test_campo_zeladoria_semanal.py` (a Zeladoria de 26/10/2026), `test_campo_regras_app.py`, `test_campo_aprovacao.py`, `test_campo_fila_rapida.py`,
`test_campo_aprovacao_supervisor.py` (08/10: fila inteira, cartões por região e por gestor, a tabela, o portão do
Aprovar: supervisor de campo, coordenador com a vaga aberta, só admin sem os dois ou sem a estrutura publicada, gestor
não aprova, sessão antiga, script válido),
`test_campo_regiao_e_gestor.py` (08/10: Rondas e PT por região de campo e por gestor de contrato, "Sem região de
campo" e "Sem gestor de contrato", estrutura não publicada, filtros e CSV das Rondas, detalhe da PT e histórico),
`test_campo_telas_pg.py`, `test_campo_livros_app.py`, `test_campo_fonte_pg.py`, `test_campo_nota_fracttal.py`,
`test_campo_coletor.py` (só a ligação do código do App ao cadastro; `tests/pg_falso.py`), `test_campo_fatos_nas_telas.py` (08/10: o técnico pelo nome e pelo
código no mesmo livro, a coluna nova sem a chave, o fato do banco da mesma versão vale e o velho não, a carga que
falhou, a ronda repetida que não conta em dobro, o dia de Brasília, a pessoa pelo cadastro, a PT e a última OS pelo
fato, a validação por foto fora das rondas e no lugar da ronda do mesmo dia) e `tests/test_sem_nomes_no_repositorio.py`
(nenhum nome de técnico ou supervisor nos arquivos versionados: cite pelo papel).
**A prova antes × depois do passo 4** (as telas com o banco real por GET, as mesmas respostas para as duas versões) foi
feita com scripts fora do repositório (gravam o dado real com nome de pessoa): para repetir, rode as telas pelo
`test_client` logado com `app.extensions["nexus_dados_sessao"]` = uma sessão só de GET, `visao._agora` congelado e
`ronda_checklist.pedir_releitura`/`aprovacao._pedir_releitura` desligados (não ler o Fracttal), e compare o contexto dos
templates (`flask.template_rendered`) da versão antiga com a nova. **Para a recópia das regras do App** (09/10), três
armadilhas: as duas cópias rodam no mesmo processo por um `sys.meta_path` que entrega a fonte escolhida ao
`importlib.reload` do `leitura.limpar_cache`, sem trocar o arquivo do working tree (outras sessões trabalham nele); o
relógio da conta do App só congela trocando `datetime.datetime` no módulo `datetime`, porque as regras fazem
`from datetime import datetime` dentro da função (sem isso, com 6 mil tarefas, alguma vira de dia entre uma tela e a
outra); e com `TESTING` ligado o `credencial()` do Fracttal só olha a credencial de teste. O receptor do
`template_rendered` precisa de `weak=False` (o blinker guarda referência fraca e a lambda some).

## E-mails automáticos do App (24/11/2026)

A tela é da Base (Base › E-mails automáticos, só administrador) e o código mora em `nexus/campo/emails_app.py` (a
leitura dos livros do App) e `nexus/campo/emails_controle.py` (a regra que o Nexus escreve). O contrato com o App, as
regras e a prova: `nexus/cadastro/CLAUDE.md`, seção "E-mails automáticos". Daqui, só o que toca o Campo: o
`email_app_campo · Envios` (o semanal da Segurança, que a tela da Segurança lê) NÃO muda; os dois livros novos do App são
próprios (`email_tipos_app_campo`, `email_todos_envios_app_campo`).

## Guia do App de Campo (21-22/11/2026; `nexus/campo/guia_app.py`, `guia_tela.py`, `campo/guia_app.html`)

Levi, pelo chat do App de Campo: "guia do app de campo. E pode ficar no Usina 360 com nova sessão mesmo [...] perguntas que
eu recebo recorrentemente [...] vai aparecer as telas e vai aparecer todas as regras ali embaixo"; "se o tema do Nexus
estiver claro, vai aparecer o tema claro do celular; se estiver escuro, o tema escuro do celular". Em 22/11: a busca no
alto, a separação por tema e o texto curto, "para quem tem pouco tempo, porém busca entender".

- **Quem faz o quê**: o CONTEÚDO é do App de Campo (o pacote `C:\GridcoBuild\app-campo-docs\_propostas\guia-app-campo`,
  montado pelo `_fonte/montar_guia.py` de lá); a TELA é daqui. Importar = copiar `guia.json` e a pasta `telas/` inteira
  para `nexus/static/guia-app/` (sem o `index.html`, o README e o `_fonte`). O repositório é PÚBLICO: a montagem do App
  troca usina, cliente e pessoa por fictícios (Cliente A, Usina Exemplo 1, Técnico Exemplo) e confere uma lista de nomes
  proibidos; antes de importar, conferir de novo (nome, e-mail, telefone). O teste de larguras deixa `static/guia-app/` de
  fora (o CSS do telefone é do App, como o clone da Zeladoria).
- **A tela** (`/t/campo/guia-app`, a última da Usinas 360°): a busca sem acento (título, resumo, regras e casos; o
  `data-busca` já vem sem acento do servidor), os chips de tema na ordem do `temas` do pacote (Todos primeiro), a lista
  por tema ao lado (fixa no desktop) e cada pergunta com o resumo, os telefones (`loading=lazy`; **o iframe abre com os
  330 × 710 do desenho e é reduzido por inteiro, `scale(.9091)`, para o cartão de 300 × 646**: até 27/11/2026 era um
  iframe de 260 px para uma tela desenhada em 330, e o texto se cruzava; Levi: "prints mal dimensionados, tela mais
  estreita e palavras se cruzando". Mudou o `max-width` do `.fone` no `_fone.css` do pacote, muda a conta no
  `guia-app.css`). **Desde 27/11/2026 as telas são PRINTS do App de verdade em PNG** (pedido do Levi ao chat do App:
  "peça fotos novas para o app de campo"): 780 × 1688 (390 × 844 em escala 2), sem moldura, dados fictícios, o `arquivo`
  no escuro e o `arquivo_claro` no claro (`*-escuro.png` / `*-claro.png`; `PNG_RE` no `guia_app.py`, o claro fora do
  formato cai no escuro). A tela mostra a imagem inteira e proporcional numa moldura daqui (`.gu-fone-caixa--img`,
  `.gu-print`), no tema do Nexus, e o `guia-app.js` troca a imagem quando o tema troca; o iframe fica só para tela
  em HTML (o `arquivo_html` do pacote, o telefone antigo, a tela não usa). Os prints de 27/11 saíram com a fonte
  reserva do Windows (a Poppins não está no computador do App); quando ela for liberada, o App refaz com o mesmo nome
  de arquivo e basta copiar de novo,
  "Todas as regras (N)" fechado com a fonte apagada no fim da frase (`[fa:...; vNNN]` do pacote vira `.gu-fonte`) e os
  casos. A pergunta sem tela diz que elas vêm na próxima leva. Acima de cada pergunta e nos grupos da lista, só o nome
  do setor (o tema), em verde Grid (21/11/2026, Levi: "só quero o nome do setor em verde grid"): o público saiu. O `incerto` ("Para conferir") só para o administrador e o
  setor PCM (o README do pacote pede).
- **O tema dos telefones**: o iframe nasce com `?tema=` do Nexus (`tema_do_pedido`) e o `static/guia-app.js` manda
  `postMessage({tipo: 'tema', tema})` quando o `data-tema` do `<html>` troca (sem recarregar) e quando cada telefone acaba
  de carregar. **O iframe não tem color-scheme próprio**: herda o do Nexus, o mesmo que a tela do telefone declara; com
  `color-scheme:normal` no iframe o navegador pintava um retângulo atrás do telefone no tema escuro.
- **Reimportado em 22/11/2026 com as regras da v368** (o pacote regerado pelo App: o texto de pontos, almoxarifado,
  tracker parado, chamado, sincronização, conta Fracttal e OS sumiu; as 28 telas, iguais byte a byte). Só o `guia.json`
  mudou.
- Prova: `tests/test_campo_guia_app_21_11.py` (guia de mentira + o pacote de verdade: toda tela citada existe).

## Limitações de potência: mudou para a Performance (19/11/2026, noite)

Levi: "limitação de potência quero na parte de performance". A tela é `/t/performance/limitacoes`; a regra continua em
`nexus/campo/limitacoes.py`. Tudo em `nexus/torres/performance/CLAUDE.md`, seção "Limitações de potência".

## Clima e risco (veio da Performance em 24/11/2026)

Levi, 24/11/2026: "clima e risco vai para usinas 360. Mapa de risco pode tirar. Já está tudo lá na parte de mapa de equipe".
A lista e a página da usina (`/t/campo/clima`, `/t/campo/clima/usina/<id>`) moram em `clima_tela.py` e
`templates/campo/clima.html` e `clima_usina.html`; a regra segue em
`nexus/performance/clima/` (a mesma que o Incluir clima do Mapa de equipe lê) e o que vale para ela está no
`nexus/performance/CLAUDE.md`, seção "Clima e risco". O "Ver no Mapa de equipe" da lista abre `/t/campo/equipe?ver=usinas&clima=1`
(o Mapa de risco saiu). Os endereços antigos `/t/performance/clima/...` respondem 308 (`torres/performance/mapa_tela.py`) e a
marca de "performance/clima" vale para "campo/clima" (`setor_telas.RENOMEADAS`). Prova: `tests/test_torre_performance_clima*.py`
e `tests/test_performance_etm.py` (os endereços antigos e o menu).

## Minha equipe: as contas (30/11/2026)

`nexus/campo/minha_equipe.py` reúne as contas puras (sem Flask, banco ou rede; o `hoje` e os ligadores entram de fora) da
página Minha equipe (Levi, 30/11/2026: o supervisor vê o kanban do PCM só das usinas dele). O recorte é pela USINA do
cadastro, nunca por `responsavel` da linha do PCM (é o gestor de contrato desde 09/10/2026) nem por `cluster` (pode vir vazio).
- `usinas_do_responsavel`: as linhas da Visão com ele como Responsável O&M.
- `recortar_semana`: cópia da semana só das usinas dele, com `_uid`/`_tid`; devolve também quantas linhas ficaram sem usina do cadastro.
- `pausadas`: Quadro "Pausada" + `todas_paradas`, uma por OS; a parada manda no motivo e nos dias; a do Quadro não tem dias (não se inventa).
- `rondas_pela_falta`: "nunca" primeiro, depois mais dias sem ronda, "sem_dado" por último (a situação é a `_situacao_da_ronda` do Painel).
- `backlog`: itens do Radar de Backlog das usinas dele, o mais velho em cima (ordena por `dias`; o Radar diz a idade em
  `idade`, e a página passa `dias=idade`).
- `atrasadas_da_gestao` / `tarefas_atrasadas` (rodada 3, 01/12/2026): as tarefas atrasadas pela régua da Visão do gestor
  (`visao_gestor.situacao_da_tarefa` == "Atrasada", sem as canceladas), de todas as usinas e depois só as dele, sem as OS
  do Backlog, com a busca; a mais atrasada em cima.
- `rondas_do_tecnico` / `ordenar_tecnicos` (rodada 3): o indicador das rondas das usinas de um técnico (texto, tom e a
  lista pela falta) e a ordem da coluna (estado de posição, mais sem ronda, mais longa, nome).
- `fora_da_programacao`: as linhas do painel do PCM das usinas dele (com o `item_id` do Voltar e o `desde_dm`).
- As `horas` e as `pendencias` saíram na rodada 3 (a fileira das horas e o bloco Pendências não existem mais).
- `equipes`: `cluster` do Quadro mais `equipe` do cadastro, sem repetir, ordem sem acento.
Prova: `tests/test_campo_minha_equipe_contas_30_11.py` e, as da rodada 3, `tests/test_campo_minha_equipe_rodada3_01_12.py`. A página que usa estas contas: "A Minha equipe", na seção da Visão
do responsável.

## Visão do gestor (30/11/2026): quem vê
Levi, 30/11/2026: "só vai aparecer para administradores e gestores de contrato". **Não há setor de gestor de contrato**:
a pessoa é gestora quando o **e-mail exato** do login é o da ficha do `gestor_contrato_id` de alguma usina **mobilizada**
do cadastro (nunca pelo nome: `visao.pessoa_do_login`, que cai no nome, não vale aqui; sem e-mail na sessão, não é
gestor). A conta mora em `nexus/campo/gestores.py`: uma lista pronta {e-mail: pessoa} só dos gestores, na memória por 10
min, montada por trás (fria, o portão responde "não" e não espera o banco; a rota da tela espera). Duas guardas: o item
do menu vem do gancho em `setor_telas.acesso()` (que também **descarta** a marca `campo/gestor` de qualquer setor: só
administrador e gestor a têm; não vale para quem está sem setor abrir o resto do Nexus: só ganha as cinco rotas do gestor, `ENDPOINTS_DO_GESTOR`; o resto segue "Sem setor") e a rota
`/t/campo/gestor` (`gestor_tela.quem_ve_o_gestor`: administrador, ou gestor; cliente e Modo cliente, nunca; sem poder,
403 com a regra). O `portao` deixa passar só os cinco endpoints do gestor (a página, a gaveta, o ofensor e os dois relatórios), para essa conferência dizer a regra. No
menu fica logo depois da Visão do responsável (a ordem de 22/12/2026, em "As telas"). Quem vê não lê a regra: o cabeçalho é o gestor e a carteira dele (abaixo, **A página**); o 403 a escreve. Prova:
`tests/test_campo_visao_gestor_acesso_30_11.py`.

**O raio-x por usina** (`nexus/campo/visao_gestor.py`, contas puras; prova `tests/test_campo_visao_gestor_raio_x_30_11.py`). Duas regras do Levi (30/11/2026): (1) **ofensor** = PR abaixo do previsto e nenhuma OS aberta de tipo que mapeie (`TIPOS_QUE_MAPEIAM`: corretiva, corretiva emergencial, religamento, religamento remoto; preventiva não mapeia); (2) **campo não executando** = PR baixo e 5 ou mais OS atrasadas, **independente** do ofensor (a usina pode ter os dois: `alertas` = lista em ordem ofensor, campo; `alerta` = o primeiro; `n_ofensor` e `n_campo` contam cada condição e se sobrepõem). A OS em verificação (trabalho feito, esperando aprovação) não põe o tipo em `tipos_abertos`: não mapeia a perda, de propósito. Sem PR ou sem previsto a usina fica fora dos alertas (`sem_dado`, no fim da lista). (3) A cor da nota de sujidade e vegetação (1 a 5) é a dele: "no 2 já fica amarelo, a partir do 3 para frente já fica vermelho" (1 ok, 2 alerta, 3+ crítico, sem nota neutro); **não** é a régua das Rondas (4/5, `visao.criticidade`), que segue no Painel. Os tipos vêm de `tipos_abertos` em `manutencao.tarefas_por_usina` (os tipos das OS abertas).

**As tarefas por semana e a gaveta** (`visao_gestor.semanas`/`semana_detalhe`/`situacao_da_tarefa`, rota `GET /t/campo/gestor/semana?w=AAAA-Wnn&gestor&cliente&equipe&q`, template `_gestor_semana.html`, CSS `vg-*` em `campo.css`; prova `tests/test_campo_visao_gestor_semanas_30_11.py`). Levi, 30/11/2026: "a gente tem que ir por tarefas, não por OS". Conta **tarefas** da Gestão PCM (`pcm.fonte.ler_gestao_sem_esperar`, nunca espera: `None` = "carregando", `pronto` False): programadas pela `dataProg`, criadas pela `criacao`, executadas pela `dataFinal` das de `estado` Finalizada; semana ISO (segunda a domingo), as 8 últimas com a corrente por último. **Cancelada** (o `osStatus` "Cancelados"/"Cancelada" da Gestão, ou o `estado`) não conta em nada. A tarefa cuja usina não liga ao cadastro (`lig.usina_do_fracttal`) fica fora e entra em `sem_usina` (a gaveta diz quantas); a ligada que não está no filtro só não entra. **Situação**: Executada (finalizada), Pausada, **Atrasada** (dia programado já passou e não finalizada nem pausada, mesmo "em progresso": "se tiver passado do dia e não tiver feito, então a situação vai ficar como atrasada"), Em progresso, No prazo. **Técnico**: o `gestao_pcm.json` não traz o técnico da tarefa (o `responsavel` é o Responsável O&M, o gestor); a gaveta mostra "—" (se vier um campo `tecnico`, mostra). A gaveta lista, por usina (a que mais ficou para trás primeiro: programadas menos executadas), as tarefas programadas **ou** executadas na semana; "O que cada cor conta" e "Dia a dia" vêm recolhidos, a 1ª usina aberta, coluna Programada só com a data, e a gaveta alarga de 420px a 62vw sem quebrar o nome. **Filtro da página**: `gestor_tela.usinas_do_filtro(args, quem, todas, gestor_id_de)` (gestor padrão = o do login PELO NÚMERO da pessoa, o `gestor_contrato_id` do cadastro, não pelo nome; o gestor digitado vale pelo nome sem acento/caixa; sem a Visão a gaveta diz "sem dado", não zero; "Todos" (ou "*", ou vazio) = a carteira inteira, o administrador sem usina abre em todos; cliente e equipe pelo nome do cadastro sem acento/caixa, e "Todos os clientes"/"Todas as equipes" (ou vazio) = sem filtro, porque os três filtros são digitáveis e o Enter sem o script manda o texto como foi escrito; `q` nos `CAMPOS_DA_BUSCA`) sobre as linhas da Visão do responsável. A página usa a mesma conta, e as duas leem o cadastro pela cópia de 5 min (`_base_guardada`).

**Chamados em aberto** (`visao_gestor.chamados(usinas, ultimas, hoje)`, puro; prova `tests/test_campo_visao_gestor_chamados_30_11.py`). Mesma seleção do quadro do Painel (`painel_responsavel.chamados`: só `situacao == "aberto"`, equipamento pelo `ativo`, sem a marca), por usina com cliente e equipe, o mais antigo primeiro. Duas colunas (Levi, 30/11/2026: "bota uma coluna do lado"): **Aberto há** (`dias` do fato) e **Atualizado** (a última observação do OS Creator, `chamados_obs_store.ultima_por_os()` recebida em `ultimas`; sem ela vale a abertura); 10 dias ou mais sem atualizar = `critico` (vermelho), contado em `sem_atualizacao_10`.

**O quadro dos contratos** (`visao_gestor.contratos(dados, clientes, hoje)`, puro; prova `tests/test_campo_visao_gestor_contratos_30_11.py`). Levi, 30/11/2026: "E cadê a parte de contratos aí também? [...] Pesquise em comando contratos". Lê o **Comando › Contratos** como a tela dele entrega (`dados` = o `edicao.visao`, o mesmo que a Visão gerencial monta em `gerencial_tela._contratos`; None = não abriu: `pronto` False, os números None, nunca zero) e refaz as contas de hoje pelo `controle.com_datas`. **A ligação com o cadastro é a da Visão gerencial e da aba Indicadores** (`comando.gerencial.chave_cliente`; nenhuma normalização nova): `clientes` são os clientes DO CADASTRO das usinas do filtro, de preferência um `Counter` {cliente: usinas no filtro} (dá o `n_usinas`; com um set ele fica None); duas grafias do mesmo cliente viram um cartão; o cliente sem contrato no Contratos (ou numa grafia que a regra não liga) vira o cartão **sem contrato lido**, no fim, e nunca some. Grafia que deveria ligar e não liga se corrige uma vez, no `chave_cliente` (vale para a Visão gerencial também). **Os itens**: as obrigações do Calendário que contam no KPI de entregáveis (`entregavel`: Entregável ou Medição, não cancelada) do mês, as atrasadas de antes, as sem data e, do mês que vem, as que vencem em até 7 dias e as que a própria linha já pinta de âmbar; a situação pelo semáforo da planilha (`tom`): entregue (a data da entrega, e "com atraso" quando passou do vencimento), atrasado N dias, a vencer em N dias, sem data. As **recorrências** do calendário de Entregável ou Medição (o "5º dia útil"): o mês corrente inteiro, como o calendário do contrato pinta (a vencida sem o check é atrasada mesmo que o dia seja de antes de a recorrência entrar no calendário); do mês que vem, as de até 7 dias; dos meses anteriores, só as atrasadas e só a partir do dia em que a recorrência entrou no calendário (o `_quando` da inclusão: antes dele não há prova nem de entrega nem de falta). **O check de entregue não tem a data da entrega** (o item `entrega` guarda o dia previsto e a hora em que foi marcado): o item diz "previsto 09/11 · marcado em 20/11", nunca a hora do clique como a data da entrega. Por último, "Adicionais: N aprovados sem NF" (a situação que o `com_datas` já calcula, "Aprovado — faturar", e sem o número da NF; sem prazo, não é atraso). **No alto**: `atrasados`; `a_vencer_7` = a régua do Levi, "a vencer em 7 dias" (`A_VENCER_DIAS`: o não entregue que vence de hoje a 7 dias); `adicionais_sem_nf`; `aniversarios_60` (o aniversário do contrato de 0 a 60 dias). **A cor de cada item é o semáforo da planilha (a antecedência da linha) e o número do alto é a régua dos 7 dias: os dois podem divergir** (a linha com 15 dias de antecedência é âmbar a 10 dias e não conta; a com 1 dia é neutra a 3 dias e conta). **Os botões**: Abrir contrato = `/t/comando/contratos#/c/<cliente>/calendario` (o endereço da própria tela, na aba em que se marca a entrega); Pasta = a "Pasta do contrato" da planilha só quando é link do SharePoint (a régua do `seguro()` do contratos.js); o cartão sem contrato não tem botão. **O que o Contratos não guarda não aparece**: nem a data de aprovação do BM mensal nem a NF da mensalidade (só os adicionais têm NF); o BM mostra o status da obrigação como está. **As datas das recorrências vêm do `nexus/contratos/calendario.py`**, o espelho em Python do `pascoa`/`feriados`/`diasUteis`/`ocorrencias` do `static/contratos.js` (com a segunda e a terça de Carnaval, que o `dados.calendario` não tem); o `tests/test_contratos_calendario_js.py` roda o JS no node e confere os dois (pula sem node).

**O ofensor detalhado no clique** (rota `GET /t/campo/gestor/ofensor/<usina_id>?ano=&mes=`, `gestor_tela.gestor_ofensor`, template `_gestor_ofensor.html`; prova `tests/test_campo_visao_gestor_ofensor_30_11.py`). Levi, 30/11/2026: o alerta "Ofensor não mapeado" tem que dizer onde a energia foi. O pedaço lê a **cascata da Análise da usina** da plataforma (`/api/cascata?usina=&ano=&mes=`, `_cascata_usina`) pela ponte só de leitura (`NEXUS_PLATAFORMA_URL`/`NEXUS_PLATAFORMA_TOKEN`, `ponte.enviar(**ponte.montar_pedido(...))`) e mostra, em MWh pt-BR: a irradiação (externo) à parte ("antes disso, tirou X do P50": está ACIMA do possível), e sob o cabeçalho "N MWh abaixo do possível" (possível - geração) as linhas que somam nele: trackers parados, desligamentos (rede e equipamento) e o **Não explicado (o ofensor não mapeado)** em vermelho (trackers + desligamentos + não explicado = o cabeçalho), mais os ofensores em aberto e o link "abrir a Análise da usina" (`/t/performance/analise-das-usinas`, sem parâmetro). **Degrau sem leitura não vira zero**: com `fracttal_ok` falso a plataforma devolve 0 nas quedas e joga tudo no não explicado; com `trk_ok` falso, o mesmo nos trackers. Então a linha do degrau diz "sem leitura", o Não explicado fica "sem número" e a nota traz o motivo (`fracttal_erro`/`trk_erro`). O nome da usina vem do cadastro (`visao._Base().por_id`); mês padrão = o corrente em UTC-3. **Cópia de 10 min** em memória por (usina, ano, mês) (`_COPIA`, com trava); a falha **não** é guardada. **Sem dado não se inventa**: URL/token ausente, erro, resposta diferente de 200 ou JSON ilegível = a linha "A Análise da usina não respondeu agora (motivo).", status 200, nenhum número. Mesmo portão da gaveta das semanas (403 com a regra, `no-store`).

**A página** (rota `GET /t/campo/gestor`, `gestor_tela.gestor`/`_pagina`, template `campo/gestor.html`, JS
`static/visao-gestor.js`, CSS `vg-*` em `campo.css`; prova `tests/test_campo_visao_gestor_30_11.py`). Levi, 30/11/2026:
"se inspire na visão dos responsáveis para criar essa visão!". O desenho é o da maquete aprovada
(`docs/mockups/visao-do-gestor`, que não sobe: nomes inventados), nas classes `pn-*` do Painel e `vg-*` dela. **O que
mostra e de onde vem cada número**: o cabeçalho é o gestor (o nome da ficha; "Todos os gestores" na carteira inteira) e
"Gestor de contrato · N usinas · N clientes · N equipes" das usinas do filtro. Os filtros são digitáveis
(`lista-sugestoes.js`, `data-lista`; nunca `<select>`, a regra de ouro): Gestor de contrato (abre no gestor de quem
entrou, pelo número da pessoa; o campo vem com o nome COMO A VISÃO O ESCREVE, para o Enter achar, e esse nome NÃO vai
no endereço: a busca e os outros filtros mandariam `gestor=<o nome>` e o padrão viraria o nome, com o homônimo dentro e
outro título; o JS não o manda (`data-vg-padrao`) e o servidor tira o `gestor` igual ao nome de quem entrou,
`_sem_o_gestor_padrao`, na página e na gaveta; "Todos" = `gestor=Todos`), Cliente e Equipe (as listas são das usinas do gestor escolhido, como o Cliente do Painel) e a busca;
escolher na lista aplica na hora, e fora da lista vale o que foi digitado. À direita, os dois botões do relatório
(PDF e Excel), com os filtros da tela no endereço (**O relatório**, abaixo). No alto, três números: Ofensor não mapeado e Campo
não executando (`raio_x.n_ofensor`/`n_campo`) e OS em aberto · atrasadas (o bloco Manutenção da Visão); **o número dos
chamados fica só no quadro deles**. Na 1ª linha, o raio-x (2/3: `visao_gestor.raio_x` sobre as linhas da Visão do
responsável, PR e previsto da `meta`, OS da `manutencao`, sujidade e vegetação da `limpeza` pela `cor_da_nota`; colunas
centralizadas menos a Usina, com os rótulos para o leitor de tela; os dois selos independentes; o do ofensor pede o pedaço `/t/campo/gestor/ofensor/<id>` no
clique e o abre embaixo da linha, o 2º clique fecha e o que veio fica guardado na linha) e os chamados (1/3:
`visao_gestor.chamados` sobre os chamados das linhas, o fato, e a última observação de `_ultimas_obs()` =
`chamados_obs_store.ultima_por_os()`, lida num try como o `rotas_acomp._ultimas`). Na 2ª, as OS por semana na largura
toda (`visao_gestor.semanas` sobre a Gestão PCM; o SVG sai do servidor: um grupo de 3 colunas por semana, o número em
cima, "W49" e "30/11 a 06/12" embaixo; a conta acima de zero tem no mínimo 2 px de coluna; as setas andam de 8 em 8 semanas, `recuo`, até 104; o clique ou o Enter numa
semana abre a gaveta `/t/campo/gestor/semana` com os filtros da tela, `data-vg-filtros`, e ela fecha no X, no Esc e no
clique no véu; a gaveta mora fora do `.pn-pagina`, onde o zoom de 80% não a alcança). Na 3ª, os contratos
(`visao_gestor.contratos(dados, Counter dos clientes das usinas do filtro, hoje)` sobre o `edicao.visao` do Comando ›
Contratos, a mesma leitura da Visão gerencial, em `_ler_contratos`; a cor pela chave `cor`, nunca pelo texto). Sem
animação nenhuma (o Windows com movimento reduzido).

**Fonte fora e livro vazio (revisão final, 01/12/2026).** `publicado` False na Visão (`info["manut"]`, `info["metas"]`, `info["chamados"]`; chave ausente = publicado) vale como a fonte falhar: sem selo de alerta, KPIs e colunas de OS "—" e o aviso "As OS do Fracttal ainda não chegaram ao banco" (metas: "A meta do mês ainda não chegou ao banco", como o PR fora; chamados: "Os chamados ainda não chegaram ao banco" no lugar de "Nenhum chamado em aberto"). Sem nenhuma usina avaliável (todas `sem_dado`, ou nenhuma linha) os números do Ofensor/Campo e o "N de M com PR abaixo" ficam "—", nunca um 0 verde. Na carteira inteira ("Todos"), o quadro dos chamados diz "N chamados sem usina ligada ficam fora" (`info["chamados"]["sem_usina"]`). A gaveta e o ofensor têm cada fonte no try (cadastro e Visão fora = 200 com o motivo, nunca 500) e o ofensor lê o cadastro pela cópia (`_base_guardada`). No Excel, a fonte fora escreve UMA linha "Sem dado: <aviso>" na aba (o cabeçalho segue na linha 1; com chamados e sem as observações, a linha vem embaixo dos dados).

**O relatório em PDF e Excel** (rotas `GET /t/campo/gestor/relatorio.pdf` e `/t/campo/gestor/relatorio.xlsx` com os filtros da tela
`gestor`, `cliente`, `equipe`, `q`; `gestor_tela._relatorio`, escrita em `nexus/campo/gestor_relatorio.py`; prova
`tests/test_campo_visao_gestor_relatorio_30_11.py`). **O dado é o da página, não uma conta paralela**: as duas rotas chamam o
mesmo `_pagina(request.args, quem)` e só escrevem o resultado, então os números, os filtros (inclusive o gestor padrão pelo
número da pessoa e o `gestor=Todos`) e os **avisos de fonte** são exatamente os da tela; nenhuma fonte nova (sem Fracttal,
SunOp, PV Operation ou plataforma) e a Gestão PCM nunca é esperada (sem a cópia, "a Gestão PCM ainda não foi lida"). Fonte que
falhou escreve o aviso na seção dela e "—" no lugar do número (nunca zero). Mesmo portão da página (403 com a regra, o cliente
nunca vê), `Cache-Control: no-store` e `attachment; filename="visao-do-gestor-AAAA-MM-DD.pdf|xlsx"` (data em UTC-3). **PDF** no padrão do
`painel_relatorio` (reportlab, Helvetica, a faixa navy com a linha verde): os filtros escritos no topo ("Todos" quando
vazio), o resumo (os três números do alto), o raio-x (Usina, PR × previsto, OS abertas, Atrasadas, Sujidade, Vegetação,
Alertas, os dois quando os dois valem), os chamados (Usina, OS, Equipamento, Status, Aberto há, Atualizado), as semanas (uma
linha por semana ISO: "W49 · 30/11 a 06/12", programadas, criadas, executadas; sem gráfico) e os contratos (um bloco por
cliente: usinas, vigência, aniversário, entregáveis/BM com prazo e situação, adicionais sem NF). **Excel** (openpyxl): abas
"Raio-x" (Usina, Cliente, Equipe, PR, PR previsto, OS abertas, Atrasadas, Sujidade, Vegetação, Alertas) e "Chamados" (Usina,
Cliente, OS, Equipamento, Status, Aberto há (dias), Atualizado há (dias)); cabeçalho em negrito e congelado, números como
números, fonte que falhou = célula vazia; sem caractere de controle (o Excel recusa a pasta; vale também para as propriedades da pasta); **todo texto é escrito como texto** (`data_type = "s"`: usina, equipamento ou status que comece com `=`, `+`, `-` ou `@` nunca vira fórmula); a OS só vira número com 1 a 15 dígitos ASCII; os filtros e os avisos vão na
descrição da pasta, para o cabeçalho ficar na linha 1. Os botões "Relatório em PDF" e "Relatório em Excel" levam os filtros
da tela no endereço (montados no servidor; a página recarrega a cada filtro, então o JS não os reescreve).

**Cada fonte no try dela: a que falha vira o aviso do quadro dela, o resto sai, e nada vira zero.** A Visão fora (erro ou
sem linhas): o raio-x diz "Não consegui ler as usinas agora" (nunca "Nenhuma usina"), os números do alto ficam "—" e os
outros quadros dizem o mesmo. `erros["metas"]`: o PR e os dois alertas "—" (no alto também). `erros["manut"]`: as
colunas de OS e os dois alertas "—" (sem as OS, "nenhuma OS que mapeie" seria inventado). `erros["limpeza"]`: o aviso, e
as notas "—". `erros["chamados"]`: o aviso no quadro e nenhum número. As observações do OS Creator fora: a coluna
Atualizado fica "—" com o aviso e o "10+ dias" some; **a abertura NÃO vale no lugar** (essa régua é para o chamado que
não tem observação nenhuma). A Gestão sem cópia neste servidor (`None`, logo depois de subir): "carregando" com
`data-vg-carregando`, e o JS relê a própria página a cada 15 s (até 20 vezes) e troca só esse quadro; a Gestão com erro:
o aviso. O cadastro fora: o filtro do gestor cai no nome (o raio-x avisa) e as semanas dizem que não ligam às usinas. Os
contratos fora, ou sem a carga inicial neste servidor: o aviso no quadro. A cópia guardada que passou de 3 validades (o
cadastro, os contratos, as observações) sai com a linha da hora dela no quadro dela, em UTC-3: "Contratos: cópia de
10:00 (a leitura nova falhou)" (ou "a leitura nova está a caminho", quando ninguém abriu a página nesse tempo): uma
leitura de horas atrás não passa por uma de agora.

**Desempenho** (a página não pode ser mais lenta que o Painel do responsável). Nada no pedido chama o Fracttal, a SunOp,
a PV Operation ou a plataforma (a cascata e a gaveta vêm no clique). As linhas são a conta de 5 min da Visão; o
cadastro, os contratos e as observações ficam em `_guardada` (5 min, 5 min e 60 s). Sem cópia, a leitura é na hora e
**uma só por fonte**: quem chega junto (depois de um deploy, várias aberturas e a gaveta) espera a mesma, até 60 s, como
o `visao._fria` (19/10/2026: duas Visões frias juntas pararam o Nexus); o `_fria` não serve como está (uma validade só
para toda conta, sem lembrar a falha, a cópia guardada de um teste para o outro). Vencida, a cópia sai na hora e a nova
vem por trás, uma por vez (a thread que não sobe não deixa a fonte presa em "lendo"); passada de 3 validades, sai com a
hora dela (acima). A falha sem cópia fica lembrada 60 s, porque com o banco fora cada abertura esperaria o tempo-limite
da leitura (20 s na loja das observações, 60 s nos Contratos). Nos testes, sempre na hora; o relógio e o disparo por trás
são as costuras `gestor_tela._agora` e `_disparar` (os testes trocam estas, nunca o `time` e o `threading`). Por isso
**marcar uma entrega no Comando › Contratos aparece aqui em até 5 min**. O cadastro guardado vale também para a gaveta (o
`_livro` dura 2 min: montado a cada pedido, a cada 2 min uma abertura esperaria os cinco livros do cadastro; o Painel não
o monta no pedido) e segue a invalidação da casa: o `visao.esquecer` e o `visao.limpar` o tiram junto (o gancho
`visao.ao_esquecer`), e a abertura seguinte o monta de novo. **Mas o `visao.esquecer` só roda nas decisões de PT e nas rondas avulsas**: o gestor trocado em Base aparece em até `CADASTRO_S` (5 min) e antes se uma delas limpar a Visão (revisão final, 01/12/2026). A Gestão traz o ano inteiro (~20 mil tarefas): o índice por semana
(`_tarefas_da_janela`, refeito só quando a lista da Gestão é outra, conferida pela identidade, ~50 ms uma vez por cópia)
entrega às contas só as tarefas da janela, e o `visao_gestor._cancelada` guarda o tirar acento de cada texto de
estado e de status (`lru_cache`: são poucos; 2/3 do tempo das semanas era tirar de novo, a cada tarefa, o acento de "Não
iniciada"); a regra é exatamente a de antes, conferida com toda primeira letra de U+0020 a U+2FFF. Medido em 30/11/2026, no test client com as fontes dubladas no tamanho real (131 usinas, 20 mil
tarefas): 18 ms com um gestor (11 usinas) e 33 ms com a carteira inteira (223 KB); antes do índice e do `_cancelada`,
111 e 130 ms. Sobre o banco de mentira dos testes do Painel, o Painel leva 3 ms e esta página 12 ms: a diferença é a
janela da Gestão, que o Painel não lê. **Como provar**: `python -m pytest -q tests/test_campo_visao_gestor_30_11.py` (os
quadros; o filtro padrão pelo número da pessoa com a grafia da Visão diferente da ficha; "Todos"; gestor sem usina e
filtro vazio; "carregando"; cada fonte que falha, inclusive as OS fora sem nenhum alerta inventado; a busca com o
gestor padrão seguindo pelo número; os filtros digitáveis; a cópia guardada, a leitura fria uma só, a cópia velha com a
hora, o disparo que falha e o `visao.esquecer`; o `_cancelada` igual ao de antes; a coluna mínima; o índice igual à
varredura inteira) e `python -m pytest -q tests/ -k "gestor or responsav or prefixo or larguras"`.

## A Verificação dentro da Aprovação (22/12/2026; `torres/campo/aprovacao_verificacao.py`, `campo/verificacao_os*.py`)

A Verificação de OS nasceu tela em 11/12/2026 (pedido do PCM) e entrou na Aprovação em 22/12/2026 (Levi: "faz um esboço
dessa verificação com aprovação", depois "pode construir"): as duas liam a mesma fila e a OS se olhava em dois lugares.
`/t/campo/verificacao-os` leva à Aprovação com os filtros. O que ela é: a revisão do conteúdo da OS que o técnico fechou,
com nota de 0 a 100, a classe (A de 85 para cima, B de 65 a 84, C abaixo) e o que falta em cada critério.

- **Quatro abas** (`?aba=`): Para decidir (as três colunas de sempre), Esperando resposta, Painel (onde as OS perdem nota,
  por critério e por usina) e Critérios. Trocar de aba não recarrega.
- **A regra da nota C** (`prefiltro.nota_c`, aprovada no esboço): a OS sem fato contra mas com nota C vai de Pronta para Em
  dúvida, dizendo os critérios. A nota nunca melhora uma coluna, nunca tira de Não OK, e a OS ainda não lida ("—") não muda
  de coluna. Medido em 22/12/2026: das 250 que seriam Prontas, 17 eram C.
- **A nota é calculada no servidor** (`verificacao_os_nota.py`), porque agora decide a coluna. **São as MESMAS regras do
  JS** (`static/campo-verificacao-os-regras.js`, que segue nas sugestões e nas mensagens da barra): mudou uma regra, muda
  nos dois; `tests/test_campo_nota_no_servidor_22_12.py` roda os dois lados e quebra se divergirem. Prova real: 1.623 OS, 0
  diferença, 1,01 s. A nota fica guardada por OS e só é refeita quando a tarefa, a leitura ou a pendência muda.
- **Decidir, no pé da barra lateral:** Aprovar (o Concluir de sempre), **Devolver ao técnico** (a mensagem pronta, que se
  copia) e **Aguardar cliente ou setor** (de quem depende, previsão e o que falta). As duas últimas gravam no livro, tiram a
  OS das colunas e a põem em Esperando resposta; **nada vai ao Fracttal nem ao técnico sozinho**. "Voltar para decidir"
  desfaz e resolve a pendência. A devolvida cuja OS mudou no Fracttal (o `retrato` das tarefas) volta sozinha ao quadro,
  dizendo quando foi devolvida. A OS em Esperando não entra no Aprovar em lote.
- **Ficou de fora** a lista solta de Pendências com o e-mail pronto: 0 registradas de 11 a 22/12/2026.
- **Prova:** `tests/test_campo_aprovacao_com_verificacao_22_12.py`.

**As regras são as da página de verificação, copiadas como estão** (`static/campo-verificacao-os-regras.js`, um
módulo que roda no navegador e no node): critérios, pesos, fotos mínimas por tipo, a sugestão de falha pelo histórico,
a detecção de pendência por palavra, as mensagens e o `dados` da IA. **Mudou a regra na página de origem, muda aqui
igual** e roda a prova de fidelidade (abaixo); não reescrever "para melhorar": a nota tem de bater com a que o PCM já
conhece. O que o Nexus põe é só o de-para do REST do Fracttal para o formato que a página esperava
(`DEPARA_VERIFICACAO_OS.md`, campo a campo, com o que a fila não traz e de onde vem).

**De onde vem o dado** (só GET, nenhum cliente novo):
- a fila é a da Aprovação (`regras_app._FILA_CACHE`, relida a cada 10 min pelo `aprovacao._reler`); abrir a tela pede a
  releitura como a Aprovação faz;
- por OS, 3 GET (`work_orders_attachments?folio=`, `work_orders_subtasks/?folio=`, `wo_resources?folio=`), paginados
  como o `nota_fracttal`. Lidos **por trás** (`verificacao_os.pedir_leitura`, chamado no fim do `_reler`), pelo porteiro
  da cota (`fracttal_conta.de_fundo`), uma OS por vez, com pausa de 6 s fora do horário de campo e 20 s dentro
  (seg a sex, 6 h às 18 h): 3 GET a cada 20 s é menos de 10/min da cota de 200/min da empresa. Só lê OS nova ou que
  mudou (a chave junta a data de fim e a de revisão de cada tarefa), relê a cada 24 h, e 5 recusas seguidas (406/429)
  param a volta. Roda só onde a Aprovação lê por trás (`prefiltro_fundo.ligado`: o servidor sim, o PC com
  `NEXUS_CAMPO_AQUECER=0` não). Guardado em `dados/campo/verificacao_os.json.gz`, carregado no boot.
- subtarefas: só as das tarefas em revisão; a foto validada vira só o resultado da validação (a imagem não vem); o
  número de fotos de cada pergunta sai das descrições dos anexos (o App grava "pergunta · GPS lat,lon · data").
- OS ainda não lida aparece com "—" no lugar da nota; abrir a barra dela lê na hora (os mesmos
  3 GET). Só os dados da OS aberta vão ao navegador (a tela antiga mandava a fila inteira, ~2 MB comprimida).

**O livro `nexus_verificacao_os`** (no catálogo antes da 1ª gravação, só cresce): `fato_evento_verificacao` (cada
decisão: aprovada, devolvida, cliente, ou "desfez") e `fato_evento_pendencia` (criou, editou, status, excluiu). O texto
livre (comentário, descrição, contato, quem) vai **cifrado** (`NEXUS_CHAVE_CADASTRO`, contexto
`campo/verificacao-os/<aba>/<id>`); a pessoa vai pelo HMAC e pelo `pessoa_id`. A gravação é a do `anotacoes_responsavel`:
fila em memória e em disco, um gravador por trás, novas tentativas, `retomar` no boot. Sem `GRIDCO_SQL_TOKEN` a tela
recusa gravar (não finge). Excluir pendência é um evento: nada sai do livro.

**Quem vê e quem decide**: quem vê é quem vê a Aprovação; devolver, aguardar,
voltar e analisar com IA exigem um desses setores ou o administrador (`pode_decidir`, 403 com a mensagem);
o cliente nunca (nem a tela). POST de outro site é recusado.

**A IA** (o botão "Analisar com IA" da barra): o prompt é o da página de origem, sem mudar; vai pela chave e pelo teto do
mês da Nexus IA (`comando/ia.py`, o gasto entra no mesmo registro). **Nenhum nome de pessoa nem e-mail vai ao modelo**
(`sem_nomes`: técnico e quem abriu viram papéis, as marcas "[data] Nome:" do histórico saem, os e-mails viram
`<e-mail>`). O modelo é `NEXUS_VERIFICACAO_OS_MODELO` ou o `MODELO_PADRAO`; **o padrão definitivo sai da comparação
Fable → Opus → Sonnet → Haiku nas 20 OS reais que o Levi pediu (ainda não rodada: falta a credencial da Anthropic no PC)**.

**Como provar**: `python -m pytest -q tests/test_campo_verificacao_os_11_12.py` (o de-para; os 3 GET e nenhum outro
verbo; só o que mudou é relido, a pausa e a parada na recusa; as regras no node; a IA sem nomes; o catálogo) e os dois
testes de 22/12 acima. A fidelidade das regras foi provada com as 20 OS reais de 11/12/2026: a página
original e a cópia deram a mesma nota, classe, alertas e mensagens nas 20 (`fidelidade.js` da bancada, fora do repo).

## Performance no App de Campo: "Minhas usinas" (11/12/2026; `campo/perf_campo.py`, `torres/campo/perf_tela.py`)

Sugestão do Fillipe (04/11), desenho v3 do App de Campo (08/12) com as respostas do Levi, e a passagem do chat do App
para o do Nexus Field em 11/12 ("manda para o Nexus Field toda a parte de performance para ele construir por lá"): o
Nexus Field faz as duas pontas. Dentro da Ronda do App, ao lado da ronda de hoje, o técnico vê as usinas em que executa,
as que pedem atenção primeiro, abre uma usina (os chamados de garantia dela) e confere a geração antes de ir embora. O
Levi: "o back-end tem que ser muito bem feito", todo o cálculo no Nexus, "bem leve"; o celular só desenha.

- **A cor é a da Sala de controle** (27/12/2026, Levi: "Pode trocar"): o `status` que a plataforma já decidiu, do tempo real que
  a Visão do cliente lê pela ponte só de leitura (`visao_cliente.ler_tempo_real`, uma leitura para todas as usinas, sem
  pedido às fontes). **Vermelho:** usina parada, inversor parado ou 5 ou mais strings abaixo do esperado; **laranja:** de 1
  a 4 strings; o inversor que rendeu abaixo do padrão dele também conta. No lugar da porcentagem, "N strings abaixo do
  esperado" (o `strings_faltando` da plataforma, a soma por inversor). **Nunca refaça a conta aqui.** A de antes (menos de 85%
  das strings gerando) deixava verde a usina com um inversor parado de dez (100%: a plataforma tira das esperadas as strings
  dele), com 30 de 220 strings sem gerar (86%) e com a falta de um inversor paga pela sobra de outro.
- **De noite e com pouca luz nada se acusa.** A plataforma manda `inv_off` igual ao total de inversores: os parados são os que
  a `causa` diz, nunca o `inv_off`. O que ela não julga sai "–", nunca 0. A usina sem leitura por string (`str_esp` 0) mostra
  só os inversores e diz "Sem leitura por string".
- **O contrato com o App:** `sit` só tem os quatro valores que a página conhece (abaixo, sem_leitura, normal, sem_sol); a cor
  vai no `grau` (parada, critico, atencao). O `pct` saiu do pacote. O App pinta pelo `grau` desde a v433 (27/12/2026):
  "Abaixo" em vermelho, "Atenção" em laranja. `parados` e `faltam` nulos juntos = a plataforma não julga agora: o Conferir do
  App depende disso.
- **Sem dado não vira número:** sem a linha do tempo real, sem comunicação ou com a última leitura há mais de 60 min,
  "Sem leitura" e fora da conta; à noite, "Sem sol". Com a SunOp pausada (`fonte_pausada`: domingo, teto do dia; 27/12/2026) a
  frase é "Leitura pausada hoje. Última leitura: 26/12 23:38.", e não a de que o supervisório parou: quem parou foi a leitura da
  Performance. A parada vale com a leitura velha: ela para de mandar porque parou. Com o `via_cos` (a fonte calou e o logger do
  COS lê a usina), a hora é a do COS. A plataforma refaz o tempo real de 30 em 30 min: 15 ou 30 min
  deixariam usina boa como sem leitura.
- **Os chamados** são os de garantia em aberto (`nexus_chamados_abertos`, regravado aqui de 10 em 10 min), com as duas
  OS e a coluna do quadro; é a fila da analista de garantia (o "no nome dela" do Levi; o nome não vai ao código). A linha
  só vale com a assinatura conferida, e a foto com mais de 30 min é "chamados não lidos agora", nunca "nenhum".
- **Quem vê:** "Minhas" = as usinas em que a pessoa executa (`pcm.atribuicoes`, papel `executa`); "Equipe" = as usinas
  em que ela é o Responsável O&M (a régua do Mapa de equipe); o administrador do Nexus vê todas. A usina de outro dá 404.
- **As rotas** são públicas e valem o ID token da Microsoft que a página já tem (o mesmo do registro do aparelho):
  `GET /t/campo/perf/usinas?modo=minhas|equipe`, `GET /t/campo/perf/usina/<id>` e `POST .../conferir` (relê o tempo
  real no máximo uma vez por minuto para todos). ETag: nada mudou = 304. CORS só para a origem do App. Nunca 500.
- **Leve:** o estado é montado de 5 em 5 min e servido da memória; nada vai ao banco. Medido em 11/12 no PC: a lista de
  um técnico tem até 1,2 KB (6 usinas), a do administrador 24 KB (146), e montar a lista leva menos de 1 ms.
- **Prova:** `tests/test_campo_perf_app.py` (o cálculo e as rotas). O lado do App: `test_v419_minhas_usinas.py` na pasta
  do App de Campo.

## Almoxarifado (21/12/2026; o nome é só este desde 22/12, Levi: "Deixe apenas como almoxarifado"; `torres/campo/almox_supervisor.py`, `campo/almox_supervisor.html`)

Pedido do PCM (21/12/2026, com o mockup de 18/12): o Supervisor de Contrato e o Supervisor de Campo veem o inventário e as
peças das usinas DELES sem abrir o Almoxarifado do PCM. **Só leitura**: mínimo, máximo, cadastro e saldo quem muda é o PCM,
na tela dele. Nada grava no banco nem no Fracttal.

- **De onde vem (nenhuma conta nova):** a auditoria é a do `pcm/inventario/andamento.py` (a conta ÚNICA, a mesma do PCM:
  se a tela contasse do seu jeito, o número do supervisor não bateria com o do PCM), recortada pelas usinas da pessoa com
  `andamento.contas` e `andamento.pct_do_mes(..., so=)`; as peças são o `pcm/almoxarifado.montar()` (a cópia de 5 min do
  PCM), com os rótulos de situação da tela do PCM. O andamento e o cadastro ficam na `visao._ler` (cópia de 5 min,
  `CHAVE = ("campo_almox_supervisor", ...)`). A `fato_inventario.Recusada` vira a frase do erro na aba Auditorias, nunca
  número pela metade; sem as peças, a auditoria segue e as colunas das peças ficam com "–".
- **De quem é a usina:** o cadastro. `gestor_contrato_id` = Supervisor de Contrato, `responsavel_om_id` = Supervisor de
  Campo (Responsável O&M), `tecnico_om_id` = o técnico (o nome decifrado só na memória, na tela). "Minhas usinas" = as
  usinas em que a pessoa logada é uma das duas primeiras. A pessoa logada sai como no resto do Campo
  (`_responsavel_do_login`): o papel do login do Fracttal e, sem ele, `visao.pessoa_do_login`; guardada na sessão
  (`amx_pessoa_id`).
- **Quem vê o quê:** a tela é dos setores PCM, Supervisão de Campo, Responsável UFV e Supervisor de Contrato
  (`Tela.do_setor`) e do administrador. O administrador e o PCM veem todas as usinas, com dois filtros, "Supervisor de
  contrato" e "Supervisor de campo" (pelo nome; o nome de duas pessoas junta as duas carteiras); os supervisores, só as
  deles, e sem nenhuma, a frase "Nenhuma usina no seu nome no Registro mestre".
- **Já abre filtrada para quem abre** (22/12/2026, Levi: "se algum deles for abrir essa página, já vai ficar filtrado para
  eles"): o supervisor vê a carteira dele, com a linha "Só as suas usinas, como Supervisor de contrato" (o papel vem do
  cadastro); quem vê todas e também é supervisor abre com o próprio nome escolhido, e o "Limpar" mostra tudo
  (`ja_filtrado`; o endereço que já traz filtro vale mais). O supervisor de contrato ganha o filtro "Supervisor de campo"; o
  de campo, nenhum dos dois (`filtros_de`).
- **Outro setor** que a tenha marcada em Base → Acessos leva 403 com a regra, a não ser que a pessoa seja dona de usina. Com o portão por setor desligado (setor desconhecido) vale a carteira. O cliente nunca vê.
- **A tela afunila** (22/12/2026, Levi: "uma visão macro ali no início, uma visão geral, e aí depois vai afunilando"): três
  abas, **Visão geral** (a primeira), **Auditorias** (`?aba=auditorias`) e **Peças** (`?aba=pecas`). A Visão geral tem os
  quatro números e uma linha por grupo (`?por=cliente|contrato|campo`), pior primeiro; o número leva à lista já filtrada, com
  os filtros da barra (`data-amx-leva`). As peças de almoxarifado sem usina no cadastro são o grupo "Sem usina no cadastro",
  para a soma dos grupos fechar com o alto. Cada aba na mesma ordem do Almoxarifado do PCM: a faixa de quatro números, a barra
  de filtro e a lista. **Uma barra só** (22/12/2026, Levi: "tem um filtro em cima e mais dois filtros dentro da tabela?
  padronize"): a do PCM (`pcm/_almox_filtro.html` + `filtro-local.js`), com Cliente, Usina, os dois
  Supervisores e Buscar (menos na Visão geral, que não tem o que buscar). Filtra na página, e os links das outras abas levam o
  cliente, a usina e os supervisores. Campo de filtro novo entra nesta
  barra, nunca dentro do cartão da lista. Os números seguem a barra; o número clicado filtra a lista sem mudar os outros: a conta
  é a `filtrar`/`montar_pagina` na abertura e o `static/campo-almoxarifado.js` a cada escolha (as duas iguais ao
  `andamento.contas`). As listas vêm de 60 em 60 e as colunas ordenam (`pcm-ordenar.js`).
  Auditorias: a pior situação primeiro, a de fora da conta no fim, apagada, com a nota; o mês a mês dos 3 meses no título; as
  Recontagens pendentes e o Por técnico, que também seguem a barra; o "Copiar cobrança" só na usina a refazer, nunca auditada
  ou com recontagem (a mensagem pronta, sem telefone nem WhatsApp). Peças: as com saldo e as abaixo do mínimo (a zerada sem
  mínimo é ruído para o supervisor: fica na tela do PCM). O CSS reusa o do PCM (`pcm.css`, só carregado) e o `kb-kpis` do
  `engenharia.css`; o que é só desta tela, no `static/campo-almoxarifado.css` (prefixo `amx-`).
- **Não tem (ainda):** a coluna Máximo (as linhas do saldo não trazem o máximo), os pedidos de peça das OS (dependem da
  fila do Fracttal) e o "destino da avariada / parada há" (não há esse dado).
- **Prova:** `tests/test_campo_almox_supervisor.py` (o recorte por pessoa, as contas, o vazio, a leitura recusada, quem
  abre). Medido em 21/12/2026 numa cópia de prova com o banco de verdade, como administrador: 235 usinas, 951 linhas de
  peças, a 1ª abertura em 5,4 s e a seguinte em 0,1 s; sem rolagem lateral a 375 px.
