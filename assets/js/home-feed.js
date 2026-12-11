// «Para ti» on the home page: blocks that change with what each visitor follows, their picks and what happened since
// their last visit. Everything is computed in the browser from the published data; nothing is sent anywhere.
import { escapeHTML as esc, formatDate } from './utils.js';
import { getLocale } from './i18n.js';
import { fullName } from './data.js';
import { directoryFighterByName } from './fighter-directory.js';
import { followedBoutFighters } from './following.js';
import { videosFor, boutVideoBlock, boutVideoKey, videoEntries, isSummaryVideo } from './fight-videos.js';
import { thumbSrcAttributes } from './photo-thumb.js';
import { eventPath } from './share-paths.js';

const VISIT_KEY = 'ufcinfo-home-visit';
const SESSION_KEY = 'ufcinfo-home-previous';
const DAY = 86400000;
const storageOf = name => { try { return globalThis[name] || null; } catch { return null; } };

// The previous visit ({at, events}) stays fixed for the whole session, so the block does not empty itself on reload.
export function previousVisit(storage = storageOf('localStorage'), session = storageOf('sessionStorage')) {
  try {
    const kept = session?.getItem(SESSION_KEY);
    if (kept !== null && kept !== undefined) return JSON.parse(kept);
  } catch { /* Fall back to the stored visit. */ }
  let previous = null;
  try { previous = JSON.parse(storage?.getItem(VISIT_KEY) || 'null'); } catch { previous = null; }
  if (!previous || !Number.isFinite(previous.at)) previous = null;
  try { session?.setItem(SESSION_KEY, JSON.stringify(previous)); } catch { /* Private mode: recomputed on reload. */ }
  return previous;
}
export function recordVisit(eventIds, now = Date.now(), storage = storageOf('localStorage')) {
  try { storage?.setItem(VISIT_KEY, JSON.stringify({at: now, events: [...new Set(eventIds)].slice(0, 400)})); } catch { /* Optional. */ }
}

export function relativeTime(when, now = Date.now()) {
  const diff = when - now, abs = Math.abs(diff);
  const [value, unit] = abs >= DAY ? [Math.round(diff / DAY), 'day'] : abs >= 3600000 ? [Math.round(diff / 3600000), 'hour'] : [Math.round(diff / 60000) || (diff < 0 ? -1 : 1), 'minute'];
  try { return new Intl.RelativeTimeFormat(getLocale(), {numeric: 'auto'}).format(value, unit); } catch { return ''; }
}

const ids = bout => [bout.red, bout.blue].map(name => directoryFighterByName(name)?.id).filter(Boolean);
const portrait = fighter => thumbSrcAttributes(fighter?.image || 'assets/images/fighter-placeholder.svg');

// The soonest announced bout of someone the visitor follows: it takes over the hero at the top.
export function followedFocus(favorites, upcoming) {
  if (!favorites.length) return null;
  for (const event of upcoming) {
    const index = event.bouts.findIndex(bout => followedBoutFighters(bout, favorites).length);
    if (index >= 0) return {event, bout: event.bouts[index], fighter: followedBoutFighters(event.bouts[index], favorites)[0]};
  }
  return null;
}

// Under the big poster of the next event: the bout of someone the visitor follows, with its own countdown.
export function followedFightCard(focus) {
  if (!focus) return '';
  const {event, bout, fighter} = focus;
  const fighters = [bout.red, bout.blue].map(directoryFighterByName);
  const live = event.status === 'live';
  return `<section class="home-block home-followed-fight"><article class="home-followed-card">` +
    `<div class="home-daily-faces" aria-hidden="true">${fighters.map(f => `<img ${portrait(f)} alt="" width="120" height="146" loading="lazy" decoding="async">`).join('<span>VS</span>')}</div>` +
    `<div class="home-followed-copy"><p class="eyebrow">${live ? '<span class="live-dot" aria-hidden="true"></span><span>EN CURSO</span>' : '<span>TU LUCHADOR EN ACCIÓN</span>'}</p>` +
    `<p class="home-daily-reason"><span>Sigues a</span> <strong translate="no">${esc(fullName(fighter))}</strong></p>${boutLine(event, bout)}` +
    `${live ? '' : `<div class="countdown" data-official-countdown="${esc(event.date)}"></div>`}` +
    `<a class="button small" href="${eventPath(event)}" data-official-event="${esc(event.id)}">Ver cartelera <span aria-hidden="true">›</span></a></div></article></section>`;
}

