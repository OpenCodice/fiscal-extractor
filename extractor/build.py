"""Materializa el corpus fiscal en el repo de datos, en capas independientes.

Itera el registro de documentos. Para cada documento escribe DOS capas que
nunca se tocan entre sí:

  Capa 1 — TEXTO       <clave>/NNN.md          encabezado + cuerpo fiel
  Capa 3 — METADATA    metadata/<clave>/*.json índice derivado, regenerable
                       metadata/documentos.json índice maestro del corpus

`escribir_texto` y `escribir_metadata` son independientes: se puede regenerar el
índice sin tocar un solo .md.
"""
from __future__ import annotations

import json
from pathlib import Path

import re

from .modelo import Apartado, Criterio, Ficha, Regla, Unidad
from .normalize import normalize_body
from .locate import annotate
from .pasajes import todos_los_pasajes
from .referencias import aplicar_referencias
from .parsers import resolver
from .parsers.articulado import fecha_version
from .parsers.reglas import fecha_publicacion, reglas_y_anomalias, texto_limpio as _texto_reglas
from .parsers import (articulado as _articulado, reglas as _reglas,
                      criterios as _criterios, fichas as _fichas,
                      apartados as _apartados)
from .registro import Documento, POR_CLAVE, activos
from .disposicion import dir_metadata, dir_unidades, es_estatal, indices, rel_unidades


def render_markdown(u: Unidad, doc: Documento | None = None) -> str:
    """Texto de la unidad: encabezado + cuerpo en párrafos. Sin metadata."""
    notas = re.compile(doc.notas) if doc is not None and doc.notas else None
    estatal = doc is not None and bool(doc.medio)
    body = normalize_body(u.cuerpo, u.etiqueta, notas,
                          rotulo=_articulado.ARTICULO_ESTATAL_RE if estatal else _articulado.ARTICULO_RE,
                          cortes=(u.cortes if doc is not None and _articulado.usa_cortes_geometricos(doc)
                                  else None),
                          citas_pendientes=not estatal)
    return f"# {u.etiqueta}\n\n{body}\n"


def escribir_texto(unidades: list[Unidad], doc: Documento, data_repo: str) -> None:
    """Capa 1: escribe los archivos de texto `<clave>/NNN.md`."""
    art_dir = dir_unidades(data_repo, doc.clave)
    art_dir.mkdir(parents=True, exist_ok=True)
    for old in art_dir.glob("*.md"):       # limpiar para reflejar supresiones en git
        old.unlink()
    for u in unidades:
        (art_dir / f"{u.clave}.md").write_text(render_markdown(u, doc), encoding="utf-8")


