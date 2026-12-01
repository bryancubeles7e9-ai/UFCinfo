import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { thumbPhoto, thumbSrcAttributes } from '../assets/js/photo-thumb.js';
import { directoryFighters } from '../assets/js/fighter-directory.js';

assert.equal(thumbPhoto('assets/images/fighters/ilia-topuria.png'), 'assets/images/thumbs/fighters/ilia-topuria.webp');
assert.equal(thumbPhoto('assets/images/fighters/ufc-joshua-van.webp'), 'assets/images/thumbs/fighters/ufc-joshua-van.webp');
const hash = 'a'.repeat(64);
assert.equal(thumbPhoto(`assets/images/fighter-variants/${hash}.png`), `assets/images/thumbs/fighter-variants/${hash}.webp`);
// Remote photos, the placeholder and posters keep their address.
for (const src of ['https://a.espncdn.com/i/headshots/mma/players/full/1.png', 'assets/images/fighter-placeholder.svg', 'assets/images/events/ufc-320.jpg', '', undefined])
  assert.equal(thumbPhoto(src), src);
assert.equal(thumbSrcAttributes('assets/images/fighters/ilia-topuria.png'),
  'src="assets/images/thumbs/fighters/ilia-topuria.webp" data-full="assets/images/fighters/ilia-topuria.png"');
assert.equal(thumbSrcAttributes('https://x.test/a.png?b="c"'), 'src="https://x.test/a.png?b=&quot;c&quot;"');
// Every local photo in the catalogue has its thumbnail (scripts/optimize-images.py).
const feed = JSON.parse(readFileSync(new URL('../assets/data/fighter-photos.json', import.meta.url), 'utf8'));
const feedImages = Object.values(feed.photos).flatMap(v => ['champion', 'regular', 'bmf'].map(k => v[k]?.image)).filter(Boolean);
const missing = [...directoryFighters.map(f => f.image), ...feedImages].filter(src => thumbPhoto(src) !== src && !existsSync(new URL('../' + thumbPhoto(src), import.meta.url)));
assert.deepEqual(missing, [], 'run python3 scripts/optimize-images.py');
console.log('PASS: miniaturas de luchadores: rutas, foto completa de reserva y una miniatura por cada foto local');
