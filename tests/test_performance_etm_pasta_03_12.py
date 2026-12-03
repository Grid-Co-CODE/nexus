"""A regra da ETM mora em nexus/performance/etm/ (03/12/2026): a trava de pasta da Engenharia
(.github/workflows/pasta-da-area.yml) barrava cada mudanca da ETM, que e da Performance."""
import importlib
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

_MODULOS = r"(engenharia\.etm|etm_marcas|etm_historico|etm_conferencia|etm_comentarios)"
# "from x.engenharia.etm import", "import etm_marcas": o caminho velho em forma absoluta
_IMPORTA = re.compile(r"(?m)^\s*(from|import)\s+[\w.]*\b" + _MODULOS + r"\b")
# "from . import etm_marcas", "from ...engenharia import (a, etm, b)": as formas relativas, inclusive em varias linhas
_RELATIVO = re.compile(r"(?ms)^\s*from\s+(\.+)(\w*)\s+import\s+(?:\(([^)]*)\)|([^\n(]*))")
_NOMES_VELHOS = {"etm", "etm_marcas", "etm_historico", "etm_conferencia", "etm_comentarios"}
# o alvo de um monkeypatch ou de um importlib escrito como texto
_STRING = re.compile(r"""["']nexus\.(engenharia\.etm|performance\.etm_)""")


def _velho(texto):
    if _IMPORTA.search(texto) or _STRING.search(texto):
        return True
    for m in _RELATIVO.finditer(texto):
        alvo = m.group(2)
        corpo = re.sub(r"#[^\n]*", "", m.group(3) or m.group(4) or "")
        nomes = {n.split(" as ")[0].strip() for n in corpo.replace("\n", " ").split(",")}
        # "from ..performance import etm" e o pacote novo (valido): la so os etm_* sao o caminho velho
        velhos = _NOMES_VELHOS - {"etm"} if alvo == "performance" else _NOMES_VELHOS
        if alvo in ("", "engenharia", "performance") and nomes & velhos:
            return True
    return False


def test_a_regra_da_etm_mora_na_performance():
    assert not list((RAIZ / "nexus" / "engenharia").glob("etm*.py"))
    assert not list((RAIZ / "nexus" / "performance").glob("etm_*.py"))
    for m in ("leitura", "marcas", "historico", "conferencia", "comentarios"):
        importlib.import_module(f"nexus.performance.etm.{m}")


def test_ninguem_importa_o_caminho_velho():
    achados = []
    for pasta in ("nexus", "tests", "ferramentas"):
        for p in (RAIZ / pasta).rglob("*.py"):
            if p.name == Path(__file__).name:
                continue
            if _velho(p.read_text(encoding="utf-8")):
                achados.append(str(p.relative_to(RAIZ)))
    assert not achados, achados
