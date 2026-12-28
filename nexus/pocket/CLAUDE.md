# CLAUDE.md — Nexus Pocket: o Nexus de celular (27/12/2026)

- **O pedido** (Levi): "em vez de ser osCreatePocket, vai ser nexus_pocket. Então, vai ter tudo que a gente já tem no osCreator
  mas também a gente vai conseguir ver as ocorrências do COS [...] a gente pode clicar no microfone e falar o nome da usina [...]
  veria ali os inversores e strings em tempo real, em uma visão voltada para celular, e aí ela clicando no inversor vai carregar
  a curva daquele inversor. Ou tracker. Ou ETM." E a abertura: "algo bem animado [...] uma animação ali central do nexus, nome
  nexus, com um símbolo da grid em cima", os cartões suspensos, "e a pessoa clica e vai ser levado para lá".
- **Endereço:** `/t/os/pocket`, uma página só, sem moldura. Nasceu em 23/12/2026 como OS Creator Pocket, e o endereço ficou: há
  link e QR code dele na mão das pessoas. Os atalhos velhos (`#solicitacao`, `#criar`, `#historico`) abrem a parte certa.

## As cinco opções

| Opção | A tela dona (é dela a permissão) | De onde vem o dado | No celular |
|---|---|---|---|
| Ocorrências | `cos/normalizacoes` | `/t/cos/normalizacoes/pocket` e `/pocket/<registro>` (`torres/cos`, conta em `ocorrencias.py`) | `ocorrencias.js` |
| Rondas | `campo/rondas` | `/t/campo/rondas/pocket…` (`torres/campo/rondas_pocket_tela.py`, conta em `rondas.py`) | `rondas.js`, `foto.js` |
| Analisar usinas | `performance/analise-das-usinas` | `/api/analise/*` da Plataforma de Performance | `analise.js` |
| Tempo real | `performance/sala-de-controle` | a lista em `/t/performance/sala-de-controle/pocket` (`tempo.py`); a usina aberta, nas rotas da Sala, na plataforma | `tempo.js`, `tempo-usina.js`, `tempo-contas.js` |
| OS Creator | qualquer `os/*` | `/os/api/pocket/*` e as rotas de criar de sempre | `oscreator-pocket.js` (`torres/oscreator/README.md`) |

Os arquivos do celular moram em `nexus/static/pocket/`. `base.js` tem as peças comuns; `casa.js`, a troca de tela, o voltar e a
leitura com a barra de 0 a 100; `abertura.js` e `campo.js`, a abertura, os cartões e o campo de trackers atrás deles;
`usinas.js` e `entender.js`, a usina em foco e o Falar; `grafico.js`, as curvas; `plataforma.js`, a sessão da Performance. **Opção
nova:** uma linha em `AREAS` (`nexus/pocket/__init__.py`) e outra em `TODAS` (`base.js`), o arquivo com
`NP.area(id, {explica, cartao, pintar})`, o nome dele na lista de scripts do `pocket.html` e as palavras em `OPCOES` (`entender.js`).

## Quem vê

- **Cada opção é de quem já tem a tela dela no computador.** Nada se marca em Base → Acessos: `Tela.acompanha` abre a página para
  quem tem uma das cinco, e `nexus.pocket.areas()` diz quais. Uma opção só, a pessoa cai direto nela.
- **A chave `os/pocket` nunca entra no acesso da pessoa.** Uma chave `os/*` qualquer abre o OS Creator inteiro (`setor_telas.pode`):
  quem só tem as Rondas ganharia a criação de OS.
- **O dado mora no endereço da tela dona**, porque é ali que o portão confere a marca certa. Debaixo de `/t/os/pocket/dados/` o
  portão deixa passar quem tem qualquer uma das cinco: só cabe o que serve a todas, e hoje é a lista de usinas.
