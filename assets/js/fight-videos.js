// Full fights on the official UFC YouTube channels, linked to past bouts by scripts/sync-fight-videos.py
// (assets/data/fight-videos.json). The list loads when a finished card is opened; the YouTube player
// itself loads only when the visitor presses «Ver pelea completa» (youtube-nocookie.com).
import { escapeHTML as esc } from './utils.js';
import { getLanguage } from './i18n.js';
import { visitorCountry } from './visitor-country.js';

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
// Eurosport summaries the server found since the daily search (/api/recent-videos, recent_summaries.py): added to
// their bouts until fight-videos.json has them too. Without the server (or on error) nothing is added.
export function addRecentVideos(data) {
  if (!videos || !data || data.schemaVersion !== 1 || !data.videos || typeof data.videos !== 'object') return 0;
  let added = 0;
  for (const [key, list] of Object.entries(data.videos)) {
    if (!Array.isArray(list)) continue;
    const known = videos[key] || [];
    const fresh = list.filter(v => v && validId(v.id) && !known.some(k => k.id === v.id));
    if (fresh.length) { videos[key] = [...known, ...fresh]; added += fresh.length; }
  }
  return added;
}
const recentVideos = () => fetch('/api/recent-videos', { cache: 'no-store' })
  .then(response => (response.ok ? response.json() : null)).catch(() => null);
export function loadFightVideos() {
  loading ??= Promise.all([
    fetch(new URL('../data/fight-videos.json', import.meta.url), { cache: 'no-cache' }).then(response => (response.ok ? response.json() : null)),
    recentVideos(),
  ])
    .then(([data, recent]) => { useFightVideos(data); addRecentVideos(recent); return true; })
    .catch(() => { loading = null; return false; });
  return loading;
}
export const fightVideosLoaded = () => videos !== null;

// Full fights of the UFC channels come first, in the visitor's language. Eurosport España (UFC broadcaster in Spain)
// publishes summaries: they have their own «Ver resumen» button, after the full fight.
export const SUMMARY_CHANNEL = '@EurosportEspaña';
const order = { es: ['es', 'en', 'pt', 'ru', 'eurosport'], ca: ['es', 'en', 'pt', 'ru', 'eurosport'], en: ['en', 'es', 'pt', 'ru', 'eurosport'] };
const languageNames = { eurosport: 'Eurosport', en: 'English', es: 'Español', pt: 'Português', ru: 'Русский' };
const isSummary = video => video.kind === 'summary';
// One version per source: Eurosport, and each UFC channel by its commentary language.
const sourceOf = video => (video.channel === SUMMARY_CHANNEL ? 'eurosport' : video.language);
export const validId = id => /^[A-Za-z0-9_-]{11}$/.test(id);
// Whether YouTube plays a video in a country (fight-videos.json keeps its «blocked» or «allowed» list). With no
// country known only the videos that play nowhere are left out.
export function playsIn(video, country) {
  if (Array.isArray(video.allowed)) return video.allowed.length > 0 && (!country || video.allowed.includes(country));
  return !country || !(Array.isArray(video.blocked) && video.blocked.includes(country));
}

// Videos of a bout: full fights in the visitor's preferred commentary language first, then summaries.
export function videosFor(eventId, bout) {
  if (!videos || !bout) return [];
  // One video per source: the most recent upload that plays in the visitor's country (UFC re-uploads big fights
  // before rematches; a version blocked there gives way to another one, or the bout shows no video).
  const country = visitorCountry();
  const bySource = new Map();
  const stored = videos[boutVideoKey(eventId, bout.red, bout.blue)];
  for (const video of (Array.isArray(stored) ? stored : []).filter(v => v && validId(v.id) && playsIn(v, country) && !failed.has(v.id))) {
    const kept = bySource.get(sourceOf(video));
    if (!kept || String(video.publishedAt) > String(kept.publishedAt)) bySource.set(sourceOf(video), video);
  }
  const list = [...bySource.values()];
  const rank = order[getLanguage()] || order.es;
  return list.sort((a, b) => (isSummary(a) - isSummary(b)) || rank.indexOf(sourceOf(a)) - rank.indexOf(sourceOf(b)));
}

// Bouts of a card that have a video (0 until the list has loaded).
export function eventVideoCount(event) {
  if (!videos || !event?.bouts) return 0;
  return event.bouts.filter(bout => videosFor(event.id, bout).length).length;
}

const playIcon = '<svg width="12" height="12" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>';
const chevron = '<svg class="bout-video-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m6 9 6 6 6-6"/></svg>';

// A small mark on the cards of the list: «▶ 3 combates en vídeo».
export function eventVideoFlag(event) {
  const count = eventVideoCount(event);
  if (!count) return '';
  return `<p class="event-video-flag">${playIcon}<span>${count} ${count === 1 ? 'combate' : 'combates'} en vídeo</span></p>`;
}

