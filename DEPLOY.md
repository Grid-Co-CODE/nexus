# Nexus no servidor: passo a passo para a T.I.

O Nexus é um app Flask (Python), servido pelo waitress, atrás de um proxy com HTTPS. Um processo só: não tem banco
próprio nem fila. O estado fica em arquivos na pasta `dados/` do projeto; o dado compartilhado vai para a API
db_performace (PostgreSQL da Grid Co.).

**O código vem do GitHub** (`github.com/Grid-Co-CODE/nexus`, público: o clone não precisa de chave). **O que não está
no GitHub** vem num pacote à parte que o Levi envia por canal privado, o `nexus-acessos-AAAA-MM-DD.zip`:

| Caminho no pacote | O que é |
|---|---|
| `.env` | os segredos do Nexus: chave da sessão, senha de entrada, chave da cifra do cadastro, token de escrita na API db_performace, o token do repositório do PCM para Publicar no App (`NEXUS_PCM_GITHUB_TOKEN`, desde 09/10/2026). Também leva o endereço e a chave só de leitura da plataforma de Performance (`NEXUS_PLATAFORMA_URL`, `NEXUS_PLATAFORMA_TOKEN`), a chave do passe da porta única (`NEXUS_SSO_CHAVE`, desde 09/10/2026, a MESMA da plataforma; seção 7e) e a chave do código da pessoa do App de Campo (`NEXUS_PESSOA_HMAC`) |
| `nexus/torres/oscreator/os_creator/.env` | a credencial do Fracttal (OS Creator, motor do PCM e a fila da Aprovação de OS usam a mesma) |
| `dados/cadastro_ensaio.json` | o cadastro do BD_Operações (o sensível vai cifrado; a chave está no `.env`) |
| `dados/de_para_regras.json` e `dados/de_para_atual.json` | as decisões e o estado da seção Ligações entre bases (Base → Governança de dados) (o de-para entre as bases) |
| `dados/pcm/insumos.json` | os insumos da programação semanal do PCM (prioridades, confiabilidade, feriados e o histórico, já com a S41 publicada) |
| `dados/pcm/_ativos_classificacao_cache.json` | a lista de usinas do Fracttal (a tela de observações do PCM usa) |
| `dados/campo/identidades.json` | o cadastro do App de Campo (nome, e-mail e supervisor de cada técnico): **dado pessoal** |
| `dados/acessos.json` e `dados/acessos_logins.json` | os administradores dados pela tela Base → Acessos (com a auditoria) e quem entrou nos últimos 30 dias (só e-mail e hora): **dado pessoal** |

Os dois `.env` e a `dados/` nunca vão para o git (o `.gitignore` já barra), nem para pasta compartilhada, e-mail aberto
ou grupo de conversa.

## 0. O que o servidor precisa

- Linux com **Python 3.14**, `git` e `unzip`. Proxy com HTTPS na frente (exemplo abaixo com o Caddy).
- Saída para a internet: `github.com` (código), `app.gridco.com.br` (API db_performace e plataforma de Performance),
  `app.fracttal.com` e `one.fracttal.com` (Fracttal), `raw.githubusercontent.com` (banco do PCM), `api.github.com`
  (Publicar no App: grava a semana no repositório do PCM),
  `apiprevmet3.inmet.gov.br` (avisos meteorológicos do INMET), `dataserver-coids.inpe.br` (focos de queimada e risco
  de fogo do INPE), `power.larc.nasa.gov` (irradiação diária da NASA POWER) e `firms.modaps.eosdis.nasa.gov` (fogo das
  últimas 24 h dos satélites da NASA, desde 10/10/2026): os quatro últimos são da tela Performance → Clima e risco, só HTTPS
  (443), leitura pública, sem chave. A NASA só é chamada pela PÁGINA de uma usina (um pedido por
  usina, guardado por 12 h), nunca pela tela principal. Sem eles a tela abre e mostra as fontes como "fora agora". O mapa de
  calor do risco de fogo (Mapa de risco, 09/10/2026) usa o mesmo `dataserver-coids.inpe.br`: nenhuma saída nova.
- Saída para `satellite-api.open-meteo.com` e `ftp.cptec.inpe.br` (HTTPS, 443, desde 02/12/2026): a consulta de satélite
  de uma usina em Performance → ETMs → Satélite (o SARAH-3 pelo Open-Meteo e o GHI diário do INPE/CPTEC, só leitura, sem
  chave). Com a chave do plano comercial do Open-Meteo gravada em Base → Chaves (`NEXUS_SATELITE_OPENMETEO_CHAVE`), a saída
  é `customer-satellite-api.open-meteo.com` no lugar do primeiro. Sem elas, a consulta diz "SARAH-3 fora" ou "INPE fora:
  sem resposta" e mostra o resto (a ETM do banco). No servidor de hoje já estavam abertas (conferido em 02/12/2026).
