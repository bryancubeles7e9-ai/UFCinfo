// «DEBUT UFC»: fighters with no UFC bout before the card (2021+ history or 2018–2020 bouts), never legends.
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem() {}, setItem() {} };
const form = await import('../assets/js/recent-form.js');
const { directoryFighterByName } = await import('../assets/js/fighter-directory.js');
const topuria = directoryFighterByName('Ilia Topuria'), usman = directoryFighterByName('Kamaru Usman');
assert.equal(form.isUfcDebut(topuria), false, 'Unknown until the history has loaded');
form.useHistory([{date: '2025-06-28T00:00:00Z', event: 'ufc-317', title: 'UFC 317', red: 'Ilia Topuria', blue: 'Charles Oliveira', result: 'red'}]);
form.useEarlierBouts([{id: 'ufc-245', bouts: [{red: 'Kamaru Usman', blue: 'Colby Covington'}]}]);
assert.equal(form.isUfcDebut(topuria), false);
assert.equal(form.isUfcDebut(topuria, {before: '2025-01-01T00:00:00Z'}), true, 'Before his first recorded bout');
assert.equal(form.isUfcDebut(usman), false, 'A 2018–2020 bout counts');
assert.equal(form.isUfcDebut({id: 'x', legend: true}), false);
assert.equal(form.isUfcDebut({id: 'new-fighter', first: 'New', last: 'Fighter'}), true);
assert.match(form.debutTag(), /DEBUT UFC/);
// Profile history: the oldest bout is the debut only when no earlier UFC bout is known.
const { renderFighterHistory } = await import('../assets/js/fighter-presentation.js');
const event = (id, date, red, blue) => ({id, title: id, date, status: 'completed', type: 'official', bouts: [{red, blue, winner: red}]});
const topuriaHistory = renderFighterHistory(topuria, [event('ufc-317', '2025-06-28T00:00:00Z', 'Ilia Topuria', 'Charles Oliveira'), event('ufc-308', '2024-10-26T00:00:00Z', 'Ilia Topuria', 'Max Holloway')]);
assert.equal((topuriaHistory.match(/debut-tag/g) || []).length, 1, 'Only the oldest bout');
assert.ok(topuriaHistory.lastIndexOf('debut-tag') > topuriaHistory.indexOf('Max Holloway'), 'On the oldest one');
assert.doesNotMatch(renderFighterHistory(usman, [event('ufc-286', '2023-03-18T00:00:00Z', 'Leon Edwards', 'Kamaru Usman')]), /debut-tag/, 'Usman fought in 2018–2020');
console.log('PASS: aviso de debut en UFC: sin combates previos en UFC, nunca leyendas, y en la primera pelea del historial');