// Quiet bars under the result, «Ver pelea completa» and/or «Ver resumen», that open the player downwards.
export function boutVideoBlock(eventId, bout, index) {
  const list = videosFor(eventId, bout);
  if (!list.length) return '';
  const player = `bout-video-player-${esc(eventId)}-${index}`;
  const full = list.find(v => !isSummary(v)), summary = list.find(isSummary);
  const button = (video, label, kind) => `<button type="button" class="bout-video-button" data-video-kind="${kind}" aria-expanded="false" aria-controls="${player}" data-video-id="${esc(video.id)}">` +
    `<span class="bout-video-icon">${playIcon}</span><span class="bout-video-label">${label}</span>${chevron}</button>`;
  return `<div class="bout-video" data-video-event="${esc(eventId)}" data-bout-video="${index}"><div class="bout-video-actions">` +
    `${full ? button(full, 'Ver pelea completa', 'full') : ''}${summary ? button(summary, 'Ver resumen', 'summary') : ''}</div>` +
    `<div class="bout-video-player" id="${player}" hidden></div></div>`;
}

export function playerHTML(eventId, bout, videoId) {
  const all = videosFor(eventId, bout);
  const current = all.find(v => v.id === videoId) || all[0];
  if (!current) return '';
  const list = all.filter(v => isSummary(v) === isSummary(current));   // Language versions of the same kind of video.
  const languages = list.length > 1 ? `<div class="bout-video-languages" role="group" aria-label="Idioma del comentario">${list.map(v =>
    `<button type="button" data-video-id="${esc(v.id)}" aria-pressed="${v.id === current.id}" translate="no">${esc(languageNames[sourceOf(v)] || v.language)}</button>`).join('')}</div>` : '';
  const origin = encodeURIComponent(globalThis.location?.origin || '');
  return `<div class="bout-video-frame"><iframe class="bout-video-iframe" data-video-id="${esc(current.id)}" src="https://www.youtube-nocookie.com/embed/${esc(current.id)}?rel=0&amp;autoplay=1&amp;enablejsapi=1&amp;origin=${origin}" ` +
    `title="${esc(`${isSummary(current) ? 'Resumen' : 'Pelea completa'}: ${bout.red} vs ${bout.blue}`)}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen loading="lazy" referrerpolicy="strict-origin-when-cross-origin"></iframe></div>` +
    `${languages}<p class="data-note">${isSummary(current) ? 'Resumen de Eurosport España en YouTube.' : 'Vídeo oficial de UFC en YouTube.'} ${youtubeLink(current.id)}</p>`;
}
const youtubeLink = id => `<a class="text-link" href="https://www.youtube.com/watch?v=${esc(id)}" target="_blank" rel="noopener">Ver en YouTube ›</a>`;

// Videos the embedded player could not play on this device (an error from YouTube): for this visit they are left
// out, so the bout uses another version or shows no video.
const failed = new Set();
export const markVideoFailed = id => failed.add(id);
export const videoFailed = id => failed.has(id);
// What the player shows when no version plays here. Code 150/101: the owner does not allow it on other sites;
// 151 and others: YouTube blocks it for this account or network (Restricted Mode on school or work accounts).
export function unavailableHTML(videoId, code) {
  const reason = [100, 101, 150].includes(code)
    ? 'YouTube no permite ver este vídeo fuera de su web.'
    : 'YouTube no permite ver este vídeo con tu cuenta o tu red (por ejemplo, el modo restringido de una cuenta del centro de estudios o del trabajo).';
  return `<p class="bout-video-unavailable">${reason} ${youtubeLink(videoId)}</p>`;
}
// The YouTube player reports its errors by postMessage once the page says it is listening (enablejsapi=1).
// onError(iframe, code) is called for an embedded fight video that fails.
export function watchPlayerErrors(onError) {
  document.addEventListener('load', event => {
    const frame = event.target;
    if (frame?.classList?.contains('bout-video-iframe')) frame.contentWindow?.postMessage(JSON.stringify({event: 'listening', id: frame.dataset.videoId, channel: 'widget'}), '*');
  }, true);
  window.addEventListener('message', event => {
    if (!/^https:\/\/www\.youtube(?:-nocookie)?\.com$/.test(event.origin) || typeof event.data !== 'string') return;
    let data;
    try { data = JSON.parse(event.data); } catch { return; }
    if (data?.event !== 'onError') return;
    const frame = [...document.querySelectorAll('.bout-video-iframe')].find(f => f.contentWindow === event.source);
    if (frame) onError(frame, Number(data.info));
  });
}

// Every linked video with its bout key (for «Desde tu última visita» on the home page).
export function videoEntries() {
  if (!videos) return [];
  return Object.entries(videos).flatMap(([key, list]) => (Array.isArray(list) ? list : []).filter(v => validId(v.id)).map(video => ({key, video})));
}
export const isSummaryVideo = video => video?.kind === 'summary';
