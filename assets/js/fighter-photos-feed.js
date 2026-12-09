import { directoryFighters } from './fighter-directory.js';
const byId = new Map(directoryFighters.map(f => [f.id, f]));
function photoMode(fighter) {
  const current = (fighter.championships || []).filter(b => b.status === 'current');
  return current.some(b => b.type === 'undisputed') ? 'champion' : current.some(b => b.name === 'BMF') ? 'bmf' : 'regular';
}
const original = new Map(directoryFighters.map(f => [f.id, {image:f.image, mode:photoMode(f)}]));
let snapshot = null, lastText = null;
function validPhoto(photo) {
  if (!photo || !Number.isFinite(Date.parse(photo.consultedAt))) return false;
  if (photo.image !== undefined && !/^assets\/images\/(?:fighter-variants\/[a-f0-9]{64}\.(?:png|jpg|webp)|fighters\/[a-z0-9-]+\.(?:png|webp))$/.test(photo.image)) return false;
  try {
    const url = new URL(photo.url), source = new URL(photo.sourceUrl);
    return url.protocol === 'https:' && source.protocol === 'https:' &&
      (photo.source === 'UFC' ? url.hostname === 'www.ufc.com' && url.pathname.startsWith('/images/') &&
        source.hostname === 'www.ufc.com' && source.pathname.startsWith('/athlete/') :
       photo.source === 'ESPN' && url.hostname === 'a.espncdn.com' && /^\/i\/headshots\/mma\/players\/full\/\d+\.png$/.test(url.pathname) &&
        source.hostname === 'www.espn.com' && source.pathname.startsWith('/mma/fighter/'));
  } catch { return false; }
}
export function applyFighterPhotos() {
  if (!snapshot) return false;
  for (const [id, variants] of Object.entries(snapshot.photos)) {
    const fighter = byId.get(id);
    const mode = photoMode(fighter);
    const photo = variants[mode] || variants.regular;
    if (photo) {
      fighter.image = photo.image || photo.url;
      fighter.photoCredit = photo.source;
      fighter.photoConsultedAt = photo.consultedAt;
    } else {
      const fallback = original.get(id);
      fighter.image = !variants.pendingNeutral && fallback.mode === mode ? fallback.image : '';
      fighter.photoCredit = 'UFC';
    }
  }
  return true;
}
export function validPhotoEntry(id, variants) {
  return byId.has(id) && Boolean(variants) && typeof variants === 'object' && !Array.isArray(variants) &&
    (variants.pendingNeutral === undefined || typeof variants.pendingNeutral === 'boolean') &&
    ['champion', 'regular', 'bmf'].every(key => variants[key] === undefined || validPhoto(variants[key]));
}
export async function refreshFighterPhotos() {
  try {
    const response = await fetch(new URL('../data/fighter-photos.json', import.meta.url), {cache:'no-cache'});
    if (!response.ok) return false;
    const text = await response.text();
    if (text === lastText) return false;   // Unchanged since the last check: nothing to redraw.
    const feed = JSON.parse(text);
    if (feed.schemaVersion !== 1 || !feed.photos || typeof feed.photos !== 'object' || Array.isArray(feed.photos)) return false;
    // Check each fighter on its own: a bad entry keeps that fighter's previous photos, never blocks the whole file.
    feed.photos = Object.fromEntries(Object.entries(feed.photos).flatMap(([id, variants]) =>
      validPhotoEntry(id, variants) ? [[id, variants]] : snapshot?.photos[id] ? [[id, snapshot.photos[id]]] : []));
    snapshot = feed;
    lastText = text;
    return applyFighterPhotos();
  } catch { return false; }
}
