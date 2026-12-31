"""Oaxaca: el Congreso del Estado (Legislación Estatal, «legislacion_estatal.html»).

Una sola página índice enlaza el texto vigente de cada ley, en
`docs66.congresooaxaca.gob.mx/legislacion_estatal/`. El nombre del PDF lleva,
entre paréntesis, el decreto y la fecha de la última reforma
('Codigo_Civil_del_Estado_de_Oaxaca_(Ref_dto_1667_aprob_…).pdf'), así que cambia
con cada reforma: la ley se encuentra por el principio de su nombre y la página
enlaza solo el vigente. Las notas de reforma, cuando las hay, van en el propio
texto; la definición de cada ley las declara si el PDF las pone en renglón propio.
"""
import re
from collections import Counter

from . import ley
from ..perfil import ESTATAL_BASE, Rasgo

MEDIO = "Periódico Oficial del Gobierno del Estado de Oaxaca"
_INDICE = "https://www.congresooaxaca.gob.mx/legislaciones/legislacion_estatal.html"
_RUTA = r"legislacion_estatal/"
# Las notas de reforma van entre paréntesis y empiezan por lo que anotan ('(Artículo
# reformado mediante decreto número 1619, aprobado por la LXIV Legislatura …)',
# '(Derogado mediante decreto …)', '(Art. 193 Ter adicionado mediante decreto …)'); a
# veces el PDF las parte entre renglones o las deja pegadas a un rótulo.
NOTAS_EN_LINEA = (
    r"\((?i:(?:art[íi]culo|art\.|cap[íi]tulo|t[íi]tulo|secci[óo]n|libro|denominaci[óo]n|"
    r"p[áa]rrafo|fracci[óo]n|inciso|numeral|derogad|reformad|adicionad|se\s+(?:adiciona|reforma|deroga)|"
    r"fe\s+de|primer|segund|tercer|cuart|quint|[úu]ltim)[^()]*?(?:decreto|erratas)[^()]*)\)")
# Muchas notas el PDF las deja sin paréntesis ('Artículo reformado mediante
# Decreto Núm. 715, aprobado por la LXIV Legislatura el 10 de julio del 2019 y
# publicado en el Periódico Oficial 34 Segunda Sección del 24 de agosto del
# 2019.', 'Fracción XI del art. 27 reformada mediante decreto número 1244, …'),
# con uno solo ('(Artículo adicionado mediante decreto número 591, … del 12 de
# mayo del 2017', 'Artículo reformado mediante decreto número 2583, … del 28 de
# agosto del 2021)') y en dos o tres renglones. Empiezan por lo que anotan y
# acaban en la fecha de su publicación.
_SUJETO_NOTA = (
    # (no el rótulo de un artículo: 'ARTÍCULO 37.- Derogado mediante decreto …')
    r"(?!\(?(?i:art[íi]culo|art\.)\s*\d+\S*(?:\s+[A-Za-z]+)?\s*[.\-:])"
    r"\(?(?=[A-ZÁÉÍÓÚ])(?i:(?:(?:primer[ao]?|segund[oa]s?|tercer[ao]?|cuart[oa]|quint[oa]|[úu]ltim[oa])\s+)?"
    r"(?:art[íi]culos?|art\.|fracci[óo]n(?:es)?|p[áa]rrafos?|incisos?(?:\s+[a-z]\))?|numeral(?:es)?|"
    r"apartados?|cap[íi]tulos?|t[íi]tulos?|secci[óo]n(?:es)?|denominaci[óo]n|"
    r"reforma\s+de\s+la\s+numeraci[óo]n|se\s+(?:adiciona|reforma|deroga)|"
    # o solo lo que hizo el decreto, bajo el nombre de un encabezado derogado
    # ('De la sociedad legal. Se deroga.' / 'Derogado mediante decreto número
    # 2831, … de fecha 4 de diciembre del 2021).', Código Civil)
    r"derogad[oa]s?))(?=[\s,])")
_INICIO_NOTA_RE = re.compile(
    _SUJETO_NOTA + r"[^()]{0,160}?\bmediante\s+(?:el\s+)?(?i:decreto)\b")
# La nota acaba en la fecha de su publicación ('… publicado en el Periódico
# Oficial Extra del 11 de mayo del 2018'), a veces con lo que hizo el decreto
# (', recorriéndose las subsecuentes fracciones.').
_FECHA_FINAL = (
    r"\b\d{1,2}\s+de\s+(?i:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|"
    r"setiembre|octubre|noviembre|diciembre)\s+(?:del?\s+)?\d{4}\s*\)?"
    r"(?:,\s+recorri[ée]ndose\s[^()]*)?\.?$")
