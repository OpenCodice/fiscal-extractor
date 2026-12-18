"""Chiapas: la cita 'ARTÍCULO PRIMERO DE ESTE ORDENAMIENTO' a principio de
renglón no corta el articulado (Ley del Servicio Civil, 7), el rótulo abreviado
sin punto 'ART 57.-' (Código Civil) y la nota 'Párrafo tercero. Se Deroga' que
se queda en su artículo con la nota que la precede (Código de Organización del
Poder Judicial, 2)."""
import re

from extractor.estatales import chiapas
from extractor.parsers.articulado import _solo_articulado
from extractor.perfil import ESTATAL_BASE, Rasgo

_SERVICIO_CIVIL = """\
ARTICULO 7.- LOS TRABAJADORES EVENTUALES SON AQUELLOS QUE PRESTAN SU
SERVICIO EN FAVOR DE LOS PODERES E INSTITUCIONES MENCIONADAS EN EL
ARTÍCULO PRIMERO DE ESTE ORDENAMIENTO, YA SEA CUBRIENDO ALGÚN INTERINATO
O POR ALGUNO DE LOS SUPUESTOS QUE SEÑALA LA PRESENTE LEY, SIN QUE EL
TIEMPO DE DURACIÓN DE LA RELACIÓN LABORAL EXCEDA DE SEIS MESES.
(REFORMADO P.O. NUM. 030 DE FECHA 30 DE MAYO DE 2007)
ARTÍCULO 8.- SON TRABAJADORES INTERINOS, AQUELLOS QUE OCUPEN UNA PLAZA
VACANTE TEMPORALMENTE.
ARTÍCULO PRIMERO.- EL PRESENTE DECRETO ENTRARÁ EN VIGOR AL DÍA SIGUIENTE.
ARTÍCULO SEGUNDO.- SE DEROGAN TODAS LAS DISPOSICIONES.
"""


def test_cita_de_articulo_ordinal_no_corta_el_articulado():
    assert chiapas.PERFIL.lee(Rasgo.CITA_DE_ARTICULO_ORDINAL)
    texto = _solo_articulado(_SERVICIO_CIVIL, chiapas.PERFIL)
    assert "ARTÍCULO 8.- SON TRABAJADORES INTERINOS" in texto
    assert "ARTÍCULO PRIMERO DE ESTE ORDENAMIENTO" in texto
    # El artículo del decreto que sigue sí corta.
    assert "EL PRESENTE DECRETO" not in texto


def test_sin_el_rasgo_la_cita_corta_como_antes():
    assert not ESTATAL_BASE.lee(Rasgo.CITA_DE_ARTICULO_ORDINAL)
    texto = _solo_articulado(_SERVICIO_CIVIL, ESTATAL_BASE)
    assert "ARTÍCULO 8.-" not in texto
    assert "ARTÍCULO PRIMERO DE ESTE ORDENAMIENTO" not in texto


def test_rotulo_abreviado_sin_punto():
    pagina = ("ART. 56.- EL ESTADO GARANTIZARA EL DERECHO A LA IDENTIDAD.\n"
              "ART 57.- TIENEN LA OBLIGACIÓN DE DECLARAR EL NACIMIENTO EL PADRE\n"
              "ART 57 DE ESTE CODIGO.\n")
    salida = chiapas._rotulos_abreviados_con_letra([pagina])[0]
    assert "ARTÍCULO 57.- TIENEN LA OBLIGACIÓN" in salida
    # Sin '.-' no es rótulo.
    assert "ART 57 DE ESTE CODIGO." in salida


_ORGANIZACION = """\
La organización y funcionamiento del Tribunal Superior de Justicia y del Consejo de la
Judicatura, estarán regulados por las disposiciones del presente código.
Párrafo tercero. Se Deroga
(SE DEROGA MEDIANTE P.O. NÚMERO 119 DE FECHA 28 DE JULIO DE 2026)
Artículo 3. Los titulares de los órganos del Poder Judicial integrarán la Comisión."""


def test_parrafo_se_deroga_vuelve_tras_su_nota():
    """Tal como lo deja la lectura común de la nota previa seguida de un
    epígrafe: el paso devuelve el orden del PDF."""
    salida = chiapas._parrafo_se_deroga_tras_su_nota([_ORGANIZACION])[0]
    assert ("(SE DEROGA MEDIANTE P.O. NÚMERO 119 DE FECHA 28 DE JULIO DE 2026)\n"
            "Párrafo tercero. Se Deroga\nArtículo 3.") in salida
    # El párrafo derogado del texto (negrita, con punto) no se toca.
    otro = _ORGANIZACION.replace("Se Deroga\n", "Se deroga.\n")
    assert chiapas._parrafo_se_deroga_tras_su_nota([otro])[0] == otro


def test_parrafo_se_deroga_es_nota_solo_en_el_codigo_de_organizacion():
    copj = next(d for d in chiapas.LEYES
                if d.clave == "chiapas/codigo-de-organizacion-del-poder-judicial")
    assert re.search(copj.notas, "Párrafo tercero. Se Deroga")
    assert not re.search(copj.notas, "Párrafo tercero. Se deroga.")
    otras = [d for d in chiapas.LEYES if d.clave != copj.clave]
    assert not any(re.search(d.notas, "Párrafo tercero. Se Deroga") for d in otras)
