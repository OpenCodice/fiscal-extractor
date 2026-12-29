"""Chiapas: el Congreso del Estado, página «Legislación vigente».

El Congreso publica el texto vigente de cada ley en una tabla HTML con una
fila por ley; la fila enlaza su PDF solo en un `onclick` (`goToUrl('…/LEY_0003.pdf
?v=MjU=')`, sin `<a href>`), de ahí `enlace_onclick`. El número del archivo
(`LEY_0003.pdf`) es fijo y no cambia con las reformas; lo que cambia es el
parámetro `?v=`, que se descarta (`sin_consulta`). Cada PDF abre con «ÚLTIMA
REFORMA PUBLICADA MEDIANTE PERIÓDICO OFICIAL NÚMERO …, DE FECHA …» y su texto
original. Las notas de reforma van entre paréntesis, en su propio renglón y
ANTES de lo que anotan, en varios estilos: '(REFORMADO, P.O. 7 DE MARZO DE
2012)', '(REFORMA PUBLICADA MEDIANTE P.O. NÚM. 054 DE FECHA 06 DE AGOSTO DE
2025)', '(SE DEROGA MEDIANTE P.O. …)'.
"""
import re

from . import ley
from ..perfil import ESTATAL_BASE, Rasgo

MEDIO = "Periódico Oficial del Estado de Chiapas"
_INDICE = "https://web.congresochiapas.gob.mx/trabajo-legislativo/legislacion-vigente"
# 'S deroga' es errata del PDF por 'Se deroga' (Ley de Fiscalización, antes del 21).
_VERBO = (r"(?:SE?\s+|[UÚ]LTIMA\s+)?(?:REFORM|ADICI|ADICON|MODIFIC|DEROG|REUBIC|RECORR|F\.\s?DE\s?E\b"
          r"|FE\s+DE\s+ERRATAS)")
# A veces el PDF omite el paréntesis de apertura de la nota, que va sola en su
# renglón y sí lo cierra: 'REFORMA PUBLICADA MEDIANTE EL P.O. NUM. 020, DE FECHA
# 13 DE FEBRERO DEL 2025)' (Ley Orgánica de la Fiscalía General, antes del 53),
# también en minúsculas: 'Reforma publicada mediante p.o. num. 101 de fecha 04 de
# Mayo de 2020)' (Ley de Fiscalización, antes del 50 y del 60).
_SIN_ABRIR = (r"(?i:(?:REFORMA|ADICI[OÓ]N|DEROGACI[OÓ]N|MODIFICACI[OÓ]N)\s+PUBLICADA\s+MEDIANTE\b"
              r"[^()\n]*\bP\.\s?O\.[^()\n]*\))$")
# Con un espacio tras el paréntesis: '( SE DEROGA MEDIANTE P.O. NUM. 113 …)' (Ley de
# Transparencia, art. 19).
NOTAS_PREVIAS = rf"^\(\s?(?i:{_VERBO})|^{_SIN_ABRIR}"
# La nota de invalidez de la SCJN, entre paréntesis antes de lo que anota: '(EL 16
# DE FEBRERO DE 2026, EL PLENO DE LA SUPREMA CORTE DE JUSTICIA DE LA NACIÓN, …
# DECLARÓ LA INVALIDEZ DE LA PORCIÓN NORMATIVA TACHADA EN ESTA FRACCIÓN, …)'.
_INVALIDEZ = (r"^\(EL\s+\d{1,2}\s+DE\s+[A-ZÁÉÍÓÚ]+\s+DE(?:L)?\s+\d{4},\s+EL\s+PLENO\s+DE\s+LA\s+"
              r"SUPREMA\s+CORTE\b")
NOTAS = rf"{NOTAS_PREVIAS}|{_INVALIDEZ}"
# Dos notas seguidas a renglón seguido al final del párrafo: '(ADICIÓN PUBLICADA … 2014) (ADICIÓN …)'.
NOTAS_EN_LINEA = rf"\((?i:{_VERBO})[^()]*\)"

_NOTA_CERRADA = re.compile(rf"^\((?i:{_VERBO})[^()]*\)\s*$")
_VERBO_SUELTO = re.compile(r"^(?:Reforma|Reformad[oa]|Adici[oó]n|Adicionad[oa]|Derogad[oa])\s*$")


