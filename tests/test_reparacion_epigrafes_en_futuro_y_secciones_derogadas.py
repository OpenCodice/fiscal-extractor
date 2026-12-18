"""Reparación: epígrafes de Guanajuato con verbo en futuro envueltos o con la
nota del artículo debajo (Código Territorial, arts. 41, 73 bis 4, 148 y 470), y
en Puebla las notas 'Denominación del capítulo reformada…' (Código Penal, antes
del 213) y la 'Sección derogada' que no tiene artículos (Código Civil, antes del
3318). Sin PDF: los renglones tal como los da el texto de sus páginas."""
import re

from extractor.estatales import guanajuato, puebla
from extractor.parsers import articulado
from extractor.perfil import ESTATAL_BASE, Rasgo


def _gto(texto: str, perfil=None):
    notas = re.compile(guanajuato.NOTAS, re.MULTILINE)
    previas = re.compile(guanajuato.NOTAS_PREVIAS, re.MULTILINE)
    return articulado.parse_texto(texto, perfil=perfil or guanajuato.PERFIL,
                                  epigrafe_max=articulado.EPIGRAFE_MAX_ESTATAL,
                                  notas=notas, notas_previas=previas)


def _con_epigrafes(n=22):
    """Casi todo artículo de la ley trae su epígrafe encima."""
    return "".join(f"Epígrafe número {k}\nArtículo {k}. Texto {k}.\n" for k in range(1, n))


def test_epigrafe_en_futuro_con_la_nota_del_articulo_debajo():
    t = (_con_epigrafes() +
         "Los instrumentos de planeación a que se refiere este artículo deberán guardar\n"
         "congruencia entre sí.\n"
         "Capítulos que contendrán los programas\n"
         "(REFORMADO, P.O. 5 DE DICIEMBRE DE 2017)\n"
         "Artículo 22. Los programas se integrarán con los capítulos siguientes:\n")
    us = _gto(t)
    assert "Capítulos que contendrán" not in us[-2].cuerpo
    assert us[-1].epigrafe == "Capítulos que contendrán los programas"
    assert "(REFORMADO, P.O. 5 DE DICIEMBRE DE 2017)" in us[-1].cuerpo


def test_epigrafe_en_futuro_envuelto_en_dos_renglones():
    t = (_con_epigrafes() +
         "V. Crecimiento de los centros de población.\n"
         "Acciones de desarrollo urbano que contendrán\n"
         "los programas estatal y municipales\n"
         "Artículo 22. Los programas estatal y municipales señalarán los objetivos.\n")
    us = _gto(t)
    assert "contendrán" not in us[-2].cuerpo
    assert us[-1].epigrafe == "Acciones de desarrollo urbano que contendrán los programas estatal y municipales"


def test_sin_el_rasgo_la_lectura_no_cambia():
    t = (_con_epigrafes() +
         "V. Crecimiento de los centros de población.\n"
         "Acciones de desarrollo urbano que contendrán\n"
         "los programas estatal y municipales\n"
         "Artículo 22. Los programas estatal y municipales señalarán los objetivos.\n")
    sin = ESTATAL_BASE.con(Rasgo.EPIGRAFE_CON_VERBO_EN_FUTURO)
    assert "contendrán" in _gto(t, sin)[-2].cuerpo


def test_parrafo_largo_en_futuro_sigue_siendo_texto():
    t = (_con_epigrafes() +
         "I. Una fracción.\n"
         "Las autoridades municipales deberán observar los lineamientos que en materia de vivienda\n"
         "popular o económica establezca la Secretaría en coordinación con el Instituto\n"
         "(REFORMADO, P.O. 5 DE DICIEMBRE DE 2017)\n"
         "Artículo 22. Texto.\n")
    assert "deberán observar" in _gto(t)[-2].cuerpo


def test_nota_de_denominacion_del_capitulo():
    notas = re.compile(puebla.NOTAS)
    for s in ("321 Denominación del capítulo reformada el 02/sep/1998.",
              "42 Denominación del Capítulo modificado el 1/jul/1994.",
              "100 Denominación del Capítulo, reformada el 2/sep/1998.",
              "234 Denominación de la Sección reformada el 13 de diciembre de 2004."):
        assert notas.match(s), s
    lineas = ["impondrán las penas previstas en el artículo 83.", "CAPÍTULO UNDÉCIMO42",
              "SANCIÓN PECUNIARIA", "Artículo 43", "La multa se impondrá.",
              "42 Denominación del Capítulo modificado el 1/jul/1994."]
    lineas = puebla._encabezados_con_marca("\n".join(lineas)).split("\n")
    assert [str(x) for x in puebla._nota_de_encabezado_con_su_encabezado(lineas)] == [
        "impondrán las penas previstas en el artículo 83.", "CAPÍTULO UNDÉCIMO 42",
        "SANCIÓN PECUNIARIA", "42 Denominación del Capítulo modificado el 1/jul/1994.",
        "Artículo 43", "La multa se impondrá."]


_CIVIL = ["Artículo 3317", "Lo dispuesto en el artículo anterior, se observará también en el caso",
          "de que alguno de los testigos no se encuentre, se examinen por exhorto.",
          "SECCIÓN QUINTA473", "Sección derogada", "473 Sección derogada el 13/ago/2019.",
          "Artículo 3318474", "Se deroga.", "474 Artículo derogado el 13/ago/2019.",
          "SECCIÓN SEXTA", "TESTAMENTO HECHO FUERA DEL ESTADO", "Artículo 3319",
          "Los testamentos otorgados en la República."]


def test_nota_de_seccion_derogada_va_tras_su_nombre():
    lineas = puebla._encabezados_con_marca("\n".join(_CIVIL)).split("\n")
    salida = [str(x) for x in puebla._nota_de_encabezado_con_su_encabezado(lineas)]
    k = salida.index("SECCIÓN QUINTA 473")
    assert salida[k:k + 4] == ["SECCIÓN QUINTA 473", "Sección derogada",
                              "473 Sección derogada el 13/ago/2019.", "Artículo 3318474"]


def _civil(perfil):
    lineas = puebla._encabezados_con_marca("\n".join(_CIVIL)).split("\n")
    texto = "\n".join(str(x) for x in puebla._nota_de_encabezado_con_su_encabezado(lineas))
    texto = puebla._sin_marca_tras_el_rotulo(texto)
    return articulado.parse_texto(texto, start=3317, perfil=perfil, huecos=True,
                                  epigrafe_max=articulado.EPIGRAFE_MAX_ESTATAL,
                                  notas=re.compile(puebla.NOTAS, re.MULTILINE))


def test_seccion_derogada_es_nombre_del_encabezado():
    us = _civil(puebla.PERFIL)
    assert "Sección derogada" not in us[0].cuerpo
    assert "Sección derogada" in us[1].seccion
    # Sin el rasgo (los demás estados), la lectura no cambia.
    assert "Sección derogada" in _civil(ESTATAL_BASE)[0].cuerpo
