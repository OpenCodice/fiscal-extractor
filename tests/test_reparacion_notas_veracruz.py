"""Veracruz: notas de reforma sin «G.O.» (o con «G.O» sin punto, o con el
verbo mal escrito) en su propio renglón tienen que reconocerse como notas."""
import re

from extractor.estatales import veracruz

NOTA = re.compile(veracruz.NOTAS_PREVIAS)


def test_notas_sin_marca_de_gaceta():
    for renglon in [
        "(REFORMADO, G.O 30 DE DICIEMBRE DE 2016)",
        "(RFORMADO, G.O. 23 DE AGOSTO DE 2018)",
        "(REFORMADO, SEGUNDO PÁRRAFO; 16 DE DICIEMBRE DE 2013)",
        "(ADICIONADO, CUARTO PÁRRAFO; 30 DE MAYO DE 2025)",
        "(REFORMADO, SEGUNDO PÁRRAFO, 5 DE NOVIEMBRE DE 2026)",
        "(REFORMADO, PRIMER PÁRRAFO. 2 DE FEBRERO DE 2004)",
        "(REFORMADO, TERCER PÁRRAFO: 26 DE AGOSTO DE 2013)",
        "(REFORMADO, 26 DE AGOSTO DE 2013)",
        "(REFORMADO, SEGUNDO PÁRRAFO; G.O, 19 DE DICIEMBRE DE 2017)",
        "(DEROGADO, 4 DE FEBRERO DE 2025)",
        "(REFORMADO, PRIMER PÁRRAFO; G.O. 5 DE NOVIEMBRE DE 2026)",
    ]:
        assert NOTA.match(renglon), renglon


def test_texto_entre_parentesis_no_es_nota():
    for renglon in [
        "(REFORMADO conforme a lo dispuesto en el artículo 5)",
        "(Se deroga)",
        "(ADICIONADO CON EL CAPÍTULO Y ARTÍCULOS QUE LO INTEGRAN,",
    ]:
        assert not NOTA.match(renglon), renglon
