# O painel da usina no Mapa de equipe (01/12/2026)

## Por quê

É a 2ª parte do redesenho do Mapa de equipe de 26/11/2026 (Levi: "tome as próprias decisões e me mande um protótipo";
o protótipo aprovado já trazia o painel). Na visão Usinas, a pessoa do COS ou da supervisão clica numa usina e vê, sem
sair do mapa, o que está acontecendo nela e quem pode ir: as ocorrências abertas, os técnicos mais perto, a chuva agora e
o aviso do INMET. A outra metade da 2ª parte (o percurso aberto sem recarregar) já está no ar desde 27/11/2026
(`1f4086c7`, `abrirNoLugar`).

## O que entra

- **O clique na usina** (no mapa ou na lista) abre o painel no lugar da lista, sem recarregar: a mesma troca no lugar
  do percurso (`?ver=usinas&usina=<id>`, `trocaNoLugar` com `usina` livre). "Ver todas as usinas" no alto.
- **Cabeçalho:** o nome, o selo do Agora de Comando > Usinas (a mesma `agora_pelo_cos`) e o motivo, cliente · UF.
- **Três números:** o técnico mais perto (km), a chuva agora, o aviso do INMET.
- **Ocorrências abertas no COS:** a mesma fotografia do vídeo wall (`parede`), da mais nova à mais velha, com a falha,
  a OS, há quanto tempo, a etapa e a última nota.
- **Aviso do INMET:** o aviso que cobre a usina (o mais grave; o em vigor antes do futuro), com o evento, o nível e o que
  quer dizer, quando vale e o que pode acontecer na usina (o texto do `clima.explica` que o `clima.mapa._geo` já monta).
- **Técnicos mais perto:** nome, equipe, situação e distância em linha reta; o clique abre o percurso do dia dele no
  Técnicos.
- **A lista do Usinas agrupada pelo Agora** (crítico, sem comunicação, atenção, normal, sem leitura), como no protótipo.
  Sem a fonte do COS, a lista pelo nome, como hoje.

## As decisões do Levi (01/12/2026, por pergunta)

- **Quem entra nos mais perto:** só posição de HOJE, os 5 mais perto. Fora o "sem permissão" e o ponto de outro dia
  (a mesma regra do Abrir rota: ponto velho não diz onde o técnico está).
- **A chuva:** o maior valor do radar a até 5 km da usina (o raio dos focos), no último quadro, com a hora dele. Régua em
  dBZ: abaixo de 20 sem chuva; 20 a 29 fraca; 30 a 39 moderada; 40 a 49 forte; 50 ou mais muito forte.
- **A LGPD:** o painel mostra os técnicos ao abrir; cada abertura grava "abriu_mapa" com a usina no registro, ANTES de
  ler qualquer posição. Sem o registro gravado, o painel abre sem os técnicos e diz por quê.

## As escolhas da construção (minhas)

- **Tudo no servidor.** A coordenada de técnico nunca vai à página no Usinas (só nome, situação e km).
- **A chuva lida pelo servidor**, nos blocos que o Nexus já repassa (a cópia de 15 min do radar), pela tabela pública
  cor → dBZ da RainViewer (`rainviewer_api_colors_table.csv`, coluna Universal Blue). Medido em 01/12/2026: a API pública
  ignora o esquema pedido e devolve sempre o Universal Blue, e 100% dos pixels de um bloco com chuva casaram com a tabela.
  Zoom 7 (o máximo do radar, ~1,1 km por pixel no Brasil).
- **A pessoa de teste fica fora dos mais perto** (não é técnico de campo).
- **O painel não depende do clima ligado** (o `clima=1`): lê o clima sempre, como o vídeo wall; o `clima=1` segue
  valendo só para a cor das usinas.
- Sem fonte (COS, radar, clima), o pedaço diz que não leu e o resto do painel vale. Nada se inventa.

## Fora

- A distância pela estrada (o OSRM das fases 2 e 3 do guia): segue em linha reta.
- O painel da usina no Técnicos (lá o clique na usina segue só dando o zoom).
