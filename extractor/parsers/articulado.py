"""Parser de articulado (leyes, códigos y reglamentos de la Cámara de Diputados).

Port generalizado de `constitucion-extractor/extractor/parse.py`. La estructura
del PDF oficial es la misma (encabezados de página repetidos, articulado seguido
de Transitorios, notas de reforma 'DOF DD-MM-YYYY'); los cambios respecto a la
CPEUM son:

  - Sufijos ricos: letra ('14-A'), ordinal ('111 Bis'), combinados ('17-H Bis').
  - Títulos/Capítulos en MAYÚSCULAS sin acento ('TITULO PRIMERO', 'CAPITULO I').
  - Sin conteo fijo de artículos; los derogados se conservan como encabezados,
    así la secuencia sigue continua y filtra las citas a otros artículos.
  - Pie de página genérico 'N de M' (no el '414' fijo de la CPEUM).
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import date

import pdfplumber

from .. import tablas
from ..modelo import Unidad
from ..perfil import FEDERAL, Perfil, Rasgo, de as _perfil
from ..registro import Documento

# Encabezados de la Cámara que se repiten en cada página (comunes a todo el corpus).
HEADER_PREFIXES = (
    "CÁMARA DE DIPUTADOS",
    "Secretaría General",
    "Secretaría de Servicios",
)

# Inicio de un artículo y sus variantes. Los encabezados reales llevan "Artículo"
# en title-case ('Artículo', CFF/LISR) o en MAYÚSCULAS ('ARTICULO' LAdua,
# 'ARTÍCULO' LFPCA); las citas a media oración usan minúscula ('artículo 27 de
# esta Ley') y NO deben casar. Por eso se aceptan las dos primeras formas pero
# nunca la minúscula.
#   "Artículo 1o.-"  "Artículo 4o.-A.-"  "Artículo 14-A.-"  "ARTICULO 1o."
#   "Artículo 111 Bis.-"  "Artículo 156-Bis."  "Artículo 17-H Bis."  "Artículo 12."
# - La letra exige guion previo y NO debe ir seguida de letra: así "-A" es letra
#   pero "-Bis"/"-BIS" no se confunde con la letra "B".
# - El numeral con guion va tras el número o la letra ('Artículo 58-1.',
#   'Artículo 195-L-4.', 'Artículo 195-Z-11 Bis.'): la LFD y la LFPCA intercalan
#   así artículos entre dos números.
# - El ordinal (Bis/Ter/...) admite separador espacio, punto o guion, en cualquier caja.
# - Se tolera un punto espurio tras la palabra ("Artículo. 88.", errata del
#   Reglamento de la Ley Aduanera): la validación de secuencia filtra falsos positivos.
# Los compuestos van antes que su raíz ('Quaterdecies' antes que 'Quáter'): la
# Ley de Aviación Civil llega a 'Artículo 78 Novodecies'. El Código de Justicia
# Militar sigue a 'Quintus' con 'Sextus' y 'Séptimus'.
ORDINALES = ("Undecies|Duodecies|Terdecies|Quaterdecies|Quinquiesdecies|Quindecies|Sexiesdecies|"
             "Sexdecies|Septiesdecies|Septdecies|Octiesdecies|Octodecies|Noviesdecies|Novodecies|"
             "Bis|Ter|Qu[aá]ter|Quintus|Quinquies|Sextus|Sexies|S[ée]ptimus|Septies|Octavus|Octies|"
             "Nonies|Novies|Decies")
ARTICULO_RE = re.compile(
    r"^[\"“]?(?:Art[íi]culo|ART[IÍ]CULO|Art[íi]culos(?=\s+\d+\s*[oº°]?\.-))\.?\s+(\d{1,3}(?:,\d{3})+|\d+)(?:\s*(?:/[oº°]|[º°])|o|(?<=\D\d)\s+o)?\.?"  # "Artículo"/"ARTÍCULO" + número ('2/o' de la Ley Orgánica del Ejército; la 'o' separada solo es ordinal tras una cifra: 'Artículo 228 o.-' es la letra)

    r"(?:(?:-(?=[A-Z])|(?<=\d)-\s(?=[A-Z]\.-)|\s(?=[A-Z](?:[.\-]|\s+(?i:bis)\b)|[a-z](?:\s+bis)?\.-))"
    r"([A-Z]|[a-z](?=(?:\s+bis)?\.-))(?![A-Za-z]))?"  # letra "-A" PEGADA, " A." (118 A.), "- B.-", " C Bis" o " a.-" (228 a.-)
    r"(?:-(\d{1,2})(?=[\s.\-(]|$))?"                 # numeral con guion: "58-1", "195-L-4"
    rf"(?:[\s.\-]+(?i:({ORDINALES}))"               # ordinal
    r"(?:[\s\-]+(\d+)(?:\s+([A-Z])(?=[.\-]|\s*$))?)?)?"  # numeral ("Bis 1") y letra ("Bis 35 A.-")
    r"(?:\s*\.?-?(?:\s|$|\()|\.-(?=\S))"             # separador final (o ".-" pegado al texto)
)

# Encabezados que la Cámara escribe con una marca o un punto de más:
# 'CAPÍTULO V (sic DOF 20-03-2014)' (LFPED) y 'Sección Primera.' (Ley de la
# Policía Federal). El punto solo se quita si el renglón de arriba cerró su
# oración: '…en el Título Segundo del' / 'Libro Primero.' es una cita.
_SIC_DE_ENCABEZADO_RE = re.compile(r"\s+\(sic DOF \d{2}-\d{2}-\d{4}\)$")
_ENCABEZADO_CON_PUNTO_RE = re.compile(
    r"(?:Secci[óo]n|Cap[íi]tulo|T[íi]tulo)\s+[A-Za-zÁÉÍÓÚáéíóú]+\.")


def _encabezado_llano(s: str, anterior: str) -> str:
    s = _SIC_DE_ENCABEZADO_RE.sub("", s)
    if _ENCABEZADO_CON_PUNTO_RE.fullmatch(s) and (
            not anterior or anterior.endswith((".", ";", ":")) or _es_nota_de_bloque(anterior)):
        return s[:-1]
    return s


_CITA_DE_ESTA_LEY_RE = re.compile(
    r"(?:(?:de|del)\s+(?:este|esta|la presente|el presente)\s+"
    r"(?:c[óo]digo|ley|ordenamiento|reglamento)\b|siguiente\b)", re.IGNORECASE)

# Un renglón con verbo conjugado es una oración del texto, no el nombre de un
# capítulo ('Las personas morales deberán calcular el impuesto.').
_ORACION_RE = re.compile(r"\b(?:se|es|son|que|no|\w+rán?|\w+rían?)\b", re.IGNORECASE)

# Las leyes estatales (ver estatal.py) admiten además lo que sus PDF escriben y
# los de la Cámara no: el rótulo en plural ('ARTÍCULOS 50.-', 'Artículos 175.'),
# abreviado ('Art. 229.'), el punto pegado al texto ('Artículo 127.Se deroga.',
# 'Artículo 36.A través'), dos puntos ('Artículo 276 Quater: Comete'), el guion
# separado ('ARTÍCULO 29 BIS. - ') o antes del punto ('Artículo 137-.'), la
# letra sin guion ('Artículo 132G.'), el numeral tras punto o pegado al ordinal
# ('Artículo 176-Bis. 3.', 'Artículo 176-Ter2.'), los ordinales latinos más
# allá de Quinquies y sus erratas ('323 Sextus', '135 Quitus', '356 CUARTER',
# '152 Quinques', '1081 SEPTENDECIES', '1081 VIDECIES' del Código Civil de Veracruz;
# '223 Septiedecies', '223 Vicies', '223 Unvicies', '223 Duovicies' de la Ley
# Orgánica Municipal de Puebla; '664 Quinquedecies' del Código de Procedimientos
# Civiles de Oaxaca; '126 TERVICIES' de la Ley Orgánica Municipal de Oaxaca).
# Es otra regex para no cambiar la lectura de las leyes federales. El paréntesis
# que sigue al rótulo ('Artículo 58 (Derogado)') es del texto.
ORDINALES_ESTATAL = (ORDINALES + "|Quinquedecies|Quitus|Quintos|Sextus|Sexties|S[ée]ptimus|Octavus|"
                     "Undecies|Undiecies|Duodecies|Terdecies|Quaterdecies|Quindecies|Sexdecies|Cuarter|"
                     "Cuaterdecies|Cuater|Sexiesdecies|Septedecies|Septendecies|Octodecies|Quinques|"
                     "Videcies|Septendecim|Septiedecies|Unvicies|Duovicies|Tervicies|Vicies|"
                     # Ley de Salud de Chiapas: del 117 Quattuor al 117 Quadraginta Octo
                     # (y su errata 'Qaudraginta') y del 125 Quattour al 125 Triginta Duo
                     # (las unidades tras 'Viginti', 'Triginta' y 'Quadraginta' son el numeral).
                     "Quattuor|Quattour|Quinque|Sex|Septemdecim|Septem|Octo|Novem|Decem|Undecim|Duodecem|Tredecim|"
                     "Quattuordecim|Quindecim|Sedecim|Septedecim|Duodeviginti|Undeviginti|"
                     "Viginti|Triginta|Quadraginta|Qaudraginta")
ARTICULO_ESTATAL_RE = re.compile(
    r"^[\"“]?(?:Art[íi]culo|ART[IÍ]CULO|\(SIC\)(?=\s+\d+\s+[A-ZÁÉÍÓÚÑ]+\s*\.-)|Art(?=\.\s*\d+(?:\s+[A-Za-z]+)?\.(?:\s|$)|\.\s*\d+\s+\((?:DEROGAD|Derogad)|\.\s*\d+\.-\s?\(\s?(?:DEROGAD|Derogad))|(?:Art[íi]culos|ART[IÍ]CULOS)(?=\s+\d+\s*[oº°]?\.-?\s))\.?\s+(\d{1,3}(?:,\d{3})+|\d+)\s*(?:/[oº°]|[oº°])?\.?"  # "Artículo"/"ARTÍCULO" + número ('2/o' de la Ley Orgánica del Ejército)

    r"(?:(?:-(?=[A-ZÑ])|\s(?=[A-ZÑ][.\-])|(?<=\d)(?=[A-Z]\.)|[-\s](?=[a-zñ](?:\.-|-\d{1,2}\.-|\.(?:\s+[A-ZÁÉÍÓÚÑ]|$)|\s\(sic\)\.-)))"
    r"([A-ZÑ]|[a-zñ](?=\.-|-\d{1,2}\.-|\.(?:\s+[A-ZÁÉÍÓÚÑ]|$)|\s\(sic\)\.-))(?![A-Za-zñ]))?"  # letra "-A", " A." (118 A.) o "132G."; "142-Ñ"; "149.-a.-" (Guanajuato)
    r"(?:-(\d{1,2})(?=[\s.\-(]|$))?"                 # numeral con guion: "58-1", "195-L-4"
    rf"(?:[\s.\-]+(?i:({ORDINALES_ESTATAL}))"         # ordinal
    r"(?:(?:[\s\-]+|\.\s?|(?=\d))(\d+|(?i:uno|dos|tres)|(?i:(?<=viginti\s)|(?<=triginta\s)|(?<=quadraginta\s)|(?<=qaudraginta\s))(?i:unus|duo|ter|quattuor|quattour|quinque|sex|septem|octo|novem)|[IVX]{1,4}(?=\s*[.\-]|,\s+\((?:DEROGAD|Derogad)))(?:\s+([A-Z])(?=[.\-]|\s*$))?"  # numeral ("Bis 1", "Bis. 3", "Ter2", "Bis Uno") y letra ("Bis 35 A.-")
    r"|-([A-Z]|[a-zñ](?=\.-|\.(?:\s+[A-ZÁÉÍÓÚÑ]|$)))(?=[.\-]|\s|$))?)?"  # letra pegada al ordinal: "221 BIS-A.-", "235 ter-a.-"
    r"(?:\s\(sic\)(?=\.-))?"                         # "99-y (sic).-": el PDF marca su propia errata
    r"(?:\s*\.?\s?[-–]?\.?(?:\s|$|(?=\())|\.-(?=\S)"   # separador final ("29 BIS. - ", "137-.", "209 TER. – " o ".-" pegado)
    r"|\.(?=[A-ZÁÉÍÓÚÑ](?:[a-záéíóúñ]|\s))"            # o el punto pegado: "127.Se deroga.", "36.A través"
    r"|:(?=\s)"                                      # o dos puntos: "Artículo 276 Quater: Comete"
    r"|,\s+(?=\((?:DEROGAD|Derogad)))"                 # o coma y nota: "ARTICULO 208 BIS, (DEROGADO, P.O. …)"
)

# Encabezados de Título / Capítulo / Sección. En los PDF de la Cámara van en
# MAYÚSCULAS; las compilaciones de la normateca del SAT (RISAT) usan Title-case
# ('Título I'). En ambos formatos el NÚMERO va en una línea y el NOMBRE en la
# siguiente:
#     SECCIÓN IV
#     DEL RÉGIMEN SIMPLIFICADO DE CONFIANZA
# por eso el nombre se captura con lookahead (no como grupo de la regex).
# La variante Title-case exige FIN de línea tras el numeral: una cita partida
# por el renglón ("…en los términos de la\nSección II de este Capítulo.") deja
# "Sección II …" al inicio de línea y NO debe casar; el encabezado real es solo
# "Sección I" / "Capítulo XI" / "Título Segundo" a línea completa. El numeral
# puede ser romano u ordinal en palabra ('Título Noveno', 'Sección Primera'),
# con compuesto opcional ('Décimo Primero').
_ORDINAL_TC = (r"(?:Primer[oa]|Segund[oa]|Tercer[oa]|Cuart[oa]|Quint[oa]|"
               r"Sext[oa]|S[ée]ptim[oa]|Octav[oa]|Noven[oa]|D[ée]cim[oa])")
_NUMERAL_TC = rf"(?:[IVXLCDM]+|{_ORDINAL_TC}(?:\s+{_ORDINAL_TC})?)"
_BIS_TC = r"(?:\s+(?:Bis|Ter))?"
TITULO_RE = re.compile(r"^T[IÍ]TULO\s+[A-ZÁÉÍÓÚÑ]+(?:\s+[A-ZÁÉÍÓÚÑ]+){0,2}\s*$"
                       rf"|^T[íi]tulo\s+{_NUMERAL_TC}{_BIS_TC}\s*$")
_ORDINAL_MAY = (r"PRIMER[OA]|SEGUND[OA]|TERCER[OA]|CUART[OA]|QUINT[OA]|SEXT[OA]|"
                 r"S[EÉ]PTIM[OA]|OCTAV[OA]|NOVEN[OA]|D[EÉ]CIM[OA]")
CAPITULO_RE = re.compile(rf"^CAP[IÍ]T[UI]LO\s+([IVXLCDM]+|[ÚU]NICO|{_ORDINAL_MAY})\b.*$"
                         rf"|^Cap[íi]tulo\s+(?:{_NUMERAL_TC}|l{{1,3}}|[ÚU]nico){_BIS_TC}\s*$")
# Errata señalada por el propio PDF: 'Artículo 326 (sic).-' (el 236).
_SIC_RE = re.compile(r"^Art[íi]culo\s+(\d+)\s*\(sic\)\s*[.\-–]*", re.IGNORECASE)
# Libro: nivel sobre el Título en los códigos (Código Penal, Código Civil).
LIBRO_RE = re.compile(r"^LIBRO\s+[A-ZÁÉÍÓÚÑ]+(?:\s+[A-ZÁÉÍÓÚÑ]+)?\s*$"
                      rf"|^Libro\s+{_NUMERAL_TC}\s*$")
SECCION_RE = re.compile(rf"^SECCI[OÓ]N\s+([IVXLCDM]+|[ÚU]NICA|{_ORDINAL_MAY})\b.*$"
                        rf"|^Secci[óo]n\s+(?:{_NUMERAL_TC}|[ÚU]nica){_BIS_TC}\s*$")
# Parte: nivel del Código Civil ('PARTE SEGUNDA', 'TERCERA PARTE') y de la Ley de
# Amparo ('Segunda Parte'). Apartado: subdivisión de capítulo ('APARTADO II',
# 'Apartado A'), sin más texto en la línea.
_ORD_PARTE = rf"(?:{_ORDINAL_MAY}|{_ORDINAL_TC})"
PARTE_RE = re.compile(rf"^(?:PARTE|Parte)\s+{_ORD_PARTE}\s*$|^{_ORD_PARTE}\s+(?:PARTE|Parte)\s*$")
APARTADO_RE = re.compile(r"^(?:APARTADO|Apartado)\s+(?:[A-Z]|[IVXLC]+)\s*$")

# ¿Es la línea-nombre de un encabezado? (la que sigue a "SECCIÓN IV"). Con
# `estricto` exige MAYÚSCULAS (formato Cámara): excluye notas de reforma
# ("Sección adicionada DOF…", en minúsculas). Cuando el encabezado mismo vino en
# Title-case (normateca SAT) basta con que inicie en mayúscula sin nota DOF ni
# puntuación de cierre ('De las Facultades previstas en la Ley Federal…' lleva
# minúsculas a media frase, así que exigir caja palabra por palabra no sirve).
def _es_nombre_encabezado(s: str, estricto: bool = True, estatal: bool = False) -> bool:
    if not s or len(s) > 120:
        return False
    if TITULO_RE.match(s) or CAPITULO_RE.match(s) or SECCION_RE.match(s):
        return False
    if (ARTICULO_ESTATAL_RE if estatal else ARTICULO_RE).match(s) or PAGE_FOOTER_RE.match(s):
        return False
    if estatal and CAPITULO_ESTATAL_RE.match(s):
        return False
    letras = [c for c in s if c.isalpha()]
    if not letras:
        return False
    # Un numeral romano solo es el número de un sub-encabezado sin palabra
    # clave ('I' bajo 'Sección Primera' en la Ley Aduanera), nunca un nombre.
    if re.fullmatch(r"[IVXLCDM]+", s):
        return False
    if all(c.isupper() for c in letras):
        return True
    if estricto:
        return False
    # Algunos nombres vienen entre comillas: '"De la Información y la Transparencia"'.
    return s.lstrip('"“«')[:1].isupper() and "DOF" not in s and s[-1] not in ".;:,"

# Nombre en caja normal de un encabezado en MAYÚSCULAS. Solo se acepta si el
# bloque desemboca en el siguiente artículo (ver parse_texto); aquí se descartan
# las notas de reforma y lo que no puede ser un nombre.
MAX_LINEAS_ENCABEZADO = 12

# Marca de agua vertical '(Primera Sección)' que pdfplumber reparte en renglones
# sueltos ('(P' / 'rim' / 'e' / 'ra' / 'S' / …). Dentro de un bloque de
# encabezado no es nombre ni texto: no debe cerrar el bloque ni pegarse al
# artículo anterior.
MARCA_AGUA_RE = re.compile(
    r"\(P|rim|e|ra|S|c|ió|n|\)|\(Primera Secci[oó]n\)|\(Segunda Secci[oó]n\)")
MAX_LINEAS_NOMBRE = 3


# Primer renglón de una nota de reforma o de invalidez ('Artículo declarado
# inválido y suprimido …', 'Derogación del inciso declarada inválida …'), a veces
# sin 'DOF' hasta el renglón siguiente.
NOTA_REFORMA_RE = re.compile(
    r"^(?:[A-ZÁÉÍÓÚa-záéíóú]+|Derogaci[oó]n\s+d(?:el|e la))\s+(?:\w+\s+)?"
    r"(?:adicionad|reformad|derogad|declarad|suprimid|recuperad)[oa]s?\b")


def _es_nombre_suelto(s: str, continuacion: bool = False,
                      estatal: bool | Perfil = False) -> bool:
    perfil = _perfil(estatal)
    estatal = perfil.estatal
    if not s or len(s) > 150 or "DOF" in s or s.startswith("("):
        return False
    if NOTA_REFORMA_RE.match(s) and not (
            # Yucatán: toda nota lleva su fecha; sin cifras, 'Heredero declarado
            # proveniente de legatario…' es el epígrafe del artículo.
            perfil.lee(Rasgo.NOTA_SIN_FECHA_NO_ES_NOTA) and not re.search(r"\d", s)):
        return False                      # 'Numeral declarado inválido …' es nota, no nombre
    if MARCA_FORMULA_RE.match(s):
        return False
    if (_es_encabezado(s) or (ARTICULO_ESTATAL_RE if estatal else ARTICULO_RE).match(s)
            or PAGE_FOOTER_RE.match(s)):
        return False
    if re.match(r"\[\s*Art[ií]culo\b", s):
        return False                      # '[Artículo 28 Bis. Suprimido]': texto, no nombre
    if estatal and CAPITULO_ESTATAL_RE.match(s):
        return False                      # 'Capitulo primero' (ordinal en minúscula)
    if perfil.lee(Rasgo.ROTULO_DE_INCISO) and re.fullmatch(r"[A-Z]\)\s+[A-ZÁÉÍÓÚÑ]{2,}(?:\s+[A-ZÁÉÍÓÚÑ]+)*", s):
        return s[-1:] not in ".;:"        # rótulo 'C) DEL SECRETARIO DE FINANZAS' (C, D, L, M no son fracción)
    # Puebla (`Rasgo.ROTULO_DE_LETRA_CON_PUNTO`): 'C. Certificaciones'.
    if perfil.lee(Rasgo.ROTULO_DE_LETRA_CON_PUNTO) and re.fullmatch(
            r"[A-Z]\.\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+(?:\s+(?:[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+|de|del|la|las|los|y|e))*", s):
        return True
    if re.fullmatch(r"[IVXLCDM]+", s) or re.match(r"^(?:[IVXLCDM]+|[a-zñ])\s*[.)\-–]", s):
        return False                      # numeral solo, fracción 'II.-' o inciso 'a)'
    if estatal and re.match(rf"^[IVXLCDM]+\s+(?:{ORDINALES})\b", s, re.IGNORECASE):
        return False                      # fracción intercalada 'XIII Bis.', 'VI Quater'
    if "$" in s or "...." in s or "…" in s:
        return False                      # importes y puntos guía: renglón de tarifa
    if estatal and re.search(r";\s*[yoeu]?$", s):
        return False                      # fin de una fracción enumerada ('…las mujeres; y')
    # La coma final es de un nombre que sigue en la línea siguiente. Una comilla
    # de cierre no oculta el fin de oración: 'moneda nacional.”' es el final de
    # un párrafo citado, no un rótulo.
    if s.rstrip("\"”»'’")[-1:] in ".;:":
        return False
    inicio = s.lstrip('"“«[')[:1]
    return inicio.islower() if continuacion else inicio.isupper()


# Epígrafe en MAYÚSCULAS con punto final, sin otra puntuación ('EXCEPCIONES
# DILATORIAS.'): ver `Rasgo.EPIGRAFE_MAYUSCULAS_CON_PUNTO`.
_EPIGRAFE_MAYUSCULAS_RE = re.compile(r"[A-ZÁÉÍÓÚÑÜ]+(?:[ ][A-ZÁÉÍÓÚÑÜ]+){0,7}\.")


def _es_encabezado(s: str) -> bool:
    return bool(TITULO_RE.match(s) or CAPITULO_RE.match(s) or SECCION_RE.match(s)
                or LIBRO_RE.match(s) or PARTE_RE.match(s) or APARTADO_RE.match(s))


# Notas de invalidez de la SCJN ('Denominación declarada inválida por Resolutivos…',
# 'Denominación que "recupera su vigencia…"'), a veces sin 'DOF' en el renglón.
NOTA_SCJN_RE = re.compile(
    r"^(?:Denominaci[oó]n|Cap[ií]tulo|T[ií]tulo|Secci[oó]n)\s+"
    r"(?:declarad[oa]\s+inv[aá]lid[oa]|que\s+[“\"]recupera)")


MARCA_DEROGADO_RE = re.compile(r"\(?\s*(?:Se\s+deroga|Derogad[oa])\s*\)?\.?", re.IGNORECASE)


def _es_nota_de_bloque(s: str) -> bool:
    """Nota de reforma de un encabezado o marca de capítulo derogado."""
    return bool(DOF_CLAUSE_RE.search(s) or DOF_LARGA_RE.search(s)) and len(s) < 200 \
        or bool(NOTA_SCJN_RE.match(s)) \
        or bool(re.fullmatch(r"\(?\s*(?:Se\s+deroga|Derogad[oa])\s*\)?\.?", s,
                             re.IGNORECASE)) \
        or bool(re.fullmatch(r"\[\s*Art[ií]culos?\s[^\]]*Suprimidos?\s*\]", s)) \
        or bool(re.fullmatch(r"Art[ií]culos?\s+\d+(?:\s+(?:al?|y)\s+\d+)?\s*\.?-?\s*"
                             r"Se\s+derogan?\.?", s, re.IGNORECASE))


# Frontera del articulado permanente: el primer encabezado de Transitorios, en
# mayúsculas o en caja de título, con o sin espacios entre letras y con
# 'Artículos'/'Disposiciones' delante: 'TRANSITORIOS', 'T r a n s i t o r i o s',
# 'ARTICULOS TRANSITORIOS:', 'Artículo Transitorio'. En minúsculas no cuenta:
# 'transitorios' solo en una línea es una cita partida a media frase.
_TRANSITORIOS_MAY = r"T\s*R\s*A\s*N\s*S\s*I\s*T\s*O\s*R\s*I\s*[OA]\s*S?"
_TRANSITORIOS_TC = r"T\s*r\s*a\s*n\s*s\s*i\s*t\s*o\s*r\s*i\s*[oa]\s*s?"
TRANSITORIOS_RE = re.compile(
    r"^[ \t]*(?:(?:ART[ÍI]CULOS?|DISPOSICIONES)\s+)?" + _TRANSITORIOS_MAY + r"[ \t]*[:.]?[ \t]*$"
    r"|^[ \t]*(?:(?:Art[íi]culos?|Disposiciones)\s+)?" + _TRANSITORIOS_TC + r"[ \t]*[:.]?[ \t]*$"
    # Compilación de los decretos de reforma al final: 'ARTÍCULOS TRANSITORIOS DE
    # DECRETOS DE REFORMA' (el título puede envolverse en varias líneas).
    r"|^[ \t]*Disposiciones\s+transitorias[ \t]*[:.]?[ \t]*$"
    r"|^[ \t]*(?:ART[ÍI]CULOS\s+)?TRANSITORIOS\s+DE(?:L|\s+LOS)?\s+DECRETOS?\b",
    re.MULTILINE,
)

# Pie de página: "1 de 377" (Cámara), "Página 1 de 9" (Ley de Organizaciones
# Ganaderas) o "51 / 131" (normateca SAT).
PAGE_FOOTER_RE = re.compile(r"^(?:P[áa]gina\s+)?\d{1,4}\s*(?:de|/)\s*\d{1,4}$")

# Fechas de reforma (DOF). Una cláusula puede encadenar varias con coma.
DOF_CLAUSE_RE = re.compile(r"DOF\s+(\d{2}-\d{2}-\d{4}(?:\s*,\s*\d{2}-\d{2}-\d{4})*)")
DATE_RE = re.compile(r"(\d{2})-(\d{2})-(\d{4})")

# Variante con la fecha en letras, usada por las compilaciones de la normateca
# del SAT: "(DOF 21 de diciembre de 2021)".
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
         "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10,
         "noviembre": 11, "diciembre": 12}
DOF_LARGA_RE = re.compile(
    r"DOF\s+(\d{1,2})\s+de\s+(" + "|".join(MESES) + r")\s+de\s+(\d{4})",
    re.IGNORECASE,
)

# Versión del texto = fecha del snapshot. La portada trae "Última Reforma DOF
# DD-MM-YYYY" en las leyes ya reformadas; un documento nuevo sin reformas (p. ej.
# un reglamento reciente) trae en su lugar "Nuevo Reglamento/Código DOF DD-MM-YYYY".
VERSION_RE = re.compile(
    r"[ÚU]ltimas?\s+[Rr]eformas?\s+(?:publicadas?\s+)?DOF\s+(\d{2})-(\d{2})-(\d{4})"
)
VERSION_LARGA_RE = re.compile(
    r"[ÚU]ltimas?\s+[Rr]eformas?\s+(?:publicadas?\s+)?" + DOF_LARGA_RE.pattern,
    re.IGNORECASE,
)
NUEVO_RE = re.compile(
    r"Nuev[oa]\s+(?:Código|Reglamento|Ley|Decreto|Disposición)\s+DOF\s+(\d{2})-(\d{2})-(\d{4})"
)

# Fecha de una nota de reforma estatal, en letras ('(REFORMADO, G.O. 25 DE MAYO
# DE 2000)') o numérica ('Párrafo reformado G.O. CDMX 08/12/23').
FECHA_LARGA_RE = re.compile(
    r"(\d{1,2})\s+DE\s+(" + "|".join(MESES) + r")\s+(?:DE|DEL)\s+(\d{4})", re.IGNORECASE)
FECHA_NUMERICA_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})\b")
# Con el mes en romano: '(Ref. P. O. No. 75, 31-X-22)' (Querétaro).
FECHA_ROMANA_RE = re.compile(r"\b(\d{1,2})-\s?(XII|XI|X|IX|VIII|VII|VI|V|IV|III|II|I)-(\d{4}|\d{2})\b")
_MES_ROMANO = {r: n for n, r in enumerate(
    "I II III IV V VI VII VIII IX X XI XII".split(), 1)}


def fechas_en_notas(texto: str, notas: re.Pattern) -> list[date]:
    """Fechas de las notas de reforma de una fuente estatal (renglones que casan
    con `notas`), únicas y ordenadas."""
    out: set[date] = set()
    for ln in texto.splitlines():
        if notas.match(ln.strip()):
            for d, mes, a in FECHA_LARGA_RE.findall(ln):
                try:
                    out.add(date(int(a), MESES[mes.lower()], int(d)))
                except ValueError:
                    continue
            for d, m, a in FECHA_NUMERICA_RE.findall(ln):
                anio = int(a) if len(a) == 4 else 2000 + int(a)
                try:
                    out.add(date(anio, int(m), int(d)))
                except ValueError:
                    continue
            for d, m, a in FECHA_ROMANA_RE.findall(ln):
                # '2-IV-99' es de 1999: las compilaciones empiezan en el siglo XX.
                anio = int(a) if len(a) == 4 else (2000 if int(a) < 50 else 1900) + int(a)
                try:
                    out.add(date(anio, _MES_ROMANO[m], int(d)))
                except ValueError:
                    continue
    return sorted(out)


# Marca de artículo derogado que se conserva en el texto.
DEROGADO_RE = re.compile(r"\(?\s*Se\s+deroga", re.IGNORECASE)


def fechas_reforma_en(texto: str) -> list[date]:
    """Todas las fechas DOF presentes en `texto`, únicas y ordenadas."""
    fechas: set[date] = set()
    for clausula in DOF_CLAUSE_RE.findall(texto):
        for d, mo, y in DATE_RE.findall(clausula):
            fechas.add(date(int(y), int(mo), int(d)))
    for d, mes, y in DOF_LARGA_RE.findall(texto):
        fechas.add(date(int(y), MESES[mes.lower()], int(d)))
    return sorted(fechas)


# Marca de agua girada ('DIARIO OFICIAL' / 'Viernes 15 de junio de 2007') que
# pdfplumber reparte en fragmentos de 1 a 3 caracteres: unos en renglones
# propios y otros pegados al final de un renglón de texto. Solo se limpia en las
# páginas donde hay muchos renglones así (la marca está presente).
_FRAGMENTO_RE = re.compile(r"(?:[A-Za-zÁÉÍÓÚáéíóúñ0-9()]{1,3})(?: [A-Za-zÁÉÍÓÚáéíóúñ0-9()]{1,3})*")
_FRAGMENTOS_COLA_RE = re.compile(
    r"(?:\s+(?:d e|0 7 e s|1 5|2 0|dV|ie|rn|ju|io|ió|e c|c c|IA|IO|IC|[DRFL]))+$")
_FRAGMENTOS_MEDIO_RE = re.compile(r"\s(?:d e|0 7 e s)(?=\s)")


def _es_fragmento_marca(s: str) -> bool:
    return bool(s) and len(s) <= 8 and _FRAGMENTO_RE.fullmatch(s) is not None \
        and not re.fullmatch(r"[IVX]+|\d{2,}(?: \d+)*|\d(?: \d+)*(?: \d{2,})(?: \d+)*|[ivx]+", s)


# Definición de una variable tras una fórmula ('i : Cuota prevista…'): el
# renglón suelto de arriba ('t') es la letra del símbolo t_i, no marca de agua.
_DEFINICION_VARIABLE_RE = re.compile(r"^[\w*,]{1,3}(?: [\w*,]{1,3})? ?: \S")


def _quitar_marca_girada(page_text: str) -> str:
    lineas = page_text.splitlines()
    if sum(_es_fragmento_marca(ln.strip()) for ln in lineas) < 8:
        return page_text
    # Una tabla de cuotas con encabezados girados ('$' sueltos en renglones
    # propios) también deja renglones cortos: ahí son datos, no marca de agua.
    if sum(ln.strip() == "$" for ln in lineas) >= 2:
        return page_text
    salida = []
    for i, ln in enumerate(lineas):
        if _es_fragmento_marca(ln.strip()):
            siguiente = lineas[i + 1].strip() if i + 1 < len(lineas) else ""
            if not _DEFINICION_VARIABLE_RE.match(siguiente):
                continue
        if len(ln.strip()) > 12:
            ln = _FRAGMENTOS_COLA_RE.sub("", _FRAGMENTOS_MEDIO_RE.sub("", ln))
        salida.append(ln)
    return "\n".join(salida)


def _quitar_encabezados(page_text: str, titulos: tuple[str, ...],
                        prefijos: tuple[str, ...] = HEADER_PREFIXES) -> str:
    fuera = tuple(t.strip() for t in titulos)
    lineas = []
    vistas = 0
    for line in page_text.splitlines():
        s = line.strip()
        vistas += bool(s)
        if (_es_membrete(s, prefijos, vistas <= RENGLONES_DE_MEMBRETE)
                or PAGE_FOOTER_RE.match(s) or s in fuera):
            continue
        lineas.append(line)
    return "\n".join(lineas)


# El membrete de la Cámara va en los primeros renglones de cada página. Más
# abajo, un renglón que empieza igual es texto de la ley ('…a través de la' /
# 'Secretaría General de Servicios Administrativos.', Reglamento del Senado),
# salvo que sea el membrete completo (un PDF con dos páginas por hoja).
RENGLONES_DE_MEMBRETE = 6
_MEMBRETE_COMPLETO_RE = re.compile(
    r"CÁMARA DE DIPUTADOS\b|Secretaría General(?:\s+Secretaría de Servicios Parlamentarios.*)?$"
    r"|Secretaría de Servicios Parlamentarios\b")


# En el membrete, a 'Secretaría General' no le sigue nada o le sigue otro
# nombre propio. Seguida de minúscula, con o sin coma, es una frase de la ley
# que cayó en el primer renglón de la página ('Secretaría General de Gobierno
# o cualquier otra oficina…', CNPCF 810; 'Secretaría General, de las
# Secretarías de Servicios Parlamentarios y de Servicios', LOCG 38).
_FRASE_TRAS_SECRETARIA_RE = re.compile(r"Secretaría General,?\s+[a-záéíóúñ]")


def _es_membrete(s: str, prefijos: tuple[str, ...], arriba: bool) -> bool:
    if not prefijos or not s.startswith(prefijos):
        return False
    if _MEMBRETE_COMPLETO_RE.match(s):
        return True
    return arriba and not _FRASE_TRAS_SECRETARIA_RE.match(s)


def _titulo_corrido(paginas: list[str]) -> tuple[str, ...]:
    """Detecta el título que la Cámara repite como encabezado en cada página.

    Es la primera línea no vacía que más se repite entre páginas (saltando la
    portada). Auto-detectarlo evita codificar a mano el encabezado de cada
    documento —y que un título mal escrito fugue al cuerpo de un artículo cuando
    una página corta a media oración.
    """
    primeras = []
    for t in paginas[1:]:
        for ln in t.splitlines():
            if ln.strip():
                primeras.append(ln.strip())
                break
    if not primeras:
        return ()
    comun, n = Counter(primeras).most_common(1)[0]
    umbral = max(min(3, len(paginas) - 1), len(paginas) // 2)   # PDF de 3 páginas: basta con 2
    if n < umbral:
        return ()
    # Un título largo se parte en dos líneas ('… CON RECURSOS' / 'DE PROCEDENCIA
    # ILÍCITA'): la segunda también se repite justo debajo en cada página.
    segundas = []
    for t in paginas[1:]:
        lineas = [ln.strip() for ln in t.splitlines() if ln.strip()]
        if len(lineas) > 1 and lineas[0] == comun:
            segundas.append(lineas[1])
    if segundas:
        segunda, m = Counter(segundas).most_common(1)[0]
        if m >= umbral and not segunda.startswith(HEADER_PREFIXES):
            return (comun, segunda)
    return (comun,)


_NUMERO_PARTIDO_RE = re.compile(r"\d{1,3} \d{1,3}")


def _sin_numero_de_pagina(paginas: list[str], partido: bool = False) -> list[str]:
    """Quita el número de página suelto ('92') al pie o al encabezado de cada
    página, si el PDF lo pone en la mayoría de ellas (varios estatales; la
    Cámara usa 'N de M'). Solo se quita el renglón que coincide con el número
    de esa página, con el mismo desfase que en las demás: un '10' en una tabla
    no lo es.

    Con `partido` (Yucatán, `Rasgo.NUMERO_DE_PAGINA_PARTIDO`), el número de tres
    cifras que el PDF escribe en dos trozos ('10 0', '20 1') cuenta igual: si
    no, en el Código Civil (449 páginas) los números de una o dos cifras no
    llegan a la mitad de las páginas y no se quita ninguno ('15' queda como
    párrafo del artículo 3)."""
    def numero(s: str) -> int | None:
        if re.fullmatch(r"\d{1,4}", s):
            return int(s)
        if partido and _NUMERO_PARTIDO_RE.fullmatch(s):
            return int(s.replace(" ", ""))
        return None

    def extremos(t: str) -> list[tuple[int, int]]:
        lineas = t.split("\n")
        llenas = [k for k, ln in enumerate(lineas) if ln.strip()]
        return [(k, n) for k in {llenas[0], llenas[-1]}
                if (n := numero(lineas[k].strip())) is not None] if llenas else []
    desfases = Counter(n - i for i, t in enumerate(paginas) for _, n in extremos(t))
    if not desfases:
        return paginas
    desfase, veces = desfases.most_common(1)[0]
    if veces < max(3, len(paginas) // 2):
        return paginas
    salida = []
    for i, t in enumerate(paginas):
        lineas = t.split("\n")
        for k, n in extremos(t):
            if n - i == desfase:
                lineas[k] = ""
        salida.append("\n".join(lineas))
    return salida


_PIE_PAGINA_N_DE_M_RE = re.compile(r"Página\s+\d{1,4}\s+de\s+\d{1,4}", re.IGNORECASE)
MIN_RENGLONES_MEMBRETE = 3
FRACCION_MEMBRETE = 0.9


def _sin_membrete_repetido(paginas: list[str]) -> list[str]:
    """Quita el membrete de varios renglones que un PDF estatal repite idéntico
    arriba de casi todas las páginas (título, 'H. CONGRESO DEL ESTADO…',
    'Publicada: P.O. …', 'Reforma: …') y el pie 'Página N de M'. Solo quita el
    bloque contiguo desde el primer renglón, si repite en el 90 % de las páginas
    y tiene al menos tres renglones (el título corrido de uno o dos ya lo
    quita `_quitar_encabezados`): un renglón suelto del texto no lo cumple."""
    if len(paginas) < 5:
        return paginas
    minimo = FRACCION_MEMBRETE * len(paginas)
    listas = [t.split("\n") for t in paginas]
    veces = Counter(ln for lineas in listas for ln in {x.strip() for x in lineas} if ln)
    pies = sum(1 for lineas in listas
               if (l := [x for x in lineas if x.strip()])
               and _PIE_PAGINA_N_DE_M_RE.fullmatch(l[-1].strip()))
    salida = []
    for lineas in listas:
        llenas = [k for k, ln in enumerate(lineas) if ln.strip()]
        n = 0
        while n < len(llenas) and veces[lineas[llenas[n]].strip()] >= minimo:
            n += 1
        quitar = set(llenas[:n]) if n >= MIN_RENGLONES_MEMBRETE else set()
        if llenas and pies >= minimo and _PIE_PAGINA_N_DE_M_RE.fullmatch(lineas[llenas[-1]].strip()):
            quitar.add(llenas[-1])
        salida.append("\n".join(ln for k, ln in enumerate(lineas) if k not in quitar))
    return salida


def perfil_de(doc: Documento) -> Perfil:
    """El perfil con que se lee `doc`: el de su estado (o el propio de la ley, si
    su estado le da uno), o el de las leyes federales."""
    if not doc.medio:
        return FEDERAL
    from ..estatales import perfil_de_ley
    return perfil_de_ley(doc.clave)


# Fila numerada de dos celdas iguales que envuelven en el mismo punto: cada
# renglón trae la misma porción dos veces ('11. A A' / 'B B'). Solo si los dos
# renglones son exactamente dos mitades repetidas.
_FILA_CELDAS_IGUALES_RE = re.compile(
    r"(?m)^(\d{1,3}\.[ \t]+)(\S[^\n]*?)[ \t]+\2[ \t]*\n(?!\d{1,3}\.\s)(\S[^\n]*?)[ \t]+\3[ \t]*$")


def _fila_de_celdas_iguales(texto: str) -> str:
    return _FILA_CELDAS_IGUALES_RE.sub(r"\1\2 \3 \2 \3", texto)


def limpiar_paginas(paginas: list[str], doc: Documento, formulas: bool = False) -> str:
    """Texto completo sin encabezados/pies, a partir del texto crudo por página.
    Con `formulas`, cada fórmula ilegible se sustituye por su marca."""
    fuera = doc.titulos_encabezado + _titulo_corrido(paginas)
    perfil = perfil_de(doc)
    if doc.medio:
        paginas = _sin_numero_de_pagina(_sin_membrete_repetido(paginas),
                                        partido=perfil.lee(Rasgo.NUMERO_DE_PAGINA_PARTIDO))
    # Las leyes estatales no traen el encabezado de la Cámara, y en ellas un
    # renglón que empieza con 'Secretaría General' es texto ('…el apoyo de la /
    # Secretaría General y sus Coordinaciones'). Algunos de sus PDF escriben
    # acentos descompuestos ('i' + acento: 'Artículo'), que el rótulo no reconoce.
    prefijos = () if doc.medio else HEADER_PREFIXES
    if doc.medio:
        paginas = [unicodedata.normalize("NFC", t) for t in paginas]
    limpias = (_quitar_encabezados(_quitar_marca_girada(t), fuera, prefijos) for t in paginas)
    if perfil.lee(Rasgo.ROTULO_ABREVIADO) and doc.notas_previas:
        limpias = (_rotulo_abreviado_completo(t) for t in limpias)
    if doc.notas_en_linea:
        limpias = _notas_aparte(list(limpias), re.compile(doc.notas_en_linea))
    if perfil.lee(Rasgo.NOTA_TRAS_EPIGRAFE) and doc.notas and doc.notas_previas:
        limpias = _nota_tras_epigrafe(list(limpias), re.compile(doc.notas_previas))
    if perfil.lee(Rasgo.ROTULO_SIN_PALABRA_TRAS_NOTA) and doc.notas_previas:
        previas = re.compile(doc.notas_previas)
        limpias = (_rotulo_sin_palabra_tras_nota(t, previas) for t in limpias)
    if perfil.lee(Rasgo.FILA_DE_CELDAS_IGUALES_ENVUELTA):
        limpias = (_fila_de_celdas_iguales(t) for t in limpias)
    # Los pasos de página propios del estado (ver `Perfil.pre_paginas`).
    for paso in perfil.pre_paginas:
        limpias = paso(list(limpias))
    if not formulas:
        return "\n".join(limpias)
    # Se detecta sobre el texto ya unido: una fórmula que cruza el salto de
    # página es una sola y lleva la marca de la página donde empieza.
    lineas, pagina_de = [], []
    for n, t in enumerate(limpias, 1):
        partes = t.split("\n")
        lineas += partes
        pagina_de += [n] * len(partes)
    return sustituir_formulas("\n".join(lineas), pagina_de)


_ROTULO_ART_RE = re.compile(r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d")
# El nombre de un encabezado derogado: 'De las sucesiones. Se deroga.'
_NOMBRE_DEROGADO_RE = re.compile(r"(.*[^.\s])\.\s+Se\s+deroga\.")
# El rótulo de verdad ('Artículo 5.', 'Artículo 5 Bis.', 'Artículo 15 Ter'), no una
# cita al inicio de renglón ('Artículo 169 de este Código.').
_ROTULO_PROPIO_RE = re.compile(
    r"(?:ART[ÍI]CULO|Art[íi]culo)\s+\d+(?:\s*[ºo°])?"
    r"(?:\s+(?:[A-ZÁÉÍÓÚ][\wáéíóú]*|\d+|(?i:bis|ter|qu[aá]ter|quinquies|sexies|septies|octies|nonies|decies)))*"
    r"\s*(?:[.\-:].*)?$")
_EPIGRAFE_FRACCION_RE = re.compile(r"(?:[IVXLCDM]+|\d+|[A-Za-z])\s*[.)\-]")
_FIN_DE_ORACION_ABIERTA_RE = re.compile(
    r"\b(?:de|del|la|las|el|los|lo|en|y|e|o|u|a|al|con|por|para|que|se|su|sus|este|esta)$",
    re.IGNORECASE)
# Un rótulo es una frase nominal corta ('Del Consentimiento', 'De la Unidad de
# Administración de la Suprema Corte de Justicia de la Nación'). Un párrafo al
# que el PDF le dejó caer el punto final es más largo o lleva un verbo en
# futuro, el tiempo en que la ley manda ('se deberá pagar', 'podrá acreditarlo').
EPIGRAFE_MAX_PALABRAS = 16
_VERBO_EN_FUTURO_RE = re.compile(r"\b[a-záéíóúñ]{2,}r(?:á|án)\b")


_ABRE_ENCABEZADO_RE = re.compile(
    r"(?:T[ÍIíi]tulo|T[ÍI]TULO|Cap[íi]tulo|CAP[ÍI]TULO|Secci[óo]n|SECCI[ÓO]N|Libro|LIBRO|Apartado|APARTADO)\s+\S")


# El artículo cuyo texto es solo la marca: 'Artículo 1,335.- (Se deroga).'
_ARTICULO_DEROGADO_RE = re.compile(r"\d\S*\s*\(?\s*Se\s+deroga\s*\)?\.?$", re.IGNORECASE)
_NOTA_DE_DEROGADO_RE = re.compile(r"Art[íi]culo derogado\b", re.IGNORECASE)


def es_prosa(texto: str, rotulos_largos: bool = False) -> bool:
    """¿`texto` (los renglones de un posible rótulo, juntos) es un párrafo? Con
    `rotulos_largos` (una ley donde casi todo artículo lleva su epígrafe, que
    puede ocupar dos renglones) el largo no decide: solo el verbo."""
    return (bool(_VERBO_EN_FUTURO_RE.search(texto))
            or (not rotulos_largos and len(texto.split()) > EPIGRAFE_MAX_PALABRAS))


_ENCABEZADO_SOLO_RE = re.compile(
    r"(?:T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N|LIBRO|PARTE)\s+\S+(?:\s+BIS)?\.?", re.IGNORECASE)


def _nota_tras_epigrafe(paginas: list[str], notas_previas: re.Pattern) -> list[str]:
    """Estatal: '(REFORMADO, P.O. …)' / 'Epígrafe' / 'Artículo N.' (Guanajuato:
    la nota va antes del epígrafe marginal del artículo que anota). Se escribe
    la nota tras el epígrafe, pegada al rótulo, que es donde el articulado
    reconoce la nota de su artículo; el epígrafe, que va al contexto y no al
    cuerpo, no queda entre la nota y el texto. Solo un epígrafe de un renglón
    (con mayúscula inicial, sin puntuación final), y no una nota de párrafo
    derogado, que es del artículo anterior, ni de una denominación."""
    return [_nota_tras_epigrafe_pagina(t, notas_previas) for t in paginas]


# 'Artículo 89 Las autoridades…': el PDF omite el punto del rótulo.
_ROTULO_SIN_PUNTO_RE = re.compile(r"Art[íi]culo\s+\d+\s+[A-ZÁÉÍÓÚ][a-záéíóú]+\s+[a-záéíóú]")


def _es_rotulo_de_articulo(s: str) -> bool:
    return bool(_ROTULO_PROPIO_RE.match(s) or _ROTULO_SIN_PUNTO_RE.match(s))


def _nota_tras_epigrafe_pagina(texto: str, notas_previas: re.Pattern) -> str:
    lineas = texto.split("\n")
    salida: list[str] = []
    i = 0
    while i < len(lineas):
        if (i + 2 < len(lineas) and lineas[i].strip() and notas_previas.match(lineas[i].strip())
                and not _NOTA_ACAPITE_RE.search(lineas[i])
                and not _NOTA_PARRAFO_DEROGADO_RE.match(lineas[i].strip())
                and _es_rotulo_de_articulo(lineas[i + 2].strip())):
            epi = lineas[i + 1].strip()
            anterior = next((x.strip() for x in reversed(salida) if x.strip()), "")
            if (epi[:1].isupper() and not epi.isupper() and len(epi) <= 100
                    and not epi.endswith((".", ";", ":", ",", ")", "-"))
                    and not notas_previas.match(epi) and not _ROTULO_ART_RE.match(epi)
                    and not _EPIGRAFE_FRACCION_RE.match(epi)
                    and not _FIN_DE_ORACION_ABIERTA_RE.search(epi)
                    and not _ENCABEZADO_SOLO_RE.fullmatch(anterior)):
                salida += [lineas[i + 1], lineas[i]]
                i += 2
                continue
        # El epígrafe puede envolver a dos renglones ('Prueba práctica para jueces
        # de partido, … y' / 'gestión, y encargados …'): el segundo sigue en minúscula.
        if (i + 3 < len(lineas) and lineas[i].strip() and notas_previas.match(lineas[i].strip())
                and "DENOMINACI" not in lineas[i].upper()
                and not _NOTA_PARRAFO_DEROGADO_RE.match(lineas[i].strip())
                and _es_rotulo_de_articulo(lineas[i + 3].strip())):
            e1, e2 = lineas[i + 1].strip(), lineas[i + 2].strip()
            anterior = next((x.strip() for x in reversed(salida) if x.strip()), "")
            if (e1[:1].isupper() and not e1.isupper() and e2[:1].islower()
                    and len(e1) + len(e2) <= 200
                    and not e1.endswith((".", ";", ":", ")", "-"))
                    and not e2.endswith((".", ";", ":", ",", ")", "-"))
                    and not notas_previas.match(e1) and not notas_previas.match(e2)
                    and not _ROTULO_ART_RE.match(e1) and not _EPIGRAFE_FRACCION_RE.match(e1)
                    and not _ENCABEZADO_SOLO_RE.fullmatch(anterior)):
                salida += [e1 + " " + e2, lineas[i]]
                i += 3
                continue
        salida.append(lineas[i])
        i += 1
    return "\n".join(salida)


# 'Art. 54.- Para la inscripción…' o 'Art. 134. La cancelación…' (Código Civil
# de Nuevo León): el rótulo abreviado. Se lee como 'Artículo 54.-', igual que el
# encabezado '# Artículo 54.' de su unidad: así la nota previa y el rótulo de la
# propia unidad que le sigue se reconocen como tales (verificar.cobertura).
_ROTULO_ABREVIADO_RE = re.compile(
    r"(?m)^Art(?=\.\s*\d+[º°]?(?:-[A-ZÑ])?(?:\s+[A-Za-z]+(?:\s+[IVX]+)?|\s*\(sic\))?\.-?(?:\s|$))\.?(?P<pegado>(?=\d))?")


# 'ART. 224 BIS.-', 'ARTÌCULO 270 BIS.-' (acento grave) y 'ARTÍCULO161 BIS 2.-': el
# mismo rótulo escrito de otra forma.
_ROTULO_MAYUS_RE = re.compile(
    r"(?m)^(?:ART\.(?=\s*\d+(?:\s+[A-Za-z]+(?:\s+\d+)?)?\s*\.-|\s*\d+\.\s+\((?:DEROGAD|Derogad))|ART[ÌÍ]CULO(?=\d))\s*(?=\d)")
_ROTULO_GRAVE_RE = re.compile(r"(?m)^ART[Ìí]CULO(?=\s)")


# 'ARTÍCULO 79 BlS. - …': la 'I' de 'BIS' escrita como ele minúscula.
_ROTULO_BIS_ELE_RE = re.compile(r"(?m)^((?:ART[ÍI]CULO|Art[íi]culo)\s+\d+\s+B)l(S\b)")


# Veracruz (`Rasgo.ROTULO_SIN_PALABRA_TRAS_NOTA`): el rótulo del artículo con
# letra que el PDF deja sin la palabra 'ARTICULO', solo en su renglón, justo tras
# su nota previa y antes de su texto ('(REFORMADO, G.O. 29 DE JULIO DE 2013)' /
# '339-A' / 'El procedimiento se suspenderá:', Código de Procedimientos
# Civiles). Es el rótulo del artículo 339-A y se lee completo, como el
# abreviado; sin la palabra, el artículo (con el título y el capítulo que lo
# preceden) quedaba dentro del anterior.
_ROTULO_SIN_PALABRA_RE = re.compile(r"[ \t]*(\d+-[A-Z])[ \t]*")
_ABRE_TEXTO_RE = re.compile(r"[ \t]*[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\s")


def _rotulo_sin_palabra_tras_nota(texto: str, notas_previas: re.Pattern) -> str:
    lineas = texto.split("\n")
    for i in range(1, len(lineas) - 1):
        m = _ROTULO_SIN_PALABRA_RE.fullmatch(lineas[i])
        if (m and notas_previas.match(lineas[i - 1].strip())
                and _ABRE_TEXTO_RE.match(lineas[i + 1])):
            lineas[i] = f"ARTICULO {m.group(1)}"
    return "\n".join(lineas)


def _rotulo_abreviado_completo(texto: str) -> str:
    texto = _ROTULO_BIS_ELE_RE.sub(r"\g<1>I\2", texto)
    texto = _ROTULO_GRAVE_RE.sub("ARTÍCULO", texto)
    texto = _ROTULO_MAYUS_RE.sub("ARTÍCULO ", texto)
    # 'Art.146.': el PDF pega el número al punto; el rótulo lleva su espacio.
    return _ROTULO_ABREVIADO_RE.sub(
        lambda m: "Artículo" + (" " if m.group("pegado") is not None else ""), texto)


# '(REFORMADA SU DENOMINACION, …)' / '(REFORMADO SU ACÁPITE, …)': anotan el
# nombre del encabezado (o el epígrafe), no al artículo que sigue.
_NOTA_ACAPITE_RE = re.compile(r"DENOMINACI|SU\s+AC[ÁA]PITE", re.IGNORECASE)
_ROTULO_DEROGADO_RE = re.compile(r"(?:^|\n)[ \t]*((?:[IVXLCDM]+\.|[a-zñ]{1,2}\)))$")
_COLA_DEROGADO_RE = re.compile(r"([;.]?)[ \t]*(?=\n|$)")
_NOTA_DEROGADA_RE = re.compile(r"\(\s*DEROGAD[OA]S?\b[^()]*\)$")
_NOTA_REFORMADA_VACIA_RE = re.compile(r"\(\s*(?:REFORMAD|ADICIONAD)[OA]\s*,[^()]*\)$")
_FRACCION_SIGUE_RE = re.compile(r"[ \t]*(?:[IVXLCDM]+\.|[a-zñ]{1,2}\))\s")


def _notas_aparte(paginas: list[str], nota: re.Pattern) -> list[str]:
    """Cada nota a renglón seguido en su propio renglón, sin el salto que la
    partía. Una nota que cruza el salto de página (arranca en los últimos renglones
    de una y sigue en los primeros de la siguiente) se junta en la primera."""
    salida = []
    recorte = 0   # lo que la nota partida de la página anterior se llevó de esta
    for i, texto in enumerate(paginas):
        texto = texto[recorte:].removeprefix("\n") if recorte else texto
        recorte = 0
        # Una nota entre paréntesis que arranca al final de la página y sigue en
        # los primeros renglones de la siguiente se busca sobre ambas.
        sigue = "\n".join(paginas[i + 1].split("\n")[:3]) if i + 1 < len(paginas) else ""
        partes, previo = [], 0
        for m in nota.finditer(texto + "\n" + sigue if sigue else texto):
            if m.start() >= len(texto):
                break
            if m.end() > len(texto):
                # La nota cruza el salto de página: queda completa en esta y la
                # siguiente pierde su resto (si la unión no es una nota entera
                # que cierra en esos renglones, no se toca).
                recorte = m.end() - len(texto) - 1
                texto = texto + "\n" + sigue[:recorte]
            antes = texto[previo:m.start()].rstrip(" \t")
            # 'XII. (DEROGADA, P.O. …);' / 'i) (DEROGADO, …);': la fracción o el
            # inciso derogado es un solo renglón del PDF, con su rótulo delante y
            # su ';' detrás; no se parte en rótulo, nota y ';'.
            rotulo = _ROTULO_DEROGADO_RE.search(antes)
            cola = _COLA_DEROGADO_RE.match(texto, m.end())
            if rotulo and cola and (
                    _NOTA_DEROGADA_RE.match(m.group(0))
                    # 'VIII. (REFORMADA, P.O. …)' sin texto (el PDF no lo trae): la
                    # fracción siguiente va justo después.
                    or (_NOTA_REFORMADA_VACIA_RE.match(m.group(0))
                        and _FRACCION_SIGUE_RE.match(texto, cola.end() + 1))):
                partes.append(antes[:rotulo.start(1)])
                partes.append(rotulo.group(1) + " " + re.sub(
                    r"\s*\n\s*", " ", m.group(0)) + cola.group(1) + "\n")
                previo = cola.end()
                continue
            # '…o de particulares;' / 'y (Ref. …)': la conjunción que cierra la
            # fracción viene en el renglón de la nota; es del texto anterior.
            antes = re.sub(r"(?<=\S)\n(y|o|e|u|y/o)$", r" \1", antes)
            partes.append(antes + ("\n" if antes and not antes.endswith("\n") else ""))
            # Una fecha partida en su guion ('1-' / 'IX-17') se une sin espacio.
            partes.append(re.sub(r"\s*\n\s*", " ", re.sub(r"(?<=\d-)\s*\n\s*|\s*\n\s*(?=-)", "", m.group(0))))
            previo = m.end()
            # Un dígito suelto pegado a la nota y al fin de renglón ('…19-VIII-24)9')
            # es una marca del PDF, no texto.
            pegado = re.match(r"\d{1,2}(?=\n|$)", texto[previo:])
            if pegado:
                previo += pegado.end()
            if previo < len(texto) and texto[previo] != "\n":
                partes.append("\n")
                previo += len(texto[previo:]) - len(texto[previo:].lstrip(" \t"))
        salida.append("".join(partes) + texto[previo:])
    return salida


def texto_limpio(pdf_path: str, doc: Documento) -> str:
    """Texto que segmenta el parser: sin encabezados/pies y con las fórmulas
    ilegibles ya sustituidas por su marca."""
    with pdfplumber.open(pdf_path) as pdf:
        paginas = ([page.extract_text() or "" for page in pdf.pages] if doc.medio
                   else tablas.textos(pdf))
    return limpiar_paginas(paginas, doc, formulas=True)


# Cortes de párrafo por la geometría del PDF (leyes estatales). En texto plano
# un renglón justificado que termina en punto ('…a juicio de la autoridad
# judicial;' / 'si la reincidencia fuere…') no se distingue del final de un
# párrafo, ni el final de un párrafo sin punto ('…la normatividad
# correspondiente' / 'El o la titular…') de un renglón que sigue. En el PDF sí:
# entre párrafos hay más espacio que entre renglones, y un renglón que no es el
# último de su párrafo no deja sitio para la primera palabra del siguiente
# (justificado llega al margen; sin justificar, se queda antes, pero sin sitio).
_MIN_RENGLONES_MARGEN = 5
_INTERLINEADO_NORMAL = 1.3     # × el interlineado: renglones del mismo párrafo
_MIN_FRECUENCIA_INTERLINEADO = 0.25   # del paso más común, para contar como interlineado
_MIN_PARTE_RENGLON = 12        # caracteres de una parte de renglón para ubicarla
_INTERLINEADO_PARRAFO = 1.5    # × el interlineado: espacio entre párrafos
# Un renglón que acabó con sitio de sobra y sin más espacio que el normal cierra
# su párrafo solo si cierra también la oración o el inciso ('…; y', '…; o') y
# el siguiente no sigue en minúscula: si no, es un salto forzado a media oración
# ('…a través de la Dirección' / 'General del Registro Civil.') y se decide
# como siempre, por el texto.
_CIERRA_RE = re.compile(r"(?:[.:;)]|[;,]\s+[yoeu])$")
# Oaxaca (`Rasgo.GUION_COMO_PUNTO_FINAL`): una palabra entera seguida de un
# guion en vez del punto final ('…jurisdicciones territoriales-').
_GUION_COMO_PUNTO_RE = re.compile(r"\s[a-záéíóúüñ]{4,}-$")
_ACABA_EN_PARTICULA_RE = re.compile(r"\b(?:de|del|la|las|el|los|lo|al|en|con|por|para|un|una|su|sus|que|sobre)$")
_ACABA_EN_CONJUNCION_RE = re.compile(r"\b[ou]$")
_FRACCION_ROMANA_RE = re.compile(r"^[IVX]{1,5}\.\s+[A-ZÁÉÍÓÚÑ]")
_FIN_DE_FRACCION_RE = re.compile(r";(?:\s+[yoeu])?$")
_INCISO_MAYUSCULA_RE = re.compile(r"^[A-Z]\)\s+\S")
_FIN_DE_FRACCION_CON_COMA_RE = re.compile(r";\s+[yoeu],$")
_FRACCION_GUION_RE = re.compile(r"^[IVXL]{1,6}\.-\s*[A-ZÁÉÍÓÚÑ]")
_FIN_CON_COMA_Y_RE = re.compile(r"[a-záéíóúüñ)],\s+y$")
_NUMERAL_DE_FRACCION_RE = re.compile(r"^([IVXL]{1,6})(\.-?)\s*[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]")
_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50}


def _de_romano(s: str) -> int:
    total = 0
    for k, c in enumerate(s):
        v = _ROMANOS[c]
        total += -v if k + 1 < len(s) and _ROMANOS[s[k + 1]] > v else v
    return total


def _fraccion_consecutiva(crudos: list, a: int, siguiente: str, atras: int = 12) -> bool:
    """¿`siguiente` abre con la numeral romana que sigue a la de la fracción que
    abre unos renglones antes del renglón `a` (inclusive), con el mismo
    separador, sin otra numeral entre ambas? El renglón `a` no acaba en una
    palabra que pida la siguiente ('…de la fracción' / 'V. …' es una cita)."""
    m = _NUMERAL_DE_FRACCION_RE.match(siguiente)
    texto_a = crudos[a][2]["texto"]
    if not m or _ACABA_EN_PARTICULA_RE.search(texto_a) or re.search(
            r"\b(?:fracci[óo]n|fracciones|y|e|o|u|a)$", texto_a, re.IGNORECASE):
        return False
    n = _de_romano(m.group(1))
    for k in range(a, max(a - atras, -1), -1):
        previa = _NUMERAL_DE_FRACCION_RE.match(crudos[k][2]["texto"])
        if previa:
            return previa.group(2) == m.group(2) and _de_romano(previa.group(1)) == n - 1
    return False
_FIN_DE_PENULTIMA_FRACCION_RE = re.compile(r";\s*(?:y|o|e|u),?$")
_ABRE_ORACION_CAPITAL_RE = re.compile(r"^[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]+,?\s+[a-záéíóúüñ]")


def _ultima_fraccion_cerrada(crudos: list, a: int, siguiente: str, atras: int = 6) -> bool:
    """¿El renglón `a` cierra con punto la última fracción de una lista (la que
    abre unos renglones antes, tras una que cierra con '; y,'), y `siguiente`
    abre una oración que no es fracción?"""
    if not re.search(r"[a-záéíóúüñ]\.$", crudos[a][2]["texto"]):
        return False
    if not _ABRE_ORACION_CAPITAL_RE.match(siguiente) or _ABRE_ESTRUCTURA_RE.match(siguiente):
        return False
    for k in range(a, max(a - atras, 0), -1):
        texto = crudos[k][2]["texto"]
        if k < a and re.search(r"[.;:]$", texto):
            return False
        if _NUMERAL_DE_FRACCION_RE.match(texto):
            return bool(_FIN_DE_PENULTIMA_FRACCION_RE.search(crudos[k - 1][2]["texto"]))
    return False


_INCISO_DE_LETRA_CON_PUNTO_RE = re.compile(r"^[a-zñ]\.\s+[A-ZÁÉÍÓÚÑ]")
_FRACCION_O_INCISO_RE = re.compile(r"^(?:[IVXL]{1,6}\.|[a-zñ]\))\s+[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]")
# Renglón de una lista numerada a varias columnas ('1.- Abalá 28.- Dzilam de
# 54.- Muxupip 81.- Tekom'): al menos tres entradas 'N.- Nombre' en el renglón.
_ENTRADA_DE_LISTA_RE = re.compile(r"(?:^|\s)\d{1,3}\.-\s+[A-ZÁÉÍÓÚÑ]")


# Michoacán (`Rasgo.ENTRADA_NOMBRE_Y_CABECERA_AL_PIE`): un renglón entero con
# una entrada 'Nombre; Cabecera' (cada parte de una a seis palabras con
# mayúscula inicial, sin más puntuación).
_NOMBRE_PROPIO = r"[A-ZÁÉÍÓÚÑ][A-Za-záéíóúüñÁÉÍÓÚÑ]*(?:\s+[A-Za-záéíóúüñÁÉÍÓÚÑ0-9]+){0,5}"
_ENTRADA_NOMBRE_Y_CABECERA_RE = re.compile(rf"^{_NOMBRE_PROPIO};\s{_NOMBRE_PROPIO}$")


def _renglon_de_lista_en_columnas(texto: str) -> bool:
    return len(_ENTRADA_DE_LISTA_RE.findall(texto)) >= 3
_ABRE_ESTRUCTURA_RE = re.compile(
    r"(?i:art[íi]culo|transitorios?|cap[íi]tulo|t[íi]tulo|secci[óo]n|libro|nota)\b")
_FRACCION_ENTRE_CORCHETES_RE = re.compile(r"^\[[IVXL]{1,6}\.-?\s*[A-ZÁÉÍÓÚÑ]")
_FRACCION_DEROGADA_SIN_PUNTO_RE = re.compile(r"[IVXL]{1,6}\.\s*(?:DEROGAD[OA]|Derogad[oa])")
_SIGLA_ENTRE_PARENTESIS_RE = re.compile(r"\([A-ZÁÉÍÓÚÑ]{2,8}\)")
_ABRE_PARRAFO_RE = re.compile(r"^(?:[^a-záéíóúüñ]|[a-zñ]{1,4}[.)]\s)")   # o un inciso: 'd. ', 'ii) '


# Veracruz (`Rasgo.PARRAFO_SIN_PUNTO_AL_PIE`): el párrafo que acaba al pie de la
# página sin su punto, en un renglón corto ('…ni de inversión' / 'prioritaria'),
# y el siguiente que abre la página con un artículo o una palabra que abre
# oración ('El Municipio y las entidades podrán…', Código Hacendario Municipal,
# art. 422). Dentro de la página los separa el espacio entre párrafos; en el
# salto de página no hay espacio que medir.
_PALABRA_FINAL_MINUSCULA_RE = re.compile(r"(?:^|\s)[a-záéíóúüñ]{3,}$")
_ABRE_ORACION_RE = re.compile(
    r"(?:El|La|Los|Las|Lo|Cuando|Para|En|Si|Se|Por|Con|Sin|Este|Esta|Estos|Estas|"
    r"Dicho|Dicha|Dichos|Dichas|Tratándose|Asimismo|Además|Todo|Toda|Cada|No)\s+\S")
_MAX_OCUPA_RENGLON_CORTO = 0.5     # del ancho entre el margen izquierdo y el derecho
_HUECO_PARRAFO_CERRADO = 20.0      # puntos libres antes del margen derecho


_ROTULO_EPIGRAFE_RE = re.compile(
    r"^Art[íi]culo\s+\d+\.\s+[A-ZÁÉÍÓÚÑ][^.;:]{8,90}\.$")
# Chiapas (`Rasgo.ROTULO_EPIGRAFE_CON_GUION`): 'Artículo 213.- Impugnación de …'.
_ROTULO_EPIGRAFE_GUION_RE = re.compile(
    r"^Art[íi]culo\s+\d+\.-\s*[A-ZÁÉÍÓÚÑ][^.;:]{8,90}\.$")
# Chiapas (`Rasgo.CITA_PARTIDA_EN_NUMERAL`): '…el artículo 45, fracción' / 'LXIV de
# esta Ley…'.
_ACABA_EN_CITA_RE = re.compile(r"\b(?:fracci[óo]n|fracciones)$", re.IGNORECASE)
_NUMERAL_CITADO_RE = re.compile(r"[IVXL]{1,7}\s+(?:de|del|y|e|o|u|a|al)\s")


def _renglones_con_geometria(pdf) -> list[list[dict]]:
    """Por página, sus renglones con texto y posición, en el mismo orden y con
    el mismo texto que `extract_text`. Una página donde no coinciden queda sin
    renglones (sin geometría: su corte lo decide el texto, como siempre)."""
    paginas, margenes = [], []
    for page in pdf.pages:
        lineas = page.extract_text_lines()
        texto = page.extract_text() or ""
        if [ln["text"] for ln in lineas] != texto.split("\n"):
            lineas = []
        # El margen derecho es donde acaban los renglones justificados: el
        # final más común de la página, o del documento si la página tiene pocos.
        margenes.append(Counter(round(ln["x1"]) for ln in lineas if ln["x1"] > page.width * 0.6))
        paginas.append([{"texto": unicodedata.normalize("NFC", ln["text"]).strip(),
                         "top": ln["top"], "x0": ln["x0"], "x1": ln["x1"],
                         "palabra": _ancho_primera_palabra(ln["chars"])} for ln in lineas])
    total = sum(margenes, Counter())
    general = total.most_common(1)[0][0] if total else None
    for renglones, m in zip(paginas, margenes):
        (propio, veces), = m.most_common(1) or [(None, 0)]
        for r in renglones:
            r["margen"] = propio if veces >= _MIN_RENGLONES_MARGEN else general
    # Documento justificado: casi todo renglón largo llega al margen.
    largos = [r for renglones in paginas for r in renglones
              if r["margen"] and r["x1"] > 0.6 * r["margen"]]
    justificada = len(largos) >= _MIN_RENGLONES_MARGEN and sum(
        r["x1"] >= r["margen"] - 1.5 for r in largos) >= 0.5 * len(largos)
    for renglones in paginas:
        for r in renglones:
            r["justificada"] = justificada
    return paginas


def _ancho_primera_palabra(chars: list[dict]) -> float | None:
    """Lo que ocuparía la primera palabra del renglón al final del anterior,
    con el espacio que la separa (un cuarto del cuerpo de la letra)."""
    visibles = [c for c in chars if c["text"].strip()]
    if not visibles:
        return None
    fin = visibles[0]
    for c in visibles[1:]:
        if c["x0"] - fin["x1"] > 1.0 or c["top"] > fin["bottom"]:
            break
        fin = c
    return fin["x1"] - visibles[0]["x0"] + 0.25 * visibles[0]["size"]


_MIN_RENGLON_RESINCRONIZA = 40
_SANGRIA_PARRAFO = 15            # pt de sangría que abren un párrafo
_VENTANA_RESINCRONIZA = 400
_SANGRIA_PEF = 10                # pt sobre el margen izquierdo: abre párrafo (PEF);
_SANGRIA_PEF_MAX = 20            # más allá es texto centrado (encabezados)
_ROTULO_ABREV_CLAVE_RE = re.compile(r"^Art(?:[íi]culo|\.)\s*(?=\d)")


def _clave_renglon(texto: str) -> str:
    """El renglón con su rótulo en una sola forma ('Art. 14.-' y 'Artículo
    14.-' son el mismo renglón: el texto limpio lee el abreviado completo)."""
    return _ROTULO_ABREV_CLAVE_RE.sub("Artículo ", texto)


def _sin_sitio(a: dict, b: dict) -> bool | None:
    """¿El renglón `a` acabó porque la primera palabra de `b` no cabía?"""
    if a["margen"] is None or b["palabra"] is None:
        return None
    return a["margen"] - a["x1"] < b["palabra"]


def _interlineado(paginas: list[list[dict]]) -> float | None:
    """El paso entre renglones del mismo párrafo: el menor paso frecuente entre
    renglones seguidos. Si casi todo el texto son párrafos de un renglón, el paso
    más común es el de párrafo a párrafo (el doble) y no el interlineado."""
    pasos = Counter(round(b["top"] - a["top"]) for p in paginas for a, b in zip(p, p[1:])
                    if b["top"] > a["top"])
    if not pasos:
        return None
    mayor = pasos.most_common(1)[0][1]
    return float(min(paso for paso, veces in pasos.items()
                     if veces >= _MIN_FRECUENCIA_INTERLINEADO * mayor))


def cortes_geometricos(paginas: list[list[dict]], texto: str,
                       paso: float | None = None,
                       perfil: Perfil | None = None,
                       sangria_abre: bool = False) -> dict[tuple[str, str], bool]:
    """(renglón, renglón siguiente) del texto limpio → True si el PDF abre ahí
    un párrafo, False si el primero sigue en el segundo. Solo los pares que la
    geometría decide; un par que aparece dos veces con decisiones distintas se
    descarta. Cada renglón del texto se busca, en orden, entre los renglones de
    las páginas (los encabezados y pies quitados no tienen pareja). `paso`, si
    se da, es el interlineado; si no, se mide en todas las páginas.

    `sangria_abre` (el Presupuesto de Egresos, ver `usa_cortes_geometricos`):
    todo párrafo abre con sangría y los demás renglones van al margen
    izquierdo. El interlineado cambia de una página a otra (11 o 12.3 puntos) y
    el espacio entre párrafos (14 a 17) no siempre llega a 1.5 veces el menor,
    ni siquiera a 1.3: un renglón con la sangría abre párrafo ('…eficacia de
    los recursos públicos, y' / 'ñ) Se promoverá…'; '…en el Anexo 6.E, de
    este Decreto.' / 'Las previsiones necesarias…')."""
    paso = paso or _interlineado(paginas)
    if not paso:
        return {}
    izquierdo = None
    if sangria_abre:
        inicios = Counter(round(r["x0"]) for p in paginas for r in p)
        izquierdo = inicios.most_common(1)[0][0] if inicios else None
    lee = perfil.lee if perfil is not None else (lambda _rasgo: False)
    crudos = [(n, k, r) for n, p in enumerate(paginas) for k, r in enumerate(p)]
    claves = [_clave_renglon(r["texto"]) for _, _, r in crudos]
    lineas = [ln.strip() for ln in texto.split("\n")]
    ubicados: list[int | None] = []
    resincronizados: set[int] = set()
    j = 0
    for s in lineas:
        hallado = None
        sigue_en_renglon = False
        # Una nota entre paréntesis se repite idéntica por todo el texto: ubicarla
        # arrastraría la búsqueda hasta otra copia más adelante.
        if s and (not (s.startswith("(") and s.endswith(")"))
                  # Oaxaca (`Rasgo.SIGLA_ENTRE_PARENTESIS_SE_UBICA`): '(UMA)'.
                  or (lee(Rasgo.SIGLA_ENTRE_PARENTESIS_SE_UBICA) and _SIGLA_ENTRE_PARENTESIS_RE.fullmatch(s))):
            clave_s = _clave_renglon(s)
            for m in range(j, min(j + 8, len(crudos))):
                crudo = crudos[m][2]["texto"]
                clave = claves[m]
                if (crudo == s or clave == clave_s
                        or (len(s) >= _MIN_PARTE_RENGLON and crudo.endswith(" " + s))):
                    hallado = m
                    break
                # El texto limpio separa a veces del final del renglón su nota
                # ('…desplazamiento;' / '(Adición P. O. No. 38, 11-V-18)'): la
                # primera parte ubica el renglón, y la nota queda en el mismo.
                if len(s) >= _MIN_PARTE_RENGLON and (crudo.startswith(s + " ")
                                                     or clave.startswith(clave_s + " ")):
                    hallado, sigue_en_renglon = m, True
                    break
            # Tras una racha de renglones que el texto limpio no conserva (cien
            # artículos derogados seguidos en una sola nota), la búsqueda corta
            # se perdería para el resto del texto: un renglón largo y entero se
            # busca más adelante.
            if hallado is None and len(s) >= _MIN_RENGLON_RESINCRONIZA:
                for m in range(j + 8, min(j + _VENTANA_RESINCRONIZA, len(crudos))):
                    if claves[m] == clave_s:
                        hallado = m
                        resincronizados.add(m)
                        break
        if hallado is not None:
            j = hallado if sigue_en_renglon else hallado + 1
        ubicados.append(hallado)

    def decide(a: int, b: int) -> bool | None:
        (pa, ka, ra), (pb, kb, rb) = crudos[a], crudos[b]
        if pa == pb:
            if kb != ka + 1:
                return None
            salto = rb["top"] - ra["top"]
            # Puebla (`Rasgo.INCISO_DE_LETRA_TRAS_CIERRE`): 'a. …; o' / 'b. Por…'.
            if (lee(Rasgo.INCISO_DE_LETRA_TRAS_CIERRE) and salto > 0
                    and _CIERRA_RE.search(ra["texto"])
                    and _INCISO_DE_LETRA_CON_PUNTO_RE.match(rb["texto"])):
                return True
            # Chiapas (`Rasgo.SALTO_FORZADO_A_MEDIA_ORACION`): '…que la haya
            # compartido' / 'puede decidir…', con el espacio de un párrafo.
            if (lee(Rasgo.SALTO_FORZADO_A_MEDIA_ORACION)
                    and _INTERLINEADO_PARRAFO * paso <= salto < 2 * paso
                    and re.search(r"(?:^|\s)[a-záéíóúüñ]{2,}$", ra["texto"])
                    and re.match(r"[a-záéíóúüñ]{2,}\s", rb["texto"])):
                return False
            # El Presupuesto (`sangria_abre`): el renglón con la sangría de
            # párrafo abre uno, haya o no más espacio que entre renglones.
            if (izquierdo is not None and salto > 0
                    and _SANGRIA_PEF <= rb["x0"] - izquierdo <= _SANGRIA_PEF_MAX
                    and ra["x0"] - izquierdo > -2
                    and not _ACABA_EN_PARTICULA_RE.search(ra["texto"])):
                return True
            if salto >= _INTERLINEADO_PARRAFO * paso:
                # Una fórmula en imagen dentro del renglón (el símbolo de una
                # variable) lo agranda: el renglón que llega al margen sin cerrar
                # la oración y sigue en minúscula es el mismo párrafo.
                if (ra.get("justificada") and _sin_sitio(ra, rb)
                        and not _CIERRA_RE.search(ra["texto"])
                        and (re.match(r"[a-záéíóúüñ]{2,}\s", rb["texto"])
                             # Puebla (`Rasgo.SIGUE_CON_PALABRA_DE_UNA_LETRA`):
                             # también si sigue con 'a', 'y', 'o', 'e' o 'u' ('…a
                             # los que se destine' / 'a los internos…').
                             or (lee(Rasgo.SIGUE_CON_PALABRA_DE_UNA_LETRA)
                                 and re.match(r"[aeouy]\s+[a-záéíóúüñ]{2,}", rb["texto"])))
                        and not re.match(r"[a-zñ]{1,4}[.)]\s", rb["texto"])
                        and salto < 2 * paso):
                    return False
                if (lee(Rasgo.CITA_PARTIDA_EN_NUMERAL) and _ACABA_EN_CITA_RE.search(ra["texto"])
                        and _NUMERAL_CITADO_RE.match(rb["texto"])):
                    return False
                # Un renglón que acaba en una palabra que no puede cerrar un
                # párrafo ('…del Poder Ejecutivo del') sigue en el siguiente aunque
                # el PDF deje entre ambos el espacio de un párrafo.
                # (salvo si lo que sigue es una fracción: 'integrado por' / 'I. La…').
                if (_ACABA_EN_PARTICULA_RE.search(ra["texto"])
                        and not _CIERRA_RE.search(ra["texto"])
                        and not _FRACCION_ROMANA_RE.match(rb["texto"])):
                    return False
                # Igual con la conjunción 'o'/'u' ('…unidades privativas o' /
                # 'que pertenezcan…'), si lo que sigue abre en minúscula.
                if (_ACABA_EN_CONJUNCION_RE.search(ra["texto"])
                        and not _CIERRA_RE.search(ra["texto"])
                        and len(ra["texto"].split()) >= 3
                        and re.match(r"[a-záéíóúüñ]", rb["texto"])
                        and not re.match(r"[a-zñ]{1,4}[.)]\s", rb["texto"])):
                    return False
                return True
            # Oaxaca (`Rasgo.GUION_COMO_PUNTO_FINAL`): '…en sus jurisdicciones
            # territoriales-' / 'En los municipios que se rigen…', con más espacio
            # que entre renglones y el renglón muy antes del margen.
            if (lee(Rasgo.GUION_COMO_PUNTO_FINAL)
                    and _INTERLINEADO_NORMAL * paso < salto < _INTERLINEADO_PARRAFO * paso
                    and _GUION_COMO_PUNTO_RE.search(ra["texto"])
                    and ra.get("margen") and ra.get("x0") is not None
                    and ra["x1"] - ra["x0"] < 0.75 * (ra["margen"] - ra["x0"])
                    and re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]*\s+[a-záéíóúüñ]", rb["texto"])):
                return True
            if salto <= 0 or salto > _INTERLINEADO_NORMAL * paso:
                return None
            # Yucatán (`Rasgo.PARRAFO_SOLO_CON_ESPACIO`): un párrafo nuevo deja
            # el espacio de un párrafo antes; sin él, el renglón que acaba antes
            # del margen con una oración cerrada ('…de acuerdo a la Ley General
            # de Salud.' / 'En el último supuesto…') sigue en el siguiente, que
            # empieza en el mismo margen y no es fracción, inciso ni rótulo.
            if (lee(Rasgo.PARRAFO_SOLO_CON_ESPACIO)
                    and ra.get("x0") is not None and rb.get("x0") is not None
                    and abs(rb["x0"] - ra["x0"]) < 2
                    and re.search(r"[a-záéíóúüñ)]\.$", ra["texto"])
                    and re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]+\s+[a-záéíóúüñ]", rb["texto"])
                    and not _ABRE_ESTRUCTURA_RE.match(rb["texto"])):
                return False
        elif pb != pa + 1:
            return None
        # Rótulo con su epígrafe de una oración ('Artículo 53. De las sanciones por
        # faltas.') que cierra antes del margen en una página justificada: un
        # renglón que sigue habría llegado al margen. La palabra siguiente solo
        # parece no caber si el epígrafe queda a menos de una palabra del margen.
        if (ra.get("justificada") and ra["margen"] and ra["x1"] < ra["margen"] - 3
                and _ROTULO_EPIGRAFE_RE.match(ra["texto"]) and _ABRE_PARRAFO_RE.match(rb["texto"])):
            return True
        if (lee(Rasgo.ROTULO_EPIGRAFE_CON_GUION) and ra.get("justificada") and ra["margen"]
                and ra["x1"] < ra["margen"] - 3
                and _ROTULO_EPIGRAFE_GUION_RE.match(ra["texto"])
                and re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]", rb["texto"])):
            return True
        # Una fracción que cierra con '; y' / ';' y llega justo al margen, seguida
        # de la numeral romana de la siguiente ('…fracción VII; y' / 'VI. De…'):
        # la numeral es corta y 'no cabe' solo en apariencia; es otra fracción.
        if _FIN_DE_FRACCION_RE.search(ra["texto"]) and _FRACCION_ROMANA_RE.match(rb["texto"]):
            return True
        # Oaxaca (`Rasgo.FRACCION_GUION_TRAS_CIERRE`): lo mismo con la numeral
        # con guion ('…para reglamentos o normas de carácter municipal; y' /
        # 'IV.- Colaborar en las actividades…', Ley Orgánica Municipal, 27).
        if (lee(Rasgo.FRACCION_GUION_TRAS_CIERRE) and _FIN_DE_FRACCION_RE.search(ra["texto"])
                and _FRACCION_GUION_RE.match(rb["texto"])):
            return True
        # Oaxaca (`Rasgo.FRACCION_DEROGADA_SIN_PUNTO`): 'XXIII. DEROGADA' / 'La
        # dirección de contraloría interna contará…'.
        if (lee(Rasgo.FRACCION_DEROGADA_SIN_PUNTO) and _FRACCION_DEROGADA_SIN_PUNTO_RE.fullmatch(ra["texto"])
                and re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]*\s", rb["texto"])):
            return True
        # Yucatán (`Rasgo.FRACCION_TRAS_CONJUNCION_CON_COMA`): la fracción cierra
        # también con '; o,' ('…del artículo 81 de esta ley; o,' / 'II.- Declare
        # que…'), y la numeral siguiente 'no cabe' solo en apariencia.
        if (lee(Rasgo.FRACCION_TRAS_CONJUNCION_CON_COMA)
                and _FIN_DE_FRACCION_CON_COMA_RE.search(ra["texto"])
                and _FRACCION_GUION_RE.match(rb["texto"])):
            return True
        # Yucatán (`Rasgo.FRACCION_TRAS_COMA_Y`): la penúltima fracción o inciso
        # cierra con ', y' ('…procedimiento de responsabilidad administrativa, y' /
        # 'IV. Que la persona interesada…'; '…en términos de la Ley de la materia, y'
        # / 'k) Las demás análogas…'): la numeral siguiente abre la última.
        # También con guion ('…con el organismo de que se trate, y' / 'IV.- Las
        # personas sentenciadas…').
        if (lee(Rasgo.FRACCION_TRAS_COMA_Y) and _FIN_CON_COMA_Y_RE.search(ra["texto"])
                and (_FRACCION_O_INCISO_RE.match(rb["texto"])
                     or _FRACCION_GUION_RE.match(rb["texto"]))):
            return True
        # Yucatán (`Rasgo.RENGLON_DE_LISTA_EN_COLUMNAS`): la lista de municipios
        # va en cuatro columnas sin bordes; cada renglón del PDF ('9.- Cansahcab
        # 34.- Hocabá 62.- Sacalum 87.- Tetiz' / '10.- Cantamayec 35.- …') es su
        # propio párrafo, también el que sigue el nombre partido de una entrada
        # ('Pueblo 46.- Mama 74.- Tahmek 99.- Uayma').
        # Yucatán (`Rasgo.FRACCION_CONSECUTIVA_SIN_CIERRE`): la fracción cierra
        # sin puntuación ('…para que entre en vigor' / 'V. La posibilidad…') y la
        # numeral que sigue es la siguiente a la de la fracción que abrió unos
        # renglones antes ('IV. El medio en que…'): es otra fracción.
        if (lee(Rasgo.FRACCION_CONSECUTIVA_SIN_CIERRE)
                and _fraccion_consecutiva(crudos, a, rb["texto"])):
            return True
        if (lee(Rasgo.RENGLON_DE_LISTA_EN_COLUMNAS) and pa == pb
                and _renglon_de_lista_en_columnas(ra["texto"])
                and _renglon_de_lista_en_columnas(rb["texto"])):
            return True
        if pb == pa + 1:
            if (lee(Rasgo.PARRAFO_SIN_PUNTO_AL_PIE) and ra["margen"]
                    and ra.get("x0") is not None and rb.get("x0") is not None
                    and abs(rb["x0"] - ra["x0"]) < 2
                    and ra["x1"] - ra["x0"] < _MAX_OCUPA_RENGLON_CORTO * (ra["margen"] - ra["x0"])
                    and _PALABRA_FINAL_MINUSCULA_RE.search(ra["texto"])
                    and not _ACABA_EN_PARTICULA_RE.search(ra["texto"])
                    and not _ACABA_EN_CONJUNCION_RE.search(ra["texto"])
                    and not _ROTULO_ART_RE.match(ra["texto"])
                    and _ABRE_ORACION_RE.match(rb["texto"])):
                return True
            # Chiapas, Ley Orgánica de la Administración Pública
            # (`Rasgo.PARRAFO_CERRADO_AL_PIE_CORTO`): el renglón que cierra su
            # oración al pie de una página justificada y queda muy antes del
            # margen ('…quienes se encargarán de verificarlo.' / 'Asimismo,
            # serán responsables…') es el último de su párrafo: uno que siguiera
            # se habría estirado hasta el margen, aunque la primera palabra de
            # la página siguiente no quepa en el hueco.
            if (lee(Rasgo.PARRAFO_CERRADO_AL_PIE_CORTO) and ra.get("justificada")
                    and ra["margen"] and ra.get("x0") is not None and rb.get("x0") is not None
                    and abs(rb["x0"] - ra["x0"]) < 2
                    and ra["margen"] - ra["x1"] >= _HUECO_PARRAFO_CERRADO
                    and re.search(r"[a-záéíóúüñ]\.$", ra["texto"])
                    and re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]+,?\s+[a-záéíóúüñ]", rb["texto"])):
                return True
            # Michoacán (`Rasgo.ULTIMA_FRACCION_CERRADA_AL_PIE`): la última
            # fracción de la lista (la anterior cierra con '; y,') cierra con
            # punto al pie de la página ('XI. El colectivo… patrimonio
            # cultural.' / 'Los derechos urbanos fundamentales…'): aunque su
            # renglón llegue al margen, la oración de la página siguiente abre
            # otro párrafo.
            if (lee(Rasgo.ULTIMA_FRACCION_CERRADA_AL_PIE)
                    and _ultima_fraccion_cerrada(crudos, a, rb["texto"])):
                return True
            # Michoacán (`Rasgo.ENTRADA_NOMBRE_Y_CABECERA_AL_PIE`): 'Copándaro;
            # Copándaro de Galeana' / 'Cotija; Cotija de la Paz'.
            if (lee(Rasgo.ENTRADA_NOMBRE_Y_CABECERA_AL_PIE)
                    and _ENTRADA_NOMBRE_Y_CABECERA_RE.match(ra["texto"])
                    and _ENTRADA_NOMBRE_Y_CABECERA_RE.match(rb["texto"])):
                return True
            # Yucatán (`Rasgo.SANGRIA_TRAS_SALTO_DE_PAGINA`): el párrafo que abre
            # la página lleva sangría ('…días-multa.' / '      Esta sanción se
            # incrementará…'); un renglón que sigue al de la página anterior
            # empieza en el margen izquierdo.
            if (lee(Rasgo.SANGRIA_TRAS_SALTO_DE_PAGINA)
                    and ra.get("x0") is not None and rb.get("x0") is not None
                    and rb["x0"] - ra["x0"] >= _SANGRIA_PARRAFO
                    and re.search(r"[.:]$", ra["texto"])
                    and re.match(r"[A-ZÁÉÍÓÚÑ¿¡]", rb["texto"])):
                return True
            # Yucatán (`Rasgo.FRACCION_ENTRE_CORCHETES`): la fracción invalidada va
            # entre corchetes ('[VI.- No haber sido sancionado…') y abre su
            # párrafo aunque lo anterior (la nota de la invalidez, '…108/2020')
            # no cierre con punto.
            if (lee(Rasgo.FRACCION_ENTRE_CORCHETES)
                    and _FRACCION_ENTRE_CORCHETES_RE.match(rb["texto"])):
                return True
        sin_sitio = _sin_sitio(ra, rb)
        if sin_sitio is None:
            return None
        if sin_sitio:
            # Un renglón con sangría tras uno que cierra la oración a ancho completo
            # ('…competente.' / '    Tratándose de…') puede abrir un párrafo: el
            # margen no lo dice, y se decide por el texto.
            # (Solo desde el primer renglón que la búsqueda ubicó tras perder el
            # hilo: antes de él ya se decidía así.)
            if ((resincronizados and min(a, b) >= min(resincronizados))
                    and ra.get("x0") is not None and rb.get("x0") is not None
                    and rb["x0"] - ra["x0"] >= _SANGRIA_PARRAFO and _CIERRA_RE.search(ra["texto"])
                    # Oaxaca (`Rasgo.SANGRIA_COLGANTE_DE_FRACCION`): 'I. Seis
                    # días, … realizado.' / '      Cuando el contador…', en la
                    # misma página y con el interlineado normal.
                    and not (lee(Rasgo.SANGRIA_COLGANTE_DE_FRACCION) and pa == pb
                             and _FRACCION_O_INCISO_RE.match(ra["texto"]))):
                return None
            return False
        if _CIERRA_RE.search(ra["texto"]) and _ABRE_PARRAFO_RE.match(rb["texto"]):
            return True
        # Un inciso en mayúscula ('B) El Secretario…') tras un renglón que acabó
        # con sitio de sobra abre su propio párrafo aunque el anterior no cierre.
        if _INCISO_MAYUSCULA_RE.match(rb["texto"]):
            return True
        return None

    cortes: dict[tuple[str, str], bool | None] = {}
    for i in range(len(lineas) - 1):
        a, b = ubicados[i], ubicados[i + 1]
        if a is None or b is None:
            continue
        par = (lineas[i], lineas[i + 1])
        d = decide(a, b)
        cortes[par] = d if cortes.get(par, d) == d else None
    return {par: d for par, d in cortes.items() if d is not None}


