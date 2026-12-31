"""Oaxaca: la nota de un encabezado con su nombre al final del último artículo
('(Sección Séptima adicionada mediante Decreto Número 1236, …)' tras el 136 Bis
del Código Penal; 'Capítulo IV Bis adicionado mediante Decreto Núm. 704, …'
entre las notas del 126 Unvicies de la Ley Orgánica Municipal) anota la
estructura; el punto que cierra una nota ('…del 2025).') se queda con ella; los
rótulos con errata ('ARTÍCUILO 98 Bis.-', 'ARTÍCULO 232 Bis A. –', '126
TERVICIES.-') abren su artículo; la fracción 'IV.-' tras '; y' y el renglón que
cierra con un guion en vez del punto ('…territoriales-') abren su párrafo."""
import re

from extractor.build import render_markdown
from extractor.estatales import oaxaca
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE, cortes_geometricos, parse_texto
from extractor.perfil import ESTATAL_BASE, HEREDADOS, Rasgo

_CP = "oaxaca/codigo-penal"
_LOM = "oaxaca/ley-organica-municipal"


def _doc(clave):
    return next(d for d in oaxaca.LEYES if d.clave == clave)


def _unidades(texto, clave):
    doc = _doc(clave)
    us = parse_texto(texto, int(re.search(r"\d+", texto).group()), huecos=True, estatal=True,
                     notas=re.compile(doc.notas), perfil=oaxaca.PERFIL)
    return us, doc


def _parrafos(u, doc):
    cuerpo = render_markdown(u, doc).split("\n\n", 1)[1]
    return [p.strip() for p in cuerpo.strip().split("\n\n")]


def test_rasgos_solo_de_oaxaca():
    for r in (Rasgo.NOTA_DE_ENCABEZADO_CON_NOMBRE, Rasgo.FRACCION_GUION_TRAS_CIERRE,
              Rasgo.GUION_COMO_PUNTO_FINAL):
        assert oaxaca.PERFIL.lee(r)
        assert r not in HEREDADOS


_TEXTO_136 = """\
ARTÍCULO 136.- Derogado.
SECCIÓN SÉPTIMA
DE LAS DEMÁS CAUSAS DE EXTINCIÓN
ARTÍCULO 136 Bis.- Respecto de las causas de extinción señaladas en las fracciones VII, VIII y IX
del artículo 98 Bis, se estará a lo dispuesto por el Código Nacional de Procedimientos Penales.
(Sección Séptima adicionada mediante Decreto Número 1236, aprobado el 26 de marzo del 2015 y publicado en el
Periódico Oficial Extra del 7 de mayo del 2015)
LIBRO SEGUNDO.
TITULO PRIMERO.
Delitos contra la seguridad interior del Estado.
CAPITULO I.
Rebelión y Espionaje.
ARTÍCULO 137.- Cometen el delito de rebelión, los que se alzan en armas.
"""


def test_nota_de_seccion_al_final_del_articulo_es_estructura():
    texto = oaxaca._nota_en_un_renglon(_TEXTO_136)
    us, doc = _unidades(texto, _CP)
    bis = next(u for u in us if u.numero == 136 and u.ordinal)
    ps = _parrafos(bis, doc)
    assert ps == ["Respecto de las causas de extinción señaladas en las fracciones VII, VIII y IX "
                  "del artículo 98 Bis, se estará a lo dispuesto por el Código Nacional de "
                  "Procedimientos Penales."]


_TEXTO_126 = """\
ARTÍCULO 126.- Los ayuntamientos promoverán la contraloría social.
ARTÍCULO 126 UNVICIES.- Asimismo, la Auditoría Superior de Fiscalización del Estado de Oaxaca deberá capacitar
a los comités de contraloría social para el ejercicio de sus funciones.
Capítulo IV Bis adicionado mediante Decreto Núm. 704, aprobado el 30 de agosto del 2017 y publicado en el Periódico Oficial Extra
del 20 de octubre del 2017.
Artículo reformado mediante Decreto Núm. 1639, aprobado por la LXIV Legislatura el 26 de agosto del 2020 y publicado en el
Periódico Oficial 39 Séptima Sección del 26 de septiembre del 2020.
(Artículo reformado mediante decreto número 961, aprobado por la LXV Legislatura del Estado el 8 de marzo del 2023 y publicado
en el Periódico Oficial número 11 Vigésima Sección de fecha 18 de marzo del 2023)
Sección Segunda
De las Sanciones a la Contraloría Interna Municipal
ARTÍCULO 126 DUOVICIES.- Las Contralorías Internas Municipales deben cumplir en todo momento las
obligaciones contenidas en la presente ley.
(Artículo adicionado mediante decreto número 1614, aprobado por la LXIV Legislatura del Estado el 12 de agosto del 2020 y
publicado en el Periódico Oficial número 40 Secta Sección del 3 de octubre del 2020)
ARTÍCULO 126 TERVICIES.- Las Contralorías Internas Municipales que incumplan serán sancionados.
(Artículo adicionado mediante decreto número 1614, aprobado por la LXIV Legislatura del Estado el 12 de agosto del 2020 y
publicado en el Periódico Oficial número 40 Secta Sección del 3 de octubre del 2020)
"""


