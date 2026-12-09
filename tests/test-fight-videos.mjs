// The site finds the videos the detector linked, in the visitor's language first.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
globalThis.localStorage = { getItem() {}, setItem() {} };
const videos = await import('../assets/js/fight-videos.js');
const i18n = await import('../assets/js/i18n.js');

// Same key as scripts/sync-fight-videos.py for awkward names.
const names = [['ufc-306', "Sean O'Malley", 'Merab Dvalishvili'], ['e', 'José Souza', 'Jonny Parsons'], ['ufc-311', 'Islam Makhachev', 'Renato Moicano'], ['f', 'Jan Błachowicz', 'Navajo Stirling'], ['g', 'Uroš Medić', 'Jiří Procházka'], ['h', 'Mateusz Rębecki', 'Søren Ø']];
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
// Two uploads in the same language: only the most recent; the card counts bouts, not videos.
videos.useFightVideos({ schemaVersion: 1, videos: { [key]: [
  { id: 'OLDOLDOLDOL', language: 'en', publishedAt: '2025-01-01T00:00:00Z' }, { id: 'NEWNEWNEWNE', language: 'en', publishedAt: '2026-01-01T00:00:00Z' }] } });
assert.deepEqual(videos.videosFor('ufc-308', bout).map(v => v.id), ['NEWNEWNEWNE']);
assert.equal(videos.eventVideoCount({ id: 'ufc-308', bouts: [bout, { red: 'A', blue: 'B' }] }), 1);
i18n.setLanguage('es');
assert.match(videos.eventVideoFlag({ id: 'ufc-308', bouts: [bout] }), /1 combate en vídeo/);
assert.equal(videos.eventVideoFlag({ id: 'ufc-308', bouts: [{ red: 'A', blue: 'B' }] }), '');
for (const [language, text] of [['en', '3 fights on video'], ['ca', '3 combats en vídeo']]) {
  i18n.setLanguage(language);
  assert.equal(i18n.translate('3 combates en vídeo'), text);
}
assert.equal(i18n.translate('1 combate en vídeo'), '1 combat en vídeo');
// Full fights first in every language; the Eurosport summary keeps its own «Ver resumen» button.
videos.useFightVideos({ schemaVersion: 1, videos: { [key]: [
  { id: 'UFCESUFCESX', language: 'es', channel: '@UFCEspanol', publishedAt: '2025-02-01T00:00:00Z' },
  { id: 'UFCENUFCENX', language: 'en', channel: '@ufc', publishedAt: '2025-03-01T00:00:00Z' },
  { id: 'EUROSPORTXX', language: 'es', channel: '@EurosportEspaña', kind: 'summary', publishedAt: '2025-01-01T00:00:00Z' }] } });
i18n.setLanguage('es');
assert.deepEqual(videos.videosFor('ufc-308', bout).map(v => v.id), ['UFCESUFCESX', 'UFCENUFCENX', 'EUROSPORTXX']);
i18n.setLanguage('en');
assert.deepEqual(videos.videosFor('ufc-308', bout).map(v => v.id), ['UFCENUFCENX', 'UFCESUFCESX', 'EUROSPORTXX']);
i18n.setLanguage('es');
const both = videos.boutVideoBlock('ufc-308', bout, 0);
assert.match(both, /data-video-kind="full"[^>]*data-video-id="UFCESUFCESX"[\s\S]*Ver pelea completa[\s\S]*data-video-kind="summary"[^>]*data-video-id="EUROSPORTXX"[\s\S]*Ver resumen/);
const summaryPlayer = videos.playerHTML('ufc-308', bout, 'EUROSPORTXX');
assert.match(summaryPlayer, /Resumen de Eurosport España/); assert.doesNotMatch(summaryPlayer, /bout-video-languages/);   // No language buttons for one summary.
const fullPlayer = videos.playerHTML('ufc-308', bout, 'UFCESUFCESX');
assert.match(fullPlayer, />Español</); assert.match(fullPlayer, />English</); assert.doesNotMatch(fullPlayer, /Eurosport/);
videos.useFightVideos({ schemaVersion: 1, videos: { [key]: [{ id: 'EUROSPORTXX', language: 'es', channel: '@EurosportEspaña', kind: 'summary', publishedAt: '2025-01-01T00:00:00Z' }] } });
assert.match(videos.boutVideoBlock('ufc-308', bout, 0), />Ver resumen</);
assert.doesNotMatch(videos.boutVideoBlock('ufc-308', bout, 0), /Ver pelea completa/);
// Summaries the server found since the daily search join their bout, once (never a repeated or broken id).
videos.useFightVideos({ schemaVersion: 1, videos: {} });
assert.equal(videos.addRecentVideos({ schemaVersion: 1, videos: { [key]: [{ id: 'EUROSPORTNW', language: 'es', channel: '@EurosportEspaña', kind: 'summary', publishedAt: '2026-12-06T12:34:00Z' }, { id: 'bad' }] } }), 1);
assert.equal(videos.addRecentVideos({ schemaVersion: 1, videos: { [key]: [{ id: 'EUROSPORTNW', kind: 'summary' }] } }), 0);
assert.equal(videos.addRecentVideos(null), 0);
assert.match(videos.boutVideoBlock('ufc-308', bout, 0), /data-video-id="EUROSPORTNW"[\s\S]*Ver resumen/);
console.log('PASS: vídeos de peleas enlazados con la misma clave que el detector y en el idioma del visitante');