def _verbo_suelto_tras_nota(texto: str) -> str:
    """La palabra suelta que el PDF escribe a renglón seguido de una nota de
    reforma ('(REFORMA PUBLICADA MEDIANTE P.O. NUM. 143-2DA. SECCION DE FECHA 15
    DE OCTUBRE DE 2014) Reforma', Ley de Procedimientos Administrativos, antes
    del 165) sale del texto limpio en un renglón propio y pasaba por el rótulo
    de un epígrafe, que se llevaba consigo las notas que lo preceden. Va en el
    renglón de su nota, como en el PDF."""
    lineas = texto.split("\n")
    salida: list[str] = []
    for ln in lineas:
        if salida and _VERBO_SUELTO.match(ln.strip()) and _NOTA_CERRADA.match(salida[-1].strip()):
            salida[-1] = salida[-1].rstrip() + " " + ln.strip()
            continue
        salida.append(ln)
    return "\n".join(salida)


# 'IV.- (DEROGADA, P.O. 26 DE MAYO DE 1982)' (Código de Procedimientos Civiles,
# 935): la fracción derogada es un solo renglón del PDF. Las notas a renglón
# seguido salen a su propio renglón, y la numeral quedaba sola como último
# párrafo del artículo y su nota pasaba a ser la nota previa del siguiente.
_NUMERAL_SOLO = r"(?:[IVXLC]{1,7}|[A-Za-z]|\d{1,3})(?:\.-?|\.?\))"
_FRACCION_DEROGADA_PARTIDA = re.compile(
    rf"(?m)^([ \t]*{_NUMERAL_SOLO})[ \t]*\n[ \t]*(\(\s*(?:SE\s+)?DEROGAD[OA]S?\b[^()\n]*\)[;.]?[ \t]*)$")


def _fraccion_derogada_en_su_renglon(texto: str) -> str:
    return _FRACCION_DEROGADA_PARTIDA.sub(r"\1 \2", texto)


# '(REFORMA PUBLICADA … DE FECHA 30 DE AGOSTO 2017) 32.' / 'Pandillerismo, previsto
# y sancionado…' (Código Penal, 15 Bis): la numeral que el PDF escribe a renglón
# seguido de la nota abre lo que la nota anota, el renglón siguiente. Al salir
# la nota a su propio renglón, la numeral quedaba sola, como párrafo aparte.
_NUMERAL_TRAS_NOTA = re.compile(
    rf"(?m)^(\((?i:{_VERBO})[^()\n]*\)[ \t]*\n)[ \t]*({_NUMERAL_SOLO})[ \t]*\n[ \t]*"
    r"(?=[A-ZÁÉÍÓÚÑ][a-záéíóúüñ])")


def _numeral_tras_nota_con_su_texto(texto: str) -> str:
    return _NUMERAL_TRAS_NOTA.sub(r"\1\2 ", texto)


# 'ART. 280-BIS.- AL PRESENTAR…', 'ART. 479-A.- EN LOS…', 'ART. 848 SEPTIMUS. EL
# QUE…' (Código de Procedimientos Civiles): el rótulo abreviado de un artículo
# con letra o con ordinal latino, justo tras su nota previa. La lectura común del
# rótulo abreviado solo completa 'ART. 280.-' y 'ART. 224 BIS.-'; estos quedaban
# dentro del artículo anterior. Va en las páginas (`pre_paginas`), como la lectura
# común, para que la cobertura vea el mismo rótulo.
_ROTULO_ABREVIADO_CON_LETRA = re.compile(
    rf"(?m)^(\((?i:{_VERBO})[^()\n]*\)[ \t]*\n)ART\.[ \t]*"
    r"(?=\d+(?:-[A-Z]{1,3}|[ \t]+[A-Z]{3,12})\.-?[ \t]+[A-ZÁÉÍÓÚÑ])")


# 'ART 57.- TIENEN LA OBLIGACIÓN…' (Código Civil): el rótulo abreviado sin su
# punto. Sin leerlo, el 57 quedaba sin rótulo y la cita 'ARTICULO 57 DE ESTE
# ORDENAMIENTO.' del 113 abría el artículo, que se tragaba del 58 al 113.
_ROTULO_ABREVIADO_SIN_PUNTO = re.compile(r"(?m)^ART[ \t]+(?=\d+\.-[ \t]+[A-ZÁÉÍÓÚÑ])")


