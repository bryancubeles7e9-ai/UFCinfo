// The personalised home page: last visit, the followed fighter's bout, Pick'em summary and the video blocks.
import assert from 'node:assert/strict';
globalThis.localStorage = { getItem() {}, setItem() {} };
const feed = await import('../assets/js/home-feed.js');
const videos = await import('../assets/js/fight-videos.js');
const { directoryFighterByName } = await import('../assets/js/fighter-directory.js');

// The previous visit stays the same for the whole session and the new one is stored for next time.
const memory = () => { const data = new Map(); return { getItem: k => (data.has(k) ? data.get(k) : null), setItem: (k, v) => data.set(k, String(v)) }; };
const local = memory(), session = memory();
assert.equal(feed.previousVisit(local, session), null);                       // First visit ever.
feed.recordVisit(['ufc-335', 'ufc-335', 'ufc-336'], 1000, local);
assert.equal(feed.previousVisit(local, session), null);                       // Same session: still the first visit.
const next = memory();
assert.deepEqual(feed.previousVisit(local, next), { at: 1000, events: ['ufc-335', 'ufc-336'] });

const topuria = directoryFighterByName('Ilia Topuria'), pereira = directoryFighterByName('Alex Pereira');
const now = Date.parse('2026-11-28T12:00:00Z');
const upcoming = [
  { id: 'soon', title: 'UFC 400', subtitle: 'A vs B', status: 'scheduled', date: '2026-12-05T03:00:00Z', bouts: [{ red: 'Someone Else', blue: 'Another One' }] },
  { id: 'later', title: 'UFC 401', subtitle: 'Topuria vs X', status: 'scheduled', date: '2027-01-20T03:00:00Z', bouts: [{ red: 'Main Red', blue: 'Main Blue' }, { red: 'Ilia Topuria', blue: 'Rival Name' }] },
];
const focus = feed.followedFocus([topuria.id], upcoming);
assert.equal(focus.event.id, 'later');
assert.equal(focus.bout.red, 'Ilia Topuria');
assert.equal(focus.fighter.id, topuria.id);
assert.equal(feed.followedFocus([], upcoming), null);
// Its card goes under the big poster of the next event, with a countdown.
const card = feed.followedFightCard(focus);
assert.match(card, /TU LUCHADOR EN ACCIÓN[\s\S]*Sigues a[\s\S]*Ilia Topuria[\s\S]*Ilia Topuria <span class="muted">vs<\/span> Rival Name[\s\S]*data-official-countdown="2027-01-20T03:00:00Z"[\s\S]*data-official-event="later"/);
assert.equal(feed.followedFightCard(null), '');

// Pick'em: progress, all done and last event.
assert.match(feed.pickemPanel({ event: upcoming[0], picks: 3, total: 12, closesAt: now + 2 * 86400000, closed: false }, now), /Llevas 3 de 12 pronósticos/);
assert.match(feed.pickemPanel({ event: upcoming[0], picks: 12, total: 12, closesAt: now + 3600000, closed: false, authenticated: false }, now), /Tus picks están listos[\s\S]*Inicia sesión/);
assert.match(feed.pickemPanel({ event: null, last: { event: upcoming[0], points: 450, correct: 3, pending: 0 } }, now), /450 puntos · 3 aciertos/);
assert.equal(feed.pickemPanel({ event: null, last: null }, now), '');

// Since the last visit: a followed fighter's result (never the winner), new videos and at most two new events.
const finished = { id: 'done', title: 'UFC 399', subtitle: 'Topuria vs Holloway', status: 'completed', date: '2026-11-21T03:00:00Z',
  bouts: [{ red: 'Ilia Topuria', blue: 'Max Holloway', winner: 'Ilia Topuria' }, { red: 'Alex Pereira', blue: 'Jiri Prochazka' }] };
videos.useFightVideos({ schemaVersion: 1, videos: {
  [videos.boutVideoKey('done', 'Alex Pereira', 'Jiri Prochazka')]: [{ id: 'AAAAAAAAAAA', language: 'en', channel: '@ufc', publishedAt: '2026-11-25T00:00:00Z' }],
} });
const many = Array.from({ length: 5 }, (_, i) => ({ ...upcoming[0], id: `new-${i}` }));
const html = feed.sinceLastVisit({ previous: { at: now - 30 * 86400000, events: [] }, events: [finished], upcoming: many, favorites: [topuria.id, pereira.id], now });
assert.match(html, /RESULTADO[\s\S]*Ilia Topuria/);
assert.doesNotMatch(html, /Ganador|winner/i);
assert.match(html, /NUEVO VÍDEO[\s\S]*Alex Pereira/);
assert.equal((html.match(/NUEVA VELADA/g) || []).length, 2);
assert.equal(feed.sinceLastVisit({ previous: null, events: [finished], upcoming: many, favorites: [], now }), '');

// Fight of the day: a followed fighter's full fight, the same all day; «Prepárate» skips it.
const day = feed.fightOfTheDay({ events: [finished], favorites: [pereira.id], nextEvent: null, now });
assert.match(day.html, /PELEA DEL DÍA[\s\S]*Porque sigues a[\s\S]*Alex Pereira/);
assert.equal(feed.fightOfTheDay({ events: [finished], favorites: [pereira.id], nextEvent: null, now: now + 3600000 }).item.bout, day.item.bout);
const nextCard = { id: 'n', title: 'UFC 402', bouts: [{ red: 'Alex Pereira', blue: 'Somebody' }] };
assert.match(feed.getReady({ events: [finished], nextEvent: nextCard }), /PREPÁRATE[\s\S]*Alex Pereira[\s\S]*Próximo rival/);
assert.equal(feed.getReady({ events: [finished], nextEvent: nextCard, skip: day.item }), '');

// «Pelea del día» jumps across seasons: a month of days shows many different fights, old and new.
const names = Array.from({length: 40}, (_, i) => [`Rojo Prueba${i}`, `Azul Prueba${i}`]);
const classics = names.map(([red, blue], i) => ({id: `ufc-${200 + i}`, title: `UFC ${200 + i}`, status: 'completed', type: 'official',
  date: new Date(Date.UTC(2018 + Math.floor(i / 6), i % 12, 1)).toISOString(), bouts: [{red, blue}]}));
videos.useFightVideos({schemaVersion: 1, videos: Object.fromEntries(classics.map(e => [videos.boutVideoKey(e.id, e.bouts[0].red, e.bouts[0].blue),
  [{id: 'AAAAAAAAAAA', language: 'en', channel: '@ufc', publishedAt: '2026-01-01'}]]))});
const month = Array.from({length: 30}, (_, i) => feed.fightOfTheDay({events: classics, favorites: [], nextEvent: null, now: Date.UTC(2026, 11, 1 + i)}).item.event);
assert.ok(new Set(month.map(e => e.id)).size >= 20, 'different fights on different days');
assert.ok(new Set(month.map(e => e.date.slice(0, 4))).size >= 5, 'spread over the seasons');
console.log('PASS: inicio personalizado (última visita, tu luchador, Pick’em, novedades, pelea del día y Prepárate)');
