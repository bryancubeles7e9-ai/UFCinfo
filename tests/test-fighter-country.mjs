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
assert.equal(countryFlag({code: 'ES'}), '🇪🇸');
assert.equal(countryFlag({code: 'ES · GE'}), '🇪🇸🇬🇪');
assert.equal(countryFlag({code: 'EN'}), '\u{1F3F4}\u{E0067}\u{E0062}\u{E0065}\u{E006E}\u{E0067}\u{E007F}');
assert.equal(countryFlag({}), '');
console.log(`PASS: country labels, languages, missing data and ${additionalFighters.filter(f => f.code).length} verified sources`);
