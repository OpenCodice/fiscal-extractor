"""Opción `enlace_onclick`: índices que enlazan el PDF en un `onclick`
(`<tr onclick="goToUrl('….pdf?v=…')">`, Congreso de Chiapas) y no en un `href`."""
import pytest

from extractor import fuentes
from extractor.estatales import ley
from extractor.registro import a_dict, de_dict

INDICE = "https://web.congresochiapas.gob.mx/trabajo-legislativo/legislacion-vigente"
BASE = "https://www.congresochiapas.gob.mx/new/Info-Parlamentaria/"

HTML = f"""
<table>
  <tr><th colspan="8">CÓDIGOS</th></tr>
  <tr onclick="goToUrl('{BASE}LEY_0003.pdf?v=MjU=')">
    <td align="center">1</td>
    <td>CÓDIGO CIVIL PARA EL ESTADO DE CHIAPAS</td>
    <td align="center">PERIÓDICO OFICIAL </td>
  </tr>
  <tr onclick="goToUrl('{BASE}LEY_0012.pdf?v=NDE=')">
    <td align="center">4</td>
    <td>CÓDIGO PENAL PARA EL ESTADO DE CHIAPAS</td>
  </tr>
  <tr onclick='goToUrl("{BASE}LEY_0065.pdf")'>
    <td>LEY ORGÁNICA DE LA ADMINISTRACIÓN PÚBLICA DEL ESTADO DE CHIAPAS</td>
  </tr>
</table>
<a href="/aviso.pdf">Aviso</a>
"""


def _ley(numero, **kw):
    return ley("chiapas", f"Ley {numero}", "X", medio="Periódico Oficial del Estado de Chiapas",
               indice=INDICE, patron=rf"/LEY_{numero}\.pdf", **kw)


def _leer(url, via=None):
    assert url == INDICE
    return HTML


def test_onclick_resuelve_pdf_sin_consulta():
    for numero in ("0003", "0012", "0065"):
        doc = _ley(numero, enlace_onclick=True, sin_consulta=True)
        assert fuentes.url_vigente(doc, leer=_leer) == f"{BASE}LEY_{numero}.pdf"


def test_onclick_conserva_consulta_sin_sin_consulta():
    doc = _ley("0003", enlace_onclick=True)
    assert fuentes.url_vigente(doc, leer=_leer) == f"{BASE}LEY_0003.pdf?v=MjU="


def test_onclick_con_fila():
    doc = _ley("\\d{4}", enlace_onclick=True, sin_consulta=True, fila=r"C[ÓO]DIGO PENAL")
    assert fuentes.url_vigente(doc, leer=_leer) == f"{BASE}LEY_0012.pdf"


def test_sin_la_opcion_no_ve_los_onclick():
    with pytest.raises(LookupError):
        fuentes.url_vigente(_ley("0003", sin_consulta=True), leer=_leer)
    # Los href siguen resolviéndose igual, con o sin la opción.
    for kw in ({}, {"enlace_onclick": True}):
        doc = ley("chiapas", "Aviso", "A", medio="P.O.", indice=INDICE, patron=r"/aviso\.pdf", **kw)
        assert fuentes.url_vigente(doc, leer=_leer) == \
            "https://web.congresochiapas.gob.mx/aviso.pdf"


def test_a_dict_de_dict():
    doc = _ley("0003", enlace_onclick=True, sin_consulta=True)
    d = a_dict(doc)
    assert d["enlace_onclick"] is True
    assert de_dict(d) == doc
    sin = _ley("0003")
    assert "enlace_onclick" not in a_dict(sin)
    assert de_dict(a_dict(sin)).enlace_onclick is False
