"""Ley de Seguridad Pública de Yucatán: la nota de los artículos derogados 61 a
74 ('SE DEROGA *') va al pie de las págs. 29 y 30. En la 30 cae entre dos
fracciones del artículo 76, que sigue en la página siguiente: es pie de
página, no texto de ningún artículo."""
from extractor.estatales import yucatan
from extractor.parsers.articulado import limpiar_paginas

_PIE = "*Derogado por el Decreto No. 516 publicado en el D.O. el 31 de mayo de 2004"


def _lsp():
    return next(d for d in yucatan.LEYES if d.clave == "yucatan/ley-de-seguridad-publica")


def test_la_ley_declara_el_pie():
    assert _PIE in _lsp().titulos_encabezado


def test_el_pie_no_parte_las_fracciones():
    cabeza = ("LEY DE SEGURIDAD PÚBLICA DEL ESTADO DE YUCATÁN\n"
              "H. Congreso del Estado de Yucatán Última Reforma D.O.25 deJulio2013\n")
    paginas = [
        cabeza + "Artículo 74.- SE DEROGA *\n"
        "Artículo 76.- Los integrantes de los Comités de Ciudadanos de Seguridad Pública,\n"
        "deberán ser personas de reconocido prestigio y solvencia moral y además:\n"
        "II.- Residir en el Municipio durante el año inmediato anterior; y\n"
        f"{_PIE}\n30",
        cabeza + "III.- No haber sido condenado por la comisión de delitos intencionales.\n31",
    ]
    texto = limpiar_paginas(paginas, _lsp())
    assert "Derogado por el Decreto" not in texto
    assert "SE DEROGA *" in texto
    assert "III.- No haber sido condenado" in texto


def test_las_demas_leyes_de_yucatan_no_lo_quitan():
    otras = [d for d in yucatan.LEYES if d.clave != "yucatan/ley-de-seguridad-publica"]
    assert all(_PIE not in d.titulos_encabezado for d in otras)
