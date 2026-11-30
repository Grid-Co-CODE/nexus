# Visão do gestor (Usinas 360°), rodada 1 — 30/11/2026

## Por quê

Levi, 30/11/2026, com o pedido do Painel do Gestor de Contrato: o gestor precisa de um raio-x da carteira dele para
cobrar antes de o problema chegar ao cliente — "Alerta quando PR baixo sem OS aberta: ofensor não mapeado"; "Alerta
quando PR baixo com muitas OS abertas: campo não executando o que engenharia pede"; o gráfico das OS por dia "permite
cobrar PCM quando backlog estiver exorbitante antes de chegar ao cliente"; os chamados em aberto com a última
atualização. "Se inspire na visão dos responsáveis para criar essa visão!"

## Rodadas (combinado com o Levi)

1. **Esta:** raio-x PR × OS com os dois alertas, o gráfico das OS da semana e os chamados em aberto com o relatório.
2. ~~Depois: os entregáveis~~ — entraram na rodada 1 (3ª revisão da maquete, abaixo).
3. Depois: a IA nos contratos (depende dos textos dos contratos, que o Nexus não guarda hoje).

## Quem vê

Administradores e gestores de contrato (Levi: "só vai aparecer para administradores e gestores de contrato"). Gestor de
contrato = a pessoa do login é o `gestor_contrato_id` de alguma usina do cadastro (não há setor "gestor de contrato").
O item do menu só aparece para eles: o `setor_telas.acesso()` acrescenta a tela à pessoa que é gestora no cadastro, como
já faz com o Radar da Zeladoria (`ZA.aprovado`). O cliente nunca. Quem abre o endereço sem ser um dos dois leva 403 com
a regra escrita.

**Abre nas usinas dele, com o filtro para ver tudo** (Levi: "nas dele, com filtro para ver tudo"): o filtro "Gestor de
contrato" (digitável, o padrão Nexus) vem no próprio gestor; "Todos" mostra a carteira inteira. O administrador sem
usina abre em "Todos".

## Como fica (o desenho do Painel do responsável)

```
Usinas 360° · Visão do gestor
<nome do gestor>   Gestor de contrato · N usinas · N clientes · N equipes
[Gestor de contrato ▾] [Cliente ▾] [Equipe ▾] [usina…]                  [Gerar relatório]
[Ofensor não mapeado N] [Campo não executando N] [OS em aberto N · N atrasadas]
┌ Raio-x por usina (2/3) ─────────────────────┐ ┌ Chamados em aberto (1/3) ──────────┐
│ usina · PR × previsto · OS abertas · atras. │ │ por usina · OS · equipamento ·      │
│ · sujidade · vegetação · alerta (centraliz.)│ │ aberto há | atualizado (coluna)     │
└──────────────────────────────────────────────┘ └─────────────────────────────────────┘
┌ OS por semana ‹ › (largura toda; um grupo de 3 colunas por semana, as últimas 8) ──────┐
│ W42 ... W49 (e as datas embaixo): tarefas programadas / criadas / executadas; clique = a gaveta │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```
Maquete aprovada: `docs/mockups/visao-do-gestor/visao-do-gestor.html` (não sobe: nomes inventados).

## As regras (confirmadas pelo Levi em 30/11/2026: "isso, pode seguir com essas regras")

- **PR baixo** = PR do mês abaixo do PR previsto (a régua que a Visão do responsável já usa como atenção).
- **Ofensor não mapeado** = PR baixo e nenhuma OS aberta que **mapeia a perda**: corretiva, corretiva emergencial,
  religamento ou religamento remoto (decisão minha, proposta ao Levi em 30/11: o religamento aberto também mostra que o
  COS já viu a perda; preventiva e zeladoria não explicam a perda).
- **Campo não executando** = PR baixo e **5 ou mais OS atrasadas** (programada há mais de 10 dias e não feita, a régua do
  PCM).