- Saída para `login.microsoftonline.com` (HTTPS, 443) quando o Entrar com a Microsoft for ligado (seção 7g, 14/10/2026):
  a troca do código pelo login é feita pelo próprio servidor. Sem ela, ninguém entra pela Microsoft (a tela diz "Sem
  resposta da Microsoft") e só a senha de administrador abre o Nexus.
- Disco: cada geração da programação semanal guarda ~65 MB em `dados/pcm/geracoes/` (uma por semana).
- Fuso `America/Sao_Paulo` (o `deploy/nexus.service` já define).

## 1. Clone, acessos e dependências

Em `/opt/nexus` (ou onde preferir; ajuste o caminho no `deploy/nexus.service`):

```
sudo useradd --system --home /opt/nexus nexus
sudo git clone https://github.com/Grid-Co-CODE/nexus.git /opt/nexus
sudo unzip nexus-acessos-*.zip -d /opt/nexus          # os .env e a dados/ entram no lugar
cd /opt/nexus
sudo python3.14 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
```

O ponto de entrada de produção é o `servir.py`. Não use o `app.py`: ele é só para desenvolvimento (desliga o cookie
seguro).

O OS Creator embutido não usa mais o PyQt6 (31/10/2026: o `requirements.txt` não o traz e nada o importa), então o
servidor sem tela não precisa de biblioteca gráfica (`libgl1`, `libegl1`...). Um `.venv` antigo que ainda o tenha
instalado não atrapalha; `pip uninstall PyQt6` o tira. Se o `/os/` mostrar "O OS Creator não subiu", o motivo está na
própria página (quase sempre uma dependência do `requirements.txt`); o resto do Nexus segue funcionando.

## 2. Conferir antes de subir

```
.venv/bin/python -m pytest -q          # todos devem passar
```

## 3. Permissões

```
sudo chown -R nexus:nexus /opt/nexus
sudo chmod 600 /opt/nexus/.env /opt/nexus/nexus/torres/oscreator/os_creator/.env
sudo chmod -R go-rwx /opt/nexus/dados
```

## 4. Serviço

```
sudo cp /opt/nexus/deploy/nexus.service /etc/systemd/system/nexus.service
sudo systemctl daemon-reload
sudo systemctl enable --now nexus
curl -s http://127.0.0.1:5070/saude      # {"commit": "...", "ok": true}
journalctl -u nexus -f                  # log
```

O Nexus escuta só em `127.0.0.1:5070`. Quem fala com a internet é o proxy. Porta e endereço mudam com as variáveis
`NEXUS_PORTA` e `NEXUS_HOST` no `nexus.service`. O `WorkingDirectory` tem de ser a raiz do clone: o `.env` aponta
para `dados/campo/identidades.json` por caminho relativo.

## 5. Endereço com HTTPS

O Nexus está na **raiz de `https://app.gridco.com.br`** desde a fase 4 (seção 5b; conferido de fora em 14/10/2026),
dividindo os caminhos com a plataforma de Performance; o `/nexus/...` antigo leva ao mesmo caminho na raiz (308).
O cookie de sessão sai com `Secure`: o Nexus **precisa** de HTTPS na frente. O proxy tem de repassar `X-Forwarded-For`
(o Caddy repassa por padrão): é por ele que o limite de tentativas de senha conta cada pessoa, e não o servidor inteiro
como uma só.

### 5a. O prefixo `/nexus` no próprio Nexus (`NEXUS_PREFIXO`, de 09/10/2026 até a fase 4)

**Hoje sem uso no servidor** (o Nexus está na raiz, seção 5b). Fica aqui porque é a volta da fase 4.

Até 09/10/2026 o Nexus não sabia que mora em `/nexus`: menu, Início, Sair e `fetch` saíam da raiz e caíam na plataforma,
e quem consertava era uma reescrita das respostas no servidor (fora do repositório). Agora o Nexus põe o prefixo sozinho
em todo link, redirecionamento e cookie, e o cookie de sessão tem nome próprio (`nexus_sessao`; o da plataforma é
`session`), então entrar num não derruba mais o outro.

**O que a T.I. faz, nesta ordem** (sem a variável, o código novo se comporta como sempre). **Ponha a variável no MESMO
reinício em que o código novo sobe**: quem entrasse entre um e outro ganharia o cookie em `Path=/` e, depois da
variável, um segundo em `Path=/nexus`. Desde 10/10/2026 o Sair e o Entrar apagam também o de `Path=/` (revisão: antes
a pessoa saía e seguia logada pelo velho, por até 12 h), mas não há por que abrir essa janela.

1. No `.env` do Nexus (ou como `Environment=NEXUS_PREFIXO=/nexus` no `nexus.service`), acrescente:
   ```
   NEXUS_PREFIXO=/nexus
   ```
   e reinicie: `sudo systemctl restart nexus`. O log diz `servido em /nexus`.
2. Confira de fora:
   ```
   curl -sI https://app.gridco.com.br/nexus/ | grep -i '^location'
   ```
   tem de responder `location: /nexus/entrar?next=/nexus/`, **nunca** `/nexus/nexus/...`. Entre no Nexus: o cookie
   `nexus_sessao` aparece com `Path=/nexus`; o menu, o Sair e o OS Creator abrem dentro de `/nexus/...`.
3. Se dobrar (`/nexus/nexus`): tire a linha e reinicie; volta ao de antes. Avise o Levi.
4. Com o passo 2 certo, a reescrita das respostas do Nexus no servidor (a camada que põe `/nexus` no `Location`, no HTML e
   no JavaScript, e o calço do `fetch` no `<head>`) fica sem trabalho: pode ser tirada. Sem ela o Nexus segue igual;
   com ela também (o Nexus não dobra o que ela reescreve).

Todo mundo entra de novo **uma vez** depois do passo 1 (o cookie mudou de nome e de caminho). Debaixo do prefixo, o
Sair e o Entrar apagam também o `nexus_sessao` de `Path=/` que tenha sobrado (`auth._sem_a_sessao_velha_da_raiz`).

O Caddy pode cortar o `/nexus` antes de repassar (`handle_path`, como hoje) ou não (`handle`): o Nexus aceita os dois.
O que ele **não** usa é cabeçalho de prefixo (`X-Forwarded-Prefix`): o prefixo vem só da variável. Exemplo do bloco:

```
app.gridco.com.br {
    redir /nexus /nexus/ 308
    handle_path /nexus/* {
        reverse_proxy 127.0.0.1:5070
    }
    # ... o resto continua indo para a plataforma de Performance
}
```

**Na raiz** (a fase 4 do spec da porta única: o Nexus em `app.gridco.com.br`, dividindo os caminhos com a plataforma), é
só tirar a `NEXUS_PREFIXO` e mudar o Caddy (seção 5b). Num subdomínio próprio (`nexus.gridco.com.br`,
`reverse_proxy 127.0.0.1:5070`), também sem ela.

### 5b. Fase 4: o Nexus na raiz de `app.gridco.com.br` (no ar)

Levi, 09/10/2026: "qnd tudo ficar pronto passar apenas para https://app.gridco.com.br". O Nexus passa a responder na
raiz e a plataforma de Performance fica onde está: o Caddy divide **por caminho** (os caminhos dos dois foram medidos em
09/10 e só colidem em `/`, `/os` e `/static`). Nenhuma linha de código muda; provado no PC em 10/10/2026 com um proxy que
faz esta mesma divisão (as telas da porta única, 13 na época e 12 desde 11/10/2026, as duas sessões juntas, o Sair, os passes).

- Para o **Nexus**: `/` (só a raiz exata), `/t/*`, `/entrar`, `/sair`, `/saude`, `/tema`, `/os` e `/os/*`, e
  `/static/*` **menos** os três estáticos da plataforma (`/static/fonts/*`, `/static/logos/*`, `/static/notif.js`; estático
  novo na plataforma pede uma linha aqui).
- Para a **plataforma**, como hoje: todo o resto, inclusive `/api/*`, `/versao`, `/healthz` e `/painel/nexus/*`. O
  `/os/` dela (o proxy do OS Creator Web) deixa de ser alcançado: o `/os/` passa a ser o OS Creator do Nexus.
- O `/nexus/...` antigo (favoritos, e-mails, o App de Campo) vai para o mesmo caminho na raiz (308, que mantém o POST).

Trecho do Caddyfile (troca o bloco do `/nexus` e o que manda o resto à plataforma; os outros blocos que existem hoje, como
o do `/db_performace` e os caminhos que o Caddy responde sozinho, ficam como estão; `<plataforma>` é o mesmo destino que
a plataforma usa hoje):

```
app.gridco.com.br {
    # o endereço antigo do Nexus leva ao mesmo lugar na raiz
    redir /nexus / 308
    @nexus_antigo path_regexp antigo ^/nexus(/.*)$
    redir @nexus_antigo {re.antigo.1}{?query} 308

    @nexus {
        path / /entrar /sair /saude /tema /os /t/* /os/* /static/*
        not path /static/fonts/* /static/logos/* /static/notif.js
    }
    handle @nexus {
        reverse_proxy 127.0.0.1:5070
    }

    handle {
        reverse_proxy <plataforma>
    }
}
```

O Caddyfile em uso mora no servidor e é da T.I. (este trecho é o modelo; o PC de desenvolvimento não tem Caddy). Antes
de mexer nele: `caddy validate` antes do `caddy reload`, e guarde o Caddyfile em uso, que é a volta.

**Ordem:** (1) no `.env` do Nexus, **sem** `NEXUS_PREFIXO` (tire a linha, se houver) e reinicie; (2) troque o Caddy (a
reescrita das respostas do Nexus, que existia para o `/nexus`, sai junto); (3) na plataforma, a fase 3 é
`NEXUS_PORTA_PRINCIPAL=https://app.gridco.com.br/` (endereço completo: `/` sozinho levaria o `/` ao próprio `/`, em laço,
para quem chegasse direto à porta da plataforma). Todo mundo entra de novo uma vez no Nexus (o cookie passa a `Path=/`).

**O que não pode cair: o `/db_performace`** (o App de Campo, o coletor e a carga do Nexus gravam nele). O bloco dele
fica como está e tem de continuar sendo avaliado antes do `handle` sem filtro: se hoje ele usa `handle_path` ou outra
forma, mantenha a estrutura que já funciona e confira pelo `curl` abaixo (Levi, 10/10/2026: "o que está pode cair",
menos o banco). Conferido em 10/10/2026: as 122 rotas do Nexus caem todas no `@nexus`, e a plataforma perde só o `/`
e o `/os/`. A `NEXUS_PORTA_PRINCIPAL` entra **depois** do Caddy: antes dele, o `/` da plataforma levaria a ela mesma.

**Conferir:**
```
curl -s  https://app.gridco.com.br/db_performace/health                   # {"status":"ok",...}  (PRIMEIRO)
curl -sI https://app.gridco.com.br/ | grep -i '^location'                # /entrar?next=/  (o Nexus)
curl -s  https://app.gridco.com.br/saude                                  # {"ok": true, "commit": ...}
curl -sI https://app.gridco.com.br/nexus/t/cos/mesa | grep -i '^location' # /t/cos/mesa (308)
curl -s -o /dev/null -w '%{http_code}\n' https://app.gridco.com.br/static/notif.js   # 200 (da plataforma)
curl -s -o /dev/null -w '%{http_code}\n' https://app.gridco.com.br/static/nexus.css  # 200 (do Nexus)
curl -s https://app.gridco.com.br/versao                                  # a plataforma, como antes
```
E no navegador: entrar no Nexus, abrir as telas da Performance (moldura), o OS Creator e o Sair.

**No ar: conferido de fora em 14/10/2026** (só leitura, GET): `/` leva a `/entrar?next=/`, `/nexus/` e
`/nexus/t/cos/mesa` respondem 308 para a raiz, `/saude` dá o commit do `origin/main`, `/static/notif.js` e
`/static/nexus.css` dão 200, e `/versao` e `/db_performace/health` seguem na plataforma e no banco. O HTML do Nexus
já não traz `/nexus/` (a reescrita da T.I. saiu). A data exata da virada não está no repositório.

**Voltar:** o Caddyfile de antes, `NEXUS_PREFIXO=/nexus` no `.env` do Nexus e reiniciar (seção 5a); na plataforma, a
`NEXUS_PORTA_PRINCIPAL` volta a `/nexus/` (ou sai).

## 6. Conferir depois de subir

1. `https://app.gridco.com.br/saude` responde `{"ok": true, "commit": "..."}` com o commit do GitHub.
2. Entrar com o login do Fracttal (e-mail e senha de quem vai usar; desde 06/10/2026). A senha de admin (a
   `NEXUS_SENHA_ADMIN` do `.env`; o Levi tem) segue em "Entrar com a senha de administrador" e é ela que abre o
   Cadastro, além dos e-mails em `NEXUS_ADMINS` (opcional, separados por vírgula) e dos que um administrador der na
   tela **Base → Acessos** (11/10/2026; os da `NEXUS_ADMINS` aparecem lá como "do servidor" e não saem pela tela).
3. **Base → Registro mestre** abre a lista de usinas: a chave da cifra está certa.
4. **PCM → Gerar a semana**: a lista de conferência diz "pronto" (motor, credencial do Fracttal, cadastro e insumos).
   A "Pasta do PCM" e as durações aprendidas aparecem como opcionais ausentes: é o esperado no servidor.
5. **OS Creator → Início** abre a entrada do OS Creator: cada pessoa entra com o próprio usuário do Fracttal, e
   depois disso **Ativos Fracttal** lista os ativos.
6. **Usinas 360° → Triagem de qualidade** mostra as OS do período com a nota do painel do App (a fonte é o livro que o
   App grava no banco; precisa da `NEXUS_PESSOA_HMAC` no `.env`, ver o passo 7). A tela Ordens de serviço saiu em
   08/10/2026.
7. **Performance → Clima e risco** abre com as três fontes em verde (INMET, focos e risco de fogo do INPE). A primeira
   visita leva uns 10 s (lê o risco de fogo de todas as usinas); depois a tela é imediata. Fonte "fora agora": confira a
   saída para os dois endereços da seção 0 (ver a seção 7c).
8. **OS Creator → Solicitação → Engenharia** mostra o campo de anexos (desde 08/10/2026; um ativo vira uma OS, mais de
   um, uma OS só, sem escolha desde 06/11/2026), e o menu de Responsável traz os nomes da linha `OS_WEB_ENGENHARIA_RESPONSAVEIS`
   do `.env` do OS Creator (06/10/2026; o Levi manda a linha, os nomes não vão ao GitHub). Menu vazio = falta a linha.
   O envio com anexos aceita até 21 MB: o Nexus aceita 25 MB por pedido e o Caddy não limita; outro proxy na frente
   precisa de pelo menos 25 MB de corpo. **Solicitação → Performance** (06/11/2026) é a mesma tela com a etiqueta
   PERFORMANCE; o menu de Responsável traz quem está no setor Performance em Base → Acessos → Pessoas e setores (nada no
   `.env`).
9. **Depois de subir o canto central do OS Creator (31/10/2026)** (os leitores dos ativos, da lista de OS e dos catálogos
   pequenos; seções 7a e seguintes e `nexus/torres/oscreator/README.md`):
   1. **Nada novo no `.env`.** Os leitores usam a `FRACTTAL_CLIENT_ID`/`FRACTTAL_CLIENT_SECRET` do Campo (a credencial REST da
      empresa) e a `NEXUS_PESSOA_HMAC` que já está lá. Conferir no Raio-X (Base → Raio-X, só administrador), seção "Uso do OS
      Creator", bloco do canto central: **"Leitor do servidor: ligado"** nas três peças, **Ativos centrais**, **Lista central de
      OS** e **Catálogos pequenos** (nos ativos, "ligado, mas não está pronto" até a 1ª noite valer, e "pronto" depois). "Não
      ligado: sem a credencial REST" = falta a credencial no `.env`; **"NÃO LIGOU, o clone quebrou ao subir"** = o import do clone falhou (o Nexus sobe sem o leitor, a pilha está no log do serviço, e as telas leem
      ao vivo; o portão do deploy, `deploy/conferir_boot.py`, deveria ter barrado o commit antes).
   2. **Subir de manhã, num dia útil, e na 1ª noite não dar push entre 02:10 e 03:50.** Cada push reinicia o serviço em ~2 min
      (`atualizar.sh`), e a 1ª noite é a conferência de verdade: às 02:15 os ativos (a paridade REST x RPC, a foto do banco) e às
      03:21 a lista de OS (90 dias; no domingo e na 1ª carga, a janela de 365 dias, de 19 a 29 min). O reinício no meio dela a
      perde: a leitura é refeita só na noite seguinte. O resultado de cada uma fica gravado e aparece no Raio-X depois do reinício.
   3. **Na 1ª manhã, olhar o Raio-X ANTES de qualquer push.** O resultado de cada noite fica no disco e volta depois do
      reinício, mas o que é só da memória (as conferências das telas, os pedidos por hora, a leitura em curso) zera a cada push.
      Em cada bloco:
      - **Ativos centrais:** "Última noite (leitura inteira)" com a hora (~02:15) e "o catálogo aceitou a leitura" (se disser
        "NÃO TROCOU O CATÁLOGO", o motivo está na frase); "Paridade do REST" = "valeu" (a 1ª noite é a sondagem REST x RPC, com 99%
        dos códigos nos dois sentidos; "NÃO valeu" traz o motivo); a foto do banco: "gravou", as linhas, quantas mudaram e quantas
        descrições o detector cortou; "Troca recusada" só aparece se o catálogo recusou uma leitura;
      - **Lista central de OS:** "Janela lida inteira" começando a ~365 dias atrás; "A noite" com a hora (~03:21) e a entrega
        ("N OS, N linhas") ou "FALHOU em ..., depois de N pedidos: o motivo"; "Trava de encolhimento" só se a lista recusou uma
        leitura; "Campos que o REST trouxe" com todos acima de 0% (um campo em 0% manda a tela que o usa ao vivo); "Conferências
        das telas" (quantas divergiram: a visão restrita diverge, e é esperado);
      - **Catálogos pequenos:** cada catálogo com a fonte e a hora; "Pessoas pelo REST" ligado e a última leitura boa.
   4. **Os setores já estão liberados** (03/11/2026): `ponte.SETORES_COM_LISTA_CENTRAL` vale o `TODOS_OS_SETORES` ("*"), porque
      todos os setores veem todas as OS no Fracttal (Levi). Qualquer pessoa com setor no Nexus lê a lista central; a sem setor,
      não. Se um dia um setor passar a ter visão restrita no Fracttal, troque o "*" pelos nomes dos outros setores (por commit):
      a lista é lida pela credencial da empresa e vê tudo, e a pessoa de visão restrita só é protegida pela 2ª barreira (a
      contagem).
   5. **Base → Governança de dados:** o livro `nexus_oscreator_uso_AAAA_MM` (o uso do OS Creator e os pedidos ao Fracttal, que
      o Nexus grava no banco uma vez por dia, às 04:45) tem de aparecer com dono no catálogo, e o radar de tabelas novas não pode
      listá-lo como "sem dono". Ele só existe depois da primeira gravação (a manhã seguinte ao deploy).

