# Mapa de equipe: pedido de limpeza à T.I.

Texto para o Levi enviar à T.I. Data da decisão: 08/11/2026.

---

**Assunto:** Nexus, Mapa de equipe: limpeza periódica de dois grupos de planilhas no banco da API

Olá, pessoal da T.I.,

O Nexus passa a guardar a localização dos técnicos de campo que usam o Nexus Field (o Mapa de equipe). Por causa da
LGPD, a guarda foi decidida por mim em 08/11/2026: **7 dias** para os pontos de posição e **1 ano** para o resumo dos
deslocamentos entre usinas. O Nexus já deixa de usar e de mostrar ponto com mais de 7 dias, mas quem apaga do banco é a
T.I. Peço a vocês três coisas.

**1. Apagar todo dia os pontos com mais de 7 dias.**
No banco que fica por trás da API (`https://app.gridco.com.br/db_performace`), as planilhas (livros) com nome
`nexus_equipe_pontos_AAAA_MM_DD`, uma por dia (por exemplo `nexus_equipe_pontos_2026_11_08`). Apaguem inteira a planilha
cuja data (AAAA_MM_DD no nome) tenha mais de 7 dias. Ela guarda a coordenada cifrada, mas continua sendo dado de
localização de pessoa.

**2. Apagar todo mês os deslocamentos com mais de 12 meses.**
As planilhas `nexus_equipe_deslocamentos_AAAA_MM`, uma por mês (por exemplo `nexus_equipe_deslocamentos_2026_11`).
Apaguem inteira a planilha cujo mês (AAAA_MM no nome) tenha mais de 12 meses.

**Como listar:** são só as planilhas cujo nome começa com `nexus_equipe_pontos_` ou `nexus_equipe_deslocamentos_`.
**Não apaguem** as outras três do Mapa de equipe, que são o histórico e a auditoria e não têm prazo de limpeza:
`nexus_equipe_aparelhos`, `nexus_equipe_piloto` e `nexus_equipe_acessos`. Nenhuma outra planilha `nexus_*` entra nesta limpeza.

**3. Cópias de segurança e histórico de versões.**
Peço que confirmem que o backup e o histórico de versões do banco não guardam essas planilhas por mais tempo do que a
guarda acima (7 dias para os pontos, 12 meses para os deslocamentos). Se guardarem, por favor me avisem o prazo real e
me digam como encurtar ou excluir esses itens também, porque a guarda só vale se valer nas cópias.

Nada muda no servidor de vocês: a gravação do Mapa de equipe é ligada por mim, pela tela do próprio Nexus. Vou ligar
hoje, 09/11, para um piloto com 1 ou 2 técnicos. Como o primeiro ponto completa 7 dias em 16/11, preciso da limpeza dos
pontos rodando até 15/11. Podem me confirmar quando estiver rodando?

Se preferirem outra forma de fazer a limpeza (um agendamento seu, por exemplo), sem problema: o que importa é o prazo.
Podem me confirmar quando a rotina estiver rodando?

Obrigado,
Levi

---

## Para quem for conferir (nota interna, não faz parte do texto)

- A origem da regra está em `nexus/dados/catalogo.py` (fatos `ponto_equipe` e `deslocamento_equipe`, e as famílias de livro) e
  em `nexus/torres/campo/CLAUDE.md`, seção "Mapa de equipe".
- Os livros ainda não existem no banco: nascem com a primeira gravação, quando a gravação for ligada em Base → Chaves →
  Nexus (`NEXUS_EQUIPE_GRAVA` = 1, no servidor; desde 09/11/2026 pela tela, sem variável da T.I.). A limpeza só tem o que
  apagar depois disso. Decisão do Levi em 09/11/2026: ligar no mesmo dia, para o piloto de 1 ou 2 técnicos, com esta
  carta indo à T.I. junto; o primeiro ponto completa 7 dias em 16/11, então a limpeza dos pontos tem de rodar até 15/11
  (sem ela, a localização fica no banco além dos 7 dias do aviso ao técnico).
- Para conferir depois da primeira rodada de limpeza: listar as abas do banco e ver que nenhum
  `nexus_equipe_pontos_*` tem mais de 7 dias.

---

## A guarda de 6 meses (versão 6 do termo, 17/12/2026): NÃO MANDAR AINDA

A versão 6 do termo do Nexus Field (o pedido #978 do Jurídico na Intranet) muda duas guardas: o resumo dos deslocamentos
de **12 para 6 meses**, e o registro de quem abriu o mapa, a rota ou o percurso (`nexus_equipe_acessos`, até aqui sem
prazo) passa a **6 meses**. A régua está no código (`nexus/campo/equipe/__init__.py`, `GUARDA_DESLOC_DIAS` e
`GUARDA_ACESSOS_DIAS`, 183 dias), mas **a poda está desligada**: o Levi quer guardar uma cópia arquivada além dos 6 meses,
e isso espera o jurídico dizer se pode, por quanto tempo e como vai no termo. Os dois livros nasceram em 08/11/2026: nada
passa dos 6 meses antes de maio de 2027. **A poda liga quando o Levi mandar o texto abaixo à T.I.** (com o arquivamento,
se o jurídico liberar, escrito no item 3).

**Texto para a T.I. (quando liberado):**

> **1. Os deslocamentos: de 12 para 6 meses.** Apaguem inteira a planilha `nexus_equipe_deslocamentos_AAAA_MM` cujo mês
> tenha mais de 6 meses (no lugar dos 12 do pedido de 09/11).
>
> **2. O registro de acessos: 6 meses.** A planilha `nexus_equipe_acessos` (aba `fato_acesso_mapa`) é uma só: apaguem as
> LINHAS cuja coluna `instante` (UTC) tenha mais de 6 meses, uma vez por mês. A planilha fica.
>
> **3. As cópias de segurança** seguem a mesma guarda (o item 3 do pedido de 09/11).

A ciência do termo (`nexus_equipe_ciencias`, desde 17/12/2026) não entra na limpeza: é a prova de que o técnico tomou
ciência, e o prazo dela é do jurídico.
