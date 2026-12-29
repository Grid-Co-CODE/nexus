# CLAUDE.md — a visão do técnico (torre `tecnico`, 25/12/2026)

Levi (25/12/2026): o técnico de campo entra no Nexus pelo computador e vê só o que é dele: "receber caixa de entrada vindo do
supervisor", "ver a programação semanal dele, da equipe dele", "ver as usinas, ver a localização das usinas no mapa. Elas não
podem ver a própria localização", as rondas, a APR e a PT ("podem ver, mas não podem autorizar nenhuma"), os pontos e "um IA do
Haiku que pode tirar as dúvidas dele sobre pontos". **1ª etapa: consulta** (aprovada com "Pode construir"); o que
ele grava é a resposta da demanda e, desde 29/12/2026, o motivo de a tarefa não ter sido feita. Executar a OS é a 2ª etapa: espera as travas no servidor do App, o Nexus Field novo e o termo de LGPD. Desenho:
`docs/superpowers/specs/2026-12-25-visao-do-tecnico-design.md`.

## Quem entra

- **O setor Profissional de campo** (`SID.PROFISSIONAL_CAMPO`, 14; Levi, 28/12/2026: "ele vai sempre ver no modo técnico e a visão
  dele vai ser limitada a isso"): as oito telas, sempre, sem marcar nada em Base › Acessos, e nada mais do Nexus. Não valem as
  marcas antigas do setor, as telas "de todos", o que o Radar soma nem a Visão do gestor (`setor_telas._acesso_do_profissional`).
  Quem é do setor e ainda não executa em usina nenhuma lê "O seu acesso ainda não tem usina": o PCM a inclui em Técnicos por usina.
  O administrador que está neste setor segue vendo tudo.
- **O técnico sem setor: quem não tem setor e executa em alguma usina** (PCM › Técnicos por usina, `pcm/atribuicoes.py`, papel `executa`), achado
  pelo e-mail EXATO de uma ficha do cadastro (`campo/tecnicos.py`); o e-mail repetido em duas fichas não é de ninguém. Quem tem
  setor segue com o dele; quem também é gestor de contrato tem as duas visões. O login é o de sempre (Microsoft ou Fracttal).
- **O técnico novo já entra liberado** (Levi, 28/12/2026: "sempre que entrar alguém com status técnico, já fica liberado"): o sem
  setor vê as oito telas, sem ninguém marcar nem escolher setor. Basta o PCM pôr a usina dele em Técnicos por usina e a ficha ter o
  e-mail com que ele entra, só dele: a conta Microsoft é a da Grid; o e-mail de parceiro entra pela conta do Fracttal, e um
  e-mail de duas pessoas não abre para nenhuma. Até então as telas dele se marcavam em Base › Acessos (Técnicos sem setor, 901).
- **Modo técnico:** o administrador escolhe um técnico no menu da conta e vê o Nexus dele, com todas as telas, marcadas ou
  não. A demanda, a sugestão e o Justificar não se enviam nesse modo. O assistente responde (é como se confere a resposta), e o registro e o
  gasto ficam com o código do administrador, não com o do técnico.

## O recorte (a regra que não pode falhar)

- O portão (`setor_telas.portao_tecnico`) só abre esta torre; o resto do Nexus é 403, inclusive o que é livre para os setores (a
  Personalização, a busca do menu, a volta à Gestão do SSO dos fornecedores). Até 28/12/2026 o Profissional de campo passava pelo
  portão dos setores, que só tranca o que é de torre: 315 das 718 portas (rota × método) abriam para ele, 106 de gravar.
  `tests/test_profissional_de_campo_28_12.py` percorre toda rota do Nexus: rota nova nasce fechada para o técnico.
- Cada rota tira a **pessoa** da sessão (`tecnico_da_sessao`) e as **usinas** do servidor (`usinas_do_tecnico`), nunca do
  endereço. Usina, OS, ronda, PT, APR ou demanda de outra pessoa: **404**, igual à que não existe.
- Sem ler as atribuições, o conjunto é vazio: a tela fecha, nunca abre tudo.
- **O que é de colega e não aparece:** a nota da ronda (e a foto de capa, que a traz), as pendências da ronda, os pontos e o nome
  de quem está no placar. O técnico vê só quanto falta para a posição de cima. O card da OS vale para qualquer OS das usinas
  dele, então sai sem a capa da ronda, a APR e a PT (`os_completa.anexo_pessoal`, no card, no anexo e no PDF); as dele estão em
  APR e PT. O App escreve a nota também no texto da OS ("· qualidade 95%", na resposta da subtarefa): `sem_a_nota` tira.
- **O PDF da APR é só o dele:** o anexo do Fracttal não diz de quem é; vale o que tem a hora da APR no nome (`apr_pdf`, `exata`).
  Com a dele ainda na fila do App, a tela diz isso em vez de baixar a de um colega na mesma OS.
- **A exceção é a equipe**, a da ficha do cadastro (`tecnicos.da_equipe`, o `equipe_id`): Início, Programação e Minhas OS valem
  para as usinas de qualquer um dela e para a tarefa que a programação deu a um deles noutra usina. Até 29/12/2026 a equipe eram
  as usinas do mesmo Responsável UFV, e chegava a dezenas de pessoas (Levi: "a equipe do técnico nunca seria tão grande assim,
  costuma ser de 1 a 3 pessoas"). Medido nesse dia nos 102 técnicos: 55 sozinhos, 44 em dupla e 3 num trio. Se alguém
  trabalha em dupla e aparece sozinho, o conserto é a equipe na ficha dele, não aqui.
  A OS por dentro continua abrindo só na usina que é dele, e a equipe não compara ninguém (sem nota, ponto nem quantas cada um fez).
- **A OS em verificação não aparece** (Levi, 29/12/2026): já foi feita e espera o supervisor.
- **A posição da pessoa não existe aqui:** o mapa é só das usinas, desenhado no servidor (a coordenada não vai em texto).
- **Nenhuma rota decide PT.** A decisão é do supervisor, em `/t/campo/pt`, que o portão barra.

## De onde vem cada tela (nenhuma conta nova)

| Tela | Fonte |
|---|---|
| Início | as outras telas; o que falta fazer vem antes do que já foi feito |
| Caixa de entrada | `comando/demandas.py`, só as demandas para a pessoa (`caixa.py`) |
| Programação | as tarefas da equipe no arquivo da semana do PCM (`pcm/fonte.py`), no MESMO kanban do Quadro do PCM (`pcm.quadro.montar` e `pcm/_quadro_kanban.html` com `so_leitura`), um cartão por tarefa; abre na equipe, e `?ver=minha` é só a dele. O número da OS é o link, e vale no cartão inteiro |
| Minhas OS | as abertas da equipe (`?de=minha`: só as em nome dele), da Manutenção da Visão do responsável (`campo/responsaveis.manutencao_fonte`, o retrato do Fracttal no banco); o título e o técnico, da lista central do OS Creator e, sem ela, da programação. A OS por dentro é o card do cliente (`campo/_os_card.html`, com `rota_os`) |
| Minhas usinas | a lista "Minhas usinas" do App (`campo/perf_campo.py`), com a cor da Sala de controle (vermelho e laranja pelo `grau`; a regra está no `campo/CLAUDE.md`), e o mapa do responsável (`campo/mapa_responsaveis.py`) |
| Rondas | abre no dashboard das Rondas do cliente, só com as usinas dele (`dados.mural_das_rondas`: `versao_cliente.rondas` e `.mural`; as peças `campo/_rondas_mural.html` e `campo/_rondas_usinas.html`). `?ver=feitas` lista ronda por ronda, com quem fez e a qualidade só da própria; `?ver=minhas`, só as dele. As fotos, `campo/ronda_fotos.py`, pelo endereço desta torre. As últimas da usina, na tela dela, abrem a mesma barra lateral |
| APR e PT | `campo/visao.pts` e o livro da APR do App: as que ele pediu e fez |
| Meus pontos | o placar do App (`campo/visao.ranking_pontos`): o Nexus não recalcula |

Sem o tempo real, o aviso no alto diz por quê, uma vez (não em cada usina), e as contas de usina abaixo saem "–", nunca 0. Depois de um reinício a
plataforma responde `aquecendo`, sem usina nenhuma: ela monta sozinha das 5h às 19h; à noite, só quando alguém abre a Sala de
controle (a leitura do Nexus não dispara a montagem).

Cada fonte é isolada (`dados.Fontes`): a que falha vira "Não carregou agora: ..." na tela, sem derrubar as outras.
"Em meu nome" = atribuída no Fracttal ou na programação. Devolvida é a que o App diz; atrasada, a régua do PCM (mais de 10 dias).

## A usina hoje (`usina_hoje.py`, 29/12/2026)

Levi: "Em minha usinas seria interessante eles conseguirem ver a visão de Usina da Sala de Controle". Na tela da usina, três
blocos que chegam **depois** da tela aberta (`/usinas/<id>/hoje`, um pedaço só, posto pelo `tecnico.js` nos lugares
`data-hoje`): a potência de hoje contra a irradiância, inversor por inversor e as quedas do mês.

- **De onde vem:** a plataforma, pela ponte só de leitura (`performance/ponte.py`): `/api/sala/curva-dia` (uma por planta da
  usina, `partes`), a análise da estação da fonte e `/api/painel/falhas/mural?usina=`. Guardado 2 min por usina.
- **As contas são ESPELHO** da aba Usina da Sala (`plataforma/templates/_sala_usina.html`: `somaUsina`, `faixas`, `defeito`,
  `solDe`, `solServe`, `kwhDaCurva`). Mudou lá, muda aqui no mesmo trabalho. Em 29/12/2026 as duas deram o mesmo em 192
  curvas e 1.991 inversores.
- **A estação da Athon e da Axis não é consultada:** sai da SunOp, que é paga. Lá a curva aparece sem a irradiância.
- **Vermelho é só 0 kW com sol.** O inversor que calou sai da soma e a tela diz quem; o sensor com defeito não entra no
  gráfico; a estação que marcou 0 com a usina gerando por mais de meia hora vira uma linha embaixo dele.
- **A rota fechada na plataforma (403) não é erro:** responde 204 e os lugares somem. Fora do ar, a tela diz que não carregou.

## O Justificar (`justificar.py`, 29/12/2026)

Levi: "Deve ser possível o técnico justificar o motivo de não ter feito certa tarefa que nem fazem no nexus field". No cartão da
Programação (menos o da finalizada) e na linha de Minhas OS. É a mesma justificativa do Field: o livro dos motivos do PCM
(`pcm/motivos.py`), a origem `app` e o código da pessoa; o motivo que tira a tarefa da programação tira. Só da OS da equipe (a de
outra é 404). Vale em todos os ativos da OS; a marca que o Field pôs num ativo é trocada junto, porque a do ativo vence a da OS.
O que ainda não faz: escrever a nota da OS no Fracttal (no Field quem a escreve é o App, com o login do técnico).
O cartão da programação é o do Quadro do PCM: `k.just` e a macro `just` só existem aqui.

## O assistente dos pontos (`assistente.py`)

Só o Claude Haiku (os números são de uma pessoa: nada vai a IA grátis), com o extrato de quem pergunta e as regras do guia do App;
o nome não vai. O gasto entra no teto do mês da Nexus IA, que é de todos: por isso, 20 perguntas por pessoa no dia. O que ele não
responde vira uma sugestão em nome da pessoa ("Enviar às Sugestões"). Sem a chave do Claude, o botão não aparece.

## A demanda para o técnico

A regra está em `nexus/comando/NOVA_DEMANDA.md`, "O técnico de campo como destinatário". O técnico pode colocar em análise, pedir
informação e responder; o número vermelho do menu é o das que esperam por ele.

## O que já custou caro

- **Uma conta própria ao lado da que a plataforma já faz.** Até 27/12/2026 a usina ficava vermelha com menos de 85% das strings
  gerando, e uma com inversor parado aparecia Normal. Quem decide a cor é o `status` da plataforma.
- Seguir no teste **o endereço que a tela escreveu**, não o que se imagina: o anexo da demanda contava do 0 e as fotos da ronda
  pediam `.../fotos/fotos`. Os dois davam "Not Found" com a rota certa e testada.
- A 1ª leitura dos técnicos depois de um reinício vai por trás e o clique espera no máximo 8 s (`tecnicos.ESPERA_S`): esperando
  o banco sem prazo, vários técnicos juntos prenderiam as threads que atendem o Nexus inteiro.
- A 1ª abertura depois de um reinício lê o banco (no PC, uns 10 s por tela); depois a conta fica pronta (`visao._ler`).
- A abertura do Início (`_abertura.html`, as ferramentas que acendem o módulo) roda uma vez por aba e sai em 2,6 s ou no 1º clique
  ou tecla. **Com os efeitos de animação do Windows desligados o navegador pede menos movimento**, e ela vira uma cena parada de
  1,2 s: antes de dizer que "não anima", olhe essa opção (era o caso do PC em que foi pedida).
- **As Rondas são as do cliente** (29/12/2026, Levi: "na visão do técnico na parte de rondas quero uma visão parecida com as
  rondas do cliente"): mudou a lista ou os números lá, mudou aqui. De próprio, só três coisas: "pede a ronda longa" vem antes
  nas Observações (`visao.LONGA_PENDENTE`; a tela antiga tinha um número só para isso), o número da OS abre a OS desta torre, e a
  barra passa pelas outras rondas da usina em 90 dias. O dashboard não diz quem fez; quem fez fica nas Rondas feitas.
- `tecnico.css` só entra nesta torre; Rondas soma o `campo.css` e a Programação, o `pcm.css`. Tela nova `do_tecnico` já fica fora da pré-carga.

Prova: `tests/test_tecnico_visao_25_12.py`, `tests/test_tecnico_equipe_29_12.py`, `tests/test_tecnico_usina_hoje_29_12.py`, `tests/test_tecnico_rondas_mural_29_12.py` e `tests/test_profissional_de_campo_28_12.py`. No navegador, pelo Modo técnico na cópia de prova (CLAUDE.md da raiz).
