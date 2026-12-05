"""Yucatán: la Unidad de Servicios Técnico-Legislativos del Congreso del Estado.

El Congreso (`congresoyucatan.gob.mx/legislacion/{codigos,leyes}`) publica una
tabla por categoría con el PDF vigente de cada ordenamiento (y su versión en
Word). El nombre del PDF es un hash fijo por ley más la fecha de la última
actualización ('…_2026-10-22.pdf') o, en las más viejas, un nombre estable
('ley_46.pdf'): el patrón de cada ley es ese hash o nombre, sin la fecha.
Cada PDF abre con su portada y su índice y repite en cada página un
encabezado ('H. Congreso del Estado de Yucatán Última Reforma D.O. …'). Las
notas de reforma van en un renglón propio, después de lo que anotan:
'Párrafo reformado D.O. 03-01-2024', 'Artículo adicionado D.O. 07-06-2022'.
"""
import re
from dataclasses import replace

from . import ley
from ..perfil import ESTATAL_BASE, Rasgo

# Cada PDF abre con portada, índice ('ARTÍCULO 1. Objeto' … 'TRANSITORIOS') y el
# decreto de expedición con su exposición de motivos: la ley empieza después.
# Tras los transitorios, los decretos de reforma van a interlineado más cerrado
# que la ley (ver `articulado._interlineado_de_la_ley`). Sus notas siempre
# llevan fecha, y un epígrafe puede seguir a una oración que cierra con comilla
# ('…la partición.”'), o partirse tras una partícula ('…erigido como' /
# 'Tribunal Constitucional').
# El texto del artículo pegado al epígrafe del rótulo, sin espacio ('Artículo 19.
# Participación social en generación de políticas públicasEl Comité' /
# 'Coordinador del Estado promoverá…'): la palabra pegada pasa al renglón del
# texto, que sigue en el siguiente.
_PEGADO_AL_EPIGRAFE_RE = re.compile(
    r"(?m)^((?:Art[íi]culo|ARTÍCULO)\s+\d+[^\n]{20,}?[a-záéíóúñ])"
    r"((?:El|La|Los|Las|Lo|En|Cuando|Para|Toda|Todo)\s[^\n]*)\n(?=[^\n])")


def _texto_pegado_al_epigrafe(texto: str) -> str:
    return _PEGADO_AL_EPIGRAFE_RE.sub(r"\1\n\2 ", texto)


# El rótulo de los artículos con letra lleva a veces espacios en torno al guion,
# un guion largo o un espacio antes del '.-' ('Artículo 7- I.-', 'Artículo 28 - A
# .-', 'Artículo 253 – B.-', 'Artículo 275 – I .-'), y en alguno falta el espacio
# tras 'Artículo' ('Artículo152. Determinación…'): se escriben como los demás
# ('Artículo 7-I.-', 'Artículo 152.').
_LETRA_SEPARADA_RE = re.compile(
    r"(?m)^(Art[íi]culo\s+\d+)(?:\s+[-–]\s*|[-–]\s+|\s*–\s*)([A-ZÑ])\s*\.-")
_NUMERO_PEGADO_RE = re.compile(r"(?m)^(Art[íi]culo)(\d+\.\s+[A-ZÁÉÍÓÚÑ])")


def _rotulo_con_letra_separada(texto: str) -> str:
    texto = _LETRA_SEPARADA_RE.sub(r"\1-\2.-", texto)
    return _NUMERO_PEGADO_RE.sub(r"\1 \2", texto)


# Un glifo '¬' (la marca de guion opcional de Word) pegado al '.-' del rótulo
# ('Artículo 120.-¬ Las prestaciones…', Ley de los Trabajadores al Servicio del
# Estado y Municipios): no es texto de la ley.
_GLIFO_TRAS_ROTULO_RE = re.compile(r"(?m)^((?:Art[íi]culo|ARTÍCULO)\s+\d+[^\n]{0,12}?\.-)[ \t]*¬[ \t]*")


def _sin_glifo_tras_rotulo(texto: str) -> str:
    return _GLIFO_TRAS_ROTULO_RE.sub(r"\1 ", texto)


