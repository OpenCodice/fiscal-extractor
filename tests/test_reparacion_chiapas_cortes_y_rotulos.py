"""Chiapas: párrafo cerrado al pie de la página en un renglón corto (Ley Orgánica
de la Administración Pública, 14), rótulo abreviado con letra u ordinal latino
(Código de Procedimientos Civiles, 280 Bis, 479-A y 848 Septimus) y notas sin
paréntesis (Ley de Desarrollo Constitucional en Materia de Gobierno y
Administración Municipal, 62 y 212 Bis)."""
import re

from extractor.estatales import chiapas
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo


def _renglon(texto, top, x1, palabra, margen=546.0):
    return {"texto": texto, "top": top, "x0": 70.9, "x1": x1, "palabra": palabra,
            "margen": margen, "justificada": True}


_PAGINAS = [
    [
        _renglon("Artículo 14.- Las y los titulares de las Dependencias y Entidades, al tomar posesión del",
                 638.1, 545.6, 48.4),
        _renglon("cargo, en un término de quince días, deberán levantar un inventario sobre los bienes y",
                 651.9, 545.4, 36.4),
        _renglon("documentos recibidos que se encuentren en posesión de éstas, el que deberán de",
                 665.7, 545.7, 68.5),
        _renglon("registrar ante las instancias competentes, quienes se encargarán de verificarlo.",
                 679.5, 492.4, 47.0),
    ],
    [
        _renglon("Asimismo, serán responsables de la posesión, vigilancia y conservación de los bienes de",
                 72.3, 550.0, 58.4, margen=550.0),
        _renglon("propiedad estatal que administren, estando obligados a poner toda diligencia en su",
                 86.1, 550.2, 56.4, margen=550.0),
    ],
]
_TEXTO = "\n".join(r["texto"] for p in _PAGINAS for r in p)
_PAR = ("registrar ante las instancias competentes, quienes se encargarán de verificarlo.",
        "Asimismo, serán responsables de la posesión, vigilancia y conservación de los bienes de")


def test_parrafo_cerrado_al_pie_corto_abre_parrafo_en_la_pagina_siguiente():
    perfil = chiapas.PERFIL_POR_LEY["ley-organica-de-la-administracion-publica"]
    assert perfil.lee(Rasgo.PARRAFO_CERRADO_AL_PIE_CORTO)
    assert cortes_geometricos(_PAGINAS, _TEXTO, paso=13.8, perfil=perfil)[_PAR] is True


def test_sin_el_rasgo_sigue_el_mismo_parrafo():
    assert not chiapas.PERFIL.lee(Rasgo.PARRAFO_CERRADO_AL_PIE_CORTO)
    assert cortes_geometricos(_PAGINAS, _TEXTO, paso=13.8, perfil=chiapas.PERFIL)[_PAR] is False
    assert cortes_geometricos(_PAGINAS, _TEXTO, paso=13.8, perfil=ESTATAL_BASE)[_PAR] is False


def test_renglon_que_llega_al_margen_no_abre_parrafo():
    perfil = chiapas.PERFIL_POR_LEY["ley-organica-de-la-administracion-publica"]
    paginas = [list(_PAGINAS[0]), _PAGINAS[1]]
    paginas[0][-1] = dict(paginas[0][-1], x1=540.0)
    assert cortes_geometricos(paginas, _TEXTO, paso=13.8, perfil=perfil)[_PAR] is False


def test_rotulo_abreviado_con_letra_tras_su_nota():
    texto = ("EN EL TERMINO DE NUEVE DIAS.\n"
             "(REFORMADO PRIMER PÁRRAFO, P.O. 9 DE NOVIEMBRE DE 2004)\n"
             "ART. 280-BIS.- AL PRESENTAR LA DEMANDA, EXPRESAMENTE PODRA\n"
             "(ADICIONADO, P.O. 4 DE AGOSTO DE 1993)\n"
             "ART. 479-A.- EN LOS PROCEDIMIENTOS DE ARRENDAMIENTO\n"
             "(ADICIONADO, P.O. 14 DE MARZO DE 2007)\n"
             "ART. 848 SEPTIMUS. EL QUE SE OPONGA AL TRAMITE NOTARIAL\n")
    salida = chiapas._rotulo_abreviado_con_letra(texto)
    assert "\nARTÍCULO 280-BIS.- AL PRESENTAR" in salida
    assert "\nARTÍCULO 479-A.- EN LOS" in salida
    assert "\nARTÍCULO 848 SEPTIMUS. EL QUE" in salida
    assert chiapas._rotulo_abreviado_con_letra(salida) == salida
    assert chiapas._rotulos_abreviados_con_letra([texto]) == [salida]
    assert chiapas._rotulos_abreviados_con_letra in chiapas.PERFIL.pre_paginas


def test_rotulo_abreviado_sin_nota_previa_no_cambia():
    texto = "CONFORME AL\nART. 280-BIS.- DE ESTE CODIGO\n"
    assert chiapas._rotulo_abreviado_con_letra(texto) == texto


def test_notas_sin_parentesis_de_la_ley_municipal():
    doc = next(d for d in chiapas.LEYES if d.clave.endswith(
        "ley-de-desarrollo-constitucional-en-materia-de-gobierno-y-administracion-municipal"))
    for nota in ("Adición publicada mediante P.O. número 033 de fecha 08 de mayo del año 2019.",
                 "Reforma publicada mediante P.O. número 033 de fecha 08 de mayo del año 2019.",
                 "Adición publicada mediante P.O. número 233 de fecha 13 de julio del año 2022. Decreto num. 153"):
        assert re.match(doc.notas_previas, nota)
        assert re.match(doc.notas, nota)
    assert not re.match(doc.notas_previas, "Adición publicada mediante el decreto de la Ley.")
    otra = next(d for d in chiapas.LEYES if d.clave.endswith("ley-organica-de-la-administracion-publica"))
    assert otra.notas_previas == chiapas.NOTAS_PREVIAS


def _ley(sufijo):
    return next(d for d in chiapas.LEYES if d.clave == f"chiapas/{sufijo}")


def test_nota_sin_abrir_del_codigo_de_procedimientos_civiles():
    doc = _ley("codigo-de-procedimientos-civiles")
    assert re.match(doc.notas_previas, "ADICIONADO, P.O. 27 DE JUNIO DE 2007)")
    assert not re.match(doc.notas_previas, "ADICIONADO EL CAPITULO, SEGUN LO DISPUESTO.")
    assert not re.match(_ley("codigo-penal").notas_previas, "ADICIONADO, P.O. 27 DE JUNIO DE 2007)")


def test_nota_de_titulo_del_codigo_penal():
    doc = _ley("codigo-penal")
    nota = "(Título adicionado mediante P.O. Núm. 131 de fecha 14 de octubre de 2020. Decreto 005)"
    assert re.match(doc.notas_previas, nota) and re.match(doc.notas, nota)
    assert not re.match(_ley("codigo-de-procedimientos-civiles").notas_previas, nota)