## 7. Usinas 360° (ex-Campo · App): o Nexus lê o que o App grava

As telas Aprovação de OS e Triagem leem o registro de cada fechamento **que o próprio App de Campo
grava no banco** (API db_performace, livros `fechamentos_app_campo` e `rondas_app_campo`, de hora em hora). O técnico
vem como código (HMAC do e-mail): o `.env` do pacote já traz a `NEXUS_PESSOA_HMAC`, a MESMA chave da configuração do
App. Sem ela, as telas seguiriam com o livro antigo do coletor (dados parados).

**Ordem com o App (08/10/2026):** o livro de rondas do App ainda traz o nome do técnico; o pacote do App que passa a
gravar só o código (`Técnico (HMAC)`) só pode ser publicado **depois** que o servidor do Nexus estiver no commit
`371eb44` ou mais novo, que lê as duas colunas. Na ordem inversa, as telas de Rondas do servidor ficam sem o nome do
técnico até a atualização.

**O coletor do Fracttal saiu do código em 08/11/2026** (estava aposentado desde 05/10): `NEXUS_CAMPO_COLETOR` não faz
mais nada. Ele lia o Fracttal com a cota da empresa inteira para recalcular uma nota que o App já grava.

A tela **Aprovação de OS** lê a fila do Fracttal ao vivo quando alguém a abre: ~55 pedidos de uma vez, no máximo a
cada 10 minutos por servidor (os filtros reusam a mesma leitura). Em hora de pico da cota ela mostra o aviso de fila
incompleta; a tela continua de pé.

## 7d. PCM: publicar a semana no App (09/10/2026)

Desde a W43 o Nexus gera E publica a programação semanal (Levi: "semana que vem já quero full nexus"). **PCM → Gerar a
semana → a rodada → Publicar no App** manda a `Programação Semana NN.xlsx` e as observações para o repositório do PCM
(`github.com/fillipefigueiro-source/gridco-pcm-data`), como o PC do PCM fazia; o robô do PCM leva ao App em 5 a 10 min.
Só administrador, com uma tela de conferência antes. Precisa de:

- `NEXUS_PCM_GITHUB_TOKEN` no `.env` (o Levi manda no pacote): token do GitHub só deste repositório, com escrita de
  conteúdo. Sem ele o botão mostra "sem token" e nada é enviado.
- Saída para `api.github.com` (seção 0).
- **Nunca teste clicando em Publicar:** publicar troca a semana de todo o campo. A tela de confirmação já mostra o que o
  repositório tem (só leitura); pare nela.
- O `dados/pcm/insumos.json` do pacote é o do PC na data do pacote. Depois que o servidor publicar, a reserva do
  histórico do servidor passa a ter as semanas que ele publicou; o histórico também lê o plano publicado direto do
  repositório do PCM, então PC e servidor geram com o mesmo histórico.

