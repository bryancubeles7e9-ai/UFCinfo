import { synchronizeChampionships, synchronizeDivisions } from "../assets/js/fighter-championships.js";
globalThis.synchronizeChampionships = synchronizeChampionships;
globalThis.synchronizeDivisions = synchronizeDivisions;
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { directoryFighters, directoryFighterByName, fighterNameLink } from '../assets/js/fighter-directory.js';
import { escapeHTML } from '../assets/js/utils.js';
globalThis.rankingDirectory = { directoryFighterByName, fighterNameLink };
globalThis.rankingPath = (await import('../assets/js/share-paths.js')).rankingPath;
Object.assign(globalThis, await import('../assets/js/ranking-validation.js'));
let code = await readFile(new URL('../assets/js/rankings.js', import.meta.url), 'utf8');
code = code.replace(/^import .*;\n/gm, '').replace("new URL('../data/ufc-rankings.json', import.meta.url)", "new URL('https://example.test/rankings.json')");
code = "const synchronizeChampionships = globalThis.synchronizeChampionships; const synchronizeDivisions = globalThis.synchronizeDivisions; const {directoryFighterByName, fighterNameLink} = globalThis.rankingDirectory; const getLocale = () => 'es-ES'; const fighters = []; const esc = s => s; const $ = s => globalThis.rankingElements.get(s); const document = {addEventListener() {}}; const setInterval = () => {}; const enterRankings = () => {}; const rankingPath = globalThis.rankingPath; const {validRankingCategory, validRankingChanges} = globalThis;\n" + code;
const { refreshRankings, rankingCategories, rankingSnapshot, initializeRankings, moveBadge } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
const feed = JSON.parse(await readFile(new URL('../assets/data/ufc-rankings.json', import.meta.url)));
for (const category of feed.categories) {
  assert.ok(category.names.length >= 15);
  assert.equal(Math.max(...category.ranks), 15);
}
let options;
globalThis.fetch = async (_, opts) => { options = opts; return {ok: true, json: async () => feed}; };
assert.equal(await refreshRankings(), true);
assert.equal(options.cache, 'no-cache');
assert.equal(rankingSnapshot.synchronizedAt, feed.synchronizedAt);
const previous = JSON.stringify(rankingCategories);
const previousBelts = JSON.stringify(directoryFighters.map(f => f.championships));
// A whole-file problem: nothing changes.
for (const mutate of [f => f.source = 'https://example.test', f => f.synchronizedAt = 'invalid', f => f.categories = {}, f => f.categories.forEach(c => c.ranks[0] = 99)]) {
  const invalid = structuredClone(feed); mutate(invalid);
  globalThis.fetch = async () => ({ok: true, json: async () => invalid});
  assert.equal(await refreshRankings(), false);
  assert.equal(JSON.stringify(rankingCategories), previous);
  assert.equal(JSON.stringify(directoryFighters.map(f => f.championships)), previousBelts);
}
// One bad category keeps its previous list; it never blocks the others.
for (const mutate of [f => f.categories.pop(), f => { f.categories[0].names = f.categories[0].names.slice(0, 10); f.categories[0].ranks = f.categories[0].ranks.slice(0, 10); }, f => f.categories[0].names[0] = '', f => f.categories[0].ranks[0] = 99, f => f.categories[0].ranks[1] = 5]) {
  const invalid = structuredClone(feed); mutate(invalid);
  globalThis.fetch = async () => ({ok: true, json: async () => invalid});
  assert.equal(await refreshRankings(), true);
  assert.equal(JSON.stringify(rankingCategories), previous);
}
{
  const mixed = structuredClone(feed);
  mixed.categories[0].names[0] = '';
  mixed.categories[1].names[0] = 'Otro líder';
  globalThis.fetch = async () => ({ok: true, json: async () => mixed});
  assert.equal(await refreshRankings(), true);
  assert.equal(JSON.stringify(rankingCategories[0]), JSON.stringify(JSON.parse(previous)[0]));
  assert.equal(rankingCategories.find(c => c.id === mixed.categories[1].id).names[0], 'Otro líder');
  globalThis.fetch = async () => ({ok: true, json: async () => feed});
  assert.equal(await refreshRankings(), true);
  assert.equal(JSON.stringify(rankingCategories), previous);
}
globalThis.fetch = async () => { throw Error('Unavailable'); };
assert.equal(await refreshRankings(), false);
assert.equal(JSON.stringify(rankingCategories), previous);
const changed = structuredClone(feed);
changed.categories[0].names[0] = 'New leader';
globalThis.fetch = async () => ({ok: true, json: async () => changed});
assert.equal(await refreshRankings(), true);
assert.equal(rankingCategories[0].names[0], 'New leader');
console.log('PASS: rankings refresh, validation, preservation on failure, recovery');

