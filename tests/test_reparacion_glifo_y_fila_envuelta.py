"""Reparación: el glifo '¬' tras el rótulo (Yucatán, Ley de los Trabajadores al
Servicio del Estado y Municipios, art. 120) y la fila de dos celdas iguales que
envuelven igual en una tabla sin bordes (Guanajuato, Ley para el Gobierno y
Administración de los Municipios, art. 10)."""
from extractor.estatales import guanajuato, yucatan
from extractor.parsers import articulado
from extractor.perfil import ESTATAL_BASE, Rasgo


def test_glifo_tras_rotulo_yucatan():
    texto = ("Artículo 120.-¬ Las prestaciones a que se contraen los artículos 111, 112, 113,\n"
             "116 y 117 de esta Ley, estarán a cargo del Ejecutivo")
    assert yucatan._sin_glifo_tras_rotulo(texto).startswith(
        "Artículo 120.- Las prestaciones a que se contraen")
    assert yucatan._sin_glifo_tras_rotulo("Artículo 5.- El ¬ texto") == "Artículo 5.- El ¬ texto"
    assert yucatan._sin_glifo_tras_rotulo in yucatan.PERFIL.pre_texto


def test_fila_de_celdas_iguales_envuelta():
    texto = ("Municipio Cabecera\n10. Cuerámaro Cuerámaro\n"
             "11. Dolores Hidalgo Cuna de la Dolores Hidalgo Cuna de la\n"
             "Independencia Nacional Independencia Nacional\n"
             "12. Doctor Mora Doctor Mora\n13. Guanajuato Guanajuato")
    assert articulado._fila_de_celdas_iguales(texto) == (
        "Municipio Cabecera\n10. Cuerámaro Cuerámaro\n"
        "11. Dolores Hidalgo Cuna de la Independencia Nacional "
        "Dolores Hidalgo Cuna de la Independencia Nacional\n"
        "12. Doctor Mora Doctor Mora\n13. Guanajuato Guanajuato")


def test_fila_distinta_no_cambia():
    texto = "18. León León de los Aldama\n19. Manuel Doblado Ciudad Manuel Doblado"
    assert articulado._fila_de_celdas_iguales(texto) == texto
    texto = "3. Las bases las bases\nde la ley distinta"
    assert articulado._fila_de_celdas_iguales(texto) == texto


def test_rasgo_solo_en_guanajuato():
    assert guanajuato.PERFIL.lee(Rasgo.FILA_DE_CELDAS_IGUALES_ENVUELTA)
    assert not ESTATAL_BASE.lee(Rasgo.FILA_DE_CELDAS_IGUALES_ENVUELTA)
    assert not yucatan.PERFIL.lee(Rasgo.FILA_DE_CELDAS_IGUALES_ENVUELTA)
