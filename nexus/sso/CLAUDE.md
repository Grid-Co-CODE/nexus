# CLAUDE.md — SSO da zeladoria (a Integração de Segurança dos fornecedores) no banco do Nexus

O SSO é o app de saúde e segurança dos fornecedores da zeladoria (`sso-zeladoria.gridco.com.br`): integração por vídeo
com quiz e certificado, APR, checklist de EPI, vistoria antes e depois, diário de obra e o cronograma dos fornecedores, e
a Gestão (a equipe da Grid Co. aprova presenças e lê tudo). É um site estático no Cloudflare do HEAD da zeladoria, que
falava direto com o Supabase, o mesmo projeto do Radar. O pacote de migração (código byte a byte da produção, o esquema,
as permissões e os volumes) ficou fora do repositório, em `Downloads\Deploy\sso_pacote_2026-11-12` no PC do Levi.

Levi, 12/11/2026, com o Supabase parado (a cota estourou em 11/11): "vamos migrar, isso sim! pode pôr no mesmo banco do
Nexus"; e, no mesmo dia, **"Esse site fica a parte do nexus, o objetivo é apenas migrar os dados, tirar do supabase e
passar para o PG"**, escolhendo a API do Nexus para o site. O site fica no Cloudflare do HEAD, com a mesma cara; o Nexus
guarda os dados e responde no lugar do Supabase. Nada do SSO aparece no menu do Nexus. Quem mexe no SSO pelo Claude
Code (o HEAD da zeladoria) tem o roteiro em `ROTEIRO_CLAUDE_CODE.md`, nesta pasta.

## Como funciona

- **O site troca um arquivo só:** o `shared/supabase-client.js` dele pelo `site/supabase-client.js` desta pasta (o
  passo a passo do HEAD: `site/LEIA.md`). Esse arquivo é o `window.supabase` que o app já usa (`from().select().eq()`,
  `insert`, `update`, `delete`, `storage.from().upload`, `auth`, `rpc`), e fala com a API do Nexus em
  `https://app.gridco.com.br/t/sso`. O `/t/` porque o Caddy do servidor só manda ao Nexus os segmentos dele; um `/sso`
  cairia na Performance.
- **A API** (`api.py`, o blueprint `sso`): `/api/v/<view>` lê, `/api/gravar` grava, `/api/arquivo` envia arquivo,
  `/api/rpc/atualizar_progresso`; as duas funções do Supabase no mesmo caminho (`/functions/v1/iv-upload-arquivo`,
  `/functions/v1/iv-presenca-assinatura`) e os arquivos em `/storage/v1/object/public/<bucket>/<caminho>`, porque o JS do
  site monta esses endereços sozinho a partir do `IV_SUPABASE_URL`. O vídeo da sessão ativa sai em `/video/...`.
- **Rotas públicas, conscientes** (a lista `nexus/sso/publicas.py`, que o portão lê desde 21/12/2026: quem programa a
  Zeladoria mexe no acesso dos terceiros sem tocar no do Nexus; o portão só aceita dela rota `sso.*` fora da Gestão, e
  `tests/test_sso_publicas.py` cobra): o fornecedor não tem
  conta. Cada uma confere o passe ou cai na regra do anônimo, com o limite por IP (`limite.py`: largo, porque a equipe
  de uma usina sai pelo mesmo IP da operadora), o teto de tamanho e o `Origin` do site (`NEXUS_SSO_ORIGENS`, padrão
  `https://sso-zeladoria.gridco.com.br`; a resposta leva o CORS só para ele).
- **O endereço público, nunca o `request.host`** (`api.endereco_publico`): no servidor o pedido chega pelo proxy com o
  endereço interno (`10.32.28.19:5070`). Em 13/11/2026, o 1º dia do site no Nexus, toda vistoria, APR, EPI e diário com
  foto foi recusada ("endereço de arquivo que não é do SSO"), e o link do vídeo e das fotos da Gestão saía com o
  endereço interno. Vale `NEXUS_SSO_ENDERECO`; sem ela, a máquina local (o PC, a cópia de prova, os testes) usa o próprio
  endereço, e o resto, `https://app.gridco.com.br`. A página do administrador mostra o endereço público, a máquina e o
  IP que o Nexus vê. Prova atrás do proxy: a `porta_local.py` mantém o Host do navegador, como o Caddy por padrão, e
  não imita o servidor. Para provar, passe a cópia de prova por um repassador que troque o Host por um endereço interno e
  ponha `NEXUS_SSO_ENDERECO` com o endereço do repassador.
