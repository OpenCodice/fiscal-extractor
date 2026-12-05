"""Reparación: en el Código Penal de Veracruz, dos notas que anotan un capítulo
quedaban como último párrafo del artículo anterior:

- '(ADICIONADO, CAPÍTULO VI TER, G.O. 27 DE ENERO DE 2015)(F. E. 20 DE FEBRERO
  DE 2015)' antes de 'CAPÍTULO VI TER' (tras el 173 Bis): la fe de erratas
  abreviada 'F. E.' no se reconocía como nota.
- '*' / 'Nota de Editor. Este Capítulo fue Derogado …' en varios renglones,
  tras el 318 Nonies y antes de 'CAPÍTULO III': anota el capítulo, no el
  artículo."""
import re

from extractor.estatales import veracruz
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto

NOTA = re.compile(veracruz.NOTAS_PREVIAS)


def _parse(texto, start):
    us = parse_texto(texto, start=start, notas=re.compile(veracruz.NOTAS, re.M),
                     notas_previas=NOTA, epigrafe_max=EPIGRAFE_MAX_ESTATAL,
                     estatal=True, perfil=veracruz.PERFIL)
    return {(u.numero, u.ordinal): u for u in us}


def test_fe_de_erratas_abreviada_es_nota():
    assert NOTA.match("(ADICIONADO, CAPÍTULO VI TER, G.O. 27 DE ENERO DE 2015)(F. E. 20 DE FEBRERO DE 2015)")
    assert NOTA.match("(F. E. 20 DE FEBRERO DE 2015)")
    assert not NOTA.match("(F. E. de la autoridad)")


_TEXTO_FE = """Artículo 173.-Al que amenace a otro se le impondrá prisión.
Artículo 173 Bis. Al que por cualquier medio realice una llamada se le impondrá prisión.
Este delito se perseguirá de oficio.
(ADICIONADO, CAPÍTULO VI TER, G.O. 27 DE ENERO DE 2015)(F. E. 20 DE FEBRERO DE 2015)
CAPÍTULO VI TER
Cobranza Ilegítima
(ADICIONADO, G.O. 27 DE ENERO DE 2015)
Artículo 173 ter. Al que, con la intención de requerir el pago de una deuda, utilice medios ilegítimos, se
le impondrá prisión de seis meses a dos años.
"""


def test_nota_con_fe_de_erratas_no_queda_en_el_articulo():
    por = _parse(_TEXTO_FE, 173)
    bis = por[(173, "Bis")]
    assert bis.cuerpo.rstrip().endswith("Este delito se perseguirá de oficio.")
    assert "F. E." not in bis.cuerpo


_TEXTO_EDITOR = """Artículo 318.-Al servidor público que abuse se le impondrá prisión.
Artículo 318 Nonies. Son circunstancias agravantes:
e) Tener más de sesenta años de edad o menos de dieciocho; y
f) Su condición migratoria, aislamiento social, cultural o lingüístico.
*
Nota de Editor. Este Capítulo fue Derogado por el Decreto 678 publicado en la Gaceta Oficial de fecha 4 de
septiembre de 2018; Abrogado posteriormente por el Decreto 762 publicado en la Gaceta Oficial del Estado el
27 de septiembre de 2018, conforme a la Ley
General citada. (Ver al final de este documento en la sección de registro de reformas y modificaciones, las
fichas de reforma No. 92 y 95)
CAPÍTULO III
INCUMPLIMIENTO DEL DEBER LEGAL
Artículo 319.-Se impondrán de uno a ocho años de prisión al
servidor público que deje de cumplir con los deberes inherentes a su empleo.
"""


def test_nota_del_editor_sobre_el_capitulo_no_queda_en_el_articulo():
    assert veracruz._nota_de_capitulo_en_un_renglon(_TEXTO_EDITOR).count("\n* Nota de Editor. Este Capítulo") == 1
    por = _parse(_TEXTO_EDITOR, 318)
    nonies, u319 = por[(318, "Nonies")], por[(319, "")]
    assert nonies.cuerpo.rstrip().endswith("cultural o lingüístico.")
    assert "Nota de Editor" not in nonies.cuerpo
    assert "Nota de Editor" not in u319.cuerpo


def test_nota_del_editor_sin_encabezado_despues_no_se_junta():
    texto = _TEXTO_EDITOR.replace("CAPÍTULO III\nINCUMPLIMIENTO DEL DEBER LEGAL\n", "")
    assert veracruz._nota_de_capitulo_en_un_renglon(texto) == texto
