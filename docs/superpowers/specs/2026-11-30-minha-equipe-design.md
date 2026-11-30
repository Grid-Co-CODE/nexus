# Minha equipe e o Painel do responsável como entrada (Usinas 360° › Visão do responsável), 30/11/2026

## Por quê

Levi, 30/11/2026: "Eu quero fazer algo legal para que o supervisor consiga tocar por aqui, entendeu? Ver o que a equipe
dele está fazendo agora [...] Quais são as horas que estão pausadas, abertas, ver qual é o backlog, conseguir ver algum
problema, criar uma caixa de entrada para alguém. A gente tem que deixar o mais direto para a pessoa que está tocando
ali". O supervisor (o Responsável O&M) passa a ter uma porta só: o Painel dele abre sozinho, e dali ele vai à semana da
equipe, sem montar filtro no Quadro do PCM nem no Mapa de equipe.

## O que muda

1. **O responsável cai no Painel dele na 1ª abertura do Nexus.** "Toda vez que ele abrir o Nexus, ele vai direto para o
   painel [...] só na primeira abertura, não precisa ser a cada atualização".
2. **Sai a barra "Por responsável | Painel | Visão geral".** À esquerda do "Exportar relatório" (que fica na ponta
   direita) entram "Visão em tabela" (a Visão geral de hoje) e "Minha equipe".
3. **Minha equipe**: uma página nova da Visão do responsável com o kanban da semana (o Quadro da semana do PCM) só com
   as equipes dele, filtrável por equipe; embaixo, OS pausadas, últimas rondas, backlog e pendências; na coluna da
   direita, onde cada técnico está agora (o último ponto do Nexus Field); e o "Pedir" que abre uma demanda na Caixa de
   entrada. Levi: "o botão Minha Equipe vai abrir aquele Kanban da programação semanal do quadro da semana do PCM. E aí
   vai estar escrito ali qual é a equipe [...] a pessoa pode filtrar por equipe. E embaixo desse Kanban aí pode ter OS
   pausadas, últimas rondas, backlog, pendências da equipe. Na coluna lateral, uma coluna de localização da equipe".

## Metas, não metas e o que seria falha

- Meta: o supervisor abre o Nexus e, em 2 cliques no máximo, vê a semana da equipe dele, onde cada técnico está e o que
  está travado, e pede algo a um setor sem sair dali.
- Meta (Levi, 30/11/2026, vendo a maquete): **reprogramar pela Minha equipe, arrastando**. "a pessoa arrasta, já vai
  preencher o dia e a pessoa só preenche o turno"; "clicando na tarefa aparece a mesma coisa que aparece lá no PCM [...]
  a tarefa, a descrição da tarefa, o técnico não consegue fazer, qual é a trajetória". É a MESMA janela e a MESMA fila de
  reprogramação do Quadro (`pcm-quadro.js`, a `q-det` e a `q-fila`), com a regra de lá: grava o administrador ou o setor
  PCM; o supervisor (Responsáveis UFV) marca o motivo e monta a fila para copiar ao PCM (16/10/2026). O arrastar é do
  componente, então vale também no Quadro do PCM (o mesmo código nas duas telas).
- Não meta: regra nova de dado. Cada número vem da tela dona (o Quadro, o Painel, o Mapa de equipe, as Rondas, o
  Acompanhamento PCM), com a régua de lá.
- Falha mesmo funcionando: a página lenta (ela junta 5 fontes), a posição do técnico aparecendo sem o registro da LGPD,
  um número diferente do da tela dona, ou o responsável perdido por não achar mais a Visão geral ou o "Por responsável".

## Restrições (do código, não negociáveis)

- **LGPD da posição**: toda tela que mostra posição grava antes a linha do acesso (`equipe_tela._registrar_acesso`); sem
  o disco, a coluna não mostra posição e diz por quê (`SEM_REGISTRO`). Só técnicos das equipes dele; o cliente nunca.
- **Demanda**: só com login de pessoa (Microsoft ou Fracttal), nunca a senha de administrador (`demandas._quem`); um
  setor por demanda, com a pessoa daquele setor; a OS tem de estar aberta ou em verificação numa das usinas escolhidas.
- **Quem abre**: o mesmo portão da Visão do responsável (`campo/responsaveis`, os setores marcados em Base › Acessos e o
  administrador); a rota nova fica debaixo de `/t/campo/responsaveis/` e herda o portão.
