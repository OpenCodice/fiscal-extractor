"""Cortes de párrafo de tres leyes estatales:

- Chiapas, Código Fiscal (273 a 277): el renglón de solo subíndices de una
  definición ('…del municipio en el año t.' / 'i' / '∑ NI : Es el número…')
  quedaba como párrafo suelto «i»; sigue en el renglón siguiente.
- Michoacán, Código de Desarrollo Urbano (7 Undecies): la última fracción de la
  lista cierra con punto al pie de la página en un renglón que llega al margen
  ('XI. … patrimonio cultural.' / 'Los derechos urbanos fundamentales…'); la
  oración de la página siguiente es otro párrafo.
- Michoacán, Código Penal (8, 275): el epígrafe del rótulo que cierra con punto
  ('Artículo 8. Principio de punibilidad independiente.') es epígrafe, no el
  primer párrafo.
"""
import re

from extractor.estatales import chiapas, michoacan
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, cortes_geometricos, parse_texto
from extractor.perfil import Rasgo


def test_subindice_suelto_sigue_en_el_renglon_siguiente():
    texto = ("NI : Es el número total de habitantes del municipio en el año t.\n"
             "i\n"
             "∑ NI : Es el número total de habitantes de todos los municipios en el año t.\n"
             "MP ,es el municipio ubicado en la zona petrolera de Chiapas del año t.\n"
             "i,t\n"
             "∑ MPNI es la suma de todos los habitantes\n")
    salida = chiapas._subindice_suelto_con_el_siguiente(texto)
    assert "año t.\ni ∑ NI : Es el número total" in salida
    assert "del año t.\ni,t ∑ MPNI es la suma" in salida
    # Un renglón que no es de subíndices, o tras un renglón sin punto, no cambia.
    for igual in ("en el año t.\nI. La fracción\nsigue\n",
                  "multiplicado por la\ni i,t i\npoblación.\n"):
        assert chiapas._subindice_suelto_con_el_siguiente(igual) == igual


def test_el_paso_solo_es_del_codigo_fiscal():
    perfil = chiapas.PERFIL_POR_LEY["codigo-fiscal"]
    assert chiapas._subindice_suelto_con_el_siguiente in perfil.pre_texto
    assert chiapas._subindice_suelto_con_el_siguiente not in chiapas.PERFIL.pre_texto


def _renglon(texto, top, x1, x0=85.1, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "palabra": palabra,
            "margen": 527, "justificada": True}


_RENGLONES = [
    [_renglon("X. A presentar, de forma colectiva o individual, denuncias urbanas e impugnaciones", 652.1, 526.8),
     _renglon("contra actos hechos jurídicos que violenten la normatividad, legislación o programas", 665.9, 526.8),
     _renglon("urbanos y ambientales; y,", 679.7, 221.6),
     _renglon("XI. El colectivo a la preservación de bienes considerados como patrimonio cultural.", 707.3, 525.8,
              palabra=17.6)],
    [_renglon("Los derechos urbanos fundamentales reconocidos en este ordenamiento otorgan", 86.3, 526.8,
              palabra=22.4),
     _renglon("interés jurídico individual o colectivo para ser exigibles y reparables mediante", 100.1, 526.7)],
]
_TEXTO = "\n".join(r["texto"] for p in _RENGLONES for r in p)
_PAR = ("XI. El colectivo a la preservación de bienes considerados como patrimonio cultural.",
        "Los derechos urbanos fundamentales reconocidos en este ordenamiento otorgan")


def test_ultima_fraccion_cerrada_al_pie_abre_parrafo():
    cortes = cortes_geometricos(_RENGLONES, _TEXTO, paso=13.8, perfil=michoacan.PERFIL)
    assert cortes.get(_PAR) is True


def test_sin_el_rasgo_no_cambia():
    perfil = michoacan.PERFIL
    sin = type(perfil)(estatal=True, rasgos=perfil.rasgos - {Rasgo.ULTIMA_FRACCION_CERRADA_AL_PIE})
    assert cortes_geometricos(_RENGLONES, _TEXTO, paso=13.8, perfil=sin).get(_PAR) is not True


def test_fraccion_que_no_es_la_ultima_no_abre_parrafo():
    renglones = [[dict(r) for r in p] for p in _RENGLONES]
    renglones[0][2]["texto"] = "urbanos y ambientales;"
    texto = "\n".join(r["texto"] for p in renglones for r in p)
    assert cortes_geometricos(renglones, texto, paso=13.8, perfil=michoacan.PERFIL).get(_PAR) is not True


_PENAL = "".join(
    f"Artículo {n}. Epígrafe número {n}\nTexto del artículo {n}.\n" for n in range(1, 8)) + """\
Artículo 8. Principio de punibilidad independiente.
Quienes intervengan en un acto delictivo responderán cada uno en la medida de su
propia culpabilidad.
Artículo 9. Principio del derecho penal del hecho
No podrá restringirse ninguna garantía o derecho de la persona inculpada.
""" + "".join(f"Artículo {n}. Epígrafe número {n}\nTexto del artículo {n}.\n" for n in range(10, 20))


def test_epigrafe_con_punto_del_codigo_penal():
    perfil = michoacan.PERFIL_POR_LEY["codigo-penal"]
    us = parse_texto(_PENAL, 1, notas=re.compile(michoacan.NOTAS),
                     notas_previas=re.compile(michoacan.NOTAS_PREVIAS), perfil=perfil,
                     epigrafe_max=EPIGRAFE_MAX_ESTATAL)
    ocho = {u.numero: u for u in us}[8]
    assert ocho.epigrafe == "Principio de punibilidad independiente."
    assert "punibilidad independiente" not in ocho.cuerpo
    assert "Quienes intervengan" in ocho.cuerpo
