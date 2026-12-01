// Small copies of the local fighter photos (assets/images/thumbs/, 240 px wide, made by scripts/optimize-images.py)
// for the places that show a fighter small. The full photo stays in data-full: if a thumbnail is missing (a photo
// added by hand without running the script), the page's image error handler loads the full one instead.
const LOCAL = /^assets\/images\/(fighters|fighter-variants)\/([a-z0-9-]+)\.(?:png|jpe?g|webp)$/;
const escape = value => String(value).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);

export function thumbPhoto(src) {
  const match = LOCAL.exec(src || '');
  return match ? `assets/images/thumbs/${match[1]}/${match[2]}.webp` : src;
}
// The src attribute (escaped) for a small photo, with the full one kept as fallback.
export function thumbSrcAttributes(src) {
  const thumb = thumbPhoto(src);
  return thumb === src ? `src="${escape(src)}"` : `src="${escape(thumb)}" data-full="${escape(src)}"`;
}