- **Sem Fracttal no pedido**: tudo pelas cópias (o `banco_dados.json` do robô do PCM com a cópia de 5 min do
  `pcm/fonte.py`, a Visão do responsável de 5 min, o diário em memória do Mapa de equipe, a fila da Aprovação).

## Caminhos considerados (escolhido: A)

- **A, escolhido: página nova na Visão do responsável** que lê o Quadro (`pcm.telas._ctx_quadro`) com o filtro das
  equipes dele e as fontes que o Painel e o Mapa já leem. Reaproveita o desenho do cartão do Quadro (o kanban passa a ser
  um pedaço incluído pelas duas páginas) e não mexe no Quadro do PCM.
- B: pôr a coluna da posição e os blocos dentro do Quadro do PCM com `?resp=`. Mais rápido, mas muda a tela do PCM para
  todos e mistura o trabalho do PCM com o do supervisor.
- C: o kanban dentro do próprio Painel. Pesa a tela que agora abre primeiro.

## Como fica

### 1. A 1ª abertura (decisão minha, para o Levi conferir)

"Abrir o Nexus" = a 1ª página da aba ser o Início. Toda página do Nexus marca `sessionStorage["nexus.aberto"]`; o Início,
para quem é responsável, olha a marca ANTES de marcar: sem ela (a aba acabou de abrir o Nexus), vai para o Painel com
`location.replace` (o Voltar não volta ao Início). Atualizar a página, voltar ao Início pelo menu ou abrir o Nexus por um
link direto (o e-mail da Segurança, o card de uma OS) não redireciona. "Quem é responsável" = a pessoa do login é o
Responsável O&M de alguma usina mobilizada (`_responsavel_logado_pelo_cadastro`, só o cadastro, sem a conta da Visão) E
abre a Visão do responsável pelo portão. O administrador pela senha não tem pessoa: não redireciona.

### 2. Os botões do Painel

```
[Responsável O&M ▾] [Cliente ▾] [busca]      [Visão em tabela] [Minha equipe] [Baixar dossiê] [Exportar relatório]
```
- A barra vira botões, sempre à esquerda do Exportar, cada tela oferecendo as outras (decisão minha, depois da
  conferência do desenho):
  - no Painel: "Visão em tabela" e "Minha equipe";
  - na Visão em tabela (a Visão geral): "Painel" e "Minha equipe" (este só com um responsável escolhido);
  - no responsável "Todos": a tabela que compara os responsáveis (o "Por responsável" de hoje), com "Painel" (o de
    todos) e "Visão em tabela" (a de todos). Nenhuma entrada de hoje se perde.
- Quem é responsável e escolhe "Todos" segue indo para a Visão em tabela de todos, nunca para a comparação (a regra de
  12/10/2026 em `responsaveis()`).
- "Minha equipe" existe só com UM responsável escolhido (no Painel de outra pessoa o botão diz "Equipe"): em "Todos"
  seriam todas as equipes e a posição de todos os técnicos de uma vez.

### 3. Minha equipe (`/t/campo/responsaveis/equipe?responsavel=<nome>`)

```
Minha equipe · <responsável>                         semana 30/11 a 04/12 · publicada no App
[Equipe: todas as 3 ▾ (digitável)] [busca OS, usina]   Abrir no Quadro da semana ↗   [Pedir a um setor]
 41 h programadas · 12 h abertas · 6 h pausadas · 23 h finalizadas
┌──────────────────────────────────────────────────────────────┬──────────────────────────┐
│ Seg 30/11   Ter 01/12   Qua 02/12   Qui 03/12   Sex 04/12      │ Onde a equipe está agora │
│ [cartão]    [cartão]    ...                                    │ ● nome · Na usina        │
│  OS · estado · tipo · usina · tarefa · equipe · técnico · h    │   <usina>, hoje às 09:42 │
├──────────────────────────────────────────────────────────────┤ ● nome · Em deslocamento │
│ OS pausadas │ Últimas rondas │ Backlog │ Pendências            │ ○ nome · Sem sinal há 1 h│
└──────────────────────────────────────────────────────────────┴──────────────────────────┘
```
- **Kanban**: o do Quadro, só com as tarefas **das usinas do responsável** (as do cadastro em que ele é o Responsável
  O&M, `usinas.responsavel_om_id`, pela usina da linha, que o robô reescreve do cadastro a cada rodada). **Não** pelo
  `resp` do Quadro: lá é o Gestor de Contrato desde 09/10/2026 (`motor/programacao_v7.py:634`), e não pelo `cluster`
  só: a usina de equipe fora do padrão "UF Região NN" vem com o `cluster` vazio (`pcm/auxiliar.py`) e sumiria. As
  pendentes (não couberam) pela mesma regra. O cartão é o do Quadro com a **equipe** e o **técnico** da OS (`resp_os`)
  a mais ("vai estar escrito ali qual é a equipe"). O clique abre o card da OS do Nexus (o mesmo do Painel), não a
  janela de reprogramar. O "Abrir no Quadro da semana" leva as equipes dele (`equipe=`): o Quadro não filtra por usina,
  e 78 das 80 equipes têm um Responsável O&M só (medido em 23/11/2026).
