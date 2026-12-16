"""Descarga y resolución de la URL vigente de cada fuente del registro.

Las fuentes de la Cámara de Diputados son estables (CFF.pdf se actualiza
in-place), pero el SAT publica cada versión con la fecha en el nombre del
archivo (Anexo_7_RMF2026-09012026.pdf). Para esos documentos el registro
declara `indice` + `patron`: aquí se lee la página índice, se juntan los href
que coinciden con el patrón y gana el de fecha DDMMYYYY más reciente.

La normateca legacy del SAT (wwwmat.sat.gob.mx/normatividad) es distinta: los
href son blobs opacos del CMS (/cs/Satellite?...blobwhere=NNN) cuyo ID cambia
con cada versión, y lo único estable es el TEXTO del ancla ("RISAT"). Para esos
documentos el registro declara `indice` + `texto_enlace` y aquí se resuelve el
href cuyo ancla coincide.

Si la resolución falla (página caída, patrón sin coincidencias) se levanta
excepción: mejor un job rojo que vigilar un PDF muerto durante meses.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
import ssl
import urllib.request
from html import unescape
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

UA = "Mozilla/5.0 (fiscal-extractor; vigilancia de reformas)"

# La normateca legacy del SAT (wwwmat.sat.gob.mx) negocia una llave DH que
# OpenSSL 3 rechaza por corta (DH_KEY_TOO_SMALL). SECLEVEL=1 la admite SIN
# desactivar la verificación del certificado. Solo se habla con *.gob.mx.
_SSL_GOB = ssl.create_default_context()
_SSL_GOB.set_ciphers("DEFAULT:@SECLEVEL=1")
# Intermedios que algunos sitios estatales no envían (ver certs/README.md).
for _pem in sorted((Path(__file__).resolve().parent.parent / "certs").glob("*.pem")):
    _SSL_GOB.load_verify_locations(cafile=str(_pem))

_HREF_PDF = re.compile(r'href="([^"]+\.pdf)"', re.IGNORECASE)
_HREF_PDF_CONSULTA = re.compile(r'href="([^"]+\.pdf(?:\?[^"]*)?)"', re.IGNORECASE)
# Enlaces en un `onclick` en vez de un `href` (`<tr onclick="goToUrl('….pdf?v=…')">`,
# Chiapas): la URL entre comillas dentro del atributo. Solo con `enlace_onclick`.
_ONCLICK_PDF = re.compile(
    r"""onclick\s*=\s*(?:"[^"]*?'([^'"]+\.pdf(?:\?[^'"]*)?)'[^"]*"|'[^']*?"([^'"]+\.pdf(?:\?[^'"]*)?)"[^']*')""",
    re.IGNORECASE)
_FECHA_NOMBRE = re.compile(r"(\d{2})(\d{2})(\d{4})\.pdf$", re.IGNORECASE)
_FILA = re.compile(r"<tr\b.*?</tr>", re.IGNORECASE | re.DOTALL)
_ANCLA = re.compile(r"""<a\s[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""",
                    re.IGNORECASE | re.DOTALL)


# Worker de Cloudflare en México (constitucion-extractor/egress-mx/) para los
# sitios estatales que rechazan IP de fuera del país (`via: "mx"` en el registro).
EGRESS_MX = os.environ.get("EGRESS_MX_URL", "https://egress-mx.constitucion.app/")


def _peticion(url: str, via: str | None = None) -> urllib.request.Request:
    if via == "mx":
        token = os.environ.get("EGRESS_MX_TOKEN", "")
        if not token:
            raise RuntimeError("falta EGRESS_MX_TOKEN para descargar vía México")
        return urllib.request.Request(f"{EGRESS_MX}?url={quote(url, safe='')}",
                                      headers={"User-Agent": UA,
                                               "Authorization": f"Bearer {token}"})
    return urllib.request.Request(url, headers={"User-Agent": UA})


def descargar(url: str, dest: str, via: str | None = None) -> None:
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(_peticion(url, via), timeout=180, context=_SSL_GOB) as r, \
            open(dest, "wb") as f:
        shutil.copyfileobj(r, f)


def _fecha_nombre(href: str) -> tuple[int, int, int]:
    """Fecha DDMMYYYY del nombre del archivo como (año, mes, día) ordenable."""
    m = _FECHA_NOMBRE.search(href)
    if not m:
        return (0, 0, 0)
    dd, mm, yyyy = m.groups()
    return (int(yyyy), int(mm), int(dd))