- **Cliente e técnico de campo ficam fora.** O Pocket não recorta por cliente: as Rondas e as Ocorrências que ele tem são as
  versões dele. `areas()` devolve nenhuma para os dois, e as rotas recusam.
- **No menu,** é um item à parte embaixo do Início, só até 820 px (`.item-pocket`). No OS Creator do celular, a faixa verde leva a ele.

## As regras, e o caso de cada uma

- **A usina em foco é o `usina_id`,** viaja no endereço (`?u=`) e vale para as cinco opções. Nenhuma ligação por nome parecido: a
  plataforma liga pelo `plant_id` do de-para, o COS pela régua da versão do cliente, o OS Creator pelo nome exato do catálogo (o
  campo `os` da lista). A que não liga não some: no Tempo real aparece sem a seta (o motivo está no "!"), e na Análise abre pelo nome.
- **Quem conta é o servidor ou a plataforma; o celular mostra.** A cor do Tempo real é o `status` da Sala, a da ronda vem no `tom`,
  a ocorrência chega com o texto pronto. As exceções são duas, copiadas das telas de computador do PerformancePainel: a situação de
  cada inversor e de cada tracker (`tempo-contas.js`, da `sala_controle.html`) e o total e as cores da Análise (`analise.js`, da
  `analise_usinas.html`). Mudou lá, muda aqui.
- **A lista do Tempo real** (`tempo.py`): uma linha por usina, ligada pelo `plant_id` e, sem ele, pelo nome igual. O motivo sai da
  `causa`, que é de agora, e nunca do `inv_off` nem da `cor_porque`, que são da última montagem. De noite o verde é "Sem sol". A
  plataforma pode mandar a mesma usina em duas linhas (a pior planta mudou depois da montagem): vale a de agora. `lido` é a hora da
  cor; `montagem`, a dos trackers. `plantas[].u` é o nome que as rotas da usina aberta pedem. Um só busca a lista nova: quem já tem uma
  espera até 5 s e, sem a nova, leva a de antes com o aviso. Com a Performance sem responder, cada celular prendia uma linha do Nexus por 20 s.
- **Sem leitura é traço com o motivo, nunca zero.** Vale para a string sem amostra, a usina que o COS não trouxe, o PR anômalo e a
  disponibilidade do dia 1 (viria 100%, sem nenhum dia fechado).
- **Falta de leitura não é defeito do equipamento,** e não pode virar "Com alerta" com o botão de criar OS. Três casos parecem defeito e
  não são; o quarto, parecido, é. Todos em `tempo-contas.js`:
  - *A SunOp pausada* (todo domingo e no teto do dia): a usina inteira chega muda. O motivo vem no `sunop_pausa` da análise da estação ou
    no `erro` do 502, e a aba diz "SunOp pausada". A pausa também não lê o dia que passou. Na lista ela vem da plataforma como
    `sem_comm` com `fonte_pausada` (27/12/2026) e ganha `pausada`: tem a seção "Leitura pausada", com a hora da última leitura, e fica
    fora do "N usinas com alerta", como na Sala. A que já estava muda antes da pausa vem sem a marca e segue contada. Aberta, ela
    junta os inversores em "Sem leitura", e não em "Com alerta".
  - *A madrugada:* antes das 7h a GreenYellow e a Apolo respondem todos os trackers "parados", sem amplitude (128 de 128 às 2h33 de
    27/12/2026). Ninguém girou ainda: "Sem sol agora".
  - *A curva guardada de ontem:* a estação que ainda não leu hoje devolve a da véspera, com os sinais dela. A tela diz de que dia é e
    não mostra sinal nem Criar OS.
  - *A usina de trackers muda, sem pausa,* essa sim é alerta: cada tracker chega "normal" sem ângulo, e sem ângulo não é "no alvo".
