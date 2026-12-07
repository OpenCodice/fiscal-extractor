"""El Presupuesto de Egresos de la Federación: sus cortes de párrafo los decide
la geometría del PDF (renglones justificados, párrafos con sangría), no el
punto final del renglón. Renglones de PEF_2027.pdf (arts. 1, 13 y 29)."""
from extractor.normalize import normalize_body
from extractor.parsers.articulado import cortes_geometricos, usa_cortes_geometricos
from extractor.registro import Documento

MARGEN = 541


def _r(top, x0, x1, texto, palabra=20.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "palabra": palabra,
            "margen": MARGEN, "justificada": True}


PAGINA = [
    _r(385.2, 85.3, 541.4, "Artículo 1. La planeación, el ejercicio, el control, el seguimiento y la evaluación del gasto"),
    _r(397.5, 70.9, 541.3, "que, en el marco de dichas leyes, estén establecidas en otros ordenamientos y en este Presupuesto de Egresos."),
    _r(409.8, 70.9, 541.2, "Para el caso de la información financiera que derive del ejercicio del gasto, esta deberá preservar en todo momento"),
    _r(422.1, 70.9, 120.5, "armonizada."),
    _r(439.4, 85.3, 541.2, "Las definiciones previstas en el artículo 2 de la Ley Federal de Presupuesto y Responsabilidad Hacendaria serán"),
    _r(451.7, 70.9, 215.1, "aplicables para el presente Decreto."),
    _r(469.0, 85.3, 541.2, "II. La remuneración total anual se integran en términos de los artículos 7 y 12, inciso"),
    _r(481.0, 70.9, 541.3, "a), de la Ley Federal de Remuneraciones de los Servidores Públicos y conforme a lo siguiente:", 7.3),
    _r(493.0, 70.9, 283.7, "continuación se señalan con sus respectivos montos:"),
    _r(509.3, 85.3, 302.1, "i. Los montos correspondientes a sueldos y salarios, y", 7.3),
    _r(525.7, 85.3, 291.0, "ii. Los montos correspondientes a las prestaciones.", 9.8),
    _r(542.0, 85.3, 541.2, "n) Se promoverá la transparencia y acceso a la información pública, así como la eficiencia y eficacia de los", 10.8),
    _r(553.5, 70.9, 150.6, "recursos públicos, y"),
    _r(569.9, 85.3, 541.2, "ñ) Se promoverá el establecimiento de una estructura informática que permita homologar la información", 10.8),
    _r(581.4, 70.9, 362.8, "proveniente de los datos de las personas beneficiarias de los programas."),
]
# Más renglones de párrafo para que el interlineado se mida bien.
RELLENO = [_r(600.0 + 11.5 * k, 70.9, 541.2, f"renglón de relleno número {k} del mismo párrafo") for k in range(12)]
TEXTO = "\n".join(r["texto"] for r in PAGINA + RELLENO)


def test_solo_el_presupuesto_usa_la_geometria_entre_las_federales():
    assert usa_cortes_geometricos(Documento("pef-2027", "PEF", "PEF_2027", "ley", "articulado"))
    assert usa_cortes_geometricos(Documento("pef-2026", "PEF", "PEF_2026", "ley", "articulado"))
    assert not usa_cortes_geometricos(Documento("lft", "LFT", "LFT", "ley", "articulado"))
    assert not usa_cortes_geometricos(Documento("lfprh", "LFPRH", "LFPRH", "ley", "articulado"))


def test_renglon_justificado_que_acaba_en_punto_sigue():
    cortes = cortes_geometricos([PAGINA + RELLENO], TEXTO, 11.0, sangria_abre=True)
    assert cortes[(PAGINA[1]["texto"], PAGINA[2]["texto"])] is False
    assert cortes[(PAGINA[6]["texto"], PAGINA[7]["texto"])] is False


def test_sangria_con_espacio_abre_parrafo_aunque_no_llegue_a_uno_y_medio():
    cortes = cortes_geometricos([PAGINA + RELLENO], TEXTO, 11.0, sangria_abre=True)
    assert cortes[(PAGINA[9]["texto"], PAGINA[10]["texto"])] is True
    assert cortes[(PAGINA[12]["texto"], PAGINA[13]["texto"])] is True
    # Sin la regla del PEF, la geometría no decide ese par (lo decide el texto).
    sin = cortes_geometricos([PAGINA + RELLENO], TEXTO, 11.0)
    assert (PAGINA[12]["texto"], PAGINA[13]["texto"]) not in sin


def test_cuerpo_del_articulo_con_los_cortes_del_pdf():
    cortes = cortes_geometricos([PAGINA + RELLENO], TEXTO, 11.0, sangria_abre=True)
    cuerpo = "\n".join(r["texto"] for r in PAGINA)
    texto = normalize_body(cuerpo, "Artículo 1", cortes=cortes, citas_pendientes=True)
    parrafos = texto.split("\n\n")
    assert parrafos[0].endswith("en este Presupuesto de Egresos. Para el caso de la información "
                                "financiera que derive del ejercicio del gasto, esta deberá "
                                "preservar en todo momento armonizada.")
    assert "artículos 7 y 12, inciso a), de la Ley Federal" in texto
    assert "i. Los montos correspondientes a sueldos y salarios, y" in parrafos
    assert "ii. Los montos correspondientes a las prestaciones." in parrafos
    assert parrafos[-2].endswith("eficacia de los recursos públicos, y")
    assert parrafos[-1].startswith("ñ) Se promoverá el establecimiento")


def test_sangria_abre_parrafo_aunque_el_espacio_sea_el_de_un_renglon():
    # PEF_2026.pdf, art. 25: 13.9 puntos entre los renglones, la sangría manda.
    pagina = [
        _r(503.8, 70.9, 541.2, "Hacendaria, en el presente ejercicio fiscal surja la obligación de adquirir los bienes"),
        _r(514.7, 70.9, 530.3, "respectivo, el monto máximo de compromiso de inversión será aquél establecido en el Anexo 6.E, de este Decreto.", 7.0),
        _r(528.6, 85.3, 541.4, "Las previsiones necesarias para cubrir las obligaciones de inversión física por concepto", 7.0),
        _r(539.6, 70.9, 541.2, "costo financiero de los proyectos de infraestructura productiva de largo plazo de inversión"),
    ] + RELLENO
    texto = "\n".join(r["texto"] for r in pagina)
    cortes = cortes_geometricos([pagina], texto, 11.0, sangria_abre=True)
    assert cortes[(pagina[1]["texto"], pagina[2]["texto"])] is True
    assert cortes[(pagina[2]["texto"], pagina[3]["texto"])] is False