def texto_y_cortes(pdf_path: str, doc: Documento) -> tuple[str, dict[tuple[str, str], bool]]:
    """`texto_limpio` y, sobre ese mismo texto, sus `cortes_geometricos`."""
    with pdfplumber.open(pdf_path) as pdf:
        paginas = [page.extract_text() or "" for page in pdf.pages]
        geometria = _renglones_con_geometria(pdf)
    texto = limpiar_paginas(paginas, doc, formulas=True)
    paso = None
    perfil = perfil_de(doc)
    if perfil.lee(Rasgo.INTERLINEADO_DE_LA_LEY):
        paso = _interlineado_de_la_ley(paginas, geometria, texto, perfil)
    return texto, cortes_geometricos(geometria, texto, paso, perfil)


def _interlineado_de_la_ley(paginas: list[str], geometria: list[list[dict]], texto: str,
                            perfil: Perfil) -> float | None:
    """Yucatán (`Rasgo.INTERLINEADO_DE_LA_LEY`): tras los transitorios, el PDF
    compila los decretos de reforma con un interlineado más cerrado (12 puntos
    contra 19 o 21 de la ley) y en un código con muchas reformas son la mayoría
    de los renglones: medido en todo el PDF, el paso de renglón a renglón de la
    ley parecería de párrafo a párrafo. Se mide solo en las páginas que van del
    rótulo del artículo primero al último renglón antes de los transitorios.
    Si no se ubican, None (se mide en todo el PDF, como siempre)."""
    ley = texto
    if perfil.lee(Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1):
        ley = _desde_el_articulo_1(ley, ARTICULO_ESTATAL_RE)
    ley = _solo_articulado(ley, perfil)
    renglones = [ln.strip() for ln in ley.split("\n") if len(ln.strip()) >= 20]
    if not renglones:
        return None
    primero = next((ln for ln in renglones if ARTICULO_ESTATAL_RE.match(ln)), None)
    if primero is None:
        return None
    desde = next((n for n, p in enumerate(paginas) if primero[:40] in p), None)
    if desde is None:
        return None
    hasta = next((n for n in range(desde, len(paginas)) if renglones[-1][:40] in paginas[n]), None)
    if hasta is None:
        return None
    return _interlineado(geometria[desde:hasta + 1])


