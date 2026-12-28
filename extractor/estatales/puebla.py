"""Puebla: el Orden Jurídico Poblano (ojp.puebla.gob.mx), de la Consejería
Jurídica del Gobierno del Estado.

Publica el texto vigente de cada ley y código en un PDF cuyo nombre lleva el
número de versión y la fecha (`Ley_del_Notariado_para_el_Estaddo_de_Puebla_T5_05082024.pdf`),
así que la ruta cambia con cada reforma. Su listado por categoría está
paginado y se corre al agregarse leyes; en cambio la búsqueda del portal
(`itemlist/search?searchword=…`) devuelve siempre las fichas de esa ley, y el
patrón elige el PDF por el nombre de la ley en el archivo.
"""
import re
from urllib.parse import quote_plus

from . import ley
from ..perfil import ESTATAL_BASE, Rasgo

MEDIO = "Periódico Oficial del Estado de Puebla"
# El membrete que el portal pone en la cabecera de las páginas impares ('Orden
# Jurídico Poblano'; en las pares va el nombre de la ley).
_MEMBRETE = ("Orden Jurídico Poblano",)
_BUSCAR = "https://ojp.puebla.gob.mx/legislacion-del-estado/itemlist/search?searchword="

# Las notas de reforma son notas al pie numeradas, en un renglón propio al fondo
# de la página: '11 Fracción reformada el 14/oct/2022.', '485 Artículo derogado
# el 28/mar/2016.', '4 Articulo reformado el 27/dic/1994 y derogado el
# 29/dic/2017' (a veces sin acento ni punto final).
# También con la errata 'Articula' ('27 Articula derogado el 29/dic/2017.', Ley
# de Responsabilidades de los Servidores Públicos, art. 55).
_PARTE = (r"(?:Art[íi]cul(?:os?|a)|Fracci[óo]n(?:es)?|P[áa]rrafos?|Incisos?|Apartados?|Denominaci[óo]n|"
          r"Cap[íi]tulos?|T[íi]tulos?|Secci[óo]n(?:es)?|Libros?|Ep[íi]grafe|Letras?|Numeral(?:es)?|"
          r"Rubro|Transitorios?|Disposici[óo]n|Nombre|Base|Texto|Ac[áa]piter?|Punto)")
# El PDF trae también el número pegado ('429Párrafo reformado…'), el ordinal del
# párrafo ('482 Tercer párrafo derogado…') y erratas en el verbo ('reformad0',
# 'reformad1', 'rformado', 'adicionando').
_PARRAFO_ORDINAL = r"(?:Primer|Segundo|Tercer|Cuarto|Quinto|Sexto|[ÚU]ltimo)\s+p[áa]rrafo"
# A veces con un punto pegado tras el número ('37.Párrafo adicionado el 10/sep/2018.').
_NUMERO_DE_NOTA = r"^\d{1,4}(?:\.(?=[A-ZÁÉÍÓÚ]))?\s*"
# La parte puede llevar a qué pertenece ('42 Denominación del Capítulo modificado
# el 1/jul/1994.', '321 Denominación del capítulo reformada el 02/sep/1998.').
_DE_LA_PARTE = r"(?:\s+del?\s+(?:la\s+)?(?i:" + _PARTE + r")(?:\s+[IVXLC]+)?)?,?"
NOTAS = (_NUMERO_DE_NOTA + r"(?:" + _PARRAFO_ORDINAL + "|" + _PARTE + ")" + r"(?:\s+(?:y|e)\s+" + _PARTE + r")*"
         + _DE_LA_PARTE + r"\s+"
         r"(?:(?:re?formad|refomad|adicionad|adiconad|[Dd]erogad|modificad)[oa01]s?|adicionando|fe\s+de\s+erratas[oa]s?)\b[^\n]*$"
         # Y las que no dicen la parte y el verbo así: '51 Nota aclaratoria del
         # 08/feb/2012.', '241 Reforma publicada el 29 de diciembre de 1995.', '112
         # Reforma de la denominación del capitulo II, 15/abril/2013.', '148 Fracción
         # reforma el 15/abril/2013.', '161 Párrafo el 6/dic/2019.', '111 El 31 de
         # diciembre de 2007 fue reformado el acápite de la fracción X.'
         r"|" + _NUMERO_DE_NOTA + r"(?:Nota\s+aclaratoria\s+del?\s+\d|Reforma\s+(?:de\s+la\s+denominaci[óo]n|publicada\s+el)\s|"
         + _PARTE + r"\s+(?:reforma\s+)?el\s+\d{1,2}\s*/\s*[A-Za-z]{3}|"
         r"El\s+\d{1,2}\s+de\s+[a-z]+\s+de\s+\d{4}\s+fue\s+(?:reformad|adicionad|derogad)[oa]\b|"
         # '77 El decreto publicado el 3 de diciembre de 1991 adicionó…', '225 La
         # fracción VIII fue derogada el 3 de diciembre de 1991…'.
         r"El\s+decreto\s+publicado\s+el\s+\d|"
         # '361 Por decreto de 29 de diciembre de 1995 se derogó el texto: “II. …”',
         # '483 Por decreto publicado el 29/dic/1995, así como por decreto de …'.
         r"Por\s+decreto\s+(?:de|publicado\s+el)\s+\d{1,2}\s*(?:/\s*[a-z]{3}\s*/|de\s+[a-z]+\s+de)\s*\d{4}\b|"
         r"La\s+fracci[óo]n\s+[IVXLC]+\s+fue\s+(?:reformad|adicionad|derogad)a\b)[^\n]*$")

_MARCA_FINAL_RE = re.compile(r"[.;:]\s+\d{1,4}$")


def _corte_tras_marca_de_nota(texto: str) -> str:
    """El número de una nota al pie queda al final del renglón que la lleva
    ('XIV. Inmediación. 13'); sin punto tras él, el párrafo siguiente se pegaría
    a ese. Un renglón que cierra con oración y su marca termina el párrafo."""
    lineas = texto.split("\n")
    salida = []
    for k, ln in enumerate(lineas):
        salida.append(ln)
        if (_MARCA_FINAL_RE.search(ln.rstrip()) and k + 1 < len(lineas)
                and lineas[k + 1].strip() and lineas[k + 1].strip()[:1].isupper()):
            salida.append("")
    return "\n".join(salida)


_ORDINAL_DE_ENUMERACION_RE = re.compile(r"^[ \t]*(\d{1,2})º[ \t]+[A-ZÁÉÍÓÚÑ]")
# Hasta cuántos renglones atrás se busca el elemento anterior de la enumeración.
_ALCANCE_DEL_ORDINAL = 12


def _corte_antes_del_ordinal(texto: str) -> str:
    """Enumeraciones con ordinales ('1º Que no sea contraria al orden público;',
    Código Civil, 11): cada elemento es su párrafo. Tras el que cierra con 'y,'
    ('3º Que se haga por escrito en todo caso; y,' / '4º Que si se hace por
    convenio:') el siguiente se pegaba al anterior. Un renglón que abre con el
    ordinal que sigue al de un renglón de poco antes empieza párrafo."""
    lineas = texto.split("\n")
    salida: list[str] = []
    for k, ln in enumerate(lineas):
        m = _ORDINAL_DE_ENUMERACION_RE.match(ln)
        if m and int(m[1]) > 1 and salida and salida[-1].strip() and salida[-1].rstrip().endswith((",", ";")):
            previo = str(int(m[1]) - 1) + "º"
            for atras in salida[-1:-_ALCANCE_DEL_ORDINAL - 1:-1]:
                if not atras.strip():
                    break
                if atras.lstrip().startswith(previo + " "):
                    salida.append("")
                    break
        salida.append(ln)
    return "\n".join(salida)


# El Código Civil numera también con coma o con una 'o' volada ('1, Desde que se
# cumpla la mayor edad:', '2o notificarse al deudor; y,').
_NUMERAL_DE_ENUMERACION_RE = re.compile(r"^[ \t]*(\d{1,2})(,|o)[ \t]+[A-Za-zÁÉÍÓÚáéíóúÑñ]")


