"""Veracruz: el Congreso del Estado (Secretaría General, Coordinación de
Investigaciones Legislativas).

Publica el texto vigente de cada ley en https://www.legisver.gob.mx/Inicio.php?p=co
(códigos) y `?p=le` (leyes): una tabla con un enlace por ley a
`leyes/LeyesPDF/<NOMBRE><ddmmaaaa>.pdf`, donde la fecha del nombre es la de la
última reforma y cambia con cada una, de modo que el patrón se ata al prefijo
del nombre y la fecha se deja libre. Las páginas y los PDF rechazan IP de fuera
de México: todo va por egress-mx (`via="mx"`). Las páginas enlazan también leyes
abrogadas y versiones viejas (`LOPODERJUDICIAL06112023.pdf`, 'ABROGADA'), que el
patrón no admite. El índice de códigos (`p=co`) enlaza con rutas relativas y
descarga bien; el de leyes (`p=le`) las enlaza con `http://…`, que el Worker
devuelve como la página de inicio: esas leyes esperan en `FUERA` una opción
para pedirlas con `https://`.

Cada página repite arriba el membrete del Congreso con la fecha de la última
actualización. Las notas de reforma van en su propio renglón, ANTES de lo que
anotan, entre paréntesis y en MAYÚSCULAS: '(REFORMADO, PRIMER PÁRRAFO; G.O. 5
DE NOVIEMBRE DE 2026)', '(ADICIONADA, G.O. 28 DE MAYO DE 2026)', a veces
partidas en dos renglones.
"""
import re

from ..perfil import ESTATAL_BASE, Rasgo
from . import ley

MEDIO = "Gaceta Oficial del Estado de Veracruz de Ignacio de la Llave"
_BASE = "https://www.legisver.gob.mx/Inicio.php?p="
_CODIGOS = _BASE + "co"
_LEYES = _BASE + "le"

# '(REFORMADO, G.O. 31 DE JULIO DE 2017)', '(REFORMADO; G.O. …)', '(REFORMADO,
# PRIMER PÁRRAFO; G.O. …)', '(DEROGADO, G.O. …)', '(FE DE ERRATAS, G.O. …)'.
# El PDF trae a veces el verbo con las letras cambiadas ('(ADICIONDAO, G.O.
# |5 DE MARZO DE 2017)', Código Hacendario Municipal; '(REFROMADA, …)', Código
# Penal): sigue siendo la nota. La fe de erratas abreviada '(F. E. 20 DE
# FEBRERO DE 2015)', pegada a la nota de un capítulo ('(ADICIONADO, CAPÍTULO
# VI TER, G.O. 27 DE ENERO DE 2015)(F. E. 20 DE FEBRERO DE 2015)' / 'CAPÍTULO
# VI TER', Código Penal), también: sin ella la nota quedaba al final del 173 Bis.
_VERBO = (r"(?:RE?FORMAD|REFROMAD|ADICIONAD|ADICIOND[AO]|DEROGAD|REUBICAD|RECORRID|CAMBIAD|ACLARAD|"
          r"FE\s+DE\s+ERRATAS|F\.\s?DE\s?E\b|F\.\s?E\.)")
