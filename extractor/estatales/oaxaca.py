"""Oaxaca: el Congreso del Estado (Legislación Estatal, «legislacion_estatal.html»).

Una sola página índice enlaza el texto vigente de cada ley, en
`docs66.congresooaxaca.gob.mx/legislacion_estatal/`. El nombre del PDF lleva,
entre paréntesis, el decreto y la fecha de la última reforma
('Codigo_Civil_del_Estado_de_Oaxaca_(Ref_dto_1667_aprob_…).pdf'), así que cambia
con cada reforma: la ley se encuentra por el principio de su nombre y la página
enlaza solo el vigente. Las notas de reforma, cuando las hay, van en el propio
texto; la definición de cada ley las declara si el PDF las pone en renglón propio.
"""
from . import ley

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
NOTAS = r"^(?:" + NOTAS_EN_LINEA + r")$"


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
