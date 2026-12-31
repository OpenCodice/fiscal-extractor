"""Oaxaca: el resto pegado al paréntesis de una nota (Código Civil), la cita
'del Artículo' partida antes de su número y el rótulo 'N BIS.-' sin la palabra
(Código de Procedimientos Penales)."""
import re

from extractor.estatales import oaxaca

NOTA = ("(Derogado mediante decreto número 2831, aprobado por la LXIV Legislatura el 22 de "
        "octubre del 2021 y publicado en el Periódico Oficial número 49 Décimo Primera sección "
        "de fecha 4 de diciembre del 2021)")


def test_resto_tras_nota_vuelve_a_su_renglon():
    for resto in ("..", "r.", ")", ":", "s."):
        texto = f"Artículo 512.- Se deroga.\n{NOTA}\n{resto}\nArtículo 513.- Se deroga."
        salida = oaxaca._resto_tras_nota(texto)
        assert salida == f"Artículo 512.- Se deroga.\n{NOTA}{resto}\nArtículo 513.- Se deroga."
        assert re.fullmatch(oaxaca.NOTAS, NOTA + resto)


def test_resto_tras_nota_antes_de_un_encabezado():
    texto = f"Artículo 1467.- Se deroga.\n{NOTA}\nr.\nCAPITULO VI\nDel testamento marítimo."
    assert oaxaca._resto_tras_nota(texto).startswith(f"Artículo 1467.- Se deroga.\n{NOTA}r.\nCAPITULO VI")


def test_resto_tras_nota_no_toca_texto():
    # Un inciso o un renglón de texto tras la nota no es un resto.
    texto = f"{NOTA}\na) El texto del inciso;\nArtículo 2.- Algo."
    assert oaxaca._resto_tras_nota(texto) == texto
    texto = f"{NOTA}\nr.\nde la ley anterior."
    assert oaxaca._resto_tras_nota(texto) == texto
    # El punto solo y el '.' tras otro paréntesis no son resto de la nota.
    assert not re.fullmatch(oaxaca.NOTAS, NOTA + ").")


def test_cita_de_articulo_partida():
    texto = ("Art. 123.- Los Jurados estarán impedidos para conocer en los mismos términos del Artículo\n"
             "120. Además podrán excusarse voluntariamente:")
    assert oaxaca._cita_de_articulo_partida(texto) == (
        "Art. 123.- Los Jurados estarán impedidos para conocer en los mismos términos del Artículo "
        "120. Además podrán excusarse voluntariamente:")
    # El rótulo de un artículo no es una cita.
    assert oaxaca._cita_de_articulo_partida("Artículo\n12.- Algo") == "Artículo\n12.- Algo"


def test_rotulo_bis_sin_palabra():
    texto = ("Artículo 61.- Texto final.\n"
             "61 BIS.- Las instituciones del sistema público de salud deberán contar con el personal no\n"
             "objetor de conciencia de manera que la mujer que solicite un aborto legal, tenga garantizado\n"
             "este servicio.\n"
             "62 BIS.- El Ministerio Público resolverá lo procedente, en un término de setenta y dos horas, a")
    salida = oaxaca._rotulo_sin_palabra(texto)
    assert "\nArtículo 61 BIS.- Las instituciones" in salida
    assert "\nArtículo 62 BIS.- El Ministerio" in salida
    # A media oración no es rótulo.
    texto = "lo dispuesto en el artículo\n61 BIS.- de esta ley"
    assert oaxaca._rotulo_sin_palabra(texto) == texto
