"""Veracruz: notas y cortes de párrafo del Código Hacendario Municipal, el Código
de Procedimientos Civiles y el Código Financiero.

- La nota con el verbo de letras cambiadas ('(ADICIONDAO, G.O. |5 DE MARZO DE
  2017)', antes de 'Artículo 22 Bis.') es la nota previa del artículo que sigue.
- El rótulo '339-A', sin la palabra 'ARTICULO', solo en su renglón y tras su nota
  previa, abre el artículo 339-A (antes quedaba dentro del 339 con su título y
  su capítulo, y un renglón de la fracción III se perdía).
- '*Nota de Editor: …' en dos renglones, tras el texto que anota (art. 186 del
  Código Financiero), es una nota, no texto de la ley.
- Tras una tabla cuyas filas acaban en cifra ('HELICÓPTEROS 551.00', '9 0.500'),
  el párrafo en prosa que sigue es otro párrafo.
- El párrafo que acaba al pie de la página sin su punto en un renglón corto
  ('prioritaria') y el que abre la siguiente ('El Municipio y las entidades…')
  son dos párrafos.
- El texto pegado al rótulo sin espacio ('Artículo 112.-Se impondrá…') tras la
  nota previa conserva el corte que dice la geometría ('…multa de 32.888 a' /
  '548.135 UMA, …' es un solo párrafo).
"""
import re

from extractor.estatales import veracruz
from extractor.normalize import normalize_body
from extractor.parsers.articulado import (ARTICULO_ESTATAL_RE, _rotulo_sin_palabra_tras_nota,
                                          cortes_geometricos, parse_texto)
from extractor.perfil import ESTATAL_BASE, Rasgo

NOTAS = re.compile(veracruz.NOTAS)
PREVIAS = re.compile(veracruz.NOTAS_PREVIAS)


def _ver(texto: str, start: int = 1):
    return parse_texto(texto, start, notas=NOTAS, notas_previas=PREVIAS, perfil=veracruz.PERFIL)


def _cuerpo(u, cortes=None):
    return normalize_body(u.cuerpo, "", notas=NOTAS, rotulo=ARTICULO_ESTATAL_RE,
                          cortes=cortes if cortes is not None else {})


def test_nota_con_el_verbo_de_letras_cambiadas_es_del_articulo_siguiente():
    t = ("Artículo 22.-Los productos son contraprestaciones por los servicios.\n"
         "agrícolas, ganaderas, pesqueras, silvícolas o cualesquiera otras de naturaleza similar.\n"
         "(ADICIONDAO, G.O. |5 DE MARZO DE 2017)\n"
         "Artículo 22 Bis. Se exentará toda contribución, aprovechamiento o producto.\n"
         "Artículo 23.-Las participaciones federales son fondos.\n")
    us = _ver(t, 22)
    assert [(u.numero, u.ordinal) for u in us] == [(22, ""), (22, "Bis"), (23, "")]
    assert "ADICIONDAO" not in us[0].cuerpo
    assert _cuerpo(us[1]).startswith("_(ADICIONDAO, G.O. |5 DE MARZO DE 2017)_")
    assert PREVIAS.match("(REFROMADA, G.O. 2 DE JULIO DE 2026)")


def test_rotulo_sin_la_palabra_articulo_tras_su_nota():
    pagina = ("claridad. Los errores que se cometan en esta certificación serán corregidos por el juez.\n"
              "(ADICIONADO CON EL CAPITULO Y LOS ARTÍCULOS QUE LO INTEGRAN,\n"
              "G.O. 31 DE MARZO DE 1988)\n"
              "TITULO SEXTO BIS\n"
              "(ADICIONADO CON LOS ARTICULOS QUE LO INTEGRAN, G.O. 31 DE MARZO DE 1988)\n"
              "CAPITULO UNICO\n"
              "De la suspensión del procedimiento\n"
              "(REFORMADO, G.O. 29 DE JULIO DE 2013)\n"
              "339-A\n"
              "El procedimiento se suspenderá:\n"
              "III. Cuando por decisión del juez, o de común acuerdo, las partes decidan iniciar un procedimiento\n"
              "de medios alternativos o justicia alternativa, suspensión que prevalecerá hasta la conclusión del\n"
              "mismo; y\n"
              "IV. Cuando lo determine la ley.\n"
              "(ADICIONADO, G.O. 31 DE MARZO DE 1988)\n"
              "ARTICULO 339-B\n"
              "Tan pronto como en autos aparezca una causa de suspensión.\n")
    limpio = _rotulo_sin_palabra_tras_nota(pagina, PREVIAS)
    assert "\nARTICULO 339-A\nEl procedimiento" in limpio
    # Sin su nota previa encima, un número suelto no es rótulo.
    assert _rotulo_sin_palabra_tras_nota("Texto.\n339-A\nEl texto sigue.", PREVIAS).count("ARTICULO") == 0
    us = _ver("ARTICULO 339\nPara que las sentencias produzcan efectos.\n" + limpio.split("\n", 1)[1], 339)
    assert [(u.numero, u.letra) for u in us] == [(339, ""), (339, "A"), (339, "B")]
    assert "suspenderá" not in us[0].cuerpo
    assert "de medios alternativos o justicia alternativa" in _cuerpo(us[1])
    assert us[1].capitulo.startswith("CAPITULO UNICO")
    assert Rasgo.ROTULO_SIN_PALABRA_TRAS_NOTA in veracruz.PERFIL.rasgos
    assert Rasgo.ROTULO_SIN_PALABRA_TRAS_NOTA not in ESTATAL_BASE.rasgos


