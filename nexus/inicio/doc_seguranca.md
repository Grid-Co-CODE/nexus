## Início do setor Segurança (`seguranca.py`, `seguranca_vista.py`, `templates/_inicio_seguranca.html`)

Levi, 12/12/2026: "já começa a montar o de chamados e o de segurança [...] eu quero que siga esse mesmo padrão visual";
e, antes de descansar: "Faz o esboço. Monta tudo, deixa pronto. E aí, se eu quiser mudar alguma coisa, eu mudo." O
esboço com números reais está em `docs/mockups/inicio-seguranca/` da Plataforma (local). O bloco nasceu sem ele ver: no
registro (`INICIOS`) a Segurança segue com `liberado` False, e só o administrador a abre (seletor "Início de",
`/?setor=seguranca`). Liberar ao setor é trocar para True depois de o Levi olhar.

Provar: `python -m pytest tests/test_inicio_seguranca_12_12.py -q` (a vista pura, a página, "todo link existe no menu da
torre" e as fontes de verdade contra o banco falso do Campo, número a número com a Mesa).

**As peças.** `seguranca.py` tem as quatro fontes (`FONTES`), a cópia (`_C = Copia("seguranca", FONTES)`), `bloco(app)` e
`limpar()`; `seguranca_vista.py` é puro (agrupa e escreve; os endereços das telas donas moram nele); o CSS próprio
(`static/inicio-seguranca.css`) só alarga a gaveta das PTs. Nenhuma fonte grava, chama o Fracttal ou fonte paga: cada uma
é a leitura que a tela dona já guarda (`visao._ler`, 5 min; as decisões, 1 min). Nome de pessoa não entra no bloco: só
usina e cliente.

| Painel | O número | Função dona (a fonte) | Tela do link |
|---|---|---|---|
| PTs esperando o De acordo | todas as que esperam, em quantas usinas e quantas há mais de 7 dias; barras: PTs pedidas por dia e as que ainda esperam (30 dias) | `campo/visao.pts()` (`aguardando`, `historico`, `resumo`) · fonte `pts` | APR e PT (`/t/hseq/apr-pt`, a usina no filtro) |
| Extintores vencidos | a faixa de números da tela (Atrasado), em quantas usinas; barras: vencidos por dia | `hseq/extintores.extintores()` + `decisoes.separar` + `extintores.contar` e `por_usina`; a série é a do "O que mudou nos atrasados" (`extintores_mudou.comparar` sobre `extintores_historico.ler`) · fonte `ext` | Extintores › Atrasados (`?f=atrasado`, cliente e usina no filtro) |
| Usinas sem luvas isolantes | sem luvas, sem verificação e com luvas, pela última ronda | `hseq/epi.luvas()` + `epi.contar` · fonte `luvas` | EPI e EPC (`?modo=tabela&f=sem_luvas`; a usina vai na busca, a tela não tem filtro de usina) |
| Para agir, por cliente | os quatro de agora da Mesa (PTs paradas, vencidos, não reconhecidos, usinas sem luvas) | `torres/hseq._pendencias({})` + `_cartoes(L, "cliente")`, a mesma chamada do e-mail semanal · fonte `mesa` | Mesa da Segurança (`?ver=cliente`) |
| Vencem em até 30 dias | o filtro Perto de vencer da tela; colunas: o mês de vencimento dos que ainda não venceram (o mês de agora e os cinco seguintes) | fonte `ext` (`contar`, e o campo `vence` de cada extintor) | Extintores › Perto de vencer (`?f=perto`) |
| Sem conferência há mais de 30 dias | o filtro Sem atualização da tela; barras: há quanto tempo (31 a 60, 61 a 90, mais de 90 dias, nunca) | fonte `ext` (`contar`, e `dias_conferencia` de cada extintor) | Extintores › Sem atualização (`?f=sem_atualizacao`) |
| Pendências (faixa) | não reconhecidos, nova ronda pedida e não refeita, usinas com luvas sem verificação | fonte `mesa` (`listas["nr"]`, `["ronda"]`, `["luvas_semv"]`) | Extintores (`?f=nao_reconhecido`), Extintores, EPI e EPC (`?f=sem_verificacao`) |

**Decisões (as dúvidas do esboço, resolvidas pelo lado conservador; o Levi muda se quiser):**
- **PTs: "esperando" no painel, "paradas" na Mesa.** O painel mostra TODAS as que esperam o De acordo, com a idade. A
  Mesa e o painel por cliente contam só as paradas há mais de 2 h (`PT_PARADA_MIN`). De madrugada toda PT que espera já
  passou de 2 h, e o painel diria o mesmo número duas vezes; a gaveta das PTs diz quantas estão paradas pela régua da
  Mesa, e o painel por cliente usa a conta DELA (o clique leva à Mesa, e o número tem de ser o que ela mostra). A
  diferença do e-mail de 07/12 (175 paradas no e-mail, 154 na conta refeita do esboço) não se reproduz aqui: o Início
  não refaz a conta, lê a da Mesa.
- **Sem conferência: dois números existem.** O painel mostra o do filtro Sem atualização da tela Extintores (a tela do
  link); a Mesa conta só os que não estão vencidos nem perto de vencer, e esse vai na frase da gaveta ("o número da
  Mesa").
- **Vencidos por dia: só de onde há foto.** A série usa a foto diária das 06:00 (e, hoje, a conta de agora). Dia sem
  foto fica SEM barra, com a dica "sem foto neste dia" (não vira zero). Antes da 1ª foto a tela dona estima pela validade
  de hoje; a estimativa NÃO entra no Início. O livro da foto é relido a cada 30 min (muda uma vez por dia), não a cada
  cópia.
- **"Conferências por dia" saiu.** No esboço o 6º painel tinha as conferências por dia, lidas do livro de conferências
  do App; no Nexus esse livro só é lido quando há nova ronda pedida (`extintores.recebidas`), e uma série por dia não
  cabe no painel estreito. Entrou "há quanto tempo sem conferência", pelo `dias_conferencia` que a tela já calcula.
- **Um âmbar por painel, e só no que a Mesa chama de "agir":** as barras do que ainda espera (PTs), o número dos
  vencidos, o das usinas sem luvas e o dos não reconhecidos. O que é "atenção" na Mesa (perto de vencer, sem conferência,
  luvas sem verificação, nova ronda) fica neutro; nas colunas do que vence, só o mês de agora leva a cor.
- **A fonte que a Mesa não leu** (`erros`: `pts`, `ext`, `epi`): o painel por cliente segue com o que veio e diz "sem
  ... agora"; a pendência daquela fonte fica "sem leitura". Com as três fora, a parte `mesa` inteira fica sem leitura.
- **As exclusões da Segurança que não abriram** (`decisoes.ler` com erro): a gaveta dos vencidos avisa, porque a conta
  sai com os extintores que a Segurança tinha tirado.

**Ficou de fora** (no esboço estavam "a ligar"): a documentação dos colaboradores (a conta mora na tela Colaboradores e
cada linha tem nome de pessoa) e os incidentes (lidos do App de Campo a cada visita, sem cópia no Nexus). Riscos da semana
e DSS são telas ainda vazias. Entram quando o Levi pedir, cada uma pela função da tela dela.

**Para a base** (`nexus/inicio`): o `kit` não tem colunas por categoria; a Segurança desenha as dela
(`seguranca_vista.colunas` e a macro `colunas` do bloco). Se outro setor precisar, sobem para o `kit.py` e para o
`_inicio_macros.html`. A dica das barras por dia é reescrita aqui (singular e plural, "sem foto neste dia"), porque a do
`kit.serie_do_mes` é fixa.
