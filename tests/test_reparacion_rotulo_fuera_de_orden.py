"""El rótulo de un artículo que el PDF imprime fuera del orden de su numeración
(`Rasgo.ROTULO_FUERA_DE_ORDEN`): Código Fiscal de Michoacán (10, 12, 11, 13) y
Código Fiscal de Chiapas ('Artículo 259 A.-' entre el 250 y el 251)."""
import re

from extractor.estatales import chiapas, michoacan
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE, Rasgo

MICHOACAN = """ARTICULO 10. Las contribuciones se causan conforme se realizan las situaciones
jurídicas o de hecho.
(REFORMADO [N. DE E. ADICIONADO], P.O. 30 DE DICIEMBRE DE 2014)
El pago de derechos, se sujetará a los siguientes supuestos:
I. Su entero deberá ser previo a la prestación de los servicios; y,
II. En el plazo que expresamente se señalen en la Ley o la Ley de Ingresos del
Estado.
ARTICULO 12. La circunstancia de que por error de liquidación se deje de cobrar
alguna cantidad por concepto de créditos fiscales, no exime a los contribuyentes.
(REFORMADO, P.O. 31 DE DICIEMBRE DE 2020)
ARTICULO 11. Ningún gravamen podrá recaudarse si no está previsto en la Ley o
en la Ley de Ingresos o por ley posterior a ella.
(REFORMADO, P.O. 30 DE DICIEMBRE DE 2014)
ARTICULO 13. Las leyes fiscales entrarán en vigor al día siguiente de su publicación.
ARTICULO 14. Otro texto.
"""

CHIAPAS = """Artículo 250.- Las agencias de venta de vehículos automotores, estarán obligados a llevar el registro de sus
operaciones de compraventa y consignación.
(ADICIÓN PUBLICADA MEDIANTE P.O. NÚM.202, 2ª. SECC. DE FECHA 31 DE DICIEMBRE DE 2021).
Artículo 259 A.- Los sujetos de este impuesto están obligados a presentar ante la Secretaría
aviso al Registro Estatal de Contribuyentes.
Permitir la práctica de visitas de inspección y auditoria.
Artículo 251.- Es objeto de este impuesto, la obtención de ingresos o premios.
Artículo 252.- Otro texto.
"""


def _claves(us):
    return [(u.numero, u.letra) for u in us]


def _michoacan(perfil):
    notas = re.compile(michoacan.NOTAS_PREVIAS)
    return parse_texto(MICHOACAN, 10, estatal=True, notas=notas, notas_previas=notas, perfil=perfil)


def _chiapas(perfil):
    notas = re.compile(chiapas.NOTAS_PREVIAS)
    return parse_texto(CHIAPAS, 250, estatal=True, notas=notas, notas_previas=notas, perfil=perfil)


def test_michoacan_articulo_12_antes_del_11():
    us = _michoacan(michoacan.PERFIL_POR_LEY["codigo-fiscal"])
    assert _claves(us) == [(10, ""), (12, ""), (11, ""), (13, ""), (14, "")]
    diez = next(u for u in us if u.numero == 10)
    assert "ARTICULO 12" not in diez.cuerpo
    doce = next(u for u in us if u.numero == 12)
    assert "La circunstancia de que por error" in doce.cuerpo


def test_chiapas_259_a_entre_250_y_251():
    us = _chiapas(chiapas.PERFIL_POR_LEY["codigo-fiscal"])
    assert _claves(us) == [(250, ""), (259, "A"), (251, ""), (252, "")]
    assert "259 A" not in us[0].cuerpo
    assert "Los sujetos de este impuesto" in us[1].cuerpo


def test_sin_el_rasgo_sigue_como_antes():
    assert Rasgo.ROTULO_FUERA_DE_ORDEN not in ESTATAL_BASE.rasgos
    us = _chiapas(chiapas.PERFIL)
    assert _claves(us) == [(250, ""), (251, ""), (252, "")]


def test_una_cita_no_es_rotulo_fuera_de_orden():
    t = """ARTICULO 10. Texto del diez.
ARTICULO 12 de este Código se aplicará.
ARTICULO 11. Texto del once.
"""
    us = parse_texto(t, 10, estatal=True, perfil=michoacan.PERFIL_POR_LEY["codigo-fiscal"])
    assert _claves(us) == [(10, ""), (11, "")]


def test_rotulo_que_vuelve_a_aparecer_no_es_fuera_de_orden():
    t = """ARTICULO 10. Texto del diez.
ARTICULO 12. Texto citado.
ARTICULO 11. Texto del once.
ARTICULO 12. Texto del doce.
"""
    us = parse_texto(t, 10, estatal=True, perfil=michoacan.PERFIL_POR_LEY["codigo-fiscal"])
    assert _claves(us) == [(10, ""), (11, ""), (12, "")]
