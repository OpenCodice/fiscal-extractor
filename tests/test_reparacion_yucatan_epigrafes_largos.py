"""Reparación de Yucatán (Ley de Responsabilidades Administrativas): epígrafes
del rótulo que quedaban al inicio del texto del artículo, y fracciones que
quedaban pegadas a la anterior.

- El epígrafe llega al margen y sigue en uno o dos renglones en minúscula, con
  comas o no, o su primer renglón cierra con coma (arts. 31, 32, 47, 149, 255).
- El epígrafe cierra con punto ('Artículo 30. Altas y bajas del registro de
  servidores públicos obligados.').
- El texto pegado al epígrafe sin espacio ('…políticas públicasEl Comité',
  art. 19): 'El Comité' es del texto.
- La penúltima fracción o inciso cierra con ', y' ('…administrativa, y' /
  'IV. Que la persona interesada…', arts. 7, 16, 95, 214).

Sin PDF: los renglones son los del texto del PDF.
"""
from extractor.estatales import yucatan
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE, cortes_geometricos, parse_texto
from extractor.perfil import ESTATAL_BASE, Rasgo

NOTAS = __import__("re").compile(yucatan.NOTAS)
CUERPO = "Corresponde a la Contraloría del Estado resolver lo conducente conforme a esta Ley."


class _Texto:
    def __init__(self, u):
        self.cuerpo = ARTICULO_ESTATAL_RE.sub("", u.cuerpo, count=1).strip()
        self.epigrafe = u.epigrafe


def parsear(lineas, perfil=yucatan.PERFIL):
    texto = "\n".join(lineas)
    return {u.clave: _Texto(u)
            for u in parse_texto(texto, perfil=perfil, notas=NOTAS, epigrafe_max=80)}


def ley(intercalado):
    """Una ley de 20 artículos con el epígrafe en el renglón del rótulo."""
    lineas = []
    for k in range(1, 21):
        lineas += intercalado.get(k, [f"Artículo {k}. Objeto número {k}", CUERPO])
    return lineas


def test_epigrafe_largo_en_tres_renglones():
    lineas = ley({5: [
        "Artículo 5. Causas justificadas para no presentar la declaración patrimonial, de",
        "intereses y de la constancia de presentación de declaración fiscal de manera",
        "oportuna",
        "Se considerará como causa justificada para no presentar la declaración de situación",
        "patrimonial en el término que dispone la fracción III del artículo 31."]})
    u = parsear(lineas)
    assert u["005"].cuerpo.startswith("Se considerará como causa justificada")
    assert u["005"].epigrafe == (
        "Causas justificadas para no presentar la declaración patrimonial, de intereses y "
        "de la constancia de presentación de declaración fiscal de manera oportuna")
    assert parsear(lineas, ESTATAL_BASE)["005"].cuerpo.startswith("Causas justificadas")


def test_epigrafe_largo_cerca_del_margen_y_con_coma():
    lineas = ley({
        6: ["Artículo 6. Supervisión de órganos de control y participación de áreas",
            "normativas en los actos y procedimientos de contratación",
            "Los órganos de control interno de la Contraloría del Estado deberán supervisar."],
        7: ["Artículo 7. Valor probatorio de documentales privadas, testimoniales,",
            "inspecciones, periciales y demás medios de prueba",
            "Las documentales privadas solo harán prueba plena cuando resulten fiables."],
    })
    u = parsear(lineas)
    assert u["006"].cuerpo.startswith("Los órganos de control interno")
    assert u["006"].epigrafe.endswith("procedimientos de contratación")
    assert u["007"].cuerpo.startswith("Las documentales privadas")
    assert u["007"].epigrafe == ("Valor probatorio de documentales privadas, testimoniales, "
                                 "inspecciones, periciales y demás medios de prueba")


def test_rotulo_con_coma_seguido_de_texto_no_es_epigrafe():
    # Un primer renglón de texto que cierra con coma y sigue en minúscula hasta
    # el punto no es un epígrafe.
    lineas = ley({8: ["Artículo 8. Los servidores públicos, en el ejercicio de sus funciones,",
                      "observarán los principios de esta Ley y su reglamento.",
                      "Ninguna autoridad podrá eximirlos de esta obligación."]})
    assert parsear(lineas)["008"].cuerpo.startswith("Los servidores públicos, en el ejercicio")


def test_epigrafe_con_punto():
    lineas = ley({9: ["Artículo 9. Altas y bajas del registro de servidores públicos obligados.",
                      "Los responsables de las áreas de recursos humanos deberán comunicarlo."],
                  10: ["Artículo 10. Se deroga.", "Artículo derogado D.O. 05-08-2024"]})
    u = parsear(lineas)
    assert u["009"].epigrafe == "Altas y bajas del registro de servidores públicos obligados."
    assert u["009"].cuerpo.startswith("Los responsables")
    assert u["010"].cuerpo.startswith("Se deroga.")
    assert parsear(lineas, ESTATAL_BASE)["009"].cuerpo.startswith("Altas y bajas")


def test_texto_pegado_al_epigrafe():
    lineas = ley({11: [
        "Artículo 11. Participación social en generación de políticas públicasEl Comité",
        "Coordinador del Estado promoverá entre los Entes Públicos del Estado, la",
        "implementación de los mecanismos de participación de la sociedad."]})
    texto = "\n".join(lineas)
    for paso in yucatan.PERFIL.pre_texto:
        texto = paso(texto)
    u = {x.clave: _Texto(x) for x in parse_texto(texto, perfil=yucatan.PERFIL, notas=NOTAS,
                                                 epigrafe_max=80)}
    assert u["011"].epigrafe == "Participación social en generación de políticas públicas"
    assert u["011"].cuerpo.startswith("El Comité Coordinador del Estado promoverá")


MARGEN, PASO, IZQ = 560.0, 20.7, 99.3


def renglon(texto, top, x1=MARGEN):
    return {"texto": texto, "top": top, "x0": IZQ, "x1": x1, "margen": MARGEN,
            "palabra": 30.0, "justificada": True}


def test_fraccion_tras_coma_y():
    p = [renglon(f"relleno {k} que llega al margen derecho", 50.0 + k * PASO) for k in range(6)]
    p += [renglon("con la que substancie y resuelva el procedimiento de responsabilidad administrativa, y",
                  200.0, x1=553.0),
          renglon("IV. Que la persona interesada en obtener el beneficio, suspenda, en el",
                  200.0 + PASO),
          renglon("responsabilidad administrativa en términos de la Ley de la materia, y",
                  200.0 + 2 * PASO, x1=520.0),
          renglon("k) Las demás análogas a las anteriores y que resulten necesarias para",
                  200.0 + 3 * PASO)]
    texto = "\n".join(r["texto"] for r in p)
    c = cortes_geometricos([p], texto, PASO, yucatan.PERFIL)
    assert c[(p[-4]["texto"], p[-3]["texto"])] is True
    assert c[(p[-2]["texto"], p[-1]["texto"])] is True
    base = cortes_geometricos([p], texto, PASO, ESTATAL_BASE)
    assert base.get((p[-4]["texto"], p[-3]["texto"])) is not True


def test_rasgos_solo_en_yucatan():
    nuevos = {Rasgo.EPIGRAFE_EN_ROTULO_LARGO, Rasgo.EPIGRAFE_EN_ROTULO_CON_PUNTO,
              Rasgo.FRACCION_TRAS_COMA_Y}
    assert nuevos <= yucatan.PERFIL.rasgos
    assert not nuevos & ESTATAL_BASE.rasgos
