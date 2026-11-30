"""Reparación de Yucatán: número de página partido, sangría tras el salto de
página, fracciones entre corchetes o tras '; o,', párrafos sin espacio y el
pie del asterisco del Código Penal. Sin PDF: los renglones vienen de sus
páginas, descritos con su posición."""
from extractor.estatales import cdmx, documentos, yucatan
from extractor.parsers.articulado import _sin_numero_de_pagina, cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo

MARGEN = 560.0
PASO = 20.7
IZQ = 99.3


def renglon(texto, top, x0=IZQ, x1=MARGEN, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": MARGEN,
            "palabra": palabra, "justificada": True}


def relleno(top=50.0):
    """Renglones a interlineado normal, para medir el paso."""
    return [renglon(f"relleno {k} que llega al margen derecho", top + k * PASO) for k in range(6)]


def cortes(paginas, perfil):
    texto = "\n".join(r["texto"] for p in paginas for r in p)
    return cortes_geometricos(paginas, texto, PASO, perfil)


def test_numero_de_pagina_de_tres_cifras_partido():
    # Código Civil: '15' al pie de la página 15, '10 0' al de la 100.
    def pie(n):
        return str(n) if n < 100 else f"{str(n)[:2]} {str(n)[2:]}"
    paginas = [f"texto de la página\n{pie(i + 1)}" for i in range(200)]
    assert paginas[99].endswith("\n10 0") and paginas[150].endswith("\n15 1")
    limpias = _sin_numero_de_pagina(paginas, partido=True)
    assert all(t.strip() == "texto de la página" for t in limpias)
    # Sin el rasgo, los de una o dos cifras no llegan a la mitad: no se quita ninguno.
    assert _sin_numero_de_pagina(paginas) == paginas


def test_sangria_tras_salto_de_pagina_abre_parrafo():
    # Código Penal 283: '…de diez a cincuenta días-multa.' / (pág. 166)
    # '      Esta sanción se incrementará…'.
    a = relleno() + [renglon("prisión de seis meses a tres años y de diez a cincuenta días-multa.", 200.0)]
    b = relleno(110.0)
    b[0] = renglon("Esta sanción se incrementará en una mitad cuando la falsificación sirva como",
                   110.0, x0=134.7)
    par = (a[-1]["texto"], b[0]["texto"])
    assert cortes([a, b], yucatan.PERFIL)[par] is True
    assert cortes([a, b], ESTATAL_BASE).get(par) is False
    # Sin sangría, el renglón sigue en el de la página anterior.
    b[0]["x0"] = IZQ
    assert cortes([a, b], yucatan.PERFIL).get(par) is False


def test_fraccion_entre_corchetes_tras_salto_de_pagina():
    # Ley de Gobierno de los Municipios 70 Bis: la nota de invalidez cierra la
    # página 98 sin punto y la página 99 abre con '[VI.- No haber sido…'.
    a = relleno() + [renglon("mediante la acción de inconstitucionalidad 108/2020", 200.0, x1=300.0)]
    b = relleno(110.0)
    b[0] = renglon("[VI.- No haber sido sancionado por actos de corrupción o inhabilitado para ocupar",
                   110.0)
    par = (a[-1]["texto"], b[0]["texto"])
    assert cortes([a, b], yucatan.PERFIL)[par] is True
    assert cortes([a, b], ESTATAL_BASE).get(par) is not True


def test_fraccion_tras_conjuncion_con_coma():
    # Ley del Sistema de Medios de Impugnación 84: '…de esta ley; o,' / 'II.- Declare…'.
    p = relleno() + [
        renglon("I.- Tenga por cumplida la ejecutoria, en los términos del artículo 81 de esta ley; o,",
                200.0, x0=120.4, x1=553.2),
        renglon("II.- Declare que existe imposibilidad material o jurídica para cumplir la misma",
                200.0 + PASO, x0=120.4, palabra=17.1)]
    par = (p[-2]["texto"], p[-1]["texto"])
    assert cortes([p], yucatan.PERFIL)[par] is True
    assert cortes([p], ESTATAL_BASE)[par] is False


def test_renglon_corto_sin_espacio_de_parrafo_sigue():
    # Código Penal 270 Bis: '…de acuerdo a la Ley General de Salud.' acaba antes
    # del margen y 'En el último supuesto…' va a interlineado normal.
    p = relleno() + [
        renglon("médico especializado, de acuerdo a la Ley General de Salud.", 200.0, x1=426.0),
        renglon("En el último supuesto del párrafo anterior quedan exceptuados aquellos casos en los",
                200.0 + PASO),
        renglon("que, por razón de urgencia médica, no se encuentre disponible un médico.",
                200.0 + 2 * PASO, x1=316.0),
        renglon("Artículo 271.- Se deroga.", 200.0 + 3 * PASO, x1=237.0),
        renglon("Los procedimientos de cirugía plástica, estética y reconstructiva relacionada con",
                200.0 + 4 * PASO + 14.0)]
    c = cortes([p], yucatan.PERFIL)
    assert c[(p[-5]["texto"], p[-4]["texto"])] is False
    assert c[(p[-3]["texto"], p[-2]["texto"])] is True       # un rótulo abre su párrafo
    assert c[(p[-2]["texto"], p[-1]["texto"])] is True       # con el espacio de un párrafo
    assert cortes([p], ESTATAL_BASE)[(p[-5]["texto"], p[-4]["texto"])] is True


def test_rasgos_solo_en_yucatan():
    nuevos = {Rasgo.NUMERO_DE_PAGINA_PARTIDO, Rasgo.SANGRIA_TRAS_SALTO_DE_PAGINA,
              Rasgo.FRACCION_ENTRE_CORCHETES, Rasgo.FRACCION_TRAS_CONJUNCION_CON_COMA,
              Rasgo.PARRAFO_SOLO_CON_ESPACIO}
    assert nuevos <= yucatan.PERFIL.rasgos
    assert not nuevos & ESTATAL_BASE.rasgos
    assert not nuevos & cdmx.PERFIL.rasgos if hasattr(cdmx, "PERFIL") else True


def test_pie_del_asterisco_del_codigo_penal():
    cp = next(d for d in documentos() if d.clave == "yucatan/codigo-penal")
    assert ("* De conformidad en el Decreto 708 publicado en el Diario Oficial de fecha "
            "1 de octubre de 2006") in cp.titulos_encabezado
