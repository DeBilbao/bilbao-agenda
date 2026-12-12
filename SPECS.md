# SPECS — Agenda Bilbao

> Misión que se encarga al agente. Antes de empezar, lee también `AGENTS.md` (cómo trabajar en este repo).
> Documento vivo: las decisiones nuevas se añaden en la sección 12, «Registro de decisiones».

---

## 1. Misión

Construir una **web estática, bilingüe (castellano / euskera)**, que muestre la agenda cultural de Bilbao de forma atractiva y cómoda en el móvil, la tablet y el ordenador. Desde la fase 6, los datos vienen de KulturKlik (Gobierno Vasco), la fuente principal, y de la agenda municipal del Ayuntamiento, que la complementa (§2, §7.1). Debe servir para **decidir rápidamente qué hacer hoy, mañana o el fin de semana**.

El foco es la **experiencia de usuario**. Todo lo demás (pipeline, despliegue) está para que la experiencia sea rápida, fiable y esté siempre al día.

- **Público:** residentes y visitantes de Bilbao, con un público bilingüe.
- **Publicación:** GitHub Pages. **No usar Netlify** porque tiene créditos limitados. La actualización diaria iba a hacerla GitHub Actions, pero el Ayuntamiento bloquea sus IPs: los datos se generan en un Mac programado con launchd y Actions solo publica (§4.6, §12).
- **Fuera de alcance:** histórico de eventos pasados, cuentas de usuario, backend propio, analítica o seguimiento, comentarios y valoraciones.

---

## 2. Fuentes de datos

> **Desde la fase 6 hay dos fuentes.** La **principal es KulturKlik** (API de Open Data Euskadi, Gobierno Vasco, CC BY 4.0), descrita en §7.1: trae la agenda cultural con un mes de antelación. El **XML del Ayuntamiento**, que se describe en esta sección, la **complementa** con la oferta permanente y los programas municipales, y aporta el enlace a la ficha municipal de los eventos que están en las dos. La web cita las dos fuentes, con su licencia, en el pie y en el mapa.

Open Data del Ayuntamiento de Bilbao, «Agenda Municipal de Bilbao»: <https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural>

- **Licencia:** Creative Commons Reconocimiento 3.0 España. **Es obligatorio citar la fuente** en la web, en el pie de página.
- **Frecuencia:** diaria.
- **CORS:** el servidor **no** envía `Access-Control-Allow-Origin`, así que el navegador no puede leer el feed directamente. Por eso se usa el pipeline del apartado 4.

| Feed | URL | Uso |
|---|---|---|
| XML castellano (**principal**) | `https://www.bilbao.eus/cs/Satellite?c=Page&pageid=3000094681&idioma=es&pagename=Bilbaonet/Page/OD_obtenerAgendaMunicipal&formato=XML` | Fuente de verdad: fechas, horas y estructura |
| XML euskera | la misma URL con `idioma=eu` | Textos en euskera |
| JSON castellano (opcional) | `https://www.bilbao.eus/cs/Satellite?c=Page&cid=1272990237857&pageid=1272990237857&idioma=es&pagename=Bilbaonet/Page/BIO_ListadoEventosAppInfoBilbao&todos=si` | Solo para recuperar formato: los saltos de línea de los títulos (3.3) y el HTML de las observaciones (3.5), **siempre validado contra el XML** |
| JSON euskera (opcional) | la misma URL con `idioma=eu` | Lo mismo para los textos EU. Sus ids coinciden con los del XML EU |

Muestras reales del 10-12-2026, que se usarán como fixtures de los tests:

- `AgendaMunicipal.xml`: XML en castellano, 29 eventos.
- `AgendaMunicipal_eu.xml`: XML en euskera, 29 eventos.
- `EventosInfoBilbao.json`: JSON en castellano, 30 eventos.
- `EventosInfoBilbao_eu.json`: JSON en euskera, 30 eventos.

Todas están en `pipeline/tests/fixtures/`.

### 2.1 Limitación clave: el feed solo trae lo que está activo hoy

> **Superada en gran parte en la fase 6.** Con KulturKlik, «Mañana» y «Fin de semana» muestran la agenda completa de esos días. La limitación queda solo para las actividades municipales de un día que no están en KulturKlik, que no aparecen hasta ese día. La nota de esas vistas se reescribió en consecuencia (§12, 12-12-2026). Lo que sigue describe la situación antes de la fase 6.

Todos los eventos del feed cumplen `fechaDesde ≤ hoy ≤ fechaHasta`. Se probaron parámetros de fecha en la URL y no tienen ningún efecto. Por tanto:

- **«Hoy»** es la vista completa y fiable.
- **«Mañana» y «Fin de semana»** solo pueden mostrar los eventos de varios días que **siguen activos** en esas fechas. Los conciertos o charlas de un solo día de mañana **no se conocen hasta mañana**.
- La interfaz debe ser **honesta**: en esas vistas se muestra una nota breve y amable del tipo «El Ayuntamiento publica cada día la agenda del día. Aquí ves lo que ya sabemos que seguirá en marcha». También se ofrece un acceso a «Siempre disponible».

---

## 3. Calidad de los datos: qué viene y cómo normalizarlo

### 3.1 Campos del XML

Cada `<evento>` trae: `tipo, titulo, direccion, lugar, organiza, fechaDesde, fechaHasta, hora, programa, id, observaciones, info, leyenda/tipo, leyenda/idioma, parametros, distritos/distrito*`.

| Campo | Situación real | Regla de normalización |
|---|---|---|
| `id` | Único, pero **distinto en ES y EU** para el mismo evento | El id canónico es el de ES. Se guarda `id_eu` aparte |
| `tipo` | 7 valores en ES y sus equivalentes en EU (tabla 3.4) | Se mapea a un `categoria` estable (slug). Un valor desconocido se convierte en `otros` y se registra un aviso en el log |
| `titulo` | Mezcla euskera y castellano. El XML **pierde los saltos de línea**: `"Kafe Antzokia.Kontzertua"`, `"ChristmasTribute"` | Ver 3.3 |
| `fechaDesde/Hasta` | **Dos formatos en ES:** `DD-MM-AAAA` y `AAAA-MM-DD HH:MM:SS`. En EU vienen `AAAA-MM-DD` o **corruptas** (`2-01-6--20`) | Las fechas se toman **siempre del feed ES**. Se normalizan a `AAAA-MM-DD`, ignorando la hora de los timestamps (es la hora de alta en el gestor, no la del evento) |
| `hora` | Texto libre: `21:00`, `20:00/19:00`, `11:00-13:00`, `Día 10, 20:30. Día 11, 19:30/20:30`, `17:00. Larunbatetan / Sábados: 11:30`. Vacía en 8 de 29 | Se conserva `hora_texto` para mostrarlo tal cual. Se extraen `hora_inicio` (el primer `HH:MM`) y `hora_fin` (si hay un rango `HH:MM-HH:MM`). *Deseable:* si aparece el patrón `Día N, HH:MM`, calcular la hora del día que se consulta |
| `lugar` / `direccion` | La dirección postal solo viene a veces. Otras veces repite el nombre del lugar, y 4 eventos no traen ninguno de los dos | Si `direccion == lugar` o no contiene un número ni un CP, se trata como si no hubiera dirección. Ambos campos pueden ser `null` |
| `distritos` | Vacío en 14 de 29. A veces dice «Bilbao» | El valor «Bilbao» o vacío se convierte en `null`. Si hay coordenadas y `data/lugares.json` aporta distrito, se usa ese |
| `leyenda/tipo` | «Evento de pago» / «Evento gratuito» (EU: «Saio ordaindua» / …) | `gratuito: true/false/null` |
| `leyenda/idioma` | Castellano / Euskera / Bilingüe | `idioma: "es" / "eu" / "bilingue" / null` |
| `observaciones` | En el XML llegan **sin HTML**: los párrafos van pegados («10:00.Euskarazko») y se pierden los enlaces | Ver 3.5 |
| `info` | HTML con las comillas escapadas (`href=\"…\"`): `<p>`, `<ul>`, `<a>`, `&nbsp;`, párrafos vacíos y **URLs rotas** como `https://www.bilbao.eushttp://www.bilbao.net/...` | Ver 3.5 |
| `organiza` | Solo en 2 eventos | Texto o `null` |
| `programa` | Solo en 1 evento (un PDF) | `programa_url` o `null` |
| `parametros` | Siempre trae la URL de la ficha oficial | Se guarda como `ficha_url.es` y `ficha_url.eu` |

**No hay imágenes, precios concretos, coordenadas ni descripciones largas.** El atractivo visual se apoya en el diseño: color e icono por categoría, tipografía y jerarquía. (Esto vale para el XML. Desde la fase 6, KulturKlik aporta precio, entradas e imágenes: §7.1.)

### 3.2 Emparejar los eventos ES y EU

- Los dos feeds traen los eventos **en el mismo orden** y con el mismo número de elementos, pero con ids distintos.
- **Estrategia:** emparejar por posición y **validar** cada pareja: `hora` igual y, cuando la fecha EU sea parseable, la misma fecha.
- Si el número de eventos no coincide o la validación falla, se usa un emparejamiento de respaldo por `(hora, fechas ES ≈ EU, lugar normalizado)`.
- Si un evento no encuentra pareja, sus textos EU se rellenan con los ES y se marca `eu_fallback: true`, que solo se usa en el log.
- Si el feed EU entero falla, **se publica igualmente** con los textos ES y se emite un aviso.

### 3.3 Limpieza de títulos

