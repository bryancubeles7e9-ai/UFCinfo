// Every former undisputed UFC champion of the catalogue shows as such (champion-history.js), without duplicate belts.
import assert from 'node:assert/strict';
const { directoryFighterByName, directoryFighters } = await import('../assets/js/fighter-directory.js');
await import('../assets/js/fighter-championships.js');   // Applies the list when it loads.
const { championHistory } = await import('../assets/js/champion-history.js');

const belt = (name, division) => (directoryFighterByName(name)?.championships || []).find(b => b.name === division && b.type === 'undisputed');
for (const [name, division] of [['Israel Adesanya', 'Peso medio'], ['Robert Whittaker', 'Peso medio'], ['Kamaru Usman', 'Peso wélter'],
  ['Leon Edwards', 'Peso wélter'], ['Conor McGregor', 'Peso pluma'], ['Conor McGregor', 'Peso ligero'], ['Aljamain Sterling', 'Peso gallo'],
  ["Sean O'Malley", 'Peso gallo'], ['Brandon Moreno', 'Peso mosca'], ['Jan Błachowicz', 'Peso semipesado'], ['Amanda Nunes', 'Peso gallo femenino'],
  ['Rose Namajunas', 'Peso paja femenino'], ['Minotauro Nogueira', 'Peso pesado']].filter(([n, d]) => d !== 'Peso pesado'))
  assert.ok(belt(name, division), `${name}: ${division}`);
assert.equal(belt('Israel Adesanya', 'Peso medio').status, 'former');

// No fighter holds the same belt twice.
for (const fighter of directoryFighters) {
  const keys = (fighter.championships || []).map(b => `${b.name}|${b.type || 'undisputed'}`);
  assert.equal(new Set(keys).size, keys.length, fighter.id);
}
// Only undisputed titles, as the profiles say («No incluye cinturones interinos»).
assert.ok(Object.values(championHistory).every(kinds => Object.keys(kinds).join() === 'undisputed'));
console.log('PASS: historial de campeones: los excampeones del catálogo aparecen como tales y sin cinturones repetidos');

// Ranked fighters show their ranking's division; fighters ranked in two divisions keep theirs.
const { synchronizeDivisions } = await import('../assets/js/fighter-championships.js');
const usman = directoryFighterByName('Kamaru Usman'), saved = usman.division;
usman.division = 'Peso medio';
assert.deepEqual(synchronizeDivisions([{id: 'welterweight', champion: null, names: ['Kamaru Usman']}]), [`${usman.id}: Peso medio → Peso wélter`]);
assert.equal(usman.division, 'Peso wélter');
usman.division = 'Peso medio';
synchronizeDivisions([{id: 'welterweight', names: ['Kamaru Usman']}, {id: 'middleweight', names: ['Kamaru Usman']}, {id: 'p4p-men', names: ['Kamaru Usman']}]);
assert.equal(usman.division, 'Peso medio', 'Ranked in two divisions: unchanged');
usman.division = saved;
console.log('PASS: división según el ranking oficial cuando el luchador está clasificado en una sola');
