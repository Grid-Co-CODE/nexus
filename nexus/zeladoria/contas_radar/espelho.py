"""A marca de cada conta do clone que este pacote copia (26/12/2026).

O clone (`nexus/torres/zeladoria/clone/radar.html`) é o DONO das regras; este pacote é a cópia que roda no servidor.
`MARCAS` guarda a impressão digital do texto de cada função e de cada tabela do clone copiadas aqui. Quem mexer numa
delas no clone faz o teste `tests/test_zeladoria_contas_radar_26_12.py` falhar dizendo QUAL mudou: é o aviso para levar
a mesma mudança à irmã de mesmo nome neste pacote, rodar o teste cruzado (o clone no node contra o servidor, valor a
valor) e só então refazer as marcas:

    python -m nexus.zeladoria.contas_radar.espelho

Refazer a marca sem levar a mudança é o que este arquivo existe para impedir: o Início da Zeladoria passaria a
mostrar um número diferente do da tela.

Duas funções do clone entram sem ter irmã de mesmo nome: `carregarEstado` (aqui, `estado.montar`) e `renderAndamento`
(aqui, `Radar.emAndamento`, que copia só a escolha da lista; a mudança de desenho da tela pede apenas a marca nova).
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

CLONE = Path(__file__).resolve().parents[2] / "torres" / "zeladoria" / "clone" / "radar.html"


def funcao(html: str, nome: str) -> str:
    """O texto da função de topo `nome` no clone: de uma linha só, ou até o `}` na coluna 0."""
    ini = html.index(f"\nfunction {nome}(") + 1
    linha = html[ini:html.index("\n", ini)]
    if linha.rstrip().endswith("}"):
        return linha
    return html[ini:html.index("\n}\n", ini) + 2]


def tabela(html: str, nome: str) -> str:
    """A declaração de topo `var NOME = ...;` do clone, de uma ou de várias linhas."""
    m = re.search(r"\nvar %s = .*?;[^\n]*\n(?=var |function |/\*|\n)" % re.escape(nome), html, re.S)
    if not m:
        raise ValueError(nome)
    return m.group(0).strip("\n")


def marca(texto: str) -> str:
    return hashlib.sha1(texto.replace("\r", "").encode("utf-8")).hexdigest()[:12]


def marcas_de(html: str, nomes=None) -> dict:
    """{nome: marca} do clone de agora, para os nomes de `MARCAS` (ou os dados). O nome que sumiu do clone sai None."""
    out = {}
    for nome in (MARCAS if nomes is None else nomes):
        try:
            out[nome] = marca(tabela(html, nome[4:]) if nome.startswith("var ") else funcao(html, nome))
        except ValueError:
            out[nome] = None
    return out


def mudaram(html: str | None = None) -> list:
    """Os nomes cuja marca no clone de agora não é a guardada (vazio = a cópia está em dia com o clone)."""
    agora = marcas_de(CLONE.read_text(encoding="utf-8") if html is None else html)
    return sorted(n for n, m in MARCAS.items() if agora[n] != m)


# as marcas: `python -m nexus.zeladoria.contas_radar.espelho` as refaz (depois de levar a mudança ao pacote)
MARCAS = {
    "TIPOS_ATIVOS": "782bde6dfc98",
    "analiseAddMeses": "616bebaf9d4b",
    "analiseAnoContrato": "d99d12e4976c",
    "analiseDiasEntre": "c256278a3f7b",
    "analiseFiltrados": "c6b8a1de0863",
    "analiseServicosDados": "41d8706e190d",
    "analiseTimelinePorUsina": "bf1acd9d9207",
    "analiseUsinaInfo": "ebc7e7ed5260",
    "andamentoChave": "77324a7bb6f4",
    "andamentoDaOS": "94bdcb8abea9",
    "andamentoDaRotaServico": "544c7d4b318c",
    "andamentoDoGrupo": "7b67d7cdf9d2",
    "andamentoDoPlanejado": "d02eb245a0ab",
    "andamentoDoServicoApp": "19008e524c4b",
    "andamentoEstado": "f6a8df318b02",
    "andamentoFaltas": "4a256e8d8284",
    "andamentoPrevisto": "4fe3bf4f887e",
    "andamentoSituacao": "2a15975e6b05",
    "andamentoStepGlobal": "535b140b5aa2",
    "andamentosAtivos": "e2eb205fd246",
    "carregarEstado": "e53179acbd54",
    "casarUsinaSolto": "83d3c84c27d9",
    "chaveNomeLivre": "f7787df7fa01",
    "chaveUsinaFracttal": "848021d0b3d9",
    "clienteNorm": "172d9ecb6a09",
    "clientesCompativeis": "01636a250643",
    "colaboradoresAtivos": "004eff9f35b9",
    "colaboradoresDaEquipe": "b5902458faaa",
    "contratoById": "81bbf7332933",
    "contratoDaOS": "4ffc81ef9139",
    "contratoFim": "1ea15aca69c0",
    "contratoFimPadrao": "ea93dcae008b",
    "contratoFornecedorNome": "d1f4cff1550b",
    "contratoOSAtivas": "eae26f1b5cad",
    "contratoResumo": "081e258a1540",
    "contratosAtivos": "e426f0d84bd6",
    "cotacaoEhExtra": "4e5cfb82e767",
    "cotacoesComRank": "f48b807e1a4a",
    "criticidadeAtivos": "7196b7a3354a",
    "criticidadeCriticas": "cb62f9edaf2a",
    "criticidadeEfetiva": "753181d5dc22",
    "criticidadeFarolClasse": "8437727b94d8",
    "custoDaParada": "c32d01ed6a7f",
    "custosRotaEquipe": "d9e4231a6030",
    "danoDiasEmAberto": "8f681476dc49",
    "danoEncerrado": "54df162d0472",
    "danoFaltaRepor": "0e32c0d000b8",
    "danoPendenciasAbertas": "ff41b7682789",
    "danoReposicaoOk": "bbbd4d2605b3",
    "danoRessarcOk": "6156d58891e4",
    "danosAtivos": "e250e803c380",
    "datasDoObjetoServico": "5c87836f8133",
    "distancia1": "535df6ac94b4",
    "distanciaGastoParada": "21c821347d3b",
    "docStatus": "2fd9b1391dc5",
    "documentosDe": "7fb16f493e1c",
    "documentosEfetivos": "a998a7afd47c",
    "documentosEfetivosColaborador": "1a96bca8e8ef",
    "empresaEhDoContrato": "7da8ecb8a962",
    "equipeDaParada": "6644385a7241",
    "equipesDoColaborador": "36d418c5a3cc",
    "etapaDataLabel": "c7ef533def55",
    "etapaFeita": "8a8edd0fdfb9",
    "etapaOrigem": "74b8bb98fd02",
    "etapaPrevisto": "fa8206cc92f3",
    "extrasDoContrato": "ff5fa1ad5e54",
    "familiaPendencias": "4a8f35b39643",
    "farolCalculado": "b46db4671d88",
    "farolColaborador": "8ed073b4ac0c",
    "farolEquipe": "00b36d2ab8d3",
    "faseCurta": "1154fd8d4b86",
    "filaPrioridadeAtiva": "41e11782f7d7",
    "financeiroAtivos": "b304c48f794c",
    "fmtDate": "ee0fc95b853b",
    "fornecedorById": "6698c590bdf1",
    "fornecedorDaOS": "2dc3e7a48862",
    "fornecedoresAtivos": "f4363bfc1110",
    "fracttalIndices": "4dd445aeedd1",
    "gastosEquipeAtivos": "1376d15f9ed9",
    "gastosEquipePorEquipe": "7e5843bb6c5c",
    "groupKeyOf": "1161e25d6797",
    "grupos": "f0c6e0f8e5fe",
    "hoje": "a4984c0fbd5c",
    "itensLinhaDoTempo": "793064d6969b",
    "itensPlanejadosLinhaDoTempo": "005ddced4278",
    "kpis": "3d68d80d5ddf",
    "lerListaJsonConfig": "67ef42c86a3f",
    "linhaParaColaborador": "6a696eda355a",
    "linhaParaContrato": "a9ae9ce0d9ac",
    "linhaParaContratoOS": "61e26d60f386",
    "linhaParaCotacao": "0ff4e5446cd2",
    "linhaParaCriticidade": "6cf4e6f9908e",
    "linhaParaDano": "80b863e86c8c",
    "linhaParaDocumento": "0393f98c3213",
    "linhaParaFinanceiro": "9dc085da8a0d",
    "linhaParaFornecedor": "ba6c701b4efa",
    "linhaParaGastoEquipe": "1324a9c2b624",
    "linhaParaPeriodo": "a5d091869f8d",
    "linhaParaPrioridade": "59890681df61",
    "linhaParaRegraCliente": "204435a947b5",
    "linhaParaRotaEquipe": "7ab3722e4366",
    "linhaParaServicoZeladoria": "a85b984a43ec",
    "linhaParaTipoDocumento": "f6d22426ec61",
    "linhaParaUsina": "a8ad57a8a545",
    "linhaParaZelContratual": "ba9503c41128",
    "mapaCriticidadePorUsina": "47e32a24f548",
    "marcarConflitosCronograma": "56e14f94148c",
    "mesclarFracttal": "7cff59267edb",
    "montarPlanoReal": "59f00b9aa200",
    "nomeFornecedor": "36e37163df72",
    "normTipo": "429b4a145f2d",
    "numsCompativeis": "24780baf0917",
    "objetoEtapaPlanejado": "f91cd223cc91",
    "objetoEtapaRota": "6d00d25a2c71",
    "paradaQueDuplicaCotacao": "a4dedd8f0fb7",
    "parcelasFinanceiroDoContrato": "5d413df3ec0d",
    "periodoById": "926672c6ad2b",
    "periodoStatusEfetivo": "c60554dea1f8",
    "periodosAtivos": "cf97a5120280",
    "planejadosAtivos": "082336b5bac9",
    "planejadosEmAndamento": "25d251f3e572",
    "planejadosTodos": "8629c4d0c656",
    "planoDoObjetoServico": "93b593278f88",
    "pontuacaoCriticidade": "ac9fb69db2ac",
    "raContagem": "0a0d63cd5e9e",
    "raFaixa": "a04c64a668ca",
    "raLinhas": "a1da9c414ebf",
    "regraCliente": "20cd15533371",
    "renderAndamento": "bca9633b526b",
    "rotaEquipeAtiva": "af1077d17ac7",
    "rotaFinalizada": "1acdfe5d59b1",
    "rotuloUsina": "37bd55ec953f",
    "segmentosPlanoReal": "5639952f18a4",
    "semAcentoLower": "4ed85001741f",
    "servicosAppEmAndamento": "144789aa1e2c",
    "servicosDaRota": "c94f87996c39",
    "servicosDoContrato": "fb18a1af1cd2",
    "situacaoEscopo": "a1c77c3de795",
    "situacaoExtra": "2b5d57f885d9",
    "somarDias": "132fe9277f9b",
    "statusPagamento": "7a1c5e7e3626",
    "statusPipelinePrioridade": "9fa233914d8b",
    "ticket": "19b46d369c43",
    "tipoAplicavelAoFornecedor": "a7fdca8851bd",
    "tipoFornecedor": "16620b78e8f4",
    "tiposAplicaveisA": "3264631858eb",
    "tiposAplicaveisAColaborador": "8ebd1ad10826",
    "ultimaDataLista": "0f47d0cc4662",
    "usinaById": "6190ed4b7139",
    "usinaCompativelCliente": "19aae428e7a5",
    "usinaDaCriticidade": "814ba1c58ea0",
    "usinaEDoCliente": "4ab0bc374adb",
    "usinaNomeDaOS": "81bd56197dbd",
    "usinaPeloNomeAnterior": "74605cc1add6",
    "usinaPorNome": "1f531c4154fa",
    "usinaPorNomeCalc": "696b542d29fb",
    "usinasAtivas": "59836b2eda18",
    "usinasEmOperacao": "ef3cd1452ef3",
    "var ANALISE_IND": "138d688f1fa0",
    "var CTR_TIPO": "2cc72902e237",
    "var DEFAULT_TIPOS_DOCUMENTO": "06f5eefc763e",
    "var DOCS_FINANCEIROS": "307ed39c8bb2",
    "var ETAPAS_ANDAMENTO": "1065669fa1ff",
    "var FAROL_ORDEM": "c0901326a7e4",
    "var FASES_ANDAMENTO": "866031ffe2ef",
    "var FASES_OS_CONTRATO": "2a0b2e318be1",
    "var ORIGEM_AUTO": "afd7880b376f",
    "var PLANEJADO_CHAVE": "1eefcb919128",
    "var ROMANOS": "6d5c5a5cd31e",
    "var ZC_ALERTA": "c4f8863009b2",
    "var ZC_ROMANOS": "0a051a53f841",
    "var ZC_SUFIXOS_CLIENTE": "93b774aeb67b",
    "zcClienteBase": "8633d1ca78bd",
    "zcClienteCompativel": "ba205bfd3c91",
    "zcEhUfv": "25fb75ac0b64",
    "zcMetaUsina": "5d3881a8eca4",
    "zcNomeNorm": "bd96c1313008",
    "zcSemNumeroFinal": "42d5380aab6e",
}

if __name__ == "__main__":
    _html = CLONE.read_text(encoding="utf-8")
    print("MARCAS = {")
    for _n, _m in marcas_de(_html).items():
        print(f'    "{_n}": "{_m}",')
    print("}")
