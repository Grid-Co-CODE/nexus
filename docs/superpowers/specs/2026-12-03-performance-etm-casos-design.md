# ETMs em casos (Performance › ETMs) — desenho

03/12/2026. Pedido do Levi, no chat de ETM da Performance. Mockup aprovado: `docs/mockups/etm-casos.html` (abre direto no
navegador; os sinais do robô são do ensaio real de nov/2026, as OS, as pessoas e as datas são de exemplo). Este desenho
substitui o miolo da tela de 26/10/2026 (`2026-10-26-engenharia-etm-design.md`), que veio da Engenharia em 24/11/2026.

## 1. Por quê

Levi, 03/12/2026: "Tem quatro perfis que acessariam essa página: 1 - Robô: sugestiona pegando dados do BD_Thopen ou
BD_Performance do Nexus. Ele vai apontar possíveis falhas de dados para o analista pegar mais rápido. 2 - O analista: vai
dizer qual ETM está com problema, vai criar um fluxo de OSs e preencher a informação. 3 - O analista de ETM: ele vai ver o
problema que o analista passou e vai criar OSs colocando aquela OS como OS pai, vai comentar e dar um diagnóstico. 4 - O
usuário comum que a informação interessa, como um engenheiro, um gestor, um supervisor etc. Não quero que faça várias
visões para várias pessoas e sim uma plataforma que as pessoas consigam usar, se comunicar, abrir OS, identificar
problemas, abrir demandas e atualizar problemas, e que essa informação seja exportável."

E, sobre o caso: "Um problema de ETM pode ter mais de uma OS, seria interessante linha do tempo com OSs e comentários e
caso seja resolvido e volte mostra esse histórico novamente!"

A tela de hoje gira em torno da OS: uma ETM só existe como problema quando alguém já abriu a OS. A falha que ninguém viu
não aparece, a suspeita descartada se perde e a história se espalha por OS soltas. O robô precisa de um lugar para pôr a
suspeita antes da OS, e as pessoas, um lugar só para conversar sobre aquela ETM.

## 2. Objetivos, não objetivos, anti-objetivos

**Objetivos**
- Um **caso** por usina com ETM com problema, do primeiro sinal até resolver, com todas as OS, comentários, demandas e o
  diagnóstico numa linha do tempo; se a ETM falhar de novo, o MESMO caso volta, com a história inteira.
- Um **robô** que lê os dados diários do PG e sugere o caso, para o analista pegar a falha mais cedo.
- **Uma tela só** para os quatro perfis; o que muda por pessoa é só quais botões aparecem.
- Tudo **exportável** em planilha.

**Não objetivos (agora)**
- A regra 5 do robô (GHI da ETM longe do satélite): fica para depois do ensaio dela (5.4).
- Mudar a coleta, os BDs ou o que o coletor grava. O robô só lê.

**Anti-objetivos (falha mesmo que funcione)**
- **Alarme falso.** Em 21/09/2026 o Levi derrubou o alarme do mês na plataforma porque pintava de vermelho estação que
  lia 1.200 W/m² naquele minuto ("tá criando alarme falso para nada"). O robô sugere pouco e certo: só com o sinal
  repetido (3 ou 5 dias), uma sugestão por usina, e o "Não é falha" cala aquela regra.
- **Telas por perfil.** Não fazer uma visão do analista e outra do gestor.
- **Dado inventado.** Sem dado o robô diz que não tem dado; nunca preenche nem grava BD.
- **História perdida.** Nada do que já existe (OS, comentários da OS, marcações, comentário avulso, demandas) some na
  virada: a linha do tempo do caso lê o que existe; o livro novo só guarda o que é novo.
- **Duas fontes do estado.** O estado da ETM é o do caso. Marcação por OS que decida o mesmo que o caso não fica (6.2).

## 3. Caminhos considerados

| Caminho | Como seria | Por que ficou ou saiu |
|---|---|---|
| **A. O problema no centro (escolhido, Levi 03/12/2026)** | O caso é a unidade; nasce do robô, de uma pessoa ou de uma OS de ETM nova; guarda as OS (várias), comentários, demandas, diagnóstico; fecha pela conferência; volta quando a ETM falha de novo | É o único que dá lugar à suspeita antes da OS, ao descarte com motivo e à história de uma ETM ao longo do tempo. Custa um livro novo no banco |
| B. A OS no centro (como é hoje) | O sinal do robô vira selo no cartão da usina até alguém abrir a OS; tudo pendurado na OS | Menos coisa nova, mas a suspeita descartada e o problema sem OS não têm onde ficar, e "várias OS de um problema" vira OS soltas |
| C. O caso como demanda da Caixa de entrada | Cada problema vira uma demanda do Comando | A demanda é um pedido de pessoa para pessoa, com dono e prazo; não tem a ETM, o ciclo, o robô nem a conferência. Fica como ela é: uma ação dentro do caso |

## 4. O caso

### 4.1 Unidade: um caso por usina, para sempre

