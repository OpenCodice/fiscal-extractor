"""Reparación de Yucatán: la lista de municipios de la Ley de Gobierno de los
Municipios (art. 8, pág. 10) va en cuatro columnas sin bordes; cada renglón del
PDF es su propio párrafo, no uno solo con los renglones 9 a 27 fundidos. Sin
PDF: los renglones vienen de su página, descritos con su posición."""
from extractor.estatales import cdmx, yucatan
from extractor.parsers.articulado import _renglon_de_lista_en_columnas, cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo

MARGEN = 560.0
PASO = 17.3
IZQ = 103.1


def renglon(texto, top, x0=IZQ, x1=MARGEN, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": MARGEN,
            "palabra": palabra, "justificada": True}


def relleno(top=50.0):
    return [renglon(f"relleno {k} que llega al margen derecho", top + k * PASO) for k in range(6)]


def cortes(paginas, perfil):
    texto = "\n".join(r["texto"] for p in paginas for r in p)
    return cortes_geometricos(paginas, texto, PASO, perfil)


FILAS = [
    ("9.- Cansahcab 34.- Hocabá 62.- Sacalum 87.- Tetiz", 496.7),
    ("10.- Cantamayec 35.- Hoctún 63.- Samahil 88.- Teya", 497.4),
    ("11.- Celestún 36.- Homún 64.- Sanahcat 89.- Ticul", 496.2),
    ("20.- Chicxulub 45.- Kopomá 73.- Tahdziú 98.- Tzucacab", 518.5),
    ("Pueblo 46.- Mama 74.- Tahmek 99.- Uayma", 506.8),
    ("21.- Chichimilá 47.- Maní 75.- Teabo 100.- Ucú", 501.9),
]


def test_cada_renglon_de_la_lista_es_un_parrafo():
    p = relleno() + [renglon(t, 200.0 + k * PASO, x1=x1) for k, (t, x1) in enumerate(FILAS)]
    p[-2]["x0"] = 121.1
    c = cortes([p], yucatan.PERFIL)
    for a, b in zip(FILAS, FILAS[1:]):
        assert c[(a[0], b[0])] is True


def test_reconoce_solo_renglones_de_varias_entradas():
    assert _renglon_de_lista_en_columnas("Pueblo 46.- Mama 74.- Tahmek 99.- Uayma")
    assert _renglon_de_lista_en_columnas("1.- Abalá 28.- Dzilam de 54.- Muxupip 81.- Tekom")
    assert not _renglon_de_lista_en_columnas("I.- Tenga por cumplida la ejecutoria, artículo 81.- y")
    assert not _renglon_de_lista_en_columnas("conforme a los artículos 12.- y 13.- de esta ley")


def test_rasgo_solo_en_yucatan():
    assert Rasgo.RENGLON_DE_LISTA_EN_COLUMNAS in yucatan.PERFIL.rasgos
    assert Rasgo.RENGLON_DE_LISTA_EN_COLUMNAS not in ESTATAL_BASE.rasgos
    if hasattr(cdmx, "PERFIL"):
        assert Rasgo.RENGLON_DE_LISTA_EN_COLUMNAS not in cdmx.PERFIL.rasgos
