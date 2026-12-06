# A OS da zeladoria no celular do terceiro: APR do dia, EPI, RDO e o mural da Segurança

Desenho de 06/12/2026. Origem: a reunião "Zeladoria - Nexus" de 25/11/2026 (o diretor de O&M, o Levi, o HEAD da
zeladoria e a analista que registra as datas). Decisão do Levi em 06/12: **quem preenche é o terceiro, por um link da
OS, sem conta**.

## Para que serve

Hoje o fornecedor da zeladoria preenche APR, EPI e diário de obra no site do SSO, solto, sem ligação firme com a OS; a
equipe da Segurança confere, baixa e salva à mão no SharePoint; não há como dizer, por OS, em que dias houve trabalho,
com APR, e em que dias não houve, e por quê. A reunião decidiu:

- A OS de zeladoria é o lugar do dia a dia do terceiro. **APR no dia, antes de qualquer outra coisa** (APR retroativa
  não faz sentido); **RDO ao fechar o dia** (data, avanço, pendências, fotos), que **pode ter data retroativa**, porque
  o terceiro tem as fotos com a data e a hora de quando tirou; o **EPI** entra na OS.
- A **integração** (vídeo e quiz) é do processo de terceiros, uma vez no início do contrato, e fica no site do SSO.
- **Dia sem atividade** (chuva, folga, acidente no trajeto, roçagem que não pode chegar perto dos trackers) é
  justificado; o prazo da OS pode ser remarcado; os números mostram o tempo real de execução contra os dias justificados.
- **Não se trava o fechamento da OS**: a regra é preencher no dia, como cultura; a exceção (celular descarregado) se
  trata caso a caso.
- **Um mural para a Segurança** acompanhar dia a dia (APR, EPI, RDO), no lugar do baixar e salvar no SharePoint; o
  histórico de APR e RDO por data, dentro da OS; o histórico de início e pausas na **nota da OS** do Fracttal.
- Piloto interno até 01/12; campo a partir de 07/12. O HEAD da zeladoria ficou de mandar as padronizações (o que é
  importante e o que não é); até elas chegarem, valem os formulários que o site do SSO já usa.

**Sucesso:** no piloto, cada OS de zeladoria em campo tem, por dia, APR + RDO ou uma justificativa, e a Segurança vê
isso numa tela só, sem baixar nada. **Fracasso, mesmo funcionando:** o terceiro travado no campo sem saída (sem
internet, sem integração registrada, celular sem bateria) e a equipe voltando ao papel; dado pessoal em claro no banco;
um envio que some calado.

## O que existe e o que se aproveita

- **Site do SSO** (`nexus/sso/CLAUDE.md`): fica no Cloudflare do HEAD e fala com a API do Nexus em `/t/sso`. Grava APR
  (`apr_submissoes`, já com `numero_os`), EPI (`epi_submissoes`), vistoria e diário (`diario_registros`) nos livros
  cifrados do SSO, pelo `GravadorSSO`, com as regras do anônimo (limite por IP, tetos, arquivos no disco do servidor,
  links assinados). As listas de opções da APR e do EPI (`shared/apr-opcoes.js`, `shared/epi-opcoes.js` do pacote em
  `Downloads\Deploy\sso_pacote_2026-11-12`) não têm dado pessoal e são as que o terceiro conhece.
- **Radar** (torre Zeladoria): a OS do fornecedor (`ordens_servico`: `numero` = nº da OS do Fracttal, `usina_id`,
  `usina_texto`, `servico`, `data`, `fornecedor_texto`, `status`, `fracttal` com a data marcada e a situação); os
  fornecedores com telefone (o link do WhatsApp já existe no Radar); o cronograma com as remarcações.
- **App de Campo:** tem um módulo de zeladoria (09/09/2026) para a equipe da Grid, com login Microsoft; 0 registros em
  90 dias. **Não entra neste trabalho.**
