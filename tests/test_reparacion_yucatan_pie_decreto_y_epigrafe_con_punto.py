"""Reparación de Yucatán: pies de página y un epígrafe con punto.

- Ley de Salud: los artículos derogados por el Decreto 789 ('Artículo 26.- Se
  Deroga. *') llevan la nota del asterisco en el pie de su página, sobre el
  número de página. Es pie de página: no puede quedar como párrafo ni partir la
  oración que sigue en la página siguiente (arts. 28-A, 39, 100, 183, 289).
- Ley Orgánica del Poder Judicial: 'Carrera Judicial.' con su nota 'Epígrafe
  reformado DO 28-08-2025' debajo y el 'Artículo 115.-' después es el epígrafe
  del 115, no el final del 114 (pág. 109).

Sin PDF: los renglones son los del texto del PDF.
"""
import re

from extractor.estatales import yucatan
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE, limpiar_paginas, parse_texto
from extractor.perfil import ESTATAL_BASE, Rasgo

_PIE = ("* Todos los artículos se derogan de conformidad en el Decreto No. 789 publicado "
        "en el Diario Oficial del Estado de fecha 9-Jul-2007")
_CABEZA = ("LEY DE SALUD DEL ESTADO DE YUCATÁN\n"
           "H. Congreso del Estado de Yucatán Última Reforma D.O. 07-julio-2026\n")


def _ley(clave):
    return next(d for d in yucatan.LEYES if d.clave == clave)


def test_la_ley_de_salud_declara_sus_pies():
    pies = _ley("yucatan/ley-de-salud").titulos_encabezado
    assert _PIE in pies
    assert ("* De conformidad con lo dispuesto en el Decreto No. 789 publicado en el Diario "
            "Oficial de fecha 9 de julio de 2007") in pies


def test_el_pie_no_parte_la_oracion():
    paginas = [
        _CABEZA + "Artículo 287.- Se Deroga. *\n"
        "Artículo 289.- Son competentes para ordenar y ejecutar medidas de seguridad en la\n"
        f"{_PIE}\n117",
        _CABEZA + "materia, las Autoridades Sanitarias del Estado, en el ámbito de sus competencias.\n118",
    ]
    texto = limpiar_paginas(paginas, _ley("yucatan/ley-de-salud"))
    assert "Decreto No. 789" not in texto
    assert "Se Deroga. *" in texto


def test_las_demas_leyes_de_yucatan_no_lo_quitan():
    otras = [d for d in yucatan.LEYES if d.clave != "yucatan/ley-de-salud"]
    assert all(_PIE not in d.titulos_encabezado for d in otras)


NOTAS = re.compile(yucatan.NOTAS)
CUERPO = ("El órgano competente resolverá lo conducente conforme a las disposiciones "
          "aplicables de esta ley y su reglamento.")

LINEAS = [f"Artículo {k}.- {CUERPO}" for k in range(1, 114)] + [
    "Artículo 114.- En los casos en que la investigación, se presuma peligro o riesgo para",
    "el órgano judicial, de forma excepcional, resguardar la identidad de las personas",
    "juzgadoras, conforme al procedimiento que establezca la ley.",
    "Artículo reformado DO 28-08-2025",
    "Carrera Judicial.",
    "Epígrafe reformado DO 28-08-2025",
    "Artículo 115.- El Órgano de Administración del Poder Judicial será responsable de la",
    "administración de la carrera judicial y administrativa del Poder Judicial.",
    "Artículo reformado DO 28-08-2025",
    "Artículo 116.- " + CUERPO,
]


def _parsear(perfil):
    return {u.clave: u for u in parse_texto("\n".join(LINEAS), perfil=perfil, notas=NOTAS,
                                            epigrafe_max=80)}


def test_epigrafe_con_punto_y_su_nota_es_del_articulo_siguiente():
    u = _parsear(yucatan.PERFIL)
    assert "Carrera Judicial." not in u["114"].cuerpo
    assert "Epígrafe reformado" not in u["114"].cuerpo
    assert u["115"].epigrafe == "Carrera Judicial."
    assert ARTICULO_ESTATAL_RE.sub("", u["115"].cuerpo, count=1).strip().startswith("El Órgano")


def test_solo_yucatan_lee_el_rasgo():
    assert yucatan.PERFIL.lee(Rasgo.EPIGRAFE_CON_PUNTO_ANTES_DE_SU_NOTA)
    assert not ESTATAL_BASE.lee(Rasgo.EPIGRAFE_CON_PUNTO_ANTES_DE_SU_NOTA)


def test_oracion_con_punto_sin_nota_de_epigrafe_sigue_en_el_articulo():
    lineas = [ln if ln != "Epígrafe reformado DO 28-08-2025" else "Párrafo adicionado DO 28-08-2025"
              for ln in LINEAS]
    u = {x.clave: x for x in parse_texto("\n".join(lineas), perfil=yucatan.PERFIL, notas=NOTAS,
                                         epigrafe_max=80)}
    assert u["115"].epigrafe != "Carrera Judicial."