O robô enxerga a **aba** do BD, que é da usina (um IPOA e um GHI por aba), não a ETM; a tela de hoje, o chat e o comentário
avulso também são da usina. Por isso o caso é **da usina** (`usina_id` do cadastro), um só para sempre: quando a ETM volta
a falhar, o mesmo caso abre um **ciclo** novo. Cada ciclo diz **qual ETM** (uma ou mais): na usina com uma ETM no
Fracttal, ela entra sozinha; na que tem mais de uma, quem confirma escolhe (campo digitável); na que não tem ETM no
Fracttal, o caso segue com o aviso "ETM sem cadastro no Fracttal" e sem abrir OS (Confirmar sem OS, 4.2).

Ligação, por UM caminho só para tudo que é OS e ETM: o ligador geral dos fatos (`fatos.Ligador.usina`, o que a Engenharia
já usa nas OS: o de-para do Fracttal pelo nome e depois a regra do código, `equipamento.usina_do_codigo`). A aba liga pelo
de-para do cadastro (`BD_Thopen · aba` / `BD_Performance · aba`, o mesmo da conferência). Aba ou OS que não liga não vira
caso: entra na conta "sem ligação" do "!" da tela (regra 4 do `nexus/dados`: não liga = vazio). Várias abas da mesma usina
vão ao mesmo caso; o sinal diz a aba.

### 4.2 Estados e transições (a lista completa; o que não está aqui é proibido)

| De | Para | Quando | Quem |
|---|---|---|---|
| (sem caso), Resolvido, Descartado | **Sugerido** | o robô disparou (Descartado: só depois do silêncio, 5.3), ou alguém apontou | robô, qualquer pessoa com a tela |
| (sem caso), Sugerido, Resolvido, Descartado | **Aberto** | apareceu uma OS de ETM nova da usina no Fracttal (alguém já confirmou ao abrir a OS) | leitura do Fracttal |
| Sugerido | **Aberto** | Confirmar (abrindo a OS pai, ligando uma que existe, ou Confirmar sem OS) | analista |
| Sugerido | **Descartado** | Não é falha, com motivo e o prazo do silêncio | analista |
| Aberto | **Em tratamento** | a 1ª OS filha ou o 1º diagnóstico do ciclo | automático |
| Aberto, Em tratamento | **Em conferência** | todas as OS pai do ciclo concluídas no Fracttal (e há pelo menos uma) | automático |
| Em conferência | **Resolvido** | a conferência passou (6.1) | robô |
| Em conferência | **Em tratamento** | a conferência reprovou, ou o robô disparou uma regra com dias depois da última conclusão | robô |
| Em tratamento (depois de reprovar) | **Em conferência** | só com uma conclusão NOVA depois da reprovação (OS pai nova concluída, ou filha concluída) | automático |
| Aberto, Em tratamento, Em conferência | **Resolvido** | Resolver à mão, com comentário | analista, analista de ETM |
| Resolvido | **Aberto** | Reabrir, com comentário opcional (ciclo novo) | analista, analista de ETM |
| Aberto, Em tratamento, Em conferência | **qualquer outro dos três** | **Mover à mão**: arrastar o cartão para a coluna, ou "Mover para" na gaveta; direto, sem janela | analista, analista de ETM |

**Mover à mão** (Levi, 03/12/2026: "conseguir mover de uma para outra [...] A ideia mesmo é ficar bem direto"). O arrastar
é o do Quadro do PCM (a Minha equipe, 30/11/2026): soltar numa coluna abre só o que falta preencher, e a coluna que não vale
dá o aviso e não muda nada. Cada soltar é uma das linhas da tabela acima, nunca uma transição nova:
- Sugerido → Aberto: abre a janela Confirmar (abrir a OS pai, ligar uma que existe, ou sem OS agora);
- Aberto, Em tratamento, Em conferência → Resolvido: abre a janela Resolver (o comentário é obrigatório);
- Resolvido → Aberto: reabre na hora, com um ciclo novo;
- entre Aberto, Em tratamento e Em conferência: move na hora; a linha do tempo guarda quem moveu, de onde e para onde.
  Posto em Em conferência à mão, a conferência conta os 5 dias a partir do dia seguinte, mesmo com a OS pai aberta no
  Fracttal; tirado de Em conferência, a conferência para. À mão vale sempre (a trava "só com conclusão nova" é do
  automático);
- o resto avisa e não muda: Sugerido para outra coluna que não o Aberto ("primeiro confirme"), qualquer coluna para o
  Sugerido (é a entrada do robô e de quem aponta), Resolvido para outra que não o Aberto.
- **O automático vale no evento, não fica empurrando**: a 1ª filha, o 1º diagnóstico, a conclusão da última OS pai e o
  sinal do robô movem o caso quando acontecem; o caso que alguém pôs à mão numa coluna fica lá até o próximo evento.
- A regra fica numa função pura (`mover_para(de, para)` → a ação ou o aviso), como o `diaDoArrasto` do `pcm-quadro.js`,
  e o servidor confere de novo ao gravar (a tela não é a trava).

- Ciclo novo abre em: Sugerido ou Aberto vindos de Resolvido/Descartado, e no Reabrir. O ciclo anterior fica embaixo na
  linha do tempo, com a marca "Voltou em DD/MM".
