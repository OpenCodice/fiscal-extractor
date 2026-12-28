"""Puebla, Código Civil: encabezados fuera de lugar y notas al pie que no se
reconocían (revisión completa del alta):

- 'IV. Reglas sobre la administración.' (tras el 723, pág. 252) es el nombre de
  una sección, como 'I. DEFINICIÓN Y DIFERENTES CLASES DE FIANZA.';
- 'SECCIÓN TERCERA EXTINCIÓN DE LAS INSCRIPCIONES444' / 'Se deroga.' (antes del
  3008): rótulo, nombre y la marca de su nota pegada al final del nombre; el
  encabezado quedaba pegado al 3007 y su nota en el 3009;
- 'Artículo 477-Bis151', 'Artículo 610-bis207': la llamada pegada al sufijo con
  guion quedaba en la clave (477-bis-151) y la nota en otro artículo;
- 'IV. 292' / 'Se deroga.' (888): el numeral, la llamada y el texto de la
  fracción derogada en dos renglones;
- '3º … ; y,' / '4º Que si se hace por convenio:' (11): el ordinal siguiente
  empieza párrafo;
- notas con erratas en el verbo ('158 Parrafo adiconado el 20/sep/2016.', '180
  Párrafo refomado el 5/dic/2023.')."""
import re

from extractor.estatales import puebla
from extractor.estatales.puebla import (
    NOTAS, _corte_antes_del_ordinal, _encabezados_con_marca, _fraccion_derogada_con_llamada,
    _marca_de_nota_en_el_rotulo, _nota_de_encabezado_con_su_encabezado, _nota_tras_su_llamada,
    _por_renglones, _rotulo_con_guion_y_llamada, _sin_marca_tras_el_rotulo)


def test_notas_con_erratas_en_el_verbo():
    for nota in ("158 Parrafo adiconado el 20/sep/2016.",
                 "180 Párrafo refomado el 5/dic/2023.",
                 "181 Fracción refomada el 5/dic/2023.",
                 "211 Fracción adiconada el 1/mar/2021.",
                 "384 Artículo adiconado el 23/feb/2011."):
        assert re.match(NOTAS, nota), nota
    assert not re.match(NOTAS, "15 Que se haga por escrito en todo caso; y,")


def test_epigrafe_de_la_seccion_del_codigo_civil():
    cc = next(d for d in puebla.LEYES if d.clave == "puebla/codigo-civil")
    assert "IV. Reglas sobre la administración." in cc.titulos_encabezado
    assert "I. DEFINICIÓN Y DIFERENTES CLASES DE FIANZA." in cc.titulos_encabezado


def test_encabezado_con_la_marca_al_final_del_nombre():
    texto = "\n".join(["Artículo 3007 443", "Se deroga.",
                       "SECCIÓN TERCERA EXTINCIÓN DE LAS INSCRIPCIONES444", "Se deroga.",
                       "Artículo 3008445", "Se deroga."])
    assert _encabezados_con_marca(texto).split("\n") == [
        "Artículo 3007 443", "Se deroga.",
        "SECCIÓN TERCERA", "EXTINCIÓN DE LAS INSCRIPCIONES 444", "Se deroga.",
        "Artículo 3008445", "Se deroga."]
    # Los que ya se separaban no cambian.
    assert _encabezados_con_marca("TÍTULO DÉCIMO116\nCAPÍTULO II DE LA DIVISIÓN TERRITORIAL") == (
        "TÍTULO DÉCIMO 116\nCAPÍTULO II\nDE LA DIVISIÓN TERRITORIAL")


