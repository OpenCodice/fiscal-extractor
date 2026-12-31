"""Oaxaca: el cero del número de un artículo escrito con la letra O ('ARTÍCULO 8O
BIS.-' tras el 'ARTÍCULO 80.-', Ley Orgánica del Tribunal de Justicia
Administrativa y Combate a la Corrupción). Sin leerlo como 80 Bis, el artículo y
el encabezado del capítulo que lo precede quedaban dentro del 80."""
import re

from extractor.estatales import oaxaca
from extractor.parsers.articulado import parse_texto

NOTA_CAP = ("(Capítulo adicionado mediante decreto número 2516, aprobado por la LXV Legislatura del "
            "Estado el 11 de\nnoviembre del 2024 y publicado en el Periódico Oficial Extra de fecha 12 "
            "de noviembre del 2024)")
NOTA_ART = ("(Artículo adicionado mediante decreto número 2516, aprobado por la LXV Legislatura del "
            "Estado el 11 de noviembre del 2024 y publicado en el Periódico Oficial Extra de fecha 12 "
            "de noviembre del 2024)")

TEXTO = (
    "CAPÍTULO V\n"
    "DE LA DIRECCIÓN JURÍDICA\n"
    "ARTÍCULO 80.- La o el Director Jurídico será nombrado directamente por el Presidente del\n"
    "Tribunal, y dependerá exclusivamente de este o del Pleno del Tribunal.\n"
    "El Director Jurídico tendrá la facultad de expedir certificaciones de las constancias que obren\n"
    "en los expedientes o archivos del Tribunal.\n"
    "CAPÍTULO VI\n"
    "DEL CENTRO DE MECANISMOS ALTERNATIVOS DE SOLUCIÓN DE CONTROVERSIAS\n"
    "EN MATERIA DE JUSTICIA ADMINISTRATIVA\n"
    + NOTA_CAP + "\n"
    "ARTÍCULO 8O BIS.- El Centro Público de Mecanismos Alternativos de Solución de\n"
    "Controversias, como órgano especializado, ejercerá las facultades previstas en la Ley\n"
    "General de Mecanismos Alternativos de Solución de Controversias.\n"
    + NOTA_ART + "\n"
    "ARTÍCULO 81.- El Tribunal contará con un Órgano Interno de Control.\n")


def _parse(texto: str):
    return parse_texto(texto, huecos=True, perfil=oaxaca.PERFIL, notas=re.compile(oaxaca.NOTAS),
                       estatal=True)


def test_cero_escrito_con_o_tras_su_articulo():
    us = _parse(TEXTO)
    assert [(u.numero, u.ordinal.lower()) for u in us] == [(80, ""), (80, "bis"), (81, "")]
    assert "BIS" not in us[0].cuerpo and "Capítulo adicionado" not in us[0].cuerpo
    assert "MATERIA DE JUSTICIA" not in us[0].cuerpo
    assert "El Centro Público" in us[1].cuerpo and "ARTÍCULO 81" not in us[1].cuerpo


def test_la_o_ordinal_no_se_toca():
    # Sin un artículo 10 antes, '1O BIS' es el ordinal del primero.
    t = "ARTÍCULO 1O BIS.- Texto.\n"
    assert oaxaca._cero_como_o(t) == t
    t = "ARTÍCULO 7.- Texto.\nARTÍCULO 8O BIS.- Otro.\n"
    assert oaxaca._cero_como_o(t) == t
    # Una cita a media línea no es rótulo.
    t = "ARTÍCULO 80.- Texto.\nconforme al artículo 8O BIS.- de la ley.\n"
    assert oaxaca._cero_como_o(t) == t
    assert oaxaca._cero_como_o("ARTÍCULO 80.- Texto.\nARTÍCULO 8O BIS.- Otro.\n") == \
        "ARTÍCULO 80.- Texto.\nARTÍCULO 80 BIS.- Otro.\n"
