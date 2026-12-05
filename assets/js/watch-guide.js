// «Dónde verla»: the official broadcaster in the visitor's country (visitor-country.js: time zone, no location).
// Only official, licensed services. Rights change often: this table is reviewed by hand (consulted below, with its
// sources); a country not listed, or one whose sources disagree (Canada), gets UFC's own page for the card, which
// lists the broadcaster of each country.
// Sources (consulted 5 Dec 2026): Eurosport España and MMA.ES (Spain: HBO Max, Eurosport 2 a selection);
// Paramount/UFC announcements (USA from 2026; Latin America, Brazil and Australia from 2026); TNT Sports (UK, IE).
export const WATCH_CONSULTED = '2026-12-05';
const paramount = {name: 'Paramount+', url: 'https://www.paramountplus.com/'};
export const BROADCASTERS = {
  ES: [{name: 'HBO Max', url: 'https://www.hbomax.com/es/es', note: {es: 'todas las veladas', en: 'every event', ca: 'totes les vetllades'}},
       {name: 'Eurosport 2', url: 'https://www.eurosport.es/mma/', note: {es: 'una selección', en: 'a selection', ca: 'una selecció'}}],
  US: [{...paramount, note: {es: 'y algunas numeradas en CBS', en: 'and some numbered events on CBS', ca: 'i algunes numerades a CBS'}}],
  GB: [{name: 'TNT Sports', url: 'https://www.tntsports.co.uk/mma/', note: {es: 'numeradas: TNT Sports Box Office', en: 'numbered events: TNT Sports Box Office', ca: 'numerades: TNT Sports Box Office'}}],
  IE: [{name: 'TNT Sports', url: 'https://www.tntsports.co.uk/mma/'}],
  AU: [paramount],
  ...Object.fromEntries(['MX', 'AR', 'CL', 'CO', 'PE', 'VE', 'EC', 'UY', 'PY', 'BO', 'CR', 'PA', 'GT', 'SV', 'HN', 'NI', 'DO', 'PR', 'BR']
    .map(code => [code, [paramount]])),
};

export function broadcastersFor(country) {
  return BROADCASTERS[country] || [];
}
