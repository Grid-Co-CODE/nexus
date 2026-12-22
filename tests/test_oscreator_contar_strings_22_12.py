"""As strings escritas em lista na observação contam todas (22/12/2026). O caso: "Strings 1, 2, 3 e 4 com corrente nula" virava
1 string na ocorrência, porque a régua só via a palavra seguida de UM número; "PV 12 e 13" gravava só a PV 12. No banco, 35
ocorrências estavam assim. As frases daqui são os formatos achados nele, sem usina."""
import datetime as dt
import sys

import pytest

from nexus.torres.oscreator import ponte

if ponte.RAIZ_CLONE not in sys.path:
    sys.path.append(ponte.RAIZ_CLONE)

import tickets_nasce as tn  # noqa: E402

QUANDO = dt.datetime(2026, 12, 20, 6, 0)


@pytest.mark.parametrize("texto, n", [
    ("Strings 5 e 16 com corrente nula, verificar e normalizar", 2),
    ("Strings 1, 2, 3 e 4 com corrente nula", 4),
    ("Strings 16, 17, 18, 20, 21, 22, 25 e 27 com corrente nula", 8),
    ("Falha nas strings 1 e 2", 2),
    ("strings 9,14,16", 3),
    ("Strings: 7, 9 e 10", 3),
    ("Verificar PV 12  e 13. Verificar por strings fora nesse inversor", 2),
    ("STR 08, 11 e 12", 3),
    ("STR 6, 7, 9, 10, 11 e 12", 6),
    ("Ipv10, 11 e 12 sem corrente", 3),
    ("PVs 3 e 4", 2),
])
def test_a_lista_de_numeros_conta_cada_string(texto, n):
    assert tn.contar_strings(texto)[:2] == (n, "tokens")


@pytest.mark.parametrize("texto, n", [
    ("STR 08 a 12", 5),
    ("String de 1 a 14 sem corrente. Verificar!", 14),
    ("Strings 2 a 5 e 8", 5),
    ("Strings 3 até 6", 4),
])
def test_o_intervalo_conta_as_do_meio(texto, n):
    assert tn.contar_strings(texto)[0] == n


@pytest.mark.parametrize("texto, n, via", [
    ("String 8 com corrente nula", 1, "tokens"),
    ("String Ipv4 com corrente nula", 1, "tokens"),
    ("Strings Ipv10, Ipv11 e Ipv12 com corrente nula", 3, "tokens"),
    ("Ipv18 e lpv24 com corrente nula", 2, "tokens"),
    ("Ipv10 e Ipv10", 1, "tokens"),
    ("3 strings sem corrente", 3, "antes"),
    ("Inversor completo (24 Strings)", 24, "antes"),
    ("Verificar strings sem corrente", 1, "presumido"),
    ("", 1, "presumido"),
])
def test_o_que_ja_estava_certo_nao_muda(texto, n, via):
    assert tn.contar_strings(texto)[:2] == (n, via)


@pytest.mark.parametrize("texto, n", [
    ("String 8 com corrente nula em 01/10/2026 06:00", 1),
    ("PV12, 01/10/2026 06:00", 1),
    ("String 4 e 06:30 voltou", 1),
    ("String 8 a 10h sem corrente", 1),
    ("2 strings 10/12 fora", 2),
    ("String 12 a 5", 1),
    ("String 5 e 3 módulos quebrados", 1),
    ("String 3, 100% parada", 1),
    ("String 7 do Inversor 1.8, 2.5 e 2.6", 1),
])
def test_data_hora_modulo_e_inversor_nao_sao_string(texto, n):
    assert tn.contar_strings(texto)[0] == n


@pytest.mark.parametrize("nota, frase", [
    ("Strings 5 e 16 com corrente nula, verificar e normalizar", "Strings 5 e 16 com corrente nula em 20/12/2026 06:00"),
    ("Verificar PV 12 e 13", "PV 12 e 13 com corrente nula em 20/12/2026 06:00"),
    ("STR 08 a 12", "STR 08 a 12 com corrente nula em 20/12/2026 06:00"),
    ("Strings 2 a 5 e 8", "Strings 2 a 5 e 8 com corrente nula em 20/12/2026 06:00"),
    ("Strings Ipv10, Ipv11 e Ipv12 com corrente nula", "Ipv10, Ipv11 e Ipv12 com corrente nula em 20/12/2026 06:00"),
])
def test_a_frase_da_ocorrencia_cita_todas(nota, frase):
    assert tn.observacao_ticket("Strings", nota, None, QUANDO) == frase


def test_a_linha_da_ocorrencia_leva_a_quantidade_certa():
    linha = tn.montar_linha("Strings", {"code": "XX-TST100-INVR1.1", "label": "Inversor 1.1"}, "TST100", QUANDO,
                            agora=QUANDO, nota="Strings 1, 2, 3 e 4 com corrente nula")
    assert linha["Quantidade de strings no afetadas"] == "4"
