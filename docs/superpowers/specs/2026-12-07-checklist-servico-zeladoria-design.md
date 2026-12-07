# O checklist da atividade no serviço de zeladoria (07/12/2026)

## Por quê

A zeladoria mandou como pede cada serviço hoje: a Nova solicitação com os temas "Vegetação — inspeção inicial
(pré-roçagem)", "Poda química — inspeção inicial (pré-aplicação)" e "Módulos — inspeção inicial (pré-lavagem)", uma OS de
exemplo com avarias (módulos e caixas de passagem com dano antes do serviço, com fotos) e a regra da foto: "se tiver
avaria é tirar foto ali do local da avaria". O serviço de zeladoria pelo link (07/12/2026) não tinha nada disso: a OS
do Fracttal saía com as subtarefas copiadas da última OS de zeladoria da usina, todas "Feito", sem resposta nem foto.
Levi, 07/12/2026: quem responde a inspeção inicial é **o terceiro, pelo link**.

## O que muda

1. **O checklist nasce com o serviço.** No Novo serviço, o campo Checklist vem no automático pela atividade (o tema da
   Nova solicitação cujo nome tem a atividade, o de "inspeção inicial" antes) e pode ser trocado ou tirado. O serviço
   guarda uma cópia dos itens (`checklist`, coluna nova cifrada do `fato_servico_zeladoria`): o tema mudado depois não
   muda o serviço que já está em campo. Fonte: os Temas da Nova solicitação (o PCM edita), a mesma lista do OS Creator.
2. **Dois momentos.** Os itens do tema são a **inspeção inicial**: o terceiro responde no link antes do 1º RDO (o RDO
   espera). Os três itens da base ("Descreva a atividade realizada", "Registro fotográfico da atividade", "Ficou alguma
   pendência?") são o **fechamento**, respondidos no Finalizar; o "Descreva" vira o texto final.
3. **Cada item no seu tipo:** Texto, Número, Sim/Não/N/A, Aprovado/Alerta/Falhou, Lista. Obrigatório como o tema diz.
4. **A foto só com avaria** (os itens marcados "foto" no tema): obrigatória quando o número é maior que zero, a
   verificação é Alerta ou Falhou, ou o texto não diz que não há dano ("Sem danos", "Nenhum", "Não", "0"); no Sim/Não e
   na Lista, opcional. Até 10 por item.
5. **A revisão mostra as respostas e as fotos.** O Aprovar cria a OS com as subtarefas do checklist e as respostas do
   terceiro (no lugar do padrão copiado). Com foto, a OS nasce Em Verificação, cada foto vai à subtarefa da pergunta
   dela (Levi, 07/12/2026), é conferida no Fracttal e sai do disco do Nexus, e a OS conclui depois da última (a OS
   concluída recusa foto na subtarefa: "ERROR WO FINISHED BY OTHER USER", OS 21643 do TESTE - PA), poucas por pedido,
   com o andamento na tela; a que falhar fica no Nexus e o botão "Levar as fotos que faltam" tenta de novo. A subtarefa vai sem o anexo
   obrigatório no Fracttal (a obrigação foi cobrada no link).
6. **O RDO pede de 5 a 10 fotos**, como o Diário de Obra do SSO.

## Fora

O serviço "Outro" e o tema sem checklist seguem como hoje. A reinspeção depois do serviço só entra se o tema a tiver.
A foto na OS concluída do Fracttal é provada no TESTE - PA; se o Fracttal recusar, a foto fica no Nexus e a tela diz.

## Prova

Testes das regras puras (`nexus/sso/checklist.py`), do link (inicial, RDO que espera, finalizar com o fechamento, 5 a 10
fotos), da revisão e do Aprovar num Fracttal falso; depois a OS no TESTE - PA lida de volta (respostas e fotos nas
subtarefas) e cancelada.
