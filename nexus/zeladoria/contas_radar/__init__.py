"""As contas do Radar da Zeladoria no servidor (26/12/2026).

Por que existe. As regras dos números da Zeladoria (o que é serviço atrasado, usina crítica, lavagem vencida, cotação
esperando decisão) moram no JavaScript do clone (`nexus/torres/zeladoria/clone/radar.html`) e só rodam no navegador de
quem abre a tela. O Início do setor (Levi, 26/12/2026: "faz uma visão de início focada na zeladoria, puxando ali
programações, o que está mais urgente") precisa dos mesmos números no servidor, que não roda JavaScript. Fotografar o
número pelo navegador de alguém deixaria o Início parado enquanto ninguém abrisse a tela; então as regras foram
trazidas para cá, função por função.

Como se lê. `Radar(estado.montar(tabelas), hoje, apelidos)` tem um método para cada função do clone, com o MESMO nome
(`itensLinhaDoTempo`, `andamentoFaltas`, `criticidadeEfetiva`, `analiseUsinaInfo`, `contratoResumo`...). Os nomes fogem
do padrão do Python de propósito: quem mexer numa regra do clone acha a irmã daqui pela busca do nome.

A regra de convivência. O clone é o DONO da regra; este pacote é a cópia. Mudou uma função do clone que está em
`espelho.FUNCOES`, muda a irmã daqui no mesmo trabalho. Duas provas cobram: `espelho.py` guarda a impressão digital do
texto de cada função portada (o teste falha quando o clone muda e diz qual), e o teste cruzado roda o clone no node e
este pacote sobre o mesmo dado fictício e compara valor a valor (`tests/test_zeladoria_contas_radar_26_12.py`).

O que NÃO veio: o motor do Financeiro mês a mês (`finMesInfo`: meta, provisões e previsto do mês), a Lixeira, a
cobertura por usina das Rondas atrasadas e tudo que é desenho de tela. Quem precisar, porta e põe no espelho.

`hoje` é a data que o clone usa: a de UTC (`new Date().toISOString()`), que entre 21h e meia-noite de Brasília já é o
dia seguinte. `agora_do_clone()` devolve essa data; o Início passa ela para dar o número que a tela dá naquela hora.

`CLIENTE_ALIAS` (os apelidos de cliente do casamento de usinas) é texto reservado: no clone versionado é a ficha
`ZLTRECHO01` e o texto mora cifrado no banco (`nexus/dados/textos_reservados.py`). `apelidos_de_cliente` lê o texto.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from . import estado
from ._cadastro import Cadastro
from ._farol import ANALISE_IND, Farol, raContagem
from ._servicos import Servicos, andamentoChave, andamentoPrevisto, andamentoSituacao, servicosDaRota
from ._usinas import Usinas, criticidadeFarolClasse, pontuacaoCriticidade

FICHA_DOS_APELIDOS = "ZLTRECHO01"
_PAR = re.compile(r"""(['"])(.*?)\1\s*:\s*(['"])(.*?)\3""")

__all__ = ["Radar", "estado", "agora_do_clone", "apelidos_de_cliente", "FICHA_DOS_APELIDOS", "ANALISE_IND",
           "raContagem", "andamentoChave", "andamentoPrevisto", "andamentoSituacao", "servicosDaRota",
           "criticidadeFarolClasse", "pontuacaoCriticidade"]


def agora_do_clone(agora: datetime | None = None) -> str:
    """O `hoje()` do clone: a data em UTC."""
    return (agora or datetime.now(timezone.utc)).astimezone(timezone.utc).date().isoformat()


def apelidos_de_cliente(texto) -> dict:
    """{apelido: cliente} a partir do texto reservado, que é o miolo de um objeto do JavaScript ('a': 'b', 'c': 'd')."""
    return {m.group(2): m.group(4) for m in _PAR.finditer(texto or "")}


class Radar(Cadastro, Usinas, Servicos, Farol):
    """As contas do clone sobre um estado e uma data. Um por leitura: guarda o que já calculou (`_memo`), como o
    clone guarda durante um desenho de tela, e por isso não serve para um estado que muda."""

    def __init__(self, state: dict, hoje: str, cliente_alias: dict | None = None):
        self.state, self._hoje, self.CLIENTE_ALIAS, self._memo = state, hoje, dict(cliente_alias or {}), {}

    def emAndamento(self, servicosApp=()) -> dict:
        """A lista de Serviços › Em andamento como o `renderAndamento` do clone a monta, sem filtro: a cotação
        escolhida e a OS de contrato (menos a cotação que uma parada da rota já representa), cada serviço não concluído
        das paradas abertas da rota, os planejados e os serviços do App."""
        cot = []
        for a in self.andamentosAtivos():
            if not a["cotacao"]:
                continue
            u = self.usinaPorNome(a["grupo"]["usina"])
            if not self.paradaQueDuplicaCotacao(a["cotacao"], u["id"] if u else None, a["grupo"]["servico"]):
                cot.append(a)
        abertas = [r for r in self.rotaEquipeAtiva() if not self.rotaFinalizada(r)]
        rota = [a for r in abertas for a in (self.andamentoDaRotaServico(r, sv) for sv in servicosDaRota(r))
                if not a["concluido"]]
        return {"cot": cot, "rota": rota, "rotaParadas": len(abertas), "plan": self.planejadosEmAndamento(),
                "app": [self.andamentoDoServicoApp(s) for s in servicosApp]}