# 'ART. 157 (SIC).- DECLARADA LA NULIDAD…' entre el 256 Bis y el 258, 'ART. 1392
# (SIC).-' antes del 1392, 'ART. 1403 (SIC).-' entre el 1492 y el 1494, 'ART. 1662
# (SIC).-' entre el 1691 y el 1693 (Código Civil): el PDF señala él mismo la
# errata del número. Sin leer el rótulo abreviado, el artículo quedaba dentro del
# anterior. Se lee como 'ARTÍCULO 157 (SIC).-', y la lectura común de la errata
# señalada (`Rasgo.SIC_ES_EL_ESPERADO`) le da el número esperado solo si el
# rótulo siguiente es el que le sigue.
# Solo donde falta un número entre el rótulo anterior y el siguiente de la misma
# página: 'ART. 2769 (SIC).-' tras el 2769 y antes del 2770 no ocupa ningún hueco y
# se queda como está, texto del 2769.
_ROTULO_ABREVIADO_SIC = re.compile(r"^ART\.[ \t]*(\d+)[ \t]*\(SIC\)[ \t]*\.-[ \t]+[A-ZÁÉÍÓÚÑ]")
_NUMERO_DE_ROTULO = re.compile(r"^(?:ART\.?|ART[ÍI]CULO)[ \t]*(\d+)\b(?![ \t]*\(SIC\))")


def _rotulo_abreviado_sic(texto: str) -> str:
    lineas = texto.split("\n")
    for i, ln in enumerate(lineas):
        if not _ROTULO_ABREVIADO_SIC.match(ln.strip()):
            continue
        antes = next((int(m[1]) for x in reversed(lineas[:i])
                      if (m := _NUMERO_DE_ROTULO.match(x.strip()))), None)
        despues = next((int(m[1]) for x in lineas[i + 1:]
                        if (m := _NUMERO_DE_ROTULO.match(x.strip()))), None)
        if antes is not None and despues is not None and despues == antes + 2:
            lineas[i] = re.sub(r"^([ \t]*)ART\.[ \t]*", r"\1ARTÍCULO ", ln)
    return "\n".join(lineas)


def _rotulo_abreviado_con_letra(texto: str) -> str:
    texto = _rotulo_abreviado_sic(texto)
    texto = _ROTULO_ABREVIADO_SIN_PUNTO.sub("ARTÍCULO ", texto)
    return _ROTULO_ABREVIADO_CON_LETRA.sub(r"\1ARTÍCULO ", texto)


def _rotulos_abreviados_con_letra(paginas: list[str]) -> list[str]:
    return [_rotulo_abreviado_con_letra(p) for p in paginas]


# Código de Organización del Poder Judicial: la nota que dice qué párrafo se
# derogó, en la negrita cursiva de las notas y tras la nota de su reforma ('(SE
# DEROGA MEDIANTE P.O. NÚMERO 119 …)' / 'Párrafo tercero. Se Deroga', al final
# del 2). Los párrafos derogados del texto ('Párrafo segundo. Se deroga.', en
# negrita derecha) cierran con punto. No es nota previa: se queda en su artículo
# y con ella la nota que la precede.
_PARRAFO_SE_DEROGA = (r"^P[áa]rrafo\s+(?:primero|segundo|tercero|cuarto|quinto|sexto|s[ée]ptimo|octavo"
                      r"|noveno|d[ée]cimo|[úu]ltimo)\.\s+Se\s+Deroga$")

_PARRAFO_SE_DEROGA_TRAS_NOTA = re.compile(
    rf"(?m)^([ \t]*{_PARRAFO_SE_DEROGA[1:-1]}[ \t]*)\n(\((?i:{_VERBO})[^()\n]*\)[ \t]*)$"
    r"(?=\n[ \t]*(?:ART[ÍI]CULO|Art[íi]culo)\s+\d)")


def _parrafo_se_deroga_tras_su_nota(paginas: list[str]) -> list[str]:
    """La lectura común de la nota previa seguida de un epígrafe (`Rasgo.
    NOTA_TRAS_EPIGRAFE`) toma 'Párrafo tercero. Se Deroga' por el epígrafe del
    artículo siguiente y lo pone antes de su nota, que pasaba a ser la nota
    previa de ese artículo. Vuelven al orden del PDF: la nota y luego el párrafo
    que anota, los dos del artículo anterior."""
    return [_PARRAFO_SE_DEROGA_TRAS_NOTA.sub(r"\2\n\1", p) for p in paginas]


