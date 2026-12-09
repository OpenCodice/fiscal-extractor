"""Puebla: las notas de reforma son notas al pie y cortaban el párrafo que sigue
en la página siguiente; la marca de la nota pegada al rótulo dejaba un párrafo
suelto ('16') o un artículo dentro de otro ('Artículo 8-A22'); una nota sin
punto final que acaba en su fecha se comía el resto del artículo. Renglones
tomados de los PDF del Código de Justicia para Adolescentes, el Código de
Instituciones y Procesos Electorales, el Código Fiscal y el de Procedimientos
Civiles (sin red ni PDF)."""
import re

import pytest

from extractor.estatales import puebla
from extractor.parsers import articulado
from extractor.perfil import ESTATAL_BASE, FEDERAL, Perfil, Rasgo

_notas_al_pie = puebla._por_renglones(puebla._notas_al_pie_tras_el_parrafo)
_nota_de_encabezado = puebla._por_renglones(puebla._nota_de_encabezado_con_su_encabezado)


def test_notas_al_pie_pasan_tras_el_parrafo_que_sigue_en_la_otra_pagina():
    paginas = [
        "Artículo 6\nLas disposiciones previstas en el presente Código, se seguirán\n"
        "edad penal. Igualmente se aplicarán a quienes sean acusados\n"
        "7 Fracción reformada el 17/jun/2011\n8 Fracción reformada el 17/jun/2011\n"
        "9 Fracción adicionada el 17/jun/2011",
        "después de haber cumplido la edad penal, siempre y cuando la\n"
        "sea continuada o permanente.\nArtículo 7\nLos adolescentes sujetos",
    ]
    assert _notas_al_pie(paginas) == [
        "Artículo 6\nLas disposiciones previstas en el presente Código, se seguirán\n"
        "edad penal. Igualmente se aplicarán a quienes sean acusados",
        "después de haber cumplido la edad penal, siempre y cuando la\n"
        "sea continuada o permanente.\n7 Fracción reformada el 17/jun/2011\n"
        "8 Fracción reformada el 17/jun/2011\n9 Fracción adicionada el 17/jun/2011\n"
        "Artículo 7\nLos adolescentes sujetos",
    ]


def test_notas_al_pie_tras_un_parrafo_cerrado_no_se_mueven():
    paginas = ["Artículo 30\nla Ley de Responsabilidades y demás disposiciones aplicables.\n"
               "15 Artículo reformado el 04/feb/2011",
               "Artículo 33\nEn el ejercicio de las funciones"]
    assert _notas_al_pie(paginas) == paginas


def test_la_nota_que_envuelve_se_mueve_entera():
    paginas = [
        "total de la votación valida emitida en cualquiera de las elecciones que\n"
        "140 Fracción adicionada el 03/ago/2009, reformada el 20/feb/2012 y el\n"
        "22/ago/2015.\n141 Fracción reformada el 03/ago/2009, el 20/feb/2012 y el 22/ago/2015.",
        "se celebren para la renovación del Poder Ejecutivo.\nArtículo 48\nEl financiamiento",
    ]
    salida = _notas_al_pie(paginas)
    texto = "\n".join(salida)
    assert "elecciones que\nse celebren para la renovación del Poder Ejecutivo.\n140 Fracción" in texto
    assert "y el\n22/ago/2015.\n141 Fracción" in texto
    assert texto.index("141 Fracción") < texto.index("Artículo 48")


def test_un_numero_que_no_sigue_la_numeracion_de_las_notas_no_es_nota():
    paginas = ["5 Fracción reformada el 1/ene/2020.\nel plazo de",
               "16 Fracción de este artículo, contado desde\nel día siguiente."]
    # La primera nota es la 5: un '16 Fracción…' que no sigue (y no dice la
    # reforma) es texto, y no se mueve.
    assert _notas_al_pie(paginas) == paginas


