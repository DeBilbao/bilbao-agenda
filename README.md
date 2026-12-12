# Agenda Bilbao

Web estática y bilingüe (castellano / euskera) para decidir rápido **qué hacer hoy, mañana o el fin de semana en Bilbao**. Muestra la agenda municipal del Ayuntamiento de Bilbao (Open Data) de forma cómoda en móvil, tablet y ordenador.

**Web:** <https://debilbao.github.io/bilbao-agenda/>

> Web no oficial, sin relación con el Ayuntamiento de Bilbao. Datos: Ayuntamiento de Bilbao — Open Data ([CC BY 3.0 ES](https://creativecommons.org/licenses/by/3.0/es/)).

## Índice

- [Qué ofrece](#qué-ofrece)
- [Cómo funciona](#cómo-funciona)
- [Los datos y sus límites](#los-datos-y-sus-límites)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Desarrollo en local](#desarrollo-en-local)
- [Actualizar la agenda (modo manual)](#actualizar-la-agenda-modo-manual)
  - [Programarla en un Mac](#programarla-en-un-mac)
- [Publicación en GitHub Pages](#publicación-en-github-pages)
- [Cómo colaborar](#cómo-colaborar)
- [Documentación del proyecto](#documentación-del-proyecto)
- [Créditos y licencias](#créditos-y-licencias)

## Qué ofrece

- **Vistas de tiempo:** Hoy, Mañana, Fin de semana y Siempre disponible. «Hoy» se agrupa por franjas (mañana, tarde, noche, todo el día) y pliega lo que ya ha empezado.
- **Filtros y búsqueda:** categorías, gratis, idioma del evento y distrito; búsqueda sin distinguir mayúsculas ni acentos, en los dos idiomas.
- **Mapa** con Leaflet y OpenStreetMap. A partir de 1024 px, lista y mapa se ven a la vez y están sincronizados.
- **Ficha de cada evento** con URL propia: añadir al calendario (`.ics`), cómo llegar, compartir, llamar y enlace a la ficha oficial.
- **Bilingüe de verdad:** interfaz, categorías y fechas en castellano y en euskera.
- **Modo claro y oscuro**, que sigue al sistema y se puede cambiar a mano.
- **PWA instalable** que funciona sin conexión tras la primera visita.
- **Estado en la URL:** cualquier vista con filtros se puede compartir y el botón «atrás» funciona.
- **Privacidad:** sin cookies, sin analítica y sin recursos de terceros, salvo las teselas del mapa.
- **Estilo «botxero»:** rojo La Salve, logo del botxo y skyline de la ría, todo de dibujo propio.

## Cómo funciona

```
Ordenador (scripts/actualizar.sh, una vez al día)
  └─ pipeline Python (solo librería estándar)
       descarga XML ES + XML EU (+ JSON ES/EU para recuperar formato)
       → normaliza → empareja ES/EU → geocodifica (con caché) → valida
       → escribe site/data/agenda.json → commit y push a main
GitHub Actions (en cada push a main)
  └─ pasa los tests y publica site/ en GitHub Pages
Navegador
  └─ site/ estático (HTML + CSS + JS vanilla, módulos ES, sin build)
       lee data/agenda.json → filtra y pinta → Leaflet para el mapa
```

El navegador **nunca** lee el feed del Ayuntamiento: su servidor no permite CORS. Solo lee `site/data/agenda.json`, que se genera con el pipeline.

La descarga se hace desde un ordenador y no desde GitHub Actions porque el servidor del Ayuntamiento bloquea las IPs de los runners de GitHub (ver [Actualizar la agenda](#actualizar-la-agenda-modo-manual)).

## Los datos y sus límites

Fuente: [Agenda Municipal de Bilbao](https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural), portal Open Data del Ayuntamiento de Bilbao, licencia [CC BY 3.0 ES](https://creativecommons.org/licenses/by/3.0/es/).

- **El feed solo trae los eventos activos hoy.** «Mañana» y «Fin de semana» solo pueden mostrar los eventos de varios días que siguen en marcha; los de un solo día no se conocen hasta ese día. La web lo explica en esas vistas.
- El XML en castellano es la fuente de verdad (fechas y horas). El XML en euskera aporta los textos, pero sus ids son distintos y sus fechas pueden venir mal, así que los eventos se emparejan por contenido.
- El JSON tiene un error de arrastre (un evento hereda la descripción del anterior). Solo se usa para recuperar formato y siempre validado contra el XML.
- Las descripciones HTML se sanean en el pipeline (etiquetas permitidas y reparación de URLs rotas).

El detalle completo está en [`SPECS.md`](SPECS.md) §2 y §3.

Las muestras reales del 10-12-2026 que usan los tests están en `pipeline/tests/fixtures/`. Se guardan byte a byte, con sus `\r\n` originales: no las reformatees.

## Estructura del repositorio

```
├─ README.md  SPECS.md  AGENTS.md  CLAUDE.md
├─ pipeline/                 # Python, solo librería estándar
│   ├─ build_data.py         # CLI de entrada
│   ├─ sources.py            # descarga de los feeds (una petición por feed)
│   ├─ normalize.py          # fechas, horas, títulos, HTML, categorías
│   ├─ match.py              # emparejamiento ES/EU
│   ├─ geocode.py            # lugares.json → caché → Nominatim
│   └─ tests/                # unittest + fixtures reales
├─ data/
│   ├─ lugares.json          # lugares curados a mano
│   └─ geocache.json         # caché de Nominatim (la genera el pipeline)
├─ scripts/
│   ├─ actualizar.sh         # actualización diaria manual
│   ├─ actualizar.command    # lo mismo con doble clic en macOS
│   └─ programar-macos.sh    # la programa a diario en un Mac (launchd)
├─ site/                     # lo que se publica en GitHub Pages
│   ├─ index.html  manifest.webmanifest  sw.js
│   ├─ css/  js/  i18n/  icons/  fonts/
│   ├─ vendor/leaflet/       # Leaflet 1.9.4 copiado en local
│   └─ data/agenda.json      # generado por el pipeline (se versiona)
└─ .github/workflows/update.yml   # tests + publicación en Pages
```

## Desarrollo en local

Solo hace falta **Python ≥ 3.11** y un navegador. No hay dependencias que instalar, ni entorno virtual, ni npm.

```bash
# Tests del pipeline
python3 -m unittest discover -s pipeline/tests -v

# Generar los datos a partir de las fixtures (sin red)
python3 pipeline/build_data.py \
  --es pipeline/tests/fixtures/AgendaMunicipal.xml \
  --eu pipeline/tests/fixtures/AgendaMunicipal_eu.xml \
  --json pipeline/tests/fixtures/EventosInfoBilbao.json \
  --json-eu pipeline/tests/fixtures/EventosInfoBilbao_eu.json \
  --out site/data/agenda.json --offline --today 2026-12-10

# Generar los datos con los feeds reales (una petición por feed; úsalo con moderación)
python3 pipeline/build_data.py --out site/data/agenda.json --offline

# Servir la web
python3 -m http.server 8000 -d site   # → http://localhost:8000
```

Opciones del pipeline (`python3 pipeline/build_data.py --help`):

| Opción | Qué hace |
|---|---|
| `--es`, `--eu` | XML en castellano y en euskera (URL o fichero). Por defecto, los feeds reales |
| `--json`, `--json-eu` | JSON para recuperar formato. `''` para omitirlos |
| `--out` | Fichero de salida (por defecto `site/data/agenda.json`) |
| `--offline` | No consulta Nominatim: usa solo `lugares.json` y la caché |
| `--today` | Fecha de referencia `AAAA-MM-DD` (por defecto, hoy en Europe/Madrid) |

Si el XML en castellano falla, no se puede leer o trae 0 eventos, el pipeline **no sobrescribe** `agenda.json` y sale con error.

Trucos para probar la web:

- El estado va en la URL: `?lang=eu&vista=finde&cat=musica&gratis=1&q=jazz#/evento/<id>`.
- Para probar con las fixtures a una hora concreta: `?ahora=2026-12-10T19:45`.
- El service worker cachea la app: si cambias la lista de ficheros, sube `VERSION` en `site/sw.js`. Para ver cambios al momento, usa una ventana privada o «Update on reload» en las DevTools.

## Actualizar la agenda (modo manual)

El servidor del Ayuntamiento **bloquea las IPs de GitHub Actions** (HTTP 403 en todo el dominio, sea cual sea el User-Agent). No se intenta saltar ese bloqueo, así que los datos se descargan desde un ordenador una vez al día:

```bash
scripts/actualizar.sh            # o doble clic en scripts/actualizar.command (macOS)
scripts/actualizar.sh --forzar   # regenera aunque ya se haya hecho hoy
```

El script, que debe ejecutarse desde `main`:

1. Hace `git pull`.
2. Si `agenda.json` ya se generó hoy (hora de Madrid), no hace nada. Así, el primero que lo ejecuta actualiza la agenda para todos.
3. Si no, pasa los tests, descarga los feeds (una petición por feed), regenera los datos, hace commit y push.
4. El push a `main` lanza el workflow, que publica la web en un par de minutos.

Su salida resume el número de eventos, los eventos sin pareja en euskera, los lugares sin coordenadas y las categorías desconocidas.

El Ayuntamiento actualiza la agenda a lo largo de la mañana. Si se ejecuta muy temprano, puede que falten eventos: más tarde se puede repetir con `--forzar`. Si el feed falla, el script no toca los datos y la web sigue con los anteriores.

La versión del workflow con descarga programada dos veces al día está en el historial (commit `15a0991`), por si el Ayuntamiento permite el acceso en el futuro.

### Programarla en un Mac

En un Mac que esté siempre encendido, `scripts/programar-macos.sh` instala un LaunchAgent que ejecuta `actualizar.sh` todos los días a las **7:30, 10:30 y 13:30** (hora del Mac). Si a esa hora está dormido, launchd lo ejecuta al despertar.

- **7:30 y 10:30:** sin `--forzar`. La de las 10:30 es un reintento: solo trabaja si la de las 7:30 falló o se publicó sin el feed municipal.
- **13:30:** con `--forzar`, para recoger los eventos que el Ayuntamiento añade a lo largo de la mañana.

Hay una sola tarea: como launchd no admite argumentos distintos por hora, el script decide según la hora a la que se ejecuta. Si se ejecuta a las 13:30 o más tarde (también con `--probar` o cuando el Mac despierta), la pasada es forzada.

Se ejecuta desde un **clon dedicado** solo a esto, que no se usa para desarrollar. Tiene que estar fuera de Documentos, Escritorio, Descargas e iCloud, porque launchd no puede leer esas carpetas:

```bash
git clone https://github.com/DeBilbao/bilbao-agenda.git ~/Servicios/bilbao-agenda
cd ~/Servicios/bilbao-agenda
git config user.name "DeBilbao"
git config user.email "33664199+DeBilbao@users.noreply.github.com"
scripts/programar-macos.sh            # instala (o reinstala) la tarea
scripts/programar-macos.sh --probar   # la lanza ahora, como launchd, y enseña el registro
scripts/programar-macos.sh --quitar   # la desinstala
```

Antes de instalar, el script comprueba que:

- El clon no está en una carpeta protegida.
- Está en `main` y tiene su propia identidad de git, para no usar la global.
- La tarea encontrará un `python3` ≥ 3.11. launchd usa un `PATH` mínimo, así que el script guarda en la tarea las carpetas de `python3`, `git` y `gh` que se usan en la terminal.
- `git push` funciona **sin pedir credenciales**. Lo comprueba con un push de prueba (`--dry-run`) en el mismo entorno que tendrá launchd. Si falla, propone `gh auth login` + `gh auth setup-git`, o pasar el remoto a SSH con la clave en el llavero.

El registro de cada ejecución, con fecha, hora, tipo de pasada (reintento o forzada) y código de salida, se guarda en `~/Library/Logs/bilbao-agenda.log` (se queda con las últimas 5000 líneas). También se ve en la app Consola.

## Publicación en GitHub Pages

El workflow [`.github/workflows/update.yml`](.github/workflows/update.yml) («Publicar») pasa los tests y publica `site/` en Pages en cada push a `main`. También se puede lanzar a mano desde **Actions → Publicar → Run workflow**.

### El repositorio tiene que ser público

En una cuenta gratuita de GitHub, Pages solo funciona con repositorios **públicos**. Con un plan de pago (Pro) también funciona con repos privados, pero la web sigue siendo pública: solo se oculta el código. Este proyecto no usa servicios de pago, así que el repo es público.

### Montarlo desde cero (por ejemplo, en un fork)

1. **Repositorio.** Crea un repositorio **público** y sube el código a `main`.
2. **Activar Pages.** En **Settings → Pages → Build and deployment → Source**, elige «GitHub Actions». No hay que elegir rama.
3. **Permisos de Actions.** En **Settings → Actions → General**, comprueba que Actions está permitido. El workflow declara sus propios permisos (`pages: write` e `id-token: write`).
4. **URL pública.** Cambia la URL en `site/index.html` (los `hreflang`, `og:url` y `og:image`), en `SITE_URL` de `scripts/actualizar.sh` y en el `User-Agent` de `pipeline/sources.py`.
5. **Primera ejecución.** Ve a **Actions → Publicar → Run workflow** (rama `main`). Al terminar, el job `deploy` muestra la URL de la web.
6. **Datos.** Ejecuta `scripts/actualizar.sh` cada día, o prográmalo en un Mac con `scripts/programar-macos.sh` (ver [Programarla en un Mac](#programarla-en-un-mac)).

### Si se renombra el repositorio

La URL de Pages depende del nombre del repo (`https://<usuario>.github.io/<repo>/`) y **no se redirige**: la antigua da 404. El repo se llamó antes `bilbao-agenda-claude`; al renombrarlo hubo que:

1. Renombrarlo en **Settings → General → Repository name** (y pulsar **Rename**).
2. Actualizar las URLs del paso 4 de la guía anterior y publicar.
3. Cambiar el remoto en cada clon: `git remote set-url origin https://github.com/DeBilbao/bilbao-agenda.git`.
4. Reinstalar la PWA o los accesos directos que apuntaban a la URL antigua.

Ojo: si el nombre nuevo coincide con el **antiguo nombre de otro repo** tuyo, GitHub redirige a ese otro repo hasta que el renombrado se completa. Antes de hacer push, comprueba que `git ls-remote origin` muestra tu `main`.

### Dominio propio (opcional)

1. En **Settings → Pages → Custom domain**, escribe tu dominio (por ejemplo, `agenda.example.org`) y guarda.
2. En tu proveedor de DNS, crea un registro `CNAME` de ese subdominio apuntando a `debilbao.github.io`. Para un dominio raíz, usa los registros `A`/`AAAA` que indica la [documentación de GitHub](https://docs.github.com/pages/configuring-a-custom-domain-for-your-github-pages-site).
3. Cuando GitHub verifique el dominio, activa **Enforce HTTPS**.
4. Cambia la URL pública en los mismos ficheros que en el paso 4 de la guía.

## Cómo colaborar

Hay tres formas sencillas de ayudar:

- **Revisar el euskera.** Las traducciones marcadas con `"_revisar": true` en `site/i18n/eu.json` necesitan que las revise un hablante.
- **Curar lugares.** El log de cada actualización lista los lugares sin coordenadas. Para añadir uno a `data/lugares.json`, verifica sus coordenadas en OpenStreetMap, anota el elemento en `osm` y pon como `alias` el texto exacto del feed (lugar o dirección, en ES y EU). `data/geocache.json` lo genera el pipeline: no lo edites a mano.
- **Avisar de errores** abriendo un issue.

Para cambios de código:

- Lee antes [`SPECS.md`](SPECS.md) (qué se construye y por qué) y [`AGENTS.md`](AGENTS.md) (convenciones).
- **Sin dependencias nuevas:** el pipeline usa solo la librería estándar de Python; el frontend es HTML, CSS y JS vanilla. La única excepción es Leaflet.
- **Nada de terceros en tiempo de ejecución:** sin CDNs, Google Fonts, analítica ni cookies.
- Los textos de la interfaz van solo en `site/i18n/*.json`, nunca en el código.
- Las fechas se calculan siempre en Europe/Madrid.
- Una rama por cambio (`fix/<tema>`), commits en castellano y en imperativo, y los tests tienen que pasar antes de cada commit.
- Si tomas una decisión que no estaba en SPECS, anótala en el registro de decisiones (SPECS §12).

## Documentación del proyecto

| Documento | Para qué sirve |
|---|---|
| [`SPECS.md`](SPECS.md) | Misión, datos, arquitectura, UX, fases, criterios de aceptación y **registro de decisiones** (§12) |
| [`AGENTS.md`](AGENTS.md) | Instrucciones y convenciones para cualquier agente de IA (y útiles para personas) |
| [`CLAUDE.md`](CLAUDE.md) | Complemento específico para Claude Code: flujo de git y verificación |

El proyecto se ha desarrollado con agentes de IA siguiendo esas instrucciones, en cinco fases: pipeline de datos, frontend, mapa, extras de UX y publicación. Después se le dio la identidad visual «botxera» y se pasó a la actualización manual por el bloqueo del Ayuntamiento.

## Créditos y licencias

- **Código y dibujos propios:** licencia [MIT](LICENSE). No cubre los datos ni los componentes de terceros, que mantienen sus licencias:
- **Datos:** Ayuntamiento de Bilbao — Open Data, [CC BY 3.0 ES](https://creativecommons.org/licenses/by/3.0/es/). La web cita la fuente en el pie.
- **Mapa:** © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL). Geocodificación con [Nominatim](https://nominatim.org/), con caché y como máximo una petición por segundo.
- **[Leaflet](https://leafletjs.com) 1.9.4:** licencia BSD-2-Clause, en `site/vendor/leaflet/LICENSE`.
- **Big Shoulders Display:** SIL Open Font License 1.1, en `site/fonts/OFL.txt`.
- **Logo, iconos y skyline:** dibujos propios (MIT). No se usan el escudo, el logo ni la marca del Ayuntamiento.