_FIN_NOTA_RE = re.compile(r"(?i:publicad[oa]|peri[óo]dico|P\.\s?O\.)[^()]*" + _FECHA_FINAL)
_NOTA_SUELTA = _SUJETO_NOTA + r"[^()]*?\bmediante\s+(?:el\s+)?(?i:decreto)\b[^()]*?" + _FECHA_FINAL[:-1]
# Tras el paréntesis que la cierra, algunas llevan un resto que el PDF dejó
# pegado ('…de fecha 4 de diciembre del 2021)r.', '…2021)..', '…2021):',
# Código Civil): sigue siendo la nota (ver `_resto_tras_nota`). No el punto solo
# ni el '.' tras otro paréntesis, que ya se publican así.
_RESTO_DE_NOTA = r"(?:\.\.|[a-z]\.|\)|:)"
NOTAS = r"^(?:" + NOTAS_EN_LINEA + r"|" + _NOTA_SUELTA + r")(?:(?<=\))" + _RESTO_DE_NOTA + r")?$"
# Renglones que puede ocupar una nota.
_MAX_RENGLONES_NOTA = 4


def _nota_en_un_renglon(texto: str) -> str:
    """Cada nota de reforma en un solo renglón, y la que no cierra su paréntesis
    seguida de un renglón vacío: si no, su resto salía como un párrafo del
    artículo, o el renglón siguiente (otra nota, el texto) entraba en ella."""
    lineas = texto.split("\n")
    salida: list[str] = []
    i = 0
    while i < len(lineas):
        s = lineas[i].strip()
        if not _INICIO_NOTA_RE.match(s):
            salida.append(lineas[i])
            i += 1
            continue
        nota, j = s, i + 1
        while (not _FIN_NOTA_RE.search(nota) and j < len(lineas) and j - i < _MAX_RENGLONES_NOTA
               and lineas[j].strip() and not _INICIO_NOTA_RE.match(lineas[j].strip())
               and "(" not in lineas[j] and nota.count("(") >= nota.count(")")):
            nota = nota + " " + lineas[j].strip()
            j += 1
        if not (_FIN_NOTA_RE.search(nota) and re.fullmatch(NOTAS, nota)):
            salida.append(lineas[i])
            i += 1
            continue
        salida.append(nota)
        if nota.count("(") > nota.count(")") and j < len(lineas) and lineas[j].strip():
            salida.append("")
        i = j
    return "\n".join(salida)


# El pie que algunos PDF ponen en cada página con el decreto de expedición de
# la ley y el número de página ('DECRETO 1326 Página 41', Ley Orgánica de la
# Fiscalía General). Sin quitarlo quedaba a media oración del artículo de esa
# página ('…sin perjuicio de que se' / 'DECRETO 1326 Página 41 realice otro
# registro…') o dentro del nombre de un capítulo.
# Otros lo anteponen con el nombre de la ley y una barra ('Ley de Educación
# para el Estado Libre y Soberano de Oaxaca/Decreto 1937 Página 13'): sin
# quitarlo partía a media oración el artículo 21 y quedaba en el nombre de
# varios capítulos.
_NOMBRE_DEL_PIE = r"(?:[^/\n]{10,150}/)?"
_PIE_DE_DECRETO_RE = re.compile(_NOMBRE_DEL_PIE + r"(?:DECRETO|Decreto)\s+\d+\s+P[áa]gina\s+\d+")
_FRACCION_PIE = 0.9


def _sin_pie_de_decreto(paginas: list[str]) -> list[str]:
    """Quita el pie 'DECRETO N Página M' (el último renglón de la página), si
    lo llevan casi todas las páginas. Si una nota que cruza el salto de página
    ya se lo llevó a su renglón ('(Artículo adicionado … el 7 de agosto del 2018
    DECRETO 1326 Página 15 y publicado …)'), se quita de ahí: el de esa página,
    con el número que le toca."""
    def ultimo(t: str) -> int | None:
        lineas = t.split("\n")
        llenas = [k for k, ln in enumerate(lineas) if ln.strip()]
        return llenas[-1] if llenas and _PIE_DE_DECRETO_RE.fullmatch(lineas[llenas[-1]].strip()) else None
    finales = [ultimo(t) for t in paginas]
    if not paginas or sum(k is not None for k in finales) < _FRACCION_PIE * len(paginas):
        return paginas
    desfases = Counter(int(re.search(r"\d+$", t.split("\n")[k].strip()).group()) - n
                       for n, (t, k) in enumerate(zip(paginas, finales)) if k is not None)
    desfase = desfases.most_common(1)[0][0]
    salida = []
    for n, (t, k) in enumerate(zip(paginas, finales)):
        if k is not None:
            salida.append("\n".join(ln for j, ln in enumerate(t.split("\n")) if j != k))
            continue
        pie = re.compile(r"[ \t]+DECRETO\s+\d+\s+P[áa]gina\s+" + str(n + desfase) + r"(?=[ \t]+\S)")
        salida.append(pie.sub("", t, count=1))
    return salida