## 7a. Camada de dados: a carga de hora em hora

O Nexus grava, aos :40 de cada hora, na API do banco: `nexus_dimensoes` (calendário, feriados, histórico de pessoas e
usinas), `nexus_fatos` (fechamento, ronda e PT com os IDs do cadastro, e a qualidade da ligação), `nexus_equipamentos`
(a dimensão de equipamento, só quando muda) e `nexus_programacao` (a programação do PCM, juntando semana a semana: a
semana que o arquivo do PCM ainda traz é trocada, as antigas ficam). Liga sozinho onde há o `GRIDCO_SQL_TOKEN` no `.env`
(o pacote tem). Precisa também da `NEXUS_CHAVE_CADASTRO` (sem ela o técnico e o responsável da programação saem vazios)
e da `NEXUS_PESSOA_HMAC` (sem ela a pessoa dos fatos do App não liga).

**Os ativos do Fracttal, de madrugada (31/10/2026; nada a fazer no servidor).** O `servir.py` liga o leitor dos ativos do
OS Creator (`nexus/torres/oscreator/os_creator/ativos_leitor.py`): às 02:15 ele lê o Fracttal inteiro pelo REST, com a
mesma credencial da torre Usinas 360° e do motor do PCM (`FRACTTAL_CLIENT_ID` e `FRACTTAL_CLIENT_SECRET`, no ambiente ou no
`.env`; sem ela o leitor não liga e tudo segue como antes), confere a leitura contra o catálogo do OS Creator e, se ela
vale, troca o catálogo e renova a `nexus_ativos_fracttal · foto_ativos` no banco (só quando o sha das linhas muda); das
06h às 22h, às :08 e :38, só os ativos novos. É a única máquina que grava a foto (a ferramenta
`ferramentas/carregar_ativos_fracttal.py` ficou só com a medição). A 1ª noite depois do deploy é a conferência REST x RPC:
o resultado fica em `ativos_central.estado()["paridade_rest"]` e na `ativos_estado.json` da pasta de dados do OS Creator, e o
Raio-X mostra (seção "Uso do OS Creator", bloco "Ativos centrais").

**O histórico de OS central (31/10/2026; nada a fazer no servidor).** O `servir.py` liga também o leitor da lista central de OS
do OS Creator (`nexus/torres/oscreator/os_creator/os_leitor.py`), com a mesma credencial REST (sem ela não liga): as OS novas
de 3 em 3 min (06h às 20h de segunda a sexta; de 15 em 15 fora disso), os últimos 7 dias às :00, :21, :30, :41 e :51 (06h às
20h, ~15 pedidos), as finalizadas às :46, a janela de madrugada às 03:21 (90 dias, ~190 a 210 pedidos; no domingo e na 1ª
carga, a janela inteira de 365 dias, ~750 a 830 pedidos a 1 por segundo: de 19 a 29 min, ~830 páginas a ~1,35 s pelo ensaio de
18/10/2026 do `tarefas_os`, e por isso o uso do OS Creator vai ao banco às 04:45 e não às 03:45), e as abertas que o laço do `tarefas_os`
já lê de hora em hora, entregues sem pedido a mais (sem entrega em 70 min, ele as lê no :55, ~98). Os números são da escala do
AC, ~99 OS criadas por dia (36 mil por ano), medidos pelas funções de verdade num Fracttal de mentira: ~92 a 110 pedidos por
hora de dia útil, ~1.500 a 1.850 num dia útil. O pico de memória da noite de 365 dias é de ~150 MB, o da de 90 dias ~40 MB (cada página
cortada no que a lista lê). A lista mora na memória e numa cópia na pasta de dados do OS Creator (`os_central.json.gz`,
~2,6 MB para 36 mil OS; não vai ao banco nem ao git): o reinício volta por ela sem pedir nada ao Fracttal. A 1ª noite depois
do deploy é a 1ª carga e a conferência dos campos do REST: o Raio-X mostra (seção "Uso do OS Creator", peça "Lista central de
OS"), e também a leitura que a lista recusou ("Trava de encolhimento": o REST que devolveu só uma parte; a recusa que se repete
igual na leitura seguinte passa, "aceita na 2ª leitura": o apagamento de verdade) e a faixa que o REST não devolveu pela
criação. As telas leem dela desde a tarefa 3.3 (31/10/2026), mas só para quem o Nexus liberou: o administrador, sempre, e os
setores de `ponte.SETORES_COM_LISTA_CENTRAL` (desde 03/11/2026, todos: ver o passo 9 da seção 6); os outros seguem pelo caminho de antes, com a
sessão deles no Fracttal. A lista central só vale para o período que a janela dela cobre: no dia do deploy, com só os 7 dias lidos,
as telas de 30 dias seguem como antes até a primeira noite.

**Os catálogos pequenos do OS Creator (31/10/2026; nada a fazer no servidor).** O `servir.py` liga também o laço das pessoas
dos catálogos (`nexus/torres/oscreator/os_creator/catalogos_leitor.py`, o par do `catalogos.py`), com a mesma credencial REST (sem ela não liga, e as pessoas
seguem pela sessão de quem usa): o `personnel` do Fracttal às 05h, 11h, 17h e 23h no :04, 2 pedidos a 1 por segundo, só aceito
se trouxer os campos que as telas usam. Os catálogos (pessoas, etiquetas, tipos, falhas, status, motivos e os planos da
Performance) moram na memória e numa cópia na pasta de dados do OS Creator (`oscreator/catalogos/`, um arquivo por catálogo,
sem e-mail; não vai ao banco nem ao git): o reinício volta por ela sem pedir nada ao Fracttal. O Raio-X mostra (seção "Uso do
OS Creator", peça "Catálogos pequenos"), inclusive o campo que o REST não trouxe. O Garantias (Chamados, o Acompanhamento de
chamados do OS Creator) guarda do mesmo jeito o quadro dividido e os tickets das OS concluídas em `oscreator/garantias/`
(03/11/2026; não vai ao banco nem ao git): depois do reinício a tela abre com a última cópia e relê por trás.

**Na 1ª carga depois da atualização de 08/10/2026** entram no banco, pela primeira vez, o `fato_ronda`, o `fato_pt`, o
livro `nexus_equipamentos` e a mescla da programação; o histórico de pessoas e usinas passa a começar "desde sempre"
(`inicio_presumido = 1` na 1ª versão de cada uma). Conferir em Base → Governança de dados, uma hora depois do restart:
a hora da carga com a máquina "servidor", as barras de ligação de cada fato e a programação com 21 semanas ou mais. Com o PC do Levi e o servidor no ar ao mesmo
tempo, só um grava por hora (o outro vê a hora da última carga no próprio livro e pula). Desligar numa máquina:
`NEXUS_CARGA_DADOS=0`. Conferir: Base → **Governança de dados** mostra a hora da última carga e a máquina.

**Pré-carga das telas (09/10/2026): nada a fazer no servidor.** O Nexus deixa as telas da torre Usinas 360° prontas na memória
logo depois de subir e as renova antes de vencer, lendo só o banco. No servidor **não** ponha `NEXUS_CAMPO_AQUECER` no
`.env`: sem ela, o servidor também lê do Fracttal, ao subir, a fila da Aprovação, as rondas aprovadas, as OS de falha da
Engenharia e o Quadro da equipe. `NEXUS_CAMPO_AQUECER=0` é só para o PC do Levi, para os dois não gastarem a cota do
Fracttal em dobro.

**As fotos da Aprovação de OS (05/11/2026): nada a fazer no servidor.** O quadro por fatos lê por trás os anexos de cada
OS em verificação (1 pedido ao Fracttal por OS, no máximo 150 por volta, 2 s entre elas) e baixa as fotos do S3 (fora
da cota). Sem `NEXUS_PREFILTRO`, a leitura segue o `NEXUS_CAMPO_AQUECER`: o servidor lê, o PC (com 0) não. A primeira
passada, depois do deploy, é a fila inteira (~2.000 OS, ~5 GB baixados do S3 em ~2 h): melhor subir depois das 18h.
Desligar numa máquina: `NEXUS_PREFILTRO=0`. Conferir: Usinas 360° → Aprovação de OS, "fotos conferidas de N OS".

## 7b. Servidor da PLATAFORMA (app.gridco.com.br): uma linha para ligar o Tempo real

*Desde 09/10/2026 esta é só a RESERVA do Tempo real: com a porta única ligada (seção 7e) o Tempo real abre a tela da plataforma numa moldura. A `NEXUS_PLATAFORMA_URL` fica como está no servidor (`https://app.gridco.com.br`): é ela que faz esta ponte voltar se a chave sair, e a moldura usa o mesmo endereço.*

