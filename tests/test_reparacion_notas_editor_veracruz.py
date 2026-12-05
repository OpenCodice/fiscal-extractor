"""Código Penal de Veracruz: notas del editor con remisión final entre
paréntesis, nota de reforma sin paréntesis de cierre, la fecha de la Gaceta
con el asterisco suelto antes de un capítulo y el ordinal «Septendecim»."""
import re

from extractor.estatales import veracruz as ver
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE


def test_nota_del_editor_que_cierra_con_remision_queda_en_un_renglon():
    texto = (
        "b) Secuestro, previsto en los artículos 163 al 167;*\n"
        "*Nota de Editor: El Tribunal Pleno de la Suprema Corte de Justicia de la Nación declaró la invalidez del artículo 42,\n"
        "párrafo segundo, fracción I, inciso b), del Código Penal para el Estado Libre y Soberano de Veracruz de Ignacio de la\n"
        "acumulada 17/2018, notificada al Poder Legislativo del Estado de Veracruz de Ignacio de la Llave el 9 de octubre de\n"
        "2019 para los efectos del resolutivo cuarto de la Sentencia. (Ver parte final de este documento en la sección de\n"
        "registro de reformas y modificaciones.)\n"
        "c) Corrupción de niñas, niños, adolescentes o de personas que no tienen capacidad para comprender el\n")
    lineas = ver._nota_del_editor_en_un_renglon(texto).split("\n")
    assert lineas[1].startswith("*Nota de Editor:")
    assert lineas[1].endswith("registro de reformas y modificaciones.)")
    assert lineas[2].startswith("c) Corrupción")
    assert re.search(ver.NOTAS, lineas[1], re.M)


def test_nota_del_editor_sin_cierre_no_se_junta():
    texto = ("*Nota de Editor: algo sin cerrar (Ver parte\n"
             "de este documento)\n"
             "Artículo 5. Texto.\n")
    assert ver._nota_del_editor_en_un_renglon(texto) == texto


def test_nota_de_reforma_sin_parentesis_de_cierre_es_nota_previa():
    previas = re.compile(ver.NOTAS_PREVIAS)
    assert previas.match("(REFORMADO, G.O. 11 DE MARZO DE 2021")
    assert previas.match("(DECLARADO INVALIDO POR SENTENCIA DE LA SCJN*)")
    assert not previas.match("(REFORMADO, G.O. 11 DE MARZO DE 2021 y otras cosas")


def test_fecha_de_la_gaceta_con_asterisco_suelto_antes_de_capitulo():
    texto = ("que originalmente estaban reservados o destinados por disposición de ley.\n"
             "(G.O. 27 DE SEPTIEMBRE DE 2018)\n"
             "*\n"
             "CAPÍTULO II TER\n")
    salida = ver._asterisco_suelto_tras_nota(texto)
    assert "(G.O. 27 DE SEPTIEMBRE DE 2018) *\nCAPÍTULO II TER" in salida
    assert re.compile(ver.NOTAS_PREVIAS).match("(G.O. 27 DE SEPTIEMBRE DE 2018) *")
    # Sin el asterisco no se toca.
    assert ver._asterisco_suelto_tras_nota("(G.O. 27 DE SEPTIEMBRE DE 2018)\nTexto\n") == \
        "(G.O. 27 DE SEPTIEMBRE DE 2018)\nTexto\n"


def test_ordinal_septendecim():
    m = ARTICULO_ESTATAL_RE.match(
        "Artículo 190 Septendecim. Para los efectos de las disposiciones señaladas en este Capítulo")
    assert m and m.group(1) == "190" and m.group(4).lower() == "septendecim"
