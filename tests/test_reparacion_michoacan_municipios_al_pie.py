"""Michoacán: la entrada 'Municipio; Cabecera' al pie de la página y la que
abre la siguiente son párrafos distintos (Ley Orgánica Municipal, art. 3)."""
from extractor.estatales import michoacan
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo


def _r(texto, top, x1=300):
    return {"texto": texto, "top": top, "x0": 71, "x1": x1, "palabra": 40.0,
            "margen": 541, "justificada": False}


def _paginas():
    return [[_r("Contepec; Contepec", 680), _r("Copándaro; Copándaro de Galeana", 700)],
            [_r("Cotija; Cotija de la Paz", 80), _r("Cuitzeo; Cuitzeo del Porvenir", 100)]]


def test_entrada_al_pie_abre_parrafo_en_la_pagina_siguiente():
    pags = _paginas()
    texto = "\n".join(r["texto"] for p in pags for r in p)
    par = ("Copándaro; Copándaro de Galeana", "Cotija; Cotija de la Paz")
    assert cortes_geometricos(pags, texto, 14.0, michoacan.PERFIL).get(par) is True
    assert cortes_geometricos(pags, texto, 14.0, ESTATAL_BASE).get(par) is not True
    assert Rasgo.ENTRADA_NOMBRE_Y_CABECERA_AL_PIE in michoacan.PERFIL.rasgos


def test_prosa_al_pie_no_es_entrada():
    pags = [[_r("Contepec; Contepec", 680), _r("en los términos que establezca la ley; y", 700)],
            [_r("las demás que le confieran", 80)]]
    texto = "\n".join(r["texto"] for p in pags for r in p)
    par = ("en los términos que establezca la ley; y", "las demás que le confieran")
    assert cortes_geometricos(pags, texto, 14.0, michoacan.PERFIL).get(par) is not True