# Fórmulas matemáticas compuestas en el PDF con fuentes de símbolos: pdfplumber
# las entrega como renglones de fragmentos sueltos ('i,t', '\uf03d', 'i,t\uf02d 1')
# sin orden legible. No se pueden reconstruir, así que se sustituyen por una marca
# que remite a la página del PDF; el texto legible alrededor ('Donde:' y las
# definiciones de variables) se conserva tal cual.
MARCA_FORMULA = "[Fórmula: consultar el PDF oficial, página {pagina}]"
# Una tabla con los rótulos de sus columnas girados (las cuotas por zona de
# disponibilidad de la Ley Federal de Derechos) sale igual de desarmada: letras
# y cifras sueltas, una por renglón, entre las cuotas. Lleva su propia marca.
MARCA_TABLA = "[Tabla: consultar el PDF oficial, página {pagina}]"
# Las dos marcas: lo que el PDF no deja leer como texto.
MARCA_FORMULA_RE = re.compile(r"^\[(?:Fórmula|Tabla): consultar el PDF oficial(?:, página \d+)?\]$")
MARCAS_SIN_PAGINA = tuple(m.replace(", página {pagina}", "") for m in (MARCA_FORMULA, MARCA_TABLA))
# Viñetas de las fuentes Symbol y Wingdings (zona de uso privado): no son álgebra.
_VINETAS = set("\uf0b7\uf0a7\uf0a8\uf0d8\uf076")
# Signos de operación de la fuente Symbol ('(', ')', '*', '+', '−', '=', '×', '÷',
# '√', 'Σ' y las piezas de corchetes y llaves). Una tabla de palomitas o de
# viñetas también trae glifos de esa zona, pero no estos.
_SIMBOLO_RE = re.compile(
    r"[=∑Σ√×÷\uf028\uf029\uf02a\uf02b\uf02d\uf03d\uf0b4\uf0b8\uf0d6\uf0e5\uf0e6-\uf0fb]")