PERFIL = ESTATAL_BASE.con(Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1, Rasgo.INTERLINEADO_DE_LA_LEY,
                          Rasgo.EPIGRAFE_TRAS_COMILLA_DE_CIERRE,
                          Rasgo.EPIGRAFE_PARTIDO_TRAS_PARTICULA,
                          Rasgo.NOTA_SIN_FECHA_NO_ES_NOTA,
                          # El número de página de tres cifras sale en dos trozos
                          # ('10 0'); el párrafo que abre una página lleva sangría;
                          # la fracción invalidada va entre corchetes ('[VI.- …') y
                          # una fracción cierra a veces con '; o,'.
                          Rasgo.NUMERO_DE_PAGINA_PARTIDO,
                          Rasgo.SANGRIA_TRAS_SALTO_DE_PAGINA,
                          Rasgo.FRACCION_ENTRE_CORCHETES,
                          Rasgo.FRACCION_TRAS_CONJUNCION_CON_COMA,
                          # La penúltima fracción o inciso cierra con ', y'.
                          Rasgo.FRACCION_TRAS_COMA_Y,
                          # Entre párrafos va el espacio de un párrafo: sin él, un
                          # renglón corto que cierra la oración sigue en el siguiente.
                          Rasgo.PARRAFO_SOLO_CON_ESPACIO,
                          # Una lista numerada a varias columnas sin bordes (los
                          # municipios): cada renglón del PDF, su propio párrafo.
                          Rasgo.RENGLON_DE_LISTA_EN_COLUMNAS,
                          # Epígrafes: en el renglón del rótulo de unos artículos
                          # adicionados ('Artículo 371 Bis. Órgano de control
                          # interno') o envuelto en minúscula ('…por falta' /
                          # 'administrativa no grave'); con comas junto a un
                          # artículo derogado en un renglón ('Artículo 146. Se
                          # deroga.'), o partido en un nombre propio
                          # ('…o el Ministerio' / 'Público').
                          Rasgo.EPIGRAFE_EN_ROTULO_SUELTO,
                          Rasgo.EPIGRAFE_EN_ROTULO_ENVUELTO_EN_MINUSCULA,
                          Rasgo.EPIGRAFE_CON_COMAS_JUNTO_A_DEROGADO,
                          Rasgo.EPIGRAFE_PARTIDO_EN_MAYUSCULA,
                          # El epígrafe del rótulo que llega al margen y sigue en
                          # uno o dos renglones en minúscula, con comas ('…la
                          # declaración patrimonial, de' / 'intereses y de la
                          # constancia…'), o que cierra con punto.
                          Rasgo.EPIGRAFE_EN_ROTULO_LARGO,
                          Rasgo.EPIGRAFE_EN_ROTULO_CON_PUNTO,
                          # La Ley de Salud tiene un 'Artículo 28-A.-' sin un 28.
                          Rasgo.LETRA_SIN_SU_BASE,
                          # El nombre del capítulo envuelto en minúscula, con su
                          # nota debajo ('Capítulo adicionado D.O. …').
                          Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA,
                          # El epígrafe suelto que cierra con punto, con su nota
                          # debajo ('Carrera Judicial.' / 'Epígrafe reformado DO
                          # 28-08-2025'), en la Ley Orgánica del Poder Judicial.
                          Rasgo.EPIGRAFE_CON_PUNTO_ANTES_DE_SU_NOTA,
                          # 'Artículos transitorios' cierra el articulado, y el
                          # renglón del rótulo que abre una oración ('Artículo
                          # 11 Ter. Para la atención…') no es su epígrafe (Ley
                          # de la Fiscalía General).
                          Rasgo.TRANSITORIOS_EN_MINUSCULA,
                          # Una fracción que cierra sin puntuación seguida de la
                          # numeral siguiente ('…para que entre en vigor' / 'V. La
                          # posibilidad…', LRA 16) y el artículo del decreto de
                          # expedición en minúsculas tras el último de la ley
                          # ('Artículo segundo. Se expide…', Ley de Asentamientos).
                          Rasgo.FRACCION_CONSECUTIVA_SIN_CIERRE,
                          Rasgo.ARTICULO_DE_DECRETO_EN_MINUSCULAS,
                          Rasgo.EPIGRAFE_EN_ROTULO_NO_ES_ORACION,
                          pre_texto=(_texto_pegado_al_epigrafe,
                                     _rotulo_con_letra_separada,
                                     _sin_glifo_tras_rotulo))

# La Ley de Asentamientos Humanos no deja siempre el espacio de un párrafo entre
# dos párrafos: el renglón corto que cierra la oración ('…a través de la' /
# 'coordinación metropolitana.') y el que sigue a interlineado normal ('Las
# dependencias y entidades…') son párrafos distintos, como dice el resto del
# texto (págs. 88, 103, 114, 115).
PERFIL_POR_LEY = {
    "ley-de-asentamientos-humanos-ordenamiento-territorial-y-desarrollo-urbano":
        replace(PERFIL, rasgos=PERFIL.rasgos - {Rasgo.PARRAFO_SOLO_CON_ESPACIO}),
}