A aba Performance → Tempo real do Nexus mostra a plataforma de Performance por uma chave só de leitura. O Nexus já leva a
chave; a plataforma precisa da mesma. No pacote vem à parte o arquivo `plataforma-tokens-nexus.txt`, com UMA linha
`NEXUS_LEITURA_TOKEN=...`: acrescente no `tokens.txt` da raiz da plataforma, no servidor dela, e reinicie a plataforma.
Conferir: no Nexus, **Performance → Tempo real** abre a Entrada da plataforma (antes disso, a aba diz "A plataforma
recusou a chave"; o resto do Nexus não depende dela). Pelo Nexus, a API PV fica de fora por enquanto: só o que a
plataforma já tem guardado.

**Os dois valores são iguais e foram trocados em 13/10/2026** (o anterior apareceu numa saída de ferramenta): a
`NEXUS_PLATAFORMA_TOKEN` do `.env` do Nexus e a `NEXUS_LEITURA_TOKEN` do `tokens.txt` da plataforma. Trocar um sem o
outro faz a plataforma responder 401 à reserva. Conferir sem mostrar o valor (no servidor):

```
T=$(sudo grep '^NEXUS_PLATAFORMA_TOKEN=' /opt/nexus/.env | cut -d= -f2-)
curl -s -o /dev/null -D - -H "X-Nexus-Leitura: $T" https://app.gridco.com.br/api/state | grep -i -E '^HTTP|x-nexus-leitura-ok'
unset T
```

200 com `X-Nexus-Leitura-Ok: 1`: os dois batem. 401: são diferentes. 302 para o login, sem o
`X-Nexus-Leitura-Ok`: a plataforma não leu a `NEXUS_LEITURA_TOKEN` (falta reiniciar o web dela).

## 7e. Porta única: as telas da Performance dentro do Nexus (09/10/2026)

Levi: "a partir de segunda quero o Nexus como link principal; o Nexus será o centro de tudo". O menu Performance do Nexus
(e o Acompanhamento COS e as Chaves das fontes) abre as telas da plataforma de Performance numa moldura, com o login do
Nexus: a página do Nexus manda um passe assinado (POST, vale 60 s, uma vez) a `/painel/nexus/entrar` da plataforma, que
abre a sessão dela e mostra a tela. Os dois sistemas continuam onde estão (Nexus em `/nexus`, plataforma na raiz).

**Tudo fica desligado até a T.I. pôr a chave nos DOIS.** Sem ela, no Nexus cada item diz "Performance ainda não ligada
neste servidor" (o que falta só aparece para admin) e fica como "em construção" no menu, sem o verde; o Tempo real
segue pela leitura de 04/10 (seção 7b), como hoje. Na plataforma, `/painel/nexus/*` responde 404. O que muda para quem
usa o Nexus antes da chave: o menu ganha 5 itens novos em construção (Disponibilidade, Relatório semanal, Rondas de
Trackers, COS · Acompanhamento COS e Base · Chaves das fontes) e o Início conta 5 telas previstas a mais. Na plataforma, nada muda para ninguém.

**O que a T.I. faz, nesta ordem** (o código dos dois já no ar):

1. Gerar UMA chave aleatória de 32 caracteres ou mais (no próprio servidor; não mande por e-mail aberto nem grupo):
   ```
   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
2. No `.env` do **Nexus**: `NEXUS_SSO_CHAVE=<a chave>`. **Não mexa na `NEXUS_PLATAFORMA_URL`**: ela fica
   `https://app.gridco.com.br`, a mesma origem do Nexus, que é onde a moldura abre (vazia também serviria à moldura,
   mas aí a ponte de 04/10, seção 7b, perde o endereço e a volta do passo 5 deixa o Nexus sem Tempo real). Nunca um
   endereço interno (`http://127.0.0.1:...`): com ele o Nexus desliga a porta e diz por quê. Com a chave, o Tempo real
   já é a moldura e a ponte sai do menu. Reinicie: `sudo systemctl restart nexus`.
3. No `.env` (ou `tokens.txt`) da **plataforma**: a MESMA `NEXUS_SSO_CHAVE=<a chave>` e `PLATAFORMA_ANALISTAS=*` (decisão
   do Levi, 09/10: todo login do Nexus entra como analista; restringir depois é trocar o `*` por e-mails). Reinicie a
   plataforma.
4. Conferir:
   - `curl -s -D - -o /dev/null -X POST https://app.gridco.com.br/painel/nexus/entrar` responde da plataforma
     (`Server: waitress`, com `Via` do Caddy), e não 502 vazio do Caddy: sem passe, 403 com a chave e 404 sem ela;
   - entrar no Nexus, abrir **Performance → Tempo real**: a Entrada da plataforma aparece dentro do Nexus, sem o menu
     dela, e o endereço segue o que se abre lá dentro (`?p=...`); **Performance → Diagnóstico** lista as usinas;
   - o Nexus e a plataforma abertos juntos no mesmo navegador sem um derrubar o login do outro (`nexus_sessao` em
     `/nexus`, `session` da plataforma em `/`);
   - **Sair** do Nexus volta ao Entrar e encerra também a sessão aberta na plataforma.
5. Se algo der errado: tirar a `NEXUS_SSO_CHAVE` dos dois e reiniciar volta tudo ao de antes (o Tempo real volta pela
   ponte de 04/10, porque a `NEXUS_PLATAFORMA_URL` ficou como estava; revisão de 10/10/2026).

Trocar a chave derruba as sessões abertas pelo passe (todos abrem de novo pelo menu), não a senha da plataforma.

## 7c. Performance → Clima e risco: só leitura de fontes públicas

A tela cruza as usinas em operação do cadastro (a latitude e a longitude são campos cifrados, abertos só no processo do
Nexus com a `NEXUS_CHAVE_CADASTRO`, e nunca aparecem na tela) com os avisos do INMET, os focos de queimada e o risco de
fogo do INPE. **Não grava nada**: nem em `dados/`, nem no banco; cada fonte fica só na memória do processo (avisos 30 min,
focos 10 min, risco de fogo 6 h, ou 15 min enquanto o arquivo do INPE não é o de hoje: ele sai por volta das 06:30; depois
de uma falha, 60 s sem insistir). Reiniciar o Nexus esvazia o cache e a primeira visita relê tudo (~10 s). O **Mapa de risco**
(`/t/performance/clima/mapa`, e o modo TV `?tv=1` para o video wall) lê as mesmas fontes; a camada "Risco de fogo" lê a área do Brasil
no mesmo arquivo do INPE, numa thread ao fundo, só quando alguém a liga (ou o modo TV gira por ela): ~8 MB e ~10 s (7 s de CPU) por
dia de previsão escolhido, uma vez por arquivo (o INPE publica uma vez por dia); depois, a cada 6 h, só o cabeçalho (64 KB) para
ver se o arquivo mudou. Fica na memória (até ~10 MB com os quatro dias); nada vai para o disco nem para o banco. A PÁGINA de cada
usina (`/t/performance/clima/usina/<id>`) acrescenta a irradiação diária da **NASA POWER** (`power.larc.nasa.gov`): um pedido
por usina, só quando alguém abre a página dela, guardado por 12 h na memória (a tela principal nunca chama a NASA); a latitude
e a longitude vão no pedido com 2 casas. Cada falha de fonte vai ao log (`journalctl -u nexus`) como uma linha de aviso,
`clima: INMET (avisos) fora: sem conexão com o servidor`, sem dado de usina. Precisa da saída para `apiprevmet3.inmet.gov.br`,
`dataserver-coids.inpe.br`, `power.larc.nasa.gov` e `firms.modaps.eosdis.nasa.gov` (seção 0) e do cadastro no servidor
(`dados/cadastro_ensaio.json`). O fogo das últimas 24 h da NASA (FIRMS, 10/10/2026) são 4 arquivos públicos de ~3 MB (~9 MB
juntos), lidos a cada 30 min só quando mudaram (um HEAD por arquivo antes); ficam na memória (~20 MB na seca), nada vai ao disco
nem ao banco. Os endereços têm padrão e só se trocam para apontar a um espelho: `NEXUS_CLIMA_INMET_URL`, `NEXUS_CLIMA_FOCOS_URL`,
`NEXUS_CLIMA_RISCO_URL` (este leva `{d}`, o dia de 0 a 3), `NEXUS_CLIMA_POWER_URL` (leva `{lat}`, `{lon}`, `{inicio}` e `{fim}`,
as datas em AAAAMMDD) e `NEXUS_CLIMA_FIRMS_URL` (a base dos arquivos do FIRMS), no `.env`.

## 7f. Telas por setor e pré-carga (12/10/2026)

O que cada pessoa vê no Nexus é o **setor** dela (Base → Integração Fracttal), e o que cada setor vê é marcado pelo
Levi em Base → Acessos (livros `nexus_setores` e `nexus_setor_telas` no banco, os mesmos para o PC e o servidor). Regras
e porquês em `nexus/casca/CLAUDE.md`, seções "Telas por setor" e "Pré-carga".

- **Quem não tem setor** vê só "Sem setor, fale com o responsável." em qualquer tela. É o esperado: o Levi põe a
  pessoa num setor e vale no próximo clique.
- **Administrador** (a `NEXUS_ADMINS` do `.env`, a lista da tela Base → Acessos e a senha de administrador) vê tudo,
  com ou sem setor. A lista da tela mora em `dados/acessos.json`; na 1ª subida ela vai no pacote (a do PC), e depois
  cada instalação guarda a sua.
