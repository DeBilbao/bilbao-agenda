// Mapa con Leaflet (SPECS §4.5). Se carga de forma diferida: solo cuando se
// muestra el mapa o una ficha con coordenadas.

import { h, icon } from './dom.js';
import { t, pick, plural } from './i18n.js';

const LEAFLET_JS = 'vendor/leaflet/leaflet.js';
const LEAFLET_CSS = 'vendor/leaflet/leaflet.css';
const TILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const BILBAO = [43.2603, -2.9334];

let leafletPromise = null;

function loadLeaflet() {
  if (!leafletPromise) {
    leafletPromise = new Promise((resolve, reject) => {
      const css = document.createElement('link');
      css.rel = 'stylesheet';
      css.href = LEAFLET_CSS;
      document.head.append(css);
      const script = document.createElement('script');
      script.src = LEAFLET_JS;
      script.onload = () => resolve(window.L);
      script.onerror = () => {
        leafletPromise = null;
        reject(new Error('No se ha podido cargar Leaflet'));
      };
      document.head.append(script);
    });
  }
  return leafletPromise;
}

// Atribución de OSM y, como el pie no se ve en el modo mapa del móvil, también de las dos fuentes
// de datos, abreviadas para que no tapen el mapa (los nombres completos están en el pie).
const EXT = 'target="_blank" rel="noopener noreferrer"';
const nowrap = (text) => text.replaceAll(' ', '\u00a0');
function attribution() {
  return `<a href="https://www.openstreetmap.org/copyright" ${EXT}>${t('map.attribution')}</a>`
    + ` · ${t('footer.data')} <a href="https://www.bilbao.eus/opendata/es/catalogo/dato-agenda-cultural" ${EXT}>${t('map.sourceBilbao')}</a> (${nowrap(t('footer.license'))}),`
    + ` <a href="https://opendata.euskadi.eus/catalogo/-/kulturklik-agenda-cultural/" ${EXT}>${t('map.sourceKulturklik')}</a> (${nowrap(t('footer.licenseKulturklik'))})`;
}

function tileLayer(L) {
  return L.tileLayer(TILES, { maxZoom: 19 });
}

const coordKey = (coords) => coords.join(',');

function groupByCoords(events) {
  const groups = new Map();
  for (const event of events) {
    if (!event.coords) continue;
    const key = coordKey(event.coords);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(event);
  }
  return groups;
}

function markerElement(group) {
  const cats = new Set(group.map((e) => e.categoria));
  const el = h('span', { class: 'marker', 'data-cat': cats.size === 1 ? group[0].categoria : 'otros' },
    group.length > 1 ? h('span', { class: 'marker__count' }, group.length) : icon(`cat-${group[0].categoria}`, 'icon marker__icon'));
  return el;
}

function placeName(group) {
  const first = group[0];
  return pick(first.lugar) || pick(first.direccion) || '';
}

function popupContent(group) {
  return h('div', { class: 'popup' },
    h('p', { class: 'popup__place' }, placeName(group)),
    h('ul', { class: 'popup__list', role: 'list' }, group.map((event) =>
      h('li', { 'data-cat': event.categoria },
        h('a', { class: 'popup__link', href: `#/evento/${event.id}`, 'data-event': event.id },
          h('span', { class: 'popup__cat' }, icon(`cat-${event.categoria}`, 'icon icon--sm'), t(`cat.${event.categoria}`)),
          h('span', { class: 'popup__title' }, pick(event.titulo)))))));
}

/**
 * Mapa principal. `onHighlight(ids)` se llama al pasar el ratón o el foco por un marcador.
 */
export async function createMainMap(container, { onHighlight }) {
  const L = await loadLeaflet();
  const map = L.map(container, { zoomControl: true, attributionControl: true }).setView(BILBAO, 13);
  map.attributionControl.setPrefix(false);
  let currentAttribution = attribution();
  map.attributionControl.addAttribution(currentAttribution);
  tileLayer(L).addTo(map);
  const layer = L.layerGroup().addTo(map);
  let markers = new Map(); // id de evento → marcador
  let lastKey = '';

  function update(events) {
    const groups = groupByCoords(events);
    const key = [...groups.keys()].sort().join('|') + events.map((e) => e.id).join();
    if (key === lastKey) return;
    lastKey = key;
    layer.clearLayers();
    markers = new Map();
    const bounds = [];
    for (const group of groups.values()) {
      const ids = group.map((e) => e.id);
      const title = `${placeName(group)} — ${plural('results', group.length)}`;
      const marker = L.marker(group[0].coords, {
        icon: L.divIcon({ html: markerElement(group), className: 'marker-wrap', iconSize: [36, 36], iconAnchor: [18, 18], popupAnchor: [0, -16] }),
        title,
        alt: title,
        riseOnHover: true,
      });
      marker.bindPopup(() => popupContent(group), { maxWidth: 280, minWidth: 200 });
      marker.on('mouseover', () => onHighlight(ids));
      marker.on('mouseout', () => onHighlight([]));
      marker.addTo(layer);
      // Leaflet no emite focus/blur en los marcadores: se escuchan en el DOM.
      marker.getElement()?.addEventListener('focus', () => onHighlight(ids));
      marker.getElement()?.addEventListener('blur', () => onHighlight([]));
      for (const id of ids) markers.set(id, marker);
      bounds.push(group[0].coords);
    }
    if (bounds.length === 1) map.setView(bounds[0], 16);
    else if (bounds.length) map.fitBounds(bounds, { padding: [32, 32], maxZoom: 16 });
    else map.setView(BILBAO, 13);
  }

  let highlighted = null;
  function highlight(id) {
    const marker = id ? markers.get(id) : null;
    if (marker === highlighted) return;
    highlighted?.getElement()?.classList.remove('marker-wrap--hl');
    highlighted?.setZIndexOffset(0);
    highlighted = marker;
    marker?.getElement()?.classList.add('marker-wrap--hl');
    marker?.setZIndexOffset(1000);
  }

  // Tras cambiar de idioma: atribución y títulos de los marcadores.
  function relabel() {
    map.attributionControl.removeAttribution(currentAttribution);
    currentAttribution = attribution();
    map.attributionControl.addAttribution(currentAttribution);
    lastKey = '';
  }

  return {
    update,
    highlight,
    relabel,
    invalidate: () => map.invalidateSize(),
  };
}

// Minimapa de la ficha: estático, decorativo (la dirección ya está en texto).
export async function renderMiniMap(container, event) {
  const L = await loadLeaflet();
  if (!container.isConnected) return;
  const map = L.map(container, {
    zoomControl: false, dragging: false, scrollWheelZoom: false, doubleClickZoom: false,
    boxZoom: false, keyboard: false, touchZoom: false, tap: false,
  }).setView(event.coords, 16);
  map.attributionControl.setPrefix(false);
  map.attributionControl.addAttribution(attribution());
  tileLayer(L).addTo(map);
  L.marker(event.coords, {
    icon: L.divIcon({ html: markerElement([event]), className: 'marker-wrap', iconSize: [36, 36], iconAnchor: [18, 18] }),
    interactive: false,
    keyboard: false,
  }).addTo(map);
}