MEDIO = "Diario Oficial del Gobierno del Estado de Yucatán"
_BASE = "https://www.congresoyucatan.gob.mx/legislacion/"

# 'Fracción reformada D.O. 28-06-2023', 'Párrafo reformado DO 11-05-2026',
# 'Numeral recorrido (antes fracción VII) D.O. 09-10-2023', 'Fe de Erratas D.O.
# 12/VII/2019': un renglón corto que abre con lo que se anota y lleva 'D.O.' y
# la fecha. El PDF escribe a veces 'Artíuclo' o 'Númeral'.
_OBJETO = (r"(?:n[uú]meral(?:es)?|art[íi]u?c?u?los?|p[áa]rrafos?|fracci[óo]n(?:es)?|incisos?|"
           r"cap[íi]tulos?|secci[óo]n(?:es)?|t[íi]tulos?|libros?|apartados?|bases?|"
           r"denominaci[óo]n|ep[íi]grafe|subincisos?|disposici[óo]n|transitorios?|letras?|"
           r"se\s+(?:modifica|recorre|adiciona|reforma|deroga)|nota\s+aclaratoria|"
           r"fe\s+de\s+erratas)")
# Algunas omiten 'D.O.' ('Artículo reformado 28-08-2025') o el día ('Párrafo
# adicionado D.O. XX-09-2021').
NOTAS = (r"^(?i:(?!art[íi]culo\s+\d)" + _OBJETO
         + r"\b[^\n]{0,100}?(?:\bD\.?\s?O\.?\s*(?:\d|XX\b)[^\n]{0,80}|\s\d{1,2}-\d{1,2}-\d{4}))$")


def _yuc(nombre: str, sigla: str, carpeta: str, archivo: str, **kw) -> object:
    # El índice es la tabla de la categoría; `archivo` es el hash (o nombre) del
    # PDF, que no cambia con la fecha del final.
    return ley("yucatan", nombre, sigla, medio=MEDIO, indice=f"{_BASE}{carpeta}",
               patron=rf"/storage/legislacion/{carpeta}/{archivo}(?:_\d{{4}}-\d{{2}}-\d{{2}})?\.pdf$",
               orden="unico", notas=NOTAS, **kw)


def _cod(nombre, sigla, archivo, **kw):
    return _yuc(nombre, sigla, "codigos", archivo, **kw)


def _ley(nombre, sigla, archivo, **kw):
    return _yuc(nombre, sigla, "leyes", archivo, **kw)


_PIE_DEROGADO_LSP = "*Derogado por el Decreto No. 516 publicado en el D.O. el 31 de mayo de 2004"
_PIES_DECRETO_789_LS = (
    "* Todos los artículos fueron derogados de acuerdo al Decreto 789 publicado en el Diario "
    "Oficial del Estado de fecha 9-Jul-207",
    "* De conformidad con lo dispuesto en el Decreto No. 789 publicado en el Diario Oficial "
    "de fecha 9 de julio de 2007",
    "* Todos los artículos se derogan de conformidad en el Decreto No. 789 publicado en el "
    "Diario Oficial de fecha 9 de julio de 2007",
    "* Todos los artículos se derogan de conformidad en el Decreto No. 789 publicado en el "
    "Diario Oficial del Estado de fecha 9-Jul-2007",
)


