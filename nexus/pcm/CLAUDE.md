# CLAUDE.md — PCM (programação semanal e Gestão PCM)

A programação semanal do PCM dentro do Nexus. O desenho e as etapas estão em
`docs/superpowers/specs/2026-09-30-pcm-no-nexus-design.md`; leia antes de mexer. A lógica inteira em poucas páginas
(quem roda o quê e quando, o motor, as marcas que os relatórios leem e as duas contas de confiabilidade) está em
`LOGICA.md`, desta pasta. A tela Gestão PCM (acompanhamento das
manutenções) tem seção própria abaixo.

**Toda mudança na programação chega aos relatórios do PCM** (Levi, 24/11/2026: "Todas as mudanças que a gente fizer na
programação semanal e tudo mais, tem que se refletir nos relatórios do PCM também. A gente tem que garantir que isso
seja feito"). Regra nova do motor ou do robô entra como MARCA no dado (`foraDoPlano`, `bo`, o status), que todos os
relatórios leem, nunca como conta solta num só deles; e o que o Nexus tem de cópia do PCM (o motor, o executivo) é
conferido contra o PCM de agora pelo `copias_pcm.py`, que avisa na tela até a cópia ser atualizada. Mexeu no motor ou
num relatório do PCM? Atualize a cópia daqui no mesmo trabalho.

**Regra de ouro:** o sistema atual segue no ar e intocado até o Nexus bater número a número com ele. Isso vale para o
gerador no PC do programador do PCM, o robô do GitHub, o painel pcm.gridco.com.br e o `banco_dados.json` que o App de Campo lê.
**A troca (Levi, 09/10/2026: "semana que vem já quero full nexus sem falta"):** a partir da W43 o Nexus gera E publica.
Gerar continua sendo sombra (não muda nada no campo); a semana só vai ao App pelo **Publicar no App** da rodada (seção
abaixo), um passo à parte, com a tela de conferência. Duas publicações da mesma semana (o PC do PCM e o Nexus) se
atropelam: na semana da troca, o PC do PCM não publica.

**O fluxo da semana, do Gerar ao App** (o que responder a "após a sombra, o que acontece?", Levi, 16/10/2026):
1. **Gerar a semana** (o rascunho): o Nexus roda o motor do PCM com os insumos e as observações da semana e grava uma
   rodada (a "sombra": a planilha `saida/sombra.xlsx` e a conferência). Nada vai ao campo. A planilha da rodada **baixa
   pela tela** (Levi, 19/10/2026: "tem que ter a opção de baixar!"): "Baixar a planilha" na rodada aberta e "Baixar" em
   cada linha das Últimas gerações (`/t/pcm/gerar/planilha?rodada=`, `geracao.planilha`; o arquivo sai como
   "Programação Semana NN - rodada AAAAMMDD-HHMMSS.xlsx"). Ela mora em `dados/pcm/geracoes/<rodada>/saida/` no servidor.
2. **Revisar**: a rodada abre no Quadro da semana como "rascunho do Nexus"; o que mudar vira linha nas observações da
   semana (pelo Quadro ou pelas Observações) e vale na PRÓXIMA geração: gera de novo. Cada geração é uma rodada nova, e o
   Quadro mostra a mais recente.
3. **Publicar no App** (o botão da rodada, com a tela de conferência): manda a `Programação Semana NN.xlsx` e o
   `Observacoes_Semana.txt` ao repositório do PCM, relê e confere, e põe o plano na reserva do histórico.
4. **O robô do PCM** roda com o push (5 a 10 min) e regrava o `banco_dados.json`; a semana vira a do App na segunda
   (ele escolhe a semana ativa pela data). Na semana em curso, o robô roda a cada 15 a 30 min (OS nova, ajustes do
   `Observacoes_Semana_Atual.txt` que o Quadro grava, rolagem).
**Quem pode (16/10/2026, Levi: "mude as configurações para administradores e pessoas do setor de PCM conseguir gerar uma
programação semanal!" e, sobre gerar e as observações, "tanto PCM quanto supervisores! Vou criar um setor de
Responsáveis UFV"):** Gerar a semana e o Quadro da semana são telas de DOIS setores, o PCM e o Responsáveis UFV
(`do_setor=(SID.PCM, SID.RESPONSAVEL_UFV)`, pelo setor_id desde 04/11/2026: quem é deles as vê sem marcar em Base →
Acessos; os outros setores, só se marcadas); dentro delas, gerar e mexer nas observações é de quem abre a tela;
publicar no App e gravar a reprogramação do Quadro é do administrador ou de quem é do setor PCM (`telas.pode_programar`,
pelo setor da pessoa do login): os supervisores montam a fila e copiam para o PCM. Todo POST do Gerar e do Quadro
recusa pedido de outro site (`_de_outro_site`, 403; auditoria de 08/11/2026: só o cookie Lax não barra outro subdomínio
de gridco.com.br). Testes: `test_o_setor_pcm_gera_e_publica`
e `test_o_setor_pcm_grava_a_reprogramacao`.

**A programação publicada também está no banco (08/10/2026):** o `banco_dados.json` vira o fato
`nexus_programacao · fato_programacao` (1 linha = 1 bloco de agenda), que a carga de hora em hora mantém pela mescla por
semana (o arquivo guarda só 4 semanas); as semanas antigas, desde a W21, vieram do histórico do git do PCM
(`ferramentas/carregar_programacao_historica.py`). Só lê o arquivo do robô, não muda nada desta pasta. Regras, a versão
escolhida de cada semana e os números: `nexus/dados/CLAUDE.md`. Desde 15/12/2026, também a **original** de cada semana
(o plano como foi publicado, antes de a semana virar a ativa do App, `fato_programacao_original`, o mesmo
`programacao_id`) as **atividades fora do plano** (`fato_fora_do_plano`) e o **backlog** que o motor não pôs na agenda, com o
porquê em código (`fato_pendente_programacao`), para quem compara o publicado com o feito.

## Os módulos

| Arquivo | O que faz |
|---|---|
| `fonte.py` | lê o `banco_dados.json` do App (a semana que está valendo) e, para a Gestão PCM, o `gestao_pcm.json` e o `mpas.json`; cópia de 5 min e, passado isso, confere pelo ETag (304 = segue a cópia, sem baixar de novo, e o relógio dos 5 min recomeça: sem isso cada leitura depois dos 5 min perguntava de novo, auditoria de 08/11/2026); na cópia em memória, o `cliente` já vem pelo nome do cadastro (`clientes.py`). **Uma trava por arquivo** (27/10/2026, ronda de dados do PCM): com uma só, o download lento do `gestao_pcm.json` (14,9 MB, até 30 s) segurava a leitura de todos os outros arquivos, mesmo com cópia válida; e quem já tem cópia não espera o download que outro pedido já faz do mesmo arquivo (`tests/test_pcm_fonte_trava.py`). **`ler_gestao_sem_esperar`** (16/11/2026, a tela do Levi: o Comando › Usinas preso 37 s em `_baixar` logo depois de uma publicação, porque cada publicação reinicia o Nexus e esvazia as cópias): devolve a cópia que está na memória, mesmo vencida, e baixa por trás; sem cópia, devolve None. Quem usa é a APR do dia das PT (`campo/visao._completar_apr_dia`), um detalhe que não pode segurar a Visão do responsável, o Comando › Usinas e o prontuário |
| `clientes.py` | **o nome do cliente é o do cadastro do Nexus** (18/10/2026, seção abaixo) |
| `supervisores.py` | **o supervisor é o Responsável O&M do cadastro do Nexus** (02/12/2026; o PCM: "ainda está a relação antiga de supervisores", no Quadro, nos Relatórios e nas Tarefas e OS): na hora de ler, o `responsavel` de cada linha vira o Responsável O&M da usina (o mesmo nome da Visão do responsável), achada pelo nome do site no Fracttal no de-para; a usina sem responsável ou fora do de-para fica com o que veio, e sem o banco nada muda. A coluna vinha do motor, que desde 09/10/2026 escreve o Gestor de Contrato (o O&M tinha virado a região da vaga). Medido em 02/12: 6.149 de 6.337 linhas mudam, de 6 nomes para 10 supervisores; 57 linhas de 6 usinas ficam como vieram. Aplicado no `fonte` (o banco_dados do App: Quadro, Tarefas e Relatórios), no rascunho da rodada e nas linhas da FAMA do Quadro. Prova: `tests/test_pcm_supervisores_02_12.py` |
| `gestao.py` | as contas da Gestão PCM (o Plano & Fila, do `js/preventivas.js` do painel; os filtros de cima, os números do alto, as árvores e o Só atrasadas, do `js/app.js`) |
| `gestao_confiab.py` | a Confiabilidade por ativo e o MTTR por equipe cluster da Gestão PCM, sobre a conta da Engenharia (a cópia de 5 min da torre de lá) |
| `prova_gestao.py` + `.js` | a prova de que a Gestão PCM bate célula a célula com o painel (roda o JS dele no node) |
| `semana.py` | as regras da semana que as telas Tarefas e OS, Quadro e Gerar usam: achar a semana, dia, situação, fora da jornada, a lista das tarefas (a tela Semana saiu em 12/10/2026) |
| `retiradas.py` | As OS retiradas na criação da semana (o `não` e o `sem:` das observações) e as linhas do Voltar à programação (17/12/2026) |
| `tarefas_tela.py` | **Tarefas e OS** (17/12/2026; seção própria abaixo): o atraso em três níveis, a data de cada tarefa e os filtros no modelo A do Histórico de OS |
| `geracao.py` | roda o motor numa pasta por rodada, num subprocesso, a 1 pedido por segundo ao Fracttal; depois do motor, tira da planilha as tarefas do `sem:` das observações (`aplicar_sem`, 15/10/2026: o motor só o aplica nas OS de plano; seção do Quadro); `gerar_com_foto`, o mesmo com a FOTO do Fracttal e sem credencial (a prova) |
| `insumos.py` | os insumos do motor guardados no Nexus, escritos na rodada no formato que o motor lê |
| `historico_banco.py` | o histórico das programações que o motor lê, montado do `fato_programacao` do banco (desde 08/10/2026); o plano publicado da semana em andamento vem da reserva, do REPOSITÓRIO do PCM ou da pasta do PCM |
| `comparar.py` | compara a semana do Nexus com a oficial (a do PCM), linha a linha; `conferir`: a conferência da semana gerada (dentro da semana, horas por equipe e dia, fora da jornada, repetidas, e `excede_hh_os`: a OS que o motor forçou além das horas do dia; desde 13/11/2026 não é mais a corretiva, só a OS fixada num dia cheio pelas observações, o pin que manda, e a MPM da última semana do mês: a tela diz "OS forçadas") |
| `publicar.py` | **Publicar no App** (09/10/2026): a planilha e as observações da rodada vão para o repositório do PCM, conferidas relendo, e o plano vai para a reserva do histórico |
| `quadro.py` | **Quadro da semana** (09/10/2026): a semana em colunas por dia, a janela da OS e a reprogramação (a linha do motor, a mescla nas observações, o arquivo da semana em curso) |
| `fama_os.py` | **as OS da FAMA para o PCM** (11/11/2026, seção abaixo): a porta única `_linhas_fama(config)` (as OS e o batimento da carga), o frescor (`velho`), o vocabulário da FAMA (situação, tipo, severidade, em português) e a usina de cada OS pelo cadastro do banco |
| `fama_quadro.py` | as OS da FAMA no Quadro da semana (fase 1, só aparecem): a cópia em memória renovada por trás (o pedido nunca lê o banco), os cartões só de leitura depois das tarefas, os avisos e a etiqueta de repetição |
| `fama_motor.py` | o adaptador do programador para as OS da FAMA (fase 2, LIGADA desde 13/11/2026: `NEXUS_FAMA_PROGRAMA`, padrão onde a FAMA é lida; `NEXUS_FAMA_APP` decide se a FAMA vai ao App) |
| `telas.py` | as telas, penduradas na torre PCM: cada rota é uma função no alto do módulo (testável sozinha), e o `registrar_pcm(bp)` só as liga ao bp da torre, com o mesmo endereço e endpoint (08/11/2026: eram 25 funções dentro dele) |
| `relatorios/` | **os quatro relatórios do PCM** na Central de emissão (14/10/2026): diário, recuperação da tarde, fechamento da semana e alerta da programação, cópia do Python do PCM, com a emissão automática nos horários de lá; regras e prova no `relatorios/CLAUDE.md` |
| `relatorio_exec/` | **o Relatório executivo do PCM** na Central de emissão (14/10/2026): Interno Grid, Cliente e Abertura da Semana, CÓPIA do `js/relatorio_exec.js` do painel (hash conferido no teste), com o gestao_pcm.json, o banco_dados.json e o confiabilidade.json servidos ao lado e a Gerencial aberta pelo servidor (`NEXUS_PCM_MPAS_SENHA`, o "MPA/MPS atrasadas"); na estrutura de toda a Central (os tipos no bloco "Relatório Gerencial PCM", o período e o escopo na coluna, a folha à direita); regras e como atualizar no `relatorio_exec/CLAUDE.md` |
| `copias_pcm.py` | a **conferência das cópias do PCM** (24/11/2026): a cada 6 h, por trás, compara o motor e o executivo daqui com os arquivos do PCM de agora (o repositório público) e diz quais ficaram atrás; o Gerar a semana e o executivo avisam. Sem conferência (rede fora), não avisa nada. Prova: `tests/test_pcm_copias.py` |
| `insights_pcm.py` | **Insights do PCM** (`/t/pcm/insights`, 25/11/2026): o que pede ação agora, em cinco frases (religamento aberto há mais de 7 dias, MPM do mês vencida, handover vencido, OS parada pela conta do Radar de Backlog e OS que rolou 5 semanas ou mais), com as regras da planilha de controle semanal do PCM e a lista curta no cartão; o que já mora noutra tela não se repete. Ver a seção "Insights do PCM" |
| `acompanhamento/` | **o Acompanhamento do PCM** (14/10/2026, PCM → Acompanhamento PCM): as cinco abas do painel de acompanhamento do PCM O&M (MPA, MPS, Radar de Backlog, Mapa e One Page) com as estruturas de lá e o desenho do Nexus, montadas com as fontes que o Nexus já usa (Gestão PCM, banco_dados, Gerencial, cadastro) e a curadoria da reunião de PCM no livro `nexus_pcm_curadoria` (cifrado); a coordenada da usina não sai do servidor; regras e prova no `acompanhamento/CLAUDE.md` |
| `motivos.py` | **os motivos das tarefas e a lista do backoffice** (16/10/2026, seção abaixo): o livro `nexus_pcm_motivos` (cadastro, marcas, backoffice; cifrado), o `Fora_da_programacao.json` da rodada e do repositório do PCM |
| `atribuicoes.py` | **os técnicos por usina** (17/10/2026, seção abaixo): o livro `nexus_pcm_atribuicoes` (decisões que só acrescentam, vale a última de cada usina × pessoa × papel; apoio com datas; cada linha assinada para o App) |
| `admins_app.py` | **os administradores do App de Campo** (05/11/2026, seção Técnicos por usina abaixo): o livro `nexus_acessos_app_campo`, só deles, escolhidos em Base → Acessos (a aba da tela mora na casca: `nexus/auth/telas_admins_app.py`) |
| `responsaveis.py` | **o Responsável UFV no livro** (30/10/2026, fase 3 dos técnicos por usina): de hora em hora, o `responsavel_om_id` da ficha de cada usina vai ao `nexus_pcm_atribuicoes` no papel `responsavel`, para o App mandar e assinar a PT |
| `inventario/` (03/12/2026, pedidos do PCM) | **o filtro por usina** na lista do Inventário (`?usina=`, as usinas das contagens recebidas; a escolhida filtra a lista e os números do alto) e **o "Cadastro errado?" do App** (v401): as colunas 20 a 22 do livro das contagens (`Ajuste do cadastro` "nome:…\|fabricante:…\|modelo:…", `Foto do ajuste`, `Observação`, na 1ª linha da peça) e a linha Tipo `observacao` (a observação da contagem, sem item: não é peça, não conta nem grava, `leitura.observacao_da_contagem`). A contagem mostra a nota "cadastro errado: nome → …" na peça, a observação dela e a do técnico, e a foto do ajuste em Fotos do técnico; a Curadoria lista os "Ajustes de cadastro pedidos" (`curadoria.ajustes_pedidos`), só para quem decide. O PCM corrige no Fracttal; o Nexus só mostra. Prova: `tests/test_pcm_inventario_ajuste_cadastro_03_12.py` e `test_o_filtro_por_usina` |
| `inventario/ligar_pecas.py` | **Ligar peças** (01/12/2026, Almoxarifado → Ligar peças, `/t/pcm/pecas/ligar`): o PCM liga peças do catálogo do App a um almoxarifado no Fracttal (saldo, mínimo e máximo 0), até 30 por vez, pela ponte `/os/_nexus/inventario/ligar` e pela mesma porta da Transferência (`estoque.ligar`); relê e só dá por ligada a que aparece; anota `peca_ligada`/`peca_ligada_falha` (a Auditoria mostra); só no servidor. Caso: os almoxarifados da Apolo nasceram vazios. Não é para inventar estoque: o PCM liga o que o levantamento de campo disse. Prova: `tests/test_pcm_inventario_ligar_pecas.py`; no Fracttal de verdade em 01/12/2026, uma peça ligada ao almoxarifado de teste 134082 pela ponte, confirmada pela releitura (a lista caiu de 661 para 660) e na Auditoria |
| `almox_usinas.py` | a aba Usinas e almoxarifados do Almoxarifado (12/11/2026): a lista das usinas com o local no Fracttal, os almoxarifados que o Fracttal liga a cada uma e a marcação do PCM (sem almoxarifado, compartilha, próprio), com as regras (seção Almoxarifado); o livro em `nexus/dados/almox_usinas.py` |
| `tecnicos_usina.py` | a visão da tela Técnicos por usina: o cadastro do banco, o nome da usina que vai ao App (`_fracttal`), a evidência de campo (rondas, fechamentos, programação), os avisos, os filtros em cascata, a carga inicial pela regra da equipe, a reemissão (de uma usina e o Reenviar tudo) e a comparação com a foto do App |
| `inventario/` | **o inventário do almoxarifado** (26/10/2026, em construção): `estoque.py` é o adaptador do estoque do Fracttal, a única porta de leitura e gravação de saldo, régua e peça; `contas.py` são as contas (situações, contado efetivo, substituição, janela de aprovação; puro); `leitura.py` lê as contagens do App e o estado de cada uma pelos eventos; `revisao.py` é a aba Inventário (a lista, a contagem aberta com o Sistema × Contado × Δ e a revisão do PCM), com as rotas em `__init__.py`; `gravacao.py` grava o lote aprovado no Fracttal em segundo plano, por sessão de ajuste; `regua.py` é a régua de mínimo e máximo e `curadoria.py` o fora do catálogo (com `fotos_app.py`, a rota assinada que recebe as fotos do App); a auditoria é o `revisao.montar_auditoria`; `ponte_os.py` é a ponte com o login do Fracttal (as rotas de `/os/_nexus/inventario`, a ÚNICA porta de tudo o que lê ou grava no Fracttal: o lote, gravar, continuar, encerrar, a régua acordada, cadastrar a peça); o livro `nexus_almoxarifado_inventario` (eventos, régua e curadoria) é o `nexus/dados/fato_inventario.py`. As seções abaixo |
| `motor/` | **cópia idêntica** do motor do PCM: **não edite** (mudança de regra entra no repositório do PCM e é copiada; veja o `README.md` de lá); desde 30/11/2026 a zeladoria fica fora da grade e das pendências (no App, em acompanhamento) e nenhuma tarefa entra forçada acima do dia: o dia cheio passa ao seguinte e, sem folga na semana, vai às pendências com o motivo (`motor/README.md`); antes, a do `4b0d9ee` (13/11/2026: a corretiva não é mais forçada acima dos 70% do dia e a tarefa cortada pela capacidade não some; antes, a do `cb8239c`, 23/10/2026: a MPM da última semana do mês vai para os dias livres antes de ser forçada no dia da usina) |

## Insights do PCM (`insights_pcm.py`, `templates/pcm/insights.html`; 25/11/2026)

A base de ideias é a planilha "PCM - Controle Semanal" do time (`controle_semanal.py` do PCM, num PC), pedida na reunião
do PCM de 24/11. O desenho é do Levi: "Menos é mais. Vamos tentar ser diretos e ter informações bem direcionadas, fáceis
de leitura. Não precisa ficar enchendo de KPI. Se a informação se repete, a gente mantém só uma informação."
- **Cinco cartões, uma frase cada** (a palavra do nível, o número, o pior caso e a lista que abre no cartão): religamento
  aberto há mais de 7 dias (Agir), MPM do mês vencida e aberta, usina com handover vencido, OS parada e OS que rolou 5
  semanas ou mais (Atenção). Sem nada, o cartão diz "Em dia".
- **Um número só no Nexus:** a OS parada é a conta do Radar de Backlog (`acompanhamento.dados.backlog`, mais de 25 dias, e
  a lista fica lá) e a rolagem a do Acompanhamento (`rolagens`). Ficam fora porque já moram noutra tela: MPA/MPS
  atrasadas, o backlog detalhado, a carga por supervisor e as usinas que pedem atenção; o Resumo e o Plano por tipo da
  planilha são KPI; o Plano de Ação Drone é outro assunto.
- **As regras dos três novos são as da planilha:** aberta = tarefa aberta de OS fora de Finalizados e Verificação; dias =
  o `dias` da Gestão PCM (atraso contra a data programada); usina de teste e OS do backoffice (`bo`) fora. Conferido em
  25/11 contra a planilha de 24/11: 90 religamentos abertos (o pior, 77 dias), 12 usinas com handover, 13 rolagens.
- **As observações do time** (a coluna amarela da planilha) vão na conversa da OS: cada OS do cartão leva a
  `/t/comando/conversa/os/<OS>`.
- Provar: `tests/test_pcm_insights.py` e a tela numa cópia de prova (1366 e 375 px).

## O nome do cliente é o do cadastro do Nexus (`clientes.py`; 18/10/2026)

Levi: "Use o nome do cliente no Nexus como principal". Os arquivos do PCM tiram o cliente do nome do site no Fracttal
("Cliente - Usina - UF"), e a grafia de lá não é a do cadastro: "Utragaz", "RenoGrid", "Greenyellow" e "Semp" (no
cadastro, Ultragaz, Renogrid, GreenYellow e SEMP). Achado ao provar a semana da Visão do responsável contra o Fechamento
do PCM: os números batiam cliente a cliente, o nome não.
- **Como troca:** o mesmo nome do cadastro sem diferenciar maiúscula, acento e espaço; e o erro de grafia pelo de-para
  do Fracttal no cadastro (o site liga à usina, e a ficha da usina tem o cliente), só quando todas as usinas com aquele
  começo de site são do mesmo cliente. O que não casa fica como veio (o nome composto da planilha de operações,
  "Thopen;#Renogrid", e os clientes que não estão no cadastro). Por ID, não por palpite.
- **Onde:** o `fonte` troca o campo `cliente` na cópia em memória de todos os arquivos (Gestão PCM, Fora da
  programação, relatórios, Acompanhamento, relatório executivo); o Quadro da semana na semana da rodada; as Observações
  da semana; e a marca antiga do Fora da programação, que guarda o cliente de quando foi feita.
- **Só o que o Nexus mostra:** o arquivo do PCM e o que o Nexus manda ao App e ao PCM (a planilha da rodada, o
  `Fora_da_programacao.json`) não passam por aqui. O filtro de cliente que alguém guardou com a grafia antiga ("Utragaz")
  deixa de achar a usina.
- **Sem o banco** (teste sem o banco falso, falha de rede): os nomes ficam como vieram; o banco que falhou é tentado de
  novo em 5 min. O mapa fica 10 min em memória por app. **Medido em 18/10:** 17 nomes em 1,6 s; a única troca pelo site
  é "Utragaz"; os arquivos lidos já saem só com os nomes do cadastro.

## OS do cliente pela FAMA (11/11/2026)

Levi: o cliente cria a OS na FAMA, ela aparece para o programador automático e cai no App de Campo; as retroativas
também entram. "A ideia é não ficarmos criando e editando e sim acompanhando."
- **Fase 1, sombra (no código):** o Nexus lê a lista das OS da FAMA de 10 em 10 minutos (12/11/2026, Levi: "para
  os PCMs é melhor estar acompanhando sempre"; era de hora em hora), grava no banco
  (`nexus_os_fama · fato_os_fama`, com os projetos em `dim_projeto_fama`; regras em `nexus/dados/CLAUDE.md`) e liga cada
  projeto à usina pela decisão do Levi em Base → Ligações entre bases (`FAMA · Projetos`, `nexus/cadastro/CLAUDE.md`).
  Nada muda no campo: o Quadro da semana só MOSTRA as OS da FAMA (seção "OS da FAMA no Quadro e no programador (parte
  B)", abaixo); o motor, o Gerar e o Publicar no App seguem sem a FAMA.
- **Fase 2, LIGADA desde 13/11/2026** (`NEXUS_FAMA_PROGRAMA`, padrão onde a FAMA é lida; `0` desliga): as OS da FAMA
  entram no programador com as regras do Fracttal. Com o App pronto para elas (`NEXUS_FAMA_APP=1`), vão ao App, e nas
  usinas da FAMA a preventiva do Fracttal sai da programação, porque nelas a preventiva passa a ser a da FAMA (decisão do
  Levi); até lá, a semana vai ao App sem a FAMA e a preventiva do Fracttal fica. Detalhes na seção da parte B.

## Horas por tarefa e zeladoria no motor (15/10/2026)

Levi: "as tarefas estão vindo com horas previstas para a mesma quantidade de horas da OS [...] a OS 15596 de Elias
Fausto, a OS toda tem 25 Horas, porém por tarefa está somando 25 horas por tarefa, o que causa quase 750 hora de
tarefas pendentes [...] O mesmo está acontecendo com a OS 14331" e "gostaria que o tipo zeladoria só puxasse quando o
tipo de tarefa fosse de fato zeladoria, não só pelo nome, tem corretiva sendo reconhecida como zeladoria".

- **A causa das horas:** a view `work_orders` do Fracttal devolve em `duration` a duração da OS repetida em cada
  tarefa. O `fonte_bd_api.df_semanal` (o leitor do motor e do robô do PCM desde que a fonte trocou da planilha BD para a
  API) não corrigia; o conserto antigo do PCM (`enriquecer_com_duracoes_subtarefas`) pede o JWT e não roda ali. A
  duração da tarefa vem na mesma linha, em `tasks_duration` ("Total de Horas"). Conferido no retrato de 14/10: a
  duração da OS é igual em todas as tarefas de 1.694 de 1.694 OS; a 15596 tem 25 h e as 43 tarefas somam 25 h; a 14331
  tem 6 h = 4 × 1,5 h.
- **De onde vinham os números da W42:** a 15596 com 25 h POR TAREFA (741 h na agenda, 660 pendentes, 15 mil horas)
  foi o ROBÔ do PCM (`atualizacao_semanal`), que incorpora OS nova com a duração do leitor e empurra o que estiver no
  caminho; e cada vez que uma OS nova cai no horário de uma linha já deslocada, ela vira mais uma pendente (480 do
  mesmo inversor). A 14331 (4 × 6 h na mesma segunda) foi o MOTOR: fora das MPx, ele usa a duração do leitor.
- **A regra agora:** nas OS de mais de uma tarefa, a duração é a da tarefa; sem ela, a da OS dividida pelas tarefas; OS
  de uma tarefa não muda (`fonte_bd_api._duracao_da_tarefa`). No motor, a hora da tarefa vale para TODO tipo, também
  nas MPx (Levi, sobre a 15596 com 43 × 4 h = 172 h: "Tem que ser de acordo com nova regra"): as horas fixas por sigla
  da calibração de 31/07 (MPM 1,1 h, MPA 4 h...) só valem para a tarefa sem duração, e saiu o piso de 1 h das
  preventivas (`programacao_v7.estimate_h` e `_estimate_h_sem_fracttal`). No Fracttal a MPM típica tem 10 min: se o
  campo levar mais que o plano, o conserto é no plano do Fracttal. Zeladoria é o "Tipo de tarefa" Zeladoria
  (`programacao_v7.is_zeladoria`); pelo nome, "roça" sem acento casava com "troca" e "Sorocaba", e 150 das 186 tarefas
  abertas marcadas não eram zeladoria (113 corretivas).
- **As semanas já geradas com a regra velha** gravaram "Zeladoria" no tipo (o motor escreve o rótulo dele na coluna
  Tipo, e o tipo do Fracttal se perde). Levi, 15/10, com o cartão da OS 15290 ("troca de módulos danificados") na W42:
  "Zeladoria ainda está aparecendo em corretivas na parte de PCM do Nexus". O Quadro e Tarefas e OS trocam esse
  rótulo pelo tipo do Fracttal das tarefas da Gestão PCM (`gestao_pcm.json`), pela OS e pelo nome da tarefa, quando o
  Fracttal diz outro tipo (`quadro.tipo_do_fracttal`, `telas._tipo_do_fracttal`; só lê a Gestão PCM quando a semana tem
  zeladoria; fora do ar, fica o da planilha). Na W42 real: 26 linhas Zeladoria, 9 voltam ao tipo do Fracttal (8
  corretivas e 1 administrativa); das 17 que ficam, 16 são Zeladoria no Fracttal e 1 não está mais no arquivo. Só o
  rótulo muda: o "Em paralelo" da janela continua o que a planilha planejou, e o App de Campo segue com o arquivo dele.
- **No robô do PCM:** OS nova acima de 8 h usa a duração fixa da sigla; a mesma tarefa não se repete na `_Pendentes`;
  e o passo A2 (incorporar OS nova) não reincorpora o que o `Observacoes_Semana_Atual.txt` tira (`não` e `sem:`). O A2
  roda ANTES do A3, que apaga: a cada rodada a OS tirada voltava, deslocava o que estivesse no horário dela e só então
  saía (15/10 12:24: a 15596, tirada pelo PCM às 09:42, deslocou 19 tarefas e mandou 9 para as pendentes).
- **Onde está:** nos dois lados, com a cópia idêntica: repositório do PCM `fd39672` (11:54) e `bd4f673` (a pedido do
  Levi) e a cópia do motor do Nexus (a semana que o Nexus gera, desde a W43). As linhas que o robô já tinha gravado na
  W42 (as 25 h da 15596, as pendentes repetidas) ficam como estavam: ele não recalcula linha antiga (Levi: "As
  antigas infelizmente já era").
- **Prova:** W43 com a mesma foto (`ferramentas/gerar_semana_foto.py`, 14/10 15:06): duração por tarefa e zeladoria
  pelo tipo: maior dia de equipe 24,2 h → 10,3 h; 14331 24 h → 6 h; zeladoria terceirizada 31 → 18 linhas. Com a hora
  da tarefa também nas MPx: a 15596 cabe inteira (43 tarefas, 25 h; antes 10 na agenda e 33 pendentes); agenda 1.052
  → 1.586 linhas e 1.598 → 1.133 h; pendentes 2.255 → 651 h. Testes: `tests/test_pcm_motor_regras.py` (7 mutações,
  todas pegas). O A2 do robô, num caso montado (o "não" e o "sem:" ficam de fora, o resto entra). No robô, a 1ª rodada
  de verdade com o `fd39672` (15/10 12:24, Brasília) mudou a W42 do `banco_dados.json`: pendentes 2.222 linhas e
  20.955 h → 1.246 e 1.516 h; linhas de 8 h ou mais 695 → 15; pendentes repetidas 1.326 → 423 (as antigas).

## Motivos das tarefas, Fora da programação e o backoffice (`motivos.py`; 16/10/2026)

Levi, 16/10/2026, com a lista de 11 motivos (Engenharia, Chamados (garantia), Performance, Aguardando Cliente, Aguardando
Concessionária, Aguardando Material, Aguardando Fabricante/Terceiro, Condições Climáticas Adversas, Prioridade, Sinistro,
Pendente recurso), "temos que montar um painel de acompanhamento as OSs que saíram da programação por esses motivos!",
"Também temos que ter um canto no PCM onde podemos controlar todos esses motivos" e, à parte, "Quando a OS estiver
atrelada como responsável para alguém do time de backoffice, desconsiderar para a programação da semana". Cada regra
abaixo foi decisão dele (perguntada antes, pela regra "me pergunte antes de botar qualquer filtro ou parâmetro"):

- **O motivo se marca só no Nexus** (não vai ao Fracttal); o App de Campo só mostra. **Por TAREFA e UM por tarefa**
  (marcar outro troca). A tarefa = OS + código do ativo + nome (`motivos.item_id`); a marca feita pelo número da OS
  (painel) vem da Gestão PCM, que não traz o código, e vale para a tarefa em todos os ativos da OS; a do ativo vence a da
  OS (`motivo_de`). As comparações: OS como inteiro, código maiúsculo sem espaço, nome sem acento, sem caixa, espaço
  único (as mesmas no motor e no robô: o teste de contrato roda o módulo deles).
- **Quem:** marcam e tiram o administrador, o setor PCM, os supervisores (Supervisão Campo desde 10/12/2026, onde
  eles estão hoje, e o antigo Responsáveis UFV, sem ninguém; `telas.pode_marcar`) e o TÉCNICO
  pelo App de Campo, com qualquer motivo do cadastro, valendo na hora como a do PCM (Levi, 16/10/2026, depois da 1ª
  versão: "Sim, e já vale" e "Todos do cadastro"); o cadastro dos motivos (incluir, editar, dizer se tira, tirar) é do
  administrador e do setor PCM (`pode_programar`). **O Cadastro de motivos edita na própria linha** (Levi, 18/10/2026:
  o Editar abria "um card nada a ver abaixo"; o nome, a descrição e o "tira" se mudam na coluna deles): o `<form>` de
  cada linha fica na célula das ações e os campos se ligam a ele pelo atributo `form`; o Salvar só aparece na linha que
  mudou, e mudar o "tira" de motivo com tarefas pede confirmação. **A etiqueta do Fracttal de cada motivo** (Levi,
  19/10/2026: "ligar a uma etiqueta do Fracttal para quando o técnico justificasse etiquetaria aquela OS"): a coluna
  "Etiqueta no Fracttal" guarda o NOME (`dim_motivo.etiqueta_fracttal`, no fim), com as etiquetas que já estão nas OS
  (o gestao_pcm.json) de sugestão e qualquer nome aceito. A sugestão é uma lista do Nexus (`static/pcm-etiqueta.js`:
  filtra sem acento, setas, Enter, Esc, "Sem etiqueta" limpa), não o `<datalist>` do navegador, que abria fora do estilo
  e torto (Levi, 19/10: "tá bugadasso"); vai no `Fora_da_programacao.json` (`motivos[].etiqueta`).
  Quem etiqueta é o App, com o login do técnico (a justificativa chega ao Nexus pelo servidor do App, sem esse login):
  ao justificar, põe a do motivo; ao trocar ou tirar a justificativa, tira a antiga (decisões do Levi, 19/10); só a
  justificativa do técnico etiqueta (a marca do PCM no Nexus, não). O contrato: `app-campo-docs/_propostas/etiqueta-motivo/LEIA.md`.
  **A nota da OS ao escolher o motivo** (20/10/2026, Levi: "quando selecionar o motivo vai preencher na nota da OS a
  data, o nome da tarefa, o ativo e o motivo de não fazer a tarefa"; "a justificativa do técnico também deve estar na
  OS"): uma linha no FIM da nota da OS no Fracttal, o que já existe fica. O formato é o do Levi (25/10/2026), uma linha
  por justificativa: `[21/10/2026 14:32] - [<tarefa da programação>] - <motivo>`, mais ` - [<justificativa>]` só quando
  há texto (quebra de linha e espaço repetido viram um espaço). O ativo não entra. As justificativas se juntam com uma
  quebra de linha, sem linha em branco entre elas; as notas antigas, no formato de 3 linhas, ficam como estão. O App
  escreve a MESMA linha (`_fora_nota_linha`/`_fora_nota_juntar`, v300), e os dois testes usam os mesmos exemplos. Ao escolher (marcar ou trocar)
  no Nexus, o Nexus escreve (`nota_os.py`, na janela do Quadro e na troca do Painel) com o login do Fracttal de quem
  marcou: o login do Nexus pelo Fracttal abre a sessão do OS Creator da pessoa (`ponte.sessao_do_os`), e o
  `api.editar_nota_os` reescreve a nota inteira, por isso lê a atual antes (a linha que já está na nota não volta).
  **Em dois pedidos** (26/10/2026): o cookie dessa sessão (`os_sessao`) mora em Path=/os e o navegador não o manda a
  /t/pcm, então a marca, em /t/pcm, devolve só o pedido assinado da nota (`nota_os.pedido`: a OS e a linha feitas pelo
  servidor, de quem marcou, 10 min) e a tela o manda à ponte `POST /os/_nexus/pcm/nota` (`ponte.pcm_nota`, a mesma
  regra do comentário da Engenharia: outro site, `pode_marcar`, 401 com o login do OS Creator quando não há o do
  Fracttal), que escreve. A janela do Quadro chama logo depois da marca (`pcm-quadro.js`, `escreverNota`); o painel, ao
  abrir com o aviso da troca (`fora.html`, `data-nota-pedido`). Até 26/10 a marca escrevia no próprio pedido de /t/pcm,
  nunca via o login e **nenhuma nota do Nexus chegou ao Fracttal de 20 a 26/10** (as marcas valeram; os testes passavam
  o cookie à mão); essas notas não foram refeitas. A observação editada e o motivo tirado não escrevem; quem entra pela
  senha ou pela Microsoft não tem o login e a tela diz que a nota não saiu, com o "Entrar pelo Fracttal"; a falha na
  nota nunca derruba a marca. A justificativa do técnico, o App escreve com o login dele, com a mesma
  linha (`app-campo-docs/_propostas/nota-motivo/LEIA.md`). Prova: `tests/test_pcm_nota_os.py` (o cookie em Path=/os e o
  `sessao_do_os` de verdade: a marca não vê o login, a ponte vê). A lista do
  backoffice, de quem abre o Gerar a semana (como as observações).
- **Pelo App** (`motivos_app.py`, a rota `POST /t/pcm/motivos/app`, pública só para quem assina, como a das fotos dos
  extintores): corpo JSON {os, codigo, tarefa, motivo (id; null = tirar), obs, tecnico_hmac, tecnico_nome}; cabeçalhos
  `X-Nexus-Ts` (epoch) e `X-Nexus-Assinatura` = HMAC-SHA256 de "<ts>." + o corpo cru, com a chave derivada da
  `NEXUS_PESSOA_HMAC` (rótulo `nexus:pcm:motivos-app`; nenhuma configuração nova); janela de 15 min. A tarefa tem de
  estar na programação publicada (comparada como o motor: sem acento, caixa e espaço a mais) ou aberta na Gestão PCM (a OS
  avulsa do App, com o código que o App mandou); senão 404. Grava com origem `app` e quem marcou pelo `tecnico_hmac` (o
  nome só cifrado; o painel e a janela mostram "(App)"), mexe na marca da OS quando é ela que vale (como a janela do
  Quadro) e agenda o arquivo do robô (fora do pedido, abaixo). Respostas: 200 {ok, gravou, marca, arquivo ("em
  instantes" ou "sem mudança"), arquivo_em_dia (null, por compatibilidade)}; 400 pedido fora do
  formato ou motivo que não existe; 401 assinatura ou hora; 404 tarefa; 503 sem a chave, banco fora ou a
  justificativa na fila (abaixo: ela é gravada assim mesmo). Testes:
  `test_o_tecnico_marca_pelo_app` e `test_o_app_sem_assinatura_ou_com_tarefa_que_nao_existe_nao_grava`.
  **O App não segura o Nexus** (22/10/2026; `motivos_app.entregar`, `tests/test_pcm_motivos_app_sem_travar_22_10.py`):
  das 13:51 às 14:08, com o servidor no swap, cada gravação no livro levava minutos, o servidor do App desiste em 20 s
  e manda de novo, e 7 justificativas viraram 46 envios, cada um numa das 8 threads do Nexus esperando a vez de gravar
  (Raio-X das 14:02: 6 de 8 threads nesta rota; o Nexus parou para todo mundo). Agora a justificativa entra numa FILA
  na 1ª tentativa e um gravador por trás (a thread `nexus-motivos-do-app`) grava as que esperam juntas, numa leitura e
  numa gravação do livro (`motivos.marcar_lote`; a recusa ou o defeito de uma não derruba as outras). O pedido espera a resposta
  até 15 s (o App desiste em 20) e, com dois já esperando, responde 503 na hora; nos dois casos a justificativa é
  gravada assim mesmo. O reenvio (o mesmo envio: OS, ativo, tarefa, motivo, observação e técnico) não entra de novo na
  fila: espera a mesma, ou recebe a resposta guardada dela (só a boa, por 30 min). A leitura que falha DENTRO da
  gravação também é 503 (`motivos.BancoFora`): era 400, que o App toma por recusa definitiva e tira a justificativa do
  aparelho. E o reenvio do que o mesmo técnico já gravou HOJE pelo App volta `gravou: true` sem gravar nada (`marcar`,
  `repetida`; vale depois de um reinício, quando a resposta guardada se perde): o App só escreve a nota e a etiqueta no
  Fracttal com `gravou`, e naquele dia as 7 foram gravadas pelo envio que ele já tinha dado por perdido e nenhuma
  ganhou a nota nem a etiqueta (a linha que já está na nota ele não repete). Pelo Nexus (Quadro, painel) nada mudou.
  Simulado em escala (as 7, o banco lento, o App desistindo e reenviando até 8 vezes): antes 56 threads presas e o
  Nexus livre só em 85 s, nenhuma com "gravou" no Sincronizar; depois 3 threads, livre em 8 s, as 7 com "gravou".
- **O nome do motivo** segue a regra do Levi (16/10/2026, "Padronizar texto: sempre a primeira letra maiúscula o resto
  minúscula conforme regra gramatical"), a MESMA do App: tudo minúsculo menos a sigla de 2 a 4 letras escrita em
  maiúsculas (PCM, COS, UFV), e a 1ª letra maiúscula (`motivos.padronizar`). O cadastro inicial já nasce assim
  ("Aguardando concessionária", "Condições climáticas adversas"); o que se cria ou edita na tela é padronizado ao gravar.
  O 12º do cadastro inicial, "Vegetação alta impossibilitando ação", tira da programação (Levi, 16/10: "Sim, tira").
  O App escolhe a frase do técnico pelo id (1, 3 e 9; o `FORA_FRASE` do campo.html): renomear aqui não muda o
  Justificar. **No Nexus os três são Engenharia, Performance e Prioridade; no App, as frases do técnico** (Levi,
  18/10/2026, que desfez a troca de 16/10, quando o cadastro de produção tinha ganhado as frases "Preciso de apoio do
  setor engenharia", "Preciso de apoio do setor performance" e "Priorizei outras atividades"). Renomeados no banco em
  18/10, 03:47Z, pelo `motivos.cadastro`; o selo das marcas de outros no App lê o nome do arquivo do robô, que o servidor
  manda de novo na próxima marca. O `CADASTRO_INICIAL` guarda os nomes do nascimento do livro (o banco manda).
- **Os que tiram da programação** (o cadastro inicial: os quatro Aguardando, Condições Climáticas Adversas e Pendente
  recurso; os outros não mudam a geração: com "Priorizei outras atividades", o 9, a tarefa NÃO sai da programação e
  continua sendo cobrada nos outros dias, Levi 16/10/2026): a geração não programa a tarefa e, na semana em curso, o robô do PCM apaga as
  linhas dela (agenda e `_Pendentes`, STEP A3b) e o STEP A2 não a inclui de novo. Tirar o motivo: a tarefa volta na
  PRÓXIMA geração (o robô não a recoloca na semana em curso).
- **Backoffice:** a OS cujo responsável no Fracttal (o `Responsável` da OS, o `user_assigned`) é um nome da lista (sem
  acento e sem caixa) não entra na geração, e o robô não a inclui como OS nova; a que já está na semana em curso fica (a
  escolha dele foi "geração e robô"). Não aparece no painel, e no App não tira nada. Em 16/10 a lista do Levi casava 286 tarefas
  abertas (208 de uma pessoa só); um dos 11 nomes não aparece como responsável de OS no Fracttal. Os nomes vão ao robô
  em claro, no arquivo do repositório do PCM ("precisa disso não, faz o simples").
- **As linhas do painel em `telas.linhas_fora(cfg, g, est=None)`** (01/12/2026): saíram do `_ctx_fora` para a Minha
  equipe da Visão do responsável mostrar as mesmas linhas das usinas dele sem chamar o `_ctx_fora` (que consome o aviso
  da sessão); devolve (linhas com os campos dos filtros, finalizadas, ilegíveis). O painel não mudou. O
  `_gestao_tarefas(cfg, esperar=False)` usa só a cópia da Gestão PCM na memória (`ler_gestao_sem_esperar`; sem ela, None):
  é o da Minha equipe, que nunca espera o download; o painel segue com `esperar=True`.
- **`motivos.ids_vigentes(est)`** (01/12/2026, rodada 4 da Minha equipe): os item_id cuja última decisão marca um motivo que
  vale, a MESMA régua do `vigentes` (o agrupamento das decisões por item mora em `_decisoes_por_item`, usado pelos dois),
  sem decifrar nada. A Minha equipe confere com ele se a OS pausada da cópia da Visão (até 5 min) ainda tem motivo: o
  "Voltar para a programação" grava no livro na hora e a cópia do livro já sabe.
- **O "tirar" em `telas.tirar_motivo(cfg, item)`** (01/12/2026, rodada 3 da Minha equipe; Levi: "tem um jeito do
  supervisor fazer voltar para a programação, tá certo? Tanto como o PCM faz, ele tem que ter esse poder"): saiu do
  `fora_marcar` (o "Retornar à programação" do painel, `tirar=1`) para a tabela Fora da programação da Minha equipe chamar
  a MESMA conta ("Voltar para a programação", rota `POST /t/campo/responsaveis/equipe/fora/voltar`). Lê a marca que vale
  do banco agora (`_marca_vigente`, a mesma leitura e as mesmas recusas de antes), grava `M.marcar(cfg, alvo, None, "",
  _usuario(), origem="painel")` (o livro só conhece `quadro`, `painel` e `app`: a Minha equipe grava como "painel"),
  publica pelo `_publicar_arquivo` e devolve o aviso ({ok, erro, nota_pedido}); cada rota põe o aviso na sessão dela e
  volta para a sua tela. As duas rotas checam ANTES o `pode_marcar()` (administrador, setor PCM e os supervisores) e o
  `_de_outro_site()`. O motivo do App também se tira (só a troca dele é recusada, no `fora_marcar`). O painel e a frase
  ("Motivo tirado da OS N.") não mudaram: `tests/test_campo_minha_equipe_rodada3_01_12.py::test_o_tirar_do_painel_do_pcm_segue_igual`.
- **O painel Fora da programação** (`/t/pcm/fora-da-programacao`, `templates/pcm/fora.html`): as tarefas com motivo
  que tira e TODA justificativa que veio do App, de qualquer motivo, com o texto do técnico, quem e desde quando; a
  marca do PCM que não tira não aparece (16/10/2026: as 10 justificativas "Prioridade" de um técnico estavam gravadas e
  o painel mostrava 0; o Levi escolheu listá-las aqui). **A que não tira fica no painel só no dia em que foi
  justificada** (20/10/2026, Levi: "Se o motivo não tira da programação deve ir para o painel só se o motivo for no
  mesmo dia que eu estou vendo, se já passou e a tarefa já voltou para programação deve ir apenas para histórico"): pela
  justificativa mais nova do motivo (`telas._ultima_justificativa`, no relógio das marcas, `M._agora`); no dia seguinte
  ela sai do painel e o Histórico diz "Seguiu na programação"; justificada de novo hoje, volta. "Do App" é pelo MOTIVO (`origem_motivo`/`quem_motivo` de
  `motivos.vigentes`: a 1ª decisão da sequência com o mesmo motivo), não pela última decisão: o PCM que edita a
  observação não tira a justificativa daqui nem troca quem marcou (antes ela sumia e virava do PCM). A FINALIZADA no
  Fracttal sai sozinha (pelo estado da tarefa na Gestão PCM; a marca fica no histórico). **Filtros** (Levi, 16/10:
  "aumente a quantidade de filtros — Técnico, equipe, OS, Usina, Responsável"; as definições foram escolha dele, com o
  dado do dia, e valem também no Histórico; `telas.FILTROS_FORA`, `_campos_de_filtro`, `_filtrar`, o pedaço
  `pcm/_fora_filtros.html`): Motivo; Técnico = quem justificou (quem pôs o motivo); Equipe = a equipe da tarefa na
  programação (o `cluster` da linha da semana, gravado na marca) ou, sem ela, na Gestão PCM: é a mesma da usina no
  cadastro do Nexus (14 de 14 em 16/10); Usina (o nome); Responsável = o responsável da OS no Fracttal (a Gestão PCM; em
  16/10, dois gestores de contrato); OS = o número digitado (só os dígitos, igual). As
  listas mostram só o que existe, com quantas linhas têm cada um; os filtros somam; cada formulário da tabela leva os
  que valem (`v_<filtro>`), e a tela volta filtrada depois de salvar. Seis filtros e o Limpar cabem numa linha a 1366 px. A tabela (Levi,
  16/10, 2ª e 3ª rodadas), tudo centrado menos a Tarefa e sem a coluna Editar que abria a linha. **No estilo da tela de
  PT do Campo** (Levi, 17/10/2026: "Quero mesmo estilo de tabela em Fora da programação"; o `campo.css`, como o Técnicos
  por usina): o cabeçalho com a hora da leitura, os números do topo (fora da programação, só justificativa do App, a mais
  antiga, justificativas, finalizadas; o que está na tabela, com os filtros), as abas Painel, Histórico e Cadastro de
  motivos (`_fora_topo.html`, no lugar dos botões de cada visão) e os filtros e a tabela do Campo:
  - a usina só com o nome ("Thopen - Parelhas 1 - RN" vira "Parelhas 1"; o nome inteiro no title); o "Desde" com a
    hora; abaixo da tarefa só o tipo e a situação no Fracttal (o código do ativo, ou "todos os ativos da OS", no title:
    é o que separa duas linhas iguais da mesma OS);
  - a OS e todo nº de 5 a 6 dígitos da observação ("OS16290") em verde Grid abrem o card da OS do OS Creator por cima
    da tela, o mesmo do Histórico (`oscreator/card_os_abrir.html`): pelo id do Fracttal quando a OS está na Gestão PCM
    (`idWO`, com o status do card), senão pelo número (`NexusOsCard.abrirFolio`, `/os/_nexus/card/folio/<nº>`);
  - o motivo do técnico NÃO se troca ("se o técnico disse tá dito"; a rota recusa); o do PCM troca na própria célula
    (o selo é a lista; o que não tira pede confirmação, porque a tarefa sai do painel);
  - a observação se edita na própria célula (lápis ou clique no texto; o campo ocupa a largura da célula e não
    alarga a tabela: a 1366 px ela cabe inteira, editando ou não);
  - os três pontos do fim da linha abrem o menu com "Retornar à programação" (tira o motivo, com confirmação; o menu é
    fixo na tela, para a rolagem da tabela não o cortar);
  - a coluna **Vezes** (16/10/2026, Levi: "é bom no nexus termos o histórico de quantas vezes uma OS teve um motivo
    diferente"; escolhas dele: "cada justificativa, 1 por dia", "por tarefa", no painel) conta as justificativas da
    tarefa (a do ativo e a da tarefa em todos os ativos da OS), uma por dia e motivo (`motivos.historico`): a mesma
    justificativa no dia seguinte conta de novo, e por isso o `marcar` passou a GRAVAR a repetição em outro dia (no
    mesmo dia, não grava); só editar o texto no mesmo dia não conta; tirar o motivo não conta. O número abre, logo abaixo
    da linha, a lista com a data e hora, o motivo, quem justificou (da 1ª decisão do dia) e o texto (o mais novo);
  - saíram o "Marcar pela OS" ("atrapalha mais que ajuda": marca-se no Quadro e pelo App; a rota só aceita a tarefa
    que já tem motivo, `item`) e a nota de como o painel funciona; o aviso do arquivo do robô só aparece quando ele
    não está em dia.
  **Histórico** em `?ver=historico` (`motivos_historico.html`; Levi, 16/10/2026: "mas salva um histórico de motivos
  no fora da programação > histórico"): cada PERÍODO de motivo de cada tarefa (`motivos.episodios`: as decisões
  seguidas com o mesmo motivo; editar o texto ou repetir a justificativa não abre outro, e a contagem por dia continua a
  do `historico`, da coluna Vezes), do mais novo ao mais antigo, com de quando até quando, os dias, quem pôs o motivo e
  como saiu: "Retornou à programação" (com quem tirou; "(App)" quando foi o técnico), "Trocou para <motivo>", "Finalizada
  no Fracttal", "Motivo tirado do cadastro" ou "Ainda no painel". Nada se apaga (o livro só acrescenta decisões); o
  mesmo recorte do painel (o motivo que tira e a justificativa do App, pela origem de quem pôs o motivo) e os mesmos
  filtros do painel. O botão "Histórico" fica ao lado do "Cadastro de motivos". Cabe a 1366 px.
  Cadastro em `?ver=cadastro` (`motivos_cadastro.html`): tirar não apaga, marca `excluido` e o ID não volta, e as
  tarefas com ele perdem o motivo (a confirmação diz quantas).
- **No Quadro** (a janela da OS, também das pendentes, que agora abrem a janela pelo nome): a seção Motivo mostra o de
  agora (desde quando, quem, a observação) e marca, troca ou tira por `POST /t/pcm/quadro/motivo` (JSON; a tarefa vem da
  SEMANA, a página só diz qual). O cartão e a pendente ganham o selo (vermelho: tira; laranja: não tira — Levi, 16/10: "vermelho o que sai da
  programação, laranja o que não sai"). Nas telas do Fora da programação (painel, histórico, cadastro) o selo é só a
  letra na cor, sem o fundo (Levi, 18/10: "Tire as bordas vermelhas e laranjas, deixe só as fontes!", `q-mp--texto`);
  no Quadro segue com o fundo. Com a marca da OS
  valendo na linha, trocar ou tirar mexe nela (em todos os ativos).
- **O aviso ao setor citado** (16/11/2026, `fora_avisos.py`; Levi: "fora da programação deve notificar quem é daquele
  setor caso o setor seja citado! a notificação fica ao lado da notificação do OS Creator"): quem é do setor que o MOTIVO
  cita vê, no topo, ao lado do botão do OS Creator (ícone `calendar-x`), as tarefas que seguem fora da programação com o
  motivo, com a OS, a tarefa, a usina, a justificativa e quem marcou; o clique abre o card da OS, e "Marcar como lida" /
  "Marcar todas como lidas" gravam o `leu` no livro dos avisos do sino (`F:<item_id>:<desde>`, `comando/avisos.py`). A
  tarefa que volta à programação sai sozinha; trocar só a observação não avisa de novo; o motivo que sai e volta, avisa.
  O setor do motivo é a coluna **"Avisa o setor"** do Cadastro (`dim_motivo.setor_id`, o ID de Base → Acessos, nunca o
  nome; "0" = nenhum). Com a coluna vazia (o livro de antes de 16/11) vale o padrão pelo ID do motivo
  (`motivos.SETOR_PADRAO`): Engenharia e Performance. Chamados (garantia) ficou sem: em 16/11/2026 não havia setor
  Chamados ativo em Base → Acessos, e o PCM escolhe quem recebe. O texto da justificativa não conta (citar um setor no
  texto não avisa). O botão só aparece para setor que algum motivo cita, e só lê as cópias (`motivos.copia`, sem esperar o
  banco). Medido em 16/11/2026: 171 tarefas fora, 5 de Engenharia e 1 de Performance. Prova:
  `tests/test_pcm_fora_aviso_setor.py`.
- **O dado:** livro `nexus_pcm_motivos` (registrado no catálogo antes de existir; nasce com a 1ª gravação, que leva o
  cadastro inicial junto): `dim_motivo`, `fato_decisao_motivo` (só acrescenta, vale a última de cada tarefa) e
  `fato_decisao_backoffice` (vale a última de cada nome). Tarefa, usina, observação, nome do backoffice e quem marcou só
  cifrados (Cofre); em claro a OS, o código, o `equipamento_id`, o `tarefa_chave` e o código de quem decidiu. Gravar
  troca o livro inteiro (as três abas), relido antes; leitura que falha não grava. Cópia de prova e testes:
  `NEXUS_PCM_MOTIVOS_ARQUIVO` (o livro num arquivo).
- **O arquivo `Fora_da_programacao.json`** (`motivos.arquivo`): o cadastro, as tarefas com motivo (sem observação e sem
  quem marcou: o repositório é público) e os nomes do backoffice; `hash` = o do conteúdo. **Contrato com o App de Campo**
  (o chat do App, 16/10): o servidor do App lê da mesma pasta do `banco_dados.json` (nome e pasta fixos); é o estado de
  AGORA (a desmarcada sai); `os`, `codigo` e `tarefa` como nas linhas do `banco_dados.json` (o texto da marca é o da
  linha, só sem espaço nas pontas; código vazio = todos os ativos da OS); `usina`, `cluster` e `data_prog` (o dia em que
  estava na agenda quando foi marcada; vazio na pendente e na marca pela OS) para o App agrupar; `motivo` = o id;
  `origem` = por onde o MOTIVO foi posto, "app" (o técnico pelo App) ou "nexus" (Quadro e painel; a observação editada
  no painel não muda), sem pessoa, pedido do App para mostrar "marcado
  pelo PCM" ou "no App"; todo
  motivo das tarefas está em `motivos` (`ativo` sempre verdadeiro: tirar do cadastro tira as marcas). **O App NÃO filtra
  a programação** (Levi, 16/10: "se a programação semanal já estiver filtrada não tem necessidade de filtrar duas vezes
  no app"; v281 no ar 16/10 17:27Z): quem tira a tarefa da semana é o robô (A3b), e até ele rodar o App mostra a tarefa
  com o selo âmbar; o servidor do App tira das "OS avulsas" e dos religamentos (que o robô não alcança) a tarefa com
  motivo que tira e ainda não iniciada; a lista do backoffice NÃO tira nada no App (só a geração e o robô). O Justificar
  do App lê o cadastro do arquivo: **o arquivo tem de existir**, mesmo sem marca (o painel mostra "não existe" e o botão
  de mandar). Em 16/10 ele nasceu com a lista do backoffice (os 11 nomes do Levi, gravados pelo Claude a pedido dele;
  commit `3b3efae` no repositório do PCM). Vai (1) para
  a pasta de cada rodada (`motivos.materializar` no `geracao._preparar`; banco fora do ar = a última cópia boa da máquina, com aviso; sem
  cópia a rodada não sai) e (2) para a raiz do repositório do PCM a cada marca, cadastro e backoffice
  (`publicar_arquivo`, o PUT do `publicar.py` com `NEXUS_PCM_GITHUB_TOKEN`; igual ao de lá = não grava), **fora do
  pedido** (`publicar_depois`: 3 s depois da marca, e as marcas seguidas vão juntas numa publicação só; o botão "Mandar o
  arquivo de novo" espera e diz o resultado). Por quê: no 1º uso real do Justificar do App (16/10, 6 marcas de um
  técnico em 4 min), 3 pedidos passaram de 20 s ou deram 502: cada marca lia o livro três vezes e esperava quatro
  chamadas ao GitHub. Agora a gravação deixa a leitura guardada com o estado novo e a rota do App decide pela leitura
  guardada (a gravação relê o banco). Falhar o GitHub não desfaz a marca: o log diz e o painel mostra "desatualizado"
  com o botão de mandar de novo. Não dispara o robô: ele lê na rodada seguinte.
- **No motor e no robô do PCM** (`fora_da_programacao.py`, cópia em `motor/`): o `programacao_v7` tira da lista antes de
  montar a semana (log `[FORA DA PROGRAMAÇÃO]`); o `atualizacao_semanal` pula no A2 e apaga no A3b; o
  `gerar_pcm_json` passou a mandar o `codigo` da pendente (o Quadro marca a pendente pelo ativo). Sem o arquivo, nada
  muda.
- **Prova (16/10):** W43 com a mesma foto, motor sem marcas = o de antes (agenda 1.629 e pendentes 736, coluna a
  coluna); com 3 marcas que tiram, 1 que não tira e os 11 nomes: saíram as 3 tarefas e as 33 tarefas de 33 OS do
  backoffice que a semana teria, ficou a que não tira (agenda 1.629 → 1.606, pendentes 736 → 726). Robô, na planilha
  real da W42: o A3b tirou exatamente as 4 linhas marcadas (o ativo com marca própria que não tira ficou), o A2 só deixou
  entrar o que devia, e as 1.038 pendentes ganharam o código. Testes: `tests/test_pcm_motivos.py` (17; 19 mutações,
  todas pegas).

## Técnicos por usina (`atribuicoes.py`, `tecnicos_usina.py`, `templates/pcm/tecnicos.html`; 17/10/2026)

> Desde 05/11/2026 o "De onde vem" da tela (e o da Curadoria do inventário, com a nota do cadastro da peça nova) está na exclamação amarela do título (`explica`, `_explica.html`), não mais no pé da tela.

Levi, 17/10/2026: "cria uma estrutura que liga usina e técnico e o PCM pode editar a vontade"; "é normal usinas terem
dois técnicos e receberem de vez em quando mais técnicos"; "quero tirar do site de gestão"; "vamos deixar redondo,
depois tiramos 100% do site de gestão". Desenho: `docs/superpowers/specs/2026-10-17-tecnicos-por-usina-design.md`.

- **O que a lista quer dizer:** quem VÊ e pode rondar a usina no App de Campo. No App é o papel `executa` da tabela
  `atribuicoes` (modelo de escopo "novo", ligado em produção), que decide as usinas da aba Ronda; hoje ele vem da tela
  Organização do site de gestão e do `espelhar_bd_operacoes.py` (a regra da equipe). Não é "o designado": o
  `tecnico_om_id` do cadastro (um por usina) continua como está.
- **O dado:** livro `nexus_pcm_atribuicoes · fato_decisao_atribuicao` (catálogo: `decisao_atribuicao_pcm`). 1 linha = 1
  decisão de pôr ou tirar 1 pessoa de 1 usina num papel; só acrescenta; vale a última de cada (`usina_id`, `pessoa_id`,
  `papel`). Fixo = sem datas; apoio = `ate_data_id` (vale até o último dia, sai sozinho); agendado = `de_data_id` no
  futuro. Em claro os IDs, o `usina_fracttal` (o nome que o App usa para achar a usina) e os códigos HMAC; a observação
  só cifrada. A mesma decisão não grava de novo; o nome do Fracttal ou o código da pessoa diferentes contam como
  mudança (a reemissão), mas a reemissão nunca troca um código bom por vazio (sem o código de hoje vai o gravado). O
  tirar leva o nome e o código da linha que pôs (é por eles que o App acha o que tirar). Sem a `NEXUS_PESSOA_HMAC` nada
  se grava (a linha iria sem assinatura e o App a descartaria).
- **O nome da usina que vai ao App** (`tecnicos_usina._fracttal`, 05/11/2026): o 1º da lista do de-para, nesta ordem:
  nunca um "(sem Classificação …)" (o agrupamento do Fracttal para o ativo sem classificação) quando a usina tem outro
  nome; entre os de verdade, o que o App já usa (a foto `organizacao_app_campo · Atribuicoes`, a mesma da Comparação,
  casada pelo `_norm`) e, sem ele, o 1º em ordem alfabética. O caso: até 05/11 valia a ordem alfabética pura, o "(" vem
  antes das letras, e 4 usinas (6 vínculos) iam ao App com o "(sem Classificação 1) …" tendo o nome de verdade no
  de-para; uma usina com "… - CE" e "… - MT" depende da foto para saber qual o App conhece. Medido no banco no mesmo
  dia: 5 usinas mudam de nome escolhido, o que dá 7 linhas `executa` para o Reenviar tudo e 5 `responsavel`, que o laço
  de hora em hora reenvia sozinho. Vale para todos que mandam o nome: o Pôr, a carga inicial, a reemissão e o
  Responsável UFV. O aviso "Duas grafias no Fracttal" continua, e diz qual vai. **Sem a foto do App** (ausente, vazia
  ou o banco fora: `usinas_do_app` devolve None, e só devolve vazio quando ela vem sem nomes), a usina com dois ou mais
  nomes de verdade fica com o nome que já vale no livro: o laço, a reemissão e o Reenviar tudo não trocam a linha que
  já existe (`_nome_da_linha`), e o Pôr usa o das linhas que valem nela (sem nenhuma, o 1º em ordem alfabética); a tela
  diz "A foto do App não veio: o nome das usinas com duas grafias não muda até ela voltar" (revisão de 05/11/2026: sem
  a foto, o desempate virava a ordem alfabética e trocaria o nome que o App conhece). **Antes do deploy**, todo Nexus
  com a chave do banco tem de estar no código novo ou com `NEXUS_RESPONSAVEIS=0`: o laço velho devolve o nome velho às
  linhas `responsavel` de hora em hora, e o novo põe o certo de volta (a briga de nomes: cerca de 10 linhas por hora
  num livro que só cresce, e o App trocando o nome da usina a cada volta).
- **A tela** (PCM → Técnicos por usina), no estilo da tela de PT do Campo (Levi, 17/10: "quero que a tabela seja no
  mesmo estilo de PT e APR"; usa o `campo.css`): as abas Por usina, Por técnico, com a foto do App a
  Comparação com o App, e os Logs no fim (as duas primeiras trocam na própria página só onde a seção delas está; Comparação e
  Logs são outra página e o link navega, 18/10/2026, o Levi clicava em Por usina ali e a tela não voltava;
  `tests/test_pcm_tecnicos_js.py`), a barra de filtros e a linha que abre o
  detalhe (o "Em campo (30 dias)", o "Pôr técnico" e o "Ver nos Logs"). **O desenho de 23/12/2026** (Levi: "tá tudo
  desalinhado"): a pergunta ao lado do título; UMA barra de filtros (`.tu-barra`), com o rótulo em cima e os campos da mesma
  altura, e a situação como um campo dela (era uma fila de chips embaixo); a tabela (`.tu-t`) com o Cliente e a Equipe em
  coluna, o aviso ao lado da situação e tudo no centro, menos o nome da 1ª coluna, que só tem o cabeçalho no centro; os
  técnicos seguem um embaixo do outro (17/10), e as usinas de um técnico correm numa linha; no celular a linha vira cartão
  (`data-r`). O Histórico virou **Logs**, a última aba; o endereço segue `?ver=historico`. A busca do Por técnico acha também
  pela usina que a pessoa vê. **A revisão de 24/11/2026** (Levi; prova em
  `tests/test_pcm_tecnicos_revisao_24_11.py`): os números grandes do topo saíram ("os KPIs podem sumir", repetiam os
  chips); o "lido às" vai no "!"; a tabela sem a
  coluna Em campo ("Não precisa ficar aparecendo toda hora", ficou no detalhe); o X de tirar o técnico só aparece ao
  passar o mouse (ou no foco do teclado; no toque, meio apagado); **no Por técnico, o clique na linha abre a janela das
  usinas** (as em operação e as que ele já tem, com busca): o Salvar (`/usinas-do-tecnico`,
  `tecnicos_usina.pedidos_do_tecnico`) grava num `decidir_varias` só, dentro da trava, as novas como fixo e o tirar das
  desmarcadas; a que continua marcada não muda (o apoio guarda as datas); usina fora do cadastro recusa tudo. **Os
  Logs** (`?ver=historico`, `historico_geral`) é TODAS as decisões de todas as usinas, no modelo A do Histórico de
  OS (`filtros-os.js`: busca, De, Até, ação, cliente, usina, técnico, quem decidiu e origem, em seleção múltipla; os
  mesmos filtros pelo endereço, no servidor). **A Comparação com o App** vem por grupo (`GRUPOS_APP`: sem código, sem
  nome do Fracttal, usina que o App não reconhece, pessoa que o App não reconhece, só no App, só no Nexus), cada um com
  o que fazer e a lista, no lugar da lista única de antes ("é só uma lista gigante"). Veem os setores PCM e
  Responsáveis UFV; põe e tira quem `pode_programar`; a **carga inicial** (só administrador, só com o livro vazio) é a
  regra da equipe do App aplicada ao cadastro do Nexus, só nas usinas EM OPERAÇÃO (cada pessoa de campo recebe as
  usinas em operação com o mesmo `equipe_id`; medido em 17/10: a regra dava 53 de 227 usinas fora de operação). Ao lado de cada usina, sem gravar nada: quem rondou
  e fechou tarefa ali em 30 dias, quem é técnico na programação da semana e o técnico do cadastro. Avisos (não travam):
  sem técnico, sem nome do Fracttal, duas grafias, técnico sem e-mail (o App não o reconhece), quem esteve lá e não está
  na lista, o nome ou o código que mudou ("Reenviar ao App"). Filtros (decididos pelo Levi): equipe, cliente,
  responsável, situação e busca, em cascata; `todas=1` mostra as usinas fora de operação. **O filtro de cliente
  substituiu o de região de campo** (Levi, 17/10: "troque o filtro de região e coloque o de cliente"); na visão por
  técnico, o cliente filtra quem tem usina dele. **Tempo** (medido no banco real, 17/10): a 1ª abertura levava 11,6 s
  (cada livro pedia de novo a lista de todas as tabelas, ~0,6 s, e a programação inteira, 16,5 mil linhas, era lida
  para achar a semana em curso); agora uma listagem só (`campo.visao.carregar`), as leituras em paralelo e a
  evidência guardada por 10 min: 3,3 s fria, 0,02 a 0,06 s quente. **A programação é lida inteira desde 25/12/2026**
  (`campo/programacao_semanas.py`): lida do fim, a semana de 21/12 saía com 541 das 679 linhas e 14 dos 90 pares de usina
  e técnico sumiam da evidência (`nexus/dados/CLAUDE.md`, "A ordem no banco"). Visão por técnico. Sem o
  cadastro do banco, a tela abre com o aviso e nada grava.
- **O Reenviar tudo ao App** (05/11/2026, quem `pode_programar`, como o Reenviar de uma usina): a faixa âmbar acima das
  abas diz quantas ligações, de quantas usinas, têm o nome do Fracttal ou o código da pessoa mudado; o botão
  confirma e reemite todas num `decidir_varias` só (uma gravação do livro, origem `reemissao`), com as regras de
  sempre (`tecnicos_usina._reemissoes`, a mesma conta do de uma usina: só as que mudaram, só usina do cadastro, e sem o
  nome ou o código de hoje vai o gravado). **A conta é conferida dentro da trava** (revisão de 05/11/2026): os dois
  Reenviar mandam o `esperado` (o `resumo_da_reemissao`: a quantidade e um hash dos pares usina, pessoa, nome no
  Fracttal e código), e o `decidir_varias` monta os pedidos de uma leitura nova do livro, dentro da `_TRAVA`, e só grava
  se o resumo for o confirmado ("A conta mudou desde que a tela abriu"). O `esperado` é obrigatório (sem ele, "Faltou a
  conferência da tela"; com nada a reenviar, "Nada a reenviar", e nada grava). Na recusa, a leitura feita dentro da
  trava vale como a de agora (a cópia de 1 minuto se renova): a tela seguinte já mostra a conta nova, e não a de antes.
  E o `_linha` da reemissão pula o par que já não vale ou mudou de datas: um "tirar" no meio nunca volta atrás.
- **Os administradores do App de Campo** (`admins_app.py`, 05/11/2026; Levi: "os administradores do App de Campo e os
  técnicos por usina têm de ser escolhidos no Nexus"): o livro **`nexus_acessos_app_campo`**, aba `fato_admin_app`, só
  deles (catálogo: `decisao_admin_app`), escolhidos em Base → Acessos → Administradores do App de Campo (a aba e as
  regras da tela: `nexus/casca/CLAUDE.md`, seção Acessos). Nasceram como uma aba deste livro e saíram na revisão de
  05/11/2026: este livro é trocado inteiro a cada gravação, e um Nexus antigo (o `_gravar_cru` de antes, com o laço do
  Responsável UFV) apagaria os administradores. 1 linha = 1 decisão de pôr ou tirar 1 pessoa (`ativo` sim ou nao, papel
  `admin`, origem `tela`); só acrescenta; vale a última de cada (`pessoa_hmac`, `papel`) pela `decidida_em` (empate: a
  de depois no livro), com as datas cobrindo hoje no dia de Brasília. A conta é pelo código, não pelo `pessoa_id`: é por
  ele que o App acha a pessoa. **O `pessoa_id` vai vazio sem ficha** (2ª volta de 05/11/2026: a maioria dos
  administradores do App é do escritório): a pessoa de Pessoas e setores sem ficha, ou o **avulso**, posto pelo e-mail
  digitado (`email_do_avulso`: só @gridco.com.br), que leva o e-mail SÓ no `dados_cifrados`, com a observação (o
  contexto da cifra é o código no lugar do ID, e sem a chave do cadastro nada grava); as 12 colunas e a assinatura não
  mudam. Assinada com o rótulo `nexus:pcm:admins-app` (texto
  `admin_app|pessoa_hmac|papel|ativo|de_data_id|ate_data_id|decidida_em`), os vetores nos dois lados. Sem código, com o
  código que já vale na lista por uma ficha (venha a outra com ficha ou sem), sem a `NEXUS_PESSOA_HMAC` ou com a leitura
  que falha, nada grava; o que vale sem ficha e é posto com a ficha que hoje tem o código é "a mesma decisão". Trava
  própria, arquivo próprio na cópia de prova (`NEXUS_ADMINS_APP_ARQUIVO`). **A leitura dos dois livros não vira
  "vazio" por engano** (`livros.abas_conferidas`): o livro que existe e cuja aba não vem na listagem, ou que traz menos
  abas que o `sheet_count`, é "não li" e nada grava. O contrato:
  `C:\GridcoBuild\app-campo-docs\_propostas\admins-app-nexus\LEIA.md`.
- **O App: A1–A3 no ar na v283 (17/10/2026). `NEXUS_ATRIBUICOES=ligado` desde 29/10/2026 20:31Z: a regra é o Nexus.**
  - **A decisão do Levi:** "o app de gestão não vai mandar mais nada para o app de campo, pelo menos no quesito de
    técnicos".
  - **O caso:** um técnico, posto aqui em Colorado 1 e 2, não via as usinas no App.
  - **1ª passada (20:38Z):** postas 6, tiradas 0, adiadas 158. As pendências desta tela eram 56 sem pessoa e 10 sem
    usina.
  - **O que acontece ao zerar as pendências:** o App ENCERRA as ligações que este livro não tem, 158 naquela hora. Entre
    elas há supervisores com executa para ronda, que o Nexus não reconhecia por e-mail. O PCM e o Levi decidem o "Só no
    App" antes.
  - O contrato: `C:\GridcoBuild\app-campo-docs\_propostas\atribuicoes-nexus\LEIA.md`.
  A1: o App publica a foto `organizacao_app_campo · Atribuicoes` aos :25, que a tela compara NO IDIOMA DO APP — a grafia
  da usina e o código que vão na linha, não os IDs do Nexus — e de onde saem as pendências para a troca (inclusive a
  linha que vai sem nome do Fracttal ou sem código). A2: de 5 em 5 min o App lê este livro, confere a assinatura e, com
  `NEXUS_ATRIBUICOES=ligado`, substitui o `executa` (`simular` só conta no `/health` → `nexusAtribuicoes`: `a_por`,
  `a_tirar`). A3: ligado, a Organização recusa o "Marcar que executa" e o espelho do BD deixa o `executa` em paz. A
  assinatura é HMAC com a chave derivada da `NEXUS_PESSOA_HMAC` (rótulo `nexus:pcm:atribuicoes`); o vetor de teste está
  nos dois lados. **Do lado do App, a usina casa EXATO pelo nome do Fracttal** (não por "contém"), a linha vigente que
  não é a última do seu par assinado (usina_fracttal, pessoa_hmac) não vale (os IDs não são assinados), e **com
  qualquer pendência (sem código, sem usina) o App não tira ninguém** de usina, só põe: por isso se liga com as
  pendências em zero. A reemissão daqui (mesmos IDs, código novo) é a forma certa de corrigir uma linha.
- **Fases:** o Nexus e o App prontos (nada muda no campo); o PCM zera as pendências → o Levi confere o `simular` e liga;
  por fim o responsável da usina e a hierarquia (papel `responsavel`) e o site de gestão sai 100% da organização de
  campo.
- **A fase 3, o papel `responsavel` (`responsaveis.py`, 30/10/2026).**
  - **O pedido:** Levi, 30/10: "PT aguardando assinatura você manda para os responsáveis das UFVs do Nexus". Perguntado,
    o responsável também passa a assinar a PT da usina.
  - **Quem entra:** o Nexus põe sozinho, de hora em hora (origem `cadastro`), o `responsavel_om_id` da ficha de cada
    usina não excluída. A linha leva o nome do Fracttal escolhido (o do `_fracttal`, o mesmo do `executa`) e o código
    do e-mail (`responsaveis.codigos_e_ambiguos`, a mesma conta dos administradores do App): o código da pessoa ligada
    ao usuário do Fracttal em Pessoas e setores e, sem ele, o do e-mail da ficha. Desde a revisão de 05/11/2026 vale só
    a ligação de hoje de cada usuário do Fracttal (a última decisão de cada `fracttal_id`: o religado da ficha 11 para
    a 10 deixava o código nas duas). O código que cai em duas ou mais fichas: com a ligação do Fracttal numa delas,
    vence a ligação (a ficha ligada fica com ele, a que só o tinha pelo e-mail fica sem, com o porquê); sem ligação a
    desempatar (o mesmo e-mail em duas fichas), sai de todas. A ficha desligada ou excluída não entra pelo e-mail nem
    pela ligação (2ª revisão de 05/11/2026): a pessoa recontratada tem a ficha antiga, desligada, com o mesmo e-mail da
    nova, e a ligação de Pessoas e setores feita antes ainda aponta para a antiga; ela ficava com o código e a nova, sem.
  - **Quem sai:** o responsável que a ficha trocou, ou que ficou sem. Sem código ou sem nome no Fracttal, ninguém entra,
    e a mesma pessoa que já estava fica.
  - **O que não grava:** cadastro ilegível, cadastro sem nenhum responsável, livro ilegível, ou falta de
    `NEXUS_PESSOA_HMAC` ou de `NEXUS_CHAVE_CADASTRO`.
  - **Os leitores daqui:** `atuais` e `historico` filtram pelo papel (padrão `executa`). A tela, a Visão do
    responsável e os Extintores seguem contando técnicos; `papel=None` dá todos.
  - **Desligar:** `NEXUS_RESPONSAVEIS=0` desliga o laço numa máquina.
  - **O App:** até a v313, o `responsavel` só conta em `outros_papeis` no `/health`. A v314 o usa para o aviso e a
    assinatura da PT, atrás do interruptor dela.
  - **Provar:** `tests/test_pcm_responsaveis.py` (com o código pela ligação de hoje e o código de duas fichas); 12
    mutações, todas pegas (`scratchpad/v301/mut_nx_responsaveis.py`).
- **Provar:** `tests/test_pcm_atribuicoes.py` (o livro: vigência, dia de Brasília, mesma decisão, assinatura, a
  reemissão que não põe de volta quem foi tirado e os pedidos montados dentro da trava),
  `tests/test_pcm_tecnicos_usina.py` (a visão: regra da equipe, evidência, avisos, cascata, foto do App, o nome que vai
  ao App com e sem a foto, o resumo e o Reenviar tudo; o relógio da gravação dublado em 17/10/2026, o mesmo `HOJE` da
  tela: com o dia de verdade, o apoio "até 31/10" virou passado em 01/11 e a regra o recusou),
  `tests/test_pcm_tecnicos_tela.py` (quem vê e edita, carga inicial, reenviar de uma usina e tudo com a conferência,
  o tirar entre a tela e o clique, banco fora) e `tests/test_pcm_admins_app.py` (os administradores do App: os vetores,
  o vigente, o livro só deles no arquivo e no banco de mentira, a leitura incompleta, a trava do catálogo, o radar, o
  `pessoa_id` vazio sem ficha e o avulso: o e-mail só cifrado e amarrado à linha, o domínio e a chave do cadastro); 11
  mutações, todas pegas (17/10). A tela: a cópia de prova com dados de mentira (banco dos testes, livros em arquivos,
  rede só para 127.0.0.1; 1366 e 375 px, escuro e claro).

## O menu da torre PCM (`nexus/torres/pcm/__init__.py`)

Quadro da semana, Fora da programação (16/10/2026, dos mesmos setores do Quadro), Técnicos por usina (17/10/2026, dos
mesmos setores; edita o PCM), Insights do PCM, Tarefas e OS, Gerar a
semana, Gestão PCM, PCM 52 Semanas, Torre de controle e Almoxarifado (Insights, 52 Semanas e Torre de controle ainda
são placeholder; o Almoxarifado, desde 25/10/2026, ocupa o lugar do placeholder "Peças e sobressalentes", com o mesmo
endereço `/t/pcm/pecas`). **A Semana saiu em 12/10/2026
com o código dela** (Levi: "PCM > Semana -> pode excluir essa seção e o código dela!"): a rota, o `semana.html`, o
`resumo` e o `por_equipe` do `semana.py` (aderência e horas por equipe e dia, contra as 7 h) e o CSS só dela; as regras
que as outras telas usam ficaram no `semana.py`. O 1º item do PCM (e o cartão do PCM no Início) passou a ser o Quadro
da semana. **Chamados por etiqueta e Disponibilidade saíram em 11/10/2026** (Levi: "tire essas seções"); a Disponibilidade da Performance (porta única com a
plataforma) é outra tela e continua. A **Torre de controle** seria o painel das rotinas do PCM: a planilha "Controles PCM
(editar aqui).xlsx" (pasta do PCM, 09. Programação Semanal/00. Torre de Controle PCM, 19/08/2026) lista 24 controles com
cadência, prazo e quem marca (gerar e publicar a semana toda sexta, inspeções semanais da GreenYellow toda quinta, subir
as preventivas do mês seguinte, relatório mensal aos clientes no 5º dia útil, fechamento de KPIs, auditoria do Fracttal,
MPS do semestre, MPA do ano, nova usina e saída de contrato...), e a página HTML de lá marcava o feito num `estado.json`
que nunca recebeu marca (vazio desde 17/08). **Não montar por enquanto** (Levi, 11/10/2026: "Não acho que valha a pena
montar essa torre agora, vou falar com o time de PCM"): a tela segue placeholder no menu até ele decidir.

## OS fora do App (`fora_do_app.py`, `templates/pcm/fora_do_app.html`, `/t/pcm/os-fora-do-app`; 24/11/2026)

Levi, 24/11/2026, no chat do App de Campo: "Eu quero uma lista de todos os técnicos que estão fazendo OS pelo computador" (um
técnico fechou 11 de 11 OS direto no Fracttal, sem abrir o App em duas semanas); aprovou a medição fixa por semana e mandou a
tela para cá. Decisões dele no mesmo dia: fica no PCM, logo depois do Acompanhamento PCM no menu; mostra só os técnicos de
campo, com o "Mostrar todos"; veem o PCM e a Supervisão Campo (`do_setor`) e os administradores.
- **A medição é do App** (v381; contrato em `app-campo-docs/_propostas/v381-fonte/contrato_fora_do_app_nexus.md`): `GET
  <base>/app/nexus/fora-do-app?semanas=8` com a chave das Sugestões (`NEXUS_APP_RELATOS_CHAVE`). Concluída = tarefa em status 2
  ou 3 no Fracttal com o fim na semana; pelo App = a OS de que o App fechou alguma tarefa, ou a de ronda; fora = o resto (o
  computador e o app do Fracttal não se separam). O App mede de madrugada e refaz a semana corrente e a anterior. Campo novo
  ou outro formato se pede ao chat do App de Campo.
- **O Nexus não guarda a medição:** lê a rota numa cópia de 10 minutos, na memória, como as Sugestões e os relatos de
  segurança (o dado é do App, e a tela só mostra). A versão do contrato que não é a 1 vira erro na tela, não número.
- **Técnico de campo** = quem tem usina hoje nos Técnicos por usina (papel executa), casado pelo código do e-mail
  (`codigo_da_pessoa`); quem vem do App sem e-mail só aparece no "Mostrar todos". Sem ler os Técnicos por usina, mostra todos
  e diz.
- **Na tela:** a semana (a mais nova por padrão), os totais dos técnicos de campo, a lista pelos que mais fecham fora (o %
  em vermelho a partir de 50, laranja a partir de 20), a semana anterior ao lado e, em cada um, as OS fora com o link do
  card da OS. Prova: `tests/test_pcm_fora_do_app_24_11.py` (o App de mentira).

## Almoxarifado (`almoxarifado.py`, `templates/pcm/almoxarifado.html`, `/t/pcm/pecas`; 25/10/2026)

**A navegação em 4 grupos e a Minha fila (21/12/2026).** Pedido do PCM, com um mockup da analista que usa a tela todo dia:
"interface atual sobrecarregada"; "layout mais limpo, com fila de tarefas do dia em destaque"; no mockup, "11 abas viram 4".
- **Uma navegação só** (`templates/pcm/_almox_abas.html`, incluída por TODAS as páginas do Almoxarifado, a principal
  inclusive): em cima os grupos **Minha fila, Estoque, Inventário, Ações**; embaixo, as partes do grupo de agora (o
  segmentado `.pg-seg.alm-sub`). Estoque: Por almoxarifado, Reposição, Catálogo, Avariadas, Nº de série. Inventário: Contagens,
  Curadoria, Auditoria, Andamento. Ações: Requisições, Usinas e almoxarifados, Transferir, Ligar peças. **Os endereços das telas não
  mudaram**: só a navegação. A página diz a parte dela em `aba_inventario` antes de incluir; a principal diz `principal` e
  troca a fila e as quatro do estoque no lugar (`data-aba`, os links são endereços `?aba=` de verdade).
- **Minha fila** (`almox_fila.py`) é a entrada (`/t/pcm/pecas` sem `?aba=`): junta o que espera o PCM e leva à tela de cada
  coisa; nada se faz nela. As linhas: contagens esperando aprovação (com o almoxarifado e o dia das três mais novas) e os
  ajustes de cadastro dos últimos 30 dias, do `revisao.resumo`; itens da curadoria (`curadoria.quantas_pendem`); requisições
  (a ÚLTIMA leitura feita pela aba delas, com a hora: `requisicoes.fila_lembrada`, na memória; a lista só se lê pelo login
  do Fracttal, e a fila não gasta a cota a cada abertura); peças abaixo do mínimo; usinas sem marcação. Linha com zero não
  aparece; linha que não deu para ler aparece com "–". A faixa dos quatro números fica em cima da fila.
- **Uma leitura do inventário por abertura quando o banco está ruim** (a regra de 30/10): se o `resumo` não leu, a fila nem
  tenta a curadoria (`contas(inventario_lido=False)`). Com o livro bom, a 1ª abertura lê três vezes (o `resumo`, as
  pendências da curadoria, que incluem o almoxarifado de teste, e o Andamento, de onde vem o cliente de cada linha) e depois
  nenhuma, enquanto as cópias de 5 min valem.
- **O Mínimo e máximo saiu da navegação** (Levi, 21/12/2026: "pode tirar o max e min"): a régua vai sozinha (seção da régua,
  "A régua automática"). A página segue no endereço dela, sem link.
- **Um filtro só, em todas as partes** (22/12/2026, `almox_filtro.py` e a macro `barra` de `pcm/_almox_filtro.html`; o PCM:
  "Filtro de cliente fixo: escolhe uma vez e vale para todas as abas"): Cliente, Usina, o campo da parte e a busca, sempre no
  mesmo lugar, com os rótulos em cima. O cliente e a usina escolhidos seguem no link de cada parte (`data-alm-nav`). Cada linha
  diz os dela (`data-f-cliente`, `data-f-usina`); a contagem, a peça da curadoria, o evento e a série, que só trazem o
  almoxarifado, ganham os dois da conta do Andamento (`almox_filtro.marcar`). O valor do endereço que a parte não tem continua
  na lista, para o filtro não sumir calado; o que não existe (`?ver=`, `?situacao=`, `?familia=`) é ignorado. O filtro NÃO muda
  a Minha fila nem os números do alto, que são de todos. **O Nº de série é a exceção** (Levi, 25/12/2026: "Eu quero os filtros
  no padrão do histórico de OS do OS Creator"): a barra dele é a do `filtros-os.js` (busca, botão Filtros, etiquetas com ×), e
  quem filtra segue sendo o `filtro-local.js`.
- **Os números do alto, no molde de Chamados → Garantias** (Levi, 22/12/2026: "Compacto e direto!"; a macro `kpi`): **quatro**
  por parte, numa faixa baixa, o rótulo em cima e, ao lado do número, uma nota de até quatro palavras. Clicar filtra a lista, e
  clicar de novo volta a todas (`data-fl-alterna`). O total não vira número: está no título da lista, "Contagens recebidas (123)".
  As páginas de dentro (a contagem, a régua, as requisições) usam a mesma faixa pelas `.inv-tiles`.
- **As tabelas** (Levi, 22/12/2026: "Centralize o cabeçalho e informações"; "simetria nas margens"): cabeçalho e dados no centro
  da coluna, a tabela encostada na moldura do cartão, 14 px nas duas pontas e entre os blocos. Clicar no nome da coluna ordena
  (`pcm-ordenar.js`, `data-ord` e `data-ov`). As listas longas abrem com 60 linhas e o "Mostrar mais" (`data-fl-limite`): a
  Auditoria tinha 1.404 de uma vez. No celular cada linha vira um cartão, com o rótulo à esquerda e o valor à direita.
- **O nome do almoxarifado** é um só em todas as telas (`almox_nome`, `almox_filtro.nome_de_tela`): o que o Fracttal ainda não
  nomeou ("Almoxarifado 139516") aparece pela usina, com o código embaixo.
- **A Reposição por peça** (`almoxarifado._por_peca`; o PCM: "a mesma peça que falta em várias usinas aparece uma vez, bom
  para compra em lote"): a peça uma vez, a falta somada e os almoxarifados em que falta (um só: o nome; vários: a lista
  abre). O botão "Por almoxarifado" traz a tabela de antes. As duas estão na página, e o filtro conta só a que aparece.
- **O selo da auditoria no Por almoxarifado**: a situação do mês de cada almoxarifado (a conta do Andamento, abaixo), que
  o `revisao.resumo` calcula sobre as contagens e os eventos que já leu (nenhuma leitura a mais).
- **Andamento do inventário** (`inventario/andamento.py`, `/t/pcm/pecas/inventario/andamento`; "Andamento do inventário por
  cliente", que só existia na planilha de Status): a auditoria do mês, uma barra por cliente (a parte de cada situação) com
  o mês a mês ao lado do título, e a lista. É a conta ÚNICA da auditoria (o docstring do módulo tem a regra inteira): auditada (contagem inteira do mês,
  gravada; a recusada inteira também, com a marca de recontagem), em andamento, a refazer (a última é de outro mês), nunca
  auditada e fora da conta (marcada sem almoxarifado ou compartilha, ou sem almoxarifado no Fracttal e sem marcação). A
  usina com dois almoxarifados fica com a pior. A tela do supervisor (`nexus/torres/campo/`) lê a mesma cópia
  (`andamento.lido`): o número de um bate com o do outro. Caso real de 21/12/2026: 52 de 137 usinas auditadas; das 77 "nunca
  auditadas", 68 estavam marcadas Próprio sem almoxarifado no saldo do Fracttal (a linha diz isso na nota).
- **Nº de série** (Estoque → Nº de série, `/t/pcm/pecas/serie`, `inventario/series.py`): junta numa lista os números de
  série que o técnico manda pelo App de Campo. Desde a v428 ele conta inversor, NCU, RSU e TCU por unidade, cada uma com a
  série e a foto da plaqueta, desde a v432 (25/12/2026) toda peça Rank A e desde a v436 (28/12/2026) a Rank B dos tipos com plaqueta; o pedido do PCM foi que esses dados caíssem direto num módulo de número de série do Nexus,
  em vez de ficarem escondidos em cada contagem. **De onde vem:** só de `leitura.ler`, sem o almoxarifado de teste e com as
  avariadas já levadas ao -AV. É só leitura: nada vai ao Fracttal nem grava no banco (pôr a peça em controle por série no
  Fracttal é a etapa seguinte, e depende da prova da entrada com série pela API). **A regra:** uma linha por unidade, que é
  a série (sem espaço nas pontas, em maiúscula) mais o código da peça boa; a avariada conta pela peça boa. A mesma série em
  várias contagens é uma unidade só, no almoxarifado e na usina da contagem mais nova, com "N contagens" e a primeira e a
  última data. A decisão da curadoria vale aqui: a peça cadastrada ou ligada a uma do catálogo passa a contar por ela, e a
  descartada sai. Ficam de fora a contagem cancelada, a série vazia e o "n/a" da curadoria. **Sem número** (`sem_numero`, o
  número do alto e o filtro): a unidade com "Plaqueta ilegível ou sem número" no App chega com "n/a" e a foto; sem série não se
  reconhece a unidade de uma contagem para a outra, então vale só a última contagem da peça em cada almoxarifado. A peça fora do catálogo e o genérico com série
  entram "na curadoria" (o número do alto e o filtro delas: em 21/12/2026 eram as 67 de 67 do banco, e a "peça" que o
  técnico escreveu, às vezes um parágrafo, vai só com o começo). Três alertas: **em dois lugares** (a última contagem de dois almoxarifados que contaram a peça
  traz a série), **mudou de almoxarifado** (o almoxarifado antigo contou a peça de novo sem ela; a linha diz de onde veio)
  e **em peças diferentes** (a mesma série em dois códigos, fora a curadoria). A conta fica na cópia de 5 min
  (`visao._ler`); as fotos (plaqueta e equipamento, pela rota da curadoria) só aparecem para quem `pode_programar`.
  **Os filtros** (25/12/2026): Tipo de equipamento, Cliente, Usina e Situação; os quatro números do alto são atalhos da
  Situação (o chip e a `<select>` da mesma chave andam juntos no `filtro-local.js`). **Tipo de equipamento**
  (`inventario/tipo_equipamento.py`): a palavra com que o nome da peça começa, pela lista `TIPOS`; o meio do nome não vale
  ("Tampa da caixa do inversor" não é inversor), nada se grava, e o que não casa fica "Sem tipo". Tipo novo é uma linha lá.
  **A peça sem nome:** a que a Curadoria cadastrou e o catálogo do App não traz mais aparecia só com o código (18 de 69 em
  25/12/2026); agora vale o que o técnico escreveu, com "Código fora do catálogo". A tela não liga o
  código velho a um novo parecido: quem sabe é o PCM. **O código que o PCM trocou** (28/12/2026: ele conferiu os 17 que faltavam; 15 ligados, e os 2 do SP-CTR-103.06 novo esperam o ID dele)
  segue pela peça nova, em `series.TROCADAS`, do ID do item antigo para o do novo; o que virou -AV fica avariado, na peça boa.
  Troca nova é uma linha lá, só com a confirmação dele. **As TCU da Suntrack** são dois modelos, pela
  plaqueta: T1A-SPB-300-DC2-ZB-B-S-004 é o SP-CTR-103.04, e o mesmo sem o "-004" é o SP-CTR-103.06 (o 103.06 de antes, sem controle
  por série, virou 103.09). Os pares com e sem controle por série (103.04 e 103.08, 103.06 e 103.09,
  601.05 e 601.11, 606.01 e 606.05, EAX-101.09 e EAX-101.23) não são troca nem repetição: o PCM pediu para não juntar. **O Abrir** leva a `?linha=<ID da linha>#contagem`: a contagem abre na
  etapa Contagem, na peça. Provar: `tests/test_pcm_inventario_series.py`.
- **As fotos na contagem** (25/12/2026; Levi: "quando vai para a contagem, não tem a foto do item"): cada foto na linha da peça
  dela (`curadoria.fotos_nas_pecas`); as que não são de peça (almoxarifado vazio, achado descartado) ficam em "Outras fotos do
  técnico". O App só fotografa a peça fora do catálogo, a contada por unidade, o almoxarifado vazio e o cadastro errado: a do
  catálogo contada por quantidade não tem foto em lugar nenhum. **A caixa que amplia** é uma só (`pcm/_foto_caixa.html` +
  `pcm-fotos.js`) para a Curadoria, a contagem e o Nº de série, com o zoom do `foto-zoom.js`.
- **Abrir uma contagem não espera o banco** (25/12/2026): a rota lê dentro de `fato_inventario.copia_pronta()`, em que a cópia
  vencida (até 30 min) vale na hora e se renova por trás. Só para mostrar: quem decide ou grava lê com `forcar`.
- Ficou fora (o plano de 21/12): o destino da avariada, a busca por sigla e tipo no Catálogo, o saldo na Requisição e o Excel.
- Provar: `tests/test_pcm_inventario_telas.py` (`test_os_quatro_grupos_e_a_fila_na_entrada`,
  `test_as_partes_do_inventario_ficam_juntas`, `test_o_andamento_abre_no_grupo_inventario_com_a_conta_do_mes`,
  `test_o_estoque_filtra_por_cliente_e_usina`), `tests/test_pcm_inventario_andamento.py` (a conta),
  `tests/test_pcm_almoxarifado.py::test_a_reposicao_por_peca_junta_os_almoxarifados`, `tests/test_pcm_almox_filtro.py` (o filtro
  em todas as partes, os quatro números, o menu aceso) e a tela numa cópia de prova (computador e 375 px, nos dois temas).

Levi, 25/10/2026: "No fractall temos almoxarifado, gostaria de uma visão para a gestão desse almoxarifado na parte de
PCM"; a prévia com os dados reais foi aprovada no mesmo dia. Desenho e plano: `docs/superpowers/specs/` e
`docs/superpowers/plans/2026-10-25-almoxarifado*`. Do setor PCM (outros pela marca em Base → Acessos).

- **De onde vem:** o saldo do Fracttal só sai item a item (574 chamadas por leitura); o App de Campo já faz essa
  varredura uma vez por dia, a partir de 00:00 de Brasília, e publica 4 livros (o pacote
  `app-campo-docs/_propostas/almoxarifado-nexus`). O Nexus não chama o Fracttal. As contas e o contrato estão em
  `nexus/dados/almoxarifado.py`, os MESMOS da carga do histórico (`nexus/dados/CLAUDE.md`, linha Almoxarifado).
- **O que a tela mostra:** a Minha fila com quatro números (auditadas no mês, sem mínimo, avariadas com saldo, lançadas pelo App
  com as recusadas) e as quatro partes do Estoque: Por almoxarifado, Reposição, Catálogo e Avariadas (30/10/2026). **O Consumo nas OS e o Cadastro a corrigir
  saíram em 11/11/2026** (o PCM: "Cadastros a corrigir e consumo da OS podem ser tirados"): a conta do consumo FICA (`_consumo`:
  o número "Lançadas pelo App" do alto e a versão do cliente a usam; desde 12/11/2026 cada peça leva o `de_outro_almox`, e o
  passar do mouse do número diz "N de outro almoxarifado": a peça que saiu de um almoxarifado fora dos da usina da OS, pela 15ª coluna do livro
  Peças do App v339, "ID do almoxarifado da usina da OS"; o livro de antes, sem a coluna, fica sem marca), e a do cadastro (`d["cadastro"]`) também, sem tela; o
  `?aba=consumo` e o `?aba=cadastro` de antes abrem a Reposição. Filtro na própria página (`filtro-local.js`). Onde as abas não
  cabem (no celular), a fila rola por dentro e o script da página traz a aba aberta para o meio dela ao carregar e a cada troca (`scrollIntoView({block:'nearest',
  inline:'center'})`; as páginas do inventário fazem o mesmo em `pcm/_almox_abas.html`).
- **Usinas e almoxarifados** (`almox_usinas.py`, `templates/pcm/almox_usinas.html`, `/t/pcm/pecas/usinas`; 12/11/2026; o PCM:
  "Algumas usinas não tem almoxarifado ou compartilham os almoxarifados"; o Levi: "Passa para o cadastro do nexus"). O PCM
  marca, por usina, **Sem almoxarifado** (o App deixa de cobrar o inventário dela), **Compartilha** (o técnico vê e conta o
  almoxarifado da usina dona, no inventário e na baixa) ou **Próprio** (anula o par da App Setting `ALMOX_COMPARTILHADOS` do App,
  que antes só o Levi editava). O App v343 lê o livro `nexus_almoxarifado_usinas` (o contrato e o histórico em
  `nexus/dados/CLAUDE.md`).
  - **A lista** são as usinas do cadastro com o local no Fracttal (a de-para `Fracttal · Classificação 1`). Mostra o cliente,
    os almoxarifados que o Fracttal liga a cada uma (a mesma conta da aba Por almoxarifado; sem o ciclo do App, "não lido
    agora") e a marcação do livro. A App Setting o Nexus não lê: o "!" diz que o par antigo vale para a usina sem marcação.
  - **O nome que vai ao livro** (`usina` e `usina_dona`, por onde o App acha a usina) é o MESMO dos Técnicos por usina
    (`tecnicos_usina._fracttal`, o de `nome_no_fracttal`): nunca o "(sem Classificação 1) …" quando a usina tem o nome de
    verdade. O caso da revisão de 12/11/2026: o 1º em ordem alfabética era ele em 4 usinas reais. **O nome não congela:** a
    cada gravação, de qualquer usina, o `usina` e o `usina_dona` de TODAS as linhas saem do de-para de agora. Até lá, o
    cartão avisa que o nome do livro não é o de hoje. Salvar a mesma marcação não grava outra decisão: renova os nomes, se
    mudaram, ou diz "Nada mudou".
  - **Fora da lista:** a usina marcada que saiu da lista (excluída do cadastro, sem o local no de-para ou fora do cadastro)
    segue no livro do App, com o nome de antes. A tela a mostra num grupo à parte, com o Desmarcar, e ela conta na regra sem
    cadeia.
  - **As regras** (`conferir`, sobre o livro relido sob a trava):
    - a dona é outra usina do MESMO CLIENTE, pelo cliente do cadastro das duas; se uma não o tem, pelo 1º nó do local no
      Fracttal, sem o "(sem Classificação 1)" da frente. A mensagem e o histórico (`cliente_por`) dizem qual valeu;
    - sem cadeia: a dona não é "compartilha" nem "sem almoxarifado", e a usina que é dona de outra não passa a nenhuma das duas;
    - "Sem marcação" tira a linha.
  - **Quem:** marca quem pode programar (administrador e setor PCM); quem só olha vê a lista, e o POST dele é 403. O POST de
    outro site é 403 (`_de_outro_site`). Quem entrou pela senha de administrador marca sem o `pessoa_hmac`, como no inventário.
    A pessoa com e-mail num Nexus sem a `NEXUS_PESSOA_HMAC` não marca (iria sem quem marcou), como nos Técnicos por usina.
  - **O livro que não se lê:** sem nenhuma leitura boa, a tela não mostra os números nem os selos ("Marcação não lida") e não
    deixa marcar. A falha fica guardada 20 s, e a gravação que não confirma diz "pode ter gravado: confira".
  - **Na tela:** filtros de cliente e de situação (a marcação volta ao filtro), cartões que cabem em 375 px, o selo da situação, a
    dona e de quem a usina é dona.
  - **A declaração do técnico** (23/11/2026; o PCM: "quando o técnico botar que não tem almoxarifado, mostra aqui para mim no
    inventário" e "botar que a usina é compartilhada e qual usina ela compartilha" no App). O App grava no livro
    `almoxarifado_declaracoes_app_campo · Declaracoes` (o contrato de 11 colunas em `nexus/dados/almoxarifado.py`, fechado com o
    App no mesmo dia e registrado no catálogo antes da 1ª gravação). Decisões do Levi (23/11/2026): a declaração NÃO tira a
    cobrança do App nem dá pontos; quem decide é o PCM. O Inventário mostra o cartão "Declarações dos técnicos"
    (`almox_declaracoes.pendentes`): a última de cada usina enquanto o PCM não decidiu nada daquela usina depois dela e a marcação
    de hoje não é já a declarada; o Confirmar e o "Tem almoxarifado próprio" são a marcação desta aba (`marcar`, com as regras),
    que volta ao Inventário (`voltar=inventario`). A que não se confirma como veio (usina ou dona fora da lista, dona de outro
    cliente, cadeia) mostra o porquê e o "Marcar de outro jeito". Prova: `tests/test_pcm_almox_declaracoes_23_11.py`.
  - **A lista das usinas para o App** (23/11/2026; o Levi: "O Nexus publica"): a 3ª aba do livro, `dim_usina_cliente`
    (`usina_id`, `usina` = o nome do local no Fracttal, `cliente_id`, `grupo_cliente`), de onde o App tira a dona do
    "compartilha" que o técnico declara. Duas usinas com o mesmo `grupo_cliente` são do mesmo cliente pela regra da dona
    (`lista_para_o_app`): o cliente do cadastro; sem ele, o das outras usinas do mesmo 1º nó do local no Fracttal (quando é um
    só); sem nenhum, o próprio nó. Vai junto de cada marcação; quando o cadastro mudou depois da última, a tela avisa e o botão
    "Atualizar a lista do App" (`POST /t/pcm/pecas/usinas/lista`, quem pode programar) a grava sem marcação nem decisão.
  - **A tela que não monta diz o erro** (01/12/2026): no ar ela dava 500 em todo filtro, até no que não traz linha, e no PC
    abria. Agora abre sem número nem selo, com "A tela não montou (Tipo: mensagem)" no aviso do livro e o traceback no log.
  - **Provar:** `tests/test_pcm_almox_usinas.py` (o contrato, o catálogo e o radar, marcar e desmarcar, as recusas, quem pode, o
    outro site, a tela, o livro que não se lê e o banco falso; da revisão: o nome dos Técnicos por usina, o nome que não
    congela, a fora da lista, a regra sobre o livro relido, o Nada mudou e o leitor conferido). Na cópia de prova,
    `NEXUS_ALMOX_USINAS_ARQUIVO`.
- **O filtro conta a aba à vista (30/10/2026, item 7):** o script das abas disparava `input` no formulário, que o
  `filtro-local.js` não escuta (ele ouve o `change` dos `select` e o `input` do campo de texto): as opções ficavam com os
  números da aba anterior. A troca de aba chama `FiltroLocal['alm-f'].aplicar()` (o filtro se aplica sozinho ao carregar,
  e o script das abas roda antes dele) e a barra (`data-alm-filtro`) some na aba sem tabela (Por almoxarifado). **Armadilha:** o `.cn-filtros{display:flex}` da casa vence o `[hidden]` do navegador; o `.alm-filtros[hidden]`
  do `pcm.css` é que esconde. Cada tabela leva um `data-fl-nome` próprio, senão a linha "Nenhuma peça com esses filtros"
  nunca acende (a Reposição, o saldo unitário e as Avariadas têm; o Catálogo ainda não). A tabela das peças de um
  almoxarifado aberto (Por almoxarifado, abaixo) NÃO leva `data-fl-*`: o filtro da página não a conta, e a barra some nessa aba.
- **As contas:** abaixo = mínimo > 0 e saldo < mínimo; **no limite** = saldo igual ao mínimo, separado porque o Fracttal
  costuma ter o mínimo igual ao saldo (25/10: 0 abaixo, 54 no limite); sem mínimo = mínimo 0; zerada = saldo 0.
  **Saldo unitário (30/10/2026, item 8)** = saldo 1 e mínimo 1: sai do "no limite" e vai para um grupo fechado (`<details>`)
  logo abaixo da Reposição, na MESMA `data-fl-grupo` (o filtro conta as duas tabelas); a próxima saída zera, mas não é
  pedido de compra por si, e misturado escondia as peças que estão no limite de verdade (saldo 2 e mínimo 2 segue no
  limite). A `A.situacao` do `nexus/dados` não muda (o histórico a usa): é a `_situacao` do `almoxarifado.py` que separa.
- **A Reposição por criticidade e curva (30/10/2026, item 8):** o grupo vem antes (abaixo do mínimo, depois no limite, depois
  saldo unitário: um crítico no limite não passa à frente de uma peça comum abaixo) e, DENTRO dele, a criticidade
  (1.Crítico primeiro; sem número por último), a Curva ABC (A, B, C; sem curva por último) e a falta (`_ordem`). Crit. é o
  quadradinho `.inv-crit` da Aprovação do inventário e Curva a letra, as do cadastro da peça no Fracttal (o Nexus não
  calcula curva, `nexus/dados/almoxarifado.py`); sem valor, "–". **Coluna ausente não é coluna vazia:** o livro do App de
  antes não tem Criticidade, Curva ABC nem Custo unitário (`d["tem_criticidade"]`, `["tem_curva"]`, `["tem_custo"]`), e aí a
  ordem é a de antes, as colunas mostram "–" e a conta do cadastro (`d["cadastro"]`, sem tela desde 11/11/2026) não cobra
  nada; com a coluna, ela conta a peça COM saldo e sem curva (ou sem criticidade): completar é no Fracttal. O "–" tem duas
  causas que só o `title` distingue ("sem curva no Fracttal": o PCM completa lá; "o App ainda não traz a curva": nada a cobrar), e
  por isso a ajuda da Reposição diz em UMA FRASE VISÍVEL qual coluna o App ainda não traz (a criticidade, a curva ou as duas, e o
  que a ordem usa então). As células Crit. e Curva são macros de `pcm/_almox_celulas.html`, as mesmas da Reposição e das peças
  de um almoxarifado aberto. Na
  reserva (o último ciclo aplicado) a chave da coluna não prova que o App a mandou (a carga a grava vazia): "tem" é ao
  menos uma peça com valor no histórico (`_campo(...) != ""`). A criticidade "None" (ou "nan") do `sync-xlsx` é vazio
  (`almoxarifado.campo`, a mesma definição da carga: a dimensão do histórico também não grava mais a palavra).
- **O nome inteiro da peça (16/11/2026; o PCM: "Eu queria poder ver o nome da peça inteiro, por conta da quantidade de peças
  parecidas ficar somente o tipo"):** o "Nome" do livro de itens é o `field_1` do Fracttal, curto (em produção, 47 peças
  dividiam 17 nomes: 7 "Parafuso", 5 "Porca", 4 "DPS"). O App passa a mandar no fim do livro a "Descrição" (o `description`), e
  as três leituras de tela (`almoxarifado._do_app`, `inventario.leitura._do_app` e a auditoria em `revisao`) tiram o nome do
  `dados.almoxarifado.nome_da_peca`: a descrição que contém o nome vale sozinha, a que não o contém vai depois dele ("DPS ·
  ..."), sem ela fica o nome. A busca acha pelo que só a descrição diz. Prova: `test_o_nome_inteiro_da_peca`,
  `test_a_peca_leva_o_nome_inteiro_quando_o_app_manda_a_descricao` e `test_a_peca_da_contagem_leva_o_nome_inteiro`.
- **Por almoxarifado em lista (16/11/2026; o PCM: "pediu pra essa parte ser em lista e não em cards"):** uma tabela, um
  almoxarifado por linha (cada um no seu `<tbody class="alm-linha" id="almox-<ID>">`, a linha dos números e a das peças, que
  abre embaixo dela com o "Ver peças"); a coluna do valor só existe com o custo no livro; o "–" diz "não lido" (nunca "nunca
  contado"); abaixo de 640 px cada linha vira cartão pelo `data-r`. **Da Reposição ao almoxarifado** (o PCM: "quando a gente
  apertasse na usina já fosse pra essa por almoxarifado"): o almoxarifado de cada peça é o link `?aba=almoxarifados#almox-<ID>`;
  o script troca a aba, abre as peças, desce até a linha (de novo quando as peças chegam, e o `scroll-margin-top` desconta o
  topo fixo) e a destaca; a âncora vale também ao carregar (o link numa aba nova) e no `hashchange`. Prova:
  `test_por_almoxarifado_e_uma_lista`, `test_a_reposicao_leva_ao_almoxarifado` e `test_o_css_e_o_da_lista_e_nao_o_dos_cartoes`.
- **Por almoxarifado (30/10/2026, itens 1 e 9):** cada almoxarifado mostra a **última contagem gravada** do inventário (a data, em
  Brasília, da contagem mais nova do almoxarifado em estado `gravada` ou `gravada_com_conflitos`, de qualquer tipo: a recontagem
  gravada também conta, é uma contagem real daquelas peças; a que ainda está `gravando` não; "sem contagem gravada na janela
  lida" quando o livro foi lido e não tem nenhuma gravada dali, porque o livro das contagens do App é uma janela que anda e
  "nunca contado" diria mais do que se sabe; e, se o inventário não deu para ler OU o App ainda não publica o livro, "–":
  dizer "nunca contado" seria falso) e o **valor em
  estoque por curva** (`_valor`: saldo × custo unitário que o Fracttal deu, somado por Curva ABC do cadastro da peça, "R$ total
  (A · B · C · sem curva)"; a peça COM saldo e sem custo fica fora da soma e o cartão diz "N peças sem custo no Fracttal", porque
  a soma pela metade avisa e não esconde; sem a coluna de custo no livro, sem valor e sem cobrança; total zero, isto é, nenhuma
  peça na conta (todas sem saldo informado, zeradas ou sem custo), é "–", nunca "R$ 0,00": a revisão final de 04/11/2026 achou o
  almoxarifado sem saldo informado nenhum valendo R$ 0,00, `test_valor_sem_nenhuma_peca_na_conta_e_traco`). A última contagem vem de FORA da conta de 5 min, da mesma leitura que dá o número da aba Inventário
  (`revisao.resumo`, uma só passada pelas contagens para os dois, pela cópia de 5 min do `visao._ler`; **a tela chama o
  `resumo` UMA vez por abertura e tira os dois valores dele**: a falha de leitura não fica guardada, e duas chamadas leriam o
  livro duas vezes justo com o banco ruim, `test_a_tela_le_o_inventario_uma_vez_por_abertura`; o `a_revisar` segue como o
  invólucro `int | None` das outras páginas), e o `valor`
  e o `sem_custo` saem da conta guardada (`_partes`). **"Ver peças"** (botão com `aria-expanded` e `aria-controls`): as peças
  chegam no 1º clique (o `aria-live` fica só na mensagem "lendo…"/erro, não no painel), por `fetch(nexusRota(...))`, de `GET /t/pcm/pecas/almox/<id_almox>` (`pecas_almox`, o pedaço
  `pcm/_almox_pecas.html`), que filtra as linhas da MESMA `montar()` (nenhuma leitura de livro nem do Fracttal; a página não
  engorda com centenas de linhas por almoxarifado). Sub-rota da tela: o portão de setor olha o prefixo `/t/pcm/pecas`, então
  quem não vê o Almoxarifado não vê as peças. Ordem (`_pecas_do_almox`): o grupo de gravidade (abaixo, no limite, saldo
  unitário, sem mínimo, em dia, sem saldo informado) e, dentro dele, a `_ordem` da Reposição (criticidade e curva). Saldo e mínimo
  vazios são "–" (o Fracttal não deu o número), nunca 0. Falha: "não consegui abrir as peças agora", e o clique seguinte tenta de
  novo; as peças abrem na linha de baixo, da largura da tabela; abaixo de 640 px a tabela vira cartão (`data-r`). ID desconhecido: 404;
  a fonte caída: 503.
- **A lista do Por almoxarifado é a união de três fontes (11/11/2026, item 4 da 2ª rodada; o PCM: "atualizar conforme as
  usinas forem subindo o almoxarifado e ir aparecendo as usinas"):** o Saldo do ciclo, como antes; os almoxarifados com
  contagem no livro do App (`almoxarifado_contagens_app_campo`); e os já vistos no histórico (`dim_almoxarifado`). Caso que
  criou: o almoxarifado de uma usina nova só tem peça ligada no Fracttal depois que a contagem dele é GRAVADA (é a gravação
  que liga as peças), e até o ciclo do App seguinte ele não aparecia. Mora no `montar` (`_sem_saldo`, a mesma cópia de 5 min,
  e os livros pela de 2 min), e a régua usa a lista dos cartões (o novo aparece como "sem saldo ainda" e abre sem peça). Cada um
  vem com a usina pela de-para de hoje, como o saldo (o "Usina" da contagem e o `local` da dimensão; na dimensão, sem ela, a
  `usina_id` que a carga ligou); sem a dimensão, o nome é "Almoxarifado <ID>". O mesmo almoxarifado nas duas fontes é um cartão
  só, com o nome da dimensão. **O cartão sem saldo** (o da contagem; tracejado, sem "Ver peças", e os contadores None: zero
  seria inventado, e "0 peças" diria que foi lido) diz por quê (`_porque_sem_saldo`): "Contagem enviada em dd/mm/aaaa: o saldo
  vem no próximo ciclo do App depois da gravação"; "Contagem gravada no Fracttal: o saldo vem no próximo ciclo do App"; ou,
  gravada ANTES do ciclo que a tela mostra (a `peca_gravada` mais nova do almoxarifado, `gravadas_em` do `revisao.resumo`,
  contra o início do ciclo), "... o ciclo do App de dd/mm não trouxe o saldo: confira no Fracttal as peças ligadas" (não promete
  o que já não veio). **Os só do histórico vão para "Vistos antes"** (a revisão de 11/11/2026: a dimensão nunca encolhe, e todo
  almoxarifado dela, o desativado inclusive, virava "sem saldo ainda" para sempre e contava no número do alto): um grupo
  recolhido depois dos cartões, fora deles, da régua e do número do alto, com o dia em que um ciclo o viu pela última vez
  (`_vistos_por_ultimo`: o ciclo aplicado e não anulado mais novo com linha dele na foto do mês, lida do mês mais novo para trás
  até achar todos; sem foto, "sem data no histórico"). O número do alto e a aba contam os cartões ("N sem saldo ainda" na nota,
  os da contagem). O almoxarifado de teste fica fora das três. O livro das contagens (ou a dimensão) que não se lê não
  derruba a tela: os cartões dele não aparecem, e o painel diz isso (`avisos_sem_saldo`). A explicação dos cartões mora no
  "!" do título. Prova: os `test_o_almoxarifado_que_so_tem_contagem_aparece` e seguintes de `tests/test_pcm_almoxarifado.py`
  e `test_a_regua_lista_o_almoxarifado_sem_saldo_e_nao_quebra`.
- **A aba Avariadas (30/10/2026, item 6):** a avariada COM saldo não é erro de cadastro, é peça esperando destino; saiu da
  conta do cadastro e tem aba própria, com a parada de cada uma. Cada linha da conta traz `avariado` (a marca crua do App) e
  `avariada` (a definição da tela): **use sempre `avariada`**, senão o "SP-3-AV" sem a marca vira "não avariada". **Avariada é uma definição só, a do `regua.avariada`** (a
  marca Avariado do catálogo OU o código terminado em `-AV`; o `SP-AVR-001` não): vale na aba, no número do alto (peça ×
  almoxarifado com saldo, nota "com saldo"; antes contava o catálogo inteiro) e na etiqueta do Catálogo. **"Parada"** (`_paradas`)
  = há quantos dias o saldo dela naquele almoxarifado está acima de zero SEM interrupção, pelos ciclos aplicados do
  histórico (`nexus_almoxarifado`: a foto do Saldo de cada ciclo, um livro por mês): anda do ciclo mais novo para trás
  enquanto o saldo for maior que zero, e o primeiro ciclo dessa corrida é o "desde". O ciclo anulado não conta nem
  interrompe (nem vale como começo do histórico); saldo zero, vazio ou a peça fora da foto interrompem (o que não foi
  medido não vira "continuou com saldo"). **Nunca se inventa a entrada:** com saldo desde o primeiro ciclo do histórico, a
  tela diz "há pelo menos N dias (o histórico começa em dd/mm/aaaa)"; sem corrida no histórico (ensaio, ou o saldo de hoje
  ainda não foi aplicado), "sem histórico ainda" e `dias` None. A mais parada primeiro, sem histórico por último. O valor é
  saldo × custo unitário, só com a coluna de custo no livro e o Fracttal tendo dado o custo; senão "–", nunca 0. Roda dentro
  do `montar()` (a cópia de 5 min). A aba também está na fila das páginas do inventário (`pcm/_almox_abas.html`), e o teste
  `test_pcm_inventario_telas.py` confere a fila inteira (`ABAS`).
- **Número pela metade não vai:** o saldo é o do ciclo mais novo do App só com Ciclo, Itens e Saldo do mesmo ciclo e 90%
  da lista lidos; senão, o último ciclo aplicado no histórico do Nexus, com o aviso; sem ele (o ensaio), só o aviso.
  Ciclo com mais de 36 h: o aviso com a data. Item com Lido = Não: "não lido neste ciclo", nunca "sem saldo". O consumo
  (o número do alto e a versão do cliente) vem do `fato_peca_lancada`; enquanto ele não existe, do livro Peças do App (90 dias).
- **A revisão de 25/10/2026** (cada item com teste em `tests/test_pcm_almoxarifado.py`, `test_rev_*`): livros do App que
  chegaram pela metade e o ciclo anulado no Nexus também vão para o último ciclo bom, com o aviso; saldo vazio é "não
  informado" (fora da Reposição e das contas; o cartão conta à parte); na reserva, o catálogo é só o dos itens da foto
  (a dimensão guarda todo item já visto); o Fracttal listando menos de 90% dos itens do ciclo anterior dá um aviso; a
  busca compara sem acento e sem caixa (o `data-f-busca` vai normalizado, como nas outras telas).
- **O almoxarifado de teste fica de fora (26/10/2026):** a chave `NEXUS_ALMOX_TESTE_IDS` (IDs do Fracttal separados por
  vírgula; a prova das gravações do inventário é num almoxarifado de teste, nunca num de usina: o `TESTE-INVENTARIO`, id
  134082) tira as linhas dele do Saldo, nas telas (`_do_app`, `_do_nexus`), na Base → Ligações (`ligacoes.fontes`) e no
  histórico (`carga.gerar_almoxarifado`). O filtro vem DEPOIS da conferência dos livros (`conferir_ciclo` conta as
  `Linhas de saldo` do livro inteiro, as do teste incluídas). **O consumo (`_consumo`, o livro Peças) NÃO é filtrado:** o
  almoxarifado de teste é só para ajuste de inventário, e uma peça lançada nele por uma OS entraria nas contas
  (lançadas e recusadas). Prova: `tests/test_pcm_inventario_contrato.py`. O contrato do livro das contagens do
  inventário (`almoxarifado_contagens_app_campo`, 19 colunas: as 14 de 26/10, a 14ª o `ID da linha`, a chave da linha
  junto da contagem, e as 5 de 30/10/2026 no fim) mora em `nexus/dados/almoxarifado.py` (`COLUNAS_CONTAGENS`, `contado`).
- **Como provar:** `tests/test_pcm_almoxarifado.py` (o `_semear(novas=..., custo=..., so_colunas=...)` monta o App com as
  colunas novas, ou só com uma delas; sem elas é o livro de hoje; o `_contagens` põe contagens do inventário gravadas, em
  conflito ou ainda gravando para o cartão); no navegador, a cópia de prova com os 4 livros montados na memória
  a partir de uma cópia da tabela do App (fora do repositório) e o cadastro real por GET (25/10: 12 almoxarifados, 218
  peças com saldo, 54 no limite, 22 sem mínimo, 5 avariadas, 3 lançadas e 13 recusadas).

## A versão do cliente do Quadro e do Almoxarifado (10/11/2026)

O setor Clientes (o cliente logado, ou o administrador no Modo cliente) abre `/t/pcm/quadro` e `/t/pcm/pecas` na versão
dele (`do_cliente=True` nas duas telas): `telas.quadro` e a tela do `almoxarifado.registrar` desviam para
`_quadro_do_cliente` e `pcm/almoxarifado_cliente.html` quando `setor_telas.visao_de_cliente()` (desde 16/12/2026 a linha
de cada usina do Almoxarifado é a grade alinhada dos Extintores: usina, peças, situação, saídas no mês; desde 23/12/2026 a
leitura mora em `quadro_do_cliente()` e `almoxarifado.do_cliente()`, que o cartão do Início do cliente também usa). A conta é de
`nexus/campo/versao_cliente.py` (`quadro`, `kanban`, `por_cluster` e `almoxarifado`), com as regras na seção "O cliente olhando a tela" de
`nexus/torres/campo/CLAUDE.md`: só as usinas do cliente, o mês do topo, só leitura, sem equipe, responsável, horas,
reprogramação, motivos, custo, valor, criticidade (RPN), curva, avariadas, recusas nem o inventário. As sub-rotas das duas
telas (a reprogramação, os motivos, o "Ver peças", o Inventário) continuam da Grid: o portão do cliente só abre o
endereço exato. Mudou o formato do `banco_dados.json` (`rows`: usina, os_id, dia, tipo, tarefa, codigo, status_bd) ou o
da conta do Almoxarifado (`linhas`, `consumo`)? A versão do cliente muda junto (`tests/test_clientes_versoes_entrega2.py`).
Desde 22/12/2026 o cliente baixa o Excel e o PDF de cada almoxarifado, no estilo Grid (`?formato=xlsx|pdf&almox=<id>` na
própria tela, `campo/cliente_relatorio.py`): só o que a tela mostra a ele, e almoxarifado de outro cliente dá 404.

## Inventário do almoxarifado: o fluxo, as regras, a chave de teste e como provar (`inventario/`; 26/10/2026)

Levi, 26/10/2026: o técnico conta as peças no App, o PCM revisa e aprova no Nexus, e o Nexus grava o saldo contado no
Fracttal, no login de quem aprova. Desenho: `docs/superpowers/specs/2026-10-26-inventario-almoxarifado-design.md`; o que o
Fracttal aceita de verdade: `...-passo0.md`. Cada parte tem a seção dela abaixo; aqui, o caminho inteiro.

**O fluxo:**
1. **O App** (a sessão do App, pelo contrato de 19 colunas): o técnico conta às cegas (sem ver o saldo) e o App publica
   `almoxarifado_contagens_app_campo`. O que ele acha fora do catálogo, o genérico que identifica e as avariadas de uma peça
   boa (a aba Avariados, 30/10/2026: o Nexus as leva ao `<código>-AV`, `inventario/avariados.py`) vão como linhas próprias.
2. **Inventário** (`/t/pcm/pecas/inventario`): a lista das contagens, com o estado de cada uma pelos eventos do livro. Abrir uma
   é a contagem nas quatro etapas (Contagem, Aprovação, Gravação, Auditoria; a seção da aba Inventário, "O visual"); o Sistema
   (lido NA HORA no Fracttal), o Δ, a situação e os seis grupos chegam pela ponte (`GET /os/_nexus/inventario/<id>/lote`), com o
   botão "Gravar N alterações". **Sem nada que mexa no estoque, "Concluir sem alteração"** (23/11/2026; o PCM: "quando a usina
   não tem [...] ele não me deixa salvar, gravar zero alterações"; o "Gravar 0 alterações" vinha desligado e a contagem ficava
   para sempre a revisar): `POST /os/_nexus/inventario/<id>/concluir` (`gravacao.concluir`) confere o lote de agora como o
   Gravar (o saldo lido na hora no login de quem conclui, o N e a assinatura que a tela mostrou) e grava UM `contagem_concluida`
   no livro do inventário; nada vai ao Fracttal. Recusa a contagem com peça que mexe, com curadoria por decidir (o botão vem
   desligado: concluída, a curadoria sumiria sem ninguém decidir) e a que já foi para a gravação. A contagem fica `concluida`
   ("Concluída sem alteração"), conta como a gravada (`DA_GRAVACAO`: não se revisa, não é substituída e vale como a última
   contagem do almoxarifado). Prova: `tests/test_pcm_inventario_concluir_23_11.py`.
3. **Revisão:** tirar uma peça do lote, corrigir o número, pedir a recontagem só das peças marcadas (desde 30/10/2026: elas
   saem deste lote e o resto da contagem segue), a da contagem inteira ou, desde 16/11/2026, **cancelar a contagem** (o PCM:
   "colocar um botão no inventário de cancelar auditoria"; caso real: o mesmo técnico contou de novo, no mesmo mês, o
   almoxarifado já contado e gravado, porque o App voltava a cobrar, o que a v358 do App corrigiu), sempre com o motivo
   (cifrado). Cancelar grava o `contagem_cancelada`: a contagem fica `cancelada`, morta como a recusada (nada vai ao Fracttal,
   não substitui nenhuma, a de antes que ela tinha substituído volta à revisão, e não atende pedido de recontagem), sem a cópia
   do motivo para o técnico e sem pedido nenhum no App. Vale também para a que espera o PCM e não se aprova (a velha, a do
   contrato violado), não para a gravada, a gravando, a recusada nem a substituída. O App v358 lê o evento: a cancelada não
   atende pedido e não conta como o inventário do mês, então o almoxarifado volta a se contar no App (o livro do Nexus vai ao
   App pela cópia de 5 min, e o celular recebe a lista nova em até 30 min ou ao abrir a Ronda). Só grava no livro do
   inventário. **O motivo da recontagem chega ao técnico** (12/11/2026, Levi: "O MOTIVO TEM QUE SUBIR PARA O TÉCNICO"; o PCM
   perguntou "Quando eu peço a recontagem, o técnico consegue ver o motivo?") pela coluna `motivo_tecnico` do evento,
   cifrada para o App (a seção do livro, abaixo); o App v342 a mostra e espera a coluna. **Quem avisa o técnico depende do
   App** (04/11/2026): o da revisão de 30/10/2026 lê os pedidos, os mostra ao
   técnico e reconta só as marcadas (a contagem com o "Recontagem de"); o de hoje (v321) não lê pedido nenhum, e o PCM combina
   com o técnico por fora. As telas dizem qual dos dois pela versão do livro, e o pedido aparece em "Recontagens pedidas" até
   ser atendido (a seção da aba Inventário, "Os textos pela versão do App"). **Curadoria** (`.../curadoria`): o achado
   fora do catálogo (cadastrar no Fracttal pela ponte, é a peça X, descartar), o genérico (confirmar o específico) e a avariada
   sem cadastro (o `-AV` que não está no catálogo: cadastrar com o código fixo, é a peça X, descartar); a quantidade entra no
   lote da contagem.
4. **Gravar:** a ponte confere o N e a assinatura do lote que a tela mostrou, relê o saldo e começa a gravação em segundo plano,
   por sessão de ajuste do almoxarifado (lotes de 50; a peça que se moveu depois da contagem vira conflito e não grava). A etapa
   Gravação acompanha pelo `estado.json` (os números, uma linha por lote e o que aconteceu); a parada mostra o "Continuar" a quem aprovou (e o aviso forte se o almoxarifado ficou travado),
   e o "Encerrar" fecha a que ninguém vai continuar.
5. **Mínimo e máximo** (`.../regua`): a sugestão, o recomendado (Grid, só no livro) e o acordado (cliente), o único que vai ao
   Fracttal: pela ponte (uma peça, ou todas as do almoxarifado de uma vez) e, desde 11/11/2026, sozinho no fim da gravação de
   cada contagem (a seção da régua, "Todos os acordados de uma vez").
6. **Auditoria** (`.../auditoria`): todos os eventos do livro, com o filtro por tipo e a busca; os de uma contagem, na etapa 4
   dela.

**As regras que valem em todas as partes:** tudo o que lê ou grava no Fracttal roda na ponte `/os/_nexus/inventario/...` (o cookie
do login dele só chega em /os); só o administrador e o setor PCM (`pode_programar`) leem o saldo, revisam e gravam, e só de uma
página do Nexus; quem entrou pela senha de administrador não é uma pessoa e não revisa nem grava (a auditoria ficaria sem dono);
tudo o que grava no Fracttal (gravar, continuar, encerrar, a régua, o cadastro) confere a pessoa (`ponte_os._estoque_da_pessoa`: a
senha 409, a conta do Fracttal do cookie que não é a pessoa da sessão do Nexus 409; a régua e o cadastro não conferiam até a
revisão final de 27/10/2026);
número pela metade não vai à tela (sem o Sistema, só o contado); o motivo e o texto livre vão só cifrados (a API do banco é
aberta), e a pessoa como código (`pessoa_hmac`) e `pessoa_id`; a contagem com mais de 90 dias, do futuro ou fora do contrato não
se aprova; a gravação só roda no servidor (`NEXUS_INVENTARIO_GRAVAR=1`, `DEPLOY.md` seção 7i), e o deploy espera a gravação viva
(seção 8). **Os eventos `contagem_recebida` e `substituida` não são gravados** (decisão da Task 5, confirmada na revisão final de
27/10/2026): a leitura calcula a substituição a cada vez e não escreve; a Auditoria mostra o que foi gravado.

**A chave de teste: `NEXUS_ALMOX_TESTE_IDS`** (IDs do Fracttal, por vírgula; no servidor, `134082`, o almoxarifado
`TESTE-INVENTARIO`, com a peça `SP-TST-001`, id 53248312). Desde 12/11/2026 o `TESTE-INVENTARIO-2` (id 146124, o 2º, criado para a prova da transferência e deixado
inativo no Fracttal) é teste em TODA instalação, sem a chave (`almoxarifado.TESTE_FIXOS`: o `.env` do servidor não é nosso, e
depois da prova no ar a requisição e as transferências de teste apareciam nas telas do PCM). O almoxarifado de teste fica FORA das telas (o Saldo, a lista do
Inventário, a régua, a Curadoria e a Auditoria) e do histórico, e a sigla `TST` só vale para ele. Consequência: **a prova no
Fracttal de verdade não passa pelas telas do servidor**; ela roda numa cópia de prova em que o almoxarifado de teste aparece (o
script desliga o filtro só na cópia e deixa a sigla `TST` para ele), com o livro do inventário num arquivo
(`NEXUS_ALMOX_INVENTARIO_ARQUIVO`) e a contagem de mentira injetada só na cópia, nunca no banco.

**Como provar:**
- Os testes: `tests/test_pcm_inventario_*.py` (o adaptador, as contas, o contrato, o livro, a leitura, as telas, a gravação, a
  ponte, a régua e a curadoria) e `tests/test_deploy_espera_gravacao.py`. O `EstoqueFalso` (`tests/estoque_falso.py`) é o Fracttal
  na memória, com os defeitos pelo construtor; toda tarefa que usa o Fracttal tem o teste que manda o cookie `os_sessao` com
  `Path=/os` pelo `estoque_da_sessao` de verdade.
- No navegador, uma cópia de prova com o `EstoqueFalso` (script fora do repositório): a `ferramentas/subir_copia_de_prova.py`
  numa porta livre, o banco falso dos testes (`tests/pg_falso.py`, semeado pelos ajudantes dos testes), o livro do inventário num
  arquivo, a pasta de dados (`NEXUS_DADOS`) numa pasta temporária (a padrão, no Windows, é a do Nexus do PC), o
  `estoque._estoque_do_clone` trocado pelo `EstoqueFalso` e uma rota só da cópia que abre a sessão de uma pessoa do PCM com o cookie
  do Fracttal em `/os` (a cópia recusa todo POST para fora, e o login do Fracttal é um POST).
  A prova de 26/10/2026 achou o `}` do `@media` do fim do inventário perdido no `pcm.css` (a régua e a curadoria sem estilo na
  tela larga): `test_o_css_do_pcm_fecha_toda_chave`. Onde as dez abas do Almoxarifado não cabem (no celular), a fila rola
  por dentro, a aba de agora vem para o meio ao abrir, e o cartão das Avariadas no alto é o outro caminho para a aba.
- No Fracttal de verdade: a mesma cópia sem o `EstoqueFalso`, com `NEXUS_INVENTARIO_GRAVAR=1` no ambiente dela (sem a chave a
  gravação recusa com 409, seção da gravação), liberando o POST só para `app.fracttal.com` e `one.fracttal.com`, o
  login do Fracttal de quem prova e a contagem de mentira da `SP-TST-001` (contado 3 contra o saldo 5) mais uma linha
  `fora_do_catalogo`.

**Falta:**
- O lado do App da revisão de 30/10/2026 (a sessão do App monta pelo contrato `_propostas/inventario-contagens/REVISAO-2026-10-30.md`):
  ler os pedidos de recontagem (o da peça e o da contagem inteira) e mostrá-los ao técnico e a aba Avariados. As fotos o App
  manda desde a v323 (04/11/2026; em 01/12, cerca de 150, todas aceitas): a da peça fora do catálogo, as dos dados dela e a
  do almoxarifado vazio; a peça do catálogo é contagem cega, sem câmera, de propósito. As telas dizem o que o App faz pela
  versão do livro (`leitura._o_que_o_app_faz`), sem deploy nem chave.
- A tela da contagem no App (a sessão do App constrói pelo contrato).
- A prova no Fracttal de verdade (TESTE - PA, lendo de volta) do lote dos acordados de 11/11/2026: o fim da gravação de uma
  contagem mandando a régua acordada (a peça recém-ligada, de 0 e 0 para o acordado) e o botão "Gravar no Fracttal todos os
  acordados deste almoxarifado" em segundo plano (com a recusa da gravação parada e do modo fora do 0). Provado só com o
  `EstoqueFalso`; fica com o Levi.
- O que a prova real de 27/10/2026 no almoxarifado de teste NÃO passou (são os caminhos de defeito; o `EstoqueFalso` os supõe):
  voltar ao modo 0 numa sessão aberta sem finalizar; finalizar uma sessão vazia; repetir o `warehouse_change_mode` no 429; ligar
  a peça duas vezes; mover em modo 2; o filtro `code =` e o `field_1` (o nome) da lista de peças (o `Estoque.peca`, só da nova
  tentativa do cadastro). **Provado em 27/10/2026**, pela cópia de prova com o login do Levi (`...-passo0.md`): o cadastro da peça
  (`units_list`, `items_list`, `item_insert`), ligar, a sessão inteira (abrir, gravar 5 → 3 e 0 → 1, fechar com a referência,
  voltar ao modo 0), o histórico mostrando o fechamento na hora (o `achar_movimento` logo depois de fechar deu o movimento 7),
  o fechamento gerando par só para a peça mexida, o `id_movements` numérico e crescente, e a régua acordada relida.

## Inventário do almoxarifado: o adaptador do estoque (`inventario/estoque.py`; 26/10/2026)

Levi, 26/10/2026: o técnico conta as peças no App, o PCM revisa e aprova, e o Nexus grava o saldo contado no Fracttal.
Desenho e plano: `docs/superpowers/specs/2026-10-26-inventario-almoxarifado-design.md` e `docs/superpowers/plans/2026-10-26-
inventario-almoxarifado.md`; o que o Fracttal aceita de verdade (métodos, corpos, respostas, lidos da própria tela em 26/10):
`docs/superpowers/specs/2026-10-26-inventario-almoxarifado-passo0.md`.

- **Para que serve:** é a ÚNICA porta de leitura e gravação de estoque no Fracttal. A gravação, a régua e a curadoria só
  chamam os métodos do `Estoque` (o contrato; a `EstoqueFracttal` o cumpre, e o `EstoqueFalso` dos testes também); nenhuma
  tela fala `inventories.*` direto. `criar_peca(codigo, nome, unidade, descricao="")` manda a `descricao` no `description` do
  `item_insert` (o campo que a tela do passo 0 manda vazio), mas **ninguém a usa**: a resposta traz o `description` como
  `"<nome>    { CODE }"` (um campo de exibição) e não foi provado o que escrevê-lo faz com o catálogo do cliente (revisão final
  de 31/10/2026). **O Tipo e as Classificações (12/11/2026):** `criar_peca(..., grupos={campo: id})` manda o `id_group` (Tipo),
  o `id_group_1` (Classificação 1, a criticidade) e o `id_group_2` (Classificação 2, o Rank) no MESMO corpo, só os que vieram e
  como número (`GRUPOS`, `corpo_dos_grupos`: o vazio não vai, o id que não é número nem sai); `classificacoes()` dá as opções,
  os pares distintos (id, descrição) de cada campo, lidos das próprias peças (`items_list`, todas as páginas,
  `classificacoes_das_pecas`), porque o `groups_1_list` mistura as classificações dos ativos (nomes de usina). Provado no
  Fracttal de verdade em 12/11/2026 (o `item_insert` com os três, lido de volta igual). **O pai da peça (26/11/2026):** a peça
  nova vai com o `id_parent` do local onde moram as peças do catálogo (o "Almoxarifado" da árvore de Ativos; `_pai_das_pecas`:
  o pai mais comum da 1ª página das peças, lido uma vez por instância; sem nenhum, vai sem, como antes). Sem ele a peça nasce
  na RAIZ de Ativos (uma pessoa do PCM, 25/11: as peças da Curadoria "caindo direto no ativo, ao invés de cair no peças e
  suprimentos"); a tela do Fracttal também o manda nulo, e o PCM arrastava a peça à mão. Provado no Fracttal em 26/11/2026
  (TESTE-NEXUS-0003 nasceu debaixo do local, depois desativada; as peças de teste do Nexus que estavam na raiz foram para
  debaixo dele pelo `item_update {id, id_parent}`). A requisição de material (12/11/2026):
  `requisicoes`, `reler_requisicao`, `pecas_da_requisicao`, `aprovar_requisicao`, `recusar_requisicao`, `saida_da_requisicao`,
  `saida_com_a_os` (a Saída Geral no histórico, que agora projeta também o `document`) e `responsavel`, e o `pecas_com_grupos`
  que dá as opções e o mapa por código (a seção Requisições). Todo id é texto; `ler` devolve
  `{id_item: {saldo, minimo, maximo, ligacao, codigo}}`,
  com o que o Fracttal não disse como None, nunca 0. A `criticidade` (27/10/2026, a coluna Crit. da aprovação) é o
  `groups_1_description` da linha de saldo ("1.Crítico", "2.Necessário", "3.Importante"), vazia quando ele não diz. **Não foi
  provada no Fracttal de verdade:** a linha do passo 0 não a lista; se o campo não vier, a coluna mostra "–", nunca um nível.
- **O ajuste é uma SESSÃO do almoxarifado, não um movimento por peça:** `abrir_ajuste` (modo 2) → `gravar_saldo` (o saldo
  ABSOLUTO de cada peça, idempotente) → `fechar_ajuste(referencia)` (a referência `INVENTARIO-<h>-L<n>` vai na
  `description`). Ao fechar, o Fracttal gera, por peça mexida, um par de movimentos do tipo 15 (saída do saldo antigo
  inteiro, entrada do novo). **Enquanto o modo está aberto o almoxarifado trava Entradas, Saídas e Pedidos de compra** (no
  passo 0, o `ATHN-MTS200` estava em inventário físico, modo 3, com as duas travadas): quem abre fecha no mesmo trabalho, e
  a retomada começa pelo `modo`, fechando o que ficou aberto. Resposta perdida (a conexão cai depois do Fracttal gravar):
  confere pelo `ler` (o saldo) e pelo `achar_movimento(referencia, desde_iso)` antes de repetir; o `desde_iso` (o começo da
  gravação) faz o "não achei" parar na primeira linha mais velha, em vez de ler o histórico inteiro da cota de todos.
- **O fechamento são DOIS pedidos, e a gravação (`gravacao.py`) trata o estado do meio como um estado próprio:**
  `fechar_ajuste` faz o `finalize` e depois chama `voltar_ao_normal` (o `warehouse_update` do modo 0). Se o 2º falhar
  (429, rede, login), o fechamento JÁ VALEU: os movimentos existem e o almoxarifado segue em modo 2, travado para Entradas
  e Saídas ("fechamento feito, modo 0 pendente"). A recuperação é SÓ `voltar_ao_normal`, nunca um segundo `fechar_ajuste`
  (geraria outro par de movimentos por cima). Como reconhecer: `modo` == 2 e `achar_movimento(referencia, desde_iso)` acha
  o movimento. `voltar_ao_normal` é só para o que o Nexus abriu: nunca para o modo 3 (inventário físico, de outra pessoa).
- **Erros:** `Limite` (HTTP 429: a cota de 200/min é da EMPRESA inteira), `SemLogin` (sem login, recusado ou expirado) e
  `ErroFracttal`. O `success: false` com HTTP 200 (que o `_rpc_call` do OS Creator DEVOLVE em vez de levantar) é o `Recusado`,
  um `ErroFracttal` à parte: o único em que se sabe que nada foi feito (a resposta sem corpo ou o `criar_peca` sem o id podem
  ter vindo DEPOIS de o Fracttal gravar; a curadoria só solta a reserva do código no `Recusado`, re-revisão de 27/10/2026; a mensagem
  é o código do Fracttal, ex. `ASSET_CANNOT_BE_DESABLED_STOCK`). **A rede, o tempo, o HTTP 5xx e a resposta que não é JSON**
  (o `FracttalError` do OS Creator, `Exception` pura) viram a `SemResposta`, um `ConnectionError` (12/11/2026, a re-revisão do
  item 6, N2: o erro de rede de verdade escapava de quem só pegava `OSError` e `ErroFracttal`). O `OSError` passa como veio. A
  resposta pode ter se perdido depois de gravar, e quem grava decide. **Lista pela metade é `ErroFracttal`:** `data` que não é lista, ou
  página vazia com `start < total` (caso da revisão: `ler` devolvia 1 peça de `total: 5`), nunca uma lista curta; vale
  para `ler`, `codigos`, `achar_movimento`, `mexidas_desde`, `ultimo_movimento`, `ajustes_depois` e `modo`, que passam
  pela mesma paginação. `modo` sem o `mode` também é erro: é a conferência da trava, e vazio nunca é "0 = normal".
- **O que o adaptador lê do `api.py` do OS Creator, e o que está provado contra ele:** o marcador `session_expired` da
  `SessionExpired` (HTTP 401/403 e o `USER_NOT_LOGIN` no corpo), o texto "HTTP 429", e as frases "não está logado no
  Fracttal" (sem JWT na sessão) e "JWT do login do Fracttal expirou" (vencido e sem renovar). Os quatro casos têm teste com
  o `api` DE VERDADE do clone (só o `requests.post` trocado); se o `api.py` mudar um deles, o teste cai.
- **Ritmo e login:** 1 pedido por segundo, do início de um ao início do outro, num relógio e numa trava DO MÓDULO (`RITMO`)
  que todas as instâncias dividem: a cota é da empresa, e duas pessoas gravando juntas, cada uma com a instância dela,
  somam 1 por segundo, não 2 (é por processo e só dos pedidos do adaptador: os do OS Creator e os dos robôs não passam
  por ali). O teste dá o `ritmo` (ou o relógio e o `dormir`) e não espera de verdade. `estoque_da_sessao(app)` pega o login
  do Fracttal de quem está no pedido (`ponte.sessao_do_os`; sem ele, `SemLogin`: quem entra pela senha não grava estoque); o
  JWT e o e-mail vivem só na memória da instância, que roda cada pedido dentro de `os_web.sessao.contexto` e guarda o token
  que o `api` renovar no meio, para um trabalho de minutos não renovar a cada pedido. Chamar dentro do pedido; a instância
  pode seguir numa thread. **Chama o `api._rpc_chamar`, não o `_rpc_call`** (o `api.py` não é editado para isso): o
  `_rpc_call` trata como "gravação de OS" todo método que não é "_list", "get", "details" ou "load_" e limpa o
  cache de leituras de OS do processo inteiro a cada um; `warehouses_items_stock` e toda gravação de estoque caem aí, e cada
  pedido do adaptador esvaziaria o cache dos cards de todo mundo. Nenhum pedido daqui toca numa OS.
- **Nome de gente não entra:** o `responsible_description` do histórico de movimentos é nome de pessoa; o adaptador projeta
  só `folio`, `id_item`, `date_create`, `description`, `id_movements` e `id_movement_type`, e nunca o guarda nem o devolve.
- **O marco da retomada** (27/10/2026): `ultimo_movimento` é o maior `id_movements` (numérico e crescente, provado na prova
  real) da 1ª página do histórico, num pedido só; `ajustes_depois(marco, desde_iso, ignorar_prefixo)` dá as peças dos
  movimentos de AJUSTE (tipo 15, `TIPO_AJUSTE`) com id maior que o marco, sem as sessões da contagem. Entrada e saída comuns não
  contam (com o modo aberto não acontecem), e o movimento sem id ou sem tipo legível conta (na dúvida, para).
- **A régua** (`definir_regua`) manda só o mínimo e o máximo que vieram (como texto, o que a tela e a prova de 26/10
  mandaram), fora do modo de ajuste, sem mexer em saldo nem gerar movimento. **Conflito** (`mexidas_desde`): o histórico
  vem do mais novo ao mais velho e se lê até passar da data (a cota é de todos); data ilegível numa linha conta como
  mexida. Sem a `ignorar_referencia` (uma referência exata) nem o que começa pelo `ignorar_prefixo` (todas as sessões de uma
  contagem, `INVENTARIO-<h>-`, que a gravação passa).
- **O falso** (`tests/estoque_falso.py`): na memória, com o modo, o par de movimentos ao fechar, o fechamento em dois
  passos (`finalizado, modo 0 pendente`) e os defeitos pelo construtor (`perder_resposta`, uma vez por operação: grava e
  levanta `ConnectionError`; `limite_em`: a N-ésima chamada só; `expirar_em`: da N-ésima em diante TODA chamada da
  instância é `SemLogin`, como o adaptador de verdade, que reenvia o JWT morto). `voltar_ao_normal` é uma operação à parte
  para os defeitos, e `mover` (uma OS que lança peça) é recusado com o almoxarifado em modo 2 ou 3. O que o passo 0 não
  provou e o falso supõe (gravar fora do modo, ligar duas vezes, código repetido, abrir em modo 3, um 2º finalize, mover em
  modo 2) está no cabeçalho dele: conferir na prova no Fracttal de verdade (a seção do fluxo, "Falta").
- **Provar:** `tests/test_pcm_inventario_estoque.py`: os corpos e a ordem do passo 0, a paginação (inclusive a lista pela
  metade), o ritmo (uma instância e duas), os erros, o histórico sem nome, o fechamento em dois passos, o cache das OS
  intacto e o `api` de verdade do clone com só o `requests.post` trocado. Mutações nas regras de cada item acima (ritmo,
  nulo que vira 0, `success`, lista curta, corte da data, token renovado, nome guardado, 429, volta ao modo 0, `mode` vazio,
  `_rpc_call`), todas pegas.

## Inventário do almoxarifado: as contas (`inventario/contas.py`; 26/10/2026)

Puro (dicts entram, dicts saem): a leitura do livro, a tela do PCM, a gravação e a curadoria chamam estas contas, e só elas,
para o número não mudar de uma tela para a outra. Provado em `tests/test_pcm_inventario_contas.py` (com mutações em cada regra).

- **As seis situações** (`SITUACOES`; só `MEXEM` = para cima, para baixo e zerar grava no Fracttal): `sem_alteracao`,
  `nao_tocada` (em branco) e `curadoria` (o que o PCM ainda decide) não mexem. **Em branco não é zero:** o livro volta da API
  todo como texto ("3,0", "" e "None" no lugar do vazio) e o vazio é "não contei"; só o 0 digitado NA LINHA DA PRÓPRIA PEÇA
  é `zerar` (0 unidades achadas, ou 0 de genérico confirmado, que a curadoria atribui a uma peça em branco não a contam: foi
  o caso da peça em branco com saldo 8 que virava `zerar` por um achado de 0 unidades). **Saldo não
  informado** (peça ligada com o saldo vazio no Fracttal) vale 0 na conta, mas contar 0 nela é `sem_alteracao`, e o `sistema`
  do lote segue None para a conferência da gravação comparar igual com igual. **Peça fora da leitura de estoque** (nunca
  ligada ao almoxarifado) entra com `sistema` 0 e `ligada` falso: a gravação a liga antes. Saldo "nan" ou "inf" é "não
  informado" (None), nunca NaN no lote. **Contado negativo** nunca mexe: a peça entra como não contada e `invalido`. O 0.1 +
  0.2 do metro não vira "ajuste" (soma arredondada, comparação com folga).
- **O contado efetivo** (`contado_efetivo`, a chave da linha é o "ID da linha"): a peça vale o "Contado" da linha; "é a peça
  X" e "cadastrar" SOMAM as unidades achadas ao contado de X nessa contagem (X em branco vira só as achadas) e o total substitui
  o saldo; o genérico (`identificar`) confirmado tira as unidades do genérico e as põe no específico. Sem decisão (ou com
  uma que não é do tipo da linha), o genérico e o achado ficam na `curadoria` e não gravam; em branco não há o que decidir
  (o genérico em branco é `nao_tocada` e o achado em branco nem entra no lote). O genérico entra só como linhas
  `identificar`: se o App mandar também uma linha `item` dele, as duas somam. A mesma linha reenviada pela fila offline do
  App (mesmo "ID da contagem" e "ID da linha") conta uma vez, vale a última.
- **A avariada (30/10/2026, a aba Avariados do App; item 5 das melhorias)** chega às contas já resolvida pela `leitura.ler`
  (`avariados.resolver`, seção da leitura): a que achou o `-AV` no catálogo do App é linha `item` dele (com a marca
  `_avariado_de`) e conta como a linha da própria peça (contagem absoluta, em branco não zera, o 0 zera); a que não achou segue
  `avariado` pelo caminho do achado fora do catálogo (pendência sem `id_item` até a decisão; sem o ID da boa, pelo Código
  dela; sem o ID E sem o Código não é de peça nenhuma, e a leitura põe o aviso do App na contagem). **A avariada já decidida segue a decisão mesmo depois de se resolver** (o -AV entrou no catálogo do App no dia
  seguinte, criado por outra contagem): o "descartar" do PCM não some em silêncio. **Contado em dobro:** o `-AV` com número na
  linha direta E na da aba é `dobro` (com `invalido` junto: o caminho do contado inválido, fora do lote até o PCM corrigir;
  corrigido, entra), porque somar contaria duas vezes a mesma peça; duas linhas da aba somam, e a direta em branco não é dobro.
  **A avariada já decidida** ("é a peça Y", ou o "cadastrar", com unidades) conta como a da aba para Y: Y contada direto na
  mesma contagem é `dobro` (a revisão final de 31/10/2026: antes as duas somavam). Avariado nunca tira do bom: a boa vale a
  linha dela. O ID "None" ou "nan" que o `sync-xlsx` escreve no vazio é sem ID (`almoxarifado.id_ou_vazio`, a única definição,
  nas contas, na leitura, no resolver e na curadoria): a avariada com ele vai pelo Código, e a linha de peça com ele não vira a
  peça "None".
- **QUEM GRAVA parte do `itens_do_lote` e só leva `not tirada and situacao in MEXEM`, nunca o `contado_efetivo` direto:** ele
  devolve o genérico por identificar como um número (as unidades dele, ainda sem dono), e gravá-lo ajustaria o estoque com
  unidades que talvez sejam de outra peça.
- **`itens_do_lote`:** uma entrada por peça, na ordem do livro (`contado_campo` é o do campo já com a curadoria; `contado`, o
  que vai ao Fracttal, é o corrigido pelo PCM quando há; `tirada` fica de fora da gravação mas mantém a situação; `recontar`,
  a peça com a recontagem pedida nesta contagem, vem com `tirada` junto, para todo caminho que já deixa a tirada de fora, a
  gravação e a assinatura do lote inclusive, deixar a recontada de fora sem conhecer a regra; `dobro`, o -AV contado em dobro,
  vem com `invalido` pelo mesmo motivo). O achado fora do catálogo (e a avariada sem o -AV) por decidir é uma entrada à parte,
  sem `id_item`, na `curadoria`, com a linha em `pendentes`.
- **`substituidas`:** por almoxarifado vale a contagem INTEIRA mais nova pelo "Contada em" (o instante: -03:00 e Z se comparam);
  as velhas não gravadas ficam substituídas. **A recontagem só das marcadas (`recontagem_de` preenchido, 30/10/2026) não
  substitui ninguém:** ela traz só as peças pedidas, e como "a mais nova" tiraria do caminho a original inteira, cujas outras
  peças seguem para aprovar e gravar. Ela fica fora da escolha da nova, a original mais velha também não a substitui, e ela só
  fica velha quando uma contagem INTEIRA do almoxarifado é mais nova que ela (a gravada fica). Quem chama passa só as contagens
  VIVAS (nem a `recontagem pedida` nem a `substituída`: uma recontagem recusada como "a mais nova" substituiria as boas sem
  número para gravar no lugar), cada uma com o `recontagem_de`; a que vem sem almoxarifado não entra. **`aprovavel`: 90 dias,
  não 7.** Os 7 dias do desenho valiam enquanto não houvesse
  jeito de saber o que se moveu depois da contagem; o passo 0 achou o histórico do almoxarifado (`mexidas_desde`) e o conflito
  sai dele, peça a peça, na gravação. Os 90 dias (`APROVAVEL_DIAS`) são só o teto: a janela do livro do App e do histórico a
  ler (que gasta da cota do Fracttal, de toda a empresa). Data ilegível ou do futuro (relógio do celular adiantado além de 1
  h, que esconderia todo movimento real) não se aprova.

## Inventário do almoxarifado: as contagens e o estado de cada uma (`inventario/leitura.py`; 26/10/2026)

`leitura.contagens(cfg)` é a lista que a tela do PCM mostra: uma contagem por "ID da contagem" do livro que o App publica
(`almoxarifado_contagens_app_campo`, o contrato de 19 colunas), da mais nova para a mais velha, sem o almoxarifado de teste.
Cada uma traz `contagem_id`, `id_almox` e `almox` (o nome), `usina`/`usina_id` (o nome do cadastro quando a de-para do Fracttal
liga; senão o do Fracttal e `usina_id` None), `contada_em`, `enviada_em`, `recontagem_de` (a 19ª coluna, "Recontagem de": o ID
da contagem em que o PCM pediu a recontagem que esta atende; vazio na inteira e no livro do App sem a coluna), `linhas` (as do
App), `n_contadas`, `n_em_branco`, `n_curadoria`, `estado`, `aprovavel`, `motivo_nao_aprovavel` e `aviso`.
`livro_existe(cfg)` diz se o App já publicou o livro (sem ele a tela diz que o App ainda não publica, e não "nenhuma
contagem"); `ler(cfg)` devolve os dois com o nome de cada peça, o de cada almoxarifado do livro do saldo (`almoxarifados`, também
o que não tem contagem na lista: o cartão das recontagens o usa) e o que o App faz, pela versão do livro.

- **O que o App faz sai das colunas do livro** (04/11/2026, `_o_que_o_app_faz`, no `_do_app`): `app_com_recontagem` é o livro
  com a coluna "Recontagem de" (o App lê os pedidos de recontagem e os mostra ao técnico) e `app_com_fotos`, com a "Fotos dos
  dados" (o App manda as fotos ao Nexus); as cinco colunas da revisão de 30/10/2026 vêm juntas no App que a monta. Coluna
  ausente, livro sem linha nenhuma ou App que nem publica o livro: falso. **Nenhuma chave de configuração vira isso à mão.**
  Caso real: uma pessoa do PCM pediu a recontagem de uma peça e perguntou "aparece alguma coisa dizendo que voltou pro técnico?
  não sei pra onde foi essa informação": o App de hoje não lê os pedidos, e a tela prometia que lia. `ler` devolve os dois;
  `app_com_fotos()` dá o segundo pela cópia de agora, para a curadoria (como o `catalogo_lido`).

- **Duas fontes, dois relógios:** o livro do App vem pela cópia de 5 min do `visao._ler` (lê e liga a usina uma vez), menos na
  aprovação (`ler(cfg, app_agora=True)`: relido no pedido, e a cópia renovada com ele; a contagem mais nova que acabou de chegar
  substitui a velha antes de a velha ir ao Fracttal, revisão final de 27/10/2026); `com_teste=True` traz o almoxarifado de teste (nenhuma
  tela o pede: a curadoria o esconde como as outras desde 27/10/2026); o ESTADO sai
  dos eventos do livro do inventário e é calculado a CADA chamada: o `acrescentar` renova a cópia do livro, e a tela mostra a
  recontagem pedida na hora (com o estado guardado 5 min, o PCM a pediria de novo). **Falha de leitura (do App ou do livro do
  inventário) levanta `fato_inventario.Recusada`:** nunca devolve lista vazia nem contagem `nova`, senão a já gravada
  apareceria como a aprovar.
- **Os estados** (`ESTADOS`): `nova` (nenhum evento que mude o estado), `revisada` (`peca_tirada`, `numero_corrigido` ou
  `recontagem_item_pedida`: a recontagem só de algumas peças não mata a contagem), `recontagem_pedida` (a da contagem inteira),
  `substituida`, `gravando`, `gravada`, `gravada_com_conflitos` e, desde 16/11/2026, `cancelada` (`contagem_cancelada`, o
  Cancelar do PCM; morta como a recusada, em `MORTAS`) e, desde 23/11/2026, `concluida` (`contagem_concluida`, o Concluir sem
  alteração; conta como a gravada, em `DA_GRAVACAO`). **O lote é o conjunto de `id_item` dos
  eventos `aprovada`: a gravação (`gravacao.py`) grava UM `aprovada` por peça do lote.** Sem as peças a leitura não sabe o que falta e
  fica em `gravando`; só vira `gravada` quando toda peça do lote tem `peca_gravada`, e `gravada_com_conflitos` quando alguma tem
  `conflito` no lugar. O `erro` não encerra a peça. O `gravando` daqui é "aprovada e sem o fim nos eventos"; a gravação refina
  em andamento ou parada com o controle dela (o `estado.json`).
- **A substituição sai da conta, a leitura não escreve:** `contas.substituidas` recebe só as contagens VIVAS (nem
  `recontagem_pedida`, nem `substituida`, nem `cancelada`; uma recontagem recusada como "a mais nova" substituiria as boas sem número para gravar
  no lugar) e BOAS (sem `aviso` e com um "Contada em" legível e que não passa do relógio adiantado, `_pode_substituir`: a mais nova
  que não se aprova, por contrato violado ou por relógio de celular no futuro, tirava do caminho as que se aprovam, e o almoxarifado
  ficava sem nenhuma contagem para revisar), e, como `gravadas`, as em `gravando`, `gravada` e `gravada_com_conflitos`. O evento
  `substituida`, se alguém o gravar, também vale. A contagem de recontagem e a original seguem vivas juntas (a regra está nas
  `contas.substituidas`); uma inteira mais nova substitui as duas.
- **As avariadas são resolvidas AQUI, uma vez** (`avariados.resolver` na `ler`, sobre as linhas de cada contagem, com o
  catálogo do livro Itens do App): o lote, a curadoria, a gravação e as contas da lista veem as mesmas linhas, e o número não
  muda de uma tela para a outra. A avariada que achou UM item de código `<código da boa>-AV` (sem caixa e sem espaço; o código da
  boa pelo ID no catálogo, e sem ele, ou na linha sem o ID, o Código da linha; o "None" do `sync-xlsx` não é código) vira linha
  `item` dele com `_avariado_de`; a que não achou fica `avariado` com `_codigo_av`, `_nome_av` (`"[AVARIADO] " + o nome da boa`, o
  padrão dos -AV do livro Itens em 30/10/2026) e `_unidade_av` (a da boa), que a curadoria usa no cadastrar; a que achou DOIS
  (seria chutar o ID) também, com `_av_repetido`. O resolver devolve cópias: a cópia de 5 min do livro do App não muda.
  **O catálogo que NÃO se leu não é catálogo vazio** (revisão de 31/10/2026): o `_do_app` diz `itens_lido`, e a falha (que
  ficaria 5 min na cópia) não vira `{}`; senão toda avariada que acha o -AV viraria "sem cadastro", e a linha direta do -AV
  contaria sozinha, sem a trava do dobro. A avariada fica `_sem_catalogo`, e a contagem DELA, se ainda se revisa (`nova` ou
  `revisada`, `REVISAVEIS`, com o estado já depois da substituição), ganha o aviso `SEM_CATALOGO` ("o catálogo do App não foi
  lido agora: ...; tente de novo em alguns minutos"), não se aprova e não se revisa; a sem avariada segue. **A que já não se
  revisa** (aprovada, gravando, parada, gravada, recusada, substituída) não leva o aviso (a revisão final de 31/10/2026: ele
  escondia a etapa Gravação, com o Continuar e o Encerrar da gravação parada com o almoxarifado travado, e a Auditoria por até
  5 min); a página dela mostra as etapas e, no lugar das peças contadas (que dependem das avariadas resolvidas), "o catálogo do
  App não foi lido agora" (`revisao.montar`, `sem_catalogo`). Esse aviso não é do App (`aviso_do_app` falso): a página não manda
  avisar quem cuida do App, e a contagem continua valendo como a mais nova do almoxarifado (`_pode_substituir` olha só o
  `aviso_do_app`; senão a velha viraria aprovável por alguns minutos). O livro Itens lido e vazio é catálogo sem o -AV: a
  avariada vai à curadoria, sem aviso.
- **Contrato violado vira aviso, não número pela metade:** "ID da linha" vazio ou o texto "None" (o `sync-xlsx` escreve o vazio
  assim) junta duas linhas numa nas contas (`contas._unicas`) e perde unidades contadas; contagem sem o ID do almoxarifado não tem
  saldo do sistema para ler; a linha de peça (`item` ou `identificar`) COM número e SEM o ID do item (vazio ou "None",
  `_peca_sem_id`, a revisão final de 04/11/2026: as contas a pulavam caladas e as unidades sumiam do lote) e a avariada sem o ID E
  sem o Código da boa não são de peça nenhuma (sumir com elas esconderia unidades contadas). Os quatro dão `aviso` (com
  `aviso_do_app`) e `aprovavel` falso (a tela não mostra comparação). Em branco, a linha sem o ID não perde nada e segue sem aviso.
- **`motivo_nao_aprovavel`** (a tela mostra o porquê): "já gravada" (gravando, gravada e com conflitos), "substituída",
  "recontagem pedida", "cancelada pelo PCM", "contagem sem almoxarifado", "linha sem ID da linha", "linha de peça sem o ID do item", "avariada sem o ID
  nem o Código da peça boa", o
  `SEM_CATALOGO`, "data da contagem ilegível", "contada no futuro: o relógio do celular" e "mais de 90 dias" (`contas.aprovavel`,
  `APROVAVEL_DIAS`).
- **As contas de linhas** contam depois do dedupe da fila offline (mesmo "ID da contagem" e "ID da linha"), e somam as linhas de
  peça: `n_em_branco` (sem número, o achado em branco inclusive), `n_curadoria` (com número e ainda por decidir: o genérico por
  identificar, o achado fora do catálogo e a avariada sem o -AV, descontadas as decisões já gravadas na curadoria) e
  `n_contadas` (o resto, a avariada resolvida inclusive).
- **O que o PCM já fez** (`revisao_da`, `curadoria_da`) vem na forma que as contas pedem: `tiradas` {id_item: motivo},
  `corrigidos` {id_item: número} (vale a última), `recontar` {id_item: motivo} com `recontar_em` {id_item: a hora do pedido}
  (vale o primeiro pedido; pedir de novo é recusado) e as decisões da curadoria `{ID da linha: {decisao, id_item, codigo}}` (vale a
  última). O motivo só existe cifrado no livro; é aqui que se abre, e só quando `motivos=True` (quem não vai mostrar o texto não o
  decifra).
- **As recontagens pedidas e para onde foi cada uma** (04/11/2026, `pedidos_de_recontagem`, pura, e `recontagens(cfg, lidas)`,
  que a lê sobre a `ler` e os eventos): o cartão "Recontagens pedidas" da lista e o aviso fixo de cada contagem (a seção da aba
  Inventário). Um pedido por `recontagem_item_pedida` (a peça; o mesmo par contagem e peça vale o primeiro, como a `revisao_da`)
  e por `recontagem_pedida` (a contagem inteira). **Atendido, nas duas versões do App** (a mesma regra da seção 4 da proposta das
  contagens do App): uma contagem do MESMO almoxarifado, outra que não a do pedido, **que serve** (`_serve`: nem a do contrato do
  App violado, `aviso_do_app`; nem a recusada inteira pelo PCM, `recontagem_pedida`; nem a cancelada, `cancelada`; nem a contada no futuro, além de agora mais
  `contas.RELOGIO_ADIANTADO`), com o "Contada em" DEPOIS do pedido, que contou a peça (`_contou`: linha `item` ou `identificar`
  com o ID do item dela, já resolvida pelos avariados, e o "Contado" não vazio); **na inteira, uma contagem INTEIRA** (sem o
  "Recontagem de": a recontagem só das peças de outro pedido não conta o almoxarifado de novo). Vale a mais antiga que atende. O
  pedido do -AV é atendido pela linha `avariado` da boa que achou o -AV (o técnico o reconta na aba Avariados); a avariada que
  não achou continua `avariado`, com o ID da BOA, e não atende o pedido da boa (conta as avariadas, não a boa); com o catálogo do
  App que não se leu agora, o pedido do -AV espera a próxima leitura. **O "depois do pedido" não tem folga de relógio, de
  propósito:** compara a hora do servidor (o `quando`) com o "Contada em" do celular; uma folga daria por atendido o pedido com
  uma contagem feita ANTES dele (o PCM gravaria o resto achando a peça duvidosa conferida), e sem folga o erro possível é o
  contrário (o celular atrasado deixa a recontagem feita logo depois do pedido "esperando" até a próxima contagem, que o PCM vê
  na lista): entre um "atendida" falso e um "esperando" a mais, fica o "esperando". A exceção é o celular ADIANTADO: o `_serve`
  aceita o "Contada em" até `contas.RELOGIO_ADIANTADO` (1 h) à frente do servidor, e uma contagem feita pouco antes do pedido
  num celular adiantado ainda pode passar por atendida. O resultado: `esperando` (últimos 90 dias,
  `contas.APROVAVEL_DIAS`, o mais velho primeiro) e `atendidas` (últimos 30, `ATENDIDAS_DIAS`, pelo dia da contagem que atendeu,
  a mais nova primeiro), as duas listas do cartão, e `todos`, sem janela (o aviso fixo da contagem segue o pedido mesmo depois
  de ele sair do cartão). Sem o almoxarifado de teste. Nunca o motivo.
- **Provar:** `tests/test_pcm_inventario_leitura.py` (os estados, a substituição, o livro que não existe e o que não lê, a janela de
  90 dias, o contrato violado, a cópia que ninguém estraga; desde 04/11/2026, `test_o_que_o_app_faz_sai_das_colunas_do_livro`, a
  linha de peça sem o ID e os `test_recontagem_*`: esperando, atendida pela peça contada depois, nem pela mais velha, nem pela
  própria, nem por outro almoxarifado, nem com a peça em branco, a inteira por qualquer contagem nova, o -AV pela avariada da boa,
  as janelas de 90 e 30 dias e o almoxarifado de teste; a inteira só pela contagem inteira, a contagem que não serve e o nome
  do almoxarifado pelo livro do saldo); mutações no lote vazio, nas contagens vivas, nas gravadas, na cópia
  das linhas e na falha de leitura, e (04/11/2026) em cada regra do atendido, das janelas, da ordem e da versão do App, todas pegas.

## Inventário do almoxarifado: a aba Inventário (`inventario/revisao.py`, `ponte_os.py` e as rotas em `inventario/__init__.py`; 26/10/2026)

Levi, 26/10/2026: o técnico conta no App e o PCM revisa e aprova no Nexus. A aba é um LINK na fila das abas do Almoxarifado (depois
das quatro), com quantas contagens esperam o PCM; é outra página, `pcm/inventario.html` (a lista) e `pcm/inventario_contagem.html`
(a contagem aberta). **As quatro partes do inventário ficam juntas na fila das abas** (Inventário, Mínimo e máximo, Curadoria e
Auditoria): as páginas delas incluem `pcm/_almox_abas.html` (as quatro voltam à tela principal, em `?aba=`; a de agora é a
`aba_inventario` que a página põe antes de incluir), e a tela principal as põe como links. A régua e a curadoria tinham um menu
próprio, que saiu. As páginas são sub-rotas
da tela `pecas`, que é do setor PCM (outros, pela marca em Base → Acessos): `GET /t/pcm/pecas/inventario`, `GET .../<contagem_id>` e
`POST .../<contagem_id>/revisar` (JSON). O código das telas é o `revisao.py`, sem Flask (as rotas só passam a configuração, a
função que lê o saldo e a pessoa); a leitura das contagens e o estado de cada uma é o `leitura.py` (seção acima).

- **O login do Fracttal só chega em `/os` (revisão das Tasks 5 e 6, provada com o app de verdade).** O cookie `os_sessao`, onde mora o
  JWT, é gravado com `Path=<raiz>/os` (`nexus.auth.os_cookie_path`: "só os pedidos de /os trazem o cookie do OS Creator"): o
  navegador NÃO o manda para `/t/pcm/...`, e o `estoque_da_sessao(app)` numa rota do PCM dava `SemLogin` SEMPRE em produção. Os
  testes não pegaram porque trocavam o `estoque_da_sessao` ou mandavam o cookie à mão. **Regra: toda operação que precisa do
  Fracttal (ler o saldo, gravar a contagem, continuar, gravar a régua, cadastrar a peça na curadoria) roda numa rota de
  `/os/_nexus/inventario/...`** (`ponte_os.py`, um blueprint na RAIZ do app, registrado junto com a torre como o `bp_raiz` do OS
  Creator; a Engenharia faz igual em `/os/_nexus/engenharia/...`). O portão de login do Nexus vale (nada é público), mas o portão
  por setor só olha `/t/...`: a ponte confere sozinha `pode_programar()` (403 para os outros setores; sem isso qualquer pessoa
  logada leria o saldo da empresa) e `_de_outro_site()` (um site de fora não gasta a cota do Fracttal). O que NÃO precisa do
  Fracttal fica em `/t/pcm/...`: a lista, a revisão, o `estado.json` da gravação, as decisões que só gravam no livro. Nos pedidos
  de `/os` o portão do Nexus também confere o cookie: a sessão que nasceu do login do Fracttal e já não tem o JWT é ENCERRADA
  (401 JSON com `sessao_encerrada` e `entrar` para o fetch); a que nasceu da Microsoft não cai, e é ela que chega ao 401 da ponte
  com o link do `/os/login`.
- **O visual (Levi, 27/10/2026: "as páginas queria nesse estilo porém design do nexus"):** a ESTRUTURA do mockup do Spare Parts
  (`.superpowers/sdd/2026-10-26-inventario-almoxarifado/visual-rulings.md`), as cores e a fonte do Nexus (só token, nunca o lilás).
  A contagem aberta é uma barra de QUATRO ETAPAS (um `tablist`; a aberta segue o estado: a que espera o PCM abre na Aprovação para
  quem lê o saldo e na Contagem para os outros, a gravando na Gravação, a gravada na Auditoria; "agora" marca a do estado; trocar não
  recarrega e o endereço guarda a etapa, `#aprovacao`): **1 · Contagem** (os números, a cobertura e as maiores divergências, que vêm
  da ponte, as peças contadas e as regras), **2 · Aprovação** (os seis números, o Código · Peça · Crit. · Sistema · Contado · Δ ·
  Situação com a busca e o filtro do `filtro-local.js`, e o "Revisar lote", que abre os seis grupos com o resumo e o "Gravar N
  alterações"), **3 · Gravação** (os números, uma linha por lote, o que aconteceu pelo controle, o aviso de travado, Continuar e
  Encerrar, e o que acontece em cada peça) e **4 · Auditoria** (os eventos só dela, a tabela da Auditoria geral). O celular da tela 1
  do mockup é o App e não entra. A lista, a Auditoria geral, a régua e a curadoria usam os mesmos componentes (`.inv-*` no
  `pcm.css`: os números do alto, o cartão com cabeçalho, a faixa da tabela, o selo). Abaixo de 640 px as tabelas viram cartões e a
  barra das etapas rola na horizontal. Prova: `test_o_lote_no_desenho_do_mockup` e `test_a_contagem_nas_quatro_etapas`.
- **A página e o lote.** A PÁGINA (`revisao.montar`) mostra o que o técnico contou, o estado, os avisos, o "Recontar a contagem
  inteira" e o painel de revisão, e NÃO lê o Fracttal; a contagem que veio de uma recontagem diz de qual é ("recontagem da
  contagem de dd/mm/aaaa às hh:mm", com o link; a original que a lista não tem, pelo ID), e a lista também. O que depende dele (`revisao.montar_lote`, desenhado pelo parcial
  `pcm/_inventario_lote.html`: a cobertura e as divergências da etapa 1 no bloco `data-ponte-para="contagem"`, e a etapa 2 inteira)
  a página busca por `fetch(nexusRota(...))` em **`GET /os/_nexus/inventario/<id>/lote`** (HTML pronto, `Cache-Control: no-store`),
  dizendo "lendo o saldo do Fracttal…" enquanto espera, e distribui entre as duas etapas (o `filtro-local.js` carrega depois que o
  pedaço chega, para ligar a busca dele). O Sistema é lido NA HORA, não o da varredura da
  madrugada (o saldo muda durante o dia): uma leitura do almoxarifado inteiro pelo adaptador, com o login de quem pede. Respostas da
  ponte: 200 o HTML; **401** sem o login do Fracttal (`{"erro": "Para ler o saldo e gravar, entre pelo Fracttal.", "login": o
  /os/login com a volta para a página}`; a página mostra "entre pelo Fracttal para ver o saldo do sistema e gravar" com o link); 403
  de outro site ou de quem não é do setor PCM; 404 contagem que não existe; **409** contagem que não se aprova ou fora do contrato
  (nada a ler: velha, substituída, gravada e recontagem pedida não gastam a cota da empresa, que é de 200/min para todos); **429** a
  pausa do Fracttal ("o Fracttal pediu uma pausa; tente de novo em 1 minuto"); 502 o Fracttal que falhou ou os livros que não
  leram. Nunca 500, e a página segue de pé com o contado. A leitura do Sistema é só do setor PCM: os outros veem o contado, e a
  tela diz que o saldo do sistema também é do PCM.
- **Provar a ponte:** `test_a_ponte_ve_o_login_do_fracttal_e_a_rota_do_pcm_nao` usa o `estoque_da_sessao` DE VERDADE e o cookie
  `os_sessao` com `Path=/os`, e só troca o `requests.post` do `api` do clone: a rota da ponte vê o login e lê o Sistema, uma rota
  `/t/pcm/...` não (e com o `Path=/` de controle ela veria). Toda tarefa nova que use o Fracttal deve ter um teste assim.
- **Os seis grupos da confirmação** (`contas.SITUACOES`): para cima, para baixo, zerar, sem alteração, não será tocada e curadoria;
  só os três primeiros mexem no estoque, e o botão "Gravar N alterações" conta só eles, sem a peça tirada. Ficam atrás do "Revisar
  lote" (escondidos até ele; a revisão que recarrega a página volta com eles abertos), cada um com o selo do que vai ao Fracttal
  ("grava", "grava · atenção", "não grava"). **O zerar abre aberto e destacado** (é a única ação que apaga estoque), e o "não será
  tocada" também abre aberto (é o que fica como está). A peça tirada do lote vai a "não será tocada" com o motivo, e a peça com a
  recontagem pedida também, com o selo "Em recontagem" e a nota "recontagem pedida em dd/mm" (o dia de Brasília do pedido); a de contado negativo
  também, com "contado inválido" até o PCM corrigir (corrigida, ela entra no lote e a nota diz "o técnico contou um valor inválido;
  o PCM corrigiu para X"); a do -AV em dobro (30/10/2026), com "contado em dobro: o -AV veio direto e pela aba Avariados" (e,
  corrigida, "o -AV veio em dobro (direto e pela aba Avariados); o PCM corrigiu para X"). A avariada sem o -AV no catálogo
  aparece na curadoria do lote como "Avariada sem cadastro: SP-X-AV". A peça nunca ligada ao almoxarifado mostra no Sistema "não ligada (0)" e a nota "será ligada ao gravar";
  a ligada com o saldo vazio, "não informado", sem Δ (um "+5" contra um 0 que o Fracttal não disse seria inventado; a nota diz que
  vale 0 na conta, e contar 0 nela não é zerar). **O botão "Gravar N alterações"** vem no pedaço da ponte, com o N e a assinatura
  do lote que ele mostra, e chama a ponte do Fracttal (a seção da gravação, abaixo).
- **Curadoria aberta avisa e não bloqueia:** "N achados por decidir na curadoria; decidir depois soma ao contado da peça escolhida" (e o
  mesmo, dizendo o genérico, quando ele tem unidades ainda por identificar). O genérico por identificar e o achado não têm Δ: as
  unidades ainda não têm dono.
- **O motivo do PCM só vai a quem pode revisar** (`pode_programar`): a nota da peça tirada, do número corrigido e da recontagem
  pedida leva o texto para o PCM e, para os outros setores, só "tirada do lote", "corrigida pelo PCM" e "recontagem pedida em
  dd/mm" (o motivo é texto livre e pode citar gente; nem o decifra para eles, `revisao_da(motivos=False)`).
- **A recontagem só das marcadas** (Levi, 30/10/2026, item 4 das melhorias; o resto da contagem segue): na Aprovação, uma caixa
  por peça marcável (`marcavel`: o que o servidor aceita, a peça com o ID do item, ainda no lote e fora da curadoria; a em branco
  e a que bate também, porque recontar o duvidoso inclui o que ninguém contou; o achado e o genérico por identificar seguem na
  curadoria), a de "marcar todas" (marca as marcáveis À VISTA, sob a busca e o filtro, como a aba Pessoas e setores; no celular o
  cabeçalho some e ela fica numa linha acima dos cartões) e o "Pedir recontagem das marcadas (N)" (o N conta todas as marcadas,
  à vista ou não: é o que vai ao servidor), que abre o mesmo painel de motivo. As caixas chegam no pedaço da ponte; quem as ouve
  é o script da página. O estado do "marcar todas" se refaz no evento `filtro-local` que o `filtro-local.js` manda no
  `document` depois de CADA filtragem (a busca, o filtro e o "Limpar"; um tempo depois da digitação deixava o "Limpar" de
  fora).
- **Os textos pela versão do App** (04/11/2026; Levi: "NÃO PODEMOS DEIXAR PONTAS SOLTAS"): a ajuda da Aprovação
  (`#inv-recontar-ajuda`, no pedaço da ponte), a caixa do "Pedir recontagem das marcadas" e a da contagem inteira (a ajuda do botão
  e a caixa, o `TEXTOS` da página) dizem o que o App faz, pelo `app_com_recontagem` da leitura (o livro com o "Recontagem de").
  **O App de hoje** (sem a coluna): as marcadas saem deste lote, "O App ainda não avisa o técnico: combine a recontagem com ele e
  grave o resto antes de ele mandar a contagem nova" (a contagem nova, inteira, substitui a que ainda não foi gravada); a inteira,
  "combine com ele uma contagem nova deste almoxarifado". **O App novo** (com a coluna): as marcadas "voltam ao técnico no App", e
  a inteira "o técnico recebe no App o pedido de contar este almoxarifado de novo". **A abertura da lista** também: com o App novo,
  "a recontagem só de algumas peças não substitui ninguém, e a contagem em que ela foi pedida segue com as outras"; com o de hoje,
  "Com o App de hoje, a recontagem chega como uma contagem nova inteira e substitui a que ainda não foi gravada: grave o resto
  antes." (a frase de antes era falsa com o App de hoje). Os textos exatos estão nos templates; a prova,
  `test_os_textos_da_recontagem_dizem_o_que_o_app_faz` e `test_a_abertura_da_lista_diz_como_a_recontagem_chega` (os dois estados).
- **Os avisos fixos seguem o pedido** (`revisao._aviso_da_recontagem` e `_aviso_da_inteira`, sobre os pedidos da contagem em
  `leitura.pedidos_de_recontagem(...)["todos"]`, sem a janela do cartão), da PÁGINA e não do pedaço da ponte (ficam mesmo sem o
  saldo), **só para quem pode agir** (`pode_programar`). Sem o motivo.
  - **O das peças**, na Aprovação acima da tabela e **só na contagem que mostra a tabela do lote** (a que se aprova: ele fala do
    "não será tocada"). Com algum pedido esperando: "Recontagem pedida para N peças (os códigos) em dd/mm. Elas estão em "não
    será tocada" e na lista "Recontagens pedidas" do Inventário." (com vários dias, o mais recente; 1 peça diz "1 peça" e "Ela
    está"), mais "O App ainda não avisa o técnico: combine com ele." ou "O técnico vê o pedido no App.". **Todos atendidos**:
    "Recontagem pedida para N peças (os códigos) em dd/mm: atendida em dd/mm (contagem de dd/mm)." com o link da contagem que
    atendeu por último, em neutro, sem o "combine" e sem a frase da lista (o atendido sai do cartão em 30 dias). Caso que criou
    (a 1ª rodada de correções da revisão, 04/11/2026): com o App de hoje a recontagem chega numa contagem inteira que substitui
    a C-1, e a página dela seguia dizendo "combine com ele"; agora a C-1 substituída não tem tabela nem aviso, e com o App novo
    (a C-1 segue viva ao lado da recontagem) o aviso diz por qual contagem foi atendida.
  - **O da contagem inteira**, no alto da página da contagem recusada (ela não tem tabela do lote e abre na etapa Contagem):
    "Recontagem da contagem inteira pedida em dd/mm." mais "O App ainda não avisa o técnico: combine com ele uma contagem nova
    deste almoxarifado." ou "O técnico vê o pedido no App."; atendido por uma contagem inteira nova, "…: atendida em dd/mm
    (contagem de dd/mm)." com o link.
- **O cartão "Recontagens pedidas"** (na lista, depois de "Contagens recebidas"; `revisao._recontagens_da_lista` sobre a
  `leitura.recontagens`, a seção da leitura tem a regra do atendido): no visual das outras (`.inv-card`, a tabela que vira cartão
  a 375 px), "Recontagens pedidas (N esperando)" e a nota pela versão do App ("O App ainda não avisa o técnico: o pedido fica aqui
  até uma contagem nova do almoxarifado contar a peça." ou "O técnico vê o pedido no App; fica aqui até a recontagem chegar.").
  Colunas: Almoxarifado (com a usina; o almoxarifado sem contagem na lista sai pelo nome do livro do saldo, `almoxarifados` da
  leitura, e só sem ele "Almoxarifado <ID>"), Peça (código e nome; na inteira, "a contagem inteira"), Pedida em (dd/mm às hh:mm,
  Brasília), Contagem (o link, quando a lista a tem; fora dela a página não abriria) e Situação ("esperando o técnico" ou
  "atendida em dd/mm" com o link da contagem que atendeu). As atendidas dos últimos 30 dias num `<details>` fechado ("Atendidas
  nos últimos 30 dias (N)"); só com atendidas, "Nenhuma recontagem esperando o técnico"; sem pedido nenhum, o cartão não aparece.
  O motivo não aparece aqui (a auditoria o mostra a quem pode).
- **A hora na tela é a da janela de aprovação:** `revisao._hora` usa o `estoque.instante` (um texto sem fuso é UTC, como o App
  grava) e escreve "contada em 26/10/2026 às 09:00 (Brasília)". Antes lia pelo `visao._dt` (sem fuso = Brasília) e mostrava 12:00
  onde a janela contava 09:00.
- **Revisar** (`POST .../revisar`, `{"acao": "tirar" | "corrigir" | "recontagem_itens" | "recontagem", "id_item", "itens",
  "valor", "motivo", "sistema"?, "confirmo"?}` → `{"ok", "n", "mensagem", "estado"}`): só quem `telas.pode_programar()`
  (administrador e setor PCM) e de uma página deste mesmo endereço, senão 403. O motivo é OBRIGATÓRIO em todas (o desenho: "cada
  um com o motivo, na auditoria") e vai só cifrado (`dados={"motivo": ...}`; a API do banco é aberta). **`recontagem_itens`**
  (`itens`: a lista dos `id_item` marcados) confere TODAS antes de gravar qualquer uma (tudo ou nada) e grava um evento
  `recontagem_item_pedida` por peça, de uma vez: lista vazia ou que não é lista, maior que as linhas da contagem, ID que não é
  dígito (o achado fora do catálogo não tem) e peça que não é da contagem, 400; peça com a recontagem já pedida nesta contagem (ela já saiu deste lote; quem a
  traz é a contagem nova), peça tirada e genérico por identificar, 409. Tirar ou corrigir a peça em recontagem, 409. A
  `recontagem` (a da contagem inteira, o botão "Recontar a contagem inteira") continua matando a contagem. `corrigir` aceita número de zero para cima, com vírgula ou ponto (o 0 vale: a peça acabou; negativo, vazio, texto e
  notação científica, 400). **O exagero pede confirmação:** número acima de 10 vezes o maior entre o contado e o saldo do sistema (e
  de 1000) é quase sempre um zero a mais e iria ao estoque da empresa: 400 com `confirmar: true`, e o `"confirmo": true` do corpo
  aceita (o saldo do sistema é o que a página mostrou e vai no corpo como `sistema`, porque revisar não lê o Fracttal: é uma trava
  contra o erro de digitação, não uma defesa). Contagem que não se aprova, 409 com o `motivo_nao_aprovavel`; a que já tem o controle da gravação
  (`gravacao.existe`, mesmo com os eventos ainda em "nova": o registro da aprovação que falhou no meio deixa o lote congelado),
  409 "a contagem já foi para a gravação"; peça que não é da
  contagem, 400; peça já tirada, 409; corrigir peça com unidades por identificar, 409 (decide a curadoria antes). **Nada disso fala
  com o Fracttal:** grava o evento no livro do inventário (`peca_tirada`, `numero_corrigido` com `de_qtd` = o do campo, `para_qtd` = o
  corrigido e `contado_qtd` = o do campo, `recontagem_item_pedida` com o `id_item`, o `codigo` e o `contado_qtd` de cada peça, ou
  `recontagem_pedida`), com a usina pela de-para do Fracttal (`usina_id` +
  `usina_ligada_por`) e a pessoa como `pessoa_hmac` (o código do e-mail) e `pessoa_id` (quando a ficha do cadastro a acha). **Quem
  entrou pela senha de administrador não revisa** (409 "entre com o seu login do Fracttal"): não é uma pessoa, e a revisão ficaria
  sem dono na auditoria; e com a `NEXUS_PESSOA_HMAC` faltando no servidor o 409 diz que o servidor não está configurado e manda
  avisar a T.I. (a pessoa já entrou: mandá-la entrar de novo não resolve).
- **Por que a lista não guarda o estado:** a cópia de 5 min é do livro do App; o estado sai dos eventos a cada abertura, e a revisão
  renova a cópia dos eventos. Pedir a recontagem e ver "nova" por mais 5 min faria o PCM pedir de novo.
- **Provar:** `tests/test_pcm_inventario_telas.py` (a lista; a página sem o Fracttal e o lote pela ponte, com os seis grupos e os
  números certos; o login que falta, o 429 e a queda; a ponte com o cookie de verdade; cada ação com o evento e o motivo só cifrado,
  as recusas, o exagero, o 403 dos outros setores e de outro site, a aba, as cores só por token e os endereços pela `{{ raiz }}`);
  mutações em cada regra acima, todas pegas. Provada no navegador em 26/10/2026 numa cópia de prova com o `EstoqueFalso` (a seção do
  fluxo, "Como provar"), a 1366 e 375 px, escuro e claro: o lote pela ponte, o painel de revisão, a correção que muda a situação. O
  visual de 27/10/2026, na mesma cópia com uma contagem em cada estado (nova; gravando com o lote 2 parado; gravada com um conflito):
  as quatro etapas, a lista, a Auditoria geral, a régua e a curadoria, a 1366 e 375 px, escuro e claro, a troca de etapa, a busca e
  o filtro, o "Revisar lote", o "Gravar" e o "Continuar" de ponta a ponta. A recontagem das marcadas (30/10/2026), na mesma cópia
  com uma contagem de recontagem a mais: marcar, o "marcar todas" sob a busca, o painel, o "Gravar" de 5 para 3, a nota e o selo,
  a página e a lista com o "recontagem da contagem de", a 1366 e 375 px, escuro e claro. Testes: os `test_recontagem_parcial_*`,
  `test_a_aprovacao_tem_as_caixas`, `test_o_marcar_todas_acompanha_cada_filtragem`, `test_a_lista_diz_recontagem_de` e o
  `test_gravar_sem_as_pecas_em_recontagem`; os avariados na Aprovação, `test_avariados_na_aprovacao`. Os textos pela versão do
  App, o aviso fixo e o cartão (04/11/2026): `test_os_textos_da_recontagem_dizem_o_que_o_app_faz`,
  `test_o_aviso_fixo_da_recontagem_na_aprovacao`, `test_o_cartao_recontagens_pedidas_na_lista` (os três nos dois estados do
  livro) e `test_o_cartao_recontagens_sem_almoxarifado_de_teste_e_sem_esperando`; os avisos que seguem o pedido e a abertura da
  lista (a 1ª rodada de correções): `test_o_aviso_fixo_diz_quando_a_recontagem_chegou`,
  `test_o_aviso_atendido_fora_do_cartao_nao_fala_da_lista`, `test_com_o_app_de_hoje_a_contagem_nova_atende_e_o_combine_sai`,
  `test_o_aviso_fixo_da_contagem_inteira`, `test_o_aviso_das_pecas_so_para_quem_revisa_e_com_a_tabela`,
  `test_a_abertura_da_lista_diz_como_a_recontagem_chega` e `test_o_cartao_usa_o_nome_do_almoxarifado_sem_contagem_na_lista`; no
  navegador, a cópia de prova com o livro nos dois estados (o script da prova aceita `--app-de-hoje`, o livro sem as cinco
  colunas), a 1366 e 375 px.

## Inventário do almoxarifado: o livro (`nexus/dados/fato_inventario.py`; 26/10/2026)

Onde o PCM deixa o rastro do inventário: `nexus_almoxarifado_inventario` com `fato_evento_inventario` (a auditoria),
`fato_regua_minimo` (a régua) e `fato_curadoria_inventario`. As regras de governança, as colunas e o porquê estão em
`nexus/dados/CLAUDE.md` (linha "Inventário do almoxarifado"); aqui, o que a tela e a gravação em segundo plano precisam saber
para usar:

- **Tudo grava por `fato_inventario.acrescentar(cfg, aba, linhas)`** (uma lista de dicts pelas colunas do `CAB_*`); a leitura
  é `ler(cfg)` (as três abas, cópia de 2 min) e o motivo se abre com `decifrar(cfg, aba, linha)`. Nunca escreva no livro por
  outro caminho: a gravação relê e troca o livro inteiro, e só o `acrescentar` faz isso com a trava.
- **O motivo é `dados={"motivo": ...}`** (no evento e na curadoria; a régua não tem texto): o módulo o cifra, e o
  `dados_cifrados` não se passa pronto. Na recontagem (`recontagem_pedida` e `recontagem_item_pedida`), o módulo põe também
  a cópia para o técnico, `motivo_tecnico` (`motivo_para_o_tecnico`; a prova do contrato com o App é `motivo_do_tecnico`).
  Ela é cifrada com a `NEXUS_PESSOA_HMAC`, não com a chave do cadastro, e fica vazia sem ela. A recontagem antiga ganha a
  cópia na gravação seguinte, pelo `dados_cifrados`, e a cifra que já está não é refeita. O que não é cifra na coluna (o
  texto posto por fora) é trocado pela cifra quando dá (a recontagem com o motivo que se abre, e a chave do técnico); quando
  não dá, ou fora da recontagem, sai da coluna (não é publicado de novo), e a qualidade conta (`motivo_tecnico_em_claro_tirado`). Essa coluna também não se passa pronta, e nunca vai em claro: nem na tela, nem no log,
  nem em controle. A qualidade conta as recontagens abrindo a cópia: `com` (o App abre), `nao_abre` (a cifra de outra chave),
  `sem` (vazia) e a marca `motivo_tecnico_sem_chave`. `motivo=`, nome, e-mail, `dados` que não é dicionário ou
  `dados_cifrados` como coluna é `ValueError` (erro de quem chama); o `dados` de outro formato já no livro lê como `{}` e não
  trava a gravação (a revisão do motivo, I2). A pessoa vai como `pessoa_hmac` (sempre, os 24 hexadecimais do `codigo_da_pessoa`) e `pessoa_id` (quando o
  cadastro a acha). Só entra o que cabe na coluna: `situacao` é uma das seis da peça (`dominios.SITUACAO_INVENTARIO`, igual a
  `contas.SITUACOES`), `id_item`, `id_almoxarifado` e `movimento_fracttal` (o folio) são dígitos, `contagem_id`, `chave_linha`
  e `evento_id` não levam espaço.
- **A usina vai com a linhagem:** `usina_id` e `usina_ligada_por` (hoje só "de-para do Fracttal", o `LIGADA_DE_PARA` do
  `fato_almoxarifado`) juntos, ou os dois vazios (almoxarifado que não liga a usina nenhuma: a Nobres, por exemplo). A
  curadoria também leva `id_almoxarifado`, `usina_id` e `data_id`.
- **`fato_inventario.Recusada` é a exceção desta camada** (as Tasks 6 a 9 a importam de lá): nada foi gravado, e o texto é para
  a tela mostrar (o banco não deixou reler, o evento já está, falta `GRIDCO_SQL_TOKEN` ou `NEXUS_CHAVE_CADASTRO`). `ler`
  também a levanta quando não consegue ler: nunca devolve vazio no lugar do que não leu, senão a contagem já gravada
  apareceria como `nova`.
- **O módulo põe o que falta:** o `evento_id`, a hora (`quando` / `decidida_em`, UTC com Z; outro fuso é convertido e sem fuso
  é recusado) e o `data_id` (o dia de Brasília dessa hora; um `data_id` trazido que não bata é `ValueError`). O que o chamador
  traz pronto (a retomada de uma gravação) vale. O `evento_id` repetido é `Recusada` (é a chave do fato). A leitura que volta
  com menos linhas do que a listagem do banco diz (página curta) não grava e não é devolvida: `Recusada`.
- **Na cópia de prova e nos testes:** `NEXUS_ALMOX_INVENTARIO_ARQUIVO` (um JSON); teste sem ele lê vazio e não grava. Prova:
  `tests/test_pcm_inventario_livro.py` (inclusive o banco falso com `como_texto=True`, a leitura que falha, a listagem
  incompleta e as mutações nas regras) e `tests/test_pcm_inventario_motivo_tecnico.py` (o vetor fixo do App, a decifração
  independente, o retroativo e o banco sem a chave).

## Inventário do almoxarifado: a régua de mínimo e máximo (`inventario/regua.py`; 26/10/2026)

**A régua automática (21/12/2026).** O PCM pediu para tirar a tela ("pode ser removido, [o Nexus] já aplica a régua
diretamente"; Levi: "pode tirar o max e min"). Sem a tela ninguém registra o acordado peça a peça, então, no fim da gravação
de cada contagem (`gravacao.regua_acordada`, `gravar_acordados(automatica=True)`), a peça do almoxarifado que **não tem
acordado e não tem régua no Fracttal** (mínimo e máximo vazios ou zero) ganha a régua de 14/10 pelo saldo que o Fracttal
acabou de dizer: mínimo 20% (para cima), máximo 2x; a avariada, mínimo 0 e máximo 3x (`_automaticos`).
- **Só preenche o que está vazio.** A peça que já tem mínimo ou máximo no Fracttal (posto à mão ou acordado antes) nunca é
  mexida: recalcular a cada contagem faria o mínimo cair junto com o saldo, o contrário de um ponto de reposição. O acordado
  já registrado segue valendo e indo. Saldo zero ou não informado não tem régua a propor.
- **No livro** entra como acordado (o retrato de sempre, no nome de quem aprovou a contagem), ANTES de ir ao Fracttal; o
  evento `regua_gravada` dela leva o motivo `AUTOMATICA` (a Auditoria diz que foi a régua, e não uma pessoa). O livro que
  recusa o registro não manda nada (a próxima contagem tenta de novo).
- **Custo:** uma leitura do almoxarifado a mais no fim de toda gravação (antes, só quando havia acordado registrado).
- **A thread da gravação leva o contexto do Nexus** (`gravacao._no_contexto`, 22/12/2026): a automática lê o catálogo do App
  para saber da avariada, e ele precisa do `current_app`. Sem o contexto ela nunca ia, e só o log dizia. O catálogo que falha
  adia a automática para a próxima contagem; o acordado que uma pessoa registrou vai do mesmo jeito.
- **Provada no Fracttal de verdade em 22/12/2026** (o almoxarifado de teste, o login do Levi, lendo de volta): contado 5 com 1
  e 4 postos à mão, fica 1 e 4; contado 7 sem régua, ganha 2 e 14; contado 3 depois disso, fica 2 e 14. Tudo desfeito.
- A tela `/t/pcm/pecas/inventario/regua` e os botões dela seguem no endereço, sem link na navegação; o que se descreve abaixo
  vale para quem a abrir pelo endereço e para o acordado registrado antes de 21/12.
- Provar: `tests/test_pcm_inventario_gravacao.py`, os testes com `regua_automatica`, `contexto_do_nexus` e `catalogo`.

Levi, 26/10/2026: a régua é "sugestão ajustável": o Nexus propõe pela régua de 14/10 e o PCM muda peça a peça. Tela
`/t/pcm/pecas/inventario/regua?almox=<id>` (a tela dona é o `pecas`, do setor PCM; quem a vê por outro setor só lê). Por peça de
cada almoxarifado, TRÊS números de mínimo e máximo, e só um vai ao Fracttal:

- **Sugestão** (`sugestao`, pura): mínimo = 20% do saldo, máximo = 2x; a avariada (`-AV` no fim do código, ou a marca
  "Avariado" do catálogo do App) fica sem mínimo e com 3x. Unidade inteira arredonda PARA CIMA (saldo 3 dá mínimo 1, e não 0); METRO
  e MASSA (o `units_description` do Fracttal) têm duas casas. Saldo 0 (ou negativo) dá (0, 0); **saldo não informado dá
  (None, None)**: em branco nunca é zero. O `15 x 0,2` do ponto flutuante dá 3,0000000000000004: a conta divide e arredonda
  antes do teto.
- **Recomendado** (a Grid): decisão do PCM, só no livro (`fato_regua_minimo`), é o histórico com que se defende o mínimo.
- **Acordado** (o cliente): decisão do PCM e o ÚNICO que vai ao Fracttal (`definir_regua`, fora da sessão de ajuste: sem
  movimento, sem mexer no saldo), pelo botão da peça, pelo de todas e no fim da gravação da contagem (abaixo). Leva os DOIS números; o recomendado pode ficar sem mínimo. Mínimo acima do máximo é
  recusado (400) antes de qualquer pedido. **O acordado com casa decimal só em METRO e MASSA** (400): a unidade da varredura vale ao
  registrar, e a que o Fracttal diz (`Estoque.ler()["unidade"]`) vale antes do `definir_regua`; a unidade que ninguém disse é
  inteira.

- **Cada linha do livro é o RETRATO da decisão**, porque vale a última de cada almoxarifado e peça: decidir só o recomendado
  leva junto o acordado de antes (senão a última linha apagaria o que o cliente acordou), e a sugestão do momento fica ao lado
  (o histórico do mínimo). `gravado_fracttal` só continua 1 se o acordado não mudou. A decisão lê o livro de novo (`ler(forcar)`)
  sob uma trava POR PEÇA (almoxarifado + peça, `travas.Travas`): duas pessoas na mesma peça esperam uma pela outra, e a gravação lenta
  no Fracttal de uma peça não segura as outras (a 1ª versão tinha uma trava do módulo inteiro, segurada durante o pedido ao Fracttal).
- **De onde vem o saldo:** o da última contagem GRAVADA (o `para_qtd` do evento `peca_gravada` mais novo); sem ela, o da
  varredura do App (`almoxarifado.montar`). A peça vem do saldo do almoxarifado ou da contagem GRAVADA dele, nunca do ID que a
  página mandou (outro almoxarifado ou ID chutado é 400). **A peça da contagem gravada** (a revisão de 11/11/2026): a que a gravação
  ligou ao almoxarifado só chega à varredura no ciclo seguinte, e o `decidir` a recusava; a régua a lista já
  (`_pecas_da_contagem`: o saldo, o código e a usina do `peca_gravada`, o nome e a unidade do catálogo do App), o PCM registra o
  acordado logo depois da auditoria, e o lote seguinte o manda. **Só a gravada DEPOIS do início do ciclo que a tela mostra** (a
  re-revisão de 11/11/2026): a gravada antes dele já devia estar na varredura, e a que não está foi desligada ou desativada no
  Fracttal (voltava à régua com o saldo velho, e o `decidir` a aceitava); sem o início do ciclo, nenhuma. A peça que a curadoria
  cadastrou e o catálogo ainda não traz leva a unidade da decisão `cadastrar` (cifrada, no `dados`; sem ela, o acordado decimal em
  METRO da peça nova era recusado). O almoxarifado de teste não tem linha na varredura (fica fora das telas): a prova dele passa a
  `varredura=` (e o `ciclo_inicio=`) à mão.
- **Gravar roda na PONTE `/os/_nexus/inventario/regua/gravar` (`ponte_os.py`), não em `/t/pcm`:** o login do Fracttal é o cookie
  `os_sessao`, gravado com `Path=<raiz>/os`, e o navegador não o manda para `/t/pcm/...`; `estoque_da_sessao` numa rota de `/t/pcm`
  seria sempre `SemLogin` em produção (os testes que trocam a função não pegam isso: o teste `test_o_login_do_fracttal_so_chega_na_ponte`
  usa a função de verdade, o cookie com `Path=/os`, e mostra a ponte vendo o login e uma rota de `/t/pcm` não). A página fica em
  `/t/pcm`, e o botão "Gravar no Fracttal" (formulário `data-ponte`) vai por `fetch` (`static/pcm-ponte-inventario.js`); a ponte
  responde JSON (`{ok, mensagem, volta}` ou `{erro, login?}`) e deixa o aviso na sessão, que a página mostra ao recarregar. Registrar
  (`/t/pcm/.../regua/decidir`) só grava no livro e fica em `/t/pcm`. **O formulário de gravar leva o acordado que a tela
  mostrava** (`aco_min`, `aco_max`, só para conferir; o que vai ao Fracttal é o do livro): se o registrado agora é outro (outra pessoa
  do PCM mexeu com a tela aberta), 409 "a régua mudou desde que você abriu a tela; recarregue", nenhum pedido. Sem esses campos, 400.
- **`gravar_acordado`** (no login de quem apertou, `estoque_da_sessao`): lê o almoxarifado (a leitura guarda a ligação),
  `definir_regua`, relê, e SÓ ENTÃO anota o evento `regua_gravada` (o mínimo de -> para; o máximo fica no retrato) e o retrato
  `gravado_fracttal`. A releitura que não bate é um evento `erro` e `NaoConfere` (502): o livro nunca diz que o Fracttal tem o
  que não tem. Uma linha do livro com só um dos números acordados (a API aceita linha à mão) é `Conflito` ("incompleto"), nunca
  um `TypeError` na conferência. O evento sai antes do retrato: se o retrato falhar, a peça segue "não gravada" e o PCM grava de novo (idempotente).
  Sem acordado, ou peça não ligada ao almoxarifado: `Conflito` (409), nenhum pedido. **A vez do almoxarifado, como no botão de
  todos** (a re-revisão de 11/11/2026 fechou a brecha antiga deste botão): `_vez_livre` dá 409 com a gravação de contagem andando
  ou parada no meio e com o almoxarifado fora do modo 0, antes da leitura; a peça se anuncia antes (`_indo`, uma conta por
  almoxarifado sob a `gravacao._TRAVA`, e não uma trava: duas peças ainda vão juntas), e a gravação de contagem recusa enquanto
  ela vai (`lote_andando`). Quem entrou pela senha de administrador
  registra, mas não grava: 409 (não é uma pessoa; o `os_sessao` que estiver no navegador seria o login de outra), e a tela diz por
  quê; a conta do Fracttal do cookie que não é a pessoa da sessão: 409 com o link para entrar de novo; sem o cookie (quem entrou pela
  Microsoft): 401 com o link do `/os/login` e a volta à página. Quem entrou pelo Fracttal e chega à ponte sem o cookie dele tem a
  sessão do Nexus encerrada pelo portão ("caiu").
  Limite do Fracttal: 429. Rede que cai: 502 com "grave de novo, é o mesmo número" (só na régua: `erros.resposta(ex, ao="regua")`).
- **Peças de apoio:** `quem.py` (a pessoa nas colunas do livro: `pessoa_hmac` pelo e-mail da sessão, e `pessoa_id` quando o
  cadastro a acha; sem e-mail, vazio), `erros.py` (`Conflito`, `NaoConfere` e a tabela erro -> status HTTP, a mesma da curadoria; o erro
  de REDE, com um texto para cada operação, não se confunde com o de ARQUIVO local, 500, que não fala do Fracttal), `travas.py` (uma trava
  por chave) e `ponte_os.py` (o blueprint `/os/_nexus/inventario`, registrado na raiz do app como o `bp_raiz` do OS Creator, com
  `registrar` idempotente; cada tarefa põe as rotas dela num bloco próprio; `tests/test_pcm_inventario_ponte.py` prova o registro duas
  vezes e as duas rotas debaixo do `NEXUS_PREFIXO=/nexus`). `Estoque.ler` passou a devolver também a `unidade`.
- **Todos os acordados de uma vez (`gravar_acordados`, 11/11/2026, item 2 da 2ª rodada; o PCM: "Mínimo e máximo: não está
  atualizando após a auditoria automaticamente no Fracttal"):** decisão do Levi (11/11/2026): vai o ACORDADO registrado, a regra
  de sempre; a peça sem acordado não muda, e o recomendado e a sugestão nunca vão. Duas portas, a mesma conta: o **fim da
  gravação de cada contagem** (`gravacao._Trabalho.regua_acordada`, na MESMA sessão do Fracttal de quem gravou, com o
  almoxarifado já fora do ajuste; a seção da gravação) e o botão **"Gravar no Fracttal todos os acordados deste almoxarifado"**
  (`POST /os/_nexus/inventario/regua/gravar_todos`, na ponte, com as recusas de sempre: outro setor 403, sem o cookie do Fracttal
  401, a senha de administrador e a conta de outra pessoa 409; e 409 com uma gravação de contagem andando no almoxarifado, que
  manda os acordados no fim). Uma leitura do almoxarifado; manda cada peça cujo acordado difere do que o Fracttal tem (a que a
  gravação acabou de ligar, com 0 e 0, inclusive); relê por lote de 50 (`LOTE_REGUA`) e só então anota o `regua_gravada` (o
  mínimo de -> para; com o `contagem_id` quando veio da gravação, e a Auditoria da contagem o mostra) e o retrato
  `gravado_fracttal`, escrevendo o livro uma vez por lote. A peça já igual no Fracttal não gasta pedido; se o livro ainda não a
  dizia gravada (o lote que o reinício cortou, o livro que recusou o registro, quem gravou à mão), ela ganha um `regua_gravada`
  de igual para igual e o retrato (a Auditoria não perde quem nem quando), com "já estava igual" no `dados` (o evento leva só o
  mínimo, e sem a marca ele se confundia com a gravação que mudou só o máximo). **O acordado é relido sob a trava da peça logo
  antes de cada envio** (o que outra pessoa registrou com o lote andando vai no lugar do de antes, e o `erro` da recusa leva o
  relido, que foi o que se mandou). **A falha de uma peça não para as outras:** vira um evento `erro` (o porquê cifrado, só texto
  do Nexus, como na gravação); o `Recusado` não gravou; a resposta perdida talvez gravou, e a releitura decide. O 429 espera 62 s
  FORA da trava da peça (registrar o acordado dela não espera) e tenta UMA vez; de novo, o lote para e o resto não vai (o texto
  diz quantas e manda gravar de novo; `feitas` não conta a que não foi); o login que expira também para, e a releitura que não
  veio deixa as mandadas sem anotação de gravada. O acordado que outra pessoa registra depois do envio não vira "gravado": o
  retrato é escrito sob a trava de cada peça, conferindo o registrado de agora. Um lote por almoxarifado de cada vez
  (`Conflito`). Sem acordado nenhum, nem a leitura vai ao Fracttal.
- **O botão de todos roda em segundo plano** (`iniciar_lote`, a revisão de 11/11/2026: no pedido, 100 peças levavam uns 2 min,
  574 uns 10, e o restart do deploy no meio deixava peças mandadas sem o evento): uma thread, com o controle
  `<NEXUS_DADOS>/almox_inventario/regua-lote-<almox>.json` ("gravando", salvo a cada peça; quem mandou só como código, nunca o
  login), que **o deploy espera como espera a gravação** (`gravacao.com_lote_aberto` devolve `regua-<almox>`) e a tela acompanha
  (`GET /t/pcm/pecas/inventario/regua/lote.json`, a cada 3 s pelo `pcm-regua.js`, que recarrega no fim; o botão some enquanto
  ele anda). **O controle do começo que o disco não deixa gravar não começa o lote** (503 com o porquê, nada vai ao Fracttal; a
  re-revisão de 11/11/2026: a ponte devolvia None, e a página levava um 500 com o lote andando sem o deploy saber); o do andamento
  que falha só tira o andamento da tela. O `almox` do `lote.json` só vira caminho com números. **A sessão que vence para as
  perguntas** (o 401 do portão, ou o pedido levado à tela de entrar): a caixa diz que a sessão do Fracttal venceu e manda
  recarregar e entrar de novo; o lote segue no Nexus. O resultado vem do controle, na cor dele (`_tom_do_lote`: o lote com falha,
  sem ligação, incompleto ou parado no meio sai na caixa de alerta, nunca na verde), por `RESULTADO_H` (12 h); o "gravando" sem a
  thread viva é o Nexus que reiniciou no meio: "parada", e o lote seguinte anota de igual para igual a peça que o Fracttal já tem.
  **A régua e a gravação de contagem se excluem dos dois lados:** o botão de todos toma a vez do lote (`_LOTE`), e o de uma peça
  se anuncia (`_indo`), e então conferem a da gravação sob a `gravacao._TRAVA` (`_vez_livre` com o `gravacao.vez_presa`: a
  gravação andando, ou a vez presa por uma contagem que parou no meio, talvez com o almoxarifado travado em ajuste: 409) e o
  modo do almoxarifado no Fracttal (fora do 0, 409: a régua com o ajuste aberto nunca foi provada); o aprovar e o continuar
  recusam (409) enquanto o lote anda ou uma peça vai (`gravacao._sem_lote_da_regua`, sob a mesma trava). Sem a pasta de dados
  nenhuma gravação começa, e a vez só é presa pela viva no processo.
- **"No Fracttal agora" (11/11/2026):** toda releitura de régua (o botão da peça e o lote) guarda o mínimo e o máximo de cada peça
  do almoxarifado e a hora (`guardar_lida`, `<NEXUS_DADOS>/almox_inventario/regua-lida-<almox>.json`: a foto do Fracttal para a
  tela, como o controle da gravação; o rastro de negócio é o evento no banco), e a coluna No Fracttal mostra "mín X, máx Y", com
  "no Fracttal agora" e "lido às HH:MM" (de outro dia, "lido em dd/mm às HH:MM") em duas linhas curtas (a célula não quebra: numa
  linha só a coluna espremia a da peça a 1366 px, conferido na cópia de prova), enquanto a releitura for mais nova que a varredura
  que a tela mostra (`quadro(lida_depois_de=)`, o fim do ciclo do App); depois, volta o mínimo da varredura (o App não traz o
  máximo). Sem pasta de dados, com o arquivo ilegível ou com o disco que não deixa ler (o `OSError`, que dava 500), vale a
  varredura. O rótulo longo do botão de todos quebra dentro dele
  no celular (`.rg-todos .gc-btn`; o `nowrap` da casa o cortava no cartão a 375 px).
- **Provar:** `tests/test_pcm_inventario_regua.py` (a conta, o quadro, o retrato, só o acordado ao Fracttal, a releitura, o 403
  de quem não é PCM, o 400, o 409, o 401, o 429, a resposta perdida) com mutações nas regras (manda o recomendado, não confere a
  releitura, teto vira piso, avariada com mínimo, gravado sobrevive ao acordado novo, perde o acordado de antes, aceita mínimo
  acima do máximo, ignora a contagem gravada, vale a primeira decisão, peça de qualquer almoxarifado, os dois gates), todas pegas. A
  revisão de 27/10 acrescentou: o acordado que mudou desde que a tela abriu, o decimal em unidade inteira (no registro e na gravação), o
  acordado incompleto, a trava por peça (duas pessoas na mesma peça; a gravação lenta de uma não segura a outra) e o erro de rede.
  O lote de 11/11/2026: `test_gravar_acordados_manda_so_o_acordado_diferente` e seguintes (a peça sem acordado, a falha de uma, a
  resposta perdida, a releitura que não bate, o 429, o login, a releitura no quadro, o acordado mudado no meio, a ponte e as
  recusas dela) e, na gravação, `test_depois_da_gravacao_o_acordado_vai_ao_fracttal` e seguintes.

## Inventário do almoxarifado: a curadoria (`inventario/curadoria.py`; 26/10/2026)

Levi, 26/10/2026: a peça que o técnico acha fora do catálogo vira pendência; o campo descreve, fotografa e conta, e quem decide é o
PCM. Tela `/t/pcm/pecas/inventario/curadoria` (decide só quem `pode_programar`: administrador e setor PCM; **os outros veem só a
lista, com "achado fora do catálogo", a quantidade e a usina: o que o técnico escreveu e a foto dele são de quem decide**, e a rota da
foto também é 403 para eles).
Três pendências, só nas contagens que ainda NÃO foram gravadas: o **achado fora do catálogo** (cadastrar, é a peça X, descartar), o
**genérico a identificar** (confirmar o específico que o técnico escolheu, ou outro) e, desde 30/10/2026, a **avariada sem
cadastro** (a avariada da aba Avariados cujo `-AV` não está no catálogo do App: cadastrar, é a peça X, descartar). O achado em
branco não é pendência, nem a avariada sem o ID E sem o Código da peça boa (a sem o ID vai pelo Código).

- **A avariada sem cadastro** (`avariados.py`, item 5 das melhorias): o cadastrar vem preenchido (o código `<código da boa>-AV`,
  o nome no padrão dos -AV do catálogo, `"[AVARIADO] " + o nome da boa`, e a unidade da boa; o PCM corrige o nome e a unidade, o
  código não) e roda pela mesma ponte. **O código é FIXO, nunca um `SP-<sigla>-NNN`** (a casa reconhece a avariada pelo código,
  `regua.avariada`): nem lê os códigos da sigla, nem usa a reserva em arquivo. Antes de criar procura o -AV no Fracttal
  (`achar_peca`): **achou** (outra contagem o cadastrou, ou o criar perdeu a resposta, e a varredura do App ainda não o trouxe),
  grava a decisão `e_a_peca` com aquele ID e não cria nada (o `codigo_criado` fica vazio, porque nada foi criado; o código vai no
  evento da auditoria). O código fixo é a chave da nova tentativa; a trava por código (`_CODIGO_AV`) faz duas contagens com a
  avariada da mesma boa procurarem e criarem uma de cada vez. Na tela, o número do alto "Avariada sem cadastro" e o cartão com o
  -AV que falta. **O -AV repetido no catálogo** (dois itens com o mesmo código, `_av_repetido`): o cartão diz "há mais de um item
  com o código X no catálogo: escolha pelo 'é a peça X'", sem o cadastrar, e o cadastrar é 409 antes do Fracttal (o `achar_peca`
  escolheria um dos dois, o chute que o resolver evitou). **"É a peça X" com X a própria peça boa é 400** ("as avariadas não
  entram na peça boa: escolha o -AV"; pelo ID da boa e, na linha sem o ID ou com o "None" do `sync-xlsx`, pelo Código dela), **e
  com X qualquer peça que não é avariada também** ("as avariadas só entram numa peça avariada (-AV)": `regua.avariada`, o código
  com -AV no fim ou a marca do catálogo; a cadastrada por aqui que a varredura ainda não viu, pelo código criado; revisão final
  de 31/10/2026): avariado nunca entra no bom.
  **Sem o catálogo do App lido agora** (`_sem_catalogo`), a avariada sai das pendências, a decisão por ela é 503 ("tente de novo")
  e a tela diz por quê: "não está no catálogo" seria falso, e a decisão vale mesmo depois de a linha se resolver.
- **A decisão é uma linha do livro** (`fato_curadoria_inventario`, chave `contagem_id` + "ID da linha") mais o evento `curadoria` na
  auditoria, e entra no lote pela `contas.contado_efetivo`: "é a peça X" e "cadastrar" SOMAM as achadas ao contado da peça NESSA
  contagem (o total substitui o saldo); o genérico confirmado tira do genérico e põe no específico. `decisoes(cfg, contagem)` devolve
  `{ID da linha: {decisao, id_item, codigo}}`, o formato que `contado_efetivo` e `itens_do_lote` pedem. A peça cadastrada é ligada ao
  almoxarifado e ajustada na gravação da contagem, não aqui. **O `cadastrar` guarda a unidade que foi ao Fracttal** (cifrada, no
  `dados`, ao lado do motivo; a re-revisão de 11/11/2026): o catálogo do App só traz a peça nova na varredura seguinte, e a
  régua a lê daqui.
- **Uma linha decidida não se decide de novo** (`Conflito`, 409: dois do PCM com a tela aberta não cadastram a mesma peça duas
  vezes), e **a decisão só vale até a contagem ser gravada**: gravada, aprovada (a gravação começou), com o controle da gravação já
  criado (`gravacao.existe`: o registro da aprovação que falhou no meio deixa os eventos em "nova" com o lote congelado; antes do
  Fracttal, o cadastro nem cria a peça), recusada ou substituída pela mais nova do almoxarifado = 409 com "faça uma nova contagem"
  (decidir depois não mudaria o que já foi gravado). Quem sabe o que já foi gravado é `_estados`, pela leitura da lista das
  contagens (`leitura.ler(cfg)`): a mesma regra das outras telas (o estado pelos eventos e a substituição só pelas vivas e boas,
  `_pode_substituir`), e sem o almoxarifado de teste, como elas (até 27/10/2026 ele aparecia só aqui, e uma decisão do servidor podia
  cair na contagem da prova; a cópia de prova esvazia o `NEXUS_ALMOX_TESTE_IDS` e libera a sigla `TST` para ele). Até a revisão
  final de 27/10/2026 ela tinha a conta dela, e a contagem do futuro ou fora do contrato sumia com as pendências da boa. **O estado é
  conferido DE NOVO, no livro de agora, logo antes de escrever**: o cadastro pagina o catálogo e cria a peça (segundos) depois da
  primeira leitura, e a gravação da contagem pode chegar nesse intervalo. Se a contagem já não está aberta, 409, nada é escrito, e para o
  cadastro a mensagem diz o código que ficou criado no Fracttal ("a peça SP-XXX-NNN foi criada no Fracttal, mas a contagem já tinha sido
  gravada"); a reserva continua, para o código não ser escolhido de novo.
- **As travas são por chave, nunca uma do módulo** (`travas.Travas`): por (contagem, linha) para ler, conferir e escrever a decisão (duas
  pessoas na mesma linha: uma ganha, a outra leva 409), por sigla para escolher o código e reservá-lo (duas linhas da mesma sigla não
  escolhem o mesmo número) e por arquivo de controle para regravar as reservas, nessa ordem. O `criar_peca` e as páginas do catálogo
  levam segundos: um cadastro lento não segura a decisão de outra linha. Por último, só em volta da conferência final e da escrita,
  a trava da contagem (`travas.CONTAGEM`, a mesma da aprovação, seção da gravação): a decisão que chega durante a aprovação espera e
  é recusada, em vez de gravada e ignorada pelo lote já montado.
- **Cadastrar sem duplicar:** o `criar_peca` pode criar e perder a resposta. O código escolhido vai ANTES para
  `<NEXUS_DADOS>/almox_inventario/curadoria_<contagem>.json` (sem login, sem nome); na nova tentativa da mesma linha, o código
  reservado é o dela: se já existe no Fracttal (`Estoque.peca`), não cria de novo, acha o ID e só grava a decisão; se não existe,
  cria com ele (o 013 não fica vazio). A reserva vale também para as outras linhas da sigla (a peça recém-criada pode não aparecer
  ainda na lista). Arquivo de controle que não se lê PARA o cadastro (ignorá-lo escolheria o código de novo). **Só o `Recusado` (o
  `success: false`: nada foi criado) solta a reserva**, para a nova tentativa com os dados corrigidos não ficar presa; o
  `ErroFracttal` sem o id ou sem corpo, a rede e o 429 a mantêm (a peça pode ter sido criada; a nova tentativa a acha pelo código e
  confere o nome). Até a re-revisão de 27/10/2026 soltava em qualquer `ErroFracttal`, e o "sem o id" criaria uma 2ª peça.
  **A reserva guarda a sigla, o nome e a unidade pedidos, e a nova tentativa tem de vir com os MESMOS dados** (o nome sem ligar para
  caixa nem espaço): com outro, `Conflito` antes de qualquer pedido ("repita com os dados da reserva"), porque com a peça já criada a
  decisão ficaria ligada a uma peça com o nome errado, e sem ela criaria uma diferente da que a pessoa acha ter pedido. A tela volta
  preenchida com a reserva (`pendencias`, `reserva`). **Quando o código reservado é achado no Fracttal, o NOME da peça (`field_1`) é
  conferido com o da reserva**: outro nome é `Conflito` (o código foi usado por outra pessoa depois), a decisão não é ligada àquela
  peça, e a reserva continua; a saída é decidir de outro jeito (é a peça de tal código, ou descartar). O nome que o Fracttal não diz
  não bloqueia (a presença do `field_1` na lista de peças é para a prova no Fracttal de verdade).
- **O código:** `SP-<sigla>-NNN`, o número seguinte ao maior que existe (`Estoque.codigos` traz as peças DESATIVADAS também: a lista
  de Peças e Suprimentos do Fracttal as mostra com "Não" em "Habilitado", então o código de peça desativada não é reaproveitado;
  `-AV` no fim não tira o número). As siglas são as 12 do catálogo; `TST` só no almoxarifado de teste (`ids_de_teste`).
- **A sigla sugerida (11/11/2026, item 1 da 2ª rodada; o PCM: "Curadoria: sugerir o código baseado nas famílias já
  criadas"):** no achado fora do catálogo, o select do cadastrar vem com a sigla sugerida escolhida e marcada "(sugerida)", com
  as 3 peças mais parecidas do catálogo (código e nome) como contexto; o PCM troca, e o código continua saindo do
  `proximo_codigo` com a sigla que ele mandar (a sugestão não grava nada). A conta (`curadoria.sugerir`, sobre o `indice` do
  catálogo do App, o `_catalogo()` com a Família; nunca planilha de fora): as palavras do nome que o técnico escreveu
  (`palavras`: sem acento nem caixa, a palavra inteira e os pedaços da que mistura letra e número, sem a de ligação nem o
  caractere solto) contra as de cada peça, pela semelhança de cosseno com o peso da raridade (IDF: a palavra de uma peça só pesa
  o máximo, a de todas não pesa); a avariada fica de fora (dobraria o voto da boa). As 5 mais parecidas (semelhança de ao menos
  `PARECIDA_MIN`, 0,1) votam, cada uma com o quanto se parece, na sigla do código dela; a de código antigo, sem a sigla, vota na
  sigla mais comum da Família dela no catálogo ("pela Família X"). **Por que o voto pesa:** pela contagem simples, "Conector
  MC4 fêmea" iria para a sigla das duas peças de aterramento que só dividem o "conector" (2 a 1). Só vale a sigla do
  almoxarifado (`siglas`: a `TST` só no de teste). Sem parecida ou sem voto, nada é sugerido ("Nenhuma peça parecida no
  catálogo"). A reserva de uma tentativa anterior vale mais que a sugestão (os mesmos dados, senão 409), e quem só olha não vê
  a sugestão (sai do que o técnico escreveu). Prova: `test_a_sigla_mais_comum_das_parecidas` e seguintes de
  `tests/test_pcm_inventario_curadoria.py`, com um catálogo de mentira.
- **O Tipo e as duas Classificações (12/11/2026, item 3 da 2ª rodada; o PCM: "com base nos que já existem e são parecidos ele
  indicasse e colocasse automaticamente como sugestão"; `inventario/classificacao.py`):** a regra antiga ("não se gravam pela
  API", 09/10) caiu com a prova de 12/11/2026 (o `item_insert` grava os três). O cadastrar (o achado e a avariada) tem três
  seleções com "sem": Tipo, Classificação 1 (criticidade) e Classificação 2 (Rank).
  - **Tudo sai das peças do Fracttal**, numa leitura só pela ponte (`GET /os/_nexus/inventario/classificacoes`, cópia de 1 h): as
    opções com o id e o mapa por código, de onde vem a sugestão de cada linha. **Não do catálogo do App:** a "Curva ABC" de lá
    vinha VAZIA para os Ranks ("2. Rank A") quando isto foi feito; em 25/12/2026 ela já vem preenchida (A 118, B 276, C 416 de
    890 peças), e o mapa do Fracttal continua valendo por ter também as outras seleções. A Família
    dele é só a reserva do Tipo. As parecidas são as mesmas da sigla; votam pela chave (o nível "1" junta "1.Crítico" e
    "1.Essencial"; a letra do Rank; o "1.Avariado" não vota), e a classificação sem voto vem da mais comum no Tipo sugerido. Na
    avariada, o Tipo e a Classificação 1 da peça boa, sem o Rank.
  - **Gravar:** cada id é conferido contra as opções antes de qualquer pedido (o de fora é 400) e só os que vieram vão; a reserva
    guarda os ids (outros na nova tentativa: 409) e, sem os campos (a página sem as opções), o cadastro repete os dela; a reserva
    de antes, sem os ids, não registra grupos que não foram. As descrições ficam cifradas na linha da curadoria (no evento, a
    Auditoria diria "motivo cifrado"), e o lembrete de completar no Fracttal é só do que ficou "sem".
  - **A tela:** o "Sugeridos" diz só o que a seleção mostra; sem as opções, as seleções somem e a linha diz que ficam para o
    Fracttal. Prova: `tests/test_pcm_inventario_classificacao.py`; no Fracttal de verdade, falta o cadastrar pela tela.
- **O destino da peça** ("é a peça X", "confirmar") tem de existir no catálogo do App (ou ter sido cadastrado por aqui: a varredura
  diária ainda não o viu); a tela aceita o CÓDIGO (o PCM conhece o código, não o ID) e converte. Sem o catálogo inteiro, não decide.
- **O motivo** (texto livre) só cifrado, em `dados={"motivo": ...}` (o Cofre do cadastro; a API do banco é aberta); descartar o exige.
  A pessoa vai como código (`quem.colunas`); a usina, pela de-para do Fracttal (`usina_ligada_por`).
- **A foto** fica fora do banco: `<NEXUS_DADOS>/almox_inventario/fotos/<nome_da_foto(chave)>.jpg` (SHA-1 da chave que o App põe em
  `Foto` ou em "Fotos dos dados"; o nome nunca é caminho) e a miniatura de 160 px em `mini/<nome>.jpg`, servidas em
  `.../curadoria/foto/<nome>.jpg` (`?mini=1`, a miniatura) atrás do login, só para quem `pode_programar`. Sem a foto, a tela diz
  "sem foto". **Onde aparecem** (01/12/2026, "as fotos que o técnico tira na hora de fazer inventário não estão
  aparecendo"): na Curadoria, enquanto a contagem está aberta, e na etapa Contagem de cada contagem, aberta ou gravada, na
  linha de cada peça (`curadoria.fotos_nas_pecas`, sobre a `curadoria.fotos_da_contagem`, só para quem revisa). Até
  ali a contagem gravada não mostrava foto em tela nenhuma. Prova: `tests/test_pcm_inventario_fotos_contagem_01_12.py`.
- **A peça contada por UNIDADE** (App v428, 17/12/2026, a reunião do inventário: "inversor, NCU, RSU e TCU: campo obrigatório
  para serial number com foto, uma foto por ativo"). O App marca a peça pelo nome e pelo código (o nome começa com TCU/RSU/NCU e
  o código tem CTR, ou começa com "Inversor"; 49 peças do catálogo em 17/12, as novas "Controlado por Serial" -SN inclusive) e
  manda **uma linha `item` (ou `avariado`) por unidade**: Contado 1, o "Número de série" (obrigatório, sem repetir na peça), a
  foto da PLAQUETA em "Fotos dos dados" (`serie:`) e a do EQUIPAMENTO, opcional, na "Foto". O contrato do livro não mudou:
  as contas somam as linhas da mesma peça (`contas._ler`), a avariada por unidade vai ao -AV e soma do mesmo jeito, a lista
  conta a peça UMA vez (`leitura._conta_as_linhas`: 10 TCUs = 1 contada) e a legenda da foto traz a série e
  chama as fotos de "Plaqueta" e "Equipamento" (`curadoria.e_unidade`). A avariada por unidade sem o -AV no catálogo chega
  à Curadoria como N achados de 1 (um por série). **App v432 (25/12/2026, pedido do PCM):** a mesma conta vale para toda peça
  Rank A (a Classificação 2 do Fracttal), menos módulo fotovoltaico, cabo, consumível e o que não tem plaqueta (viga, fusível,
  vara de manobra); a avariada segue o rank da peça boa. Quem decide é o servidor do App (`_inv_serie_pelo_rank`), e o Nexus não
  guarda lista de peças. A plaqueta ilegível vem com "n/a" no Número de série e a foto obrigatória: conta 1 e aparece como "sem
  número legível". **App v436 (28/12/2026, a resposta do
  PCM):** entra também o Rank B dos tipos com plaqueta (disjuntor, chave, nobreak, motor, switch, câmera, anemômetro e central de
  alarme, pelo começo do nome); o disjuntor Rank C fica pelo número. E a peça FORA DO CATÁLOGO com número de série vem uma por
  linha, Contado 1, menos o módulo fotovoltaico: cada unidade é um achado na Curadoria. Prova:
  `tests/test_pcm_inventario_serie_unidade_17_12.py`.
- **As fotos chegam pela rota assinada** `POST <raiz>/t/pcm/pecas/inventario/foto` (`fotos_app.py`, 30/10/2026; endpoint
  `torre_pcm.inventario_foto_receber`, em `auth.ROTAS_PUBLICAS`, só POST): multipart com `chave` (a mesma do livro), `ts` (segundos
  Unix), `assinatura` e o arquivo `foto`. Chave da assinatura = HMAC-SHA256(NEXUS_PESSOA_HMAC, `"nexus:pcm:fotos-inventario"`);
  assinatura = HMAC-SHA256(chave, `"<chave>|<ts>|<sha256 hex do arquivo>"`) em hex (maiúsculo também vale). Janela de 15 min no
  `ts` inteiro, até 8 MB, a mesma chave reenviada substitui (a fila offline do App); 200 guardada, 400 formato (chave vazia, com
  mais de 200 caracteres, caractere de controle ou "|", que partiria a coluna "Fotos dos dados"; ts que não é inteiro; tamanho;
  não é imagem; não é JPEG nem PNG, com o MPO, o JPEG de várias imagens de alguns celulares, valendo como JPEG; mais de 50
  megapixels, pelo cabeçalho, antes de decodificar), 401 assinatura ou janela, 503 sem a chave (ou sem a pasta de dados). O
  corpo tem teto por pedido (`request.max_content_length`, 8 MB + 64 KB, posto antes de tocar no `request.files`): o maior é
  recusado sem ser lido, com o JSON do contrato (400), não o 413 em HTML. Uma rota só para a
  "Foto" da peça e as dos dados, no molde do extintor (`hseq/fotos.receber`) sem o código em maiúsculas nem o `dia`; como o
  `motivo_do_app`, sem a régua de origem nem o CSRF (o App é outra origem; quem prova é a assinatura). A foto é sempre regravada
  (até 1600 px, a orientação do EXIF aplicada e o EXIF fora: a localização do celular não fica no disco; o `info` todo sai antes
  de gravar, o comentário do JPEG inclusive) e a miniatura sai no recebimento; o parcial leva o processo e a thread no nome. O contrato do lado do App é a seção 2 da `REVISAO-2026-10-30.md` da proposta das contagens; o App ainda não envia.
  **A chave é lida como o livro a lê** (a revisão final de 04/11/2026): sem o espaço das pontas (o `strip` do `almoxarifado.campo`,
  a quebra de linha e a tabulação inclusive) ANTES de validar e de dar o nome ao arquivo; a assinatura é a da chave como veio (o
  contrato). Antes, a chave com a quebra de linha (ou com 200 caracteres e o espaço) nas pontas era recusada, e a foto ficava
  "ainda não chegou" para sempre; o caractere de controle no MEIO continua 400. **Cada recusa vai ao log**
  (`fotos_app.registrar_recusa`, na rota, o do corpo grande inclusive): o status e a mensagem, nunca a assinatura, a chave dela nem
  a chave da foto (texto de quem chama, sem login). É por ali que a integração com o App acha a chave errada (401 "assinatura não
  confere") ou o relógio do celular fora da hora (401, a janela). Em WARNING, não INFO: só o logger `nexus.campo` tem handler em
  INFO, e um `log.info` daqui não chegaria ao `journalctl -u nexus`. **No máximo uma linha por minuto para a mesma recusa**
  (status e mensagem, `JANELA_DO_LOG_S`; a 1ª rodada de correções da revisão): a rota é pública, e o App com a chave errada
  reenviando pela fila encheria o journal; as iguais dentro do minuto calam e são contadas, e a linha seguinte diz quantas
  ("mais N iguais desde a linha anterior, caladas"). Prova: `test_a_recusa_repetida_vira_uma_linha_por_minuto`.
  Prova: `tests/test_pcm_inventario_fotos.py` (desde 04/11/2026, `test_a_chave_com_espaco_nas_pontas_e_a_do_livro` e
  `test_cada_recusa_vai_ao_log_sem_a_assinatura`).
- **Fabricante, modelo, número de série e as fotos ampliadas** (30/10/2026, itens 2 e 3; as colunas 15 a 18 do livro das contagens):
  cada pendência traz `fabricante`, `modelo` e `serie` (o "n/a" do técnico, sem caixa, vira **"não tem"**; o vazio e o "None" do
  `sync-xlsx` são vazio) e `fotos`, a da peça ("Foto") e as dos dados ("Fotos dos dados"), na ordem Peça, Fabricante, Modelo, Número
  de série, só as que o App escreveu, cada uma com `tem` (já chegou ao Nexus). No cartão: a foto da peça à esquerda e a lista dos
  três dados, cada um com a miniatura da foto dele; a foto com a chave no livro que ainda não está no Nexus diz o que o App faz
  (04/11/2026, `leitura.app_com_fotos`, o livro com a coluna "Fotos dos dados"): o App que manda as fotos (ela vai depois da
  linha, pela fila offline) **"foto ainda não chegou"**; o de hoje (v321), que não as manda, **"o App ainda não envia as
  fotos"** (o "ainda não chegou" prometia o que não vinha). Sem chave nenhuma, "sem foto". As miniaturas são `<button>` com a cópia de 160 px
  (`?mini=1`, `loading="lazy"`); o clique abre a caixa (`<dialog>` com `showModal`, `static/pcm-fotos.js`) com a foto inteira,
  pedida só ao abrir; Esc fecha, ← → e Anterior/Próxima passam entre as fotos do MESMO achado (o cartão, `data-cu-grupo`), o foco
  fica na caixa e volta à miniatura; o clique no véu também fecha. A caixa usa os tokens `--foto-*` (o véu escuro nos dois temas,
  como a das rondas do Campo), com o véu na PRÓPRIA caixa, que cobre a tela, e não no `::backdrop` (o WebView velho não herda a
  variável ali). O endereço de cada foto leva a versão do arquivo (`?v=`, o instante dele): a foto refeita com a mesma chave
  não fica na cópia de 1 h do navegador (`private, max-age=3600`). Os dados e as fotos são de quem decide, como a descrição (quem só olha os recebe vazios). O livro de
  hoje, sem as colunas novas, mostra o cartão de hoje. **Os três NÃO vão ao Fracttal pela API** (revisão final de 31/10/2026): o
  `item_insert` não tem campo próprio para eles, e o `description` dele é o de exibição (`"<nome>    { CODE }"` na resposta do
  passo 0), sem prova do que escrevê-lo faz no catálogo do cliente. O cadastrar (o achado e a avariada) manda o que mandava
  antes (código, nome, unidade, e desde 12/11/2026 o Tipo e as Classificações, acima), e o formulário dele lembra de completar
  na tela do Fracttal `"Fabricante: X · Modelo: Y · Série: Z"` (sem as partes "n/a" ou vazias, `descricao_dos_dados`).
- **Lembrete na tela:** o fabricante, o modelo e o número de série que a linha trouxer, no cartão dela e, depois de cadastrada, na
  linha dela em "Já decididas" (a revisão final de 04/11/2026: o lembrete do cartão sumia com a decisão): "Complete no Fracttal:
  Fabricante X · Modelo Y · Série Z", sem as partes "n/a" ou vazias, mais o Tipo e as Classificações que o cadastro deixou "sem"
  (`curadoria.completar_no_fracttal`). Só na decisão `cadastrar` (as outras não criaram peça) e só para quem decide, como os
  dados.
- **"Controlado por serial" (22/12/2026, o PCM: "assim a peça já nasce com o controle ligado"):** a caixa no cadastrar do achado
  fora do catálogo (na avariada, não) cria a peça com o `is_serial_control` do `item_insert`. É a única hora: o Fracttal recusa
  ligá-lo na peça com movimento (`SERIAL_CONTROL_ERROR`), e a contagem lança o saldo. Marcada, pede **uma série por unidade**,
  sem repetir (`curadoria._series_da_peca`; vêm as que o técnico leu), e a decisão as guarda cifradas (`dados["series"]`). A
  reserva do código guarda o `serial`: repetir com outro é 409. Com o controle, o lembrete não pede a série.
  **Na gravação** (`gravacao.py`, vale para QUALQUER peça de serial, não só a da Curadoria): o Fracttal aceita a quantidade
  sozinha e recusa o FECHAMENTO (`ERROR_STOCK_MODE`), com o almoxarifado inteiro travado no modo 2. Por isso a peça de serial
  sem uma série por unidade, e toda peça de lote, é `conflito` antes de ser tocada (`conflito_da_serie`); a que tem vai com as
  séries e o saldo juntos (`gravar_com_series`: põe as que faltam, tira as que sobram). A série de cada peça segue o caminho do
  contado (`contas.series_das_pecas`); a digitada na Curadoria vale mais que a lida. O Fracttal recusou uma série
  (`ITEM_SERIAL_DUPLICATED`): volta às de antes e é conflito. A parada no meio termina a peça antes de fechar. Só mexe nas
  séries a peça que está no lote: a contada com a MESMA quantidade e outras séries não vai ao Fracttal.
  **Provado no Fracttal** em 22/12/2026 (almoxarifado de teste, lido de volta e desfeito): nasce com o controle; só a quantidade
  trava; `items_serials_insert` (o uuid no `id` e no `idInternal`) e `items_serials_delete` (o id numérico da
  `items_serials_stock_list`) fecham com o saldo. No mesmo dia, o caminho inteiro pelas rotas do Nexus (Curadoria → Gravar →
  leitura de volta): 2 unidades com 2 séries; a contagem seguinte com 1, que tirou a outra; e 3 unidades com 1 série, que deu
  conflito com o almoxarifado livre. A saída pelas Requisições: seção delas, "A peça controlada por serial". Testes: `tests/test_pcm_inventario_serial_22_12.py`.
- **Cadastrar roda na PONTE `/os/_nexus/inventario/curadoria/cadastrar` (`ponte_os.py`), não em `/t/pcm`:** ele cria a peça no Fracttal
  com o login de quem decide, e esse login (o cookie `os_sessao`, `Path=<raiz>/os`) não chega às rotas de `/t/pcm`. A página fica em
  `/t/pcm`, o formulário do cadastro (`data-ponte`) vai por `fetch` (`static/pcm-ponte-inventario.js`) e a ponte responde JSON. As
  outras três decisões (é a peça X, confirmar, descartar) só gravam no livro e ficam em `/t/pcm/.../curadoria/decidir`, que recusa
  `cadastrar` (400). Quem entrou pela senha de administrador decide as três e no cadastro leva 409 (não é uma pessoa); a conta do
  Fracttal do cookie que não é a pessoa da sessão, 409; sem o cookie, 401 com o link do login do Fracttal. 429 do Fracttal e rede que cai também têm texto (`erros.resposta(ex, ao="cadastro")`: o código ficou reservado, repetir
  com os mesmos dados não cria outra peça; não diz "é o mesmo número", que é da régua). Prova com o `estoque_da_sessao` DE VERDADE e o
  cookie com `Path=/os`: `test_o_login_do_fracttal_so_chega_na_ponte` (régua e curadoria).
- **Provar:** `tests/test_pcm_inventario_curadoria.py` (o código novo, as pendências, a avariada sem cadastro e o cadastro do -AV,
  cadastrar com a resposta perdida e com o pedido que nem chegou, a reserva entre linhas, "é a peça X" no lote, o genérico, o motivo cifrado, a linha decidida, a contagem gravada,
  o 403 de quem não é PCM, os status, a foto, os dados da peça com o "não tem", as fotos na ordem, a "foto ainda não chegou", o
  livro de hoje, a caixa da foto, o endereço com a versão e o cadastrar sem a descrição, com o lembrete; desde 04/11/2026, a foto
  que falta pela versão do App, `test_a_foto_que_falta_diz_o_que_o_app_faz`, e o lembrete em "Já decididas",
  `test_ja_decididas_lembra_de_completar_no_fracttal`) com mutações em cada
  regra acima, todas pegas. A revisão de 27/10 acrescentou: a
  contagem gravada durante o cadastro, a reserva com outros dados, a peça achada com outro nome, as travas (a mesma linha, o cadastro
  lento, a mesma sigla) e a tela de quem só olha sem descrição nem foto.

## Inventário do almoxarifado: a gravação no Fracttal (`inventario/gravacao.py`, a ponte em `inventario/ponte_os.py`; 26/10/2026)

O "Gravar N alterações" da contagem aberta grava o saldo CONTADO no Fracttal, no login de quem aprovou, numa thread (como o
"Gerar a semana"); a tela olha o `estado.json` a cada 3 s. O Fracttal não ajusta por peça: abre-se uma SESSÃO do almoxarifado
(modo 2), grava-se o saldo absoluto de cada peça e fecha-se com a referência (finalizar + voltar ao modo 0). **Com a sessão
aberta o almoxarifado fica travado** (nem entrada, nem saída, nem pedido de compra; o ATHN-MTS200 ficou assim em 26/10, em
inventário físico). Tudo no módulo existe para nunca deixar um almoxarifado travado sem aviso.

- **Onde mora cada rota:** o cookie do Fracttal (`os_sessao`) tem `Path=/os`, e o navegador não o manda para `/t/pcm/...`:
  `estoque_da_sessao` numa rota da tela dá sempre `SemLogin` em produção. Por isso `POST /os/_nexus/inventario/<id>/gravar`,
  `.../continuar` e `.../encerrar` moram na ponte (`ponte_os.bp`, registrado na raiz pelo `registrar`, como o `bp_raiz` do OS
  Creator): outro site 403, quem não `pode_programar` 403, a senha de administrador 409 (não é uma pessoa), sem o JWT 401 com
  o link do `/os/login` e a volta à contagem, a conta do Fracttal do cookie que não é a pessoa da sessão do Nexus 409 ("a
  sessão do Fracttal é de outra conta"; o cookie do OS Creator sobrevive à troca de pessoa no mesmo navegador), o controle
  ilegível 409 com o texto dele (não "só quem aprovou"). Quem entrou pelo Fracttal e perdeu o cookie nem chega à ponte: o
  portão do Nexus encerra a sessão junto (401 `sessao_encerrada`, com `login: true` e o endereço em `entrar`; as telas da ponte
  tratam esse 401 à parte e só usam o `login` quando ele é texto: antes o `true` virava o endereço e a página ia para /true). `GET /t/pcm/pecas/inventario/<id>/estado.json` fica na
  tela (não fala com o Fracttal).
- **Só no servidor** (`NEXUS_INVENTARIO_GRAVAR=1`, revisão final de 27/10/2026): sem a chave, `aprovar`, `iniciar`, `continuar` e
  `encerrar` recusam com 409 ("a gravação do inventário só roda no servidor do Nexus") antes de qualquer leitura. A vez do
  almoxarifado (a trava da memória e o `trava-<almox>.json`), o controle e a espera do deploy moram na máquina que grava: um Nexus
  no PC com o login do Fracttal de verdade abriria uma sessão que o servidor não vê. A régua e o cadastro da curadoria seguem (não
  têm a vez do almoxarifado). `DEPLOY.md`, seção 7i; os testes ligam a chave no `app.config` (a fixture `grav`).
- **Aprovar** (`aprovar`, o que a ponte chama): relê o livro do inventário e o do App (sem a cópia de 5 min), lê o saldo NA HORA com o login de quem aprova, monta o lote pelas
  contas (só `not tirada and situacao in MEXEM`) e confere o que a tela mostrou: o N e a `assinatura` (o hash de id_item,
  sistema e contado de cada peça do lote, posta como `data-assinatura` no botão, que vem no pedaço do `lote` da ponte junto do
  Sistema que ele confere; a página só ouve o clique), os dois obrigatórios (400 sem eles). O N
  igual não basta: o saldo que foi de 10 para 11 com o contado 12 segue "para cima". Mudou: 409 "a contagem mudou desde que
  você abriu a tela; recarregue". `iniciar` grava UM `aprovada` por peça (a leitura sabe o lote por eles), e o específico cujo
  genérico ainda tem linhas por identificar na curadoria vira `conflito` já ali (as unidades pendentes talvez sejam dele; o
  "confirmar" sem alvo é pendente, como em `contas._ler`; o ID do genérico pelo `id_ou_vazio`, também como as contas: com o `_id`,
  duas linhas "None" do `sync-xlsx` viravam o genérico "None", a revisão final de 04/11/2026, `test_o_generico_none_do_sync_nao_vira_a_peca_none`). **A contagem tem UMA trava** (`travas.CONTAGEM`, um processo só):
  `aprovar` a segura das leituras até o registro da aprovação; `revisar` e `curadoria.decidir`, da conferência do estado até a
  escrita. Caso da revisão final de 27/10/2026: o "tirar" ou o "é a peça X" que caía entre a leitura do livro e o `aprovada` era
  gravado e ignorado pelo lote já montado; agora espera e é recusado (409, a contagem já está gravando). Prova:
  `test_a_revisao_durante_a_aprovacao_espera_e_e_recusada` e `test_a_curadoria_durante_a_aprovacao_espera_e_e_recusada`.
- **Por lote de 50, uma sessão** (`INVENTARIO-<h>-L<n>`, com `h` os 12 primeiros hexadecimais do sha1 do ID da contagem,
  `gravacao.referencia_da`: o ID do App tem até 80 caracteres e ninguém mediu o limite da `description` do Fracttal; o ID
  inteiro fica no evento e no controle. A prova de 27/10/2026 usou `INVENTARIO-PROVA-TST-1-L1`, o formato de antes. A 2ª
  sessão do mesmo lote, depois de uma parada, é `-S<k>`,
  para o "achar o fechamento pela referência" nunca confundir as duas): modo → o que se moveu desde o "Contada em" (sem as
  sessões da própria contagem: `mexidas_desde(..., ignorar_prefixo="INVENTARIO-<h>-")`) → ler → ligar as nunca ligadas
  (ANTES de abrir: ligar no modo 2 não foi provado) → modo DE NOVO (ninguém abriu no meio) → o marco → abrir → ler (com o modo aberto
  nada se move: é a leitura que vale) → cada peça: saldo diferente do aprovado ou mexida depois da contagem é `conflito` e não
  grava; senão grava o saldo absoluto → fechar → achar o movimento pela referência (o `movimento_fracttal` do evento é o folio
  dele, nos dois caminhos, e não o `folio_return`) → reler fora da sessão (bate: `peca_gravada`; não bate: `erro`). Modo 3:
  para sem mexer. Modo 2 que o controle não diz que é nosso: para sem mexer.
- **O 2 que o controle diz ser nosso, numa retomada, é conferido:** logo antes de abrir, o controle guarda o `marco` (o id do
  movimento mais novo do almoxarifado, `ultimo_movimento`); na retomada, um AJUSTE (tipo 15) sem a nossa referência com id
  maior que ele (`ajustes_depois`) é alguém que finalizou a nossa e abriu a dela: para com "o almoxarifado está em ajuste por
  outra pessoa ou outra tela: feche o ajuste na tela do Fracttal e depois clique em Continuar ou Encerrar". Compara id, não
  relógio, e só ajuste: a 1ª versão contava todo movimento sem a nossa referência desde o `aberto_em` (cortado no segundo), e a
  prova de 27/10/2026 parou uma retomada, para sempre, por um movimento do mesmo segundo da abertura; entrada e saída comuns não
  acontecem com o modo aberto, então a que aparece é de antes. O ajuste de outra tela feito ANTES da abertura (id até o marco, dentro dos 10 min de folga) não
  para a retomada: `test_retomada_com_ajuste_de_outro_de_antes_do_marco_continua` (sem ele, um marco sempre None passaria). **QUASE nunca se finaliza a sessão dos outros, e não nunca:**
  quem só solta o modo no Fracttal, sem finalizar, não deixa rastro, e uma sessão aberta por outra pessoa logo depois pareceria a
  nossa.
- **O finalizar nunca se repete às cegas.** O fechamento são dois pedidos. O 429 no fechar espera 62 s e PROCURA o fechamento
  pela referência (`achar_movimento` desde a hora em que a sessão abriu, menos 10 min de folga de relógio): achou, só volta ao
  modo 0. A resposta perdida (não o 429) espera os mesmos 62 s antes de procurar (o histórico pode ainda não mostrar o
  finalize). Toda retomada com o modo 2 e alguma peça escrita procura antes de gravar mais ou de finalizar (cobre o disco que
  falhou ao parar junto com o 2º passo do fechamento). A sessão em que nada se gravou não tem movimento para achar: só volta ao
  modo 0 (um 2º finalizar é erro no Fracttal).
- **Parar:** 429 de novo depois dos 62 s → espera mais 62 s, fecha com o que gravou e para ("limite do Fracttal"); erro
  inesperado → fecha, registra `erro` com o TIPO (nunca o texto do Fracttal) e para; login expirado → para sem poder fechar. Se a
  sessão ficou aberta, a contagem E a lista das contagens mostram o aviso forte "X ficou travado em ajuste no Fracttal; quem
  aprovou precisa continuar para destravar". Releitura que não bateu → para; o "Continuar" só relê (bate: gravada; não bate:
  `conflito`). O disco que falha enquanto para não segura o fechamento no Fracttal. O Nexus que reinicia no meio: a tela vê
  "parada" (e o aviso, se aberta). Os logs levam só o tipo do erro.
- **Continuar:** só quem aprovou (pelo `pessoa_hmac`; o controle não guarda e-mail), no login dele. A retomada parte do controle e
  do modo: a sessão `aberto` com modo 2 regrava o que faltava (absoluto) e fecha; `fechando` procura antes de finalizar; com
  modo 0 a releitura decide cada peça.
- **Encerrar** (Levi, 26/10/2026): a gravação parada que ninguém vai continuar. Quem aprovou, a qualquer hora; o administrador
  do Nexus, depois de 24 h parada. Só com o almoxarifado FORA do modo 2, lido na hora pela ponte (encerrar com a sessão aberta
  largaria o almoxarifado travado sem dono). Motivo obrigatório, só cifrado. As peças já conferidas ficam `peca_gravada`; cada
  uma das outras vira `conflito` com o motivo, no nome de quem encerrou (a contagem sai de "gravando" e fica "gravada com
  conflitos"); o controle fica `encerrada` e a vez do almoxarifado é solta.
- **O controle** `<NEXUS_DADOS>/almox_inventario/<contagem>.json` (o estado de cada lote e de cada peça, a hora da sessão) e
  **a vez** `trava-<almoxarifado>.json`: uma gravação por almoxarifado ("já tem uma gravação em andamento neste almoxarifado"),
  e a parada no meio segura a vez até quem aprovou continuar ou alguém encerrar (o arquivo segura a reinicialização). A aprovação que para sem confirmar o registro no livro solta a vez da memória mesmo se o controle não grava (o disco cheio: sem isso a vez ficava viva até reiniciar; auditoria de 08/11/2026). **Nunca
  o login:** o JWT e o e-mail vivem só na instância do `Estoque`. Os eventos vão ao livro SEMPRE com a sessão fechada (o banco
  lento não segura o almoxarifado travado), com o `evento_id` tirado da contagem, do tipo e da peça: registrar de novo não
  duplica a auditoria.
- **A régua acordada no fim (11/11/2026, item 2 da 2ª rodada):** quando a gravação termina (concluída, com ou sem conflitos;
  a parada não), `_executar` chama a `regua_acordada` antes do `fim`: o `regua.gravar_acordados` do almoxarifado, na MESMA
  sessão do Fracttal (o `Estoque` de quem aprovou ou continuou), no nome de quem aprovou, com os eventos ligados à contagem. O
  controle segue "gravando" (o deploy espera; a vez do almoxarifado só se solta no fim), com o andamento em `regua`, e a etapa
  Gravação diz o resultado antes de "Gravação concluída." ("Régua acordada: N gravados no Fracttal e relidos, ..."; nada quando
  o almoxarifado não tem acordado, e aí nem um pedido a mais). **Nunca desfaz o saldo:** a falha da régua (o login que expira, o
  429 de novo, o livro) fica no controle ("A régua acordada não foi ao Fracttal (...): grave pela tela Mínimo e máximo") e a
  contagem termina "concluída" do mesmo jeito. O arquivo da releitura (`regua-lida-*`) mora na mesma pasta e fica fora dos
  `_controles`.
- **O deploy espera a gravação viva** (Levi, 26/10/2026): o `deploy/atualizar.sh` pergunta ao `ferramentas/gravacao_aberta.py`
  (`gravacao.com_lote_aberto`: "gravando" e salvo há menos de 5 min, com um lote aberto OU entre um lote e outro) e deixa o
  restart para a rodada seguinte, por no máximo 10 min contados da 1ª espera (`DEPLOY.md`, seção 8). A 1ª versão só segurava com
  um lote em sessão, e o intervalo entre dois lotes deixava o restart passar (a revisão final de 27/10/2026). Qualquer falha do
  ajudante deixa o deploy seguir.
- **Provar:** `tests/test_pcm_inventario_gravacao.py` (o `EstoqueFalso`, com o `"finalizar"` como ponto de defeito à parte, e
  um relógio de mentira: nada espera de verdade) e `tests/test_deploy_espera_gravacao.py` (o ajudante e o script); mutações nas
  regras acima, todas pegas. O teste da ponte manda o `os_sessao` com `Path=/os` pelo `estoque_da_sessao` de verdade: a ponte
  vê o login, a rota `/t/pcm/...` não. Provada no navegador em 26/10/2026 numa cópia de prova com o `EstoqueFalso` (1366 e 375 px,
  escuro e claro): o "Gravar" pelo pedaço do lote, a peça mexida depois da contagem em conflito, o login que expira com a sessão
  aberta (o aviso forte na contagem e na lista), o "Encerrar" recusado em modo 2 e o "Continuar" que termina (6 gravadas, 1 em
  conflito, o par de movimentos com a referência da contagem, o almoxarifado de volta ao modo 0). A contagem gravada com conflito
  abre na etapa Auditoria e aponta as peças nela (`?tipo=conflito#auditoria`). **O que a etapa Gravação mostra** (`estado`, também no
  `estado.json`): `lotes_tela` (uma linha por lote: as peças, quantas andaram, na fila, gravando, concluído, parado ou encerrado) e
  `registro` (o que aconteceu, do controle: a aprovação, a sessão de cada lote com a referência, o fechamento com as gravadas e as em
  conflito, cada peça que não gravou com o porquê e o fim), só com texto do Nexus: o motivo livre do encerramento fica cifrado no
  livro e o login nunca está no controle. Terminada ou parada, a página recarrega na etapa Gravação (`#gravacao`). Prova:
  `test_o_estado_traz_os_lotes_e_o_que_aconteceu` e `test_o_estado_da_gravacao_parada_diz_o_lote_parado`. **Provada no Fracttal de verdade em 27/10/2026** (o
  almoxarifado de teste, a cópia de prova com o login do Levi): 5 → 3 e 0 → 1 com a peça ligada antes de abrir, a referência
  `INVENTARIO-PROVA-TST-1-L1` (o formato de antes do `h`), os movimentos MOV-7 (as saídas) e MOV-8 (as entradas), a releitura
  e os `peca_gravada` com o movimento 7. O que ela não passou está na seção do fluxo, "Falta".

## Requisições de material (`inventario/requisicoes.py`, `templates/pcm/requisicoes.html` e `_requisicoes.html`; 12/11/2026)

O PCM (reunião de 04/11): a requisição nasce sozinha quando o técnico põe a peça na tarefa da OS, e ele fazia três passos no
Fracttal (Saída "Geral" com a OS, aprovar, Entrega total); pediu "não ter que fazer saída, deixar mais automatizado". Decisão do
Levi (12/11/2026): **Rank A** o PCM aceita no Nexus com um clique; **B e C** o Nexus aceita sozinho e registra.
- **Com o Nexus no ar, o PCM NÃO faz mais a Saída "Geral" da requisição.** Se fizer, o Nexus a acha (abaixo) e não faz outra.
- **O Aceitar** (`aceitar`, a regra única do clique e do automático): relê (só o estado 3, nem cancelada nem recusada), confere,
  aprova se falta (`outputs_orders_update` com a conta de quem decide), faz a **saída ligada** (`outputs_insert` com as linhas da
  requisição cruas: baixa o saldo e leva a requisição sozinha a 5) e relê a requisição e o saldo, cada um à parte. **O estado 4
  (parcial) não entra:** "conclua no Fracttal".
- **A saída nunca sai em dobro** (a revisão do item 6, os dois Críticos):
  - **a Saída Geral do PCM:** antes de qualquer saída (e de aprovar), o Nexus lê o histórico do almoxarifado desde **7 dias
    antes** da requisição (a peça pode sair pela Geral antes de o técnico lançar o recurso; ruling do coordenador).
    - Procura a **saída GENERAL** (`id_movement_type` 5) da peça com o número da OS no `document` ou na `description`
      (`estoque.primeira_com_a_os`).
    - O número vale colado em letra ("OS4522", "OT-4522") e nunca dentro de outro número (14522): a fronteira é só por dígito.
      O `document` da requisição com prefixo vale pelos dígitos.
    - **Não conta:** a saída ligada (4, WORK_ORDER: a do Nexus, ou a de outra requisição da mesma OS, que a OS de duas tarefas
      tem), a compra, a devolução, a transferência e o ajuste. A linha sem o tipo conta: na dúvida, a OS basta.
    - Achou: nada vai, e a requisição fica em Falhas, travada: "o PCM já deu a saída da OS N em <data>: aprove e mude o status
      no Fracttal". E o **automático só vale para a requisição
    criada a partir de `AUTO_DESDE`** (uma constante em `requisicoes.py`): as de antes, do tempo da Saída Geral, ficam para o
    PCM, com o aviso;
  - **a saída do Nexus:** a requisição com o aceite no livro (a saída feita) ou com a saída de resposta incerta não recebe
    outra. Fica em Falhas, travada, sem o botão ("confira no Fracttal").
    - A falha travada é o evento próprio `requisicao_travada`: vale pelo tipo, mesmo sem a chave do cadastro para abrir o
      `dados`.
    - A memória do processo guarda a saída feita, para o livro que não gravou. O livro que não se lê não deixa aceitar.
    - **A resposta incerta** é tudo o que não é o "não" do Fracttal (`Recusado`), a pausa (429) nem o login. O adaptador traduz
      o `FracttalError` do OS Creator (a rede, o tempo, o HTTP 5xx, a resposta que não é JSON), e qualquer erro do caminho do
      pedido, na `estoque.SemResposta`, um `ConnectionError`. O `requisicoes.py` trata o resto como incerto também
      (`except Exception`).
    - As releituras depois da saída nunca impedem o livro de gravar o aceite. A rede na lista vira mensagem, e nas peças de uma
      requisição, o "não consegui ler as peças agora".
  - **o mesmo aceite duas vezes ao mesmo tempo:** uma trava por requisição em memória (um processo só): 409 "outra pessoa está
    aceitando esta requisição agora".
- **O id da peça é o `id_item_original`** (o do catálogo, o do saldo e da dimensão), com o `id_item` só de reserva: na linha da
  requisição, o `id_item` é o da peça NAQUELE almoxarifado (provado em 12/11/2026: 47887778 contra 53750352).
- **A peça controlada por serial leva a série que sai** (22/12/2026; `_com_as_series`). Medido no TESTE - PA (OS 23161): a saída
  sem a série é recusada (`ALERT_IN_BY_SERIAL`) DEPOIS da aprovação, e a requisição ficava pela metade (aprovada, sem baixa).
  - O PCM marca a série no Aceitar (a lista é a do almoxarifado, `estoque.linhas_de_serie`, uma leitura a mais só da peça com
    série); com exatamente as pedidas em estoque, vêm marcadas. A tela manda `series`, `{id da linha: [séries]}`.
  - Conferida ANTES de aprovar: sem a escolha, com série a mais ou a menos, repetida, que já saiu, ou com menos séries que
    unidades, 409 e nada vai (nem a Falhas: não é falha, falta escolher).
  - O corpo: `serial_numbers` na linha da requisição, com a linha da série como o Fracttal a devolve e `selected: true`.
  - Nunca vai pelo automático, mesmo de Rank B ou C (`de_quem`): alguém precisa dizer qual sai. A série fica no `dados` cifrado
    do evento do aceite.
  - **A de lote não foi provada:** sem o botão, "aceite na tela do Fracttal" (409 se o pedido chegar).
  - **Provado com este código** (OS 23163, lido de volta e desfeito): sem a série, 409 e a requisição intacta; com ela, o saldo
    de 2 para 1, só a série escolhida fora, a requisição em Entrega total. Testes: `tests/test_pcm_requisicoes_serial_22_12.py`.
- **Informado pelo técnico** (28/12/2026, o App v438; o PCM: a peça que pede a série no inventário pede também na OS). O cartão
  mostra, por unidade, a peça instalada e a retirada, com a foto (a caixa do Almoxarifado, `_foto_caixa.html`).
  - De onde vem: a 16ª coluna do livro Peças do App, "Séries informadas" (`A.series_informadas`), das lançadas, pela OS (só os
    dígitos), o almoxarifado e o ID da peça (`_informado`, a cópia de 2 min). A foto chega depois da linha (até 10 min): "a foto
    ainda não chegou". O livro que não se lê não segura a fila: a tela avisa.
  - A série que sai já vem marcada quando está neste almoxarifado no Fracttal (`_com_o_informado`, sem olhar caixa nem espaço). O
    número que não está lá aparece no aviso, e **nada se marca no lugar dele**, nem quando só há uma série: quem escolhe é o PCM.
  - A mesma peça lançada duas vezes na mesma OS são duas requisições, que o livro não separa. Se as que ainda estão no
    almoxarifado são exatamente as pedidas, são elas; senão mostra todas, avisa e não marca.
  - Só sugere: o `_com_as_series` valida como antes. **A peça retirada só fica registrada**, sem entrada no almoxarifado, e não
    aparece depois do aceite (fica no livro do App). Testes: `tests/test_pcm_requisicoes_serie_informada_28_12.py`.
- **O saldo é conferido antes de aprovar:** a peça sem o bastante (ou não ligada) vai para Falhas sem aprovação ("dê entrada
  antes"); o "Tentar de novo" aceita depois. O "não" do Fracttal (`Recusado`) e a resposta incerta tiram do automático; a pausa
  (429) e o login vencido não registram nada (nada foi feito) e a próxima abertura tenta. Só o `Recusado` diz "não passou".
- **O Rank é o da peça no Fracttal** (a Classificação 2, "2. Rank A"), pelo código, no mapa da lista de peças inteira
  (`classificacao.mapa_guardado`, a cópia de 1 h da Curadoria). A "Curva ABC" do catálogo do App só passou a
  trazer o Rank depois (preenchida em 25/12/2026); a regra segue pelo mapa do Fracttal.
  A peça fora do mapa, sem a Classificação 2, "1.Avariado" ou com duas Classificações 2 diferentes no mesmo código (a lista
  traz as inativas) é a curva desconhecida e vai para o PCM, como a A.
- **O dono:** a saída leva o responsável do Fracttal de quem está na ponte (1 h na memória; o "não achei", 5 min). **Medido em
  12/11/2026:** a `personnel.responsibles_list` NÃO tem a coluna `email` (a versão de antes, que a procurava ali, nunca achava
  ninguém, e o Aceitar recusava todo mundo). A pessoa sai da `personnel.personnel_list` pelo `account_email` (o da conta de
  login, sem caixa e sem espaço) ou, sem ele, pelo `email` de UMA pessoa só (o repetido é "não achei": não se escolhe no
  chute); a descrição que vai na saída ("Nome  {63}") é a da lista dos responsáveis com o mesmo `id`, e sem essa linha é "não
  achei" (`estoque.responsavel`) e a aprovação a conta (o `id_account` pelo catálogo de pessoas do OS Creator,
  `comando.avisos._do_fracttal`). Sem um deles, 409. A vez do almoxarifado presa por uma gravação de inventário, ou ele fora do
  modo 0, 409. O Recusar não lê os responsáveis.
- **O automático SOBE DESLIGADO** (a revisão final do ramo, 12/11/2026): `AUTO_DESDE = None`. Desligado, nenhuma vai sozinha: as
  de Rank B e C ficam em "Para o PCM aceitar", com o selo "Rank B e C", o grupo das sozinhas e o botão "Aceitar agora" somem,
  o aceite "sozinha" e o automático recusam (409), e a tela diz, no "!" e numa linha curta, "o aceite automático das de Rank
  B e C ainda está desligado". **Ligar é trocar o None pela data (e hora) da ligação, num commit.**
- **Só no servidor** (`NEXUS_INVENTARIO_GRAVAR=1`, o mesmo portão da gravação da contagem, `gravacao._so_no_servidor`; a
  revisão final do ramo, I1): sem a chave, o Aceitar, o Recusar e o automático levam 409 antes de qualquer leitura (nem o
  responsável nem as peças). A trava de cada requisição e a memória das saídas moram no processo: um Nexus no PC, com o
  login do Fracttal de verdade, aceitaria por cima do servidor. A lista (só leitura) abre em qualquer um.
- **O automático (ligado):** o Nexus não tem conta de serviço no Fracttal; quando alguém do PCM com o login do Fracttal abre a aba, a
  página pede o automático, e o Nexus aceita em segundo plano, **na sessão dessa pessoa**, as pendentes só de B e C conhecidas,
  de depois de `AUTO_DESDE` e sem falha nem trava (uma thread, o controle `requisicoes-auto.json` só com texto do Nexus, que o
  deploy espera; o 429 e o login que expira param o resto). O automático que não começa diz por quê na tela. Há o botão "Aceitar
  agora as N de Rank B e C". **Para ir sem ninguém abrir a tela, precisa de uma conta de serviço** (decisão do Levi). **O clique
  roda no pedido e o deploy não o espera:** o restart no meio deixa, no pior caso, a aprovada sem a saída (recuperável) ou a
  saída sem o evento (a memória se perde; a releitura da requisição em 5 a tira da fila).
- **Na tela** (pela ponte `/os/_nexus/inventario/requisicoes`, com as recusas de sempre): "Para o PCM aceitar" (Aceitar, com o
  comentário opcional e a confirmação; e Recusar), "Rank B e C, a aceitar sozinhas", "Falhas", "Entrega parcial", "Aceitas
  sozinhas" (o saldo antes e depois, do livro) e, recolhidas, "Decididas nos últimos 30 dias". O link da OS abre o Raio X da OS
  só para quem o abre (`telas._pode_ver`). O nome de quem decidiu no Fracttal e o do responsável só passam pela memória e pela
  tela do PCM.
- **O livro:** `requisicao_aceita` e `requisicao_aceita_sozinha` (uma linha por peça: `de_qtd`/`para_qtd` o saldo antes e depois,
  `contado_qtd` a quantidade, `movimento_fracttal` a requisição; a OS, a curva e a saída no `dados` cifrado, sem "motivo cifrado"
  na Auditoria), `requisicao_recusada`, `requisicao_falha` e `requisicao_travada` (a que o Nexus não tenta de novo: o porquê e
  as peças com a curva, cifrados).
- **Provado no Fracttal de verdade (12/11/2026, TESTE - PA):** o caminho pela tela e pelo RPC; o corpo da saída com as linhas
  cruas do `movements_details_list` (o saldo de 1 para 0, a requisição a 5); a aprovação com a requisição no estado 3; o
  `STATE_CHANGED` depois da entrega. **Falta:** o Recusar; o
  clique e o automático de ponta a ponta pelo Nexus; onde a Saída Geral grava a OS (`document` ou `description`) e se ela vem
  com o tipo 5 no histórico; o que o Fracttal responde à segunda aprovação e à segunda saída.
- **O que a trava ainda não cobre:** a saída que não liga à requisição (ela não vai a 5), com o livro que não gravou o aceite e
  um restart antes da próxima tentativa. A saída ligada foi provada indo a 5, e então a requisição sai da fila sozinha. A lista
  não lê o histórico (a cota): a de B e C com a Saída Geral aparece em "a aceitar sozinhas" até o automático a pôr em Falhas,
  sem saída.
- **Provar:** `tests/test_pcm_inventario_requisicoes.py` (os corpos, a ordem, o `STATE_CHANGED`, a Saída Geral e o corte, a
  saída do Nexus que não se repete, a resposta incerta, os dois aceites juntos, o `id_item_original`, o saldo antes de aprovar,
  a pausa, o Rank em conflito, o dono, as recusas da ponte, o deploy e a tela; e, da re-revisão, a fronteira da OS, a janela de 7
  dias, só a GENERAL, as duas requisições da mesma OS, o erro de rede do OS Creator e a trava sem decifrar).

## Transferir peça entre almoxarifados (`inventario/transferencia.py`, `templates/pcm/transferir.html`, `static/pcm-transferir.js`; 12/11/2026)

O pedido do PCM de 04/11/2026 (desenho `docs/superpowers/specs/2026-11-12-transferir-entre-almoxarifados-design.md`): desde
04/11 toda usina tem almoxarifado no Fracttal, os novos nasceram vazios, e o campo improvisava com saída "Geral" e ajuste de
inventário (a peça saía de um almoxarifado sem entrar em nenhum). A aba é para a peça **guardada** que muda de lugar; a
**instalada** é baixa na OS, pelo App ("Peça de outro almoxarifado").
- **O caminho, num clique** (`transferir`): relê e valida (`conferir`), vincula no destino se falta (`estoque.ligar`, com 0 e 0,
  a decisão de 26/10), lança a transferência (`outputs_insert` do tipo 8, o corpo capturado na tela e **provado no Fracttal de
  verdade em 12/11/2026** nos dois almoxarifados de teste: vale na hora, a origem cai e o destino sobe no mesmo pedido), relê os
  dois e anota. **Conferir** mostra o saldo de agora e o de depois dos dois lados e se vai vincular, sem gravar.
- **Os almoxarifados são os do Fracttal, lidos na hora** (`estoque.almoxarifados`, o `warehouses_list`): o livro Saldo da
  varredura só tem os com peça, e o destino típico é o novo, vazio. O inativo não aparece nem passa.
- **O mesmo cliente:** o 1º nó do CAMINHO do local (`cliente_do_caminho`: "// Cliente Alfa/ Cliente Alfa - Usina Um - PA/ " é
  "Cliente Alfa"), sem acento e sem caixa; o de um nó só (o de teste) é o próprio nó; o sem nó (o desativado) é desconhecido e
  recusa. Não é o `almox_usinas.cliente_do_local` (que corta o nome da usina). Outro cliente é empréstimo: recusa.
- **Recusa antes de gravar:** a origem igual ao destino, o cliente diferente ou desconhecido, a peça sem saldo, a quantidade
  (maior que zero, no máximo o saldo lido na hora, inteira na unidade inteira, até duas casas em METRO e MASSA), o almoxarifado
  inativo, fora do modo 0 ou com a vez presa por uma contagem, **a peça com série ou lote** (a tela do Fracttal pede os números,
  não provado) e **o destino que exige aprovação de transferência** (nenhum dos 183 a tem ligada: a aprovação não tem como ser
  provada, e o Nexus não a faz; "faça pela tela do Fracttal").
- **A nota e o documento:** o Fracttal TROCA o `document` pelo folio do destino ("MOV-1"). A referência do PCM só sobrevive na
  `description`: "<referência> · Transferência pelo Nexus NX-TR-xxxxxxxx" (sem ela, só a segunda parte); o `document` vai com a
  referência ou o código (a tela o exige). O código se procura SÓ na `description`.
- **As recusas do Fracttal** vêm com o `message` nulo e o motivo em `data[0].message` (o `_rpc` o lê para todo pedido):
  `ITEMS_NO_LINKED` e `NEGATIVE_VALUE` viram frase em português e são o "não" (nada foi feito), nunca a resposta incerta.
- **A resposta incerta não se repete** (o C2 das requisições): sem a resposta, o Nexus procura o código no histórico da origem
  (a mesma linha está no da origem e no do destino). Achou, segue; não achou, a trava (`transferencia_travada` e a memória do
  processo), e a tela diz "pode ter feito: confira no Fracttal". A próxima tentativa da mesma peça na mesma origem procura de novo
  ANTES de mandar: achou, registra como feita e não manda; não achou, libera. A trava vale pelas colunas em claro (o tipo, o
  almoxarifado, a peça, o lote), nunca pelo `dados`.
- **A releitura que não bate** é a `transferencia_falha`, e a tela diz o que leu; a entrada só vai ao livro com o destino relido
  mostrando a peça. **Uma de cada vez** por peça em cada um dos dois almoxarifados (409: a mesma origem para outro destino e a volta também esperam, senão a releitura da primeira não bateria). **Só no servidor** (`NEXUS_INVENTARIO_GRAVAR`); o
  Conferir e as listas só leem e abrem em qualquer um.
- **O dono:** o responsável é o das requisições (`estoque.responsavel`, pela `personnel_list`); sem ele, 409.
- **O livro** (`fato_evento_inventario`, nenhuma coluna nova): `transferencia_vinculo` (destino), `transferencia_saida`
  (origem) e `transferencia_entrada` (destino), com o saldo antes e depois e o número do folio daquele lado no
  `movimento_fracttal` (só dígitos: "MOV-21" é 21; o id do movimento e os folios inteiros no `dados`), `transferencia_falha` e
  `transferencia_travada`. Todas com o código do Nexus no `lote` (o número inteiro, menor que 2³¹; a Auditoria mostra o
  código); a referência do PCM e os dois almoxarifados (id e nome) só cifrados.
- **Na tela:** a origem (agrupada por cliente), a peça com o saldo, o destino (só os do mesmo cliente), a quantidade, a OS ou
  referência; Conferir, e só então Transferir (mudar um campo fecha o Transferir de novo). Embaixo, as **Últimas transferências**
  (30), do livro, sem falar com o Fracttal: quando, quem (só para o PCM), a peça, de → para (o nome do `dados`), a quantidade,
  os saldos de cada lado, o vínculo e a situação (Feita, Lançada sem confirmar, Pode ter feito, Não feita). A transferência com
  um almoxarifado de teste na origem ou no destino (`ids_de_teste`) fica no livro e FORA desta lista (12/11/2026: as duas da
  prova no ar apareciam); nas listas do formulário o de teste segue, marcado "(teste)", porque a prova é nele. As rotas da ponte:
  `GET /os/_nexus/inventario/transferir/almoxarifados`, `GET .../pecas?origem=`, `POST .../conferir` e `POST .../transferir`.
- **Não provado:** o custo diferente de zero (vai o `unit_cost` da linha de saldo, e quantidade × custo no `total_cost`; a prova
  foi com custo 0) e o clique de ponta a ponta pelo Nexus no servidor.
- **Provar:** `tests/test_pcm_inventario_transferencia.py` (a porta: o corpo de referência, as recusas, a lista, o histórico),
  `_regra.py` (as validações, os passos, a resposta incerta, a trava sem decifrar, o histórico), `_ponte.py` (as rotas e as
  guardas) e `_tela.py`.

## Inventário do almoxarifado: a auditoria (`revisao.montar_auditoria`, `templates/pcm/inventario_auditoria.html`; 26/10/2026)

O desenho (4.6): uma linha por evento, que nunca muda, e o histórico com que o PCM defende o mínimo. Tela
`/t/pcm/pecas/inventario/auditoria` (sub-rota da tela `pecas`, do setor PCM; outros, pela marca).

- **O que mostra** (Quando · Evento · Onde · Peça · Alteração · Quem · Lote · Retorno do Fracttal, a tabela do mockup em
  `pcm/_inventario_auditoria.html`, a mesma da etapa 4 da contagem, que não tem o "Onde"): os eventos do `fato_evento_inventario`,
  do mais novo ao mais velho: a hora de Brasília, o tipo (`ROTULO_EVENTO`, um nome para cada `fato_inventario.TIPOS_EVENTO`, no selo
  da família, `SELO_EVENTO`: a gravação no Fracttal em verde, a curadoria em âmbar, a aprovação e a revisão em azul, o conflito e o
  erro em vermelho; a cor só reforça a palavra), o almoxarifado e a contagem (link para a etapa Auditoria dela), a peça (os nomes vêm
  dos livros do App, numa cópia de 5 min; sem eles, o ID), os números (de para; na régua, o mínimo), o lote e o retorno do Fracttal
  (o movimento da peça gravada, a régua gravada, a peça cadastrada, "não gravada" no conflito; o resto do livro é do Nexus, "—").
  `montar_auditoria(..., contagem_id=)` dá só os de uma contagem.
- **O motivo nunca:** é texto livre e mora só cifrado no livro; a linha diz "motivo cifrado", e a contagem aberta o mostra a quem
  revisa. **Quem fez, só para quem pode revisar** (`pode_programar`): o nome sai da ficha do cadastro pelo `pessoa_id` (sem a
  ficha, "ficha N do cadastro" ou "sem ficha no cadastro"); para os outros setores a coluna nem existe, e o nome não entra na busca.
- **O almoxarifado de teste fica de fora**, como nas outras telas.
- **O filtro:** tipo e busca na própria página (`filtro-local.js`: cada linha leva `data-f-tipo` e `data-f-busca` sem acento nem
  caixa); o endereço com `?tipo=` e `?busca=` já chega com as outras linhas escondidas.
- **Não fala com o Fracttal.** O livro que não se lê vira o aviso, nunca "nenhum evento".
- **Provar:** `test_auditoria_lista_e_filtra` e `test_auditoria_sem_livro_diz_e_nao_quebra` (`tests/test_pcm_inventario_telas.py`),
  com mutações no filtro do teste, na ordem, no `?tipo=`, na busca sem acento e no nome na busca de quem só olha, todas pegas
  (tirar o `pode` do `quem` escapa de propósito: a coluna também só existe para o PCM, defesa em dobro). As quatro abas juntas:
  `test_as_abas_do_inventario_ficam_juntas`.

## Tarefas e OS (`tarefas_tela.py`, `templates/pcm/tarefas.html`, `/t/pcm/tarefas`; 17/12/2026)

A lista das tarefas da semana do App (o `banco_dados.json`), de 150 em 150. Levi, 17/12/2026: "tem que ter uma coluna de
rolagem na parte de dia e hora, tá feio demais; tira o dia da semana, quando a pessoa passa o mouse em cima da data
aparece o dia da semana", "de 1 a 3 -> atrasado, 4 e 6 -> atrasado alarmante, de 7 em diante -> crítico", "incluir filtro
do responsável", "filtros de acordo com o estilo dos filtros de Histórico de OS do OS Creator [...] filtro de etiquetas,
situação", "pode deixar os filtros suspensos".
- **Dia · hora**: "15/12 07:30–09:00"; o dia da semana vai no `title`. A data sai da semana ISO + o dia da linha
  (`segunda_da_semana`), não do texto do `dia`. A tabela rola por dentro (`.tt-rolagem`, até 68vh), com o cabeçalho e a
  coluna Dia · hora presos (também a 375 px).
- **O atraso** (`nivel`, `linhas`): a tarefa não finalizada cujo dia passou, em dias corridos até hoje
  (`quadro.hoje`, Brasília): 1 a 3 Atrasada (amarelo do alerta), 4 a 6 Atrasada alarmante (laranja do severo), 7 ou mais
  Crítica (vermelho). A de hoje não atrasa; a em andamento ou pausada de um dia que passou, sim. O nível vale como a
  Situação (no filtro e na tabela, com "· há N dias"); a regra está no "!" do título.
- **Os filtros**: o painel do Quadro (o modelo A, `static/pcm-quadro-filtros.js`, o mesmo arquivo) com Equipe,
  Responsável, Dia, Situação, Tipo e Etiquetas, vários valores por campo (`dia=seg&dia=qua`), em cascata, toda lista
  digitável. A **etiqueta** (as do Fracttal, `quadro._etiquetas`) é a única com vários valores por tarefa: no `#qf_dados`
  ela vai como LISTA de índices, e o script passa a tarefa se um deles foi marcado e conta em cada um (`passa`/`soma`,
  17/12/2026; o Quadro e as ETMs mandam números e seguem iguais). O resumo do campo mostra o texto da opção ("Segunda ·
  14/12"), não o valor ("seg"). O `horario=fora` (a jornada) ainda vale pela URL.
- Prova: `tests/test_pcm_tarefas_os_17_12.py` (as regras, a tela e o painel no node pelo arnês do Quadro).


**A página refeita (18/12/2026, Levi: "refaz essa página aí").** O "lê a programação que está valendo" foi para o "!" (o
aviso só aparece na tela quando a leitura falha ou está velha); a contagem fica na linha da busca e dos Filtros; a data em
cima e a hora embaixo, 20% menores; a usina só com o nome (`usina_nome`: sem o cliente e sem o estado, o inteiro no mouse);
tudo centrado menos a Tarefa; a Situação saiu como coluna e virou a cor à esquerda da data, na coluna que fica presa ao
rolar (o nome e os dias de atraso no passar do mouse; as seis cores no "!"). O filtro de Situação continua. A coluna **Rolagem** (Levi: "é quantas vezes aquela tarefa entrou na programação de novo") é o `Nº vezes programada` do cartão do Quadro ("3ª sem", vermelho a partir da 3ª, as semanas no mouse), com fundo mais claro e o filtro **Rolagem** no painel (1ª, 2ª... semana, em ordem de número). Acima dos botões de semana, os **KPIs** no molde da faixa de Garantias (`tarefas_tela.kpis`): Finalizadas (com a %), Atrasadas, Alarmantes, Críticas e Rolando 3+ semanas; contam com os filtros de agora menos Situação e Rolagem, e o número leva à lista filtrada. **Filtra sem recarregar** (Levi, 18/12: "eu quero que ele só filtre"): o KPI, as etiquetas de filtro, a página, as semanas e o Aplicar/Enter do painel buscam a mesma página por trás e trocam só o `#tt-topo` e o `#tt-corpo` (`static/pcm-tarefas-vivo.js`; o painel avisa pelo evento `qf:enviar` com `data-q-vivo` e reinicia por `window.qfIniciar`). O servidor segue dono do filtro; o endereço muda (Voltar do navegador funciona); a busca que falha segue para o endereço. O Quadro e as ETMs, sem `data-q-vivo`, mandam o formulário como antes.

### As retiradas na criação e o Voltar à programação (`retiradas.py`, 17/12/2026)

O mesmo bloco aparece no **Quadro da semana**, abaixo do quadro (18/12/2026, Levi: "essas mesmas OS aí, para o cara poder analisar"): `templates/pcm/_retiradas.html`, com `de_tela='tarefas'` só em Tarefas e OS (o Gravar volta para lá); no Quadro o Voltar grava pela mesma fila e volta ao Quadro. Na **Minha equipe** (19/12/2026) aparece só com as das usinas do responsável (`campo.minha_equipe.retiradas_dele`: a usina da OS no Fracttal ligada ao cadastro; a sem usina e as linhas que o robô não leu ficam só no Quadro do PCM), abaixo do kanban, e o Voltar volta à Minha equipe (`volta_equipe`). No sábado e no domingo a semana não está em curso: o Voltar vira "Só consulta", como a fila do Quadro.

O PCM tira OS ao gerar a semana (`OS; não` a inteira, `sem:` só umas tarefas; a W51 saiu com 60 e 5), o supervisor pede
uma de volta e não havia como: o pin `OS; dia` no `Observacoes_Semana_Atual.txt` só mexe em linha que a planilha tem, e a
fila do Quadro recusava OS fora da semana. O bloco "Retiradas na criação da semana" (no alto de Tarefas e OS, fechado)
lista as das observações da semana no Nexus (`insumos.observacoes`), com a usina, o tipo e as abertas da Gestão PCM (a
cópia da memória, sem esperar o download), a linha das observações no passar do mouse e, à parte, as linhas que o robô
não leu (`observacoes.ler_linha` com problema). A que já voltou à semana pelo Fracttal ou já acabou não tem Voltar.
- **Voltar** manda à fila do Quadro (`/t/pcm/quadro/reprogramar` com `de=tarefas` e o item `volta`): a OS e as tarefas
  vêm das observações no servidor (`retiradas.por_os`, `linhas_de_volta`), nunca da página. A OS inteira vira
  `OS; dia; ; turno`; o `sem:` vira `OS; dia; ; turno; só: tarefas` (partido em linhas de até 300 caracteres). Mesma
  confirmação, mesmo registro, e volta a Tarefas e OS com o aviso. Gravar é do PCM (`pode_programar`).
- **Na semana em curso quem traz a OS é o robô do PCM** (STEP A2a do `atualizacao_semanal.py`, 17/12/2026): o pin com dia
  de uma OS que a planilha não tem puxa as tarefas dela do Fracttal com a data do pin, e ela entra como Reprogramada.
  Sem esse passo no repositório do PCM, a linha grava e não faz nada.
- Prova: `tests/test_pcm_retiradas_17_12.py`; com dados reais, a W51 deu 58 que podem voltar e 7 que já voltaram ou acabaram.
## Filtros em cascata (todas as telas do PCM com filtro; 09/10/2026)

**O filtro na própria página** (Levi, 17/10/2026: "sempre que vou puxar um filtro ele carrega o site de novo, deveria só
filtrar os dados direto"): no Técnicos por usina e no Fora da programação (painel e histórico) as linhas vão TODAS à
página, cada uma com o que cada filtro olha (`data-f-<chave>`), e o `static/filtro-local.js` só mostra e esconde,
refaz as contas das listas em cascata (cada lista com os OUTROS filtros, a mesma regra do servidor) e troca o endereço
(`history.replaceState`), sem ir ao servidor; as abas Por usina e Por técnico e o "Todas" do Técnicos por usina também.
O servidor continua entendendo o endereço: a página aberta já filtrada chega com as linhas certas escondidas, e os
formulários de gravar levam os filtros de agora (`v_<chave>`), para a tela voltar como estava. Tela nova com filtro usa
o mesmo script (o formulário `data-filtro-local`, as linhas `data-fl-linha`; o cabeçalho do arquivo diz o resto).

Levi: "Os filtros tem que se auto filtrar também, pelo o que vi nenhum tem relação alguma com outro, está só buscando
uma string". Cada filtro lista só o que existe com os OUTROS filtros aplicados (escolhida a equipe, o Responsável e o
Cliente só listam os dela); o filtro não restringe a si mesmo (dá para trocar de equipe sem limpar o resto); a opção
escolhida fica na lista mesmo quando a combinação não tem nada (a tela não esconde o filtro que está valendo). Vale para:
Quadro da semana (`quadro.opcoes`, com quantas tarefas cada opção tem, e recontada no painel enquanto se marca pelo
`quadro.painel_filtros`), Tarefas e OS (`tarefas_tela.contas` e `.painel`, no mesmo painel do Quadro) e
as 7 listas de cima da Gestão PCM (`gestao.recortar(tarefas, filtros).escolhas`, sem contas: o número da matriz diz o
resto; OS, Solicitação e período também restringem as listas). Testes: `test_painel_conta_a_cascata_e_a_etiqueta_e_lista`,
`test_filtros_do_quadro_em_cascata`, `test_filtros_de_cima_em_cascata` e
`test_listas_em_cascata_com_a_grafia_mais_frequente_e_o_escolhido_sempre_na_lista`.

## Insumos: no Nexus, não em arquivo

Prioridades, Confiabilidade, Feriados e Observações (por semana) moram em `insumos.py`; o Histórico sai do BANCO
(`historico_banco.py`, desde 08/10/2026, abaixo). A cada geração, o Nexus escreve os arquivos na pasta da rodada, com a
mesma aba, a mesma linha de cabeçalho e a mesma posição de coluna do original. A AUXILIAR sai do cadastro do Nexus
(`auxiliar.py`, desde 02/10/2026). Da pasta do PCM só vem ainda o `duracoes_aprendidas.json` (sombra: não muda a
agenda).

- **AUXILIAR:** o motor lê seis colunas dela: UFV; o responsável (desde o motor `3ce6205`, 09/10/2026, a coluna
  `Gestor de Contrato`; sem ela, a que tem RESPONSÁVEL O&M); CIDADE; o porte (a coluna `POTÊNCIA CONTRATUAL (MWp)`;
  sem ela, a 1ª com "MWp"; vazio e zero não entram: 67 usinas sem MWp derrubaram a W42 do PC do PCM em 08/10); Equipe
  Cluster e Base Equipe. A AUXILIAR do Nexus escreve as duas colunas novas do cadastro (`gestor_contrato`,
  `potencia_contratual`) e mantém as antigas. Equipe Cluster fora do padrão "UF Região NN" vai vazia: era uma aba vazia
  por usina com equipe local. Prova da S41 (02/10), com a mesma foto do Fracttal da geração oficial: agenda e pendentes
  idênticos; 48 linhas ganharam Responsável; mudam só as colunas de sombra (RPN novo e Desloc). **RESPONSÁVEL O&M
  sem pessoa** (estrutura de O&M de 10/2026): o BD_Operações traz a REGIÃO onde a vaga de Supervisor de Campo está
  aberta ("NE · Fortaleza-CE e Teresina-PI"); o cadastro guarda a pessoa vazia e a região em `responsavel_om_vaga`, e
  a AUXILIAR escreve a região, como a AUXILIAR do BD escreveria (o motor não a usa mais para o Responsável).
- **Provar mudança no motor ou nos insumos: rode com a FOTO do Fracttal**, nunca lendo o Fracttal de novo (horas depois
  a semana muda: S41, 157 tarefas a mais e 280 horários). `python ferramentas/gerar_semana_foto.py --semana 2026-W42
  [--historico banco|nexus] [--rotulo x] [--contra <rodada ou planilha>]` (`geracao.gerar_com_foto`): os mesmos
  insumos da tela; da pasta do PCM (só lida) vêm os caches que o motor gravou ao ler o Fracttal (`.cache_semanal_api.pkl`,
  obrigatório, e `.cache_hist_api.pkl`, `.cache_bd_api.pkl`, `_ativos_classificacao_cache.json`,
  `_usinas_coordenadas_cache.json`), copiados com a idade; TTLs de ~100 anos; credencial VAZIA e o Fracttal numa porta
  fechada (se o motor tentar ler, falha); no fim, a rodada confere o sha da foto ("intacta": o motor regrava o cache
  quando lê). A rodada leva "-foto" no nome e fica fora da lista da tela. Imprime a `comparar.conferir` da semana e o
  que continua da semana anterior. 1ª vez: W42, 09/10 00:16, foto de 08/10 21:46, 10 s.

- **Feriados do ano seguinte (09/10/2026):** a planilha do PCM só tem 2026 e a W53 de 2026 vai de 28/12 a 01/01/2027.
  A rodada escreve, no MESMO arquivo que o motor lê (ele só olha a data), o ano seguinte ao da semana projetado
  (`insumos.com_feriados_ate`): data fixa repetida; Carnaval (-47), Paixão (-2) e Corpus Christi (+60) pela Páscoa do
  ano (`insumos.pascoa`), e o estadual do ES (Nossa Senhora da Penha, Páscoa + 8). Os municipais ficam na data: a
  planilha não diz qual seria móvel. O ano que a planilha já tem não se projeta. 2027: 100 datas (Carnaval 09/02,
  Paixão 26/03, Corpus Christi 27/05, ES 05/04). O carimbo da rodada diz "2027 projetado"; conferir com o calendário
  oficial quando sair.
- **Armazém:** `C:\GridcoAuto\nexus\pcm\insumos.json`, fora do OneDrive, com a versão anterior ao lado. Trocar pela
  API de dados é mexer só em `insumos.py`.
- **Na sombra:** "Importar da pasta do PCM" traz prioridades, confiabilidade, feriados e as observações da semana, para as
  duas semanas partirem do mesmo dado. **"Importar observações do repositório do PCM"** (09/10/2026) traz o
  `Observacoes_Semana.txt` que o PC do PCM ou o painel mandou por último (funciona no servidor); o leitor do Nexus
  entende as 60 linhas do arquivo de 08/10 (49 `@usina`, 3 OS fora, 8 OS com dia fixo, com tarefa, turno e "só:").
  No full Nexus, as observações da semana se escrevem na tela (Observações), não no arquivo. **O histórico NÃO** (desde 08/10/2026): o arquivo do PC punha por cima a W41 das
  duas gerações. A tela avisa quando um arquivo da pasta mudou depois da importação.
- **Prova obrigatória** a cada mudança no formato: o que o motor lê do arquivo gerado pelo Nexus tem de ser igual ao
  que ele lia do original, com as mesmas leituras do `programacao_v7.py`. `tests/test_pcm_insumos.py` faz isso com
  dado de mentira (e `tests/test_pcm_historico_banco.py`, para o histórico do banco); com os arquivos reais, rode a
  mesma comparação fora do repositório.

## Histórico das programações: do banco (Levi, 08/10/2026: "PUXE O HISTÓRICO")

O motor lê do `Historico_Programacoes.xlsx` só `task_key` (OS + código do equipamento, SEM a tarefa), `count` e
`weeks`: "Nº vezes programada" = `count + 1`, "Reprogramada" = `count > 0`, o ÚLTIMO desempate da fila
(`programacao_v7` l.2081, depois de tier, aging, sigla e RPN), e 0,75 × `count` no RPN dinâmico (sombra). Uma semana
conta para a chave quando a chave teve bloco na AGENDA dela (o motor não grava as pendentes).

- **De onde:** a geração monta o arquivo do `nexus_programacao · fato_programacao` (GET, `historico_banco.py`), só com as
  semanas ANTES da gerada (gerar de novo a mesma semana não a conta). O banco começa na W21: a W20 do arquivo do PC não
  entra. A chave é a do motor: o `codigo_ativo` do fato é canônico (maiúsculo, sem espaço) e, nas chaves do arquivo do
  PC, igual ao texto do Fracttal; na foto de 08/10, 3 de 6.226 códigos têm espaço ou minúscula, nenhum na agenda nem nas
  pendentes da W42. Código assim programado um dia não acharia o histórico (contaria como 1ª vez).
- **Semana que o banco ainda não fechou** (terminou depois do `atualizacao.gerado_em` do livro): vale o PLANO PUBLICADO
  dela: o da reserva (o Nexus põe lá o que ele publica); senão a `Programação Semana NN.xlsx` do REPOSITÓRIO do PCM (o
  que foi ao App, publicado pelo PC do PCM ou pelo Nexus; funciona no servidor; só vale se o dia da semana bater com o
  dd/mm, porque o nome não tem ano); senão a da pasta do PCM; sem nenhum, a do banco, com aviso. Medido em 09/10 (GET):
  o repositório dá a W40 com 1.109 chaves e a W41 com 1.119, as publicadas. Por quê: no App a semana ATIVA muda toda noite (a "Rolagem" tira da agenda o que não coube no dia e põe nas
  pendentes; Nova OS entra) e o robô só a refaz pelo plano quando ela fecha (W40: 858 chaves em 02/10 19:30, 1.356 às
  22:10). O motor gera a semana N durante a N-1: a N-1 do banco é sempre um retrato do meio dela. A W41 gravada em
  08/10 17:05 tinha 971 chaves contra 1.119 da S41 publicada: 159 de OS canceladas e 247 de OS vivas (229 nas pendentes
  com "Rolagem: sem capacidade").
- **Reserva:** o histórico guardado no Nexus (`insumos.json`; a W41 de lá é a S41 publicada, corrigida em 05/10). Vale se
  o banco não responder (a rodada carimba com aviso) e dá o plano da semana em andamento. Sem banco e sem reserva, não
  gera. `--historico nexus` na ferramenta da foto usa a reserva direto, para comparar.
- **Banco × reserva × arquivo do PC (09/10, histórico da W42):** banco 7.999 chaves (W21-W41), reserva 7.865, PC 7.963.
  Semana fechada no banco = plano publicado menos OS canceladas depois (W36-W39 só diferem disso: 64, 70, 133 e 174
  chaves; a OS cancelada não volta ao Fracttal, não muda geração). O arquivo do PC (e a reserva, que é cópia dele) guarda
  a UNIÃO das gerações (W40: 1.306 contra 799; 142 de outra geração e 365 de OS canceladas; W33: 180 de outra geração;
  W41: 1.286 contra 1.119), não tem a W35 (o banco tem 890 chaves) e tem 377 linhas com `first_week`/`last_week` fora
  de ordem (o motor não os usa). O banco tem 1.189 chaves de Nova OS que o robô deixava na semana fechada até agosto
  (W22-W28, W32, W34, W35).
- **Efeito na W42** (mesma foto, `--historico nexus` × `banco`): agenda e pendentes IGUAIS (924 blocos, 1.246 pendentes,
  todas as colunas); mudam o "Nº vezes programada" em 65 linhas de 64 chaves (por causa, e uma chave pode ter mais de
  uma: +1 pela W35 em 39; -1 por outra geração da W40 em 25, da W33 em 9 e da W27 em 1; W34 -1 em 7 e +1 em 1), a
  "Reprogramada" em 9 (Sim -> Não: OS que só estavam na 1ª geração da W40, que não foi a campo) e o RPN (novo), em
  sombra, em 15. O desempate não mexeu em nenhum horário nesta semana.

## Publicar no App (`publicar.py`, `templates/pcm/publicar.html`, `/t/pcm/gerar/publicar`; 09/10/2026)

O mesmo caminho do PC do PCM (`publicar_semana_github.py` do repositório do PCM): PUT na API de conteúdo do GitHub da
`Programação Semana NN.xlsx` (a `saida/sombra.xlsx` da rodada) e do `Observacoes_Semana.txt` da rodada, na raiz do
repositório (`NEXUS_PCM_REPO`, padrão `fillipefigueiro-source/gridco-pcm-data`, ramo `main`). O push dispara o
`semanal.yml` do PCM na hora (gatilho `Programa*.xlsx` e `Observacoes_Semana*.txt`, sem o descanso de 30 min), que
roda o `atualizacao_semanal.py` e o `gerar_pcm_json.py` e regrava o `banco_dados.json` do App em 5 a 10 min. O robô
escolhe a semana ativa pela data de hoje: a W43 publicada na quinta vira a do App na segunda. Nada muda no App.

- **Não manda** o `Observacoes_Semana_Atual.txt` (os ajustes da semana EM CURSO, gravados pelo painel do PCM): a tela
  mostra o que está lá para a pessoa pedir a limpeza no painel.
- **Barra** (`motivos_para_nao_publicar`): rodada que não terminou bem, rodada com a foto do Fracttal (prova), semana que
  já acabou, rodada sem a conferência da semana (as de antes de 09/10), bloco fora da semana, arquivo que falta.
- **Pede confirmação a mais:** a semana já começou (troca a programação no meio dela); o repositório já tem a planilha
  da semana (mostra quando e por quem foi gravada). Avisa: geração com mais de 24 h (o Fracttal mudou), corretiva
  forçada além das horas do dia (`excede_hh_os`), observações sem nenhuma OS fora ou com dia fixo.
- **Gravar:** o 409 do GitHub (o ramo andou no meio) repete o PUT, com ou sem a planilha no repositório; o 422 (sha errado) só quando há o arquivo (auditoria de 08/11/2026: na 1ª publicação da semana a planilha é nova, e o 409 parava tudo pela metade).
- **Depois:** relê cada arquivo do repositório e compara o sha256 (conferir depois de gravar); grava `publicacao.json`
  na rodada e o `status.json`; põe o plano na reserva do histórico (`insumos.registrar_plano_publicado`: a semana
  publicada de novo troca o plano). A rodada mostra "Publicada no App" e se o `banco_dados.json` já tem a semana.
- **Administrador ou setor PCM** (`telas.pode_programar`, desde 16/10/2026; antes só `session["admin"]`: a senha de
  admin ou um e-mail de `NEXUS_ADMINS`). O commit não leva o e-mail de quem publicou (o repositório é público); quem
  foi fica no `publicacao.json` da rodada.
- **Token:** `NEXUS_PCM_GITHUB_TOKEN`. Desde 16/10/2026 o administrador cola em Base → Chaves das fontes, aba Nexus
  (`auth/chaves.py`; vence o ambiente e o `.env`, vale na hora, conferido no GitHub ao colar): o servidor não tinha
  nenhum, e a tela de publicar a W43 mostrava "sem token do GitHub" (o aviso agora diz onde colar: `publicar.SEM_TOKEN`).
  Depois, o ambiente e o `.env` do Nexus; no PC, o login do `gh` da máquina (`gh auth token`). Nunca é impresso. O
  mesmo token serve ao Quadro (semana em curso) e ao arquivo dos motivos.
- **Testar sem publicar:** a tela de confirmação lê o repositório de verdade (só GET). A cópia de conferência do
  Claude troca a sessão do GitHub por uma que recusa gravar. Testes: `tests/test_pcm_publicar.py` (GitHub falso).
- **OS 14331 (W42, 09/10):** 4 corretivas "Teste de comando remoto" de 6 h cada (a duração estimada no Fracttal; o
  total de horas da OS é 1,5 h por tarefa) que o motor forçou numa quarta da PR Norte 01: 24,5 h. O conserto é na
  origem (a duração no Fracttal) ou fixar as tarefas em dias diferentes nas Observações; a conferência aponta a OS.

## Quadro da semana (`quadro.py`, `templates/pcm/quadro.html` e `reprogramar.html`, `static/pcm-quadro.js`; 09/10/2026)

Levi: "Eles tem essa visão [...] no site de PCM, gostaria que tenhamos uma visão dessa no Nexus também e consigamos
reprogramar tarefas que nem na imagem 1". É o quadro da aba Semana do painel do PCM (`novo.html`: `vSemana`, `cardHTML`,
`abrirDet`, a fila `rp*`), com as mesmas contas: colunas pelos dias que a semana tem, contagem e horas do conjunto
FILTRADO, cartões na ordem do relógio (40 por coluna no HTML, 4 à vista com a rolagem da coluna; "mostrar todas" põe
`todos=1`), turno pela hora de início (manhã 07–12, tarde 12–17, noite 17–07), "Nª sem" pelo campo de vezes, trajetória
da tarefa pelas semanas do arquivo (OS + 60 caracteres da tarefa; vale a última da semana, como o `Map` do painel).
Filtros: equipe, responsável, cliente, tipo, situação e turno, cada um com **mais de uma opção** (`quadro.varios`: a URL
repete o nome, `tipo=MPA&tipo=MPM`, e por dentro vira "MPA|MPM"), em cascata (seção acima), mais a busca. O gestor de
contrato que entra pelo Fracttal já vem filtrado nele
(quando o nome casa com a coluna Responsável). Semanas: as do `banco_dados.json` e os rascunhos do Nexus (a rodada mais recente de cada semana que
ainda não começou e não foi ao App; `?rodada=` abre qualquer rodada, também as de prova).

- **O topo, os filtros e o cartão** (Levi, 27/10/2026, num protótipo em quatro rodadas; CSS no fim do `pcm.css`):
  - os textos longos (de onde lê, o que reprogramar faz, a semana do PCM, "criadas após o plano"; no bloco das
    reprogramações, o que o arquivo é e quando vale) estão na **exclamação amarela da Segurança** (`hseq/_legenda.html`,
    `aviso`; a página carrega o `hseq.css`): "quero o mesmo para ocultar esse texto enorme". O erro de leitura segue à vista;
  - os **filtros** estão no **modelo A do Histórico de OS** desde 16/11/2026 (Levi: "Quadro da semana quero os filtros no
    mesmo padrão de qualidade e funcionalidades do filtro de Histórico de OS > OS Creator!"): a barra de uma linha (a
    busca, o botão Filtros com a contagem dos aplicados e as Reprogramações), as etiquetas do que está aplicado (o × é o
    endereço sem aquele filtro; "Limpar tudo" volta à semana sem filtro nem busca) e o painel com os seis campos em duas
    colunas e o rodapé Limpar · "N alterações" · Aplicar. Nada filtra antes do Aplicar; fechar sem aplicar (Esc, clique
    fora, o botão de novo, o × da folha) descarta; o Enter na busca manda o que está aplicado. Toda lista é digitável
    (sem acento nem caixa, setas, Enter marca; Esc fecha a lista e o seguinte, o painel); abaixo de 640 px o painel é
    uma folha de baixo para cima. **A cascata é recontada na página enquanto se marca** (`quadro.painel_filtros`: as
    linhas da semana com a busca aplicada, em números, no `#qf_dados`; o `static/pcm-quadro-filtros.js` conta cada opção
    pelos OUTROS campos, a FAMA à parte); a página traz todas as opções da busca e esconde as que a cascata tira. O
    script é usado também pela tela Performance › ETMs (03/12/2026, o Quadro e a Lista dos casos rodam o mesmo arquivo),
    que manda no `#qf_dados` a chave opcional `padrao` (`{campo: [valores]}`: o que vale na cascata num campo sem
    marca; a Lista das ETMs esconde o Descartado assim). O PCM não a manda; **quem mexer no script preserva a chave**
    (`tests/test_performance_etm_casos_tela.py` e os `test_pcm_quadro*`). O
    `os_busca.js` do OS Creator não é carregado: viraria campo de busca todo `<select>` da página (a janela da OS).
    Cores do Nexus, como a Gestão PCM (o verde é a ação e o escolhido), não o preto, azul e lima do OS Creator;
  - o **cartão** tem altura fixa (112 px): a OS e a situação; o tipo com o "Reprog." e o motivo (cortado em "…", inteiro
    no `title`); a usina numa linha; o título em até duas; o pé (hora, turno, horas, Nª sem). O texto é 20% menor que o de
    antes de 27/10, e os números do topo de cada dia saíram da fonte de título para a do texto, em negrito, 30% menores;
  - cada **coluna mostra 4 OS** ("limite em 4 OSs por coluna") e rola sozinha, com a barra fina do Nexus.
  Provar: `tests/test_pcm_quadro_filtros_varios.py` (os vários valores no `filtrar`, nas pendentes, nas opções e no
  `_ctx_quadro`, e a tela com a exclamação), `tests/test_pcm_quadro_filtros_painel.py` (o modelo A: as contas do
  `painel_filtros`, o HTML, o CSS e o comportamento no node pelo DOM de mentira do Histórico, `historico_pagina_falsa.js`
  com o `script_js`) e a tela numa cópia de prova (1366 e 375 px, escuro e claro).
- **A janela da OS** (Levi, 18/10/2026; `tests/test_pcm_quadro_janela_js.py` a abre no node): os cartões do topo são
  Tipo, Situação, Criticidade, Semanas na fila e Reprogramada (a seção "Situação da OS" de baixo saiu, e com ela o
  Status da OS, Em paralelo, Termografia, Origem e Etiqueta); Onde e Quem lado a lado e o Quando embaixo (o dia da
  semana com a data entre parênteses: "Terça (13/10)"); o motivo tem o título "Técnico não consegue fazer?", sem o
  "Sem motivo.", e o botão "Salvar motivo". A lista de motivos é como a do Fora da programação: só o nome (saiu o
  "(tira da programação)" do lado), o campo na cor do escolhido (vermelho tira, laranja não) e, quando tira, a linha
  "Tira a tarefa da programação." embaixo. As colunas dos cartões seguem o conteúdo (`repeat(5,auto)`): com cinco
  iguais, REPROGRAMADA passava da borda na janela de 580 px.

- **A semana do PCM vai do sábado 00:00 à sexta** (o processo, Levi com o programador do PCM: a programação nasce na quinta;
  supervisor e gestor de contrato olham e passam ao PCM; o PCM altera; no fim da sexta ela é gerada de novo e substitui;
  "o ideal é que inicie da meia-noite de sábado e finalize na sexta"). **Criadas após o plano** = OS com `dataCriacao`
  do sábado antes da segunda até a sexta (a data basta: o arquivo traz a hora de Brasília sem fuso; as criações se
  concentram das 8h às 17h). O painel corta na DATA da geração ou na sexta anterior, e contava a OS da sexta, que a
  geração da sexta já levou: W41 pelo painel 81/104/126/125/249 por dia, pelo sábado 46/84/112/111/180 (533).
- **Reprogramar = linha de observação**, a do `rpLinha` do painel (contrato com o motor e com o robô do PCM):
  `OS; não` (sempre a OS inteira), `OS; sem: nome da tarefa` (só aquela tarefa sai da semana; abaixo),
  `OS; dia[; ; turno]` (a OS inteira), `OS; dia; SIGLA; turno; só: equipamento` (MPA, MPS, MPT, MPM, MPQ e Handover: o
  nome do equipamento depois do último " - "), `OS; dia; nome da tarefa; turno` (as outras: o nome até a 1ª vírgula).
  Só segunda a sexta: o motor e o robô não entendem sábado (o painel oferece, e a linha volta "dia não reconhecido").
  `static/pcm-quadro.js` monta a mesma linha para mostrar na fila; o teste roda as duas (node) com os mesmos casos.
- **Tirar da semana = a TAREFA, não a OS** (Levi, 15/10/2026, urgente: "quando o PCM tenta tirar da semana uma tarefa
  aparece uma notificação de tirar todas as tarefas da OS, isso não pode acontecer"). O botão gravava sempre
  `OS; não`, copiado do painel do PCM (lá também só sai a OS inteira; "para tirar só uma parte usa-se sem:", que o
  PCM nunca usou nos dois arquivos). Agora vale o que está no **"O que"** da janela: a tarefa (o padrão é a do cartão)
  vira `OS; sem: nome da tarefa` (o nome até a 1ª vírgula: a vírgula separa palavras no `sem:`); "a OS inteira"
  continua `OS; não`; a OS com uma tarefa só na semana também sai pelo `não`. A confirmação diz o que sai e o que fica.
  **A SUBTAREFA: a tarefa num ativo** (19/10/2026; o programador do PCM tirou UM inversor da OS 16739 e a confirmação
  disse que saíam os 15: "parece que está puxando pelo nome"). Só pelo nome, o `sem:` e o "Mover" levavam todas as
  linhas de mesmo nome (W43: 138 OS + nome em mais de um ativo; a linha `16739; ter; ... Inversor` empilhou os 15 na
  terça até "31:27"). O `banco_dados.json` não traz o id da subtarefa do Fracttal; a identidade dela é OS + código do
  ativo + tarefa, a mesma do STEP A2 do robô e do `fonte_bd_api`. A palavra pode ser `nome @ CÓDIGO`
  (`16739; sem: [GreenYellow] - MPT - Inversor @ MCB100-INVR2.7`, `16739; qua; ... Inversor @ MCB100-INVR2.6; tarde`,
  `só: Inversor @ CÓDIGO`): casa só a linha com aquele código (exato, sem caixa) cujo nome contém o nome; sem `@`, o
  nome como sempre. Quem casa: `_casa_tarefa` no robô (STEP A2, A3 exclusões, pins e pendentes) e no motor
  (`_tarefa_excluida`, `_tarefa_matches_pin`, o "só:" do modo A), e `geracao.casa_tarefa` no `aplicar_sem`; o
  `test_subtarefa_o_motor_e_o_nexus_casam_igual` prende o motor e o Nexus. A janela da OS oferece no **"O que"** a
  subtarefa do cartão (o padrão), cada subtarefa, a tarefa "em todos os N ativos" (pelo nome, com o aviso das de nome
  parecido) e a OS inteira; `oss` leva os ativos de cada tarefa (`cods`), e a OS com uma tarefa só em vários ativos
  também ganha o "O que" (antes o "Tirar da semana" dela virava `não`). A fila manda o `codigo` e o servidor confere
  que a tarefa da SEMANA está naquele ativo. A mescla: subtarefas são alvos próprios; a que volta para um dia sai do
  `sem:` sozinha; se o `sem:` tirava a tarefa em todos os ativos e UMA volta, ele vira uma subtarefa por ativo que
  continua fora (`tarefas_por_os` da semana). Prova no robô (planilha real da W43, OS 15968 com 12 QGBTs): só o QGBT1
  saiu (o QGBT10 a 12 ficaram) e só o QGBT2 foi para a quarta; as linhas só por nome deram a planilha idêntica, célula a
  célula, à do robô de antes, e o robô de antes ignora o `@` (não casa nada): sobe primeiro o robô, depois o Nexus.
  Quem aplica: **semana em curso**, o robô (`atualizacao_semanal`, STEP A3) apaga as linhas da tarefa (agenda e
  `_Pendentes`), em qualquer OS, e não reposiciona nada (a linha não tem dia nem turno); e desde o `bd4f673` (15/10) o
  passo A2 dele não reinclui a tarefa tirada (nem a OS do `não`) como OS nova (seção "Horas por tarefa e zeladoria no
  motor"). **Semana que o Nexus gera**, o
  motor (`programacao_v7`) só aplica o `sem:` nas OS de plano (modo A: a tarefa nem é programada) e, como toda linha da
  OS vira "pin", a OS entra na semana e o resto dela ganha prioridade na fila da usina; na OS comum (modo B) ele ignora
  o `sem:` e programa a tarefa. Por isso a rodada roda o `geracao.aplicar_sem` depois do motor: a mesma exclusão do
  robô na planilha gerada (na OS comum fica o horário vazio na agenda; falhar ali derruba a rodada, para não publicar
  a semana com a tarefa que o PCM tirou). A tela Gerar mostra a linha em "OS com dia fixo", coluna "Tirar as tarefas
  com". Prova de 15/10 com o código REAL do PCM (os parsers do robô e do motor tirados do repositório pelo `ast`) e a
  `Programação Semana 42.xlsx` real numa cópia: `15067; sem: [Grid Co.] - MPM - QGBT, [Grid Co.] - MPM - Tracker` →
  o robô tira as duas e não move nada; o motor (modo A) tira QGBT ×3 e Tracker ×1; o `aplicar_sem` apagou 4 linhas, só
  da 15067 (1.986 → 1.982). Testes: `test_mescla_tirar_uma_tarefa`, `test_fila_tirar_uma_tarefa`,
  `test_tela_quadro_tira_uma_tarefa_da_semana_em_curso` e, no `test_pcm_geracao.py`,
  `test_sem_das_observacoes_tira_a_tarefa_da_planilha_gerada` e `test_rodada_aplica_o_sem_das_observacoes`.
- **A fila** fica no navegador (localStorage, por semana), como no painel. Ao gravar, a página manda só {os, tarefa,
  dia, turno}; o servidor refaz a linha com a tarefa e o tipo da SEMANA (`linhas_da_fila`): OS ou tarefa que a semana
  não tem, dia ou turno inválido barram a gravação inteira (nenhum texto livre chega ao arquivo do motor).
- **Para onde vai** (`destino`): semana em curso (de segunda a sexta dela) -> `Observacoes_Semana_Atual.txt` do
  repositório do PCM, que o robô aplica na rodada seguinte (reposiciona e empurra as conflitantes, tira a OS, puxa das
  pendentes); semana que o Nexus gera e ainda não começou (rascunho, ou com rodada do Nexus) -> as observações da semana
  no Nexus (Observações, na tela Gerar), que valem na próxima geração; semana gerada no PC do PCM (a W42) -> só "Copiar
  tudo", para o painel do PCM; semana que acabou -> só ver.
- **A mescla** (`mesclar`): a linha nova substitui a do MESMO alvo (OS, tarefas e "só:"); `OS; não` tira todas as
  linhas da OS; a OS inteira num dia tira as linhas por tarefa dela e o `sem:`; a linha por tarefa tira o `não` e, do
  `sem:`, a tarefa que ela põe de volta num dia (pelo "só:" na OS de plano, pelo nome na comum). O `OS; sem:` não mexe
  nas outras linhas da OS nem no `não`: junta as tarefas tiradas da OS numa linha só, a última da OS, levando o `sem:`
  escrito à mão numa linha de dia (o motor guarda só o `sem:` da ÚLTIMA linha da OS que tem um; o robô soma todos).
  A fila que volta da página já sai mesclada (`linhas_da_fila`), e na página a OS inteira apaga da fila o que havia
  por tarefa dela. O resto do texto fica igual e na mesma ordem.
- **O arquivo da semana em curso** vale para qualquer semana que estiver em curso: linha da semana passada se aplicaria
  à nova. O Nexus escreve a semana no cabeçalho (`# Semana 2026-W42: ...`); cabeçalho de outra semana = o que estava lá
  sai. Sem cabeçalho (gravado pelo painel do PCM): fica, a não ser que a pessoa marque para apagar. Em 09/10 ele tinha
  3 linhas `OS; não` do painel, sem semana.
- **Gravar é do PCM** (`telas.pode_programar`: administrador ou quem é do setor PCM, desde 16/10/2026); os outros
  montam a fila e copiam para mandar ao PCM ("passa para o PCM").
  A semana em curso passa por `reprogramar.html` (o que entra, o que o arquivo tem, como fica) e grava com o sha que a
  pessoa conferiu (mudou no meio: não grava, 409), relê e confere o sha256. O commit não leva e-mail (repositório
  público). Quem gravou o quê: `reprogramacoes.jsonl` na pasta de trabalho, À VISTA DE TODOS (só gravar é do PCM):
  na semana em curso, em "Quem gravou nesta semana", dentro do bloco abaixo; nas outras, em "Já gravadas para esta
  semana", cada uma com o lugar onde foi parar.
- **Desvio `volta_equipe`** (30/11/2026; Levi: gravar a fila na Minha equipe volta para ela): o formulário da janela (`_quadro_janela.html`) pode levar `volta_equipe` (nome do responsável; `telas._volta_equipe` limpa: sem quebra de linha, até 160). Com ele, `quadro_reprogramar` redireciona o "salvo" e o "aplicado" para `/t/campo/responsaveis/equipe?responsavel=...&semana=...[&rodada=][&equipe=][&q=]&feito=...&n=...` (`_url_da_equipe`: caminho fixo, só a query muda) e `reprogramar.html` leva o campo adiante; os erros (400/409/502) seguem nas telas do PCM. A volta leva a MESMA semana e os filtros que a Minha equipe tem (`equipe`, `q`; o tipo e os outros não): revisão final de 30/11/2026, só com o responsável a página voltava na semana padrão, a frase "N linhas gravadas nas observações da ..." dizia a semana errada e o `D.feito` limpava a fila de outra semana. Na semana em curso, a confirmação (`reprogramar.html`) leva a equipe e a busca adiante (`filtros_volta`, `f_*`) e o Voltar dela é "Voltar à Minha equipe" (`url_volta`). Sem o campo, tudo como antes (o "Voltar ao quadro" e a volta sem os filtros depois da confirmação). Prova: `tests/test_pcm_reprogramar_volta_30_11.py`.
- **Reprogramações da semana em curso** (19/10/2026; o programador do PCM: "eu não achei isso da reprogramação", "ainda
  tá meio que fantasma pra mim, sem poder editar"). A fila só ACRESCENTA linhas; o bloco `#reprogramacoes`, no fim do
  Quadro da semana em curso (no lugar de "Já gravadas"; Levi escolheu "Dentro do Quadro" entre página própria, bloco e
  item de menu), mostra o `Observacoes_Semana_Atual.txt` INTEIRO, cada linha editável e removível, e o botão
  "Reprogramações da semana em curso" no topo do Quadro leva a ele. O bloco vem depois da página
  (`/t/pcm/quadro/reprogramacoes?parte=1`, `static/pcm-reprogramacoes.js`): ler o GitHub (até 60 s) não atrasa o
  Quadro. Cada linha mostra o que faz em palavras e a usina, pela semana (`quadro.descrever`), e avisa a OS que a semana
  não tem. Gravar (`quadro.regravar_semana_em_curso`, POST no mesmo endereço) é de `pode_programar`, só de segunda a
  sexta da semana publicada no App (`telas._semana_em_curso`, a regra do `destino`), com o "Confirmo", o sha que a
  pessoa viu (mudou: 409), relê e confere o sha256; grava o arquivo como ficou na tela, com o cabeçalho da semana em
  curso (cabeçalho de outra semana ou sem cabeçalho: o bloco avisa antes). Barra a gravação inteira
  (`quadro.problemas_das_linhas`): a linha que o robô não entende (texto livre, `@usina`, sábado, turno errado, sem dia
  nem "não" nem "sem:", mais de 300 caracteres), a repetida e a que outra da mesma OS, mais abaixo, anula pela regra do
  `mesclar` (o motor e o robô leriam cada um de um jeito); duas `sem:` da mesma OS vão numa linha só. Barrada, o Quadro
  volta com o bloco aberto, o que a pessoa escreveu e o problema de cada linha. **Tirar uma linha desfaz o que ela
  fazia na rodada seguinte**: o robô refaz a semana a cada rodada a partir da planilha publicada (o `semanal.yml` só
  commita o `banco_dados.json`; a planilha só muda pela publicação) e aplica o arquivo inteiro de novo. Até 19/10 o
  bloco dizia o contrário. No
  registro, `acao: "edicao"` com o que entrou ou mudou e o que saiu.
- **Arrastar o cartão para outro dia** (Levi, 30/11/2026: "a pessoa arrasta, já vai preencher o dia e a pessoa só preenche o turno"): o cartão tem `draggable` e a coluna `data-dia`; soltar numa coluna abre a janela da OS com o Reprogramar já no dia escolhido e o foco no turno (`abrir(i, origem, {dia})`). Só vale segunda a sexta, os `D.dias` do `#q-dados` (o motor e o robô não entendem fim de semana: sábado/domingo mostram o aviso e nada abre); na semana só de consulta (`D.destino` vazio, a que já acabou: a janela não tem o bloco Reprogramar) soltar avisa "Esta semana é só para consulta: reprogramar não vale aqui." e nada abre (revisão final de 30/11/2026: abria a janela calada); soltar no mesmo dia não faz nada; o cartão FAMA não arrasta. A regra é `QuadroLinha.diaDoArrasto` (pura, no `pcm-quadro.js`), provada no node por `tests/test_pcm_quadro_arrastar_30_11.py`; a coluna-alvo ganha `q-col--alvo`. O teclado não mudou (Enter abre a janela). A mesma página do Minha equipe usa o mesmo JS.
- **A pendente arrastável (só na Minha equipe, 01/12/2026):** o elemento `[data-pend]` com `draggable="true"` (o cartão cinza do "Não couberam na semana" da Minha equipe; Levi: "se o supervisor quiser, ele consegue incluir na semana") se arrasta para um dia pelo mesmo drop do kanban (`arrastando.pend`) e entra direto na FILA com o turno do motor (`inserirPend`: `inserir(os, tarefa, dia, "", código)`, o mesmo aviso do Inserir da pendente; nada grava sem o Gravar). Aqui no Quadro a linha da pendente não tem `draggable` e nada muda; o Inserir dela chama o mesmo `inserirPend`. Detalhe em `nexus/torres/campo/CLAUDE.md` (Minha equipe, item 9).
- **Onde o PCM vê a reprogramação** (Levi, 09/10: "Onde o PCM tem essa informação?", sobre a frase "vira linha de
  observação, que só o PCM grava"): a frase da fonte do quadro diz o lugar pelo nome, conforme a semana. Semana em
  curso: o `Observacoes_Semana_Atual.txt` do repositório do PCM (o robô aplica). Semana que o Nexus gera: as
  observações da semana no Nexus (Gerar a semana, Observações, com link). No painel do PCM a fila é só do navegador: vira
  texto que o PCM cola no painel do PC, que grava os arquivos de observação da pasta do PC e os manda ao repositório
  (`publicar_observacoes_github.py`) **sem ler o que está lá**: publicar ajustes pelo PC depois que o Nexus gravou apaga
  as linhas do Nexus (a confirmação avisa). Com o Nexus gravando, os ajustes saem só do Nexus.
- **Peso da página** (09/10, W41 real): 339 KB e ~160 ms com 200 cartões; as pendentes (1.697 na W41) vêm linha a linha
  só filtradas (até 150) ou a pedido (`pend=1`, 1,4 MB): os seletores de dia e turno saem de um `<template>` clonado pelo
  JS, e a lista de tarefas de cada OS vai uma vez em `oss` (antes, em cada cartão: 4,4 MB).
- **Em pedaços (30/11/2026, para a Minha equipe; Levi: "vai estar escrito ali qual é a equipe"):** o kanban e o `cartao_fama`
  moram em `templates/pcm/_quadro_kanban.html` (usa `q`, `url_todos` e, opcionais, `mostrar_equipe`, `me_notas_por_dia` e `so_leitura`, a Programação do técnico, sem arrastar nem reprogramar); a fila de reprogramação,
  a janela da OS e o aviso, em `_quadro_janela.html` (usa `destino`, `pode`, `sem`, `rodada`, `filtros`, `raiz` e, opcional,
  `volta_equipe`, que vira um `hidden` no formulário da fila). O `quadro.html` só os inclui: o Quadro do PCM renderiza igual.
  O cartão de `montar` leva `uid`/`tid` (as chaves `_uid`/`_tid` que a Minha equipe põe na linha; vazias no PCM), `eq` (a
  equipe, `cluster`) e `tec` (o técnico, `resp_os`); o HTML ganha `data-dia` na coluna e `draggable`, `data-usina-id` e
  `data-tec-id` no cartão (não no da FAMA), e a linha `q-c-eq` só com `mostrar_equipe`. Prova:
  `tests/test_pcm_quadro_pedacos_30_11.py`. Desde 02/12/2026 o topo de cada coluna tem um `{% if me_notas_por_dia %}`:
  as Anotações do responsável da Minha equipe (o cartão de nota, `campo/_minha_equipe_notas_cartao.html`, sem
  `data-cartao` nem `draggable`); só a Minha equipe define a variável, e o Quadro do PCM renderiza igual
  (`test_o_quadro_do_pcm_nao_ganha_notas` em `tests/test_campo_minha_equipe_notas_01_12.py`). Desde 11/12/2026 (a Minha
  equipe filtra no navegador, sem recarregar): o cartão e a pendente de `montar` levam a linha em `_r` (o template não a
  lê; a Minha equipe tira dela a marca do filtro), e o kanban tem um `{% if me_filtro_local %}` (SÓ a Minha equipe o
  define): o cartão ganha `data-me-f`, `data-equipe`, `data-busca`, `data-h`, `data-nova` e o `hidden` do que não passa,
  a frase de vazio e o "+N não exibidas" ficam sempre na coluna (escondidos quando não valem). No Quadro do PCM o HTML é
  o de antes. Detalhe em `nexus/torres/campo/CLAUDE.md`, "Os filtros no navegador". Desde 11/12/2026 (a página leve da
  Minha equipe; a do responsável de mais usinas tinha ido a 1,8 MB) há também o `{% if me_leve %}` (SÓ a página leve o
  define): o cartão sai sem o `title` igual ao texto, o `aria-label`, o `draggable`/`role`/`tabindex`, o selo de motivo
  vazio e o `data-busca` que o navegador refaz. E o `pcm-quadro.js` ganhou, sem mudar nada no Quadro: o `#q-dados` em
  colunas (`QuadroLinha.itensDe`; o do Quadro, a lista de sempre, passa direto), o selo de motivo criado quando falta
  (`pintarMotivos`) e o `window.QuadroPagina` (`item`, `ligarPendentes`: os cartões do "Não couberam" que chegam depois,
  com os itens deles). O Quadro do PCM sai byte a byte igual (fora o código aleatório de cada pedido). Detalhe em
  `nexus/torres/campo/CLAUDE.md`, "A página leve e o pedaço".
- **Os números com a unidade (01/12/2026, rodada 4 da Minha equipe; Levi: "E esse 28 é o quê? [...] 9 criadas após o
  plano, 9 o quê? OS, tarefas [...] bota tarefas ali no mesmo tamanho de fonte do horas programadas, do lado [...] E
  branco"):** no cabeçalho do dia, o número segue grande e a unidade vai ao lado (`<b class="gc-num">N</b> <span
  class="q-col-un">tarefa(s)</span>`; o `.q-col-un` tem a fonte do `.q-col-h`, 12 px, e a cor `--tinta`); "N tarefa(s)
  criada(s) após o plano"; o `title` da barra de carga no singular; "+N tarefa(s) não exibida(s) · mostrar todas". É o
  `_quadro_kanban.html`, então vale no Quadro do PCM também. Prova: `tests/test_campo_minha_equipe_rodada4_01_12.py`.
- **O recorte da Minha equipe** (30/11/2026; Levi: o kanban do Quadro "só as usinas dele"): `_ctx_quadro(cfg, args,
  erro=None, recorte=None)`. `recorte(sem) -> sem` roda logo depois do `_tipo_do_fracttal`, antes de qualquer conta, e os
  filtros do Quadro (`equipe=`, a busca...) valem por cima. Com ele: o filtro do gestor que entrou não entra (a página já é
  de um responsável) e as OS da FAMA ficam fora (o cartão da FAMA não traz a usina do cadastro até o Quadro; com elas,
  apareceriam as das usinas de outros) e o tipo do Fracttal sai da cópia da Gestão PCM na memória
  (`_tipo_do_fracttal(..., sem_esperar=True)` -> `fonte.ler_gestao_sem_esperar`; sem cópia, o tipo da planilha): a
  Minha equipe é porta de entrada e não espera os 14,9 MB do GitHub (até 30 s, o caso de 16/11/2026; revisão final de
  30/11/2026). Sem `recorte`, nada muda (o Quadro e Tarefas e OS esperam o `ler_gestao`, como sempre): os mesmos
  `q["total"]` e `q["horas"]` de antes (6 e "9 h" no fixture da semana em curso). Quem usa:
  `nexus/torres/campo/minha_equipe_tela.py`. Prova: `tests/test_campo_minha_equipe_30_11.py::test_o_quadro_do_pcm_nao_mudou`
  e `::test_a_minha_equipe_nao_espera_a_gestao_pcm`.
- **Provar:** `tests/test_pcm_quadro.py` (60 testes; 24 mutações em 09/10 e mais 12 no tirar tarefa em 15/10, todas
  pegas; o `aplicar_sem` está no `test_pcm_geracao.py`). Ver a tela: a cópia de conferência do
  Claude, com o armazém do PCM numa CÓPIA (`NEXUS_PCM_TRABALHO` no `app.config`: não é chave do `.env`, e sem isso ela
  lia o armazém real) e o GitHub que recusa gravar. Nunca testar clicando em Aplicar na semana em curso.

## O Quadro Por cluster (`quadro_cluster.py`, `templates/pcm/_quadro_cluster.html`, `static/pcm-quadro-cluster.js`; 01/01/2027)

Pedido do PCM: o plano por cluster que o programador montava à mão para um cliente, dentro do Nexus, ao lado de Filtros,
para o supervisor revisar a semana da equipe na sexta (a versão 1) e a programação sair já revista (a versão 2), com o que
faltava no dele: manhã, tarde e noite. Levi, 02/01/2027: "bota tanto para visão do cliente quanto da visão de programação
semanal e visão do responsável"; "tente deixar o máximo parecido com a versão original possível com adaptações".

- **Onde:** o seletor Semana | Por cluster no Quadro, na Minha equipe (`nexus/torres/campo/CLAUDE.md`) e no Quadro do
  cliente (`campo/versao_cliente.por_cluster`, outra conta e outro template: nada do JSON daqui chega ao cliente). A
  escolha fica na sessão, uma chave por tela (`telas._ver_do_quadro`: `quadro_ver`, `equipe_ver`, `cliente_ver`); o padrão
  é Semana.
- **A conta (`montar`):** um cartão é uma ATIVIDADE (equipe, usina, dia, turno, nome sem o ativo, nível), com as tarefas
  e as OS dentro. Níveis: P0 afeta a geração ou a proteção, P1 corretiva sem efeito direto, P2 preventiva, P3 handover,
  coleta e apoio (`nivel`, pela palavra da tarefa e o código do ativo; os textos da legenda em `NIVEIS`). A usina crítica
  soma o peso do RPN das P0 (o das P1 vale metade). As horas do dia são as da equipe INTEIRA, com ou sem filtro
  (`outros`), contra os limites do motor (`LIMITES`): senão o filtro diria que sobra tempo.
- **Mover é a mesma fila do Quadro** (`QuadroPagina`, o dock e o Gravar de sempre): o cartão vira as linhas que levam
  aquelas tarefas e só elas (`alvos`: a OS inteira, a tarefa em todos os ativos ou ativo por ativo). Só muda dentro do
  cluster; a finalizada não muda; dia fechado (feriado, sem programação, folga do responsável) recusa dizendo o motivo.
- **A ordem dentro do turno** a gramática das observações não tem: vai à parte, `insumos.salvar_ordem` (por semana, no
  estado do PCM) → `Ordem_Semana.json` na pasta da rodada, também na do PC → `quadro_cluster.aplicar_ordem` reescreve as
  horas do turno na planilha que o motor gerou. A lista que não cabe no turno fica como o motor deixou e a tela diz qual;
  falhar aqui não derruba a rodada. **Só vale na semana que o Nexus ainda vai gerar** (`destino.id == "nexus"`): o arquivo
  da semana em curso do robô do PCM só tem dia e turno.
- **O turno no motor** mudou junto: `motor/README.md`, "O turno fixado pelo PCM".
- **"Estamos de acordo", a observação do cluster e o resumo do combinado** ficam no navegador de quem revisa
  (`nexus.pcm.revisao.<semana>`), como no original: o resumo é um texto para copiar e mandar ao PCM. O que vale na geração
  é só o que foi gravado.
- **Peso:** os itens da janela da OS não vão na página (seria mais de 1 MB com a semana toda à vista): `GET /quadro/os`
  entrega os de uma OS. Medido em 02/01/2027 com a W53 (60 clusters, 1.343 tarefas): 465 KB e 0,35 s, contra 412 KB da
  Semana.
- **Provar:** `tests/test_pcm_quadro_cluster.py`, `test_pcm_quadro_cluster_js.py` (as contas do JS no node),
  `test_pcm_motor_turno_01_01.py` e `test_quadro_cluster_responsavel_e_cliente.py`.

## OS da FAMA no Quadro e no programador (parte B) (`fama_os.py`, `fama_quadro.py`, `fama_motor.py`; 11/11/2026)

Levi, 11/11/2026: o cliente cria a OS na FAMA, ela aparece para o programador automático e cai no App de Campo; as
retroativas abertas também entram ("a ideia é não ficarmos criando e editando e sim acompanhando"). A **fase 1 é
sombra**: a FAMA aparece no Quadro e nada muda no campo nem na programação oficial. A **fase 2 está LIGADA desde
13/11/2026** (Levi: "fama tem que entrar no programador também [...] O PCM precisa tratar a FAMA como ele trata os outros.
Então, regra que tem em um tem que ter em outro"): o `config.carregar_config` liga a `NEXUS_FAMA_PROGRAMA` por padrão onde
a FAMA é lida (a `NEXUS_FAMA_CHAVE` está na máquina, o servidor; o .env do servidor é da T.I., por isso o padrão mora no
código), e `0` desliga. No mesmo dia: a equipe da OS é a do cadastro, com qualquer nome (as usinas da Faro têm equipes
locais, e 208 das 264 OS ficavam fora por "sem equipe"); roçada e limpeza de módulos são Zeladoria, como no Fracttal; a
preventiva leva a sigla que o título diz (`fama_motor.sigla`: "mensal" = MPM, "anual" = MPA...), para a regra da vencida
ser a mesma; e o motor deixou de forçar a corretiva acima dos 70% (`motor/README.md`, 13/11), para as duas fontes. **O
App:** até ele estar pronto para a OS da FAMA (`NEXUS_FAMA_APP=1`, `fama_motor.vai_ao_app`), a semana vai ao App sem
elas (`publicar.sem_as_os_da_fama`: saem as linhas FAMA-<id>, o número substituto que tenha escapado e a aba da equipe
que só tinha FAMA; a publicação diz quantas, `fama_fora_do_app`) e a preventiva do Fracttal das usinas da FAMA FICA
(revisão de 13/11: tirá-la deixaria o campo sem preventiva nenhuma ali; o status guarda `vai_ao_app`, e o Publicar barra
a rodada gerada num modo e publicada no outro: "gere de novo"; a rodada sem a marca, gerada entre o `d04eb47d` e a
correção, tirou a preventiva e vale como gerada "no App"; só barra se tirou alguma: a W47 das 05:20 de 13/11 tirou 0). A rodada guarda a programação inteira, e o Quadro a
mostra (`fama_quadro.plano_publicado`: o dia, a equipe e a hora do programador; a que ele não programou fica no bloco da
segunda, "Não coube" ou "Não programada"; a equipe do cadastro vai escrita como o motor escreve, `_equipe_como_o_motor`).
No App de Campo (v353, 13/11) a fila do técnico é pessoal: a OS da FAMA aparece para quem EXECUTA a usina nas
atribuições do Nexus (Técnicos por usina), casada pelo nome da usina no Fracttal; a "Equipe" só vale na visão de equipe.
Antes de ligar a `NEXUS_FAMA_APP`: os técnicos das usinas da FAMA com o "executa" no Nexus. A leitura da FAMA, o livro
`nexus_os_fama · fato_os_fama` e o de-para em Ligações são da parte A (`nexus/dados/fama.py`).

- **A porta única:** o PCM só recebe as OS da FAMA por `fama_os._linhas_fama(config)`, que lê o livro pelo
  `fama.ler_banco` e devolve um `Lido`: todas as linhas do fato (qualquer situação), cada uma com `fama_os_id`,
  `usina_id`, `status`, `tipo`, `severidade`, `data_id_prevista`, `data_id_criacao` e o `titulo`, e o `gerado_em` da aba
  `atualizacao` (o batimento da carga, ao menos um por dia). Só o TÍTULO das OS abertas e em andamento é decifrado, em
  memória; a descrição nunca (uma cifra quebrada nela apagava o título, revisão de 11/11/2026). Sem o livro no banco
  (antes da 1ª leitura do servidor), nenhuma linha e nenhum batimento; no teste, `NEXUS_FAMA_LINHAS_TESTE`,
  `NEXUS_FAMA_GERADO_EM_TESTE` e, para as usinas, `NEXUS_FAMA_CADASTRO_TESTE`. A usina de cada OS sai do cadastro do banco
  (`fama_os.cadastro_das_usinas`: o nome do Fracttal pelo de-para "Fracttal · Classificação 1", o cliente, a equipe e o
  gestor de contrato, decifrado da ficha da pessoa).
- **O frescor:** mais de `fama_os.FRESCOR_H` (26 h) sem batimento é a leitura da FAMA parada (`fama_os.velho`; sem
  batimento, também). O Quadro diz "livro da FAMA gravado em DD/MM HH:MM": a última gravação do livro, não a última
  leitura (o servidor lê a FAMA de 10 em 10 minutos e só regrava o livro quando a FAMA muda ou uma vez por dia; o
  Quadro relê o livro inteiro de 10 em 10 minutos também, `fama_quadro.COMPLETA_S`; o "!" diz isso;
  o "lidas em" de antes parecia a FAMA sem leitura havia horas, re-revisão de 11/11/2026). Parada, o Quadro avisa "A
  leitura da FAMA parou: o que aparece pode estar velho"; a rodada sai sem a FAMA (abaixo).
- **Por que a FAMA não passa pelo motor na fase 1:** ocuparia as horas das equipes, e a semana oficial do Fracttal mudaria
  mesmo sem publicar.
- **A velocidade:** o pedido do Quadro NUNCA lê o banco (revisão de 11/11/2026: o livro tem ~4.700 linhas em páginas). As
  OS e o cadastro ficam numa cópia em memória, servida na hora (`fama_quadro.ler`); vencida (2 min), a visita seguinte a
  renova por trás, uma renovação de cada vez (o voo único: a marca "rodando", posta e tirada dentro da trava, como o
  `_RENOVANDO` da `campo/visao.py`; pelo `is_alive()` da thread, duas visitas na mesma expiração abriam duas), e recebe
  a cópia de antes. A renovação confere antes o `updated_at` do livro (o `livros.atualizado_em`): se não mudou (sem o
  livro no banco, None igual a None), a cópia fica sem reler as páginas (de 10 em 10 minutos ela é relida inteira, pelo
  cadastro). A subida aquece a cópia: o `servir.py` e o `app.py` chamam o `fama_quadro.aquecer_ao_subir`, por trás e na
  hora (só o banco, sem os 5 min da pré-carga, que espaçam o Fracttal); o `create_app` (os testes) e a cópia de prova
  não, e `NEXUS_PRE_CARGA=0` desliga junto. Sem cópia (só nos primeiros segundos depois de subir), o Quadro abre sem a
  FAMA, com "Lendo as OS da FAMA: recarregue em alguns segundos". A falha não trava: com a cópia boa, ela fica; sem
  cópia, o aviso do erro, e a próxima tentativa só depois de 60 s.
- **No Quadro** (`fama_quadro.py`, pelo `telas._ctx_quadro`): o cartão com a marca FAMA, só de leitura (sem a janela de
  reprogramar; borda tracejada), com o número "FAMA - OS <id>" (a marca FAMA em caixa alta ANTES do número; Levi,
  13/11/2026: "antes do número da OS apareça bem em caixa alta FAMA, traço, OS X"; até lá era "FAMA-<id>" com a marca
  na linha do tipo), a usina, o tipo, a severidade (cor e palavra), a previsão, a situação e o título. O "FAMA-<id>"
  segue sendo o identificador (`fama_os.numero`): é por ele ou só pelo número que a busca do Quadro acha a OS, e é ele
  que vai na planilha do motor e no App. Entram as abertas (criada, planejada, pausada) no dia da `data_id_prevista`; a aberta com a previsão
  antes da segunda vai num bloco recolhido da segunda ("N OS da FAMA atrasadas"); em mobilização e em execução, "Em
  andamento"; a previsão depois do domingo é de outra semana. Os cartões da FAMA vêm DEPOIS das tarefas oficiais da
  coluna, com o mesmo `TETO_CARTOES` e o "+N" (revisão de 11/11/2026: no alto, 30 atrasadas empurravam a programação para
  fora da vista). O dia que só a FAMA tem (sábado) ganha a coluna. Não contam nas tarefas nem nas horas do dia; a conta do
  topo diz "N OS da FAMA · livro da FAMA gravado em ...". Os filtros valem para elas pela mesma conta
  (`quadro.filtrar`), e as listas contam as OS da FAMA à parte ("+N FAMA", `quadro.opcoes_com_outras`, o `opcoes_fora`
  do `montar`): equipe, responsável e cliente vêm das tarefas do Fracttal da usina na semana e, sem tarefa, do cadastro
  (o responsável é o gestor de contrato, escrito como a semana escreve o mesmo nome: o gestor que entra filtrado não
  perde a OS da usina sem tarefa); tipo é o da FAMA em português; situação, a do Fracttal que cada uma é; turno, "Sem
  horário"; a busca acha o número e o título. Só na semana que não acabou (a situação da FAMA é a de agora). A OS sem
  usina ligada (ou com a usina fora do cadastro) e a sem data prevista viram aviso ("N OS da FAMA sem usina ligada
  (Base → Ligações)"), nunca cartão; a leitura que falha vira aviso, e o Quadro sai sem elas. A explicação está no "!"
  do título. O título só vai para o cartão (nem para os dados da página nem para log).
- **A possível repetição:** a preventiva do Fracttal (MPA, MPS, MPM, MPQ, MPT, MPW, Preventiva) da usina em que a FAMA tem
  preventiva (o tipo Preventive/Predictive; limpeza e roçada não contam) na semana ganha "FAMA também" na linha do tipo;
  a frase inteira vai no `aria-label` do cartão (o leitor de tela lê o rótulo do botão), no `title` e na janela da OS. Só
  informação, para o PCM conferir antes da fase 2.
- **O adaptador do motor** (`fama_motor.py`, só com `NEXUS_FAMA_PROGRAMA=1`; sem ela o `geracao.py` nem o chama): a OS
  aberta ou em andamento vira uma linha das `COLS_BD_SEMANAL` no `.cache_semanal_api.pkl` da rodada, e, com a FAMA no App,
  a preventiva do Fracttal ainda por fazer das usinas da FAMA sai (a feita fica: é histórico). Na rodada com a foto, o cache é a foto; na de
  verdade, a rodada faz antes a MESMA leitura do Fracttal do motor (`fonte_bd_api.df_semanal`, num subprocesso com o
  ambiente dele) e roda o motor com o TTL de 180 min. A linha: "OSs ID" é um NÚMERO substituto (9.000.000.000 + o id),
  porque o motor faz int() no "OSs ID", e a planilha volta a dizer FAMA-<id> depois do motor (`depois_do_motor`); a usina é
  o nome dela nas tarefas do Fracttal no cache (sem tarefa, o do de-para); a equipe, a das tarefas (sem tarefa, a do
  cadastro, com qualquer nome); o tipo, corretiva, preventiva ou zeladoria (roçada e limpeza); a "Data Programada", a
  previsão; a tarefa, "OS da FAMA <id>" e, na preventiva, a sigla (" · MPM"; a escrita no título vale primeiro, depois a
  palavra: "mensal", "semi-annual", "yearly"...; o título NÃO vai: o log do motor imprime o texto das tarefas); a duração,
  1,5 h. O portão é o FRESCOR, não a contagem (`fama_motor.entrada`): o livro velho (a leitura da FAMA parada) ou o banco
  fora = a FAMA fica fora da rodada, que sai a de sempre com o motivo no status e na tela Gerar (`geracao._fama`,
  `{"fora": ...}`; até 13/11/2026 a rodada não saía, o que travaria a semana do PCM agora que a FAMA entra por padrão); o
  erro DENTRO do adaptador (a leitura do Fracttal antes do motor, o cache que não abre) também: a rodada sai a de sempre,
  com o motivo (`geracao._executar`). O livro fresco e sem OS = a semana de sempre, sem o adaptador. O resumo vai no
  `status.json` (`fama`) e numa linha do log, só com contagens; a tela Gerar mostra cada motivo das que ficaram fora.
- **Achados da prova com o motor de verdade (11/11/2026):** com a duração vazia, a preventiva da FAMA sem sigla e sem par
  na Lista de Prioridades saía com `dur_h` NaN e a rodada inteira quebrava (`alloc_diurno`): por isso 1,5 h, o último
  recurso do próprio motor (`_estimate_h_sem_fracttal`). Até 24/11/2026 o motor gerava sempre a semana da próxima segunda (o
  `--semana` lia o próprio "--semana" como valor); corrigido no motor (README dele), e o Nexus segue tirando o
  `PCM_WEEK_FORCE` do ambiente.
- **O que segue aberto na fase 2** (da revisão de 11/11/2026; o resto foi feito em 13/11):
  - a vencida segue a regra do Fracttal (`_fila_elegivel`): a corretiva volta sempre; a preventiva, pela sigla (MPS e
    MPA sempre; MPM só no mês da semana); a preventiva da FAMA sem periodicidade no título, vencida, fica fora (13 das 91
    abertas em 13/11);
  - reprogramar "FAMA-<id>" no Quadro dá "não está nesta semana" (`quadro.linhas_da_fila` só aceita OS em número);
  - a aba `_Qualidade` e o log do motor mostram o número substituto ("OS 9000000101"), não o FAMA-<id>;
  - o `fama_motor.entrada` lê o banco dentro da `_trava` da geração (`geracao.iniciar`): o banco lento segura a trava;
  - "usina da FAMA" é a que tem OS da FAMA ligada, de qualquer época: a usina que saiu da FAMA perde a preventiva do
    Fracttal (restringir pelo `dim_projeto_fama` ou pela atividade recente);
  - o App aceita "FAMA-<id>" desde a v352/v353 (13/11); falta a rota `POST /t/pcm/fama/app` (o que o técnico faz na OS
    da FAMA volta ao Nexus) e conferir os técnicos com "executa" nas usinas da FAMA antes da `NEXUS_FAMA_APP=1`;
  - a equipe local ("EQUIPE Local 2 E 3") não começa por UF: o motor não acha o feriado estadual dela; duas equipes que
    só diferem depois do 31º caractere dariam a mesma aba; as horas da FAMA não entram na carga do dia do Quadro; e a
    FAMA não entra no histórico do PCM (a reserva guarda só as tarefas do Fracttal).
- **Provar:** `tests/test_pcm_fama_quadro.py` (as regras, o teto e o bloco das atrasadas, os filtros e as contas à
  parte, o frescor, a repetição e a tela), `tests/test_pcm_fama_copia.py` (o caminho de produção, com o banco de mentira e
  o livro gravado pela carga da parte A: a 1ª visita não espera, a cópia vencida volta na hora, duas visitas na mesma
  expiração abrem uma renovação só, o livro igual não é relido e sem o livro só a listagem é conferida, a subida aquece
  a cópia, a falha não trava), `tests/test_pcm_fama_juncao.py` (a porta lendo o livro: só o título) e
  `tests/test_pcm_fama_motor.py` (desligada = a rodada de hoje; ligada = as colunas e a preventiva que sai, o portão do
  frescor e o motor de verdade com a foto de mentira). Ver a tela: uma cópia de prova com o banco de mentira e o livro da
  FAMA gravado pela carga da parte A (desktop e 375 px, escuro e claro), sem rolagem lateral a 375 px.

## Gerar no PC e a vigia da memória (`geracao_pc.py`, `ferramentas/nexus_pcm_app/`; 27/11/2026)

- **Por quê:** a W49 morreu quatro vezes no servidor (26/11 às 17:34, 17:58 e 18:26; 27/11 às 08:45), sempre na leitura das
  48 mil OS e sem deploy nenhum. O motor roda dentro do teto de memória do serviço (3 GB; o Nexus sozinho em 2,5 GB) e,
  quando a soma passa, o Linux derruba o serviço inteiro ("O Nexus reiniciou enquanto o motor rodava"). Levi, 27/11: rodar a
  programação "no computador dela e aí salva no Nexus", "algo bem feito", as chaves vindas do Nexus (o PC não tem `.env`) e
  com a FAMA.
- **A vigia (`geracao.rodar_vigiado`):** no servidor, o motor e a leitura da FAMA antes dele rodam vigiados: o uso do grupo
  do processo (cgroup v2, `memory.current`/`memory.max`) vai ao log a cada minuto e, a `MARGEM_MB` (256) do teto, o Nexus
  para SÓ o motor (`MemoriaCheia`): o serviço fica de pé, a rodada sai "falhou" com `memoria: true` e o erro manda gerar no PC.
  Fora do Linux ou sem teto, só roda. A `MemoriaCheia` na leitura da FAMA não cai na "rodada sem FAMA": para a rodada.
  O temporário dos dois vai a `_tmp` na pasta da rodada e sai com eles (29/11/2026: o motor morto deixava o `openpyxl.*`
  da planilha no /tmp; `nexus/casca/CLAUDE.md`, "O disco do servidor").
- **O computador ligado:** quem programa (PCM, admin) cria em Gerar a semana → Gerar no PC → "Ligar um computador" um código
  (`NXPCM1.` + o endereço do Nexus e uma chave aleatória), mostrado UMA vez (`Cache-Control: no-store`). O Nexus guarda só o
  hash, em `computadores_pcm.json` na pasta de trabalho do PCM (configuração de acesso da instalação, como os administradores
  de Base → Acessos), e o "Desligar" corta na hora.
- **A API do aplicativo** (`/t/pcm/pc/*`, públicas no portão e protegidas pela chave no `Authorization: Bearer`): `ola`,
  `rodada` (a MESMA preparação do servidor, `geracao._preparar`, e a FAMA do banco, estado `no_pc`, que nunca é
  "interrompida"), `rodada/<id>/pacote` (os insumos, o motor e `fama_motor.py`/`fama_base.py`/`semana.py`; a FAMA vai sem o
  título, só a sigla da preventiva, e o cadastro só com nomes e equipe), `credencial` (as chaves do Fracttal, só na memória do
  aplicativo; nunca no pacote), `andamento` (a etapa que a tela mostra) e `entregar` (a planilha e o log; o Nexus termina pelo
  MESMO `geracao.concluir` do servidor: FAMA de volta a FAMA-<id>, o "sem:", o resumo, a conferência e a comparação). A
  rodada só aceita o computador que a abriu, e a terminada recusa.
- **A FAMA pura (`fama_base.py`):** o vocabulário e as contas da FAMA que não leem banco saíram do `fama_os.py` (que os
  reexporta); o `fama_motor.py` importa só ele, e a `entrada` (que lê o banco) importa o `fama_os` na hora. É o que deixa o
  adaptador rodar igual no servidor e no pacote.
- **O aplicativo** (`ferramentas/nexus_pcm_app/README.md`): um `.exe` (PyInstaller) com a janela, a conexão cifrada pelo
  Windows (DPAPI) e as etapas; o motor roda num processo dele mesmo (`--motor`). O link "Baixar o aplicativo" só aparece com o
  `NEXUS_PCM_APP_URL` (o .exe publicado); sem ele, a tela diz que o administrador entrega o aplicativo (o 1º foi entregue assim).
- **Provar:** `tests/test_pcm_geracao_pc.py` (a chave e o desligar, a API sem chave, a rodada de ponta a ponta, o motor que
  falhou, o computador errado, a FAMA sem título, o pacote importável sem o Nexus, a tela, o aplicativo de verdade contra o
  Nexus de teste e a vigia).

## A tela Gerar (`templates/pcm/gerar.html` + `_observacoes.html`, estilo em `static/pcm.css`)

Remodelada em 25/12/2026 (Levi: "a gente precisa de um visual mais direto, moderno, porém que não perca elementos";
"focar literalmente só na geração da semana"). De cima para baixo:

- **A semana**, uma só, no alto, com setas. O campo digitado e o segundo campo do Gerar saíram.
- **O caminho da semana** (`gs-caminho`): Observações, Gerar o rascunho, Conferir no Quadro, Publicar no App, cada passo
  com a situação (`rascunho`, a rodada mais nova da semana ou a aberta, e `publicada`, no `_ctx_gerar`). É a resposta de
  "ela gera uma sombra primeiro para depois ir criar?": na tela a "sombra" se chama **rascunho**.
- **O que falta para o motor** só aparece quando FALTA (`#falta-insumo`, os itens com `ok` falso do `geracao.conferir`).
  Com tudo no lugar, nada (Levi: "acho que deveria dizer só caso tenha alguma coisa que o motor precisa e a gente não tem").
- **A rodada aberta** (`?rodada=`): os números, Baixar, Conferir no Quadro e Publicar numa linha; diferenças e registro
  do motor recolhidos.
- **1 Observações**, em destaque: dias sem programação, OS com dia fixo, OS fora e os dias por usina, **recolhidos** numa
  linha com a contagem por dia e o "Mostrar mais" (Levi: "você não vai estar mostrando linhas à toa"). A regra que não
  casa com usina nenhuma fica fora do recolhido, à vista. Os importes do PCM moram em "Editar como texto ou importar".
- **2 Gerar o rascunho**. Com alteração por salvar, o botão vira **"Salvar e gerar"**: salva por `fetch` e só então
  gera; se não salvar, não gera. O **Gerar no PC** fica recolhido e abre sozinho com o código novo ou com a rodada
  interrompida.
- **Últimas gerações**, sempre abertas, todas na página, de 8 em 8 (`data-paginas="8"`, `static/paginas-lista.js`). O
  "Mostrar tudo" e o `?historico=tudo` saíram.
- **Backoffice**, no fim e recolhido; abre com `#backoffice` (a volta do Incluir e do Tirar).

Explicação só no "!" do título; um botão verde por vez (o Publicar quando a rodada aberta pode ser publicada; senão o
Gerar). Prova: `tests/test_pcm_gerar_remodelada_25_12.py`.

- **Dias sem programação** (20/12/2026; o programador do PCM: "alguns feriados coletivos como esse do dia 24/12 não se
  aplicam na programação"; Levi: "tem como dar a opção de descartar um dia específico na programação?"). Nas Observações,
  no alto, um quadro por dia da semana com a data: clicado, vira "Sem programação" com o campo do
  motivo, e grava a linha `@sem programação qui = Véspera de Natal`. O motor trata o dia como **feriado nacional**
  (`DIAS_SEM_PROGRAMACAO` no `_is_feriado_para_equipe`): nenhuma equipe recebe tarefa; o que caberia nele vai aos
  outros dias ou à `_Pendentes`. Vale no Gerar do servidor e no Gerar no PC (a mesma cópia do motor). O feriado
  nacional da planilha de feriados aparece travado e tracejado (`insumos.feriados_nacionais`), só para informar. **Não
  passa** à semana seguinte (como OS fora e dia fixo; só o `@usina` passa). O Quadro da semana diz "Sem programação ·
  motivo" no cabeçalho do dia e, com a coluna vazia, a coluna listrada com o motivo (`quadro.montar(sem_prog=...)`: o
  dia aparece mesmo sem tarefa). Semana já publicada **não muda sozinha**: regenere, ou tire as tarefas pelo
  reprogramar do Quadro. O robô da semana em curso não lê a linha (o Quadro já avisa que ele só lê linha de OS).
  Prova: `tests/test_pcm_dias_sem_programacao_20_12.py`.
- **A folga de um responsável** (21/12/2026; o programador do PCM: "excluir dias da programação para todos ou para um
  responsável específico [...] às vezes o pessoal tem dias que vai precisar ficar livre"; Levi: "por padrão, ficaria
  todos [...] se o cara quiser, ele pode fazer para um responsável específico"). No mesmo quadro do dia, o "Para quem":
  nasce em **Todos os responsáveis**; trocado por um nome (um ou mais, cada um numa etiqueta), o dia vira "Folga de N
  responsáveis" e a linha leva o nome depois do dia: `@sem programação ter @Nome, @Outro Nome = motivo` (`@todos` e
  `@all` são o padrão, todos). O **responsável** é o da coluna Responsável da programação, o Gestor de Contrato do
  cadastro (`telas._responsaveis_da_folga`, pela mesma `auxiliar.linhas` que o motor lê; sem o cadastro na máquina a
  tela só oferece Todos). O motor (`RESP_SEM_PROGRAMACAO`, `_resp_de_folga`) tira o dia só das usinas dele, de dia
  (`_usina_pode_no_dia`: o dia da usina e o passe de preenchimento), na MPA da noite e na coleta de geração; as outras
  usinas e equipes programam. **A OS com dia fixo pelo PCM (o pin) continua mandando**: é uma decisão de OS, mais
  específica que a folga. Nome que não está no cadastro vai às linhas não aplicadas da geração
  (`_conferir_responsaveis_da_folga`). Na tela cada dia é dono de uma regra só (`card._sp`, no script do
  `_observacoes.html`): mexer no dia tira-o das regras que vieram do arquivo e escreve a dele. As leituras são duas e
  separadas: `observacoes.dias_sem_programacao` (só os de todos) e `observacoes.folgas_de_responsavel` (o dia que já
  saiu para todos não entra); o resumo conta dias de um lado e pessoas do outro. O Quadro diz "Folga · nome (motivo)"
  no cabeçalho do dia (`quadro.montar(folgas=...)`); a coluna só aparece vazia e listrada quando o dia saiu para
  todos. Não passa à semana seguinte. Os dias do quadro se ajustam à largura (`auto-fit`, 150 px por dia). Prova:
  `tests/test_pcm_folga_responsavel_21_12.py`.

- **Dia de atendimento é verde SUAVE.** Tinta verde clara com texto verde = atende; contorno apagado = não atende.
  Até 05/10 o "atende" sem regra era cinza e a lista parecia desligada ("está tudo cinza"); o verde cheio que entrou
  no lugar, com borda e faixa verdes em toda usina, acendeu a lista inteira ("muito estourado, suavize"). Sem borda
  verde no cartão: a lista já é só de usinas marcadas.
- **A lista mostra só as usinas marcadas** (com dia restrito). As outras ficam na página, escondidas, e entram pelo
  "Adicionar usina" com os cinco dias: desmarcar um dia cria a regra `@usina` (Levi, 05/10: "quero que apareça só o
  que está marcado, o que não estiver só vai aparecer por um botão adicionar"). Usina mexida fica à vista até recarregar.
- **O padrão da semana é a última programação** (`insumos.observacoes_efetivas`). Semana sem nada salvo herda, da
  semana salva mais recente antes dela, só os dias por usina; OS fora e OS com dia fixo não passam. Semana salva,
  mesmo vazia, vale o que foi salvo. É herança de DADO: o `materializar` entrega ao motor o mesmo texto que a tela
  mostra, e a tela avisa "herdados da W41". Antes, a semana nova começava vazia e o PCM refazia as 46 restrições.
- O JavaScript do editor depende dos ids e classes (`#obs`, `#obs-form`, `.obs-ufr`, `.obs-dia`, `#obs-por-dia`,
  `.obs-bloco--usinas`...): a legenda usa `.obs-amostra` de propósito, porque um `.obs-dia` fora de uma regra vira
  clique de edição.
- Ver a tela sem login no navegador: renderize no processo (`test_client` + `session_transaction`, logado) e abra o
  HTML ao lado de uma cópia do `static/`. O Nexus em produção não recarrega template: depois de mudar, reinicie.

## Gestão PCM (`gestao.py`, `templates/pcm/gestao.html`, `/t/pcm/gestao`)

Levi (07/10 e 08/10/2026): "traga a visão de acompanhamento de manutenção do aplicativo para o Nexus conforme prints".
É a aba Gestão PCM do painel do PCM (gridco-pcm-data): o bloco **"Manutenções — Plano & Fila"** (`js/preventivas.js`)
e, desde 04/11/2026 (pedido do Levi), o resto do `js/app.js`: **todos os filtros de cima**, os **números do alto**, as
**árvores** Cliente ▸ Usina ▸ Tipo, o **Só atrasadas** e os dois blocos da **confiabilidade** (com a conta da
Engenharia). Só lê: nada vai ao banco nem ao Fracttal. Os controles vão pela URL (`modo`, `tipo`, `dim`, `col`, `val`,
`mes`, `q`, `ordem`/`desc`, `pend`, `ordemf`/`descf`; o drill da fração é `drill` + `dt`, porque `usina` é o filtro de
cima), e os filtros de cima também (abaixo). A página, de cima para baixo (a ordem do painel): o cabeçalho com os quatro
números, a barra dos filtros de cima, o Plano & Fila, as "Não finalizadas no período", a árvore por cliente (ou o Só
atrasadas) e a Confiabilidade por ativo e o MTTR por equipe cluster. As contas: parte A (`gestao.py`); a tela: parte B
(`gestao.html` + `static/pcm-gestao.js`); a confiabilidade: parte C (`gestao_confiab.py`).

- **Os filtros de cima** (`gestao.filtros` + `gestao.recortar`, o `gpFilteredTarefas` do painel; 04/11/2026): Cliente
  (`cliente`), Usina (`usina`), Equipe cluster (`cluster`), Responsável O&M (`responsavel`), Tipo (**`tipo_tarefa`**,
  porque o `tipo` da URL já é o Tipo do Plano & Fila e o endereço de hoje não muda), Etiqueta (`etiqueta`) e Estado
  (`estado`) são listas de várias escolhas: cada uma pode repetir na URL (`?cliente=A&cliente=B`), o valor único de
  antes vale igual, até 50 escolhas por lista e 160 letras por valor. Dentro de uma lista, qualquer das escolhas; entre
  as listas, todas; sem diferenciar maiúscula; a Etiqueta pega a tarefa com qualquer das etiquetas escolhidas. OS
  (`os`) e Solicitação (`ss`) por "contém", sem maiúscula. Período: `pini` e `pfim` (AAAA-MM-DD; data que não existe
  cai fora) com o "considerar" `pmodo`: `qq` (o padrão: a programada, o início OU o final na faixa), `prog`, `ini` ou
  `fim` (só aquela data). Só atrasadas: `atr=1`. As **listas em cascata** (a regra do Nexus de 09/10, agora nas 7):
  cada uma com os OUTROS filtros aplicados (OS, Solicitação e período inclusive), a grafia mais frequente e a ordem do
  `localeCompare` pt-BR do painel (`gestao.ordem_pt`, o ICU: espaço e pontuação antes dos dígitos, dígitos antes das
  letras, depois o acento e por último a maiúscula; só tirar o acento já trocava a ordem de 8 listas com os dados de
  04/11); o valor escolhido fica na lista mesmo sem tarefa. Uma passada só nas 32 mil tarefas dá as três coisas (o
  `Recorte`: as tarefas, as sem o Tipo de cima e as listas): ~140 ms sem filtro no PC.
- **Os filtros valem na tela toda** (preventivas.js, `gpvTarefasTop`): a matriz, as pendentes da célula e a Fila do
  Fracttal usam `gestao.tarefas_do_plano`; com um **Tipo próprio no Plano & Fila, o Tipo de cima sai** (compor os dois
  daria matriz vazia: Corretiva em cima e Preventivas no Plano), com o Todos ele vale; o **Só atrasadas também vale no
  Plano & Fila** (só as abertas e atrasadas entram, como no painel). A Fila da Gerencial (`fila_topo_ok`, o
  `gpvFilaTopOk`) pega Cliente, Usina e Cluster pelo nome frouxo (qualquer das escolhas), a OS por "contém", o período
  pela Prevista OU pela Programada (sem o "considerar") e o Só atrasadas; Responsável, Tipo, Etiqueta, Estado e
  Solicitação não existem lá.
- **Os números do alto e as árvores** (`gestao.aba`, o `renderGestao`; 04/11/2026): "Não Finalizadas no Período" é a
  tarefa aberta com a OS já `Finalizados` no Fracttal (`gestao.nao_finalizada`): vai numa árvore à parte, fechada, e
  fica fora dos números. Visíveis = as outras; Em aberto = as abertas delas; Finalizadas = Visíveis − Em aberto;
  Atrasadas = as abertas e atrasadas; a dica das Finalizadas leva o % e quantas ficaram de fora. A árvore principal
  Cliente ▸ Usina ▸ Tipo (cada nível na ordem do painel, com a contagem e, no tipo, as atrasadas) abre sozinha até 60
  tarefas, e aí cada tipo já leva as linhas (`linhas`); acima disso só as contagens vão na página e **a tabela de um
  tipo vem pela rota** `?arv=todas|nf&ac=<cliente>&au=<usina>&at=<tipo>` (+ os filtros), o pedaço
  `_gestao_arvore.html`: OS · Tarefa · Estado · Etiquetas (até 3 e "+N") · Data Prog. · Data Final · Dias, as abertas
  pelos dias (as mais velhas primeiro) e as outras depois; dias acima do `diasAlerta` (10) vermelho, de 5 em diante
  âmbar; a OS abre o card dela no Nexus e o Fracttal fica no ícone. Árvore ou nó que não existe = 404. O **Só
  atrasadas** (`atr=1`) troca as árvores pela lista plana das mais velhas para as mais novas (Dias · OS · Cliente ·
  Usina · Tarefa · Tipo · Estado · Data Prog. · todas as etiquetas · Observação da OS), só da visão principal (sem as
  não finalizadas no período); sem filtro são ~2,2 mil linhas. "Atualizado: <geradoEm> · corte <corteData> · fonte:
  API Fracttal" sai pronto em `gestao.atualizado`.
- **A tela (parte B, 04/11/2026; `gestao.html`, `static/pcm-gestao.js`, classes `pgn-`, `pgf-`, `pga-`, `pgs-`,
  `pgc-` no `pcm.css`):** o título da página é "Gestão PCM", com a linha "Atualizado…" e os quatro números à direita
  (Visíveis, Finalizadas em verde com a dica do painel, `gestao.dica_finalizadas`, Em aberto, Atrasadas em vermelho: um
  link que liga e desliga o `atr=1`, marcado quando ligado). **A barra dos filtros é recolhível** (Levi: "suspenso e
  expandível"): fechada por padrão, uma linha com "Filtros", quantos valem e os escolhidos em etiquetas, cada uma com o ×
  (alvo de 24 px) que tira só ela (`gestao.fichas`; o período sai inteiro; acima de 3 escolhas numa lista, uma etiqueta
  só, "Usina: 12 selecionadas", cujo × tira a lista); o clique abre a barra inteira e ela lembra se estava aberta
  (`sessionStorage`, aplicado logo depois da barra para não piscar). Dentro, na ordem do painel, as 7 listas de várias
  escolhas (o botão diz "Todos"/"Todas", o valor ou "N selecionados"/"N selecionadas", concordando com a lista; abre com
  busca, "Todos", "Limpar" e as caixinhas; o padrão de revelar, com `aria-expanded`; a busca só ganha o foco com ponteiro
  fino, porque no celular o teclado subia a cada abertura; acima de 640 px a lista tem ao menos 300 px e vira para a
  esquerda quando passaria da borda), OS #, Solicitação #, Período de/Até, Considerar (os rótulos do painel: Só
  programada, Só início, Só final) e os botões Só atrasadas, **Limpar filtros** (o nome com "filtros" para não confundir
  com o "Limpar" de dentro de cada lista) e Relatório executivo (a Central de emissão, `/t/relatorios/pcm-executivo`,
  só para quem abre aquela tela). A lista **aplica ao fechar** (Esc, clique fora, o foco que sai), não a cada caixinha;
  **todas marcadas = sem filtro** (nada vai na URL: mandar as 143 usinas passaria do teto de 50); mais de 50 marcadas, a
  lista avisa e não envia. OS e Solicitação, e o período (de, até e o considerar), são grupos: aplicam ao Enter ou
  quando o foco SAI do grupo (revisão de 05/11/2026: ir do "Período de" para o "Até" recarregava com meio período, também
  no seletor de data do celular), nunca a cada dígito do ano; o Considerar sem data não envia. O Só atrasadas é um link,
  e a barra o leva escondido (`atr`): sem isso, fechar uma lista ou sair de uma data o perdia. Os filtros antigos do topo
  saíram (estão na barra), e a busca do Plano & Fila (`q`, que só vale nele) foi para a linha de controles dele, levando
  os filtros escondidos.
  **As árvores:** cada nível é um `<details>`; o tipo pede a tabela à rota `arv` só na 1ª abertura ("Lendo…", e o erro
  com "Tentar de novo"); as "Não finalizadas no período" num bloco fechado com o número; até 60 tarefas a árvore vem
  aberta com as tabelas. O erro de um pedaço diz o que houve: 404 é "a lista mudou: recarregue a página" (o robô
  regravou o arquivo, e tentar de novo não adianta); outro erro mostra a mensagem do servidor, com o "Tentar de novo".
  **O Só atrasadas vem em partes:** a página leva `gestao.PAGINA_ATRASADAS` (100) linhas e o "Mostrar mais" (o tamanho no
  `data-pagina`, o "restantes" com o separador de milhar) pede as seguintes ao mesmo endereço com `ap=<de onde seguir>`
  (`_gestao_atrasadas.html`, a mesma cópia; sem `atr=1`, 404): sem filtro são ~2,2 mil linhas. As mensagens são as
  constantes `gestao.MSG_*`, as mesmas que a prova confere. **A OS abre o card do Nexus em qualquer lugar da tela** (o
  painel lateral, a árvore, o Só atrasadas, a confiabilidade): um ouvinte só, no `pcm-gestao.js` (antes o clique só
  valia dentro do painel lateral), com o foco do teclado à vista no número. **Abaixo de 640 px** a barra empilha e as tabelas
  da árvore, do Só atrasadas e da confiabilidade viram cartões (`pg-cartoes`, o rótulo no `data-r`; o valor quebra a
  linha: as etiquetas sem quebrar empurravam a página para 441 px, medido em 04/11); a matriz do Plano & Fila segue
  rolando dentro dela, e a página não rola de lado. O contexto que a A deixou (`filtros`, `listas`, `escolhas`,
  `escolhidos`, `numeros`, `arvores`, `so_atrasadas`, `url()` com todas as escolhas) segue; a B junta `ms` (as listas
  prontas para a barra), `fichas`, `ocultos`, `atrasadas` (a 1ª parte), `dica_finalizadas`, as `MSG_*` e a linha de baixo
  da confiabilidade. Testes: `tests/test_pcm_gestao_filtros.py` e `tests/test_pcm_gestao_tela.py`.
- **A confiabilidade (parte C, 04/11/2026; `gestao_confiab.py`):** a "Confiabilidade por ativo" e o "Tempo médio de
  reparo por Equipe Cluster" do painel, com a **conta da Engenharia** (decisão do Levi): os números são os da tela
  Engenharia → Confiabilidade (`nexus/engenharia/confiabilidade.py`), na cópia de 5 min que a torre de lá já guarda
  (`torres.engenharia._dados()`), sem calcular de novo (o Fracttal só é lido pela releitura que a torre já pede, no
  máximo a cada 30 min; no painel os números vinham do `confiabilidade.json` do robô, que casava o ativo pelo nome).
  Daqui só se guarda o índice e os resultados; a conta de lá vem a cada pedido, e a cópia velha (~5 MB) não fica presa.
  Cliente ▸ Usina ▸ Ativo: no cliente, usinas e falhas; na usina, o MTBF, o MTTR e a disponibilidade da Engenharia, ditos
  **"mediana dos N ativos"** (`indicadores` por usina); a tabela da usina vem por fetch (`?cf=usina&cc=&cu=`), os ativos
  de mais falhas primeiro, e cada ativo pede as OS dele só quando abre (`?cf=ativo&ca=<código>`; uma usina de verdade tem
  282 ativos e 1.090 OS de falha, ~1 MB se viessem com a usina): as mesmas da conta (`porAtivo`), com o **início do
  trabalho** e as **horas de reparo**, que contam do INCIDENTE ao fim (`confiabilidade.reparo_h`; a regra fica na
  legenda, à vista também no celular; a média da coluna é o MTTR do ativo). A disponibilidade é verde na meta de 85% ou
  acima e vermelha abaixo (a regra de lá). **O MTTR do cluster é o "MTTR por falha"** (as horas de todas as falhas
  fechadas dos ativos do cluster ÷ quantas; cada falha pesa igual, como no MTTR do ativo e no `mttr_de` do robô), o
  cluster do cadastro, os piores no topo, as usinas dentro com o MTTR por falha (a mesma conta) e as falhas (as da
  Engenharia, a aberta também; o número de fechadas vai na dica); até 24 h verde, até 72 h âmbar, acima vermelho. A mesma
  usina tem então dois MTTR, e cada um diz qual é: a coluna "MTTR por falha (h)" e o "mediana dos ativos", com uma frase
  em cada legenda (revisão de 05/11/2026). A usina sem cluster no cadastro ou sem ligação vai no grupo "Sem cluster no
  cadastro (ou sem ligação)", por último. O ativo sem cliente vai no cliente "Sem cliente no cadastro", por último, e a
  usina sem nome é dita pelo prefixo do código ("Sem usina (código IPX100)"), nunca um "—" (Levi, 05/11/2026; o caso
  era o local vazio das OS novas, que a Engenharia agora busca nas outras OS e no caminho do ativo). **Os filtros:**
  cliente e cluster pelo nome
  do cadastro, sem maiúscula; a usina pelo texto do Fracttal das OS dos ativos dela (a usina da Gestão é a Classificação
  1, "Cliente - Usina - UF", e a da Engenharia é o nome do cadastro; com os dados de 04/11, as 130 usinas da Gestão com OS
  de falha casaram todas pelo texto); a usina entra inteira ou fica fora, então os números dela são os da Engenharia. Os
  outros filtros não valem aqui, e a linha de baixo do título diz quais quando algum está escolhido. **Os dois blocos
  vêm fechados e pedem o corpo quando abrem** (`?cf=conf|mttr`, com os filtros): a página não espera a conta da
  Engenharia; o "atualizado" é a hora da leitura das OS de falha. Sem a leitura completa (`os_falhas.estado()["completa"]`),
  nenhum número: "A leitura do Fracttal ainda não terminou: tente em alguns minutos." (número pela metade não vai para a
  tela; a tela da Engenharia mostra com aviso). **Sem o cadastro** (o `sem_cadastro` da cópia de lá), também nenhum
  número: "O cadastro do Nexus não respondeu: tente em alguns minutos.", com o "Tentar de novo" e nada guardado (a conta
  seguiria com os nomes do Fracttal, sem cluster e com a mobilização de 20/10/2025 para todas, e os filtros de cliente e
  cluster parariam de casar). Quem vê é quem vê a Gestão PCM (a rota é a da tela). Testes:
  `tests/test_pcm_gestao_confiab.py`.

- **O aviso de onde vêm os dados** (o `gestao_pcm.json` e, sem a chave, a nota da Gerencial) mora num ícone à direita
  do topo e abre ao clicar (Levi, 18/10/2026); o que é falha de verdade (a última leitura boa, a chave que não abriu)
  segue à vista, em amarelo.
- **A célula tem altura fixa** (18/10/2026): o `<button>` da pendente na linha da usina herdava o `font` e perdia o
  `line-height`, e o fundo no tom ficava com 19 px no meio da célula de 34 ("parece que aparece só no meio").
- **De onde vem:** o `gestao_pcm.json` (as tarefas do Fracttal desde 01/01, que o robô do repositório do PCM regrava;
  14,7 MB e 28,6 mil tarefas em 08/10) e a planilha da Gerencial, o `mpas.json` do mesmo repositório, **cifrado**
  (AES-GCM + PBKDF2; o repositório é público). A Gerencial abre com `NEXUS_PCM_MPAS_SENHA` (a mesma senha que o painel
  pede; quem tem é o dono do painel do PCM, e hoje está vazia), decifrada só em memória.
- **Regra de ouro (do painel):** concluída é o **estado da TAREFA** ("Finalizada"), nunca o status da OS.
- **Plano:** % de tarefas finalizadas por grupo ▸ usina, nos três últimos meses. Preventiva conta no mês da Data
  Programada; demanda (corretiva, emergencial, religamento com o remoto, inspeção, preditiva, administrativa, zeladoria,
  handover) no mês da **criação**; "Teste" e preventiva sem sigla ficam fora. **MPA e MPS em fração** feitas/total (50%
  de 4 anuais não é 50% de 200 mensais), e a fração abre a Fila daquela usina. Geral = as quatro preventivas (as
  Corretivas ficam fora). Faixas do `preventivas.js` (no dado, na `faixa`, e na prova): abaixo de 40% vermelho, 40% a
  99% amarelo, 100% verde. **A célula na tela** (09/10/2026, Levi, com o print do painel NOVO do PCM, o `novo.html`:
  "uma visão parecida com essa, tanto percentual quanto acompanhamento e destacado por cor") segue o `gpCel` do painel
  novo: o % em negrito e, ao lado, feitas/total (inclusive MPA, MPS, Corretivas e Geral); o fundo é o `tom` (90% ou
  mais verde, 50% a 89% âmbar, abaixo de 50% vermelho) a 15% sobre a superfície, com o texto neutro; Pendentes em
  vermelho quando há; números à direita. Antes disso, a 1ª tentativa do dia (fundo translúcido e texto colorido) virou
  uma colcha de bege, vinho e oliva nos dois temas, e a 2ª (só o número colorido e uma barra) não era a visão que ele
  queria. No escuro o âmbar é o laranja (o amarelo a 15% sobre o navy dá oliva); o verde é o do semáforo (`--ok`),
  também na Fila (selo Concluída, KPI, o check).
- **Fila:** o envelhecimento das MPA e MPS. Com a Gerencial: Prevista × Programada, atraso pela Prevista (1–30, 31–90,
  mais de 90 dias), criticidade, última observação datada do log, e os KPIs são filtros. **Sem a chave** é o lado do
  Fracttal (uma linha por OS, atraso pela Programada) e a tela diz isso numa nota informativa, não num aviso: falta de
  chave não é falha. Chave que não abre ou arquivo fora do ar é falha, e vai em amarelo.
- **Par do topo** (nunca média única): Rotina (MPM + MPT do mês corrente), grandes atrasadas e a mais antiga, críticas
  sem data futura. Sem a Gerencial, as atrasadas e as concluídas do lado do Fracttal (o painel só mostra o cadeado).
- **Diferenças de propósito com o painel:** a OS sem "#"; o "hoje" em Brasília (o painel usa o dia UTC para
  "atrasada": entre 21h e meia-noite ele já conta o dia seguinte); e a hora do "atualizado em" e do "Atualizado:" em
  Brasília (o robô grava o `geradoEm` em UTC sem fuso e o painel o mostra como hora local: 12:42 lá é 09:42 aqui). Dois
  defeitos do painel que o Nexus não copia (revisão de 08/10): a dica "sem preventiva no período" nas células de grupo e
  do TOTAL, que têm tarefa (aqui ficam sem dica), e o cabeçalho Tipo da Fila, que lá não ordena nada (aqui ordena pelo
  tipo). E desde 04/11: as listas de cima em cascata (no painel cada lista mostra tudo); o Fracttal pela `url` da OS (o
  painel abre só o módulo de OS); sem o emoji da mensagem "Nenhuma tarefa atrasada".
- **As tarefas da célula** (Levi, 12/10/2026: "Na versão antiga ao clicar em cima do % do que tem pendente aparecia
  as tarefas pendentes, resolva isso por gentileza no Nexus! Faça maior e mais bonito"; 18/10/2026: a de 100% "ia para
  essa tela confusa", que pedia "uma barra lateral com uma informação mais fácil de ler"): na linha da usina, TODA célula
  com tarefa (a de 100% também; MPA e MPS inclusive; o Geral) e o número da coluna Pendentes abrem um **painel lateral**
  (640 px; no celular, a tela toda). Em cima, as que não estão Finalizadas, por OS: as atrasadas primeiro, depois pela
  Data Programada; embaixo, as **Finalizadas** por OS, da que terminou por último (a `dataFinal`), recolhidas quando há
  pendente e abertas quando a célula está em 100%; o status da OS (na grafia do card do OS Creator: "Em processo" → Em Processo, "Verificação" → Em
  Verificação, "Finalizados" → Concluída, com o aviso "OS finalizada no Fracttal com a tarefa em aberto"), Atrasada,
  a programada e o Fracttal no ícone; a OS abre o **card dela no Nexus** (`oscreator/card_os_abrir.html`). O nome da
  tarefa sem o "[Grid Co.] - MPM - " (o inteiro no title); a mesma atividade repetida na OS (uma por ativo: o arquivo
  não traz o ativo) vira uma linha com "×4". **MPA e MPS abrem o painel, e a Fila daquela usina é o link "Ver na
  Fila" dele** (o `data-fila` da célula; antes a fração ia direto à Fila), e grupo e TOTAL não abrem lista. A conta é `gestao.pendentes` (a regra `classificar`, a mesma da `base`, e os mesmos recortes da matriz:
  tipo, mês, busca e os filtros de cima): o número da lista é o da célula, conferido em toda célula de usina pelo teste.
  Endereço: o da própria tela com `pu` (usina) e `pc` (coluna; `*` = Pendentes), pedido por fetch; coluna que a matriz
  não tem = 404. A `classificar` saiu da `base` sem mudar conta: a prova de 12/10 (356 casos, 434.725 valores) bateu
  célula a célula. Prova: `tests/test_pcm_gestao_pendentes.py`.
- **Fila: ordem do Atraso** é a do painel: a 1ª ordem (seta para cima) já põe a MAIS VELHA no alto
  (`?modo=fila&pend=atraso&ordemf=atraso`); `descf=1` inverte e põe a mais nova primeiro.

**A prova** (rode a cada mudança no `gestao.py`, no `preventivas.js` ou no `app.js` do painel; precisa do node):

```
python -m nexus.pcm.prova_gestao                      # JS e JSON do repositório do PCM
python -m nexus.pcm.prova_gestao --painel C:/caminho/gridco-pcm-data --dados gestao_pcm.json
```

Roda o próprio `preventivas.js` (mais o recorte do `app.js` da aba) num `vm` isolado do node, contra o mesmo JSON,
com o relógio dos dois lados parado no mesmo instante, e compara linha, célula, faixa, fração e dica do mouse (Plano),
linhas na ordem, colunas e KPIs (Fila) e o par do topo, em 262 casos sem a Gerencial e 262 com (84 deles com os filtros
de cima novos). Desde 04/11/2026 roda também o `renderGestao` com um `document` de mentira para os campos da barra, em
28 combinações de filtros (sem filtro; um cliente; cliente + tipo; estado; etiqueta; OS e Solicitação por "contém"; o
período em cada "considerar"; duas escolhas no mesmo filtro; maiúscula trocada; o Só atrasadas; nada; a árvore que abre
sozinha; só não finalizadas no período...), e compara os números do alto e a dica das Finalizadas, a linha
"Atualizado" (dando ao painel o `geradoEm` com o Z de UTC), as duas árvores nó a nó, as tabelas dos tipos linha a linha
(todas sem filtro; até 150 tipos nos outros casos; a rota conferida em parte dos nós), o Só atrasadas e as 7 listas (o
`gpMsOptions` do painel sobre as tarefas dos outros filtros: a cascata é do Nexus, a grafia e a ordem são as dele). Sem
a senha, a Gerencial da prova é **sintética** (feita das OS de MPA/MPS do JSON, com todos os casos da regra): prova a
transcrição; os números reais da Fila com a Gerencial só se provam com a senha. Nunca imprime nome de pessoa nem texto
livre (tarefa, etiqueta, observação: só diz que difere).
- **08/10/2026:** gestao_pcm.json de 08/10 12:42 (28.641 tarefas), `preventivas.js` sha256 `1ff54695d5a5`: 448.575
  valores comparados, **0 divergências**. Ela achou duas diferenças, já corrigidas: o navegador lê 30/02 como 02/03 (o
  Python recusava a data) e o KPI "concluídas" (`pend=concl`), que a URL descartava. Mudar a faixa de 40% para 41%
  dá 3 divergências: a prova pega. Depois da revisão (dica do grupo e ordem por Tipo, acima), rodada de novo com o
  mesmo JSON e o mesmo JS: 356 casos, 429.055 valores, **0 divergências** (150 s; sem a ordem "tipo", que é diferença
  de propósito).
- **04/11/2026 (os filtros de cima completos, os números, as árvores e o Só atrasadas):** gestao_pcm.json de 04/11
  20:50 (32.290 tarefas), `preventivas.js` sha256 `1ff54695d5a5`, `app.js` sha256 `0a71e66944c3`: 552 casos (262 + 262
  do Plano & Fila e 28 da aba), 1.233.805 valores, **0 divergências** (75 s). A única que ela achou era de propósito (o
  emoji da mensagem "Nenhuma tarefa atrasada"). Ela pega o erro plantado: o vermelho dos dias a partir de 12 dá 9
  divergências, a ordem da tabela sem olhar se a tarefa está aberta 13.509, as listas sem a cascata 148, o período com
  um dia a mais 9.256 e a ordem só sem acento (a de antes) 8. Depois das partes B e C (a tela e a chave normalizada),
  com os mesmos JSON e JS: 552 casos, 1.233.805 valores, **0 divergências** (122 s). A dica das Finalizadas e as três
  mensagens da aba vêm das mesmas peças da tela (`gestao.dica_finalizadas` e `gestao.MSG_*`, revisão da parte A): a
  prova tinha a sua cópia do texto, e a tela podia mudar sem ela ver.

**Desempenho** (08/10, `test_client`, JSON do GitHub, quatro rodadas): fria 1,3 a 2,5 s, conforme a rede (baixar
~0,9 s ou mais + `json.loads` 0,32 s + contas ~0,1 s); quente 6 a 33 ms; um filtro de cima novo, 110 a 190 ms na primeira
vez; a conferência de 5 em 5 minutos, com o 304 do GitHub, 34 a 73 ms (antes do ETag, os mesmos 1,3 s da fria). Com
`NEXUS_PCM_GESTAO_FONTE` num arquivo LOCAL não há cópia em memória: cada clique relê os 14,7 MB (~0,4 s), então medir
com arquivo local não diz nada do servidor. As contas ficam guardadas pela versão do arquivo (`dataHash`) e pelos
filtros de cima normalizados (`gestao.chave`: sem maiúscula, as escolhas em ordem e o "considerar" sem datas no padrão,
então `?cliente=A&cliente=B` e `?cliente=b&cliente=a` dividem a entrada; `telas._G_CACHE`: 5 entradas por combinação,
o recorte, as tarefas do Plano, a base, a Fila e a aba; teto de 80, que limpa tudo MENOS a versão: sem ela o pedido
seguinte via "outra versão" e limpava de novo o que o anterior acabou de montar); a Fila, por meio dia (o atraso conta
do meio-dia). A rota da tabela de um tipo e as partes do Só atrasadas usam a mesma cópia da tela (o teste conta: um
recorte para a tela, a rota e a Fila). Versão nova do arquivo limpa tudo da velha: cada uma prende ~49 MB de tarefas.
Medido em 04/11 no PC com o JSON de verdade: o recorte sem filtro ~140 ms (um cliente, ~40 ms) e a aba ~80 ms, só na
primeira vez de cada filtro. A confiabilidade guarda à parte (`gestao_confiab`, até 40 combinações de cliente, usina e
cluster por cópia da Engenharia, refeita quando a de lá muda).

**O Relatório executivo** do painel é a Central de emissão do Nexus (`nexus/pcm/relatorio_exec/CLAUDE.md`): o botão da
barra leva lá.

## O processador por visita (19/10/2026)

Levi, 19/10/2026: "faça 2 e 3" (o PCM entre os pesos do Nexus). Medido no PC com o cadastro e o banco reais, cada visita
ao Gerar a semana gastava 0,34 a 0,39 s de processador e o Quadro 0,14 s; no notebook do servidor isso é várias vezes
mais, e enquanto uma tela é montada as outras esperam (o Python faz uma coisa de cada vez).

- **O serviço do cadastro é um só por arquivo e chave** (`auxiliar.servico`, `_SERVICOS`): cada visita montava um
  `Servico` novo, e o novo decifrava de novo as ~570 fichas (0,27 s). O serviço guarda o que decifrou até o arquivo do
  cadastro mudar (a marca do armazém).
- **As usinas por dia** (`observacoes.usinas_por_dia`): cada nome do Fracttal normalizado uma vez e cada regra
  compilada uma vez (`_casador`); eram ~28 mil normalizações por visita (a comparação de todos com todos). O resultado é
  o mesmo do `casa` (o teste compara com a conta de antes).
- **O tipo do Fracttal no Quadro** (`quadro._indice_de_tipo`): o índice (OS, tarefa) -> tipo das tarefas da Gestão PCM
  é feito uma vez por leitura dela (a mesma lista enquanto vale a cópia do `fonte.ler_gestao`).
- Depois: Gerar a semana 0,12 a 0,16 s e Quadro 0,05 s por visita, as páginas iguais byte a byte às de antes. Prova:
  `tests/test_pcm_e_registro_leves_19_10.py`.

## Armadilhas já vividas

- **Endereço nunca a partir da raiz** (porta única, 09/10/2026): debaixo do `/nexus` (o servidor até a fase 4; hoje na raiz, e o prefixo é a volta) um
  `/t/pcm/...` cru caía na plataforma de Performance. Os links e formulários de Gerar, Publicar, Quadro, Reprogramar e
  Semana saem com `{{ raiz }}`/`url_for`/`|na_raiz`; os redirecionamentos de `telas.py`, com `na_raiz` (só a parte do
  caminho: a consulta montada por `urlencode` vem depois).
  Regra completa em `nexus/casca/CLAUDE.md` (o prefixo `/nexus`); o esquecimento quebra `tests/test_prefixo.py`.
- **Gerar duas vezes a mesma semana distorcia tudo:** na S40, 415 tarefas viraram reprogramadas, e todas ganharam +1
  no "Nº vezes". Por isso a rodada parte do histórico de **antes** da semana (`historico_banco.montar`: só as semanas
  anteriores; na reserva, `geracao.preparar_historico`).
- **O arquivo de histórico do PC não é registro do que foi a campo:** guarda toda geração (a S41 de 02/10 08:26, que
  nunca foi ao campo, está lá), perdeu a W35 inteira e não se corrige sozinho. Daí o histórico vir do banco.
- **Carga máxima do dia: 70% (16/10/2026, já na W43, que o PCM regera pelo Nexus à noite; Levi: "70% HH por dia" e
  "quero que funcione para o w43"):** o motor do PCM
  (`CARGA_MAX_DIA`) programa até 6,15 h por equipe e dia (era 80%, 7 h); a noite segue em 80%. A conferência
  (`comparar.CARGA_MAX_DIA`, `CAPACIDADE_H`, `DIA_DO_MOTOR_MIN`) usa a mesma conta, e o teste de contrato prende as duas.
  Na W43 com a leitura das 12:23: de 1.232 para 1.220 blocos e 10 tarefas a mais na pendente (a maioria dos dias de
  equipe já não enchia; 19 passam de 6,15 h pelas corretivas forçadas; desde 13/11/2026 a corretiva também respeita os
  70% e o que não couber vira pendência, `motor/README.md`). Junto, o robô do PCM deixou de mudar a tarefa de
  dia (rolagem desligada, cascata da OS nova só no mesmo dia): a tarefa de sexta fica no dia dela até o fechamento.
- **Cota do Fracttal:** 200 pedidos por minuto para a **empresa inteira**, divididos com o App de Campo. O motor anda
  a 1 por segundo, e a tela pede confirmação no horário de campo (seg a sex, das 06h às 18h). Cada leitor do motor tem
  a sua variável de ritmo: o `gerar_bd_via_api` lê a `FRACTTAL_INTERVALO_S` e o `fonte_bd_api` (a leitura da semana,
  5 páginas em paralelo) a `PROG_API_INTERVALO_S`, que sem valor fica em 0,42 s (~143/min). Até 16/10/2026 o Nexus só
  mandava a primeira, e a W43 de prova das 15:14 levou HTTP 429 em 9 s, com a cota já quase cheia de outros: o
  `_ambiente` manda as duas, e o teste confere toda variável `*_INTERVALO_S` que os leitores leem. Motor novo do PCM com
  outra variável de ritmo quebra o teste.
- **Dois Fracttal no mesmo processo se quebram:** o `FRACTTAL_BASE_URL` do motor tem `/api/` e o do OS Creator não.
  Por isso o motor roda em subprocesso, com ambiente próprio e sem as variáveis `NEXUS_*`.
