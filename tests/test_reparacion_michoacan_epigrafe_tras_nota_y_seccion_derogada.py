"""Michoacán: el epígrafe del rótulo tras la nota de reforma previa ('(REFORMADO,
P.O. 25 DE ABRIL DE 2017)' / 'Artículo 119. Homicidio de persona menor de
edad', Código Penal) queda en el texto, entre la nota y el primer párrafo; y el
nombre de una sección derogada sin su rótulo, tras su nota ('(DEROGADA CON LOS
ARTÍCULOS QUE LA INTEGRAN, P.O. 16 DE' / 'NOVIEMBRE DE 2012)' / 'DEL CONSEJO
CONSULTIVO', Ley Orgánica y de Procedimientos del Congreso), es estructura y no
el final del artículo anterior."""
import re

from extractor.estatales import michoacan
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto
from extractor.perfil import ESTATAL_BASE, Rasgo


def _parse(texto, perfil=michoacan.PERFIL):
    us = parse_texto(texto, 1, notas=re.compile(michoacan.NOTAS),
                     notas_previas=re.compile(michoacan.NOTAS_PREVIAS), perfil=perfil,
                     epigrafe_max=EPIGRAFE_MAX_ESTATAL)
    return {u.numero: u for u in us}


_PENAL = "".join(
    f"Artículo {n}. Epígrafe número {n}\nTexto del artículo {n}.\n" for n in range(1, 118)) + """\
Artículo 118. Homicidio en razón de parentesco o relación
A quien con conocimiento de la relación que le une con el sujeto pasivo, prive de la
vida a su ascendiente, se le impondrá de veinte a treinta y cinco años de prisión.
(REFORMADO, P.O. 25 DE ABRIL DE 2017)
Artículo 119. Homicidio de persona menor de edad
A quien dolosamente prive de la vida a una persona menor de dieciocho años de
edad, se le aplicará una pena de veinticinco a cincuenta años de prisión.
(REFORMADO PRIMER PÁRRAFO [N. DE E. REPUBLICADO], P.O. 28 DE
MARZO DE 2016)
Artículo 120. Robo calificado grave
(REFORMADO PRIMER PÁRRAFO [N. DE E. REPUBLICADO], P.O. 28 DE
MARZO DE 2016)
Se aumentará la pena del delito de robo hasta diez años de prisión cuando:
I. Se ejecute con violencia en las personas.
Artículo 121. Homicidio culposo
Al que cometa homicidio culposo (en los términos del artículo 20) se le impondrá
la pena (SIC)
Artículo 122. Lesiones
Al que cause lesiones se le impondrá prisión.
"""


def _parrafos(u):
    return [p.strip() for p in u.cuerpo.split("\n\n") if p.strip()]


def test_epigrafe_tras_nota_previa_queda_en_el_texto():
    por = _parse(_PENAL)
    diecinueve = por[119]
    assert diecinueve.epigrafe == "Homicidio de persona menor de edad"
    texto = diecinueve.cuerpo
    nota = texto.index("(REFORMADO, P.O. 25 DE ABRIL DE 2017)")
    epi = texto.index("Homicidio de persona menor de edad")
    assert nota < epi < texto.index("A quien dolosamente")
    # La nota envuelta en dos renglones, y la que el PDF repite tras el epígrafe.
    veinte = por[120]
    assert veinte.epigrafe == "Robo calificado grave"
    assert veinte.cuerpo.count("(REFORMADO PRIMER PÁRRAFO") == 2
    assert veinte.cuerpo.index("(REFORMADO PRIMER") < veinte.cuerpo.index("Robo calificado grave")
    assert veinte.cuerpo.index("Robo calificado grave") < veinte.cuerpo.index("Se aumentará")


def test_sin_nota_previa_el_epigrafe_sigue_solo_en_el_contexto():
    por = _parse(_PENAL)
    for n in (118, 121, 122):
        assert por[n].epigrafe
        assert por[n].epigrafe not in por[n].cuerpo.split("\n", 1)[1]
    # Un renglón que cierra con paréntesis y no es nota no abre el texto al epígrafe.
    assert "Lesiones" not in por[122].cuerpo.split("\n", 1)[1]


def test_sin_el_rasgo_el_epigrafe_no_entra_al_texto():
    perfil = ESTATAL_BASE.con(Rasgo.ORDINAL_VIGESIMO)
    por = _parse(_PENAL, perfil)
    assert por[119].epigrafe == "Homicidio de persona menor de edad"
    assert "Homicidio de persona menor de edad" not in por[119].cuerpo.split("\n", 1)[1]


_CONGRESO = "".join(f"ARTÍCULO {n}. Texto {n}.\n" for n in range(1, 12)) + """\
ARTÍCULO 12. (DEROGADO, P.O. 16 DE NOVIEMBRE DE 2012)
(DEROGADA CON LOS ARTÍCULOS QUE LA INTEGRAN, P.O. 16 DE
NOVIEMBRE DE 2012)
SECCIÓN IV
DEL SUBSISTEMA DE PLANEACIÓN DE LOS RECURSOS HUMANOS
ARTÍCULO 13. (DEROGADO, P.O. 16 DE NOVIEMBRE DE 2012)
(DEROGADA CON LOS ARTÍCULOS QUE LA INTEGRAN, P.O. 16 DE
NOVIEMBRE DE 2012)
DEL REGISTRO ÚNICO DE LOS SERVIDORES PARLAMENTARIOS DE
CARRERA
ARTÍCULO 14. (DEROGADO, P.O. 16 DE NOVIEMBRE DE 2012)
ARTÍCULO 15. (DEROGADO, P.O. 16 DE NOVIEMBRE DE 2012)
(DEROGADA CON LOS ARTÍCULOS QUE LA INTEGRAN, P.O. 16 DE
NOVIEMBRE DE 2012)
DEL CONSEJO CONSULTIVO
ARTÍCULO 16. (DEROGADO, P.O. 16 DE NOVIEMBRE DE 2012)
ARTÍCULO 17. Texto diecisiete.
"""


def test_nombre_de_seccion_derogada_sin_rotulo_es_estructura():
    por = _parse(_CONGRESO)
    for n in (12, 13, 15):
        assert por[n].cuerpo == f"ARTÍCULO {n}. (DEROGADO, P.O. 16 DE NOVIEMBRE DE 2012)"
    assert por[14].epigrafe == "DEL REGISTRO ÚNICO DE LOS SERVIDORES PARLAMENTARIOS DE CARRERA"
    assert por[16].epigrafe == "DEL CONSEJO CONSULTIVO"
    assert por[17].cuerpo == "ARTÍCULO 17. Texto diecisiete."


def test_sin_el_rasgo_el_nombre_queda_en_el_articulo():
    por = _parse(_CONGRESO, ESTATAL_BASE.con(Rasgo.ORDINAL_VIGESIMO))
    assert por[15].cuerpo.endswith("DEL CONSEJO CONSULTIVO")
