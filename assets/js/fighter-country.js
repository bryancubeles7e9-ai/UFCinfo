import { escapeHTML } from './utils.js';

// England, Scotland and Wales have no ISO country code: their names (and flags) are given here.
const special = {
  EN: {es: 'Inglaterra', en: 'England', ca: 'Anglaterra', flag: 'eng'},
  SC: {es: 'Escocia', en: 'Scotland', ca: 'Escòcia', flag: 'sct'},
  WL: {es: 'Gales', en: 'Wales', ca: 'Gal·les', flag: 'wls'},
};
export function countryLabel(fighter, locale = 'es') {
  if (!fighter.country || !fighter.code) return '';
  // Before the source check: some profiles keep the English name («England») without a source.
  if (special[fighter.code]) return special[fighter.code][String(locale).slice(0, 2)] || fighter.country;
  if (!fighter.countrySource) return fighter.country;
  try {
    return new Intl.DisplayNames([locale], {type: 'region', fallback: 'none'}).of(fighter.code) || fighter.country;
  } catch {
    return fighter.country;
  }
}

export function countryBadge(fighter, locale = 'es') {
  const label = countryLabel(fighter, locale);
  if (!label) return '';
  return `<span class="portrait-number" title="${escapeHTML(label)}" aria-label="${escapeHTML(label)}">${escapeHTML(fighter.code)}</span>`;
}

// The flag as an emoji (systems without flag emoji show the two letters instead, which still read well).
// Two nationalities («ES · GE») give both flags.
export function countryFlag(fighter) {
  return String(fighter?.code || '').toUpperCase().split(/\s*·\s*/).map(code => {
    if (special[code]) return String.fromCodePoint(0x1F3F4, ...['g', 'b', ...special[code].flag].map(c => 0xE0000 + c.charCodeAt(0)), 0xE007F);
    return /^[A-Z]{2}$/.test(code) ? String.fromCodePoint(...[...code].map(c => 0x1F1E6 + c.charCodeAt(0) - 65)) : '';
  }).join('');
}
