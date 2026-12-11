import { fighters, fullName } from "./data.js";
import { additionalFighters } from "./fighter-directory-data.js";
import { fighterStances } from "./fighter-stance-data.js";
import { fighterMartialBases } from "./fighter-martial-data.js";
import { escapeHTML as esc } from "./utils.js";
import { fighterPath } from "./share-paths.js";

// Keep the original objects: record/statistics refreshes share these references.
for (const fighter of additionalFighters) {
  Object.assign(fighter, fighterStances[fighter.id] || {});
  Object.assign(fighter, fighterMartialBases[fighter.id] || {});
}
export { additionalFighters };
export const directoryFighters = [...fighters, ...additionalFighters];
// The same few hundred names are looked up on every render: remember their normalized form.
const normalized = new Map();
export function normalizeFighterName(name) {
  let key = normalized.get(name);
  if (key === undefined) {
    key = name.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLocaleLowerCase("es").replace(/[^a-z0-9]/g, "");
    if (normalized.size > 5000) normalized.clear();
    normalized.set(name, key);
  }
  return key;
}
const byName = new Map();
const byId = new Map();
for (const fighter of directoryFighters) {
  byId.set(fighter.id, fighter);
  for (const name of [fullName(fighter), ...(fighter.aliases || []), ...(fighter.id === "zhang" ? ["Zhang Weili"] : [])]) {
    byName.set(normalizeFighterName(name), fighter);
  }
}
export const directoryFighterById = (id) => byId.get(id);
export const directoryFighterByName = (name) => byName.get(normalizeFighterName(name));
export function fighterNameLink(name, className = "ranking-name") {
  const fighter = directoryFighterByName(name);
  return fighter
    ? `<a translate="no" class="${esc(className)}" href="${fighterPath(fighter)}" data-profile="${esc(fighter.id)}">${esc(name)} <span>›</span></a>`
    : `<a translate="no" class="${esc(className)}" href="https://www.ufc.com/athletes" target="_blank" rel="noopener noreferrer">${esc(name)} ›</a>`;
}
