"""Ley de Salud y Ley de Educación de Yucatán: rótulos de artículo con letra
escritos con espacios en torno al guion, guion largo o espacio antes del '.-'
('Artículo 7- I.-', 'Artículo 28 - A .-', 'Artículo 253 – B.-', 'Artículo 275 –
I .-'), o sin espacio tras 'Artículo' ('Artículo152.'). Sin leerlos, el artículo
anterior absorbía a los siguientes. El 28-A abre su número: la ley no tiene un
'Artículo 28.-'."""
from extractor.estatales import yucatan
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE, Rasgo


def _claves(texto, perfil=yucatan.PERFIL, start=1):
    return [u.clave for u in parse_texto(texto, start=start, perfil=perfil)]


def test_letra_con_espacios_y_guion_largo():
    texto = ("Artículo 1.- Objeto de la ley.\n"
             "Artículo 1-H.- Corresponde al estado, por conducto del organismo:\n"
             "Artículo 1- I.- Para los efectos de esta Ley se entiende por:\n"
             "Artículo 1-J.- El estado podrá convenir con los municipios.\n"
             "Artículo 1- Ñ.- El Estado podrá celebrar convenios.\n"
             "Artículo 2.- Texto del dos.\n"
             "Artículo 2 - A.- Los establecimientos que requieren determinación.\n"
             "Artículo 2 – B.- En los restaurantes y demás similares.\n"
             "Artículo 2 – I .- La Autoridad Sanitaria determinará.\n"
             "Artículo 3.- Texto del tres.\n")
    assert _claves(texto) == ["001", "001-h", "001-i", "001-j", "001-nn", "002",
                              "002-a", "002-b", "002-i", "003"]


def test_numero_pegado_a_articulo():
    texto = ("Artículo 151. Infracciones\n"
             "Son infracciones de quienes prestan servicios educativos.\n"
             "Artículo152. Determinación de las sanciones\n"
             "Para determinar la sanción se considerarán las circunstancias.\n")
    us = parse_texto(texto, start=151, perfil=yucatan.PERFIL)
    assert [u.clave for u in us] == ["151", "152"]
    assert "Artículo152" not in us[0].cuerpo


def test_letra_sin_su_base_abre_el_numero():
    texto = ("Artículo 27.- Para los efectos de esta Ley, se entiende por servicios.\n"
             "Artículo 28 - A .- Las actividades de atención para la salud son:\n"
             "I.- Preventivas;\n"
             "Artículo 29.- Para los efectos del derecho a la protección.\n")
    us = parse_texto(texto, start=27, perfil=yucatan.PERFIL)
    assert [u.clave for u in us] == ["027", "028-a", "029"]
    assert "Las actividades" not in us[0].cuerpo


def test_letra_con_su_base_sigue_siendo_variante():
    # Si la ley tiene el 'Artículo 28.-' más adelante, el 28-A tras el 27 no
    # abre el número (sería una cita o un orden que no se adivina).
    texto = ("Artículo 27.- Texto del veintisiete.\n"
             "Artículo 28-A.- Texto.\n"
             "Artículo 28.- Texto del veintiocho.\n")
    assert _claves(texto, yucatan.PERFIL, 27) == ["027", "028"]


def test_sin_el_rasgo_no_cambia():
    texto = ("Artículo 27.- Texto del veintisiete.\n"
             "Artículo 28-A.- Las actividades de atención para la salud son:\n"
             "Artículo 29.- Texto.\n")
    assert _claves(texto, ESTATAL_BASE, 27) == ["027"]
    assert Rasgo.LETRA_SIN_SU_BASE not in ESTATAL_BASE.rasgos
