"""Reparación de Yucatán: epígrafes que quedaban en el cuerpo de un artículo.

- En una ley sin epígrafes, unos artículos adicionados lo traen en el renglón
  del rótulo ('Artículo 371 Bis. Órgano de control interno', LIPE).
- En una ley con el epígrafe en el renglón del rótulo, el que envuelve antes
  del margen y sigue en minúscula ('Artículo 82. Elementos para abstenerse de
  imponer sanciones por falta' / 'administrativa no grave', LRA).
- Un epígrafe con comas junto a un artículo derogado en un renglón
  ('Artículo 146. Se deroga.' / 'Acción de nulidad por parentesco
  consanguíneo, civil o por afinidad', Código de Familia 147 y 310).
- Un epígrafe con comas partido en un nombre propio ('…el Sistema o el
  Ministerio' / 'Público', Código de Familia 505).
- El ordinal 'Quinques' (errata de Quinquies) del rótulo 'Artículo 152
  Quinques.' (LIPE).

Sin PDF: los renglones son los del texto del PDF.
"""
from extractor.estatales import yucatan
from extractor.parsers.articulado import ARTICULO_ESTATAL_RE, parse_texto
from extractor.perfil import ESTATAL_BASE

NOTAS = __import__("re").compile(yucatan.NOTAS)
CUERPO = ("El órgano competente resolverá lo conducente conforme a las disposiciones "
          "aplicables de esta ley y su reglamento.")


class _Texto:
    """El texto de la unidad sin su rótulo ('Artículo 14 Bis.')."""
    def __init__(self, u):
        self.cuerpo = ARTICULO_ESTATAL_RE.sub("", u.cuerpo, count=1).strip()
        self.epigrafe = u.epigrafe


def parsear(texto, perfil=yucatan.PERFIL):
    return {u.clave: _Texto(u)
            for u in parse_texto(texto, perfil=perfil, notas=NOTAS, epigrafe_max=80)}


def con_epigrafes(n, intercalado):
    """Una ley con `n` artículos, cada uno con su epígrafe encima, y los
    renglones de `intercalado` (artículo → renglones) en lugar del suyo."""
    lineas = []
    for k in range(1, n + 1):
        if k in intercalado:
            lineas += intercalado[k]
        else:
            lineas += [f"Epígrafe del artículo {k}", f"Artículo {k}. {CUERPO}"]
    return "\n".join(lineas)


def test_epigrafe_en_el_rotulo_de_un_articulo_adicionado():
    lineas = []
    for k in range(1, 15):
        lineas.append(f"Artículo {k}. {CUERPO}")
        if k == 14:
            lineas += ["Artículo 14 Bis. Órgano de control interno",
                       "El órgano de control interno del tribunal se encargará de promover,",
                       "evaluar y fortalecer el buen funcionamiento del control interno.",
                       "Artículo 14 Ter. Atribuciones",
                       "El titular del órgano de control interno ejercerá las facultades.",
                       "Artículo 15. Se deroga"]
    u = parsear("\n".join(lineas))
    assert u["014-bis"].cuerpo.startswith("El órgano de control interno del tribunal")
    assert u["014-bis"].epigrafe == "Órgano de control interno"
    assert u["014-ter"].cuerpo.startswith("El titular")
    assert u["014-ter"].epigrafe == "Atribuciones"
    # 'Artículo 15. Se deroga' es texto, no un epígrafe.
    assert u["015"].cuerpo.startswith("Se deroga")
    # Sin el rasgo, el epígrafe queda pegado al texto.
    base = parsear("\n".join(lineas), ESTATAL_BASE)
    assert base["014-bis"].cuerpo.startswith("Órgano de control interno")


def test_epigrafe_en_el_rotulo_envuelto_en_minuscula():
    lineas = []
    for k in range(1, 13):
        if k == 12:
            lineas += ["Artículo 12. Elementos para abstenerse de imponer sanciones por falta",
                       "administrativa no grave",
                       "Corresponde a la Contraloría del Estado imponer las sanciones por Faltas",
                       "administrativas no graves, y ejecutarlas."]
        else:
            lineas += [f"Artículo {k}. Objeto número {k}", CUERPO]
    u = parsear("\n".join(lineas))
    assert u["012"].cuerpo.startswith("Corresponde a la Contraloría")
    assert u["012"].epigrafe == ("Elementos para abstenerse de imponer sanciones por falta "
                                 "administrativa no grave")
    base = parsear("\n".join(lineas), ESTATAL_BASE)
    assert base["012"].cuerpo.startswith("Elementos para abstenerse")


def test_epigrafe_con_comas_tras_un_articulo_derogado():
    texto = con_epigrafes(30, {
        # El epígrafe del derogado va encima y no cierra con punto.
        20: ["Epígrafe del artículo 20", "Artículo 20. Se deroga."],
        21: ["Acción de nulidad por parentesco consanguíneo, civil o por afinidad",
             f"Artículo 21. {CUERPO}"],
    })
    u = parsear(texto)
    assert u["020"].cuerpo == "Se deroga."
    assert u["021"].epigrafe == "Acción de nulidad por parentesco consanguíneo, civil o por afinidad"
    base = parsear(texto, ESTATAL_BASE)
    assert "Acción de nulidad" in base["020"].cuerpo


def test_epigrafe_con_comas_envuelto_antes_de_un_articulo_derogado():
    texto = con_epigrafes(30, {
        21: ["Solicitud de pérdida de patria potestad en caso de niñas, niños o adolescentes",
             "expósitos o abandonados",
             "Artículo 21. Se deroga.",
             "Artículo reformado D.O. 23-06-2021 / Artículo derogado D.O. 26-04-2024"],
    })
    u = parsear(texto)
    assert u["020"].cuerpo == CUERPO
    assert u["021"].epigrafe == ("Solicitud de pérdida de patria potestad en caso de niñas, "
                                 "niños o adolescentes expósitos o abandonados")
    assert "Solicitud" in parsear(texto, ESTATAL_BASE)["020"].cuerpo


def test_epigrafe_con_comas_partido_en_un_nombre_propio():
    texto = con_epigrafes(30, {
        21: ["Cuentas exigidas por el juez, curador, la Procuraduría, el Sistema o el Ministerio",
             "Público",
             f"Artículo 21. {CUERPO}"],
    })
    u = parsear(texto)
    assert u["020"].cuerpo == CUERPO
    assert u["021"].epigrafe == ("Cuentas exigidas por el juez, curador, la Procuraduría, "
                                 "el Sistema o el Ministerio Público")
    assert "Cuentas exigidas" in parsear(texto, ESTATAL_BASE)["020"].cuerpo


def test_ordinal_quinques():
    texto = "\n".join([
        f"Artículo 1. {CUERPO}",
        "Artículo 1 Quáter. Para ser titular de la defensoría se requiere ser mexicano.",
        "Artículo adicionado D.O. 28-06-2023",
        "Artículo 1 Quinques. Para ser defensora o defensor se requiere, además, título.",
        "Artículo adicionado D.O. 28-06-2023",
        f"Artículo 2. {CUERPO}",
    ])
    u = parsear(texto)
    assert "Quinques" not in u["001-quater"].cuerpo
    assert u["001-quinques"].cuerpo.startswith("Para ser defensora")
