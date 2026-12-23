"""Michoacán (`Rasgo.ORDINAL_VIGESIMO`): 'Capítulo Vigésimo' es un encabezado.

En el Código de Justicia Administrativa, el rótulo 'Capítulo Vigésimo', su
nombre en dos renglones y la nota del capítulo quedaban como últimos párrafos
del artículo 319, porque 'Vigésimo' no estaba entre los ordinales del rótulo.
"""
import re

from extractor.estatales import michoacan
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE

TEXTO = """Artículo 319. Se exceptúan del párrafo anterior, los Agentes del Ministerio Público.
(ADICIONADO CON LOS ARTÍCULOS QUE LO INTEGRAN, P.O. 18 DE JULIO
DE 2017)
Capítulo Vigésimo
Cumplimiento y Ejecución de Sanciones por Faltas Administrativas Graves y
Faltas de Particulares
(ADICIONADO, P.O. 18 DE JULIO DE 2017)
Artículo 320. Las sanciones económicas impuestas por este Tribunal constituirán
créditos fiscales.
"""

NOTAS = re.compile(michoacan.NOTAS_PREVIAS)


def _unidades(perfil):
    return parse_texto(TEXTO, start=319, notas=NOTAS, notas_previas=NOTAS, perfil=perfil)


def test_capitulo_vigesimo_es_estructura():
    u319, u320 = _unidades(michoacan.PERFIL)
    assert "Capítulo Vigésimo" not in u319.cuerpo
    assert "CON LOS ARTÍCULOS" not in u319.cuerpo
    assert u319.cuerpo.rstrip().endswith("Ministerio Público.")
    assert u320.capitulo == ("Capítulo Vigésimo. Cumplimiento y Ejecución de Sanciones por "
                             "Faltas Administrativas Graves y Faltas de Particulares")
    assert "(ADICIONADO, P.O. 18 DE JULIO DE 2017)" in u320.cuerpo


def test_otros_estados_no_lo_leen():
    u319, _ = _unidades(ESTATAL_BASE)
    assert "Capítulo Vigésimo" in u319.cuerpo
