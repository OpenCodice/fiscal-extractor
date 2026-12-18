"""Chiapas: fracción derogada y numeral tras nota en su renglón; cita partida
en su numeral y epígrafe con '.-' en los cortes geométricos."""
from extractor.estatales import chiapas, perfil_de_ley
from extractor.parsers.articulado import cortes_geometricos
from extractor.perfil import ESTATAL_BASE, Rasgo


def test_fraccion_derogada_con_guion_queda_con_su_nota():
    t = ("III.- LA CALIFICACION DE LA EXCUSA DE LA PATRIA POTESTAD EN LOS\n"
         "CASOS A QUE SE REFIERE EL ARTICULO 443 DEL CODIGO CIVIL; Y\n"
         "IV.-\n(DEROGADA, P.O. 26 DE MAYO DE 1982)\n"
         "(REFORMADO PRIMER PÁRRAFO, P.O. 9 DE NOVIEMBRE DE 2004)\n")
    s = chiapas._fraccion_derogada_en_su_renglon(t)
    assert "\nIV.- (DEROGADA, P.O. 26 DE MAYO DE 1982)\n(REFORMADO PRIMER" in s


def test_numeral_tras_nota_va_con_su_texto():
    t = ("31. Asociación delictuosa, prevista y sancionada en el artículo 370.\n"
         "(REFORMA PUBLICADA MEDIANTE P.O. NUM. 315 SEGUNDA SECCIÓN DE FECHA 30 DE AGOSTO 2017)\n"
         "32.\nPandillerismo, previsto y sancionado en los artículos 371, 372.\n")
    s = chiapas._numeral_tras_nota_con_su_texto(t)
    assert s.endswith("2017)\n32. Pandillerismo, previsto y sancionado en los artículos 371, 372.\n")
    # Sin nota delante, no se toca.
    t2 = "texto.\n32.\nPandillerismo.\n"
    assert chiapas._numeral_tras_nota_con_su_texto(t2) == t2


def _r(texto, top, x1=541):
    return {"texto": texto, "top": top, "x0": 71, "x1": x1, "palabra": 30.0,
            "margen": 541, "justificada": True}


def test_cita_partida_en_numeral_sigue():
    pags = [[_r("XXXVIII.- Vigilar y coadyuvar con las autoridades competentes en la preservación,", 101),
             _r("conservación y restauración de los bosques, ríos, lagos, lagunas, riberas", 115),
             _r("constituir u operar los instrumentos y mecanismos a que se refiere el artículo 45, fracción", 129),
             _r("LXIV de esta Ley; para la formalización de dichas operaciones, los contratos, documentos", 150),
             _r("y actos respectivos deberán estar suscritos, adicionalmente", 164)]]
    texto = "\n".join(r["texto"] for r in pags[0])
    par = (pags[0][2]["texto"], pags[0][3]["texto"])
    assert cortes_geometricos(pags, texto, 14.0, ESTATAL_BASE).get(par) is True
    assert cortes_geometricos(pags, texto, 14.0, chiapas.PERFIL).get(par) is False
    assert Rasgo.CITA_PARTIDA_EN_NUMERAL in chiapas.PERFIL.rasgos


def test_rotulo_con_epigrafe_y_guion_es_su_parrafo():
    pags = [[_r("informe periódico a la institución en la cual se realiza.", 400, 330),
             _r("Artículo 213.- Impugnación de constancias en Trabajo a Favor de la Comunidad.", 427, 528),
             _r("Los sentenciados podrán impugnar, de conformidad con lo dispuesto en este Código, el", 441),
             _r("contenido de las constancias de las sanciones de trabajo a favor de la comunidad y", 455),
             _r("tratamiento en libertad, así como combatir mediante recurso de revocación las", 469)]]
    texto = "\n".join(r["texto"] for r in pags[0])
    par = (pags[0][1]["texto"], pags[0][2]["texto"])
    cesp = perfil_de_ley("chiapas/codigo-de-ejecucion-de-sanciones-penales-y-medidas-de-libertad-anticipada")
    assert cortes_geometricos(pags, texto, 14.0, cesp).get(par) is True
    assert cortes_geometricos(pags, texto, 14.0, chiapas.PERFIL).get(par) is not True
    assert not chiapas.PERFIL.lee(Rasgo.ROTULO_EPIGRAFE_CON_GUION)
