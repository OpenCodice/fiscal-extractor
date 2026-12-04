"""Reparación: en el Código Penal de Veracruz, la declaración de invalidez de
la Suprema Corte va en su propio renglón ANTES del artículo que anota, como
las notas de reforma ('(REFORMADO G.O. 7 DE FEBRERO DE 2013)' / '(DECLARADO
INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN)*' / 'Artículo 163 Bis. …').
Sin reconocerla, quedaba como último párrafo del artículo anterior (163, 163
Bis, 164, 165, 166 y 206 Bis), con la nota de reforma del siguiente, y la del
CAPÍTULO III se pegaba a su nombre."""
import re

from extractor.estatales import veracruz
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto

NOTA = re.compile(veracruz.NOTAS_PREVIAS)


def test_renglones_de_invalidez_son_nota_previa():
    for renglon in [
        "(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN)*",
        "(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN))*",
        "(DECLARADO INVALIDO POR SENTENCIA DE LA SCJN)*",
        "(DECLARADA INVALIDA POR SENTENCIA DE LA SCJN)",
        "(DECLARADA INVALIDA POR SENTENCIA DE SCJN)*",
        "(DECLARADO INVALIDO POR SENTENCIA DE LA SCJN*)",
    ]:
        assert NOTA.match(renglon), renglon


def test_prosa_sobre_invalidez_no_es_nota():
    for renglon in [
        "(DECLARADO INVALIDO conforme a lo dispuesto en el artículo 5)",
        "declarado inválido por sentencia de la SCJN.",
    ]:
        assert not NOTA.match(renglon), renglon


_TEXTO = """Artículo 162.-A quien obligue a otro a prestar servicios laborales, se le impondrán de uno a cuatro años
de prisión y multa hasta de cuarenta días de salario.
CAPÍTULO III
SECUESTRO
(REFORMADO, G.O. 15 DE AGOSTO DE 2008)
(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN))*
Artículo 163.- A quien prive de su libertad a otro se le sancionará con prisión.
A los sentenciados por el delito de secuestro previsto en este artículo no se les concederán los beneficios
comprendidos en la Ley de Ejecución de sanciones.*
(REFORMADO G.O. 7 DE FEBRERO DE 2013)
(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN)*
Artículo 163 Bis. Comete el delito de privación de la libertad en su modalidad de secuestro exprés, el que
disponga de otro reteniéndolo sin su consentimiento.*
(REFORMADO, G.O. 03 DE ENERO DE 2007)
(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN)*
Artículo 164.-Si el secuestrador libera espontáneamente a la víctima, se le impondrán de ocho a quince años de
prisión. *
"""


def test_invalidez_va_con_el_articulo_siguiente():
    us = parse_texto(_TEXTO, start=162, notas=re.compile(veracruz.NOTAS, re.M),
                     notas_previas=NOTA, epigrafe_max=EPIGRAFE_MAX_ESTATAL,
                     estatal=True, perfil=veracruz.PERFIL)
    por = {(u.numero, u.ordinal): u for u in us}
    u163, bis, u164 = por[(163, "")], por[(163, "Bis")], por[(164, "")]
    assert "DECLARADO" not in u163.capitulo
    def parrafos(u):
        return u.cuerpo.split("\n\n")

    assert parrafos(u163)[1:3] == ["(REFORMADO, G.O. 15 DE AGOSTO DE 2008)",
                                   "(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN))*"]
    assert u163.cuerpo.rstrip().endswith("Ley de Ejecución de sanciones.*")
    assert parrafos(bis)[1:3] == ["(REFORMADO G.O. 7 DE FEBRERO DE 2013)",
                                  "(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN)*"]
    assert bis.cuerpo.rstrip().endswith("consentimiento.*")
    assert parrafos(u164)[1:3] == ["(REFORMADO, G.O. 03 DE ENERO DE 2007)",
                                   "(DECLARADO INVALIDO POR EXTENSIÓN POR SENTENCIA DE LA SCJN)*"]