_PALABRA_RE = re.compile(
    r"^[(\[¿¡\"“«]*(?:[a-záéíóúüñ]{4,}|[A-ZÁÉÍÓÚÑ][a-záéíóúüñ]{3,})[.,;:)\]\"”»]*$")
_FUNCIONALES = frozenset("de la el en los las del que por con se al lo su un una es son "
                         "y o a e".split())
MIN_LINEAS_FORMULA = 3
MIN_TOKENS_FORMULA = 5
MIN_CORTOS_FORMULA = 0.6


def _linea_de_formula(s: str) -> bool:
    """Renglón sin ninguna palabra: ni palabras de cuatro letras o más ni
    funcionales ('de', 'la', 'y')."""
    toks = s.split()
    return bool(toks) and not any(
        _PALABRA_RE.match(t) or t.strip("()[].,;:\"“”") in _FUNCIONALES for t in toks)


def es_formula(lineas: list[str]) -> bool:
    """¿Un grupo de renglones sin palabras es una fórmula desarmada? Varios
    renglones, casi todo fragmentos de 1 a 3 caracteres y algún signo de la
    fuente de símbolos o '='. Una fila de tarifa ('$0.01 $1.92 1.92%') no lleva
    esos signos y una fórmula legible de un renglón no llega al mínimo."""
    lineas = [s.strip() for s in lineas if s.strip()]
    toks = [t for s in lineas for t in s.split() if not set(t) <= _VINETAS]
    if len(lineas) < MIN_LINEAS_FORMULA or len(toks) < MIN_TOKENS_FORMULA:
        return False
    if sum(len(t) <= 3 for t in toks) < MIN_CORTOS_FORMULA * len(toks):
        return False
    return any(_SIMBOLO_RE.search(t) for t in toks)


MIN_LINEAS_TABLA = 12
MIN_SUELTOS_TABLA = 6
MIN_LETRAS_TABLA = 5
MAX_RENGLON_TABLA = 45
_LETRAS_SUELTAS_RE = re.compile(r"[a-zñ]{1,4}(?: [a-zñ]{1,3})*")


def _renglon_de_tabla(s: str) -> bool:
    """Renglón corto que puede ser de una tabla desarmada: ni rótulo de
    artículo, ni encabezado, ni nota de reforma, ni el cierre de una oración."""
    s = s.strip()
    return (bool(s) and len(s) <= MAX_RENGLON_TABLA and "DOF" not in s
            and not ARTICULO_RE.match(s) and not _es_encabezado(s)
            and not re.search(r"[a-záéíóúñ]{4,}[.;:]$", s))


def es_tabla_girada(lineas: list[str]) -> bool:
    """¿Un grupo de renglones cortos es una tabla con rótulos girados? Muchos
    renglones, varios de un solo carácter y varios de letras minúsculas sueltas
    ('d', 'n a', 'bili'): los pedazos de un rótulo vertical. Una tabla legible
    no trae letras sueltas, y una lista numerada no llega a los mínimos."""
    lineas = [s.strip() for s in lineas if s.strip()]
    if len(lineas) < MIN_LINEAS_TABLA:
        return False
    # Con signos de la fuente de símbolos es una fórmula, que tiene su marca.
    if any(_SIMBOLO_RE.search(s) for s in lineas):
        return False
    sueltos = sum(len(s) == 1 for s in lineas)
    letras = sum(len(s) <= 6 and bool(_LETRAS_SUELTAS_RE.fullmatch(s)) for s in lineas)
    return sueltos >= MIN_SUELTOS_TABLA and letras >= MIN_LETRAS_TABLA


def bloques_de_tabla(texto: str) -> list[tuple[int, int]]:
    """Rangos de renglones [ini, fin) de cada tabla girada del texto."""
    lineas = texto.split("\n")
    bloques: list[tuple[int, int]] = []
    i = 0
    while i < len(lineas):
        if not _renglon_de_tabla(lineas[i]):
            i += 1
            continue
        j = i
        while j < len(lineas) and _renglon_de_tabla(lineas[j]):
            j += 1
        if es_tabla_girada(lineas[i:j]):
            bloques.append((i, j))
        i = j
    return bloques


def bloques_ilegibles(texto: str) -> list[tuple[int, int, str]]:
    """Cada fórmula y cada tabla girada del texto, con su marca. Una fórmula
    dentro de una tabla es de la tabla."""
    tablas = bloques_de_tabla(texto)
    formulas = [(a, b) for a, b in bloques_de_formula(texto)
                if not any(a < fin and ini < b for ini, fin in tablas)]
    return sorted([(a, b, MARCA_FORMULA) for a, b in formulas] + [(a, b, MARCA_TABLA) for a, b in tablas])


def bloques_de_formula(texto: str) -> list[tuple[int, int]]:
    """Rangos de renglones [ini, fin) que forman cada fórmula del texto."""
    lineas = texto.split("\n")
    bloques: list[tuple[int, int]] = []
    i = 0
    while i < len(lineas):
        if not _linea_de_formula(lineas[i]):
            i += 1
            continue
        j = i
        while j < len(lineas) and (_linea_de_formula(lineas[j]) or not lineas[j].strip()):
            j += 1
        while j > i and not lineas[j - 1].strip():
            j -= 1
        if es_formula(lineas[i:j]):
            bloques.append((i, j))
        i = j
    return bloques


def sustituir_formulas(texto: str, pagina: int | list[int] | None = None) -> str:
    """El texto con cada fórmula y cada tabla girada en un párrafo propio con su marca. `pagina` es
    la página del texto o, renglón por renglón, la de cada uno."""
    lineas = texto.split("\n")
    for ini, fin, plantilla in reversed(bloques_ilegibles(texto)):
        n = pagina[ini] if isinstance(pagina, list) else pagina
        marca = (plantilla.format(pagina=n) if n is not None
                 else plantilla.replace(", página {pagina}", ""))
        lineas[ini:fin] = ["", marca, ""]
    return "\n".join(lineas)


def es_ruido_factory(pdf_path: str, doc: Documento):
    """Predicado 'línea es encabezado/pie' para alinear pasajes contra el PDF
    (locate.py). Replica `_quitar_encabezados`: prefijos de la Cámara, pie
    'N de M' y el título corrido del documento."""
    with pdfplumber.open(pdf_path) as pdf:
        paginas = [p.extract_text() or "" for p in pdf.pages]
    titulos = set(doc.titulos_encabezado) | set(_titulo_corrido(paginas))

    def es_ruido(texto: str) -> bool:
        return (texto.startswith(HEADER_PREFIXES) or bool(PAGE_FOOTER_RE.match(texto))
                or texto in titulos)
    return es_ruido


# Portada de las compilaciones estatales: 'Última reforma publicada en la G.O.
# CDMX / el 20 de agosto de 2026' (en uno o dos renglones).
VERSION_ESTATAL_RE = re.compile(
    r"[ÚU]ltima\s+reforma\s+publicada\b.{0,120}?(\d{1,2})\s+de\s+(" + "|".join(MESES)
    + r")\s+(?:de|del)\s+(\d{4})", re.IGNORECASE | re.DOTALL)
# Las que no la traen en la portada cierran con una tabla de los decretos que las
# reformaron ('TABLA DE REFORMAS Y ADICIONES', Jalisco), cada uno con su fecha de
# publicación abreviada: '…del Código Civil del Estado de Jalisco.- Jun. 18 de 2026'.
TABLA_REFORMAS_RE = re.compile(r"^TABLA DE REFORMAS(?: Y ADICIONES)?\s*$", re.MULTILINE)
_MES_CORTO = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7,
              "ago": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dic": 12}
FECHA_TABLA_RE = re.compile(
    r"\b(" + "|".join(sorted(_MES_CORTO, key=len, reverse=True)) +
    r")\.?\s*(\d{1,2})\s*(?:de|del)\s+(\d{4})", re.IGNORECASE)
PAGINAS_TABLA = 60
# Las de Querétaro abren con su 'Ficha Genealógica': la versión primigenia y el
# historial de cambios, cada uno con su fecha de publicación (dd/mm/aaaa),
# hasta 'Todas las fechas de la tabla son expresadas en el formato dd/mm/aaaa'.
FICHA_RE = re.compile(r"Ficha\s+Geneal[óo]gica")
FIN_FICHA_RE = re.compile(r"Todas\s+las\s+fechas\s+de\s+la\s+tabla")
PAGINAS_FICHA = 15


def _fecha_ficha(pdf) -> date | None:
    """La fecha más reciente de la ficha genealógica de la portada."""
    texto = ""
    for page in pdf.pages[:PAGINAS_FICHA]:
        texto += (page.extract_text() or "") + "\n"
        fin = FIN_FICHA_RE.search(texto)
        if fin:
            fechas = []
            for d, m, a in re.findall(r"\b(\d{2})/(\d{2})/(\d{4})\b", texto[:fin.start()]):
                try:
                    fechas.append(date(int(a), int(m), int(d)))
                except ValueError:
                    continue
            return max(fechas) if fechas else None
    return None


def _fecha_tabla_reformas(pdf) -> date | None:
    """La publicación más reciente de la tabla de reformas al final del PDF."""
    finales = []
    for page in reversed(pdf.pages[-PAGINAS_TABLA:]):
        finales.insert(0, page.extract_text() or "")
        texto = "\n".join(finales)
        m = TABLA_REFORMAS_RE.search(texto)
        if m:
            fechas = []
            for mes, dia, anio in FECHA_TABLA_RE.findall(texto[m.end():]):
                try:
                    fechas.append(date(int(anio), _MES_CORTO[mes.lower()], int(dia)))
                except ValueError:
                    continue
            return max(fechas) if fechas else None
    return None


def fecha_version(pdf_path: str, doc: Documento | None = None) -> date | None:
    """Fecha de la última reforma incorporada al PDF = versión del snapshot."""
    with pdfplumber.open(pdf_path) as pdf:
        head = pdf.pages[0].extract_text() or ""
        m = VERSION_RE.search(head) or NUEVO_RE.search(head)
        if m:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        m = VERSION_LARGA_RE.search(head)
        if m:
            return date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1)))
        if doc is None or not doc.medio:
            return None
        # Ley estatal: su portada o su tabla de reformas.
        m = VERSION_ESTATAL_RE.search(head)
        if m:
            return date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1)))
        if FICHA_RE.search(head):
            return _fecha_ficha(pdf)
        return _fecha_tabla_reformas(pdf)


