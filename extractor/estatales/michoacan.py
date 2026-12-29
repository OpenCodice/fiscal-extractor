"""Michoacán de Ocampo: el Congreso del Estado publica el texto vigente de sus
leyes en una sola página (`congresomich.gob.mx/leyes/`), con un enlace por PDF
cuyo nombre lleva la fecha de la última reforma (`CODIGO-CIVIL-REF-26-DE-SEPT-
2022.pdf`) y cambia con cada reforma: por eso cada ley se resuelve en la
vigilancia contra esa página, con un patrón del nombre sin la fecha.

Las reformas se publican en el Periódico Oficial del Gobierno Constitucional
del Estado de Michoacán de Ocampo. Las notas de reforma van en mayúsculas y
antes de lo que anotan: '(REFORMADO, P.O. 29 DE DICIEMBRE DE 2016)'.
"""
import re

from . import ley
from ..perfil import ESTATAL_BASE, Rasgo

MEDIO = "Periódico Oficial del Gobierno Constitucional del Estado de Michoacán de Ocampo"
_INDICE = "http://congresomich.gob.mx/leyes/"
# Las notas van en mayúsculas y ANTES de lo que anotan, entre paréntesis y a veces
# partidas en dos renglones: '(REFORMADO, P.O. 29 DE DICIEMBRE DE 2016)',
# '(REFORMADA SU DENOMINACIÓN [N. DE E. ANTES CAPÍTULO VI], P.O. 18 DE JULIO DE 2017)',
# '(DEROGADO, P.O. 1 DE JUNIO DE 2017)', '(F. DE E., P.O. …)'.
_VERBO = r"(?:REFORMAD|ADICIONAD|DEROGAD|REUBICAD|RECORRID|ACLARAD|ADICIÓN|REFORMA|DEROGACIÓN)"
NOTAS_PREVIAS = (rf"^\((?:[A-ZÁÉÍÓÚÑ ]+\s)?(?:{_VERBO}[OA]?S?\b|F\.\s?DE\s?E\.|FE DE ERRATAS)"
                 r"|^N\.\s?DE\s?E\.")
NOTAS = NOTAS_PREVIAS


def _mich(nombre: str, sigla: str, patron: str, **kw) -> object:
    return ley("michoacan", nombre, sigla, medio=MEDIO, indice=_INDICE,
               patron=r"/file/" + patron + r"[^/]*\.pdf$", orden="unico", notas=NOTAS, notas_previas=NOTAS_PREVIAS, **kw)


LEYES = [    _mich("Código Familiar para el Estado de Michoacán de Ocampo", "CFam Mich",
          r"CODIGO-FAMILIAR-REF"),
    _mich("Código de Procedimientos Civiles del Estado de Michoacán de Ocampo", "CPC Mich",
          r"C[ÓO]DIGO-DE-PROCEDIMIENTOS-CIVILES-REF"),
    _mich("Código Fiscal del Estado de Michoacán de Ocampo", "CF Mich",
          r"C[ÓO]DIGO-FISCAL-DEL-ESTADO-REF"),
    _mich("Código Fiscal Municipal del Estado de Michoacán de Ocampo", "CFM Mich",
          r"CODIGO-FISCAL-MUNICIPAL"),
    _mich("Código de Desarrollo Urbano del Estado de Michoacán de Ocampo", "CDU Mich",
          r"C[ÓO]DIGO-DE-DESARROLLO-URBANO"),
    _mich("Código de Justicia Administrativa del Estado de Michoacán de Ocampo", "CJA Mich",
          r"C[ÓO]DIGO-DE-JUSTICIA-ADMINISTRATIVA"),
    _mich("Ley Orgánica de la Administración Pública del Estado de Michoacán de Ocampo",
          "LOAP Mich", r"LEY-ORG[ÁA]NICA-DE-LA-ADMINISTRACI[ÓO]N-P[ÚU]BLICA"),
    _mich("Ley Orgánica del Poder Judicial del Estado de Michoacán de Ocampo", "LOPJ Mich",
          r"LEY-ORG[ÁA]NICA-DEL-PODER-JUDICIAL"),
    _mich("Ley Orgánica de la Fiscalía General del Estado de Michoacán de Ocampo", "LOFG Mich",
          r"NUEVA-LEY-ORG[ÁA]NICA-DE-LA-FISCAL[ÍI]A-GENERAL"),
    _mich("Ley Orgánica del Registro Civil del Estado de Michoacán de Ocampo", "LORC Mich",
          r"LEY-ORGANICA-DEL-REGISTRO-CIVIL"),
    _mich("Ley de Salud del Estado de Michoacán de Ocampo", "LS Mich", r"LEY-DE-SALUD-DEL-ESTADO"),
    _mich("Ley de Hacienda del Estado de Michoacán de Ocampo", "LH Mich",
          r"LEY-DE-HACIENDA-DEL-ESTADO"),
    _mich("Ley de Transparencia, Acceso a la Información Pública y Protección de Datos "
          "Personales del Estado de Michoacán de Ocampo", "LTAIP Mich",
          r"LEY-DE-TRANSPARENCIA-ACCESO"),
]

