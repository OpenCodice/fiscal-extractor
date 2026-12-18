"""Ley del Notariado de Puebla: el epígrafe de una letra con punto ('C.
Certificaciones', antes del artículo 178) quedaba como último párrafo del
artículo 177, porque 'C.' es también el numeral romano de una fracción; y la
llamada de nota tras 'esta Ley' ('…del artículo 112 de esta Ley 187') se
tomaba por una cita. Renglones tal como salen del PDF."""
import re

from extractor.estatales import perfil_de_ley
from extractor.estatales.puebla import _nota_tras_su_llamada, _por_renglones
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, _es_nombre_suelto, parse_texto
from extractor.perfil import HEREDADOS, Rasgo

NOTARIADO = "puebla/ley-del-notariado"

TEXTO = """Artículo 177.- Copia certificada es la reproducción total o parcial de una escritura que la
persona titular de la Notaría expedirá sólo para lo siguiente:
III. Para remitirlas a las Autoridades Competentes, las judiciales,
ministeriales o fiscales que ordenen dicha expedición, y
IV. Para entregar al otorgante que la solicite, la reproducción de
alguno o algunos de los documentos que obren en el apéndice.
C. Certificaciones
Artículo 178.- Certificación Notarial es la relación que hace la persona titular de la
Notaría de un acto o hecho que obra en su protocolo.
"""


def test_rotulo_de_letra_es_nombre_solo_con_el_rasgo():
    perfil = perfil_de_ley(NOTARIADO)
    assert perfil.lee(Rasgo.ROTULO_DE_LETRA_CON_PUNTO)
    assert Rasgo.ROTULO_DE_LETRA_CON_PUNTO not in HEREDADOS
    assert not perfil_de_ley("puebla/codigo-fiscal").lee(Rasgo.ROTULO_DE_LETRA_CON_PUNTO)
    for s in ("C. Certificaciones", "B. Copias Certificadas", "A. Testimonios"):
        assert _es_nombre_suelto(s, estatal=perfil)
    assert not _es_nombre_suelto("C. Certificaciones", estatal=perfil_de_ley("jalisco/codigo-penal"))
    # Una fracción con texto sigue siendo fracción.
    assert not _es_nombre_suelto("C. Por no cumplir con la certificación;", estatal=perfil)
    assert not _es_nombre_suelto("C. Para entregar al otorgante que la solicite.", estatal=perfil)


def test_rotulo_de_letra_va_a_la_estructura():
    unidades = parse_texto(TEXTO, start=177, perfil=perfil_de_ley(NOTARIADO),
                           epigrafe_max=EPIGRAFE_MAX_ESTATAL)
    u = {x.numero: x for x in unidades}
    assert "Certificaciones" not in u[177].cuerpo
    assert u[177].cuerpo.rstrip().endswith("obren en el apéndice.")
    assert u[178].epigrafe == "C. Certificaciones"


def test_llamada_tras_esta_ley():
    pagina = "\n".join([
        "ARTÍCULO 242",
        "XXII. Se deroga; 186",
        "XXIII. Por no dar cumplimiento a los supuestos a que se refieren los",
        "dos últimos párrafos de las fracciones XIV y XXII del artículo 112 de",
        "esta Ley 187",
        "XXIV. Por retraso injustificado imputable al Notario;188",
        "186 Fracción reformada el 1/jul/2022 y derogada el 16/feb/2024.",
        "187 Fracción reformada el 1/jul/2022 y el 16/feb/2024.",
        "188 Fracción adicionada el 1/jul/2022 y reformada el 16/feb/2024.",
    ])
    [salida] = [p.split("\n") for p in _por_renglones(_nota_tras_su_llamada)([pagina])]
    k = salida.index("esta Ley")
    assert salida[k + 1] == "187 Fracción reformada el 1/jul/2022 y el 16/feb/2024."
    assert salida[k + 2].startswith("XXIV.")
    # 'Ley 187' de otra ley sigue siendo una cita.
    cita = "\n".join(["ARTÍCULO 5", "Lo dispuesto en la Ley 187", "y su reglamento."])
    assert [p.split("\n") for p in _por_renglones(_nota_tras_su_llamada)([cita])][0][1] == \
        "Lo dispuesto en la Ley 187"
