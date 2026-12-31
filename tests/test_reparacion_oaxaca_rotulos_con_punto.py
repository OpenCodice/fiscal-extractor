"""Oaxaca: rótulos de encabezado que el parser no leía como estructura.

- 'LIBRO SEGUNDO.' con punto (Ley Orgánica del Poder Judicial): el Libro, su
  nombre y a veces el Título de debajo quedaban al final del artículo anterior.
- 'Título Sexto.' / su nombre / 'Capítulo I.': con el punto, el capítulo no
  contaba como estructura y el nombre del Título se quedaba en el artículo.
- 'Título Único' y 'Título primero' en caja de título bajo un Libro.
- 'CAPÍTULO UNDÉCIMO.' (Ley de Ordenamiento Territorial): el ordinal no estaba
  entre los del rótulo.
- 'SECCION PRIMERA: OCUPACION DE LA VIA PUBLICA' (Ley de Hacienda Municipal):
  rótulo y nombre en un renglón, demasiado largo para leerse como rótulo.
"""
import re

from extractor.estatales import oaxaca
from extractor.parsers.articulado import parse_texto
from extractor.perfil import ESTATAL_BASE

NOTAS = re.compile(oaxaca.NOTAS)


def _parse(texto, start, perfil=oaxaca.PERFIL):
    return parse_texto(texto, start=start, notas=NOTAS, perfil=perfil)


LIBRO = """Artículo 4.
Son órganos del Poder Judicial los que señala esta Ley.
(Artículo reformado mediante decreto número 2637, aprobado por la LXIV Legislatura del Estado el 18 de agosto del
2021 y publicado en el Periódico Oficial número 38 Octava Sección de fecha 18 de septiembre del 2021)
LIBRO SEGUNDO.
DEL TRIBUNAL SUPERIOR DE JUSTICIA DEL ESTADO.
Título Primero.
De su integración y funcionamiento.
Artículo 5.
El Tribunal Superior de Justicia se integrará por una Magistratura.
"""


def test_libro_con_punto_es_estructura():
    u4, u5 = _parse(LIBRO, 4)
    assert "LIBRO" not in u4.cuerpo and "DEL TRIBUNAL SUPERIOR" not in u4.cuerpo
    assert u4.cuerpo.rstrip().endswith("2021)_") or u4.cuerpo.rstrip().endswith("2021)")
    assert "integración y funcionamiento" not in u5.cuerpo
    assert u5.titulo.startswith("Título Primero")


TITULO_Y_CAPITULO = """Artículo 70.
Ningún integrante del Poder Judicial deberá ser cónyuge de los magistrados.
Título Sexto.
De los órganos de control interno.
Capítulo I.
De la visitaduría General.
Artículo 71.
La visitaduría general es un órgano interno de control.
"""


def test_nombre_del_titulo_sobre_capitulo_con_punto():
    u70, u71 = _parse(TITULO_Y_CAPITULO, 70)
    assert "control interno" not in u70.cuerpo
    assert u70.cuerpo.rstrip().endswith("de los magistrados.")
    assert "De los órganos de control interno" in u71.titulo
    assert "visitaduría" in u71.capitulo


TITULO_UNICO = """Artículo 46.
Los jueces tienen fe pública para certificar el contenido de los actos.
LIBRO CUARTO.
DE LA ADMINISTRACIÓN INTERNA
DEL TRIBUNAL SUPERIOR DE JUSTICIA DEL ESTADO.
Título Único.
De su naturaleza, integración y funcionamiento.
Artículo 47.
La administración del Tribunal estará a cargo de la dirección.
"""


def test_titulo_unico_bajo_libro():
    u46, u47 = _parse(TITULO_UNICO, 46)
    assert u46.cuerpo.rstrip().endswith("de los actos.")
    assert "naturaleza" not in u47.cuerpo
    assert u47.titulo.startswith("Título Único")


CAPITULO_UNDECIMO = """ARTÍCULO 51. Los consejos atenderán las denuncias ciudadanas.
(Artículo reformado mediante decreto número 725, aprobado por la LXIII Legislatura el 30 de septiembre del 2017 y publicada
en el Periódico Oficial Extra del 31 de octubre del 2017)
CAPÍTULO UNDÉCIMO.
DE LOS ORGANISMOS DE PARTICIPACIÓN SOCIAL Y DE CONSULTA MUNICIPALES
ARTÍCULO 52. Los municipios establecerán consejos de Desarrollo urbano.
"""


def test_capitulo_undecimo():
    u51, u52 = _parse(CAPITULO_UNDECIMO, 51)
    assert "UNDÉCIMO" not in u51.cuerpo and "ORGANISMOS" not in u51.cuerpo
    assert u52.capitulo.startswith("CAPÍTULO UNDÉCIMO")


def test_otros_estados_no_leen_undecimo():
    u51, _ = _parse(CAPITULO_UNDECIMO, 51, perfil=ESTATAL_BASE)
    assert "UNDÉCIMO" in u51.cuerpo


SECCION = """ARTICULO 109.- Las cuotas se establecerán en las Leyes de Ingresos Municipales.
SECCION PRIMERA: OCUPACION DE LA VIA PUBLICA
ARTICULO 110.- Son objeto de estos productos, la ocupación temporal de la superficie.
El pago se efectuará dentro de los primeros diez días de cada mes.
SECCION SEGUNDA: ARRENDAMIENTO DE LOCALES Y PISOS UBICADOS EN LOS
MERCADOS MUNICIPALES
ARTICULO 111.- Es objeto de estos productos el arrendamiento de locales.
"""


def test_seccion_con_nombre_tras_dos_puntos():
    u109, u110, u111 = _parse(SECCION, 109)
    assert "SECCION" not in u109.cuerpo and "SECCION" not in u110.cuerpo
    assert u110.seccion.startswith("SECCION PRIMERA") and "VIA PUBLICA" in u110.seccion
    assert "MERCADOS MUNICIPALES" in u111.seccion


def test_cita_partida_no_pierde_el_punto():
    texto = "Se aplicarán las reglas del\nTítulo Segundo.\n"
    assert oaxaca._rotulo_sin_punto(texto) == texto
    assert oaxaca._rotulo_sin_punto("Fin.\nLIBRO SEGUNDO.\n") == "Fin.\nLIBRO SEGUNDO\n"
    assert oaxaca._seccion_con_nombre("SECCION CUARTA: USO DE LAS PENSIONES MUNICIPALES.") == (
        "SECCION CUARTA\nUSO DE LAS PENSIONES MUNICIPALES.")


def test_pie_de_sitio_con_correo():
    paginas = [f"ARTICULO {n}.- Texto de la página\nque sigue\nwww.congresooaxaca.gob.mx {n} "
               "ciilceo@congresooaxaca.gob.mx" for n in range(1, 11)]
    limpias = oaxaca._sin_pie_de_sitio(paginas)
    assert all("congresooaxaca" not in p for p in limpias)
    assert limpias[0].endswith("que sigue")
