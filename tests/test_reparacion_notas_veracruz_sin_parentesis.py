"""Veracruz: la nota previa que el PDF deja sin paréntesis, la nota del editor
entre paréntesis antes de un título y la nota del primer artículo de un
capítulo derogado, bajo su marca 'Se deroga'."""
import re

from extractor.estatales import veracruz as V
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE

NOTA = re.compile(V.NOTAS_PREVIAS)


def _parse(t, perfil=V.PERFIL, start=1):
    return parse_texto(t, start=start, huecos=True, estatal=True, perfil=perfil,
                       notas=re.compile(V.NOTAS), notas_previas=NOTA)


def _cuerpo(us, numero, **k):
    return next(u for u in us if u.numero == numero
                and all(getattr(u, a) == v for a, v in k.items())).cuerpo


def test_nota_sin_parentesis_es_nota():
    assert NOTA.match("ADICIONADO, G.O. 9 DE MAYO DE 2025")
    assert NOTA.match("(N. DE E. SE REDUCE A NUEVE EL NUMERO DE CAPITULOS\nDEL PRESENTE TITULO, "
                      "MODIFICANDOSE EL RUBRO DE LOS\nCAPITULOS V, VI, VII, VIII Y IX, PARA QUEDAR COMO SIGUE)")
    for renglon in [
        "ADICIONADO, G.O. 9 DE MAYO DE 2025 y se aplicará en lo conducente",
        "Adicionado, G.O. 9 de mayo de 2025",
        "(N. DE E. A CONTINUACION SE TRANSCRIBEN LOS ARTICULOS TRANSITORIOS",
        "N. DE E. A CONTINUACION SE TRANSCRIBEN LOS ARTICULOS TRANSITORIOS DE LOS",
    ]:
        assert not NOTA.match(renglon), renglon


def test_nota_sin_parentesis_va_con_el_articulo_siguiente():
    # Código de Derechos, págs. 106-107.
    us = _parse('''Artículo 59. Uno.
Artículo 59 Quáter. Por los servicios:
XXX. Trámite de reexpedición de constancia de liberación de servicio social: 2.3671 UMA
ADICIONADO, G.O. 9 DE MAYO DE 2025
Articulo 59 Quinquies. Por el uso Temporal del Aquarium del Puerto de Veracruz.
III. Adultos mayores de 60 años 1.0132 UMA
ADICIONADO, G.O. 9 DE MAYO DE 2025
Artículo 59 Sexies. Por los servicios prestados por la Academia.
''', start=59)
    assert "ADICIONADO" not in _cuerpo(us, 59, ordinal="Quáter")
    quinquies = _cuerpo(us, 59, ordinal="Quinquies")
    assert quinquies.split("\n\n")[1] == "ADICIONADO, G.O. 9 DE MAYO DE 2025"
    assert quinquies.count("ADICIONADO") == 1
    assert _cuerpo(us, 59, ordinal="Sexies").split("\n\n")[1] == "ADICIONADO, G.O. 9 DE MAYO DE 2025"


def test_nota_del_editor_antes_de_un_titulo_no_es_del_articulo():
    # Código Civil, pág. 109.
    us = _parse('''ARTICULO 652
Uno.
ARTICULO 652 Bis
Para la Declaración Especial de Ausencia, se estará a lo establecido en la Ley para la
Declaración Especial de Ausencia por Desaparición de Personas para el Estado de Veracruz de Ignacio de la Llave
(N. DE E. SE REDUCE A NUEVE EL NUMERO DE CAPITULOS
DEL PRESENTE TITULO, MODIFICANDOSE EL RUBRO DE LOS
CAPITULOS V, VI, VII, VIII Y IX, PARA QUEDAR COMO SIGUE)
TITULO DECIMOSEGUNDO
Del registro civil
CAPITULO I
Disposiciones generales
ARTICULO 653
El estado civil de las personas sólo se comprueba por las constancias.
''', start=652)
    assert "N. DE E." not in _cuerpo(us, 652, ordinal="Bis")
    assert "N. DE E." not in _cuerpo(us, 653)
    assert _cuerpo(us, 652, ordinal="Bis").endswith("de la Llave")


def test_nota_del_primer_articulo_de_un_capitulo_derogado():
    # Código de Procedimientos Administrativos, pág. 66.
    texto = '''Artículo 259. Uno.
(REFORMADA SU NUMERACIÓN, G.O. 13 DE AGOSTO DE 2013)
CAPÍTULO VI
(CAPITULO DEROGADO, CON LOS ARTÍCULOS QUE LO INTEGRAN;
G.O. 4 DE FEBRERO DE 2025)
DEL PROCEDIMIENTO PARA LA RESCISIÓN ADMINISTRATIVA DE LOS
CONTRATOS DE OBRA PÚBLICA.
Se deroga
(DEROGADO, 4 DE FEBRERO DE 2025)
Artículo 259-A. Se deroga
(DEROGADO, 4 DE FEBRERO DE 2025)
Artículo 259-B. Se deroga
'''
    us = _parse(texto, start=259)
    for letra in "AB":
        assert "(DEROGADO, 4 DE FEBRERO DE 2025)" in _cuerpo(us, 259, letra=letra), letra
    # Sin el rasgo (lo que leen los demás estados) la nota se perdía.
    us = _parse(texto, perfil=ESTATAL_BASE, start=259)
    assert "(DEROGADO" not in _cuerpo(us, 259, letra="A")
