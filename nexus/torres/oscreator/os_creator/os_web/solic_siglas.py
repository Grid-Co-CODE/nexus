# os_creator/os_web/solic_siglas.py
"""As siglas e os apelidos do campo no Pedir com IA (Levi, 16/12/2026): "estação meteorológica o pessoal chama de ETM.
Inversor chamam de INV. Tracker, TRK e assim por diante. Transformador, aí chamam de trafo".

Duas pontas. A IA recebe a lista inteira nas instruções (`para_ia`) e, no pedido, as que a pessoa usou (`achadas`). O
Nexus põe a sigla por extenso (`expandir`) antes de casar o que a IA devolveu com o catálogo, porque o casamento é por
palavra: "INV 2.1" não tem a palavra "inversor" e não casava com o "Inversor 2.1".

`SIGLAS` são só os equipamentos que existem no catálogo do Fracttal (conferido em 16/12/2026 nos 26.620 ativos): a
sigla vira o nome do tipo, e o nome acha o ativo. Também colada ao número ("INV2.1", "TRK15"), com 1 ou 2 dígitos antes
do ponto: o código de usina tem 3 ("TPP100") e nunca é trocado, nem o código de ativo ("CPP100-INVR2.2", com hífen).
`SO_IA` vai só para a IA: o Nexus não troca no texto o que tem outro sentido ("MT" também é Mato Grosso).

Sigla nova: uma linha em `SIGLAS`, com as outras formas que o campo usa, e um caso no teste
`tests/test_oscreator_pedir_com_ia_siglas_16_12.py`."""
from __future__ import annotations
import re

# (como o campo escreve, por extenso, outras formas da mesma sigla)
SIGLAS = (
    ("ETM", "estação meteorológica", ("etms", "estm")),
    ("INV", "inversor", ("invs", "inver", "invr")),
    ("TRK", "tracker", ("trks", "tkr", "etkr")),
    ("trafo", "transformador", ("trafos", "trf", "trfr")),
    ("TC", "transformador de corrente", ("trtc",)),
    ("TP", "transformador de potencial", ("trtp",)),
    ("DJ", "disjuntor", ("disj",)),
    ("DJMT", "disjuntor de média tensão", ()),
    ("DINV", "disjuntor do inversor", ()),
    ("DTRF", "disjuntor do transformador", ()),
    ("CHSC", "chave seccionadora", ()),
    ("PRN", "piranômetro", ("piran",)),
    ("MOD", "módulo fotovoltaico", ("mods", "mfv")),
    ("CFTV", "câmeras de segurança", ()),
)
SO_IA = (("UFV", "usina fotovoltaica"), ("MT", "média tensão"), ("BT", "baixa tensão"))

_POR_FORMA = {f.lower(): (s, ext) for s, ext, outras in SIGLAS for f in (s, *outras)}
# a sigla inteira (sem letra, número ou hífen grudado antes; sem letra depois) ou colada a um número de 1 ou 2 dígitos
_RX = re.compile(r"(?<![\w-])(%s)(?:(?!\w)|(?=\d{1,2}(?:[.,]\d+)*(?!\w)))"
                 % "|".join(sorted(map(re.escape, _POR_FORMA), key=len, reverse=True)), re.I)


def expandir(texto) -> str:
    """O texto com as siglas do campo por extenso: "INV2.1" → "inversor 2.1"."""
    t = str(texto or "")

    def troca(m):
        ext = _POR_FORMA[m.group(1).lower()][1]
        return ext + " " if t[m.end():m.end() + 1].isdigit() else ext
    return _RX.sub(troca, t)


def achadas(texto) -> list:
    """[(sigla, por extenso)] das siglas que a pessoa usou, cada uma uma vez, na ordem do texto."""
    vistas, out = set(), []
    for m in _RX.finditer(str(texto or "")):
        s, ext = _POR_FORMA[m.group(1).lower()]
        if s not in vistas:
            vistas.add(s)
            out.append((s, ext))
    return out


def para_ia() -> str:
    """As linhas da lista que vão nas instruções da IA."""
    return "\n".join("- %s: %s" % (s, ext) for s, ext, _o in SIGLAS) + "\n" + \
        "\n".join("- %s: %s (conforme o contexto)" % (s, ext) for s, ext in SO_IA)