- **Pré-carga:** quem tem setor e não é administrador, ao entrar, tem as telas liberadas abertas por trás pelo próprio
  Nexus (uma por vez), e de novo a cada 2 min enquanto usa; as que leem o Fracttal ao abrir ficam fora. Não pede nada
  da T.I.: nenhuma saída nova, nenhuma variável.
- **Variáveis (opcionais, padrão ligado: NÃO pôr no servidor)**: `NEXUS_ACESSO_POR_SETOR` (`0` = todos veem tudo, como
  antes), `NEXUS_PRE_CARGA` (`0` = sem pré-carga), `NEXUS_CHAMADOS_PUBLICAR` (`0` = esta máquina não publica os
  chamados de garantia no banco aos :50) e `NEXUS_OS_PUBLICAR` (`0` = esta máquina não publica as tarefas das OS do
  Fracttal, o `nexus_os`, entre :10 e :20; 18/10/2026). Só com `0`, e só se o Levi pedir; depois, `sudo systemctl restart
  nexus`.
- **Conferir:** Base → Acessos mostra a seção "Telas por setor" com os setores e, depois que alguém com setor entrar, a
  linha "Pré-carga: última volta em ...".

## 7g. Entrar com a Microsoft da Grid Co. (14/10/2026)

O Levi pediu que o Nexus entre com a conta Microsoft da Grid, e só quem é da Grid. O código já está no GitHub e
**desligado**: sem as quatro variáveis abaixo, a porta segue a do Fracttal. Regras e porquês em
`nexus/auth/microsoft.py` e em `nexus/casca/CLAUDE.md` (seção "Entrar com a Microsoft").

**1. Registrar o Nexus no Entra ID** (entra.microsoft.com → Identidade → Aplicativos → Registros de aplicativo → Novo
registro). Pode ser feito por quem pode registrar aplicativos no diretório da Grid: por padrão da Microsoft, qualquer
pessoa da empresa (o papel "Proprietário" de uma assinatura do Azure não é o que conta; o que conta é o Entra deixar o
"Novo registro" ativo). Quem registra vira dono do registro e cria o segredo. O consentimento de administrador (abaixo) é
de quem tem papel de administrador no Entra:
- Nome: `Nexus Grid Co.`
- Tipos de conta: **"Contas somente neste diretório organizacional (locatário único)"**. É a primeira trava: conta de
  outro diretório nem chega ao Nexus.
- URI de redirecionamento, plataforma **Web**: `https://app.gridco.com.br/entrar`, EXATO (sem barra no fim, sem
  `/nexus`). Para o Nexus do PC do Levi, acrescentar também `http://localhost:5070/entrar`.
- Depois de criar, em **Certificados e segredos → Novo segredo do cliente** (até 24 meses): copiar o **Valor** (não o
  ID do segredo) na hora, porque ele não aparece de novo. **Anotar a data de vencimento**: nesse dia o login pela
  Microsoft para (a tela diz "A chave do Nexus na Microsoft venceu...") e só a senha de administrador entra até trocar.
- **Permissões de API:** a que já vem (`User.Read`) basta; o Nexus pede só `openid profile email`. Se o diretório não
  deixa a pessoa consentir sozinha, clicar em "Conceder consentimento de administrador".
- **Recomendado:** em **Configuração de token → Adicionar declaração opcional → ID → `acct`**. Com ela, o Nexus barra
  também o convidado criado dentro do diretório da Grid (que tem e-mail @gridco.com.br); sem ela, o resto das
  conferências vale igual.
- **Opcional, mais fechado:** em Aplicativos empresariais → Nexus Grid Co. → Propriedades, "Atribuição obrigatória?" =
  **Sim**, e atribuir o grupo de quem usa o Nexus. Sem isso, toda conta da Grid entra (o Nexus ainda barra convidado e
  e-mail fora de @gridco.com.br).

**2. No `.env` do Nexus no servidor**, e depois `sudo systemctl restart nexus`. Antes, conferir a saída do servidor
para a Microsoft (seção 0): `curl -s -o /dev/null -w "%{http_code}\n"
https://login.microsoftonline.com/<o GUID>/v2.0/.well-known/openid-configuration` dá `200`; sem isso, ligar as
variáveis tranca a porta de todo mundo (só a senha de administrador entra).

```
NEXUS_MS_CLIENT_ID=<ID do aplicativo (cliente), na Visão geral do registro>
NEXUS_MS_TENANT_ID=<ID do diretório (locatário): o GUID da Visão geral, não o domínio>
NEXUS_MS_CLIENT_SECRET=<o Valor do segredo>
NEXUS_MS_VOLTA=https://app.gridco.com.br/entrar
```

Opcional: `NEXUS_MS_DOMINIOS` (padrão `gridco.com.br`; outro domínio da Grid entra separado por vírgula).

**3. Conferir:** `curl -s https://app.gridco.com.br/entrar | grep -c "Entrar com a Microsoft"` dá `1`, e
`curl -sI "https://app.gridco.com.br/entrar?ms=1" | grep -i ^location` aponta para
`login.microsoftonline.com/<o GUID>/oauth2/v2.0/authorize`. Uma conta da Grid entra e cai no Início; cada recusa vai ao
journal (`journalctl -u nexus`) como "Entrar com a Microsoft recusado: <motivo>", sem e-mail.

**O que muda para quem usa:** a porta tem só "Entrar com a Microsoft" (e a senha de administrador, de reserva), e
toda entrada pede a senha da Microsoft. O login do Fracttal sai da porta e fica no OS Creator, que o pede na primeira
vez que a pessoa o abre (criar OS, aprovar OS e PT: a OS nasce no nome de quem a criou, e o Fracttal só aceita a
sessão dele). Quem estiver dentro pelo Fracttal na hora da troca volta à tela de entrada, com o aviso. A sessão dura
12 h a partir do login. O setor e o administrador são achados pelo e-mail: quem usa no Fracttal um e-mail diferente do
da Microsoft cai em "Sem setor" até o Levi conferir em Base → Acessos.

**Desfazer:** tirar as quatro linhas `NEXUS_MS_*` do `.env` e `sudo systemctl restart nexus`; a porta volta a ser a do
Fracttal.

## 7h. Relatórios do PCM na Central (14/10/2026)

Os quatro relatórios do PCM (diário, recuperação da tarde, fechamento da semana e alerta da programação) estão em
Relatórios → Central de emissão, e o Nexus os emite sozinho nos horários do PCM (diário 06:00, tarde 13:00 de dia útil,
fechamento sexta 17:00, alerta quando a semana é publicada), guardando as folhas em `dados/pcm/relatorios/`. **Nada a
fazer da T.I.:** leem os arquivos do repositório do PCM pela saída que o Nexus já tem (`raw.githubusercontent.com`) e não
mandam e-mail. `NEXUS_PCM_RELATORIOS_AUTO=0` no `.env` desliga a emissão automática numa máquina (a tela segue). Regras:
`nexus/pcm/relatorios/CLAUDE.md`.

O e-mail semanal das pendências da Segurança (24/10/2026) sai pelo App de Campo, não pelo Nexus: o Nexus só publica o
livro `nexus_hseq_email` na segunda depois das 07:00, ligado por padrão desde 30/10/2026 (`NEXUS_HSEQ_EMAIL_AUTO=0`
no `.env` desliga). **Nada a fazer da T.I.:** a liberação do Graph do App (o remetente naoresponda@) foi feita em 29/10.
Regras: `nexus/torres/hseq/CLAUDE.md`.

A assinatura da APR feita no App (26/10/2026) é lida do PDF da APR com o `pypdf`, que entrou no `requirements.txt`: o
`deploy/atualizar.sh` o instala sozinho no próximo commit (o pip roda antes da conferência do boot).

O Relatório executivo do PCM (Interno Grid, Cliente e Abertura da Semana, no bloco "Relatório Gerencial PCM" da mesma
Central) mostra "MPA/MPS atrasadas" quando o servidor abre a planilha Gerencial do PCM (o `mpas.json`, cifrado no
repositório público de lá). Para isso, **uma linha no `.env`** (o Levi passa o valor por fora; é segredo):

```
NEXUS_PCM_MPAS_SENHA=<a senha do login de administrador do painel do PCM>
```

e reiniciar. A mesma linha liga a criticidade e a observação da Gerencial na Gestão PCM do Nexus e o espelho da Gerencial e o
atraso das MPA/MPS no Acompanhamento do PCM (PCM → Acompanhamento PCM, 14/10/2026). Sem ela tudo funciona,
e o relatório mostra "tarefas abertas há +30 dias" no lugar, como o painel do PCM sem a senha. Senha errada: a Gestão PCM
avisa "a senha da Gerencial do .env não abriu o mpas.json". Regras: `nexus/pcm/relatorio_exec/CLAUDE.md`.

## 7i. PCM: o inventário do almoxarifado (27/10/2026)

