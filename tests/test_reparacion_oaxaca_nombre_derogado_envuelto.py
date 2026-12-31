"""Oaxaca (Código Civil): encabezados que quedaban como último párrafo del
artículo derogado anterior.

- El nombre derogado de un capítulo que envuelve en dos o tres renglones y solo
  el último lleva '. Se deroga.' ('CAPITULO V' / 'De la tutela legítima de los
  menores abandonados' / 'y de los acogidos por alguna persona, o depositados' /
  'en establecimientos de beneficencia. Se deroga.'): el último renglón se
  quedaba en el artículo 506 (también 517 y 1272, este con la nota del
  capítulo debajo).
- 'Parte Primera.' en caja normal y con punto bajo el nombre de su Libro
  ('LIBRO CUARTO' / 'DE LAS OBLIGACIONES' / 'Parte Primera.'): se quedaba en el
  artículo 1672.
"""
import re

from extractor.estatales import oaxaca
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto

NOTAS = re.compile(oaxaca.NOTAS)

_NOTA = ("(Derogado mediante decreto número 2831, aprobado por la LXIV Legislatura el 22 de octubre del 2021 y\n"
         "publicado en el Periódico Oficial número 49 Décimo Primera sección de fecha 4 de diciembre del 2021).")


def _parse(texto, start):
    return parse_texto(texto, start=start, notas=NOTAS, perfil=oaxaca.PERFIL,
                       epigrafe_max=EPIGRAFE_MAX_ESTATAL)


TRES_RENGLONES = f"""Artículo 506.- Se deroga.
{_NOTA}
CAPITULO V
De la tutela legítima de los menores abandonados
y de los acogidos por alguna persona, o depositados
en establecimientos de beneficencia. Se deroga.
Artículo 507.- Se deroga.
{_NOTA}
"""

DOS_RENGLONES_CON_NOTA = f"""Artículo 1272.- Se deroga.
{_NOTA[:-1]}
CAPITULO V
De los bienes de que se puede disponer por testamento
y de los testamentos inoficiosos. Se deroga.
{_NOTA[:-1]}
Artículo 1273.- Se deroga.
{_NOTA}
"""

PARTE = f"""Artículo 1672.- Se deroga.
{_NOTA}
LIBRO CUARTO
DE LAS OBLIGACIONES
Parte Primera.
De las obligaciones en general
TITULO PRIMERO
Fuentes de las obligaciones
CAPITULO I
Contratos
Artículo 1673.- Convenio es el acuerdo de dos o más personas para crear, transferir, modificar o
extinguir obligaciones.
"""


def test_nombre_derogado_en_tres_renglones():
    u506, u507 = _parse(TRES_RENGLONES, 506)
    assert "beneficencia" not in u506.cuerpo
    assert u506.cuerpo.rstrip().endswith("4 de diciembre del 2021).")
    assert u507.capitulo.endswith("depositados en establecimientos de beneficencia. Se deroga.")


def test_nombre_derogado_en_dos_renglones_con_su_nota():
    u1272, u1273 = _parse(DOS_RENGLONES_CON_NOTA, 1272)
    assert "inoficiosos" not in u1272.cuerpo
    assert u1273.capitulo.endswith("y de los testamentos inoficiosos. Se deroga.")


def test_parte_en_caja_normal_con_punto_bajo_su_libro():
    u1672, u1673 = _parse(PARTE, 1672)
    assert "Parte Primera" not in u1672.cuerpo
    assert "obligaciones en general" not in u1672.cuerpo
    assert "Convenio es el acuerdo" in u1673.cuerpo
    assert u1672.cuerpo.rstrip().endswith("4 de diciembre del 2021).")


def test_parte_con_punto_tras_prosa_sigue_igual():
    # Tras un renglón que no es el nombre en mayúsculas de su Libro, no se toca.
    texto = "Artículo 1.- Lo dispuesto en la\nParte Primera.\nArtículo 2.- Otro.\n"
    assert oaxaca._rotulo_sin_punto(texto) == texto
