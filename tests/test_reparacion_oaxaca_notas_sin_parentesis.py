"""Oaxaca: las notas de reforma que el PDF deja sin paréntesis ('Artículo
reformado mediante Decreto Núm. 715, …' en el 43 de la Ley Orgánica Municipal;
'Fracción reformada mediante decreto número 1674, …' en el 46-C de la del Poder
Ejecutivo), con uno solo ('(Artículo adicionado mediante decreto número 591, …
del 12 de mayo del 2017' en el Código de Procedimientos Civiles; 'Artículo
reformado mediante decreto número 2583, … del 2021)' en la Ley de la Fiscalía) o
partidas en dos renglones son notas, no texto del artículo; el nombre del
Título en caja normal que cierra con punto, con el de su primer capítulo
también con punto, es estructura; y el pie 'DECRETO 1326 Página N' de la Ley de
la Fiscalía no entra al texto."""
import re

from extractor.build import render_markdown
from extractor.estatales import oaxaca
from extractor.parsers.articulado import parse_texto

_LOM = "oaxaca/ley-organica-municipal"


def _doc(clave):
    return next(d for d in oaxaca.LEYES if d.clave == clave)


def _unidades(texto, clave=_LOM):
    doc = _doc(clave)
    us = parse_texto(texto, int(re.search(r"\d+", texto).group()), huecos=True, estatal=True,
                     notas=re.compile(doc.notas), perfil=oaxaca.PERFIL)
    return {u.numero: u for u in us}, doc


def _parrafos(u, doc):
    cuerpo = render_markdown(u, doc).split("\n\n", 1)[1]
    return [p.strip() for p in cuerpo.strip().split("\n\n")]


_TEXTO_43 = """\
ARTÍCULO 43.- Son atribuciones del Ayuntamiento:
I. Aprobar los bandos de policía y gobierno.
(Artículo reformado mediante decreto número 712, aprobado por la LXIV Legislatura el 10 de julio del 2019, Publicado en el
Periódico Oficial número 34, segunda sección De fecha 24 de agosto del 2019.
Artículo reformado mediante Decreto Núm. 715, aprobado por la LXIV Legislatura el 10 de julio del 2019 y publicado en el Periódico
Oficial 34 Segunda Sección del 24 de agosto del 2019.
Artículo reformado mediante Decreto Núm. 780, aprobado por la LXIV Legislatura el 4 de septiembre del 2019 y publicado en el
Periódico Oficial 44 Tercera Sección del 2 de noviembre del 2019.
Fracción III del Art. 68 adicionada mediante Decreto Núm. 1472, aprobado por la LXIII Legislatura el 15 de abril del 2018 y publicado en el Periódico
Oficial Extra del 11 de mayo del 2018, recorriéndose las subsecuentes fracciones.
(Artículo reformado mediante decreto número 961, aprobado por la LXV Legislatura del Estado el 8 de marzo del 2023 y publicado
en el Periódico Oficial número 11 Vigésima Sección de fecha 18 de marzo del 2023)
ARTÍCULO 44.- El Ayuntamiento sesionará cuando menos una vez a la semana.
Art. 44 reformado mediante decreto número 1244, aprobado por la LXII Legislatura el 9 de abril del 2015, publicado en el
Periódico Oficial Extra del 22 de abril del 2015
Segundo párrafo del art. 44 modificado mediante Decreto Núm. 877, aprobado el 18 de diciembre del 2014 y publicado en el Periódico Oficial Extra del 2 de enero del 2015.
"""


def test_notas_sin_parentesis_o_sin_cerrar_son_notas():
    por, doc = _unidades(_TEXTO_43)
    assert sorted(por) == [43, 44]
    p43 = _parrafos(por[43], doc)
    assert p43[:2] == ["Son atribuciones del Ayuntamiento:", "I. Aprobar los bandos de policía y gobierno."]
    notas = p43[2:]
    assert len(notas) == 5, p43
    assert all(n.startswith("_") and n.endswith("_") for n in notas), notas
    assert notas[0] == ("_(Artículo reformado mediante decreto número 712, aprobado por la LXIV Legislatura el "
                        "10 de julio del 2019, Publicado en el Periódico Oficial número 34, segunda sección De "
                        "fecha 24 de agosto del 2019._")
    assert notas[1].startswith("_Artículo reformado mediante Decreto Núm. 715,")
    assert notas[3].endswith("del 11 de mayo del 2018, recorriéndose las subsecuentes fracciones._")
    p44 = _parrafos(por[44], doc)
    assert p44[0] == "El Ayuntamiento sesionará cuando menos una vez a la semana."
    assert p44[1] == ("_Art. 44 reformado mediante decreto número 1244, aprobado por la LXII Legislatura el 9 de "
                      "abril del 2015, publicado en el Periódico Oficial Extra del 22 de abril del 2015_")
    assert p44[2].startswith("_Segundo párrafo del art. 44 modificado mediante Decreto Núm. 877,")