# Otro artículo del decreto que expidió la ley ('ARTÍCULO SEGUNDO.- ……….',
# 'ARTÍCULOS TERCERO A OCTAVO. ………'): los de la ley llevan número, los del
# decreto ordinal en palabra. Tras el último artículo de la ley ya no es articulado.
ARTICULO_DECRETO_RE = re.compile(
    r"^[ \t]*ART[ÍI]CULOS?\s+(?:PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|S[ÉE]PTIMO|"
    r"OCTAVO|NOVENO|D[ÉE]CIMO|[ÚU]NICO)\b", re.MULTILINE)
# En las leyes estatales, 'VER ARTICULO SEGUNDO TRANSITORIO DEL DECRETO…' es una
# cita partida por el renglón (notas del editor en la CDMX), no otro artículo
# del decreto.
ARTICULO_DECRETO_ESTATAL_RE = re.compile(ARTICULO_DECRETO_RE.pattern + r"(?!\s+TRANSITORIO)",
                                         re.MULTILINE)
# Capítulo con la errata 'CÁPITULO' (Código Civil de la CDMX).
# Guanajuato escribe 'Capitulo primero' con el ordinal en minúscula.
# `Rasgo.ORDINAL_VIGESIMO`: 'Capítulo Vigésimo', 'Título Trigésimo Primero',
# 'CAPÍTULO VIGÉSIMO BIS' (ordinales que `_ORDINAL_TC` no cubre).
_ENCABEZADO_VIGESIMO_RE = re.compile(
    rf"(T[íi]tulo|Cap[íi]tulo|Secci[óo]n)\s+(?:Vig[ée]sim[oa]|Trig[ée]sim[oa])"
    rf"(?:\s+{_ORDINAL_TC})?{_BIS_TC}"
    rf"|(T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N)\s+(?:VIG[ÉE]SIM[OA]|TRIG[ÉE]SIM[OA])"
    rf"(?:\s+(?:{_ORDINAL_MAY}))?(?:\s+(?:BIS|TER))?")
# `Rasgo.ORDINAL_UNDECIMO_O_UNICO`: 'CAPÍTULO UNDÉCIMO', 'Título Duodécimo',
# 'Título Único' y el ordinal en minúscula ('Título primero', bajo 'LIBRO OCTAVO').
_ENCABEZADO_UNDECIMO_RE = re.compile(
    rf"(T[íi]tulo|Cap[íi]tulo|Secci[óo]n)\s+(?:Und[ée]cim[oa]|Duod[ée]cim[oa]|[ÚU]nic[oa]"
    rf"|(?-i:{_ORDINAL_TC.lower()})){_BIS_TC}"
    r"|(T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N)\s+(?:UND[ÉE]CIM[OA]|DUOD[ÉE]CIM[OA])(?:\s+(?:BIS|TER))?")
_NIVEL_DE_PALABRA = {"TÍT": "titulo", "TIT": "titulo", "CAP": "capitulo", "SEC": "seccion"}

CAPITULO_ESTATAL_RE = re.compile(r"^C[AÁ]P" + CAPITULO_RE.pattern[4:]
                                 + rf"|^Cap[íi]tulo\s+(?i:{_ORDINAL_TC})\s*$")


# Con dos puntos o sin ellos ('Artículos transitorios:', Ley del Sistema
# Estatal Anticorrupción).
_ARTICULO_DE_DECRETO_EN_MINUSCULAS_RE = re.compile(
    r"^[ \t]*Art[íi]culo\s+(?:primero|segundo|tercero|cuarto|quinto|sexto|s[ée]ptimo|"
    r"octavo|noveno|d[ée]cimo|[úu]nico)\.\s+Se\s+expide\s+(?:la|el)\s", re.MULTILINE)
_TRANSITORIOS_EN_MINUSCULA_RE = re.compile(r"^[ \t]*Art[íi]culos\s+transitorios:?[ \t]*$", re.MULTILINE)
# 'ARTÍCULO PRIMERO DE ESTE ORDENAMIENTO, …': la cita, no el artículo del decreto
# (`Rasgo.CITA_DE_ARTICULO_ORDINAL`).
_CITA_DE_ARTICULO_ORDINAL_RE = re.compile(r"[ \t]*ART[ÍI]CULOS?\s+\S+\s+DEL?\s")


def _solo_articulado(texto: str, estatal: bool | Perfil = False) -> str:
    """Recorta antes de los Transitorios (todo lo posterior no es articulado vigente)."""
    perfil = _perfil(estatal)
    estatal = perfil.estatal
    m = TRANSITORIOS_RE.search(texto)
    if perfil.lee(Rasgo.TRANSITORIOS_EN_MINUSCULA):
        # Yucatán (`Rasgo.TRANSITORIOS_EN_MINUSCULA`): 'Artículos transitorios'.
        m2 = _TRANSITORIOS_EN_MINUSCULA_RE.search(texto)
        if m2 and (not m or m2.start() < m.start()):
            m = m2
    if m:
        texto = texto[: m.start()]
    primero = next((x for x in re.finditer(r"^.*$", texto, re.MULTILINE)
                    if ARTICULO_RE.match(x.group().strip())), None)
    if primero:
        d = (ARTICULO_DECRETO_ESTATAL_RE if estatal else ARTICULO_DECRETO_RE).search(
            texto, primero.end())
        if perfil.lee(Rasgo.CITA_DE_ARTICULO_ORDINAL):
            # Chiapas (`Rasgo.CITA_DE_ARTICULO_ORDINAL`): 'ARTÍCULO PRIMERO DE ESTE
            # ORDENAMIENTO' a principio de renglón es una cita.
            while d and _CITA_DE_ARTICULO_ORDINAL_RE.match(texto, d.start()):
                d = ARTICULO_DECRETO_ESTATAL_RE.search(texto, d.end())
        if perfil.lee(Rasgo.ARTICULO_DE_DECRETO_EN_MINUSCULAS):
            # Yucatán (`Rasgo.ARTICULO_DE_DECRETO_EN_MINUSCULAS`): 'Artículo
            # segundo. Se expide la Ley…', tras el último artículo de la ley.
            d2 = _ARTICULO_DE_DECRETO_EN_MINUSCULAS_RE.search(texto, primero.end())
            if d2 and (not d or d2.start() < d.start()):
                d = d2
        if d:
            texto = _sin_rotulo_final(texto[: d.start()])
    # Estatal: el decreto de expedición abre «LEY …» antes del primer artículo y
    # su comilla de cierre queda tras el último; no es texto de la ley. Solo si
    # la de apertura está antes del primer artículo y el último renglón no tiene
    # otra que lo abra.
    if perfil.lee(Rasgo.COMILLA_DE_DECRETO) and primero and texto.rstrip().endswith("»"):
        fin = texto.rstrip()
        ultimo = fin.rsplit("\n", 1)[-1]
        if ("«" in texto[:primero.start()] and "«" not in ultimo
                and texto.count("«") == texto.count("»")):
            texto = fin[:-1]
    return texto


def _desde_el_articulo_1(texto: str, ART: re.Pattern, start: int = 1) -> str:
    """Yucatán (`Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1`): el PDF abre con la
    portada, un índice que repite cada rótulo con su epígrafe ('ARTÍCULO 1.
    Objeto' / 'ARTÍCULO 2. Supletoriedad' … y al final 'TRANSITORIOS') y el
    decreto de expedición con su exposición de motivos, que puede citar otro
    'Artículo 1o.'. Nada de eso es la ley, y el 'TRANSITORIOS' del índice
    cortaría todo el texto. La ley empieza en el primer rótulo del artículo
    `start` cuyo siguiente rótulo es el del artículo que sigue y que tiene
    entre los dos texto de un artículo (un renglón que cierra con punto y al
    menos 150 caracteres; en el índice no hay ninguno), con los
    encabezados que lo preceden (renglones sin puntuación final). Sin ese
    rótulo, el texto queda igual."""
    lineas = texto.split("\n")
    rotulos = []
    for i, ln in enumerate(lineas):
        m = ART.match(ln.strip())
        if m and not (m.group(2) or m.group(3) or m.group(4)):
            rotulos.append((i, int(m.group(1).replace(",", ""))))
    for (i, n), (j, sig) in zip(rotulos, rotulos[1:]):
        if n != start or sig != start + 1:
            continue
        cuerpo = [lineas[k].strip() for k in range(i, j)]
        if (sum(len(c) for c in cuerpo) < 150
                or not any(c.endswith((".", ";", ":")) for c in cuerpo)):
            continue
        inicio = i
        while (inicio > 0 and i - inicio < 15
               and not lineas[inicio - 1].strip().endswith((".", ";", ":", ","))):
            inicio -= 1
        while inicio < i and not lineas[inicio].strip():
            inicio += 1
        return "\n".join(lineas[inicio:])
    return texto


def _sin_rotulo_final(texto: str) -> str:
    """Quita los renglones finales que solo son el rótulo en mayúsculas del
    artículo del decreto que sigue ('DISPOSICIONES DE VIGENCIA TEMPORAL DE LA
    LEY DEL IMPUESTO SOBRE LA' / 'RENTA', antes del 'ARTÍCULO NOVENO')."""
    lineas = texto.rstrip().split("\n")
    while lineas:
        s = lineas[-1].strip()
        letras = [c for c in s if c.isalpha()]
        if not s:
            lineas.pop()
        elif (letras and all(c.isupper() for c in letras) and s[-1] not in ".;:)"
              and not ARTICULO_RE.match(s) and not re.fullmatch(r"[IVXLCDM]+\.?", s)):
            lineas.pop()
        else:
            break
    return "\n".join(lineas) + "\n"


# Los epígrafes de las leyes estatales ('De quiénes pueden solicitar el registro
# y de la calificación registral', 'Juicio para la protección de los derechos
# político-electorales del Ciudadano') caben en un renglón corto y no llevan
# coma; el final de un párrafo sin punto ('En este último caso, declarará
# también improcedente la solicitud de divorcio') sí suele llevarla.
EPIGRAFE_MAX_ESTATAL = 80


def es_rotulo_corto(s: str, maximo: int = EPIGRAFE_MAX_ESTATAL) -> bool:
    return len(s) <= maximo and "," not in s


_ROTULO_CON_PUNTO_RE = re.compile(r"\s*[A-ZÑ]?\s*\.-?\s*$")


