"""Chiapas: la definición de sus leyes (sin red ni PDF)."""
import re

from extractor.estatales import chiapas, clave_de

REALES = [
    "(REFORMADO, P.O. 7 DE MARZO DE 2012)",
    "(F. DE E., P.O. 20 DE ABRIL DE 1938)",
    "(REFORMA PUBLICADA MEDIANTE P.O. NÚMERO 119 DE FECHA 28 DE JULIO DE 2026)",
    "(ADICIÓN PUBLICADA MEDIANTE P. O. NÚMERO 075 DE FECHA 09 DE DICIEMBRE DE 2025)",
    "(SE DEROGA MEDIANTE P.O. NÚMERO 119 DE FECHA 28 DE JULIO DE 2026)",
    "(SE ADICIONA MEDIANTE P.O. NUM. 268 3RA. SECCIÓN DE FECHA 30 DE NOVIEMBRE DE 2016)",
    "(Adición publicada en el P.O. número 366 de fecha 11 de septiembre de 2024)",
    "(Reformado mediante P.O. Núm. 299 de fecha 11 de Mayo 2011.)",
    "(ULTIMA REFORMA PUBLICADA EN EL P.O. NUM. 231 2DA. SECC. DE FECHA 06 DE ABRIL DE 2016)",
]
NORMALES = [
    "Artículo 1. El presente Código de Organización es de orden público.",
    "I. Los procedimientos y principios conforme a los cuales se llevará a cabo la planeación.",
    "(Véase el artículo 5 de esta Ley)",
    "Las reformas a este Código se publicarán en el Periódico Oficial.",
    "CAPÍTULO ÚNICO",
]


def test_claves_de_chiapas():
    todas = chiapas.LEYES + [d for d, _ in chiapas.FUERA]
    assert todas
    for d in todas:
        assert d.clave.startswith("chiapas/")
        assert d.clave == f"chiapas/{clave_de(d.etiqueta)}"
    claves = [d.clave for d in todas]
    assert len(claves) == len(set(claves))


def test_cada_ley_se_resuelve_en_el_indice_del_congreso():
    for d, _ in [(d, 0) for d in chiapas.LEYES] + chiapas.FUERA:
        assert d.indice == chiapas._INDICE
        assert d.enlace_onclick and d.sin_consulta
        assert re.fullmatch(r"/LEY_\d{4}\\\.pdf", d.patron)


def test_notas_reconocen_renglones_reales():
    previas, notas = re.compile(chiapas.NOTAS_PREVIAS), re.compile(chiapas.NOTAS)
    for r in REALES:
        assert previas.match(r), r
        assert notas.match(r), r


def test_notas_no_reconocen_texto_normal():
    previas, notas = re.compile(chiapas.NOTAS_PREVIAS), re.compile(chiapas.NOTAS)
    for r in NORMALES:
        assert not previas.match(r), r
        assert not notas.match(r), r


def test_notas_en_linea_separa_cada_nota_pegada():
    en_linea = re.compile(chiapas.NOTAS_EN_LINEA)
    texto = ("(ADICIÓN PUBLICADA MEDIANTE P.O. NUM. 156 DE FECHA 24 DE DICIEMBRE DE 2014) "
             "(REFORMADO, P.O. 7 DE MARZO DE 2012)")
    assert [m.group(0) for m in en_linea.finditer(texto)] == [
        "(ADICIÓN PUBLICADA MEDIANTE P.O. NUM. 156 DE FECHA 24 DE DICIEMBRE DE 2014)",
        "(REFORMADO, P.O. 7 DE MARZO DE 2012)"]
    assert not en_linea.search("(Véase el artículo 5 de esta Ley)")


def test_fuera_trae_motivo_y_modulo_bien_formado():
    assert chiapas.MEDIO
    assert all(isinstance(m, str) and m for _, m in chiapas.FUERA)
    assert chiapas.FUERA_POR_DISENO <= {d.clave for d, _ in chiapas.FUERA}
