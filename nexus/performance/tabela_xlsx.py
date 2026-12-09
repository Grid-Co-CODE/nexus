"""A tabela da tela em Excel (09/12/2026, Levi, nas ETMs: "quero que essas tabelas sejam exportáveis para Excel [...] Ou que
dê para selecionar e já copiar para colar logo, que nem é na parte de coletas da performance").

A página manda o que a tabela mostra (`static/tabela-copiavel.js`): o cabeçalho e as linhas, cada célula já com o tipo que
ela leu do texto pt-BR. Aqui vira o .xlsx pelo openpyxl (o que o Excel abre sem reclamar): o número vai como número, com o
formato das casas que a tela mostrava; a data, como data; o resto, como texto. Tudo centralizado (Levi, 09/12/2026: "quero
tudo centralizado, cabeçalho e células"), o cabeçalho em negrito, congelado e com o filtro do Excel.

Célula que chega:
- None ou "" → vazia;
- texto → texto (o que começa por = + - @ fica texto: não vira fórmula no Excel de quem abre);
- {"n": número, "f": formato} → número; o formato só dos que a página monta (`FORMATO`);
- {"d": "AAAA-MM-DD"} → data dd/mm/aaaa.
Nada grava: o arquivo sai na resposta e não fica no servidor."""
import io
import re
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

LINHAS_MAX = 50_000
COLUNAS_MAX = 80
TEXTO_MAX = 2_000
# os formatos que a página monta do texto da tela: "6,40" → 0.00; "1.440" → #,##0; "+1,3%" → 0.0%
FORMATO = re.compile(r"^(#,##)?0(\.0{1,6})?%?$")
_FORMULA = ("=", "+", "-", "@")


def _nome(txt) -> str:
    """O nome do arquivo, sem o que o Windows recusa."""
    n = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", str(txt or "")).strip()
    n = re.sub(r"\s+", " ", n)[:120].strip(" .")
    return n or "Tabela"


def _aba(nome: str) -> str:
    """O nome da aba: até 31 caracteres, sem []:*?/\\ (a regra do Excel)."""
    return re.sub(r"\s+", " ", re.sub(r"[\[\]:*?/\\]+", " ", nome)).strip()[:31].strip() or "Tabela"


def _celula(c, onde: str):
    """(valor, formato ou None, é texto que pode virar fórmula)."""
    if c is None or c == "":
        return None, None, False
    if isinstance(c, str):
        return c[:TEXTO_MAX], None, c.startswith(_FORMULA)
    if isinstance(c, dict) and "n" in c:
        n, f = c.get("n"), c.get("f") or "General"
        if isinstance(n, bool) or not isinstance(n, (int, float)) or n != n or n in (float("inf"), float("-inf")):
            raise ValueError(f"{onde}: o número não é número.")
        if f != "General" and not FORMATO.match(str(f)):
            raise ValueError(f"{onde}: formato que a tela não monta.")
        return n, f, False
    if isinstance(c, dict) and "d" in c:
        try:
            return date.fromisoformat(str(c["d"])), "dd/mm/yyyy", False
        except ValueError:
            raise ValueError(f"{onde}: a data não é AAAA-MM-DD.") from None
    raise ValueError(f"{onde}: célula de tipo desconhecido.")


def montar(dados: dict) -> tuple[bytes, str]:
    """(o .xlsx, o nome do arquivo). ValueError com o motivo quando o pedido não é uma tabela."""
    if not isinstance(dados, dict):
        raise ValueError("Mande a tabela.")
    colunas, linhas = dados.get("colunas"), dados.get("linhas")
    if not isinstance(colunas, list) or not isinstance(linhas, list) or not all(isinstance(x, list) for x in linhas):
        raise ValueError("Mande o cabeçalho e as linhas da tabela.")
    if not linhas:
        raise ValueError("A tabela está vazia.")
    if len(linhas) > LINHAS_MAX or len(colunas) > COLUNAS_MAX or any(len(x) > COLUNAS_MAX for x in linhas):
        raise ValueError(f"A tabela passa do tamanho que esta saída monta ({LINHAS_MAX:,} linhas, {COLUNAS_MAX} colunas)."
                         .replace(",", "."))
    nome = _nome(dados.get("nome"))
    wb = Workbook()
    ws = wb.active
    ws.title = _aba(nome)
    centro = Alignment(horizontal="center", vertical="center")
    larg = {}
    for j, c in enumerate(colunas, 1):
        cel = ws.cell(row=1, column=j, value=str(c or "")[:TEXTO_MAX])
        cel.font, cel.alignment = Font(bold=True), centro
        cel.data_type = "s"
        larg[j] = len(str(c or ""))
    for i, linha in enumerate(linhas, 2):
        for j, c in enumerate(linha, 1):
            v, f, texto_perigoso = _celula(c, f"Linha {i - 1}, coluna {j}")
            cel = ws.cell(row=i, column=j, value=v)
            if texto_perigoso:
                cel.data_type = "s"
            if f:
                cel.number_format = f
            cel.alignment = centro
            if v is not None:
                larg[j] = max(larg.get(j, 0), 10 if f == "dd/mm/yyyy" else len(str(v)) + (2 if f else 0))
    for j, n in larg.items():
        ws.column_dimensions[get_column_letter(j)].width = min(max(n + 3, 9), 60)
    ws.freeze_panes = "A2"
    if colunas:
        ws.auto_filter.ref = f"A1:{get_column_letter(max(len(colunas), 1))}{len(linhas) + 1}"
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue(), nome + ".xlsx"
