import { directoryFighters } from './fighter-directory.js';
import { fighterInfo } from './fighter-info-data.js';

const statKeys = new Set(['strikesLanded', 'strikesAbsorbed', 'takedownAverage', 'submissionAverage',
  'strikingDefense', 'takedownDefense', 'knockdownAverage', 'strikingAccuracy', 'takedownAccuracy',
  'koWins', 'submissionWins', 'firstRoundFinishes']);
const percentages = new Set(['strikingDefense', 'takedownDefense', 'strikingAccuracy', 'takedownAccuracy']);
// UFC Stats fills core statistics only when the official UFC profile omits them.
const ufcStatsProfile = /^http:\/\/ufcstats\.com\/fighter-details\/[a-f0-9]{16}$/;
function validStats(entry, fighter) {
  if (entry.info === undefined) return true;
  const info = entry.info;
  return info && typeof info === 'object' && !Array.isArray(info) &&
    (info.statisticsSource === fighter.source || ufcStatsProfile.test(info.statisticsSource)) && /^\d{4}-\d{2}-\d{2}$/.test(info.statisticsConsulted) &&
    ['strikesLanded', 'strikesAbsorbed', 'takedownAverage', 'submissionAverage'].every(key => Number.isFinite(info[key])) &&
    Object.entries(info).every(([key, value]) => ['statisticsSource', 'statisticsConsulted'].includes(key) ||
      (statKeys.has(key) && typeof value === 'number' && Number.isFinite(value) && value >= 0 && (!percentages.has(key) || value <= 100)));
}

const byId = new Map(directoryFighters.map(fighter => [fighter.id, fighter]));
export const validRecordEntry = (id, entry) => byId.has(id) && entry?.source === 'UFC' &&
  /^\d{1,3}-\d{1,3}-\d{1,3}$/.test(entry.record) && validStats(entry, byId.get(id)) && Number.isFinite(Date.parse(entry.updatedAt));
let lastText = null;
export async function refreshFighterRecords() {
  try {
    const response = await fetch(new URL('../data/fighter-records.json', import.meta.url), { cache:'no-cache' });
    if (!response.ok) return false;
    const text = await response.text();
    if (text === lastText) return false;   // Unchanged since the last check: nothing to redraw.
    const feed = JSON.parse(text);
    if (feed.schemaVersion !== 1 || feed.source !== 'UFC' ||
        !feed.records || typeof feed.records !== 'object' || Array.isArray(feed.records)) return false;
    // Each profile is checked on its own: one invalid entry is left out, never the whole file (a single profile with
    // an outdated statistics address once kept every official record off the site).
    const updates = Object.entries(feed.records).filter(([id, entry]) => validRecordEntry(id, entry));
    for (const [id, entry] of updates) {
      byId.get(id).record = entry.record;
      byId.get(id).recordSource = 'UFC.com';
      byId.get(id).recordConsultedAt = entry.updatedAt;
      if (entry.info) {
        const fighter = byId.get(id);
        const info = fighter.info || fighterInfo[id] || {};
        Object.assign(info, entry.info);
        fighter.info = info;
        if (fighterInfo[id]) Object.assign(fighterInfo[id], entry.info);
      }
    }
    lastText = text;
    return updates.length > 0;
  } catch {
    return false;
  }
}
