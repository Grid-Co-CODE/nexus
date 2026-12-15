# As etapas de Serviços › Em andamento marcadas pelo Nexus (11/12/2026)

## Por quê

Levi, 11/12/2026, olhando o cartão de Em andamento: "como é que tá pegando essas pendências de documento de segurança,
tudo mais? Pega da própria OS ou a pessoa tem que preencher manual?". Era tudo à mão. Desde 07/12/2026 o terceiro faz a
APR, o RDO e recebe o prazo pelo link da OS (`nexus/sso/CLAUDE.md`, "A OS pelo link do terceiro"), e o Radar já liga a
OS do Fracttal ao serviço. A proposta "as etapas saem do link e da OS" teve o "Sim, automatiza"; o caminho escolhido foi
"Gravar pelo servidor" (o outro era só mostrar na tela, sem gravar).

## O que se marca, e de onde

| Etapa | Fonte | Conta quando |
|---|---|---|
| Documentos de segurança | o link do terceiro | a 1ª APR pelo link (a APR só passa com a integração aprovada) |
| Agendamento com o fornecedor | o prazo do link (Serviços do App) | o 1º prazo combinado: início e fim |
| OS de vistoria interna (PCM) | a OS do Radar ligada ao serviço com "Vistoria inicial" na observação | a OS existe (a data dela) |
| Início do serviço | o link | o dia da 1ª APR |
| Fim do serviço | o link e a OS | o último RDO, quando a OS do serviço fecha (concluída no Radar ou no Fracttal) |
| Vistoria final interna (OS) | a OS ligada com "Vistoria final" | concluída (a data de conclusão) |

Contrato com o jurídico, Vistoria externa (pré-serviço) e Vistoria final externa não têm fonte: ficam à mão.

## Regras

- **Nunca passa por cima:** a etapa feita, a data real já preenchida e a etapa mexida à mão (`manual`, que o clone
  passa a gravar em toda marcação pela tela, inclusive desmarcar) ficam como estão.
- **Só o que veio pelo link conta** (a APR e o RDO com `os_link`); o que o site antigo mandou com o número digitado, não.
  Mudou em 14/12/2026 (Levi: "As duas marcam"): a APR do site antigo marca os Documentos de segurança (origem
  `apr_site`); o Início do serviço, o RDO e o prazo seguem só pelo link.
  Data no futuro não conta.
- **Quem entra:** as cotações com fornecedor escolhido e as OS do contrato anual, não excluídas, com número de OS. A Rota
  da Equipe e o Planejamento ficam de fora (equipe própria, sem link de terceiro).
- **Com a OS aberta**, o fim não se marca; a etapa guarda o último RDO (`ultimoRdo`), e o cartão mostra "último RDO".
- **Registro:** cada serviço marcado ganha uma linha no `log` (`etapa-automatica`), com as etapas e a origem; a etapa
  guarda `auto` (apr, prazo, os, rdo), e o cartão diz de onde veio.

## Como

`nexus/zeladoria/etapas_auto.py`: as regras puras (`marcas`, `mudanca`) e a volta (`sincronizar`), que grava pelo
gravador da Zeladoria como as rondas do Fracttal (`interno`, quem é o sistema), num salvamento só, com a trava do
gravador presa entre ler e gravar. O laço sobe com o gravador (a cada 10 min) e lê o SSO já carregado; sem ele, pula a
volta. Só onde a gravação está ligada (o servidor).

## Efeito a saber

O fim marcado move o serviço para Execução terminada e conta no Financeiro do contrato anual, como o fim marcado à mão.