- **Nota da OS:** o Nexus só escreve no Fracttal com o login de quem está na tela (OS Creator; o comentário da
  Engenharia segue esse caminho, com o "só no Nexus" e o levar depois). Não há conta de serviço do Fracttal no Nexus.

## Abordagens consideradas

1. **Página do Nexus para o terceiro, com os formulários do SSO refeitos nela, gravando nos mesmos livros** (escolhida).
   O Nexus sobe por push (o piloto não espera ninguém); os dados caem nas mesmas abas que a Gestão do SSO já lê; o
   formulário da APR repete as mesmas perguntas e colunas. Custo: o formulário existe em dois lugares (o site e o link
   da OS) até o site deixar de ter APR e diário.
2. **Mudar o site do SSO** para receber a OS e o passo a passo do dia. Mantém um lugar só, mas o site é do HEAD e sobe
   pelo Cloudflare dele, e o Levi decidiu em 12/11 que o site fica à parte do Nexus. Não chega a tempo do piloto.
3. **Servir pelo Nexus as páginas do próprio site** (cópia do JS do site com a OS preenchida). Reaproveita a tela, mas
   cria uma segunda cópia do código do HEAD dentro do repositório público, que diverge na primeira mudança dele.

## O desenho

### 1. O link da OS

- Um link por OS do Radar com número do Fracttal: `<endereço público>/t/sso/os/<número>/<selo>`, o selo um HMAC
  curto do número com a chave do Nexus (nada guardado; outro número com o mesmo selo não abre). Debaixo de `/t/sso`
  porque o Caddy só manda ao Nexus o `/t/`, e porque ali já moram as regras do anônimo. Rota pública consciente
  (`auth.ROTAS_PUBLICAS` e o teste que cobra).
- **Onde o HEAD pega o link:** uma tela nova na torre Zeladoria, "OS em campo": as OS abertas do Radar com número, cada
  uma com Copiar link e Mandar no WhatsApp (o telefone do fornecedor do Radar), e o prazo previsto (abaixo).
- O link mostra só a OS dele: usina, serviço, empresa, o dia de hoje e os dias anteriores da OS (o que foi enviado em
  cada um, sem os nomes de quem assinou). Nada de outra OS, nem dado pessoal de outra pessoa.
- OS concluída, cancelada ou excluída no Radar: o link diz que a OS fechou e não recebe mais nada.

### 2. Quem preenche

- Quem abre o link informa o **CPF**. O Nexus confere com as presenças da integração (`iv_presencas`) com
  `status_aprovacao = aprovado`. **Sem integração aprovada, bloqueia** (Levi, 06/12/2026: "Bloqueia com liberação"): o
  link explica que a integração vem antes (com o endereço do site do SSO) e para ali, a não ser que o CPF esteja
  liberado (item 6). Quem **assina** a APR ou faz o EPI sem integração não trava o envio: aparece em vermelho no mural.
  O CPF fica no aparelho para os próximos dias (só no navegador dele) e vai cifrado em cada envio, como hoje.
- A empresa vem do Radar (o fornecedor da OS); o nome, da presença aprovada.

### 3. O dia no link

A tela abre no **dia de hoje**, com os passos na ordem e o que falta em destaque:

```
OS 15872 · Usina X · Roçagem · Empresa Y
Hoje, 07/12
  1. APR do dia ............ falta   [Preencher APR]
  2. EPI ................... feito em 07/12 (1º dia)
  3. RDO do dia ............ bloqueado até a APR
  Não houve trabalho hoje?  [Justificar o dia]
Dias anteriores
  06/12  APR ok · RDO falta  [Preencher o RDO de 06/12]
  05/12  Justificado: chuva
```

- **Qual relógio diz "hoje"** (decisão minha): o dia é o do aparelho no momento em que a APR foi aberta, guardado no
  rascunho; o servidor aceita se receber em até 36 h (a usina sem sinal) e nunca uma data futura. O mural marca "enviada
  depois" quando o dia do recebimento é outro, para a Segurança ver o atraso sem perder a APR.
