# AGENTS.md — Agenda Bilbao

Instrucciones para cualquier agente de IA que trabaje en este repositorio. **La misión completa está en [`SPECS.md`](SPECS.md): léela entera antes de escribir código.**

## Qué es este proyecto

Una web estática y bilingüe (castellano / euskera) que muestra la agenda municipal de Bilbao (Open Data del Ayuntamiento). Está pensada para el móvil, la tablet y el ordenador, y el foco es la experiencia de usuario. Los datos se descargan y se normalizan cada día con GitHub Actions, y la web se publica en GitHub Pages.

## Reglas de oro

1. **Trabaja por fases** (SPECS §7). Al terminar cada fase, para, resume lo que has hecho y lo que queda pendiente, y espera el OK del usuario.
2. **Si algo no está en SPECS o es ambiguo, pregunta** antes de decidir. Cuando haya una decisión nueva, añádela a SPECS §12, «Registro de decisiones».
3. **UX primero.** Ante la duda, elige lo que haga la web más rápida, clara y accesible en el móvil.
4. **Sin dependencias nuevas sin permiso.** El pipeline usa solo la librería estándar de Python. El frontend es HTML, CSS y JS vanilla (módulos ES), sin bundler ni npm. La única excepción aprobada es **Leaflet**, que se copia en `site/vendor/`.
5. **Nada de terceros en tiempo de ejecución:** sin CDNs, Google Fonts, analítica ni cookies. Las únicas excepciones son las teselas de OpenStreetMap y las imágenes de los eventos de KulturKlik, solo desde `opendata.euskadi.eus` (SPECS §7.1.4, paso 5).
6. **No te hagas pasar por el Ayuntamiento:** no uses su escudo, su logo ni su marca. Cita siempre la fuente y la licencia (CC BY 3.0 ES) e indica «Web no oficial».
7. **Sé respetuoso con los servicios externos:** pide cada feed una sola vez por ejecución. Con Nominatim, como máximo 1 petición por segundo y siempre con caché. Usa un `User-Agent` con el nombre del proyecto y la URL del repo, **nunca datos personales** (ni emails ni nombres).
8. **No hagas push, no publiques y no cambies la configuración de GitHub** sin que el usuario lo pida expresamente. No hagas commit de secretos.

## Stack y estructura

- **Pipeline:** Python ≥ 3.11 (en Actions, 3.12), solo librería estándar: `urllib`, `xml.etree`, `html.parser`, `json`, `zoneinfo`, `unittest`.
- **Frontend:** `site/`, que se sirve tal cual. No hay paso de build.
- La estructura de carpetas está en SPECS §4.1. Respétala.

## Comandos

```bash
# Generar los datos a partir de las fixtures (sin red)
python3 pipeline/build_data.py \
  --es pipeline/tests/fixtures/AgendaMunicipal.xml \
  --eu pipeline/tests/fixtures/AgendaMunicipal_eu.xml \
  --json pipeline/tests/fixtures/EventosInfoBilbao.json \
  --json-eu pipeline/tests/fixtures/EventosInfoBilbao_eu.json \
  --kulturklik pipeline/tests/fixtures/kulturklik \
  --out site/data/agenda.json --offline --today 2026-12-10

# Generar los datos con los feeds reales y el API de KulturKlik (una petición por feed o página; úsalo con moderación)
python3 pipeline/build_data.py --out site/data/agenda.json --offline

# Tests del pipeline
python3 -m unittest discover -s pipeline/tests -v

# Actualizar los datos publicados (modo manual: el Ayuntamiento bloquea GitHub Actions)
scripts/actualizar.sh            # no hace nada si ya se actualizó hoy; --forzar para repetir

# Servir la web en local
python3 -m http.server 8000 -d site   # → http://localhost:8000
```

## Lo que hay que saber de los datos (resumen; el detalle está en SPECS §2–3)

- El **XML ES** es la fuente de verdad. El **XML EU** aporta los textos en euskera, pero sus **ids son distintos** y sus **fechas pueden venir corruptas**: las fechas se toman siempre del feed ES.
- **Nunca uses el JSON sin validarlo contra el XML:** tiene un error de arrastre (un evento hereda la descripción del anterior). Solo se aprovecha para recuperar formato (los espacios del título y el HTML de las observaciones), y únicamente cuando su texto coincide con el del XML.
- En el XML, las `observaciones` llegan **sin HTML** y la `info` trae las comillas escapadas (`href=\"…\"`).
- El feed **solo trae los eventos activos hoy**. «Mañana» y «Fin de semana» se construyen con los eventos de varios días, y la interfaz lo explica.
- Las fechas vienen en **dos formatos** (`DD-MM-AAAA` y `AAAA-MM-DD HH:MM:SS`). La `hora` es texto libre y puede faltar.
- Las descripciones son HTML que hay que **sanear en el pipeline** (lista de etiquetas permitidas y reparación de URLs rotas).
- El servidor no tiene CORS, así que el navegador **nunca** lee el feed directamente: solo lee `site/data/agenda.json` (índice) y `site/data/eventos/<id>.json` (fichas, al abrir el detalle).
- El feed puede llegar con espacios o líneas en blanco antes de `<?xml`. Recórtalos antes de parsear.

## Convenciones de código

- **Identificadores** en inglés en el código. **Claves del JSON de datos** en castellano, tal como se definen en SPECS §4.4, sin cambiarlas. Comentarios en castellano, breves y solo cuando aporten algo.
- **Textos de la interfaz:** solo en `site/i18n/es.json` y `site/i18n/eu.json`, nunca escritos en el código. Marca con `"_revisar": true` las traducciones al euskera que no tengas claras.
- **JS:** módulos ES pequeños (`state.js`, `filters.js`, `render.js`, `map.js`, `i18n.js`, `ics.js`…), sin globals y con `textContent` por defecto. Solo se usa `innerHTML` para `descripcion_html`, que ya viene saneado.
- **CSS:** mobile-first, custom properties para los colores de las categorías y los temas claro y oscuro, unidades relativas y `:focus-visible`.
- **Fechas:** se calculan siempre en la zona horaria **Europe/Madrid**, tanto en el pipeline como en el cliente.
- **Python:** funciones puras en `normalize.py` y `match.py`, fáciles de testear. Con type hints.

## Antes de dar una tarea por terminada

1. `python3 -m unittest discover -s pipeline/tests` pasa sin errores.
2. El pipeline regenera `agenda.json` a partir de las fixtures y el JSON resultante cumple el modelo de SPECS §4.4.
3. Has revisado la web en local a 360, 768 y 1440 px, en castellano y en euskera, en modo claro y en modo oscuro, y manejándola solo con el teclado.
4. Has repasado los criterios de aceptación de SPECS §8 que afectan a la fase. Indica cuáles se cumplen y cuáles no, **sin maquillar los resultados**.
5. La consola del navegador no muestra errores.

## Qué no hacer

- No añadas frameworks (React, Vue…), bundlers ni dependencias de npm.
- No guardes histórico de eventos pasados: está fuera de alcance.
- No uses Netlify ni otros servicios de pago.
- No inventes datos (precios, imágenes, coordenadas no verificadas). Si falta un dato, la interfaz lo dice o lo omite.
- No ignores los fallos de los tests ni desactives salvaguardas para que algo «funcione».
