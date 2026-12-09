"""Leyes estatales de Puebla: claves, patrones y notas al pie, sin red ni PDF."""
import re

from extractor.estatales import puebla


def _todas():
    return list(puebla.LEYES) + [d for d, _ in puebla.FUERA]


def test_claves_de_puebla():
    claves = [d.clave for d in _todas()]
    assert claves and all(c.startswith("puebla/") for c in claves)
    assert len(set(claves)) == len(claves)


def test_fuera_con_motivo():
    assert all(isinstance(m, str) and m for _, m in puebla.FUERA)
    assert all(c in {d.clave for d, _ in puebla.FUERA} for c in getattr(puebla, "FUERA_POR_DISENO", ()))


def test_medio_e_indices():
    assert puebla.MEDIO
    for d in _todas():
        assert d.medio == puebla.MEDIO and d.notas
        assert d.indice.startswith("https://ojp.puebla.gob.mx/") and "searchword=" in d.indice
        assert " " not in d.indice
        re.compile(d.patron)


def test_patron_ignora_version_y_fecha_y_otros_documentos():
    d = next(x for x in puebla.LEYES if x.clave == "puebla/codigo-fiscal")
    p = re.compile(d.patron, re.IGNORECASE)
    assert p.search("/media/k2/attachments/Codigo_Fiscal_del_Estado_de_Puebla_T6_31072025.pdf")
    assert p.search("/media/k2/attachments/Codigo_Fiscal_del_Estado_de_Puebla_T7_01012027.pdf")
    assert not p.search("/media/k2/attachments/Codigo_Fiscal_Municipal_del_Estado_de_Puebla_16012017.pdf")
    assert not p.search("/media/k2/attachments/sfa__acuerdo_del_secretario_que_delega.pdf")


def test_patron_con_acentos():
    d = next(x for x in puebla.LEYES if x.clave.endswith("administracion-publica"))
    p = re.compile(d.patron, re.IGNORECASE)
    assert p.search("/media/k2/attachments/Ley_Orgánica_de_la_Administración_Pública_del_Estado_de_Puebla_28102026_PDF.pdf")


def test_patron_no_confunde_reglamento():
    d = next(x for x in puebla.LEYES if x.clave.endswith("fiscalia-general"))
    p = re.compile(d.patron, re.IGNORECASE)
    assert not p.search("/media/k2/attachments/Reglamento_de_la_Ley_Organica_de_la_Fiscalia_General_del_Estado_T3_01092025.pdf")
    assert p.search("/media/k2/attachments/Ley_Organica_de_la_Fiscalia_General_del_Estado_de_Puebla_EV_18082023.pdf")


def test_notas_reales():
    n = re.compile(puebla.NOTAS)
    for t in ("11 Fracción reformada el 14/oct/2022.", "485 Artículo reformado el 14/sep/1998.",
              "456 Articulo derogado el 13/abr/2009.", "4 Articulo reformado el 27/dic/1994 y derogado el 29/dic/2017",
              "224 Artículo reformado el 04/feb/2011 y el 17/jun/2011", "13 Fracción adicionada el 14/oct/2022.",
              "612 Fracción reformada el 18 de diciembre de 2006.", "9 Denominación adicionada el 5/ago/2024."):
        assert n.match(t), t


def test_notas_no_son_texto_normal():
    n = re.compile(puebla.NOTAS)
    for t in ("Artículo reformado el 14/sep/1998.", "XII. Obligatoriedad del servicio 11",
              "11 Las personas titulares de las Notarías están obligadas a ser imparciales.",
              "ARTÍCULO 13", "14 de octubre de 2022 Artículo reformado por el Congreso"):
        assert not n.match(t), t


def test_corte_tras_marca_de_nota():
    texto = "XIV. Inmediación. 13\nLos anteriores principios.\nXV. Otra cosa 14\nsigue"
    assert puebla._corte_tras_marca_de_nota(texto).split("\n") == [
        "XIV. Inmediación. 13", "", "Los anteriores principios.", "XV. Otra cosa 14", "sigue"]


def test_perfil_declara_el_preambulo():
    from extractor.perfil import Rasgo
    assert puebla.PERFIL.lee(Rasgo.PREAMBULO_ANTES_DEL_ARTICULO_1)


def test_membrete_es_titulo_de_encabezado_de_cada_ley():
    assert all("Orden Jurídico Poblano" in d.titulos_encabezado for d in _todas())


def test_marca_de_nota_pegada_al_numero_del_rotulo():
    f = puebla._marca_de_nota_en_el_rotulo
    t = "Artículo 10\nuno\nArtículo 114\ndos\nArtículo 125\ntres\nArtículo 5413"
    assert f("Artículo 53\nx\nArtículo 5413\ny").split("\n") == ["Artículo 53", "x", "Artículo 54", "13", "y"]
    assert f("Artículo 296\nx\nArtículo 29745 La celebración").split("\n") == [
        "Artículo 296", "x", "Artículo 297", "45 La celebración"]
    assert f("Artículo 312\nx\nArtículo 312 Bis566\ny").split("\n") == [
        "Artículo 312", "x", "Artículo 312 Bis", "566", "y"]
    assert f("Artículo 33\nx\nArtículo 34.16\ny").split("\n") == ["Artículo 33", "x", "Artículo 34.", "16", "y"]
    assert t.count("\n") == 6  # el texto de ejemplo no se modifica


def test_rotulo_en_secuencia_no_se_toca():
    f = puebla._marca_de_nota_en_el_rotulo
    t = "Artículo 53\nx\nArtículo 54\ny\nArtículo 54 Bis\nz\nArtículo 100\nw"
    assert f(t) == t


def test_encabezados_de_un_renglon_y_con_marca():
    f = puebla._encabezados_con_marca
    assert f("CAPÍTULO II DE LA DIVISIÓN TERRITORIAL").split("\n") == ["CAPÍTULO II", "DE LA DIVISIÓN TERRITORIAL"]
    assert f("TÍTULO DÉCIMO116").split("\n") == ["TÍTULO DÉCIMO 116"]
    assert f("EXTORSIÓN778") == "EXTORSIÓN 778"
    assert f("SECCIÓN SEXTA_").split("\n") == ["SECCIÓN SEXTA_"]
    assert f("ARTÍCULO 5\nCAPÍTULO ÚNICO\nTexto normal 12") == "ARTÍCULO 5\nCAPÍTULO ÚNICO\nTexto normal 12"


def test_membrete_suelto_al_final_se_quita_y_en_medio_no():
    f = puebla._membrete_antes_de_transitorios
    assert f("art.\nOrden Jurídico Poblano\n") == "art.\n"
    assert f("a\nOrden Jurídico Poblano\nTRANSITORIOS\nx") == "a\nTRANSITORIOS\nx"
    t = "a\nOrden Jurídico Poblano\nARTÍCULO 3\nx"
    assert f(t) == t


def test_desde_el_primer_articulo_salta_el_indice():
    f = puebla._desde_el_primer_articulo
    t = ("REFORMAS\nArtículo 1 ........ 3\nArtículo 2 ........ 3\nLIBRO PRIMERO\n"
         "DISPOSICIONES GENERALES\nArtículo 1\nEste Código regirá.\nArtículo 2\nOtro.")
    assert f(t).startswith("LIBRO PRIMERO\nDISPOSICIONES GENERALES\nArtículo 1\nEste Código")
    assert "REFORMAS" not in f(t)
    sin = "Portada\nsin artículos"
    assert f(sin) == sin