1. **Opcional:** si el JSON del mismo idioma está disponible y contiene el mismo `id`, se usa su título, sustituyendo `\r\n` por un espacio, para recuperar los espacios perdidos (`ChristmasTribute`, `Ikasleaketa`). Solo se usa si su texto, sin espacios, es idéntico al del XML.
2. Se inserta un espacio cuando un signo `.` `!` `?` va pegado a una letra mayúscula (`Antzokia.Kontzertua` → `Antzokia. Kontzertua`). No se aplica a `”`, porque el feed lo usa también como comilla de apertura (`”Uhinak”`).
3. Las barras con espacio a un solo lado se normalizan a ` / ` (`Antzerkia /Teatro`). Las barras sin espacios se respetan (`nacidas/os`).
4. Se colapsan los espacios repetidos y se recortan los extremos.
5. Si el título empieza por el nombre del lugar seguido de un punto (`"Kafe Antzokia. Kontzertua…"`), se quita ese prefijo, salvo que el título se quedara vacío.
6. **No se intenta separar** el bilingüismo «euskera / castellano» dentro del título ES. El feed EU ya aporta el título en euskera.

### 3.4 Categorías

| slug | ES (feed) | EU (feed) |
|---|---|---|
| `musica` | Música | Musika |
| `teatro-danza` | Teatro y Danza | Antzerkia eta Dantza |
| `exposiciones` | Exposiciones | Erakusketak |
| `infantiles` | Infantiles | Haurrentzako Ekitaldiak |
| `cursos-talleres` | Cursos, Becas, Talleres | Ikastaroak, Bekak, Tailerrak |
| `conferencias` | Jornada, Conferencia, Congreso | Jardunaldia, Hitzaldia eta Kongresua |
| `programas` | Programas | Programak |
| `otros` | (cualquier otro valor) | — |

**Fase 6:** categorías que solo llegan desde KulturKlik (mapeo de sus 16 tipos en `normalize.KK_TYPE_CATEGORY`):

| slug | Tipos de KulturKlik | ES | EU |
|---|---|---|---|
| `cine` | 9 Cine y audiovisuales | Cine | Zinema |
| `bertsolarismo` | 7 Bertsolarismo | Bertsolarismo | Bertsolaritza |
| `fiestas` | 16 Fiestas | Fiestas | Jaiak |
| `festival` | 13 Festival, y las entradas paraguas («Programa …» sin lugar) | Festivales | Jaialdiak |

El resto: 1 → `musica`; 2 y 4 → `teatro-danza`; 3 → `exposiciones`; 5, 6 y 10 → `conferencias`; 11 → `cursos-talleres`; 14 → `infantiles`; 8 (Feria), 12 (Concurso) y 15 (Otro) → `otros`. `programas` solo llega desde el XML.

Cada categoría tiene un color y un icono propios, definidos en el frontend. Los colores deben pasar el contraste AA en modo claro y en modo oscuro.

### 3.5 Descripciones (HTML)

**Observaciones.** El XML las trae sin etiquetas y el JSON las trae en HTML, pero con el error de «arrastre» (un evento sin descripción hereda la del anterior). Regla:

- Si el texto del JSON, sin etiquetas ni espacios, es **idéntico** al texto del XML, se usa el HTML del JSON.
- Si no, el texto del XML se divide en párrafos por las frases pegadas.
- Si el XML no trae observaciones, no hay observaciones, aunque el JSON traiga algo. Así el arrastre no puede colarse.

La descripción final es: observaciones + `info`.

El HTML se limpia **en el pipeline** con la librería estándar de Python (`html.parser`):

- **Lista de etiquetas permitidas:** `p, ul, ol, li, br, strong, em, a[href]`. `span.negrita` se convierte en `strong`. Cualquier otra etiqueta se quita y se conserva su texto.
- **Enlaces:**
  - Solo se admiten los esquemas `http`, `https`, `tel` y `mailto`.
  - Las URLs rotas `https://www.bilbao.eushttp://…` se reparan: se toma la última URL que contengan.
  - Todos los enlaces llevan `target="_blank" rel="noopener noreferrer"`.
- Se quitan los párrafos vacíos y los `&nbsp;` sueltos, y se decodifican las entidades.
- El texto suelto fuera de párrafos o listas se envuelve en `<p>`.
- Se extraen las listas `enlaces` (url y texto, **por idioma**, porque las URLs cambian: `idioma=c` / `idioma=e`) y `telefonos[]` (patrones españoles: `94 401 00 10`, `944204354`, `010`) para poder mostrar botones de acción.

### 3.6 Duplicados y eventos permanentes

- **Deduplicación:** se considera duplicado el mismo título normalizado con el mismo lugar y las mismas fechas. Se conserva el primero.
- **Permanente:** un evento es `permanente: true` si `fin - inicio > 30 días`. La constante es configurable. Estos eventos se muestran en la sección **«Siempre disponible / Beti eskura»** y **no** en las listas de Hoy, Mañana o Fin de semana, aunque sí se pueden filtrar y aparecen en el mapa si se activan.

---

## 4. Arquitectura

```
Mac siempre encendido (launchd: scripts/programar-macos.sh → scripts/actualizar.sh)
  └─ pipeline Python (solo librería estándar)
       descarga KulturKlik (API, de hoy a 30 días) + XML ES + XML EU (+ JSON para formato)
       → normaliza → empareja ES/EU → fusiona XML y KulturKlik → ubica (con caché) → valida
       → escribe site/data/agenda.json (índice) + site/data/eventos/<id>.json (fichas)
       → commit y push a main
GitHub Actions (en cada push a main)
  └─ tests → despliega site/ en GitHub Pages
Navegador
  └─ site/ estático (HTML + CSS + JS vanilla, módulos ES, sin paso de build)
       lee data/agenda.json → filtra y pinta → Leaflet para el mapa; las fichas, al abrirlas
```

El diseño original, con GitHub Actions descargando los datos a diario, se cambió porque el Ayuntamiento bloquea sus IPs (§4.6, §12).

### 4.1 Estructura del repositorio

```
/
├─ AGENTS.md  SPECS.md  README.md  LICENSE
├─ pipeline/
│   ├─ build_data.py        # CLI de entrada
│   ├─ normalize.py         # fechas, horas, títulos, HTML, categorías
│   ├─ match.py             # emparejamiento ES/EU
│   ├─ geocode.py           # lugares.json → caché → Nominatim
│   └─ tests/
│       ├─ fixtures/        # aquí se mueven los 3 ficheros de muestra
│       └─ test_*.py        # unittest
├─ data/
│   ├─ lugares.json         # curado a mano: alias → nombre, coords, distrito
│   └─ geocache.json        # caché automática de Nominatim (se versiona)
├─ site/                    # lo que se publica en GitHub Pages
│   ├─ index.html
│   ├─ css/  js/  i18n/es.json  i18n/eu.json  icons/
│   ├─ vendor/leaflet/      # Leaflet copiado en local, sin CDN
│   ├─ manifest.webmanifest  sw.js
│   └─ data/agenda.json     # generado (se versiona)
└─ .github/workflows/update.yml
```

### 4.2 CLI del pipeline

```
python3 pipeline/build_data.py \
  --es  <url|fichero> --eu <url|fichero> [--json <url|fichero>] [--json-eu <url|fichero>] \
  [--kulturklik api|<directorio>|''] \
  --out site/data/agenda.json [--offline] [--today AAAA-MM-DD]
```

- `--kulturklik` (fase 6): `api` (por defecto) descarga el API; un directorio lee las páginas en bruto (`kulturklik-AAAA-MM-pN.json`); `''` omite KulturKlik y publica solo el XML municipal.

- Sin argumentos, usa las URLs reales de los cuatro feeds. Con `--json ''` o `--json-eu ''` se omite esa fuente.
- `--offline` no hace peticiones de geocodificación: usa solo `lugares.json` y la caché.
- `--today` fija la fecha de referencia para los tests. Por defecto se usa la fecha de hoy en **Europe/Madrid**.
- Antes de parsear, **se recortan los espacios y saltos iniciales**: un feed llegó con líneas en blanco antes de `<?xml`. El parseo debe ser tolerante a errores.

### 4.3 Salvaguardas

- Si el XML ES falla, no parsea o trae 0 eventos, **no se sobrescribe** `agenda.json`, el job falla y la web sigue mostrando los últimos datos buenos.
- Si el XML EU o el JSON fallan, se publica igualmente con aviso.
- El log del workflow (`$GITHUB_STEP_SUMMARY`) resume: número de eventos, eventos sin pareja EU, lugares sin coordenadas y categorías desconocidas.
- Cada feed se pide **una sola vez por ejecución**, con timeout y hasta 2 reintentos con espera. No se debe saturar el servidor municipal.

### 4.4 Modelo de datos (`site/data/agenda.json` + `site/data/eventos/<id>.json`)

**Desde la fase 6 (versión 2), la salida se parte en dos:**

- `agenda.json` es el **índice**: la raíz y, por evento, todo salvo los campos de la ficha. Es lo que usan la lista, los filtros, el mapa y la búsqueda.
- `eventos/<id>.json` es la **ficha** de cada evento: `id` + `descripcion_html`, `enlaces`, `telefonos`, `programa_url`, `ficha_url`, `web_url`, `entradas_url` e `imagenes`. La web la pide al abrir el detalle.

El pipeline escribe primero las fichas, después el índice y al final borra las fichas que sobran (`build_data.write_agenda`); `build_data.load_agenda` reconstruye el modelo completo que se describe a continuación.