assert.equal(rankingCategories.length, 13);
assert.equal(rankingCategories.filter(c => !c.id.startsWith('p4p-')).length, 11);
const elements = new Map();
globalThis.rankingElements = elements;
for (const selector of ['#ranking-category', '#ranking-source-date', '#ranking-search', '#ranking-local-only', '#ranking-category-title', '#ranking-category-description', '#ranking-leader', '#ranking-result-count', '#ranking-table-body', '#ranking-table', '#ranking-empty', '#ranking-clear', '#ranking-share', '#ranking-changes']) {
  // Elements also carry dataset: the share button keeps the category's address there.
  elements.set(selector, {value: '', checked: false, dataset: {}, listeners: {}, addEventListener(type, callback) { this.listeners[type] = callback; }});
}
initializeRankings();
await new Promise(resolve => setImmediate(resolve));
assert.equal((elements.get('#ranking-category').innerHTML.match(/<option /g) || []).length, 13);
for (const category of rankingCategories) {
  elements.get('#ranking-category').value = category.id;
  elements.get('#ranking-category').listeners.change();
  assert.equal(elements.get('#ranking-category-title').textContent, category.label);
  assert.match(elements.get('#ranking-share').dataset.sharePath, /^\/rankings\/[a-z0-9-]+$/);
  assert.equal(elements.get('#ranking-table').hidden, false);
  for (const name of category.names) assert.ok(elements.get('#ranking-table-body').innerHTML.includes(escapeHTML(name)));
}
const tied = structuredClone(feed);
tied.categories[0].ranks[3] = 3;
globalThis.fetch = async () => ({ok: true, json: async () => tied});
assert.equal(await refreshRankings(), true);
elements.get('#ranking-category').value = tied.categories[0].id;
elements.get('#ranking-category').listeners.change();
const table = elements.get('#ranking-table-body').innerHTML;
assert.equal((table.match(/>03<\/span>/g) || []).length, 2);
for (const name of tied.categories[0].names.slice(2, 4)) assert.ok(table.includes(escapeHTML(name)));
console.log('PASS: all 13 dropdown categories render, including official tied positions');

// «Últimos cambios»: movements of the latest UFC update, in the table and in the side panel.
{
  const withChanges = structuredClone(feed);
  const middle = withChanges.categories.find(c => c.id === 'middleweight');
  const [first, second] = middle.names;
  withChanges.changes = [
    {published: 'Tuesday, Dec. 08', detectedAt: '2026-12-08T19:14:41+00:00', categories: [
      {id: 'middleweight', moves: [{name: first, from: 3, to: 1}, {name: second, from: 1, to: 2}, {name: 'Roto', from: 99, to: 1}],
       entered: [{name: 'Nuevo Nombre', to: 15}], left: [{name: 'Se Fue', from: 15}]},
      {id: 'no-existe', moves: [{name: 'X', from: 1, to: 2}], entered: [], left: []},
      {id: 'flyweight', moves: [{name: 'Alguien', from: 4, to: 5}], entered: [], left: []}]},
    {published: 'Tuesday, Nov. 24', detectedAt: 'roto', categories: []},
  ];
  globalThis.fetch = async () => ({ok: true, json: async () => withChanges});
  assert.equal(await refreshRankings(), true);
  assert.equal(rankingSnapshot.changes.length, 1, 'An update with a bad date is left out, the rest stays');
  assert.deepEqual(rankingSnapshot.changes[0].categories.map(c => c.id), ['middleweight', 'flyweight']);
  assert.equal(rankingSnapshot.changes[0].categories[0].moves.length, 2, 'A bad line is left out');
  elements.get('#ranking-category').value = 'middleweight';
  elements.get('#ranking-category').listeners.change();
  const body = elements.get('#ranking-table-body').innerHTML, panel = elements.get('#ranking-changes').innerHTML;
  assert.match(body, /rank-move is-up"[^>]*><span aria-hidden="true">▲2</);
  assert.match(body, /rank-move is-down"[^>]*><span aria-hidden="true">▼1</);
  assert.match(panel, /ÚLTIMOS CAMBIOS/);
  assert.match(panel, /entra en el 15/);
  assert.match(panel, /FUERA<\/span> .*Se Fue.*era 15/);
  assert.match(panel, /data-ranking-change="flyweight"/);
  elements.get('#ranking-changes').listeners.click({target: {closest: () => ({dataset: {rankingChange: 'flyweight'}})}});
  assert.equal(elements.get('#ranking-category').value, 'flyweight');
  elements.get('#ranking-category').value = 'heavyweight';
  elements.get('#ranking-category').listeners.change();
  assert.match(elements.get('#ranking-changes').innerHTML, /Sin cambios de posición/);
  assert.ok(!elements.get('#ranking-table-body').innerHTML.includes('rank-move'));
  // The title changing hands: «CAMPEÓN» and «EX-CAMPEÓN» instead of arrows.
  assert.match(moveBadge({name: 'A', from: 2, to: 0}), />CAMPEÓN</);
  assert.match(moveBadge({name: 'B', from: 0, to: 1}), />EX-CAMPEÓN</);
  console.log('PASS: latest ranking changes shown per category, bad entries left out, jump to other categories');
}