- **O clique no cartão** abre a janela do Quadro (a tarefa, a descrição, o motivo "o técnico não consegue fazer", a
  trajetória e o Reprogramar); **arrastar o cartão para outro dia** abre a mesma janela com o dia já escolhido e o foco
  no turno. O Gravar volta para a Minha equipe (e não para o Quadro).
- **Filtro de equipe**: só as equipes das usinas dele, no padrão Nexus (a `lista-sugestoes.js`, a lista colada no
  campo, digitável; Levi: "aparece uma lista feia, não tá no padrão Nexus"), com "Todas as equipes" primeiro e cada
  equipe depois; escolher aplica na hora (a página volta com a equipe, as horas e as contas refeitas).
- **O clique num técnico da coluna da direita marca na semana as OS do lugar dele** (Levi: "assim que clicar vai marcar
  as OS desse lugar na programação semanal"): na usina, as OS daquela usina; fora de usina (em deslocamento, parado,
  sem sinal), as OS dele (o técnico da OS). Clicar de novo desmarca.
- **Horas**: as somas do Quadro por estado (programadas, abertas = não iniciada + em progresso, pausadas,
  finalizadas), do filtro aplicado.
- **OS pausadas**: as tarefas "Pausada" do Quadro da semana e as OS paradas por motivo do PCM ou pela justificativa do
  App (`manutencao.todas_paradas`, a mesma do Painel), uma linha por OS, com o motivo e há quanto tempo.
- **Últimas rondas**: por usina dele, a última ronda (o dia, quem fez), ordenadas pela falta (Levi: "Primeiro aparecer
  as que não tem rondas [...] E depois aparecer as que mais dia sem rondas"): as usinas sem ronda nenhuma em cima, depois
  da que está há mais dias sem ronda para a de ronda mais recente.
- **Backlog**: as OS abertas há mais de 25 dias das equipes dele (o Radar de Backlog do Acompanhamento PCM, `IDADE_BACKLOG`)
  e, à parte, as que não couberam na semana (as pendentes do Quadro).
- **Pendências**: as OS atrasadas (a régua do Painel, mais de 10 dias) e as OSs em verificação esperando concluir.
- **Onde a equipe está agora**: os técnicos das equipes dele, um por linha, com a situação do Mapa de equipe (na usina,
  em deslocamento, parado fora de usina, sem sinal, sem posição hoje, sem permissão), o lugar e a hora; "ver percurso"
  abre o Mapa de equipe no técnico. A linha da LGPD (`abriu_mapa`) é gravada ao montar a coluna e a cada atualização
  (como o Mapa: uma por abertura), com o responsável do filtro. Atualiza sozinha a cada 2 minutos, sem recarregar.
  Quem abre a Minha equipe de outro responsável vê a posição da equipe dele: desde 27/11/2026 o Mapa de equipe é de
  todos os setores da Grid (Levi: "Quero o mapa de equipe liberado para todo mundo"); o cliente nunca.
- **Pedir a um setor**: a Nova demanda da Caixa de entrada (`_demanda_nova.html` + `demandas.js`), no botão do alto e
  no "Pedir" de cada linha dos blocos (já com a usina e a OS).

## O que fica com quem constrói

- Extrair o kanban do `pcm/quadro.html` para um pedaço incluído pelas duas páginas sem mudar o HTML do Quadro (os testes
  do Quadro conferem).
- A conta das horas por estado e as listas dos blocos em funções puras (testáveis sem banco).
- Os testes de cada bloco contra a tela dona (o mesmo número), o do portão, o da LGPD (sem registro, sem posição) e o
  da 1ª abertura (o redirecionamento só sem a marca da aba).
- Medir a 1ª abertura fria e a quente (o `DESEMPENHO.md`); o alvo é a quente abaixo de 1 s.