```jsonc
{
  "version": 1,
  "generado": "2026-12-10T06:31:00+01:00",
  "fecha_feed": "2026-12-10",
  "fuente": {
    "nombre": "Ayuntamiento de Bilbao — Open Data",
    "url": "https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural",
    "licencia": "CC BY 3.0 ES"
  },
  "eventos": [{
    "id": "1279251721325",
    "id_eu": "1279251721850",
    "categoria": "musica",
    "titulo":      { "es": "…", "eu": "…" },
    "lugar":       { "es": "Santana 27", "eu": "Santana 27" },        // o null
    "direccion":   { "es": "Calle Telleria 27 48004 Bilbao", "eu": "Kalea Telleria 27 48004 Bilbao" }, // o null
    "distrito": null,
    "coords": [43.2563, -2.9100],                                     // o null
    "inicio": "2026-12-10",
    "fin": "2026-12-10",
    "permanente": false,
    "hora_texto": "21:00",                                            // o null
    "hora_inicio": "21:00",                                           // o null
    "hora_fin": null,
    "horas_dia": null,                                                // o {"2026-12-10": ["20:30"], "2026-12-11": ["19:30", "20:30"]}
    "gratuito": false,                                                // o null
    "idioma": "es",                                                   // es | eu | bilingue | null
    "descripcion_html": { "es": "<p>…</p>", "eu": "<p>…</p>" },       // o null
    "enlaces": { "es": [{ "url": "https://…", "texto": "…" }], "eu": [ … ] },
    "telefonos": ["944010010"],
    "organiza": { "es": "…", "eu": "…" },                             // o null
    "programa_url": null,
    "ficha_url": { "es": "https://www.bilbao.eus/…", "eu": "https://www.bilbao.eus/…" },
    // Fase 6 (§7.1). Los eventos municipales los llevan a null / [].
    "fuente": "kulturklik",                                           // kulturklik | ayuntamiento
    "estado": null,                                                   // aplazado | cancelado | null
    "precio":       { "es": "10 / 12 €", "eu": "10 / 12 €" },         // o null; texto tal cual
    "entradas_url": { "es": "https://…", "eu": "https://…" },         // o null
    "web_url":      { "es": "https://…", "eu": "https://…" },         // o null; página del evento en la web de origen
    "imagenes": ["https://opendata.euskadi.eus/…"],                   // solo de ese dominio
    "varios_lugares": false,                                          // programa o actividad itinerante, sin lugar único (§12)
    "lugar_deducido": false                                           // el lugar sale del título o la descripción (§12)
  }]
}
```

Con KulturKlik, la raíz añade `"fuentes": [ {KulturKlik}, {Ayuntamiento} ]`. `fuente` se mantiene mientras el frontend la necesite.
La raíz lleva también `"fecha_ayuntamiento"`: la fecha del XML municipal usado. Es la de hoy; si hoy el feed no ha respondido, la de la publicación cuyos eventos municipales se reutilizan; o `null` si no hay eventos municipales.

### 4.5 Geocodificación y mapa

- **Orden de búsqueda:**
  1. `data/lugares.json`: lugares curados, con alias por nombre o dirección en ES y EU.
  2. `data/geocache.json`.
  3. Nominatim (OpenStreetMap).
- **Semilla:** el agente crea `lugares.json` con los lugares de las fixtures (Itsasmuseum, Guggenheim, Bellas Artes, Arriaga, Kafe Antzokia, Bilborock, Euskal Museoa, Bidebarrieta, Funicular de Artxanda, Ayuntamiento, etc.). Las coordenadas se verifican una por una.
- **Política de uso de Nominatim:**
  - Como máximo 1 petición por segundo.
  - `User-Agent` identificativo del proyecto (nombre de la app y URL del repositorio), **sin datos personales**.
  - Las respuestas se guardan en caché y se versionan.
  - Se hace una consulta por dirección nueva y nunca se repite una que ya está en caché.
- **Validación:** solo se aceptan resultados dentro del recuadro de Bilbao (lat 43.21–43.30, lon -3.02–-2.87). Si no, `coords: null`.
- Las direcciones municipales vienen en formato «Muelle Sota Ramon de la 1 48011 Bilbao» y Nominatim las resuelve mal. Hay que probar primero con el CP y, si falla, dejar el lugar sin resolver para curarlo en `lugares.json`.
- **Mapa:** Leaflet (en `vendor/`) con teselas OSM y la atribución obligatoria, que también cita las dos fuentes de datos (abreviadas, porque en el modo mapa del móvil no se ve el pie). Los eventos que comparten coordenadas se agrupan en un único marcador con una lista. Los eventos sin coordenadas aparecen en la lista con la marca «Sin ubicación en el mapa».

### 4.6 Despliegue (GitHub Actions + Pages)

> **Desfasado.** El `schedule` y el paso de build de datos se quitaron el 10-12-2026, porque el Ayuntamiento devuelve 403 a GitHub Actions. Hoy `update.yml` («Publicar») solo pasa los tests y publica `site/` en cada push a `main`, y los datos se generan en un Mac con `scripts/programar-macos.sh` (§12). Lo que sigue es el diseño original.

- **`update.yml`:**
  - `schedule` dos veces al día (`30 4 * * *` y `30 10 * * *`, en UTC). Hay dos ejecuciones porque el cron de GitHub puede retrasarse y el Ayuntamiento actualiza a lo largo de la mañana.
  - También `workflow_dispatch` y `push` a `main`.
- **Pasos:** checkout → Python 3.12 → tests → build de datos → commit de `site/data/agenda.json` y `data/geocache.json` si han cambiado (autor `github-actions[bot]`) → `actions/upload-pages-artifact` (carpeta `site/`) → `actions/deploy-pages`.
- **Permisos mínimos:** `contents: write`, `pages: write`, `id-token: write`.
- El commit diario mantiene el repositorio activo. GitHub desactiva los cron de los repos públicos tras 60 días sin actividad.
- El `README.md` debe incluir una **guía paso a paso para el usuario**: crear el repo, activar Pages con la fuente «GitHub Actions», lanzar la primera ejecución y, opcionalmente, configurar un dominio propio.

---

## 5. Experiencia de usuario

### 5.1 Principios

1. **En 5 segundos sé qué puedo hacer hoy.** La vista inicial es «Hoy», ordenada por hora.
2. **Mobile-first.** Se usa con una mano y los objetivos táctiles miden al menos 44×44 px.
3. **Rápida.** La información aparece casi al instante, incluso con 4G flojo.
4. **Honesta.** Se muestra cuándo se actualizaron los datos y qué limitaciones tienen (2.1).
5. **Bilingüe de verdad.** Castellano y euskera tienen el mismo nivel. Ninguno es una traducción de segunda.

### 5.2 Navegación y vistas

- **Pestañas de tiempo:**
  - **Hoy / Gaur**
  - **Mañana / Bihar**
  - **Fin de semana / Asteburua**: el próximo sábado y domingo. Si hoy es sábado o domingo, el fin de semana en curso.
  - **Siempre disponible / Beti eskura**
- En el **móvil**, las pestañas van en una barra inferior fija. En **tablet y escritorio**, van en la cabecera.
- **Lista / Mapa:** en móvil y tablet vertical hay un conmutador. A partir de 1024 px, la vista es **dividida**: lista a la izquierda y mapa a la derecha, sincronizados (al pasar el ratón o seleccionar en uno, se resalta en el otro).
- **Agrupación en «Hoy»:**
  - Franjas «Por la mañana» (antes de 14:00), «Por la tarde» (14:00–20:00), «Por la noche» (desde 20:00) y «Todo el día / horario variable».
  - Los eventos de un solo pase cuya hora ya ha pasado van a un grupo plegado, «Ya empezados», al final.
  - Hay que evitar la palabra «mañana» suelta para la franja horaria, porque se confunde con la pestaña «Mañana».
- Los eventos de varios días que no son permanentes aparecen cada día con la etiqueta «Hasta el 30 dic».

### 5.3 Filtros y búsqueda

- **Chips** de categoría (selección múltiple), **Gratis**, **Idioma** (castellano / euskera / bilingüe) y **Distrito** (solo si hay datos).
  - En móvil: una fila de chips con desplazamiento horizontal y un botón «Filtros» que abre una hoja inferior.
  - En escritorio: una barra lateral o barra de filtros.
- **Búsqueda** de texto sobre título, lugar y descripción. No distingue mayúsculas ni acentos, se actualiza mientras se escribe (con debounce) y busca en el idioma activo y también en el otro.
- Se muestra el contador de resultados y un botón «Borrar filtros».
- **Estado en la URL** (query y hash): idioma, vista, filtros, búsqueda y evento abierto. Así cualquier vista se puede compartir y funciona el botón «atrás».

### 5.4 Tarjeta de evento

- Una franja o acento con el color de la categoría y su icono.
- La **hora destacada**, o «Horario variable» si no hay hora.
- El título, con un máximo de 3 líneas y elipsis.
- El lugar y el distrito.
- Insignias: «Gratis», idioma, «Hasta el …».
- Toda la tarjeta se puede pulsar y se maneja también con el teclado.

### 5.5 Ficha de detalle

- En móvil se abre como **hoja inferior o pantalla completa**; en escritorio, como panel lateral o diálogo. Tiene URL propia (`#/evento/<id>`).
- **Contenido:** título completo, categoría, fechas y horario (`hora_texto` íntegro), lugar y dirección, minimapa, descripción, organizador, enlaces y teléfonos.
- **Acciones:**
  - **Añadir al calendario:** genera un `.ics` en el cliente, con `TZID=Europe/Madrid`.
    - Si el evento es de un día y tiene `hora_inicio`, se crea un evento con hora. Su duración es `hora_fin` o, si no la hay, 2 h.
    - Si no, se crea un evento de día completo o de un rango de días.
    - `hora_texto` va en la descripción, y la URL de la ficha oficial también.
  - **Cómo llegar:** enlace a OpenStreetMap o Google Maps con las coordenadas o la dirección. Usa `geo:` en Android si es posible.
  - **Compartir:** Web Share API y, como alternativa, «Copiar enlace».
  - **Ficha oficial:** enlace a `ficha_url` en el idioma activo.
  - **Llamar:** `tel:` si hay teléfono.

### 5.6 Idiomas (es / eu)

- Selector visible en la cabecera: «ES | EU».
- **Elección inicial:** `?lang=`, después `localStorage`, después `navigator.languages` (si aparece `eu`, euskera) y, por defecto, `es`.
- Se actualiza `<html lang>`.
- Todos los textos de la interfaz están en `site/i18n/es.json` y `site/i18n/eu.json`. **No hay textos escritos directamente en el código.**
- Los contenidos usan el campo del idioma activo y, si falta, el del otro idioma.
- **Fechas:** no se confía solo en `Intl` para el euskera, porque algunos navegadores no traen esos datos. Se incluyen tablas propias de días y meses en euskera, con el formato natural «abenduaren 10a, osteguna».
- Las traducciones al euskera las debe revisar un hablante. El agente marca con `"_revisar": true` las que no tenga claras.

