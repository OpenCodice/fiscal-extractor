"""Oaxaca: cortes de párrafo que la geometría no decidía bien (revisión completa
de la Ley de Ordenamiento Territorial, la Ley Orgánica del Poder Judicial, el
Código Fiscal y la Ley de Hacienda Municipal)."""
from extractor.estatales import oaxaca
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, HEREDADOS, Rasgo

MARGEN, PASO = 541.0, 12.6


def renglon(texto, top, x0=88.9, x1=MARGEN, palabra=12.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": MARGEN,
            "palabra": palabra, "justificada": True}


def relleno(n, desde=50.0):
    return [renglon(f"renglón de relleno número {k} que llega hasta el margen derecho", desde + k * PASO,
                    x0=70.9) for k in range(n)]


def test_inciso_tras_coma_y():
    # Ley de Ordenamiento Territorial, 219, pág. 88.
    p = relleno(6) + [
        renglon("e) Transmitir la propiedad a favor de otra persona sin contar con la previa autorización para",
                200.0),
        renglon("fusionar, subdividir, fraccionar o relotificar, expedida por la autoridad correspondiente, y",
                200.0 + PASO, x0=106.9, x1=533.8, palabra=45.0),
        renglon("f) Respecto a los recaudadores de renta del Estado, cuando registren operaciones de",
                200.0 + 2 * PASO, palabra=9.6)]
    texto = "\n".join(r["texto"] for r in p)
    par = (p[-2]["texto"], p[-1]["texto"])
    assert cortes_geometricos([p], texto, PASO, oaxaca.PERFIL)[par] is True
    assert cortes_geometricos([p], texto, PASO, ESTATAL_BASE).get(par) is not True


def test_fraccion_derogada_al_pie():
    # Ley Orgánica del Poder Judicial, 77: 'XXIII. DEROGADA' cierra la pág. 39.
    p1 = relleno(6) + [renglon("XXII. Las demás que señale el reglamento respectivo y acuerdos generales.",
                               648.5, x0=50.8, x1=445.0),
                       renglon("XXIII. DEROGADA", 675.6, x0=47.8, x1=155.7, palabra=29.7)]
    p2 = [renglon("La dirección de contraloría interna contará con el personal y las áreas que según las",
                  123.8, x0=49.6, palabra=15.0)] + relleno(6, desde=140.0)
    texto = "\n".join(r["texto"] for r in p1 + p2)
    par = ("XXIII. DEROGADA", p2[0]["texto"])
    assert cortes_geometricos([p1, p2], texto, PASO, oaxaca.PERFIL)[par] is True
    assert cortes_geometricos([p1, p2], texto, PASO, ESTATAL_BASE).get(par) is not True


def test_sangria_colgante_de_fraccion():
    # Código Fiscal, 156, pág. 91: tras perder el hilo (renglones que el texto
    # limpio no conserva), el renglón con la sangría de la fracción sigue en ella.
    perdidos = relleno(12)
    p = perdidos + [
        renglon("información o documentación, la misma se deberá presentar en los siguientes plazos:",
                630.4, x0=63.9, x1=482.2),
        renglon("I. Seis días, tratándose de papeles de trabajo elaborados con motivo del dictamen realizado.",
                655.7, x0=75.7, palabra=8.9),
        renglon("Cuando el contador público registrado tenga su domicilio fuera de la localidad en que se",
                668.3, x0=99.9, palabra=41.3),
        renglon("autoridad solicitante, el plazo será de quince días, y", 680.9, x0=99.9, x1=352.4)]
    texto = "\n".join(r["texto"] for r in relleno(2) + p[12:])
    par = (p[13]["texto"], p[14]["texto"])
    assert cortes_geometricos([relleno(2) + p], texto, PASO, oaxaca.PERFIL)[par] is False
    assert par not in cortes_geometricos([relleno(2) + p], texto, PASO, ESTATAL_BASE)


def test_sigla_entre_parentesis_se_ubica():
    # Ley de Hacienda Municipal, 36, pág. 12: cada fila de la tarifa acaba en
    # '(UMA)' y la siguiente abre tras el espacio de un párrafo.
    p = relleno(6)
    top = 156.6
    for tipo in ("Habitacional residencial. 0.15", "Habitacional tipo medio. 0.07",
                 "Habitacional popular. 0.05"):
        p += [renglon(f"{tipo} del valor diario de la Unidad de Medida y Actualización", top,
                      x0=70.9, palabra=63.3),
              renglon("(UMA)", top + PASO, x0=247.9, x1=279.6, palabra=34.4)]
        top += 38.0
    texto = "\n".join(r["texto"] for r in p)
    c = cortes_geometricos([p], texto, PASO, oaxaca.PERFIL)
    assert c[(p[6]["texto"], "(UMA)")] is False
    assert c[("(UMA)", p[8]["texto"])] is True
    assert ("(UMA)", p[8]["texto"]) not in cortes_geometricos([p], texto, PASO, ESTATAL_BASE)


def test_rasgos_solo_en_oaxaca():
    nuevos = {Rasgo.FRACCION_DEROGADA_SIN_PUNTO, Rasgo.SANGRIA_COLGANTE_DE_FRACCION,
              Rasgo.SIGLA_ENTRE_PARENTESIS_SE_UBICA}
    assert nuevos <= oaxaca.PERFIL.rasgos
    assert not nuevos & HEREDADOS
    assert Rasgo.FRACCION_TRAS_COMA_Y in oaxaca.PERFIL.rasgos