- O caso sem OS (Confirmar sem OS) fica em Aberto até ganhar OS, diagnóstico ou ser resolvido à mão.
- Descartado não aparece no quadro; aparece na Lista com o filtro de estado e no rodapé da coluna Sugerido ("N
  descartados em 30 dias").

### 4.3 As OS do caso

Um ciclo tem quantas OS forem precisas. São do ciclo, sem ninguém precisar ligar:
1. **as OS de ETM da usina** abertas dentro do ciclo, pela regra de hoje de quais OS são de ETM (`etm.py`: corretivas e
   administrativas de ETM, mais as de responsável ou solicitante da Engenharia ou da Performance); a preventiva do campo na
   ETM (limpeza, rotina) NÃO abre caso nem entra sozinha: não é falha;
2. **as filhas delas**, pelo `id_parent_wo` do Fracttal, em qualquer ativo (o datalogger, o cabo). Hoje isso é leitura ao
   vivo, uma por OS pai (`os_equipe.filhas`); passa a ser lido por trás de 30 em 30 min, só para as OS pai dos casos em
   andamento, com a cópia em disco (no molde do `etm.json.gz`) e respeitando o limite de 200 pedidos por minuto da empresa;
   a filha concluída não se relê;
3. **as que alguém ligou à mão** ("Ligar outra OS", pelo número). "Desligar OS" desfaz um engano.

A OS de ETM nova da usina **sem caso em andamento** abre (ou reabre) o caso em Aberto (4.2): nada some da tela. A volta do
Criar OS não precisa que o OS Creator devolva o número: a OS nova cai no caso na próxima leitura do Fracttal.

Os botões **Abrir a OS pai** e **Criar OS filha** levam ao Criar OS do OS Creator (`/os/tradicional?`) com a ETM marcada; o
de filha leva a OS pai (o mesmo `os_pai`/`os_pai_folio` do Solicitar OS da Engenharia). O Criar OS hoje só aceita `ativo`,
`os_pai`, `os_pai_folio` e `data` (`tradicional_web.py`): ganha o `observacao`, com o texto do sinal. A página da OS de ETM
segue a de hoje (`_pagina_da_os`), com o painel "Caso desta OS" (6.2) e o link de volta.

### 4.4 A linha do tempo

Em ordem, a mais nova primeiro, separada por ciclo. Junta, sem copiar:
- os eventos do caso (o livro novo, seção 7);
- das OS do caso: criada, concluída, cancelada (a cópia do Fracttal), os comentários da OS (`nexus_engenharia_os`) e as
  marcações de antes (`nexus_engenharia_etm`);
- os comentários avulsos de antes (`nexus_performance_etm · fato_comentario_etm_usina`);
- as demandas da Caixa de entrada que citam a usina ou uma OS do caso (`etm_tela.demandas_das`, que já existe).

A caixa **Comentar em** tem "O caso (sem OS)" primeiro e depois cada OS do caso. O comentário na OS segue o caminho de hoje
(nota da OS no Fracttal + `nexus_engenharia_os`); o comentário no caso vai ao livro novo.

## 5. O robô

### 5.1 A régua (aprovada pelo Levi em 03/12/2026: "Sim, essa régua")

A mesma régua da conferência automática, mais o teto de 150%. Por aba, só dias com geração (Energia Produzida, ou o
Multimedidor, ou a soma dos inversores acima de zero). IPOA = o do sensor ("IPOA (kWh/m²) ETM"; sem ela, "IPOA (kWh/m²)"),
nunca o "DEF".

| # | Regra | Dispara com | Gravidade na tela |
|---|---|---|---|
| 1 | IPOA vazio ou zero num dia com geração | 3 dias seguidos | crítico ("Sem leitura") |
| 1 | GHI vazio ou zero num dia com geração (só na aba que teve GHI nos últimos 90 dias: sem sensor de GHI não é falha) | 3 dias seguidos | crítico |
| 2 | Travado: o mesmo valor acima de zero, no IPOA ou no GHI | 3 dias seguidos | severo |
| 3 | IPOA abaixo do GHI | menos de 92% na soma dos 5 dias válidos mais recentes | alerta |
| 4 | IPOA muito acima do GHI | mais de 150% na soma dos 5 dias válidos mais recentes | severo |
| 6 | PR acima de 100% (o PR diário publicado, `fato_desempenho_usina_dia`) | média dos 5 dias mais recentes | alerta |

Os números ficam fixos no código, como na conferência (mudar é pedido, não campo). O "!" da tela diz a régua.

**Ensaio de nov/2026** (só leitura, 156 abas com IPOA; planilha `Área de Trabalho\temp\ETM\Ensaio do robo de ETM - nov
2026.xlsx`): regra 1 IPOA, 33 abas (21 vazias o mês inteiro, já conhecidas; 12 que falharam no mês); regra 1 GHI, 26;
regra 2, 2 (Ibaté 1 e Guatambu, GHI); regra 3, 18; regra 4, 13 (8 acima de 200%, como a Mandaguaçu com 338 vezes e a
Canarana 2 com 7 vezes); regra 6, 15 usinas.

### 5.2 Quando e onde roda

- Uma vez por dia às **06:00** de Brasília, sobre os dados até D-1 (a coleta grava ontem às 22:30 e o fechamento sai às
  23:30), e de novo na visita à tela se a última rodada tiver mais de 24 h.
- **Uma máquina só: desligado por padrão** (`NEXUS_ETM_ROBO`, ligado só no `.env` do servidor). Não copiar o molde da
  conferência, que liga em toda instância fora dos testes (`app.config.get("NEXUS_ETM_CONFERENCIA", not TESTING)`), PC
  incluído; a conferência passa à mesma regra quando virar por caso (6.1).
- Antes de rodar, **relê o Fracttal** (as OS de ETM e as filhas): a cópia de 5 min só se relê enquanto alguém usou a tela
  nas últimas 2 h, e às 06:00 ela estaria velha.
- O resultado da rodada (por aba: as regras, os números, os dias) fica em `<dados>/performance/etm_robo.json`, lido na
  subida, como o `etm_conferencia.json`. Só o que muda o caso vai ao livro.

### 5.3 O que o robô faz com o sinal

- Usina **sem caso** ou com o caso **Resolvido**: cria ou reabre o caso em **Sugerido** (ciclo novo), com a regra e os números.
- Caso **Descartado**: só volta depois do prazo de silêncio que quem descartou escolheu (7, 15 ou 30 dias), e só se for a
  mesma regra; regra diferente volta na hora.
- Caso **Sugerido, Aberto ou Em tratamento**: acrescenta o sinal à linha do tempo só quando a regra é outra ou o número
  piorou (por exemplo, de 3 para 10 dias sem leitura); não cria outro caso.
- Caso **Em conferência**: o sinal com dias depois da última conclusão devolve o caso a Em tratamento ("a ETM continua sem
  leitura depois da OS"). Sem isso o caso ficaria "sem dado" em conferência para sempre.
- Uma sugestão por usina por dia, no máximo: as regras que dispararam juntas vão num evento só.

### 5.4 O satélite

As usinas da lista do Satélite (`nexus_etm_satelite · usinas_satelite`) estão sem ETM por definição:
- no modo `ipoa` (as 7 da RenoGrid), o IPOA da aba é o satélite a partir do "desde": o robô NÃO lê esse IPOA como
  medição. Se a usina não tiver caso em andamento, o robô abre um ("Satélite no IPOA: a ETM não mede desde DD/MM");
- no modo `colunas` (Marialva, Castelo do Piauí, Demerval Lobão), o IPOA do sensor fica vazio e a regra 1 pega sozinha.

O cartão e a gaveta mostram a etiqueta "Satélite no IPOA" ou "Satélite em colunas".

A **regra 5** (GHI da ETM a mais de 15% do SARAH-3 por 5 dias) pega o sensor que lê baixo sem zerar (a Marialva dava PR
de 99 a 103%). Fica para depois: precisa do ensaio com o satélite de todas as usinas e da decisão da licença do Open-Meteo
(o grátis é não comercial).

## 6. O fim do caso e as marcações de hoje

### 6.1 A conferência por caso

A conferência de 25/11/2026 (`etm_conferencia.py`) passa a conferir o **caso**, não a OS:
- quem: o caso Em conferência;
- os dias: os 5 mais recentes com PR, IPOA e GHI depois da última conclusão (a regra de hoje);
- passa: PR médio entre 50% e 100%, IPOA somado de pelo menos 92% do GHI somado **e no máximo 150%** (o teto novo: a
  Canarana 2 passou com 656% em 25/11/2026);
- passou: Resolvido, com o comentário dos números; reprovou: Em tratamento, com o motivo; sem dado e aguardando: ficam Em
  conferência com o selo, como hoje (e o robô ainda pode devolver, 5.3);
- liga só no servidor (`NEXUS_ETM_CONFERENCIA` desligado por padrão, como o robô).

Quando o caso resolve, o "Finalizado pela Performance" do `nexus_engenharia_etm` é gravado nas OS do ciclo (quem lê o
livro de marcações não muda).

### 6.2 As marcações por OS e o Concluir no Fracttal

O estado da ETM passa a ser só o do caso:
- O painel "Marcações da Performance" da página da OS de ETM vira **"Caso desta OS"**: o estado do caso, o diagnóstico
  do caso e o link. O **diagnóstico** passa a ser do ciclo do caso (a mesma lista, `dim_diagnostico_etm`); o status pós-OS,
  as etiquetas, o "em acompanhamento" e o Finalizar em lote saem da tela: os estados do caso fazem esse papel. O que foi
  marcado antes continua na linha do tempo.
- O **Concluir no Fracttal** (`etm_concluir.py`: as tarefas com a data fim, uma a uma) vai para a gaveta do caso, ao lado
  de cada OS pai aberta no Fracttal, e **para de marcar o finalizado**: concluída a OS, o caso anda pela regra (Em
  conferência quando todas as OS pai do ciclo estão concluídas).

## 7. Os dados (regras do `nexus/dados/CLAUDE.md`)

Livro novo **`nexus_etm_casos`**, aba **`fato_caso_etm_evento`** — 1 linha = 1 evento de 1 caso de ETM. Tipo sem medida
(transação). Só acrescenta (`so_cresce`); o estado de agora sai dos eventos na ordem da gravação (o molde do `cadeia_os` e
do `etm_marcas`).

Livro próprio, e não uma aba nova no `nexus_performance_etm`: o `livros.publicar` troca o livro inteiro, e com duas abas
declaradas o gravador do comentário avulso (`etm_comentarios`, que grava só a dele) passaria a ser recusado; os dois teriam
de gravar juntos, sob a mesma trava. Separados, nenhum mexe no outro.

| Coluna | O que é |
|---|---|
| `id` | uuid do evento |
| `registrado_em`, `data_id` | quando (UTC no carimbo; `data_id` no dia de Brasília, regra 7) |
| `caso_id` | uuid do caso (um por usina, para sempre) |
| `usina_id`, `usina_ligada_por` | a usina do cadastro e por onde ligou (de-para da aba, ou a OS pelo `Ligador.usina`) |
| `ciclo` | 1, 2, 3... (0 = a história de antes dos casos, só lida, nunca gravada) |
| `evento` | `sugerido`, `apontado`, `confirmado`, `descartado`, `etm_escolhida`, `os_ligada`, `os_desligada`, `diagnostico`, `comentario`, `movido`, `conferencia_reprovou`, `resolvido`, `reaberto`, `sinal`, `migracao` |
| `estado_de`, `estado_para` | o "de onde para onde" do mover à mão (e o estado da virada), como a pessoa viu: `sug`, `abe`, `tra`, `con`, `res`, `des` |
| `modo` | no Confirmar: `abrir` (abriu OS), `ligar` (ligou a uma OS que já existia) ou `sem` (sem OS) |
| `equipamento_id`, `etm_codigo` | a ETM do evento (vazio enquanto não se sabe; regra 4: não chuta) |
| `regra` | `1_ipoa`, `1_ghi`, `2_travado`, `3_ipoa_baixo`, `4_ipoa_alto`, `6_pr`, `satelite` (domínio em `dominios.py`) |
| `valor_pct`, `dias_qtd` | o número do sinal (a razão em %, o PR em %; os dias seguidos) |
| `os_id`, `os_folio` | a OS do evento (inteiro, regra 3) |
| `diagnostico_id` | da `dim_diagnostico_etm` (`nexus_engenharia_etm`) |
| `silencio_dias_qtd` | no descartado |
| `data_id_conclusao` | a data da última conclusão do caso que a virada pôs em Resolvido (regra 7: segunda data = papel próprio) |
| `origem` | `robo`, `pessoa`, `conferencia`, `migracao` |
| `pessoa_hmac` | quem (vazio no robô) |
| `dados_cifrados` | o texto (comentário, motivo, o que a pessoa viu) e o nome e o e-mail de quem fez, só cifrados (o Cofre; regra 8) |

**Os passos do Fracttal não são gravados.** `aberto_por_os` e `em_conferencia` saem do domínio: a OS aberta e a conferência
são lidas da cópia do Fracttal. Gravá-los no livro faria duas máquinas do Nexus duplicarem ou sobrescreverem o evento
automático, e a cópia do Fracttal já tem o passo, com a hora. O estado de agora junta o livro e a cópia, na ordem do relógio.

- Registrar em `catalogo.LIVROS` (`so_cresce`) e em `catalogo.py` como fato antes da 1ª gravação; o "para que serve" em
  `explica.py`.
- Nada de texto livre em claro (a API tem leitura aberta).
- O que se recalcula (a rodada do robô, a conferência, as filhas) fica em disco, não no livro.

## 8. A tela

`/t/performance/etm`, no desenho do mockup. De cima para baixo:
1. Eyebrow "Performance", título "ETMs" com o "!" (o caso, o fluxo, a régua do robô, as contas sem ligação), a linha de
   pergunta.
2. Abas **Casos** e **Satélite** (a de 02/12/2026 fica como está). **Planner, Histórico, Fechamentos e Estações em
   Aberto saem**: a história de cada usina mora no caso, e o que está fechado aparece na Lista com o filtro de estado e de
   período. Os endereços antigos (`#planner`, `#historico`, `#abertas`, `#fechamentos`) caem em Casos.
**O padrão é o do Quadro da semana do PCM** (Levi, 03/12/2026: "É interessante também que o Kanban seja no estilo da
programação semanal do PCM, tá? Bora tentar manter esse padrão, bora sair do padrão não"): o quadro, o cartão, os filtros e a
gaveta usam as **classes e o CSS de verdade** do `pcm.css` (`q-rolo`, `q-quadro`, `q-col`, `q-col-cab`, `q-cartoes`,
`q-cartao`, `qf-*`, `q-det`, `q-fatos`) e os filtros rodam o **`pcm-quadro-filtros.js` como está** (ele depende só dos
ids da barra e do `#qf_dados` no formato do `quadro.painel_filtros`: `campos`, `valores`, `linhas`, `fora`). Nada de cópia
que se desencontra: a tela carrega o `pcm.css` e o script; o `etm.css` só tem o que é da ETM (as cores do sinal e o miolo
da gaveta). Mudou o Quadro do PCM, muda aqui junto. O mockup (`docs/mockups/etm-casos.html`) roda com os dois arquivos
reais.

3. Uma linha de **parecer** ("N usinas com a ETM em caso aberto. N sugestões esperam o analista; N voltou depois de
   resolvido. O mais antigo é X, há N dias."). A faixa de números do desenho anterior **saiu**: no padrão do Quadro, o
   número de cada passo vai no topo da coluna dele, e repetir os mesmos números numa faixa em cima seria a mesma conta duas
   vezes.
4. A **barra no modelo A do Histórico de OS**, como no Quadro: a busca (usina, cliente, OS, responsável, texto; sem acento
   nem caixa; vale no Enter), o botão **Filtros** com a contagem, e à direita, no lugar das Reprogramações do PCM e no mesmo
   tamanho, o segmentado **Quadro | Lista**, **Apontar problema** e **Exportar**. Embaixo, as **etiquetas** do que está
   aplicado (o × tira só aquela; "Limpar tudo") e a **conta** ("N de M casos · N sugeridos · 3 descartados em 30 dias").
   O **painel**: os campos em duas colunas, cada um uma lista digitável com a contagem em cascata (cada opção conta os
   casos que passam pelos outros campos; a sem caso some, a marcada nunca some), Limpar · "N alterações" · Aplicar; nada
   filtra antes do Aplicar e fechar sem aplicar descarta; abaixo de 640 px, a folha de baixo para cima. Os campos:
   **Cliente, Usina, Estado, Origem, Regra do robô, Responsável e Aberto em** (o mês em que o ciclo abriu: é o "Período"
   do desenho anterior, em lista, como os outros; minha escolha). Os filtros vão na URL, repetidos para vários valores
   (`cli=Thopen&cli=Axis`), como no Quadro. **Responsável** = o responsável no Fracttal da OS pai mais recente do ciclo
   (sem atribuição nova no Nexus).
5. O **Quadro**: as cinco colunas do fluxo no `q-col` do PCM. O topo de cada coluna: o nome do passo, o **número de casos
   com a unidade ao lado** ("6 casos", a regra de 01/12/2026 do Quadro), quem age ("o analista confirma ou descarta"), a
   etiqueta "**N entraram hoje**" (amarela; cinza quando zero, como a "criadas após o plano") e a **barra de carga** (a
   coluna mais cheia em amarelo: onde os casos se acumulam). A do Resolvido mostra os últimos 30 dias; no pé do Sugerido,
   "3 descartados em 30 dias · ver na lista". **4 cartões por vez**, a rolagem da coluna e a barra fina do Nexus; na tela
   estreita o quadro rola de lado, como o do PCM.
6. O **cartão** é o do Quadro (**112 px**, as cinco linhas, o texto menor), lido assim:
   - topo: a **OS pai mais recente** ("OS 18431"; "Sem OS" no Sugerido) e, no canto, o **sinal em palavra** no semáforo
     ("Sem leitura", "Sensor fora", "Atenção", "Apontado", "Normal");
   - a linha do tipo: o ponto e a **regra** que disparou (nome curto, o inteiro no title), com as etiquetas na mesma linha,
     como o "Reprog.": "**Voltou N×**" (o desenho do Reprog.), "**Reprovou**" (vermelha) e "**Satélite**" (a do "FAMA
     também");
   - a usina e o cliente numa linha;
   - o sinal numa frase com o número, em até duas linhas;
   - o pé: a ETM, "N OS" quando há mais de uma (a divisão pai e filhas fica na gaveta), o responsável e, na ponta, **há
     quanto tempo** o caso está aberto, em vermelho a partir de 30 dias (como o "3ª sem"); no Resolvido, "em dd/mm".
   - a **cor do sinal** faz o papel da cor do tipo do PCM: a faixa lateral e o ponto.
   - **Sem botão no cartão** (a altura é fixa, como no PCM): o Confirmar e o Não é falha do Sugerido ficam na gaveta, que o
     clique abre, e o Confirmar também sai de **arrastar o cartão para o Aberto**.
   - **O cartão arrasta** de uma coluna para outra (4.2, "Mover à mão"): a coluna de destino ganha o contorno do Quadro
     (`.q-col--alvo`) e o aviso de baixo diz o que aconteceu ("Caxambu: Aberto → Em tratamento") ou por que não vale. Só
     o setor Performance arrasta; para os outros o cartão não é arrastável. Na gaveta, o **Mover para** faz o mesmo para
     quem não arrasta (teclado, celular).
7. A **Lista**: a mesma informação em tabela, todos os casos (os resolvidos antigos e os descartados com o filtro Estado),
   que é o que o Exportar baixa.
8. A **gaveta do caso** é a `q-det` do Quadro (o dialog à direita, 580 px, o × preso no topo): eyebrow "Caso de ETM ·
   cliente", o título com a usina, as etiquetas (o sinal, Voltou, satélite, diagnóstico), os **`q-fatos`** (Estado, ETM, OS,
   Responsável, Aberto há), as ações, "O que o robô viu" (a frase, a regra e o gráfico de 30 dias: IPOA e GHI da ETM e o
   GHI do **INPE**, que é livre e já tem cópia em disco, `inpe_pixels.json`; o SARAH-3 só onde já está nas colunas do BD,
   para não depender da licença do Open-Meteo), "OS do caso" (as pai e as filhas embaixo, com o status do Fracttal, o
   Concluir no Fracttal da OS pai aberta e o link para a página da OS), a caixa Comentar em e a linha do tempo por ciclo.

### 8.1 Quem pode o quê

O analista e o analista de ETM são **todo o setor Performance** (Levi, 03/12/2026: "Todo o setor Performance"): os
dois papéis têm os mesmos botões, e a separação é de quem faz o quê no dia a dia, não de permissão. A regra de quem age
é a de hoje (`_quem_pode_etm`: o setor Performance e o administrador).

| Ação | Setor Performance e administrador | Todos os outros com a tela |
|---|---|---|
| Ver, buscar, filtrar, exportar | sim | sim |
| Comentar no caso, Nova demanda, Apontar problema | sim | sim |
| Comentar numa OS | quem comenta na página da OS (`_quem_pode_na_os`) | idem |
| Confirmar (com ou sem OS), Não é falha, Abrir a OS pai, Ligar e Desligar OS, Criar OS filha, Concluir no Fracttal, Diagnóstico, Resolver, Reabrir, mover o caso (arrastar ou Mover para) | sim | — (o cartão não arrasta) |

"Todos com a tela" = quem tem Performance › ETMs marcada em Base › Acessos (o engenheiro, o gestor, o supervisor).
Comentar, apontar e pedir exigem a conta da Grid (a pessoa); o administrador sem pessoa age nos casos, mas não comenta
nem pede (não há pessoa a quem atribuir).

### 8.2 Exportar

Planilhas `.xlsx` geradas no servidor, com os filtros da tela:
- **Os casos da tela**: uma linha por caso (usina, cliente, ETM, estado, ciclo, regra, sinal, OS, diagnóstico, há quanto
  tempo, último passo);
- **Os casos com a linha do tempo**: a aba dos casos e uma aba com cada passo de cada caso;
- **As OS dos casos**: a OS pai e as filhas de cada caso, com o status e as datas do Fracttal;
- e, na gaveta, **Exportar o caso**: o resumo, as OS e a linha do tempo daquele caso.

A planilha leva o texto dos comentários (quem exporta está logado; é a mesma informação da tela).

## 9. A virada (dia 1)

- **Toda usina com OS de ETM na história** ganha o seu caso, com um evento `migracao`, para nada sumir com a saída do
  Histórico:
  - com OS de ETM **aberta no Fracttal**: Aberto (Em tratamento se ela tem filha, pela leitura das filhas feita uma vez,
    com o limite de pedidos);
  - com todas as OS **concluídas no Fracttal** e alguma ainda aberta para a Performance (sem o finalizado nem o
    diagnóstico) ou marcada em acompanhamento sem o finalizado: Em conferência;
  - o resto (tudo concluído e finalizado): Resolvido, com a data da última conclusão (fora da coluna do quadro, que
    mostra 30 dias; aparece na Lista).
- A história de antes (OS, comentários, marcações, avulsos, demandas) aparece como o **ciclo 0** ("antes dos casos"),
  lida das fontes, sem cópia.
- O robô roda no mesmo dia: as 21 abas vazias o mês inteiro sem OS viram Sugerido de uma vez (o "dia 1" tem fila; depois a
  média medida em nov/2026 é de ~12 falhas novas no mês pela regra 1).
- Ensaio antes de gravar: a virada roda em modo ensaio e mostra quantos casos e em que estado, para o Levi ver.

## 10. Onde mora o código

- A regra sai de `nexus/engenharia/etm*.py` (área com a trava de PR da Engenharia) para `nexus/performance/etm/`
  (`leitura.py` = o `etm.py` de hoje, `marcas.py`, `historico.py`, `conferencia.py`, mais `casos.py`, `robo.py`,
  `filhas.py`, `exportar.py`). Os nomes dos livros antigos não mudam (`nexus_engenharia_etm` fica).
- A tela segue em `nexus/torres/performance/etm_tela.py` e `templates/performance/etm.html`, com o CSS em
  `nexus/static/etm.css` (sai do `engenharia.css`), que carrega também o `pcm.css` e o `pcm-quadro-filtros.js` do Quadro da
  semana (8): o `etm.css` só tem o que é da ETM. Se o PCM um dia mexer nesses dois, a tela das ETMs vai junto, de
  propósito; um teste da tela confere que ela usa os ids que o script espera.
- A página da OS (`_pagina_da_os`) fica na Engenharia: troca o painel das marcações pelo "Caso desta OS" (6.2).
- O Criar OS ganha o `observacao` (`nexus/torres/oscreator/tradicional_web.py`).
- Atualizar `nexus/torres/performance/CLAUDE.md` (a seção ETMs, corrigida, não empilhada), `nexus/performance/CLAUDE.md`,
  `nexus/torres/engenharia/CLAUDE.md` (o painel da OS de ETM) e o `nexus/dados/CLAUDE.md` (o fato novo e a 1ª medida).

## 11. Entregas (cada uma mostrada ao Levi antes da próxima; subida em lote, fora do horário útil)

1. **Os casos**: o livro, a leitura das filhas, a virada em ensaio e depois gravada, o Quadro, a Lista, a gaveta com as OS
   e a linha do tempo, Confirmar, Ligar OS, Concluir no Fracttal na gaveta, comentário do caso, Nova demanda, Apontar
   problema, Resolver e Reabrir, mover o caso (arrastar e Mover para), o "Caso desta OS" na página da OS. Sem robô: os casos nascem da virada, das OS novas e das
   pessoas.
2. **O robô**: as regras 1, 2, 3, 4 e 6, o Sugerido, o Não é falha com o silêncio, a reabertura, o satélite.
3. **A conferência por caso** com o teto de 150%.
4. **Exportar**.
5. (Depois) a regra 5, com ensaio e a decisão da licença.

## 12. Como provar

- Testes por peça, sem rede: a régua do robô sobre abas montadas (cada regra dispara e NÃO dispara: 2 dias não, 3 sim;
  sem geração não conta; aba sem GHI nos 90 dias não dispara o GHI), a ligação aba e OS → usina (e o "não chuta"), cada
  transição da 4.2 e as que não estão nela (proibidas), o `mover_para` coluna a coluna (as 25 combinações: a ação ou o
  aviso) e o servidor recusando o movimento que não vale mesmo vindo da tela, o automático que não desfaz o que foi
  movido à mão, o vaivém da conferência reprovada (só volta com conclusão nova),
  as OS do ciclo (OS de ETM, preventiva fora, filha, ligada, desligada), a OS nova que abre o caso, o descarte com
  silêncio, a reabertura no mesmo caso, a conferência com o teto, o robô e a conferência desligados por padrão, a
  exportação abrindo no openpyxl, nenhum texto em claro no livro e as permissões da 8.1 (o setor Performance, o
  administrador sem pessoa e quem só tem a tela).
- Ensaio com o dado real antes de gravar (a virada e a 1ª rodada do robô): quantos casos, em que estado, contra a planilha
  do ensaio de nov/2026.
- A tela no navegador, desktop e 375 px, nos dois temas, com o login de alguém do setor Performance e de alguém de fora.

## 13. Decisões

**Do Levi (03/12/2026):** os quatro perfis numa tela só; o problema no centro; várias OS por caso, a linha do tempo com
OS e comentários e a história de volta quando o caso volta; a régua do robô (a da conferência mais o teto de 150%); o
mockup "pode escrever" (o que inclui o que foi mostrado nele: quem pode o quê, a saída das abas Planner, Histórico e
Fechamentos, e o prazo do silêncio escolhido por quem descarta, 7, 15 ou 30 dias).

Depois da revisão: o Analista de ETM é todo o setor Performance ("Todo o setor Performance"), com os mesmos botões do
analista (8.1).

O desenho aprovado ("Boa, aprovado, tudo certo"), com o mover entre colunas ("Só acho interessante agora conseguir mover de
uma para outra [...] A ideia mesmo é ficar bem direto"): o arrastar do Quadro do PCM, com as regras da 4.2.

O quadro no padrão do Quadro da semana do PCM ("É interessante também que o Kanban seja no estilo da programação semanal
do PCM, tá? Bora tentar manter esse padrão, bora sair do padrão não"): as classes, o CSS e o script dos filtros de verdade
(8).

**Minhas (para o Levi conferir):** o caso é da usina, com a ETM em cada ciclo (antes eu tinha proposto "por ETM": o robô só
vê a usina e o livro que só acrescenta não junta dois casos); a OS de ETM nova abre o caso em Aberto; a preventiva na ETM
não abre caso; Aberto → Em tratamento e → Em conferência automáticos; a conferência reprovada só volta com conclusão
nova; Confirmar sem OS; as marcações por OS saem e o diagnóstico vira do caso; o Concluir no Fracttal vai para a gaveta e
para de finalizar; o robô às 06:00 e a conferência só no servidor; a virada dá caso a toda usina com OS de ETM; o gráfico
com o INPE; o Responsável é o do Fracttal; livro próprio `nexus_etm_casos`; o estado sai do livro **e** da cópia do Fracttal, na ordem do relógio (os passos do Fracttal não são gravados: 7); a regra 5 fora da 1ª leva; a ordem das
entregas. No padrão do Quadro: a faixa de números saiu (os números vão no topo das colunas); o cartão sem botão (Confirmar
e Não é falha na gaveta); o "Período" virou a lista "Aberto em" (o mês); a etiqueta "N entraram hoje" no lugar da "criadas
após o plano"; no topo do cartão, a OS pai mais recente e o sinal em palavra. No mover: quais soltar abrem janela
(Confirmar, Resolver) e quais movem na hora; o Reabrir sem comentário obrigatório (era obrigatório: ficou direto); a
conferência posta à mão conta a partir do dia seguinte; o automático vale no evento e não desfaz o que foi movido à mão.

## 14. Fica com quem constrói

O nome dos módulos e das rotas, o desenho exato do JSON da rodada do robô e da cópia das filhas, a paginação da Lista, o
formato das colunas da planilha, o texto de cada etiqueta e de cada aviso, e como a gaveta lê as fontes da linha do tempo
sem esperar (a cópia do Fracttal já existe; os livros, com o prazo de 8 s da gaveta de hoje).
