// Punto de entrada: carga datos e idioma, conecta eventos y pinta.

import { detectLang, loadLang, t, plural, LANGS } from './i18n.js';
import { madridNow, madridParts, formatLong, formatShort } from './dates.js';
import { readState, writeState, clearFilters, VIEWS } from './state.js';
import { prepareEvents, buildView, categoryCounts, districts, viewCandidates, matches } from './filters.js';
import {
  renderList, renderError, renderResults, renderFilterPanel, renderQuickFilters, syncFilterControls,
} from './render.js';
import { renderDetail } from './detail.js';
import { h } from './dom.js';

const $ = (selector) => document.querySelector(selector);

const els = {
  list: $('#list'),
  results: $('#results'),
  status: $('#status'),
  search: $('#search'),
  searchClear: $('#search-clear'),
  quick: $('#quick-filters'),
  sidebar: $('#filter-panel'),
  sheet: $('#filters-sheet'),
  sheetPanel: $('#filters-sheet-panel'),
  sheetShow: $('#filters-show'),
  filtersBadge: $('#filters-badge'),
  detail: $('#detail'),
  detailBody: $('#detail-body'),
  mapPanel: $('#map-panel'),
  map: $('#map'),
  mapNote: $('#map-note'),
  mapPerm: $('#map-perm'),
  mapPermInput: $('[data-map-perm]'),
};

// A partir de 1024 px, lista y mapa a la vez (SPECS §5.2).
const splitLayout = window.matchMedia('(min-width: 64em)');

let state = readState();
let data = null;
let events = [];
let detailPushed = false;
let lastDetailId = null;
let mapItems = [];
let mapCtl = null;
let mapLoading = null;

// ---------- Textos estáticos ----------

function renderStaticTexts() {
  document.documentElement.lang = state.lang;
  document.title = t('app.title');
  $('meta[name="description"]').setAttribute('content', t('app.description'));
  for (const el of document.querySelectorAll('[data-i18n]')) el.textContent = t(el.dataset.i18n);
  for (const el of document.querySelectorAll('[data-i18n-aria]')) el.setAttribute('aria-label', t(el.dataset.i18nAria));
  for (const el of document.querySelectorAll('[data-i18n-placeholder]')) el.setAttribute('placeholder', t(el.dataset.i18nPlaceholder));
  for (const button of document.querySelectorAll('[data-lang]')) {
    button.setAttribute('aria-pressed', String(button.dataset.lang === state.lang));
  }
}

function renderStatus(today) {
  const el = els.status;
  el.replaceChildren();
  if (!data) return;
  if (data.fecha_feed < today) {
    el.append(h('span', { class: 'status--stale' }, t('status.stale', { fecha: formatShort(data.fecha_feed) })));
    return;
  }
  const generated = madridParts(new Date(data.generado));
  el.append(t('status.updated', { fecha: formatLong(generated.date), hora: generated.time }));
}

// ---------- Pintado principal ----------

function renderTabs() {
  for (const link of document.querySelectorAll('[data-view]')) {
    if (!link.closest('#tabs')) continue;
    if (link.dataset.view === state.vista) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
    link.href = `?${new URLSearchParams({ ...(state.lang ? { lang: state.lang } : {}), ...(link.dataset.view !== 'hoy' ? { vista: link.dataset.view } : {}) })}`;
  }
}

function viewKey(s) {
  return JSON.stringify([s.vista, s.cats, s.gratis, s.idiomas, s.distritos, s.q, s.ahora, s.modo, s.perm]);
}

function activeFilterCount() {
  return state.cats.length + state.idiomas.length + state.distritos.length + (state.gratis ? 1 : 0);
}

function render() {
  const now = madridNow(state.ahora);
  renderTabs();
  renderStatus(now.date);
  if (!data) return;
  const view = buildView(events, state, now.date, now.time, state.lang);
  renderList(els.list, view, state);
  renderResults(els.results, view.total, state);
  syncFilterControls(document, state, categoryCounts(view.candidates, state));
  const active = activeFilterCount();
  els.filtersBadge.textContent = active || '';
  els.filtersBadge.hidden = !active;
  els.sheetShow.textContent = t(view.total === 1 ? 'filters.show.one' : 'filters.show.other', { n: view.total });
  if (els.search.value !== state.q && document.activeElement !== els.search) els.search.value = state.q;
  els.searchClear.hidden = !els.search.value;
  mapItems = mapEvents(view, now.date);
  syncMap();
}

// ---------- Mapa ----------