### 5.7 Estados

- **Carga:** esqueletos (skeleton) sin saltos de maquetación.
- **Vacío:** un mensaje amable y adaptado a la situación («No hay nada con estos filtros», con un botón para quitarlos; o, en Mañana o Fin de semana, la nota de 2.1).
- **Error al cargar:** si hay datos cacheados por el service worker, se muestran con un aviso.
- **Sin conexión:** aviso discreto con la fecha de los datos.
- **Datos antiguos:** si `fecha_feed` es anterior a hoy, aviso «Datos del 9 dic.». Además, los eventos con `fin < hoy` se ocultan siempre en el cliente.

### 5.8 Diseño visual

- Identidad propia, moderna y cálida, con guiños a Bilbao: ría, verde, gris piedra.
- **No se usan el escudo, el logo ni la marca del Ayuntamiento**, para no dar a entender que es una web oficial. En el pie se indica «Datos: Ayuntamiento de Bilbao — Open Data (CC BY 3.0 ES). Web no oficial».
- **Modo oscuro:** sigue `prefers-color-scheme` y tiene un conmutador manual que se recuerda.
- **Tipografía:** fuentes del sistema, o una fuente libre alojada en el propio sitio. **Nada de Google Fonts ni CDNs.**
- Se respeta `prefers-reduced-motion`.

---

## 6. Requisitos no funcionales

| Ámbito | Objetivo |
|---|---|
| Rendimiento | Lighthouse móvil ≥ 90 en Performance. JS propio < 60 KB comprimido (sin contar Leaflet). El mapa se carga de forma diferida (*lazy*). CLS < 0.1 |
| Accesibilidad | WCAG 2.2 AA. Lighthouse Accessibility ≥ 95. Se puede manejar entero con teclado, el foco es visible, los diálogos tienen roles ARIA correctos, el color nunca es el único indicador y la lista es alternativa al mapa |
| Navegadores | Las dos últimas versiones de Chrome, Firefox, Safari y Edge, más Safari iOS 16+ y Chrome Android |
| Responsive | Se prueba a 360, 768, 1024 y 1440 px de ancho, en vertical y en horizontal |
| PWA | `manifest` con iconos e instalable. El service worker guarda en caché la estructura de la app (*cache-first*) y pide `agenda.json` a la red primero (*network-first*), usando la caché como respaldo |
| Privacidad | Sin cookies, analítica ni recursos de terceros, salvo las teselas OSM, las imágenes de KulturKlik (solo de `opendata.euskadi.eus`, al abrir una ficha y con `referrerpolicy="no-referrer"`) y los enlaces que abre el usuario |
| SEO / compartir | `<title>`, `description`, Open Graph e `hreflang` es/eu |
| Seguridad | La única inserción de HTML es `descripcion_html`, ya saneado en el pipeline. Hay CSP vía `<meta>` lo más estricta posible |

---

## 7. Fases y entregables

Al terminar cada fase, el agente **para, resume lo hecho y espera el OK** antes de seguir.

1. **Pipeline de datos**
   - Mover las fixtures a `pipeline/tests/fixtures/`.
   - Implementar la normalización (apartado 3), el emparejamiento ES/EU y la salida `agenda.json`.
   - Tests con `unittest` que cubran: los dos formatos de fecha, todas las variantes de `hora` de las fixtures, el emparejamiento, el saneado de HTML con reparación de URLs, la deduplicación y los permanentes.
2. **Frontend básico:** estructura, vistas de tiempo, tarjetas, ficha de detalle, filtros y búsqueda, i18n es/eu y estado en la URL.
3. **Mapa:** `lugares.json` semilla, geocodificación con caché, vista de mapa y vista dividida en escritorio.
4. **Extras de UX:** `.ics`, compartir, cómo llegar, modo oscuro, PWA y estados vacíos, de error y sin conexión.
5. **Publicación:** workflow de Actions, guía en `README.md` para activar GitHub Pages y primera ejecución acompañada con el usuario.
6. **KulturKlik como fuente principal:** API de Open Data Euskadi para la agenda cultural, con el XML municipal como complemento. Detalle en §7.1. Rama `fase-6-kulturklik`.

### 7.1 Fase 6: KulturKlik (Open Data Euskadi)

**Objetivo:** superar la limitación de §2.1. KulturKlik publica la agenda cultural con antelación (meses), así que «Mañana», «Fin de semana» y «Próximos días» pasan a ser vistas completas. El XML del Ayuntamiento sigue aportando lo que KulturKlik no tiene: la oferta permanente y los programas municipales.

#### 7.1.1 El API

- **Documentación:** <https://opendata.euskadi.eus/api-culture/?api=culture_events>. Descriptor (Swagger 2.0): <https://opendata.euskadi.eus/contenidos/recurso_tecnico/data_apirest/es_def/adjuntos/cultural-events.json>.
- **Base:** `https://api.euskadi.eus/culture/events/v1.0`. Bilbao = provincia `48`, municipio `167`.
  - Por mes: `/events/byMonth/{AAAA}/{MM}/byMunicipality/48/167?_elements=N&_page=P`.
  - Por título: `/events?name=texto&municipalityNoraCode=167`.
  - Catálogo de tipos: `/eventType`. También existen `/events/byDate/…`, `/events/upcoming` y `/events/{id}`.
- **Licencia:** CC BY 4.0. Actualización diaria. Se cita «Kulturklik — Gobierno Vasco» en el pie, junto a la fuente municipal.
- **Paginación** (comprobado el 11-12-2026): `_elements` vale 20 por defecto y no tiene un límite documentado. Con `_elements=1000` devolvió los 405 eventos de diciembre en una sola página (2,1 MB). La respuesta trae `totalItems`, `totalPages` y `currentPage`. El pipeline pide páginas de 100 y recorre `totalPages`, para no depender de un límite que puede cambiar.
- **No hay parámetro para elegir campos.** Cada evento llega completo.
- **CORS abierto** (`Access-Control-Allow-Origin: *`). No cambia la arquitectura: el navegador solo lee `agenda.json` (§4, AGENTS regla 5).
- **Volumen en Bilbao:** 117 eventos el 11-12-2026, 405 en diciembre y 198 ya publicados para enero.

#### 7.1.2 Campos y normalización

- **Útiles:** `nameEs/Eu`, `type` (1–16) con `typeEs/Eu`, `startDate/endDate`, `openingHoursEs/Eu`, `priceEs/Eu`, `purchaseUrlEs/Eu`, `establishmentEs/Eu`, `companyEs/Eu`, `language`, `images[].imageUrl`, `sourceUrlEs/Eu`, `urlEventEs/Eu`, `online`/`urlOnlineEs`, `descriptionEs/Eu`.
- **Campos opcionales:** no todos los eventos traen todas las claves (`language`, `online` o `companyEs` pueden faltar). Una clave ausente se trata como `null`.
- **Coordenadas:** `municipalityLatitude/Longitude` (43.256963, -2.923441) son las **del municipio**. **Nunca** se usan como ubicación de un evento. El lugar se geocodifica por `establishmentEs` con `lugares.json` (ampliando alias) y, como respaldo, con Nominatim (§4.5).
- **Fechas:** llegan a medianoche UTC (`2026-12-12T00:00:00Z`). Se lee la parte `AAAA-MM-DD` como fecha local, **sin convertir de zona** (convertirla a Europe/Madrid no cambia el día, pero hacerlo al revés lo adelantaría).
- **Títulos con ruido:**
  - El prefijo «Entradas» se quita.
  - Los sufijos de fecha y lugar («(10 y 11 de diciembre - Bilbao)») se quitan.
  - Las marcas «(APLAZADO)» y «(CANCELADO)» se convierten en un campo `estado` y se muestran como aviso. En las fixtures llegan **como prefijo**, con mayúsculas variables y con su propia forma en euskera: «(APLAZADO) Entradas Álex Fernández (10 de diciembre - Bilbao)» / «(ATZERATUTA) Álex Fernández (abenduak 10 - Bilbao)», «(cancelado) CAMIN…» / «(bertan behera) CAMIN…».
- **Horarios nuevos:** «19:30 + 20:30 + 21:30», «12:30 + 17:00» y texto libre. Amplían el parseo de `hora` (§3).
- **Idioma:** el descriptor documenta `es, eu, en, fr, de, bl (bilingüe), na (ninguno)`, pero el feed trae otros códigos en mayúsculas. En diciembre de 2026: ES 115, NA 97, EU 61, sin clave 59, VI 49, EN 10, OO 6, VS 6, FR 2. **`VI`, `OO` y `VS` no están documentados.** Se publican como `idioma: null` hasta averiguar qué significan (no se mapean por intuición).
- **Tipos:** el catálogo tiene 16. Diciembre usa 13 de ellos: 5 (Presentación), 10 (Eventos/jornadas) y 14 (Actividad infantil) no aparecen. El mapeo a categorías (incluidas las nuevas `cine`, `bertsolarismo`, `fiestas` y `festival`) se decide en el paso 3.
- **Entradas paraguas** sin lugar («Programa Gaztejazz Bilbon 2026», «Programa Mendi Film Festival 2026»): se tratan como festival, no como un evento suelto.
- **Descripciones:** pueden traer iframes de YouTube y clases de Facebook. Pasan por el saneador actual (§3.5). Los iframes de YouTube se convierten en un enlace al vídeo.

#### 7.1.3 Solapamiento con el XML municipal (muestra del 11-12-2026)

- **Todos los eventos culturales con fecha del XML están en KulturKlik**, y además **separados**:
  - El jazz de la Bilbaina, en JAZZON Aretoa: Víctor de Diego (día 10), Thalatha (11) y Edu Cabello (12).
  - El teatro del Pabellón 6: Compasión, Rojo Nieve y Nork in Dark?
  - Campos Elíseos: Álex Fernández (que figura APLAZADO), Bublé Christmas Tribute y Aquí hay match.
  - También The Book of Mormon y Uhinak.
