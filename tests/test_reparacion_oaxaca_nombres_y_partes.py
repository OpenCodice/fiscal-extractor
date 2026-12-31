"""Oaxaca: encabezados que quedaban como último párrafo del artículo anterior.

- 'PRIMERA PARTE.' / 'TERCERA PARTE.' con el ordinal delante y punto (Código de
  Procedimientos Penales): la Parte y su nombre ('LA ACCION CIVIL.') se
  quedaban en el artículo.
- El nombre de un capítulo en caja normal con comas y punto final bajo su
  rótulo en MAYÚSCULAS ('CAPITULO II.' / 'Conspiración, sedición y otros
  desórdenes públicos.', Código Penal), con su nota o envuelto tras la coma.
- El nombre de un Título que envuelve en tres renglones y cierra en minúscula
  con punto, con el rótulo del capítulo debajo ('…para comprender el
  significado del hecho.').
- 'ARTÍCIULO 193 TER.-': la errata del rótulo.
- 'Sección V. Comisión de Admisión … en el Estado de Oaxaca' (Ley de
  Ordenamiento Territorial): rótulo y nombre en un renglón más largo que un
  rótulo.
"""
import re

from extractor.estatales import oaxaca
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto

NOTAS = re.compile(oaxaca.NOTAS)


def _parse(texto, start):
    return parse_texto(texto, start=start, notas=NOTAS, perfil=oaxaca.PERFIL,
                       epigrafe_max=EPIGRAFE_MAX_ESTATAL)


PARTES = """Art. 220.- Las partes no podrán exigir que sus alegaciones orales vertidos en las audiencias se
mandarán agregar al expediente.
TITULO TERCERO.
DE LA INSTRUCCION.
PRIMERA PARTE.
CAPITULO I
REGLAS GENERALES PARA LA INSTRUCCION.
Art. 221. Tratándose de consignaciones sin detenido, el tribunal ante el cual se ejercite la
acción penal.
Art. 222.- Concurran o no las partes, el Tribunal fallará
desde luego el incidente, siendo apelable el fallo en el efecto devolutivo.
TERCERA PARTE.
LA ACCION CIVIL.
CAPITULO I
DE LA REPARACION DEL DAÑO COMO SANCION PUBLICA.
Art. 223.- El Ministerio Público exigirá de oficio la reparación del daño.
"""


def test_parte_con_ordinal_delante_y_punto():
    u220, u221, u222, u223 = _parse(PARTES, 220)
    assert "PARTE" not in u220.cuerpo and "PARTE" not in u222.cuerpo
    assert "ACCION CIVIL" not in u222.cuerpo
    assert u222.cuerpo.rstrip().endswith("efecto devolutivo.")
    assert u221.titulo.startswith("PRIMERA PARTE")
    assert "LA ACCION CIVIL" in u223.titulo


COMAS = """ARTÍCULO 40.- La pena de prisión produce la suspensión de los derechos políticos y los de tutela,
desde que cause ejecutoria la sentencia respectiva y durará todo el tiempo de la condena.
CAPITULO IX.
Inhabilitación, destitución o suspensión de cargos,
empleos públicos o ejercicio de profesiones o actividades técnicas.
ARTÍCULO 41.- La suspensión de empleo o cargo se entiende siempre con privación de sueldo.
CAPITULO II.
Conspiración, sedición y otros desórdenes públicos.
ARTÍCULO 42.- Hay conspiración, siempre que dos o más personas resuelvan de concierto cometer
alguno de los delitos.
CAPÍTULO VIII
Delitos contra actos de investigación, actividades de seguridad pública y del estado.
(Capítulo adicionado mediante decreto número 1563, aprobado por la LXV Legislatura del estado el 27 de septiembre del 2023 y publicado en el Periódico Oficial número 43 Quinta Sección, de fecha 28 de octubre del 2023)
ARTÍCULO 43.- Comete el delito contra actos de investigación.
"""


def test_nombre_con_comas_bajo_su_rotulo():
    u40, u41, u42, u43 = _parse(COMAS, 40)
    assert u40.cuerpo.rstrip().endswith("de la condena.")
    assert "actividades técnicas" in u41.capitulo
    assert u41.cuerpo.rstrip().endswith("de sueldo.")
    assert "Conspiración" in u42.capitulo
    assert u42.cuerpo.rstrip().endswith("los delitos.")
    assert "Delitos contra actos" in u43.capitulo
    assert "Conspiración" not in u41.cuerpo + u43.cuerpo


TITULO_Y_ERRATA = """ARTÍCULO 193.- Se impondrá prisión de uno a seis años.
ARTÍCULO 193 BIS.- Se aplicará prisión de seis meses a siete años a quien venda bebidas alcohólicas a menores de edad.
(Art. 193 Bis adicionado mediante decreto No. 1224 aprobado el 12 de marzo del 2015 y publicado en el Periódico Oficial No. 16 Catorceava sección publicado el 18 de abril del 2015)
ARTÍCIULO 193 TER.- Además de las penas establecidas en el artículo anterior, en caso de
reincidencia se procederá a la cancelación del permiso o licencia.
(Art. 193 Ter adicionado mediante decreto No. 1224 aprobado el 12 de marzo del 2015 y publicado en el Periódico Oficial No. 16 Catorceava sección publicado el 18 de abril del 2015)
TITULO SEXTO.
Delitos contra la dignidad y el desarrollo de las personas
menores de edad o de quienes no tienen la capacidad
para comprender el significado del hecho.
CAPITULO I.
Delitos cometidos contra el libre desarrollo de la personalidad
ARTÍCULO 194.- Comete el delito de corrupción de personas menores de dieciocho años.
"""


def test_titulo_envuelto_y_rotulo_con_errata():
    unidades = _parse(TITULO_Y_ERRATA, 193)
    assert [u.clave for u in unidades] == ["193", "193-bis", "193-ter", "194"]
    _, u_bis, u_ter, u194 = unidades
    assert "193 TER" not in u_bis.cuerpo
    assert "significado del hecho" not in u_ter.cuerpo
    assert u194.titulo.endswith("para comprender el significado del hecho.")


SECCION = """Sección IV. Disposiciones generales
ARTÍCULO 203. Para el caso de los profesionistas provenientes de otras entidades federativas,
el reglamento respectivo determinará en cada caso los requisitos para otorgar su responsiva
profesional.
Sección V. Comisión de Admisión de Directores Responsables de Obra en el Estado de Oaxaca
ARTÍCULO 204. La Comisión de Admisión de Directores Responsables de Obra en el Estado de
Oaxaca, es el órgano de consulta.
"""


def test_seccion_larga_con_su_nombre():
    u203, u204 = _parse(SECCION, 203)
    assert "Sección V" not in u203.cuerpo
    assert u203.cuerpo.rstrip().endswith("profesional.")
    assert "Comisión de Admisión" in (u204.seccion + u204.epigrafe)


def test_seccion_corta_no_cambia():
    assert oaxaca._seccion_larga(SECCION.split("Sección V")[0]) == SECCION.split("Sección V")[0]
