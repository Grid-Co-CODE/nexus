# A Nova demanda em cada tela: o que vem pronto e as regras que valem em todas

Levi, 28/11/2026: "Poderíamos atualizar um .MD de como esses botões funcionam pois vários setores terão esse botão e a
depender dos setores a demanda e setores selecionados são diferentes!". Esta página é isso. A demanda é UMA só em todas
as telas: o mesmo livro (`nexus_demandas`), os mesmos passos e a mesma Caixa de entrada (`nexus/comando/CLAUDE.md`, "As
demandas entre setores"). O que muda de tela para tela é só o que já vem escolhido e para onde a pessoa volta depois de
enviar.

## As regras que valem em todas (conferidas no servidor, `demandas.abrir`)

- **Quem pede** precisa ter entrado com a conta da Grid (Microsoft ou Fracttal): a senha de administrador não pede
  demanda. O servidor precisa das chaves `NEXUS_CHAVE_CADASTRO`, `NEXUS_PESSOA_HMAC` e `GRIDCO_SQL_TOKEN`; sem uma
  delas, a janela diz qual falta e nada é enviado.
- **Um setor por demanda**, com a **pessoa** daquele setor (Base › Acessos › Pessoas e setores). O setor pode ser a
  área de um setor ("Chamados", dentro da Performance): aí só recebem as pessoas marcadas na área, se houver.
- **O tema é do setor escolhido** (o da área, se for área; para o técnico de campo, o de quem pede), e o **prazo é o do tema**, em dias úteis. Setor sem tema
  não recebe demanda: ele cria o tema na Caixa de entrada › Temas do setor.
- **A OS é opcional** e só pode ser uma OS **aberta ou em verificação de uma das usinas** da demanda (o retrato do
  Fracttal no banco, `nexus_os · fato_tarefa_os`). Demanda sem usina não leva OS. Depois, no meio das mensagens, a
  conversa pode atrelar mais OS, pela mesma regra.
- **Anexos** opcionais: até 5 arquivos, 5 MB cada e 15 MB juntos (a regra das Sugestões). Título e descrição
  obrigatórios, com o limite do livro (`TITULO_MAX`, `TEXTO_MAX`).
- **O 2º clique não duplica** (`novo_id`), e o formulário de outro site é recusado (o `codigo` da sessão).
- O texto, o título, os nomes e os anexos vão só cifrados para o banco; em claro, só códigos, setores, prazos, OS e datas.

## O técnico de campo como destinatário (25/12/2026)

Levi: "o técnico conseguir receber caixa de entrada vindo do supervisor dele". Só nos formulários do `_demanda_nova.html` (a
Caixa, a janela da usina e a Minha equipe): o setor **Técnicos de campo** aparece no fim da lista, com os técnicos.
- **Quem entra na lista:** quem executa em alguma usina, tem e-mail na ficha e é do setor Profissional de campo (28/12/2026), ou não
  tem setor (`demandas.tecnicos_que_recebem`). O sem setor só entra com a Caixa de entrada marcada para ele em Base › Acessos:
  antes disso a demanda iria a quem não tem onde ler. O Profissional de campo não aparece como setor à parte na Nova demanda.
- **O tema é o do setor de quem pede** (o técnico não tem temas), com o prazo dele; setor sem tema, ou administrador sem setor,
  usa os da Supervisão Campo. O Desligamento programado fica fora (`demandas.temas_para_tecnico`).
- **Quem pode pedir é toda pessoa que abre a Nova demanda**, não só o supervisor dele.
- Sem ler os técnicos, o formulário segue com os setores; no envio, a recusa diz o motivo e guarda o texto.
- O técnico lê e responde em `/t/tecnico/caixa` (`nexus/torres/tecnico/CLAUDE.md`). Prova: `tests/test_tecnico_visao_25_12.py`.

## Tema com campos próprios: o Desligamento programado (05/12/2026)

A sugestão se43a2e7f3b1 (10/11/2026, área COS): "Fluxo de solicitação de abertura de chamados para desligamentos
programados, vindo do PCM para o COS, e a devolutiva do COS com a confirmação de data e numero da solicitação junto a
concessionaria". Em vez de uma tela nova, é a demanda de sempre com um tema que pede dois campos a mais:

- **O tema** é o "Desligamento programado" do COS (`temas_padrao`, 2 dias úteis; o COS muda o prazo em Temas do setor). O
  formulário próprio sai do **nome** (`demandas.eh_desligamento`, sem acento nem caixa): um tema criado à mão com esse
  nome, em qualquer setor, vale igual.
- **Quem pede** (o PCM) escolhe o tema e o campo **"Data e hora desejadas para o desligamento"** aparece, obrigatório
  (`_demanda_nova.html`, o script esconde nos outros temas). A **usina** é obrigatória, a data tem de ser futura, o
  **motivo** vai na descrição e a OS segue opcional.
- **Quem recebe** (o COS) vê, no "Responder e finalizar", a **data e a hora confirmadas** e o **protocolo da
  concessionária**, obrigatórios nesse passo; o texto ali fica opcional. Sem a confirmação ainda, ele coloca em análise
  ou pede informação (por exemplo, outra data), como em qualquer demanda.
- **A devolutiva**: o detalhe da demanda na Caixa mostra o bloco "Desligamento programado" (pedido para, confirmado para
  e o protocolo; "aguarda o COS" até a resposta), e o andamento diz "Confirmado para ..., protocolo ...". Quem pediu é
  avisado no sino ("respondida"), como em toda demanda.
- **Onde fica gravado**: a data desejada no cifrado da demanda (`desligamento.desejado`) e a confirmada e o protocolo no
  cifrado do passo `respondeu` (`confirmado`, `protocolo`), sem coluna nova: a API do banco infere o tipo da coluna, e o
  protocolo só de algarismos viraria número e perderia o zero da frente.
- **Os formulários sem o campo** (a gaveta dos Contratos, a resposta da IA, o chamado de Garantias e as ETMs, que montam
  a janela pelo JSON) recusam esse tema com o caminho: "O desligamento programado se pede pela Nova demanda da Caixa de
  entrada". A Caixa, a janela da usina (aba Pedir) e a Minha equipe usam o `_demanda_nova.html` e têm o campo.

Prova: `tests/test_comando_desligamento_programado_05_12.py`.

## Onde o botão aparece e o que vem pronto

| Onde | Quem vê | Setor | Para quem | Tema | Usina | OS | Volta para |
|---|---|---|---|---|---|---|---|
| Caixa de entrada › Nova demanda | todo setor | quem pede escolhe | quem pede escolhe | quem pede escolhe | uma ou mais, da lista | das usinas escolhidas | a Caixa, "Que eu pedi" |
| Prontuário da usina › Conversa › Pedir a um setor | quem abre o prontuário com o Comando | o que o "Fazer" do diagnóstico do dia mandar (setor, tema, título, texto e OS) | quem pede escolhe | o do diagnóstico, se for do setor | a usina, fixa | da usina | a janela, aba Demandas da usina |
| Nexus IA (prontuário, carteira e Insights) › Mandar para a caixa de entrada | quem abre a tela | o da ação que a IA escreveu (lista fechada de setores) | quem pede escolhe | o que a IA escolheu, se for do setor | a da ação (na carteira, as usinas dela) | a da ação, se estiver no retrato | a resposta da IA |
| Raio X da OS de chamado (Garantias) › Nova demanda | quem abre o Raio X | Supervisão Campo | o supervisor de campo da usina (a região; sem ele, o Responsável O&M) | Acompanhamento de chamado | a do chamado | a OS do chamado | o Raio X do chamado |
| Performance › ETMs › gaveta do caso › Nova demanda (até 03/12/2026, a gaveta da usina) | Performance | Performance, fixo | quem pede escolhe, da Performance | Verificação de ativo | a do caso (pelas OS de ETM abertas da usina no retrato das OS) | as OS de ETM abertas da usina que o retrato das OS tem | a tela ETMs |
| Contratos › Indicadores › gaveta da célula › Pedir a um setor (28/11/2026) | quem abre Contratos (todo setor) | pela linha da aba (abaixo) | na Supervisão Campo, o supervisor da usina | pela linha da aba | a da célula; a célula do contrato inteiro vai sem usina | abertas ou em verificação da usina; na disponibilidade e no PR, a OS de uma parada do mês que ainda está aberta vem escolhida | a aba Indicadores do contrato |
| Contratos › Pergunte sobre o contrato (a Nexus IA dos contratos, 30/11/2026) › Mandar para a caixa de entrada | o administrador e o Supervisor de Contrato | o da ação que a IA escreveu (lista fechada de setores) | quem pede escolhe | quem pede escolhe, dos temas do setor | nenhuma (o contrato não aponta uma usina do cadastro) | nenhuma | a resposta da IA, na barra lateral |
| Usinas 360° › Minha equipe › Pedir a um setor (o botão do alto, 30/11/2026) | quem abre a Visão do responsável, com login de pessoa (sem ele, o botão fica apagado e diz por quê) | quem pede escolhe | quem pede escolhe | quem pede escolhe | uma ou mais, da lista (a da Caixa) | das usinas escolhidas | a Minha equipe do responsável (`?equipe=<responsável>`), com o aviso |
| Usinas 360° › Minha equipe › o "Pedir" de cada linha dos blocos (30/11/2026) | idem | quem pede escolhe | quem pede escolhe | quem pede escolhe | a da linha, fixa (é a janela da usina do prontuário, aba Pedir) | a OS da linha vem escolhida, se estiver no retrato | a janela, aba Demandas da usina |

### Contratos › Indicadores: o que cada linha sugere (`torres/comando/indicadores_demanda.SUGESTAO`)

| Linha da aba | Setor sugerido | Tema sugerido | Por quê |
|---|---|---|---|
| PR e PR expurgado | Performance | Análise de geração e PR | a geração e o PR são da Performance |
| Disponibilidade e Disponibilidade expurgada | Supervisão Campo (com o supervisor da usina) | Informação de campo | a parada que passou do prazo pede o que aconteceu no campo |
| MPM, MPS e MPA | PCM | Programação de manutenção | a preventiva não feita é da programação |
| Supressão vegetal | Zeladoria | Roçada e vegetação | o serviço é da zeladoria |
| Lavagem de módulos | Zeladoria | Limpeza de módulos | idem |

O título vem com o que a célula é (a linha, a usina e o mês) e a descrição com o valor, a meta e, havendo, as paradas
que passaram do prazo com as OS. Quem pede troca o setor, a pessoa, o tema e o texto antes de enviar: a sugestão é só o
começo. Tema sugerido que o setor não tem fica em branco para escolher.

## Pôr o botão numa tela nova (os três pedaços)

1. **Os dados da janela**: uma rota JSON da tela, como `contratos/demanda.json` ou `etm/usina/demanda`, que devolve o
   `codigo` da sessão, um `novo_id`, a `acao` (a rota de sempre, `/t/comando/caixa-de-entrada/demandas/nova`, com o
   contexto na consulta), os setores, as pessoas, os temas, a sugestão, a usina e as OS dela (`demandas.os_das_usinas`).
   Ou, sem nada a sugerir, os campos de sempre (`comando/_demanda_nova.html` com o `demandas_tela.contexto`) num pedaço
   de página que a tela põe na janela, como a Minha equipe (`/t/campo/responsaveis/equipe/pedir`); e, com uma usina, a
   própria janela da conversa da usina (`/t/comando/conversa/usina/<id>/janela?aba=pedir&os=<nº>`, a do prontuário),
   cujo formulário sai de `demandas_tela.contexto_nova` (só o que ele mostra, com os temas numa cópia curta; desde
   01/12/2026, não mais do `contexto` da Caixa inteira). A Minha equipe pede essa janela ao passar o mouse na seta e usa
   a resposta UMA vez (o `novo_id`).
2. **A volta**: o contexto em `demandas_tela.demanda_nova` (`?chamado=`, `?etm=1`, `?contrato=`, `?equipe=`) e o
   endereço de volta em `_no_chamado`, com o `?ok=` ou o `?erro=` que a tela mostra como aviso.
3. **Esta página**: a linha da tabela, com o que vem pronto e por quê.

Nada de demanda paralela nem de regra de OS própria: a gravação é sempre o `demandas.abrir`.

Prova: `tests/test_comando_demandas.py` (as regras), `tests/test_comando_desligamento_programado_05_12.py` (o
desligamento programado), `tests/test_garantias_demanda_chamado_24_11.py` (o chamado),
`tests/test_contratos_gaveta_28_11.py` (a gaveta dos Contratos) e `tests/test_campo_minha_equipe_30_11.py` (a Minha
equipe: o pedaço, o botão apagado sem login de pessoa e a volta com `?equipe=`).
