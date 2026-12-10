"""Puebla: un signo suelto en su renglón tras la llamada de una nota al pie.

En el Código de Procedimientos Civiles (art. 728, fracción I) el PDF imprime
'…del artículo 722 de esta' / 'Ley; 113' / ';': el ';' es el remate del renglón
de la llamada. Antes la nota iba entre los dos y el ';' quedaba como párrafo
propio, sin el texto de su fracción."""
from extractor.estatales.puebla import _nota_tras_su_llamada, _por_renglones


def _mover(paginas):
    return [p.split("\n") for p in _por_renglones(_nota_tras_su_llamada)(paginas)]


def test_signo_suelto_sigue_en_el_renglon_de_la_llamada():
    paginas = [
        "Artículo 728\n"
        "Si del dictamen pericial resultare comprobada la denuncia, el Juez dictará las\n"
        "medidas siguientes:\n"
        "I. Nombrará tutor y curador interinos, sin que pueda ser nombrado\n"
        "para ninguno de esos cargos la persona que pidió la interdicción;",
        "salvo el caso de lo dispuesto en la fracción VII del artículo 722 de esta\n"
        "Ley; 113\n"
        ";\n"
        "II. Exigirá al tutor interino si hubiere de administrar bienes, la\n"
        "caución correspondiente;\n"
        "113 Fracción reformada el 25/nov/2015.",
    ]
    salida = _mover(paginas)[1]
    assert salida == [
        "salvo el caso de lo dispuesto en la fracción VII del artículo 722 de esta",
        "Ley; ;",
        "113 Fracción reformada el 25/nov/2015.",
        "II. Exigirá al tutor interino si hubiere de administrar bienes, la",
        "caución correspondiente;",
    ]


def test_sin_signo_suelto_la_nota_va_tras_su_llamada():
    paginas = [
        "Artículo 72\n"
        "El delito de defraudación fiscal se sancionará:\n"
        "I. Con prisión de seis meses a tres años; y. 3\n"
        "II. Con prisión de tres a cinco años. 4\n"
        "Artículo 73\n"
        "Comete el delito quien sin derecho los altere.\n"
        "3 Fracción reformada el 16/ene/2017.\n"
        "4 Fracción reformada el 16/ene/2017."
    ]
    assert _mover(paginas)[0] == [
        "Artículo 72",
        "El delito de defraudación fiscal se sancionará:",
        "I. Con prisión de seis meses a tres años; y.",
        "3 Fracción reformada el 16/ene/2017.",
        "II. Con prisión de tres a cinco años.",
        "4 Fracción reformada el 16/ene/2017.",
        "Artículo 73",
        "Comete el delito quien sin derecho los altere.",
    ]
