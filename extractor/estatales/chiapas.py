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
from . import ley

MEDIO = "Periódico Oficial del Estado de Chiapas"
_INDICE = "https://web.congresochiapas.gob.mx/trabajo-legislativo/legislacion-vigente"
_VERBO = (r"(?:SE\s+|[UÚ]LTIMA\s+)?(?:REFORM|ADICI|ADICON|MODIFIC|DEROG|REUBIC|RECORR|F\.\s?DE\s?E\b"
          r"|FE\s+DE\s+ERRATAS)")
NOTAS_PREVIAS = rf"^\((?i:{_VERBO})"
NOTAS = NOTAS_PREVIAS
# Dos notas seguidas a renglón seguido al final del párrafo: '(ADICIÓN PUBLICADA … 2014) (ADICIÓN …)'.
NOTAS_EN_LINEA = rf"\((?i:{_VERBO})[^()]*\)"


def _chis(nombre: str, sigla: str, numero: str, **kw) -> object:
    return ley("chiapas", nombre, sigla, medio=MEDIO, indice=_INDICE,
               patron=rf"/LEY_{numero}\.pdf", orden="unico", enlace_onclick=True,
               sin_consulta=True, notas=NOTAS, notas_previas=NOTAS_PREVIAS,
               notas_en_linea=NOTAS_EN_LINEA, **kw)


LEYES = [
    _chis("Código de Ejecución de Sanciones Penales y Medidas de Libertad Anticipada para el Estado de Chiapas",
          "CESP Chis", "0005"),
    _chis("Ley Orgánica de la Administración Pública del Estado de Chiapas",
          "LOAP Chis", "0065"),
    _chis("Ley Orgánica de la Fiscalía General del Estado de Chiapas",
          "LOFG Chis", "0120"),
    _chis("Ley de Desarrollo Constitucional del Congreso del Estado de Chiapas",
          "LDCC Chis", "0068"),
    _chis("Ley de Instituciones y Procedimientos Electorales del Estado de Chiapas",
          "LIPE Chis", "0145"),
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
           "CP Chis", "0012"),
     "Una nota de reforma duplicada queda pegada al final del artículo 323, notas de títulos quedan entre los párrafos del 320 Sextus y hay notas con el paréntesis sin cerrar (374 y 433)."),
    (_chis("Código de Procedimientos Civiles para el Estado de Chiapas",
           "CPC Chis", "0009"),
     "Artículos que absorben al siguiente (280 y 479-A, cuyo rótulo es «ART.») y una fracción IV suelta en el 935."),
    (_chis("Código Fiscal del Estado de Chiapas",
           "CF Chis", "0007"),
     "Una fórmula del artículo 276 queda sin su texto de contexto."),
    (_chis("Código de Organización del Poder Judicial del Estado de Chiapas",
           "COPJ Chis", "0008"),
     "Una línea suelta «Párrafo tercero. Se Deroga» queda pegada como encabezado al final del artículo 2."),
    (_chis("Ley de Desarrollo Constitucional en Materia de Gobierno y Administración Municipal del Estado de Chiapas",
           "LDCGAM Chis", "0073"),
     "Notas de adición con punto final que quedan como texto del artículo 62 y un párrafo partido a media oración en el 57."),
    (_chis("Ley del Servicio Civil del Estado y los Municipios de Chiapas",
           "LSC Chis", "0058"),
     "El PDF va todo en mayúsculas y el extractor solo reconoce 8 de sus artículos; el artículo 7 queda truncado."),
    (_chis("Ley de Salud del Estado de Chiapas",
           "LS Chis", "0054"),
     "El artículo 125 agrupa en un solo párrafo la derogación de los artículos 125 Bis en adelante y el extractor los absorbe en el anterior."),
]

# Ninguna es imposible de sumar: el problema es del extractor, no del PDF.
FUERA_POR_DISENO: set[str] = set()