# La marca de la Gaceta no siempre está ('G.O 30 DE…', '; 16 DE DICIEMBRE DE
# 2013)', 'RFORMADO'): sin «G.O.», la nota se reconoce por su fecha.
_FECHA = r"\d{1,2}\s+DE\s+[A-ZÁÉÍÓÚ]+\s+DE[L]?\s+\d{4}"
_UNA = rf"\((?:[A-ZÁÉÍÓÚÑ.,;\s]*?){_VERBO}[^()]*?(?:G\.\s?O\b|{_FECHA})[^()]*\)"
# La nota a la que el PDF dejó sin paréntesis, sola en su renglón y con la
# marca de la Gaceta ('ADICIONADO, G.O. 9 DE MAYO DE 2025' antes del 'Artículo
# 59 Quinquies', Código de Derechos): es la misma nota previa.
_SIN_PARENTESIS = rf"(?:ADICIONAD|RE?FORMAD|DEROGAD)[OA]S?,\s*G\.\s?O\.\s*{_FECHA}"
# La nota del editor entre paréntesis, en varios renglones, antes de un título
# ('(N. DE E. SE REDUCE A NUEVE EL NUMERO DE CAPITULOS' / 'DEL PRESENTE TITULO,
# …PARA QUEDAR COMO SIGUE)' / 'TITULO DECIMOSEGUNDO', Código Civil): anota la
# estructura, no es texto del artículo anterior.
_DEL_EDITOR = r"\(N\.\s?DE\s?E\.[^()]*\)"
# La declaración de invalidez de la Suprema Corte, sola en su renglón entre
# la nota de reforma y el artículo que anota, con el asterisco de la nota del
# editor ('(REFORMADO G.O. 7 DE FEBRERO DE 2013)' / '(DECLARADO INVALIDO POR
# EXTENSIÓN POR SENTENCIA DE LA SCJN)*' / 'Artículo 163 Bis. …', Código
# Penal; a veces '…SCJN))*' o '…SCJN*)'): es nota previa, no el último párrafo
# del artículo anterior.
_INVALIDEZ = r"\(DECLARAD[OA]S?\s+INV[AÁ]LID[OA]S?\b[^()]*?SCJN\*?\)\)?\*?"
# La nota a la que el PDF dejó sin el paréntesis de cierre, sola en su renglón
# antes del artículo ('(DECLARADO INVALIDO POR SENTENCIA DE LA SCJN*)' /
# '(REFORMADO, G.O. 11 DE MARZO DE 2021' / 'Artículo 331. …', Código Penal):
# es la misma nota previa.
_SIN_CIERRE = rf"\((?:RE?FORMAD|ADICIONAD|DEROGAD)[OA]S?,\s*G\.\s?O\.\s*{_FECHA}"
# La nota con solo la fecha de la Gaceta y el asterisco de una nota del editor,
# antes de un encabezado ('(G.O. 27 DE SEPTIEMBRE DE 2018)' / '*' / 'CAPÍTULO
# II TER', Código Penal): anota el capítulo. `_asterisco_suelto_tras_nota`
# junta antes el asterisco a su renglón.
_SOLO_FECHA = rf"\(G\.\s?O\.\s*{_FECHA}\)[ \t]*\*"
# La nota del editor que anota un capítulo entero, tras su último artículo y
# antes del encabezado del capítulo siguiente, con el asterisco solo en el
# renglón de arriba ('*' / 'Nota de Editor. Este Capítulo fue Derogado por el
# Decreto 678 …' / '… las fichas de reforma No. 92 y 95)' / 'CAPÍTULO III',
# Código Penal, tras el 318 Nonies): no es texto del último artículo, sino
# estructura. `_nota_de_capitulo_en_un_renglon` la junta antes en un renglón.
_NOTA_DE_CAPITULO = r"\*[ \t]*Nota\s+de\s+[Ee]ditor\.[ \t]+Este\s+Cap[íi]tulo\s+fue\b[^\n]*"
NOTAS_PREVIAS = (rf"^(?:{_UNA}(?:[ \t]*{_UNA})*|{_SIN_PARENTESIS}|{_SIN_CIERRE}|{_DEL_EDITOR}"
                 rf"|{_INVALIDEZ}|{_SOLO_FECHA}|{_NOTA_DE_CAPITULO})$")
# La nota del editor marcada con asterisco, tras el texto que anota ('…las
# disposiciones legales aplicables.*' / '*Nota de Editor: Modificada su
# numeración por corrimiento, por la adición de la fracción XLII, del' /
# 'decreto 236 de fecha 1 de julio de 2022.', Código Financiero, art. 186): es
# una nota, no texto de la ley. Anota lo de arriba, así que no es nota previa;
# `_nota_del_editor_en_un_renglon` la junta antes en un solo renglón.
_NOTA_DEL_EDITOR_ASTERISCO = r"\*[ \t]*Nota\s+de\s+[Ee]ditor[:.]"
NOTAS = rf"(?:{NOTAS_PREVIAS}|^{_NOTA_DEL_EDITOR_ASTERISCO}.*$)"
_MAX_RENGLONES_NOTA_DEL_EDITOR = 8
_NOTA_DEL_EDITOR_RE = re.compile(rf"^[ \t]*{_NOTA_DEL_EDITOR_ASTERISCO}")
_ABRE_OTRA_COSA_RE = re.compile(r"^[ \t]*(?:\(|ART[ÍI]CULO\b|Art[íi]culo\b|T[ÍI]TULO\b|CAP[ÍI]TULO\b|SECCI[ÓO]N\b|[IVXLC]+\.)")


_CIERRA_CON_REMISION_RE = re.compile(r"\.[ \t]+\([^()]*\.\)$")


def _cierra_nota(nota: str) -> bool:
    # La nota cierra con su punto o, si termina con la remisión entre
    # paréntesis ('… el 9 de octubre de 2019. (Ver parte final de este
    # documento en la sección de' / 'registro de reformas y modificaciones.)',
    # Código Penal, arts. 42, 94, 167, 206 Ter, 318 y 371), con el punto y el
    # paréntesis que cierra esa remisión, abierto dentro de la misma nota.
    return nota.endswith(".") or _CIERRA_CON_REMISION_RE.search(nota) is not None


