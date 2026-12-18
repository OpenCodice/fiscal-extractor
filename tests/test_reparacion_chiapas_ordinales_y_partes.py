"""Chiapas: la parte numerada dentro del bloque de un Título del Código Civil
('TITULO SEXTO' / 'II.- EFECTOS DE LAS OBLIGACIONES CON RELACION A TERCEROS')
y los ordinales latinos de la Ley de Salud ('117 QUATTUOR', '125 VIGINTI UNUS',
'117 QAUDRAGINTA SEPTEM'), con la nota partida que el PDF pega al rótulo
siguiente ('…DE DICIEMBRE DE' / '2015ARTÍCULO 125 BIS.- SE DEROGA')."""
from extractor.estatales import chiapas
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE


def test_parte_numerada_sigue_en_el_renglon_del_titulo():
    pagina = "\n".join([
        "PARA CUBRIRLOS TODOS, SE HARA A PRORRATA.",
        "TITULO CUARTO",
        "EFECTOS DE LAS OBLIGACIONES",
        "I.- EFECTOS DE LAS OBLIGACIONES ENTRE LAS PARTES",
        "CUMPLIMIENTO DE LAS OBLIGACIONES",
        "CAPITULO I",
        "DEL PAGO",
        "ART. 2036.- PAGO O CUMPLIMIENTO ES LA ENTREGA DE LA COSA O",
    ])
    salida = chiapas._parte_del_titulo_con_su_nombre(pagina).split("\n")
    assert "EFECTOS DE LAS OBLIGACIONES I.- EFECTOS DE LAS OBLIGACIONES ENTRE LAS PARTES" in salida
    assert not any(s.startswith("I.-") for s in salida)

    sexto = "\n".join([
        "REMATE O POR ADJUDICACION JUDICIAL.",
        "TITULO SEXTO",
        "II.- EFECTOS DE LAS OBLIGACIONES CON RELACION A TERCEROS",
        "CAPITULO I",
    ])
    salida = chiapas._parte_del_titulo_con_su_nombre(sexto)
    assert "TITULO SEXTO II.- EFECTOS DE LAS OBLIGACIONES CON RELACION A TERCEROS" in salida
    # El parser la lee otra vez como el nombre del Título, en su renglón.
    assert chiapas._titulo_y_su_parte_en_renglones(salida) == sexto


def test_fraccion_tras_titulos_no_es_parte_del_titulo():
    # 'TITULO;' al final de un renglón y luego una fracción: no hay encabezado.
    pagina = "\n".join([
        "OBRAS QUE HAYAN OBTENIDO EL PRIVILEGIO QUE CONCEDE ESTE",
        "TITULO;",
        "VIII.- PARA REPRESENTAR PARTES AISLADAS, ESCENAS O CANCIONES YA",
        "REGISTRADAS O PARA LAS QUE SE HAYA OBTENIDO EL PRIVILEGIO",
    ])
    assert chiapas._parte_del_titulo_con_su_nombre(pagina) == pagina
    # Sin 'CAPITULO' detrás, tampoco.
    sin_capitulo = "TITULO SEXTO\nII.- EFECTOS DE LAS OBLIGACIONES\nART. 5.- TEXTO"
    assert chiapas._parte_del_titulo_con_su_nombre(sin_capitulo) == sin_capitulo


def test_nota_partida_pegada_al_rotulo_siguiente():
    texto = ("ARTÍCULO 125.- SE DEROGA\n"
             "(SE DEROGA MEDIANTE P.O. NUM. 214-3ª. SECCIÓN DE FECHA 16 DE DICIEMBRE DE\n"
             "2015ARTÍCULO 125 BIS.- SE DEROGA\n")
    assert chiapas._nota_pegada_al_rotulo_siguiente(texto) == (
        "ARTÍCULO 125.- SE DEROGA\n"
        "(SE DEROGA MEDIANTE P.O. NUM. 214-3ª. SECCIÓN DE FECHA 16 DE DICIEMBRE DE 2015\n"
        "ARTÍCULO 125 BIS.- SE DEROGA\n")


def test_ordinales_latinos_de_la_ley_de_salud():
    casos = {
        "ARTÍCULO 117 QUATTUOR.- LOS ESTABLECIMIENTOS": ("QUATTUOR", None),
        "ARTÍCULO 125 QUATTOUR.- SE DEROGA": ("QUATTOUR", None),
        "ARTÍCULO 125 SEX.- SE DEROGA": ("SEX", None),
        "ARTÍCULO 117 SEPTEMDECIM.- SOLO EN CASO": ("SEPTEMDECIM", None),
        "ARTÍCULO 125 DUODEVIGINTI.- SE DEROGA": ("DUODEVIGINTI", None),
        "ARTÍCULO 125 VIGINTI UNUS.- SE DEROGA": ("VIGINTI", "UNUS"),
        "ARTÍCULO 125 TRIGINTA DUO.- SE DEROGA": ("TRIGINTA", "DUO"),
        "ARTÍCULO 117 QAUDRAGINTA SEPTEM.- X": ("QAUDRAGINTA", "SEPTEM"),
    }
    for renglon, (ordinal, numeral) in casos.items():
        m = ARTICULO_ESTATAL_RE.match(renglon)
        assert m, renglon
        assert (m.group(4), m.group(5)) == (ordinal, numeral), renglon
    # 'Sexto' no es el ordinal 'Sex', y la unidad latina solo sigue a una decena.
    m = ARTICULO_ESTATAL_RE.match("Artículo 5 Sexto párrafo")
    assert m and m.group(4) is None
    m = ARTICULO_ESTATAL_RE.match("Artículo 5 Bis Duo.- X")
    assert m and m.group(5) is None
