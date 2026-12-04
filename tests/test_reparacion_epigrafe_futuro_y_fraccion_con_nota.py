"""Reparación: tres lecturas propias de Guanajuato y Veracruz.

- Guanajuato (`Rasgo.EPIGRAFE_CON_VERBO_EN_FUTURO`): el epígrafe 'Normas
  administrativas de observancia general que se podrán emitir' del art. 297 de
  la Ley para el Gobierno y Administración de los Municipios quedaba pegado al
  296 por su verbo en futuro.
- Veracruz (`Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA`): el nombre del CAPÍTULO IV
  del Código Civil envuelve a un segundo renglón en minúscula, con la nota del
  artículo 435 debajo; su segundo renglón quedaba al final del 434.
- Veracruz (paso `_fraccion_con_nota_tras_el_numeral`): 'LIII. (REFORMADA, …)'
  / 'Servicios en sala audiovisual por hora: 3.2974 UMA' (Código de Derechos,
  art. 50) es una fracción: numeral, nota y texto en un párrafo.
"""
import re

from extractor.estatales import guanajuato, veracruz
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto
from extractor.perfil import ESTATAL_BASE

NOTAS_GTO = re.compile(r"^\((?:PÁRRAFO )?(?:REFORMADO|ADICIONADO|DEROGADO)[^()]*\)$")
NOTAS_VER = re.compile(veracruz.NOTAS_PREVIAS)


def _gto(texto, perfil, start=280):
    return {u.numero: u for u in parse_texto(
        texto, start=start, notas=NOTAS_GTO, notas_previas=NOTAS_GTO,
        epigrafe_max=EPIGRAFE_MAX_ESTATAL, perfil=perfil)}


def _texto_gto():
    partes = []
    for n in range(280, 296):
        partes.append(f"Rótulo del artículo {n}\nArtículo {n}. Texto del artículo {n}.")
    partes.append("Fin de la potestad reglamentaria\nArtículo 296. El fin de la potestad "
                  "reglamentaria es que el Municipio emita\ndisposiciones de observancia general.")
    partes.append("Normas administrativas de observancia general que se podrán emitir\n"
                  "Artículo 297. De acuerdo con el artículo anterior, el Ayuntamiento puede emitir\n"
                  "las normas jurídicas siguientes:")
    for n in range(298, 302):
        partes.append(f"Rótulo del artículo {n}\nArtículo {n}. Texto del artículo {n}.")
    return "\n".join(partes) + "\n"


def test_epigrafe_con_verbo_en_futuro_guanajuato():
    us = _gto(_texto_gto(), guanajuato.PERFIL)
    assert us[296].cuerpo.rstrip().endswith("observancia general.")
    assert "podrán" not in us[296].cuerpo
    assert us[297].epigrafe == "Normas administrativas de observancia general que se podrán emitir"


def test_sin_el_rasgo_sigue_como_antes():
    us = _gto(_texto_gto(), ESTATAL_BASE)
    assert "se podrán emitir" in us[296].cuerpo


def test_parrafo_con_futuro_largo_no_es_epigrafe():
    texto = _texto_gto().replace(
        "Normas administrativas de observancia general que se podrán emitir",
        "El Ayuntamiento podrá emitir normas, circulares y disposiciones")
    us = _gto(texto, guanajuato.PERFIL)
    assert "podrá emitir normas, circulares" in us[296].cuerpo


def _ver(texto, start):
    return {u.numero: u for u in parse_texto(
        texto, start=start, notas=NOTAS_VER, notas_previas=NOTAS_VER,
        epigrafe_max=EPIGRAFE_MAX_ESTATAL, perfil=veracruz.PERFIL)}


def test_nombre_de_capitulo_envuelto_antes_de_nota_veracruz():
    texto = (
        "ARTICULO 434\nSerán separados de la tutela.\n"
        "VI.-El tutor que permanezca ausente por más de seis meses, del lugar en que debe desempeñar la\n"
        "tutela.\n"
        "(ADICIONADO CAPÍTULO; G.O. 30 DE ABRIL DE 2009)\n"
        "CAPÍTULO IV\n"
        "De la tutela legítima de las personas con discapacidad intelectual, sordomudos, ebrios\n"
        "consuetudinarios, y de los que habitualmente abusan de las drogas enervantes.\n"
        "(REFORMADO, G.O. 30 DE ABRIL DE 2009)\n"
        "ARTICULO 435\nNo pueden ser tutores ni curadores.\n")
    us = _ver(texto, 434)
    assert "consuetudinarios" not in us[434].cuerpo
    assert us[435].capitulo.endswith("ebrios consuetudinarios, y de los que habitualmente "
                                     "abusan de las drogas enervantes.")


def test_fraccion_con_nota_tras_el_numeral_veracruz():
    texto = (
        "Artículo 50. Por los servicios:\n"
        "(REFORMADA, G.O. 17 DE SEPTIEMBRE DE 2020)\n"
        "LI. Trámite de expedición de cédula para curso de nivelación a nuevo\n"
        "ingreso: 8.2332 UMA\n"
        "LII. (REFORMADA, G.O. 17 DE SEPTIEMBRE DE 2020)\n"
        "Servicio de cañón a externo, por hora: 1.6486 UMA\n"
        "LIII. (REFORMADA, G.O. 17 DE SEPTIEMBRE DE 2020)\n"
        "Servicios en sala audiovisual por hora: 3.2974 UMA\n"
        "(REFORMADO, G.O. 26 DE DICIEMBRE DE 2017)\n"
        "Artículo 51. Por los servicios prestados:\n")
    us = _ver(texto, 50)
    parrafos = [p for p in us[50].cuerpo.split("\n") if p.strip()]
    assert parrafos[-1] == ("LIII. (REFORMADA, G.O. 17 DE SEPTIEMBRE DE 2020) "
                            "Servicios en sala audiovisual por hora: 3.2974 UMA")
    assert ("LII. (REFORMADA, G.O. 17 DE SEPTIEMBRE DE 2020) "
            "Servicio de cañón a externo, por hora: 1.6486 UMA") in parrafos


def test_paso_no_une_el_numeral_con_un_articulo():
    t = "LIII. (REFORMADA, G.O. 17 DE SEPTIEMBRE DE 2020)\nArtículo 51. Texto.\n"
    assert veracruz._fraccion_con_nota_tras_el_numeral(t) == t
