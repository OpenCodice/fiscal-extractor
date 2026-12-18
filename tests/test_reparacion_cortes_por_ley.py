"""Cortes de párrafo por la geometría que solo leen dos leyes (su perfil por ley).

- Chiapas, Ley del Sistema Estatal de Seguridad Pública, 156: un salto forzado a
  media oración con el espacio de un párrafo debajo ('…Solo el Centro de Comando
  y Control que la haya compartido' / 'puede decidir sobre su actualización…').
- Puebla, Ley de Transparencia, 82: el inciso 'b.' tras el que cierra con '; o',
  con 1.4 veces el interlineado entre ambos ('a. A través de la Plataforma
  Nacional; o' / 'b. Por correo electrónico…').
"""
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo


def _renglon(texto, top, x1, x0=70.9, margen=538, palabra=30.0):
    return {"texto": texto, "top": top, "x0": x0, "x1": x1, "margen": margen,
            "palabra": palabra, "justificada": True}


CHIAPAS = [
    "Cada Centro de Comando y Control es responsable de la información que comparte en",
    "los registros nacionales y bases de datos del Sistema Nacional de Información. Solo el",
    "Centro de Comando y Control que la haya compartido",
    "puede decidir sobre su actualización, modificación o eliminación, con el apoyo de la",
    "Secretaría y de conformidad con los lineamientos que esta establezca.",
]
CHIAPAS_TOPS = [353.1, 366.9, 380.7, 404.4, 418.3]
CHIAPAS_X1 = [538.3, 538.3, 358.4, 538.3, 447.0]


def _chiapas(perfil):
    pagina = [_renglon(t, top, x1) for t, top, x1 in zip(CHIAPAS, CHIAPAS_TOPS, CHIAPAS_X1)]
    return cortes_geometricos([pagina], "\n".join(CHIAPAS), paso=14.0, perfil=perfil)


def test_salto_forzado_a_media_oracion_sigue_en_el_parrafo():
    cortes = _chiapas(ESTATAL_BASE.con(Rasgo.SALTO_FORZADO_A_MEDIA_ORACION))
    assert cortes[(CHIAPAS[2], CHIAPAS[3])] is False


def test_sin_el_rasgo_el_espacio_abre_parrafo():
    assert _chiapas(ESTATAL_BASE)[(CHIAPAS[2], CHIAPAS[3])] is True


def test_salto_tras_oracion_cerrada_sigue_abriendo_parrafo():
    lineas = ["Secretaría y de conformidad con los lineamientos que esta establezca.",
              "puede decidir sobre su actualización, modificación o eliminación, con el apoyo"]
    pagina = [_renglon(lineas[0], 100.0, 447.0), _renglon(lineas[1], 123.7, 538.3)]
    cortes = cortes_geometricos([pagina], "\n".join(lineas), paso=14.0,
                                perfil=ESTATAL_BASE.con(Rasgo.SALTO_FORZADO_A_MEDIA_ORACION))
    assert cortes.get((lineas[0], lineas[1])) is not False


PUEBLA = [
    "I. Por medio electrónico:",
    "a. A través de la Plataforma Nacional; o",
    "b. Por correo electrónico, dirigido a la dirección electrónica que al",
    "efecto se establezca.",
]


def _puebla(perfil):
    pagina = [_renglon(PUEBLA[0], 577.6, 254.8, x0=113.4, margen=527, palabra=11.0),
              _renglon(PUEBLA[1], 597.8, 344.1, x0=113.4, margen=527, palabra=13.8),
              _renglon(PUEBLA[2], 617.8, 527.0, x0=113.4, margen=527, palabra=14.3),
              _renglon(PUEBLA[3], 632.0, 231.5, x0=113.4, margen=527, palabra=36.8)]
    return cortes_geometricos([pagina], "\n".join(PUEBLA), paso=14.0, perfil=perfil)


def test_inciso_de_letra_tras_cierre_abre_parrafo():
    cortes = _puebla(ESTATAL_BASE.con(Rasgo.INCISO_DE_LETRA_TRAS_CIERRE))
    assert cortes[(PUEBLA[1], PUEBLA[2])] is True
    assert cortes.get((PUEBLA[2], PUEBLA[3])) is not True


def test_sin_el_rasgo_la_geometria_no_decide():
    assert (PUEBLA[1], PUEBLA[2]) not in _puebla(ESTATAL_BASE)


def test_solo_lo_leen_sus_leyes():
    from extractor.estatales import chiapas, puebla
    assert not chiapas.PERFIL.lee(Rasgo.SALTO_FORZADO_A_MEDIA_ORACION)
    assert chiapas.PERFIL_POR_LEY["ley-del-sistema-estatal-de-seguridad-publica"].lee(
        Rasgo.SALTO_FORZADO_A_MEDIA_ORACION)
    assert not puebla.PERFIL.lee(Rasgo.INCISO_DE_LETRA_TRAS_CIERRE)
    assert puebla.PERFIL_POR_LEY["ley-de-transparencia-y-acceso-a-la-informacion-publica"].lee(
        Rasgo.INCISO_DE_LETRA_TRAS_CIERRE)
