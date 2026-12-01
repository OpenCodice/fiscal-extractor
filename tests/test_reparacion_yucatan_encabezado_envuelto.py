"""Reparación de Yucatán (Ley de Gobierno del Poder Legislativo): encabezados.

- El primer renglón del texto que acaba en partícula ('Artículo 10 ter.- La
  información relacionada con la implementación del' / 'Parlamento Abierto se
  deberá…') no es un epígrafe en el renglón del rótulo: es texto del artículo.
- El nombre del capítulo que envuelve a un segundo renglón en minúscula con
  punto ('De las sesiones … mediante el uso de las' / 'tecnologías de la
  información y la comunicación.'), con su nota ('Capítulo adicionado D.O. …')
  antes del artículo, es del capítulo, no el último párrafo del artículo
  anterior.

Sin PDF: los renglones son los del texto del PDF (págs. 25 y 32).
"""
import re

from extractor.estatales import yucatan
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE, parse_texto
from extractor.perfil import Rasgo

NOTAS = re.compile(yucatan.NOTAS)
CUERPO = ("El órgano competente resolverá lo conducente conforme a las disposiciones "
          "aplicables de esta ley y su reglamento.")


def parsear(lineas, perfil=yucatan.PERFIL):
    return {u.clave: u for u in parse_texto("\n".join(lineas), perfil=perfil, notas=NOTAS,
                                            epigrafe_max=80)}


def cuerpo(u):
    return " ".join(ARTICULO_ESTATAL_RE.sub("", u.cuerpo, count=1).split())


def base(n):
    return [f"Artículo {k}.- {CUERPO}" for k in range(1, n + 1)]


def test_renglon_que_acaba_en_particula_no_es_epigrafe():
    lineas = base(10) + [
        "Artículo 10 bis.- El Congreso del Estado basará el desarrollo de sus actividades",
        "en el sistema de Parlamento Abierto.",
        "Artículo adicionado D.O. 09-06-2020",
        "Artículo 10 ter.- La información relacionada con la implementación del",
        "Parlamento Abierto se deberá mostrar actualizada en la página de internet del",
        "Congreso del Estado.",
        "Artículo adicionado D.O. 09-06-2020",
        "Artículo 11.- " + CUERPO,
    ]
    u = parsear(lineas)["010-ter"]
    assert cuerpo(u).startswith("La información relacionada con la implementación del "
                                "Parlamento Abierto se deberá")
    assert not u.epigrafe


def test_epigrafe_en_el_rotulo_sigue_leyendose():
    lineas = base(14) + [
        "Artículo 14 Bis. Órgano de control interno",
        "El órgano de control interno del tribunal se encargará de promover,",
        "evaluar y fortalecer el buen funcionamiento del control interno.",
        "Artículo 15. " + CUERPO,
    ]
    u = parsear(lineas)["014-bis"]
    assert u.epigrafe == "Órgano de control interno"
    assert cuerpo(u).startswith("El órgano de control interno del tribunal")


LINEAS_CAPITULO = base(15) + [
    "Artículo 15 Ter.- El Congreso en la clausura del período de sesiones hará la",
    "declaración respectiva. Al pronunciarse estas palabras los concurrentes deberán estar de",
    "pie.",
    "CAPÍTULO II BIS",
    "De las sesiones fuera del recinto legislativo mediante el uso de las",
    "tecnologías de la información y la comunicación.",
    "Capítulo adicionado D.O. 22-07-2020",
    "Artículo 15 Quáter.- Se entenderá por sesión fuera del recinto legislativo aquella",
    "que se realice mediante la utilización de las tecnologías de la información.",
    "Artículo 16.- " + CUERPO,
]


def test_nombre_de_capitulo_envuelto_con_su_nota_debajo():
    uds = parsear(LINEAS_CAPITULO)
    assert "tecnologías" not in uds["015-ter"].cuerpo
    assert cuerpo(uds["015-ter"]).endswith("deberán estar de pie.")
    assert "Capítulo adicionado" not in uds["015-ter"].cuerpo
    assert uds["015-quater"].capitulo == (
        "CAPÍTULO II BIS. De las sesiones fuera del recinto legislativo mediante el uso de "
        "las tecnologías de la información y la comunicación.")


def test_sin_el_rasgo_el_renglon_quedaba_en_el_articulo_anterior():
    from dataclasses import replace
    perfil = replace(yucatan.PERFIL,
                     rasgos=yucatan.PERFIL.rasgos - {Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA})
    uds = parsear(LINEAS_CAPITULO, perfil)
    assert "tecnologías de la información y la comunicación." in cuerpo(uds["015-ter"])