def test_nota_del_editor_con_asterisco_es_nota():
    t = ("Artículo 186.-Son facultades:\n"
         "XLIII.-Las demás facultades que le señalen las disposiciones legales aplicables.*\n"
         "*Nota de Editor: Modificada su numeración por corrimiento, por la adición de la fracción XLII, del\n"
         "decreto 236 de fecha 1 de julio de 2022.\n"
         "Artículo 187. Son facultades exclusivas de las unidades.\n")
    us = _ver(t, 186)
    assert [u.numero for u in us] == [186, 187]
    parrafos = _cuerpo(us[0]).split("\n\n")
    assert parrafos[-1] == ("_*Nota de Editor: Modificada su numeración por corrimiento, por la "
                            "adición de la fracción XLII, del decreto 236 de fecha 1 de julio de 2022._")
    assert parrafos[-2].endswith("aplicables.*")


def test_parrafo_en_prosa_tras_una_tabla_con_cifras():
    t = ("Artículo 136.-Tratándose de vehículos de más de diez años, el impuesto se pagará conforme a la siguiente:\n"
         "TABLA\n"
         "TIPO DE VEHÍCULOS CUOTA $\n"
         "AERONAVES:\n"
         "Hélice 448.00\n"
         "Turbohélice 2,480.00\n"
         "Reacción 3,583.00\n"
         "HELICÓPTEROS 551.00\n"
         "Tratándose de motocicletas de más de diez años modelos anteriores al de aplicación de este\n"
         "Capítulo, el impuesto se pagará a la tasa del 0%.\n"
         "Artículo 137.-Tratándose de los vehículos señalados, de acuerdo con la siguiente:\n"
         "TABLA\n"
         "Años de antigüedad Factor\n"
         "8 0.667\n"
         "9 0.500\n"
         "Para los efectos de este artículo, los años de antigüedad se calcularán con base en el número de\n"
         "años transcurridos.\n")
    us = _ver(t, 136)
    j, m = (_cuerpo(u).split("\n\n") for u in us)
    assert j[-2].endswith("HELICÓPTEROS 551.00") and j[-1].startswith("Tratándose de motocicletas")
    assert m[-2].endswith("9 0.500") and m[-1].startswith("Para los efectos")


MARGEN = 527.0


def _renglon(texto, top, x1=MARGEN, x0=85.0, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": MARGEN, "palabra": palabra}


def _pagina(renglones):
    return [_renglon(f"relleno {k} que llega al margen del renglón", 100.0 + 11.5 * k) for k in range(5)] + renglones


def test_parrafo_sin_punto_al_pie_de_la_pagina():
    a = _pagina([_renglon("participaciones federales, cuando no se afecten los programas de gasto corriente ni de inversión", 695.0, 526.0),
                 _renglon("prioritaria", 706.0, 127.0)])
    b = _pagina([_renglon("El Municipio y las entidades podrán otorgar en garantía ingresos hacendarios presentes y futuros,", 760.0),
                 _renglon("sin exceder el término de su administración, salvo autorización expresa del Congreso.", 771.5, 466.0)])
    texto = "\n".join(r["texto"] for r in a[5:] + b[5:])
    cortes = cortes_geometricos([a, b], texto, perfil=veracruz.PERFIL)
    assert cortes[("prioritaria", b[5]["texto"])] is True
    # Sin el rasgo, la geometría no lo decide (y el texto los uniría).
    assert ("prioritaria", b[5]["texto"]) not in cortes_geometricos([a, b], texto, perfil=ESTATAL_BASE)
    # Un renglón que acaba en partícula sigue en la página siguiente.
    a[-1]["texto"] = "prioritaria del"
    texto = "\n".join(r["texto"] for r in a[5:] + b[5:])
    assert cortes_geometricos([a, b], texto, perfil=veracruz.PERFIL).get(
        ("prioritaria del", b[5]["texto"])) is not True


def test_texto_pegado_al_rotulo_tras_la_nota_conserva_el_corte():
    cuerpo = ("Artículo 112.-\n"
              "(REFORMADO, G.O. 11 DE SEPTIEMBRE DE 2018)\n"
              "Se impondrá prisión de seis meses a tres años y se impondrá multa de 32.888 a\n"
              "548.135 UMA, a quien entregue u ofrezca dinero o dádivas a los servidores públicos municipales,\n"
              "para incurrir en alguno de los delitos previstos por este Título.\n")
    cortes = {("Artículo 112.-Se impondrá prisión de seis meses a tres años y se impondrá multa de 32.888 a",
               "548.135 UMA, a quien entregue u ofrezca dinero o dádivas a los servidores públicos municipales,"): False}
    parrafos = normalize_body(cuerpo, "", notas=NOTAS, rotulo=ARTICULO_ESTATAL_RE, cortes=cortes).split("\n\n")
    assert parrafos[0] == "_(REFORMADO, G.O. 11 DE SEPTIEMBRE DE 2018)_"
    assert len(parrafos) == 2 and "32.888 a 548.135 UMA" in parrafos[1]