def _corte_antes_del_numeral(texto: str) -> str:
    """Como `_corte_antes_del_ordinal`, con los numerales '2,' y '2o': tras el
    elemento que cierra con 'o,' o 'y,' ('2, Desde que se hayan recibido los
    bienes y la cuenta de la tutela; o,' / '3, Desde que cesó la incapacidad…',
    Código Civil, 776) el siguiente se pegaba al anterior. Un renglón que abre
    con el numeral que sigue al de un renglón de poco antes, con la misma marca,
    empieza párrafo."""
    lineas = texto.split("\n")
    salida: list[str] = []
    for ln in lineas:
        m = _NUMERAL_DE_ENUMERACION_RE.match(ln)
        if m and int(m[1]) > 1 and salida and salida[-1].strip() and salida[-1].rstrip().endswith((",", ";")):
            previo = re.compile(r"[ \t]*" + str(int(m[1]) - 1) + re.escape(m[2]) + r"[ \t]+[A-Za-zÁÉÍÓÚáéíóúÑñ]")
            for atras in salida[-1:-_ALCANCE_DEL_ORDINAL - 1:-1]:
                if not atras.strip():
                    break
                if previo.match(atras):
                    salida.append("")
                    break
        salida.append(ln)
    return "\n".join(salida)


_MARCA_PEGADA_RE = re.compile(r"[.;:](\d{1,4})$")
# Hasta dónde se busca la nota de una marca pegada: su página, o el final del
# artículo si `_notas_al_pie_tras_el_parrafo` la llevó ahí.
_ALCANCE_DE_LA_MARCA = 400


def _corte_tras_marca_pegada(texto: str) -> str:
    """Lo mismo que `_corte_tras_marca_de_nota` cuando la marca va pegada al
    signo ('…cargos públicos del mismo tipo.18' / 'Se entenderá que…'): un
    renglón que cierra con oración y la marca de una nota al pie termina el
    párrafo si el siguiente abre con mayúscula. Solo si hay, más adelante, una
    nota con ese número; si no, el número es texto."""
    lineas = texto.split("\n")
    salida = []
    for k, ln in enumerate(lineas):
        salida.append(ln)
        m = _MARCA_PEGADA_RE.search(ln.rstrip())
        if not (m and k + 1 < len(lineas) and lineas[k + 1].strip()[:1].isupper()):
            continue
        for x in lineas[k + 1:k + 1 + _ALCANCE_DE_LA_MARCA]:
            n = _INICIO_NOTA_RE.match(x.strip())
            if n and n[1] == m[1] and _DICE_REFORMA_RE.search(x.strip()[n.end():]):
                salida.append("")
                break
    return "\n".join(salida)


_VERBO_DE_NOTA_RE = re.compile(r"\b(?:reformad|refomad|adicionad|adiconad|derogad|recorrid)[oa]s?\b")
_FECHA_DE_NOTA_RE = re.compile(r"\d{1,2}\s*/\s*[A-Za-z]{3}\s*/\s*\d{4}|\bde\s+(?:1[89]|20)\d\d\b")


def _sigue_la_nota(nota: str, sig: str) -> bool:
    """¿El renglón `sig` es la continuación de la nota `nota`? Lo es, si lleva
    una fecha, cuando la nota no cerró ('… el 22/ago/2015 y el' / '29/jul/2020.')
    o cuando cerró en una fecha y lo que sigue es otra fecha suya en minúscula
    ('… el 31/dic/2014' / 'y el 6/dic/2019.'); sin fecha, solo el remate corto
    que dice la reforma ('fue reformado su primer párrafo.'). Nunca el renglón
    que abre otra nota, un artículo, un encabezado o una fracción."""
    nota, sig = nota.strip(), sig.strip()
    if not sig or len(sig) > 130 or _INICIO_NOTA_RE.match(sig) or _ABRE_ESTRUCTURA_RE.match(sig):
        return False
    # Sin fecha, solo el remate corto de la nota ('fue reformado su primer párrafo.').
    if not _FECHA_DE_NOTA_RE.search(sig):
        return bool(len(sig) <= 60 and re.match(r"[a-záéíóúñ]", sig) and sig.endswith(".")
                    and _VERBO_DE_NOTA_RE.search(sig))
    if not _NOTA_COMPLETA_RE.search(nota):
        return True
    return bool(re.match(r"[a-záéíóúñ]|\d{1,2}\s*/\s*[A-Za-z]{3}", sig))


def _nota_en_un_renglon(texto: str) -> str:
    """La nota al pie que envuelve a otro renglón ('101 Párrafo reformado … el
    31/dic/2014' / 'y el 6/dic/2019.') queda en uno solo: si no, su segunda parte
    salía como un párrafo del artículo, fuera de la nota."""
    notas = re.compile(NOTAS)
    salida: list[str] = []
    fisico = ""  # el último renglón del PDF de la nota que se va armando
    for ln in texto.split("\n"):
        if salida and notas.match(salida[-1].strip()) and (
                _sigue_la_nota(salida[-1], ln) or _nota_ancha_sigue(salida[-1], fisico, ln)):
            salida[-1] = salida[-1].rstrip() + " " + ln.strip()
            fisico = ln
            continue
        salida.append(ln)
        fisico = ln
    return "\n".join(salida)


# Una nota al pie va en letra menor y su renglón es más ancho que los del texto
# de la ley (unos 100 caracteres contra 70).
_RENGLON_DE_NOTA_ANCHO = 85


def _nota_ancha_sigue(nota: str, fisico: str, sig: str) -> bool:
    """La nota que envuelve en varios renglones sin fecha en el que sigue
    ('89 Párrafo reformado … el 11 de abril de 2003. Su' / 'texto mencionaba:
    “Cuando el nuevo domicilio…'; '300 Fracción reformada … y el 6 de diciembre
    de' / '1996.'): sigue si no ha cerrado, su último renglón llega al ancho de
    las notas y el siguiente no abre otra nota ni la estructura."""
    sig = sig.strip()
    return bool(sig and len(fisico.strip()) >= _RENGLON_DE_NOTA_ANCHO
                and not _NOTA_COMPLETA_RE.search(nota.strip())
                and not _INICIO_NOTA_RE.match(sig) and not _ABRE_ESTRUCTURA_RE.match(sig))


_PRIMER_ARTICULO_RE = re.compile(r"(?:ART[ÍI]CULO|Art[íi]culo)\s+(?:1|1o\.?|1º\.?|PRIMERO)\.?\s*$")
_PUNTOS_GUIA_RE = re.compile(r"\.{4,}")


def _desde_el_primer_articulo(texto: str) -> str:
    """El PDF abre con la portada, la tabla de reformas y un índice de toda la ley
    ('Artículo 140 ........ 135', 'SECCIÓN QUINTA ........ 136'): nada de eso es la
    ley. Empieza en el primer rótulo del artículo 1 cuyo siguiente renglón no
    es una entrada del índice (puntos guía), con los encabezados que lo
    preceden (los renglones sin puntos guía tras la última entrada del índice).
    Si no hay tal rótulo, el texto queda igual."""
    lineas = texto.split("\n")
    for i, ln in enumerate(lineas):
        if not _PRIMER_ARTICULO_RE.match(ln.strip()):
            continue
        sig = next((x for x in lineas[i + 1:i + 4] if x.strip()), "")
        if not sig or _PUNTOS_GUIA_RE.search(sig) or _PUNTOS_GUIA_RE.search(ln):
            continue
        inicio = i
        while (inicio > 0 and i - inicio < 12 and lineas[inicio - 1].strip()
               and not _PUNTOS_GUIA_RE.search(lineas[inicio - 1])):
            inicio -= 1
        return "\n".join(lineas[inicio:])
    return texto


_ROTULO_NUMERO_RE = re.compile(
    r"^(?P<rot>(?:ART[ÍI]CULO|Art[íi]culo)\s+)(?P<n>\d+)"
    r"(?:\.(?P<mp>\d{1,4})(?=\s|$)|(?P<suf>\s+(?:Bis|Ter|Qu[aá]ter|Quinquies|Sexies|Septies|Octies|Nonies|Decies|"
    r"Undecies|Duodecies|Terdecies|Quaterdecies|Quindecies|BIS|TER|QU[AÁ]TER|QUINQUIES|"
    r"SEXIES|SEPTIES|OCTIES|NONIES|DECIES|UNDECIES|DUODECIES|TERDECIES|QUATERDECIES|"
    r"QUINDECIES)(?![A-Za-záéíóú]))(?P<m>\d{1,4})?)?(?P<resto>(?:\s.*)?)$")