def _formula_al_pie_con_la_anterior(pagina: str) -> str:
    """Código Fiscal, 276 (página 146): la fórmula P = (0.70 C1 + 0.30 C2) va
    impresa junto a la de C2, entre '…respecto a la suma total de estos.' y
    'Donde:', pero el PDF escribe sus fragmentos al final de la página, tras
    'Donde:' y sus definiciones. Una fórmula que cierra la página, cuando la
    página ya tiene otra antes, vuelve junto a la anterior: queda dentro de la
    misma marca, en el lugar donde se imprime, y no tras la última definición."""
    from ..parsers.articulado import bloques_de_formula
    lineas = pagina.split("\n")
    bloques = bloques_de_formula(pagina)
    if len(bloques) < 2:
        return pagina
    (_, fin_previa), (ini, fin) = bloques[-2], bloques[-1]
    if any(s.strip() for s in lineas[fin:]) or not any(s.strip() for s in lineas[fin_previa:ini]):
        return pagina
    return "\n".join(lineas[:fin_previa] + lineas[ini:fin] + lineas[fin_previa:ini] + lineas[fin:])


def _formulas_al_pie_con_la_anterior(paginas: list[str]) -> list[str]:
    return [_formula_al_pie_con_la_anterior(p) for p in paginas]


_TITULO_SOLO = re.compile(r"^[ \t]*TITULO\s+[A-ZÁÉÍÓÚ]+(?:\s+[A-ZÁÉÍÓÚ]+)?[ \t]*$")
_NOMBRE_MAYUSCULAS = re.compile(r"^[ \t]*[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,]*[A-ZÁÉÍÓÚÑ][ \t]*$")
_PARTE_NUMERADA = re.compile(r"^[ \t]*[IVX]{1,4}\.-\s+[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,]*[A-ZÁÉÍÓÚÑ][ \t]*$")
_CAPITULO = re.compile(r"^[ \t]*CAPITULO\s+[IVXL]+[ \t]*$")


def _parte_del_titulo_con_su_nombre(pagina: str) -> str:
    """Código Civil, Libro Cuarto: el Título Cuarto y el Sexto dividen los
    efectos de las obligaciones en dos partes numeradas, y el PDF escribe esa
    parte en su renglón dentro del bloque del encabezado ('TITULO CUARTO' /
    'EFECTOS DE LAS OBLIGACIONES' / 'I.- EFECTOS DE LAS OBLIGACIONES ENTRE LAS
    PARTES' / 'CUMPLIMIENTO DE LAS OBLIGACIONES' / 'CAPITULO I'; 'TITULO SEXTO'
    / 'II.- EFECTOS … CON RELACION A TERCEROS' / 'CAPITULO I'). Es parte del
    nombre del Título, no una fracción: sigue en el renglón anterior del mismo
    bloque. Solo entre un 'TITULO <ordinal>' (o su nombre) y el 'CAPITULO' que
    lo sigue, sin más que nombres en mayúsculas sin puntuación de por medio."""
    lineas = pagina.split("\n")
    salida: list[str] = []
    for j, s in enumerate(lineas):
        if (salida and _PARTE_NUMERADA.match(s)
                and (_TITULO_SOLO.match(salida[-1])
                     or (len(salida) > 1 and _TITULO_SOLO.match(salida[-2])
                         and _NOMBRE_MAYUSCULAS.match(salida[-1])))):
            resto = lineas[j + 1:j + 4]
            hasta = next((k for k, r in enumerate(resto) if _CAPITULO.match(r)), None)
            if hasta is not None and all(_NOMBRE_MAYUSCULAS.match(r) for r in resto[:hasta]):
                salida[-1] = salida[-1].rstrip() + " " + s.strip()
                continue
        salida.append(s)
    return "\n".join(salida)


def _partes_del_titulo_con_su_nombre(paginas: list[str]) -> list[str]:
    return [_parte_del_titulo_con_su_nombre(p) for p in paginas]


_TITULO_CON_SU_PARTE = re.compile(
    r"(?m)^([ \t]*TITULO\s+[A-ZÁÉÍÓÚ]+(?:\s+[A-ZÁÉÍÓÚ]+)?)[ \t]+([IVX]{1,4}\.-[ \t])")


