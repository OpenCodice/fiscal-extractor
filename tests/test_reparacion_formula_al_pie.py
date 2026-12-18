"""Chiapas, Código Fiscal 276 (página 146): el PDF escribe los fragmentos de la
fórmula P = (0.70 C1 + 0.30 C2) al final de la página, tras 'Donde:' y sus
definiciones, aunque va impresa junto a la de C2. Vuelve junto a la anterior y
las dos quedan en una sola marca, sin una marca huérfana al final del artículo."""
from extractor.estatales.chiapas import _formula_al_pie_con_la_anterior, _formulas_al_pie_con_la_anterior
from extractor.parsers.articulado import bloques_de_formula, sustituir_formulas

PAGINA = "\n".join([
    "30% C2: con base al Índice de marginación de todos los Municipios, multiplicado por su",
    "población respecto a la suma total de estos.",
    "C 2 i, t =", "∑", "i", "I", "I", "M", "M", "i,", "i,", "t", "t", "N", "N", "I", "I",
    "Donde:",
    "K: Es un valor constante igual a 100.",
    "∑ IM NI : Es la suma del Índice de Marginación de todos los Municipios multiplicado por la",
    "i i,t i",
    "población.",
    "P", "C", "C", "= ( 0 i,t", "1 i,t =", "2 = i,t", ".7 0", "∑", "i", "∑", "i", "C", "N", "N",
    "IMIM", "1 + 0 i,t", "I i,t", ".3 0 C 2 ) i,t",
])


def test_formula_al_pie_vuelve_junto_a_la_anterior():
    nueva = _formula_al_pie_con_la_anterior(PAGINA)
    assert sorted(nueva.split("\n")) == sorted(PAGINA.split("\n"))
    assert len(bloques_de_formula(nueva)) == 1
    texto = sustituir_formulas(nueva, 146)
    parrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
    assert parrafos[-1].endswith("población.")
    marca = parrafos.index("[Fórmula: consultar el PDF oficial, página 146]")
    assert parrafos[marca + 1].startswith("Donde:")


def test_sin_formula_previa_o_con_texto_despues_no_cambia():
    sola = "\n".join(PAGINA.split("\n")[19:])
    assert _formula_al_pie_con_la_anterior(sola) == sola
    con_texto = PAGINA + "\nArtículo 277.- El Fondo de Extracción de Hidrocarburos."
    assert _formula_al_pie_con_la_anterior(con_texto) == con_texto
    assert _formulas_al_pie_con_la_anterior([PAGINA, "x"])[1] == "x"