def _rotulo_fuera_de_orden(lineas: list[str], i: int, am: re.Match, ART: re.Pattern,
                           actual, esperado: int, clave: tuple, abiertos: set,
                           en_bloque: bool, anterior: str, es_nota_bloque) -> bool:
    """`Rasgo.ROTULO_FUERA_DE_ORDEN`: ¿el rótulo del renglón `i` ('ARTICULO 12.
    La circunstancia…' entre el 10 y el 11; 'Artículo 259 A.- Los sujetos…'
    entre el 250 y el 251) es un artículo que el PDF imprime fuera del orden de
    su numeración?"""
    numero, letra, guion_num, ordinal, ord_num, sub_letra = clave
    stripped = lineas[i].strip()
    if (actual is None or en_bloque or numero <= actual.numero or numero == esperado
            or guion_num or ordinal or ord_num or sub_letra or clave in abiertos):
        return False
    # El rótulo cierra con punto y abre una oración: no es una cita.
    if (not _ROTULO_CON_PUNTO_RE.fullmatch(stripped[am.end(1):am.end()])
            or not re.match(r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]", stripped[am.end():])):
        return False
    if not (anterior.endswith((".", ".)", ");", ").")) or es_nota_bloque(anterior)):
        return False

    def rotulo(ln: str):
        m = ART.match(ln.strip())
        if (not m or m.group(3) or m.group(4)
                or not _ROTULO_CON_PUNTO_RE.fullmatch(ln.strip()[m.end(1):m.end()])
                or not re.match(r"[A-ZÁÉÍÓÚÑ(]", ln.strip()[m.end():])):
            return None
        return int(m.group(1).replace(",", "")), (m.group(2) or "").upper()

    siguiente = next((r for ln in lineas[i + 1:i + 80] if (r := rotulo(ln))), None)
    if siguiente != (esperado, ""):
        return False
    return not any(rotulo(ln) == (numero, letra) for ln in lineas[i + 1:])


def _articulo_justo_despues(lineas: list[str], i: int, abre_articulo) -> bool:
    """Estatal: ¿el siguiente renglón con texto tras el `i` es el rótulo de un
    artículo? (El epígrafe marginal sin nota de reforma entre medias, en una ley
    donde casi todo artículo lo trae.)"""
    j = next((j for j in range(i + 1, len(lineas)) if lineas[j].strip()), None)
    return j is not None and abre_articulo(lineas[j].strip(), j)


_NOTA_DE_EPIGRAFE_RE = re.compile(r"Ep[íi]grafe\s+(?:reformad|adicionad)o\b")


def _epigrafe_con_punto_y_su_nota(s: str, i: int, lineas: list[str], es_nota) -> bool:
    """Estatal (Yucatán): ¿`s` es un rótulo corto que cierra con un solo punto
    ('Carrera Judicial.') y el renglón siguiente es la nota de su epígrafe
    ('Epígrafe reformado DO 28-08-2025')?"""
    if not (s.endswith(".") and not s.endswith("..") and len(s) <= 60
            and "," not in s and s[:1].isupper() and len(s.split()) <= 6):
        return False
    j = next((j for j in range(i + 1, len(lineas)) if lineas[j].strip()), None)
    if j is None:
        return False
    sig = lineas[j].strip()
    return bool(_NOTA_DE_EPIGRAFE_RE.match(sig)) and es_nota(sig)


_EPIGRAFE_ACABA_EN_PARTICULA_RE = re.compile(
    r"\b(?:como|de|del|la|las|el|los|y|e|o|u|en|a|al|para|por|con|sobre|entre)$")


def _rotulo_con_comas_antes_de_articulo(s: str, anterior: str, lineas: list[str], i: int,
                                        ART: re.Pattern, estatal: bool,
                                        es_nota=None, tras_particula: bool = False,
                                        junto_a_derogado: bool = False,
                                        partido_en_mayuscula: bool = False) -> bool:
    """Estatal: un epígrafe con comas ('Universalidad, laicidad y gratuidad en la
    educación pública') pegado al rótulo del artículo que encabeza. Solo si cierra
    una oración del artículo anterior, no acaba en puntuación y el renglón
    siguiente es ya el rótulo de artículo."""
    if not estatal or len(s) > 140:
        return False

    def es_nota_aqui(ln: str) -> bool:
        # Yucatán (`Rasgo.EPIGRAFE_CON_COMAS_JUNTO_A_DEROGADO`): el artículo
        # derogado en un renglón ('Artículo 146. Se deroga.') no es una nota que
        # se salte: es el artículo que el epígrafe cierra o encabeza.
        if junto_a_derogado and ART.match(ln) and ln.endswith("."):
            return False
        return bool(es_nota and es_nota(ln))

    if es_nota_aqui(anterior):
        # '(REFORMADO SU ACÁPITE, …)' entre el artículo y su epígrafe: el fin de
        # oración es el del último renglón que no es nota.
        anterior = next((ln.strip() for ln in reversed(lineas[:i])
                         if ln.strip() and not es_nota_aqui(ln.strip())), "")
    if not anterior.endswith("."):
        return False
    if re.match(r"(?:el|la|los|las|lo|un|una|en|no|si|cuando|para|por|con|sin|se|que|y|o|a|al|su|sus)\b",
                s, re.IGNORECASE) or "(" in s or re.search(r"[.;:]\s", s):
        return False
    # Las notas de reforma entre el epígrafe y el rótulo ('(REFORMADO ACÁPITE, …)')
    # no cuentan.
    resto = [ln.strip() for ln in lineas[i + 1:]
             if ln.strip() and not es_nota_aqui(ln.strip())]
    sig = resto[0] if resto else ""
    if ART.match(sig):
        return True
    # Yucatán (`Rasgo.EPIGRAFE_PARTIDO_EN_MAYUSCULA`): el epígrafe envuelve en un
    # nombre propio ('Cuentas exigidas por el juez, curador, la Procuraduría, el
    # Sistema o el Ministerio' / 'Público') con el rótulo justo debajo.
    if (partido_en_mayuscula and sig[:1].isupper() and len(sig) <= 30
            and len(sig.split()) <= 3 and not re.search(r"[.;:,()]", sig)
            and not ART.match(sig) and not _es_encabezado(sig)
            and len(resto) > 1 and ART.match(resto[1])):
        return True
    # Yucatán (`Rasgo.EPIGRAFE_PARTIDO_TRAS_PARTICULA`): el primer renglón acaba
    # en una palabra que no cierra un nombre y el segundo abre con mayúscula
    # ('Atribuciones del Tribunal Superior de Justicia del Estado, erigido como' /
    # 'Tribunal Constitucional'). El rótulo va justo debajo del segundo renglón
    # (aunque sea 'Artículo 34.- Se deroga.', que `es_nota` salta).
    if tras_particula and _EPIGRAFE_ACABA_EN_PARTICULA_RE.search(s):
        siguientes = [ln.strip() for ln in lineas[i + 1:i + 4] if ln.strip()]
        if (len(siguientes) > 1 and siguientes[0][:1].isupper() and len(siguientes[0]) <= 100
                and not re.search(r"[.;:,]", siguientes[0]) and "(" not in siguientes[0]
                and ART.match(siguientes[1])):
            return True
    # Epígrafe envuelto a un segundo renglón en minúscula ('Procedimiento para la
    # revisión, modificación' / 'y actualización de los programas municipales').
    return bool(sig[:1].islower() and len(sig) <= 100 and not sig.endswith((".", ";", ":"))
                and not re.search(r"[.;:]\s", sig) and "(" not in sig
                and len(resto) > 1 and ART.match(resto[1]))


# El Presupuesto de Egresos de la Federación ('PEF_2027.pdf') no es una
# compilación de la Cámara sino el decreto tal como sale en el DOF: renglones
# largos y justificados, párrafos sin sangría separados solo por espacio. Un
# renglón que llega al margen terminando en punto ('…y en este Presupuesto de
# Egresos.' / 'Para el caso de la información financiera…') sigue en el
# siguiente, y la cita partida ('…se incluye en el Anexo' / '5.A, de este
# Decreto…'; '…artículos 7 y 12, inciso' / 'a), de la Ley…') no abre fracción
# ni inciso. Como en las leyes estatales, sus cortes de párrafo los decide la
# geometría del PDF; las demás leyes federales no la usan.
_CORTES_GEOMETRICOS_FEDERAL_RE = re.compile(r"^pef-\d{4}$")


def usa_cortes_geometricos(doc: Documento) -> bool:
    """¿Los cortes de párrafo de `doc` los decide la geometría de su PDF?"""
    return bool(doc.medio) or bool(_CORTES_GEOMETRICOS_FEDERAL_RE.match(doc.clave))


def parse(pdf_path: str, doc: Documento) -> list[Unidad]:
    """Parsea el PDF de una ley/código/reglamento y devuelve sus unidades. En
    una ley estatal, cada unidad lleva los cortes de párrafo que dice la
    geometría del PDF (los usa `normalize_body`)."""
    cortes = None
    if doc.medio:
        texto, cortes = texto_y_cortes(pdf_path, doc)
    else:
        texto = texto_limpio(pdf_path, doc)
        if usa_cortes_geometricos(doc):
            # Tras el decreto vienen los anexos, tablas de interlineado cerrado
            # que son la mayoría de los renglones: el interlineado se mide solo
            # en las páginas del articulado.
            with pdfplumber.open(pdf_path) as pdf:
                paginas = [page.extract_text() or "" for page in pdf.pages]
                geometria = _renglones_con_geometria(pdf)
            perfil = perfil_de(doc)
            paso = _interlineado_de_la_ley(paginas, geometria, texto, perfil)
            cortes = (cortes_geometricos(geometria, texto, paso, perfil, sangria_abre=True)
                      if paso else {})
    unidades = parse_texto(texto, huecos=doc.huecos, perfil=perfil_de(doc),
                           epigrafe_max=EPIGRAFE_MAX_ESTATAL if doc.medio else None,
                           notas=re.compile(doc.notas) if doc.notas else None,
                           notas_previas=re.compile(doc.notas_previas) if doc.notas_previas else None)
    for u in unidades:
        u.cortes = cortes
    return unidades


NIVELES = ("titulo", "capitulo", "seccion", "epigrafe")


_ORDINALES_ART = ("PRIMERO", "SEGUNDO", "TERCERO", "CUARTO", "QUINTO", "SEXTO",
                  "S[ÉE]PTIMO", "OCTAVO", "NOVENO", "D[ÉE]CIMO")
_ART_ORDINAL_RE = re.compile(
    rf"^([ \t]*)ART[ÍI]CULO\s+({'|'.join(_ORDINALES_ART)})\b(?=\s*\.?-)", re.MULTILINE)


_FIRMA_CONGRESO_RE = re.compile(r"^.*\b[DS]\. ?[PS]\.-.*$", re.MULTILINE)


def _articulos_ordinales(texto: str) -> str:
    """Leyes breves expedidas como decreto cuyos artículos van en ordinal en
    palabra ('ARTICULO PRIMERO.- …'): si el texto no tiene ningún artículo con
    número, esos renglones se numeran ('Artículo 1.- …') antes de segmentar. El
    texto del artículo no cambia, solo el rótulo."""
    antes = TRANSITORIOS_RE.search(texto)
    cuerpo, resto = (texto[: antes.start()], texto[antes.start():]) if antes else (texto, "")
    if any(ARTICULO_RE.match(ln.strip()) for ln in cuerpo.splitlines()):
        return texto

    def num(m: re.Match) -> str:
        palabra = m.group(2).upper().replace("É", "E")
        i = next(k for k, o in enumerate(_ORDINALES_ART, 1)
                 if re.fullmatch(o.replace("[ÉE]", "E"), palabra))
        return f"{m.group(1)}Artículo {i}"
    # Las firmas del Congreso ('…, D. P.- …, S. P.- …Rúbricas."') y la fórmula de
    # promulgación que siguen al último artículo no son del artículo.
    firma = _FIRMA_CONGRESO_RE.search(cuerpo)
    if firma:
        cuerpo = cuerpo[: firma.start()]
    return _ART_ORDINAL_RE.sub(num, cuerpo) + resto


# Tras el número, una cita sigue con minúscula ('Artículo 89 de la Constitución'):
# un salto en la numeración nunca se acepta sobre una línea así.
_CITA_TRAS_NUMERO_RE = re.compile(r"^\s*[a-záéíóúñ]")


def _ultima_aparicion(lineas: list[str], art: re.Pattern = ARTICULO_RE) -> dict[int, int]:
    """Número de artículo (sin sufijo) → último renglón donde abre un artículo."""
    ult: dict[int, int] = {}
    for i, raw in enumerate(lineas):
        am = art.match(raw.strip())
        if am and not (am.group(2) or am.group(3) or am.group(4)):
            ult[int(am.group(1).replace(",", ""))] = i
    return ult


MAX_RENGLONES_NOTA = 4
MAX_RENGLONES_NOTA_EDITOR = 8     # la nota del editor ('N. DE E. …') es más larga


# Nota de reforma sin su paréntesis de apertura (el PDF de Nuevo León lo omite a
# veces: 'REFORMADO, P.O. 09 DE JUNIO DE 2010)'): su paréntesis de cierre es el
# de una apertura implícita.
_NOTA_SIN_APERTURA_RE = re.compile(
    r"^(?:REFORMAD|ADICIONAD|DEROGAD)[OA]S?\b[^()]*P\.\s?O\.\s?\d")
# Nota que termina en el año de su fecha (sin cerrar su paréntesis, o la nota del
# editor sin punto final).
_FECHA_FINAL_RE = re.compile(r"\b(?:1[89]|20)\d\d\s*$")


# El número de decreto entre paréntesis, pegado al año de la fecha, que el PDF
# deja como el único paréntesis de cierre de la nota: '(ULTIMA REFORMA PUBLICADA
# MEDIANTE P.O. NÚM. 217 … DE 2015(DECRETO NUM. 042)' (Código Penal de Chiapas,
# antes del 375 y en el 433). Ese paréntesis cierra también la nota.
_DECRETO_PEGADO_RE = re.compile(r"(?<=\b(?:19|20)\d\d)\((?=DECRETO\s+NUM\.?\s*\d+\)\s*$)")


def _parentesis_cerrados(texto: str) -> bool:
    abiertos = (texto.count("(") + bool(_NOTA_SIN_APERTURA_RE.match(texto.lstrip()))
                - len(_DECRETO_PEGADO_RE.findall(" ".join(texto.split()))))
    return abiertos <= texto.count(")") or bool(_FECHA_FINAL_RE.search(texto))


_NOTA_EDITOR_RE = re.compile(r"N\.\s?DE\s?E\.")
# '(ADICIONADO CON EL ARTÍCULO QUE LO INTEGRA, P.O. …)': la nota de un título o
# capítulo completo, no de un artículo.
_NOTA_TITULO_RE = re.compile(r"\bCON\s+(?:EL|LOS|LAS)\s+(?:ART[ÍI]CULOS?|CAP[ÍI]TULOS?)\s+QUE\s+LO",
                             re.IGNORECASE)
# Nota que anota un párrafo derogado del artículo que la precede ('(DEROGADO
# CUARTO PÁRRAFO, P.O. …)'): va tras el texto, no es una nota previa del siguiente.
_NOTA_PARRAFO_DEROGADO_RE = re.compile(
    r"^\(?DEROGAD[OA],?\s+(?:PRIMER|SEGUNDO|TERCER|CUARTO|QUINTO|SEXTO|S[ÉE]PTIMO|OCTAVO|"
    r"NOVENO|D[ÉE]CIMO|[ÚU]LTIMO)\S*\s+P[ÁA]RRAFO\b"
    # '(DEROGADO PÁRRAFO TERCERO, P.O. …)' y 'PÁRRAFO SEGUNDO, DEROGADO, P.O. …' (Guanajuato)
    r"|^\(DEROGAD[OA],?\s+P[ÁA]RRAFO\s+(?:PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|S[ÉE]PTIMO|"
    r"OCTAVO|NOVENO|D[ÉE]CIMO|[ÚU]LTIMO)\b"
    r"|^\(P[ÁA]RRAFO\s+(?:PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|S[ÉE]PTIMO|OCTAVO|"
    r"NOVENO|D[ÉE]CIMO|[ÚU]LTIMO),\s+DEROGAD[OA],\s+P\.\s?O\.")


_NOTA_ENCABEZADO_RE = re.compile(
    r"(?:Cap[íi]tulos?|T[íi]tulos?|Secci[óo]n(?:es)?|Libros?)\s+"
    r"(?:adicionad|reformad|derogad|reubicad|recorrid|aclarad)[oa]s?\b", re.IGNORECASE)


# Oaxaca (`Rasgo.NOTA_DE_ENCABEZADO_CON_NOMBRE`): la nota de un encabezado
# nombrado ('(Sección Séptima adicionada mediante Decreto …', 'Capítulo IV Bis
# adicionado mediante Decreto Núm. 704, …'). Solo con el rótulo, su nombre y lo
# que hizo el decreto, y 'mediante decreto' después.
_NOTA_ENCABEZADO_CON_NOMBRE_RE = re.compile(
    r"\(?(?:Cap[íi]tulo|T[íi]tulo|Secci[óo]n|Libro)"
    r"(?:\s+(?:[IVXLC]+|Bis|Ter|[ÚU]nic[oa]|Primer[oa]?|Segund[oa]|Tercer[oa]?|Cuart[oa]|Quint[oa]|"
    r"Sext[oa]|S[ée]ptim[oa]|Octav[oa]|Noven[oa]|D[ée]cim[oa]|Und[ée]cim[oa]|Duod[ée]cim[oa])){0,3}"
    r"\s+(?:adicionad|reformad|derogad)[oa]s?\s+mediante\s+(?:el\s+)?(?i:decreto)\b")


def _sin_nota_de_encabezado_con_nombre(lineas: list[str], notas: re.Pattern) -> list[str]:
    """Quita del final del artículo, entre las notas con que cierra, las de un
    encabezado nombrado. La última, con o sin paréntesis; una que va entre otras
    notas, solo sin paréntesis ('Capítulo IV Bis adicionado …'): así empieza
    como un encabezado, que es lo único que puede quedar entre dos párrafos."""
    cola = len(lineas)
    while cola > 1 and (not lineas[cola - 1].strip() or notas.match(lineas[cola - 1].strip())):
        cola -= 1
    if cola == len(lineas):
        return lineas
    salida = lineas[:cola]
    restantes = lineas[cola:]
    for k, ln in enumerate(restantes):
        s = ln.strip()
        if s and _NOTA_ENCABEZADO_CON_NOMBRE_RE.match(s):
            ultima = not any(x.strip() for x in restantes[k + 1:])
            if ultima or not s.startswith("("):
                continue
        salida.append(ln)
    while len(salida) > 1 and not salida[-1].strip():
        salida.pop()
    return salida


def _nota_abierta(nota: str) -> bool:
    """¿La nota sigue en el renglón siguiente? Si no cerró su paréntesis o, la
    nota del editor ('N. DE E. EN RELACIÓN CON …', sin paréntesis), si no cerró
    la oración."""
    return (not _parentesis_cerrados(nota)
            or (bool(_NOTA_EDITOR_RE.match(nota)) and not nota.rstrip().endswith(".")
                and not _FECHA_FINAL_RE.search(nota)))


def _cola_de_encabezado(lineas: list[str], j: int, notas_previas: re.Pattern) -> int | None:
    """Índice de la nota de una sola línea que precede a un bloque de encabezado
    (renglones de TÍTULO/CAPÍTULO/… y su nombre) que llega hasta `j`, o None."""
    bloque = []
    for k in range(j - 1, max(0, j - 7), -1):
        s = lineas[k].strip()
        if not s:
            continue
        if notas_previas.match(s):
            if not bloque:
                return None
            # El primer renglón tras la nota debe ser un encabezado.
            return k if _es_encabezado(bloque[-1].rstrip('.')) else None
        if _es_encabezado(s.rstrip('.')) or (len(s) <= 100 and not s.endswith((";", ":", ","))
                                 and not s[:1].islower() and not notas_previas.match(s)
                                 and not ARTICULO_ESTATAL_RE.match(s)):
            bloque.append(s)
            continue
        return None
    return None


def _notas_al_final(u: Unidad | None, notas_previas: re.Pattern | None,
                    con_encabezado: bool = True) -> list[str]:
    """Quita del final del cuerpo de `u` los renglones de nota que anotan al
    artículo siguiente y los devuelve en orden. Si el cuerpo quedaría vacío
    (el artículo solo es su nota: '(DEROGADO, G.O. …)'), se queda con ellas."""
    if u is None or notas_previas is None:
        return []
    lineas = u.cuerpo.rstrip("\n").split("\n")
    j, grupos, inicios = len(lineas), [], []
    while j > 1:
        if not lineas[j - 1].strip():
            j -= 1
            continue
        # Nota de un encabezado y el encabezado mismo al final ('(REFORMADA SU
        # NUMERACIÓN, P.O. …)' / 'TITULO QUINTO.' / 'CAPITULO UNICO.' /
        # 'Declaración …'): es estructura que desemboca en el artículo siguiente,
        # no cuerpo de este.
        c = _cola_de_encabezado(lineas, j, notas_previas) if con_encabezado else None
        if c is not None:
            grupos.insert(0, lineas[c].strip())
            inicios.insert(0, c)
            j = c
            continue
        # La nota puede ocupar varios renglones: abre en uno que casa con la
        # regex y cierra su paréntesis justo en el último (no antes).
        # La nota del editor ('N. DE E. …') no lleva paréntesis: ocupa desde su
        # renglón inicial hasta uno que cierra la oración.
        def cierra(k: int) -> bool:
            if _NOTA_EDITOR_RE.match(lineas[k].strip()):
                return ((lineas[j - 1].rstrip().endswith(".")
                         or bool(_FECHA_FINAL_RE.search(lineas[j - 1])))
                        and not any(lineas[m].rstrip().endswith(".") for m in range(k, j - 1)))
            return (_parentesis_cerrados("\n".join(lineas[k:j]))
                    and (k == j - 1 or not _parentesis_cerrados("\n".join(lineas[k:j - 1]))))
        k = next((k for k in range(j - 1, max(0, j - 1 - MAX_RENGLONES_NOTA_EDITOR), -1)
                  if (notas_previas.match(lineas[k].strip())
                      or (j - k > 1 and lineas[k].lstrip().startswith(("(", "N"))
                          and notas_previas.match(
                              "\n".join(ln.strip() for ln in lineas[k:j]))))
                  and (j - k <= MAX_RENGLONES_NOTA
                       or _NOTA_EDITOR_RE.match(lineas[k].strip()))
                  and cierra(k)), None)
        if k is None or k == 0 or _NOTA_PARRAFO_DEROGADO_RE.match(lineas[k].strip()):
            break
        grupos.insert(0, "\n".join(ln.strip() for ln in lineas[k:j]))
        inicios.insert(0, k)
        j = k
    notas = grupos
    if not notas:
        return []
    m = ARTICULO_ESTATAL_RE.match(lineas[0].strip())
    queda = "\n".join(lineas[:j])
    primera = lineas[0].strip()[m.end():] if m else lineas[0]
    if not (primera.strip() or any(ln.strip() for ln in lineas[1:j])):
        # El artículo solo es sus notas: las suyas son las previas que ya se le
        # pusieron y la que seguía a su rótulo; las demás anotan al siguiente
        # ('ARTICULO 2448 G.- (DEROGADO …)' / '(ADICIONADO …)' del 2448 H).
        propias = getattr(u, "n_previas", 0) + 1
        if len(grupos) <= propias:
            return []
        j = inicios[propias]
        queda, notas = "\n".join(lineas[:j]), grupos[propias:]
    u.cuerpo = queda + "\n"
    return notas


def _notas_antes(lineas: list[str], notas_previas: re.Pattern | None) -> list[str]:
    """Las notas previas pegadas al primer artículo (lo anterior a él no es de
    ningún artículo y se descarta, pero su nota sí es suya)."""
    if notas_previas is None:
        return []
    u = Unidad(numero=0)
    u.cuerpo = "\n".join(["Artículo 0.", "-", *lineas[-(MAX_RENGLONES_NOTA * 3):]])
    return _notas_al_final(u, notas_previas, con_encabezado=False)


_EPIGRAFE_MARGINAL_MAX = 100
_EPIGRAFE_ENVUELTO_DESDE = 72        # largo de renglón desde el que el rótulo envuelve
_EPIGRAFE_LARGO_DESDE = 66           # Yucatán: el rótulo de un epígrafe largo, en negritas


def _siguiente_con_texto(lineas: list[str], k: int) -> str:
    return next((x.strip() for x in lineas[k + 1:] if x.strip()), "")


def _epigrafe_suelto(resto: str, i: int, lineas: list[str], ART: re.Pattern,
                     notas: re.Pattern | None) -> bool:
    """¿El rótulo del renglón `i` lleva un epígrafe corto ('Órgano de control
    interno') y el texto del artículo empieza en el renglón siguiente?"""
    if (len(resto) > 60 or len(resto.split()) > 8 or re.search(r"[.,;:()\"“”]", resto)
            or re.search(r"derog", resto, re.IGNORECASE) or _ORACION_RE.search(resto)
            # Un renglón que acaba en partícula ('La información relacionada con
            # la implementación del' / 'Parlamento Abierto se deberá…') es el
            # primer renglón del texto, no un epígrafe.
            or _EPIGRAFE_ACABA_EN_PARTICULA_RE.search(resto)):
        return False
    sig = _siguiente_con_texto(lineas, i)
    return bool(sig[:1].isupper() and not ART.match(sig) and not _es_encabezado(sig)
                and not (notas is not None and notas.match(sig)) and not _es_nota_de_bloque(sig))


def _epigrafe_con_punto(resto: str, i: int, lineas: list[str], ART: re.Pattern,
                        notas: re.Pattern | None) -> bool:
    """¿El rótulo del renglón `i` lleva un epígrafe corto que cierra con punto
    (sin otra puntuación, verbo ni 'deroga') y el texto empieza debajo?"""
    if not (resto[:1].isupper() and resto.endswith(".") and len(resto) <= _EPIGRAFE_MARGINAL_MAX
            and len(lineas[i].strip()) < _EPIGRAFE_ENVUELTO_DESDE + 10
            and not re.search(r"[.,;:()\"“”]", resto[:-1])
            and not re.search(r"derog", resto, re.IGNORECASE) and not _ORACION_RE.search(resto)):
        return False
    return _cuerpo_tras_epigrafe(_siguiente_con_texto(lineas, i), ART, notas)


def _envuelto_en_minuscula(sig: str, k: int, lineas: list[str], ART: re.Pattern,
                           notas: re.Pattern | None) -> bool:
    """¿`sig` (renglón `k`) es la segunda parte, en minúscula, de un epígrafe
    envuelto, con el texto del artículo debajo?"""
    if not (sig[:1].islower() and len(sig) <= 50 and len(sig.split()) <= 6
            and not re.search(r"[.,;:()]", sig)):
        return False
    tras = _siguiente_con_texto(lineas, k)
    return bool(tras[:1].isupper() and not ART.match(tras) and not _es_encabezado(tras)
                and not (notas is not None and notas.match(tras)))


def _cuerpo_tras_epigrafe(tras: str, ART: re.Pattern, notas: re.Pattern | None) -> bool:
    """¿`tras` puede ser el primer renglón del texto de un artículo, debajo de
    su epígrafe? (En mayúscula y no otro rótulo, encabezado ni nota.)"""
    return bool(tras[:1].isupper() and not ART.match(tras) and not _es_encabezado(tras)
                and not (notas is not None and notas.match(tras)) and not _es_nota_de_bloque(tras))


def _epigrafe_largo(resto: str, k: int, lineas: list[str], ART: re.Pattern,
                    notas: re.Pattern | None) -> tuple[str, int] | None:
    """Yucatán (`Rasgo.EPIGRAFE_EN_ROTULO_LARGO`): el epígrafe del rótulo llega
    al margen y sigue en uno o dos renglones en minúscula, con comas o no
    ('Artículo 32. Causas justificadas para no presentar la declaración
    patrimonial, de' / 'intereses y de la constancia de presentación de
    declaración fiscal de manera' / 'oportuna'), con el texto debajo en
    mayúscula. Devuelve el epígrafe y el índice del renglón que sigue."""
    partes, j = [resto], k
    for n in range(2):
        while j < len(lineas) and not lineas[j].strip():
            j += 1
        sig = lineas[j].strip() if j < len(lineas) else ""
        if not (sig[:1].islower() and len(sig) <= 90 and not re.search(r"[.;:()\"“”]", sig)
                and not re.match(r"[a-zñ][.)]\s", sig)):
            return None
        partes.append(sig)
        j += 1
        if _cuerpo_tras_epigrafe(_siguiente_con_texto(lineas, j - 1), ART, notas):
            epi = " ".join(partes)
            return (epi, j) if len(epi) <= 200 else None
        # Un segundo renglón de epígrafe solo si el primero también llega al margen.
        if len(sig) < 60:
            return None
    return None


_EPIGRAFE_ARTICULO_RE = re.compile(r"^(?:El|La|Los|Las|Para)\s")
_EPIGRAFE_FUTURO_RE = re.compile(r"\b[a-záéíóúñ]{2,}r(?:á|án)\b")


_NOTA_DE_DEROGACION_DE_ENCABEZADO_RE = re.compile(
    r"\(DEROGAD[OA]\s+CON\s+(?:LOS|EL)\s+ART[ÍI]CULOS?\s+QUE\s+L[OA]\s+INTEGRA")


def _cierra_nota(salida: list[str], notas: re.Pattern) -> bool:
    """¿Lo último de `salida` es una nota de reforma entera, en su renglón o
    envuelta en dos o tres ('(REFORMADO PRIMER PÁRRAFO [N. DE E. REPUBLICADO],
    P.O. 28 DE' / 'MARZO DE 2016)')?"""
    previos = [x.strip() for x in salida[-6:] if x.strip()][-3:]
    for n in range(1, len(previos) + 1):
        nota = " ".join(previos[-n:])
        abre = previos[-n]
        if (notas.match(abre) and nota.endswith(")") and nota.count("(") == nota.count(")")
                and (n == 1 or abre.count("(") > abre.count(")"))):
            return True
        if previos[-n].startswith("("):
            return False
    return False


def _epigrafes_marginales(lineas: list[str], ART: re.Pattern,
                          notas: re.Pattern | None, *, sueltos: bool = False,
                          envuelto_en_minuscula: bool = False, largo: bool = False,
                          con_punto: bool = False,
                          no_es_oracion: bool = False,
                          tras_nota_es_texto: bool = False) -> tuple[list[str], dict[int, str]]:
    """Ley estatal cuyo PDF pone en el renglón del rótulo el epígrafe marginal
    del artículo ('Artículo 1. Sujetos obligados', y el texto en el renglón
    siguiente; el epígrafe puede envolver a un segundo renglón). Solo si casi
    todos sus rótulos son así (la ley entera, no un artículo suelto). Devuelve
    las líneas con el rótulo solo y, por índice de la línea nueva, su epígrafe,
    que va al contexto de la unidad y no a su cuerpo."""
    def candidato(ln: str):
        m = ART.match(ln.strip())
        if not m:
            return None
        resto = ln.strip()[m.end():].strip()
        if (resto and resto[0].isupper() and len(resto) <= _EPIGRAFE_MARGINAL_MAX
                and resto[-1] not in ".;:,)"):
            return m, resto
        return m, None

    todos = [candidato(ln) for ln in lineas]

    def sigue_mayuscula(i: int) -> bool:
        sig = next((x.strip() for x in lineas[i + 1:i + 3] if x.strip()), "")
        return sig[:1].isupper() or sig[:1] == "("

    def texto_en_mayusculas(i: int) -> bool:
        """El renglón del rótulo y el siguiente van ambos en MAYÚSCULAS: es un
        texto escrito todo en mayúsculas (Código Penal de Nuevo León) cuyo primer
        renglón no cierra con puntuación, no un epígrafe seguido de su texto."""
        resto = lineas[i].strip()[todos[i][0].end():].strip()
        sig = next((x.strip() for x in lineas[i + 1:i + 3] if x.strip()), "")
        return resto.isupper() and sig.isupper() and not (notas is not None and notas.match(sig))

    # Solo cuentan los rótulos cortos: un primer renglón de texto que envuelve
    # llega al margen, y el que cierra sin puntuación es lo normal en cualquier ley.
    rotulos = [i for i, c in enumerate(todos) if c]
    marginales = [i for i in rotulos if todos[i][1] and len(lineas[i].strip()) < _EPIGRAFE_ENVUELTO_DESDE
                  and sigue_mayuscula(i) and not texto_en_mayusculas(i)]
    elegidos: set[int] | None = None
    if len(rotulos) < 10 or len(marginales) < 0.6 * len(rotulos):
        if not sueltos:
            return lineas, {}
        # Yucatán (`Rasgo.EPIGRAFE_EN_ROTULO_SUELTO`): en una ley sin epígrafes,
        # unos artículos adicionados los traen en el renglón del rótulo
        # ('Artículo 371 Bis. Órgano de control interno', y el texto debajo). Solo
        # un rótulo corto y sin puntuación, sin verbo ni 'deroga', con un renglón
        # en mayúscula debajo que no es otro rótulo, encabezado ni nota.
        # El rótulo con guion ('Artículo 146.- Presentada la demanda la
        # Magistrada o Magistrado' / 'Presidente del Tribunal…') es el de una ley
        # que escribe el texto a renglón seguido: lo que sigue es su primer
        # renglón, no un epígrafe.
        elegidos = {i for i in marginales
                    if not lineas[i].strip()[:todos[i][0].end()].rstrip().endswith("-")
                    and _epigrafe_suelto(todos[i][1], i, lineas, ART, notas)}
        if not elegidos:
            return lineas, {}
    salida: list[str] = []
    epigrafes: dict[int, str] = {}
    i = 0
    while i < len(lineas):
        c = todos[i]
        if (con_punto and elegidos is None and c and not c[1]
                and _epigrafe_con_punto(lineas[i].strip()[c[0].end():].strip(), i, lineas, ART, notas)):
            # Yucatán (`Rasgo.EPIGRAFE_EN_ROTULO_CON_PUNTO`): el epígrafe del
            # rótulo cierra con punto ('Artículo 30. Altas y bajas del registro
            # de servidores públicos obligados.') y el texto sigue debajo.
            c = (c[0], lineas[i].strip()[c[0].end():].strip())
        solo_largo = False
        if largo and elegidos is None and c and not c[1]:
            crudo = lineas[i].strip()[c[0].end():].strip()
            # El primer renglón de un epígrafe largo puede cerrar con coma
            # ('Artículo 149. Valor probatorio de documentales privadas, testimoniales,').
            if crudo[:1].isupper() and crudo.endswith(",") and len(crudo) <= _EPIGRAFE_MARGINAL_MAX:
                c, solo_largo = (c[0], crudo), True
        if not (c and c[1]) or texto_en_mayusculas(i) or (elegidos is not None and i not in elegidos):
            salida.append(lineas[i])
            i += 1
            continue
        m, resto = c
        ln = lineas[i].strip()
        epi, j = resto, i + 1
        k = i + 1
        while k < len(lineas) and not lineas[k].strip():
            k += 1
        sig = lineas[k].strip() if k < len(lineas) else ""
        r = None
        if (largo and elegidos is None and len(ln) >= _EPIGRAFE_LARGO_DESDE):
            r = _epigrafe_largo(resto, k, lineas, ART, notas)
        if solo_largo and not r:
            salida.append(lineas[i])
            i += 1
            continue
        if r and (solo_largo or len(ln) < _EPIGRAFE_ENVUELTO_DESDE
                  or not (sig and len(sig) <= 50 and not re.search(r"[,:;]", sig))):
            # Yucatán (`Rasgo.EPIGRAFE_EN_ROTULO_LARGO`): ver `_epigrafe_largo`.
            epi, j = r
        # El epígrafe envuelve a un segundo renglón corto y sin puntuación
        # interior (el rótulo llega casi al margen).
        elif (len(ln) >= _EPIGRAFE_ENVUELTO_DESDE and sig and len(sig) <= 50
                and not re.search(r"[,:;]", sig) and not ART.match(sig)
                and not re.match(r"(?:[IVXLCDM]+|[a-zñ]|\d+)[.)]\s", sig)
                and not (notas is not None and notas.match(sig))):
            epi, j = f"{resto} {sig}", k + 1
        elif (envuelto_en_minuscula and elegidos is None and _envuelto_en_minuscula(sig, k, lineas, ART, notas)):
            # Yucatán (`Rasgo.EPIGRAFE_EN_ROTULO_ENVUELTO_EN_MINUSCULA`): el
            # epígrafe envuelve antes del margen y sigue en minúscula ('Artículo
            # 82. Elementos para abstenerse de imponer sanciones por falta' /
            # 'administrativa no grave'), con el texto debajo en mayúscula.
            epi, j = f"{resto} {sig}", k + 1
        elif not (sig[:1].isupper() or sig[:1] == "("):
            # Sin segundo renglón de epígrafe y con texto que sigue en minúscula:
            # el rótulo es el primer renglón de un texto que envuelve.
            salida.append(lineas[i])
            i += 1
            continue
        if no_es_oracion and (_EPIGRAFE_FUTURO_RE.search(epi)
                              or (_EPIGRAFE_ARTICULO_RE.match(epi)
                                  and len(ln) >= _EPIGRAFE_ENVUELTO_DESDE)):
            # Yucatán (`Rasgo.EPIGRAFE_EN_ROTULO_NO_ES_ORACION`): es el primer
            # renglón del texto, no un epígrafe. Uno que abre con artículo solo si
            # el renglón llega al margen ('Artículo 11 Ter. Para la atención de
            # los delitos de Extorsión, la Fiscalía General'): uno corto es el
            # epígrafe ('Artículo 20. La evaluación de los educandos', Ley de
            # Educación).
            salida.append(lineas[i])
            i += 1
            continue
        previo = next((x.strip() for x in reversed(salida) if x.strip()), "")
        epigrafes[len(salida)] = epi
        if (tras_nota_es_texto and notas is not None and _cierra_nota(salida, notas)
                and not (j < len(lineas) and lineas[j].strip() == previo)):
            # Michoacán (`Rasgo.EPIGRAFE_EN_ROTULO_TRAS_NOTA_ES_TEXTO`): con la
            # nota de reforma antes del rótulo ('(REFORMADO, P.O. …)' / 'Artículo
            # 119. Homicidio de persona menor de edad'), la nota abre el artículo
            # y el epígrafe queda en el texto, entre la nota y el primer párrafo,
            # en el orden del PDF (y también en el contexto).
            salida.extend(lineas[i:j])
            i = j
            continue
        salida.append(lineas[i].strip()[:m.end()])
        i = j
        # La misma nota de reforma antes del rótulo y tras el epígrafe es una sola
        # (la de antes pasa a ser la primera línea del artículo): el epígrafe,
        # que va al contexto, no deja texto entre las dos copias.
        if (notas is not None and i < len(lineas) and previo and lineas[i].strip() == previo
                and notas.match(previo)):
            i += 1
    return salida, epigrafes


def parse_texto(clean_text: str, start: int = 1, *, huecos: bool = False,
                notas: re.Pattern | None = None,
                notas_previas: re.Pattern | None = None,
                epigrafe_max: int | None = None, estatal: bool = False,
                perfil: Perfil | None = None) -> list[Unidad]:
    """Segmenta texto ya limpio en unidades. Separado para poder probarlo sin PDF.

    La numeración se exige continua (así se descartan las citas a otros
    artículos al inicio de renglón). Con `huecos` (PDF que omite los artículos
    derogados, como varios estatales) se acepta saltar a un número mayor solo
    si ninguno de los que faltan vuelve a aparecer como artículo en el resto
    del texto: si apareciera, el salto sería una cita.

    Las fechas de reforma salen de las notas 'DOF DD-MM-AAAA' y, en una fuente
    estatal, de los renglones que casan con `notas`.

    Con `notas_previas`, las notas de reforma que el PDF pone justo antes de un
    artículo ('(REFORMADO, G.O. …)') abren ese artículo en vez de cerrar el
    anterior: quedan como su primer párrafo, en el mismo orden que en el PDF.

    `perfil` dice qué particularidades de la fuente se leen (ver perfil.py): las
    convenciones comunes a los PDF estatales y no a los de la Cámara (rótulos de
    `ARTICULO_ESTATAL_RE`, 'CÁPITULO', notas que siguen en otro renglón…) y los
    rasgos propios de cada estado. Sin perfil, `estatal` elige entre el de las
    leyes federales y el que heredan todos los estados.

    `epigrafe_max` limita el largo de un rótulo sin palabra clave: en las
    fuentes cuyos párrafos no siempre cierran con punto, el último renglón de un
    artículo ('…se atenderá el principio de paridad') parecería un epígrafe del
    siguiente y su texto se perdería.
    """
    perfil = perfil or _perfil(estatal)
    estatal, lee = perfil.estatal, perfil.lee
    ART = ARTICULO_ESTATAL_RE if estatal else ARTICULO_RE
    if lee(Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1):
        clean_text = _desde_el_articulo_1(clean_text, ART, start)
    texto = _solo_articulado(_articulos_ordinales(clean_text), perfil)
    if lee(Rasgo.UNO_COMO_I):
        # El PDF escribe a veces la 'I' por el 1 en el número ('ARTÍCULO 22I BIS').
        texto = re.sub(r"(?m)^((?:ART[ÍI]CULO|Art[íi]culo)\s+\d+)I(?=\s+(?i:bis|ter|qu[aá]ter)\b)",
                       r"\g<1>1", texto)
    if lee(Rasgo.GLIFOS_SUELTOS):
        # Glifos sueltos que el PDF deja en un renglón ('|', '.') y el título de
        # estructura que comparte renglón con el final del artículo ('…menor de
        # edad. TÍTULO SEPTIMO'): no son texto del artículo.
        # Un '.' suelto tras un renglón que no cierra ('…irregularidades' / '.' /
        # 'A).- Omisión…') es el punto final de ese renglón, que el PDF dejó caer.
        texto = re.sub(r"(?m)^(\w.*[a-záéíóúüñ])[ \t]*\n[ \t]*\.[ \t]*\n(?=[A-Z]\)[.\-])",
                       r"\1.\n", texto)
        texto = re.sub(r"(?m)^[ \t]*[|.][ \t]*\n", "", texto)
        texto = re.sub(rf"(?m)^(.*\S[.;:])[ \t]+(T[ÍI]TULO\s+(?:{_ORDINAL_MAY}))[ \t]*$",
                       r"\1\n\2", texto)
    for paso in perfil.pre_texto:
        texto = paso(texto)
    lineas = texto.splitlines()
    marginales: dict[int, str] = {}
    if lee(Rasgo.EPIGRAFE_MARGINAL):
        lineas, marginales = _epigrafes_marginales(
            lineas, ART, notas, sueltos=lee(Rasgo.EPIGRAFE_EN_ROTULO_SUELTO),
            envuelto_en_minuscula=lee(Rasgo.EPIGRAFE_EN_ROTULO_ENVUELTO_EN_MINUSCULA),
            largo=lee(Rasgo.EPIGRAFE_EN_ROTULO_LARGO), con_punto=lee(Rasgo.EPIGRAFE_EN_ROTULO_CON_PUNTO),
            no_es_oracion=lee(Rasgo.EPIGRAFE_EN_ROTULO_NO_ES_ORACION),
            tras_nota_es_texto=lee(Rasgo.EPIGRAFE_EN_ROTULO_TRAS_NOTA_ES_TEXTO))
    ultima = _ultima_aparicion(lineas, ART) if huecos else {}

    def nombre_suelto(s: str, continuacion: bool = False) -> bool:
        # Una nota de reforma de la ley estatal ('FRACCIÓN ADICIONADA G.O. CDMX
        # 27/08/25') no es el rótulo de un encabezado aunque vaya en mayúsculas.
        if estatal and notas is not None and notas.match(s):
            return False
        return _es_nombre_suelto(s, continuacion, perfil)

    def salto_valido(numero: int, i: int, resto: str) -> bool:
        """¿Se puede saltar de `esperado` a `numero` en el renglón `i`?"""
        if not huecos or numero <= esperado or _CITA_TRAS_NUMERO_RE.match(resto):
            return False
        return all(ultima.get(k, -1) < i for k in range(esperado, numero))

    unidades: list[Unidad] = []
    actual: Unidad | None = None
    # Jerarquía vigente: 'TÍTULO IV. DE LAS PERSONAS FÍSICAS', etc. El epígrafe
    # es el nivel más bajo: un apartado o un rótulo sin palabra clave ('Del
    # Consentimiento' en el Código Civil).
    jer = dict.fromkeys(NIVELES, "")
    ultimo_nivel = ""
    # (nivel, encabezado, líneas-nombre acumuladas): un encabezado espera su
    # nombre en la(s) línea(s) siguiente(s).
    pendiente: tuple[str, str, list[str]] | None = None
    esperado = start                 # número de artículo esperado (valida la secuencia)
    # Dentro de un bloque de encabezado que desemboca en el siguiente artículo,
    # sus nombres, notas ('Capítulo adicionado DOF …') y la marca '(Se deroga)'
    # de un capítulo derogado son de la estructura, no del artículo anterior.
    en_bloque = False
    nota_previa: str | bool = False
    previa = ""                      # última línea no vacía

    abiertos: set[tuple] = set()
    # Notas previas dentro de un bloque de encabezado: son del artículo que lo cierra.
    previas_bloque: list[str] = []

    def siguiente_abre(i: int) -> bool:
        """¿El siguiente renglón no vacío tras `i` abre un artículo aceptable?"""
        j = next((j for j in range(i + 1, len(lineas)) if lineas[j].strip()), None)
        return j is not None and abre_articulo(lineas[j].strip(), j)

    usa_epigrafes_cache: list[bool] = []

    def usa_epigrafes() -> bool:
        """Estatal: ¿casi todo artículo del PDF trae su epígrafe encima (sin comas,
        como el Código Fiscal de Guanajuato)? Solo entonces un rótulo con comas
        pegado a un artículo es también epígrafe, no un párrafo sin punto."""
        if not usa_epigrafes_cache:
            con = total = 0
            for j, ln in enumerate(lineas):
                if not ART.match(ln.strip()):
                    continue
                total += 1
                k = j - 1
                while k >= 0 and (not lineas[k].strip() or es_nota_bloque(lineas[k].strip())):
                    k -= 1
                if k >= 0 and es_rotulo_corto(lineas[k].strip(), epigrafe_max or 80) and (
                        nombre_suelto(lineas[k].strip())):
                    con += 1
            usa_epigrafes_cache.append(total >= 20 and con >= 0.5 * total)
        return usa_epigrafes_cache[0]

    def entra_bloque() -> None:
        """Empieza un bloque de encabezado: las notas previas que cerraban el
        artículo anterior anotan ese encabezado (su denominación, el capítulo
        adicionado), no a ningún artículo; como las notas 'Capítulo adicionado
        DOF …' de la Cámara, se quedan en la estructura."""
        _notas_al_final(actual, notas_previas)
        previas_bloque.clear()
        if lee(Rasgo.NOTA_DE_ENCABEZADO_TRAS_ARTICULO) and notas is not None and actual is not None:
            # 'Capitulo Adicionado G.O. CDMX 23/08/24' justo antes del siguiente
            # encabezado anota un encabezado, no es parte del artículo.
            lineas_a = actual.cuerpo.rstrip("\n").split("\n")
            while (len(lineas_a) > 1 and _NOTA_ENCABEZADO_RE.match(lineas_a[-1].strip())
                   and notas.match(lineas_a[-1].strip())):
                lineas_a.pop()
                while len(lineas_a) > 1 and not lineas_a[-1].strip():
                    lineas_a.pop()
            if lee(Rasgo.NOTA_DE_ENCABEZADO_CON_NOMBRE):
                lineas_a = _sin_nota_de_encabezado_con_nombre(lineas_a, notas)
            actual.cuerpo = "\n".join(lineas_a) + "\n"

    def es_nota_bloque(s: str) -> bool:
        return _es_nota_de_bloque(s) or (notas is not None and bool(notas.match(s)))

    def nota_cerrada(s: str) -> bool:
        # Puebla (`Rasgo.NOTA_CERRADA_CON_FECHA`): la nota que acaba en su fecha
        # ('… el 05/dic/2003') también cerró.
        return s.endswith((".", ")")) or (lee(Rasgo.NOTA_CERRADA_CON_FECHA)
                                           and bool(_FECHA_FINAL_RE.search(s)))

    def flush(u: Unidad | None) -> None:
        if u is not None:
            u.cuerpo = u.cuerpo.strip()
            u.fechas_reforma = fechas_reforma_en(u.cuerpo)
            if notas is not None:
                u.fechas_reforma = sorted(set(u.fechas_reforma) | set(
                    fechas_en_notas(u.cuerpo, notas)))
            primer = u.cuerpo.split("\n", 1)[0]
            u.derogado = bool(DEROGADO_RE.search(primer))
            unidades.append(u)

    def fijar(nivel: str, valor: str) -> None:
        nonlocal ultimo_nivel
        ultimo_nivel = nivel
        jer[nivel] = valor
        for inferior in NIVELES[NIVELES.index(nivel) + 1:]:
            jer[inferior] = ""                  # un nivel nuevo resetea los inferiores

    def ampliar_nombre(linea: str) -> None:
        """Suma una línea al nombre del último encabezado (nombre envuelto, o
        un subencabezado sin palabra clave tras un salto de página)."""
        if ultimo_nivel:
            v = jer[ultimo_nivel]
            jer[ultimo_nivel] = f"{v}{' ' if '. ' in v or ultimo_nivel == 'epigrafe' else '. '}{linea}"

    def es_cita_federal(s: str, am: re.Match) -> bool:
        return (not estatal and not re.search(r"[.\-:]", s[am.end(1):am.end()])
                and bool(_CITA_DE_ESTA_LEY_RE.match(s[am.end():])))

    def abre_articulo(s: str, i: int | None = None) -> bool:
        """¿`s` (renglón `i`) abre un artículo que la secuencia aceptaría ahora mismo?"""
        am = ART.match(s)
        if not am or es_cita_federal(s, am):
            return False
        numero, sufijo = int(am.group(1).replace(",", "")), bool(am.group(2) or am.group(3) or am.group(4))
        return ((numero == esperado and not sufijo)
                or (not sufijo and i is not None and salto_valido(numero, i, s[am.end():]))
                or (actual is not None and numero == actual.numero and sufijo))

    def desemboca_en_articulo(i: int, max_lineas: int = MAX_LINEAS_ENCABEZADO,
                              solo_estructura: bool = False) -> bool:
        """¿Hay un artículo aceptable en las líneas que siguen a `i`? Con
        `solo_estructura`, todas las intermedias deben ser encabezados, nombres o
        notas."""
        vistas = 0
        en_nota = False
        for j in range(i + 1, len(lineas)):
            s = lineas[j].strip()
            if not s:
                continue
            if abre_articulo(s, j):
                return True
            # El renglón que sigue a una nota sin cerrar es parte de la nota.
            sigue_nota = en_nota
            en_nota = estatal and (es_nota_bloque(s) or sigue_nota) and not nota_cerrada(s)
            if sigue_nota:
                continue
            if solo_estructura and not (
                    _es_encabezado(s) or es_nota_bloque(s) or nombre_suelto(s)
                    or nombre_suelto(s, continuacion=True)
                    or re.fullmatch(r"[IVXLCDM]+", s)
                    # Oaxaca (`Rasgo.NOMBRE_CON_PUNTO_BAJO_SU_ROTULO`): el nombre
                    # que cierra con punto justo bajo su rótulo ('Capítulo I' /
                    # 'De la Integración e Instalación del Ayuntamiento.').
                    or (lee(Rasgo.NOMBRE_CON_PUNTO_BAJO_SU_ROTULO) and s.endswith(".")
                        and not s.endswith("..") and nombre_suelto(s[:-1])
                        and not re.search(r"[.;:]\s", s)
                        and _es_encabezado(next((lineas[k].strip() for k in range(j - 1, i, -1)
                                                 if lineas[k].strip()), "")))
                    # Oaxaca (`Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO`): el nombre de
                    # un encabezado derogado, justo bajo su rótulo ('TITULO
                    # PRIMERO' / 'Disposiciones preliminares. Se deroga.') o tras
                    # la nota del nombre de arriba.
                    or (lee(Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO)
                        and (m_derogado := _NOMBRE_DEROGADO_RE.fullmatch(s)) is not None
                        and nombre_suelto(m_derogado.group(1))
                        and (lambda a: _es_encabezado(a) or es_nota_bloque(a))(
                            next((lineas[k].strip() for k in range(j - 1, i, -1)
                                  if lineas[k].strip()), "")))):
                return False
            # Encabezados, notas y nombres entre corchetes no cuentan: un bloque
            # Libro/Título/Capítulo con sus notas de reforma e invalidez puede
            # pasar de MAX_LINEAS_ENCABEZADO renglones y aun así es estructura.
            if (_es_encabezado(s) or es_nota_bloque(s)
                    or (s.startswith("[") and len(s) < 150
                        and not re.match(r"\[\s*Art[ií]culo\b", s)
                        and not MARCA_FORMULA_RE.match(s))):
                continue
            vistas += 1
            if vistas >= max_lineas:
                return False
        return False

    def sigue_a_derogado(i: int) -> bool:
        """¿El artículo que precede al renglón `i` está derogado entero
        ('Artículo 1,335.- (Se deroga).' y su nota)? No tiene párrafos: lo que
        le sigue es un rótulo, por largo que sea."""
        cuerpo = []
        for k in range(i - 1, max(i - 1 - MAX_LINEAS_ENCABEZADO, -1), -1):
            s = lineas[k].strip()
            if ART.match(s):
                return bool(_ARTICULO_DEROGADO_RE.search(" ".join([s] + cuerpo[::-1])))
            if s and not es_nota_bloque(s) and not _NOTA_DE_DEROGADO_RE.match(s):
                cuerpo.append(s)
        return False

    def parrafo_hasta_articulo(i: int) -> bool:
        """¿Los renglones desde `i` hasta el siguiente artículo, encabezado o
        nota forman un párrafo sin punto final, y no un rótulo? Una nota de la
        Cámara sobre el título que sigue ('Nota: Por Decreto DOF …') es prosa,
        pero no del artículo anterior; un encabezado con su nombre largo
        ('Capítulo III BIS' / 'Suspensión, Extinción, Revocación…') tampoco."""
        if lineas[i].strip().startswith("Nota:") or _ABRE_ENCABEZADO_RE.match(lineas[i].strip()):
            return False
        if sigue_a_derogado(i):
            return False
        renglones = []
        corte = None
        tras_nota = False
        for j in range(i, len(lineas)):
            s = lineas[j].strip()
            if j > i and (abre_articulo(s, j) or _es_encabezado(s) or es_nota_bloque(s)):
                corte = s if abre_articulo(s, j) else None
                tras_nota = corte is None and es_nota_bloque(s) and nota_y_articulo(j - 1)
                break
            renglones.append(s)
        # Guanajuato (`Rasgo.EPIGRAFE_EN_FUTURO_ENVUELTO_O_ANOTADO`): el mismo
        # epígrafe corto con verbo en futuro, envuelto en dos renglones
        # ('Acciones de desarrollo urbano que contendrán' / 'los programas
        # estatal y municipales') o con la nota de reforma del artículo entre él
        # y el rótulo ('Capítulos que contendrán los programas' / '(REFORMADO,
        # P.O. …)' / 'Artículo 41.').
        if (lee(Rasgo.EPIGRAFE_EN_FUTURO_ENVUELTO_O_ANOTADO) and usa_epigrafes()
                and (corte is not None or tras_nota)
                and 1 <= len(renglones) <= 2 and all(renglones)
                and len(" ".join(renglones).split()) <= EPIGRAFE_MAX_PALABRAS
                and not any(re.search(r"[.;:,]", r) for r in renglones)):
            return False
        # Guanajuato (`Rasgo.EPIGRAFE_CON_VERBO_EN_FUTURO`): en una ley donde casi
        # todo artículo lleva epígrafe, el de un renglón justo encima del artículo
        # puede llevar un verbo en futuro ('Normas administrativas de observancia
        # general que se podrán emitir' / 'Artículo 297.'): es su epígrafe.
        if (lee(Rasgo.EPIGRAFE_CON_VERBO_EN_FUTURO) and corte is not None
                and len(renglones) == 1 and usa_epigrafes()
                and len(renglones[0].split()) <= EPIGRAFE_MAX_PALABRAS
                and not re.search(r"[.;:,]", renglones[0])):
            return False
        return es_prosa(" ".join(renglones), rotulos_largos=usa_epigrafes())

    def oraciones_hasta_articulo(i: int) -> bool:
        """Estatal: ¿entre el renglón `i` y el siguiente artículo hay un renglón
        con un fin de oración a media línea ('…supervisión. Las personas …')? Un
        epígrafe no lo tiene: es un párrafo sin punto final, no un rótulo."""
        for j in range(i, len(lineas)):
            s = lineas[j].strip()
            if j > i and abre_articulo(s, j):
                return False
            if (s and not es_nota_bloque(s)
                    and re.search(r"[a-záéíóúñ)]\.\s+[A-ZÁÉÍÓÚÑ]", s)):
                return True
        return False

    def nota_y_articulo(i: int) -> bool:
        """¿Tras el renglón `i` van una o más notas de reforma y luego un artículo?"""
        j = next((j for j in range(i + 1, len(lineas)) if lineas[j].strip()), None)
        return (j is not None and es_nota_bloque(lineas[j].strip())
                and desemboca_en_articulo(i, max_lineas=3, solo_estructura=True))

    def nivel_de(s: str) -> str | None:
        if lee(Rasgo.ENCABEZADO_CON_PUNTO) and re.fullmatch(r"(?:T[íi]tulo|Cap[íi]tulo|Secci[óo]n|Libro|T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N)\s.*[^.]\.", s):
            s = s[:-1]                  # 'Título Séptimo Bis.' (Código Electoral de Jalisco)
        if (TITULO_RE.match(s) or LIBRO_RE.match(s) or PARTE_RE.match(s)) and (
                actual is None or len(s) < 35):
            return "titulo"
        if (CAPITULO_ESTATAL_RE if estatal else CAPITULO_RE).match(s) and (
                actual is None or len(s) < 30):
            return "capitulo"
        if SECCION_RE.match(s) and (actual is None or len(s) < 35):
            return "seccion"
        if APARTADO_RE.match(s):
            return "epigrafe"
        if lee(Rasgo.ORDINAL_VIGESIMO):
            m = _ENCABEZADO_VIGESIMO_RE.fullmatch(s)
            if m:
                return _NIVEL_DE_PALABRA[(m.group(1) or m.group(2))[:3].upper()]
        if lee(Rasgo.ORDINAL_UNDECIMO_O_UNICO):
            m = _ENCABEZADO_UNDECIMO_RE.fullmatch(s)
            if m:
                return _NIVEL_DE_PALABRA[(m.group(1) or m.group(2))[:3].upper()]
        return None

    for i, raw in enumerate(lineas):
        line = raw.rstrip()
        stripped = line.strip()
        if (pendiente is not None or en_bloque) and MARCA_AGUA_RE.fullmatch(stripped):
            continue
        anterior, previa = previa, (stripped or previa)

        # ¿La línea anterior fue un encabezado esperando su nombre (línea siguiente)?
        if pendiente is not None:
            if not stripped:
                continue                                            # salta blancos entre número y nombre
            nivel, encabezado, partes = pendiente
            # Encabezado en MAYÚSCULAS (Cámara) → nombre en MAYÚSCULAS, una línea;
            # Title-case (normateca SAT) → nombre Title-case, hasta dos líneas
            # (los nombres largos envuelven: 'De las Facultades previstas en…').
            estricto = encabezado.isupper()
            # La nota que anota la denominación del encabezado y va entre su
            # número y su nombre ('CAPITULO CUARTO' / '(REFORMADA SU DENOMINACION,
            # P.O. …)' / 'Del Impuesto ….') es de la estructura, no del artículo.
            if (lee(Rasgo.NOTA_DE_DENOMINACION) and not partes and es_nota_bloque(stripped)
                    and "DENOMINACI" in stripped.upper()
                    and stripped.count("(") == stripped.count(")")
                    and desemboca_en_articulo(i, 4)):
                continue
            # Un nombre en MAYÚSCULAS bajo un encabezado en Title-case ('Sección XVI'
            # / 'MÁQUINAS Y APARATOS…') puede envolver en tres renglones.
            en_mayusculas = bool(partes) and all(
                p.isupper() for p in (*partes, stripped)) and not partes[-1].endswith((".", ";", ":"))
            acumulable = not partes or (
                not estricto and len(partes) < (MAX_LINEAS_NOMBRE if en_mayusculas else 2))
            if (acumulable and _es_nombre_encabezado(stripped, estricto=estricto, estatal=estatal)
                    and not (estatal and es_nota_bloque(stripped))):
                pendiente = (nivel, encabezado, partes + [stripped])
                continue
            # Muchas leyes de la Cámara ponen el encabezado en MAYÚSCULAS y el
            # nombre en caja normal ('CAPITULO IV' / 'Rescisión de las relaciones
            # de trabajo'), a veces envuelto en varias líneas. Sin la caja como
            # señal, la prueba es que el bloque desemboque en el siguiente
            # artículo: así no se confunde con texto del artículo anterior.
            # Un nombre entre corchetes ('[De la Integración … de las Entidades' /
            # 'Federativas, así como de los Ayuntamientos]') sigue hasta el ']'.
            corchete_abierto = bool(partes) and partes[0].startswith("[") and not any(
                "]" in p for p in partes)
            if corchete_abierto and len(partes) < MAX_LINEAS_NOMBRE and (
                    not stripped.endswith((".", ";", ":")) or stripped.endswith("]")) and (
                    "DOF" not in stripped) and not ART.match(stripped):
                pendiente = (nivel, encabezado, partes + [stripped])
                continue
            if estricto and len(partes) < MAX_LINEAS_NOMBRE and nombre_suelto(
                    stripped, continuacion=bool(partes)) and desemboca_en_articulo(i):
                pendiente = (nivel, encabezado, partes + [stripped])
                continue
            # Oaxaca (`Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO`): el nombre derogado
            # de un renglón, aunque sea largo ('CAPITULO I' / 'De los efectos de
            # la patria potestad respecto de la persona de los hijos. Se
            # deroga.'), con su nota y el artículo (o el bloque) debajo.
            if (lee(Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO) and not partes
                    and (m_derogado := _NOMBRE_DEROGADO_RE.fullmatch(stripped)) is not None
                    and nombre_suelto(m_derogado.group(1)) and nota_y_articulo(i)):
                pendiente = (nivel, encabezado, [stripped])
                continue
            # Oaxaca (`Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO`): el último renglón
            # del nombre derogado que envuelve ('CAPITULO V' / 'De la tutela
            # legítima de los menores abandonados' / 'y de los acogidos por
            # alguna persona, o depositados' / 'en establecimientos de
            # beneficencia. Se deroga.'), con su nota o el artículo debajo.
            if (lee(Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO) and partes
                    and len(partes) < MAX_LINEAS_NOMBRE
                    and not partes[-1].endswith((".", ";", ":"))
                    and (m_derogado := _NOMBRE_DEROGADO_RE.fullmatch(stripped)) is not None
                    and nombre_suelto(m_derogado.group(1), continuacion=True)
                    and (nota_y_articulo(i) or siguiente_abre(i))):
                pendiente = (nivel, encabezado, partes + [stripped])
                continue
            # Puebla (`Rasgo.NOMBRE_DEROGADO_DE_ENCABEZADO`): el encabezado derogado
            # lleva por nombre 'Sección derogada', sin fecha ('SECCIÓN QUINTA473' /
            # 'Sección derogada' / su nota al pie / 'Artículo 3318'), que tiene
            # forma de nota de reforma pero es su nombre.
            if (lee(Rasgo.NOMBRE_DEROGADO_DE_ENCABEZADO) and not partes
                    and re.fullmatch(r"(?:Secci[óo]n|Cap[íi]tulo|T[íi]tulo|Libro)\s+derogad[oa]\.?", stripped)
                    and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO, solo_estructura=True)):
                pendiente = (nivel, encabezado, [stripped])
                continue
            # Federal: el nombre en mayúsculas que envuelve y cierra con punto
            # ('DE LAS AUTORIDADES … DE LA AGROINDUSTRIA DE' / 'LA CAÑA DE
            # AZÚCAR.'), con otro encabezado o el artículo justo debajo.
            if (not estatal and estricto and partes and len(partes) < MAX_LINEAS_NOMBRE
                    and partes[-1].isupper() and not partes[-1].endswith((".", ";", ":"))
                    and stripped.isupper() and stripped.endswith(".") and not stripped.endswith("..")
                    and _es_nombre_encabezado(stripped[:-1], True, False)
                    and (siguiente_abre(i) or nivel_de(
                        next((x.strip() for x in lineas[i + 1:] if x.strip()), "")))):
                pendiente = (nivel, encabezado, partes + [stripped])
                continue
            # Un rótulo de dos partes que cierra con punto ('De los contratos
            # preparatorios.- La promesa.') también es nombre si el artículo sigue
            # justo debajo; una oración ('Las personas morales deberán …') no.
            if (lee(Rasgo.NOMBRE_DE_DOS_PARTES) and estricto and not partes and stripped.endswith(".") and ".- " in stripped
                    and nombre_suelto(stripped[:-1]) and siguiente_abre(i)):
                pendiente = (nivel, encabezado, [stripped])
                continue
            # Estatal: un encabezado con punto ('CAPITULO UNICO.') lleva su nombre en
            # caja normal con punto ('Declaración de estado de interdicción.') y el
            # artículo va justo debajo.
            if (lee(Rasgo.NOMBRE_TRAS_ENCABEZADO_CON_PUNTO) and estricto and not partes and encabezado.rstrip().endswith(".")
                    and stripped.endswith(".") and not stripped.endswith("..")
                    and len(stripped) <= 80 and not re.search(r"[.;:]\s", stripped)
                    and not es_nota_bloque(stripped) and not ART.match(stripped)
                    and nombre_suelto(stripped[:-1]) and siguiente_abre(i)):
                pendiente = (nivel, encabezado.rstrip().rstrip("."), [stripped])
                continue
            # Estatal: el nombre que un salto de página parte en una conjunción o
            # artículo ('Del Fraccionamiento y' / … / 'la Urbanización Del Suelo.')
            # sigue en minúscula y cierra con punto; el artículo va justo debajo.
            if (lee(Rasgo.NOMBRE_PARTIDO_EN_CONJUNCION) and partes and not estricto and len(partes) == 1
                    and re.search(r"\b(?:y|e|o|u|de|del|la|las|el|los|al|en|con|por|para)$",
                                  partes[0])
                    and stripped[:1].islower()
                    and ((stripped.endswith(".") and not stripped.endswith(".."))
                         or not stripped.endswith((".", ";", ":", ",", ")")))
                    and len(stripped) <= 60
                    and not es_nota_bloque(stripped) and not ART.match(stripped)
                    and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO, solo_estructura=True)):
                pendiente = (nivel, encabezado, [*partes, stripped])
                continue
            # Estatal: el nombre de un capítulo en caja normal que envuelve en un
            # segundo renglón en minúscula y cierra con punto ('Disposiciones sobre
            # testamentarias … no' / 'exceda de la cuantía … de este Código.'); el
            # artículo va justo debajo.
            if (lee(Rasgo.NOMBRE_ENVUELTO_EN_MINUSCULA) and len(partes) == 1 and not partes[0].endswith((".", ";", ":", ",", ")"))
                    and not partes[0].isupper() and stripped[:1].islower()
                    and stripped.endswith(".") and not stripped.endswith("..")
                    and len(stripped) <= 100 and not es_nota_bloque(stripped)
                    and not ART.match(stripped) and not re.search(r"[.;:]\s", stripped)
                    and (siguiente_abre(i)
                         # Yucatán (`Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA`): la nota
                         # del capítulo va entre el nombre y el artículo.
                         or (lee(Rasgo.NOMBRE_ENVUELTO_ANTES_DE_NOTA) and nota_y_articulo(i)))):
                pendiente = (nivel, encabezado, [*partes, stripped])
                continue
            # Estatal: 'Capítulo IV' / 'De la financiación y del fomento.' — el
            # nombre en caja normal que cierra con punto, de un renglón y con el
            # artículo justo debajo.
            # El artículo puede ir tras una nota de reforma ('(ADICIONADO, P.O. …)'),
            # y el nombre envolver a un segundo renglón.
            if (lee(Rasgo.NOMBRE_CON_PUNTO) and len(partes) <= 1 and stripped.endswith(".")
                    and not stripped.endswith("..")
                    and (es_rotulo_corto(stripped) or (not partes and len(stripped) <= 80))
                    and _es_nombre_encabezado(stripped[:-1], False, True)
                    and not stripped.isupper() and not es_nota_bloque(stripped)
                    and ((not estricto and siguiente_abre(i)) or nota_y_articulo(i))):
                pendiente = (nivel, encabezado, [*partes, stripped])
                continue
            # Federal: 'CAPITULO IV' / 'De la Consignación Mercantil.' — el nombre
            # de un solo renglón que cierra con punto, con el artículo (o la nota
            # del encabezado y el artículo) justo debajo. Sin esto quedaba como
            # último párrafo del artículo anterior. La inicial de una abreviatura
            # ('Del H. Consejo Universitario y sus Comisiones.') no cierra oración.
            if (not estatal and not partes and stripped.endswith(".") and not stripped.endswith("..")
                    and len(stripped) <= 80 and not re.search(r"(?<!\b[A-Z])\.\s|[;:]\s", stripped)
                    and not _ORACION_RE.search(stripped)
                    and _es_nombre_encabezado(stripped[:-1], False, True)
                    and not es_nota_bloque(stripped) and not ART.match(stripped)
                    and (siguiente_abre(i) or nota_y_articulo(i)
                         # …o el encabezado de su primera sección ('Capítulo VII' /
                         # 'Del Consejo Federal de Desarrollo Policial.' / 'Sección Primera.').
                         or nivel_de(_encabezado_llano(
                             next((x.strip() for x in lineas[i + 1:] if x.strip()), ""), stripped)))):
                pendiente = (nivel, encabezado, [stripped])
                continue
            # Estatal: el nombre de un Título en caja normal que cierra con punto
            # ('TÍTULO DÉCIMO' / 'Del Tribunal de Conciliación y Arbitraje.') y al
            # que sigue el encabezado de su primer capítulo o sección.
            if (lee(Rasgo.NOMBRE_DE_TITULO_CON_PUNTO) and estricto and nivel == "titulo" and not partes
                    and stripped.endswith(".") and not stripped.endswith("..")
                    and es_rotulo_corto(stripped) and not stripped.isupper()
                    and _es_nombre_encabezado(stripped[:-1], False, True)
                    and not es_nota_bloque(stripped)
                    and nivel_de(next((x.strip() for x in lineas[i + 1:] if x.strip()), ""))
                    in ("capitulo", "seccion")):
                pendiente = (nivel, encabezado, [stripped])
                continue
            # Jalisco, Chiapas (`Rasgo.NOMBRE_CON_PUNTO_ANTES_DE_ARTICULO_O_ENCABEZADO`):
            # el nombre en caja normal que cierra con punto, con el artículo (o
            # un encabezado de nivel inferior) justo debajo, aunque el rótulo
            # vaya en MAYÚSCULAS ('CAPÍTULO I' / 'Ataques a las Vías de
            # Comunicación.') o el nombre sea de un Título en caja normal.
            if (lee(Rasgo.NOMBRE_CON_PUNTO_ANTES_DE_ARTICULO_O_ENCABEZADO) and not partes
                    and stripped.endswith(".") and not stripped.endswith("..")
                    and es_rotulo_corto(stripped) and not stripped.isupper()
                    and not re.search(r"[.;:]\s", stripped)
                    and _es_nombre_encabezado(stripped[:-1], False, True)
                    and not es_nota_bloque(stripped) and not ART.match(stripped)
                    and (siguiente_abre(i) or nota_y_articulo(i)
                         or (NIVELES.index(nivel_de(next((x.strip() for x in lineas[i + 1:]
                                                           if x.strip()), "")) or nivel)
                             > NIVELES.index(nivel)
                             and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO,
                                                       solo_estructura=True)))):
                pendiente = (nivel, encabezado, [stripped])
                continue
            # Oaxaca (`Rasgo.NOMBRE_CON_COMAS_BAJO_SU_ROTULO`): 'CAPITULO II' /
            # 'Conspiración, sedición y otros desórdenes públicos.' / artículo, o
            # el nombre que envuelve tras la coma en un renglón en minúscula.
            # El que envuelve en varios renglones ('TITULO SEXTO.' / 'Delitos
            # contra la dignidad … de las personas' / 'menores de edad o de quienes
            # no tienen la capacidad' / 'para comprender el significado del
            # hecho.') puede tener debajo el rótulo de su primer capítulo.
            if (lee(Rasgo.NOMBRE_CON_COMAS_BAJO_SU_ROTULO) and estricto
                    and ((not partes and "," in stripped)
                         or (partes and len(partes) < MAX_LINEAS_NOMBRE
                             and not partes[-1].endswith((".", ";", ":"))
                             and not partes[-1].isupper() and stripped[:1].islower()))
                    and stripped.endswith(".") and not stripped.endswith("..")
                    and len(stripped) <= 120 and not re.search(r"[.;:]\s", stripped)
                    and not es_nota_bloque(stripped) and not ART.match(stripped)
                    and nombre_suelto(stripped[:-1], continuacion=bool(partes))
                    and (siguiente_abre(i) or nota_y_articulo(i)
                         or (partes and _es_encabezado(
                             next((x.strip() for x in lineas[i + 1:] if x.strip()), ""))
                             and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO,
                                                       solo_estructura=True)))):
                pendiente = (nivel, encabezado, [*partes, stripped])
                continue
            pendiente = None
            nombre = " ".join(partes)
            # 'TÍTULO IV. DE LAS PERSONAS FÍSICAS'; sin nombre: solo número.
            fijar(nivel, f"{encabezado}. {nombre}" if nombre else encabezado)
            # no 'continue': esta línea puede ser un artículo u otro encabezado

        nivel = nivel_de(_encabezado_llano(stripped, anterior) if not estatal else stripped)
        # 'Sección XVI' en Title-case dentro de una tabla (LIGIE) que no desemboca
        # en un artículo no es estructura: es texto del artículo en curso. Sacarlo
        # dejaría un hueco en medio de un párrafo.
        if (nivel and actual is not None and not en_bloque and not stripped.isupper()
                and not desemboca_en_articulo(i)):
            nivel = None
        # Chiapas (`Rasgo.ENCABEZADO_A_MEDIA_ORACION`): 'TITULO TERCERO.' tras un
        # renglón que no cierra la oración ('…CONFORME AL CAPITULO III,') y con
        # el artículo justo debajo es la cita con que termina el párrafo.
        if (nivel and lee(Rasgo.ENCABEZADO_A_MEDIA_ORACION) and actual is not None
                and not en_bloque and anterior and (anterior[-1].isalnum() or anterior.endswith(","))
                and not ART.match(anterior) and siguiente_abre(i)):
            nivel = None
        if nivel:
            pendiente = (nivel, stripped, [])
            if en_bloque:
                previas_bloque.clear()          # anotaban la estructura de arriba
            elif actual is not None and desemboca_en_articulo(i):
                entra_bloque()
                en_bloque = True
            continue

        # Estatal: el nombre en MAYÚSCULAS de un título sin su rótulo ('DELITOS CONTRA
        # LA PAZ Y SEGURIDAD DE LAS PERSONAS.'), tras la nota que lo anota y antes de
        # un capítulo que desemboca en el artículo siguiente: estructura, no texto
        # del artículo anterior.
        if (lee(Rasgo.TITULO_SIN_ROTULO) and actual is not None and not en_bloque and notas_previas is not None
                and stripped.isupper() and stripped.endswith(".") and len(stripped) <= 120
                and not stripped.endswith("..") and es_nota_bloque(anterior)
                and not _nota_abierta(anterior)
                and _NOTA_TITULO_RE.search(anterior)
                and (sig := next((lineas[j].strip() for j in range(i + 1, len(lineas))
                                  if lineas[j].strip()), ""))
                and nivel_de(sig) in ("titulo", "capitulo", "seccion")
                and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO, solo_estructura=True)):
            fijar("titulo", stripped)
            entra_bloque()
            en_bloque = True
            continue

        # Oaxaca (`Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO`): el epígrafe derogado
        # tras la nota del capítulo, con su propia nota y el artículo debajo
        # ('CAPITULO III' / 'Del contrato de matrimonio… Se deroga.' / nota /
        # 'Disposiciones Generales. Se deroga.' / nota / 'Artículo 177.-').
        if (lee(Rasgo.NOMBRE_DEROGADO_BAJO_SU_ROTULO) and actual is not None
                and pendiente is None and es_nota_bloque(anterior)
                and (m_derogado := _NOMBRE_DEROGADO_RE.fullmatch(stripped)) is not None
                and nombre_suelto(m_derogado.group(1)) and nota_y_articulo(i)):
            fijar("epigrafe", stripped)
            if not en_bloque:
                entra_bloque()
                en_bloque = True
            continue
        # Michoacán (`Rasgo.NOMBRE_TRAS_NOTA_DE_DEROGACION`): el nombre en
        # MAYÚSCULAS de una sección derogada sin su rótulo ('(DEROGADA CON LOS
        # ARTÍCULOS QUE LA INTEGRAN, P.O. 16 DE' / 'NOVIEMBRE DE 2012)' / 'DEL
        # CONSEJO CONSULTIVO' / 'ARTÍCULO 199. …'): estructura, con su nota.
        if (lee(Rasgo.NOMBRE_TRAS_NOTA_DE_DEROGACION) and actual is not None and not en_bloque
                and stripped.isupper() and len(stripped) <= 120 and stripped[-1:].isalpha()
                and not ART.match(stripped) and not es_nota_bloque(stripped)
                and _cierra_nota([x for x in lineas[max(0, i - 6):i]], _NOTA_DE_DEROGACION_DE_ENCABEZADO_RE)
                and (siguiente_abre(i) or (
                    (sig := next((lineas[j].strip() for j in range(i + 1, len(lineas))
                                  if lineas[j].strip()), "")).isupper()
                    and sig[-1:].isalpha() and len(sig) <= 60 and not ART.match(sig)
                    and not es_nota_bloque(sig) and not _es_encabezado(sig)
                    and siguiente_abre(next(j for j in range(i + 1, len(lineas)) if lineas[j].strip()))))):
            fijar("epigrafe", stripped)
            entra_bloque()
            en_bloque = True
            continue
        # Jalisco (`Rasgo.DEROGADO_ANTES_DE_ENCABEZADO`): 'Derogado' solo en su
        # renglón, justo antes del encabezado de un capítulo derogado, es de la
        # estructura.
        if (lee(Rasgo.DEROGADO_ANTES_DE_ENCABEZADO) and actual is not None and not en_bloque
                and re.fullmatch(r"Derogad[oa]", stripped)
                and nivel_de(next((x.strip() for x in lineas[i + 1:] if x.strip()), ""))
                and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO, solo_estructura=True)):
            entra_bloque()
            en_bloque = True
            nota_previa = stripped
            continue
        # Chiapas (`Rasgo.EPIGRAFE_MAYUSCULAS_CON_PUNTO`): 'DE LA FIJACION DE LA
        # LITIS.' / 'ARTÍCULO 278.-', tras un fin de oración.
        if (lee(Rasgo.EPIGRAFE_MAYUSCULAS_CON_PUNTO) and actual is not None and not en_bloque
                and _EPIGRAFE_MAYUSCULAS_RE.fullmatch(stripped)
                and (len(stripped.split()) <= 3 or re.match(r"DEL?\s", stripped))
                and not re.search(r"\b(?:SE|SER[AÁ]N?|ES|SON|PUEDE|DEBE|HAR[AÁ]N?)\b", stripped)
                and anterior.endswith(".") and not ART.match(anterior)
                and (siguiente_abre(i) or nota_y_articulo(i))):
            fijar("epigrafe", stripped)
            entra_bloque()
            en_bloque = True
            continue

        if actual is not None and not en_bloque and stripped and (
                # Subencabezado sin palabra clave: un numeral solo ('III' en la
                # Ley Aduanera) o un rótulo tras el final del artículo ('Del
                # Consentimiento', Código Civil), seguidos solo de estructura
                # hasta el siguiente artículo.
                (re.fullmatch(r"[IVXLCDM]+", stripped)
                 and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO, solo_estructura=True))
                or ((nombre_suelto(stripped)
                     # Yucatán: 'Carrera Judicial.' / 'Epígrafe reformado DO …' /
                     # 'Artículo 115.- …': el epígrafe con punto y su nota.
                     or (lee(Rasgo.EPIGRAFE_CON_PUNTO_ANTES_DE_SU_NOTA)
                         and _epigrafe_con_punto_y_su_nota(stripped, i, lineas, es_nota_bloque)
                         and nombre_suelto(stripped[:-1])
                         and nota_y_articulo(i)))
                    and (not stripped.endswith(",")
                         # Epígrafe envuelto que cierra su primer renglón con coma.
                         or (usa_epigrafes() and _rotulo_con_comas_antes_de_articulo(
                             stripped, anterior, lineas, i, ART, lee(Rasgo.EPIGRAFE_CON_COMAS), es_nota_bloque,
                             tras_particula=lee(Rasgo.EPIGRAFE_PARTIDO_TRAS_PARTICULA),
                             junto_a_derogado=lee(Rasgo.EPIGRAFE_CON_COMAS_JUNTO_A_DEROGADO),
                             partido_en_mayuscula=lee(Rasgo.EPIGRAFE_PARTIDO_EN_MAYUSCULA))))
                    # 'Derogado' tras la última fracción es texto del artículo.
                    and not (lee(Rasgo.DEROGADO_FINAL_ES_TEXTO) and MARCA_DEROGADO_RE.fullmatch(stripped))
                    and (epigrafe_max is None or es_rotulo_corto(stripped, epigrafe_max)
                         or (usa_epigrafes() and _rotulo_con_comas_antes_de_articulo(
                             stripped, anterior, lineas, i, ART, lee(Rasgo.EPIGRAFE_CON_COMAS), es_nota_bloque,
                             tras_particula=lee(Rasgo.EPIGRAFE_PARTIDO_TRAS_PARTICULA),
                             junto_a_derogado=lee(Rasgo.EPIGRAFE_CON_COMAS_JUNTO_A_DEROGADO),
                             partido_en_mayuscula=lee(Rasgo.EPIGRAFE_PARTIDO_EN_MAYUSCULA))))
                    and (anterior.endswith((".", ";", ":")) or es_nota_bloque(anterior)
                         # Yucatán: '…después de verificada la partición.”' (la
                         # comilla de cierre de la fuente) también cierra la oración.
                         or (lee(Rasgo.EPIGRAFE_TRAS_COMILLA_DE_CIERRE)
                             and anterior.endswith((".”", '."')))
                         # Estatal: un artículo derogado en una sola línea
                         # ('Artículo 28. (DEROGADO, P.O. …)') y su epígrafe
                         # marginal, con el artículo siguiente debajo.
                         or (lee(Rasgo.EPIGRAFE_TRAS_DEROGADO) and anterior.endswith(")") and ART.match(anterior)
                             and re.search(r"\(DEROGAD[OA]\b", anterior)
                             and _articulo_justo_despues(lineas, i, abre_articulo))
                         # Estatal: el párrafo que el PDF deja sin punto final y
                         # un epígrafe con su nota de reforma y el artículo debajo.
                         or (lee(Rasgo.EPIGRAFE_TRAS_PARRAFO_SIN_PUNTO) and anterior[-1:].isalpha() and not stripped.isupper()
                             and (nota_y_articulo(i) or (
                                 usa_epigrafes() and _articulo_justo_despues(lineas, i, abre_articulo)))
                             and not _FIN_DE_ORACION_ABIERTA_RE.search(anterior))
                         # Puebla (`Rasgo.EPIGRAFE_MAYUSCULAS_TRAS_FRACCION_ABIERTA`):
                         # la última fracción sin punto final ('…concurso del
                         # deudor; o,', '…interrumpir la prescripción') y el
                         # epígrafe en MAYÚSCULAS ('SIMULACIÓN DE ACTOS
                         # JURÍDICOS') con el rótulo del artículo justo debajo.
                         or (lee(Rasgo.EPIGRAFE_MAYUSCULAS_TRAS_FRACCION_ABIERTA)
                             and stripped.isupper() and stripped[-1:].isalpha()
                             and (anterior[-1:].isalpha() or anterior.endswith(","))
                             and not anterior.isupper() and not ART.match(anterior)
                             and _articulo_justo_despues(lineas, i, abre_articulo)))
                    # La segunda línea de una nota envuelta ('DE 2024)') no es un rótulo.
                    and not (lee(Rasgo.NOTA_ENVUELTA_NO_ES_ROTULO) and es_nota_bloque(anterior) and _nota_abierta(anterior))
                    and not (lee(Rasgo.EPIGRAFE_SIN_ORACIONES) and oraciones_hasta_articulo(i))
                    and desemboca_en_articulo(i, MAX_LINEAS_ENCABEZADO, solo_estructura=True)
                    and not parrafo_hasta_articulo(i))):
            fijar("epigrafe", stripped)
            entra_bloque()
            en_bloque = True
            continue

        if (lee(Rasgo.NOTA_SIGUE_EN_BLOQUE) and en_bloque and nota_previa and stripped
                and not nota_cerrada(nota_previa)
                and not abre_articulo(stripped, i)
                # Veracruz: 'Se deroga' (del capítulo) y la nota previa del
                # artículo debajo, entera en su renglón: no es la misma nota.
                and not (lee(Rasgo.NOTA_TRAS_DEROGA_DE_ENCABEZADO) and notas_previas is not None
                         and MARCA_DEROGADO_RE.fullmatch(nota_previa)
                         and notas_previas.match(stripped)
                         and not _nota_abierta(stripped))):
            nota_previa = stripped      # la nota sigue: 'ARTÍCULO 14 DE LAS DISPOSICIONES …'
            continue
        if (lee(Rasgo.NOTA_DEL_EDITOR_SIGUE) and en_bloque and previas_bloque and stripped
                and _nota_abierta(previas_bloque[-1]) and not abre_articulo(stripped, i)):
            previas_bloque[-1] += "\n" + stripped     # la nota del editor sigue
            continue
        if (lee(Rasgo.NOTA_DE_ENCABEZADO_PARTIDA) and en_bloque and stripped.startswith("(") and stripped.isupper()
                and stripped.endswith(",") and _nota_abierta(stripped)
                and not abre_articulo(stripped, i)
                and (sig_n := next((lineas[j].strip() for j in range(i + 1, len(lineas))
                                    if lineas[j].strip()), ""))
                and re.match(r"(?:P|G|D)\.\s?O\.", sig_n)):
            # Nota de reforma de un encabezado partida en dos renglones
            # ('(ADICIONADA CON LOS ARTÍCULOS QUE LA INTEGRAN,' / 'P.O. 27 DE
            # DICIEMBRE DE 2011)') dentro del bloque: es de la estructura.
            previas_bloque.append(stripped)
            continue
        if en_bloque and not ART.match(stripped):
            if not stripped:
                continue
            if previas_bloque and _nota_abierta(previas_bloque[-1]):
                previas_bloque[-1] += "\n" + stripped     # la nota previa sigue
                continue
            if notas_previas is not None and notas_previas.match(stripped):
                previas_bloque.append(stripped)
                continue
            # Estatal: la nota del editor ('N. DE E. …', en varios renglones) tras
            # el nombre de la estructura es del artículo que sigue, no parte de
            # ese nombre (sus renglones van en mayúsculas, como un nombre).
            if (lee(Rasgo.NOTA_DEL_EDITOR_TRAS_NOMBRE) and notas_previas is not None and _NOTA_EDITOR_RE.match(stripped)
                    and not nota_previa and ultimo_nivel):
                previas_bloque.append(stripped)
                continue
            if es_nota_bloque(stripped):
                nota_previa = stripped
                continue
            if nota_previa and (stripped[:1].islower()
                                or not nota_cerrada(nota_previa)):
                nota_previa = stripped                      # la nota sigue en otra línea
                continue
            nota_previa = False
            # Estatal: el nombre en MAYÚSCULAS que envuelve en varios renglones y
            # cierra con punto ('…O VALES DE CANJE.') sigue siendo el nombre.
            nombre_mayusculas = (
                lee(Rasgo.NOMBRE_EN_MAYUSCULAS_ENVUELTO) and ultimo_nivel and stripped.isupper()
                and not anterior.endswith((".", ";", ":")) and anterior.isupper()
                and _es_nombre_encabezado(stripped, True, True)
                and desemboca_en_articulo(i))
            if (nombre_suelto(stripped) or nombre_suelto(stripped, continuacion=True)
                    or nombre_mayusculas
                    or re.fullmatch(r"[IVXLCDM]+", stripped)):
                ampliar_nombre(stripped)
                previas_bloque.clear()
                continue

        if lee(Rasgo.LETRA_SIN_ARTICULO) and actual is not None and not en_bloque and not ART.match(stripped):
            # '20 A. El procedimiento…': el PDF omite la palabra 'Artículo' en la
            # variante con letra del artículo en curso.
            sm = re.match(r"(\d+) ([A-ZÑ])\.\s+\S", stripped)
            if (sm and int(sm.group(1)) == actual.numero and not actual.letra
                    and not actual.ordinal and not actual.guion_num
                    and (actual.numero, sm.group(2), "", "", "", "") not in abiertos):
                stripped = line = "Artículo " + stripped
        if lee(Rasgo.SIC_ES_EL_ESPERADO) and actual is not None and not en_bloque:
            # 'Artículo 326 (sic).-' donde toca el 236: el PDF corrige él mismo la
            # errata con '(sic)'. Es el artículo esperado si el siguiente rótulo
            # del PDF es el que le sigue.
            sm = _SIC_RE.match(stripped)
            if sm and int(sm.group(1)) != esperado:
                sigue = [int(m2.group(1).replace(",", "")) for ln in lineas[i + 1:i + 40]
                         if (m2 := ART.match(ln.strip())) and not m2.group(2)
                         and not m2.group(3) and not m2.group(4)]
                ok = bool(sigue) and sigue[0] == esperado + 1
            else:
                ok = False
            if ok:
                stripped = line = f"Artículo {esperado}.-{stripped[sm.end():]}"
        am = ART.match(stripped)
        if am and lee(Rasgo.SIC_EN_LA_LETRA) and am.group(2) and re.search(r"\(sic\)", stripped[:am.end()], re.I):
            # 'Artículo 99-y (sic).- Cuando…': el '(sic)' es del PDF y se conserva, al
            # inicio del texto, para que el rótulo quede como el de la unidad.
            stripped = line = (re.sub(r"\s*\(sic\)", "", stripped[:am.end()], flags=re.I).rstrip()
                               + " (sic) " + stripped[am.end():]).rstrip()
            am = ART.match(stripped)
        if am:
            numero = int(am.group(1).replace(",", ""))
            letra = (am.group(2) or "").upper()
            guion_num = am.group(3) or ""         # numeral con guion: "58-1", "195-L-4"
            ordinal = (am.group(4) or "").title()
            ord_num = (am.group(5) or "").title()   # numeral tras el ordinal: "Bis 1", "Bis Uno"
            sub_letra = am.group(6) or (am.group(7) if ART.groups >= 7 else "") or ""  # letra tras el numeral: "Bis 35 A", "Bis-A"
            # 'Artículo 176-Bis. 3.' es el 176 Bis 3 si el 176 Bis ya se abrió
            # (Código Penal de Jalisco); si no, 'Artículo 459 Ter. 1.' es el 459
            # Ter y '1.' su primer párrafo numerado (Código Electoral de Jalisco).
            if (ord_num and "." in stripped[am.end(4):am.start(5)]
                    and (numero, letra, guion_num, ordinal, "", "") not in abiertos):
                ord_num = sub_letra = ""
                line = stripped[:am.end(4)] + "\n" + stripped[am.end(4):].lstrip(" .")
                am = ART.match(line)
            tiene_sufijo = bool(letra or guion_num or ordinal)
            # Aceptar solo el siguiente esperado (bare) o una variante del actual.
            # Así se descartan las citas "Artículo 89 de la Constitución".
            es_siguiente = not tiene_sufijo and (
                numero == esperado or salto_valido(numero, i, stripped[am.end():]))
            es_variante = (actual is not None and numero == actual.numero
                           and tiene_sufijo)
            # Un 'Bis' que el PDF pone ANTES de su artículo base ('ARTÍCULO 855
            # BIS.-' y luego el 855, CDMX): es otro artículo, no una cita.
            if (lee(Rasgo.BIS_ANTES_DE_SU_BASE) and not es_variante and ordinal and not letra and not guion_num
                    and numero == esperado and "BIS" in stripped[:am.end()].upper()
                    and any((m2 := ART.match(ln.strip())) and not m2.group(2)
                            and not m2.group(3) and not m2.group(4)
                            and int(m2.group(1).replace(",", "")) == numero
                            for ln in lineas[i + 1:i + 120])):
                es_variante = True
            # 'Artículo 28-A.-' tras el 27 sin que la ley tenga un 'Artículo 28.-':
            # el número empieza en su variante con letra.
            letra_abre = (lee(Rasgo.LETRA_SIN_SU_BASE) and not es_siguiente and not es_variante
                          and letra and not guion_num and not ordinal and numero == esperado
                          and stripped[am.end(2):am.end()].strip().startswith(".-")
                          and not any((m2 := ART.match(ln.strip())) and not m2.group(2)
                                      and not m2.group(3) and not m2.group(4)
                                      and int(m2.group(1).replace(",", "")) == numero
                                      and ".-" in ln.strip()[m2.end(1):m2.end()]
                                      for ln in lineas[i + 1:]))
            if letra_abre:
                es_variante = True
            # Una cita al inicio de renglón ("Artículo 46 Bis 3 de la presente
            # Ley") repite una clave ya abierta: no es un artículo nuevo.
            clave = (numero, letra, guion_num, ordinal, ord_num, sub_letra)
            if es_variante and clave in abiertos:
                es_variante = False
            # Estatal: 'Artículo 48 de este código.' al inicio de renglón, sin el
            # punto o guion del rótulo, cierra la cita del párrafo anterior
            # ('…los requisitos que establece el' / 'Artículo 48 de este código.').
            if (lee(Rasgo.CITA_DE_ESTE_CODIGO) and actual is not None and not en_bloque
                    and not re.search(r"[.\-:]", stripped[am.end(1):am.end()])
                    and re.match(r"(?:de|del)\s+(?:este|esta|la presente|el presente)\s+"
                                 r"(?:c[óo]digo|ley|ordenamiento)\b", stripped[am.end():])):
                es_siguiente = es_variante = False
            # Federal: la ley que escribe sus citas con mayúscula ('…a que se
            # refiere el' / 'Artículo 74 de esta Ley, según…', Ley de Ahorro y
            # Crédito Popular) cita justo el artículo que sigue: sin punto ni
            # guion tras el número y con 'de esta Ley' o 'siguiente', es la cita.
            if actual is not None and es_cita_federal(stripped, am):
                es_siguiente = es_variante = False
            # `Rasgo.ROTULO_FUERA_DE_ORDEN`: 'ARTICULO 12.' entre el 10 y el 11.
            fuera_de_orden = (
                lee(Rasgo.ROTULO_FUERA_DE_ORDEN) and not es_siguiente and not es_variante
                and _rotulo_fuera_de_orden(lineas, i, am, ART, actual, esperado, clave, abiertos,
                                           en_bloque, anterior, es_nota_bloque))
            if fuera_de_orden:
                es_variante = True
            if es_siguiente or es_variante:
                abiertos.add(clave)
                en_bloque = nota_previa = False
                previas = (_notas_al_final(actual, notas_previas) if actual is not None
                           else _notas_antes(lineas[:i], notas_previas)) + previas_bloque
                previas_bloque = []
                flush(actual)
                actual = Unidad(
                    numero=numero, letra=letra, guion_num=guion_num, ordinal=ordinal,
                    ord_num=ord_num,
                    sub_letra=sub_letra, titulo=jer["titulo"], capitulo=jer["capitulo"],
                    seccion=jer["seccion"], epigrafe=jer["epigrafe"],
                )
                actual.cuerpo = line + "\n"
                # Rótulo estatal con ordinal y sin la 'o' ('ARTÍCULO 5 BIS').
                actual.sin_o = bool(
                    lee(Rasgo.ORDINAL_SIN_O) and ordinal and numero <= 9
                    and (not re.match(r"\s*(?:/[oº°]|[oº°])", line[am.end(1):])
                         # Con la nota de reforma antes del rótulo ('6° Bis'), la
                         # auditoría compara el rótulo sin ordinal.
                         or (bool(previas)
                             and not re.match(r"\s*o\s+[A-Za-z]", line[am.end(1):]))))
                if i in marginales:
                    actual.epigrafe = marginales[i]
                if previas:
                    # Encabezado, las notas (cada una su párrafo) y el texto que
                    # seguía al encabezado en su renglón: el orden del PDF.
                    actual.cuerpo = (line[:am.end()].rstrip() + "\n\n" + "\n\n".join(previas)
                                     + "\n\n" + line[am.end():] + "\n")
                    actual.n_previas = len(previas)
                if es_siguiente or letra_abre:
                    esperado = numero + 1
                    # El que el PDF imprimió antes, fuera de orden, ya está abierto.
                    while (lee(Rasgo.ROTULO_FUERA_DE_ORDEN)
                           and (esperado, "", "", "", "", "") in abiertos):
                        esperado += 1
                continue

        if actual is not None:
            actual.cuerpo += line + "\n"

    flush(actual)
    return unidades