def test_nota_de_capitulo_entre_notas_y_tervicies():
    texto = oaxaca._nota_en_un_renglon(_TEXTO_126)
    us, doc = _unidades(texto, _LOM)
    us = [u for u in us if u.ordinal]
    assert [u.ordinal.lower() for u in us] == ["unvicies", "duovicies", "tervicies"]
    ps = _parrafos(us[0], doc)
    assert not any("Capítulo IV Bis" in p for p in ps)
    assert ps[1].startswith("_Artículo reformado mediante Decreto Núm. 1639")
    assert ps[2].startswith("_(Artículo reformado mediante decreto número 961")
    assert "TERVICIES" not in "\n".join(_parrafos(us[1], doc))


def test_tervicies_es_rotulo():
    m = ARTICULO_ESTATAL_RE.match("ARTÍCULO 126 TERVICIES.- Las Contralorías Internas")
    assert m and m.group(1) == "126"


def test_rotulos_con_errata():
    t = ("ARTÍCUILO 98 Bis.- La pretensión punitiva y la potestad para ejecutar las penas y medidas de\n"
         "ARTÍCULO 232 Bis A. – Comete el delito de suplantación de identidad digital, quien\n"
         "según el ARTÍCUILO 5 citado. – nada\n")
    s = oaxaca._rotulo_abreviado(oaxaca._rotulo_con_errata(t))
    assert s.split("\n")[0].startswith("ARTÍCULO 98 Bis.- La pretensión")
    assert s.split("\n")[1].startswith("ARTÍCULO 232 Bis-A.- Comete")
    assert s.split("\n")[2] == "según el ARTÍCUILO 5 citado. – nada"


def test_punto_de_la_nota_vuelve_a_su_renglon():
    pags = ["(Artículo reformado mediante decreto número 814, … de fecha 25 de octubre del 2025)\n.\n"
            "ARTÍCULO 44.- Texto.\nUn renglón\n.\n"]
    s = oaxaca._punto_tras_nota(pags)[0]
    assert s.startswith("(Artículo reformado mediante decreto número 814, … de fecha 25 de octubre del 2025).\n"
                        "ARTÍCULO 44.-")
    assert s.endswith("Un renglón\n.\n")


def _r(texto, top, x1=587, x0=71.4):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "palabra": 16.0,
            "margen": 587, "justificada": True}


def test_fraccion_con_guion_tras_punto_y_coma():
    pags = [[_r("II.- Votar y ser votado y votada para los cargos de elección popular de carácter", 100, x0=44),
             _r("III.- Presentar ante las autoridades municipales proyectos para reglamentos o normas de carácter municipal; y", 112.7, x0=44),
             _r("IV.- Colaborar en las actividades de participación ciudadana.", 125.4, 330, x0=44)]]
    texto = "\n".join(r["texto"] for r in pags[0])
    par = (pags[0][1]["texto"], pags[0][2]["texto"])
    assert cortes_geometricos(pags, texto, 12.66, oaxaca.PERFIL).get(par) is True
    assert cortes_geometricos(pags, texto, 12.66, ESTATAL_BASE).get(par) is not True


def test_guion_en_vez_de_punto_cierra_el_parrafo():
    pags = [[_r("II. Autorizar la creación y participar en la administración de sus reservas territoriales y ecológicas, así como", 533.4, x0=44),
             _r("en la elaboración y aplicación de programas de ordenamiento en la materia; autorizar, controlar y vigilar la", 546.0),
             _r("utilización del suelo en sus jurisdicciones territoriales-", 558.7, 332.5),
             _r("En los municipios que se rigen por sus propios sistemas normativos indígenas, la creación de reservas y", 577.3),
             _r("el otorgamiento de licencias y permisos para uso de suelo y cambio de uso de suelo estará sujeta además", 590.0)]]
    texto = "\n".join(r["texto"] for r in pags[0])
    par = (pags[0][2]["texto"], pags[0][3]["texto"])
    assert cortes_geometricos(pags, texto, 12.66, oaxaca.PERFIL).get(par) is True
    assert cortes_geometricos(pags, texto, 12.66, ESTATAL_BASE).get(par) is None
    # Un guion de palabra partida al margen no cierra nada.
    pags[0][2] = _r("utilización del suelo en sus jurisdicciones territo-", 558.7)
    texto = "\n".join(r["texto"] for r in pags[0])
    par = (pags[0][2]["texto"], pags[0][3]["texto"])
    assert cortes_geometricos(pags, texto, 12.66, oaxaca.PERFIL).get(par) is not True