// Finished bouts that have a video, newest first, with the catalogue ids of both fighters.
function videoBouts(events) {
  const list = [];
  for (const event of events) {
    if (event.status !== 'completed') continue;
    event.bouts.forEach((bout, index) => {
      const videos = videosFor(event.id, bout);
      if (videos.length) list.push({event, bout, index, ids: ids(bout), full: videos.some(v => !isSummaryVideo(v))});
    });
  }
  return list.sort((a, b) => Date.parse(b.event.date) - Date.parse(a.event.date));
}

function heading(eyebrow, title, extra = '') {
  return `<div class="section-heading"><div><p class="eyebrow">${eyebrow}</p><h2>${title}</h2></div>${extra}</div>`;
}
function boutLine(event, bout) {
  return `<strong class="home-bout-names" translate="no">${esc(bout.red)} <span class="muted">vs</span> ${esc(bout.blue)}</strong>` +
    `<span class="home-bout-event"><time datetime="${esc(event.date)}">${formatDate(event.date)}</time> · <span translate="no">${esc(event.title)}</span></span>`;
}

// No one followed yet: champions and the next main card, one tap to follow.
export function makeItYours({candidates, followButton}) {
  if (!candidates.length) return '';
  return `<section class="home-block home-make-yours">${heading('ELIGE A TUS LUCHADORES', 'Hazlo tuyo.')}` +
    '<p class="home-block-lead">Sigue a tus favoritos y esta portada se adapta a ti: sus próximos combates, sus resultados y sus vídeos.</p>' +
    `<div class="home-pick-fighters">${candidates.map(fighter => `<article class="home-pick-fighter"><img ${portrait(fighter)} alt="" width="96" height="116" loading="lazy" decoding="async">` +
      `<strong translate="no">${esc(fullName(fighter))}</strong><small>${esc(fighter.division || '')}</small>${followButton(fighter)}</article>`).join('')}</div></section>`;
}