# Las que la auditoría deja con problemas: la reparación autónoma vuelve sobre ellas.
FUERA = [
    (_mich("Código Civil para el Estado de Michoacán de Ocampo", "CC Mich", r"CODIGO-CIVIL-REF",
           titulos_encabezado=("I. EFECTOS DE LAS OBLIGACIONES ENTRE LAS PARTES",)),
     "El encabezado del Título Cuarto («I. Efectos de las obligaciones entre las partes») "
     "queda pegado al final del artículo 1226."),
    (_mich("Código Penal para el Estado de Michoacán de Ocampo", "CP Mich", r"C[ÓO]DIGO-PENAL-REF"),
     "El PDF pone el nombre del delito junto al número («Artículo 119. Homicidio de persona "
     "menor de edad») y la extracción lo omite en 23 artículos."),
    (_mich("Código Electoral del Estado de Michoacán de Ocampo", "CE Mich", r"C[ÓO]DIGO-ELECTORAL"),
     "Un cuadro de integrantes al final del artículo 350 («Ayuntamientos 112 56 28») queda "
     "como encabezado pegado."),
    (_mich("Ley Orgánica Municipal del Estado de Michoacán de Ocampo", "LOM Mich",
           r"LEY-ORG[ÁA]NICA-MUNICIPAL"),
     "La lista de municipios y cabeceras del artículo 3 queda como encabezado pegado."),
    (_mich("Ley Orgánica y de Procedimientos del Congreso del Estado de Michoacán de Ocampo",
           "LOPC Mich", r"LEY-ORGANICA-Y-DE-PROCEDIMIENTOS-DEL-CONGRESO"),
     "Los nombres de capítulos derogados («Del Consejo Consultivo») quedan pegados al final de "
     "los artículos 150, 198 y 200."),
]
FUERA_POR_DISENO = frozenset()

# 'Capítulo Vigésimo' (Código de Justicia Administrativa): ver `Rasgo.ORDINAL_VIGESIMO`.
# La nota antes del rótulo con epígrafe (Código Penal: '(REFORMADO, P.O. …)' /
# 'Artículo 119. Homicidio de persona menor de edad'): ver
# `Rasgo.EPIGRAFE_EN_ROTULO_TRAS_NOTA_ES_TEXTO`. El nombre de una sección
# derogada sin su rótulo (Ley Orgánica y de Procedimientos del Congreso):
# `Rasgo.NOMBRE_TRAS_NOTA_DE_DEROGACION`. La última fracción que cierra al pie
# de la página ('XI. … patrimonio cultural.' / 'Los derechos urbanos…', Código
# de Desarrollo Urbano, 7 Undecies): `Rasgo.ULTIMA_FRACCION_CERRADA_AL_PIE`. La
# entrada 'Municipio; Cabecera' al pie de la página (Ley Orgánica Municipal,
# art. 3): `Rasgo.ENTRADA_NOMBRE_Y_CABECERA_AL_PIE`.
PERFIL = ESTATAL_BASE.con(Rasgo.ORDINAL_VIGESIMO, Rasgo.EPIGRAFE_EN_ROTULO_TRAS_NOTA_ES_TEXTO,
                          Rasgo.NOMBRE_TRAS_NOTA_DE_DEROGACION,
                          Rasgo.ULTIMA_FRACCION_CERRADA_AL_PIE,
                          Rasgo.ENTRADA_NOMBRE_Y_CABECERA_AL_PIE)

# Reparación autónoma (scripts/reparacion.py promover, 2026-12-23): estas leyes
# de FUERA ya quedan con build y auditar limpios sobre su PDF; la vigilancia
# las da de alta tras su revisión completa.
_A_LEYES = {
    "michoacan/codigo-civil",
    "michoacan/codigo-electoral",
    "michoacan/codigo-penal",
    "michoacan/ley-organica-municipal",
    "michoacan/ley-organica-y-de-procedimientos-del-congreso",
}
LEYES = list(LEYES) + [d for d, _ in FUERA if d.clave in _A_LEYES]
FUERA = [(d, m) for d, m in FUERA if d.clave not in _A_LEYES]

# Código Penal: el epígrafe del rótulo cierra a veces con punto ('Artículo 8.
# Principio de punibilidad independiente.', con el texto debajo); es epígrafe
# como el de los demás artículos ('Artículo 7. Principio de no trascendencia de
# la sanción'), no el primer párrafo.
PERFIL_POR_LEY = {
    "codigo-penal": PERFIL.con(Rasgo.EPIGRAFE_EN_ROTULO_CON_PUNTO),
    # El PDF imprime 'ARTICULO 12.' entre el 10 y el 11: `Rasgo.ROTULO_FUERA_DE_ORDEN`.
    "codigo-fiscal": PERFIL.con(Rasgo.ROTULO_FUERA_DE_ORDEN),
}