_TEXTO_664 = """\
Artículo 664.- Las partes ocurrirán ante el juez competente.
Artículo 664 Bis.- Deberá exhibir copia de la demanda y documentos exhibidos para su traslado.
(Artículo adicionado mediante decreto número 591, aprobado por la LXIII Legislatura el 15 de abril del 2017 y
publicado en el Periódico Oficial Extra del 12 de mayo del 2017
Artículo 664 Ter.- Siempre que el juzgador lo estime necesario, podrá mandar citar a las partes.
(Artículo adicionado mediante decreto número 591, aprobado por la LXIII Legislatura el 15 de abril del 2017 y
publicado en el Periódico Oficial Extra del 12 de mayo del 2017
"""


def test_nota_sin_cerrar_no_absorbe_lo_que_sigue():
    por, doc = _unidades(_TEXTO_664, "oaxaca/codigo-de-procedimientos-civiles")
    assert sorted(por) == [664]
    us = parse_texto(_TEXTO_664, 664, huecos=True, estatal=True, notas=re.compile(doc.notas),
                     perfil=oaxaca.PERFIL)
    assert [u.ordinal for u in us] == ["", "Bis", "Ter"]
    for u in us[1:]:
        p = _parrafos(u, doc)
        assert len(p) == 2, p
        assert p[1] == ("_(Artículo adicionado mediante decreto número 591, aprobado por la LXIII Legislatura "
                        "el 15 de abril del 2017 y publicado en el Periódico Oficial Extra del 12 de mayo "
                        "del 2017_")


def test_nota_sin_abrir_al_final():
    texto = """\
Artículo 10. Son facultades del Fiscal General las siguientes:
I. Ejercer la conducción y mando del Ministerio Público.
Artículo reformado mediante decreto número 2583, aprobado por la LXIV Legislatura del Estado el 4 de agosto
del 2021 y publicado en el Periódico Oficial número 35 Novena Sección del 28 de agosto del 2021)
Artículo 11. Son facultades indelegables del Fiscal General las siguientes:
"""
    por, doc = _unidades(texto, "oaxaca/ley-organica-de-la-fiscalia-general")
    p = _parrafos(por[10], doc)
    assert p[-1] == ("_Artículo reformado mediante decreto número 2583, aprobado por la LXIV Legislatura del "
                     "Estado el 4 de agosto del 2021 y publicado en el Periódico Oficial número 35 Novena "
                     "Sección del 28 de agosto del 2021)_")


def test_rotulo_de_articulo_no_es_nota():
    notas = re.compile(oaxaca.NOTAS)
    assert not notas.match("ARTÍCULO 37.- Derogado mediante decreto número 704, aprobado el 30 de agosto "
                           "del 2017 y publicado en el Periódico Oficial Extra del 20 de octubre del 2017.")
    assert notas.match("Art. 47 BIS derogado mediante decreto número 564, aprobado por la LXIII Legislatura el "
                       "25 de enero del 2017, publicado en el Periódico Oficial número 4, Cuarta Sección del "
                       "28 de enero del 2017")
    # Prosa del articulado que menciona un decreto no se junta ni se marca.
    texto = ("ARTÍCULO 13.- El acuerdo de fusión deberá someterse para su aprobación al Congreso del Estado, si procediere\n"
             "ordenará mediante decreto la modificación territorial correspondiente.")
    assert oaxaca._nota_en_un_renglon(texto) == texto


_TEXTO_TITULO = """\
ARTÍCULO 28.- El Ayuntamiento se renovará cada tres años.
(Artículo reformado mediante decreto número 1478, aprobado por la LXV Legislatura del Estado el 19 de julio del 2023 y publicado
en el Periódico Oficial número 31 Octava Sección, de fecha 5 de agosto del 2023)
Titulo Tercero
Del Gobierno Municipal.
Capítulo I
De la Integración e Instalación del Ayuntamiento.
ARTÍCULO 29.- El Ayuntamiento constituye el Órgano de Gobierno del Municipio.
"""


def test_nombre_de_titulo_y_capitulo_con_punto_es_estructura():
    por, doc = _unidades(_TEXTO_TITULO)
    p28 = _parrafos(por[28], doc)
    assert p28[0] == "El Ayuntamiento se renovará cada tres años."
    assert len(p28) == 2 and p28[1].startswith("_(Artículo reformado"), p28
    assert por[29].titulo == "Titulo Tercero. Del Gobierno Municipal."


def test_pie_de_decreto_fuera_del_texto():
    paginas = [f"Texto de la página {n}, renglón uno\nsigue el texto\nDECRETO 1326 Página {n}"
               for n in range(1, 11)]
    # Una nota que cruza el salto de página ya juntó el pie a su renglón.
    paginas[4] = ("(Artículo adicionado mediante decreto número 1544, aprobado el 7 de agosto del 2018 "
                  "DECRETO 1326 Página 5 y publicado en el Periódico Oficial número 38)")
    limpias = oaxaca._sin_pie_de_decreto(paginas)
    assert limpias[0] == "Texto de la página 1, renglón uno\nsigue el texto"
    assert limpias[4] == ("(Artículo adicionado mediante decreto número 1544, aprobado el 7 de agosto del 2018 "
                          "y publicado en el Periódico Oficial número 38)")
    assert all("DECRETO 1326" not in t for t in limpias)
    # Sin el pie en casi todas las páginas no se toca nada.
    pocas = ["uno\nDECRETO 1326 Página 1", "dos", "tres"]
    assert oaxaca._sin_pie_de_decreto(pocas) == pocas
