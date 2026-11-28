// The site finds the videos the detector linked, in the visitor's language first.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
globalThis.localStorage = { getItem() {}, setItem() {} };
const videos = await import('../assets/js/fight-videos.js');
const i18n = await import('../assets/js/i18n.js');

// Same key as scripts/sync-fight-videos.py for awkward names.
const names = [['ufc-306', "Sean O'Malley", 'Merab Dvalishvili'], ['e', 'José Souza', 'Jonny Parsons'], ['ufc-311', 'Islam Makhachev', 'Renato Moicano']];
const python = JSON.parse(execFileSync('python3', ['-c', `
import importlib.util, json, sys
s = importlib.util.spec_from_file_location('v', 'scripts/sync-fight-videos.py'); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
print(json.dumps([m.bout_key(*n) for n in json.loads(sys.argv[1])]))`, JSON.stringify(names)], { encoding: 'utf8' }));
assert.deepEqual(names.map(n => videos.boutVideoKey(...n)), python);

const key = videos.boutVideoKey('ufc-308', 'Ilia Topuria', 'Max Holloway');
videos.useFightVideos({ schemaVersion: 1, videos: { [key]: [
  { id: 'AAAAAAAAAAA', language: 'en' }, { id: 'BBBBBBBBBBB', language: 'es' }, { id: 'not-an-id', language: 'pt' }] } });
const bout = { red: 'Max Holloway', blue: 'Ilia Topuria' };
assert.deepEqual(videos.videosFor('ufc-308', bout).map(v => v.id), ['BBBBBBBBBBB', 'AAAAAAAAAAA']);   // Spanish first; invalid id dropped.
i18n.setLanguage('en');
assert.deepEqual(videos.videosFor('ufc-308', bout).map(v => v.id), ['AAAAAAAAAAA', 'BBBBBBBBBBB']);
assert.match(videos.boutVideoBlock('ufc-308', bout, 0), /bout-video-button/);
assert.equal(videos.boutVideoBlock('ufc-308', { red: 'A', blue: 'B' }, 0), '');
const player = videos.playerHTML('ufc-308', bout, 'BBBBBBBBBBB');
assert.match(player, /youtube-nocookie\.com\/embed\/BBBBBBBBBBB/);
assert.match(player, /aria-pressed="true"[^>]*>Español/);
console.log('PASS: vídeos de peleas enlazados con la misma clave que el detector y en el idioma del visitante');
