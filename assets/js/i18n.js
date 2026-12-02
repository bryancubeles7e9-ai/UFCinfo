import { redrawKeepingImages } from './keep-images.js';
// English and Catalan dictionaries live in ./i18n/dictionaries.js and load on demand.
let dictionaries = null;
let pattern = null;
let loading = null;
const locales = { es: 'es-ES', en: 'en-US', ca: 'ca-ES' };
const storageKey = 'ufcinfo-language';
let language = 'es';
// Visitors start in their browser's language (Catalan, Spanish or English; any other language → English).
// A language chosen in the selector is saved and always wins. Crawlers keep the Spanish original,
// so search engines index the site in its source language. index.html, 404.html and privacy.html repeat this rule.
export function preferredLanguage(languages = [], userAgent = '') {
  if (/bot|crawl|spider|slurp|headlesschrome|lighthouse/i.test(userAgent)) return 'es';
  for (const entry of languages) {
    const code = String(entry || '').toLowerCase().slice(0, 2);
    if (code === 'ca') return 'ca';
    if (code === 'es' || code === 'gl' || code === 'eu') return 'es';
    if (code === 'en') return 'en';
  }
  return languages.length ? 'en' : 'es';
}
try {
  const saved = globalThis.localStorage?.getItem(storageKey);
  if (Object.hasOwn(locales, saved)) language = saved;
  else if (typeof document !== 'undefined') language = preferredLanguage(navigator.languages?.length ? navigator.languages : [navigator.language], navigator.userAgent);
} catch { /* Spanish remains available without storage. */ }
export const getLanguage = () => language;
export const getLocale = () => locales[language];
const normalize = text => text.replace(/\s+/g, ' ').trim();
const escapePattern = text => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
export function loadDictionaries() {
  loading ??= import('./i18n/dictionaries.js').then(module => {
    dictionaries = module.dictionaries;
    const phrases = [...new Set([...Object.keys(dictionaries.en), ...Object.keys(dictionaries.ca)])].sort((a, b) => b.length - a.length);
    pattern = new RegExp(`(?<![\\p{L}])(?:${phrases.map(escapePattern).join('|')})(?![\\p{L}])`, 'gu');
  });
  return loading;
}
export const languageReady = () => language === 'es' ? Promise.resolve() : loadDictionaries();
// Scripts and tests without a page translate synchronously, as before.
if (typeof document === 'undefined') await loadDictionaries();
export function translate(text) {
  if (language === 'es' || !dictionaries) return text;
  const dictionary = dictionaries[language];
  const source = normalize(String(text));
  if (dictionary[source]) return String(text).replace(/\S[\s\S]*\S|\S/, dictionary[source]);
  const counted = String(text).replace(/(\d+) (combates?) en vídeo/g, (_, n, word) => language === 'ca'
    ? `${n} ${word === 'combate' ? 'combat' : 'combats'} en vídeo` : `${n} ${word === 'combate' ? 'fight' : 'fights'} on video`);
  const more = counted.replace(/Ver los (\d+) vídeos/g, (_, n) => language === 'ca' ? `Mostra els ${n} vídeos` : `Show all ${n} videos`);
  const home = more
    .replace(/Llevas (\d+) de (\d+) pronósticos/g, (_, a, b) => language === 'ca' ? `Portes ${a} de ${b} pronòstics` : `${a} of ${b} picks made`)
    .replace(/(\d+) vídeos nuevos en total\./g, (_, n) => language === 'ca' ? `${n} vídeos nous en total.` : `${n} new videos in total.`)
    .replace(/([\d.,\u00a0\u202f]+) puntos · (\d+) aciertos/g, (_, a, b) => language === 'ca' ? `${a} punts · ${b} encerts` : `${a} points · ${b} correct`);
  const mail = home
    .replace(/^Te hemos enviado un enlace a (\S+)\. Ábrelo para confirmarlo \(revisa también la carpeta de spam\)\.$/, (_, a) => language === 'ca' ? `T’hem enviat un enllaç a ${a}. Obre’l per confirmar-lo (revisa també la carpeta de correu brossa).` : `We sent a link to ${a}. Open it to confirm (check your spam folder too).`)
    .replace(/^Email confirmado: (\S+)$/, (_, a) => language === 'ca' ? `Correu confirmat: ${a}` : `Email confirmed: ${a}`);
  const translated = mail.replace(pattern, match => dictionary[match] ?? match);
  if (language === 'ca') return translated
    .replace(/(\d+) de (\d+) luchadores/g, '$1 de $2 lluitadors')
    .replace(/(\d+) publicaciones/g, '$1 publicacions')
    .replace(/(\d+) reportes/g, '$1 informes')
    .replace(/\+ campeón/g, '+ campió')
    .replace(/ frente a /g, ' contra ')
    .replace(/(\d+) años\b/g, '$1 anys');
  return translated
    .replace(/(\d+) de (\d+) luchadores/g, '$1 of $2 fighters')
    .replace(/(\d+) publicaciones/g, '$1 posts')
    .replace(/(\d+) reportes/g, '$1 reports')
    .replace(/\+ campeón/g, '+ champion')
    .replace(/ frente a /g, ' vs ')
    .replace(/(\d+) años\b/g, '$1 years')
    .replace(/ \(actual\)/g, ' (current)').replace(/ \(anterior\)/g, ' (former)');
}
export function setLanguage(next) {
  if (!Object.hasOwn(locales, next)) return false;
  language = next;
  try { globalThis.localStorage?.setItem(storageKey, next); } catch { /* Selection still works for this visit. */ }
  if (typeof document !== 'undefined') {
    document.documentElement.lang = next;
    // Translate once the dictionaries are available (immediately after the first time).
    languageReady().then(() => { if (language === next) redrawKeepingImages(); });
  }
  return true;
}

