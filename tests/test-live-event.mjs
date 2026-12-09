// Event day: block starts, running order, the bout on now / next (by results and by estimated time), calendar and
// official broadcasters by country.
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem() {}, setItem() {} };
const live = await import('../assets/js/live-event.js');
const { calendarEvent, googleCalendarUrl, icsText } = await import('../assets/js/calendar-links.js');
const { broadcastersFor } = await import('../assets/js/watch-guide.js');

const bout = (red, section, extra = {}) => ({red, blue: `${red} Rival`, section, division: 'Lightweight', ...extra});
const card = {id: 'ufc-335', type: 'official', status: 'scheduled', title: 'UFC 335', subtitle: 'A vs B', location: 'Las Vegas', source: 'https://www.ufc.com/event/ufc-335',
  date: '2026-12-13T02:00:00Z', bouts: [bout('Main1', 'main', {scheduledRounds: 5}), bout('Main2', 'main'), bout('Pre1', 'prelims'), bout('Pre2', 'prelims'), bout('Early1', 'early-prelims'), bout('Early2', 'early-prelims')]};
const at = text => Date.parse(text);

const starts = live.blockStarts(card);
assert.equal(starts['early-prelims'], at('2026-12-12T22:00:00Z'));
assert.equal(starts.prelims, at('2026-12-13T00:00:00Z'));
assert.deepEqual(live.runningOrder(card).map(b => b.red), ['Early2', 'Early1', 'Pre2', 'Pre1', 'Main2', 'Main1'], 'Bottom of each block first, headliner last');

assert.equal(live.liveState(card, at('2026-12-12T18:00:00Z')), null, 'More than three hours before: no live mode');
const before = live.liveState(card, at('2026-12-12T21:00:00Z'));
assert.equal(before.phase, 'before');
assert.equal(before.next.red, 'Early2');
assert.equal(live.formatCountdown(before.startsIn), '1 h 00 min');

const opening = live.liveState(card, at('2026-12-12T22:05:00Z'));
assert.equal(opening.phase, 'live');
assert.equal(opening.current.red, 'Early2');
assert.equal(opening.next.red, 'Early1');
assert.equal(opening.untilHeadliner, 5);

// Results arrive: the next pending bout is on now.
const withResult = {...card, bouts: card.bouts.map(b => b.red === 'Early2' ? {...b, winner: 'Early2'} : b)};
assert.equal(live.liveState(withResult, at('2026-12-12T22:10:00Z')).current.red, 'Early1');
// Results late: the estimated times move it on anyway (prelims block under way).
assert.equal(live.liveState(card, at('2026-12-13T00:50:00Z')).current.red, 'Pre1');
// A later bout with a result closes every earlier one, even unmarked.
const skipped = {...card, bouts: card.bouts.map(b => b.red === 'Pre1' ? {...b, winner: 'Pre1'} : b)};
assert.equal(live.liveState(skipped, at('2026-12-12T22:10:00Z')).current.red, 'Main2');
// The main event decided: the card is over for live mode.
assert.equal(live.liveState({...card, bouts: card.bouts.map(b => b.red === 'Main1' ? {...b, winner: 'Main1'} : b)}, at('2026-12-13T02:40:00Z')), null);
// Never a winner in the state, and nothing once every result is in or for finished cards.
const done = {...card, bouts: card.bouts.map(b => ({...b, winner: b.red}))};
assert.equal(live.liveState(done, at('2026-12-13T03:00:00Z')), null);
assert.equal(live.liveState({...card, status: 'completed'}, at('2026-12-13T00:00:00Z')), null);
assert.equal(live.liveEvent([card, {...card, id: 'other', date: '2027-01-20T02:00:00Z'}], at('2026-12-13T00:00:00Z')).id, 'ufc-335');

// Calendar: from the first block to three hours after the main card.
const item = calendarEvent(card, starts, 'https://ufcinfo.onrender.com/carteleras/ufc-335');
const google = new URL(googleCalendarUrl(item));
assert.equal(google.searchParams.get('dates'), '20261212T220000Z/20261213T050000Z');
assert.equal(google.searchParams.get('text'), 'UFC 335: A vs B');
const ics = icsText(item, at('2026-12-05T00:00:00Z'));
assert.match(ics, /^BEGIN:VCALENDAR\r\n/);
assert.match(ics, /DTSTART:20261212T220000Z\r\nDTEND:20261213T050000Z/);
assert.match(ics, /UID:ufc-335@ufcinfo/);
assert.ok(icsText({...item, title: 'A, B; C'}).includes('SUMMARY:A\\, B\\; C\r\n'), 'Commas and semicolons escaped');
// A card without announced bouts (no blocks yet) still gives valid times instead of breaking the card.
const empty = calendarEvent({...card, bouts: []}, live.blockStarts({...card, bouts: []}), 'https://x');
assert.equal(new URL(googleCalendarUrl(empty)).searchParams.get('dates'), '20261212T220000Z/20261213T050000Z');

// Official broadcasters: Spain, the USA, Latin America; unknown or unclear countries get UFC.com's page instead.
assert.deepEqual(broadcastersFor('ES').map(b => b.name), ['HBO Max', 'Eurosport 2']);
assert.deepEqual(broadcastersFor('MX').map(b => b.name), ['Paramount+']);
assert.deepEqual(broadcastersFor('GB').map(b => b.name), ['TNT Sports']);
assert.deepEqual(broadcastersFor('CA'), []);
assert.deepEqual(broadcastersFor(null), []);
for (const list of [broadcastersFor('ES'), broadcastersFor('US'), broadcastersFor('GB')]) for (const b of list) assert.match(b.url, /^https:\/\//);
console.log('PASS: modo en directo: bloques, orden, pelea en curso y siguiente, calendario y emisoras oficiales');
