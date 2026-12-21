# Autonomia de quem programa a Zeladoria (21/12/2026)

O HEAD da zeladoria programa a Zeladoria no Nexus e sobe direto na `main` (`CLAUDE.md` desta pasta, "Como entregar").
Em 21/12/2026 ele pediu duas colunas no `financeiro_parcelas` e ficou esperando, porque achou que só o Levi podia criar
coluna no banco. O Levi: "eu quero dar autonomia [...] Se ele ficar me pedindo toda hora, que autonomia que ele vai
ter?". Daqui em diante a regra é esta: **o que está na lista "Faz sozinho" você faz e sobe sem pedir; o que está em "A
linha que não se cruza" passa pelo Levi antes.**

## Faz sozinho

- **Telas da Zeladoria:** o `clone/radar.html`, os templates e o CSS desta pasta, os textos e o "!" de cada tela.
- **Python da Zeladoria:** `nexus/torres/zeladoria/` e `nexus/zeladoria/` (rotas, contas, funções do financeiro, as
  voltas do servidor), menos os arquivos da linha 4 abaixo.
- **O acesso dos terceiros** (Levi, 21/12/2026: "para o acesso para os terceiros, ele pode fazer sim"): o SSO da
  zeladoria, `nexus/sso/` e o site dele, inteiro. Isso inclui a conta da empresa, o link de senha, o link da OS, o passe,
  as páginas e as regras do que o terceiro vê e envia, e as Contas do App (`contas_terceiros.py`). Página nova que o
  terceiro abre sem login do Nexus entra na lista `nexus/sso/publicas.py`, nunca no portão do Nexus. O portão lê essa
  lista e só aceita dela rota `sso.*` fora da Gestão (`sso.voltar`, `sso.admin`); outro nome fica fechado, e o
  `tests/test_sso_publicas.py` reprova. Coluna nova nos livros do SSO: `COLUNAS_NOVAS` de `nexus/sso/tabelas.py`.
- **Coluna nova** numa tabela da Zeladoria: declare em `COLUNAS_NOVAS` (`nexus/zeladoria/tabelas.py`).
- **Tabela nova** nos livros `nexus_zeladoria_app` ou `nexus_zeladoria_historico`: declare em `TABELAS_NOVAS`.
- **Testes** em `tests/test_zeladoria_*.py` e `tests/test_sso_*.py`, e o `CLAUDE.md` desta pasta, o do SSO e este
  arquivo, sempre em dia.

### Os cuidados com o acesso dos terceiros

- Toda rota pública confere alguma coisa: o passe da conta, o selo do link ou a regra do anônimo, que só envia. Todas
  têm limite (`nexus/sso/limite.py`).
- O terceiro vê só o que é dele: nada de rota que entregue dado de outra empresa, da Grid ou de pessoa.
- Senha e link de senha nunca vão para log, tela de outra pessoa ou endereço (URL) guardado.

### Coluna nova, passo a passo

1. Em `COLUNAS_NOVAS`, a tabela e a lista `(nome, tipo do Postgres)`, no fim. Tipos aceitos: `text`, `numeric`,
   `integer`, `bigint`, `boolean`, `date`, `timestamp with time zone`, `jsonb`.
2. Um teste que grava e lê de volta (o molde: `test_as_colunas_novas_das_parcelas_gravam_e_voltam`, em
   `tests/test_zeladoria_torre_gravacao.py`).
3. `python -m pytest tests/test_zeladoria_*.py -q` passando, com o `.env`.
4. Suba o Python **no mesmo commit da tela ou antes**. A tela que grava a coluna antes de o servidor conhecê-la leva
   a recusa "a coluna não existe".

Não precisa de acesso ao banco: o servidor põe a coluna nos tipos ao ler, e a 1ª gravação a registra de vez.

### Tabela nova, passo a passo