- **Leitura que demora tem a barra de 0 a 100%** (Levi). Ela aprende o tempo de cada tipo de leitura no aparelho e só chega a 100
  quando o dado chega (o celular dormindo e a espera do login não contam); a que muda de passo no meio (não havia tabela e ela foi à fonte) avisa a barra pelo `NP.ritmo`. O que já foi lido aparece na hora, e a leitura nova entra por cima.
- **O dedo nas setas do dia não vira fila.** A curva de outro dia só é pedida quando a pessoa para de tocar (400 ms): cada uma ocupa
  uma linha da plataforma. A do mês passado da Análise prende uma por minutos, e por isso sai uma de cada vez (`umPorVez`): com três
  juntas, o mês que a pessoa queria ver esperava os outros dois.
- **Falar** (`entender.js`) roda no aparelho, sem IA nem gasto, e aceita a opção e a usina juntas ("tempo real, Campo Belo 2"). Compara
  pelo som, porque o navegador troca letra. O número decide a usina do grupo: sem ele, a tela pergunta qual. As palavras do pedido não
  são nome de usina: o "nova" de "OS nova" e o "para" de "OS nova para…" (levavam a Nova Esperança e a Ipixuna do Pará). O "os" é a OS
  ou o artigo conforme a vizinhança: "os alertas da Campo Belo" não abre o OS Creator. A opção que o acesso não dá é dita, e o exemplo da
  tela é de uma que a pessoa tem. O nome que a fala junta ou parte ("Boavista", "Monte Alegre" por Montealegre) volta a ser o da lista antes de
  comparar, e só quando é igual (`comoNoNome`): com tolerância, "Santa Rita" abria a Santa Rosa. A palavra do pedido que também é nome ou sigla
  ("ocorrências em campo", "solicitação pro PCM") só é a usina com o número dela (`COMUNS`). Conferido com os 210 nomes de 27/12/2026, em 42 jeitos de pedir: nenhum levou à opção errada, e à usina
  errada só "OS nova Ipixuna 1 e 2", que é também o jeito de dizer Nova Ipixuna 1 e 2. **Teste de voz nunca abre o microfone do PC.**
