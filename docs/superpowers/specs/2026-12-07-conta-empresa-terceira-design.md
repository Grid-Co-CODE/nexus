# A conta da empresa terceira no link da OS de zeladoria (07/12/2026)

## Por quê

O link da OS (06/12/2026, `2026-12-06-osg-zeladoria-design.md`) abria com o CPF de quem fez a integração. O Levi, ao
revisar: "o jeito que tá aí com o CPF não dá certo não, ficou ruim demais"; "É melhor criar um acesso próprio. E aí o
cara da zeladoria só bota o nome da empresa terceira... a empresa terceira gera uma senha".

## Decisões do Levi (07/12/2026)

1. **Uma conta por empresa**, "nome de usuário e fodase": só usuário e senha. O resto vem do cadastro de fornecedores do
   Radar (empresa, contato, telefone), que já existe.
2. **Para fazer a APR, a pessoa tem de ter a integração aprovada**: bloqueia (antes só marcava em vermelho no mural).
3. **Esqueceu a senha: a zeladoria gera um link novo** para criar outra.

## O desenho

- **O dado:** livro novo `nexus_sso_terceiros`, aba `dim_conta_terceiro` (grão: 1 empresa terceira do Radar). Liga pelo
  `fornecedor_id` do Radar (em claro); usuário, nome da empresa e o hash da senha (scrypt do werkzeug) vão cifrados como
  todo texto do SSO. `geracao` conta os links de senha (o link leva o número; criar a senha avança: o link vale uma vez,
  e o link novo mata o velho); `sessao` avança a cada senha nova (os celulares entrados antes saem). Fora das `VIEWS`: a
  API do site (a Gestão) não lê a aba.
- **O link de senha** (`/t/sso/conta/<código>`): o código é assinado pelo Nexus com a conta e a geração, vale 7 dias.
  A página pede usuário (3 a 40 letras, números, ponto, hífen ou sublinhado, sem repetir entre empresas) e a senha (8 ou
  mais, duas vezes). Depois de criar, vai à lista das OS da empresa.
- **Entrar:** o link da OS e a lista das OS (`/t/sso/terceiro`) pedem usuário e senha. O passe (30 dias, no aparelho)
  diz a conta e a sessão e vale para todas as OS da empresa; a cada pedido o Nexus confere que a conta segue ativa, a
  sessão é a mesma e a OS é da empresa (o Radar liga a OS ao fornecedor pelo nome: casado sem acento, caixa nem espaço,
  com o nome atual do fornecedor no Radar). Tentativas de entrar têm teto por IP.
- **A APR:** quem assina tem de ter a integração aprovada no SSO (`osg.tem_integracao`); o nome sem integração recusa a
  APR com a lista dos nomes. O formulário sugere os nomes da equipe da empresa com integração aprovada (a presença
  aprovada com a empresa casada pelo nome), e o primeiro a assinar é o responsável. O RDO leva o responsável da APR do
  dia.
- **A zeladoria** (OS em campo → Contas das empresas, `/t/zeladoria/os-campo/contas`): a lista dos fornecedores do Radar
  com OS aberta primeiro, a situação da conta (Ativa, Link enviado, Sem conta, Desativada) e, nos três pontos, Gerar link
  de senha (Copiar e WhatsApp, o telefone do Radar), Desativar e Reativar. Em OS em campo, a OS de empresa sem conta
  ativa aparece marcada, e o número do alto conta as OS sem conta.
- **Sai:** a entrada pelo CPF, o Liberar CPF e o número "CPFs liberados" do mural (no lugar, "Sem conta"). Os eventos
  `excecao_cpf` antigos continuam no livro, só não valem mais.

## Fica para o construtor (as minhas escolhas)

- A lista das OS da empresa (`/t/sso/terceiro`) é simples: número, usina, serviço e o botão da OS.
- O EPI segue com o nome digitado (a decisão 2 é da APR); o mural continua marcando em vermelho o EPI sem integração.
- O passe velho do CPF deixa de valer na subida: quem estava dentro entra de novo com usuário e senha.

## O serviço de zeladoria (07/12/2026, a 2ª parte)

Levi, na revisão ponto a ponto: "a zeladoria criaria um OS fora do fractal… ao ele finalizar, que viraria um OS… Com todo
o histórico"; "O link é fixo por atividade e período… Por aquele serviço"; e as três respostas: (1) "Depois da Zeladoria
revisar e aprovar tudo ela cria e já finaliza, com a data de início e fim"; (2) "O padrão preenchido leva em
consideração as OSs com o tipo de tarefa 'Zeladoria' no fractal".

- **O dado:** aba `fato_servico_zeladoria` no mesmo livro `nexus_sso_terceiros` (grão: 1 serviço = 1 usina, 1
  atividade, 1 empresa, 1 período). A chave do link é `S<número>` (`osg.chave_os`): toda regra do dia (APR, EPI, RDO,
  justificativa, cores, prazo, mural) vale igual, porque os eventos e os envios casam pelo `os_link`.
- **O ciclo:** Em campo → Aguardando revisão (o terceiro clica Finalizar: precisa de um dia completo e de nenhum dia
  pendente) → Concluído (a zeladoria aprova e o Nexus cria a OS no Fracttal) ou Cancelado. A zeladoria pode devolver
  (volta a Em campo, com o motivo, que o terceiro vê). Um serviço por usina, atividade e período que se cruza.
- **A OS do Fracttal:** criada já concluída (`create_work_orders_bulk` com `finalizar`), com o início e o fim reais (o
  1º dia de APR e o último de RDO, editáveis na revisão), o responsável escolhido e a nota com o histórico do dia a dia.
  O padrão (ativo, tarefa, classificações, subtarefas) vem da OS do Radar da mesma usina (a mesma atividade primeiro, a
  mais nova) cujo tipo de tarefa no Fracttal é "Zeladoria". Grava com o login do Fracttal de quem clica
  (`/os/_nexus/servico/...`); uma reserva de 10 min impede a 2ª OS no clique duplo, e o erro libera a nova tentativa.
- **As OS antigas do Radar** com número do Fracttal continuam com o link delas, até fechar.
- **Prova pendente:** criar uma OS concluída no TESTE - PA, lendo de volta. A OS concluída não se cancela nem se edita.

