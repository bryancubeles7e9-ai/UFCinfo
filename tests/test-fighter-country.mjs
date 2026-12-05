import assert from 'node:assert/strict';
import { additionalFighters } from '../assets/js/fighter-directory-data.js';
import { countryBadge, countryLabel, countryFlag } from '../assets/js/fighter-country.js';

assert.equal(countryBadge({birthplace: 'Brazil'}), '');
assert.equal(countryBadge({country: 'Brazil'}), '');
assert.ok(!countryBadge({}).includes('UFC'));
assert.equal(countryLabel({code: 'BR', country: 'Brazil', countrySource: 'official'}), 'Brasil');
assert.equal(countryLabel({code: 'EN', country: 'England', countrySource: 'official'}, 'ca'), 'Anglaterra');
assert.ok(countryBadge({code: 'ES · GE', country: 'España / Georgia'}).includes('ES · GE'));
for (const fighter of additionalFighters) {
  if (!fighter.code) continue;
  assert.match(fighter.countrySource, /^https:\/\/www\.ufc\.com\/(?:event|news|athlete)\//);
  assert.ok(fighter.countryConsulted);
  assert.ok(countryBadge(fighter).includes(fighter.code));
}
// England, Scotland and Wales are translated even without a country source; flags, including two nationalities.
assert.equal(countryLabel({country: 'England', code: 'EN'}, 'es-ES'), 'Inglaterra');
assert.equal(countryLabel({country: 'England', code: 'EN'}, 'ca'), 'Anglaterra');
assert.match(countryFlag({code: 'ES'}), /src="assets\/images\/flags\/es\.webp"/);
assert.equal((countryFlag({code: 'ES · GE'}).match(/<img/g) || []).length, 2, 'Two nationalities, two flags');
assert.match(countryFlag({code: 'EN'}), /flags\/en\.webp/);
assert.match(countryFlag({country: 'Scotland', code: 'SF'}), /flags\/sc\.webp/);
assert.equal(countryLabel({country: 'Scotland', code: 'SF'}, 'es'), 'Escocia');
assert.equal(countryFlag({code: 'XX'}), '', 'No image, no broken picture');
// Every nationality of the catalogue has its flag image.
const { existsSync } = await import('node:fs');
const { flagCodes } = await import('../assets/js/fighter-country.js');
for (const fighter of additionalFighters.filter(f => f.code)) {
  const codes = String(fighter.code).split(/\s*·\s*/);
  assert.equal(flagCodes(fighter).length, codes.length, `${fighter.id}: ${fighter.code}`);
  for (const code of flagCodes(fighter)) assert.ok(existsSync(new URL(`../assets/images/flags/${code}.webp`, import.meta.url)), code);
}
assert.equal(countryFlag({}), '');
console.log(`PASS: country labels, languages, missing data and ${additionalFighters.filter(f => f.code).length} verified sources`);
