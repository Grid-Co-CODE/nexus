# Início › Usinas: a equipe como na intranet, a fonte da tabela e a busca nos acessos (21/12/2026)

Mudança pequena, desenho curto. Aprovado pelo Levi no chat em 21/12/2026 ("Isso, exato, essa é a ideia"), com os dois
pedidos que vieram junto.

## Por quê

- **A equipe.** O Levi quer ver, na ficha da usina, quem está ligado a ela e se a pessoa foi desligada, como no cartão
  de equipe da intranet. Hoje o Nexus esconde o desligado (a regra do `_time`), então quem segue ligado à equipe depois
  de sair some sem aviso. Medido em 21/12: 1 desligado ainda na equipe, em 2 usinas.
- **A fonte.** A tabela ficou pequena demais para ler (9 px desde o "diminuir em 30%" de 14/12).
- **Os acessos.** O bloco de acessos é uma tabela grande: ao passar o mouse, a linha tem de se destacar ("é muito
  importante"), e uma busca na linha do título filtra a tabela.

## O que se constrói

**Quem cuida.** No alto, o Gestor de contrato e o Supervisor de campo, com "Desligado" em vermelho quando for o caso.
Embaixo, o cartão da equipe:

- cabeçalho: "Equipe X · base Cidade/UF" e o botão "Ver a equipe", que abre a ficha da equipe em Base › Equipes;
- uma linha por pessoa de campo da equipe: o nome, o cargo e, se for o caso, "Desligado" em vermelho;
- embaixo do nome, o celular corporativo, ou o selo "Sem celular corporativo registrado", e depois o pessoal. Os dois
  são links `tel:`;
- os ativos vêm primeiro, por nome, e os desligados por último;
- no pé, "Mesma equipe:" com as outras usinas mobilizadas da equipe. O clique abre a ficha daquela usina; se algum filtro
  a esconde, os filtros são limpos.

A base é a `base_equipe` da usina; sem ela, a base da região de campo da equipe.

A cor fica só no "Desligado", porque pede correção no cadastro. O desligado não entra na coluna Técnicos da tabela, mas a
busca acha o nome dele.

**Fonte da tabela.** Usina, Técnicos, Supervisor de campo e Gestor de contrato sobem para 11 px. Cliente, MWp, Inversores
e Equipe ficam em 9 px. O código do Fracttal desce para 7,5 px. Os cabeçalhos ficam como estão.

**Acessos e senhas.**

- Em toda tabela de acessos, a linha sob o mouse ganha um fundo de destaque.
- No bloco da ficha, uma busca fica na linha do título, fora do `<summary>`, para que digitar não abra nem feche o bloco.
- A busca filtra as linhas das duas tabelas (desta usina e do cliente) pelo acesso, pela origem, pelo endereço e pelo
  usuário. A senha e a nota não entram na busca.
- Digitar com o bloco fechado abre o bloco, que pede as senhas como hoje e registra quem viu.
- Durante a busca, o título mostra "N de M acessos". Sem resultado, aparece "Nenhum acesso com esse texto.". O Esc limpa
  a busca.

## Abordagens

- **Escolhida:** os dados no JSON da página (`us-dados`) e o desenho no `inicio-usinas.js`. É como a ficha inteira já
  funciona, e a página nunca espera.
- **Descartada:** buscar a equipe sob demanda, num pedido ao servidor por ficha aberta. Os dados já estão na cópia em
  memória, e o pedido extra só deixaria a ficha mais lenta.

## Limites

- O cliente e o Modo cliente não veem a aba. O teste `test_o_cliente_e_o_modo_cliente_nao_veem_a_aba` já garante isso,
  e é por isso que os celulares podem ir na página.
- O repositório é público: os testes usam só nomes e telefones inventados.
- Nada muda no cadastro, porque a tela só lê.
