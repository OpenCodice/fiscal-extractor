"""Chiapas: notas de reforma con erratas de la fuente (sin red ni PDF).

- '(S deroga mediante …)': errata por 'Se deroga' (Ley de Fiscalización y
  Rendición de Cuentas, antes del art. 21).
- 'Reforma publicada mediante p.o. num. 101 …)': sin paréntesis de apertura y en
  minúsculas (misma ley, antes de los arts. 50 y 60).
- '( SE DEROGA MEDIANTE …)': un espacio tras el paréntesis (Ley de
  Transparencia, art. 19, antes de la fracción IX).
"""
import re

from extractor.estatales import chiapas

NUEVAS = [
    "(S deroga mediante p.o. num. 101 de fecha 04 de Mayo de 2020)",
    "Reforma publicada mediante p.o. num. 101 de fecha 04 de Mayo de 2020)",
    "( SE DEROGA MEDIANTE P.O. NUM. 113 DE FECHA 17 DE JUNIO DEL 2026)",
]
NORMALES = [
    "Artículo 21. Se Deroga",
    "Se Deroga",
    "La reforma publicada mediante el decreto respectivo entrará en vigor.",
    "Reforma publicada mediante p.o. num. 101 de fecha 04 de Mayo de 2020",
    "( véase el artículo 5)",
    "(Sin perjuicio de lo anterior)",
]


def test_notas_con_errata_son_notas_previas():
    previas = re.compile(chiapas.NOTAS_PREVIAS)
    notas = re.compile(chiapas.NOTAS)
    for s in NUEVAS:
        assert previas.match(s), s
        assert notas.match(s), s


def test_texto_normal_no_es_nota():
    previas = re.compile(chiapas.NOTAS_PREVIAS)
    notas = re.compile(chiapas.NOTAS)
    for s in NORMALES:
        assert not previas.match(s), s
        assert not notas.match(s), s


INVALIDEZ = ("(EL 14 DE JULIO DE 2026, EL PLENO DE LA SUPREMA CORTE DE JUSTICIA DE LA NACIÓN, "
             "EN EL RESOLUTIVO SEGUNDO DE LA SENTENCIA DICTADA EN RELACIÓN A LA ACCIÓN DE "
             "INCONSTITUCIONALIDAD 171/2024, … DECLARÓ LA INVALIDEZ DE LA PORCION NORMATIVA TACHADA)")


def _ley(clave):
    return next(d for d in chiapas.LEYES if d.clave == clave)


def test_nota_de_invalidez_solo_donde_el_pdf_la_pone_en_cursiva():
    # En estas dos leyes el PDF la compone en redonda o negrita: es un párrafo.
    for clave in ("chiapas/ley-de-desarrollo-constitucional-del-congreso",
                  "chiapas/ley-de-instituciones-y-procedimientos-electorales"):
        d = _ley(clave)
        assert not re.match(d.notas, INVALIDEZ), clave
        assert re.match(d.notas, "(S deroga mediante p.o. num. 101 de fecha 04 de Mayo de 2020)")
    # En la del Tribunal de Justicia Administrativa, en cursiva como sus notas de reforma.
    d = _ley("chiapas/ley-organica-del-tribunal-de-justicia-administrativa")
    assert re.match(d.notas, INVALIDEZ)
