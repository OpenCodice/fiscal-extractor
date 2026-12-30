import re

from extractor.estatales import oaxaca


def _todas():
    return list(oaxaca.LEYES) + [d for d, _ in oaxaca.FUERA]


def test_claves_de_oaxaca():
    assert oaxaca.LEYES
    for d in _todas():
        assert d.clave.startswith("oaxaca/")
        assert d.medio == oaxaca.MEDIO
        assert d.indice and d.patron


def test_claves_unicas_y_fuera_por_diseno_existe():
    claves = [d.clave for d in _todas()]
    assert len(claves) == len(set(claves))
    assert set(oaxaca.FUERA_POR_DISENO) <= set(claves)


def test_notas_reconocen_renglones_reales():
    pat = re.compile(oaxaca.NOTAS)
    for r in [
        "(Artículo reformado mediante decreto número 1619, aprobado por la LXIV Legislatura "
        "del Estado el 19 de agosto del 2020 y publicado en el Periódico Oficial número 39 "
        "Séptima Sección del 26 de septiembre del 2020)",
        "(Derogado mediante decreto número 2831, aprobado por la LXIV Legislatura el 22 de "
        "octubre del 2021 y publicado en el Periódico Oficial número 49)",
        "(Art. 193 Ter adicionado mediante decreto No. 1224 aprobado el 12 de marzo del 2015)",
        "(Denominación del Capítulo I reformado mediante decreto número 769, aprobado)",
    ]:
        assert pat.match(r), r


def test_notas_no_reconocen_texto_normal():
    pat = re.compile(oaxaca.NOTAS)
    en_linea = re.compile(oaxaca.NOTAS_EN_LINEA)
    for r in [
        "Esta Ley es de orden público y de observancia general.",
        "(Véase el artículo 5 de esta Ley)",
        "I.- Los municipios conforme al decreto respectivo;",
        "(el decreto se publicará en el Periódico Oficial)",
    ]:
        assert not pat.match(r), r
        assert not en_linea.search(r), r


def test_url_se_resuelve_por_el_inicio_del_nombre():
    from extractor.fuentes import url_vigente
    html = ('<a href="../../docs66.congresooaxaca.gob.mx/legislacion_estatal/'
            'Ley_Organica_Municipal_(Ref_dto_1689_aprob_2026).pdf">x</a>'
            '<a href="../../docs66.congresooaxaca.gob.mx/legislacion_estatal/'
            'Ley_Organica_del_Poder_Ejecutivo_(Ref_dto_1587).pdf">y</a>')
    d = next(d for d in oaxaca.LEYES if d.clave == "oaxaca/ley-organica-municipal")
    assert "Ley_Organica_Municipal_" in url_vigente(d, leer=lambda *a: html)
