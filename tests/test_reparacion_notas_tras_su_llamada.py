"""Puebla: cada nota al pie pasa junto a su llamada, no al artículo que corre al
fondo de la página (Ley Orgánica Municipal, Ley Orgánica de la Administración
Pública, Código Fiscal Municipal y Ley Orgánica del Poder Legislativo)."""
from extractor.estatales.puebla import (_nota_tras_su_llamada, _ordinal_separado,
                                        _por_renglones)
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE


def _paso(paginas: list[str]) -> list[str]:
    return [p.split("\n") for p in _por_renglones(_nota_tras_su_llamada)(paginas)]


def test_nota_del_rotulo_al_final_de_su_articulo():
    pagina = "\n".join([
        "ARTÍCULO 40 TER3",
        "La constancia de vecindad contendrá cuando menos:",
        "I. Nombre completo;",
        "La autoridad municipal llevará un registro de las constancias.",
        "ARTÍCULO 41",
        "La vecindad se pierde por dejar de residir dentro del territorio.",
        "3 Artículo adicionado el 07/dic/2012.",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "ARTÍCULO 40 TER",
        "La constancia de vecindad contendrá cuando menos:",
        "I. Nombre completo;",
        "La autoridad municipal llevará un registro de las constancias.",
        "3 Artículo adicionado el 07/dic/2012.",
        "ARTÍCULO 41",
        "La vecindad se pierde por dejar de residir dentro del territorio.",
    ]


def test_rotulo_con_numero_pegado_y_rotulo_derogado():
    pagina = "\n".join([
        "ARTÍCULO 49",
        "Texto del artículo.",
        "ARTÍCULO 5010",
        "Se deroga.",
        "ARTÍCULO 51 11",
        "Se deroga.",
        "ARTÍCULO 52",
        "Otro texto.",
        "10 Artículo derogado el 02/oct/2020.",
        "11 Artículo derogado el 02/oct/2020.",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "ARTÍCULO 49", "Texto del artículo.",
        "ARTÍCULO 50", "Se deroga.", "10 Artículo derogado el 02/oct/2020.",
        "ARTÍCULO 51", "Se deroga.", "11 Artículo derogado el 02/oct/2020.",
        "ARTÍCULO 52", "Otro texto.",
    ]


def test_nota_de_fraccion_tras_su_fraccion_aun_desde_la_pagina_anterior():
    p1 = "\n".join([
        "ARTÍCULO 31",
        "Se auxiliará de las siguientes dependencias:",
        "XII. SECRETARÍA DE EDUCACIÓN PÚBLICA; 1",
        "XIII. SECRETARÍA DE BIENESTAR;",
        "g) La promoción de la separación de la basura entre",
        "orgánicos e inorgánicos; y2",
    ])
    p2 = "\n".join([
        "h) La reglamentación aplicable.",
        "XVII. SECRETARÍA DE LAS MUJERES.",
        "ARTÍCULO 32",
        "Texto que sigue en la página.",
        "1 Fracción reformada el 19/jun/2025.",
        "2 Inciso reformado el 5/nov/2021.",
    ])
    salida = _paso([p1, p2])
    assert salida[0] == [
        "ARTÍCULO 31",
        "Se auxiliará de las siguientes dependencias:",
        "XII. SECRETARÍA DE EDUCACIÓN PÚBLICA;",
        "1 Fracción reformada el 19/jun/2025.",
        "XIII. SECRETARÍA DE BIENESTAR;",
        "g) La promoción de la separación de la basura entre",
        "orgánicos e inorgánicos; y",
        "2 Inciso reformado el 5/nov/2021.",
    ]
    assert salida[1] == [
        "h) La reglamentación aplicable.",
        "XVII. SECRETARÍA DE LAS MUJERES.",
        "ARTÍCULO 32",
        "Texto que sigue en la página.",
    ]


def test_llamada_en_renglon_propio_separa_los_parrafos():
    pagina = "\n".join([
        "ARTÍCULO 19",
        "En los plazos no se contarán los que señale el Presidente Municipal",
        "1",
        "Tampoco se contarán en dichos plazos los días de vacaciones.",
        "1 Fracción reformada el 29/dic/2006",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "ARTÍCULO 19",
        "En los plazos no se contarán los que señale el Presidente Municipal",
        "1 Fracción reformada el 29/dic/2006",
        "Tampoco se contarán en dichos plazos los días de vacaciones.",
    ]


def test_una_cita_no_es_llamada_y_sin_llamada_la_nota_se_queda():
    pagina = "\n".join([
        "ARTÍCULO 8",
        "Lo dispuesto en los artículos 8 y 4",
        "Primer párrafo que termina.",
        "DE LA AUDITORÍA SUPERIOR DEL ESTADO5",
        "ARTÍCULO 9",
        "Texto.",
        "4 Párrafo reformado el 1/ene/2020.",
        "5 Reforma de la denominación del capitulo II, 15/abril/2013.",
    ])
    [salida] = _paso([pagina])
    assert salida == pagina.split("\n")


def test_ordinales_de_la_ley_organica_municipal():
    assert _ordinal_separado("ARTÍCULO 223Quinquies\nTexto") == "ARTÍCULO 223 Quinquies\nTexto"
    for rotulo in ("ARTÍCULO 223 Septiedecies", "ARTÍCULO 223 Vicies",
                   "ARTÍCULO 223 Unvicies", "ARTÍCULO 223 Duovicies"):
        m = ARTICULO_ESTATAL_RE.match(rotulo)
        assert m and m.group(0).strip() == rotulo
