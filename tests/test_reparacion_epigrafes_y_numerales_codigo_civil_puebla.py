"""Puebla, Código Civil (revisión completa del alta):

- 'III. … del concurso del deudor; o,' / 'SIMULACIÓN DE ACTOS JURÍDICOS' /
  'Artículo 2045' (y '…interrumpir la prescripción' / 'DERECHO DE RETENCIÓN' /
  'Artículo 2061'): el epígrafe en MAYÚSCULAS tras una fracción sin punto final
  quedaba pegado a ella;
- '2, … ; o,' / '3, Desde que cesó la incapacidad…' (776), '2o notificarse al
  deudor; y,' / '3o inscribirse…' (2933): cada numeral abre su párrafo;
- 'Artículo 1997395' / … / 'DAÑO EN LOS BIENES' / 'Artículo 1998' / '395
  Artículo reformado el 14/sep/1998.': la nota del rótulo va al final del 1997,
  antes del epígrafe, y no se pierde."""
import re

from extractor.estatales import puebla
from extractor.estatales.puebla import _corte_antes_del_numeral, _nota_tras_su_llamada, _por_renglones
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto
from extractor.perfil import ESTATAL_BASE, Rasgo


def _parse(texto, perfil):
    return parse_texto(texto, perfil=perfil, huecos=True, epigrafe_max=EPIGRAFE_MAX_ESTATAL,
                       notas=re.compile(puebla.NOTAS))


def test_epigrafe_en_mayusculas_tras_fraccion_abierta():
    assert puebla.PERFIL.lee(Rasgo.EPIGRAFE_MAYUSCULAS_TRAS_FRACCION_ABIERTA)
    assert not ESTATAL_BASE.lee(Rasgo.EPIGRAFE_MAYUSCULAS_TRAS_FRACCION_ABIERTA)
    texto = "\n".join([
        "Artículo 2044",
        "Cuando la enajenación produzca la insolvencia del deudor, se presume fraudulenta:",
        "",
        "I. Si es hecha por persona contra quien se hubiese pronunciado sentencia;",
        "",
        "II. Si se ejecutan dentro del plazo de treinta días anteriores a la",
        "declaración del concurso del deudor; o,",
        "SIMULACIÓN DE ACTOS JURÍDICOS",
        "Artículo 2045",
        "El acreedor podrá:",
        "",
        "I. Promover, por su deudor, la expedición de un título ejecutivo;",
        "",
        "II. Interpelar a la persona a quien pretende demandar, para",
        "interrumpir la prescripción",
        "DERECHO DE RETENCIÓN",
        "Artículo 2046",
        "Existirá el derecho de retención cuando la ley lo autorice.",
    ])
    u = _parse(texto, puebla.PERFIL)
    assert [x.numero for x in u] == [2044, 2045, 2046]
    assert "SIMULACIÓN" not in u[0].cuerpo and u[0].cuerpo.rstrip().endswith("deudor; o,")
    assert "RETENCIÓN" not in u[1].cuerpo and u[1].cuerpo.rstrip().endswith("prescripción")
    assert u[1].epigrafe == "SIMULACIÓN DE ACTOS JURÍDICOS"
    assert u[2].epigrafe == "DERECHO DE RETENCIÓN"
    # Sin el rasgo, el epígrafe se queda en el cuerpo, como antes.
    base = _parse(texto, ESTATAL_BASE)
    assert "SIMULACIÓN DE ACTOS JURÍDICOS" in base[0].cuerpo


def test_numeral_con_coma_o_con_o_abre_parrafo():
    texto = "\n".join([
        "en el lapso de dos años contados:",
        "1, Desde que se cumpla la mayor edad:",
        "2, Desde que se hayan recibido los bienes y la cuenta de la tutela; o,",
        "3, Desde que cesó la incapacidad en los demás casos previstos por la",
        "ley.",
        "1o hacerse constar en escritura pública;",
        "2o notificarse al deudor; y,",
        "3o inscribirse en el Registro Público de la Propiedad.",
    ])
    assert _corte_antes_del_numeral(texto).split("\n") == [
        "en el lapso de dos años contados:",
        "1, Desde que se cumpla la mayor edad:",
        "2, Desde que se hayan recibido los bienes y la cuenta de la tutela; o,",
        "",
        "3, Desde que cesó la incapacidad en los demás casos previstos por la",
        "ley.",
        "1o hacerse constar en escritura pública;",
        "",
        "2o notificarse al deudor; y,",
        "",
        "3o inscribirse en el Registro Público de la Propiedad.",
    ]
    # Sin el numeral anterior con la misma marca, o con prosa, no se corta.
    for t in ("artículos 1,\n2, 3 y 4 de esta ley;\n3, otro", "2, Que el acreedor;\n3o inscribirse."):
        assert _corte_antes_del_numeral(t) == t


def test_nota_del_rotulo_va_antes_del_epigrafe_en_mayusculas():
    pagina = "\n".join([
        "Artículo 1996",
        "de los costos que esto origine.",
        "Artículo 1997395",
        "El Estado protegerá de manera facultativa a quienes sufran daños",
        "personales por la comisión de un hecho ilícito.",
        "DAÑO EN LOS BIENES",
        "Artículo 1998",
        "Cuando el daño se cause en un bien corpóreo.",
        "395 Artículo reformado el 14/sep/1998.",
    ])
    [salida] = _por_renglones(_nota_tras_su_llamada)([pagina])
    assert salida.split("\n") == [
        "Artículo 1996",
        "de los costos que esto origine.",
        "Artículo 1997",
        "El Estado protegerá de manera facultativa a quienes sufran daños",
        "personales por la comisión de un hecho ilícito.",
        "395 Artículo reformado el 14/sep/1998.",
        "DAÑO EN LOS BIENES",
        "Artículo 1998",
        "Cuando el daño se cause en un bien corpóreo.",
    ]
