import re

from extractor.estatales import veracruz as v
from extractor.fuentes import url_vigente

_CODIGOS = (
    '<a href="leyes/LeyesPDF/CCIVIL08102025SCJN.pdf">Código Civil</a>'
    '<a href="leyes/LeyesPDF/CPPENALES574180714.pdf">Código de Procedimientos Penales</a>'
    '<a href="leyes/LeyesPDF/CODIGOPENAL27112026.pdf">Código Penal</a>'
    '<a href="leyes/LeyesPDF/CODIGOELECTORAL28082026F.pdf">Código Electoral</a>'
    '<a href="leyes/LeyesPDF/CODIGOHACENDARIOMUNICIPALPARAELESTADODEVERACRUZ18092026.pdf">x</a>'
    '<a href="leyes/LeyesPDF/CODIGOHACENDARIOPARAELMUNICIPIODECOTAXTLA07082026.pdf">x</a>'
)
_LEYES = (
    '<a href="javascript:PDF(\'leyes/LeyesPDF/LEYORGANICADELPODERJUDICIAL28082026F.pdf\');">x</a>'
    '<a href="http://www.legisver.gob.mx/leyes/LeyesPDF/LEYORGANICADELPODERJUDICIAL28082026F.pdf">x</a>'
    '<a href="http://www.legisver.gob.mx/leyes/LeyesPDF/LOPODERJUDICIAL06112023.pdf">abrogada</a>'
    '<a href="http://www.legisver.gob.mx/leyes/LeyesPDF/LOPJ191217.pdf">abrogada</a>'
    '<a href="http://www.legisver.gob.mx/leyes/LeyesPDF/LEYORGANICADELPODERLEGISLATIVO05112026F.pdf">x</a>'
)


def _todas():
    return v.LEYES + [d for d, _ in v.FUERA]


def _leer(url, via=None):
    return _CODIGOS if url.endswith("p=co") else _LEYES


def test_claves_del_estado():
    assert v.MEDIO
    for d in _todas():
        assert d.clave.startswith("veracruz/")
    claves = [d.clave for d in _todas()]
    assert len(claves) == len(set(claves))
    assert all(isinstance(m, str) and m for _, m in v.FUERA)


def test_todo_va_por_mx():
    for d in _todas():
        assert d.via == "mx"
        assert d.indice in (v._CODIGOS, v._LEYES)


def test_el_patron_toma_el_pdf_vigente_y_no_los_demas():
    por_clave = {d.clave: d for d in _todas()}
    base = "https://www.legisver.gob.mx/leyes/LeyesPDF/"
    assert url_vigente(por_clave["veracruz/codigo-civil"], _leer) == base + "CCIVIL08102025SCJN.pdf"
    assert url_vigente(por_clave["veracruz/codigo-penal"], _leer) == base + "CODIGOPENAL27112026.pdf"
    # El Código Hacendario estatal no se confunde con el de un municipio.
    assert url_vigente(por_clave["veracruz/codigo-hacendario-municipal"], _leer) == \
        base + "CODIGOHACENDARIOMUNICIPALPARAELESTADODEVERACRUZ18092026.pdf"
    # Las leyes abrogadas que la página aún enlaza no casan; el enlace repetido sí es uno.
    assert url_vigente(por_clave["veracruz/ley-organica-del-poder-judicial"], _leer) == \
        "http://www.legisver.gob.mx/leyes/LeyesPDF/LEYORGANICADELPODERJUDICIAL28082026F.pdf"


def test_notas_reales_del_pdf():
    notas = re.compile(v.NOTAS, re.M)
    previas = re.compile(v.NOTAS_PREVIAS, re.M)
    for renglon in (
        "(REFORMADO; G.O. 31 DE JULIO DE 2017)",
        "(REFORMADO, QUINTO PÁRRAFO; G.O. 5 DE NOVIEMBRE DE 2026)",
        "(ADICIONADA, G.O. 28 DE MAYO DE 2026)",
        "(DEROGADO, G.O. 17 DE DICIEMBRE DE 2015)",
        "(REFORMADA SU DENOMINACIÓN; G.O. 20 DE DICIEMBRE DE 2022)",
        "(ADICIONADO CON EL CAPITULO Y LOS ARTÍCULOS QUE LO INTEGRAN,\nG.O. 31 DE MARZO DE 1988)",
    ):
        assert notas.fullmatch(renglon), renglon
        assert previas.fullmatch(renglon), renglon


def test_el_texto_normal_no_es_nota():
    notas = re.compile(v.NOTAS, re.M)
    for texto in (
        "Artículo 3. El Congreso se integrará por cincuenta diputados.",
        "I. Asistir y, en su caso, votar en las Sesiones del Congreso;",
        "CAPÍTULO II",
        "Texto Vigente",
        "(Esta ley fue publicada en la Gaceta Oficial el 6 de octubre del 2000)",
        "(véase el artículo 5 de esta ley)",
    ):
        assert not notas.search(texto), texto