1. O nome na tupla do livro, em `tabelas.py`: `_APP`, para o estado do app, ou `HISTORICO`, para o que só cresce.
2. Em `TABELAS_NOVAS`: `"nome": {"chave": "id", "colunas": [("id", "text"), ...]}`, com a chave entre as colunas.
3. Um teste como `test_tabela_nova_nasce_vazia_grava_e_volta_sem_mexer_no_banco`.
4. Testes passando e subir. A tabela nasce vazia e a 1ª gravação do livro a cria no banco. O catálogo da governança
   a conhece sozinho, porque lê o mapa de `tabelas.py`.

### A cifra

O banco tem leitura aberta para outros sistemas da empresa. Por isso todo texto, JSON e lista vai **cifrado por
padrão**; número, data e booleano ficam em claro (`coluna_cifrada`). Coluna nova de texto já sai cifrada, e não precisa
fazer nada para isso.

## A linha que não se cruza (passa pelo Levi antes)

1. **Apagar, renomear ou mudar o tipo ou a chave** de coluna ou tabela que já existe. O dado antigo some, ou a leitura
   da Zeladoria inteira quebra. Para aposentar uma coluna, pare de usar e deixe onde está.
2. **Livro que não é da Zeladoria nem do SSO dela:** o cadastro, os fatos, PCM, Campo, e o `nexus_zeladoria_fracttal`,
   que é a volta das rondas que grava. Ler pelo que já existe pode; gravar, não.
3. **Gravar no banco por fora do Nexus:** script, Postman ou chamada direta à API de dados com a chave do `.env`. O dado
   da Zeladoria muda só pelo gravador, que guarda a versão, o diário e o registro (`log`).
4. **O motor:** a regra de cifra (`_CLARO`, `coluna_cifrada`, `guardar.py`), o núcleo do gravador (versões, diário,
   trava e conflito em `gravacao.py`) e a leitura dos livros (`leitura.ler_banco`). Uma linha errada ali põe dado em
   claro ou perde gravação.
5. **Dado pessoal em claro:** CPF, telefone, e-mail, endereço e nome de pessoa nunca vão para coluna de número nem para
   a lista `_CLARO`.
6. **O acesso do Nexus** (Levi: "o que ele não pode fazer é ficar mexendo em acesso do Nexus"): `nexus/auth/`, o
   login e a sessão do Nexus, quem é administrador, o portão por setor e Base → Acessos. O acesso dos terceiros é dele
   (acima).
7. **Ação nova para fora:** gravar no Fracttal o que hoje não grava, ou mandar e-mail ou mensagem automática nova a
   terceiros. O que já existe (a OS concluída, o Levar à nota) segue valendo.
8. **Arquivo de outra área**, qualquer um: fora de `nexus/torres/zeladoria/`, `nexus/zeladoria/`, `nexus/sso/` e dos
   `tests/test_zeladoria_*` e `tests/test_sso_*`. Inclui o `CLAUDE.md` da raiz.

Na dúvida, se a mudança é da linha de cima ou da de baixo, pergunte. A pergunta é uma, e o resto segue sozinho.

## As chaves

- O `.env` (o `GUIA_GITHUB.md`, seção 1.5) é a chave de que você precisa: com ele rodam a cópia de prova e os testes,
  com a trava de nomes. Vem do Levi por canal privado, uma vez.
- Coluna e tabela nova não pedem chave nenhuma além disso: quem cria no banco é o servidor, na 1ª gravação.
- O `.env` nunca vai para o GitHub, e-mail, grupo ou print, e nenhuma chave dele aparece em log ou tela.

## Antes de subir (sempre)

- Testes da Zeladoria passando, com o `.env`.
- A tela conferida no navegador, no computador e a 375 px.
- Repositório público: nada de nome de colega, e-mail, dado de cliente ou valor de contrato em arquivo; cor só por
  token; sem emoji; pt-BR.
- No horário útil (segunda a sexta, 7h às 19h), o servidor reinicia no máximo uma vez por hora, então junte o que der
  num push só. `[agora]` na mensagem do commit só para produção quebrada.
- Deu errado no ar: `git revert <commit>` e push. Desfazer é sempre permitido.
