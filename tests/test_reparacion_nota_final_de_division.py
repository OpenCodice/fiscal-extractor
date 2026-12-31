"""Oaxaca: la nota sin paréntesis que cierra una división entera ('Totalidad del
Libro Octavo …, reformado mediante decreto …') tras el último artículo, antes de
los transitorios, es de la estructura y no del artículo 182 (Ley Orgánica del
Poder Judicial)."""
import re

from extractor.estatales import oaxaca
from extractor.parsers.articulado import parse_texto

_TEXTO = """Artículo 181.
DEROGADO
Artículo 182.
DEROGADO
Totalidad del Libro Octavo DEL TRIBUNAL ESPECIALIZADO, reformado mediante decreto
número 1367, aprobado el 3 de diciembre del 2015 y publicado en el Periódico Oficial Extra del
31 de diciembre del 2015.
T R A N S I T O R I O S:
Artículo Primero.
La presente Ley entrará en vigor al día siguiente de su publicación en el Periódico Oficial del Gobierno
del Estado.
"""


def test_paso_quita_la_nota_final():
    t = oaxaca._sin_nota_final_de_division(
        "Artículo 182.\nDEROGADO\n" + "\n".join(_TEXTO.splitlines()[4:7]) + "\n")
    assert t.rstrip().endswith("DEROGADO")


def test_sin_decreto_y_fecha_no_es_nota():
    t = "Artículo 182.\nDEROGADO\nTotalidad del Libro Octavo se aplicará conforme a esta Ley.\n"
    assert oaxaca._sin_nota_final_de_division(t) == t


def test_a_media_ley_no_se_toca():
    t = ("Artículo 1.\nTotalidad del Libro Octavo, reformado mediante decreto número 1, "
         "publicado en el Periódico Oficial del 3 de diciembre del 2015.\nArtículo 2.\nTexto.\n")
    assert oaxaca._sin_nota_final_de_division(t) == t


def test_el_articulo_182_queda_solo_derogado():
    arts = parse_texto(_TEXTO, huecos=True, perfil=oaxaca.PERFIL, notas=re.compile(oaxaca.NOTAS),
                       estatal=True)
    ultimo = arts[-1]
    assert ultimo.numero == 182
    assert ultimo.cuerpo.strip().split("\n")[1:] == ["DEROGADO"]
