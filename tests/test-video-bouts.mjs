import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';

const published = new URL('../assets/data/video-bouts.json', import.meta.url);
const sample = {schemaVersion: 1, source: 'UFC', years: [2018, 2019, 2020], events: [
  {id: 'ufc-245', number: 245, title: 'UFC 245', date: '2019-12-15T03:00:00+00:00', bouts: [{red: 'Kamaru Usman', blue: 'Colby Covington', round: '5', time: '4:10'}]},
  {id: 'ufc-fight-night-phoenix-2019', title: 'UFC Fight Night', date: '2019-02-17T22:00:00+00:00', bouts: [{red: 'Francis Ngannou', blue: 'Cain Velasquez'}]},
  {id: 'tuf-28-finale-2018', title: 'UFC Fight Night', date: '2018-12-01T01:00:00+00:00', bouts: [{red: 'Kamaru Usman', blue: 'Rafael dos Anjos'}]},
  {id: 'bad id', title: 'X', date: 'nope', bouts: []},
]};
let requests = 0, answer = sample;
globalThis.fetch = async () => { requests++; if (answer instanceof Error) throw answer; return {ok: true, json: async () => answer}; };
const feed = await import('../assets/js/video-bouts.js?ok');
assert.equal(feed.videoBoutsLoaded(), false);
assert.equal(await feed.loadVideoBouts(), true);
await feed.loadVideoBouts();
assert.equal(requests, 1, 'Loaded once');
assert.deepEqual(feed.videoOnlyEvents().map(e => e.id), ['ufc-245', 'ufc-fight-night-phoenix-2019', 'tuf-28-finale-2018'], 'Invalid cards are left out');
const phoenix = feed.videoOnlyEvent('ufc-fight-night-phoenix-2019');
assert.equal(phoenix.videoOnly, true);
assert.equal(phoenix.status, 'completed');
assert.deepEqual(phoenix.bouts[0], {red: 'Francis Ngannou', blue: 'Cain Velasquez', round: '', time: ''});

// Without the file the page keeps working with the cards it has, and does not ask again.
requests = 0; answer = new Error('offline');
const missing = await import('../assets/js/video-bouts.js?missing');
assert.equal(await missing.loadVideoBouts(), false);
assert.equal(missing.videoBoutsLoaded(), true);
assert.deepEqual(missing.videoOnlyEvents(), []);
await missing.loadVideoBouts();
assert.equal(requests, 1, 'No retry loop');

// The published file (scripts/import-video-bouts.py) passes the same checks and stays out of Carteleras' seasons.
if (existsSync(published)) {
  const data = JSON.parse(readFileSync(published));
  assert.equal(data.schemaVersion, 1);
  assert.ok(data.events.length > 50, `${data.events.length} veladas`);
  for (const event of data.events) {
    assert.ok(feed.validVideoBoutEvent(event), event.id);
    assert.ok(data.years.includes(new Date(event.date).getUTCFullYear()), event.id);
  }
  const archive = JSON.parse(readFileSync(new URL('../assets/data/ufc-events-archive.json', import.meta.url)));
  for (const year of data.years) assert.ok(!(String(year) in archive.seasons), `${year} no es una temporada de Carteleras`);
}
console.log('PASS: peleas antiguas solo para vídeos: carga bajo demanda, sin reintentos en bucle y archivo validado');
