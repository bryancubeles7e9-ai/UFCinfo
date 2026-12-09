// One ranking category as published in ufc-rankings.json. Checked one by one: a bad category keeps its previous
// list on the page and the others still update (tests/check-site-data.mjs reports it).
const nameValid = n => typeof n === 'string' && n.trim().length > 0 && n.length <= 150;
export function validRankingCategory(c, ids) {
  return Boolean(c && ids.includes(c.id) &&
    (c.id.startsWith('p4p-') ? c.champion === null : nameValid(c.champion)) &&
    Array.isArray(c.names) && c.names.length >= 15 && c.names.length <= 20 &&
    c.names.every(nameValid) && new Set(c.names).size === c.names.length &&
    Array.isArray(c.ranks) && c.ranks.length === c.names.length &&
    c.ranks.every((r, i) => Number.isInteger(r) && r >= 1 && r <= 15 && r <= i + 1 && (!i || r >= c.ranks[i - 1])) &&
    Math.max(...c.ranks) === 15);
}

// «Últimos cambios» (ufc-rankings.json «changes»): each update, category and line is checked on its own, so a bad one
// is left out without hiding the rest. Position 0 is the champion.
const position = value => Number.isInteger(value) && value >= 0 && value <= 15;
const line = (item, keys) => Boolean(item && nameValid(item.name) && keys.every(key => position(item[key])));
export function validRankingChanges(changes, ids) {
  if (!Array.isArray(changes)) return [];
  return changes.slice(0, 20).flatMap(update => {
    if (!update || !Number.isFinite(Date.parse(update.detectedAt)) || !(update.published === null || typeof update.published === 'string') ||
        !Array.isArray(update.categories)) return [];
    const categories = update.categories.flatMap(c => {
      if (!c || !ids.includes(c.id)) return [];
      const list = (items, keys) => (Array.isArray(items) ? items : []).filter(item => line(item, keys));
      const moves = list(c.moves, ['from', 'to']).filter(m => m.from !== m.to), entered = list(c.entered, ['to']), left = list(c.left, ['from']);
      return moves.length || entered.length || left.length ? [{id: c.id, moves, entered, left}] : [];
    });
    return categories.length ? [{published: update.published, detectedAt: update.detectedAt, categories}] : [];
  });
}
