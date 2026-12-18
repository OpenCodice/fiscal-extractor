"""Notas de reforma mal separadas del texto:

- Chiapas, Código Penal: la nota que cierra con el número de decreto pegado al
  año ('… DE 2015(DECRETO NUM. 042)') tiene un paréntesis de apertura más que de
  cierre, y se tomaba por abierta: antes del 375 quedaba como último párrafo del
  374, y en el 433 se tragaba las fracciones IV, V y VI.
- Chiapas, Código Penal: 'Se deroga' (del capítulo) y debajo la nota previa
  completa del artículo 416: es del artículo, no sigue a la marca.
- Puebla, Ley de Responsabilidades: la nota al pie cuya marca va pegada al
  rótulo de un título ('TÍTULO CUARTO53') es de ese título aunque diga
  'Articulo derogado' (antes se colaba en el 81); y la errata 'Articula' en una
  nota ('27 Articula derogado el 29/dic/2017.', art. 55).
"""
import re

from extractor.estatales import chiapas, puebla
from extractor.normalize import normalize_body
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE, _nota_abierta, parse_texto

_PENAL = "chiapas/codigo-penal"


def _doc(mod, clave):
    return next(d for d in mod.LEYES + [d for d, _ in mod.FUERA] if d.clave == clave)


def _parse(texto):
    doc = _doc(chiapas, _PENAL)
    return parse_texto(texto, huecos=True, estatal=True, notas=re.compile(doc.notas),
                       notas_previas=re.compile(doc.notas_previas), perfil=chiapas.PERFIL)


def _parrafos(u):
    # Sin el rótulo ('Artículo 375.-'), que va en su propio párrafo.
    ps = [p.strip() for p in u.cuerpo.strip().split("\n\n")]
    return ps[1:] if re.fullmatch(r"Artículo \d+\.-", ps[0]) else ps


def test_decreto_pegado_al_anio_cierra_la_nota():
    assert not _nota_abierta("(ULTIMA REFORMA PUBLICADA MEDIANTE P.O. NÚM. 217 3RA. SECCION DE FECHA "
                             "31 DE DICIEMBRE DE 2015(DECRETO NUM. 042)")
    assert not _nota_abierta("(SE ADICIONA MEDIANTE P.O. NÚM. 217 3RA. SECCION DE FECHA 31 DE "
                             "DICIEMBRE DE 2015(DECRETO NUM.\n043)")
    # Sin el decreto completo, la nota sigue abierta.
    assert _nota_abierta("(SE ADICIONA MEDIANTE P.O. NÚM. 217 DE FECHA 31 DE DICIEMBRE DE 2015(DECRETO NUM.")
    assert _nota_abierta("(REFORMADO, P.O. NÚM. 217 (DECRETO NUM. 043)")


_TEXTO_PENAL = """\
Artículo 374.- Al que forme parte de una pandilla se le impondrá prisión.
Las penas señaladas en este artículo, se aplicarán en este supuesto las penas
correspondientes al delito de robo con sus modalidades.
(ULTIMA REFORMA PUBLICADA MEDIANTE P.O. NÚM. 217 3RA. SECCION DE FECHA 31 DE DICIEMBRE DE
2015(DECRETO NUM. 042)
Artículo 375.- Los que en grupo de dos o más personas, obstruyan la vía Pública, serán
sancionados con prisión de cinco a diez años.
Artículo 376.- Comete el delito de tráfico de influencia:
III. El servidor público que solicite o promueva cualquier resolución.
(ULTIMA REFORMA PUBLICADA MEDIANTE P.O. NÚM. 217 DE FECHA 31 DE DICIEMBRE DE 2015(DECRETO NUM.
043)
IV.- Al que valiéndose del cargo que ocupe en el gobierno obtenga cualquier beneficio a cambio
de:
(Reforma publicada mediante p.o. num. 353 3ra. Sección de fecha 09 de febrero de 2012)
a) Prometer defensa o protección sindical, o proporcionar un trabajo, un ascenso o
aumento de salario en tales organismos.
(SE ADICIONA MEDIANTE P.O. NÚM. 217 3RA. SECCION DE FECHA 31 DE DICIEMBRE DE 2015(DECRETO NUM.
043)
V.- Al servidor público que solicite o reciba dinero con la promesa de gestionar una plaza.
Artículo 377.- Las penas previstas serán aumentadas hasta en una mitad.
(Se deroga Periódico Oficial No. 189 2ª Sección III Tomo de fecha 23 de septiembre de 2009)
CAPÍTULO II
DESAPARICIÓN FORZADA
DE PERSONAS
Se deroga
(Se deroga Periódico Oficial No. 189 2ª Sección III Tomo de fecha 23 de septiembre de 2009)
Artículo 378.- Se deroga.
Artículo 379.- Comete el delito de ejercicio ilegal del servicio público.
"""


def test_nota_con_decreto_pegado_no_se_traga_el_texto():
    por = {u.numero: u for u in _parse(_TEXTO_PENAL)}
    assert sorted(por) == [374, 375, 376, 377, 378, 379]
    assert _parrafos(por[374])[-1].startswith("correspondientes") or "modalidades." in _parrafos(por[374])[-1]
    assert _parrafos(por[375])[0].startswith("(ULTIMA REFORMA PUBLICADA")
    assert _parrafos(por[375])[0].endswith("2015(DECRETO NUM. 042)")
    doc = _doc(chiapas, _PENAL)
    p376 = normalize_body(por[376].cuerpo, "Artículo 376", notas=re.compile(doc.notas),
                          rotulo=ARTICULO_ESTATAL_RE).split("\n\n")
    assert any(p.startswith("IV.- Al que valiéndose") and p.endswith("a cambio de:") for p in p376), p376
    assert any(p.startswith("a) Prometer") and p.endswith("organismos.") for p in p376), p376
    assert any(p.startswith("V.- Al servidor público") for p in p376), p376
    assert [p for p in p376 if p.startswith("_(")][0].endswith("(DECRETO NUM. 043)_")


def test_nota_tras_se_deroga_de_capitulo_es_del_articulo():
    por = {u.numero: u for u in _parse(_TEXTO_PENAL)}
    assert _parrafos(por[378]) == [
        "(Se deroga Periódico Oficial No. 189 2ª Sección III Tomo de fecha 23 de septiembre de 2009)",
        "Se deroga."]


def test_puebla_nota_articula():
    assert re.match(puebla.NOTAS, "27 Articula derogado el 29/dic/2017.")


def test_puebla_nota_con_marca_en_el_rotulo_del_titulo():
    pagina = "\n".join([
        "Artículo 8052", "Se deroga.",
        "TÍTULO CUARTO53", "Se deroga.",
        "Artículo 8154", "Se deroga.",
        "52 Articulo derogado el 29/dic/2017.",
        "53 Articulo derogado el 29/dic/2017.",
        "54 Articulo derogado el 29/dic/2017.",
        "20",
    ])
    paso = puebla._por_renglones(puebla._nota_de_encabezado_con_su_encabezado)
    renglones = paso([pagina])[0].split("\n")
    i53 = renglones.index("53 Articulo derogado el 29/dic/2017.")
    # La nota 53 va con el título, antes del rótulo del 81.
    assert renglones.index("TÍTULO CUARTO53") < i53 < renglones.index("Artículo 8154")
    # Las de los artículos se quedan al fondo.
    assert renglones.index("54 Articulo derogado el 29/dic/2017.") > renglones.index("Artículo 8154")
    assert renglones.index("52 Articulo derogado el 29/dic/2017.") > renglones.index("Artículo 8154")