def _nota_del_editor_en_un_renglon(texto: str) -> str:
    lineas = texto.split("\n")
    salida: list[str] = []
    i = 0
    while i < len(lineas):
        ln = lineas[i]
        if _NOTA_DEL_EDITOR_RE.match(ln):
            nota, j = ln.rstrip(), i + 1
            while (not _cierra_nota(nota) and j < len(lineas) and j - i <= _MAX_RENGLONES_NOTA_DEL_EDITOR
                   and lineas[j].strip() and not _ABRE_OTRA_COSA_RE.match(lineas[j])
                   and not _NOTA_DEL_EDITOR_RE.match(lineas[j])):
                nota = f"{nota} {lineas[j].strip()}"
                j += 1
            if _cierra_nota(nota):
                salida.append(nota)
                i = j
                continue
        salida.append(ln)
        i += 1
    return "\n".join(salida)

_ASTERISCO_SUELTO_RE = re.compile(rf"(?m)^([ \t]*\(G\.\s?O\.\s*{_FECHA}\))[ \t]*\n[ \t]*\*[ \t]*$")


def _asterisco_suelto_tras_nota(texto: str) -> str:
    return _ASTERISCO_SUELTO_RE.sub(r"\1 *", texto)


# '*' solo en su renglón, la nota del editor sobre el capítulo en varios
# renglones y, justo después, el encabezado del capítulo siguiente: la nota
# va en un solo renglón, con su asterisco ('* Nota de Editor. Este Capítulo
# fue …'), para que se lea como nota previa del encabezado.
_NOTA_DE_CAPITULO_RE = re.compile(
    r"(?m)^[ \t]*\*[ \t]*\n([ \t]*Nota[ \t]+de[ \t]+[Ee]ditor\.[ \t]+Este[ \t]+Cap[íi]tulo[ \t]+fue\b"
    r"[^\n]*(?:\n(?![ \t]*(?:CAP[ÍI]TULO|T[ÍI]TULO|SECCI[ÓO]N|LIBRO|ART[ÍI]CULO|Art[íi]culo)\b)[^\n]+){0,15})"
    r"\n(?=[ \t]*(?:CAP[ÍI]TULO|T[ÍI]TULO)\b)")


def _nota_de_capitulo_en_un_renglon(texto: str) -> str:
    return _NOTA_DE_CAPITULO_RE.sub(
        lambda m: "* " + " ".join(ln.strip() for ln in m.group(1).split("\n")) + "\n", texto)


# La fracción cuya nota de reforma va tras el numeral, en su renglón, con el
# texto de la fracción en el renglón siguiente ('LIII. (REFORMADA, G.O. 17 DE
# SEPTIEMBRE DE 2020)' / 'Servicios en sala audiovisual por hora: 3.2974 UMA',
# Código de Derechos, art. 50): el numeral, la nota y el texto son un solo
# párrafo, en el orden del PDF. Sin unirlos, el texto quedaba como párrafo
# suelto sin numeral y, al cerrar el artículo, con forma de encabezado.
_FRACCION_CON_NOTA_RE = re.compile(
    rf"(?m)^([ \t]*[IVXLC]+\.[ \t]*{_UNA})[ \t]*\n[ \t]*(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñ])"
    r"(?!Art[íi]culo\b|ART[ÍI]CULO\b)")


def _fraccion_con_nota_tras_el_numeral(texto: str) -> str:
    return _FRACCION_CON_NOTA_RE.sub(r"\1 ", texto)


# El rótulo con el texto pegado tras '.-' cuando el texto abre con una letra
# suelta ('Artículo 409.-A fin de que las entidades…', Código Hacendario
# Municipal): esa 'A' es la primera palabra del texto, no la letra del
# artículo. Se separa del rótulo con un espacio.
_PALABRA_PEGADA_AL_ROTULO_RE = re.compile(
    r"(?m)^([ \t]*(?:ART[ÍI]CULO|Art[íi]culo)\s+\d+\.-)(?=[A-ZÁÉÍÓÚÑ]\s+[a-záéíóúñ])")


def _palabra_de_una_letra_pegada_al_rotulo(texto: str) -> str:
    return _PALABRA_PEGADA_AL_ROTULO_RE.sub(r"\1 ", texto)


