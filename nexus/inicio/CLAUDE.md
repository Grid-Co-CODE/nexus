# Início por setor (`nexus/inicio`)

A primeira página do Nexus mostra a cada pessoa o Início do setor dela (Levi, 12/12/2026: "o início vai ser baseado no
setor da pessoa [...] vamos começar pela performance"). Este pacote é a base comum: o registro de quem vê qual bloco, a
cópia que nunca faz a página esperar e o kit de desenho. A rota é a da casca (`casca.inicio`, `/`, `/?parte=<parte>`,
`/?setor=<parte>`); a página é `templates/inicio.html`, que inclui o bloco do setor e deixa o Início de antes (torres e
versão no ar) fechado embaixo.

Provar: `python -m pytest tests/test_inicio_setores_12_12.py tests/test_inicio_performance_12_12.py tests/test_tema.py
tests/test_larguras_de_quebra.py -q`.

## Como fazer o Início de um setor novo (o padrão)

Levi, 12/12/2026, com a Performance aprovada: "já começa a montar o de chamados e o de segurança [...] e o de PCM [...] eu
quero que siga esse mesmo padrão visual [...] as bases que você usou, todo o background construído, eu quero que seja
passado para os demais". Este é o background: quem for fazer o Início de outro setor (nesta ou em outra conversa) lê
este arquivo e a seção do setor Performance (`nexus/performance/CLAUDE.md`, "Início do setor Performance"), que é o
exemplo pronto.

**O que é.** A primeira tela de quem é do setor: um geralzão compacto do que pede ação AGORA. Não é relatório nem tela
nova de análise: é a porta para as telas donas.

**O desenho, de cima para baixo** (o do `templates/_inicio_performance.html`):
1. O parecer em uma frase, com os dois ou três números que mandam.
2. Duas fileiras de painéis (5 ou 6 ao todo): rótulo, UM número (24 px), a nota ao lado e um gráfico pequeno (barras por
   dia, barras deitadas por categoria ou colunas por cliente). A 1ª fileira é o "agora"; a 2ª, o mês.
3. O clique no painel abre a gaveta logo abaixo da fileira: título, uma linha de contexto, a tabela em CARTÃO (as 8
   primeiras, com "As 8 primeiras de N") e o link "Abrir <tela dona> →" já filtrado quando a tela aceita.
4. A faixa de pendências: três blocos de "quem espera quem", cada um com o link da tela dona.
5. "De onde vêm os números" fechado (fonte e hora de cada parte).
6. O Início de antes (torres e versão no ar) fechado embaixo.

**Regras do Levi que valem para todos:**
- O parecer e os KPIs na frente; o detalhe só no clique; cada coisa leva à tela dona.
- KPI no tamanho dos Chamados (24 px). KPI gigante foi recusado (Análise das usinas, 08/12).
- Número neutro; a cor só no que pede ação, e pouca (um âmbar por painel no máximo; vermelho só para o vencido/crítico).
- Tabela em cartão (fundo de superfície e borda), nunca linhas soltas no fundo da página ("esse full transparente aí de
  fundo, só separando por linhas, eu não achei muito legal").
- Sem emoji, sem movimento (nada pulsa), tema navy e claro pelos tokens do `nexus.css`. Nenhuma cor fixa no CSS
  (`tests/test_tema.py`) e só as larguras de quebra do padrão: 480, 640, 820, 900, 1100, 1180
  (`tests/test_larguras_de_quebra.py`).
- Texto em pt-BR, sem jargão de código; nome de pessoa nunca em arquivo versionado (o repositório é público).

**Regras de dado:**
- NADA de conta nova: cada número é o da tela dona, pela função que ela já usa. Se o Início e a tela dona podem
  divergir, está errado.
- A página nunca espera: lê uma cópia em memória, relida por trás (thread única, 60 s; 30 s depois de falha). Nos testes
  nada é lido sozinho: o teste chama `atualizar(app, leitor, fontes)` com as fontes dele.
- Cada parte volta `{"ok": True, ...}` ou `{"ok": False, "motivo": "..."}`. A que não veio aparece como "sem leitura
  agora", nunca como zero; a leitura que falha não apaga a boa de antes.
- Nada de fonte paga nem de pedido ao Fracttal para montar o Início: só o que o Nexus já tem guardado.
- Sem livro novo no banco (o Início só lê).

**As peças.** A base é este pacote; o exemplo pronto é a Performance.
| Peça | Onde | O que o setor novo faz |
|---|---|---|
| o registro | `nexus/inicio/__init__.py` (`INICIOS`: parte, setor, módulo, liberado ao setor) | já está listado; nada a mexer |
| a cópia | `nexus/inicio/copia.py` (`Copia(nome, fontes)`: `ler(app)`, `atualizar(app, fontes)`, `limpar()`) | `_C = Copia("<parte>", FONTES)` |
| o kit de desenho (puro) | `nexus/inicio/kit.py` (`mil`, `virg`, `pl`, `dia_mes`, `curto`, `serie_do_mes`, `barras_deitadas`, `MESES`) | importa |
| as macros | `templates/_inicio_macros.html` (`serie`, `deitadas`, `sem_leitura`, `pe`, `mil`, `vazio`) | `{% from ... import ... %}` |
| o visual e o comportamento | `static/inicio-setor.css` e `.js` (classes `ip-`: `ip-fileira`, `ip-pn`, `ip-gav`, `ip-cartao`, `ip-kpis`, `#ip-dica`) | usa as MESMAS classes; só o que faltar vai num `static/inicio-<parte>.css` próprio (`CSS = "inicio-<parte>.css"` no módulo) |
| o módulo do setor | `nexus/inicio/<parte>.py`: `NOME`, `TEMPLATE`, `bloco(app)` (as fontes, a cópia e a vista) | escreve |
| o bloco | `templates/_inicio_<parte>.html`: `<section class="ip" id="ip" data-espera="0 ou 1" data-url="{{ url_for('casca.inicio', parte='<parte>') }}">` | escreve, no molde do `_inicio_performance.html` |
| os testes | `tests/test_inicio_<parte>_12_12.py`, no molde do `tests/test_inicio_performance_12_12.py` | escreve |

- **O contrato do módulo**: `bloco(app)` devolve o que o template desenha SEM esperar ninguém (lê a `Copia`). Se levantar,
  o registro mostra "não montou agora" e os outros setores seguem; módulo que não carrega some do seletor, com o erro no log.
- **`data-espera="1"`** faz o `inicio-setor.js` buscar o bloco de novo em `/?parte=<parte>` de 8 em 8 s (a 1ª leitura
  depois de o Nexus subir). O script só troca o bloco que vem com `X-Nexus-Parte: inicio-<parte>`.
- **O clique**: o painel é um `<button class="ip-pn" data-abre="<chave>">` e a gaveta dele é `<div id="ip-gav-<chave>"
  hidden>` dentro do mesmo `.ip-bloco`; o script cuida do resto. A dica (`#ip-dica`) lê `data-dica="linha 1|linha 2"`.
- **Quem vê**: o registro. `liberado` False = só o administrador (pelo seletor "Início de", `/?setor=<parte>`, lembrado
  na sessão). Liberar ao time é trocar para True, depois de o Levi olhar. Nunca o cliente nem o Modo cliente.
- **A Performance** nasceu antes da base e guarda a cópia dela em `performance/inicio.py` (lê a plataforma pela ponte);
  os setores novos usam a `Copia`.

**O caminho de cada setor (o que funcionou na Performance):**
1. Ler o `CLAUDE.md` da torre e listar as telas donas, o que cada uma mede e por qual função.
2. ESBOÇO com números reais em `docs/mockups/inicio-<setor>/` da Plataforma (local, não commitar), foto conferida, aba
   no Edge do Levi. Dizer o que ficou "a ligar" e as dúvidas (no máximo 5).
3. Só depois do "pode implementar": código, testes, este `.md` e o da torre, suíte, e subir fora das 06 às 18 h.

**Em que pé está (12/12/2026):** Performance no ar para o time e os administradores. Segurança, Chamados e PCM: esboço
em `docs/mockups/inicio-<setor>/` da Plataforma e o módulo de cada um neste pacote, visíveis só para o administrador até
o Levi olhar ("monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo").
