// Full fights on the official UFC YouTube channels, linked to past bouts by scripts/sync-fight-videos.py
// (assets/data/fight-videos.json). The list loads when a finished card is opened; the YouTube player
// itself loads only when the visitor presses «Ver pelea completa» (youtube-nocookie.com).
import { escapeHTML as esc } from './utils.js';
import { getLanguage } from './i18n.js';

let videos = null;
let loading = null;

// Same key as the detector: event + both names without accents, apostrophes or punctuation, sorted.
const plain = name => String(name).toLowerCase().replace(/['’`´]/g, '').normalize('NFKD').replace(/[̀-ͯ]/g, '')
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

const order = { es: ['es', 'en', 'pt', 'ru'], ca: ['es', 'en', 'pt', 'ru'], en: ['en', 'es', 'pt', 'ru'] };
const languageNames = { en: 'English', es: 'Español', pt: 'Português', ru: 'Русский' };
const validId = id => /^[A-Za-z0-9_-]{11}$/.test(id);

// Videos of a bout, in the visitor's preferred commentary language first.
export function videosFor(eventId, bout) {
  if (!videos || !bout) return [];
  const list = (videos[boutVideoKey(eventId, bout.red, bout.blue)] || []).filter(v => validId(v.id));
  const rank = order[getLanguage()] || order.es;
  return [...list].sort((a, b) => rank.indexOf(a.language) - rank.indexOf(b.language));
}

export function boutVideoBlock(eventId, bout, index) {
  const list = videosFor(eventId, bout);
  if (!list.length) return '';
  return `<div class="bout-video" data-bout-video="${index}"><button type="button" class="text-link bout-video-button" aria-expanded="false" data-video-id="${esc(list[0].id)}">` +
    `<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8 5v14l11-7z" fill="currentColor"/></svg><span>Ver pelea completa</span></button>` +
    `<div class="bout-video-player" hidden></div></div>`;
}

export function playerHTML(eventId, bout, videoId) {
  const list = videosFor(eventId, bout);
  const current = list.find(v => v.id === videoId) || list[0];
  if (!current) return '';
  const languages = list.length > 1 ? `<div class="bout-video-languages" role="group" aria-label="Idioma del comentario">${list.map(v =>
    `<button type="button" data-video-id="${esc(v.id)}" aria-pressed="${v.id === current.id}" translate="no">${esc(languageNames[v.language] || v.language)}</button>`).join('')}</div>` : '';
  return `<div class="bout-video-frame"><iframe src="https://www.youtube-nocookie.com/embed/${esc(current.id)}?rel=0&amp;autoplay=1" ` +
    `title="${esc(`Pelea completa: ${bout.red} vs ${bout.blue}`)}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen loading="lazy" referrerpolicy="strict-origin-when-cross-origin"></iframe></div>` +
    `${languages}<p class="data-note">Vídeo oficial de UFC en YouTube.</p>`;
}