def escribir_metadata(unidades: list[Unidad], doc: Documento, data_repo: str,
                      version: str | None = None) -> None:
    """Capa 3: índice derivado en `metadata/<clave>/` (no toca los .md)."""
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)

    indice = [
        {
            "clave": u.clave,
            "articulo": u.numero,
            "letra": u.letra,
            "ordinal": u.ordinal,
            "etiqueta": u.etiqueta,
            "cita": f"{u.etiqueta} {doc.sigla}",
            "titulo": u.titulo,
            "capitulo": u.capitulo,
            "seccion": u.seccion,
            "epigrafe": u.epigrafe,
            "contexto": u.contexto,
            "derogado": u.derogado,
            "ultima_reforma": u.ultima_reforma.isoformat() if u.ultima_reforma else None,
            "num_reformas": len(u.fechas_reforma),
            "reformas": [d.isoformat() for d in u.fechas_reforma],
            "archivo": f"{rel_unidades(doc.clave)}/{u.clave}.md",
        }
        for u in unidades
    ]
    doc_idx = {
        "documento": doc.clave,
        "etiqueta": doc.etiqueta,
        "sigla": doc.sigla,
        "tipo": doc.tipo,
        # Las leyes estatales resuelven su PDF en cada vigilancia: su fuente
        # estable es la página índice (el PDF de cada versión va en el commit).
        "fuente": doc.url or doc.indice,
        # Periódico oficial de una ley estatal (el trailer Medio de sus commits).
        **({"medio": doc.medio} if doc.medio else {}),
        "version": version,
        "num_articulos": len(unidades),
        "articulos": indice,
    }
    (meta_dir / "articulos.json").write_text(
        json.dumps(doc_idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Mapa reforma → unidades afectadas, ordenado por fecha.
    reformas: dict[str, list[str]] = {}
    for u in unidades:
        for d in u.fechas_reforma:
            reformas.setdefault(d.isoformat(), []).append(u.clave)
    reformas_sorted = {k: sorted(set(v)) for k, v in sorted(reformas.items())}
    (meta_dir / "reformas.json").write_text(
        json.dumps(reformas_sorted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def escribir_indice_maestro(data_repo: str) -> None:
    """metadata/documentos.json: índice del corpus, DERIVADO de la metadata que
    exista en disco. Así es independiente del orden de build (construir un solo
    documento no borra a los demás del índice)."""
    meta = Path(data_repo) / "metadata"
    if any(es_estatal(d.clave) for d in POR_CLAVE.values()):
        # leyes-estatales no lleva índice maestro: su registro es fuentes.json.
        return
    meta.mkdir(parents=True, exist_ok=True)
    resumen = []
    for idx_path in indices(data_repo):
        d = json.loads(idx_path.read_text(encoding="utf-8"))
        resumen.append({
            "clave": d["documento"], "etiqueta": d["etiqueta"], "sigla": d["sigla"],
            "tipo": d["tipo"], "num_articulos": d["num_articulos"], "version": d["version"],
        })
    (meta / "documentos.json").write_text(
        json.dumps({"documentos": resumen}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")


# ----------------------------- reglas (RMF) -------------------------------- #
def render_regla_markdown(r: Regla) -> str:
    """Texto de la regla: encabezado (número + título) + cuerpo en párrafos."""
    body = normalize_body(r.cuerpo, r.etiqueta)
    return f"# {r.etiqueta}\n\n{body}\n"


def _vigencia_anual(clave: str) -> tuple[str | None, str | None]:
    """De 'rmf-2026' → ('2026-01-01', '2026-12-31'). La RMF rige el ejercicio."""
    m = re.search(r"(\d{4})", clave)
    if not m:
        return None, None
    y = m.group(1)
    return f"{y}-01-01", f"{y}-12-31"


def escribir_reglas_texto(reglas: list[Regla], doc: Documento, data_repo: str) -> None:
    dirp = dir_unidades(data_repo, doc.clave)
    dirp.mkdir(parents=True, exist_ok=True)
    for old in dirp.glob("*.md"):
        old.unlink()
    for r in reglas:
        (dirp / f"{r.clave}.md").write_text(render_regla_markdown(r), encoding="utf-8")


def escribir_reglas_metadata(reglas: list[Regla], doc: Documento, data_repo: str,
                             version: str | None) -> None:
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)
    desde, hasta = _vigencia_anual(doc.clave)
    indice = [
        {
            "clave": r.clave,
            "numero": r.numero,
            "nivel": r.nivel,
            "etiqueta": r.etiqueta,
            "cita": f"Regla {r.numero}. {doc.sigla}",
            "titulo_regla": r.titulo_regla,
            "titulo": r.titulo,
            "capitulo": r.capitulo,
            "seccion": r.seccion,
            "referencias": r.referencias,
            "vigente_desde": desde,
            "vigente_hasta": hasta,
            "archivo": f"{rel_unidades(doc.clave)}/{r.clave}.md",
        }
        for r in reglas
    ]
    doc_idx = {
        "documento": doc.clave, "etiqueta": doc.etiqueta, "sigla": doc.sigla,
        "tipo": doc.tipo, "fuente": doc.url, "version": version,
        "vigente_desde": desde, "vigente_hasta": hasta,
        "num_articulos": len(reglas), "reglas": indice,
    }
    (meta_dir / "articulos.json").write_text(
        json.dumps(doc_idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # reformas.json vacío: la RMF anual no anota reforma por regla (se sustituye entera).
    (meta_dir / "reformas.json").write_text("{}\n", encoding="utf-8")


def _escribir_anomalias(anomalias: list[dict], doc: Documento, data_repo: str) -> None:
    """Líneas ambiguas que el parser de reglas NO tomó como regla (auditoría).

    No es la fuente de verdad; es el registro de lo descartado para que el
    validador / un humano confirmen que ninguna era una regla real perdida.
    """
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "anomalias.json").write_text(
        json.dumps({"documento": doc.clave, "anomalias": anomalias},
                   ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ----------------------------- criterios ----------------------------------- #
def render_criterio_markdown(c: Criterio) -> str:
    body = normalize_body(c.cuerpo, c.etiqueta)
    return f"# {c.etiqueta}\n\n{body}\n"


def escribir_criterios_texto(crits: list[Criterio], doc: Documento, data_repo: str) -> None:
    dirp = dir_unidades(data_repo, doc.clave)
    dirp.mkdir(parents=True, exist_ok=True)
    for old in dirp.glob("*.md"):
        old.unlink()
    for c in crits:
        (dirp / f"{c.clave}.md").write_text(render_criterio_markdown(c), encoding="utf-8")


def escribir_criterios_metadata(crits: list[Criterio], doc: Documento, data_repo: str,
                                version: str | None) -> None:
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)
    anio = (version or "")[:4]
    desde = f"{anio}-01-01" if anio else None
    hasta = f"{anio}-12-31" if anio else None
    indice = [
        {
            "clave": c.clave, "numero": c.numero, "ley": c.ley, "tipo": c.tipo,
            "estado": c.estado, "etiqueta": c.etiqueta, "rubro": c.rubro,
            "cita": f"Criterio {c.numero}", "seccion": c.seccion,
            "vigente_desde": desde, "vigente_hasta": hasta,
            "archivo": f"{rel_unidades(doc.clave)}/{c.clave}.md",
        }
        for c in crits
    ]
    doc_idx = {
        "documento": doc.clave, "etiqueta": doc.etiqueta, "sigla": doc.sigla,
        "tipo": doc.tipo, "fuente": doc.url, "version": version,
        "vigente_desde": desde, "vigente_hasta": hasta,
        "num_articulos": len(crits), "criterios": indice,
    }
    (meta_dir / "articulos.json").write_text(
        json.dumps(doc_idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (meta_dir / "reformas.json").write_text("{}\n", encoding="utf-8")


# ------------------- fichas de trámite y apartados de anexos --------------- #
def escribir_unidades_texto(unidades: list, doc: Documento, data_repo: str) -> None:
    """Capa 1 genérica: cualquier unidad con `.clave`, `.etiqueta` y `.cuerpo`."""
    dirp = dir_unidades(data_repo, doc.clave)
    dirp.mkdir(parents=True, exist_ok=True)
    for old in dirp.glob("*.md"):
        old.unlink()
    for u in unidades:
        body = normalize_body(u.cuerpo, u.etiqueta)
        (dirp / f"{u.clave}.md").write_text(f"# {u.etiqueta}\n\n{body}\n", encoding="utf-8")


def escribir_fichas_metadata(fichas: list[Ficha], doc: Documento, data_repo: str,
                             version: str | None) -> None:
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)
    desde, hasta = _vigencia_anual(doc.clave)
    indice = [
        {
            "clave": f.clave, "numero": f.numero, "ley": f.ley,
            "etiqueta": f.etiqueta, "rubro": f.rubro,
            "cita": f"Ficha de trámite {f.numero}, {doc.sigla}",
            "vigente_desde": desde, "vigente_hasta": hasta,
            "archivo": f"{rel_unidades(doc.clave)}/{f.clave}.md",
        }
        for f in fichas
    ]
    doc_idx = {
        "documento": doc.clave, "etiqueta": doc.etiqueta, "sigla": doc.sigla,
        "tipo": doc.tipo, "fuente": doc.url, "version": version,
        "vigente_desde": desde, "vigente_hasta": hasta,
        "num_articulos": len(fichas), "fichas": indice,
    }
    (meta_dir / "articulos.json").write_text(
        json.dumps(doc_idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (meta_dir / "reformas.json").write_text("{}\n", encoding="utf-8")


def escribir_apartados_metadata(aps: list[Apartado], doc: Documento, data_repo: str,
                                version: str | None) -> None:
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)
    desde, hasta = _vigencia_anual(doc.clave)
    indice = [
        {
            "clave": a.clave, "numero": a.numero,
            "etiqueta": a.etiqueta, "rubro": a.rubro,
            "cita": f"{doc.sigla}, apartado {a.numero}",
            "vigente_desde": desde, "vigente_hasta": hasta,
            "archivo": f"{rel_unidades(doc.clave)}/{a.clave}.md",
        }
        for a in aps
    ]
    doc_idx = {
        "documento": doc.clave, "etiqueta": doc.etiqueta, "sigla": doc.sigla,
        "tipo": doc.tipo, "fuente": doc.url, "version": version,
        "vigente_desde": desde, "vigente_hasta": hasta,
        "num_articulos": len(aps), "apartados": indice,
    }
    (meta_dir / "articulos.json").write_text(
        json.dumps(doc_idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (meta_dir / "reformas.json").write_text("{}\n", encoding="utf-8")


# --------------------- pasajes con ubicación en el PDF --------------------- #
def escribir_pasajes(unidades: list, doc: Documento, pdf_path: str,
                     data_repo: str) -> tuple[int, int]:
    """metadata/<clave>/pasajes.jsonl: párrafos citables + página/rects del PDF.

    Devuelve (total, localizados). El filtrado de encabezado para alinear depende
    de la fuente (Cámara de Diputados vs SAT/DOF).
    """
    pasajes = todos_los_pasajes(unidades, doc)
    es_ruido = (_articulado.es_ruido_factory(pdf_path, doc)
                if doc.parser == "articulado" else _reglas.es_ruido)
    annotate(pasajes, pdf_path, es_ruido)
    meta_dir = dir_metadata(data_repo, doc.clave)
    meta_dir.mkdir(parents=True, exist_ok=True)
    with (meta_dir / "pasajes.jsonl").open("w", encoding="utf-8") as fh:
        for p in pasajes:
            fh.write(json.dumps(p, ensure_ascii=False) + "\n")
    return len(pasajes), sum(1 for p in pasajes if p.get("coordenadas"))


def build_documento(doc: Documento, pdf_path: str, data_repo: str,
                    what: str = "all", pasajes: bool = True) -> list:
    """Parsea un documento y materializa las capas pedidas. Devuelve sus unidades.

    `pasajes=False` omite metadata/<clave>/pasajes.jsonl (párrafos con su
    ubicación en el PDF): pesa ~2 MB por ley y se reescribe entero con cada
    reforma, así que un corpus grande que no lo usa prescinde de él."""
    if doc.parser == "criterios":
        crits = _criterios.parse(pdf_path, doc)
        v = _criterios.fecha_publicacion(pdf_path)
        version = v.isoformat() if v else None
        if what in ("all", "text"):
            escribir_criterios_texto(crits, doc, data_repo)
        if what in ("all", "metadata"):
            escribir_criterios_metadata(crits, doc, data_repo, version=version)
            if pasajes:
                escribir_pasajes(crits, doc, pdf_path, data_repo)
        return crits
    if doc.parser == "fichas":
        fichas = _fichas.parse(pdf_path, doc)
        v = _fichas.fecha_publicacion(pdf_path)
        version = v.isoformat() if v else None
        if what in ("all", "text"):
            escribir_unidades_texto(fichas, doc, data_repo)
        if what in ("all", "metadata"):
            escribir_fichas_metadata(fichas, doc, data_repo, version=version)
            if pasajes:
                escribir_pasajes(fichas, doc, pdf_path, data_repo)
        return fichas
    if doc.parser == "apartados":
        aps = _apartados.parse(pdf_path, doc)
        v = _apartados.fecha_publicacion(pdf_path)
        version = v.isoformat() if v else None
        if what in ("all", "text"):
            escribir_unidades_texto(aps, doc, data_repo)
        if what in ("all", "metadata"):
            escribir_apartados_metadata(aps, doc, data_repo, version=version)
            if pasajes:
                escribir_pasajes(aps, doc, pdf_path, data_repo)
        return aps
    if doc.parser == "reglas":
        unidades, anomalias = reglas_y_anomalias(_texto_reglas(pdf_path))
        v = fecha_publicacion(pdf_path)
        version = v.isoformat() if v else None
        if what in ("all", "text"):
            escribir_reglas_texto(unidades, doc, data_repo)
        if what in ("all", "metadata"):
            escribir_reglas_metadata(unidades, doc, data_repo, version=version)
            _escribir_anomalias(anomalias, doc, data_repo)
            if pasajes:
                escribir_pasajes(unidades, doc, pdf_path, data_repo)
        return unidades
    unidades = resolver(doc.parser)(pdf_path, doc)
    # articulado
    v = fecha_version(pdf_path, doc)
    version = v.isoformat() if v else None
    if what in ("all", "text"):
        escribir_texto(unidades, doc, data_repo)
    if what in ("all", "metadata"):
        escribir_metadata(unidades, doc, data_repo, version=version)
        if pasajes:
            escribir_pasajes(unidades, doc, pdf_path, data_repo)
    return unidades


def build(claves: list[str] | None, pdf_por_clave: dict[str, str], data_repo: str,
          what: str = "all", pasajes: bool = True) -> dict[str, list[Unidad]]:
    """Construye los documentos indicados (o todos los activos). pdf_por_clave mapea
    clave → ruta del PDF descargado. Actualiza también el índice maestro."""
    docs = [POR_CLAVE[c] for c in claves] if claves else activos()
    salida: dict[str, list[Unidad]] = {}
    for doc in docs:
        pdf = pdf_por_clave.get(doc.clave)
        if not pdf:
            raise FileNotFoundError(f"falta el PDF para '{doc.clave}'")
        salida[doc.clave] = build_documento(doc, pdf, data_repo, what=what,
                                            pasajes=pasajes)
    if what in ("all", "metadata"):
        escribir_indice_maestro(data_repo)
        # Cruza TODO el corpus (no solo lo recién construido): las referencias
        # apuntan entre documentos y un build parcial puede invalidar/crear refs
        # en pasajes de documentos no tocados.
        aplicar_referencias(data_repo)
    return salida