- **OS por semana** (Levi, 30/11, revendo a maquete: "quero que apareça por cada agrupamento de coluna dessa seria uma
  semana [...] W49, aí mostra embaixo desse W49 quais são os dias [...] se o cara for clicar em cima, vai abrir uma barra
  lateral explicando direitinho, bonitinho. Cor em cinza dá tanto [...]"): cada grupo de três colunas é uma semana ISO
  (segunda a domingo; "W49" e, embaixo, "30/11 a 06/12"), as últimas 8 semanas com a corrente à direita e setas para as
  anteriores; o número em cima de cada coluna. Conta **OS distintas**: programadas pela data programada, criadas pela
  data de criação, executadas pela data em que foram finalizadas. **O clique numa semana abre a gaveta lateral**: cada
  cor com o número e o que ela quer dizer ("70 programadas: as OS que estavam na programação desta semana..."), a taxa
  executadas ÷ programadas, o dia a dia da semana (as três contas por dia) e "onde mais ficou para trás" (as usinas com
  mais OS programadas e não executadas na semana). Proposta minha: as 8 semanas e o "onde mais ficou para trás".
- **Chamados em aberto** (Levi, 30/11, revendo a maquete: "volta como estava antes [...] em vez de botar atualizado há
  tantos dias, bota uma coluna do lado [...] a parte de chamadas vai para o lado direito do raio-x da usina e a OS da
  semana vai para baixo, um pouquinho maior [...] a parte de chamadas está repetindo tanto em cima quanto embaixo"): o
  quadro do Painel do responsável, à direita do raio-x, por usina (com o cliente e a equipe na linha da usina), o mais
  antigo primeiro; cada chamado com a OS, o equipamento e o status, e duas colunas à direita: **Aberto há** e
  **Atualizado** (há quanto tempo foi a última observação do chamado no OS Creator; sem observação, vale a abertura; 10
  dias ou mais em vermelho). O número dos chamados fica só no quadro: **não há número de chamados no alto da tela**.
- **Gerar relatório**: o PDF no padrão Grid (o mesmo do Exportar do Painel) e o Excel, com os filtros da tela.

## Revisão da maquete (Levi, 30/11/2026)

"tem que ter detalhado. Assim, coração tem 12 programados, 3 executados. Quais são? [...] a gente tem que ir por
tarefas, não por OS [...] no raio-x das usinas, eu quero as colunas centralizadas, exceto a coluna usinas [...] o
ofensor não mapeado pode aparecer de uma forma mais detalhada [...] na parte de performance, análise das usinas, ao
clicar na usina, tem ofensores [...] aproveitar isso para trazer para cá também [...] E aí traz a questão da zeladoria,
né? Sujidade e vegetação." Vale por cima do que diz o resto deste documento:

- **O gráfico e a gaveta contam TAREFAS**, não OS: programadas pela data programada, criadas pela criação, executadas
  pela data em que a tarefa foi finalizada. A gaveta tem "Usina por usina" (programadas · executadas), e cada usina
  abre a lista das tarefas dela: a OS, a tarefa, o tipo, o técnico (quando a fonte traz), o dia programado e a
  situação (Executada, Em progresso, Pausada, Não iniciada).
- **Raio-x**: as colunas Usina · PR × previsto · OS abertas · Atrasadas · **Sujidade · Vegetação** · Alerta. Sujidade e
  vegetação são as do Painel do responsável (a leitura da ronda, com a régua de lá). **Todas as colunas centralizadas,
  cabeçalho e valores, menos a Usina.**
- **O ofensor detalhado**: o clique no "Ofensor não mapeado" abre embaixo da linha a cascata da **Análise da usina** do
  mês (a mesma da Performance › Análise das usinas: a `/api/cascata` da plataforma): quanto ficou abaixo do possível
  e em quê — irradiação abaixo da prevista (externo), trackers parados, desligamentos (rede e equipamento) e **o não
  explicado (o ofensor não mapeado)** — mais os ofensores ainda em aberto (trackers, strings) e o link para a Análise
  da usina. Lido no clique, nunca no pedido da página (a cascata da plataforma consulta as OS do Fracttal).

## Revisão da maquete, 2ª (Levi, 30/11/2026)

"se o nome da tarefa for grande, pode aumentar esse tamanho da barra lateral [...] esse dia a dia aí, se não tem uma
informação concreta, ele não serve [...] pode ser recolhível [...] tanto isso quanto as contagens. Porque se eu já
cliquei na semana, eu já sei [...] usina por usina [...] Sujidade é de nota 1 a 5, vegetação é de 1 a 5 [...] no 2 já
fica amarelo, a partir do 3 para frente já fica vermelho." Vale por cima do resto:

- **A gaveta é enxuta**: no topo, a semana e as três contas numa linha só; "O que cada cor conta" e "Dia a dia" vêm
  RECOLHIDOS (abrem no clique); o corpo é o "Usina por usina". A gaveta alarga para caber o nome inteiro da tarefa numa
  linha (de 420 px até 62% da tela), sem cortar.
- **Sujidade e vegetação são a NOTA de 1 a 5** da ronda (a mesma leitura do Painel do responsável), com a cor que o Levi
  ditou: **1 verde, 2 amarelo, 3 ou mais vermelho**; sem leitura, "—" neutro. ATENÇÃO: o Painel do responsável hoje
  pinta pela régua das Rondas (`visao.criticidade`: 5 crítico, 4 atenção) — perguntado ao Levi se a régua dele vale
  também lá (uma régua só).

## Revisão da maquete, 3ª (Levi, 30/11/2026)

"tá repetindo o dia da semana e tá repetindo o dia do mês [...] é o dia lá da programação? [...] Se tiver passado do dia e
não tiver feito, então a situação vai ficar como atrasada [...] E cadê a parte de contratos aí também? [...] Pesquise em
comando contratos." Vale por cima do resto:

- **Na lista de tarefas da gaveta, a coluna "Programada"** é o dia em que a tarefa foi programada, só a data ("02/12").
  **Situação**: Executada (verde; finalizada), Em progresso, Pausada (amarelo), **Atrasada** (vermelho: o dia programado
  já passou e a tarefa não foi finalizada nem está pausada), No prazo (o dia ainda não chegou).
- **O quadro Contratos entra NESTA rodada** (a rodada 2 de antes vira parte dela), lendo o **Comando › Contratos**
  (`contratos_tela._base()` + `controle.com_datas`/`edicao`: o Calendário de obrigações com o vencimento, o status, a
  entrega e as recorrências "5º dia útil"; os Adicionais com o BM, a resposta e a NF; o aniversário do contrato), só dos
  clientes das usinas do filtro: um cartão por cliente com as usinas, a vigência e o aniversário; os entregáveis e as
  medições do mês (relatório de manutenção, relatório de performance, BM) com o prazo e a situação (entregue, a vencer
  em N dias, atrasado N dias, sem data); os adicionais aprovados sem NF; e os botões **Abrir contrato** (o Comando ›
  Contratos daquele cliente) e **Pasta** (a pasta do contrato no SharePoint, a da planilha). No alto do quadro: os
  atrasados, os a vencer em 7 dias (a antecedência da planilha), os adicionais sem NF, os aniversários em 60 dias.
  O que o Contratos não guarda não se inventa: a data de aprovação do BM mensal e a NF da mensalidade não existem lá
  (só nos adicionais) — o cartão mostra o status da obrigação de medição como está na planilha.
- **A IA nos contratos fica para a rodada seguinte** (depende do texto dos contratos; hoje só as regras lidas de 5
  clientes).

## De onde vem cada número (nenhuma régua nova além das três acima)

- PR e previsto: `campo_resp.visao_responsaveis()` (a meta do mês, `metas()`); OS abertas e atrasadas: o bloco
  Manutenção da mesma conta (`manutencao.tarefas_por_usina`, `fato_tarefa_os`); "corretiva aberta" pelo tipo da tarefa.
- OS da semana: o arquivo da Gestão PCM (`pcm/fonte.ler_gestao_sem_esperar`: `criacao`, `dataProg`, `dataFinal`,
  `estado`, `cliente`, `usina`, `cluster`), **sem esperar** o download (o 16/11 e o 30/11: até 30 s do GitHub); sem a
  cópia ainda, o quadro diz "carregando" e tenta de novo.
- Chamados: `fato_chamado` (abertos, por usina) + o cadastro (cliente, equipe) + `os_creator · chamados_obs` (a data da
  última observação).
- Gestor de cada usina: `visao._Base().gestor_da_usina`.

## Restrições

- Sem Fracttal no pedido da página; sem esperar download na frente da pessoa.
- Filtros digitáveis (`lista-sugestoes.js`); tema navy; sem emoji; pt-BR.
- O número de cada quadro é o da tela dona (o PR da meta, as OS do bloco Manutenção, os chamados do fato).

## Caminhos considerados (escolhido: A)

- **A, escolhido: tela nova na Usinas 360°** (`/t/campo/gestor`), no desenho do Painel do responsável, lendo as contas
  que ele já lê. É o pedido ("dentro do usinas 360"; "se inspire na visão dos responsáveis").
- B: crescer a Visão gerencial (teste) do Comando — é por carteira/cliente e mora no Comando; não é a visão do gestor.
- C: um modo a mais na Visão do responsável — o recorte é por Responsável O&M, não por gestor; misturaria os dois.

## Decisões minhas (da conferência do desenho; o Levi confere lendo)

- **Atrasadas contam OS**, não tarefas (`atrasadas_os` do bloco Manutenção): a usina com uma OS de seis tarefas
  atrasadas conta 1. O número do alto ("N atrasadas") é o mesmo.
- **Sem PR ou sem previsto** (começo do mês, usina sem meta): a usina fica fora dos dois alertas e a linha diz "sem
  dado" (regra da casa: sem dado não se inventa).
- **Chamados em aberto** = a régua do quadro "Chamados abertos" do Painel (`responsaveis.chamados`); "aberto há" conta
  da abertura do chamado; o chamado sem usina ligada fica no grupo "Sem usina".
- **O gestor do login** pelo e-mail da ficha (como o responsável, `pessoa_do_login`); vale só usina mobilizada; o
  administrador que também é gestor abre nas dele.
- **OS da semana** segue os filtros da tela (gestor, cliente, equipe, busca); a OS da Gestão PCM liga à usina pelo
  de-para do Fracttal (`lig.usina_do_fracttal`); OS cancelada não conta; a semana vai de segunda a domingo (a semana ISO,
  a mesma do Quadro).
- **Gerar relatório**: um PDF só, no padrão do Exportar do Painel (`campo/painel_relatorio.py`), com os três quadros e os
  filtros aplicados; e o Excel com as listas (raio-x e chamados).

## O que fica com quem constrói

- As contas em funções puras (os alertas, as OS por dia, a última atualização do chamado), testáveis sem banco.
- O gancho do menu (a pessoa gestora no cadastro ganha a tela) e o 403 com a regra.
- Medir a 1ª abertura fria e a quente (`DESEMPENHO.md`).