// What changed since the last visit: results of followed fighters (never the winner), new events and new videos.
export function sinceLastVisit({previous, events, upcoming, favorites, now = Date.now()}) {
  if (!previous) return '';
  const since = previous.at, cards = [];
  const following = new Set(favorites);
  for (const event of events) {
    const date = Date.parse(event.date);
    if (event.status !== 'completed' || !(date > since && date <= now)) continue;
    for (const bout of event.bouts) {
      if (followedBoutFighters(bout, favorites).length) cards.push({kind: 'RESULTADO', event, bout, action: 'Ver resultado', date});
    }
  }
  if (Array.isArray(previous.events)) {
    const known = new Set(previous.events);
    for (const event of upcoming) if (!known.has(event.id)) cards.push({kind: 'NUEVA VELADA', event, action: 'Ver cartelera', date: Date.parse(event.date)});
  }
  const fresh = videoEntries().filter(({video}) => Date.parse(video.publishedAt) > since);
  const byKey = new Map();
  for (const event of events) event.bouts.forEach(bout => byKey.set(boutVideoKey(event.id, bout.red, bout.blue), {event, bout}));
  const videoCards = [];
  for (const {key, video} of fresh) {
    const found = byKey.get(key);
    if (!found || videoCards.some(card => card.bout === found.bout)) continue;
    videoCards.push({kind: isSummaryVideo(video) ? 'NUEVO RESUMEN' : 'NUEVO VÍDEO', ...found, action: 'Ver cartelera', date: Date.parse(video.publishedAt),
      mine: ids(found.bout).some(id => following.has(id))});
  }
  videoCards.sort((a, b) => b.mine - a.mine || b.date - a.date);
  // Up to six cards: results of followed fighters first, then videos (theirs first), then at most two new events.
  const results = cards.filter(card => card.kind === 'RESULTADO').slice(0, 4);
  const newEvents = cards.filter(card => card.kind === 'NUEVA VELADA').slice(0, 2);
  const shown = [...results, ...videoCards.slice(0, 6 - results.length - newEvents.length), ...newEvents].slice(0, 6);
  if (!shown.length) return '';
  return `<section class="home-block home-since">${heading('DESDE TU ÚLTIMA VISITA', 'Lo que te has perdido.', `<span class="home-since-when" translate="no">${esc(relativeTime(since, now))}</span>`)}` +
    `<div class="home-updates">${shown.map(card => `<article class="home-update${card.mine ? ' is-mine' : ''}"><span class="home-update-kind">${card.kind}</span>` +
      (card.bout ? boutLine(card.event, card.bout) : `<strong class="home-bout-names" translate="no">${esc(card.event.subtitle || card.event.title)}</strong><span class="home-bout-event"><time datetime="${esc(card.event.date)}">${formatDate(card.event.date)}</time> · <span translate="no">${esc(card.event.title)}</span></span>`) +
      `<button type="button" class="text-link" data-official-event="${esc(card.event.id)}">${card.action} <span aria-hidden="true">›</span></button></article>`).join('')}</div>` +
    (fresh.length > 2 ? `<p class="data-note">${fresh.length} vídeos nuevos en total.</p>` : '') + '</section>';
}

// Picks for the next event (how many, when they close) or the points of the last event played.
export function pickemPanel(summary, now = Date.now()) {
  if (!summary) return '';
  const {event, last} = summary;
  if (event && !summary.closed) {
    const done = summary.total && summary.picks >= summary.total;
    const percent = summary.total ? Math.round(100 * summary.picks / summary.total) : 0;
    const note = summary.unsaved ? '<p class="home-pickem-note">Tienes cambios sin guardar.</p>'
      : done && !summary.authenticated ? '<p class="home-pickem-note">Inicia sesión y guárdalos para que cuenten en el ranking.</p>' : '';
    return `<section class="home-block home-pickem panel"><div class="home-pickem-copy"><p class="eyebrow"><span>TU PICK’EM</span> · <span translate="no">${esc(event.title)}</span></p>` +
      `<h2>${done ? '¡Tus picks están listos!' : summary.picks ? `Llevas ${summary.picks} de ${summary.total} pronósticos` : 'Haz tus pronósticos'}</h2>` +
      `<p class="home-pickem-close"><span>Cierre:</span> <span translate="no">${esc(relativeTime(summary.closesAt, now))}</span></p>${note}</div>` +
      `<div class="home-pickem-progress" role="img" aria-label="${percent} %"><span style="width:${percent}%"></span></div>` +
      `<a class="button small" href="#pickem">${done ? 'Revisar mis picks' : 'Completar mis picks'} <span aria-hidden="true">›</span></a></section>`;
  }
  if (last) {
    return `<section class="home-block home-pickem panel"><div class="home-pickem-copy"><p class="eyebrow"><span>TU ÚLTIMA VELADA</span> · <span translate="no">${esc(last.event.title)}</span></p>` +
      `<h2>${last.points.toLocaleString(getLocale())} puntos · ${last.correct} aciertos</h2>${last.pending ? '<p class="home-pickem-note">Faltan resultados por confirmar.</p>' : ''}</div>` +
      `<a class="button small" href="#pickem">Ver clasificación <span aria-hidden="true">›</span></a></section>`;
  }
  return '';
}

