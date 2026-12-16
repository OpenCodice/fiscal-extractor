"""Notas de reforma mal separadas del texto en Chiapas y Puebla.

Chiapas (módulo del estado):
- la nota sin paréntesis de apertura ('REFORMA PUBLICADA MEDIANTE EL P.O. NUM.
  020, DE FECHA 13 DE FEBRERO DEL 2025)', antes del 53 de la Ley Orgánica de la
  Fiscalía General) es nota previa del artículo siguiente, no cola del anterior;
- la palabra suelta tras una nota ('(… DE 2014)' / 'Reforma', antes del 165 de la
  Ley de Procedimientos Administrativos) va en el renglón de su nota: sola, pasaba
  por un epígrafe y se llevaba las notas previas que la preceden;
- la nota de invalidez de la SCJN ('(EL 16 DE FEBRERO DE 2026, EL PLENO DE LA
  SUPREMA CORTE …)') es nota.

Puebla (módulo del estado), Ley Orgánica de la Fiscalía General:
- la nota al pie con punto pegado al número ('37.Párrafo adicionado el
  10/sep/2018.') es nota y va tras su llamada ('…al Fiscal General.37');
- la llamada pegada a un sufijo con acento ('ARTÍCULO 33 Quáter70');
- la fracción I escrita con ele ('…siguientes:97' / 'l. Registrar…') no sigue
  el párrafo de la llamada.
"""
import re

from extractor.estatales import chiapas, puebla
from extractor.parsers.articulado import EPIGRAFE_MAX_ESTATAL, parse_texto


def _chiapas(texto: str, inicio: int) -> dict[int, str]:
    us = parse_texto(texto, inicio, perfil=chiapas.PERFIL, epigrafe_max=EPIGRAFE_MAX_ESTATAL,
                     notas=re.compile(chiapas.NOTAS), notas_previas=re.compile(chiapas.NOTAS_PREVIAS))
    return {u.numero: u.cuerpo for u in us}


def test_chiapas_nota_previa_sin_parentesis_de_apertura():
    texto = "\n".join([
        "Artículo 52. El Reglamento y demás disposiciones aplicables establecerán",
        "sistemas de estímulos económicos.",
        "(REFORMA PUBLICADA MEDIANTE P.O. NÚM. 251 DE FECHA 02 DE NOVIEMBRE DE 2022)",
        "REFORMA PUBLICADA MEDIANTE EL P.O. NUM. 020, DE FECHA 13 DE FEBRERO DEL 2025)",
        "Artículo 53. Los Fiscales del Ministerio Público que estén sujetos a proceso",
        "penal serán suspendidos.",
    ])
    cuerpos = _chiapas(texto, 52)
    assert "REFORMA" not in cuerpos[52]
    assert "(REFORMA PUBLICADA MEDIANTE P.O. NÚM. 251" in cuerpos[53]
    assert "REFORMA PUBLICADA MEDIANTE EL P.O. NUM. 020, DE FECHA 13 DE FEBRERO DEL 2025)" in cuerpos[53]
    assert cuerpos[53].index("NUM. 020") < cuerpos[53].index("Los Fiscales")
    assert re.match(chiapas.NOTAS,
                    "REFORMA PUBLICADA MEDIANTE EL P.O. NUM. 020, DE FECHA 13 DE FEBRERO DEL 2025)")
    # Un párrafo de la ley que empieza con esas palabras no es nota.
    assert not re.match(chiapas.NOTAS_PREVIAS, "Reforma publicada mediante decreto del Congreso.")


def test_chiapas_palabra_suelta_tras_la_nota_previa():
    texto = "\n".join([
        "ARTÍCULO 164.- Las autoridades están obligadas a cumplir las sentencias.",
        "(Reformado mediante P.O. Núm. 299 de fecha 11 de Mayo 2011.)",
        "Los plazos para el cumplimiento de sentencia que establece este artículo, empezarán a",
        "correr a partir del día hábil siguiente a aquél en que aquélla cause estado.",
        "(Reformado mediante P.O. Núm. 299 de fecha 11 de Mayo 2011.)",
        "(REFORMA PUBLICADA MEDIANTE P.O. NUM. 143-2DA. SECCION DE FECHA 15 DE OCTUBRE DE 2014)",
        "Reforma",
        "(reforma publicada mediante P.O. núm. 122, de fecha 19 de agosto de 2020, decreto 260)",
        "ARTÍCULO 165.- A fin de asegurar el pleno cumplimiento de las resoluciones del Juez",
        "a que este precepto se refiere, podrán actuar a petición de parte.",
    ])
    cuerpos = _chiapas(texto, 164)
    assert cuerpos[164].rstrip().endswith("cause estado.")
    c = cuerpos[165]
    assert c.count("(Reformado mediante P.O. Núm. 299 de fecha 11 de Mayo 2011.)") == 1
    assert "(REFORMA PUBLICADA MEDIANTE P.O. NUM. 143-2DA. SECCION DE FECHA 15 DE OCTUBRE DE 2014) Reforma" in c
    assert c.index("2011") < c.index("2014") < c.index("2020") < c.index("A fin de asegurar")


