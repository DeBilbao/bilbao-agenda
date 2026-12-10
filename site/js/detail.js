// Ficha de detalle de un evento (SPECS §5.5). Las acciones .ics, compartir y
// cómo llegar llegan en la fase 4; el minimapa, en la fase 3.

import { h, icon, clear } from './dom.js';
import { t, pick, getLang } from './i18n.js';
import { formatLong, formatShort, capitalize } from './dates.js';
import { badges } from './render.js';

// El minimapa se carga aparte para no traer Leaflet si no hace falta.
async function miniMap(container, event) {
  try {
    const { renderMiniMap } = await import('./map.js');
    await renderMiniMap(container, event);
  } catch (error) {
    console.warn(error);
    container.remove();
  }
}

function externalLink(href, label, iconName, className = 'button button--ghost') {
  return h('a', { class: className, href, target: '_blank', rel: 'noopener noreferrer' },
    icon(iconName, 'icon icon--sm'), h('span', {}, label), h('span', { class: 'sr-only' }, ` ${t('detail.opensNew')}`));
}

function formatPhone(tel) {
  return tel.length === 9 ? tel.replace(/(\d{3})(\d{2})(\d{2})(\d{2})/, '$1 $2 $3 $4') : tel;
}

function dates(event) {
  if (event.inicio === event.fin) return capitalize(formatLong(event.inicio));
  return t('detail.range', { desde: formatShort(event.inicio), hasta: formatShort(event.fin) });
}

function row(label, ...content) {
  return [h('dt', {}, label), h('dd', {}, content)];
}

function place(event) {
  const lugar = pick(event.lugar);
  const direccion = pick(event.direccion);
  if (!lugar && !direccion && !event.distrito) return h('span', { class: 'muted' }, t('detail.noPlace'));
  return [
    lugar ? h('span', { class: 'detail__strong' }, lugar) : null,
    direccion && direccion !== lugar ? h('span', {}, direccion) : null,
    event.distrito ? h('span', { class: 'muted' }, event.distrito) : null,
  ];
}

// Cómo llegar: con coordenadas o, si no, con la dirección postal. En Android, geo: abre la app de mapas.
export function directionsUrl(event, userAgent = navigator.userAgent) {
  if (event.coords) {
    const [lat, lon] = event.coords;
    if (/Android/i.test(userAgent)) {
      return `geo:${lat},${lon}?q=${lat},${lon}(${encodeURIComponent(pick(event.lugar) || '')})`;
    }
    return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
  }
  const address = pick(event.direccion);
  return address ? `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(address)}` : null;
}

function actions(event) {
  const lang = getLang();
  const items = [
    h('button', { class: 'button', type: 'button', 'data-action': 'calendar' }, icon('i-calendar-plus', 'icon icon--sm'), h('span', {}, t('detail.calendar'))),
    h('button', { class: 'button button--ghost', type: 'button', 'data-action': 'share' }, icon('i-share', 'icon icon--sm'), h('span', {}, t('detail.share'))),
  ];
  const directions = directionsUrl(event);
  if (directions?.startsWith('geo:')) {
    items.push(h('a', { class: 'button button--ghost', href: directions }, icon('i-route', 'icon icon--sm'), h('span', {}, t('detail.directions'))));
  } else if (directions) {
    items.push(externalLink(directions, t('detail.directions'), 'i-route'));
  }
  const ficha = event.ficha_url?.[lang] || pick(event.ficha_url);
  if (ficha) items.push(externalLink(ficha, t('detail.official'), 'i-external'));
  if (event.programa_url) items.push(externalLink(event.programa_url, t('detail.program'), 'i-file'));
  for (const tel of event.telefonos || []) {
    items.push(h('a', { class: 'button button--ghost', href: `tel:${tel}` },
      icon('i-phone', 'icon icon--sm'), h('span', {}, t('detail.call', { tel: formatPhone(tel) }))));
  }
  return items.length ? h('div', { class: 'detail__actions' }, items) : null;
}

function links(event) {
  const lang = getLang();
  const list = event.enlaces?.[lang]?.length ? event.enlaces[lang] : event.enlaces?.[lang === 'es' ? 'eu' : 'es'] || [];
  if (!list.length) return null;
  return h('section', { class: 'detail__section' },
    h('h3', { class: 'detail__heading' }, t('detail.links')),
    h('ul', { class: 'detail__links', role: 'list' }, list.map((l) =>
      h('li', {}, externalLink(l.url, l.texto || l.url, 'i-external', 'detail__link')))));
}

export function renderDetail(container, event) {
  clear(container);
  const close = h('button', { class: 'icon-button detail__close', type: 'button', 'data-action': 'close-detail', 'aria-label': t('detail.close') }, icon('i-close'));

  if (!event) {
    container.removeAttribute('data-cat');
    container.append(h('header', { class: 'detail__header' }, close),
      h('div', { class: 'detail__content' }, h('h2', { class: 'detail__title', id: 'detail-title' }, t('detail.notFound'))));
    return;
  }

  container.dataset.cat = event.categoria;
  const description = pick(event.descripcion_html);
  const descriptionEl = description ? h('div', { class: 'detail__description prose' }) : null;
  // Única inserción de HTML: descripcion_html llega saneado del pipeline (SPECS §6).
  if (descriptionEl) descriptionEl.innerHTML = description;
  const organiza = pick(event.organiza);
  const mapBox = event.coords ? h('div', { class: 'detail__map', 'aria-hidden': 'true' }) : null;

  container.append(
    h('header', { class: 'detail__header' },
      h('p', { class: 'detail__cat' }, icon(`cat-${event.categoria}`, 'icon icon--sm'), t(`cat.${event.categoria}`)),
      close),
    h('div', { class: 'detail__content' },
      h('h2', { class: 'detail__title', id: 'detail-title' }, pick(event.titulo)),
      badges(event, null),
      h('dl', { class: 'detail__facts' },
        row(t('detail.when'), dates(event)),
        row(t('detail.schedule'), event.hora_texto || h('span', { class: 'muted' }, t('time.variable'))),
        row(t('detail.where'), place(event))),
      mapBox,
      actions(event),
      descriptionEl ? h('section', { class: 'detail__section' }, h('h3', { class: 'detail__heading' }, t('detail.description')), descriptionEl) : null,
      organiza ? h('section', { class: 'detail__section' }, h('h3', { class: 'detail__heading' }, t('detail.organizer')), h('p', {}, organiza)) : null,
      links(event),
    ),
  );
  if (mapBox) miniMap(mapBox, event);
}