function dayNumber(now) {
  const day = new Date(now).toISOString().slice(0, 10);
  let hash = 0;
  for (const ch of day) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return hash;
}

// One full fight a day: of a followed fighter if there is one, else of someone on the next card, else any.
export function fightOfTheDay({events, favorites, nextEvent, now = Date.now()}) {
  const all = videoBouts(events).filter(item => item.full);
  if (!all.length) return {html: '', item: null};
  const following = new Set(favorites);
  const nextIds = new Set(nextEvent ? nextEvent.bouts.flatMap(ids) : []);
  const mine = all.filter(item => item.ids.some(id => following.has(id)));
  const next = all.filter(item => item.ids.some(id => nextIds.has(id)));
  const pool = mine.length ? mine : next.length ? next : all;
  // Days jump across the list (sorted by date) instead of walking it, so seasons and classics alternate; the step is
  // prime, so every fight comes up once before any repeats (unless the list length is a multiple of it).
  const item = pool[(dayNumber(now) * 7919) % pool.length];
  const fighters = [item.bout.red, item.bout.blue].map(directoryFighterByName);
  const followed = fighters.filter(f => f && following.has(f.id)).map(fullName);
  const reason = mine.length ? `<span>Porque sigues a</span> <strong translate="no">${esc(followed.join(' · '))}</strong>`
    : next.length ? `<span>Vuelve a pelear en</span> <strong translate="no">${esc(nextEvent.title)}</strong>` : '<span>Elegida para hoy</span>';
  return {item, html: `<section class="home-block home-daily">${heading('PELEA DEL DÍA', 'Para ver hoy.')}<article class="home-daily-card">` +
    `<div class="home-daily-faces" aria-hidden="true">${fighters.map(f => `<img ${portrait(f)} alt="" width="120" height="146" loading="lazy" decoding="async">`).join('<span>VS</span>')}</div>` +
    `<div class="home-daily-copy"><p class="home-daily-reason">${reason}</p>${boutLine(item.event, item.bout)}${boutVideoBlock(item.event.id, item.bout, item.index)}</div></article></section>`};
}

// Before the next event: the last fight on video of each fighter on its main bouts.
export function getReady({events, nextEvent, skip = null}) {
  if (!nextEvent?.bouts.length) return '';
  const history = videoBouts(events).filter(item => item !== skip && !(skip && item.event.id === skip.event.id && item.index === skip.index));
  const rows = [], used = new Set();
  for (const bout of nextEvent.bouts.slice(0, 6)) {
    for (const name of [bout.red, bout.blue]) {
      const fighter = directoryFighterByName(name);
      if (!fighter || rows.length >= 4) continue;
      const found = history.find(item => item.ids.includes(fighter.id) && !used.has(`${item.event.id}|${item.index}`));
      if (!found) continue;
      used.add(`${found.event.id}|${found.index}`);
      rows.push({fighter, rival: name === bout.red ? bout.blue : bout.red, found});
    }
  }
  if (!rows.length) return '';
  return `<section class="home-block home-ready">${heading(`<span>PREPÁRATE</span> · <span translate="no">${esc(nextEvent.title)}</span>`, 'Antes de la próxima velada.')}` +
    `<ol class="home-ready-list">${rows.map(({fighter, rival, found}) => `<li><div class="home-ready-who"><img ${portrait(fighter)} alt="" width="64" height="78" loading="lazy" decoding="async">` +
      `<div><strong translate="no">${esc(fullName(fighter))}</strong><small><span>Próximo rival:</span> <span translate="no">${esc(rival)}</span></small></div></div>` +
      `<div class="home-ready-video"><span class="eyebrow">SU ÚLTIMA PELEA EN VÍDEO</span>${boutLine(found.event, found.bout)}${boutVideoBlock(found.event.id, found.bout, found.index)}</div></li>`).join('')}</ol></section>`;
}