// Keep Spanish originals so switching back never translates already translated text.
// Observe new interface copy as async feeds and dialogs are rendered.
export function initializeLanguage() {
  const originals = new WeakMap();
  const excluded = 'script, style, noscript, [translate="no"], [data-no-translate]';
  const attributes = ['aria-label', 'placeholder', 'title', 'alt', 'content'];
  let observer;
  function apply(node, field, current, write) {
    let record = originals.get(node);
    if (!record) { record = {}; originals.set(node, record); }
    const previous = record[field];
    const source = previous && current === previous.output ? previous.source : current;
    const output = translate(source);
    record[field] = { source, output };
    if (output !== current) write(output);
  }
  function walk(root) {
    if (root.nodeType === Node.TEXT_NODE) {
      if (root.parentElement?.closest(excluded)) return;
      apply(root, 'text', root.nodeValue, value => { root.nodeValue = value; });
      return;
    }
    if (root.nodeType !== Node.ELEMENT_NODE || root.closest(excluded)) return;
    for (const attr of attributes) {
      if (root.hasAttribute(attr)) apply(root, attr, root.getAttribute(attr), value => root.setAttribute(attr, value));
    }
    for (const child of root.childNodes) walk(child);
  }
  const config = {subtree:true, childList:true, characterData:true, attributes:true, attributeFilter:attributes};
  // Spanish is the source language: until another language has been shown there is nothing to walk.
  let translated = language !== 'es';
  function update(roots = [document.documentElement]) {
    observer.disconnect();
    if (language !== 'es') translated = true;
    if (translated) for (const root of roots) if (root.isConnected) walk(root);
    document.documentElement.lang = language;
    document.querySelector('#language-select').value = language;
    observer.observe(document.documentElement, config);
  }
  observer = new MutationObserver(records => {
    const roots = new Set();
    for (const record of records) {
      if (record.type === 'childList') for (const node of record.addedNodes) roots.add(node);
      else roots.add(record.target);
    }
    update(roots);
  });
  document.querySelector('#language-select').addEventListener('change', event => setLanguage(event.target.value));
  document.addEventListener('ufcinfo:language-changed', () => update());
  update();
  // English or Catalan saved from a previous visit: translate as soon as the dictionaries arrive,
  // then show the page (index.html hides it meanwhile to avoid a flash of Spanish).
  languageReady().then(() => update()).finally(() => document.documentElement.classList.remove('i18n-pending'));
}