# El pie con la dirección del Congreso y el número de página
# ('www.congresooaxaca.gob.mx 101', Código de Procedimientos Civiles). Sin
# quitarlo quedaba a media oración del artículo que cruza el salto de página
# ('…ampliará el plazo' / 'www.congresooaxaca.gob.mx 101 del emplazamiento…').
# Otros le suman el correo del Congreso ('www.congresooaxaca.gob.mx 34
# ciilceo@congresooaxaca.gob.mx', Ley de Hacienda Municipal).
_PIE_DE_SITIO_RE = re.compile(r"www\.congresooaxaca\.gob\.mx\s+(\d+)(?:\s+[\w.]+@congresooaxaca\.gob\.mx)?")


def _sin_pie_de_sitio(paginas: list[str]) -> list[str]:
    """Quita el pie 'www.congresooaxaca.gob.mx N' (el último renglón de la
    página), si lo llevan casi todas las páginas y N es el número de esa
    página, con el mismo desfase que en las demás."""
    def ultimo(t: str) -> tuple[int, int] | None:
        lineas = t.split("\n")
        llenas = [k for k, ln in enumerate(lineas) if ln.strip()]
        if not llenas:
            return None
        m = _PIE_DE_SITIO_RE.fullmatch(lineas[llenas[-1]].strip())
        return (llenas[-1], int(m.group(1))) if m else None
    finales = [ultimo(t) for t in paginas]
    if not paginas or sum(f is not None for f in finales) < _FRACCION_PIE * len(paginas):
        return paginas
    desfase = Counter(f[1] - n for n, f in enumerate(finales) if f is not None).most_common(1)[0][0]
    salida = []
    for n, (t, f) in enumerate(zip(paginas, finales)):
        if f is not None and f[1] - n == desfase:
            salida.append("\n".join(ln for j, ln in enumerate(t.split("\n")) if j != f[0]))
        else:
            salida.append(t)
    return salida


# El rótulo del primer artículo escrito con ele en vez de uno ('Artículo l°.- El
# ejercicio de las acciones civiles requiere:', Código de Procedimientos
# Civiles): sin reconocerlo, el artículo 1 no tenía archivo y su texto se
# perdía con el preámbulo. Solo la ele seguida del símbolo de ordinal.
_ROTULO_CON_ELE_RE = re.compile(r"(?m)^([ \t]*(?:ART[ÍI]CULO|Art[íi]culo)[ \t]+)l(?=[ \t]*[°º][ \t]*[.\-])")


def _rotulo_con_ele(texto: str) -> str:
    return _ROTULO_CON_ELE_RE.sub(r"\g<1>1", texto)


# El rótulo abreviado con guion ('Art. 5o.- El Ministerio Público…', 'Art. 17
# Bis.- Cuando…', 'Art. 23 Bis A.- En caso urgente…', Código de Procedimientos
# Penales): sin leerlo como 'Artículo', casi todo el código quedaba dentro de
# los dos artículos que el PDF sí rotula completos. Solo al inicio de renglón,
# con número y el '.-' del rótulo: no una cita ('Art. 284 de este Código').
_ROTULO_ART_ABREVIADO_RE = re.compile(
    r"(?m)^([ \t]*)Art\.-?[ \t]*(?=\d+(?:o|º|°)?"
    r"(?:[ \t]+(?:Bis|BIS|Ter|TER|Qu[aá]ter|QU[AÁ]TER)(?:[ \t]+[A-Z])?)?\.-)")


# La letra tras el ordinal ('Art. 23 Bis A.-') se lee pegada con guion, como
# 'Artículo 23 Bis-A.-': separada por un espacio, el rótulo no se reconocía.
_LETRA_TRAS_ORDINAL_RE = re.compile(
    r"(?m)^([ \t]*(?:Artículo|ARTÍCULO|ARTICULO) \d+[ \t]+(?:Bis|BIS|Ter|TER|Qu[aá]ter|QU[AÁ]TER))[ \t]+([A-Z])(?=\.-)")