def _marca_de_nota_en_el_rotulo(texto: str) -> str:
    """El número de la nota al pie que anota el artículo sale pegado al de su
    rótulo ('Artículo 114' por 'Artículo 11' y la nota 4; 'Artículo 312 Bis566'),
    y el parser leería otro artículo. Se separa por la numeración: un rótulo
    cuyo número no es el del artículo anterior ni el siguiente, pero que
    empieza con uno de los dos, trae la nota en lo que le sobra. La marca pasa
    a un renglón propio, justo tras el rótulo y antes del texto, como en el PDF."""
    salida = []
    ultimo = 0
    for ln in texto.split("\n"):
        m = _ROTULO_NUMERO_RE.match(ln.strip())
        if not m:
            salida.append(ln)
            continue
        n, resto = m["n"], m["resto"].strip()
        marca = None
        if m["mp"]:
            marca = m["mp"] if not ultimo or int(n) in (ultimo, ultimo + 1) else None
        elif m["suf"]:
            marca = m["m"]
        elif ultimo and int(n) not in (ultimo, ultimo + 1):
            for base in (ultimo + 1, ultimo):
                b = str(base)
                if len(n) > len(b) and n.startswith(b) and base > 0:
                    n, marca = b, m["n"][len(b):]
                    break
        if int(n) >= ultimo:
            ultimo = int(n)
        if marca is None:
            salida.append(ln)
            continue
        salida.append(m["rot"] + n + (m["suf"] or "") + ("." if m["mp"] else ""))
        salida.append(marca + (" " + resto if resto else ""))
    return "\n".join(salida)


_MEMBRETE_ANTES_DE_TRANSITORIOS_RE = re.compile(
    r"(?m)^[ \t]*Orden Jur[íi]dico Poblano[ \t]*\n(?=[ \t]*(?:(?:ART[ÍI]CULOS?\s+)?TRANSITORIOS?\b|\Z)|\s*\Z)")


def _membrete_antes_de_transitorios(texto: str) -> str:
    """'Orden Jurídico Poblano', el membrete de la página, queda al final del
    último artículo cuando la página siguiente abre con los transitorios (o es
    la última del texto)."""
    return _MEMBRETE_ANTES_DE_TRANSITORIOS_RE.sub("", texto)


_ORDINAL = (r"(?:[IVXLCDM]+|[ÚU]NIC[OA]|PRIMER[OA]|SEGUND[OA]|TERCER[OA]|CUART[OA]|QUINT[OA]|SEXT[OA]|"
            r"S[ÉE]PTIM[OA]|OCTAV[OA]|NOVEN[OA]|D[ÉE]CIM[OA](?:\s+[A-ZÁÉÍÓÚ]+)?|"
            r"VIG[ÉE]SIM[OA](?:\s+[A-ZÁÉÍÓÚ]+)?)")
_ENCABEZADO_EN_UN_RENGLON_RE = re.compile(
    r"^(?P<rot>(?:LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|CAPITULO|SECCI[ÓO]N|SECCION)\s+" + _ORDINAL + r")"
    r"(?P<guion>_)?(?P<marca>\d{1,4})?(?:\s+(?P<nombre>[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,.\-]+?)(?P<marca_final>(?<=[A-ZÁÉÍÓÚÑ])\d{1,4})?)?\s*$")
_NOMBRE_CON_MARCA_RE = re.compile(r"^(?P<nombre>[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,.\-]*[A-ZÁÉÍÓÚÑ])(?P<marca>\d{1,4})$")


def _encabezados_con_marca(texto: str) -> str:
    """Encabezados que el PDF imprime en un renglón ('CAPÍTULO II DE LA DIVISIÓN
    TERRITORIAL') o con la marca de su nota pegada ('TÍTULO DÉCIMO116',
    'EXTORSIÓN778'): rótulo, nombre y marca van cada uno en su renglón, en el
    orden del PDF. Sin esto el parser los toma por texto del artículo anterior."""
    salida = []
    for ln in texto.split("\n"):
        s = ln.strip()
        m = _ENCABEZADO_EN_UN_RENGLON_RE.match(s)
        if m and (m["marca"] or m["nombre"] or m["guion"]):
            salida.append(m["rot"] + (m["guion"] or "") + (" " + m["marca"] if m["marca"] else ""))
            if m["nombre"]:
                salida.append(m["nombre"] + (" " + m["marca_final"] if m["marca_final"] else ""))
            continue
        m = _NOMBRE_CON_MARCA_RE.match(s)
        if m and len(m["nombre"]) >= 8:
            salida.append(m["nombre"] + " " + m["marca"])
            continue
        salida.append(ln)
    return "\n".join(salida)


class _Renglon(str):
    """Un renglón con la página de la que sale (`pagina`) y si un paso de
    página lo movió de su lugar (`movido`)."""
    pagina = 0
    movido = False


def _movido(renglon: str) -> "_Renglon":
    r = _Renglon(renglon)
    r.pagina = getattr(renglon, "pagina", 0)
    r.movido = True
    return r


def _por_renglones(paso):
    """Un paso de `pre_paginas` a partir de uno sobre la lista de renglones de
    toda la ley (una nota al pie se mueve a otra página). Un renglón movido
    queda en la página del renglón que le precede."""
    def sobre_paginas(paginas: list[str]) -> list[str]:
        renglones = []
        for n, t in enumerate(paginas):
            for ln in t.split("\n"):
                r = _Renglon(ln)
                r.pagina = n
                renglones.append(r)
        salida: list[list[str]] = [[] for _ in paginas]
        pagina = 0
        for r in paso(renglones):
            if not getattr(r, "movido", False):
                pagina = r.pagina
            salida[pagina].append(str(r))
        return ["\n".join(x) for x in salida]
    sobre_paginas.__name__ = paso.__name__
    return sobre_paginas


_ROTULO_GUION_SUFIJO_LLAMADA_RE = re.compile(
    r"(?m)^([ \t]*(?:ART[ÍI]CULO|Art[íi]culo)[ \t]+\d+)-(bis|Bis|BIS|ter|Ter|TER)(?=\d{1,4}[ \t]*$)")


def _rotulo_con_guion_y_llamada(paginas: list[str]) -> list[str]:
    """'Artículo 477-Bis151', 'Artículo 610-bis207' (Código Civil): el sufijo
    va unido al número con un guion y la llamada de la nota pegada a él. Es el
    rótulo 'Artículo 477 Bis' con la llamada 151, como 'Artículo 312 Bis566': se
    escribe así para que los pasos de la llamada lo reconozcan (sin esto la
    marca quedaba en la clave del artículo, 477-bis-151, y su nota en otro)."""
    return [_ROTULO_GUION_SUFIJO_LLAMADA_RE.sub(lambda m: m[1] + " " + m[2].capitalize(), t)
            for t in paginas]


_FRACCION_CON_LLAMADA_SOLA_RE = re.compile(
    r"(?m)^([ \t]*[IVXLC]+\.)[ \t]+(\d{1,4})[ \t]*\n([ \t]*Se deroga[.;])[ \t]*$")


def _fraccion_derogada_con_llamada(paginas: list[str]) -> list[str]:
    """'IV. 292' / 'Se deroga.' (Código Civil, 888): la llamada de la nota va
    tras el numeral y el texto de la fracción en el renglón siguiente. Es la
    fracción 'IV. Se deroga.' con su llamada, como la escribe la ley en las
    demás ('III. Se deroga.93'); sin esto el numeral quedaba en un párrafo
    suelto, con la nota entre él y su texto."""
    return [_FRACCION_CON_LLAMADA_SOLA_RE.sub(r"\1 \3\2", t) for t in paginas]


# Una nota al pie: su número (el que sigue al de la nota anterior, a veces sin
# espacio: '346Párrafo adicionado…') y un texto con fecha o con la reforma.
# O con un punto pegado entre el número y el texto ('37.Párrafo adicionado…').
_INICIO_NOTA_RE = re.compile(r"(\d{1,4})(?:\.(?=[A-ZÁÉÍÓÚ]))?\s*(?=[A-ZÁÉÍÓÚ“\"])")
_DICE_REFORMA_RE = re.compile(
    r"(?i)\b(?:1[89]\d\d|20\d\d)\b|/[a-z]{3}/|reformad|refomad|adicionad|adiconad|derogad|modificad|decreto|reforma")