def _titulo_y_su_parte_en_renglones(texto: str) -> str:
    """Cuando la parte numerada sigue en el renglón del rótulo ('TITULO SEXTO
    II.- EFECTOS DE LAS OBLIGACIONES CON RELACION A TERCEROS', por el paso de
    página anterior), el parser la lee como el nombre del Título en su propio
    renglón, que es como reconoce el rótulo."""
    return _TITULO_CON_SU_PARTE.sub(r"\1\n\2", texto)


_NOTA_PARTIDA_PEGADA_AL_ROTULO = re.compile(
    r"(?m)^([ \t]*\(SE DEROGA MEDIANTE P\.\s?O\.[^()\n]*\bDE)[ \t]*\n[ \t]*(\d{4})"
    r"(ART[ÍI]CULO\s+\d)")


def _nota_pegada_al_rotulo_siguiente(texto: str) -> str:
    """Ley de Salud, capítulos II y II (A) del Título Décimo Primero: la nota
    previa de cada 125 derogado sigue en el renglón de abajo con su año, y el PDF
    pega a ese año el rótulo del artículo siguiente ('(SE DEROGA MEDIANTE P.O. NUM.
    214-3ª. SECCIÓN DE FECHA 16 DE DICIEMBRE DE' / '2015ARTÍCULO 125 BIS.- SE
    DEROGA'). El año es de la nota, que vuelve a un renglón, y el rótulo abre el
    suyo: sin eso el 125 absorbía del 125 Bis al 125 Quinque."""
    return _NOTA_PARTIDA_PEGADA_AL_ROTULO.sub(r"\1 \2\n\3", texto)


# 'CAPÍTULO II' / 'DESAPARICIÓN FORZADA' / 'DE PERSONAS' / 'Se deroga' / '(Se deroga
# Periódico Oficial No. 189 … de 2009)' / 'Artículo 416.- Se deroga.' (Código
# Penal): la nota tras la marca del capítulo es la nota previa del artículo.
PERFIL = ESTATAL_BASE.con(Rasgo.CITA_PARTIDA_EN_NUMERAL, Rasgo.CITA_DE_ARTICULO_ORDINAL,
                          Rasgo.NOTA_TRAS_DEROGA_DE_ENCABEZADO,
                          pre_texto=(_verbo_suelto_tras_nota, _fraccion_derogada_en_su_renglon,
                                     _numeral_tras_nota_con_su_texto),
                          pre_paginas=(_rotulos_abreviados_con_letra, _parrafo_se_deroga_tras_su_nota,
                                       _formulas_al_pie_con_la_anterior))
_SUBINDICE_SUELTO = re.compile(
    r"(?m)^(.*\S\.)[ \t]*\n[ \t]*((?:[it](?:,[ \t]?t)?,?[ \t]*)+?)[ \t]*\n(?=[ \t]*[^\s])")


def _subindice_suelto_con_el_siguiente(texto: str) -> str:
    """Código Fiscal, 273 a 277 (las variables de las fórmulas de distribución a
    los municipios): el PDF escribe los subíndices de una definición ('NI' con su
    'i', 'MP' con su 'i,t') en un renglón propio, debajo de la definición que
    cierra con punto ('…del municipio en el año t.' / 'i' / '∑ NI : Es el
    número…'). Ese renglón de solo subíndices no es un párrafo: sigue en el
    renglón siguiente, como ya lo lee el parser cuando la página no corta ahí
    ('i i IM : Es el Índice…', 't Ni,t Es el número…')."""
    return _SUBINDICE_SUELTO.sub(r"\1\n\2 ", texto)


