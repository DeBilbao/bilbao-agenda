# Agenda Bilbao

Web estática y bilingüe (castellano / euskera) para consultar la agenda municipal de Bilbao de forma cómoda en móvil, tablet y ordenador.

> **Estado:** fase 5 (publicación). Ver las fases en [`SPECS.md`](SPECS.md) §7.
>
> **Web:** <https://debilbao.github.io/bilbao-agenda-claude/>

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

## Publicación en GitHub Pages

El workflow [`.github/workflows/update.yml`](.github/workflows/update.yml) hace todo solo:

- **Cuándo:** todos los días a las 4:30 y a las 10:30 UTC, al hacer push a `main` y a mano.
- **Qué hace:** pasa los tests, descarga los feeds y genera `site/data/agenda.json`, guarda en el repo los datos y la caché de geocodificación si han cambiado, y publica `site/` en Pages.
- **Si el feed del Ayuntamiento falla:** no se sobrescriben los datos, la web sigue publicada con los últimos datos buenos y el workflow sale en rojo para avisar.

### Guía paso a paso

1. **Repositorio.** Este repo ya existe en GitHub (`DeBilbao/bilbao-agenda-claude`). Si partes de cero, crea un repositorio **público** (Pages gratis necesita repo público en cuentas gratuitas) y sube el código a `main`.
2. **Activar Pages.** En GitHub: **Settings → Pages → Build and deployment → Source: «GitHub Actions»**. No hay que elegir rama.
3. **Permisos de Actions.** En **Settings → Actions → General**, comprueba que Actions está permitido. El workflow declara sus propios permisos (`contents: write` para guardar los datos y `pages: write` + `id-token: write` para publicar). Si tu organización limita los permisos del `GITHUB_TOKEN`, en **Workflow permissions** elige «Read and write permissions».
4. **Primera ejecución.** Ve a **Actions → «Actualizar y publicar» → Run workflow** (rama `main`). Tarda un par de minutos. Al terminar, el job `deploy` muestra la URL de la web.
5. **Comprobar.** Abre la URL y mira el resumen del job `build`: número de eventos, eventos sin pareja en euskera, lugares sin coordenadas y categorías desconocidas.

A partir de ahí, la web se actualiza sola dos veces al día.

### Dominio propio (opcional)

1. En **Settings → Pages → Custom domain**, escribe tu dominio (por ejemplo, `agenda.example.org`) y guarda.
2. En tu proveedor de DNS, crea un registro `CNAME` de ese subdominio apuntando a `debilbao.github.io` (para un dominio raíz, usa los registros `A`/`AAAA` que indica la [documentación de GitHub](https://docs.github.com/pages/configuring-a-custom-domain-for-your-github-pages-site)).
3. Cuando GitHub verifique el dominio, activa **Enforce HTTPS**.
4. Cambia la URL pública en `site/index.html` (los `hreflang`, `og:url` y `og:image`, marcados con un comentario).

### Si el cron deja de ejecutarse

GitHub desactiva los workflows programados de los repos públicos tras 60 días sin actividad. El commit diario de datos lo evita, pero si alguna vez ocurre: **Actions → «Actualizar y publicar» → Enable workflow** y lánzalo a mano.
