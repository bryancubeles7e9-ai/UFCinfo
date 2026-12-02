// Redraws that rebuild whole lists (a language or units change) would replace every photo on screen with a new
// <img> of the same address, which the browser shows blank for a moment. Around such a redraw, the photos already
// loaded are put back wherever the same address appears again, taking the new element's attributes (its translated
// alt text, classes…), so they never reload.
export function keepImages(redraw) {
  const loaded = new Map();
  for (const img of document.querySelectorAll('img')) {
    const src = img.getAttribute('src');
    if (!src || !img.complete || !img.naturalWidth) continue;
    if (!loaded.has(src)) loaded.set(src, []);
    loaded.get(src).push(img);
  }
  redraw();
  for (const img of document.querySelectorAll('img')) {
    const list = loaded.get(img.getAttribute('src'));
    if (!list || list.includes(img)) continue;            // Not seen before, or still the same element.
    const old = list.find(candidate => !candidate.isConnected);
    if (!old) continue;
    list.splice(list.indexOf(old), 1);
    for (const {name} of [...old.attributes]) if (!img.hasAttribute(name)) old.removeAttribute(name);
    for (const {name, value} of [...img.attributes]) if (name !== 'src' && old.getAttribute(name) !== value) old.setAttribute(name, value);
    img.replaceWith(old);
  }
}
// The page-wide redraw event (language, units, data that arrives later), with the photos kept.
export function redrawKeepingImages() {
  keepImages(() => document.dispatchEvent(new Event('ufcinfo:language-changed')));
}