- **Los títulos no siempre coinciden:** «Bajo nieve» en el XML es «Rojo Nieve» en KulturKlik, y «Nork in dak?» es «NORK IN DARK?». Por eso se empareja primero por fecha + hora + lugar y después por el parecido del título. **Un evento agrupado del XML puede emparejar con varios de KulturKlik.**
- **Solo en el XML:** la Red de Caminantes y la oferta permanente (Gabarra Athletic, ERAIN, grúa Carola, funicular, Scape Room, ALEA, Euskararen Interpretazio Zentroa…).

#### 7.1.4 Plan por pasos

Cada paso es pequeño, va con tests, y al cerrarlo el agente **para para que el usuario lo revise**. Se empieza por el 6 y el 1.

1. **Descarga de KulturKlik** (módulo nuevo en `pipeline/`):
   - Pide el mes actual y el siguiente, con paginación.
   - Alcance: de hoy a 30 días.
   - Fixtures reales en `pipeline/tests/fixtures/`, guardadas byte a byte.
   - Cada URL se pide una sola vez por ejecución, con timeout y reintentos (§4.3).
2. **Fusión:**
   - Si un evento del XML empareja, gana KulturKlik y se añade el enlace a la ficha municipal.
   - Si no empareja, se publica tal cual.
   - El log lista los emparejados y los no emparejados.
3. **Categorías:** mapeo de los 16 tipos (nuevas: `cine`, `bertsolarismo`, `fiestas`, `festival`), con color e icono que pasen AA.
4. **Frontend:**
   - Las exposiciones salen de la línea de tiempo de «Hoy».
   - Vista «Próximos días». *(Pendiente: se deja para un PR propio, decisión del usuario del 12-12-2026.)*
   - Precio y botón de entradas.
   - Aviso de aplazado o cancelado.
   - Se reescribe la nota de «solo se publica lo de hoy» (§2.1).
   - `agenda.json` se parte en un índice ligero y fichas que se cargan bajo demanda.
5. **Imágenes:** hotlink desde `opendata.euskadi.eus`, como excepción documentada a la regla 5 de AGENTS.md. Se añade a `img-src` de la CSP y se cargan de forma diferida (`loading="lazy"`). No se muestra ninguna imagen que no venga en la fuente.
6. **Prueba de acceso desde GitHub Actions:** workflow temporal en esta rama para comprobar si los runners llegan a `api.euskadi.eus` (el Ayuntamiento los bloquea, §12).
   - **Si llegan:** Actions descarga KulturKlik a diario. `actualizar.sh` sigue trayendo el XML municipal y guarda la copia en bruto en el repo, para que Actions pueda recombinar las dos fuentes.
   - **Si no llegan:** todo se descarga desde `actualizar.sh`, como hoy.

---

## 8. Criterios de aceptación

- [ ] Con las fixtures y `--today 2026-12-10`, el pipeline produce 29 eventos sin duplicados, todos con categoría conocida y fechas `AAAA-MM-DD`.
- [ ] El evento «EUSKAL MUSEOA. Ra Asensi» **no** tiene la descripción de Gabongune, porque el error de arrastre no se reproduce.
- [ ] `Kafe Antzokia.Kontzertua` aparece como `Kafe Antzokia. Kontzertua` o sin el prefijo del lugar.
- [ ] El enlace `https://www.bilbao.eushttp://www.bilbao.net/...` sale reparado.
- [ ] Los eventos de 2026-01-01 a 2026-12-31 aparecen en «Siempre disponible» y no en «Hoy».
- [ ] Al cambiar a EU, la interfaz, las categorías, las leyendas y los títulos que tienen versión EU se muestran en euskera.
- [ ] «Mañana» muestra solo los eventos que siguen activos el 11-12 y enseña la nota explicativa. (Criterio de antes de la fase 6, solo con el XML. Con KulturKlik, «Mañana» muestra la agenda completa del día siguiente.)
- [ ] Todos los eventos con dirección postal válida en las fixtures salen en el mapa. Los que no tienen ubicación están marcados.
- [ ] El `.ics` de un concierto a las 21:00 se importa correctamente en Google Calendar y en Apple Calendar.
- [ ] Lighthouse móvil: Performance ≥ 90, Accessibility ≥ 95, Best Practices ≥ 95, SEO ≥ 90.
- [ ] La web funciona sin conexión tras la primera visita.
- [ ] El workflow se ejecuta de principio a fin en GitHub y publica en Pages. Si el feed ES falla, la web anterior sigue en pie.

---

## 9. Riesgos conocidos

| Riesgo | Mitigación |
|---|---|
| El Ayuntamiento cambia el formato | Parseo tolerante, tests con fixtures, el job falla sin publicar y se avisa en el log |
| Feed vacío un día | No se sobrescribe y se mantiene el último `agenda.json` bueno |
| Mañana y Fin de semana se quedan escasos | Resuelto con KulturKlik (fase 6). Queda una nota breve para las actividades municipales que se publican el mismo día (2.1) |
| Nominatim no resuelve las direcciones municipales | `lugares.json` curado y lista de lugares sin resolver en el log |
| GitHub desactiva el cron | El commit diario mantiene la actividad. En el README se explica cómo reactivarlo |

---

## 10. Ideas para más adelante (no implementar ahora)

- Favoritos guardados en `localStorage`.
- Filtro «cerca de mí» con la geolocalización del navegador.
- Separar automáticamente los títulos que agrupan varios eventos («… / …»).

---

## 11. Glosario

- **Feed:** cada uno de los ficheros XML o JSON que publica el Ayuntamiento. Por extensión, también las páginas del API de KulturKlik.
- **Permanente:** evento que dura más de 30 días.
- **Fixture:** fichero de muestra real que se usa en los tests.

---

## 12. Registro de decisiones

