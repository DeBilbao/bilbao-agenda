"""Emparejamiento de eventos entre el feed ES y el feed EU (SPECS §3.2).

Los dos feeds traen los mismos eventos en el mismo orden, pero con ids
distintos. Se empareja por posición validando cada pareja y, si eso falla,
se busca la mejor candidata entre las EU libres.
"""

from __future__ import annotations

from difflib import SequenceMatcher

from normalize import category_slug, clean_text, fold, parse_date


def _compatible(es: dict, eu: dict) -> bool:
    """Una pareja es válida si coinciden la categoría, la hora y las fechas legibles."""
    if category_slug(es["tipo"]) != category_slug(eu["tipo"]):
        return False
    if (clean_text(es["hora"]) or "") != (clean_text(eu["hora"]) or ""):
        return False
    for field in ("fechaDesde", "fechaHasta"):
        eu_date = parse_date(eu[field])
        # Las fechas EU a veces vienen corruptas: solo se comparan si se pueden leer
        if eu_date is not None and eu_date != parse_date(es[field]):
            return False
    return True


def _similarity(es: dict, eu: dict) -> float:
    return SequenceMatcher(None, fold(es["titulo"]), fold(eu["titulo"])).ratio()


def match_events(es_events: list[dict], eu_events: list[dict]) -> list[dict | None]:
    """Devuelve, para cada evento ES, su pareja EU o None."""
    result: list[dict | None] = [None] * len(es_events)
    used: set[int] = set()

    if len(es_events) == len(eu_events):
        for i, (es, eu) in enumerate(zip(es_events, eu_events)):
            if _compatible(es, eu):
                result[i] = eu
                used.add(i)

    for i, es in enumerate(es_events):
        if result[i] is not None:
            continue
        candidates = [
            (j, eu) for j, eu in enumerate(eu_events) if j not in used and _compatible(es, eu)
        ]
        if not candidates:
            continue
        j, best = max(candidates, key=lambda c: _similarity(es, c[1]))
        # Con varias candidatas compatibles, se exige un parecido mínimo en el título
        if len(candidates) > 1 and _similarity(es, best) < 0.5:
            continue
        result[i] = best
        used.add(j)
    return result