# El rótulo con una coma de más antes del guion ('ARTÍCULO 439.,- En caso de
# concurso…', Código Penal) o con un guion tras la abreviatura ('Art.- 390.-
# Cuando la inspección…', Código de Procedimientos Penales): el mismo rótulo.
_COMA_DEL_ROTULO_RE = re.compile(r"(?m)^([ \t]*(?:Artículo|ARTÍCULO|ARTICULO)[ \t]+\d+)\.,-(?=[ \t])")


# El rótulo con una errata en la palabra ('ARTÍCUILO 98 Bis.- La pretensión
# punitiva…', 'ARTÍCIULO 193 TER.- Además de las penas…', Código Penal) o con una raya entre espacios en vez del guion
# ('ARTÍCULO 232 Bis A. – Comete el delito…'): sin leerlo, el artículo quedaba
# dentro del anterior. Solo al inicio de renglón, con número.
_ARTICUILO_RE = re.compile(r"(?m)^([ \t]*)ART[ÍI]C(?:UI|IU)LO(?=[ \t]+\d)")
_RAYA_DEL_ROTULO_RE = re.compile(
    r"(?m)^([ \t]*(?:Artículo|ARTÍCULO|ARTICULO)[ \t]+\d+"
    r"(?:[ \t]+(?:Bis|BIS|Ter|TER|Qu[aá]ter|QU[AÁ]TER))?(?:[ \t]+[A-Z])?)\.[ \t]+[–—][ \t]+(?=\S)")


def _rotulo_con_errata(texto: str) -> str:
    texto = _ARTICUILO_RE.sub(r"\1ARTÍCULO", texto)
    return _RAYA_DEL_ROTULO_RE.sub(r"\1.- ", texto)


# El punto que cierra una nota entre paréntesis ('…de fecha 25 de octubre del
# 2025).', Ley Orgánica Municipal, 43 y 68): al poner la nota en su renglón
# (`notas_en_linea`), el punto quedaba solo en el siguiente y se perdía. Vuelve
# al final de su nota.
_PUNTO_TRAS_NOTA_RE = re.compile(r"(?m)^([ \t]*\([^\n]*\))[ \t]*\n[ \t]*\.[ \t]*$")


def _punto_tras_nota(paginas: list[str]) -> list[str]:
    return [_PUNTO_TRAS_NOTA_RE.sub(r"\1.", t) for t in paginas]


# Los restos que el PDF deja pegados al paréntesis que cierra una nota, entre
# ella y el artículo siguiente ('…de fecha 4 de diciembre del 2021)..',
# '…2021)r.', '…2021):', '…2021))', Código Civil, artículos derogados 241, 512,
# 638): al poner la nota en su renglón (`notas_en_linea`), el resto quedaba
# como un párrafo suelto del artículo. Es parte del renglón de la nota y vuelve
# a él. Solo uno o dos signos, o una minúscula con su punto, solos en su
# renglón y con el rótulo de un artículo o de un encabezado justo debajo.
_RESTO_TRAS_NOTA_RE = re.compile(
    r"(?m)^([ \t]*\([^\n]*\))[ \t]*\n[ \t]*((?:[.:;,)]{1,2}|[a-z]\.))[ \t]*\n"
    r"(?=[ \t]*(?:(?:ARTÍCULO|Artículo|ARTICULO)[ \t]+\d|(?:CAP[ÍI]TULO|T[ÍI]TULO|LIBRO|SECCI[ÓO]N)\b))")


def _resto_tras_nota(texto: str) -> str:
    return _RESTO_TRAS_NOTA_RE.sub(r"\1\2\n", texto)


# La cita de un artículo que el renglón parte entre la palabra y su número
# ('…en los mismos términos del Artículo' / '120. Además podrán excusarse…',
# Código de Procedimientos Penales, artículo 123): con el número y su punto al
# inicio del renglón parecía un numeral, y el párrafo se partía. Solo si el
# renglón de arriba acaba en la palabra, tras otro texto.
_CITA_DE_ARTICULO_PARTIDA_RE = re.compile(
    r"(?m)^(.*\S[ \t]+(?:del|el|al|los|[Ll]os)[ \t]+(?:[Aa]rt[íi]culos?|ART[ÍI]CULOS?))[ \t]*\n[ \t]*(?=\d)")


def _cita_de_articulo_partida(texto: str) -> str:
    return _CITA_DE_ARTICULO_PARTIDA_RE.sub(r"\1 ", texto)


# El rótulo sin la palabra 'Art.' ('61 BIS.- Las instituciones del sistema
# público de salud…', '62 BIS.- El Ministerio Público resolverá…', Código de
# Procedimientos Penales): sin leerlo, los dos artículos quedaban dentro del
# 61. Solo el número con 'BIS'/'TER' y su '.-' al inicio de renglón, tras un
# renglón que cierra con punto.
_ROTULO_SIN_PALABRA_RE = re.compile(
    r"(?m)(?<=\.\n)([ \t]*)(\d+[ \t]+(?:BIS|TER)\.-[ \t])")


