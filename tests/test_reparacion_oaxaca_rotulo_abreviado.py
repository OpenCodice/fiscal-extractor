"""Oaxaca: rótulos abreviados o con erratas ('Art. 5o.-', 'Art.- 390.-', 'Art. 23
Bis A.-', 'ARTÍCULO 439.,-'), la cita 'Libro Primero.' que cae al renglón
siguiente y los bloques de encabezados derogados ('De las sucesiones. Se
deroga.'). Renglones de los PDF de los Códigos de Procedimientos Penales,
Penal y Civil."""
import re

from extractor.estatales import oaxaca
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE


def _parse(texto: str, perfil=oaxaca.PERFIL):
    return parse_texto(texto, huecos=True, perfil=perfil, notas=re.compile(oaxaca.NOTAS),
                       estatal=True)


NOTA = ("(Derogado mediante decreto número 2831, aprobado por la LXIV Legislatura el 22 de "
        "octubre del 2021 y publicado en el Periódico Oficial número 49 Décimo Primera sección "
        "de fecha 4 de diciembre del 2021)")


def test_rotulo_abreviado_con_guion():
    texto = (
        "Art. 1o.- El procedimiento penal tiene cuatro periodos:\n"
        "Art. 2o.- Dentro del período de averiguación previa, el Ministerio Público deberá:\n"
        "Art.- 3.- Cuando la inspección tuviere que hacerse en la casa oficial de algún agente\n"
        "diplomático o consular extranjero, el Tribunal se sujetará a lo que sobre el particular\n"
        "dispongan los tratados.\n"
        "Art. 3 Bis.- Cuando se ordene el aseguramiento de bienes, el ministerio público lo hará.\n"
        "Art. 3 Bis A.- En caso urgente el Ministerio Público podrá bajo su responsabilidad,\n"
        "ordenar por escrito la detención de una persona.\n"
        "Art. 4.- Toda persona que tenga conocimiento de la comisión de un delito lo denunciará.\n")
    us = _parse(texto)
    assert [u.numero for u in us] == [1, 2, 3, 3, 3, 4]
    assert us[2].cuerpo.startswith("Artículo 3.- Cuando la inspección")
    assert "Art." not in us[2].cuerpo and "Bis A" not in us[3].cuerpo
    assert us[4].ordinal.lower() == "bis"
    # Una cita al inicio de renglón no es rótulo.
    assert oaxaca._rotulo_abreviado("Art. 284 de este Código.") == "Art. 284 de este Código."


def test_rotulo_con_coma_antes_del_guion():
    texto = ("ARTÍCULO 438.- Al que destruya datos contenidos en un sistema informático.\n"
             "ARTÍCULO 439.,- En caso de concurso de delitos se estará a lo dispuesto por los\n"
             "Artículos 68 y 69 de este Código.\n"
             "ARTÍCULO 440.- Las penas previstas en los artículos de este Título, se duplicarán.\n")
    assert [u.numero for u in _parse(texto, oaxaca.PERFIL)] == [438, 439, 440]


def test_cita_de_libro_en_el_renglon_siguiente():
    texto = (
        "ARTÍCULO 69.- En caso de concurso ideal, se aplicará la pena correspondiente al delito que merezca\n"
        "la mayor, sin que la suma exceda de los máximos señalados en el Título Tercero de este\n"
        "Libro Primero.\n"
        "En el caso del párrafo anterior y del artículo 68, el Juez señalará en la sentencia, la sanción\n"
        "correspondiente a cada uno de los delitos por los que se condena al agente.\n"
        "ARTÍCULO 70.- Hay reincidencia siempre que el condenado cometa un nuevo delito.\n")
    us = _parse(texto)
    assert [u.numero for u in us] == [69, 70]
    assert "Título Tercero de este Libro Primero." in us[0].cuerpo
    assert "la sanción\ncorrespondiente" in us[0].cuerpo or "la sanción correspondiente" in us[0].cuerpo
    assert not us[1].titulo


def test_nota_sin_parentesis_de_encabezado_derogado():
    texto = ("Artículo 205.- Se deroga.\n" + NOTA + "\n"
             "CAPITULO V\nSección Primera\nDe la sociedad legal. Se deroga.\n"
             "Derogado mediante decreto número 2831, aprobado por la LXIV Legislatura el 22 de octubre del 2021 y\n"
             "publicado en el Periódico Oficial número 49 Décimo Primera sección de fecha 4 de diciembre del 2021).\n"
             "Artículo 206.- Se deroga.\n" + NOTA + "\n")
    us = _parse(texto)
    assert [u.numero for u in us] == [205, 206]
    assert "sociedad legal" not in us[0].cuerpo and "publicado" not in us[0].cuerpo.split(")")[-1]


def test_bloque_de_encabezados_derogados():
    texto = ("Artículo 1183.- La propiedad científica se rige por las leyes especiales.\n"
             "LIBRO TERCERO\nDe las sucesiones. Se deroga.\n" + NOTA + "\n"
             "TITULO PRIMERO\nDisposiciones preliminares. Se deroga.\n" + NOTA + "\n"
             "Artículo 1184.- Se deroga.\n" + NOTA + "\n"
             "Artículo 1185.- Se deroga.\n" + NOTA + "\n")
    us = _parse(texto)
    assert [u.numero for u in us] == [1183, 1184, 1185]
    assert us[0].cuerpo == "Artículo 1183.- La propiedad científica se rige por las leyes especiales."
    assert "Disposiciones preliminares" in us[1].titulo
    # Sin el rasgo, el nombre derogado quedaba en el artículo anterior.
    sin = _parse(texto, ESTATAL_BASE.con(pre_texto=oaxaca.PERFIL.pre_texto))
    assert "De las sucesiones" in sin[0].cuerpo


def test_nombre_derogado_tras_la_nota_del_capitulo():
    texto = ("Artículo 176.- Texto del artículo.\n"
             "Artículo 176 Bis.- Se deroga.\n" + NOTA + "\n"
             "CAPITULO III\nDel contrato de matrimonio con relación a los bienes. Se deroga.\n" + NOTA + "\n"
             "Disposiciones Generales. Se deroga.\n" + NOTA + "\n"
             "Artículo 177.- Se deroga.\n" + NOTA + "\n")
    us = _parse(texto)
    assert [u.numero for u in us] == [176, 176, 177]
    assert "Disposiciones Generales" not in us[1].cuerpo
    assert "Del contrato de matrimonio" in us[2].capitulo
    assert us[2].epigrafe == "Disposiciones Generales. Se deroga."


def test_nombre_derogado_largo_bajo_su_rotulo():
    texto = ("Artículo 424.- Derogado.\n"
             "TITULO OCTAVO\nDe la patria potestad. Se deroga.\n" + NOTA + "\n"
             "CAPITULO I\n"
             "De los efectos de la patria potestad respecto de la persona de los hijos. Se deroga.\n"
             + NOTA + "\n"
             "Artículo 425.- Se deroga.\n" + NOTA + "\n")
    us = _parse(texto)
    assert [u.numero for u in us] == [424, 425]
    assert us[0].cuerpo == "Artículo 424.- Derogado."
    assert us[1].capitulo.endswith("respecto de la persona de los hijos. Se deroga.")