- **Dias úteis** (decisão minha, pela fala da reunião: "na semana eles têm que ir"): segunda a sexta, menos os feriados
  nacionais que o Nexus já conhece (o plantão do COS). Sábado, domingo e feriado ficam cinza no mural, a não ser que
  tenha APR ou RDO; não pedem justificativa.
- **APR:** as mesmas perguntas e colunas do site (`apr_submissoes`): usina e OS já preenchidas, data **travada em
  hoje** (horário de Brasília), descrição da tarefa, atividades, instalações desenergizadas, EPIs, riscos, assinaturas
  desenhadas de cada um da equipe, observações, fotos de desvio. Uma por dia por OS basta; a segunda do mesmo dia é
  aceita (troca de equipe) e conta como o mesmo dia.
- **EPI:** o checklist do site (`epi_submissoes`), por colaborador, pelo serviço da OS. Pedido no **1º dia** da OS; nos
  outros dias, opcional (decisão minha; a reunião só disse que o EPI entra na OS). O serviço do Radar é texto livre e o
  EPI só tem três listas: roçagem ou supressão → `rocagem`; poda → `poda_quimica`; limpeza ou lavagem → `limpeza_modulos`
  (a mesma casa do App de Campo); fora delas, o link não pede EPI e o mural diz "serviço sem checklist de EPI".
- **RDO:** data (hoje ou um dia anterior da OS que ainda não tem RDO, até 7 dias para trás; nunca futuro), avanço do
  serviço (texto curto e um percentual opcional), pendências, fotos e vídeos, observação. Vai para `diario_registros`
  (as colunas de hoje, mais `numero_os`, `avanco`, `pendencias`). O RDO de um dia só abre depois da APR **daquele
  dia** (o dia sem APR fica para a exceção do item 6).
- **Justificar o dia:** motivo de lista fechada (Chuva; Folga ou fim de semana; Acidente ou imprevisto no trajeto;
  Aguardando liberação da Grid Co.; Outro) e um texto. Hoje ou dia anterior da OS, até 7 dias. Dia justificado não
  pede APR nem RDO.