def _rotulo_sin_palabra(texto: str) -> str:
    return _ROTULO_SIN_PALABRA_RE.sub(r"\1Artículo \2", texto)


def _rotulo_abreviado(texto: str) -> str:
    texto = _ROTULO_ART_ABREVIADO_RE.sub(r"\g<1>Artículo ", texto)
    texto = _COMA_DEL_ROTULO_RE.sub(r"\1.-", texto)
    return _LETRA_TRAS_ORDINAL_RE.sub(r"\1-\2", texto)


# La cita de un encabezado que el renglón deja caer al siguiente ('…señalados
# en el Título Tercero de este' / 'Libro Primero.', Código Penal, artículo 69):
# con el punto parecía el rótulo de un Libro, y el texto que lo seguía se iba a
# su nombre. Solo si el renglón de arriba acaba abierto, en 'de este' o 'del'.
_CITA_DE_ENCABEZADO_RE = re.compile(
    r"(?m)^(.*\S[ \t]+(?:de[ \t]+est[ea]|del))[ \t]*\n[ \t]*"
    r"((?:Libro|T[íi]tulo|Cap[íi]tulo|Secci[óo]n)[ \t]+[A-ZÁÉÍÓÚ][a-záéíóú]+\.)[ \t]*$")


def _cita_de_encabezado(texto: str) -> str:
    return _CITA_DE_ENCABEZADO_RE.sub(r"\1 \2", texto)


# El nombre de un encabezado derogado que envuelve justo antes de 'deroga.'
# ('De las precauciones que deben adoptarse cuando la viuda quede embarazada. Se'
# / 'deroga.', Código Civil): un solo renglón, como los que no envuelven.
_SE_DEROGA_PARTIDO_RE = re.compile(r"(?m)^(.*\S\.[ \t]+Se)[ \t]*\n[ \t]*(deroga\.)[ \t]*$")


def _se_deroga_partido(texto: str) -> str:
    return _SE_DEROGA_PARTIDO_RE.sub(r"\1 \2", texto)


# El rótulo de un encabezado que cierra con punto ('LIBRO SEGUNDO.' /
# 'DEL TRIBUNAL SUPERIOR DE JUSTICIA DEL ESTADO.' / 'Título Primero.' / …,
# 'Capítulo I.', Ley Orgánica del Poder Judicial): con el punto, 'LIBRO …' no
# se leía como encabezado y el bloque entero quedaba al final del artículo
# anterior, y 'Capítulo I.' bajo el nombre de su Título no contaba como
# estructura. Sin el punto es el mismo rótulo. Solo el rótulo solo en su
# renglón y tras un renglón que cierra (punto, nota, dos puntos): no la cita
# que el renglón de arriba deja caer ('…de este' / 'Libro Primero.').
_ORDINAL_ROTULO = (r"(?i:primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|sext[oa]|"
                   r"s[ée]ptim[oa]|octav[oa]|noven[oa]|d[ée]cim[oa]|und[ée]cim[oa]|"
                   r"duod[ée]cim[oa]|vig[ée]sim[oa]|[úu]nic[oa])")
_ROTULO_CON_PUNTO_RE = re.compile(
    r"([ \t]*(?:LIBRO|Libro|T[ÍI]TULO|T[íi]tulo|CAP[ÍI]TULO|Cap[íi]tulo|SECCI[ÓO]N|Secci[óo]n)[ \t]+"
    rf"(?:[IVXLC]+|{_ORDINAL_ROTULO}(?:[ \t]+{_ORDINAL_ROTULO})?)"
    r"(?:[ \t]+(?:BIS|Bis))?)\.[ \t]*")


# La Parte con el ordinal delante y punto ('TITULO TERCERO.' / 'DE LA
# INSTRUCCION.' / 'PRIMERA PARTE.' / 'CAPITULO I', Código de Procedimientos
# Penales): con el punto no se leía como estructura y quedaba, con el nombre que
# la sigue ('TERCERA PARTE.' / 'LA ACCION CIVIL.'), al final del artículo
# anterior. Solo en mayúsculas.
_PARTE_CON_PUNTO_RE = re.compile(
    r"([ \t]*(?:PRIMERA|SEGUNDA|TERCERA|CUARTA|QUINTA|SEXTA|S[ÉE]PTIMA|OCTAVA|NOVENA|"
    r"D[ÉE]CIMA|[ÚU]NICA)[ \t]+PARTE)\.[ \t]*")


