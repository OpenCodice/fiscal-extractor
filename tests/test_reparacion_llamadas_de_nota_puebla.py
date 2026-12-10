"""Puebla: más formas de la llamada de una nota al pie (Código Fiscal, Código de
Justicia para Adolescentes, Ley Orgánica Municipal):

- el rótulo con letra y punto antes de la marca ('Artículo 81-C.- 471',
  'Artículo 114-A. 558'): la nota va al final de ese artículo;
- la marca entre dos puntos ('…otorgada por el contribuyente.513.');
- la marca entre el numeral de la fracción y su guion ('VIII36.- Argumentos…'):
  la nota va tras el último renglón de esa fracción;
- la nota que `_notas_al_pie_tras_el_parrafo` pasó a la página siguiente,
  a dos páginas de su llamada ('…Administración; 30');
- notas con el verbo en mayúscula ('25 Articulo Derogado el 02/oct/2020.') o
  que dicen el decreto ('361 Por decreto de 29 de diciembre de 1995 se derogó
  el texto: …', '483 Por decreto publicado el 29/dic/1995, …')."""
import re

from extractor.estatales.puebla import NOTAS, _nota_tras_su_llamada, _por_renglones


def _paso(paginas: list[str]) -> list[list[str]]:
    return [p.split("\n") for p in _por_renglones(_nota_tras_su_llamada)(paginas)]


def test_rotulo_con_letra_punto_y_marca():
    pagina = "\n".join([
        "Artículo 81-B.",
        "Texto del 81-B.",
        "Artículo 81-C.- 471",
        "La cancelación de la garantía del interés fiscal procederá en los",
        "siguientes casos:",
        "I.- Por sustitución de garantía;",
        "II.- Por el pago del crédito fiscal.",
        "Artículo 82",
        "Otro texto.",
        "471 Artículo adicionado el 16/ene/2017.",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "Artículo 81-B.", "Texto del 81-B.",
        "Artículo 81-C.-",
        "La cancelación de la garantía del interés fiscal procederá en los",
        "siguientes casos:",
        "I.- Por sustitución de garantía;",
        "II.- Por el pago del crédito fiscal.",
        "471 Artículo adicionado el 16/ene/2017.",
        "Artículo 82", "Otro texto.",
    ]
    pagina = "\n".join([
        "Artículo 114",
        "II. La cantidad que se ofrezca.",
        "Artículo 114-A. 558",
        "En el supuesto de que el remate sea en subasta pública:",
        "I. Cuando se trate de personas físicas, el nombre.",
        "II. La cantidad que se ofrezca.",
        "558 Párrafo adicionado el 31/dic/2015.",
    ])
    [salida] = _paso([pagina])
    assert salida[2] == "Artículo 114-A."
    assert salida[-1] == "558 Párrafo adicionado el 31/dic/2015."
    assert salida[-2] == "II. La cantidad que se ofrezca."


def test_marca_entre_dos_puntos():
    pagina = "\n".join([
        "Artículo 95-B",
        "II. Si cuando el crédito fiscal quede firme, la autoridad deberá",
        "liberar la garantía otorgada por el contribuyente.513.",
        "III. Si cuando el crédito fiscal quede firme, procederá.",
        "Artículo 96",
        "I. El lecho cotidiano.",
        "513 Párrafo reformado el 30/dic/2013, el 6/dic/2019 y el 31/jul/2025.",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "Artículo 95-B",
        "II. Si cuando el crédito fiscal quede firme, la autoridad deberá",
        "liberar la garantía otorgada por el contribuyente.",
        "513 Párrafo reformado el 30/dic/2013, el 6/dic/2019 y el 31/jul/2025.",
        "III. Si cuando el crédito fiscal quede firme, procederá.",
        "Artículo 96",
        "I. El lecho cotidiano.",
    ]


def test_marca_entre_el_numeral_y_el_guion():
    pagina = "\n".join([
        "Artículo 106",
        "VII.- La medida que en su caso llegue a imponerse;",
        "VIII36.- Argumentos a partir de los cuales se decide, si se otorgan o no",
        "medidas de menor gravedad. En su caso, se deberá establecer el orden;",
        "IX. El monto de la reparación del daño.",
        "Artículo 107",
        "Texto.",
        "Artículo 108",
        "II.- La prohibición de salir sin autorización del Estado, de la localidad",
        "36 Fracción reformada el 25/mar/2009",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "Artículo 106",
        "VII.- La medida que en su caso llegue a imponerse;",
        "VIII.- Argumentos a partir de los cuales se decide, si se otorgan o no",
        "medidas de menor gravedad. En su caso, se deberá establecer el orden;",
        "36 Fracción reformada el 25/mar/2009",
        "IX. El monto de la reparación del daño.",
        "Artículo 107", "Texto.",
        "Artículo 108",
        "II.- La prohibición de salir sin autorización del Estado, de la localidad",
    ]


def test_llamada_dos_paginas_antes():
    paginas = [
        "\n".join([
            "Artículo 13",
            "I.- El Gobernador o la Gobernadora del Estado;",
            "II. La persona Titular de la Secretaría de Planeación, Finanzas y",
            "Administración; 30",
        ]),
        "\n".join([
            "III. La persona Titular de la Unidad de Inteligencia;",
            "3.3 La persona Titular de la Subdirección de Revisiones Estales; y",
        ]),
        "\n".join([
            "3.4. La persona Titular de la Subdirección de Programación.",
            "30 Fracción reformada el 31/jul/2025.",
            "4. La persona Titular de la Dirección de Comercio Exterior.",
        ]),
    ]
    salida = _paso(paginas)
    assert salida[0] == [
        "Artículo 13",
        "I.- El Gobernador o la Gobernadora del Estado;",
        "II. La persona Titular de la Secretaría de Planeación, Finanzas y",
        "Administración;",
        "30 Fracción reformada el 31/jul/2025.",
    ]
    assert "30 Fracción reformada el 31/jul/2025." not in salida[2]


def test_notas_con_verbo_en_mayuscula_y_por_decreto():
    notas = re.compile(NOTAS)
    assert notas.match("25 Articulo Derogado el 02/oct/2020.")
    assert notas.match("361 Por decreto de 29 de diciembre de 1995 se derogó el texto: “II. En el caso de")
    assert notas.match("483 Por decreto publicado el 29/dic/1995, así como por decreto de 17/dic/2001, este "
                       "artículo fue")
    # Texto de la ley que menciona un decreto no es nota.
    assert not notas.match("Por decreto del Ejecutivo se determinarán las zonas.")
    assert not notas.match("Derogado")
