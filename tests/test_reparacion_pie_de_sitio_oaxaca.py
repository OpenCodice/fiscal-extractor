"""Oaxaca, Código de Procedimientos Civiles: el pie 'www.congresooaxaca.gob.mx N'
quedaba a media oración del artículo que cruza el salto de página; el rótulo
'Artículo l°.-' (con ele) del artículo 1 no se reconocía, y '664 Quinquedecies'
quedaba absorbido en el 664 Quaterdecies."""
from extractor.estatales import oaxaca
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE


def _pagina(n: int, cuerpo: str) -> str:
    return ("H. Congreso del Estado Libre y Soberano de Oaxaca\n" + cuerpo
            + f"\nwww.congresooaxaca.gob.mx {n + 1}")


def test_quita_el_pie_de_sitio():
    paginas = [_pagina(n, f"Texto {n}.") for n in range(20)]
    paginas[5] = _pagina(5, "Artículo 638.- El demandado debe denunciar el pleito, quien\n"
                            "según las circunstancias ampliará el plazo")
    salida = oaxaca._sin_pie_de_sitio(paginas)
    assert all("congresooaxaca" not in t for t in salida)
    assert salida[5].endswith("ampliará el plazo")


def test_no_quita_un_pie_con_otro_numero_ni_si_casi_ninguna_pagina_lo_lleva():
    paginas = [_pagina(n, f"Texto {n}.") for n in range(20)]
    paginas[3] = "Texto.\nwww.congresooaxaca.gob.mx 99"
    assert oaxaca._sin_pie_de_sitio(paginas)[3].endswith("gob.mx 99")
    pocas = ["Texto.\nwww.congresooaxaca.gob.mx 1"] + ["Texto."] * 9
    assert oaxaca._sin_pie_de_sitio(pocas) == pocas


def test_rotulo_con_ele():
    texto = "De las acciones\nArtículo l°.- El ejercicio de las acciones civiles requiere:"
    assert oaxaca._rotulo_con_ele(texto).endswith("Artículo 1°.- El ejercicio de las acciones civiles requiere:")
    # una ele que no va seguida del símbolo de ordinal es otra cosa
    assert oaxaca._rotulo_con_ele("Artículo los demás.") == "Artículo los demás."
    assert oaxaca._sin_pie_de_sitio in oaxaca.PERFIL.pre_paginas
    assert oaxaca._rotulo_con_ele in oaxaca.PERFIL.pre_texto


def test_ordinal_quinquedecies():
    m = ARTICULO_ESTATAL_RE.match("Artículo 664 Quinquedecies.- Siempre que el juzgador lo estime")
    assert m and m.group(1) == "664" and m.group(4).lower() == "quinquedecies"
