"""Encabezados fuera de lugar en el Código Penal de Jalisco y en dos leyes de
Chiapas (Sistema Estatal de Seguridad Pública, Código de Procedimientos
Civiles). Renglones tal como salen de sus PDF."""
import re

from extractor.estatales import perfil_de_ley
from extractor.estatales.chiapas import NOTAS, NOTAS_PREVIAS
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto
from extractor.perfil import ESTATAL_BASE, HEREDADOS, Rasgo


def _parse(texto, clave, start=1, notas=None, notas_previas=None):
    return parse_texto(texto, start=start, perfil=perfil_de_ley(clave),
                       epigrafe_max=EPIGRAFE_MAX_ESTATAL,
                       notas=re.compile(notas) if notas else None,
                       notas_previas=re.compile(notas_previas) if notas_previas else None)


def _por_numero(unidades):
    return {(u.numero, u.ordinal): u for u in unidades}


JALISCO_NOMBRE = """Artículo 124. En caso de reincidencia en cualquiera de los delitos a que se refiere el presente artículo, se
suspenderá el derecho a asistir a espectáculos deportivos, por un plazo equivalente al doble de la
pena de prisión que le resulte impuesta.
TÍTULO TERCERO
ATENTADOS A LAS COMUNICACIONES
CAPÍTULO I
Ataques a las Vías de Comunicación.
Artículo 125. Se impondrán de un año a seis años de prisión al que por cualquier medio destruya,
deteriore, obstaculice o impida el funcionamiento de las vías de comunicación.
"""


def test_jalisco_nombre_con_punto_bajo_capitulo_en_mayusculas():
    u = _por_numero(_parse(JALISCO_NOMBRE, "jalisco/codigo-penal", start=124))
    assert "Ataques" not in u[(124, "")].cuerpo
    assert u[(124, "")].cuerpo.rstrip().endswith("que le resulte impuesta.")
    assert u[(125, "")].capitulo == "CAPÍTULO I. Ataques a las Vías de Comunicación."


JALISCO_DEROGADO = """Artículo 194. Derogado.
Artículo 194 Bis. Derogado.
Derogado
CAPÍTULO VIII
Rapto
Artículo 195. (Se deroga).
Artículo 196. (Se deroga).
TÍTULO DÉCIMO QUINTO
DELITOS CONTRA EL HONOR
CAPÍTULO I
Golpes Simples
Artículo 197. Se impondrá de diez a cincuenta jornadas de trabajo a favor de la comunidad o multa
por el importe de cinco a veinte veces el valor diario de la Unidad de Medida y Actualización, al que
públicamente diere a otro, fuera de riña, una bofetada, o cualquier otro golpe simple que no cause
lesiones.
Derogado
CAPÍTULO II
Injurias
Artículo 198. Derogado.
Derogado
CAPÍTULO III
Difamación
Artículo 199. Derogado.
"""


def test_jalisco_derogado_de_capitulo_no_queda_en_el_articulo():
    u = _por_numero(_parse(JALISCO_DEROGADO, "jalisco/codigo-penal", start=194))
    assert u[(194, "Bis")].cuerpo.strip() == "Artículo 194 Bis. Derogado."
    assert u[(197, "")].cuerpo.rstrip().endswith("que no cause\nlesiones.")
    assert u[(198, "")].cuerpo.strip() == "Artículo 198. Derogado."
    assert u[(198, "")].capitulo == "CAPÍTULO II. Injurias"
    assert u[(195, "")].capitulo == "CAPÍTULO VIII. Rapto"


def test_derogado_final_sigue_siendo_texto_sin_el_rasgo():
    # Otra ley de Jalisco no lee el rasgo: el texto queda como estaba.
    u = _por_numero(_parse(JALISCO_DEROGADO, "jalisco/codigo-civil", start=194))
    assert "Derogado" in u[(197, "")].cuerpo.split("lesiones.")[1]


CHIAPAS_TITULO = """Artículo 169. Son Instituciones de Seguridad Pública:
r) Unidad Especializada en la Ejecución de Medidas para Adolescentes, y
s) Centro de Externación y Libertad Regulada.
Título Décimo Tercero
De los Fondos de Ayuda Federal.
Capítulo I
Disposiciones Preliminares
Artículo 170.- Los Fondos de Ayuda Federal para la seguridad pública se componen de recursos.
"""


