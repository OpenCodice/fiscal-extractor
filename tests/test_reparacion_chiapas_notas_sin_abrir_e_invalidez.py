"""Chiapas: la nota de reforma sin su paréntesis de apertura y con 'PUBLICADA EN
EL P. O.' (Ley del Servicio Civil, antes del 12 y del 108 al 163) es la nota
previa del artículo que sigue, no un párrafo del anterior; y la nota de invalidez
de la SCJN que el Código de Organización del Poder Judicial pone tras el nombre
de un capítulo y antes del rótulo (79, 230, 238) es del artículo, no se pierde
con la estructura."""
import re

from extractor.estatales import chiapas
from extractor.parsers.articulado import parse_texto

_SERVICIO = "chiapas/ley-del-servicio-civil-del-estado-y-los-municipios-de-chiapas"
_ORGANIZACION = "chiapas/codigo-de-organizacion-del-poder-judicial"


def _doc(clave):
    return next(d for d in chiapas.LEYES + [d for d, _ in chiapas.FUERA] if d.clave == clave)


def _parse(texto, doc):
    return parse_texto(texto, huecos=True, estatal=True, notas=re.compile(doc.notas),
                       notas_previas=re.compile(doc.notas_previas), perfil=chiapas.PERFIL)


def _parrafos(u):
    return [p.strip() for p in u.cuerpo.strip().split("\n\n")]


_TEXTO_SERVICIO = """\
ARTÍCULO 106.- LOS TRABAJADORES PODRÁN COMPARECER POR SÍ O POR
REPRESENTANTES ACREDITADOS MEDIANTE SIMPLE CARTA PODER.
(ADICIÓN PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)
ARTÍCULO 107.- LOS TITULARES PODRÁN HACERSE REPRESENTAR POR APODERADOS
QUE ACREDITEN ESE CARÁCTER MEDIANTE SIMPLE OFICIO.
ADICIÓN PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)
ARTÍCULO 108.- LAS PARTES PODRÁN COMPARECER ACOMPAÑADAS DE LOS ASESORES
QUE A SU INTERÉS CONVENGA.
ADICIÓN PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)
CAPÍTULO SEGUNDO
DE LAS NOTIFICACIONES
ADICIÓN PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)
ARTÍCULO 109.- LAS PARTES DEBERÁN SEÑALAR DOMICILIO PARA RECIBIR NOTIFICACIONES.
REFORMA PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.
ARTÍCULO 110.- EN NINGÚN CASO SERÁN RENUNCIABLES LAS DISPOSICIONES DE ESTA LEY.
"""


def test_nota_sin_abrir_publicada_en_el_p_o_es_nota_previa():
    doc = _doc(_SERVICIO)
    us = _parse(_TEXTO_SERVICIO, doc)
    por = {u.numero: u for u in us}
    assert [u.numero for u in us] == [106, 107, 108, 109, 110]
    for n in (107, 108, 109):
        assert "PUBLICADA" not in _parrafos(por[n])[-1], por[n].cuerpo
    for n in (108, 109):
        assert _parrafos(por[n])[1] == (
            "ADICIÓN PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)")
    assert _parrafos(por[110])[1].startswith("REFORMA PUBLICADA EN EL P. O.")
    assert _parrafos(por[110])[2].startswith("EN NINGÚN CASO")


def test_la_nota_sin_abrir_solo_la_lee_esa_ley():
    nota = "ADICIÓN PUBLICADA EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)"
    assert re.match(_doc(_SERVICIO).notas_previas, nota)
    assert not re.match(chiapas.NOTAS_PREVIAS, nota)
    # Un párrafo en mayúsculas que cita una publicación no es nota.
    assert not re.match(_doc(_SERVICIO).notas_previas,
                        "LA REFORMA PUBLICADA EN EL P. O. SE APLICARÁ A LOS TRABAJADORES.")


_TEXTO_ORGANIZACION = """\
Artículo 78. Los Juzgados de Primera Instancia conocerán de los asuntos.
CAPÍTULO VII
DE LAS ATRIBUCIONES DE LOS JUZGADOS DE PRIMERA INSTANCIA
ESPECIALIZADOS EN JUSTICIA PARA ADOLESCENTES
(EL 11 DE JULIO DE 2022, EL PLENO DE LA SUPREMA CORTE DE JUSTICIA DE LA NACIÓN, EN EL
RESOLUTIVO SEGUNDO DE LA SENTENCIA DICTADA AL RESOLVER LA ACCIÓN DE
INCONSTITUCIONALIDAD 260/2020, PROMOVIDA POR LA COMISIÓN NACIONAL DE LOS DERECHOS
HUMANOS, DECLARÓ LA INVALIDEZ DE LA PORCIÓN NORMATIVA TACHADA EN ESTE PÁRRAFO, LA
CUAL ENTRO EN VIGENCIA EL DÍA 12 DE JULIO DE 2022, FECHA QUE FUE NOTIFICADA A ESTE
PODER LEGISLATIVO).
(Reforma publicada mediante P.O. número 303 de fecha 13 de septiembre de 2023.)
Artículo 79. Las atribuciones de los Juzgados de Primera Instancia Especializados
en Justicia para Adolescentes, serán las previstas en la Ley Nacional.
"""


def test_nota_de_invalidez_tras_el_capitulo_es_del_articulo():
    us = _parse(_TEXTO_ORGANIZACION, _doc(_ORGANIZACION))
    u78, u79 = us
    assert "SUPREMA CORTE" not in u78.cuerpo
    assert "SUPREMA CORTE" not in u79.capitulo
    parrafos = _parrafos(u79)
    assert parrafos[0] == "Artículo 79."
    assert parrafos[1].startswith("(EL 11 DE JULIO DE 2022, EL PLENO DE LA SUPREMA CORTE")
    assert parrafos[1].endswith("PODER LEGISLATIVO).")
    assert parrafos[2] == "(Reforma publicada mediante P.O. número 303 de fecha 13 de septiembre de 2023.)"
    assert parrafos[3].startswith("Las atribuciones")
