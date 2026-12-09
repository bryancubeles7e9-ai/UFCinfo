import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const snapshot = await readFile(new URL('../assets/js/official-events.js', import.meta.url), 'utf8');
let code = await readFile(new URL('../assets/js/events-feed.js', import.meta.url), 'utf8');
code = code.replace("import { officialEvents } from './official-events.js';", snapshot).replace("new URL('../data/ufc-events.json', import.meta.url)", "new URL('https://example.test/assets/data/ufc-events.json')");
const { eventsFeed, refreshEvents } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
const initial = { schemaVersion: 1, year: 2026, source: 'UFC', sourceUrl: 'https://www.ufc.com', synchronizedAt: null, events: JSON.parse(snapshot.slice(snapshot.indexOf('['), snapshot.lastIndexOf(';'))) };
let requested;
globalThis.fetch = async (url, options) => { requested=options; return {ok:true,text:async()=>JSON.stringify(initial)}; };
assert.equal(await refreshEvents(),true);
assert.equal(eventsFeed.automatic,false);
assert.equal(requested.cache,'no-cache');
const live = structuredClone(initial);
live.source='UFCalendar'; live.sourceUrl='https://www.ufcalendar.com'; live.synchronizedAt='2026-10-05T10:00:00Z';
live.events[8].bouts[0].winner=live.events[8].bouts[0].blue;
globalThis.fetch = async () => ({ok:true,text:async()=>JSON.stringify(live)});
assert.equal(await refreshEvents(),true);
assert.equal(eventsFeed.automatic,true);
assert.equal(eventsFeed.synchronizedAt,live.synchronizedAt);
const cito = structuredClone(live);
cito.source = 'Cito + UFCalendar'; cito.sourceUrl = 'https://citoapi.com/ufc-api/';
globalThis.fetch = async () => ({ok:true,text:async()=>JSON.stringify(cito)});
assert.equal(await refreshEvents(),true);
assert.equal(eventsFeed.source,'Cito + UFCalendar');
assert.equal(eventsFeed.automatic,true);
const previous=eventsFeed.events;
globalThis.fetch = async () => {throw Error('Network unavailable');};
assert.equal(await refreshEvents(),false); assert.equal(eventsFeed.events,previous); assert.equal(eventsFeed.unavailable,true);
for (const mutate of [f=>f.synchronizedAt='invalid',f=>f.events='roto',f=>f.events.forEach(e=>e.source='javascript:alert(1)')]) {
 const invalid=structuredClone(live); mutate(invalid);
 globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(invalid)});
 assert.equal(await refreshEvents(),false); assert.equal(eventsFeed.events,previous);
}
// One bad or repeated card leaves out only that card; the rest of the calendar still updates.
for (const mutate of [f=>f.events[0].source='javascript:alert(1)',f=>f.events[0].bouts[0].winner='Not a participant']) {
 const invalid=structuredClone(live); mutate(invalid);
 globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(invalid)});
 assert.equal(await refreshEvents(),true); assert.equal(eventsFeed.unavailable,false);
 assert.ok(!eventsFeed.events.some(e=>e.id===live.events[0].id && (e.source!==`https://www.ufc.com/event/${e.id}` || e.bouts[0]?.winner==='Not a participant')));
 assert.equal(eventsFeed.events.length,live.events.filter(e=>!['cancelled','postponed'].includes(e.status)).length-(['cancelled','postponed'].includes(live.events[0].status)?0:1));
}
{
 const repeated=structuredClone(live); repeated.events.push(structuredClone(live.events[0]));
 globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(repeated)});
 assert.equal(await refreshEvents(),true);
 assert.equal(new Set(eventsFeed.events.map(e=>e.id)).size,eventsFeed.events.length);
}
globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(live)});
assert.equal(await refreshEvents(),true); assert.equal(eventsFeed.unavailable,false);
console.log('PASS: feed updates, attribution, freshness, network fallback, invalid payloads, recovery');

const next = structuredClone(live);
next.events = [{ ...live.events[0], id: 'ufc-336', number: 336, title: 'UFC 336', source: 'https://www.ufc.com/event/ufc-336', date: '2027-01-20T02:00:00Z', status: 'announced', bouts: [], poster: 'assets/images/events/ufc-336.jpg', posterAlt: 'UFC 336' }];
globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(next)});
assert.equal(await refreshEvents(),true);
assert.equal(eventsFeed.events[0].status,'announced');
const badPoster=structuredClone(next);badPoster.events[0].poster='javascript:alert(1)';
globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(badPoster)});
assert.equal(await refreshEvents(),false);
console.log('PASS: upcoming events, incomplete cards, next year and poster validation');

const fightNight = structuredClone(next);
fightNight.events = [{...next.events[0], number:null, eventKind:'fight-night', id:'ufc-fight-night-october-10-2026', source:'https://www.ufc.com/event/ufc-fight-night-october-10-2026', poster:null}];
globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(fightNight)});
assert.equal(await refreshEvents(),true);
assert.equal(eventsFeed.events[0].eventKind,'fight-night');
const unsafe=structuredClone(fightNight);unsafe.events[0].id='../invalid';
globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(unsafe)});
assert.equal(await refreshEvents(),false);
console.log('PASS: Fight Night feed and canonical URL validation');

const freedom=structuredClone(fightNight);
freedom.events=[{...fightNight.events[0],eventKind:'special',id:'ufc-freedom-250',title:'UFC Freedom 250',source:'https://www.ufc.com/event/ufc-freedom-250'}];
globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(freedom)});
assert.equal(await refreshEvents(),true);
assert.equal(eventsFeed.events[0].eventKind,'special');
console.log('PASS: UFC Freedom special event accepted');

for (const status of ['cancelled', 'postponed']) {
 const inactive=structuredClone(freedom);
 inactive.events[0].status=status;
 globalThis.fetch=async()=>({ok:true,text:async()=>JSON.stringify(inactive)});
 assert.equal(await refreshEvents(),true);
 assert.equal(eventsFeed.events.length,0);
 assert.equal(eventsFeed.unavailable,false);
}
console.log('PASS: cancelled and postponed cards remain out of the active feed');