def test_la_nota_del_encabezado_va_con_el_encabezado():
    pagina = ["Artículo 3007 443", "Se deroga.",
              "SECCIÓN TERCERA EXTINCIÓN DE LAS INSCRIPCIONES444", "Se deroga.",
              "Artículo 3008445", "Se deroga.",
              "Artículo 3009 446", "Se deroga.",
              "443 Articulo derogado el 13/abr/2009.",
              "444 Articulo derogado el 13/abr/2009.",
              "445 Articulo derogado el 13/abr/2009.",
              "446 Articulo derogado el 13/abr/2009."]
    salida = [str(x) for x in _nota_de_encabezado_con_su_encabezado(pagina)]
    k = salida.index("SECCIÓN TERCERA EXTINCIÓN DE LAS INSCRIPCIONES444")
    assert salida[k:k + 4] == ["SECCIÓN TERCERA EXTINCIÓN DE LAS INSCRIPCIONES444", "Se deroga.",
                               "444 Articulo derogado el 13/abr/2009.", "Artículo 3008445"]


def _pasos(paginas: list[str]) -> str:
    paginas = _rotulo_con_guion_y_llamada(paginas)
    paginas = _por_renglones(_nota_tras_su_llamada)(paginas)
    texto = "\n".join(paginas)
    return _sin_marca_tras_el_rotulo(_marca_de_nota_en_el_rotulo(texto))


def test_rotulo_con_guion_y_llamada_pegada():
    assert _rotulo_con_guion_y_llamada(["Artículo 477-Bis151\nTambién", "Artículo 610-bis207\nLas"]) == [
        "Artículo 477 Bis151\nTambién", "Artículo 610 Bis207\nLas"]
    # Sin llamada, el rótulo queda como está.
    assert _rotulo_con_guion_y_llamada(["Artículo 477-Bis\nTambién"]) == ["Artículo 477-Bis\nTambién"]
    pagina = "\n".join([
        "Artículo 477",
        "Consanguinidad es el parentesco entre personas que descienden de",
        "un mismo progenitor.",
        "Artículo 477-Bis151",
        "También existirá parentesco por consanguinidad entre el hijo",
        "producto de la reproducción asistida.",
        "Artículo 478",
        "Otro texto.",
        "151 Artículo adicionado el 13/dic/2004.",
    ])
    salida = _pasos([pagina]).split("\n")
    assert "Artículo 477-Bis151" not in salida
    k = next(i for i, x in enumerate(salida) if x.startswith("Artículo 477 Bis"))
    assert salida[k].strip() == "Artículo 477 Bis"
    assert "151 Artículo adicionado el 13/dic/2004." in salida[k:salida.index("Artículo 478")]
    assert not any(x.strip() == "151" or x.startswith("151 También") for x in salida)


def test_fraccion_derogada_con_la_llamada_tras_el_numeral():
    pagina = "\n".join([
        "III. Los nombres, apellidos, profesiones y domicilios de dos testigos;",
        "IV. 292",
        "Se deroga.",
        "V. La disolución del matrimonio anterior;",
    ])
    assert _fraccion_derogada_con_llamada([pagina]) == ["\n".join([
        "III. Los nombres, apellidos, profesiones y domicilios de dos testigos;",
        "IV. Se deroga.292",
        "V. La disolución del matrimonio anterior;",
    ])]
    # Una fracción con texto tras la llamada no se toca.
    otra = "IV. 292\nLos demás casos."
    assert _fraccion_derogada_con_llamada([otra]) == [otra]


def test_ordinal_siguiente_empieza_parrafo():
    texto = "\n".join([
        "1º Que no sea contraria al orden público;",
        "2º Que con ella no se perjudiquen derechos de persona extraña al",
        "derecho renunciado;",
        "3º Que se haga por escrito en todo caso; y,",
        "4º Que si se hace por convenio:",
        "a) Se exprese la renuncia en palabras claras y precisas; y,",
    ])
    salida = _corte_antes_del_ordinal(texto).split("\n")
    k = salida.index("4º Que si se hace por convenio:")
    assert salida[k - 1] == "" and salida[k - 2] == "3º Que se haga por escrito en todo caso; y,"
    # Una cita del ordinal sin el elemento anterior no corta.
    cita = "lo dispuesto en el artículo 12, fracción,\n2º Párrafo de la ley."
    assert _corte_antes_del_ordinal(cita) == cita