def test_nota_de_denominacion_va_tras_su_encabezado():
    paginas = ["lograr técnica y progresivamente su adaptación familiar y social.\n"
               "Sección Segunda\nOrganización 133\nARTÍCULO 224\nEl Centro de Internamiento\n"
               "de su reingreso en su caso, su conducta, medidas disciplinarias, así\n"
               "133 Denominación reformada el 04/feb/2011\n134 Artículo reformado el 04/feb/2011",
               "como los estímulos que prevean los reglamentos;"]
    texto = "\n".join(_nota_de_encabezado(_notas_al_pie(paginas)))
    assert "Organización 133\n133 Denominación reformada el 04/feb/2011\nARTÍCULO 224" in texto
    assert "así\ncomo los estímulos que prevean los reglamentos;\n134 Artículo reformado" in texto


def test_nota_de_capitulo_va_tras_el_nombre_del_capitulo():
    lineas = ["representación proporcional.211", "CAPÍTULO IV 212", "DE LOS FRENTES 213",
              "Artículo 68 Bis", "Texto que sigue", "212 Capítulo adicionado el 20/feb/2012.",
              "213 Denominación reformada el 22/ago/2015."]
    assert [str(x) for x in puebla._nota_de_encabezado_con_su_encabezado(lineas)] == [
        "representación proporcional.211", "CAPÍTULO IV 212", "DE LOS FRENTES 213",
        "212 Capítulo adicionado el 20/feb/2012.", "213 Denominación reformada el 22/ago/2015.",
        "Artículo 68 Bis", "Texto que sigue"]


def test_marca_de_nota_tras_el_rotulo_se_quita():
    f = puebla._sin_marca_tras_el_rotulo
    nota = "\n15 Artículo reformado el 04/feb/2011\n16 Artículo reformado el 04/feb/2011"
    assert f("Artículo 31 15\nEl Magistrado." + nota).split("\n")[:2] == ["Artículo 31", "El Magistrado."]
    assert f("Artículo 34.\n16\nLa Secretaría." + nota).split("\n")[:2] == ["Artículo 34.", "La Secretaría."]
    assert f("Artículo 22\n16 Las partes en el primer escrito" + nota).split("\n")[:2] == [
        "Artículo 22", "Las partes en el primer escrito"]
    fiscal = "\n22 Artículo adicionado el 31/dic/2014.\n122 Artículo adicionado el 11/dic/2000."
    assert f("Artículo 8-A22\nPara efectos" + fiscal).split("\n")[:2] == ["Artículo 8-A", "Para efectos"]
    assert f("Artículo 24 A122 En el caso de que" + fiscal).split("\n")[:2] == [
        "Artículo 24-A", "En el caso de que"]
    assert f("Artículo 201 Quinquies\n16\nA. Son prerrogativas" + nota).split("\n")[:2] == [
        "Artículo 201 Quinquies", "A. Son prerrogativas"]


def test_sin_su_nota_el_numero_tras_el_rotulo_se_queda():
    f = puebla._sin_marca_tras_el_rotulo
    for t in ("Artículo 31 15\nEl Magistrado.", "Artículo 34.\n16\nLa Secretaría.",
              "Artículo 24 A122 En el caso de que"):
        assert f(t) == t


def test_corte_tras_marca_pegada_al_punto():
    f = puebla._corte_tras_marca_pegada
    t = ("funciones o cargos públicos del mismo tipo.18\nSe entenderá que las acciones\n"
         "18 Párrafo reformado el 29/jul/2020.")
    assert f(t).split("\n")[:3] == ["funciones o cargos públicos del mismo tipo.18", "",
                                    "Se entenderá que las acciones"]
    # Sin la nota, el número es texto y no corta.
    assert f("la fracción I del apartado 2.18\nSe entenderá") == "la fracción I del apartado 2.18\nSe entenderá"


def test_nota_envuelta_en_un_renglon():
    f = puebla._nota_en_un_renglon
    t = ("101 Párrafo reformado el 17/dic/1993; el 31/mar/2006; el 31/dic/2014\ny el 6/dic/2019.\n"
         "102 Párrafo adicionado el 06/dic/1996; reformado el 10/dic/2010, el\n"
         "30/dic/2011; el 30/dic/2013 y el 31/jul/2025.\n"
         "349 Fracción adicionando el 03/dic/1991 y 10/dic/2010\nfue reformado su primer párrafo.\n"
         "9 Fracción adicionada el 17/jun/2011\ndespués de haber cumplido la edad penal, siempre")
    assert f(t).split("\n") == [
        "101 Párrafo reformado el 17/dic/1993; el 31/mar/2006; el 31/dic/2014 y el 6/dic/2019.",
        "102 Párrafo adicionado el 06/dic/1996; reformado el 10/dic/2010, el "
        "30/dic/2011; el 30/dic/2013 y el 31/jul/2025.",
        "349 Fracción adicionando el 03/dic/1991 y 10/dic/2010 fue reformado su primer párrafo.",
        "9 Fracción adicionada el 17/jun/2011",
        "después de haber cumplido la edad penal, siempre"]