# El rótulo del artículo con letra, solo en su renglón y con la letra separada
# por un espacio ('ARTICULO 339 A', Código Civil), con su
# texto en el renglón siguiente: se escribe con guion ('ARTICULO 339-A'), como
# los demás artículos con letra. Sin él, el rótulo quedaba dentro del artículo
# anterior.
_LETRA_SUELTA_RE = re.compile(
    r"(?m)^([ \t]*(?:ART[ÍI]CULO|Art[íi]culo)\s+\d+)[ \t]+([A-Z])[ \t]*$")


def _rotulo_con_letra_suelta(texto: str) -> str:
    return _LETRA_SUELTA_RE.sub(r"\1-\2", texto)


# La tabla sin bordes cuyas filas acaban en una cifra ('Reacción 3,583.00' /
# 'HELICÓPTEROS 551.00'; '8 0.667' / '9 0.500', Código Financiero, arts. 136 J y
# 136 M), seguida de un párrafo en prosa ('Tratándose de motocicletas…'): la
# última fila no cierra con punto, pero el párrafo que sigue es otro. Se
# separa con un renglón en blanco cuando las dos últimas filas son cortas y
# acaban en cifra, y lo que sigue es un renglón largo de prosa.
_FILA_CON_CIFRA = r"[^\n]{0,45}\S[ \t]+\$?[ \t]?\d[\d,]*(?:\.\d+)?"
_PROSA_TRAS_TABLA_RE = re.compile(
    rf"(?m)^({_FILA_CON_CIFRA}[ \t]*\n{_FILA_CON_CIFRA})[ \t]*\n"
    r"(?=[ \t]*[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:[ \t]+\S+){6,})")


def _parrafo_tras_tabla_con_cifras(texto: str) -> str:
    return _PROSA_TRAS_TABLA_RE.sub("\\1\n\n", texto)


PERFIL = ESTATAL_BASE.con(
    # El nombre del capítulo que envuelve en minúscula y cierra con punto, con
    # su nota debajo y luego el artículo ('CAPÍTULO IV' / 'De la tutela legítima
    # de las personas … ebrios' / 'consuetudinarios, y de los que … enervantes.'
    # / '(REFORMADO, G.O. 30 DE ABRIL DE 2009)' / 'ARTICULO 435', Código Civil).
    Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA,
    # 'CAPÍTULO VI' / '(CAPITULO DEROGADO, …)' / su nombre / 'Se deroga' /
    # '(DEROGADO, 4 DE FEBRERO DE 2025)' / 'Artículo 259-A. Se deroga' (Código
    # de Procedimientos Administrativos): la última nota es del artículo.
    Rasgo.NOTA_TRAS_DEROGA_DE_ENCABEZADO,
    # '(REFORMADO, G.O. 29 DE JULIO DE 2013)' / '339-A' / 'El procedimiento se
    # suspenderá:' (Código de Procedimientos Civiles): el rótulo sin la palabra.
    Rasgo.ROTULO_SIN_PALABRA_TRAS_NOTA,
    # '…ni de inversión' / 'prioritaria' al pie y 'El Municipio y las entidades…'
    # al abrir la página siguiente (Código Hacendario Municipal, art. 422).
    Rasgo.PARRAFO_SIN_PUNTO_AL_PIE,
    pre_texto=(_fraccion_con_nota_tras_el_numeral, _palabra_de_una_letra_pegada_al_rotulo,
               _rotulo_con_letra_suelta,
               _nota_del_editor_en_un_renglon, _parrafo_tras_tabla_con_cifras,
               _asterisco_suelto_tras_nota, _nota_de_capitulo_en_un_renglon))


def _ver(nombre: str, sigla: str, indice: str, prefijo: str, **kw) -> object:
    # `prefijo`: el comienzo del nombre del PDF; lo que sigue es la fecha.
    return ley("veracruz", nombre, sigla, medio=MEDIO, indice=indice, via="mx",
               patron=rf"/LeyesPDF/{prefijo}\d{{6,8}}[A-Za-z0-9]*\.pdf$", orden="unico",
               notas=NOTAS, notas_previas=NOTAS_PREVIAS, **kw)


LEYES = [
    _ver("Código Electoral para el Estado de Veracruz de Ignacio de la Llave", "CE Ver",
         _CODIGOS, "CODIGOELECTORAL"),
    _ver("Código Financiero para el Estado de Veracruz de Ignacio de la Llave", "CF Ver",
         _CODIGOS, "CODIGOFINANCIEROPARAELEDODEVERACRUZ"),
    _ver("Código de Procedimientos Administrativos para el Estado de Veracruz de Ignacio de la Llave",
         "CPA Ver", _CODIGOS, "CPADMINISTRATIVOS"),
    _ver("Código Hacendario Municipal para el Estado de Veracruz de Ignacio de la Llave",
         "CHM Ver", _CODIGOS, "CODIGOHACENDARIOMUNICIPALPARAELESTADODEVERACRUZ"),
]