def _leer_indice(url: str, via: str | None = None) -> str:
    with urllib.request.urlopen(_peticion(url, via), timeout=60, context=_SSL_GOB) as r:
        crudo = r.read()
    # El SAT sirve UTF-8; algunos congresos estatales, ISO-8859-1 (Jalisco), con
    # acentos en las rutas de los PDF que no pueden perderse.
    try:
        return crudo.decode("utf-8")
    except UnicodeDecodeError:
        return crudo.decode("latin-1")


_FECHA_DDMMAA = re.compile(r"(\d{2})(\d{2})(\d{2})\.pdf$", re.IGNORECASE)


def _fecha_ddmmaa(href: str) -> tuple[int, int, int]:
    m = _FECHA_DDMMAA.search(href)
    return (2000 + int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else (0, 0, 0)


def _codificar(url: str) -> str:
    """Percent-encode de la ruta (espacios y acentos), sin tocar lo ya codificado."""
    partes = urlsplit(url)
    return urlunsplit(partes._replace(path=quote(partes.path, safe="/%")))


def _elegir(doc, candidatos: list[str]) -> str:
    """El PDF vigente entre los href que casan, según `doc.orden`."""
    orden = getattr(doc, "orden", "ddmmaaaa")
    if orden == "unico":
        rutas = sorted(set(candidatos))
        if len(rutas) > 1:
            raise LookupError(f"{doc.clave}: {doc.indice} enlaza {len(rutas)} PDF distintos "
                              f"para {doc.patron!r}: {rutas[:3]}")
        return rutas[0]
    if orden == "ddmmaa":
        return max(candidatos, key=_fecha_ddmmaa)
    return max(candidatos, key=_fecha_nombre)


def _texto_visible(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _renglones(doc, html: str) -> str:
    """Los renglones de la tabla del índice cuyo texto casa con `doc.fila`."""
    filas = _FILA.findall(html)
    patron = re.compile(doc.fila, re.IGNORECASE)
    propias = [f for f in filas if patron.search(_texto_visible(f))]
    if not propias:
        raise LookupError(
            f"{doc.clave}: ningún renglón de {doc.indice} casa con {doc.fila!r} "
            f"({len(filas)} renglones; el primero con PDF: "
            f"{next((_texto_visible(f)[:120] for f in filas if _HREF_PDF.search(f)), None)!r})"
        )
    return "\n".join(propias)


def url_vigente(doc, leer=_leer_indice) -> str:
    """URL del PDF vigente del documento.

    Con `indice` + `texto_enlace` gana el href cuyo texto de ancla coincide;
    con `indice` + `patron` se resuelve contra los href de la página índice
    (con `fila`, solo los del renglón de la tabla que nombra la ley; con
    `enlace_onclick`, también los PDF de los atributos `onclick`);
    si no, es `doc.url` tal cual. `leer` es inyectable para tests.
    """
    if doc.indice and doc.texto_enlace:
        pagina = leer(doc.indice)
        ancla = re.compile(doc.texto_enlace, re.IGNORECASE)
        candidatos = [unescape(href) for href, texto in _ANCLA.findall(pagina)
                      if ancla.fullmatch(re.sub(r"<[^>]+>", "", texto).strip())]
        if not candidatos:
            raise LookupError(
                f"{doc.clave}: ningún enlace con texto {doc.texto_enlace!r} en "
                f"{doc.indice} (¿cambió la estructura de la página del SAT?)"
            )
        return urljoin(doc.indice, candidatos[0])
    if not (doc.indice and doc.patron):
        if not doc.url:
            raise LookupError(f"{doc.clave}: sin URL ni página índice en el registro")
        return doc.url
    via = getattr(doc, "via_indice", None) or getattr(doc, "via", None)
    html = leer(doc.indice, via) if via else leer(doc.indice)
    if getattr(doc, "fila", None):
        html = _renglones(doc, html)
    patron = re.compile(doc.patron, re.IGNORECASE)
    sin_consulta = getattr(doc, "sin_consulta", False)
    href = (_HREF_PDF_CONSULTA if getattr(doc, "consulta", False) or sin_consulta
            else _HREF_PDF)
    enlaces = href.findall(html)
    if getattr(doc, "enlace_onclick", False):
        enlaces += [a or b for a, b in _ONCLICK_PDF.findall(html)]
    candidatos = [unescape(h) for h in enlaces if patron.search(unescape(h))]
    if not candidatos:
        raise LookupError(
            f"{doc.clave}: ningún PDF coincide con {doc.patron!r} en {doc.indice} "
            "(¿cambió la estructura de la página?)"
        )
    elegido = urljoin(doc.indice, _elegir(doc, candidatos))
    if sin_consulta:
        elegido = urlsplit(elegido)._replace(query="", fragment="").geturl()
    return _codificar(elegido)
