"""Reparación de Yucatán: la Ley de Asentamientos Humanos no deja siempre el
espacio de un párrafo entre párrafos (su propio perfil, sin
`Rasgo.PARRAFO_SOLO_CON_ESPACIO`), y la penúltima fracción que cierra con ', y'
seguida de una numeral con guion ('IV.- …') en el Código de la Administración
Pública. Sin PDF: los renglones vienen de sus páginas, descritos con su
posición."""
from extractor.estatales import cdmx, perfil_de_estado, perfil_de_ley, yucatan
from extractor.parsers import articulado
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo
from extractor.registro import Documento

MARGEN = 555.0
PASO = 13.8
IZQ = 99.3
ASENTAMIENTOS = "yucatan/ley-de-asentamientos-humanos-ordenamiento-territorial-y-desarrollo-urbano"


def renglon(texto, top, x0=IZQ, x1=MARGEN, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": MARGEN,
            "palabra": palabra, "justificada": True}


def relleno(top=50.0):
    return [renglon(f"relleno {k} que llega al margen derecho", top + k * PASO) for k in range(6)]


def cortes(paginas, perfil):
    texto = "\n".join(r["texto"] for p in paginas for r in p)
    return cortes_geometricos(paginas, texto, PASO, perfil)


def _doc(clave):
    return Documento(clave=clave, etiqueta="x", sigla="x", tipo="ley", parser="articulado",
                     medio=yucatan.MEDIO)


def test_asentamientos_abre_parrafo_sin_espacio():
    # Artículo 70, pág. 88.
    p = relleno() + [
        renglon("largo plazo; y la definición de prioridades para su atención a través de la",
                200.0),
        renglon("coordinación metropolitana.", 200.0 + PASO, x1=246.6),
        renglon("Las dependencias y entidades de la Administración Pública estatal y municipal,",
                200.0 + 2 * PASO)]
    par = (p[-2]["texto"], p[-1]["texto"])
    perfil = perfil_de_ley(ASENTAMIENTOS)
    assert not perfil.lee(Rasgo.PARRAFO_SOLO_CON_ESPACIO)
    assert cortes([p], perfil)[par] is True
    # El resto de Yucatán (el Código Penal) sigue leyendo el rasgo.
    assert cortes([p], yucatan.PERFIL)[par] is False


def test_perfil_por_ley_solo_quita_ese_rasgo():
    propio = perfil_de_ley(ASENTAMIENTOS)
    assert yucatan.PERFIL.rasgos - propio.rasgos == {Rasgo.PARRAFO_SOLO_CON_ESPACIO}
    assert propio.rasgos <= yucatan.PERFIL.rasgos and propio.pre_texto == yucatan.PERFIL.pre_texto
    assert articulado.perfil_de(_doc(ASENTAMIENTOS)) == propio
    assert articulado.perfil_de(_doc("yucatan/codigo-penal")) == yucatan.PERFIL
    assert perfil_de_ley("yucatan/codigo-penal") == perfil_de_estado("yucatan")
    assert perfil_de_ley("cdmx/codigo-civil") == perfil_de_estado("cdmx")
    assert perfil_de_ley("estado-inexistente/ley") == ESTATAL_BASE


def test_fraccion_con_guion_tras_coma_y():
    # Código de la Administración Pública, artículo 73, pág. 106.
    p = relleno() + [
        renglon("III.- Las personas que tengan litigios pendientes con el organismo de que se trate, y",
                200.0, x0=98.4, x1=MARGEN - 17.0),
        renglon("IV.- Las personas sentenciadas por delitos patrimoniales; los inhabilitados para ejercer",
                200.0 + PASO, x0=97.8, x1=MARGEN)]
    par = (p[-2]["texto"], p[-1]["texto"])
    assert cortes([p], yucatan.PERFIL)[par] is True
    # Sin el rasgo, la numeral 'no cabe' en el renglón: sigue en él.
    assert cortes([p], ESTATAL_BASE).get(par) is False
    assert not getattr(cdmx, "PERFIL", ESTATAL_BASE).lee(Rasgo.FRACCION_TRAS_COMA_Y)
