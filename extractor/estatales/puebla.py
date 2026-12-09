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
_PARTE = (r"(?:Art[íi]culos?|Fracci[óo]n(?:es)?|P[áa]rrafos?|Incisos?|Apartados?|Denominaci[óo]n|"
          r"Cap[íi]tulos?|T[íi]tulos?|Secci[óo]n(?:es)?|Libros?|Ep[íi]grafe|Letras?|Numerales?|"
          r"Rubro|Transitorios?|Disposici[óo]n|Nombre|Base|Texto)")
NOTAS = (r"^\d{1,4}\s+" + _PARTE + r"(?:\s+(?:y|e)\s+" + _PARTE + r")*\s+"
         r"(?:(?:reformad|adicionad|derogad|modificad|fe\s+de\s+erratas)[oa]s?)\b[^\n]*$")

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
    r"(?P<guion>_)?(?P<marca>\d{1,4})?(?:\s+(?P<nombre>[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ,.\-]+?))?\s*$")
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
                salida.append(m["nombre"])
            continue
        m = _NOMBRE_CON_MARCA_RE.match(s)
        if m and len(m["nombre"]) >= 8:
            salida.append(m["nombre"] + " " + m["marca"])
            continue
        salida.append(ln)
    return "\n".join(salida)


# Cada PDF abre con la portada, una tabla de reformas y un índice de la ley
# ('ARTÍCULO 13 ........ 20'): la ley empieza en el primer artículo con texto.
PERFIL = ESTATAL_BASE.con(Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1,
                          pre_texto=(_desde_el_primer_articulo, _encabezados_con_marca, _membrete_antes_de_transitorios, _marca_de_nota_en_el_rotulo, _corte_tras_marca_de_nota))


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
          titulos_encabezado=("I. DEFINICIÓN Y DIFERENTES CLASES DE FIANZA.",)),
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
