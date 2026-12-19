"""Guanajuato, Código Territorial, art. 221: una nota antes del epígrafe y otra
entre el epígrafe y el rótulo. Las dos son del artículo y quedan, en su orden,
como sus primeros párrafos; antes se perdía la primera."""
from extractor.estatales import guanajuato
from extractor.perfil import ESTATAL_BASE

PASO = guanajuato._notas_antes_y_despues_del_epigrafe

PAGINA = "\n".join([
    "IV. Evaluación de los precios de suelo, de las medidas de control para evitar su",
    "especulación y sus efectos en las políticas de vivienda.",
    "(REFORMADO, P.O. 21 DE SEPTIEMBRE DE 2018)",
    "Acceso a la información en materia de vivienda",
    "(REFORMADO PRIMER PÁRRAFO, P.O. 17 DE SEPTIEMBRE DE 2024)",
    "Artículo 221. La Secretaría del Nuevo Comienzo diseñará y promoverá mecanismos",
])


def test_epigrafe_delante_de_las_dos_notas():
    lineas = PASO([PAGINA])[0].split("\n")
    assert lineas[2:] == [
        "Acceso a la información en materia de vivienda",
        "(REFORMADO, P.O. 21 DE SEPTIEMBRE DE 2018)",
        "(REFORMADO PRIMER PÁRRAFO, P.O. 17 DE SEPTIEMBRE DE 2024)",
        "Artículo 221. La Secretaría del Nuevo Comienzo diseñará y promoverá mecanismos",
    ]


def test_nota_del_epigrafe_o_acapite_no_se_mueve():
    # Art. 419 y 517: la primera nota anota el epígrafe, no el artículo.
    for nota in ("(REFORMADO SU EPÍGRAFE, P.O. 18 DE MARZO DE 2026)",
                 "(REFORMADO ACÁPITE, P.O. 5 DE DICIEMBRE DE 2017)"):
        texto = "\n".join([nota, "Objetivos de la participación social y ciudadana",
                           "(REFORMADO, P.O. 5 DE DICIEMBRE DE 2017)",
                           "Artículo 517. La participación social y ciudadana tendrá"])
        assert PASO([texto]) == [texto]


def test_una_sola_nota_o_nombre_de_capitulo_no_se_tocan():
    una = "(REFORMADO, P.O. 21 DE SEPTIEMBRE DE 2018)\nInventario\nArtículo 218. La Secretaría"
    assert PASO([una]) == [una]
    capitulo = "\n".join(["Capítulo III", "(REFORMADO, P.O. 1 DE ENERO DE 2020)",
                          "Medidas de seguridad", "(REFORMADO, P.O. 1 DE ENERO DE 2021)",
                          "Artículo 544. Se entenderá"])
    assert PASO([capitulo]) == [capitulo]


def test_solo_el_perfil_de_guanajuato_lo_lee():
    assert PASO in guanajuato.PERFIL.pre_paginas
    assert PASO not in ESTATAL_BASE.pre_paginas


def test_nota_de_seccion_con_sus_articulos_no_se_mueve():
    # Ley de Instituciones y Procedimientos Electorales, 380 Bis.
    texto = "\n".join(["(ADICIONADA CON LOS ARTÍCULOS QUE LA INTEGRAN, P.O. 29 DE MAYO DE 2020)",
                       "Sección Segunda", "(ADICIONADO, P.O. 29 DE MAYO DE 2020)",
                       "Artículo 380 Bis. Las medidas cautelares que podrán ser ordenadas por"])
    assert PASO([texto]) == [texto]
    sin_nota_de_integran = texto.replace("CON LOS ARTÍCULOS QUE LA INTEGRAN", "")
    assert PASO([sin_nota_de_integran]) == [sin_nota_de_integran]
