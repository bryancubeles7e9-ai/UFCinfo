import { escapeHTML } from './utils.js';

// England, Scotland and Wales have no ISO country code: their names are given here.
const special = {
  EN: {es: 'Inglaterra', en: 'England', ca: 'Anglaterra'},
  SC: {es: 'Escocia', en: 'Scotland', ca: 'Escòcia'},
  WL: {es: 'Gales', en: 'Wales', ca: 'Gal·les'},
};
special.SF = special.SC;   // UFC.com writes Scotland «SF» on some profiles.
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

// Flags as small images (assets/images/flags/, 48×36 WebP made from the MIT «flag-icons» set; see its LICENSE there):
// flag emoji do not show in Chrome on Windows. UFC.com marks Scotland «SF» on some fighters. Two nationalities
// («ES · GE») give both flags; a country without an image gives none rather than a broken picture.
const FLAGS = new Set('af al am ar at au aw az be bh bo br ca ch cl cm cn co cu cz de do ec en es fi fr gb ge gy hr ht id ie iq it jm jp kg kr kz lt ma md me mm mn mx ng nl nz pa pe ph pl pr ps pt ro rs ru sc se sk sv th tj tr ua ug us uz ve wl za zw'.split(' '));
const FLAG_ALIASES = {SF: 'sc'};
export function flagCodes(fighter) {
  return String(fighter?.code || '').toUpperCase().split(/\s*·\s*/)
    .map(code => FLAG_ALIASES[code] || code.toLowerCase()).filter(code => FLAGS.has(code));
}
export function countryFlag(fighter) {
  return flagCodes(fighter).map(code => `<img class="country-flag" src="assets/images/flags/${code}.webp" alt="" width="24" height="18" loading="lazy" decoding="async">`).join('');
}
