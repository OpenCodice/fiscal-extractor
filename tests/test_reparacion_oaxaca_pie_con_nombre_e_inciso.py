"""Oaxaca: dos cortes de párrafo.

- Ley de Educación, 21 (y muchos más): el pie de cada página lleva el nombre de
  la ley antes del decreto ('Ley de Educación para el Estado Libre y Soberano de
  Oaxaca/Decreto 1937 Página 13'); sin quitarlo partía el artículo a media
  oración ('…la Ley General del Servicio Profesional Docente y' / 'Ley de
  Educación…/Decreto 1937 Página 13 la Ley del Instituto Nacional…').
- Ley Orgánica de la Fiscalía General, 44: el inciso 'm.' tras el renglón que
  cierra con ';' justo en el margen ('…será cuando menos cuatro años;' / 'm. No
  tener parentesco con el Fiscal General;') quedaba pegado al inciso 'l.'.
"""
from extractor.estatales import oaxaca
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo

PIE = "Ley de Educación para el Estado Libre y Soberano de Oaxaca/Decreto 1937 Página {}"


def test_pie_con_el_nombre_de_la_ley_fuera_del_texto():
    paginas = [f"H. Congreso del Estado\nla Constitución Federal, la Ley General del Servicio Profesional Docente y\n"
               f"{PIE.format(n)}" for n in range(1, 11)]
    limpias = oaxaca._sin_pie_de_decreto(paginas)
    assert all(t.endswith("Profesional Docente y") for t in limpias)
    assert all("Decreto 1937" not in t for t in limpias)


def test_el_pie_sin_nombre_sigue_igual():
    paginas = [f"Texto {n}\nDECRETO 1326 Página {n}" for n in range(1, 11)]
    assert oaxaca._sin_pie_de_decreto(paginas) == [f"Texto {n}" for n in range(1, 11)]


def test_un_renglon_con_barra_que_no_es_pie_se_queda():
    paginas = [f"Texto {n}\nsigue con una barra/y no es pie" for n in range(1, 11)]
    assert oaxaca._sin_pie_de_decreto(paginas) == paginas


FISCALIA = [
    "general del estado y de los visitadores la experiencia será cuando menos cuatro años;",
    "m. No tener parentesco con el Fiscal General;",
]


def _renglon(texto, top, x1, palabra):
    return {"texto": texto, "top": top, "x0": 106.34, "x1": x1, "margen": 541,
            "palabra": palabra, "justificada": True}


def _cortes(perfil):
    pagina = [_renglon(FISCALIA[0], 595.2, 541.4, 39.5), _renglon(FISCALIA[1], 607.8, 333.6, 15.7)]
    return cortes_geometricos([pagina], "\n".join(FISCALIA), paso=12.6, perfil=perfil)


def test_inciso_de_letra_tras_cierre_en_el_margen_abre_parrafo():
    assert oaxaca.PERFIL.lee(Rasgo.INCISO_DE_LETRA_TRAS_CIERRE)
    assert _cortes(oaxaca.PERFIL)[(FISCALIA[0], FISCALIA[1])] is True
    # Sin el rasgo, la letra 'no cabe' y el inciso se pegaba al anterior.
    assert _cortes(ESTATAL_BASE)[(FISCALIA[0], FISCALIA[1])] is False