// Lo mismo que la lista y, si se pide, también «Siempre disponible».
function mapEvents(view, today) {
  const items = new Map();
  for (const section of view.sections) for (const e of section.items) items.set(e.id, e);
  if (state.perm && state.vista !== 'siempre') {
    for (const e of viewCandidates(events, 'siempre', today)) if (matches(e, state)) items.set(e.id, e);
  }
  return [...items.values()];
}

function highlightCards(ids) {
  for (const card of els.list.querySelectorAll('.card--hl')) card.classList.remove('card--hl');
  for (const id of ids) els.list.querySelector(`.card[data-id="${CSS.escape(id)}"]`)?.classList.add('card--hl');
}

function ensureMap() {
  if (!mapLoading) {
    mapLoading = import('./map.js')
      .then((module) => module.createMainMap(els.map, { onHighlight: highlightCards }))
      .then((ctl) => { mapCtl = ctl; return ctl; })
      .catch((error) => {
        console.error(error);
        mapLoading = null;
        els.mapNote.textContent = t('error.load');
        return null;
      });
  }
  return mapLoading;
}

function syncMap() {
  const split = splitLayout.matches;
  const mapMode = !split && state.modo === 'mapa';
  const showMap = split || mapMode;
  document.body.classList.toggle('is-map-mode', mapMode);
  els.mapPanel.hidden = !showMap;
  for (const button of document.querySelectorAll('[data-mode]')) {
    if (button.closest('.view-toggle')) button.setAttribute('aria-pressed', String(button.dataset.mode === (mapMode ? 'mapa' : 'lista')));
  }
  if (!showMap || !data) return;

  els.mapPerm.hidden = state.vista === 'siempre';
  els.mapPermInput.checked = state.perm;
  const missing = mapItems.filter((e) => !e.coords).length;
  els.mapNote.replaceChildren(missing ? plural('map.missing', missing) : '');
  if (missing && mapMode) {
    els.mapNote.append(' ', h('button', { class: 'link-button link-button--inline', type: 'button', 'data-mode': 'lista' }, t('map.showList')));
  }
  ensureMap().then((ctl) => {
    if (!ctl) return;
    ctl.invalidate();
    ctl.update(mapItems.filter((e) => e.coords));
  });
}

function renderFilterUIs() {
  const districtList = districts(events);
  renderFilterPanel(els.sidebar, districtList);
  renderFilterPanel(els.sheetPanel, districtList);
  renderQuickFilters(els.quick);
}

// ---------- Ficha de detalle ----------

// Al cerrar la ficha, el foco vuelve a su tarjeta (o a la lista si ya no está).
function restoreFocus() {
  const id = lastDetailId;
  lastDetailId = null;
  const link = id && document.querySelector(`.card__link[data-event="${CSS.escape(id)}"]`);
  (link || els.list).focus({ preventScroll: Boolean(link) });
}

function syncDetail() {
  if (!state.evento) {
    if (els.detail.open) {
      els.detail.close();
      restoreFocus();
    }
    return;
  }
  lastDetailId = state.evento;
  if (!data) return;
  renderDetail(els.detailBody, events.find((e) => e.id === state.evento || e.id_eu === state.evento));
  if (!els.detail.open) els.detail.showModal();
  els.detailBody.scrollTop = 0;
}

function openDetail(id) {
  state = { ...state, evento: id };
  writeState(state, { push: true });
  detailPushed = true;
  syncDetail();
}

function closeDetail() {
  if (detailPushed) {
    detailPushed = false;
    history.back();
    return;
  }
  state = { ...state, evento: null };
  writeState(state);
  syncDetail();
}

// ---------- Acciones ----------

function update(patch, { push = false } = {}) {
  state = { ...state, ...patch };
  writeState(state, { push });
  render();
}

function goToView(vista) {
  if (!VIEWS.includes(vista)) return;
  update({ vista, evento: null }, { push: true });
  window.scrollTo({ top: 0 });
}

async function setLang(lang) {
  if (!LANGS.includes(lang) || lang === state.lang) return;
  await loadLang(lang);
  state = { ...state, lang };
  writeState(state);
  renderStaticTexts();
  if (data) renderFilterUIs();
  mapCtl?.relabel();
  render();
  if (els.detail.open) syncDetail();
}

let searchTimer;
function onSearchInput() {
  els.searchClear.hidden = !els.search.value;
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => update({ q: els.search.value }), 200);
}