# El Código de Ejecución de Sanciones pone a cada artículo un epígrafe de una
# oración en el renglón de su rótulo ('Artículo 213.- Impugnación de
# constancias en Trabajo a Favor de la Comunidad.'), que es su propio párrafo.
PERFIL_POR_LEY = {
    # 'año t.' / 'i' / '∑ NI : Es el número…' (273 a 277).
    # 'Artículo 259 A.-' entre el 250 y el 251 (pág. 124): `Rasgo.ROTULO_FUERA_DE_ORDEN`.
    "codigo-fiscal": PERFIL.con(Rasgo.ROTULO_FUERA_DE_ORDEN,
                                pre_texto=(_subindice_suelto_con_el_siguiente,)),
    "codigo-de-ejecucion-de-sanciones-penales-y-medidas-de-libertad-anticipada":
        PERFIL.con(Rasgo.ROTULO_EPIGRAFE_CON_GUION),
    # Cierra párrafos al pie de la página en un renglón corto con punto, y la
    # página siguiente abre otro sin espacio que medir (art. 14).
    "ley-organica-de-la-administracion-publica":
        PERFIL.con(Rasgo.PARRAFO_CERRADO_AL_PIE_CORTO),
    # 'Título Décimo Tercero' / 'De los Fondos de Ayuda Federal.' / 'Capítulo I':
    # el nombre del Título cierra con punto (antes del 170).
    "ley-del-sistema-estatal-de-seguridad-publica":
        PERFIL.con(Rasgo.NOMBRE_CON_PUNTO_ANTES_DE_ARTICULO_O_ENCABEZADO,
                   # '…que la haya compartido' / 'puede decidir…' (156).
                   Rasgo.SALTO_FORZADO_A_MEDIA_ORACION),
    # Todo en mayúsculas: la cita 'TITULO TERCERO.' que cierra un párrafo
    # (37, 521) y los epígrafes con punto ('EXCEPCIONES DILATORIAS.', antes del
    # 275; 'DE LA FIJACION DE LA LITIS.', antes del 278).
    "codigo-de-procedimientos-civiles":
        PERFIL.con(Rasgo.ENCABEZADO_A_MEDIA_ORACION, Rasgo.EPIGRAFE_MAYUSCULAS_CON_PUNTO),
    # 'TITULO SEXTO' / 'II.- EFECTOS DE LAS OBLIGACIONES CON RELACION A TERCEROS'
    # / 'CAPITULO I' (antes del 2036 y del 2137).
    # '…DE DICIEMBRE DE' / '2015ARTÍCULO 125 BIS.- SE DEROGA' (125 a 125 Quinque).
    "ley-de-salud": PERFIL.con(pre_texto=(_nota_pegada_al_rotulo_siguiente,)),
    "codigo-civil": PERFIL.con(pre_paginas=(_partes_del_titulo_con_su_nombre,),
                               pre_texto=(_titulo_y_su_parte_en_renglones,)),
}


# Donde el PDF compone la nota de invalidez de la SCJN en redonda o en negrita, no en
# la cursiva de sus notas de reforma (Ley de Desarrollo Constitucional del Congreso,
# 61, 73 y 77 Ter; Ley de Instituciones y Procedimientos Electorales, 52), es un
# párrafo más: la ley solo lee como notas las de reforma.
NOTAS_SIN_INVALIDEZ = NOTAS_PREVIAS

# La Ley de Desarrollo Constitucional en Materia de Gobierno y Administración
# Municipal escribe además algunas notas sin paréntesis y con punto final, en su
# propio renglón y antes de lo que anotan: 'Adición publicada mediante P.O. número
# 033 de fecha 08 de mayo del año 2019.' (antes de la fracción XVI del 62 y del
# 212 Bis), 'Adición publicada mediante P.O. número 233 de fecha 13 de julio del
# año 2022. Decreto num. 153'.
_SIN_PARENTESIS = (r"^(?:Adici[oó]n|Reforma|Derogaci[oó]n)\s+publicada\s+mediante\s+P\.\s?O\.\s+"
                   r"n[uú]mero\s+\d+\s+de\s+fecha\s+\d{1,2}\s+de\s+[a-z]+\s+del\s+año\s+\d{4}\."
                   r"(?:\s+Decreto\s+num\.\s+\d+)?$")
NOTAS_PREVIAS_SIN_PARENTESIS = rf"{NOTAS_PREVIAS}|{_SIN_PARENTESIS}"

# Código de Procedimientos Civiles: una nota sin el paréntesis de apertura, en su
# renglón antes del rótulo que anota ('ADICIONADO, P.O. 27 DE JUNIO DE 2007)' /
# 'ART. 1007.- DESAHOGADAS…').
_SIN_ABRIR_CORTA = r"^(?:ADICIONAD|REFORMAD|DEROGAD)[OA]S?,\s+P\.\s?O\.\s+[^()\n]*\d{4}\)$"
# Código Penal: la nota que anota un encabezado y lo nombra antes del verbo ('(Título
# adicionado mediante P.O. Núm. 131 de fecha 14 de octubre de 2020. Decreto 005)' /
# 'TÍTULO DÉCIMO BIS').
_DE_ENCABEZADO = r"^\((?:T[íi]tulo|Cap[íi]tulo|Secci[oó]n|Libro)\s+(?i:adicionad|reformad|derogad)[oa]\b[^()\n]*\)$"

