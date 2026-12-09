import assert from 'node:assert/strict';
import { directoryFighters } from '../assets/js/fighter-directory.js';
import { fighterInfo } from '../assets/js/fighter-info-data.js';
import { refreshFighterRecords } from '../assets/js/fighter-records-feed.js';
const fighter = directoryFighters.find(f => f.id === 'topuria');
const gym = fighterInfo.topuria.gym;
let entry = {record: '18-1-0', source: 'UFC', updatedAt: '2026-10-12T09:47:00Z', info: {strikesLanded: 5, strikesAbsorbed: 2,
  takedownAverage: 0, submissionAverage: 0.2, statisticsSource: fighter.source, statisticsConsulted: '2026-10-12'}};
globalThis.fetch = async () => ({ok: true, text: async () => JSON.stringify({schemaVersion: 1, source: 'UFC', records: {topuria: entry}})});
assert.equal(await refreshFighterRecords(), true);
assert.equal(fighter.record, '18-1-0');
assert.equal(fighterInfo.topuria.strikesLanded, 5);
assert.equal(fighterInfo.topuria.takedownAverage, 0);
assert.equal(fighterInfo.topuria.gym, gym);
assert.equal(await refreshFighterRecords(), false, 'the same file again changes nothing, so the page is not redrawn');
entry = {...entry, record: '19-1-0', info: {...entry.info, strikingAccuracy: 150}};
assert.equal(await refreshFighterRecords(), false);
assert.equal(fighter.record, '18-1-0');
entry = {...entry, record: '18-1-0', info: {...entry.info, strikingAccuracy: 50, statisticsSource: 'http://ufcstats.com/fighter-details/0123456789abcdef'}};
assert.equal(await refreshFighterRecords(), true, 'UFC Stats profile accepted as statistics source');
entry = {...entry, info: {...entry.info, statisticsSource: 'https://example.com/stats'}};
assert.equal(await refreshFighterRecords(), false, 'other statistics sources are rejected');
// One invalid profile is left out on its own: the others still get their official record.
const other = directoryFighters.find(f => f.id === 'pereira');
globalThis.fetch = async () => ({ok: true, text: async () => JSON.stringify({schemaVersion: 1, source: 'UFC', records: {
  topuria: {...entry, record: '20-1-0', info: {...entry.info, statisticsSource: 'https://www.ufc.com/athlete/old-address'}},
  pereira: {record: '99-0-0', source: 'UFC', updatedAt: '2026-12-09T07:00:00Z'}}})});
assert.equal(await refreshFighterRecords(), true);
assert.equal(other.record, '99-0-0', 'the valid profile is applied');
assert.equal(fighter.record, '18-1-0', 'the invalid one keeps its previous record');
globalThis.fetch = async () => {throw new Error('offline');};
assert.equal(await refreshFighterRecords(), false);
assert.equal(fighterInfo.topuria.strikesLanded, 5);
console.log('PASS: records and stats update together; one invalid profile never blocks the others; an unchanged file skips the redraw; invalid feed and network failures preserve prior data');