# La Parte en caja normal con punto bajo el nombre de su Libro ('LIBRO CUARTO' /
# 'DE LAS OBLIGACIONES' / 'Parte Primera.' / 'De las obligaciones en general',
# Código Civil): el renglón de arriba no cierra con punto (es el nombre del
# Libro, en mayúsculas), y con el punto la Parte quedaba como último párrafo
# del artículo anterior. Solo tras un renglón todo en mayúsculas.
_PARTE_TC_CON_PUNTO_RE = re.compile(rf"([ \t]*Parte[ \t]+{_ORDINAL_ROTULO})\.[ \t]*")


def _rotulo_sin_punto(texto: str) -> str:
    lineas = texto.split("\n")
    previa = ""
    for k, ln in enumerate(lineas):
        s = ln.strip()
        if not s:
            continue
        m = _ROTULO_CON_PUNTO_RE.fullmatch(ln) or _PARTE_CON_PUNTO_RE.fullmatch(ln)
        if m and (not previa or previa.endswith((".", ")", ":", ";"))):
            lineas[k] = m.group(1)
        elif (m := _PARTE_TC_CON_PUNTO_RE.fullmatch(ln)) and previa.isupper() and previa[-1:].isalpha():
            lineas[k] = m.group(1)
        previa = s
    return "\n".join(lineas)


# La sección con su nombre en el mismo renglón, tras dos puntos ('SECCION
# PRIMERA: OCUPACION DE LA VIA PUBLICA', Ley de Hacienda Municipal): tan largo
# no se leía como rótulo y quedaba al final del artículo anterior. Es el rótulo
# y, en el renglón siguiente, su nombre. Solo en mayúsculas.
_SECCION_CON_NOMBRE_RE = re.compile(
    r"(?m)^([ \t]*SECCI[ÓO]N[ \t]+(?:PRIMER[OA]|SEGUND[OA]|TERCER[OA]|CUART[OA]|QUINT[OA]|SEXT[OA]|"
    r"S[ÉE]PTIM[OA]|OCTAV[OA]|NOVEN[OA]|D[ÉE]CIM[OA]|[IVXLC]+|[ÚU]NICA)):[ \t]+"
    r"(?=[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,.]*$)")


def _seccion_con_nombre(texto: str) -> str:
    return _SECCION_CON_NOMBRE_RE.sub(r"\1\n", texto)


# La sección con su número y su nombre en un renglón ('Sección V. Comisión de
# Admisión de Directores Responsables de Obra en el Estado de Oaxaca', Ley de
# Ordenamiento Territorial): las demás ('Sección IV. Disposiciones generales')
# se leen como el rótulo que antecede al artículo, pero esta pasa del largo de
# un rótulo y quedaba como último párrafo del artículo anterior. Es el rótulo y,
# en el renglón siguiente, su nombre. Solo la que pasa de ese largo, tras un
# renglón que cierra con punto y con el artículo justo debajo.
_SECCION_LARGA_RE = re.compile(
    r"(?m)(?<=\.\n)([ \t]*Secci[óo]n[ \t]+[IVXLC]+)\.[ \t]+"
    r"([A-ZÁÉÍÓÚÑ][^\n.;:]{60,150})[ \t]*\n(?=[ \t]*(?:ARTÍCULO|Artículo)[ \t]+\d)")
_LARGO_ROTULO = 80


def _seccion_larga(texto: str) -> str:
    def partir(m: re.Match) -> str:
        if len(m.group(0).strip()) <= _LARGO_ROTULO:
            return m.group(0)
        return f"{m.group(1)}\n{m.group(2).rstrip()}\n"
    return _SECCION_LARGA_RE.sub(partir, texto)


# El cero del número escrito con la letra O ('ARTÍCULO 8O BIS.- El Centro Público
# de Mecanismos Alternativos…', justo después del 'ARTÍCULO 80.-', Ley Orgánica
# del Tribunal de Justicia Administrativa): sin leerlo como 80 Bis, el artículo y
# el encabezado del capítulo que lo precede quedaban dentro del 80. Solo cuando
# el último artículo rotulado es ese mismo número con su cero: si no, la 'O' puede
# ser el ordinal ('ARTÍCULO 1O BIS').
_ROTULO_DE_ARTICULO_RE = re.compile(
    r"^[ \t]*(?:ART[ÍI]CULO|Art[íi]culo)[ \t]+(\d+)(?:[ \t]*[°ºo])?[ \t]*(?:\.-|[ \t]+(?:BIS|Bis))")
