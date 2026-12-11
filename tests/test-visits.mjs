// Visit beacons (assets/js/visits.js) and the owner's visits chart (assets/js/admin.js).
import assert from 'node:assert/strict';
import { visitPayload } from '../assets/js/visits.js';
import { visitsChart, visitsHTML } from '../assets/js/admin.js';

const base = {first: true, referrer: 'https://www.google.com/search?q=ufc', host: 'ufcinfo.onrender.com', coarse: true, small: true, standalone: false};
assert.deepEqual(visitPayload('inicio', base), {view: 'inicio', entry: true, device: 'mobile', app: false, ref: 'www.google.com'});
assert.equal(visitPayload('inicio', {...base, first: false}).ref, null, 'only the arrival has a source');
assert.equal(visitPayload('inicio', {...base, referrer: 'https://ufcinfo.onrender.com/#eventos'}).ref, null, 'moving inside the site is not a source');
assert.equal(visitPayload('inicio', {...base, referrer: 'no es una dirección'}).ref, null);
assert.equal(visitPayload('inicio', {...base, coarse: false}).device, 'desktop');
assert.equal(visitPayload('inicio', {...base, standalone: true}).app, true);

const daily = Array.from({length: 30}, (_, i) => ({day: `2026-11-${String(i + 1).padStart(2, '0')}`, visitors: i === 20 ? 12 : i % 3, views: i}));
const chart = visitsChart(daily);
assert.equal((chart.match(/class="vbar( today)?"/g) || []).length, 30);
assert.match(chart, /height:100%/, 'the busiest day fills the chart');
assert.match(chart, /<span>12<\/span>/, 'the top line is labelled with the maximum');
assert.match(chart, /Ver los datos en tabla/, 'every value is also in a table');
const empty = visitsChart(daily.map(d => ({...d, visitors: 0, views: 0})));
assert.doesNotMatch(empty, /Día con más visitantes/);
const html = visitsHTML({visits: {daily, today: daily[29], week: {visitors: 5, views: 9}, month: {visitors: 40, views: 90},
  devices: {mobile: 3, desktop: 1, app: 0}, sections: [{name: 'rankings', views: 4}, {name: '<b>x</b>', views: 1}], sources: []}});
assert.match(html, /Rankings/);
assert.match(html, /75 %/);
assert.doesNotMatch(html, /<b>x<\/b>/, 'names are escaped');
console.log('PASS: visitas');