| Fecha | Decisión |
|---|---|
| 2026-12-10 | Fuente principal: XML ES. Textos EU: XML EU. JSON solo para los títulos, por su error de arrastre |
| 2026-12-10 | Web estática en GitHub Pages con actualización por GitHub Actions. Netlify descartado por el límite de créditos |
| 2026-12-10 | Interfaz bilingüe es/eu |
| 2026-12-10 | Sección «Siempre disponible» para eventos de más de 30 días |
| 2026-12-10 | Vistas Hoy / Mañana / Fin de semana, con nota sobre la limitación del feed |
| 2026-12-10 | Mapa con Leaflet + OSM. Geocodificación con `lugares.json` curado, caché y Nominatim |
| 2026-12-10 | Sin histórico |
| 2026-12-10 | Fase 1: se añade el JSON EU como cuarta fuente opcional. Sus ids coinciden con los del XML EU y recupera los espacios de los títulos en euskera |
| 2026-12-10 | Fase 1: las observaciones del XML vienen sin HTML. Se usa el HTML del JSON solo si su texto coincide exactamente con el del XML. Si no, se usa el texto del XML dividido en párrafos |
| 2026-12-10 | Fase 1: `enlaces` pasa a ser bilingüe `{es, eu}`, porque las URLs cambian según el idioma |
| 2026-12-10 | Fase 1: nuevo campo `horas_dia` para horarios distintos según el día («Día 10, 20:30. Día 11, 19:30/20:30») |
| 2026-12-10 | Fase 1: el pipeline descarta los eventos terminados (`fin < hoy`) y ordena la salida por (permanente, hora, título) para que los cambios diarios se lean bien en git |
| 2026-12-10 | Fase 2: parámetro de depuración `?ahora=AAAA-MM-DD[THH:MM]` para fijar la fecha y la hora del cliente (pruebas con fixtures). No aparece en la interfaz |
| 2026-12-10 | Fase 2: las traducciones dudosas se escriben en i18n como `{ "texto": "…", "_revisar": true }`; el resto, como texto plano |
| 2026-12-10 | Fase 2: «Ya empezados» = eventos con horas exactas (`HH:MM`, `horas_dia` o rango) cuyo último pase, o `hora_fin`, ya ha pasado. Los horarios descriptivos no se pliegan |
| 2026-12-10 | Fase 2: «Fin de semana» se agrupa por día (un evento de sábado y domingo sale en los dos; el contador cuenta eventos únicos). «Siempre disponible» se agrupa por categoría |
| 2026-12-10 | Fase 2: las pestañas y la ficha añaden una entrada al historial; los filtros y la búsqueda la sustituyen, para que «atrás» no recorra cada tecla |
| 2026-12-10 | Fase 2: los chips de categoría muestran cuántos eventos quedan con el resto de filtros. En la fila rápida del móvil se ocultan las categorías sin eventos |
| 2026-12-10 | Fase 2: el modo oscuro automático (`prefers-color-scheme`) ya funciona; el conmutador manual queda para la fase 4. La ficha ya enlaza a la ficha oficial, al programa y a los teléfonos; `.ics`, compartir y cómo llegar, en la fase 4 |
| 2026-12-10 | Fase 3: Leaflet 1.9.4 (la última estable; la 2.0 sigue en beta), copiado sin modificar en `site/vendor/leaflet/` y guardado byte a byte (`-text` en `.gitattributes`). Se carga solo al mostrar un mapa |
| 2026-12-10 | Fase 3: `lugares.json` guarda por lugar `alias`, `coords`, `distrito` y `osm` (el elemento de OSM con el que se verificó). `coords: null` = pendiente de curar: no se consulta a Nominatim. Sin verificar quedan Jazzon Aretoa, Hika Ateneo, ALEA Elkartea y la parroquia Birjinetxe de Txurdinaga |
| 2026-12-10 | Fase 3: Nominatim, como máximo 30 peticiones por ejecución. Se prueba la dirección con CP y, si falla, una variante con las partículas recolocadas («Muelle Merced de la 1» → «Muelle de la Merced 1»). Se exige el mismo CP. Las consultas fallidas también se cachean |
| 2026-12-10 | Fase 3: el mapa muestra lo mismo que la lista. Los permanentes se añaden con la casilla «Incluir lo que está siempre disponible» (`perm=1`). En móvil y tablet, `modo=mapa` cambia la lista por el mapa |
| 2026-12-10 | Fase 3: de 1024 a 1439 px, lista y mapa con los filtros en la fila de chips. A partir de 1440 px, también la barra lateral de filtros |
| 2026-12-10 | Fase 3: la atribución del mapa cita también la fuente de los datos, porque en el modo mapa del móvil no se ve el pie. En modo oscuro, las teselas se oscurecen con un filtro CSS. El minimapa de la ficha es decorativo (`aria-hidden`): la dirección ya va en texto |
| 2026-12-10 | Fase 4: el `.ics` incluye la definición VTIMEZONE de Europe/Madrid y `GEO` si hay coordenadas. Los eventos de varios días se exportan como rango de días completos (DTEND exclusivo) |
| 2026-12-10 | Fase 4: «Cómo llegar» abre Google Maps en modo ruta con las coordenadas o, si no las hay, con la dirección postal. En Android usa `geo:`. Sin coordenadas ni dirección, el botón no aparece (no se busca por el nombre del lugar) |
| 2026-12-10 | Fase 4: «Compartir» comparte `?lang=xx#/evento/<id>`, sin los filtros. Sin Web Share, copia el enlace y avisa con un mensaje breve |
| 2026-12-10 | Fase 4: el conmutador de tema (botón de la luna) alterna entre claro y oscuro y se guarda en `localStorage`. Hasta que se pulsa, se sigue el sistema. Se aplica con `js/theme-init.js` en `<head>`, porque la CSP no permite scripts en línea |
| 2026-12-10 | Fase 4: el service worker sirve la estructura de la app desde la caché y la revalida en segundo plano (un despliegue se ve en la visita siguiente). `agenda.json` va primero a la red y, si falla, sale de la caché marcado con `X-Agenda-Origen: cache`. Las teselas no pasan por el SW. Al cambiar la lista de ficheros hay que subir `VERSION` en `sw.js` |
| 2026-12-10 | Fase 4: iconos de la PWA (192, 512, maskable y apple-touch) generados a partir del favicon SVG |
| 2026-12-10 | Fase 5: si el feed ES falla, el workflow publica igualmente `site/` con los últimos datos buenos (así un push de código a `main` no se queda sin desplegar) y marca la ejecución en rojo con un job final `check-data` |
| 2026-12-10 | Fase 5: la URL pública (`https://debilbao.github.io/bilbao-agenda/`) está fija en `index.html` para los `hreflang` absolutos y Open Graph. Con dominio propio hay que cambiarla allí |
| 2026-12-10 | Fase 5: actions oficiales en su versión mayor actual (checkout v7, setup-python v7, configure-pages v6, upload-pages-artifact v5, deploy-pages v5) |
| 2026-12-10 | Publicación: el servidor del Ayuntamiento devuelve 403 a GitHub Actions en todo el dominio, con cualquier User-Agent (cortafuegos F5 Distributed Cloud). No se intenta saltar el bloqueo. Hasta que se resuelva, **actualización manual** con `scripts/actualizar.sh` desde un ordenador: si `fecha_feed` ya es hoy no hace nada; si no, regenera, hace commit y push a `main`. El workflow pasa a solo tests y publicación (sin cron). La versión programada queda en el commit `15a0991` |
| 2026-12-10 | Descartado un botón de actualización en la propia web: el feed no tiene CORS, un proxy sería un tercero en tiempo de ejecución, y escribir en el repo exigiría publicar un token de GitHub |
| 2026-12-10 | Estilo «botxero», validado con un boceto: rojo La Salve `#C0141B` como color principal (oscuro `#FF7A70`), fondo gris neutro, rojo oscuro `#8F0F14` para títulos de sección y «gratis»; sin verde dominante para no evocar la ikurriña. Música pasa a frambuesa `#AD1457` para no confundirse con la marca |
| 2026-12-10 | Tipografía de títulos Big Shoulders Display 800 (OFL), subconjunto latino woff2 de 14 KB alojado en `site/fonts/`: marca, títulos de sección y horas de las tarjetas. El texto corrido sigue con las fuentes del sistema |
| 2026-12-10 | Logo: el botxo (montes asimétricos y la ría cruzando abajo) dentro de un círculo. La versión con puente y ría horizontal se descartó porque en rojo parecía una cara. Lema «Qué hacer hoy en el botxo» / «Zer egin gaur botxoan» (a revisar), solo en escritorio |
| 2026-12-10 | Skyline de la ría (Carola, Euskalduna, Guggenheim, La Salve, Zubizuri, funicular, Arriaga), dibujo propio en el sprite: en el pie desde tablet; en el móvil, fondo muy tenue de la cabecera. Los textos con humor bilbaíno quedan pendientes de decidir |
| 2026-12-10 | El repositorio pasa de `bilbao-agenda-claude` a `bilbao-agenda`: la web se publica en `https://debilbao.github.io/bilbao-agenda/`. Actualizados `index.html` (hreflang y Open Graph), el `User-Agent` del pipeline, `actualizar.sh` y el README |
| 2026-12-10 | Licencia MIT (a nombre de DeBilbao) para el código y los dibujos propios. No cubre los datos del Ayuntamiento (CC BY 3.0 ES), ni Leaflet (BSD-2) ni la tipografía (OFL), como se indica en `LICENSE` |
| 2026-12-11 | Fase 6: KulturKlik (API de Open Data Euskadi, CC BY 4.0) pasa a ser la fuente principal de la agenda. El XML municipal queda como complemento (permanentes y programas municipales). Plan en §7.1 |
| 2026-12-11 | Fase 6: las coordenadas de KulturKlik son las del municipio y no se usan nunca como ubicación. Los lugares se geocodifican por `establishmentEs` con `lugares.json` y Nominatim |
| 2026-12-11 | Fase 6: las fechas de KulturKlik (`…T00:00:00Z`) se leen como fecha local, sin convertir de zona |
| 2026-12-11 | Fase 6: «(APLAZADO)» y «(CANCELADO)» se quitan del título y pasan a un campo `estado` que la interfaz muestra como aviso |
| 2026-12-11 | Fase 6: fusión con el XML. Se empareja por fecha + hora + lugar y después por el parecido del título. Si empareja, gana KulturKlik y se añade el enlace a la ficha municipal. Un evento agrupado del XML puede emparejar con varios de KulturKlik |
| 2026-12-11 | Fase 6: se descarga el mes actual y el siguiente, en páginas de 100 recorriendo `totalPages`, y se publica de hoy a 30 días. No se observó límite de `_elements` (con 1000 llegaron los 405 eventos de diciembre), pero no se depende de ello |
| 2026-12-11 | Fase 6: los códigos de idioma `VI`, `OO` y `VS` no están documentados en el descriptor. Se publican como `idioma: null` hasta verificarlos |
| 2026-12-11 | Fase 6: imágenes con hotlink desde `opendata.euskadi.eus` como excepción documentada a «nada de terceros en tiempo de ejecución» (CSP `img-src`, carga diferida). AGENTS.md regla 5 se actualizará en el paso 5 |
| 2026-12-11 | Fase 6: workflow temporal para comprobar si GitHub Actions llega a `api.euskadi.eus`. Si llega, Actions descarga KulturKlik a diario y `actualizar.sh` aporta el XML municipal en bruto para recombinar |
| 2026-12-11 | Fase 6, paso 6: GitHub Actions **sí llega** a `api.euskadi.eus` y a `opendata.euskadi.eus` (HTTP 200); el feed municipal sigue dando 403 como control. Se aplica la variante «si llega» de §7.1.4 |
| 2026-12-11 | Fase 6, paso 1: módulo `pipeline/kulturklik.py`. Un fallo en cualquier página aborta la descarga completa (no hay agenda a medias); si `totalItems` no cuadra con lo recibido, solo se avisa. Más de 50 páginas por mes se rechaza. Los eventos que cruzan de mes se deduplican por `id`. Con `--out-dir` guarda las páginas en bruto (`kulturklik-AAAA-MM-pN.json`) con escritura atómica |
| 2026-12-11 | Fase 6, paso 1: fixtures reales del 11-12-2026 en `pipeline/tests/fixtures/kulturklik/` (diciembre 5 páginas, enero 2; 3,2 MB). Con hoy = 11-12: 603 descargados, 68 repetidos entre meses, 190 fuera de ventana, 345 publicables |
| 2026-12-11 | Fase 6, paso 2: si KulturKlik falla, no se publica (código 1) y la web sigue con los últimos datos buenos. Publicar solo el XML dejaría la agenda en una veintena de eventos. Qué hacer si falla el XML y KulturKlik no se decide en el paso 6 |
| 2026-12-11 | Fase 6, paso 2: reglas de emparejamiento. El evento de KulturKlik debe empezar dentro de las fechas del XML (un día de margen antes del inicio y después del fin, nunca pasado el último día). Lugar distinto = no empareja. Se acepta con título ≥ 0,6 y mismo lugar; con título ≥ 0,85 sin lugar (si el título es una sola palabra, además la misma hora); o, como emparejamiento débil marcado ⚠️ en el log, con mismo lugar, mismo día y misma hora aunque el título no se parezca («Etzakit» / «Etzatik»). Si el XML no trae lugar, se toma el de sus parejas ya confirmadas (teatro del Pabellón 6). Se ignoran palabras genéricas (concierto, taller, presentación, libro, Navidad…) |
| 2026-12-11 | Fase 6, paso 2: al emparejar, el evento de KulturKlik recibe la `ficha_url` municipal y, si le faltan, la dirección, el lugar y el distrito del XML (son datos del mismo evento). El evento del XML deja de publicarse |
| 2026-12-11 | Fase 6, paso 2: tipos de KulturKlik mapeados de forma provisional a las categorías actuales (Concierto → música, Teatro y Danza → teatro-danza, etc.; Cine, Bertsolarismo, Feria, Concurso, Festival, Otro y Fiestas → otros) hasta el paso 3 |
| 2026-12-11 | Fase 6, paso 2: los títulos de KulturKlik solo se limpian (estado, «Entradas», sufijo de fecha o de lugar entre paréntesis); no pasan por `clean_title`, que separaría «"…?"». Los idiomas VI, OO y VS se publican como null |
| 2026-12-11 | Fase 6, paso 2: con las fixtures (hoy = 10-12), 12 eventos del XML emparejan con 19 de KulturKlik (2 débiles: Etzatik y la presentación de Bidebarrieta), 17 del XML se publican tal cual y salen 372 eventos. `agenda.json` pasa de 26 KB a 1,96 MB (437 KB con gzip): no se publica hasta partirlo (paso 4). Solo 68 eventos tienen coordenadas: hay que ampliar los alias de `lugares.json` con los lugares de KulturKlik |
| 2026-12-11 | Fase 6, paso 3: mapeo de los 16 tipos de KulturKlik (tabla en §3.4). Feria, Concurso y Otro van a `otros`: la feria de publicaciones BALA no es una fiesta. Las entradas que empiezan por «Programa» / «Egitaraua» y no traen lugar son `festival`, salvo las de tipo Fiestas (Santo Tomás). Con las fixtures, `otros` baja de 75 a 38 eventos |
| 2026-12-11 | Fase 6, paso 3: colores nuevos, con el mismo tono en claro / oscuro: cine sepia `#6b3724` / `#cf9681`, bertsolarismo oliva `#4e6024` / `#d5e3b5`, fiestas dorado `#7b730a` / `#f2e85f`, festival ciruela `#60245a` / `#f25fe3`. Elegidos para maximizar la diferencia con los existentes (ΔE mínimo de la paleta: 24 en claro, 25 en oscuro, igual que antes). Iconos de dibujo propio: película, bocadillo con versos, banderines y carpa |
| 2026-12-11 | Fase 6, paso 3: `test_categories.py` comprueba que cada categoría del pipeline tiene chip, color en los tres bloques del CSS, icono y texto es/eu, y que todos los colores pasan AA: 4,5:1 sobre la tarjeta (texto de categoría, número del marcador) y 3:1 sobre el chip activo (icono y ✓). La validación de `agenda.json` rechaza categorías desconocidas |
| 2026-12-11 | Fase 6, paso 4 (1.ª tanda): `agenda.json` se parte en índice + una ficha por evento (`site/data/eventos/<id>.json`), elegido por el usuario frente a un único fichero de detalles o 16 trozos. Con las fixtures: índice de 246 KB (27 KB con gzip, como el `agenda.json` actual) y fichas de 4,5 KB de media (la mayor, el programa de Navidad, 100 KB). Formato versión 2 |
| 2026-12-11 | Fase 6, paso 4: la búsqueda mira el título, el lugar, la dirección, el organizador y el distrito, en las dos lenguas; ya no las descripciones, que están en las fichas (decisión del usuario). Por eso `organiza` se queda en el índice |
| 2026-12-11 | Fase 6, paso 4: la ficha se pinta en dos tiempos: al abrirla, con los datos del índice; al llegar `eventos/<id>.json`, se rellena la zona `.detail__more` (acciones, descripción, organizador, enlaces) y se devuelve el foco al botón donde estaba. Si falla, aviso con «Reintentar». Si el índice trae las fichas dentro (formato 1, quizá guardado sin conexión), se usan sin descargar |
| 2026-12-11 | Fase 6, paso 4: el service worker (`VERSION` v3) trata las fichas como `agenda.json` (primero la red; sin conexión, la copia guardada). Sin conexión solo se ven las fichas ya abiertas. Al llegar un índice nuevo borra de la caché las fichas de eventos que ya no están. `actualizar.sh` añade `site/data` entero con `git add -A` (fichas nuevas y borradas) |
| 2026-12-11 | `lugares.json` crece con los lugares de KulturKlik: 41 lugares nuevos y alias para Kafe Antzokia, Santana 27 e Itsasmuseum, con las coordenadas que da OpenStreetMap (Nominatim, buscando el nombre del lugar dentro de Bilbao; elemento OSM y dirección en cada entrada). Solo se han añadido los que coinciden sin duda; los que tienen un resultado dudoso o ninguno se quedan sin coordenadas hasta revisarlos a mano. El distrito de Irala es «Rekalde» (no aparecía hasta ahora en el feed) |
| 2026-12-11 | Feed municipal caído (503 durante horas el 11-12) y KulturKlik bien: se publica igualmente, decisión del usuario. Se usan KulturKlik y los eventos municipales de la última publicación, quitando los terminados, y los eventos de KulturKlik conservan la ficha, el lugar y el distrito que les había añadido el XML. Si esa publicación tiene más de 7 días, o no existe, se publica solo KulturKlik. Si falla KulturKlik, no se publica nada, como antes. La raíz guarda `fecha_ayuntamiento`. `actualizar.sh` vuelve a intentarlo, aunque ya se haya publicado hoy, si los datos municipales no son de hoy. Sustituye a la regla del paso 2 de que sin XML no se publica |
| 2026-12-12 | Barra de filtros entre 1024 y 1439 px (con mapa y sin panel lateral): el buscador y los chips van en una sola fila, fija bajo la cabecera, que ocupa lista y mapa (ancho con `100cqw` sobre `.layout`). `app.js` mide las alturas reales de la cabecera y de la barra (`--topbar-h`, `--filterbar-h`) con `ResizeObserver`; el mapa y los títulos de sección se pegan debajo. En el móvil y desde 1440 px la disposición no cambia |
| 2026-12-12 | Orden de la fila de chips, por utilidad y en todos los anchos (móvil, tablet y la barra de 1024–1439 px): Gratis, Música, Teatro y danza, Cine, Exposiciones, Infantiles, Festivales, Fiestas, Cursos y talleres, Conferencias, Bertsolarismo, Programas, Otros (`QUICK_ORDER` en `filters.js`). Se pinta en el DOM en ese orden, no con `order` del CSS, para que el tabulador siga el orden visual. El panel completo sigue el orden de `CATEGORIES`. Desde 1440 px la fila no se ve (los filtros están en el panel lateral) |
| 2026-12-12 | La fila de chips se arrastra con el ratón (`js/dragscroll.js`): a partir de 6 px de movimiento es un arrastre y el clic al soltar se anula; por debajo, es un clic normal. La rueda vertical la desplaza en horizontal y, al llegar al final, deja desplazar la página. En táctil y con el trackpad en horizontal, desplazamiento nativo. Degradado solo en el lado por el que queda contenido. Solo entre 1024 y 1439 px. `sw.js` pasa a `VERSION` v4 por el fichero nuevo |
| 2026-12-12 | Actualización programada en un Mac siempre encendido: `scripts/programar-macos.sh` instala un LaunchAgent (`io.github.debilbao.bilbao-agenda`) que ejecuta `actualizar.sh` a las 7:30, 10:30 y 13:30. Las de las 7:30 y las 10:30 van sin `--forzar` (la segunda es un reintento) y la de las 13:30 con `--forzar`, para recoger los eventos que el Ayuntamiento añade por la mañana (decisión del usuario). Como launchd no admite argumentos distintos por hora, hay un solo LaunchAgent y el envoltorio `--ejecutar` añade `--forzar` desde las 13:30 (hora del Mac). Así, una pasada atrasada por el reposo o un `--probar` después de esa hora también fuerzan. Se ejecuta desde un clon dedicado fuera de las carpetas protegidas por macOS (se recomienda `~/Servicios/bilbao-agenda`), en `main` y con identidad de git local. Antes de instalar, comprueba con `git push --dry-run` que el push funciona sin terminal y con el `PATH` de la tarea. Opciones `--probar` (la lanza con `launchctl kickstart` y enseña el registro) y `--quitar`. Registro en `~/Library/Logs/bilbao-agenda.log`, recortado a 5000 líneas |
| 2026-12-12 | Se borra el workflow temporal «Diagnóstico KulturKlik» (`.github/workflows/diagnostico-kulturklik.yml`), que debía quitarse al cerrar la fase 6. Ya cumplió su función: comprobó en el paso 6 que GitHub Actions llega a `api.euskadi.eus` (§12, 11-12-2026). Queda solo el workflow «Publicar» (`update.yml`) |
| 2026-12-12 | `lugares.json` suma 12 lugares. Seis, verificados en OSM (Nominatim): Hika Ateneo (antes pendiente, ahora con el alias «Hika Ateneo (Bilbao)»), La Esperanza / Zazpikale, El Arenal, Centro Municipal de Santutxu, Centro Municipal de Abando (Barrainkua) y el Institut français de Bilbao (este, para deducir lugares). Otros seis, de GeoBilbao (fila siguiente): Bibliotecas de Begoña, Otxarkoaga y Zurbaranbarri y Centros Municipales de Rekalde, San Francisco y Castaños. Se quedan fuera, por no estar en ninguna de las dos fuentes o tener un resultado dudoso: Plaza Santiago (en OSM solo está la catedral, y hay otra «Santiago plaza» en Atxuri), Salón Indautxu, Galería Marra, Sala Ondare, Museo del Nacionalismo Vasco, SC Gallery y Sala URIBITARTE40. Campo opcional `nombre_eu`, que se usa cuando el lugar se deduce del texto |
| 2026-12-12 | **GeoBilbao** (geoportal del Ayuntamiento) como fuente de coordenadas de equipamientos municipales. Sus capas se sirven por WMS y por **WFS** desde `https://www.geobilbao.eus/geobilbao/Main?gsservice=ls&gsrequest=WFS&idservice=BilbaoTik_Geobilbao&service=WFS` (WFS 2.0; `GetFeature` admite `outputFormat=application/json` y `srsName=EPSG:4326`, con lon/lat). Capas usadas: `Bibliotecas` (Turismo y Ocio → Cultura → Bibliotecas; polígonos de los edificios: se toma el centroide; atributos `ID`, `NOMBRE_ES`, `DIRECCION`, `CODIGO_POSTAL`) y `CentrosCivicos` (Servicios para la ciudadanía → Centros municipales; puntos; atributos `Id`, `Nombre`). El árbol de capas está en `https://www.geobilbao.eus/geobilbao/api/maps/GEOBILBAO_Map?type=layers`. En `lugares.json`, estos lugares llevan `"fuente": "geobilbao"`, `capa` e `id_geobilbao` en vez de `osm`. Como comprobación, los Centros Municipales de Santutxu y Abando, añadidos desde OSM, quedan a 14 m y 7 m de sus puntos de GeoBilbao. Se usará en la fase 7 |
| 2026-12-12 | «Varios lugares» / «Hainbat leku» (`varios_lugares: true`). Solo para eventos sin lugar ni dirección: cualquier evento de categoría festival (decisión del usuario: con la regla tal cual, FAKA también entra); los desfiles, recorridos y kalejiras («Desfile Olentzero y Mari Domingi … (recorrido y recepción)»); y los programas municipales (categoría `programas`), como la Red de Caminantes. Las rutas no: cada entrada de la Ruta de los Belenes es una parada con su propio lugar. No es un fallo de los datos: la tarjeta y la ficha lo dicen con el icono de ruta, y no cuentan en el aviso «N eventos no tienen ubicación en el mapa» |
| 2026-12-12 | Lugar deducido (`lugar_deducido: true`): a un evento de KulturKlik sin `establishmentEs` (y sin lugar aportado por el XML) se le asigna el lugar de `lugares.json` que nombren su título o su descripción, en ES o EU, como palabras completas y con los alias, si nombran **exactamente uno**. Con varios o ninguno se queda sin lugar. Si un alias está dentro de otro más largo, solo cuenta el largo. No se deduce en los eventos de varios lugares ni en los desfiles, recorridos y rutas, cuyo texto nombra sitios de paso (el desfile de Olentzero habría caído en el Teatro Arriaga). Los lugares con `"deducir": false` (el Ayuntamiento, que sale como organizador, y El Arenal, que sale como referencia: «la iglesia de San Nicolás, en el Arenal») cuentan para ver si hay varios, pero nunca se eligen. El lugar deducido no se guarda como dato del XML para el respaldo de feed caído. El log lista cada deducción |
| 2026-12-12 | Con los datos reales del 12-12 (61 eventos hoy), los eventos de hoy sin ubicación bajan de 21 a 7. Hay 6 de «Varios lugares» (Red de Caminantes; programas de Mendi Film Festival y Zinetika; Zinetxiki; entrada general de Conciertos Corales; FAKA) y 2 con lugar deducido (sesión Zinekin → Institut français; Peiremans+ → Kafe Antzokia). El resto se resuelve con los lugares nuevos y con datos que KulturKlik ha completado a lo largo del día. Quedan sin ubicación «Plot Twist», dos Candlelight y CVCEPHOTO (sin lugar ni mención), «ZARANDEO» (Galería Marra, sin verificar), Mentalismo (Sala Kontainer) y un concierto coral (parroquia de Otxarkoaga), estos dos últimos con lugares que aún no están en `lugares.json` |
| 2026-12-12 | `lugares.json` suma tres lugares confirmados por el usuario, que conoce la zona (campo `confirmado_por: "usuario"`), con los alias exactos del feed y coordenadas de OSM (Nominatim). **Galería Marra** = Marra Gunea, calle Labayru 19 (`node/13828457375`, coincide con el portal 19). **Sala Kontainer**, calle Jon Arrospide 11, 1.º: la dirección no da un punto claro (el edificio industrial con ese número mide unos 140 × 62 m y el nodo del portal 11 queda unos 50 m fuera de él); el usuario eligió el centro del edificio (`way/112166173`). **Parroquia de los Santos Justo y Pastor** (Otxarkoaga): la iglesia de OSM (`way/298482555`) lleva la dirección Zizeruena 2; la plaza Kepa Enbeita «Urretxindorra» 1, que da el usuario, está al lado (unos 40 m). Con los datos de las 10:50, los eventos de hoy sin ubicación quedan en 5 de 59, los cinco sin lugar en KulturKlik ni ninguno nombrado en el texto. Los eventos de Kontainer y de la parroquia de las 10:36 ya no están en el feed de las 10:50, así que hoy solo se nota el de la Galería Marra |
| 2026-12-12 | Créditos de las dos fuentes en la web. **Pie:** «Datos: Ayuntamiento de Bilbao — Open Data (CC BY 3.0 ES) · KulturKlik — Gobierno Vasco (CC BY 4.0)», con enlace a cada catálogo (KulturKlik: `https://opendata.euskadi.eus/catalogo/-/kulturklik-agenda-cultural/`) y a cada licencia. Los enlaces de licencia no se parten (`white-space: nowrap`). **Aviso:** «Web no oficial, sin relación con el Ayuntamiento de Bilbao ni con el Gobierno Vasco». **Mapa:** OSM completo y las dos fuentes abreviadas («Ayto. de Bilbao» / «Bilboko Udala», «KulturKlik») con su licencia; la atribución sigue citando los datos porque el pie no se ve en el modo mapa del móvil. A 390 px ocupa dos líneas (33 px, el 7 % del mapa) con letra de 11 px, y las licencias usan espacios no separables para no partirse; a 1280 px, una línea |
| 2026-12-12 | La atribución del mapa usaba el fondo blanco de `leaflet.css` en modo oscuro, con el texto claro del tema: casi no se leía. El selector propio sube de especificidad (`.leaflet-container .leaflet-control-attribution.leaflet-control`) y los enlaces usan `--primary` |
| 2026-12-12 | `app.description` (meta, `manifest.webmanifest`) cita las dos fuentes: «… Datos abiertos de KulturKlik (Gobierno Vasco) y del Ayuntamiento de Bilbao. Web no oficial.» El manifest lleva el texto en castellano, como su `lang` |
| 2026-12-12 | Nota de «Mañana» y «Fin de semana» (`note.limited`): ya no dice que solo se conoce lo de hoy, porque KulturKlik trae 30 días. Pasa a ser una nota discreta (`note--plain`, sin icono ni enlace a «Siempre disponible»): «Aquí está todo lo anunciado hasta hoy. Algunas actividades del Ayuntamiento se publican el mismo día, así que puede haber alguna más.» Se quitan `note.goSiempre` y sus estilos. `sw.js` pasa a `VERSION` v5 |
| 2026-12-12 | README reescrito para las dos fuentes: captura en `docs/captura.png` (fuera de `site/`, 1600 px y paleta de 160 colores: 395 KB), una subsección por fuente, fusión, origen de las coordenadas (OSM, GeoBilbao y lugares confirmados por el usuario) y actualización automática en el Mac. El precio, las entradas, las imágenes y los avisos de aplazado o cancelado figuran como «en camino»: el pipeline los descarga, pero la web aún no los muestra (§7.1.4, pasos 4 y 5) |
| 2026-12-12 | Cierre de la fase 6 (paso 4, 2.ª tanda, y paso 5). «Próximos días» se deja para otro PR (decisión del usuario: una pestaña más cambia la navegación del móvil y merece su propio diseño) |
| 2026-12-12 | **Precio.** En la ficha, fila «Precio» con el texto tal cual (desde el índice, sin esperar a la ficha). En la tarjeta, etiqueta solo si es un importe breve en euros (hasta 14 caracteres, con cifra y «€»: «15 €», «15 / 18 €») y el evento no es gratis, porque «Gratis» ya tiene su etiqueta; «Consultar», «Tarifas del museo» o las tarifas largas solo se ven en la ficha. La etiqueta lleva «Precio:» oculto para lectores de pantalla |
| 2026-12-12 | **Entradas.** Botón «Comprar entradas» / «Erosi sarrerak», el primero de las acciones de la ficha y con el estilo principal (el de «Añadir al calendario» pasa a secundario cuando hay entradas). Usa `entradas_url` de la lengua de la interfaz y, si falta, la otra. Un evento cancelado no muestra el botón |
| 2026-12-12 | **Aplazado / Cancelado.** Etiqueta en la tarjeta y en la ficha, la primera de la fila y con texto (no solo color): aplazado en los colores de aviso (`--warn-*`), cancelado en rojo lleno. La ficha añade un aviso bajo el título: «Evento aplazado. Consulta la nueva fecha en la web del organizador.» / «Evento cancelado.» Icono nuevo `i-alert` (dibujo propio) |
| 2026-12-12 | **Imágenes (paso 5).** La ficha muestra la primera imagen de `imagenes` que empiece por `https://opendata.euskadi.eus/`, tras las acciones y antes de la descripción, entera (`object-fit: contain`, alto máximo 24rem). `loading="lazy"`, `decoding="async"` y `referrerpolicy="no-referrer"`. Texto alternativo «Imagen del evento «título»», porque KulturKlik no da descripción de la imagen. Si no carga, se quita la figura entera. La CSP añade `https://opendata.euskadi.eus` a `img-src`; el service worker no la cachea (solo atiende su propio origen). AGENTS.md regla 5 recoge la excepción |
| 2026-12-12 | **Exposiciones en «Hoy».** Salen de las franjas y van en su propia sección, «Exposiciones» / «Erakusketak», tras las franjas y antes de «Ya empezados», ordenadas por fecha de fin (decisión del usuario). En «Mañana» y «Fin de semana» no cambia nada |
| 2026-12-12 | La ficha escribía «null» como texto cuando faltaban la descripción, el organizador o los enlaces (`Element.append` convierte `null` en texto). Ya pasaba antes; ahora se filtran las partes vacías. `sw.js` pasa a `VERSION` v6. `build_data.py --help` describe el comportamiento actual cuando falla el feed municipal. En `eu.json`, `note.limited` dice «baliteke beste batzuk egotea» y pierden la marca `_revisar` esa clave, `app.description` y `footer.unofficial` (revisadas por el usuario) |
| 2026-12-12 | Nueva captura del README (`docs/captura.png`, de las 11:31): 1600 × 725 px y paleta de 256 colores, 310 KB. Mismo contenido (lista de hoy, barra de filtros y mapa), así que el texto alternativo no cambia |
