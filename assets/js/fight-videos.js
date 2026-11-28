// Full fights on the official UFC YouTube channels, linked to past bouts by scripts/sync-fight-videos.py
// (assets/data/fight-videos.json). The list loads when a finished card is opened; the YouTube player
// itself loads only when the visitor presses «Ver pelea completa» (youtube-nocookie.com).
import { escapeHTML as esc } from './utils.js';
import { getLanguage } from './i18n.js';

let videos = null;
let loading = null;

// Same key as the detector: event + both names without accents, apostrophes or punctuation, sorted.
// Like Python's NFKD + ascii('ignore'): accents go, and letters without an ASCII form (ł, ø, đ) are dropped.
const plain = name => String(name).toLowerCase().replace(/['’`´]/g, '').normalize('NFKD').replace(/[^\x00-\x7f]/g, '')
  .replace(/[^a-z0-9]+/g, ' ').trim();
export const boutVideoKey = (eventId, red, blue) => `${eventId}|${[plain(red), plain(blue)].sort().join('|')}`;

export function useFightVideos(data) {
  videos = data && data.schemaVersion === 1 && data.videos && typeof data.videos === 'object' ? data.videos : {};
}
export function loadFightVideos() {
  loading ??= fetch(new URL('../data/fight-videos.json', import.meta.url), { cache: 'no-cache' })
    .then(response => (response.ok ? response.json() : null))
    .then(data => { useFightVideos(data); return true; })
    .catch(() => { loading = null; return false; });
  return loading;
}
export const fightVideosLoaded = () => videos !== null;

// Eurosport España (UFC broadcaster in Spain) goes first whatever the visitor's language; then the UFC channels.
export const PRIORITY_CHANNEL = '@EurosportEspaña';
const order = { es: ['eurosport', 'es', 'en', 'pt', 'ru'], ca: ['eurosport', 'es', 'en', 'pt', 'ru'], en: ['eurosport', 'en', 'es', 'pt', 'ru'] };
const languageNames = { eurosport: 'Eurosport', en: 'English', es: 'Español', pt: 'Português', ru: 'Русский' };
// One button per source: Eurosport, and each UFC channel by its commentary language.
const sourceOf = video => (video.channel === PRIORITY_CHANNEL ? 'eurosport' : video.language);
const validId = id => /^[A-Za-z0-9_-]{11}$/.test(id);

// Videos of a bout, in the visitor's preferred commentary language first.
export function videosFor(eventId, bout) {
  if (!videos || !bout) return [];
  // One video per source: the most recent upload (UFC re-uploads big fights before rematches).
  const bySource = new Map();
  for (const video of (videos[boutVideoKey(eventId, bout.red, bout.blue)] || []).filter(v => validId(v.id))) {
    const kept = bySource.get(sourceOf(video));
    if (!kept || String(video.publishedAt) > String(kept.publishedAt)) bySource.set(sourceOf(video), video);
  }
  const list = [...bySource.values()];
  const rank = order[getLanguage()] || order.es;
  return list.sort((a, b) => rank.indexOf(sourceOf(a)) - rank.indexOf(sourceOf(b)));
}

// Bouts of a card that have a full-fight video (0 until the list has loaded).
export function eventVideoCount(event) {
  if (!videos || !event?.bouts) return 0;
  return event.bouts.filter(bout => videosFor(event.id, bout).length).length;
}

const playIcon = '<svg width="12" height="12" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>';

// A small mark on the cards of the list: «▶ 3 combates en vídeo».
export function eventVideoFlag(event) {
  const count = eventVideoCount(event);
  if (!count) return '';
  return `<p class="event-video-flag">${playIcon}<span>${count} ${count === 1 ? 'combate' : 'combates'} en vídeo</span></p>`;
}

// A quiet full-width bar under the result; it opens downwards with the player.
export function boutVideoBlock(eventId, bout, index) {
  const list = videosFor(eventId, bout);
  if (!list.length) return '';
  const player = `bout-video-player-${esc(eventId)}-${index}`;
  return `<div class="bout-video" data-video-event="${esc(eventId)}" data-bout-video="${index}"><button type="button" class="bout-video-button" aria-expanded="false" aria-controls="${player}" data-video-id="${esc(list[0].id)}">` +
    `<span class="bout-video-icon">${playIcon}</span><span class="bout-video-label">Ver pelea completa</span>` +
    `<svg class="bout-video-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg></button>` +
    `<div class="bout-video-player" id="${player}" hidden></div></div>`;
}

export function playerHTML(eventId, bout, videoId) {
  const list = videosFor(eventId, bout);
  const current = list.find(v => v.id === videoId) || list[0];
  if (!current) return '';
  const languages = list.length > 1 ? `<div class="bout-video-languages" role="group" aria-label="Versión del vídeo">${list.map(v =>
    `<button type="button" data-video-id="${esc(v.id)}" aria-pressed="${v.id === current.id}" translate="no">${esc(languageNames[sourceOf(v)] || v.language)}</button>`).join('')}</div>` : '';
  return `<div class="bout-video-frame"><iframe src="https://www.youtube-nocookie.com/embed/${esc(current.id)}?rel=0&amp;autoplay=1" ` +
    `title="${esc(`Pelea completa: ${bout.red} vs ${bout.blue}`)}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen loading="lazy" referrerpolicy="strict-origin-when-cross-origin"></iframe></div>` +
    `${languages}<p class="data-note">${current.channel === PRIORITY_CHANNEL ? 'Vídeo de Eurosport España en YouTube.' : 'Vídeo oficial de UFC en YouTube.'}</p>`;
}