LEYES = [
    _cod("Código Civil del Estado de Yucatán", "CC Yuc", "ca9da342d9e6c5faf13d9e39e9ec6591"),
    # Pie de página de la nota del asterisco ('Los que … y *'), en varias páginas.
    _cod("Código Penal del Estado de Yucatán", "CP Yuc", "8203bd322be5e97fcb3a51358afe2e8a",
         titulos_encabezado=("* De conformidad en el Decreto 708 publicado en el Diario "
                             "Oficial de fecha 1 de octubre de 2006",)),
    _cod("Código de Familia para el Estado de Yucatán", "CF Yuc", "d474fca229d7858e2f1156c9c626a090"),
    _cod("Código Fiscal del Estado de Yucatán", "CFis Yuc", "5c6e68c9b7bea85e9384441c5a6e73ac"),
    _ley("Ley de Gobierno de los Municipios del Estado de Yucatán", "LGM Yuc",
         "255eec4eb35693e90da2e2bc4ab466f5"),
    _ley("Ley de Gobierno del Poder Legislativo del Estado de Yucatán", "LGPL Yuc",
         "5964b19d58ef965b908ef20705b1e772"),
    _ley("Ley de Instituciones y Procedimientos Electorales del Estado de Yucatán", "LIPE Yuc",
         "b09323d890b610a39ceef86569c88174"),
    _ley("Ley del Sistema de Medios de Impugnación en Materia Electoral del Estado de Yucatán",
         "LSMIME Yuc", "a6b2a1080222f1ca93ed410644e15d6e"),
    _ley("Ley de Responsabilidades Administrativas del Estado de Yucatán", "LRA Yuc",
         "7d1932a70d6d511d202eb3b093cceaa8"),
    _ley("Ley de lo Contencioso Administrativo del Estado de Yucatán", "LCA Yuc",
         "d43b55276abeebf37c1019df77f62312"),
    _ley("Ley de Educación del Estado de Yucatán", "LE Yuc", "7314a13cd808930fc4745f90ea39e404"),
    # Los artículos 61 a 74 ('SE DEROGA *') llevan su nota en el pie de las
    # págs. 29 y 30, en un renglón propio; en la pág. 30 cae entre dos
    # fracciones del artículo 76, que sigue en la página siguiente.
    _ley("Ley de Seguridad Pública del Estado de Yucatán", "LSP Yuc", "ley_46",
         titulos_encabezado=(_PIE_DEROGADO_LSP,)),
]

_INDICE_TRANSITORIOS = ("El índice del PDF termina con el rótulo «TRANSITORIOS» y el extractor "
                        "corta el texto ahí: no queda ningún artículo.")

FUERA = [
    (_cod("Código de la Administración Pública de Yucatán", "CAP Yuc",
          "16e5c95db63b190a1b8ab32a772fc24a", clave="codigo-de-la-administracion-publica"),
     _INDICE_TRANSITORIOS),
    (_ley("Ley de Asentamientos Humanos, Ordenamiento Territorial y Desarrollo Urbano del Estado de Yucatán",
          "LAHOTDU Yuc", "62e8f5b3cd953719619c0cdb71e7b094"), _INDICE_TRANSITORIOS),
    # Los artículos derogados por el Decreto 789 ('Artículo 26.- Se Deroga. *')
    # llevan la nota del asterisco en el pie de su página (págs. 23, 26, 54, 78 y
    # 117), en un renglón propio sobre el número de página.
    (_ley("Ley de Salud del Estado de Yucatán", "LS Yuc", "5f535c442f714fdd95623393b00a52f6",
          titulos_encabezado=_PIES_DECRETO_789_LS),
     _INDICE_TRANSITORIOS),
    (_ley("Ley de los Trabajadores al Servicio del Estado y Municipios de Yucatán", "LTSEM Yuc",
          "e5ab497f87b8dad56532e95c7f5cf769",
          clave="ley-de-los-trabajadores-al-servicio-del-estado-y-municipios"),
     _INDICE_TRANSITORIOS),
    (_ley("Ley Orgánica del Poder Judicial del Estado de Yucatán", "LOPJ Yuc",
          "9b61e60c8013d660df1fc8ecd6a2d5a0"),
     "Los títulos de sus capítulos y secciones ('CAPÍTULO ÚNICO.- DISPOSICIONES GENERALES') "
     "quedan pegados al final del artículo anterior."),
    (_ley("Ley de la Fiscalía General del Estado de Yucatán", "LFG Yuc",
          "fcd320973e8e24d5aae7c6e28c96761b"),
     "El último artículo absorbe el decreto de expedición y su exposición de motivos."),
    (_ley("Ley del Sistema Estatal Anticorrupción de Yucatán", "LSEA Yuc",
          "c1fc8306e64f7bcc9a8d83df15c04629", clave="ley-del-sistema-estatal-anticorrupcion"),
     "Los títulos de sus secciones quedan pegados al artículo anterior y el último artículo "
     "absorbe los decretos de reforma que siguen a la ley."),
]

# Reparación autónoma (scripts/reparacion.py promover, 2026-11-25): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "yucatan/codigo-de-la-administracion-publica",
    "yucatan/ley-de-asentamientos-humanos-ordenamiento-territorial-y-desarrollo-urbano",
    "yucatan/ley-organica-del-poder-judicial",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-11-30): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "yucatan/ley-de-la-fiscalia-general",
    "yucatan/ley-de-los-trabajadores-al-servicio-del-estado-y-municipios",
    "yucatan/ley-de-salud",
    "yucatan/ley-del-sistema-estatal-anticorrupcion",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]
