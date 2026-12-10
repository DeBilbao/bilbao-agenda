# Agenda Bilbao

Web estática y bilingüe (castellano / euskera) para consultar la agenda municipal de Bilbao de forma cómoda en móvil, tablet y ordenador.

> **Estado:** fase 4 (extras de UX). Ver las fases en [`SPECS.md`](SPECS.md) §7.

- **Misión y requisitos:** [`SPECS.md`](SPECS.md)
- **Instrucciones para agentes de IA:** [`AGENTS.md`](AGENTS.md) (y [`CLAUDE.md`](CLAUDE.md) para Claude Code)

## Datos

Agenda Municipal de Bilbao, publicada por el Ayuntamiento de Bilbao en su portal [Open Data](https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural) con licencia [CC BY 3.0 ES](https://creativecommons.org/licenses/by/3.0/es/).

Web no oficial, sin relación con el Ayuntamiento de Bilbao.

Muestras reales del 10-12-2026, usadas como fixtures en `pipeline/tests/fixtures/`.

## Pipeline de datos

Python ≥ 3.11, solo librería estándar.

```bash
# Generar site/data/agenda.json con los feeds reales
python3 pipeline/build_data.py

# Tests
python3 -m unittest discover -s pipeline/tests -v
```

## Web

HTML, CSS y JavaScript sin dependencias ni paso de build. Todo está en `site/`.

```bash
python3 -m http.server 8000 -d site   # → http://localhost:8000
```

- Los textos de la interfaz están en `site/i18n/es.json` y `site/i18n/eu.json`. Las traducciones al euskera marcadas con `"_revisar": true` tiene que revisarlas un hablante.
- El estado va en la URL: `?lang=eu&vista=finde&cat=musica&gratis=1&q=jazz#/evento/<id>`.
- Para probar con las fixtures a una hora concreta: `?ahora=2026-12-10T19:45`.
- Es una PWA: funciona sin conexión tras la primera visita. Si cambias la lista de ficheros de la app, sube `VERSION` en `site/sw.js`.
- El mapa usa Leaflet 1.9.4, copiado en `site/vendor/leaflet/`, y teselas de OpenStreetMap.

## Lugares y geocodificación

- `data/lugares.json` se cura a mano. Para añadir un lugar, verifica sus coordenadas en OpenStreetMap, anota el elemento en `osm` y pon como `alias` el texto exacto del feed (lugar o dirección, en ES y EU).
- `data/geocache.json` lo genera el pipeline: no lo edites.
- El log de cada ejecución lista los lugares sin coordenadas, que son los candidatos a curar.
