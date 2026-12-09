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