_HTTP = (
    "El índice de leyes de su sitio enlaza el PDF con una dirección «http://» que, pedida "
    "desde México, devuelve la página de inicio del Congreso y no el PDF; con «https://» el "
    "mismo archivo sí descarga y su extracción queda en cero problemas. Al extractor le falta "
    "una opción para pedirlo con «https://».")

# Las que no quedaron fieles con las opciones de `ley()`: la reparación
# autónoma las retoma y las suma sola cuando quedan limpias.
FUERA = [
    (_ver("Ley Orgánica del Poder Ejecutivo del Estado de Veracruz de Ignacio de la Llave",
         "LOPE Ver", _LEYES, "LEYORGANICADELPODEREJECUTIVO"),
     _HTTP),
    (_ver("Ley Orgánica del Poder Judicial del Estado de Veracruz de Ignacio de la Llave",
         "LOPJ Ver", _LEYES, "LEYORGANICADELPODERJUDICIAL"),
     _HTTP),
    (_ver("Ley Orgánica del Poder Legislativo del Estado de Veracruz de Ignacio de la Llave",
         "LOPL Ver", _LEYES, "LEYORGANICADELPODERLEGISLATIVO"),
     _HTTP),
    (_ver("Ley de Fiscalización Superior y Rendición de Cuentas del Estado de Veracruz de Ignacio de la Llave",
         "LFSRC Ver", _LEYES, "LEYDEFISCALIZACIONSUPERIORYRENDICIONDECUENTAS"),
     _HTTP),
    (_ver("Ley de Educación del Estado de Veracruz de Ignacio de la Llave", "LE Ver",
         _LEYES, "LEYDEEDUCACION"),
     _HTTP),
    (_ver("Código Civil para el Estado de Veracruz de Ignacio de la Llave", "CC Ver",
         _CODIGOS, "CCIVIL"),
     "Un nombre de capítulo largo que termina en punto («De la tutela legítima de las personas con discapacidad intelectual, sordomudos, ebrios consuetudinarios…») no se reconoce como encabezado y queda en el artículo 434: la extracción no queda fiel."),
    (_ver("Código de Procedimientos Civiles para el Estado de Veracruz", "CPC Ver",
         _CODIGOS, "CPROCEDIMIENTOSCIVILES"),
     "Un título adicionado con una nota partida en dos renglones y un artículo rotulado «339-A» sin la palabra «Artículo» dejan texto fuera del artículo 339: la extracción no queda fiel."),
    (_ver("Código Penal para el Estado Libre y Soberano de Veracruz de Ignacio de la Llave",
         "CP Ver", _CODIGOS, "CODIGOPENAL"),
     "Varios capítulos y artículos (267, 282, 299, 309, 336, 345) quedan absorbidos por el artículo anterior o con el encabezado del capítulo pegado: la extracción no queda fiel."),
    (_ver("Código de Derechos para el Estado de Veracruz de Ignacio de la Llave", "CD Ver",
         _CODIGOS, "CDERECHOS"),
     "Una línea de tarifa («Servicios en sala audiovisual por hora: 3.2974 UMA») queda como un encabezado pegado al final del artículo 50: la extracción no queda fiel."),
    (_ver("Ley Orgánica del Municipio Libre", "LOML Ver", _LEYES, "LEYORGANICADELMUNICIPIOLIBRE"),
     "El artículo 73 sedecies, que cierra sin punto antes de la nota y el encabezado de una sección, queda absorbido por el anterior: la extracción no queda fiel."),
    (_ver("Ley Orgánica de la Fiscalía General del Estado de Veracruz de Ignacio de la Llave",
         "LOFG Ver", _LEYES, "LEYORGANICADELAFISCALIAGENERAL"),
     "Los artículos con el título en el mismo renglón del número («Artículo 51. Órganos») pierden ese título del texto: la extracción no queda fiel."),
    (_ver("Ley Orgánica del Tribunal de Justicia Administrativa del Estado de Veracruz",
         "LOTJA Ver", _LEYES, "LOTJUSTICIAADMINISTRATIVAEVERA"),
     "Una nota de reforma de la denominación de un título, antes del nombre del título, deja texto fuera del artículo 47: la extracción no queda fiel."),
]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-04): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "veracruz/codigo-de-derechos",
    "veracruz/codigo-de-procedimientos-civiles",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-04): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "veracruz/codigo-civil",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-04): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "veracruz/codigo-penal",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]