_CERO_COMO_O_RE = re.compile(
    r"^([ \t]*(?:ART[ÍI]CULO|Art[íi]culo)[ \t]+)(\d+)O(?=[ \t]+(?:BIS|Bis|TER|Ter)[ \t]*\.-)")


def _cero_como_o(texto: str) -> str:
    lineas = texto.split("\n")
    ultimo = None
    for k, ln in enumerate(lineas):
        m = _CERO_COMO_O_RE.match(ln)
        if m and ultimo == m.group(2) + "0":
            lineas[k] = m.group(1) + m.group(2) + "0" + ln[m.end():]
            continue
        r = _ROTULO_DE_ARTICULO_RE.match(ln)
        if r:
            ultimo = r.group(1)
    return "\n".join(lineas)


# La nota que cierra una división entera de la ley, sin paréntesis y tras el
# último artículo, justo antes de los transitorios ('DEROGADO' / 'Totalidad del
# Libro Octavo DEL TRIBUNAL ESPECIALIZADO, reformado mediante decreto número
# 1367, aprobado el 3 de diciembre del 2015 y publicado en el Periódico Oficial
# Extra del 31 de diciembre del 2015.', Ley Orgánica del Poder Judicial): anota
# la estructura, como la nota de un encabezado, no al último artículo. Solo al
# final del articulado y con la forma completa de una nota (decreto y fecha).
_NOTA_FINAL_DE_DIVISION_RE = re.compile(
    r"\n[ \t]*(Totalidad[ \t]+del?[ \t]+(?:Libro|T[íi]tulo|Cap[íi]tulo|Secci[óo]n)[ \t]"
    r"[^\n]*(?:\n[^\n]+){0,3})\s*\Z")


def _sin_nota_final_de_division(texto: str) -> str:
    m = _NOTA_FINAL_DE_DIVISION_RE.search(texto)
    if not m:
        return texto
    nota = " ".join(m.group(1).split())
    if not (re.search(r"\bmediante\s+(?:el\s+)?(?i:decreto)\b", nota) and _FIN_NOTA_RE.search(nota)):
        return texto
    return texto[:m.start()] + "\n"


def _oax(nombre: str, sigla: str, prefijo: str, **kw) -> object:
    return ley("oaxaca", nombre, sigla, medio=MEDIO, indice=_INDICE,
               patron=_RUTA + prefijo, orden="unico", notas=NOTAS,
               notas_en_linea=NOTAS_EN_LINEA, **kw)


LEYES = [
    _oax("Código de Procedimientos Civiles para el Estado de Oaxaca", "CPC Oax",
         r"Codigo_de_Procedimientos_Civiles_para_el_Edo_Oax"),
    _oax("Código Fiscal para el Estado de Oaxaca", "CFisc Oax",
         r"Codigo_Fiscal_para_el_Estado_de_Oaxaca"),
    _oax("Ley Orgánica del Poder Ejecutivo del Estado de Oaxaca", "LOPE Oax",
         r"Ley_Organica_del_Poder_Ejecutivo_"),
    _oax("Ley Orgánica del Poder Judicial del Estado de Oaxaca", "LOPJ Oax",
         r"Ley_Organica_del_Poder_Judicial_del_Estado_de_Oaxaca"),
    _oax("Ley Orgánica del Poder Legislativo del Estado de Oaxaca", "LOPL Oax",
         r"Ley_Organica_del_Poder_Legislativo_"),
    _oax("Ley Orgánica Municipal del Estado de Oaxaca", "LOM Oax", r"Ley_Organica_Municipal_"),
    _oax("Ley Orgánica de la Fiscalía General del Estado de Oaxaca", "LOFG Oax",
         r"Ley_Organica_de_la_Fiscalia_General_del_Estado_de_Oaxaca"),
    _oax("Ley Orgánica del Tribunal Estatal Electoral del Estado de Oaxaca", "LOTEE Oax",
         r"Ley_Organica_del_Tribunal_Estatal_Electoral"),
    _oax("Ley de Responsabilidades Administrativas del Estado y Municipios de Oaxaca",
         "LRA Oax", r"Ley_de_Responsabilidades_Administrativas_del_Estado"),
    _oax("Ley de Educación para el Estado Libre y Soberano de Oaxaca", "LE Oax",
         r"Ley_de_Educacion_para_el_Estado_Libre_y_Soberano_de_Oaxaca"),
]

