// Videos YouTube does not play in the visitor's country are left out, and another version is used when there is one.
import assert from 'node:assert/strict';
import { countryFrom } from '../assets/js/visitor-country.js';
globalThis.localStorage = { getItem() {}, setItem() {} };

assert.equal(countryFrom({timeZone: 'Europe/Madrid'}), 'ES');
assert.equal(countryFrom({timeZone: 'Atlantic/Canary'}), 'ES');
assert.equal(countryFrom({timeZone: 'America/Mexico_City', languages: ['es-ES']}), 'MX', 'The time zone wins over the language');
assert.equal(countryFrom({timeZone: 'Etc/UTC', languages: ['es', 'es-AR']}), 'AR', 'Unknown zone: region of the language');
assert.equal(countryFrom({timeZone: 'Etc/UTC', languages: ['es']}), null);

const { playsIn, useFightVideos, videosFor, markVideoFailed, unavailableHTML } = await import('../assets/js/fight-videos.js?country');
assert.equal(playsIn({id: 'x'}, 'ES'), true);
assert.equal(playsIn({blocked: ['ES', 'FR']}, 'ES'), false);
assert.equal(playsIn({blocked: ['FR']}, 'ES'), true);
assert.equal(playsIn({allowed: ['US']}, 'ES'), false);
assert.equal(playsIn({allowed: ['US', 'ES']}, 'ES'), true);
assert.equal(playsIn({blocked: ['ES']}, null), true, 'Unknown country: nothing left out');
assert.equal(playsIn({allowed: []}, null), false, 'A video that plays nowhere is always left out');

// In this test the country is unknown (UTC, no language region): only the video that plays nowhere goes.
useFightVideos({schemaVersion: 1, videos: {'ufc-308|ilia topuria|max holloway': [
  {id: 'AAAAAAAAAAA', language: 'es', channel: '@UFCEspanol', publishedAt: '2025-01-01', allowed: []},
  {id: 'BBBBBBBBBBB', language: 'es', channel: '@UFCEspanol', publishedAt: '2024-12-01'},
  {id: 'CCCCCCCCCCC', language: 'en', channel: '@ufc', publishedAt: '2024-12-02', blocked: ['ES']},
]}});
const bout = {red: 'Ilia Topuria', blue: 'Max Holloway'};
assert.deepEqual(videosFor('ufc-308', bout).map(v => v.id), ['BBBBBBBBBBB', 'CCCCCCCCCCC'],
  'The older Spanish upload replaces the newer one that plays nowhere');
// A version the player could not play on this device (YouTube error) gives way to the next one.
markVideoFailed('BBBBBBBBBBB');
assert.deepEqual(videosFor('ufc-308', bout).map(v => v.id), ['CCCCCCCCCCC']);
assert.match(unavailableHTML('CCCCCCCCCCC', 151), /modo restringido.*youtube\.com\/watch\?v=CCCCCCCCCCC/);
assert.match(unavailableHTML('CCCCCCCCCCC', 150), /fuera de su web/);
console.log('PASS: vídeos según el país del visitante, versión alternativa si el reproductor falla y aviso con enlace a YouTube');