function onFilterChange(input) {
  const { filter } = input.dataset;
  if (filter === 'gratis') {
    update({ gratis: input.checked });
    return;
  }
  const key = { cat: 'cats', idioma: 'idiomas', distrito: 'distritos' }[filter];
  const values = new Set(state[key]);
  if (input.checked) values.add(input.value);
  else values.delete(input.value);
  update({ [key]: [...values] });
}

function bindEvents() {
  document.addEventListener('click', (event) => {
    const target = event.target.closest('a, button');
    if (!target) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

    if (target.dataset.event) {
      event.preventDefault();
      openDetail(target.dataset.event);
    } else if (target.dataset.view) {
      event.preventDefault();
      goToView(target.dataset.view);
    } else if (target.dataset.mode) {
      update({ modo: target.dataset.mode }, { push: true });
      if (target.dataset.mode === 'lista' && !target.closest('.view-toggle')) els.list.focus();
    } else if (target.dataset.lang) {
      setLang(target.dataset.lang);
    } else if (target.dataset.action === 'clear-filters') {
      els.search.value = '';
      update(clearFilters(state));
      // El botón desaparece al repintar: el foco pasa a la lista.
      if (!els.sheet.open) els.list.focus();
    } else if (target.dataset.action === 'close-detail') {
      closeDetail();
    } else if (target.dataset.action === 'open-filters') {
      els.sheet.showModal();
    } else if (target.dataset.action === 'close-filters') {
      els.sheet.close();
    } else if (target.dataset.action === 'clear-search') {
      els.search.value = '';
      update({ q: '' });
      els.search.focus();
    }
  });

  document.addEventListener('change', (event) => {
    if (event.target.matches('input[data-filter]')) onFilterChange(event.target);
    if (event.target.matches('[data-map-perm]')) update({ perm: event.target.checked });
  });

  // Lista ↔ mapa: resaltar el marcador de la tarjeta bajo el ratón o con el foco.
  const cardId = (event) => event.target.closest?.('.card')?.dataset.id || null;
  els.list.addEventListener('pointerover', (event) => mapCtl?.highlight(cardId(event)));
  els.list.addEventListener('pointerleave', () => mapCtl?.highlight(null));
  els.list.addEventListener('focusin', (event) => mapCtl?.highlight(cardId(event)));
  els.list.addEventListener('focusout', () => mapCtl?.highlight(null));
  splitLayout.addEventListener('change', syncMap);

  els.search.addEventListener('input', onSearchInput);
  els.search.closest('form').addEventListener('submit', (event) => {
    event.preventDefault();
    clearTimeout(searchTimer);
    update({ q: els.search.value });
    els.search.blur();
  });

  // Esc y clic en el fondo cierran los diálogos pasando por el historial.
  els.detail.addEventListener('cancel', (event) => {
    event.preventDefault();
    closeDetail();
  });
  for (const dialog of [els.detail, els.sheet]) {
    dialog.addEventListener('click', (event) => {
      if (event.target !== dialog) return;
      if (dialog === els.detail) closeDetail();
      else dialog.close();
    });
  }

  window.addEventListener('popstate', async () => {
    const next = readState();
    const lang = next.lang && next.lang !== state.lang ? next.lang : state.lang;
    if (!next.evento) detailPushed = false;
    const prev = state;
    state = { ...next, lang };
    const langChanged = lang !== document.documentElement.lang;
    if (langChanged) {
      await loadLang(lang);
      renderStaticTexts();
      if (data) renderFilterUIs();
      mapCtl?.relabel();
    }
    // Si solo cambia la ficha abierta, la lista no se repinta (así no se pierde el foco).
    if (langChanged || viewKey(prev) !== viewKey(state)) render();
    syncDetail();
  });
}

// ---------- Arranque ----------

async function loadData() {
  const res = await fetch('data/agenda.json');
  if (!res.ok) throw new Error(`agenda.json: ${res.status}`);
  return res.json();
}

async function start(pending = loadData()) {
  try {
    data = await pending;
    events = prepareEvents(data.eventos || []);
    renderFilterUIs();
    render();
    syncDetail();
  } catch (error) {
    console.error(error);
    renderError(els.list, () => {
      els.list.setAttribute('aria-busy', 'true');
      start();
    });
  }
}

async function init() {
  const pending = loadData();
  pending.catch(() => {}); // el error se trata en start()
  state = { ...state, lang: detectLang(state.lang) };
  await loadLang(state.lang);
  writeState(state);
  renderStaticTexts();
  bindEvents();
  render();
  await start(pending);
}

init();