def test_chiapas_nota_de_invalidez_de_la_scjn():
    nota = ("(EL 16 DE FEBRERO DE 2026, EL PLENO DE LA SUPREMA CORTE DE JUSTICIA DE LA NACIÓN, "
            "EN EL RESOLUTIVO SEGUNDO DE LA SENTENCIA DICTADA AL RESOLVER LA ACCIÓN DE "
            "INCONSTITUCIONALIDAD 68/2025, … DECLARÓ LA INVALIDEZ DE LA PORCIÓN NORMATIVA TACHADA)")
    assert re.match(chiapas.NOTAS, nota)
    assert not re.match(chiapas.NOTAS_PREVIAS, nota)
    assert not re.match(chiapas.NOTAS, "(EL ESTADO DE CHIAPAS ES LIBRE Y SOBERANO)")


def _puebla(paginas: list[str]) -> list[str]:
    return "\n".join(puebla._por_renglones(puebla._nota_tras_su_llamada)(paginas)).split("\n")


def test_puebla_nota_con_punto_pegado_al_numero():
    pagina = "\n".join([
        "ARTÍCULO 16",
        "Las ausencias temporales del Fiscal General serán suplidas.",
        "Si la ausencia fuera mayor a treinta días, el Fiscal General nombrará encargado",
        "disposiciones legales confieren al Fiscal General.37",
        "El nombramiento a que se refiere el párrafo anterior, será notificado al",
        "Puebla. 38",
        "ARTÍCULO 17",
        "El Fiscal General no es recusable.",
        "37.Párrafo adicionado el 10/sep/2018.",
        "38.Párrafo adicionado el 10/sep/2018.",
    ])
    assert re.match(puebla.NOTAS, "37.Párrafo adicionado el 10/sep/2018.")
    assert not re.match(puebla.NOTAS, "3. Párrafo adicionado al texto del convenio")
    assert _puebla([pagina]) == [
        "ARTÍCULO 16",
        "Las ausencias temporales del Fiscal General serán suplidas.",
        "Si la ausencia fuera mayor a treinta días, el Fiscal General nombrará encargado",
        "disposiciones legales confieren al Fiscal General.",
        "37.Párrafo adicionado el 10/sep/2018.",
        "El nombramiento a que se refiere el párrafo anterior, será notificado al",
        "Puebla.",
        "38.Párrafo adicionado el 10/sep/2018.",
        "ARTÍCULO 17",
        "El Fiscal General no es recusable.",
    ]


def test_puebla_llamada_tras_sufijo_con_acento():
    pagina = "\n".join([
        "ARTÍCULO 33 Ter69",
        "La vinculación a proceso dará lugar a la suspensión.",
        "ARTÍCULO 33 Quáter70",
        "Cuando proceda la separación, deberá ordenarse la cancelación del certificado.",
        "CAPÍTULO IX",
        "SE DEROGA71",
        "ARTÍCULO 3472",
        "Se Deroga.",
        "69 Articulo adicionado el 29/dic/2017.",
        "70 Articulo adicionado el 29/dic/2017.",
        "71 Capítulo derogado el 4/nov/2021.",
        "72 Artículo derogado el 4/nov/2021.",
    ])
    salida = _puebla([pagina])
    assert "ARTÍCULO 33 Quáter" in salida
    k = salida.index("Cuando proceda la separación, deberá ordenarse la cancelación del certificado.")
    assert salida[k + 1] == "70 Articulo adicionado el 29/dic/2017."


def test_puebla_fraccion_i_con_ele_tras_la_llamada():
    pagina = "\n".join([
        "ARTÍCULO 46",
        "Además de lo señalado en el artículo anterior, los agentes",
        "investigadores tendrán las obligaciones siguientes:97",
        "l. Registrar los datos de las actividades e investigaciones que realicen",
        "y rendir los informes señalados en los protocolos de actuación;",
        "II. Remitir a la instancia que corresponda la información recopilada.",
        "97 Párrafo reformada el 29/dic/2017.",
    ])
    assert _puebla([pagina])[2:5] == [
        "investigadores tendrán las obligaciones siguientes:",
        "97 Párrafo reformada el 29/dic/2017.",
        "l. Registrar los datos de las actividades e investigaciones que realicen",
    ]
    # Un renglón en minúscula que sí sigue el párrafo no cambia.
    assert puebla._sigue_el_parrafo("las disposiciones aplicables.")