PCM → Almoxarifado → Inventário: o técnico conta no App, o PCM revisa e aprova, e o Nexus grava o saldo contado no Fracttal
(regras: `nexus/pcm/CLAUDE.md`, seções do inventário). **Duas linhas no `.env` do servidor:**

```
NEXUS_INVENTARIO_GRAVAR=1
NEXUS_ALMOX_TESTE_IDS=134082
```

e reiniciar. A 1ª liga a gravação no Fracttal **só no servidor**: enquanto um lote grava, o almoxarifado fica travado no
Fracttal, e a vez de cada almoxarifado, o controle da gravação e a espera do deploy (seção 8) moram na máquina que grava; um
Nexus no PC com o login do Fracttal de verdade abriria uma sessão que o servidor não vê. Sem ela, "Gravar", "Continuar" e
"Encerrar" respondem que a gravação só roda no servidor (a régua e o cadastro da curadoria seguem). A 2ª é o almoxarifado de
teste do Fracttal (`TESTE-INVENTARIO`), que fica fora das telas do PCM e do histórico.

## 7j. PCM: o histórico do saldo do almoxarifado (27/10/2026)

O App guarda só a última varredura do almoxarifado; o histórico (a foto do saldo de cada ciclo, por mês, e as peças lançadas)
é o Nexus que guarda, na carga de hora em hora (`nexus/dados/CLAUDE.md`, linha "Almoxarifado do PCM"). **Uma linha no `.env`
do servidor:**

```
NEXUS_ALMOX_GRAVAR=1
```

e reiniciar. Sem ela a carga só monta e não grava, e **cada dia sem ela é uma foto de saldo perdida** (o App sobrescreve). Ensaio de
27/10/2026 com o ciclo real (sem gravar): 268 linhas de saldo, 0 repetidas, 0 itens sem leitura, 99,6% com usina, 13
almoxarifados. Conferir na hora seguinte: os livros `nexus_almoxarifado` e `nexus_almoxarifado_saldo_AAAA_MM` aparecem em
Base → Governança de dados. Desligar: tirar a linha e reiniciar (o que foi gravado fica; o histórico só cresce).

## 8. Atualizar

Um comando, no servidor (desde 06/10/2026):

```
sudo /opt/nexus/deploy/atualizar.sh
```

Ele busca no GitHub (`git fetch`, como o dono do clone), confere o commit novo **fora da pasta do serviço** (dependências
e boot), só então anda com a pasta (`git merge --ff-only`), reinicia o serviço e confere no `/saude` que o commit novo
está no ar. Qualquer erro antes do restart (pip, conferência, arquivo mexido à mão no servidor) para tudo com a pasta do
serviço no commit que está no ar: o Nexus de antes segue no ar, e um reboot ou um `systemctl restart nexus` sobe o mesmo
Nexus. **O restart é obrigatório:** o Nexus não relê as telas com o processo rodando. Em 06/10, o servidor ficou com a
tela antiga do PCM depois de só um `git pull`.

**Dependências e boot, antes de todo restart e antes de mexer na pasta (auditoria A6 e revisão adversarial da porta
única, 10/10/2026).** Até a A6 o pip só rodava quando o `requirements.txt` mudava entre o commit de antes e o de depois
do pull: se ele falhasse na 1ª rodada (o `reportlab`, novo e importado no boot, sem saída para o pypi), a 2ª via o mesmo
commit e dizia "nada a fazer", e com `--forcar` pulava o pip e reiniciava, deixando o Nexus fora. A A6 pôs o pip e a
conferência antes do restart, mas o `git pull` continuava antes dos dois: com um deles falhando, o script parava sem
reiniciar e a pasta já estava no commit que não sobe. O processo velho seguia lendo do disco novo (templates, o clone do
OS Creator na 1ª visita a /os/), e qualquer restart fora do script (reboot, queda com `Restart=always`, o DESFAZER do
5b) subia o código que não monta, com a raiz de app.gridco.com.br em 502. Agora, em toda rodada que vai reiniciar:
1. `git fetch` e o commit do GitHub extraído numa pasta temporária (`git archive`); a pasta do serviço não muda;
2. `pip install -q -r <pasta temporária>/requirements.txt` roda **sempre**, no `.venv` do serviço (é idempotente: sem
   nada novo, só confere, em segundos; ele só acrescenta ou atualiza pacotes, como antes). Falhou, para ali;
3. `<pasta temporária>/deploy/conferir_boot.py` importa, com o Python do `.venv`, as dependências e o Nexus DO COMMIT
   NOVO como o `servir.py` o monta (sem ler o `.env`, sem rede, sem gravar). Falhou, para ali;
4. aprovado: `git merge --ff-only` até o commit conferido (nem um a mais), o restart, e o commit fica marcado como
   instalado (`.git/nexus-instalado`).

Se o pip ou a conferência falham e a pasta do serviço estava fora do commit que está no ar (um `git pull` à mão, ou o
script antigo, que puxava antes de conferir), ela **volta** a ele (`git reset --keep`): o que está no ar é a marca e, sem
ela (a 1ª rodada depois do script antigo, que não a gravava), o commit que o `/saude` do processo rodando diz. O `--keep`
não apaga arquivo mexido à mão (se houver conflito, recusa e avisa "Não reinicie o serviço até resolver").

"Nada a fazer" é quando o commit do GitHub é o último **instalado** e a pasta está nele: a rodada que parou no pip ou na
conferência é completada pela seguinte (o timer, 2 min depois), sem ninguém rodar `--forcar`. `--forcar` instala e
reinicia mesmo sem nada novo. A 1ª rodada com este script (ainda sem a marca) instala e reinicia uma vez. Para conferir
à mão se o servidor tem tudo, sem reiniciar nada:
`sudo -u nexus /opt/nexus/.venv/bin/python -B /opt/nexus/deploy/conferir_boot.py` (diz o que falta na pasta do serviço;
o pip precisa de saída para `pypi.org` e `files.pythonhosted.org`).

**Na primeira vez** o servidor ainda tem o script antigo, que puxa antes de conferir. Não puxe à mão: tire o script novo
do commit buscado e rode-o de fora, apontando para a pasta do serviço (`NEXUS_RAIZ`), e a primeira rodada já é conferida:

```
sudo -u nexus git -C /opt/nexus fetch && sudo -u nexus git -C /opt/nexus show origin/main:deploy/atualizar.sh > /tmp/atualizar.sh
sudo env NEXUS_RAIZ=/opt/nexus bash /tmp/atualizar.sh --forcar
```

Se alguém já rodou o antigo e o pip dele falhou (a pasta ficou no commit novo, o processo velho no ar), a rodada
seguinte do novo põe a pasta de volta no commit do `/saude`.

O git não toca nos `.env` nem na `dados/`. Dependência nova no `requirements.txt` (o `pillow` em 06/10, o `reportlab` em
09/10) o script instala sozinho.

**O teto de memória do serviço sai sozinho (30/10/2026).** Em toda rodada, antes de buscar no GitHub (também na de
"nada a fazer"), o script confere o `MemoryHigh` e o `MemoryMax` da unidade e o `memory.high`/`memory.max` do cgroup do
serviço, e o que estiver abaixo do piso de 4 GB (`NEXUS_MEMORIA_PISO_MB`) sai por três caminhos: o drop-in
`/etc/systemd/system/nexus.service.d/zz-nexus-sem-teto.conf` (`MemoryHigh=infinity`, `MemoryMax=infinity`; o systemd
aplica os drop-ins em ordem de NOME, de todas as pastas, e o `zz-` fica por último: o `override.conf` do `systemctl edit`
venceria o `50-MemoryHigh.conf` do set-property no próximo daemon-reload), com o `daemon-reload` só quando ele muda; o
`systemctl set-property`, que vale na hora; e o `max` escrito direto no cgroup, também quando quem põe o teto não é a
unidade. O caso: o Raio-X mostrou o `nexus.service` com MemoryHigh=700M e MemoryMax=1024M, posto no servidor; o Linux
apertou o Nexus 132.576 vezes numa manhã, com 2,8 GB dele no swap e 6,8 GB livres, e o "clonar OS" do OS Creator ficou
preso 13 min. A 1ª versão (42e506c) só chamava o set-property, e às 15:13 o teto seguia lá com o deploy rodando. Teto
acima do piso é decisão da T.I. e fica; o que falha vira AVISO e o deploy segue. **O que o script viu e fez vai para
`.git/nexus-teto`** (os valores, as linhas `Memory*` de cada arquivo da unidade, a ação e o erro), e o Raio-X mostra no
cartão da memória ("o deploy conferiu em ..."): quem não tem acesso ao servidor nem ao journal vê se tirou, se falhou e
onde o teto está escrito. Prova: `tests/test_deploy_teto_memoria_30_10.py` e `tests/test_raio_x_teto_deploy_30_10.py`.

