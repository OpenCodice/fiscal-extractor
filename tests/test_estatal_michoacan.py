"""Michoacán: el módulo declara bien sus leyes y sus notas de reforma."""
import re

from extractor.estatales import michoacan as m

TODAS = [d for d in m.LEYES] + [d for d, _ in m.FUERA]


def test_claves_de_michoacan():
    assert TODAS
    assert all(d.clave.startswith("michoacan/") for d in TODAS)
    assert len({d.clave for d in TODAS}) == len(TODAS)


def test_resuelve_contra_el_indice_del_congreso():
    from extractor.fuentes import url_vigente
    html = ('<a href="http://congresomich.gob.mx/file/CODIGO-CIVIL-REF-26-DE-SEPT-2022.pdf">c</a>'
            '<a href="http://congresomich.gob.mx/file/CODIGO-FAMILIAR-REF-5-DE-ABRIL-DE-2021.pdf">f</a>')
    d = next(d for d in m.LEYES if d.clave == "michoacan/codigo-familiar")
    assert url_vigente(d, leer=lambda *a: html).endswith("CODIGO-FAMILIAR-REF-5-DE-ABRIL-DE-2021.pdf")


def test_notas_reconocidas():
    r = re.compile(m.NOTAS, re.M)
    for t in ("(REFORMADO, P.O. 29 DE DICIEMBRE DE 2016)",
              "(REFORMADA SU DENOMINACIÓN [N. DE E. ANTES CAPÍTULO VI], P.O. 18 DE JULIO DE 2017)",
              "(ADICIONADO, P.O. 27 DE DICIEMBRE DE 2022)",
              "(DEROGADA CON LOS ARTÍCULOS QUE LA INTEGRAN, P.O. 16 DE NOVIEMBRE DE 2012)"):
        assert r.search(t), t


def test_notas_no_reconocen_texto_normal():
    r = re.compile(m.NOTAS, re.M)
    for t in ("Son personas morales:", "I. La Federación, los Estados y los Municipios;",
              "Artículo 119. Homicidio de persona menor de edad",
              "(1) Ver el artículo anterior."):
        assert not r.search(t), t
