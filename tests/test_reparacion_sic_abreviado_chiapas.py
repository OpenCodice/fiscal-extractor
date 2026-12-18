"""Chiapas, Código Civil: el rótulo abreviado con la errata que el PDF señala
('ART. 157 (SIC).-' entre el 256 Bis y el 258) es el artículo esperado, no
texto del anterior; el 'ART. 2769 (SIC).-' repetido tras el 2769 y antes del
2770 no ocupa ningún hueco y se queda como texto."""
from extractor.estatales import chiapas


def test_sic_en_hueco_se_lee_como_rotulo():
    pagina = ("ART. 256 BIS.- EL JUEZ EN TODO TIEMPO PODRAN MODIFICAR LAS\n"
              "DETERMINACIONES QUE HAYA TOMADO.\n"
              "ART. 157 (SIC).- DECLARADA LA NULIDAD DEL MATRIMONIO SE\n"
              "PROCEDERA A LA DIVISION DE LOS BIENES COMUNES.\n"
              "ART. 258.- DECLARADA LA NULIDAD DEL MATRIMONIO, SE OBSERVARA\n")
    salida = chiapas._rotulos_abreviados_con_letra([pagina])[0]
    assert "\nARTÍCULO 157 (SIC).- DECLARADA" in salida


def test_sic_con_el_numero_anterior_repetido():
    pagina = ("ART. 1390.- LA DECLARACION NO SE REQUIERE.\n"
              "ART. 1392 (SIC).- EL LEGATARIO PUEDE EXIGIR QUE EL HEREDERO\n"
              "OTORGUE FIANZA.\n"
              "ART. 1392.- SI SOLO HUBIERE LEGATARIOS, PODRAN ESTOS EXIGIRSE.\n")
    salida = chiapas._rotulos_abreviados_con_letra([pagina])[0]
    assert "\nARTÍCULO 1392 (SIC).- EL LEGATARIO" in salida


def test_sic_sin_hueco_queda_como_texto():
    pagina = ("ART. 2769.- LA FIANZA PUEDE CONSTITUIRSE, NO SOLO CONVENCIONAL,\n"
              "GRATUITA O A TITULO ONEROSO.\n"
              "ART. 2769 (SIC).- LA FIANZA PUEDE CONSTITUIRSE, NO SOLO EN FAVOR\n"
              "DEL DEUDOR PRINCIPAL.\n"
              "ART. 2770.- LA FIANZA NO PUEDE EXISTIR SIN UNA OBLIGACION VALIDA.\n")
    salida = chiapas._rotulos_abreviados_con_letra([pagina])[0]
    assert "\nART. 2769 (SIC).- LA FIANZA" in salida
