"""Reparación de Yucatán: tres defectos de la revisión completa.

- Ley de los Trabajadores al Servicio del Estado 146 y 180: en una ley sin
  epígrafes, el resto del rótulo con guion ('Artículo 146.- Presentada la
  demanda la Magistrada o Magistrado' / 'Presidente del Tribunal…') se tomaba
  como epígrafe suelto y el artículo perdía sus primeras palabras.
- Ley de Asentamientos Humanos 220: el artículo del decreto de expedición en
  minúsculas ('Artículo segundo. Se expide la Ley de Procuración…') quedaba
  como último párrafo del último artículo.
- Ley de Responsabilidades Administrativas 16: la fracción IV cierra sin
  puntuación ('…para que entre en vigor') y la V ('V. La posibilidad…') quedaba
  pegada a ella.

Sin PDF: los renglones son los del texto del PDF (o sus páginas, con posición).
"""
import re

from extractor.estatales import cdmx, yucatan
from extractor.parsers.articulado import (ARTICULO_ESTATAL_RE, _solo_articulado,
                                          cortes_geometricos, parse_texto)
from extractor.perfil import ESTATAL_BASE, HEREDADOS, Rasgo

NOTAS = re.compile(yucatan.NOTAS)
CUERPO = ("La autoridad competente resolverá lo conducente conforme a las disposiciones "
          "aplicables de esta ley y su reglamento.")


def parsear(texto, perfil=yucatan.PERFIL):
    return {u.clave: (" ".join(ARTICULO_ESTATAL_RE.sub("", u.cuerpo, count=1).split()), u.epigrafe)
            for u in parse_texto(texto, perfil=perfil, notas=NOTAS, epigrafe_max=80)}


def test_rotulo_con_guion_no_lleva_epigrafe_suelto():
    lineas = []
    for k in range(1, 15):
        if k == 6:
            lineas += ["Artículo 6.- Presentada la demanda la Magistrada o Magistrado",
                       "Presidente del Tribunal de los Trabajadores al Servicio del Estado y de los",
                       "Municipios turnará el expediente a la Magistrada o Magistrado ponente."]
        elif k == 9:
            lineas += ["Artículo 9.- Las personas integrantes de la Comisión de Conflictos",
                       "Laborales del Poder Judicial del Estado deberán reunir los requisitos siguientes:",
                       "I.- Estar en pleno goce de sus derechos civiles y políticos; y",
                       "II.- Ser persona trabajadora del Poder Judicial."]
        else:
            lineas.append(f"Artículo {k}.- {CUERPO}")
    u = parsear("\n".join(lineas))
    assert u["006"][0].startswith("Presentada la demanda la Magistrada o Magistrado Presidente")
    assert u["006"][1] == ""
    assert u["009"][0].startswith("Las personas integrantes de la Comisión de Conflictos Laborales")
    assert u["009"][1] == ""


def test_rotulo_con_punto_si_lleva_epigrafe_suelto():
    # 'Artículo 14 Bis. Órgano de control interno' (LIPE) sigue siendo epígrafe.
    lineas = [f"Artículo {k}. {CUERPO}" for k in range(1, 15)]
    lineas += ["Artículo 14 Bis. Órgano de control interno",
               "El órgano de control interno del tribunal se encargará de promover."]
    u = parsear("\n".join(lineas))
    assert u["014-bis"][1] == "Órgano de control interno"


DECRETO = "\n".join([
    "Artículo 1. Objeto",
    "Esta ley es de orden público.",
    "Artículo 220. Procedimiento y forma del recurso de revisión",
    "El procedimiento y la forma para interponer el recurso de revisión se sujetará a lo",
    "dispuesto en la Ley de Actos y Procedimientos Administrativos del Estado de",
    "Yucatán.",
    "Artículo segundo. Se expide la Ley de Procuración de Justicia Ambiental y Urbana",
    "del Estado de Yucatán, para quedar como sigue:",
    "",
])


def test_articulo_de_decreto_en_minusculas_cierra_el_articulado():
    texto = _solo_articulado(DECRETO, yucatan.PERFIL)
    assert "Se expide" not in texto
    assert texto.rstrip().endswith("Yucatán.")
    # Sin el rasgo, el renglón del decreto se queda.
    assert "Se expide" in _solo_articulado(DECRETO, ESTATAL_BASE)


MARGEN = 560.0
PASO = 20.7
IZQ = 99.3


def renglon(texto, top, x0=IZQ, x1=MARGEN, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": MARGEN,
            "palabra": palabra, "justificada": True}


def cortes(p, perfil):
    texto = "\n".join(r["texto"] for r in p)
    return cortes_geometricos([p], texto, PASO, perfil)


def pagina(final, siguiente, abre="IV. El medio en que se difundirá y hará conocimiento de la sociedad el Código"):
    relleno = [renglon(f"relleno {k} que llega al margen derecho de la página", 50.0 + k * PASO)
               for k in range(6)]
    return relleno + [
        renglon(abre, 200.0),
        renglon("de Ética, independientemente de la obligación de publicarlo en el Diario Oficial del",
                200.0 + PASO),
        renglon(final, 200.0 + 2 * PASO),
        renglon(siguiente, 200.0 + 3 * PASO, palabra=12.0)]


def test_fraccion_consecutiva_sin_cierre():
    p = pagina("Gobierno del Estado de Yucatán o en las gacetas municipales para que entre en vigor",
               "V. La posibilidad de considerar la participación del sector social y privado a")
    par = (p[-2]["texto"], p[-1]["texto"])
    assert cortes(p, yucatan.PERFIL)[par] is True
    assert cortes(p, ESTATAL_BASE).get(par) is not True


def test_fraccion_no_consecutiva_o_cita_sigue():
    # La numeral que no es la siguiente (VI tras IV), o un renglón que pide la
    # siguiente palabra ('…de la fracción' / 'V. …'), no abren una fracción.
    p = pagina("Gobierno del Estado de Yucatán o en las gacetas municipales para que entre en vigor",
               "VI. La posibilidad de considerar la participación del sector social y privado a")
    assert cortes(p, yucatan.PERFIL).get((p[-2]["texto"], p[-1]["texto"])) is not True
    p = pagina("Gobierno del Estado de Yucatán conforme a lo que dispone la fracción",
               "V. Del artículo anterior, con la participación del sector social y privado a")
    assert cortes(p, yucatan.PERFIL).get((p[-2]["texto"], p[-1]["texto"])) is not True
    # Con otro separador ('IV.-' / 'V. …') tampoco.
    p = pagina("Gobierno del Estado de Yucatán o en las gacetas municipales para que entre en vigor",
               "V. La posibilidad de considerar la participación del sector social y privado a",
               abre="IV.- El medio en que se difundirá y hará conocimiento de la sociedad el Código")
    assert cortes(p, yucatan.PERFIL).get((p[-2]["texto"], p[-1]["texto"])) is not True


def test_rasgos_solo_en_yucatan():
    nuevos = {Rasgo.FRACCION_CONSECUTIVA_SIN_CIERRE, Rasgo.ARTICULO_DE_DECRETO_EN_MINUSCULAS}
    assert nuevos <= yucatan.PERFIL.rasgos
    assert not nuevos & ESTATAL_BASE.rasgos
    assert not nuevos & frozenset(HEREDADOS)
    if hasattr(cdmx, "PERFIL"):
        assert not nuevos & cdmx.PERFIL.rasgos