FUERA = [
    (_oax("Código Civil del Estado de Oaxaca", "CC Oax", r"Codigo_Civil_del_Estado_de_Oaxaca"),
     "Notas de reforma y rótulos de libro quedan pegados a artículos derogados en 6 artículos."),
    (_oax("Código Familiar para el Estado de Oaxaca", "CF Oax",
         r"Codigo_Familiar_para_el_Estado_de_Oaxaca"),
     "Un encabezado de página del decreto queda pegado al artículo 118."),
    (_oax("Código Penal para el Estado de Oaxaca", "CP Oax", r"Codigo_Penal_para_el_Edo_de_Oax"),
     "Seis artículos quedan con notas de reforma o encabezados de capítulo fuera de lugar."),
    (_oax("Ley Orgánica del Tribunal de Justicia Administrativa y Combate a la Corrupción del "
         "Estado de Oaxaca", "LOTJA Oax",
         r"Ley_Organica_del_Tribunal_de_Justicia_Administrativa"),
     "Un artículo derogado queda con su nota de reforma pegada."),
    (_oax("Ley de Instituciones y Procedimientos Electorales del Estado de Oaxaca", "LIPE Oax",
         r"Ley_de_Instituciones_y_Procedimientos_Electorales_de_Oaxaca"),
     "Pies de página del decreto y una nota quedan dentro de artículos."),
    (_oax("Ley de Ordenamiento Territorial y Desarrollo Urbano para el Estado de Oaxaca",
         "LOTDU Oax", r"Ley_de_Ordenamiento_Territorial_y_Desarrollo_Urbano"),
     "Rótulos de sección y pies de página del decreto quedan pegados a varios artículos."),
    (_oax("Ley de Hacienda Municipal del Estado de Oaxaca", "LHM Oax",
         r"Ley_de_Hacienda_Municipal_del_Estado_de_Oaxaca"),
     "Un rótulo de capítulo queda pegado al final de un artículo."),
    (_oax("Código de Procedimientos Penales para el Estado de Oaxaca", "CPP Oax",
          r"C(?:%c3%b3|ó)digo_de_Procedimientos_Penales"),
     "Su texto vigente es de 2015 y se aplica a casos anteriores al sistema nacional; "
     "se deja fuera hasta comprobar que su extracción queda fiel."),
]
FUERA_POR_DISENO: set[str] = set()

# El inciso de letra con punto que abre renglón tras uno que cierra con ';'
# justo en el margen ('…la experiencia será cuando menos cuatro años;' / 'm. No
# tener parentesco con el Fiscal General;', Ley Orgánica de la Fiscalía
# General, artículo 44) es otro inciso: la letra 'no cabe' solo en apariencia.
PERFIL = ESTATAL_BASE.con(Rasgo.INCISO_DE_LETRA_TRAS_CIERRE,
                          Rasgo.NOMBRE_CON_PUNTO_ANTES_DE_ARTICULO_O_ENCABEZADO,
                          Rasgo.NOMBRE_CON_PUNTO_BAJO_SU_ROTULO,
                          Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO,
                          Rasgo.NOMBRE_CON_COMAS_BAJO_SU_ROTULO,
                          Rasgo.ORDINAL_UNDECIMO_O_UNICO,
                          Rasgo.FRACCION_TRAS_COMA_Y,
                          Rasgo.FRACCION_DEROGADA_SIN_PUNTO,
                          Rasgo.SANGRIA_COLGANTE_DE_FRACCION,
                          Rasgo.SIGLA_ENTRE_PARENTESIS_SE_UBICA,
                          Rasgo.NOTA_DE_ENCABEZADO_CON_NOMBRE,
                          Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA,
                          Rasgo.FRACCION_GUION_TRAS_CIERRE,
                          Rasgo.GUION_COMO_PUNTO_FINAL,
                          pre_texto=(_nota_en_un_renglon, _resto_tras_nota, _rotulo_con_ele,
                                     _rotulo_con_errata, _rotulo_abreviado, _rotulo_sin_palabra,
                                     _cita_de_articulo_partida,
                                     _cita_de_encabezado, _se_deroga_partido,
                                     _rotulo_sin_punto, _seccion_con_nombre, _seccion_larga,
                                     _cero_como_o, _sin_nota_final_de_division),
                          pre_paginas=(_sin_pie_de_decreto, _sin_pie_de_sitio, _punto_tras_nota))

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-30): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "oaxaca/codigo-familiar",
    "oaxaca/ley-de-hacienda-municipal",
    "oaxaca/ley-de-instituciones-y-procedimientos-electorales",
    "oaxaca/ley-de-ordenamiento-territorial-y-desarrollo-urbano",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-30): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "oaxaca/ley-organica-del-tribunal-de-justicia-administrativa-y-combate-a-la-corrupcion",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-31): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "oaxaca/codigo-civil",
    "oaxaca/codigo-de-procedimientos-penales",
    "oaxaca/codigo-penal",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]
