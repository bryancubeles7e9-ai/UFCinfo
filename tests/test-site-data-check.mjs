// The data check (tests/check-site-data.mjs) must name every entry the page would leave out, and each loader must
// keep the valid entries around a bad one instead of dropping the whole file.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const data = fileURLToPath(new URL('../assets/data/', import.meta.url));
const script = fileURLToPath(new URL('./check-site-data.mjs', import.meta.url));
const folder = mkdtempSync(join(tmpdir(), 'ufcinfo-data-'));
try {
  cpSync(data, folder, { recursive: true });
  execFileSync('node', [script, folder]);   // The published data passes as it is.
  const edit = (name, change) => {
    const file = join(folder, name), json = JSON.parse(readFileSync(file, 'utf8'));
    change(json);
    writeFileSync(file, JSON.stringify(json));
  };
  let recordId, photoId, eventId;
  edit('fighter-records.json', feed => { recordId = Object.keys(feed.records)[0]; feed.records[recordId].info = { statisticsSource: 'https://www.ufc.com/athlete/otro' }; });
  edit('fighter-photos.json', feed => { photoId = Object.keys(feed.photos)[0]; feed.photos[photoId].regular = { image: '../x.png' }; });
  edit('ufc-events.json', feed => { eventId = feed.events[0].id; feed.events[0].source = 'https://example.test'; });
  edit('ufc-rankings.json', feed => { feed.categories[0].names[0] = ''; feed.changes = [{published: null, detectedAt: '2026-12-08T00:00:00Z', categories: [{id: 'middleweight', moves: [{name: 'X', from: 1, to: 99}], entered: [], left: []}]}]; });
  let output = '';
  try { execFileSync('node', [script, folder], { stdio: 'pipe' }); } catch (error) { output = String(error.stderr); assert.equal(error.status, 1); }
  for (const expected of [`récord descartado: ${recordId}`, `fotos descartadas: ${photoId}`, `cartelera descartada: ${eventId}`, 'categoría descartada o ausente: p4p-men', 'algún cambio de posición se descartaría']) {
    assert.ok(output.includes(expected), `falta «${expected}» en:\n${output}`);
  }
} finally { rmSync(folder, { recursive: true, force: true }); }

// Loaders keep the valid entries around a bad one.
const realFetch = globalThis.fetch;
const serve = body => { globalThis.fetch = async () => ({ ok: true, text: async () => JSON.stringify(body), json: async () => structuredClone(body) }); };
{
  const { refreshEvents, eventsFeed } = await import('../assets/js/events-feed.js');
  const feed = JSON.parse(readFileSync(join(data, 'ufc-events.json'), 'utf8'));
  const bad = structuredClone(feed);
  bad.events[0].bouts = 'roto';
  bad.events.push(structuredClone(feed.events[1]));   // A repeated card is shown once.
  serve(bad);
  assert.equal(await refreshEvents(), true);
  assert.equal(eventsFeed.unavailable, false);
  const active = feed.events.filter(e => !['cancelled', 'postponed'].includes(e.status));
  assert.deepEqual(eventsFeed.events.map(e => e.id), active.map(e => e.id).filter(id => id !== feed.events[0].id));
}
{
  const { refreshFighterPhotos, validPhotoEntry } = await import('../assets/js/fighter-photos-feed.js');
  const feed = JSON.parse(readFileSync(join(data, 'fighter-photos.json'), 'utf8'));
  const [first, second] = Object.keys(feed.photos);
  const bad = structuredClone(feed);
  bad.photos[first] = { regular: { image: '../x.png' } };
  bad.photos['no-existe'] = {};
  assert.equal(validPhotoEntry(first, bad.photos[first]), false);
  assert.equal(validPhotoEntry(second, bad.photos[second]), true);
  serve(bad);
  await refreshFighterPhotos();   // Does not throw and applies the rest (true only when something changed on screen).
}
{
  const { usableRumorFeed } = await import('../assets/js/rumors.js');
  const { usableGroupFeed } = await import('../assets/js/rumor-groups.js');
  const rumors = JSON.parse(readFileSync(join(data, 'ufc-rumors.json'), 'utf8'));
  const groups = JSON.parse(readFileSync(join(data, 'ufc-rumor-groups.json'), 'utf8'));
  assert.equal(usableRumorFeed(rumors), rumors);
  assert.equal(usableGroupFeed(groups, rumors.sources), groups);
  if (groups.groups.length > 1) {
    const bad = structuredClone(groups);
    bad.groups[0].summary = null;
    assert.deepEqual(usableGroupFeed(bad, rumors.sources).groups.map(g => g.id), groups.groups.slice(1).map(g => g.id));
  }
  assert.equal(usableRumorFeed({ ...rumors, schemaVersion: 2 }), null);
}
globalThis.fetch = realFetch;
console.log('PASS: data check names left-out entries; loaders keep valid entries around a bad one');
