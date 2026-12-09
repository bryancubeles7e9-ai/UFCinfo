// Runs the page's own checks over every data file in assets/data and lists each entry the page would leave out.
// The page never drops a whole file for one bad entry (each loader keeps the valid ones), but a left-out entry is
// still a fighter, card or rumor shown with old data: this check makes it visible (exit 1) in CI and after each sync.
//   node tests/check-site-data.mjs [carpeta de datos, por defecto assets/data]
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { validRecordEntry } from '../assets/js/fighter-records-feed.js';
import { validPhotoEntry } from '../assets/js/fighter-photos-feed.js';
import { validEvent } from '../assets/js/events-feed.js';
import { validVideoBoutEvent } from '../assets/js/video-bouts.js';
import { validId } from '../assets/js/fight-videos.js';
import { validRankingCategory, validRankingChanges } from '../assets/js/ranking-validation.js';
import { usableRumorFeed, validateRumorFeed } from '../assets/js/rumors.js';
import { usableGroupFeed } from '../assets/js/rumor-groups.js';

const RANKING_IDS = ['p4p-men', 'p4p-women', 'flyweight', 'bantamweight', 'featherweight', 'lightweight', 'welterweight',
  'middleweight', 'light-heavyweight', 'heavyweight', 'strawweight-women', 'flyweight-women', 'bantamweight-women'];

const folder = process.argv[2] ? pathToFileURL(`${resolve(process.argv[2])}/`) : new URL('../assets/data/', import.meta.url);
const read = async name => JSON.parse(await readFile(new URL(name, folder), 'utf8'));
const problems = [];
const report = (file, what) => problems.push(`${file}: ${what}`);

async function check(file, run) {
  try { await run(await read(file)); } catch (error) { report(file, `no se puede leer (${error.message})`); }
}

await check('fighter-records.json', feed => {
  if (feed.schemaVersion !== 1 || feed.source !== 'UFC' || !feed.records || typeof feed.records !== 'object') return report('fighter-records.json', 'formato general no válido');
  for (const [id, entry] of Object.entries(feed.records)) if (!validRecordEntry(id, entry)) report('fighter-records.json', `récord descartado: ${id}`);
});
await check('fighter-photos.json', feed => {
  if (feed.schemaVersion !== 1 || !feed.photos || typeof feed.photos !== 'object') return report('fighter-photos.json', 'formato general no válido');
  for (const [id, variants] of Object.entries(feed.photos)) if (!validPhotoEntry(id, variants)) report('fighter-photos.json', `fotos descartadas: ${id}`);
});
await check('ufc-events.json', feed => {
  if (feed.schemaVersion !== 1 || !Number.isInteger(feed.year) || !Array.isArray(feed.events)) return report('ufc-events.json', 'formato general no válido');
  const seen = new Set();
  for (const event of feed.events) {
    if (!validEvent(event, feed.year)) report('ufc-events.json', `cartelera descartada: ${event?.id}`);
    else if (seen.has(event.id)) report('ufc-events.json', `cartelera repetida: ${event.id}`);
    seen.add(event?.id);
  }
});
await check('ufc-events-archive.json', data => {
  if (data.schemaVersion !== 1 || !data.seasons || typeof data.seasons !== 'object') return report('ufc-events-archive.json', 'formato general no válido');
  for (const [season, content] of Object.entries(data.seasons)) {
    for (const event of content?.events || []) {
      if (event?.status === 'completed' && !validEvent(event, Number(season))) report('ufc-events-archive.json', `cartelera descartada: ${season} ${event.id}`);
    }
  }
});
await check('ufc-rankings.json', feed => {
  if (!Array.isArray(feed.categories)) return report('ufc-rankings.json', 'formato general no válido');
  for (const id of RANKING_IDS) {
    const category = feed.categories.find(c => c?.id === id);
    if (!validRankingCategory(category, RANKING_IDS)) report('ufc-rankings.json', `categoría descartada o ausente: ${id}`);
  }
  // «Últimos cambios»: every update, category and line must reach the page.
  const kept = validRankingChanges(feed.changes || [], RANKING_IDS);
  const count = list => list.reduce((n, u) => n + u.categories.reduce((m, c) => m + c.moves.length + c.entered.length + c.left.length, 0), 0);
  const published = (Array.isArray(feed.changes) ? feed.changes : []).map(u => ({...u, categories: (u?.categories || []).map(c => ({
    moves: c?.moves || [], entered: c?.entered || [], left: c?.left || []}))}));
  if (feed.changes !== undefined && !Array.isArray(feed.changes)) report('ufc-rankings.json', 'cambios con formato no válido');
  else if (kept.length !== published.length || count(kept) !== count(published)) report('ufc-rankings.json', 'algún cambio de posición se descartaría');
});
await check('video-bouts.json', data => {
  if (data.schemaVersion !== 1 || !Array.isArray(data.events)) return report('video-bouts.json', 'formato general no válido');
  for (const event of data.events) if (!validVideoBoutEvent(event)) report('video-bouts.json', `cartelera descartada: ${event?.id}`);
});
await check('fight-videos.json', data => {
  if (data.schemaVersion !== 1 || !data.videos || typeof data.videos !== 'object') return report('fight-videos.json', 'formato general no válido');
  for (const [key, list] of Object.entries(data.videos)) {
    if (!Array.isArray(list)) { report('fight-videos.json', `lista no válida: ${key}`); continue; }
    for (const video of list) if (!video || !validId(video.id)) report('fight-videos.json', `vídeo descartado: ${key} ${video?.id}`);
  }
});
const rumors = await read('ufc-rumors.json').catch(() => null);
await check('ufc-rumors.json', feed => {
  if (validateRumorFeed(feed)) return;
  const usable = usableRumorFeed(feed);
  if (!usable) return report('ufc-rumors.json', 'formato general no válido');
  for (const source of feed.sources) if (!usable.sources.includes(source)) report('ufc-rumors.json', `fuente descartada: ${source?.id}`);
  for (const rumor of feed.rumors) if (!usable.rumors.includes(rumor)) report('ufc-rumors.json', `rumor descartado: ${rumor?.id}`);
});
await check('ufc-rumor-groups.json', feed => {
  const sources = usableRumorFeed(rumors)?.sources || [];
  const usable = usableGroupFeed(feed, sources);
  if (!usable) return report('ufc-rumor-groups.json', 'formato general no válido');
  for (const group of feed.groups) if (!usable.groups.includes(group)) report('ufc-rumor-groups.json', `grupo descartado: ${group?.id}`);
});

if (problems.length) {
  console.error(`La web dejaría fuera ${problems.length} dato(s) publicados:`);
  for (const problem of problems) console.error(`  - ${problem}`);
  process.exit(1);
}
console.log('Datos de la web: todas las entradas publicadas son válidas.');
