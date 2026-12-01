"""A chuva agora no ponto de uma usina, pelo radar que o Mapa de equipe já mostra (01/12/2026, o painel da usina).

O Levi pediu, no redesenho de 26/11/2026, o painel da usina na visão Usinas com "a chuva no local"; em 01/12/2026 ele
escolheu a régua (por pergunta, "Padrão, raio 5 km"): o MAIOR eco do radar a até 5 km da usina (o mesmo raio dos focos de
queimada do Clima e risco), no último quadro, em dBZ: abaixo de 20 sem chuva; 20 a 29 fraca; 30 a 39 moderada; 40 a 49
forte; 50 ou mais muito forte.

De onde vem: os blocos PNG da RainViewer que o Nexus já busca e repassa ao mapa (`equipe_tela.equipe_radar_bloco`, a cópia
de 15 min). A cor de cada pixel vira dBZ pela tabela pública da RainViewer
(https://www.rainviewer.com/files/rainviewer_api_colors_table.csv, a coluna "Universal Blue", em `radar_cores.csv`).
Medido em 01/12/2026: a API pública ignora o esquema de cor pedido e devolve sempre o Universal Blue, e 100% dos pixels de
um bloco com chuva casaram com a tabela. O bloco é o do zoom 7 (o máximo do radar), ~1,1 km por pixel no Brasil.

Sem dado não se inventa: a cor que não está na tabela (o radar que mudou de cores) é erro (`ValueError`), nunca "sem
chuva"; o bloco que falta é `KeyError`. Puro: quem chama busca os blocos."""
import csv
import io
import math
from pathlib import Path

from PIL import Image

from nexus.campo.equipe.deslocamentos import haversine_km

ZOOM = 7                        # o máximo do radar da RainViewer (o mapa também para nele)
RAIO_CHUVA_KM = 5.0             # Levi, 01/12/2026: o raio dos focos de queimada
# a régua (Levi, 01/12/2026): (a partir de quantos dBZ, o texto, o tom do semáforo), do mais forte ao mais fraco
REGUA = ((50, "Muito forte", "critico"), (40, "Forte", "alerta"), (30, "Moderada", "info"), (20, "Fraca", "info"))
SEM_CHUVA = ("Sem chuva", "ok")
_CIRCUNFERENCIA_KM = 40075.016686          # a do Equador, a da projeção dos blocos (Web Mercator)


class CorForaDaTabela(ValueError):
    """O pixel com eco numa cor que a tabela não tem: o radar mudou de cores, e a leitura não confere."""


def _tabela() -> dict:
    """{(r, g, b, a): dBZ}, a chuva e a neve; a cor que aparece em mais de um dBZ fica com o maior (a leitura que
    não subestima)."""
    out = {}
    with open(Path(__file__).with_name("radar_cores.csv"), encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            for col in ("chuva", "neve"):
                h = linha[col].lstrip("#")
                cor = tuple(int(h[k:k + 2], 16) for k in (0, 2, 4, 6))
                if cor[3]:
                    out[cor] = max(out.get(cor, -999), int(linha["dbz"]))
    return out


DBZ_DA_COR = _tabela()


def pixel_global(lat: float, lon: float, z: int = ZOOM) -> tuple[float, float]:
    """O pixel do ponto no mundo inteiro do zoom `z` (o bloco é o pixel // 256)."""
    n = 256 * 2 ** z
    la = math.radians(lat)
    return (lon + 180) / 360 * n, (1 - math.log(math.tan(la) + 1 / math.cos(la)) / math.pi) / 2 * n


def _latlon(gx: float, gy: float, z: int = ZOOM) -> tuple[float, float]:
    n = 256 * 2 ** z
    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * gy / n)))), gx / n * 360 - 180


def km_do_pixel(lat: float, z: int = ZOOM) -> float:
    return _CIRCUNFERENCIA_KM * math.cos(math.radians(lat)) / (256 * 2 ** z)


def _caixa(lat, lon, raio_km, z):
    gx, gy = pixel_global(lat, lon, z)
    r = raio_km / km_do_pixel(lat, z) + 1                    # um pixel de folga: a conta fina é a da distância
    return gx - r, gy - r, gx + r, gy + r


def blocos_do_raio(lat: float, lon: float, raio_km: float = RAIO_CHUVA_KM, z: int = ZOOM) -> list[tuple[int, int]]:
    """Os blocos (x, y) que o círculo do raio toca: perto da borda, também o vizinho."""
    x0, y0, x1, y1 = _caixa(lat, lon, raio_km, z)
    return [(bx, by) for bx in range(int(x0) // 256, int(x1) // 256 + 1) for by in range(int(y0) // 256, int(y1) // 256 + 1)]


def maior_dbz(blocos: dict, lat: float, lon: float, raio_km: float = RAIO_CHUVA_KM, z: int = ZOOM) -> int | None:
    """O maior dBZ a até `raio_km` do ponto; None = nenhum eco no raio. `blocos` = {(x, y): os bytes do PNG}."""
    x0, y0, x1, y1 = _caixa(lat, lon, raio_km, z)
    maior = None
    for bx, by in blocos_do_raio(lat, lon, raio_km, z):
        img = Image.open(io.BytesIO(blocos[(bx, by)])).convert("RGBA")
        px = img.load()
        for gx in range(max(int(x0), bx * 256), min(int(x1), bx * 256 + 255) + 1):
            for gy in range(max(int(y0), by * 256), min(int(y1), by * 256 + 255) + 1):
                cor = px[gx - bx * 256, gy - by * 256]
                if not cor[3]:
                    continue
                if haversine_km(lat, lon, *_latlon(gx + 0.5, gy + 0.5, z)) > raio_km:
                    continue
                if cor not in DBZ_DA_COR:
                    raise CorForaDaTabela(f"cor {cor} fora da tabela")
                d = DBZ_DA_COR[cor]
                maior = d if maior is None else max(maior, d)
    return maior


def regua(dbz: int | None) -> dict:
    """{"texto", "tom", "dbz"} pela régua do Levi."""
    for minimo, texto, tom in REGUA:
        if dbz is not None and dbz >= minimo:
            return {"texto": texto, "tom": tom, "dbz": dbz}
    return {"texto": SEM_CHUVA[0], "tom": SEM_CHUVA[1], "dbz": dbz}
