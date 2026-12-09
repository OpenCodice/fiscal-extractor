"""Puebla: la nota al pie de un rótulo con letra o con punto ('Artículo 8-A22',
'Artículo 24 B123', 'Artículo 34.16') va al final de ese artículo, sin cruzar un
encabezado en minúsculas ('Sección Tercera'); las notas que no dicen la parte y
el verbo como las demás ('51 Nota aclaratoria del 08/feb/2012.') se reconocen,
y la nota que envuelve en renglones anchos sin fecha queda entera (Código
Fiscal, Código de Justicia para Adolescentes, Ley Orgánica del Poder
Legislativo)."""
import re

from extractor.estatales.puebla import (NOTAS, _nota_en_un_renglon, _nota_tras_su_llamada,
                                        _por_renglones)


def _paso(paginas: list[str]) -> list[list[str]]:
    return [p.split("\n") for p in _por_renglones(_nota_tras_su_llamada)(paginas)]


def test_nota_del_rotulo_con_letra_pegada():
    pagina = "\n".join([
        "Artículo 8",
        "Texto del artículo 8. 21",
        "Artículo 8-A22",
        "Para efectos de la aplicación de las leyes fiscales del Estado de",
        "Puebla, se entenderá por:",
        "I.- Persona física, el individuo con capacidad jurídica.",
        "21 Párrafo adicionado el 16/ene/2017, reformado el 6/dic/2019 y el 31/jul/2025.",
        "22 Artículo adicionado el 6/dic/2019.",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "Artículo 8",
        "Texto del artículo 8.",
        "21 Párrafo adicionado el 16/ene/2017, reformado el 6/dic/2019 y el 31/jul/2025.",
        "Artículo 8-A",
        "Para efectos de la aplicación de las leyes fiscales del Estado de",
        "Puebla, se entenderá por:",
        "I.- Persona física, el individuo con capacidad jurídica.",
        "22 Artículo adicionado el 6/dic/2019.",
    ]


def test_rotulo_con_letra_tras_espacio_y_con_punto():
    pagina = "\n".join([
        "Artículo 24 A",
        "Texto del 24-A.",
        "Artículo 24 B123",
        "Los contribuyentes deberán observar las siguientes reglas.",
        "Artículo 24-C",
        "Otro texto.",
        "123 Artículo adicionado el 11 de diciembre de 2000.",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "Artículo 24 A", "Texto del 24-A.",
        "Artículo 24-B", "Los contribuyentes deberán observar las siguientes reglas.",
        "123 Artículo adicionado el 11 de diciembre de 2000.",
        "Artículo 24-C", "Otro texto.",
    ]
    pagina = "\n".join([
        "Artículo 33",
        "Texto.",
        "Artículo 34.16",
        "La Secretaría General de Gobierno otorgará al Poder Judicial:",
        "IV.- Los servicios periciales;",
        "Sección Quinta",
        "Instituciones Auxiliares",
        "Artículo 35",
        "Son instituciones auxiliares:",
        "16 Artículo reformado el 17/jun/2011",
    ])
    [salida] = _paso([pagina])
    assert salida[2:6] == ["Artículo 34.", "La Secretaría General de Gobierno otorgará al Poder Judicial:",
                           "IV.- Los servicios periciales;", "16 Artículo reformado el 17/jun/2011"]


def test_nota_del_rotulo_no_cruza_encabezado_en_minusculas():
    pagina = "\n".join([
        "Sección Segunda",
        "Autoridades Jurisdiccionales",
        "Artículo 31 15",
        "El Magistrado, el Juez de Instrucción y el Juez de Ejecución, se",
        "encargarán de la impartición de justicia.",
        "Sección Tercera",
        "Autoridades Ministeriales",
        "Artículo 32",
        "Los agentes del Ministerio Público estarán adscritos a la Procuraduría.",
        "15 Artículo reformado el 04/feb/2011",
    ])
    [salida] = _paso([pagina])
    assert salida == [
        "Sección Segunda", "Autoridades Jurisdiccionales", "Artículo 31",
        "El Magistrado, el Juez de Instrucción y el Juez de Ejecución, se",
        "encargarán de la impartición de justicia.",
        "15 Artículo reformado el 04/feb/2011",
        "Sección Tercera", "Autoridades Ministeriales", "Artículo 32",
        "Los agentes del Ministerio Público estarán adscritos a la Procuraduría.",
    ]


def test_notas_con_otra_redaccion():
    notas = re.compile(NOTAS)
    for nota in ("51 Nota aclaratoria del 08/feb/2012.",
                 "96 Nota aclaratoria del 08/feb/2012 y reformada el 05/mar/2014",
                 "119 Acápiter reformado el 23/abr/2019.",
                 "148 Fracción reforma el 15/abril/2013.",
                 "161 Párrafo el 6/dic/2019.",
                 "241 Reforma publicada el 29 de diciembre de 1995.",
                 "112 Reforma de la denominación del capitulo II, 15/abril/2013.",
                 "111 El 31 de diciembre de 2007 fue reformado el acápite de la fracción X.",
                 "225 La fracción VIII fue derogada el 3 de diciembre de 1991; posteriormente fue reformada el 29 de",
                 "77 El decreto publicado el 3 de diciembre de 1991 adicionó los incisos c) y d), por lo que se éste fue"):
        assert notas.match(nota), nota
    for texto in ("2 Párrafo el que corresponda", "10 La Secretaría podrá", "I. La fracción II fue reformada"):
        assert not notas.match(texto), texto


def test_nota_ancha_que_envuelve_sin_fecha():
    texto = "\n".join([
        "Se deroga.",
        "89 Párrafo reformado el 29 de diciembre de 1995; posteriormente fue derogado el 11 de abril de 2003. Su",
        "texto mencionaba: “Cuando el nuevo domicilio fiscal del contribuyente, se encuentre en la misma",
        "circunscripción territorial de la Oficina Recaudadora ante la que ha venido presentando declaraciones, el",
        "aviso de cambio de domicilio lo presentará ante ella.”",
        "Se deroga.",
        "300 Fracción reformada el 3 de diciembre de 1991, el 17 de diciembre de 1993 y el 6 de diciembre de",
        "1996.",
        "En caso de cambio de nomenclatura o numeración oficial, la",
    ])
    assert _nota_en_un_renglon(texto).split("\n") == [
        "Se deroga.",
        "89 Párrafo reformado el 29 de diciembre de 1995; posteriormente fue derogado el 11 de abril de 2003. Su "
        "texto mencionaba: “Cuando el nuevo domicilio fiscal del contribuyente, se encuentre en la misma "
        "circunscripción territorial de la Oficina Recaudadora ante la que ha venido presentando declaraciones, el "
        "aviso de cambio de domicilio lo presentará ante ella.”",
        "Se deroga.",
        "300 Fracción reformada el 3 de diciembre de 1991, el 17 de diciembre de 1993 y el 6 de diciembre de 1996.",
        "En caso de cambio de nomenclatura o numeración oficial, la",
    ]


def test_nota_corta_sin_cerrar_no_se_come_el_texto():
    # Un renglón corto (texto de la ley, no de la nota) no hace seguir a la nota.
    texto = "\n".join([
        "12 Fracción reformada el 3 de diciembre de",
        "La autoridad fiscal podrá requerir los datos.",
    ])
    assert _nota_en_un_renglon(texto).split("\n") == texto.split("\n")


def test_llamada_tras_una_cifra_y_tras_la_cita_de_un_encabezado():
    pagina = "\n".join([
        "Artículo 75-E",
        "En los delitos relacionados con los Padrones de Contribuyentes, se",
        "impondrá sanción de 3 meses a 3 años de prisión y multa de",
        "$3,830.00.445",
        "TÍTULO SEXTO",
        "DE LAS NOTIFICACIONES",
        "445 Artículo reformado el 31/dic/2014.",
    ])
    [salida] = _paso([pagina])
    assert salida[3:5] == ["$3,830.00.", "445 Artículo reformado el 31/dic/2014."]
    pagina = "\n".join([
        "V. Practicar el aseguramiento precautorio y observar las disposiciones contenidas en el",
        "Capítulo II del Título Séptimo de este Código.214",
        "VI. Autorizar el pago a plazos.",
        "214 Fracción reformada el 3 de diciembre de 1991 y el 31 de diciembre de 2012.",
    ])
    [salida] = _paso([pagina])
    assert salida[1:3] == ["Capítulo II del Título Séptimo de este Código.",
                           "214 Fracción reformada el 3 de diciembre de 1991 y el 31 de diciembre de 2012."]
