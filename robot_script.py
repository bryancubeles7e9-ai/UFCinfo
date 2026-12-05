"""The live results robot: a Tampermonkey script for the UFC.com page of a card, served with the administrator's
robot key inside (server.py, «Instalar robot» in Tu cuenta).

On UFC.com, during the card, the results are filled in by the page's own scripts; the robot reads them there every
30 seconds, with the same marks the importer uses on finished pages (winner corner «outcome--win», draw, no contest,
method, round and time), and sends what changed to UFCinfo. It starts in test mode: it only shows what it reads in a
small box, until «Activar envío» is pressed there.
"""
import json

TEMPLATE = r"""// ==UserScript==
// @name         UFCinfo · Robot de resultados en directo
// @namespace    __ORIGIN__
// @version      1.0
// @description  Lee los resultados de la velada en UFC.com y los envía a UFCinfo mientras tienes la pestaña abierta.
// @match        https://www.ufc.com/event/*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @connect      __HOST__
// @noframes
// ==/UserScript==
(function () {
  'use strict';
  const ORIGIN = __ORIGIN_JSON__;
  const KEY = __KEY_JSON__;
  const event = (location.pathname.match(/^\/event\/([a-z0-9-]+)/) || [])[1];
  if (!event) return;
  let lastSent = '';
  const text = el => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');
  const has = (root, part) => !!root && [...root.querySelectorAll('[class]')].concat(root).some(el => String(el.className).toLowerCase().includes(part));

  // Each fight of the card with a result already shown by UFC.com.
  function readResults() {
    const results = [];
    for (const fight of document.querySelectorAll('.c-listing-fight')) {
      const red = text(fight.querySelector('.c-listing-fight__corner-name--red'));
      const blue = text(fight.querySelector('.c-listing-fight__corner-name--blue'));
      if (!red || !blue) continue;
      const redWin = has(fight.querySelector('.c-listing-fight__corner--red'), 'outcome--win');
      const blueWin = has(fight.querySelector('.c-listing-fight__corner--blue'), 'outcome--win');
      const draw = has(fight, 'outcome--draw'), nc = has(fight, 'outcome--nc');
      if (redWin === blueWin && !draw && !nc) continue;
      const method = text(fight.querySelector('.method')), round = text(fight.querySelector('.round')), time = text(fight.querySelector('.time'));
      results.push({red, blue, winner: redWin !== blueWin ? (redWin ? red : blue) : null, outcome: draw ? 'draw' : nc ? 'nc' : null,
        method, round: (round.match(/\d/) || [''])[0], time: (time.match(/\d{1,2}:\d{2}/) || [''])[0]});
    }
    return results;
  }

  // The box on the page: what the robot reads and whether it sends it.
  const box = document.createElement('div');
  box.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:2147483647;width:300px;max-height:60vh;overflow:auto;' +
    'background:#111;color:#eee;border:2px solid #ff653e;border-radius:12px;padding:12px;font:13px/1.45 system-ui,sans-serif;box-shadow:0 6px 24px #0008';
  document.body.appendChild(box);
  function draw(results, status) {
    const active = GM_getValue('active-' + event, false);
    box.innerHTML = '';
    const title = document.createElement('div');
    title.style.cssText = 'font-weight:700;margin-bottom:6px';
    title.textContent = 'Robot UFCinfo · ' + (active ? 'ENVIANDO' : 'modo prueba');
    const list = document.createElement('ol');
    list.style.cssText = 'margin:0 0 8px;padding-left:18px';
    for (const r of results) {
      const li = document.createElement('li');
      li.textContent = (r.winner ? 'Gana ' + r.winner : r.outcome === 'draw' ? 'Empate' : 'Sin resultado') + ' · ' + r.red + ' vs ' + r.blue +
        (r.method ? ' · ' + r.method : '') + (r.round ? ' R' + r.round : '') + (r.time ? ' ' + r.time : '');
      list.appendChild(li);
    }
    const note = document.createElement('div');
    note.style.cssText = 'color:#aaa;font-size:12px;margin-bottom:8px';
    note.textContent = (results.length ? results.length + ' combate(s) con resultado. ' : 'Aún no hay resultados en la página. ') + (status || '');
    const button = document.createElement('button');
    button.textContent = active ? 'Pausar envío' : 'Activar envío';
    button.style.cssText = 'width:100%;padding:8px;border:0;border-radius:8px;background:#ff653e;color:#141414;font-weight:700;cursor:pointer';
    button.onclick = () => { GM_setValue('active-' + event, !active); lastSent = ''; tick(); };
    box.append(title, list, note, button);
  }

  function tick() {
    const results = readResults();
    const active = GM_getValue('active-' + event, false);
    const payload = JSON.stringify({event, results});
    if (!active || !results.length || payload === lastSent) return draw(results, active ? 'Sin cambios.' : 'No se envía nada hasta que lo actives.');
    draw(results, 'Enviando…');
    GM_xmlhttpRequest({method: 'POST', url: ORIGIN + '/api/robot/live-results', data: payload,
      headers: {'Content-Type': 'application/json', 'X-UFCinfo-Robot': KEY},
      onload: response => {
        if (response.status === 200) { lastSent = payload; draw(results, 'Enviado a UFCinfo a las ' + new Date().toLocaleTimeString() + '.'); }
        else { let message = 'Error ' + response.status; try { message = JSON.parse(response.responseText).error || message; } catch (e) {} draw(results, message); }
      },
      onerror: () => draw(results, 'No se pudo conectar con UFCinfo; se reintenta.')});
  }
  tick();
  setInterval(tick, 30000);
})();
"""


def robot_script(origin, key):
    host = origin.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
    return (TEMPLATE.replace("__ORIGIN_JSON__", json.dumps(origin)).replace("__KEY_JSON__", json.dumps(key))
            .replace("__ORIGIN__", origin).replace("__HOST__", host))