# Una nota completa termina en punto, comilla o paréntesis, o en la fecha
# ('… el 17/jun/2011'); si no ('… el 22/ago/2015 y el'), sigue en el renglón
# siguiente ('29/jul/2020.').
_NOTA_COMPLETA_RE = re.compile(r"(?:[.”\")]|\b(?:1[89]\d\d|20\d\d))\s*$")
_CIERRA_RENGLON_RE = re.compile(r"[.;:)”\"]\s*\d{0,4}$")
_ABRE_ESTRUCTURA_RE = re.compile(
    r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d|(?:LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|CAPITULO|SECCI[ÓO]N|SECCION|"
    r"Libro|T[íi]tulo|Cap[íi]tulo|Secci[óo]n|TRANSITORIOS?|Transitorios?)\b|"
    r"[IVXLCDM]+\s*[.)\-]|[a-zñ]\)|\d{1,3}\s*[.)]\s")


def _notas_al_pie_tras_el_parrafo(lineas: list) -> list:
    """Las notas de reforma son notas al pie, al fondo de la página. Cuando un
    párrafo sigue en la página siguiente ('…a quienes sean acusados' / notas 7,
    8 y 9 / 'después de haber cumplido la edad penal…'), el texto las deja entre
    las dos partes y el párrafo quedaba partido. Ahí las notas pasan a donde
    termina con certeza ese párrafo: antes del siguiente rótulo, encabezado,
    fracción o bloque de notas, si el renglón anterior cierra oración; si no, al
    final del artículo. Una nota que envuelve ('… el 22/ago/2015 y el' /
    '29/jul/2020.') se mueve entera. Las notas se reconocen por su número, que
    sigue al de la anterior en toda la ley."""
    notas = re.compile(NOTAS)
    salida: list[str] = []
    pendientes: list[str] = []
    siguiente = None  # número de la próxima nota

    def inicio_de_nota(s: str) -> bool:
        m = _INICIO_NOTA_RE.match(s)
        if not m:
            return False
        n = int(m[1])
        if siguiente is not None and n == siguiente and _DICE_REFORMA_RE.search(s[m.end():]):
            return True
        # La primera nota, o una tras un número que no se reconoció: la forma estricta.
        return bool(notas.match(s)) and (siguiente is None or siguiente < n <= siguiente + 3)

    def ultimo_texto() -> str:
        return next((x.strip() for x in reversed(salida) if x.strip()), "")

    i = 0
    while i < len(lineas):
        s = lineas[i].strip()
        if not inicio_de_nota(s):
            if pendientes and _ABRE_ESTRUCTURA_RE.match(s) and _CIERRA_RENGLON_RE.search(ultimo_texto()):
                salida += pendientes
                pendientes = []
            elif pendientes and re.match(r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d", s):
                salida += pendientes
                pendientes = []
            salida.append(lineas[i])
            i += 1
            continue
        # El bloque de notas: cada nota con los renglones en que envuelve.
        bloque: list[str] = []
        while i < len(lineas) and inicio_de_nota(lineas[i].strip()):
            siguiente = int(_INICIO_NOTA_RE.match(lineas[i].strip())[1]) + 1
            bloque.append(lineas[i])
            i += 1
            while (i < len(lineas) and lineas[i].strip()
                   and not inicio_de_nota(lineas[i].strip())
                   and (_sigue_la_nota(bloque[-1], lineas[i])
                        or (not _NOTA_COMPLETA_RE.search(bloque[-1])
                            and not _ABRE_ESTRUCTURA_RE.match(lineas[i].strip())))):
                bloque.append(lineas[i])
                i += 1
        antes = ultimo_texto()
        despues = lineas[i].strip() if i < len(lineas) else ""
        parte = (antes and despues and not _CIERRA_RENGLON_RE.search(antes)
                 and not _ABRE_ESTRUCTURA_RE.match(despues) and not inicio_de_nota(despues))
        if parte:
            pendientes += [_movido(x) for x in bloque]
        else:
            salida += pendientes + bloque
            pendientes = []
    return salida + pendientes


_NOTA_DE_ENCABEZADO_RE = re.compile(
    r"(?P<n>\d{1,4})\s*(?:Denominaci[óo]n|Cap[íi]tulo|T[íi]tulo|Secci[óo]n|Libro)\b.*?"
    r"\b(?:reformad|adicionad|derogad|modificad)")
_ENCABEZADO_O_ROTULO_RE = re.compile(
    r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d|(?:LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|CAPITULO|SECCI[ÓO]N|SECCION|"
    r"Libro|T[íi]tulo|Cap[íi]tulo|Secci[óo]n)\b")
_ENCABEZADO_RE = re.compile(r"(?:LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|CAPITULO|SECCI[ÓO]N|SECCION|"
                            r"Libro|T[íi]tulo|Cap[íi]tulo|Secci[óo]n)\s+\S")
# Hasta dónde se busca hacia atrás el encabezado de una nota: su misma página.
_ALCANCE_DEL_ENCABEZADO = 80


# El nombre de un encabezado derogado ('SECCIÓN QUINTA473' / 'Sección derogada',
# Código Civil, antes del 3318) empieza como un encabezado, pero es su nombre.
_NOMBRE_DEROGADO_RE = re.compile(r"(?:Secci[óo]n|Cap[íi]tulo|T[íi]tulo|Libro)\s+derogad[oa]\.?")


def _abre_encabezado_o_rotulo(s: str) -> bool:
    return bool(_ENCABEZADO_O_ROTULO_RE.match(s)) and not _NOMBRE_DEROGADO_RE.fullmatch(s)


def _nota_de_rotulo_con_marca(s: str, salida: list) -> dict | None:
    """La nota cuya marca va pegada al rótulo de un encabezado en su página
    ('TÍTULO CUARTO53' / 'Se deroga.' / 'Artículo 8154', con la nota '53
    Articulo derogado el 29/dic/2017.' al fondo) es de ese encabezado aunque su
    texto diga 'Articulo' (Ley de Responsabilidades de los Servidores Públicos,
    antes del 81). Solo con el rótulo completo y la marca pegada a él."""
    n = _INICIO_NOTA_RE.match(s)
    if not (n and re.match(NOTAS, s) and _DICE_REFORMA_RE.search(s[n.end():])):
        return None
    for k in range(len(salida) - 1, max(-1, len(salida) - 1 - _ALCANCE_DEL_ENCABEZADO), -1):
        e = _ENCABEZADO_EN_UN_RENGLON_RE.match(salida[k].strip())
        if e and e["marca"] == n[1] and not e["nombre"] and not e["guion"]:
            return {"n": n[1]}
        # O al final del nombre, en el mismo renglón que el rótulo ('SECCIÓN
        # TERCERA EXTINCIÓN DE LAS INSCRIPCIONES444' / 'Se deroga.', Código Civil,
        # antes del 3008).
        if e and e["marca_final"] == n[1] and not e["marca"] and not e["guion"]:
            return {"n": n[1]}
    return None


def _nota_de_encabezado_con_su_encabezado(lineas: list) -> list:
    """La nota al pie de un encabezado ('133 Denominación reformada el
    04/feb/2011') va al fondo de la página, dentro del texto del artículo que
    sigue al encabezado, y quedaba entre sus párrafos. Su marca está al final
    del nombre del encabezado ('Sección Segunda' / 'Organización 133' /
    'ARTÍCULO 224'): la nota pasa justo tras ese renglón, con la estructura,
    si en lo que va de su página hay un renglón así (que termina en letra y la
    marca, y tras el cual sigue otro encabezado o el rótulo de un artículo)."""
    salida: list[str] = []
    i = 0
    while i < len(lineas):
        s = lineas[i].strip()
        m = _NOTA_DE_ENCABEZADO_RE.match(s) or _nota_de_rotulo_con_marca(s, salida)
        if not m:
            salida.append(lineas[i])
            i += 1
            continue
        nota = [lineas[i]]
        i += 1
        while (i < len(lineas) and lineas[i].strip() and not _NOTA_COMPLETA_RE.search(nota[-1])
               and not _INICIO_NOTA_RE.match(lineas[i].strip())
               and not _ABRE_ESTRUCTURA_RE.match(lineas[i].strip())):
            nota.append(lineas[i])
            i += 1
        marca = re.compile(rf"\D*[^\W\d_][.”\"]?\s*{m['n']}")
        destino = None
        for k in range(len(salida) - 1, max(-1, len(salida) - 1 - _ALCANCE_DEL_ENCABEZADO), -1):
            if not marca.fullmatch(salida[k].strip()) or _ROTULO_SOLO_RE.match(salida[k].strip()):
                continue
            sig = next((x.strip() for x in salida[k + 1:] if x.strip()), "")
            if _abre_encabezado_o_rotulo(sig) or _NOTA_DE_ENCABEZADO_RE.match(sig):
                destino = k + 1
            elif _ENCABEZADO_RE.match(salida[k].strip()):
                # La marca va en el rótulo ('CAPÍTULO IV 212' / 'DE LOS FRENTES'):
                # la nota, tras el nombre (hasta 3 renglones) que desemboca en otro
                # encabezado o en el artículo.
                fin = k + 1
                while (fin < len(salida) and fin - k <= 3 and salida[fin].strip()
                       and not _abre_encabezado_o_rotulo(salida[fin].strip())
                       and not _INICIO_NOTA_RE.match(salida[fin].strip())):
                    fin += 1
                if fin < len(salida) and (_abre_encabezado_o_rotulo(salida[fin].strip())
                                          or _NOTA_DE_ENCABEZADO_RE.match(salida[fin].strip())):
                    destino = fin
            break
        if destino is None:
            salida += nota
        else:
            # Tras las notas de encabezado que ya tenga ese renglón.
            while destino < len(salida) and _NOTA_DE_ENCABEZADO_RE.match(salida[destino].strip()):
                destino += 1
                while (destino < len(salida) and salida[destino].strip()
                       and not _ENCABEZADO_O_ROTULO_RE.match(salida[destino].strip())
                       and not _NOTA_DE_ENCABEZADO_RE.match(salida[destino].strip())
                       and not _NOTA_COMPLETA_RE.search(salida[destino - 1])):
                    destino += 1
            salida[destino:destino] = [_movido(x) for x in nota]
    return salida


_SUFIJO = (r"(?:Bis|Ter|Qu[aá]ter|Quinquies|Sexies|Septies|Octies|Nonies|Decies|"
           r"BIS|TER|QU[AÁ]TER|QUINQUIES|SEXIES|SEPTIES|OCTIES|NONIES|DECIES)")
_ROTULO_SOLO_RE = re.compile(
    r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d+(?:-[A-Z])?(?:\s+" + _SUFIJO + r")?\.?")
# La marca pegada al rótulo que `_marca_de_nota_en_el_rotulo` no separa: tras
# un espacio ('Artículo 31 15') o tras la letra del artículo ('Artículo 8-A22',
# 'ARTICULO 38-E197', 'Artículo 24 A122 En el caso…').
_ROTULO_CON_MARCA_RE = re.compile(
    r"(?P<rot>(?:ART[ÍI]CULO|Art[íi]culo)\s+\d+(?:[-\s][A-Z](?=\d)|(?:-[A-Z])?(?:\s+" + _SUFIJO + r")?\.?\s+))"
    r"(?P<marca>\d{1,4})(?P<resto>\s+[A-ZÁÉÍÓÚ].*)?")
_MARCA_SOLA_RE = re.compile(r"(?P<marca>\d{1,4})(?P<resto>\s+[A-ZÁÉÍÓÚ].*)?")
# Hasta dónde se busca la nota de la marca: su misma página o la siguiente.
_ALCANCE_DE_LA_NOTA = 120


def _sin_marca_tras_el_rotulo(texto: str) -> str:
    """La marca de la nota al pie que anota el artículo va pegada a su rótulo
    ('Artículo 34.16', 'Artículo 31 15', 'Artículo 8-A22'). No es texto del
    artículo: quedaba como un párrafo suelto ('16'), al frente de su primer
    párrafo ('10 Las partes en el primer escrito…') o, tras la letra, el rótulo
    no se reconocía y el artículo quedaba dentro del anterior. La marca se
    quita del rótulo y del renglón que le sigue si su nota (un renglón que
    abre con ese número y dice la reforma) está en las páginas que siguen; la
    nota se conserva."""
    lineas = texto.split("\n")

    def es_su_nota(marca: str, desde: int) -> bool:
        for ln in lineas[desde:desde + _ALCANCE_DE_LA_NOTA]:
            s = ln.strip()
            if s.startswith(marca):
                m = _INICIO_NOTA_RE.match(s)
                if m and m[1] == marca and _DICE_REFORMA_RE.search(s[m.end():]):
                    return True
        return False

    salida: list[str] = []
    rotulo_previo = False
    for k, ln in enumerate(lineas):
        s = ln.strip()
        m = _ROTULO_CON_MARCA_RE.fullmatch(s)
        if m and es_su_nota(m["marca"], k + 1):
            # 'Artículo 24 A122': el rótulo con la letra tras un espacio es el del
            # artículo 24-A, como lo escribe la ley en los demás ('Artículo 8-A22').
            salida.append(re.sub(r"(\d)\s+([A-Z])$", r"\1-\2", m["rot"].rstrip()))
            if m["resto"]:
                salida.append(m["resto"].strip())
            rotulo_previo = not m["resto"]
            continue
        if rotulo_previo:
            m = _MARCA_SOLA_RE.fullmatch(s)
            if m and es_su_nota(m["marca"], k + 1):
                if m["resto"]:
                    salida.append(m["resto"].strip())
                rotulo_previo = False
                continue
        rotulo_previo = bool(_ROTULO_SOLO_RE.fullmatch(s))
        salida.append(ln)
    return "\n".join(salida)


# La llamada de una nota al pie: el número al final del renglón que anota
# ('…EDUCACIÓN PÚBLICA; 1', '…documentos:2', '…sindicatura.8', '…hombres;35'),
# pegado al rótulo ('ARTÍCULO 40 TER3', 'ARTÍCULO 223 Undecies202', 'ARTÍCULO 5010')
# o en un renglón propio tras el texto ('…el Presidente Municipal' / '1').
# El sufijo puede llevar acento ('ARTÍCULO 33 Quáter70').
_ROTULO_LLAMADA_RE = re.compile(r"^(?P<rot>(?:ART[ÍI]CULO|Art[íi]culo)\s+(?P<num>\d+)(?:\s*(?P<suf>[A-Za-záéíóúÁÉÍÓÚ]{3,}))?)\s*$")
# El rótulo de un artículo con letra o con punto, y la llamada pegada ('Artículo
# 8-A22', 'ARTICULO 38-E197', 'Artículo 24 B123', 'Artículo 41-I 268',
# 'Artículo 34.16').
_ROTULO_LETRA_LLAMADA_RE = re.compile(
    r"^(?P<rot>(?:ART[ÍI]CULO|Art[íi]culo)\s+(?P<num>\d+)(?:(?P<guion>-)|(?P<esp> ))(?P<letra>[A-Z]))"
    # O con su punto, y la llamada tras un espacio ('Artículo 81-C.- 471', 'Artículo 114-A. 558').
    r"(?P<punto>(?<=-[A-Z])\.-?)?\s*$")
_ROTULO_PUNTO_LLAMADA_RE = re.compile(r"^(?P<rot>(?:ART[ÍI]CULO|Art[íi]culo)\s+(?P<num>\d+))\.$")
# Un encabezado en minúsculas en su renglón ('Sección Tercera', 'Capítulo IV'):
# ahí termina el artículo anterior.
_ENCABEZADO_MIXTO_RE = re.compile(
    r"(?:Libro|T[íi]tulo|Cap[íi]tulo|Secci[óo]n)\s+(?:[IVXLC]+|[ÚU]nic[oa]|Primer[oa]?|Segund[oa]|Tercer[oa]?|"
    r"Cuart[oa]|Quint[oa]|Sext[oa]|S[ée]ptim[oa]|Octav[oa]|Noven[oa]|D[ée]cim[oa](?:\s+\w+)?)\s*$")
_CITA_ANTES_RE = re.compile(r"(?i)\b(?:art[íi]culos?|fracci[óo]n(?:es)?|p[áa]rrafos?|incisos?|numerales?|"
                            r"n[úu]meros?|no\.|de|del|el|la|los|las|al|en|a|por|cap[íi]tulo|t[íi]tulo|"
                            r"secci[óo]n|libro|ley|decreto|anexo|punto|base|regla|apartado)$")
# Un renglón que sigue a otro y abre con la cita de un encabezado ('…las
# disposiciones contenidas en el' / 'Capítulo II del Título Séptimo de este
# Código.214'): no es un encabezado, y su llamada es de texto.
_CITA_DE_ENCABEZADO_RE = re.compile(r"(?:Cap[íi]tulo|T[íi]tulo|Secci[óo]n|Libro)\s+\S+\s+de(?:l|\s+la|\s+los|\s+las)?\s+\S")
# La ley misma, que no lleva número ('…de esta Ley 187': el número es la llamada).
_ESTA_LEY_RE = re.compile(r"\b(?:[Ee]sta|[Ll]a\s+presente)\s+Ley$")
# Hasta dónde se busca hacia atrás la llamada de una nota: su página y la anterior.
_ALCANCE_DE_LA_LLAMADA = 160


def _llamada(ln: str, n: int, previo: int | None) -> tuple[str, str] | None:
    """Si el renglón `ln` lleva al final la llamada de la nota `n`: su tipo
    ('rotulo', 'texto' o 'sola') y el renglón sin ella."""
    s = ln.rstrip()
    marca = str(n)
    if s.strip() == marca:
        return "sola", ""
    if s.endswith("." + marca + ".") and not _PUNTOS_GUIA_RE.search(s):
        # Entre el punto y otro punto ('…otorgada por el contribuyente.513.').
        return "texto", s[:-len(marca) - 1]
    if not s.endswith(marca) or _PUNTOS_GUIA_RE.search(s):
        return None
    sin = s[:len(s) - len(marca)]
    m = _ROTULO_LLAMADA_RE.match(sin.strip())
    if m and (m["suf"] and not sin.endswith(" ") or sin.endswith(" ")):
        # 'ARTÍCULO 40 TER3', 'ARTÍCULO 223 Undecies202', 'ARTÍCULO 66 26'.
        return "rotulo", sin.rstrip()
    m = _ROTULO_LETRA_LLAMADA_RE.match(sin.strip()) or _ROTULO_PUNTO_LLAMADA_RE.match(sin.strip())
    if m and (previo is None or int(m["num"]) in (previo, previo + 1)):
        # 'Artículo 8-A22', 'Artículo 24 B123', 'Artículo 34.16'. El rótulo con la
        # letra tras un espacio es el del artículo 24-B, como lo escribe la ley en
        # los demás ('Artículo 8-A').
        if m.groupdict().get("punto") and not sin.endswith(" "):
            return None
        if m.groupdict().get("esp"):
            return "rotulo", sin.rstrip()[:-2] + "-" + m["letra"]
        return "rotulo", sin.rstrip()
    m = _ROTULO_LLAMADA_RE.match(s.strip())
    if m and not m["suf"]:
        # 'ARTÍCULO 5010': el rótulo del artículo 50 (el anterior era el 49 o el 50).
        base = m["num"][:-len(marca)]
        if base and previo is not None and int(base) in (previo, previo + 1):
            return "rotulo", sin.rstrip()
        return None
    if m or _ROTULO_BASE_RE.match(s.strip()):
        return None
    if (_ABRE_ESTRUCTURA_RE.match(s.strip()) and not re.match(r"[IVXLCDM]+\s*[.)\-]|[a-zñ]\)", s.strip())
            and not (_CITA_DE_ENCABEZADO_RE.match(s.strip()) and s[:len(s) - len(marca)].endswith("."))):
        return None
    antes = s[:len(s) - len(marca)]
    if not antes or antes[-1].isdigit() or antes[-1] in "/-$%":
        return None
    if antes[-1] in ".;:,)”\"":
        return "texto", antes.rstrip()
    if antes[-1].isalpha():
        # Pegada a la palabra ('…violento; y66'): ninguna cita se escribe así.
        return "texto", antes
    if antes[-1] == " " and antes.rstrip()[-1:].isalpha():
        # '…del artículo 112 de esta Ley 187': ninguna ley se cita como 'esta
        # Ley N'; el número es la llamada.
        if _CITA_ANTES_RE.search(antes.rstrip()) and not _ESTA_LEY_RE.search(antes.rstrip()):
            return None
        # '…de la materia, y 9' sí; '…los artículos 8 y 9', '…fracciones IV y 9' no.
        palabras = antes.split()
        if (palabras[-1].lower() in ("y", "o", "e", "u") and len(palabras) > 1
                and re.search(r"\d|^[IVXLCDM]+[,.]?$", palabras[-2])):
            return None
        return "texto", antes.rstrip()
    if antes[-1] == " " and antes.rstrip()[-1:] in tuple(".;:,)”\""):
        return "texto", antes.rstrip()
    return None


def _sigue_el_parrafo(sig: str) -> bool:
    """¿El renglón que sigue a la llamada continúa su párrafo? Sí, si abre en
    minúscula y no es un inciso ('h) La reglamentación…')."""
    return bool(sig[:1].islower() and not _ABRE_ESTRUCTURA_RE.match(sig)
                and not _FRACCION_I_CON_ELE_RE.match(sig))


# La fracción I que el PDF escribe con una ele ('…las obligaciones siguientes:97' /
# 'l. Registrar los datos…'): abre la fracción, no sigue el párrafo.
_FRACCION_I_CON_ELE_RE = re.compile(r"l\.\s+[A-ZÁÉÍÓÚÑ]")


_SIGNO_SUELTO_RE = re.compile(r"[.;:,]+")


def _signo_suelto_tras(texto: list, es_nota: list, k: int) -> int | None:
    """Si el renglón de texto que sigue a `k` es solo un signo ('…de esta Ley;
    113' / ';'), su índice: el signo es parte del párrafo de la llamada, no un
    párrafo propio. Si no, None."""
    for j in range(k + 1, len(texto)):
        if texto[j].strip() and not es_nota[j]:
            return j if _SIGNO_SUELTO_RE.fullmatch(texto[j].strip()) else None
    return None


_ROTULO_BASE_RE = re.compile(r"(?:ART[ÍI]CULO|Art[íi]culo)\s+(\d+)")
# La llamada entre el numeral de la fracción y su guion ('VIII36.- Argumentos…').
_FRACCION_CON_LLAMADA_RE = re.compile(r"(?P<num>[IVXLC]+)(?P<marca>\d{1,4})(?P<resto>\.-\s+[A-ZÁÉÍÓÚ].*)")
# Hasta dónde se busca el final del párrafo de esa fracción.
_ALCANCE_DEL_PARRAFO = 40
_FIN_DE_ARTICULO_RE = re.compile(
    r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d|(?:LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|CAPITULO|SECCI[ÓO]N|SECCION|"
    r"TRANSITORIOS?)\b")


def _epigrafe_en_mayusculas(texto: list, es_nota: list, j: int) -> bool:
    """¿El renglón `j` es un epígrafe en MAYÚSCULAS sin palabra clave ('DAÑO EN
    LOS BIENES') con el rótulo del artículo siguiente justo debajo? Cierra el
    artículo anterior: la nota de su rótulo ('Artículo 1997395', Código Civil)
    va antes de él, no tras él."""
    s = texto[j].strip()
    if not (s.isupper() and s[-1:].isalpha() and len(s) <= 120):
        return False
    sig = next((texto[x].strip() for x in range(j + 1, len(texto))
                if texto[x].strip() and not es_nota[x]), "")
    return bool(_ROTULO_BASE_RE.match(sig))


def _nota_tras_su_llamada(lineas: list) -> list:
    """Las notas al pie van al fondo de la página, y el texto las dejaba en el
    artículo que corre ahí, no en el que anotan ('ARTÍCULO 40 TER3' … 'ARTÍCULO
    41' … '3 Artículo adicionado el 07/dic/2012'). Cada nota pasa a donde está
    su llamada, en su página o la anterior: tras el renglón que la lleva (la
    fracción o el párrafo que anota) o, si la lleva el rótulo, al final de ese
    artículo. La llamada se quita del texto: el número queda en la nota. Una
    nota cuya llamada no se encuentra con certeza se queda donde está; las de
    un encabezado las lleva `_nota_de_encabezado_con_su_encabezado`."""
    notas = re.compile(NOTAS)
    # 1. Las notas: su número y sus renglones (la nota y los que envuelve).
    es_nota = [False] * len(lineas)
    bloques: list[tuple[int, list[int]]] = []
    siguiente = None
    i = 0
    while i < len(lineas):
        s = lineas[i].strip()
        m = _INICIO_NOTA_RE.match(s)
        if not (m and ((siguiente is not None and int(m[1]) == siguiente
                        and _DICE_REFORMA_RE.search(s[m.end():]))
                       or (notas.match(s) and (siguiente is None or siguiente < int(m[1]) <= siguiente + 3)))):
            i += 1
            continue
        n = int(m[1])
        siguiente = n + 1
        idx = [i]
        i += 1
        while (i < len(lineas) and lineas[i].strip() and not _INICIO_NOTA_RE.match(lineas[i].strip())
               and (_sigue_la_nota(lineas[idx[-1]], lineas[i])
                    or (not _NOTA_COMPLETA_RE.search(lineas[idx[-1]])
                        and not _ABRE_ESTRUCTURA_RE.match(lineas[i].strip())))):
            idx.append(i)
            i += 1
        for k in idx:
            es_nota[k] = True
        bloques.append((n, idx))
    # 2. La llamada de cada nota, la más cercana hacia atrás.
    texto = list(lineas)
    quitar: set[int] = set()
    tras: dict[int, list[tuple[bool, int, list[int]]]] = {}
    usadas: set[int] = set()
    for n, idx in bloques:
        if _NOTA_DE_ENCABEZADO_RE.match(lineas[idx[0]].strip()):
            continue
        pagina = getattr(lineas[idx[0]], "pagina", 0)
        hallada = None
        for k in range(idx[0] - 1, max(-1, idx[0] - 1 - _ALCANCE_DE_LA_LLAMADA), -1):
            if es_nota[k] or k in usadas:
                continue
            # Su página o las dos anteriores: `_notas_al_pie_tras_el_parrafo` pudo
            # pasarla a la página siguiente, tras el párrafo que partía.
            if getattr(lineas[k], "pagina", 0) < pagina - 2:
                break
            previo = None
            for j in range(k - 1, max(-1, k - 400), -1):
                r = _ROTULO_BASE_RE.match(texto[j].strip())
                if r and not _PUNTOS_GUIA_RE.search(texto[j]):
                    previo = int(r[1])
                    break
            ll = _llamada(texto[k], n, previo)
            f = _FRACCION_CON_LLAMADA_RE.fullmatch(texto[k].strip())
            if not ll and f and f["marca"] == str(n):
                ll = ("fraccion", f["num"] + f["resto"])
            if ll:
                hallada = (k, ll)
                break
        if not hallada:
            continue
        k, (tipo, sin) = hallada
        if tipo == "sola":
            # La llamada en su renglón: anota el renglón de texto que le precede.
            ant = next((j for j in range(k - 1, -1, -1) if texto[j].strip() and not es_nota[j]), None)
            if ant is None or _FIN_DE_ARTICULO_RE.match(texto[ant].strip()):
                continue
            sig = next((texto[j].strip() for j in range(k + 1, len(texto))
                        if texto[j].strip() and not es_nota[j]), "")
            if _sigue_el_parrafo(sig):
                continue
            destino = ant
        elif tipo == "texto":
            sig = next((texto[j].strip() for j in range(k + 1, len(texto))
                        if texto[j].strip() and not es_nota[j]), "")
            if _sigue_el_parrafo(sig):
                continue
            signo = _signo_suelto_tras(texto, es_nota, k)
            if signo is not None:
                # '…de esta Ley; 113' / ';': el signo suelto es el remate del
                # renglón de la llamada; sigue en él, y la nota tras los dos.
                sin = sin.rstrip() + " " + texto[signo].strip()
                quitar.add(signo)
                usadas.add(signo)
            if (_FIN_DE_ARTICULO_RE.match(sig) and not re.search(r"[a-záéíóúñ]", sin)
                    and re.search(r"[A-ZÁÉÍÓÚÑ]", sin)
                    and not _ABRE_ESTRUCTURA_RE.match(sin.strip())):
                # El nombre de un encabezado ('DE LA AUDITORÍA SUPERIOR DEL
                # ESTADO112' / 'ARTÍCULO 199'): su nota no es de un artículo.
                continue
            destino = k
        elif tipo == "fraccion":
            # Tras el último renglón de la fracción: el que cierra oración antes
            # de otra fracción, rótulo o encabezado.
            destino = None
            for j in range(k, min(len(texto), k + _ALCANCE_DEL_PARRAFO)):
                if es_nota[j] or not texto[j].strip():
                    continue
                sig = next((texto[x].strip() for x in range(j + 1, len(texto))
                            if texto[x].strip() and not es_nota[x]), "")
                if (_CIERRA_RENGLON_RE.search(texto[j].strip())
                        and (_ABRE_ESTRUCTURA_RE.match(sig) or _FIN_DE_ARTICULO_RE.match(sig))):
                    destino = j
                    break
            if destino is None:
                continue
        else:
            # Al final del artículo: el último renglón de texto antes del rótulo
            # o encabezado que sigue.
            destino = k
            for j in range(k + 1, len(texto)):
                if es_nota[j] or not texto[j].strip():
                    continue
                if (_FIN_DE_ARTICULO_RE.match(texto[j].strip()) or _ENCABEZADO_MIXTO_RE.fullmatch(texto[j].strip())
                        or _epigrafe_en_mayusculas(texto, es_nota, j)):
                    break
                destino = j
            if destino == k:
                continue
        usadas.add(k)
        if tipo == "sola":
            quitar.add(k)
        else:
            r = _Renglon(sin)
            r.pagina = getattr(lineas[k], "pagina", 0)
            texto[k] = r
        # Al final del artículo, la nota del rótulo va tras las de su último párrafo.
        tras.setdefault(destino, []).append((tipo == "rotulo", n, idx))
        quitar.update(idx)
    if not tras:
        return list(lineas)
    salida: list = []
    for k, ln in enumerate(texto):
        if k not in quitar:
            salida.append(ln)
        for _, _, idx in sorted(tras.get(k, ())):
            for j in idx:
                salida.append(_movido(lineas[j]) if not getattr(lineas[j], "movido", False) else lineas[j])
    return salida


_ORDINAL_PEGADO_RE = re.compile(r"(?m)^([ \t]*(?:ART[ÍI]CULO|Art[íi]culo)\s+\d+)([A-Z][a-z]{2,}(?:[ \t]*$|[ \t]+(?=[A-ZÁÉÍÓÚ])))")


def _ordinal_separado(texto: str) -> str:
    """'ARTÍCULO 223Quinquies': el ordinal pegado al número es el del rótulo
    ('Artículo 223 Quinquies'), como lo escribe la ley en los demás."""
    return _ORDINAL_PEGADO_RE.sub(r"\1 \2", texto)


# Cada PDF abre con la portada, una tabla de reformas y un índice de la ley
# ('ARTÍCULO 13 ........ 20'): la ley empieza en el primer artículo con texto.
# El encabezado derogado se llama 'Sección derogada' (Código Civil, antes del 3318).
PERFIL = ESTATAL_BASE.con(Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1, Rasgo.NOTA_CERRADA_CON_FECHA,
                          Rasgo.SIGUE_CON_PALABRA_DE_UNA_LETRA, Rasgo.NOMBRE_DEROGADO_DE_ENCABEZADO,
                          Rasgo.EPIGRAFE_MAYUSCULAS_TRAS_FRACCION_ABIERTA,
                          pre_paginas=(_rotulo_con_guion_y_llamada, _fraccion_derogada_con_llamada,
                                       _por_renglones(_notas_al_pie_tras_el_parrafo),
                                       _por_renglones(_nota_tras_su_llamada),
                                       _por_renglones(_nota_de_encabezado_con_su_encabezado)),
                          pre_texto=(_desde_el_primer_articulo, _nota_en_un_renglon, _encabezados_con_marca, _membrete_antes_de_transitorios,
                                     _ordinal_separado, _marca_de_nota_en_el_rotulo, _sin_marca_tras_el_rotulo,
                                     _corte_tras_marca_de_nota, _corte_tras_marca_pegada, _corte_antes_del_ordinal,
                                     _corte_antes_del_numeral))


# La Ley del Notariado divide sus secciones en epígrafes de una letra ('A.
# Testimonios', 'C. Certificaciones'); 'C.' es también el numeral romano de una
# fracción, y el rótulo quedaba como último párrafo del artículo anterior.
PERFIL_POR_LEY = {
    "ley-del-notariado": PERFIL.con(Rasgo.ROTULO_DE_LETRA_CON_PUNTO),
    # 'a. A través de la Plataforma Nacional; o' / 'b. Por correo…' (82).
    "ley-de-transparencia-y-acceso-a-la-informacion-publica": PERFIL.con(Rasgo.INCISO_DE_LETRA_TRAS_CIERRE),
}

def _pue(nombre: str, sigla: str, busqueda: str, archivo: str, **kw) -> object:
    # El índice es la búsqueda del portal por el nombre de la ley; el patrón
    # elige, entre lo que devuelve (acuerdos, reglamentos, otras versiones), el
    # PDF de la ley por el arranque de su nombre de archivo.
    return ley("puebla", nombre, sigla, medio=MEDIO, indice=_BUSCAR + quote_plus(busqueda),
               patron=rf"/attachments/{archivo}[^/]*\.pdf$", orden="unico", notas=NOTAS,
               titulos_encabezado=_MEMBRETE + kw.pop("titulos_encabezado", ()), **kw)


LEYES = [
    _pue("Código de Procedimientos Civiles para el Estado Libre y Soberano de Puebla",
         "CPC Pue", "Código de Procedimientos Civiles",
         "Codigo_de_Procedimientos_Civiles-_para_el_Estado"),
    _pue("Código Fiscal del Estado de Puebla", "CF Pue", "Código Fiscal del Estado",
         "Codigo_Fiscal_del_Estado_de_Puebla"),
    _pue("Código Fiscal Municipal del Estado de Puebla", "CFM Pue", "Código Fiscal Municipal",
         "Codigo_Fiscal_Municipal_del_Estado_de_Puebla"),
    _pue("Código de Instituciones y Procesos Electorales del Estado de Puebla", "CIPE Pue",
         "Código de Instituciones y Procesos Electorales",
         "Codigo_de_Instituciones_y_Procesos_Electorales_del_Estado_de_Puebla"),
    _pue("Código de Justicia para Adolescentes del Estado Libre y Soberano de Puebla",
         "CJA Pue", "Código de Justicia para Adolescentes",
         "Codigo_de_Justicia_para_Adolescentes_del_Estado"),
    _pue("Ley Orgánica de la Administración Pública del Estado de Puebla", "LOAP Pue",
         "Ley Orgánica de la Administración Pública",
         "Ley_Org[aá]nica_de_la_Administraci[oó]n_P[uú]blica_del_Estado_de_Puebla"),
    _pue("Ley Orgánica del Poder Judicial del Estado de Puebla", "LOPJ Pue",
         "Ley Orgánica del Poder Judicial", "Ley_Organica_del_Poder_Judicial_del_Estado_de_Puebla"),
    _pue("Ley Orgánica del Poder Legislativo del Estado Libre y Soberano de Puebla", "LOPL Pue",
         "Ley Orgánica del Poder Legislativo", "Ley_Organica_del_Poder_Legislativo_del_Estado"),
    _pue("Ley Orgánica Municipal", "LOM Pue", "Ley Orgánica Municipal", "Ley_Organica_Municipal",
         clave="ley-organica-municipal"),
    _pue("Ley Orgánica de la Fiscalía General del Estado de Puebla", "LOFG Pue",
         "Ley Orgánica de la Fiscalía", "Ley_Organica_de_la_Fiscalia_General_del_Estado_de_Puebla"),
    _pue("Ley Orgánica del Tribunal de Justicia Administrativa del Estado de Puebla",
         "LOTJA Pue", "Ley Orgánica del Tribunal de Justicia Administrativa",
         "Ley_Organica_del_Tribunal_de_Justicia_Administrativa_del_Estado_de_Puebla"),
    _pue("Ley de Hacienda Municipal del Estado Libre y Soberano de Puebla", "LHM Pue",
         "Ley de Hacienda Municipal", "Ley_de_Hacienda_Municipal_del_Estado_Libre_y_Soberano_de_Puebla"),
    _pue("Ley de Seguridad Pública del Estado de Puebla", "LSP Pue", "Ley de Seguridad Pública",
         "Ley_de_Seguridad_Publica_del_Estado_de_Puebla"),
    _pue("Ley del Notariado para el Estado de Puebla", "LN Pue", "Ley del Notariado",
         "Ley_del_Notariado_para_el_Estad+o_de_Puebla"),
    _pue("Ley de Transparencia y Acceso a la Información Pública del Estado de Puebla", "LTAIP Pue",
         "Ley de Transparencia", "Ley_de_Transparencia_y_Acceso_a_la_Informaci[oó]n_P[uú]blica_del_Estado_de_Puebla"),
    _pue("Ley de Entidades Paraestatales del Estado de Puebla", "LEP Pue",
         "Ley de Entidades Paraestatales", "Ley_de_Entidades_Paraestatales_del_Estado_de_Puebla"),
]

# Leyes que se consideraron y no quedan fieles con las opciones de `ley()`: cada
# una termina o contiene un caso que solo el parser resuelve.
FUERA = [
    (_pue("Código Civil para el Estado Libre y Soberano de Puebla", "CC Pue", "Código Civil",
          "Codigo_Civil_para_el_Estado_Libre_y_Soberano_de_Puebla",
          # 'I. DEFINICIÓN Y DIFERENTES CLASES DE FIANZA.' abre la Sección Primera del
          # Capítulo XX: un numeral romano con nombre, no una fracción del artículo anterior.
          # 'IV. Reglas sobre la administración.' (tras el 723, pág. 252), igual: el
          # índice lo da como encabezado ('REGLAS SOBRE LA ADMINISTRACIÓN').
          titulos_encabezado=("I. DEFINICIÓN Y DIFERENTES CLASES DE FIANZA.",
                              "IV. Reglas sobre la administración.")),
     "El texto termina con una sección derogada (el rótulo 'Sección Quinta' y 'Sección "
     "derogada') sin artículo después, y el extractor la deja pegada al último artículo."),
    (_pue("Código Penal del Estado Libre y Soberano de Puebla", "CP Pue", "Código Penal",
          "Codigo_Penal_del_Estado_Libre_y_Soberano_de_Puebla"),
     "Varios títulos de sección salen unidos al artículo anterior (el rótulo lleva un guion "
     "bajo y la marca de su nota al pie), un artículo termina sin punto y hay artículos "
     "'Se abroga' con la marca pegada."),
    (_pue("Ley de Hacienda para el Estado Libre y Soberano de Puebla", "LH Pue",
          "Ley de Hacienda para el Estado",
          "Ley_de_Hacienda_para_el_Estado_Libre_y_Soberano_de_Puebla"),
     "El último artículo cierra con una tabla de factores por mes que el extractor toma por "
     "un encabezado."),
    (_pue("Ley de Responsabilidades de los Servidores Públicos del Estado de Puebla", "LRSP Pue",
          "Ley de Responsabilidades de los Servidores Públicos",
          "Ley_de_Responsabilidades_de_los_Servidores_Publicos_del_Estado_de_Puebla"),
     "Un artículo termina con la marca numérica de su nota al pie después del punto, y el "
     "extractor lo toma por un encabezado."),
]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-09): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "puebla/codigo-penal",
    "puebla/ley-de-hacienda",
    "puebla/ley-de-responsabilidades-de-los-servidores-publicos",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-18): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "puebla/codigo-civil",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]