# Ley del Servicio Civil: la nota sin su paréntesis de apertura y con 'PUBLICADA EN EL
# P. O.' en vez de 'MEDIANTE', en su renglón antes de lo que anota ('ADICIÓN PUBLICADA
# EN EL P. O. NUM. 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.)', antes del 108
# al 163), a veces también sin el de cierre ('REFORMA PUBLICADA EN EL P. O. NUM.
# 274-2ª. SECCIÓN, DE FECHA 31 DE DICIEMBRE DE 2016.', antes del 12).
_EN_EL_P_O = (r"^(?:REFORMA|ADICI[OÓ]N|DEROGACI[OÓ]N)\s+PUBLICADA\s+EN\s+EL\s+P\.\s?O\.\s+NUM\."
              r"[^()\n]*\bDE\s+FECHA\s+\d{1,2}\s+DE\s+[A-ZÁÉÍÓÚ]+\s+DE\s+\d{4}\.\)?$")

def _chis(nombre: str, sigla: str, numero: str, **kw) -> object:
    kw.setdefault("notas", NOTAS)
    kw.setdefault("notas_previas", NOTAS_PREVIAS)
    return ley("chiapas", nombre, sigla, medio=MEDIO, indice=_INDICE,
               patron=rf"/LEY_{numero}\.pdf", orden="unico", enlace_onclick=True,
               sin_consulta=True, notas_en_linea=NOTAS_EN_LINEA, **kw)


LEYES = [
    _chis("Código de Ejecución de Sanciones Penales y Medidas de Libertad Anticipada para el Estado de Chiapas",
          "CESP Chis", "0005"),
    _chis("Ley Orgánica de la Administración Pública del Estado de Chiapas",
          "LOAP Chis", "0065"),
    _chis("Ley Orgánica de la Fiscalía General del Estado de Chiapas",
          "LOFG Chis", "0120"),
    _chis("Ley de Desarrollo Constitucional del Congreso del Estado de Chiapas",
          "LDCC Chis", "0068", notas=NOTAS_SIN_INVALIDEZ),
    _chis("Ley de Instituciones y Procedimientos Electorales del Estado de Chiapas",
          "LIPE Chis", "0145", notas=NOTAS_SIN_INVALIDEZ),
    _chis("Ley Orgánica del Tribunal de Justicia Administrativa del Estado de Chiapas",
          "LOTJA Chis", "0132"),
    _chis("Ley de Responsabilidades Administrativas para el Estado de Chiapas",
          "LRA Chis", "0131"),
    _chis("Ley de Procedimientos Administrativos para el Estado de Chiapas",
          "LPA Chis", "0048"),
    _chis("Ley de Medios de Impugnación en Materia Electoral del Estado de Chiapas",
          "LMIME Chis", "0137"),
    _chis("Ley de Transparencia y Acceso a la Información Pública del Estado de Chiapas",
          "LTAIP Chis", "0084"),
    _chis("Ley de Fiscalización y Rendición de Cuentas del Estado de Chiapas",
          "LFRC Chis", "0036"),
    _chis("Ley del Sistema Anticorrupción del Estado de Chiapas",
          "LSAC Chis", "0128"),
    _chis("Ley de Participación Ciudadana del Estado de Chiapas",
          "LPC Chis", "0139"),
    _chis("Ley de Planeación para el Estado de Chiapas",
          "LP Chis", "0046"),
    _chis("Ley de Obra Pública del Estado de Chiapas",
          "LOP Chis", "0044"),
    _chis("Ley de Adquisiciones, Arrendamiento de Bienes Muebles y la Contratación de Servicios para el Estado de Chiapas",
          "LAABMCS Chis", "0016"),
    _chis("Ley para la Gestión Integral del Riesgo de Desastres y Protección Civil del Estado de Chiapas",
          "LGIRDPC Chis", "0049"),
    _chis("Ley de Educación para el Estado Libre y Soberano de Chiapas",
          "LE Chis", "0030"),
    _chis("Ley del Patrimonio del Estado de Chiapas",
          "LPat Chis", "0074"),
]