- **Fotos com data:** o servidor lê a data da foto (EXIF, com o Pillow) quando ela existe. Foto de outro dia que não o
  do RDO **não é recusada**: o mural marca "foto de outro dia" (a reunião: "tem uns que estão misturando; é olhar com
  ele").
- **Sem internet na usina:** o que foi digitado fica guardado no aparelho até o envio dar certo, e o botão diz se
  enviou ou não, com o motivo. Nada some calado.

### 4. Onde o dado mora (PRIORIDADE 0)

- APR, EPI e RDO nos livros do SSO que já existem, pelo `GravadorSSO` (a mesma cifra, o mesmo diário, a mesma máquina
  que grava). O `numero_os` das abas do SSO **segue cifrado** (12/11/2026: o fornecedor digitou nome de pessoa nele no
  site); a ligação vai numa coluna nova em claro, **`os_link`**, que só o link preenche, com o número conferido contra
  o Radar (decisão minha). A APR e o diário que ainda chegarem pelo site, com o número digitado, **contam no mural**,
  casados depois de decifrar (só os dígitos) e marcados "pelo site".
- Livro novo **`nexus_sso_osg`**, aba **`fato_evento_osg`**, só cresce. Grão: **um evento de uma OS num dia**. Eventos:
  `justificativa`, `excecao` (liberação do HEAD), `prazo` (prazo previsto e remarcações), `nota` (linhas levadas à nota
  do Fracttal). Colunas que ligam em claro (`numero_os`, `data`, `evento`, `motivo` da lista fechada, quando); o texto
  livre e quem fez, cifrados. Entra no catálogo (`nexus/dados/catalogo.py`) com o grão e as dimensões antes de ir ao
  banco, e aparece em Base → Governança.

### 5. O mural da Segurança

Uma tela na torre Zeladoria, "Segurança das OS", aberta também ao setor da Segurança por Base → Acessos (a torre
Segurança · HSEQ não muda: tem programador próprio entrando por PR). Uma linha por OS em campo, uma coluna por dia
(os últimos 14 dias, o de hoje à direita), cada célula com:
- verde **APR + RDO**; amarelo **só APR** (o RDO pode chegar até 7 dias depois); azul **justificado** (o motivo no
  toque); vermelho **nada** (dia útil sem APR, sem RDO e sem justificativa); cinza fora do período da OS.
- **O período da OS** (decisão minha): começa no mais cedo entre a `data` do Radar, a data marcada no Fracttal e a 1ª
  APR; termina na conclusão no Radar ou, aberta, hoje. Antes do prazo ser posto, não há "atrasada"; só os dias.
- Os números por OS: dias desde o início, dias com APR e RDO, dias justificados, dias sem nada, prazo previsto e prazo
  atual (com as remarcações).
- O toque no dia abre o que foi enviado (APR, EPI, RDO, fotos pelo link assinado) e o PDF da APR que a Gestão do SSO
  já gera, se couber. Filtros: fornecedor, usina, serviço, só com vermelho.
- **Prazo:** o HEAD põe o prazo previsto na tela "OS em campo" (início e dias previstos; quando o Radar ou o Fracttal
  tem a data marcada, ela vem preenchida) e remarca pelo mural, com o motivo (as justificativas dos dias ficam ao lado).

### 6. As exceções (na 1ª entrega)

- **Liberar um CPF:** o HEAD (ou a Segurança) libera, no mural, um CPF sem integração aprovada por até 7 dias, com o
  motivo (integração feita e esperando a aprovação, por exemplo). O evento vai a `fato_evento_osg` (`excecao`, o CPF como
  HMAC, nunca em claro) e o mural mostra quem entrou liberado.
- **APR de um dia anterior:** libera para uma OS e uma data, com o motivo (celular sem bateria). O link passa a aceitar
  a APR daquele dia, uma vez. O dia fica marcado "APR liberada pela Grid" no mural, para sempre.

### 7. A nota da OS no Fracttal

Cada dia fechado (APR + RDO, ou justificativa) vira uma linha pronta, guardada no Nexus:
`[07/12/2026] APR ok (3 assinaturas) · RDO: avanço 40%; pendências: ... · Fotos: 6` ou
`[05/12/2026] Sem atividade: Chuva (texto)`. O mural mostra quantas linhas esperam e o botão **Levar à nota** escreve
todas, com o login do Fracttal de quem clica (o caminho do comentário da Engenharia), e marca cada uma como levada.
Automático, sem clique, só com uma conta de serviço do Fracttal, que o Nexus não tem (fica para depois).

## Fora do escopo

- O App de Campo e o módulo de zeladoria dele; o site do SSO (a integração segue lá, igual).
- Travar o fechamento da OS no Fracttal.
- Painel de números além do mural; aviso automático por WhatsApp ou e-mail.
- Trocar as perguntas da APR: só quando o HEAD mandar as padronizações.

## Restrições

Repositório público (nada de nome, CPF, telefone, fixture com dado real); cifra por padrão; rota pública só na lista
consciente; uma máquina grava; pt-BR, sem emoji, cor só por token, explicação no "!" amarelo; celular de 375 px
primeiro (é o terceiro no campo); horário de Brasília; o `CLAUDE.md` do SSO e o da Zeladoria em dia no mesmo trabalho.

## Para quem constrói decidir

A forma das telas dentro do padrão Nexus, os nomes de rota e de arquivo, a ordem das entregas (primeiro o link com APR,
EPI, RDO e justificativa, o mural e as duas exceções; depois a nota e o prazo), o tamanho do selo do link, e como reaproveitar o
desenho de assinatura que o Nexus já tem (a PT).