def test_chiapas_nombre_de_titulo_con_punto_antes_de_capitulo():
    u = _por_numero(_parse(CHIAPAS_TITULO, "chiapas/ley-del-sistema-estatal-de-seguridad-publica",
                           start=169, notas=NOTAS, notas_previas=NOTAS_PREVIAS))
    assert "Fondos de Ayuda Federal." not in u[(169, "")].cuerpo
    assert u[(170, "")].titulo == "Título Décimo Tercero. De los Fondos de Ayuda Federal."
    assert u[(170, "")].capitulo == "Capítulo I. Disposiciones Preliminares"


CHIAPAS_CPC = """ARTÍCULO 5.- EL TENEDOR DE LA COSA PUEDE DECLINAR LA
RESPONSABILIDAD DEL JUICIO DESIGNADO AL POSEEDOR QUE LO SEA A
TITULO DE DUEÑO.
ARTÍCULO 6.- EL POSEEDOR QUE NIEGUE LA POSESION LA PERDERA EN
BENEFICIO DEL DEMANDANTE.
ARTÍCULO 7.- LA INCOMPETENCIA PUEDE PROMOVERSE POR DECLINATORIA O
POR INHIBITORIA Y SE SUBSTANCIARA CONFORME AL CAPITULO III,
TITULO TERCERO.
ARTÍCULO 8.- TODO EL JUICIO SE HARA CONSTAR EN UNA SOLA ACTA CUANDO
TERMINE EN UN SOLO DIA.
EXCEPCIONES DILATORIAS.
(REFORMADO, P.O. 29 DE AGOSTO DE 1990)
ARTÍCULO 9.- SI ENTRE LAS EXCEPCIONES OPUESTAS ESTUVIERE LA DE
INCOMPETENCIA, SE SUSTANCIARA SIN SUSPENSION DEL PROCEDIMIENTO.
ARTÍCULO 10.- CUANDO EN LA SENTENCIA SE DECLARE PROCEDENTE ALGUNA EXCEPCION,
SE ABSTENDRA EL JUEZ DE FALLAR LA CUESTION PRINCIPAL, RESERVANDO EL DERECHO DEL ACTOR.
DE LA FIJACION DE LA LITIS.
ARTÍCULO 11.- EN LA CONTESTACION DE LA DEMANDA LA PARTE DEBE
REFERIRSE A CADA UNO DE LOS HECHOS.
ARTÍCULO 12.- CUANDO LA RECUSACION SE PROMUEVA, NO SE ADMITIRA.
EL ACUERDO SERA RESERVADO.
ARTÍCULO 13.- LO DEMAS.
"""


def test_chiapas_cpc_cita_de_titulo_y_epigrafes_en_mayusculas():
    u = _por_numero(_parse(CHIAPAS_CPC, "chiapas/codigo-de-procedimientos-civiles", start=5,
                           notas=NOTAS, notas_previas=NOTAS_PREVIAS))
    assert u[(5, "")].cuerpo.rstrip().endswith("QUE LO SEA A\nTITULO DE DUEÑO.")
    assert u[(7, "")].cuerpo.rstrip().endswith("CAPITULO III,\nTITULO TERCERO.")
    assert "EXCEPCIONES DILATORIAS" not in u[(8, "")].cuerpo
    assert u[(9, "")].epigrafe == "EXCEPCIONES DILATORIAS."
    assert "(REFORMADO, P.O. 29 DE AGOSTO DE 1990)" in u[(9, "")].cuerpo
    assert "FIJACION DE LA LITIS" not in u[(10, "")].cuerpo
    assert u[(11, "")].epigrafe == "DE LA FIJACION DE LA LITIS."
    # Una oración corta con verbo no es epígrafe.
    assert "EL ACUERDO SERA RESERVADO." in u[(12, "")].cuerpo
    assert u[(13, "")].epigrafe == "DE LA FIJACION DE LA LITIS."


def test_rasgos_nuevos_no_son_heredados():
    for r in (Rasgo.NOMBRE_CON_PUNTO_ANTES_DE_ARTICULO_O_ENCABEZADO,
              Rasgo.DEROGADO_ANTES_DE_ENCABEZADO, Rasgo.ENCABEZADO_A_MEDIA_ORACION,
              Rasgo.EPIGRAFE_MAYUSCULAS_CON_PUNTO):
        assert r not in HEREDADOS
        assert not ESTATAL_BASE.lee(r)
        assert not perfil_de_ley("chiapas/codigo-penal").lee(r)