# Las deja fuera el extractor (la auditoría o el filtro de forma no quedan en cero), no el
# PDF: la reparación autónoma las retoma.
FUERA = [
    (_chis("Ley del Sistema Estatal de Seguridad Pública",
           "LSESP Chis", "0060"),
     "El artículo 173 absorbe al siguiente, el 156 queda partido a media oración y el último párrafo del 169 es el título del capítulo que sigue."),
    (_chis("Código Civil para el Estado de Chiapas",
           "CC Chis", "0003"),
     "El PDF viene casi todo en mayúsculas y agrupa bloques de artículos derogados en un solo párrafo («ARTÍCULO 114.- (DEROGADO…) ARTÍCULO 115.- …»): el extractor los absorbe en el artículo anterior y pega títulos entre artículos."),
    (_chis("Código Penal para el Estado de Chiapas",
           "CP Chis", "0012", notas=rf"{NOTAS}|{_DE_ENCABEZADO}",
           notas_previas=rf"{NOTAS_PREVIAS}|{_DE_ENCABEZADO}"),
     "Una nota de reforma duplicada queda pegada al final del artículo 323, notas de títulos quedan entre los párrafos del 320 Sextus y hay notas con el paréntesis sin cerrar (374 y 433)."),
    (_chis("Código de Procedimientos Civiles para el Estado de Chiapas",
           "CPC Chis", "0009", notas=rf"{NOTAS}|{_SIN_ABRIR_CORTA}",
           notas_previas=rf"{NOTAS_PREVIAS}|{_SIN_ABRIR_CORTA}"),
     "Artículos que absorben al siguiente (280 y 479-A, cuyo rótulo es «ART.») y una fracción IV suelta en el 935."),
    (_chis("Código Fiscal del Estado de Chiapas",
           "CF Chis", "0007"),
     "Una fórmula del artículo 276 queda sin su texto de contexto."),
    (_chis("Código de Organización del Poder Judicial del Estado de Chiapas",
           "COPJ Chis", "0008", notas=rf"{NOTAS}|{_PARRAFO_SE_DEROGA}",
           notas_previas=rf"{NOTAS_PREVIAS}|{_INVALIDEZ}"),
     "Una línea suelta «Párrafo tercero. Se Deroga» queda pegada como encabezado al final del artículo 2."),
    (_chis("Ley de Desarrollo Constitucional en Materia de Gobierno y Administración Municipal del Estado de Chiapas",
           "LDCGAM Chis", "0073", notas=rf"{NOTAS}|{_SIN_PARENTESIS}",
          notas_previas=NOTAS_PREVIAS_SIN_PARENTESIS),
     "Notas de adición con punto final que quedan como texto del artículo 62 y un párrafo partido a media oración en el 57."),
    (_chis("Ley del Servicio Civil del Estado y los Municipios de Chiapas",
           "LSC Chis", "0058", notas=rf"{NOTAS}|{_EN_EL_P_O}",
           notas_previas=rf"{NOTAS_PREVIAS}|{_EN_EL_P_O}"),
     "El PDF va todo en mayúsculas y el extractor solo reconoce 8 de sus artículos; el artículo 7 queda truncado."),
    (_chis("Ley de Salud del Estado de Chiapas",
           "LS Chis", "0054"),
     "El artículo 125 agrupa en un solo párrafo la derogación de los artículos 125 Bis en adelante y el extractor los absorbe en el anterior."),
]

# Ninguna es imposible de sumar: el problema es del extractor, no del PDF.
FUERA_POR_DISENO: set[str] = set()

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-16): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "chiapas/codigo-de-organizacion-del-poder-judicial",
    "chiapas/codigo-de-procedimientos-civiles",
    "chiapas/codigo-fiscal",
    "chiapas/codigo-penal",
    "chiapas/ley-de-desarrollo-constitucional-en-materia-de-gobierno-y-administracion-municipal",
    "chiapas/ley-de-salud",
    "chiapas/ley-del-servicio-civil-del-estado-y-los-municipios-de-chiapas",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-16): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "chiapas/ley-del-sistema-estatal-de-seguridad-publica",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-18): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "chiapas/codigo-civil",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]
