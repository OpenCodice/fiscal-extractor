"""Yucatán: el epígrafe del rótulo que abre con artículo ('Artículo 20. La
evaluación de los educandos', Ley de Educación) es epígrafe si el renglón no
llega al margen; y 'Artículos transitorios:' (con dos puntos, Ley del Sistema
Estatal Anticorrupción) cierra el articulado."""
import re

from extractor.estatales import yucatan
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE

_ARTICULOS = "\n".join(
    f"Artículo {n}. Epígrafe número {n}\nTexto del artículo {n}.\nArtículo adicionado D.O. 06-09-2021"
    for n in range(1, 12))


def _parse(texto, perfil=yucatan.PERFIL):
    us = parse_texto(texto, 1, notas=re.compile(yucatan.NOTAS), perfil=perfil)
    return {(u.numero, u.ordinal): u for u in us}


_EDUCACION = _ARTICULOS + """
Artículo 12. La evaluación de los educandos
La evaluación de los educandos será integral y comprenderá, entre otros, la
valoración de los conocimientos.
Artículo 13. El proceso educativo
El proceso educativo que se genere a partir de la aplicación de los planes y
programas de estudio se basará en la libertad.
Artículo 14. Para la atención de los delitos de Extorsión, la Fiscalía General
del Estado de Yucatán contará con una Unidad Administrativa Especializada.
Artículo 15. Los programas que se ejecutarán
Las autoridades educativas formularán los programas.
"""


def test_epigrafe_corto_que_abre_con_articulo():
    por = _parse(_EDUCACION)
    doce, trece = por[(12, "")], por[(13, "")]
    assert doce.epigrafe == "La evaluación de los educandos"
    assert not doce.cuerpo.split("\n\n")[0].strip().endswith("educandos")
    assert "La evaluación de los educandos será integral" in doce.cuerpo
    assert trece.epigrafe == "El proceso educativo"
    assert "El proceso educativo que se genere" in trece.cuerpo
    # El renglón que llega al margen sigue siendo el primero del texto.
    assert not por[(14, "")].epigrafe
    assert "Para la atención de los delitos de Extorsión" in por[(14, "")].cuerpo
    # Con un verbo en futuro tampoco es epígrafe.
    assert not por[(15, "")].epigrafe
    assert "Los programas que se ejecutarán" in por[(15, "")].cuerpo


_ANTICORRUPCION = _ARTICULOS + """
Artículo 12. Respuesta
Toda la información relacionada con las recomendaciones deberá estar contemplada
en los informes anuales del comité coordinador.
Artículos transitorios:
Primero. Entrada en vigor
Este decreto entrará en vigor el 19 de julio de 2017.
Y, por tanto, mando se imprima, publique y circule para su conocimiento
y debido cumplimiento.
"""


def test_transitorios_con_dos_puntos_cierran_el_articulado():
    doce = _parse(_ANTICORRUPCION)[(12, "")]
    assert "informes anuales del comité coordinador." in doce.cuerpo
    assert "transitorios" not in doce.cuerpo
    assert "Entrada en vigor" not in doce.cuerpo
    assert "debido cumplimiento" not in doce.cuerpo


def test_sin_el_rasgo_no_cambia():
    doce = _parse(_ANTICORRUPCION, ESTATAL_BASE)[(12, "")]
    assert "transitorios" in doce.cuerpo
