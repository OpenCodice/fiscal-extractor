"""Artículos absorbidos por el anterior en Veracruz y Yucatán.

- Veracruz: el rótulo pegado a un texto que abre con 'A' ('Artículo 409.-A fin
  de que…', Código Hacendario Municipal); el artículo con letra separada por un
  espacio y solo en su renglón ('ARTICULO 5° A', 'ARTICULO 339 A', Código
  Civil); los ordinales 'SEPTENDECIES' y 'VIDECIES' (Código Civil, 1081).
- Yucatán (Ley de la Fiscalía General): 'Artículos transitorios' en minúscula
  cierra el articulado, y el renglón del rótulo que abre una oración ('Artículo
  11 Ter. Para la atención…') no es su epígrafe.
"""
import re

from extractor.estatales import veracruz, yucatan
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE


def _ver(texto: str, start: int = 1):
    notas = re.compile(veracruz.NOTAS_PREVIAS)
    return parse_texto(texto, start, notas=notas, notas_previas=notas, perfil=veracruz.PERFIL)


def test_rotulo_pegado_a_una_a():
    t = ("Artículo 408.-Corresponde al Ejecutivo del Estado:\n"
         "VI. Las demás que le confieran este Código y otras leyes.\n"
         "Artículo 409.-A fin de que las entidades a que refieren las fracciones II a IV del artículo 400 de este\n"
         "Código, puedan obtener autorización del Ayuntamiento.\n"
         "Artículo 410.-El Ayuntamiento indicará:\n")
    us = _ver(t, 408)
    assert [(u.numero, u.letra) for u in us] == [(408, ""), (409, ""), (410, "")]
    assert "409" not in us[0].cuerpo
    assert "A fin de que las entidades" in us[1].cuerpo.splitlines()[0]


def test_letra_suelta_en_el_renglon_del_rotulo():
    t = ("ARTICULO 339\n"
         "Se deroga.\n"
         "(REFORMADO, G.O. 28 DE JUNIO DE 2012)\n"
         "ARTICULO 339 A\n"
         "El adoptado adquirirá la misma condición que un hijo consanguíneo.\n"
         "(ADICIONADO, G.O. 28 DE JUNIO DE 2012)\n"
         "ARTICULO 339 B\n"
         "La adopción plena es irrevocable.\n"
         "ARTICULO 340\n"
         "Texto del siguiente.\n")
    us = _ver(t, 339)
    assert [(u.numero, u.letra) for u in us] == [(339, ""), (339, "A"), (339, "B"), (340, "")]
    assert us[0].cuerpo.count("ARTICULO") == 1 and "adoptado" not in us[0].cuerpo


def test_ordinales_septendecies_y_videcies():
    t = ("ARTÍCULO 1081 SEXDECIES\n"
         "El superficiante tendrá las siguientes obligaciones.\n"
         "(ADICIONADO, G.O. 3 DE AGOSTO DE 2020)\n"
         "ARTÍCULO 1081 SEPTENDECIES\n"
         "El superficiario tendrá las siguientes obligaciones y derechos:\n"
         "ARTÍCULO 1081 NOVODECIES\n"
         "Texto.\n"
         "(ADICIONADO, G.O. 3 DE AGOSTO DE 2020)\n"
         "ARTÍCULO 1081 VIDECIES\n"
         "El Notario, de forma adicional a los requisitos.\n")
    us = _ver("ARTÍCULO 1081\nUno.\n" + t, 1081)
    assert [u.ordinal for u in us] == ["", "Sexdecies", "Septendecies", "Novodecies", "Videcies"]
    assert us[1].cuerpo.count("ARTÍCULO") == 1 and us[3].cuerpo.count("ARTÍCULO") == 1


_ARTICULOS = "\n".join(
    f"Artículo {n}. Epígrafe número {n}\nTexto del artículo {n}.\nArtículo adicionado D.O. 06-09-2021"
    for n in range(1, 12))
_YUC = _ARTICULOS + """
Artículo 11 Ter. Para la atención de los delitos de Extorsión, la Fiscalía General
del Estado de Yucatán contará con una Unidad Administrativa Especializada en
Delitos de Extorsión dotada de autonomía técnica y operativa para el
conocimiento, investigación y persecución de este delito.
Artículo 11 Quáter. La Vicefiscalía Especializada en Delitos de Tortura y Actos
Crueles, Inhumanos y Degradantes es la Unidad Administrativa Especializada.
Artículo 12. Servicio profesional de carrera
El servicio será de carrera.
Artículo adicionado D.O. 06-09-2021
Artículos transitorios
Primero. Entrada en vigor
Este decreto entrará en vigor el día siguiente al de su publicación.
"""


def _yuc(perfil):
    return parse_texto(_YUC, 1, notas=re.compile(yucatan.NOTAS), perfil=perfil)


def test_yucatan_transitorios_y_rotulo_con_oracion():
    us = _yuc(yucatan.PERFIL)
    por = {(u.numero, u.ordinal): u for u in us}
    ter, quater, doce = por[(11, "Ter")], por[(11, "Quáter")], por[(12, "")]
    assert "Para la atención de los delitos de Extorsión, la Fiscalía General" in ter.cuerpo
    assert not ter.epigrafe
    assert "La Vicefiscalía Especializada en Delitos de Tortura y Actos" in quater.cuerpo
    assert not quater.epigrafe
    assert "transitorios" not in doce.cuerpo and "Entrada en vigor" not in doce.cuerpo
    assert por[(3, "")].epigrafe == "Epígrafe número 3"


def test_sin_los_rasgos_la_lectura_no_cambia_para_otros():
    # Un perfil que no los declara sigue leyendo 'Artículos transitorios' como texto.
    us = _yuc(ESTATAL_BASE)
    assert any("transitorios" in u.cuerpo for u in us)