def test_notas_con_erratas_y_partes_nuevas():
    n = re.compile(puebla.NOTAS)
    for t in ("482 Tercer párrafo derogado el 30/dic/2013.", "429Párrafo reformado el 31/dic/2014",
              "96 Artículo reformad0 el 25/ene/2008 y el 27/jun/2011.", "244 Artículo rformado el 22/ago/2015.",
              "130 Denominación reformad1 el 04/feb/2011", "349 Fracción adicionando el 03/dic/1991",
              "110 Acápite reformado el 25/nov/2015.", "39 Punto derogado el 5/ago/2024.",
              "34 Numeral reformado el 31/jul/2025."):
        assert n.match(t), t
    for t in ("14 de octubre de 2022 Artículo reformado", "11 Las personas titulares de las Notarías"):
        assert not n.match(t), t


_ARTICULO_124 = ("Artículo 124\nEl Coordinador tendrá las funciones siguientes:\n"
                 "II.- Coordinar que emita el Instituto\nElectoral;486\n"
                 "485 Fracción reformada el 05/dic/2003\nIII.- Coadyuvar con el Consejero;\n"
                 "IV.- Otra cosa.\nArtículo 125\nEl Coordinador.\n")


def _cuerpo_124(perfil: Perfil) -> str:
    unidades = articulado.parse_texto(_ARTICULO_124, start=124, perfil=perfil,
                                      epigrafe_max=articulado.EPIGRAFE_MAX_ESTATAL,
                                      notas=re.compile(puebla.NOTAS))
    return unidades[0].cuerpo


def test_nota_cerrada_con_su_fecha_no_se_come_el_articulo():
    cuerpo = _cuerpo_124(puebla.PERFIL)
    assert "III.- Coadyuvar con el Consejero;" in cuerpo and "IV.- Otra cosa." in cuerpo
    # Sin el rasgo (los demás estados), la lectura no cambia.
    assert "III.- Coadyuvar" not in _cuerpo_124(ESTATAL_BASE)


def _renglon(texto: str, top: float, x1: float) -> dict:
    return {"texto": texto, "top": top, "x0": 113.4, "x1": x1, "palabra": 10.0,
            "margen": 527, "justificada": True}


@pytest.mark.parametrize("perfil, sigue", [(puebla.PERFIL, True), (ESTATAL_BASE, None)])
def test_renglon_sigue_con_palabra_de_una_letra(perfil, sigue):
    a = "existencia de pabellones o sectores de distinción, a los que se destine"
    b = "a los internos en función de su capacidad económica y mediante el"
    pagina = [_renglon("VII.-Se prohíbe todo castigo consistente en torturas o tratamientos", 306.3, 526.8),
              _renglon("crueles, con uso de violencia, en perjuicio del interno, así como la", 320.4, 526.8),
              _renglon(a, 334.4, 519.6), _renglon(b, 360.6, 526.9),
              _renglon("pago de ciertas cuotas o pensiones;", 374.6, 321.0)]
    texto = "\n".join(r["texto"] for r in pagina)
    cortes = articulado.cortes_geometricos([pagina], texto, paso=14.1, perfil=perfil)
    if sigue:
        assert cortes[(a, b)] is False
    else:
        assert cortes.get((a, b)) is not False


def test_pasos_de_pagina_solo_en_un_perfil_estatal():
    with pytest.raises(ValueError):
        Perfil(pre_paginas=(lambda p: p,))
    assert not FEDERAL.pre_paginas and not ESTATAL_BASE.pre_paginas
    assert Rasgo.NOTA_CERRADA_CON_FECHA in puebla.PERFIL.rasgos