**A pasta da plataforma depois da reescrita do PerformancePainel (30/10/2026).** O commit 616284b levou ao repositório
público duas cópias de cache (o Registro mestre e o de-para), e a main de lá foi reescrita (6a5b14e → 9622f4f, a mesma
árvore). A pasta da plataforma no servidor parou no commit reescrito, e o pull de lá não anda sozinho. O passo 0b do
`atualizar.sh` procura o clone do PerformancePainel (`/opt`, `/srv`, `/home`, `/root`) e, só quando ele está exatamente no
6a5b14e, o leva ao 9622f4f com `reset --keep` como o dono da pasta: nenhum arquivo muda. Depois disso não faz nada, e a
falha dele nunca para o deploy do Nexus. Sai do script quando a plataforma voltar a andar (o `/versao` com o
`commit_no_disco` novo).

**Deploy por push (09/10/2026, Levi: "não dá para subir com o commit?").** O timer `deploy/nexus-atualizar.timer` roda o
mesmo `atualizar.sh` a cada 2 minutos: push na `main` entra no ar em até ~3 min (no horário útil, no máximo um reinício
por hora desde 16/11/2026: o parágrafo seguinte), sem ninguém rodar nada; sem commit
novo (e com o último já instalado), não reinicia. Instala uma vez (o 1º comando já sobe o que estiver no GitHub):

```
sudo /opt/nexus/deploy/atualizar.sh && sudo cp /opt/nexus/deploy/nexus-atualizar.service /opt/nexus/deploy/nexus-atualizar.timer /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now nexus-atualizar.timer
```

Conferir: `systemctl list-timers nexus-atualizar.timer` (a próxima rodada) e `journalctl -u nexus-atualizar -n 30` (o
que cada rodada fez). Desligar: `sudo systemctl disable --now nexus-atualizar.timer`. Não há suíte de testes no
servidor: ela roda antes de cada push, na máquina de quem empurra. Commit que não monta (import quebrado, dependência que
não instalou) para na conferência do boot, sem restart e sem mexer na pasta do serviço. Commit que monta e mesmo assim não sobe (o `/saude` não responde
com ele; o `.env`, por exemplo) deixa o Nexus fora até o próximo commit consertar, como na plataforma: ele já ficou
marcado como instalado, para o timer não reiniciar a cada 2 min (cada boot relê a Aprovação no Fracttal).

**No horário útil, no máximo um reinício por hora (16/11/2026, Levi: "1 reinício por hora").** Das 15:37 às 15:41 de
16/11 três pushes reiniciaram o Nexus três vezes em 5 min. Cada reinício zera as cópias prontas da memória, e por 15 a 20
min toda tela refaz a conta do zero ao mesmo tempo, no mesmo processo: o Raio-X das 15:40 mostrava o processador do Nexus
em 167%, 17 pedidos em andamento e o próprio Raio-X preso 41 s; medido depois do 3º reinício, o Raio-X levava de 8 a 42 s
para abrir e o servidor só assentou 19 min depois. Foram 19 reinícios naquele dia das 7h às 19h (17 por dia na média dos
6 dias úteis anteriores). A regra (passo 0c do `atualizar.sh`):
- o push isolado sobe na rodada seguinte do timer, como sempre;
- depois de um reinício FEITO PELO SCRIPT (a hora fica em `.git/nexus-reiniciado`), o seguinte só sai uma hora depois
  dele (`NEXUS_REINICIO_INTERVALO_S`, 3600; `0` desliga), de segunda a sexta, das 7h às 19h de Brasília (UTC-3 fixo: a
  conta não depende do fuso do servidor);
- **sobem na hora:** o commit com `[agora]` na mensagem (título ou corpo, de qualquer um dos que esperam, que sobem
  juntos), o `--forcar`, tudo fora do horário útil e qualquer coisa enquanto o Nexus no ar não responde o `/saude` com
  `"ok": true` (o conserto do commit que derrubou o Nexus não espera);
- a espera vem ANTES do pip e da conferência do boot: a rodada do timer não custa nada enquanto espera;
- quem espera fica em `.git/nexus-espera` (`commit=`, `ate=` em epoch), apagado na rodada que instala. O `/saude` o
  mostra (`"espera": {"curto", "sobe_as"}`) e o cartão "Versão no ar" do Início também (`nexus/casca/versao.py`,
  `espera_do_deploy`): quem empurrou e não viu o commit no ar lê ali qual é e a que horas sobe.
O reinício fora do script (queda, reboot, `systemctl restart` à mão) não conta nem é contado. A regra nunca para o
deploy: o `date` que não faz a conta, o `/saude` mudo ou o arquivo ilegível deixam o reinício sair como antes. Conferir no
servidor: `journalctl -u nexus-atualizar -n 30` diz "Reinício adiado: ... sobe às HH:MM". Simulado nos pushes reais de
16/11: 19 reinícios viram 8; o push espera 26 min em média. Prova: `tests/test_deploy_um_reinicio_por_hora.py`.

**O restart espera a gravação do inventário (26/10/2026, Levi).** A gravação do inventário (PCM →
Almoxarifado → Inventário) grava no Fracttal por sessão de ajuste, e enquanto um lote está aberto o almoxarifado fica
travado (nem entrada, nem saída, nem pedido de compra). O restart no meio do lote mataria a gravação com o almoxarifado
travado até quem aprovou voltar e continuar. Por isso, depois do pip e da conferência do boot e antes de a pasta do serviço
andar, o script pergunta ao `ferramentas/gravacao_aberta.py` **do Nexus que está no ar** se há gravação viva (o controle em
`<NEXUS_DADOS>/almox_inventario/` em "gravando" e salvo há menos de 5 min, com um lote aberto ou entre um lote e outro: o
intervalo entre lotes deixava o restart passar até 27/10/2026). Havendo, a rodada para sem reiniciar e sem mexer na pasta, e a seguinte (2 min depois) pergunta de novo;
**no máximo 10 minutos** contados da 1ª espera (a hora fica em `almox_inventario/deploy-espera.txt`), e então reinicia
assim mesmo. Só a saída 1 com a linha `ESPERAR` segura o restart: sem o ajudante (o 1º deploy que o traz), ou com
qualquer falha dele (o Python, o `sudo`, um controle ilegível), o deploy segue como sempre. A gravação parada (sem login,
ou a que um restart já matou) não segura nada: esperar não a ajuda, e o "Continuar" de quem aprovou a retoma. Conferir à
mão: `sudo -u nexus /opt/nexus/.venv/bin/python -B /opt/nexus/ferramentas/gravacao_aberta.py; echo $?`.

**Depois da 1ª subida, a `dados/` do servidor é a original**: o que se edita no Nexus (cadastro, decisões do de-para,
observações e gerações do PCM) mora lá. Se o Levi mandar um pacote novo, descompacte **só os `.env`**, a menos que ele
diga o contrário:

```
sudo unzip -o nexus-acessos-*.zip .env nexus/torres/oscreator/os_creator/.env -d /opt/nexus && sudo systemctl restart nexus
```

**Estrutura de campo (08/10/2026):** as 8 regiões de campo, as vagas de Supervisor de Campo e de Coordenador e a região
de cada equipe foram carregadas no cadastro do PC do Levi e publicadas no banco (`cadastro_nexus · regioes_campo`). O
cadastro do servidor (`dados/cadastro_ensaio.json`) **não tem** essa estrutura: **não use "Publicar no banco" (Base →
Ligações) no servidor** até o Levi mandar o cadastro novo, senão a publicação de lá apaga as regiões do banco. As telas
do Campo do servidor leem o cadastro do banco e já mostram as regiões.

## 9. Cópia de segurança

Copie todo dia a pasta `/opt/nexus/dados/` e guarde os dois `.env` num cofre. **Sem a `NEXUS_CHAVE_CADASTRO`, o
dado cifrado do cadastro (CPF, telefone, endereço, receita) não volta.**

## O que ainda não funciona no servidor

- **"Importar da pasta do PCM"**: a pasta é o OneDrive do PCM. Os insumos já moram no Nexus
  (`dados/pcm/insumos.json`) e a AUXILIAR sai do cadastro, então gerar a semana não depende mais da pasta. Só as
  durações aprendidas (opcionais, em sombra) ficam de fora. As observações vêm pelo **"Importar observações do
  repositório do PCM"** (funciona no servidor) ou se escrevem no bloco 2 da tela.
- **Login:** é pelo Fracttal (o mesmo do OS Creator: entra quem tem conta da Grid Co. no Fracttal; um login abre o
  Nexus e o OS Creator). A senha de admin ficou como reserva. O login Microsoft não está ligado.

- **Ligações entre bases (seção da Governança de dados):** o pacote já traz o de-para calculado. O Fracttal entra pela foto da última semana gerada no
  Nexus (`dados/pcm/geracoes/*/`): só use "Ler as bases de novo" depois da 1ª geração no servidor. Antes dela, o
  Fracttal liga só pelo nome das usinas (sem o código do equipamento, liga menos).
- **Cadastro em dia:** os responsáveis ainda atualizam o BD_Operações no Excel. Para o Nexus acompanhar, use
  **Base → Importar do Excel** com a planilha atual (mostra a prévia antes de gravar).