- **A usina que a pessoa disse e a lista não tem é dita de volta** (`sobra`, em `entender.js`), com "Escolher na lista" já na opção pedida. Antes,
  "rondas da Esperantina" abria calado as rondas da usina em foco, e a OS nascia nela. O que separa "da Esperantina" de "da equipe" é a maiúscula
  que o navegador põe no nome próprio. A primeira versão usava uma lista de palavras comuns e recusava 232 de 420 pedidos certos ("ocorrências da
  concessionária", "criar OS para trocar o conector"): sempre falta uma. Preço da maiúscula: o nome de uma pessoa ("rondas do João") é recusado
  como se fosse usina, e a usina que o navegador escreve em minúscula passa. Por isso, sem usina na frase, a janela diz a que está em foco antes
  de abrir ("Rondas, Campo Belo 1"). Com uma usina achada e um nome próprio sobrando ("Prado do Oeste"), ela só se sugere.
- **Antes de oferecer Criar OS, procura a que existe,** em três lugares: a ocorrência aberta do COS com o mesmo equipamento, a varredura
  do Fracttal (`/api/sala/os/preparo`, que do inversor só guarda a OS de string) e as em andamento da usina (`/api/os-performance`, onde
  aparece a de inspeção do inversor parado); a da estação, no `/api/etm/os`. Achou, o botão vira "Abrir a OS N"; ocorrência sem OS não
  ganha botão, porque quem a abre é o COS. Resposta que não veio é "não sei", e nunca "nenhuma": o botão segue, com o aviso de que não deu
  para conferir. A varredura sai de 30 em 30 min, e por isso o "nenhuma" leva a hora dela e, com mais de 90 min, vira "não sei". **A OS
  criada no Pocket** ela também demora a ver: a aba guarda por 2 h as que nasceram ali (`NP.osCriada`), para não oferecer a segunda.
- **O Criar OS que vem de outra tela nunca apaga sem avisar o que a pessoa escreveu.** Havendo uma ficha pela metade, a tela pergunta
  qual das duas e diz que começar outra apaga a ficha e as fotos; a que ela mesma preencheu e em que ninguém mexeu dá lugar sem perguntar. O ativo se acha pelo código do equipamento e, sem
  ele, pelo nome igual: o que não se acha fica em branco, com o aviso, e nunca com o parecido. A OS que termina de sair com a pessoa
  em outra tela, ou com o celular em outro app, espera por ela com o número até ser vista uma vez (`foiVisto`), mesmo que a página
  recarregue no meio.
- **O voltar da ficha aberta pelo botão de outra tela** (inversor, tracker, ronda) **vai para essa tela,** e não para o início do OS Creator,
  por onde a pessoa não passou. A marca (`direto`, no `marcarVolta` do `oscreator-pocket.js`) mora no passo de baixo do histórico do navegador, e
  não na memória: vale depois de recarregar a página ou de passar por outra opção, e a troca de endereço não se confunde com o voltar (o "Ver no
  Histórico" do envio que caiu parava no início). A ficha fica guardada. A aberta no início do OS Creator volta para ele. Passo sem dono sai
  junto (o do cartão da OS fechado no X, o da ficha que já virou OS): com ele ali, o primeiro voltar não fazia nada.
- **O voltar nunca cai num passo que não faz nada.** `pilha` (`casa.js`) espelha o histórico do navegador, e `rolagens` guarda onde cada passo
  ficou. A ida passa por um link ou pelo `NP.vai` (é o que o `indo` marca); toda outra mudança de endereço é volta. O X da usina e a opção
  acesa da barra não empilham: com a lista logo atrás, o X é o próprio voltar, e ela abre no ponto em que estava. O voltar também fecha o
  Menu, que cobre a tela toda. A página recarregada com uma janela aberta tira o passo dela. O celular descarrega a aba em segundo plano:
  `pilha` e `rolagens` ficam no sessionStorage (`nexus.pocket.passos`), e a página que recarrega volta no mesmo ponto; quem chega por um
  link começa do zero. `frente` são os passos de que a pessoa voltou, para o avançar do navegador (o gesto do iPhone) contar como ida.
- **O segundo toque não cai no que estava atrás da folha.** Ela some no primeiro, e quem toca duas vezes criava a OS sem querer: o "Criar OS"
  aparecia debaixo do dedo. Por 400 ms depois de uma janela fechar, a tela de trás não ouve (`np-fechou`). O cartão da OS não é um
  `dialog`: quem o abre chama a `NP.surda` ao fechar. O toque no nome do topo também (o segundo saía para o
  Início do Nexus), e o na linha da lista e no X da usina (o segundo abria um inversor). A seta do dia e a aba, não: ali os toques seguidos valem.
  No celular lento o segundo toque chega depois dos 400 ms (vale a hora do dedo, `ev.timeStamp`), ou junto do primeiro, antes do
  aviso `close` da janela: por isso a página já se cala no clique que a fecha. Dois toques no "Pronto" criavam a OS de trás.
- **A tela que entra pela direita não alarga a página** (`main.conteudo{overflow-x:clip}`, no `pocket.css`). Sem isso, no celular a barra de
  baixo sumia por um terço de segundo em cada troca, e o toque nela abria a usina que estava atrás.
- **No celular não aparece a pilha de avisos do tempo real** (`sala-avisos.js`, que só o setor Performance recebe): três avisos cobriam
  40% da tela de 375 px, com a barra de baixo, o Falar e o "Criar OS". Eles seguem nas Notificações, no menu da conta. A regra é só do
  `pocket.css`, até 820 px: no computador, e nas outras telas do Nexus, a pilha continua.
- **A cópia da SunOp:** ela responde com a que tem e só então a renova por trás. Com mais de 10 min a tela pede de novo a cada 3 s, até
  6 vezes; com mais de 30 ninguém aparece gerando por ela ("Sem leitura nova"). A hora da cópia vem sem o dia: a de ontem pedida na
  mesma hora só se descobre pela data da leitura dos inversores (`idadeDaCopia`).
- **Ao amanhecer a usina aberta ainda diz "sem sol"**, a situação de quando a pessoa a abriu. Das 7h às 18h a lista é lida de novo antes
  de julgar (`amanheceu`). Se ela não vier, o inversor com 2 kW ou mais prova que é dia, e os outros passam a ser julgados.
- **A leitura ao vivo da API PV leva de 10 a 60 s,** e o Pocket lê a que o servidor já montou (`tabela=1`). Ao abrir, só vai à fonte
  quando não há tabela e a usina deveria estar lendo: de madrugada e na usina muda, não vai. O Atualizar vai, com leitura de mais de 15 min
  ou sem tabela, a qualquer hora.
- **As setas do dia** voltam 6 dias. Na API PV cada dia passado gasta das 800 consultas históricas do dia, a mesma cota da coleta da noite
  (uma por usina; na usina grande, uma por inversor), e leva até 2 min: a tela espera 0,4 s depois do toque e nunca carrega dia de antemão.
- **O perfil gestor da plataforma não abre inversor, tracker nem curva das usinas da API PV:** ela responde 403 a ele nessas rotas,
  no Pocket como na Sala. A tela diz que é o perfil, e não que a fonte falhou.
- **A sessão da Performance** nasce do passe do Nexus (`plataforma.js`) no primeiro uso da página, e não no primeiro 401: a sessão que
  já está no navegador pode ser a de outra pessoa ou a da senha, que dura 30 dias, e a leitura sairia com o acesso dela. Quem entra
  pelo pop-up de login também abre a sua. O 401 no meio do uso troca o passe e repete o pedido uma vez.
- **Cada recusa tem a sua frase** (setor, fora das listas da Performance, perfil gestor, porta desligada, prazo). Onde tentar de novo
  não muda nada (`semVolta`), a tela não oferece o botão. O que o servidor do Nexus responde passa por `nexus.pocket.frase`: sem o nome
  do erro do Python ("(URLError)"), sem o código HTTP, sem a primeira pessoa, e a fonte é "o COS", não "o Andamento". O que vem da
  plataforma se limpa em `tempo-contas.js` (`porqueVazia`, `porqueSemPotencia`, `fraseDoErro`).
- **Movimento sai do `element.animate`,** nunca do CSS: o Windows do Levi está com as animações desligadas, e o navegador zera as do
  CSS. A abertura inteira é só na 1ª vez de cada acesso, e um toque a pula. Trocar de tela no meio dela também a encerra (`voar`): sem
  isso, o símbolo e o nome ficavam por cima da área aberta. O toque às cegas só pula: o clique dele, que chega depois, não aciona o
  cartão que apareceu debaixo do dedo; no cartão que já se vê, subindo, ele abre (`aVista`). Cada tela se mexe na 1ª vez que a pessoa a vê, mesmo com o dado já lido
  (o `quieto` do `t.ler`): voltar a ela, ou a leitura nova que entra por cima, não repete o movimento.
- **Trocar o dia ou atualizar não tira a pessoa do lugar:** a rolagem fica, e o foco volta à mesma seta, ao mesmo item ou ao Atualizar.
  Sem internet, a lista que estava na tela continua, com o aviso (`NP.reler`). A lista que a pessoa abriu inteira ("Mostrar as outras",
  "Mostrar mais") volta aberta quando ela sai da ficha: curta de novo, a rolagem guardada caía no fim dela. Cada pedaço que entra
  depois (a leitura, o botão do rodapé, a conferência da OS, a lista do Histórico) chama o `NP.devolver`, que põe a página onde a pessoa estava; o
  primeiro toque encerra, e 1 min também, para não puxar quem já está lendo. Na tela com mais de uma lista,
  cada `NP.comMais` leva o nome da sua (`qual`): sem ele, abrir "Com alerta" abria "Gerando".
- **O "Mostrar mais" das Normalizadas pede da 1ª página até a N,** e não só a N: juntar no celular a 1ª nova com a 2ª velha deixava
  buraco no meio e a ocorrência que o COS desfez continuava na lista.
- **Um lugar da tela tem uma leitura só** (`t.ler`): a que começa depois tira a de antes. Com as duas vivas, ganhava a mais lenta, e quem
  voltava a "Só as suas" via todas.
- **A janela por cima** (escolher a usina, o Falar, a foto) **tem um passo só dela no histórico** (`NP.comPasso`): o voltar do celular fecha
  a janela, e não a tela de baixo. No iPhone o gesto de voltar fazia as duas coisas. A rota escolhida nela entra no lugar do passo
  (`NP.vai`), e o login que caiu fecha a janela antes de abrir, para não nascer atrás dela; a do OS Creator, em que a pessoa escrevia,
  volta depois dele com o texto.
- **O celular guarda a página viva por horas.** Na volta, depois de 1 min fora, o que venceu é lido de novo sem tirar a pessoa do lugar, e
  a virada do dia repinta a tela, porque "Hoje" é outro (`aVolta`). Sem isso o início dizia "3 feitas hoje" das rondas de ontem. A curva
  de ontem, lida ontem à tarde, também vence: parava no meio do dia e parecia inteira (`validadeDoDia`).
- **A lista de usinas que não veio é pedida de novo sozinha** (5 s, 10 s, até 1 min); a vencida continua na folha enquanto a nova não vem.
  A sessão encerrada não é falta de rede: insistir traria de volta o login que a pessoa fechou.
- **O Pocket não ocupa as 16 vagas do OS Creator** (`casca/teto_os.py`) e por isso também não entra na medida de uso das telas. As
  `/os/api/pocket/*` seguem contadas.

## O desenho

O do OS Creator de celular (Levi, 25/12/2026): linhas finas de ponta a ponta, sem caixa em volta das coisas, sem pílula, um botão
verde por vez embaixo, no polegar. Os cartões são só do início, a pedido. Um filtro só, a usina, que serve às cinco. Cor só por
token, nos dois temas (os `--np-*` no `nexus.css`). O que explica a tela fica no "!" amarelo. Os cartões se ajustam pela largura do
bloco deles (`@container np-inicio`), e não por `@media`: as larguras de `@media` do Nexus são as seis do `DESIGN.md`.

## Como provar

- `tests/test_pocket_*_27_12.py` e `tests/test_cos_pocket.py`. O JavaScript roda no Node, sem navegador: `test_pocket_js`, os
  `tests/pocket_{inversores,curvas}_node.js` (as contas, com uma resposta de cada fonte), o `pocket_telas_node.js` (as telas do Tempo
  real quando não há leitura) e o **`pocket_cenas_node.js`**, que abre a página inteira num navegador de mentira (`pocket_pagina_node.js`:
  endereço, histórico, foco, rolagem, o relógio que anda e o celular que troca de app) e anda por ela. Caminho entre telas quebrado
  ganha uma cena ali; uma só, `node tests/pocket_cenas_node.js "o começo do nome"`. O relógio delas é de mentira: toda cena começa às
  10:45 de 27/12/2026, e a hora só anda pelos agendamentos (`T.espera`), então não dependem da hora do dia nem do PC cheio. **Cena nova se prova desfazendo o conserto:** ela tem
  de falhar sem ele.
- Na tela: 320, 360, 375 e 390 px, nos dois temas, e o computador em 1536x695. O PC não tem a fonte do COS
  (`NEXUS_COS_ANDAMENTO_URL`): as Ocorrências com dado real só se conferem no servidor.
- A voz, a câmera e o teclado aberto só se provam no celular.
