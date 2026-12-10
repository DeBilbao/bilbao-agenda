#!/usr/bin/env python3
"""Genera site/data/agenda.json a partir de los feeds del Ayuntamiento de Bilbao.

Uso (SPECS §4.2):
  python3 pipeline/build_data.py --es <url|fichero> --eu <url|fichero>
      [--json <url|fichero>] [--json-eu <url|fichero>]
      --out site/data/agenda.json [--offline] [--today AAAA-MM-DD]

Si el feed ES falla o no trae eventos, no se escribe nada y se sale con código 1,
para que la web siga mostrando los últimos datos buenos (SPECS §4.3).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

from geocode import Geocoder, in_bilbao  # noqa: E402
from match import match_events  # noqa: E402
from normalize import (  # noqa: E402
    FALLBACK_CATEGORY,
    category_slug,
    clean_address,
    clean_district,
    clean_text,
    clean_title,
    extract_phones,
    fold,
    html_to_text,
    observations_html,
    parse_date,
    parse_day_hours,
    parse_free,
    parse_hours,
    parse_language,
    repair_url,
    sanitize_html,
    title_from_json,
)
from sources import SourceError, parse_json_extras, parse_xml_events, read_source  # noqa: E402

TZ = ZoneInfo("Europe/Madrid")
PERMANENT_MIN_DAYS = 30  # SPECS §3.6: permanente si fin - inicio > 30 días
SCHEMA_VERSION = 1

FEED_BASE = "https://www.bilbao.eus/cs/Satellite"
DEFAULT_SOURCES = {
    "es": f"{FEED_BASE}?c=Page&pageid=3000094681&idioma=es&pagename=Bilbaonet/Page/OD_obtenerAgendaMunicipal&formato=XML",
    "eu": f"{FEED_BASE}?c=Page&pageid=3000094681&idioma=eu&pagename=Bilbaonet/Page/OD_obtenerAgendaMunicipal&formato=XML",
    "json": f"{FEED_BASE}?c=Page&cid=1272990237857&pageid=1272990237857&idioma=es&pagename=Bilbaonet/Page/BIO_ListadoEventosAppInfoBilbao&todos=si",
    "json_eu": f"{FEED_BASE}?c=Page&cid=1272990237857&pageid=1272990237857&idioma=eu&pagename=Bilbaonet/Page/BIO_ListadoEventosAppInfoBilbao&todos=si",
}
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PLACES = REPO_ROOT / "data" / "lugares.json"
DEFAULT_GEOCACHE = REPO_ROOT / "data" / "geocache.json"

SOURCE_INFO = {
    "nombre": "Ayuntamiento de Bilbao — Open Data",
    "url": "https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural",
    "licencia": "CC BY 3.0 ES",
}


@dataclass
class Report:
    """Resumen de la ejecución para el log y $GITHUB_STEP_SUMMARY."""

    total_es: int = 0
    published: int = 0
    without_eu: list[str] = field(default_factory=list)
    unknown_categories: set[str] = field(default_factory=set)
    invalid_dates: list[str] = field(default_factory=list)
    expired: int = 0
    duplicates: int = 0
    with_coords: int = 0
    without_coords: list[str] = field(default_factory=list)
    nominatim_requests: int = 0
    warnings: list[str] = field(default_factory=list)

    def lines(self) -> list[str]:
        out = [
            f"- Eventos en el feed ES: {self.total_es}",
            f"- Eventos publicados: {self.published}",
            f"- Sin pareja en EU (textos en castellano): {len(self.without_eu)}",
            f"- Duplicados descartados: {self.duplicates}",
            f"- Terminados descartados: {self.expired}",
            f"- Con fechas no válidas (descartados): {len(self.invalid_dates)}",
            f"- Con coordenadas: {self.with_coords} · peticiones a Nominatim: {self.nominatim_requests}",
        ]
        if self.without_coords:
            out.append(f"- Lugares sin coordenadas ({len(self.without_coords)}): {'; '.join(self.without_coords)}")
        if self.unknown_categories:
            out.append(f"- Categorías desconocidas: {', '.join(sorted(self.unknown_categories))}")
        out += [f"- ⚠️ {w}" for w in self.warnings]
        return out


def _bilingual(es: str | None, eu: str | None) -> dict[str, str] | None:
    if not es and not eu:
        return None
    return {"es": es or eu, "eu": eu or es}


def _description(event: dict, json_extra: dict) -> tuple[str | None, list[dict[str, str]]]:
    """Observaciones (validadas contra el JSON) + info, saneadas."""
    obs_html, obs_links = sanitize_html(observations_html(event.get("observaciones"), json_extra.get("observaciones")))
    info_html, info_links = sanitize_html(event.get("info"))
    combined = (obs_html or "") + (info_html or "")
    links: list[dict[str, str]] = []
    for link in obs_links + info_links:
        if all(link["url"] != known["url"] for known in links):
            links.append(link)
    return combined or None, links


def build_event(es: dict, eu: dict | None, extras_es: dict, extras_eu: dict, report: Report) -> dict | None:
    """Normaliza un evento ES (y su pareja EU) al modelo de SPECS §4.4."""
    start, end = parse_date(es["fechaDesde"]), parse_date(es["fechaHasta"])
    if start is None and end is None:
        report.invalid_dates.append(es["id"])
        return None
    start, end = start or end, end or start
    if end < start:
        start, end = end, start

    category = category_slug(es["tipo"])
    if category is None:
        report.unknown_categories.add(clean_text(es["tipo"]) or "(vacía)")
        category = FALLBACK_CATEGORY

    eu = eu or {}
    json_es = extras_es.get(es["id"], {})
    json_eu = extras_eu.get(eu.get("id", ""), {})
    place_es, place_eu = clean_text(es["lugar"]), clean_text(eu.get("lugar"))
    title_es = clean_title(title_from_json(es["titulo"], json_es.get("titulo")), place_es)
    title_eu = clean_title(title_from_json(eu.get("titulo"), json_eu.get("titulo")), place_eu or place_es)

    desc_es, links_es = _description(es, json_es)
    desc_eu, links_eu = _description(eu, json_eu)

    phones = extract_phones(" ".join([html_to_text(desc_es), html_to_text(desc_eu)]))

    hour_text = clean_text(es["hora"])
    hour_start, hour_end = parse_hours(hour_text)
    district = next((d for d in (clean_district(x) for x in es["distritos"]) if d), None)

    return {
        "id": es["id"],
        "id_eu": eu.get("id") or None,
        "categoria": category,
        "titulo": _bilingual(title_es, title_eu),
        "lugar": _bilingual(place_es, place_eu),
        "direccion": _bilingual(clean_address(es["direccion"]), clean_address(eu.get("direccion"))),
        "distrito": district,
        "coords": None,  # lo rellena geocode.Geocoder
        "inicio": start.isoformat(),
        "fin": end.isoformat(),
        "permanente": (end - start).days > PERMANENT_MIN_DAYS,
        "hora_texto": hour_text,
        "hora_inicio": hour_start,
        "hora_fin": hour_end,
        "horas_dia": parse_day_hours(hour_text, start, end),
        "gratuito": parse_free(es["leyenda_tipo"]),
        "idioma": parse_language(es["leyenda_idioma"]),
        "descripcion_html": _bilingual(desc_es, desc_eu),
        "enlaces": {"es": links_es or links_eu, "eu": links_eu or links_es},
        "telefonos": phones,
        "organiza": _bilingual(clean_text(es["organiza"]), clean_text(eu.get("organiza"))),
        "programa_url": repair_url(es["programa"]),
        "ficha_url": _bilingual(repair_url(es["parametros"]), repair_url(eu.get("parametros"))),
    }


def _sort_key(event: dict) -> tuple:
    return (event["permanente"], event["hora_inicio"] or "99:99", fold(event["titulo"]["es"] if event["titulo"] else ""), event["id"])


def build_agenda(
    es_events: list[dict],
    eu_events: list[dict],
    extras_es: dict[str, dict[str, str]],
    extras_eu: dict[str, dict[str, str]],
    today: date,
    now: datetime,
    report: Report,
    geocoder: Geocoder | None = None,
) -> dict:
    report.total_es = len(es_events)
    pairs = match_events(es_events, eu_events) if eu_events else [None] * len(es_events)

    events: list[dict] = []
    seen: set[tuple] = set()
    for es, eu in zip(es_events, pairs):
        if eu is None:
            report.without_eu.append(es["id"])
        event = build_event(es, eu, extras_es, extras_eu, report)
        if event is None:
            continue
        if event["fin"] < today.isoformat():
            report.expired += 1
            continue
        key = (
            fold(event["titulo"]["es"]) if event["titulo"] else "",
            fold(event["lugar"]["es"]) if event["lugar"] else "",
            event["inicio"],
            event["fin"],
        )
        if key in seen:
            report.duplicates += 1
            continue
        seen.add(key)
        if geocoder:
            event["coords"], event["distrito"] = geocoder.locate(event)
        events.append(event)

    events.sort(key=_sort_key)
    report.published = len(events)
    report.with_coords = sum(1 for e in events if e["coords"])
    if geocoder:
        report.without_coords = list(geocoder.unresolved)
        report.nominatim_requests = geocoder.requests
    return {
        "version": SCHEMA_VERSION,
        "generado": now.isoformat(timespec="seconds"),
        "fecha_feed": today.isoformat(),
        "fuente": SOURCE_INFO,
        "eventos": events,
    }


# --- Validación del modelo (SPECS §4.4) ---------------------------------------

_BILINGUAL_FIELDS = ("titulo", "lugar", "direccion", "descripcion_html", "organiza", "ficha_url")


def validate_agenda(agenda: dict) -> list[str]:
    """Devuelve la lista de errores de esquema (vacía si todo es correcto)."""
    errors: list[str] = []
    for key in ("version", "generado", "fecha_feed", "fuente", "eventos"):
        if key not in agenda:
            errors.append(f"falta la clave raíz «{key}»")
    ids: set[str] = set()
    for event in agenda.get("eventos", []):
        eid = event.get("id", "?")
        if eid in ids:
            errors.append(f"{eid}: id duplicado")
        ids.add(eid)
        for name in _BILINGUAL_FIELDS:
            value = event.get(name)
            if value is not None and not (isinstance(value, dict) and set(value) == {"es", "eu"}):
                errors.append(f"{eid}: «{name}» debe ser null o {{es, eu}}")
        links = event.get("enlaces")
        if not (isinstance(links, dict) and set(links) == {"es", "eu"}
                and all(isinstance(v, list) and all("url" in x and "texto" in x for x in v) for v in links.values())):
            errors.append(f"{eid}: «enlaces» debe ser {{es: [...], eu: [...]}}")
        if not event.get("titulo"):
            errors.append(f"{eid}: sin título")
        for name in ("inicio", "fin"):
            try:
                date.fromisoformat(event.get(name, ""))
            except ValueError:
                errors.append(f"{eid}: «{name}» no es AAAA-MM-DD")
        coords = event.get("coords")
        if coords is not None and not (
            isinstance(coords, list) and len(coords) == 2 and all(isinstance(c, (int, float)) for c in coords)
            and in_bilbao(*coords)
        ):
            errors.append(f"{eid}: «coords» debe ser null o [lat, lon] dentro de Bilbao")
        if event.get("idioma") not in ("es", "eu", "bilingue", None):
            errors.append(f"{eid}: idioma no válido")
        if event.get("gratuito") not in (True, False, None):
            errors.append(f"{eid}: gratuito no válido")
        for name in ("hora_inicio", "hora_fin"):
            value = event.get(name)
            if value is not None and not (len(value) == 5 and value[2] == ":"):
                errors.append(f"{eid}: «{name}» no es HH:MM")
    return errors


# --- CLI ------------------------------------------------------------------------

def _load_optional(location: str | None, parser, label: str, report: Report):
    if not location:
        return None
    try:
        return parser(read_source(location))
    except SourceError as exc:
        report.warnings.append(f"{label}: {exc}. Se continúa sin esta fuente.")
        return None


def _write_summary(report: Report, ok: bool) -> None:
    lines = ["## Agenda Bilbao — datos", "", "✅ Publicado" if ok else "❌ No publicado", "", *report.lines()]
    print("\n".join(lines), file=sys.stderr)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--es", default=DEFAULT_SOURCES["es"], help="XML en castellano (URL o fichero)")
    parser.add_argument("--eu", default=DEFAULT_SOURCES["eu"], help="XML en euskera (URL o fichero)")
    parser.add_argument("--json", default=DEFAULT_SOURCES["json"], help="JSON ES, solo para recuperar formato ('' para omitir)")
    parser.add_argument("--json-eu", default=DEFAULT_SOURCES["json_eu"], help="JSON EU, solo para recuperar formato ('' para omitir)")
    parser.add_argument("--out", default="site/data/agenda.json", help="fichero de salida")
    parser.add_argument("--offline", action="store_true", help="sin peticiones a Nominatim: solo lugares.json y la caché")
    parser.add_argument("--lugares", type=Path, default=DEFAULT_PLACES, help="lugares curados (JSON)")
    parser.add_argument("--geocache", type=Path, default=DEFAULT_GEOCACHE, help="caché de Nominatim (JSON)")
    parser.add_argument("--today", type=date.fromisoformat, help="fecha de referencia AAAA-MM-DD (Europe/Madrid por defecto)")
    args = parser.parse_args(argv)

    report = Report()
    now = datetime.now(TZ)
    today = args.today or now.date()

    try:
        es_events = parse_xml_events(read_source(args.es))
    except SourceError as exc:
        report.warnings.append(f"Feed ES: {exc}")
        _write_summary(report, ok=False)
        return 1
    if not es_events:
        report.warnings.append("El feed ES no trae eventos")
        _write_summary(report, ok=False)
        return 1

    eu_events = _load_optional(args.eu, parse_xml_events, "Feed EU", report) or []
    extras_es = _load_optional(args.json, parse_json_extras, "JSON ES", report) or {}
    extras_eu = _load_optional(args.json_eu, parse_json_extras, "JSON EU", report) or {}

    try:
        geocoder = Geocoder.from_files(args.lugares, args.geocache, offline=args.offline, today=today.isoformat())
    except (OSError, ValueError) as exc:
        report.warnings.append(f"Geocodificación desactivada: {exc}")
        geocoder = None

    agenda = build_agenda(es_events, eu_events, extras_es, extras_eu, today, now, report, geocoder)
    errors = validate_agenda(agenda)
    if errors or not agenda["eventos"]:
        report.warnings += errors or ["Ningún evento válido tras normalizar"]
        _write_summary(report, ok=False)
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(agenda, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(out)
    if geocoder:
        geocoder.save_cache(args.geocache)
    _write_summary(report, ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
