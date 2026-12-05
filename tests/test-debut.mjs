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
console.log('PASS: aviso de debut en UFC: sin combates previos en UFC, nunca leyendas');