- **A Gestão entra pelo login do Nexus.** Sem passe, a página da Gestão vai a `/t/sso/voltar?para=<a Gestão>`, que
  exige o login (Fracttal ou senha de administrador; o setor não conta: `sso.voltar` está nos `LIVRES` do portão de
  setor) e volta com o passe no fragmento (`#nexus_sso=`, que não vai a servidor nenhum). O passe (`regras.py`) diz só o
  e-mail do login (ou que é o administrador), vale 8 h e vai no `Authorization`, como o token do Supabase ia. O
  "administrador" do passe é reconferido a cada pedido na lista de agora; o da senha de administrador (sem e-mail) vale
  2 h. Sair do Nexus não apaga o passe já emitido (o "Sair" do site apaga o dele). O `para` só aceita o endereço do site
  e o caminho `/gestao`.
- **O perfil:** a pessoa é casada pelo e-mail do login com o `iv_perfis` (como a Zeladoria com o `perfis` do Radar); sem
  linha, o id é um uuid fixo do e-mail, e o app cria a linha "pendente" (o servidor força o pendente e o próprio id). O
  administrador do Nexus ganha a linha aprovada no 1º acesso (`/api/eu`), com ou sem e-mail. **Quem tem a Zeladoria
  pelo acesso do Nexus é da Gestão** (17/12/2026, Levi: "quem tem acesso ao setor zeladoria não precisa de outra
  autorização"): o setor da pessoa do passe, lido a cada pedido sem a sessão (`setor_telas.telas_do_email`), ou a
  aprovação no Radar, vale como aprovado, e a própria linha do `iv_perfis` volta aprovada na leitura, sem gravar. Com o
  portão por setor desligado ou o banco sem responder, vale só o `iv_perfis`.

## Quem pode o quê (o RLS da seção 7.2 do pacote, `esquema.py`)

- **Fornecedor (sem passe):** só envia. Lê só o que o formulário precisa: a sessão ativa, a própria visualização pelo id
  (a lista inteira, que o RLS deixava, não sai) e as usinas do diário. Na linha dele, o servidor decide os campos dele
  (`DO_SERVIDOR`: a presença nasce "pendente" e origem "app", sem aprovação nem certificado; a vistoria sem marca de
  edição), confere que a sessão está ativa e que todo endereço dentro da linha é arquivo deste Nexus num bucket do SSO ou
  assinatura desenhada (`data:image/...`), e a fase da vistoria só "antes" ou "depois". Tetos (revisão de 12/11/2026,
  contra encher a memória e o disco do servidor): até 20 linhas e 2 MB por pedido, 1 MB por linha (a maior real tem
  130 KB), e por hora 120 linhas e 50 MB por IP, 500 MB de linhas e 10 GB de arquivos de todos os anônimos juntos.
- **Pendente:** só a própria linha do perfil. **Aprovado:** tudo, como o `is_gestao_aprovada()`.
- **O que o Postgres garantia** (`esquema.py`, copiado do `schema_sso_atual.sql`): os padrões (`gen_random_uuid()`,
  `now()`, as listas vazias, os textos do certificado), as obrigatórias, as listas fechadas (os CHECK), a chave
  repetida. A linha nova tem todas as colunas (o que não veio fica nulo). O cronograma_historico só recebe linha nova.

## A gravação

O gravador da Zeladoria (`nexus/zeladoria/gravacao.Gravador`), com o mapa do SSO (`gravacao.GravadorSSO`: as
`TABELAS`, o diário `<NEXUS_DADOS>/sso/diario.jsonl` cifrado com o contexto `sso/diario`, o prefixo da cifra `sso`):
a mudança entra na hora no estado e no diário; o lote (2 s sem mudança ou 20 s) grava os livros que mudaram pelo
`livros.publicar`, conferindo antes e depois, e só então esvazia o diário; ao subir, o diário se reaplica. As abas que
nunca encolhem (`tabelas.SO_CRESCE`: as presenças, as visualizações, a APR, a vistoria, as usinas do diário, o histórico
e o inventário) têm a trava `so_cresce` do catálogo. A lista de usinas do diário não: o fornecedor escreve nela sem lista
fechada (já escreveu o nome de uma pessoa), e o administrador tira o que não é usina na página `/t/sso/admin`.

- **Uma máquina grava:** a mesma da Zeladoria (o interruptor da página da troca, `/t/zeladoria/troca`, ligado no servidor
  desde 12/11/2026). `NEXUS_SSO_GRAVA` (1 ou 0) vence onde existir. Onde não grava, a API responde 503 "este Nexus não
  guarda o SSO", e o site mostra o erro sem perder o que foi digitado.
- **A 1ª leitura** dos sete livros leva ~40 s (o APR tem 4,8 MB): o `servir.py` aquece por trás ao subir
  (`api.aquecer_ao_subir`; desde 16/11/2026 na fila de subida, `nexus/casca/subida.py`), e o pedido nunca espera a leitura: sem o gravador carregado, ela começa por trás e o pedido
  volta 503 "carregando" (revisão de 12/11/2026: 32 pedidos esperando os 40 s tomavam todas as threads e paravam o Nexus
  inteiro). Toda falha da leitura espera 30 s antes da próxima tentativa.
- **O progresso do vídeo** (o bug da seção 6 do pacote: o app chamava `rpc("atualizar_progresso")` e a função estava em
  outro esquema; 0 de 52 visualizações tinham progresso): grava pelo Nexus, com a regra da função do banco (concluído
  com o maior entre 97% e a duração menos 3 s) e um degrau de 30 s (o app manda a cada 4 s; sem o degrau, o livro da
  integração seria regravado sem parar).
- **O link de assinatura** (`/campo/assinar.html?id=`): o GET dá só o nome e se já assinou; o POST grava só se ainda não
  há assinatura, com as mesmas mensagens da função do Supabase.

## A OS pelo link do terceiro (06/12/2026)

Reunião "Zeladoria - Nexus" de 25/11/2026: a OS de zeladoria vira o lugar de trabalho diário do terceiro (APR no dia,
antes de tudo; EPI no 1º dia; RDO no fim do dia; dia sem trabalho justificado). Desenho:
`docs/superpowers/specs/2026-12-06-osg-zeladoria-design.md`; plano: `docs/superpowers/plans/2026-12-06-osg-zeladoria.md`.
Levi, 06/12/2026: **"Terceiro, pelo link"**; em 07/12/2026 a entrada pelo CPF saiu e veio a conta da empresa (desenho:
`docs/superpowers/specs/2026-12-07-conta-empresa-terceira-design.md`).
- **O link** (`osg_rotas.py`): `/t/sso/os/<chave>/<selo>`, a chave o número do Fracttal (as OS antigas do Radar) ou
  `S<n>` (o serviço de zeladoria, abaixo), o selo um HMAC curto da chave com a chave do Nexus (nada guardado; outra
  chave com o mesmo selo dá 404). Rotas públicas conscientes (`api.PUBLICAS` e `auth.ROTAS_PUBLICAS`). A página
  (`templates/sso/osg.html`, `static/sso/osg.js` e `.css`) não leva dado de ninguém: a OS chega pelo `/dia`, depois
  de entrar.
- **A conta da empresa** (`contas.py`, `conta_rotas.py`; Levi: "Uma conta por empresa (nome de usuário…)"): uma por
  fornecedor do Radar, na aba `dim_conta_terceiro` do livro `nexus_sso_terceiros` (fora das `VIEWS`: a Gestão não lê),
  ligada pelo `fornecedor_id`; usuário e hash da senha cifrados. A zeladoria gera o link de senha (`/t/sso/conta/<código>`,
  7 dias, uma vez; o novo mata o velho: "Quando esquece a senha a zeladoria pode criar um link novo"), a empresa escolhe
  usuário e senha. Entrar pede usuário e senha (teto de tentativas por IP); o passe (30 dias, no aparelho, `X-OSG-Passe`)
  diz a conta e a sessão, vale para todas as OS da empresa e é reconferido a cada pedido (conta ativa, mesma sessão, OS
  da empresa: o serviço pelo `fornecedor_id`, a OS antiga pelo nome casado sem acento, caixa nem espaço). Senha nova ou
  conta desativada tiram todos os celulares. "Meus serviços" (`/t/sso/terceiro`) lista os serviços e OS da empresa.
- **A APR pede a integração** (Levi: "Pro cara fazer a APR ele tem que fazer a integração"): quem assina sem a
  integração aprovada no SSO recusa a APR com os nomes (`osg.tem_integracao`); o formulário sugere a equipe da empresa
  com integração. O EPI segue com o nome digitado, marcado em vermelho no mural se não tiver integração.
- **O serviço de zeladoria** (`servicos.py`, aba `fato_servico_zeladoria`; Levi: "O link é fixo por atividade e
  período… Por aquele serviço"): a zeladoria cria fora do Fracttal (usina, atividade, empresa, início e fim, até 180
  dias), o terceiro faz o dia a dia pelo link e clica **Finalizar** (precisa de um dia completo e de nenhum pendente), a
  zeladoria revisa, devolve com motivo ou aprova, e aí o Nexus cria a OS do Fracttal já concluída
  (`nexus/torres/zeladoria/CLAUDE.md`). `osg.trabalhos` junta serviços e OS antigas no mesmo formato (`tipo`, `rotulo`,
  `aberta`, `na_tela`), e toda regra do dia vale igual para os dois pela chave (`osg.chave_os`). O serviço nunca casa com
  o número digitado no site antigo.
- **As regras** (`osg.py`, puras): a APR é do dia do aparelho em que foi aberta (`aberta_em`), aceita até 36 h depois (a
  usina sem sinal; marcada "enviada depois"), nunca no futuro, o dia anterior só liberado pela Grid e uma vez; o EPI segue
  o dia da APR (no 1º dia, pelas três listas do serviço); o RDO só depois da APR, até 7 dias para trás, um por dia, com
  5 a 10 fotos (07/12/2026, como no SSO; `osg_rotas.RDO_FOTOS`), e a data da foto (EXIF) gravada em `fotos_datas` (a
  foto de outro dia aparece no mural); a justificativa, até 7 dias, pela lista `tabelas.MOTIVOS` ("Outro" pede texto). OS concluída, cancelada ou excluída no Radar: 409 "a OS
  fechou". O SSO carregando ou desligado: 503, e a página guarda o que foi digitado.
- **O checklist da atividade** (`checklist.py`, regras puras; 07/12/2026, Levi: "O terceiro, pelo link"; desenho:
  `docs/superpowers/specs/2026-12-07-checklist-servico-zeladoria-design.md`): o serviço guarda uma CÓPIA do tema da Nova
  solicitação na coluna `checklist` (cifrada; o tema mudado depois não muda o serviço em campo). Os itens do tema são a
  **inspeção inicial**, antes do 1º RDO (`POST .../checklist`, uma vez; o RDO e o Finalizar recusam 409 sem ela); os três
  da base do OS Creator são o **fechamento**, no Finalizar (o "Descreva a atividade" vira o texto final). A foto só com
  avaria (`foto_obrigatoria`, a mesma regra no `osg.js`, provada no node): número acima de 0, Alerta ou Falhou, texto que
  não diz "sem dano"; Sim/Não e lista, opcional; o fechamento, sempre; até 10 por item, só do próprio link
  (`osg/<número>/checklist/...`, sem a assinatura de 12 h). Sem tema (o "Outro" ou "Sem checklist"), o link segue como
  antes. A foto do checklist que foi à subtarefa da OS do Fracttal, conferida, sai do disco do Nexus
  (`nexus/torres/zeladoria/CLAUDE.md`, o Aprovar); as do RDO, da APR e do EPI ficam.
- **O servidor decide** `os_link`, `aberta_em` e `fotos_datas` (`esquema.DO_SERVIDOR`): o site anônimo que os mandasse
  faria a APR de outro dia contar como do dia (o teste `test_o_site_nao_diz_de_qual_os_link_veio`). Também a usina, o
  número, a empresa e o responsável da APR, pelo Radar e pelo passe. Cada envio é idempotente pelo id do aparelho.
- **No celular:** cada formulário fica no `localStorage` (por OS e por dia) até o servidor dizer "ok", e o formulário
  enviado não guarda mais rascunho (a prova de 06/12/2026: o aviso de "enviado" tirava o foco do campo digitado e o
  "change" atrasado regravava o rascunho, e a página dizia "1 formulário guardado, ainda não enviado"); as fotos sobem
  inteiras (o EXIF precisa chegar), para `diario-midia` e `apr-arquivos` em `osg/<número>/...`, **no máximo quatro
  partes no caminho** (`arquivos.CAMINHO`: a foto do RDO com cinco era recusada, "caminho de arquivo inválido";
  `tests/test_sso_osg_caminhos.py` monta os caminhos com o próprio osg.js no node); a assinatura é o quadro de 600 x 200
  da PT, em papel branco.
- **O rascunho que ainda se manda** (`rascunhoVivo` no osg.js, as mesmas regras do `osg.py`; a revisão final de
  06/12/2026): o vivo ganha um Continuar (a APR aberta às 23:50 sem sinal, dentro das 36 h, aparece em "Dias
  anteriores"), o morto sai do celular (dia já feito, EPI de outro dia, fora dos 7 dias, OS fechada), e a faixa
  "formulário guardado" conta só os vivos. O dia justificado ainda oferece a APR ("Houve trabalho afinal?"). A página
  parada há mais de 10 min, ou que virou o dia no aparelho, relê o dia ao voltar à aba e antes de abrir um formulário
  (a aba aberta desde ontem mandava a APR com a data de ontem); sem sinal, segue com o dia guardado. O "Sair deste
  celular" apaga os rascunhos (o celular dividido), perguntando antes se há algum. Prova:
  `tests/test_sso_osg_caminhos.py` roda a `rascunhoVivo` no node.
- **O período da OS tem teto** (`osg.PERIODO_MAX_DIAS`, 400 dias para trás do fim): a data absurda que o site anônimo
  manda (0001, 1900) não estica a OS nem vira 14 mil dias de conta a cada pedido; a data de fora da janela não serve nem
  de início.
- **Antes do link** (`osg.COBRA_DESDE`, 07/12/2026): o dia sem nada antes do lançamento fica "Antes do link da OS", não
  vermelho, e não pede justificativa; o que chegou antes aparece com a cor dele.
- **O visual é o do App de Campo** (08/12/2026, Levi: "o layout desse app ficou meio bosta! use o layout do app de
  campo como inspiração!"): coluna de até 480 px; a entrada com o símbolo da Grid grande e o botão verde no polegar (a
  OS, Meus serviços e o link de senha, a macro `entrada` de `templates/sso/_osg.html`, com o topo escondido por
  `body.osg-entrando`); o topo fino com a seta (no dia, a Meus serviços; no formulário, volta ao dia, e o título é o do
  formulário); o dia com a barra dos passos feitos; os passos numerados, o selo com o ponto quadrado; Meus serviços com
  um cartão por serviço, os em campo primeiro. O botão de ação é verde no escuro e navy no claro, como no App. Cor só
  por token (`static/sso/osg.css`). Prova: a cópia de prova a 375 px, escuro e claro, nas três páginas e num formulário.
- **O que a APR e o diário do site trazem com o número digitado** contam no mural, casados pelos dígitos e marcados "pelo
  site". O diário do site não tem número de OS: fica de fora.

## A cifra

O molde da Zeladoria (`nexus/zeladoria/guardar.py`, com a regra de `tabelas.coluna_cifrada` e o contexto
`sso/<aba>/<chave>/<coluna>`). Todo texto, JSON e lista vai cifrado: nome, CPF, telefone, e-mail, empresa, as
assinaturas em base64, os formulários inteiros e **todo texto que o fornecedor escreve sem lista fechada** (12/11/2026:
um fornecedor digitou o nome de uma pessoa como usina em 5 vistorias e na lista do diário, que a 1ª cópia tinha deixado
em claro; a revisão do mesmo dia achou a mesma porta no número da OS, no serviço da vistoria e do diário e no número do
certificado). Em claro só ids, datas e o que é lista fechada e conferida: os estados, a origem, a fase da vistoria e o
serviço do EPI. A leitura aceita o texto em claro da cópia antiga (só
decifra o que está cifrado), e o botão "Regravar cifrado" da página do administrador regrava os sete livros com a regra
de agora. **Feito no servidor em 12/11/2026** (os sete livros na versão 1; conferido no banco por GET: a usina, o número
da OS, o serviço, o número do certificado e a lista de usinas do diário, 0 em claro). A página diz "Regravando" enquanto o
lote grava, relê a situação a cada 3 s (`/t/sso/admin/situacao`) e diz "Pronto" ou o erro; o 2º clique durante a
regravação não pede outra. Caso: na 1ª vez a página ficou em "gravando…" sem se atualizar, e o Levi não soube que tinha
terminado. O histórico de cada linha na API ainda guarda o valor antigo (só a T.I. apaga).
A assinatura grande passa de 32 mil caracteres e vai partida em colunas `__p2`, `__p3`...

## O que está no banco do Nexus

Um livro cifrado por módulo (`tabelas.py`), cada aba com o nome da view que o app usa, mais a aba `atualizacao` (o tipo
de cada coluna, a chave, quantas linhas, a versão):

| Livro | Abas |
|---|---|
| `nexus_sso_integracao` | `iv_sessoes_video`, `iv_visualizacoes`, `iv_presencas`, `iv_perfis` |
| `nexus_sso_apr` | `apr_submissoes` |
| `nexus_sso_epi` | `epi_submissoes` |
| `nexus_sso_vistoria` | `vistoria_checklists` (a tabela solta `public.checklists` do Supabase; o app pede "checklists") |
| `nexus_sso_diario` | `diario_registros`, `diario_usinas` |
| `nexus_sso_cronograma` | `cronograma_periodos`, `cronograma_historico` (só cresce), `cronograma_fornecedores` |
| `nexus_sso_arquivos` | `arquivos`: o inventário dos 5.079 arquivos do Storage (bucket, caminho, tamanho, tipo) |
| `nexus_sso_osg` | `fato_evento_osg` (06/12/2026, a OS pelo link): justificativa, liberação de APR, prazo e nota, um evento de uma OS ou serviço num dia (os `excecao_cpf` antigos ficam, sem valer desde 07/12); nasce na 1ª mudança, fora da cópia do Supabase (`tabelas.LIVROS_DA_COPIA`) |
| `nexus_sso_terceiros` | `dim_conta_terceiro` (07/12/2026, 1 linha = 1 empresa terceira do Radar: usuário, senha, link e sessão) e `fato_servico_zeladoria` (1 linha = 1 serviço: usina, atividade, empresa, período, estado e a OS do Fracttal criada); também fora da cópia |

## Os arquivos (fotos, vídeos, PDFs dos certificados)

No disco do servidor, `<NEXUS_DADOS>/sso/arquivos/<bucket>/<caminho>`, com o mesmo bucket e caminho do Storage
(`arquivos.py`). ~1,5 GB por mês em outubro de 2026: grande demais para o banco.
- **Quem envia:** o fornecedor nos buckets dos formulários (`apr-arquivos`, `epi-fotos`, `checklist-fotos`,
  `diario-midia`), nunca por cima de um arquivo que já existe nem no caminho de um arquivo antigo do inventário (a foto
  plantada passaria por prova na Gestão e por resgatada); a Gestão em todos, com o `upsert` (o certificado corrigido
  sobrescreve). O teto do corpo vale ANTES de ler o formulário (`api._limitar_arquivo`): depois da 1ª leitura do
  `request.form`, o Flask já conferiu com o limite geral de 25 MB, e o vídeo de 28 MB voltava 413. O tipo pelos primeiros bytes (foto, vídeo, PDF; nunca HTML). Tetos: foto 15 MB, vídeo do diário 50 MB (o
  maior que chegou tinha 45,8 MB), vídeo da integração 200 MB. O disco com menos de 2 GB livres recusa.
- **Quem abre:** só com o link assinado (`?a=`, 12 h) que a Gestão recebe ao ler: toda URL de arquivo dentro das linhas
  (`/storage/v1/object/public/...`, de qualquer endereço, inclusive as antigas do Supabase) sai trocada pelo endereço do
  Nexus com a assinatura, e o que a Gestão manda de volta vai ao banco sem ela. O `<img>` e o html2canvas do PDF não
  mandam o passe, por isso a assinatura no endereço (e o CORS para o site). No Supabase os buckets eram públicos. O envio
  devolve o link assinado também ao fornecedor, para a miniatura da foto que ele acabou de anexar (a vistoria e o diário
  mostram a foto pelo endereço; sem a assinatura ela aparecia quebrada), e a linha dele vai ao banco sem a assinatura. O
  vídeo da sessão ativa abre sem login (`/video/...`, com o Range).
- **Os antigos (~2,5 GB) ficaram travados no Supabase** desde 11/11/2026 (402 até pelo painel): aparecem quebrados até o
  resgate. A página do administrador (`/t/sso/admin`) recebe uma pasta baixada de um bucket e põe cada arquivo no caminho
  do inventário que termina igual. **O vídeo da integração (28 MB) também ficou lá:** até o administrador enviá-lo pela
  mesma página (ou a Gestão, em Sessões / Quiz), a integração não passa do vídeo.

## A cópia (feita uma vez, em 12/11/2026)

1. **Exportar no SQL Editor do Supabase** (o painel ainda lê o banco), em três partes: o APR; o EPI com a vistoria; e o
   resto com os tipos (`format_type`), as chaves primárias e o inventário (`storage.objects` dos sete buckets). Salvas
   fora do repositório (`Downloads\Deploy\sso_2026-11-12`): têm dado pessoal.
2. **Ensaiar:** `python ferramentas/copiar_sso.py --pasta <pasta das partes>` (só conta). **Gravar:** com `--gravar`.
   Depois que o Nexus gravar alguma mudança (versão acima de 0), a cópia recusa passar por cima.

Contagens da exportação de 12/11/2026: sessões 1, visualizações 52, presenças 31, perfis 5, APR 162, EPI 78, vistorias
85, diário 104, usinas 54, cronograma 8, histórico 62, fornecedores 8, arquivos 5.079.

## Como provar

- `python -m pytest tests/test_sso_api.py tests/test_sso_copia.py tests/test_sso_ponte.py tests/test_sso_osg_*.py -q` (com o `.env`): o
  fornecedor envia e não lê, o pendente só vê o perfil dele, o aprovado vê com os links assinados e aprova, a linha do
  fornecedor nasce pendente, as obrigatórias e as listas fechadas, o link de outro site recusado, o limite por IP, o
  arquivo só com a assinatura, o certificado que sobrescreve, o vídeo ativo sem login, o progresso em degraus, o link de
  assinatura uma vez, o diário que se reaplica, a cifra no banco e a usina em claro antiga regravada cifrada; a ponte do
  site no node (`tests/sso_ponte_node.js`).
- **A prova de ponta a ponta (12/11/2026):** a cópia de prova (`ferramentas/subir_copia_de_prova.py --porta 5171`, com
  `NEXUS_SSO_GRAVA=1`, `NEXUS_SSO_ORIGENS=http://127.0.0.1:5187`, `NEXUS_DADOS` de rascunho e uma `NEXUS_SECRET_KEY`
  descartável, para o passe tirado nela não valer fora) e o site do pacote servido em `127.0.0.1:5187` com o arquivo
  novo (só a linha `var NEXUS` trocada). Feitos pelo site, com dado fictício e o banco real só lido: a integração
  inteira (vídeo enviado pela página do administrador, quiz, assinatura, presença), a APR com foto, o EPI, a vistoria e
  o diário com foto, o fornecedor lendo 0 linhas; a Gestão pelo login do Nexus (as 11 abas, 9 aprovações), o perfil com
  assinatura, a aprovação com o certificado (PDF de 587 KB no disco), o certificado e a foto da APR abrindo só com a
  assinatura (sem ela, 403), e o Excel das cinco abas (APR 163 linhas, EPI 78, vistoria 85, diário 104). A página do
  administrador no computador e a 375 px, sem rolar de lado.

## O que falta

- **A 1ª presença nova da integração:** de 12/11 a 15/12/2026 o arquivo do vídeo da sessão ativa
  (`integracao-zeladoria.mp4`) não estava no servidor, e a integração não passava do vídeo (o `/video/...` dava 500; hoje,
  sem o arquivo, 404 com a frase). Em 15/12/2026 o administrador enviou em `/t/sso/admin` a gravação original (01/09/2026,
  31 min, 210 MB, acima do teto de 200 MB) comprimida para 720p, 31 MB, e o `/video/...` respondeu 206. Falta ver a 1ª
  presença nova no livro.
- **Os gestores entrarem no Nexus:** o login é o do Fracttal (ou a conta Microsoft, quando a T.I. ligar); quem não tem
  conta lá não chega à Gestão.
- **Os arquivos antigos:** resgatar se o Storage do Supabase voltar, pelo inventário.
- **Arquivo órfão:** o fornecedor envia as fotos antes da linha; foto de um envio que falhou fica no disco sem dono.
