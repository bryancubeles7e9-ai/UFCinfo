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


# The same reading as the browser robot, run by the PC robot inside its hidden browser (it returns the list).
READ_JS = r"""() => {
  const text = el => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');
  const has = (root, part) => !!root && [...root.querySelectorAll('[class]')].concat(root).some(el => String(el.className).toLowerCase().includes(part));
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
}"""

PC_TEMPLATE = r'''#!/usr/bin/env python3
"""Robot de resultados en directo de UFCinfo para tu PC (Windows).

Arranca con Windows y trabaja en segundo plano, sin ventanas: cuando hay velada, abre su página de UFC.com en un
navegador oculto, lee los resultados cada 30 segundos y los envía a UFCinfo con la clave de este robot; entre veladas
solo espera. También se puede encender a mano con doble clic en «Arrancar robot UFCinfo» (sigue la velada de hoy).

Uso (en una ventana de «Símbolo del sistema» o PowerShell, dentro de la carpeta de este archivo):
  python ufcinfo_robot.py --instalar      instala lo necesario, lo deja arrancando con Windows y lo arranca ya
  python ufcinfo_robot.py --prueba URL    abre una página de velada de UFC.com y muestra lo que lee, sin enviar nada
  python ufcinfo_robot.py --estado        muestra las últimas líneas de su registro (ufcinfo_robot.log)
  python ufcinfo_robot.py --desinstalar   deja de arrancar con Windows y lo para
  python ufcinfo_robot.py --siempre       modo continuo (el que usa Windows; también para un servidor)
  python ufcinfo_robot.py                 sigue solo la velada de hoy y se cierra (doble clic)

Este archivo lleva dentro la clave del robot: no lo compartas. Si se filtra, descarga otro desde «Tu cuenta».
"""
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

ORIGIN = __ORIGIN_JSON__
KEY = __KEY_JSON__
UFC = "https://www.ufc.com/event/"
TASK = "UFCinfo Robot"
HERE = Path(__file__).resolve().parent
READ_JS = __READ_JS__

log = logging.getLogger("ufcinfo-robot")
log.setLevel(logging.INFO)
_handler = RotatingFileHandler(HERE / "ufcinfo_robot.log", maxBytes=500_000, backupCount=2, encoding="utf-8")
_handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%Y-%m-%d %H:%M:%S"))
log.addHandler(_handler)
if sys.stdout is not None:   # En segundo plano (pythonw) no hay pantalla: solo el registro.
    _screen = logging.StreamHandler(sys.stdout)
    _screen.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M"))
    log.addHandler(_screen)


def get_json(url):
    with urlopen(Request(url, headers={"User-Agent": "UFCinfo robot"}), timeout=30) as response:
        return json.load(response)


def window(event):
    """Ventana del día de una velada: desde 3 h antes de su primer bloque hasta 7 h después de la cartelera principal."""
    main = datetime.fromisoformat(event["date"].replace("Z", "+00:00"))
    schedule = event.get("sectionSchedule") or {}
    starts = [datetime.fromisoformat(v.replace("Z", "+00:00")) for v in (schedule.get("starts") or {}).values()
              if schedule.get("eventDate") == event["date"]] or [main - timedelta(hours=4)]
    return min(starts) - timedelta(hours=3), main + timedelta(hours=7)


def upcoming_events():
    feed = get_json(ORIGIN + "/assets/data/ufc-events.json")
    return [e for e in sorted(feed.get("events", []), key=lambda e: e["date"])
            if e.get("type") == "official" and e.get("status") not in ("completed", "cancelled", "postponed")]


def live_event(now=None):
    """La velada que está en su ventana del día ahora mismo, o None."""
    now = now or datetime.now(timezone.utc)
    return next((e for e in upcoming_events() if window(e)[0] <= now <= window(e)[1]), None)


def next_today(now=None):
    """La próxima velada si su ventana empieza en las próximas 12 horas (para esperarla), o None."""
    now = now or datetime.now(timezone.utc)
    return next((e for e in upcoming_events() if now < window(e)[0] <= now + timedelta(hours=12)), None)


def send(event_id, results):
    data = json.dumps({"event": event_id, "results": results}).encode()
    request = Request(ORIGIN + "/api/robot/live-results", data=data, method="POST",
                      headers={"Content-Type": "application/json", "X-UFCinfo-Robot": KEY, "User-Agent": "UFCinfo robot"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def browser():
    from playwright.sync_api import sync_playwright
    return sync_playwright().start()


def follow(event):
    """Sigue una velada hasta que termina (o sale de su ventana): lee y envía los cambios cada 30 s."""
    playwright = browser()
    chromium = playwright.chromium.launch(headless=True)
    page = chromium.new_page()
    url = UFC + event["id"]
    log.info("Velada en curso: %s · %s. Abriendo %s", event.get("title"), event.get("subtitle"), url)
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    last, opened, checked = None, time.time(), time.time()
    total = len(event.get("bouts") or [])
    try:
        while True:
            if time.time() - opened > 600:   # Cada 10 minutos, página recién cargada.
                page.reload(wait_until="domcontentloaded", timeout=90_000)
                opened = time.time()
            results = page.evaluate(READ_JS)
            payload = json.dumps(results, sort_keys=True)
            if results and payload != last:
                try:
                    answer = send(event["id"], results)
                    last = payload
                    log.info("Enviados %d resultados (%d guardados).", len(results), answer.get("saved", 0))
                except Exception as error:
                    log.info("No se pudo enviar (%s); se reintenta.", error)
            if total and len(results) >= total:
                log.info("Todos los combates tienen resultado: fin de la velada.")
                return
            if time.time() - checked > 300:
                checked = time.time()
                current = live_event()
                if not current or current["id"] != event["id"]:
                    log.info("La velada ha salido de su ventana del día.")
                    return
            time.sleep(30)
    finally:
        chromium.close()
        playwright.stop()


def run():
    """Lo que hace el doble clic: sigue la velada de hoy y termina."""
    log.info("Robot de UFCinfo encendido. Buscando la velada de hoy…")
    while True:
        try:
            event = live_event()
            if event:
                follow(event)
                log.info("Velada terminada. Ya puedes cerrar esta ventana.")
                return
            upcoming = next_today()
            if not upcoming:
                log.info("No hay ninguna velada hoy (ni en las próximas 12 horas). El robot se cierra.")
                return
            starts = window(upcoming)[0]
            wait = max(60, int((starts - datetime.now(timezone.utc)).total_seconds()))
            log.info("Próxima: %s · %s. El robot empezará a las %s (hora de tu PC); espera con la ventana abierta.",
                     upcoming.get("title"), upcoming.get("subtitle"), starts.astimezone().strftime("%H:%M"))
            time.sleep(min(wait, 600))
        except KeyboardInterrupt:
            log.info("Robot parado.")
            return
        except Exception as error:
            log.info("Error: %s. Nuevo intento en 2 minutos.", error)
            time.sleep(120)


def forever():
    """Para un servidor siempre encendido: sigue cada velada él solo y entre veladas espera."""
    log.info("Robot en modo continuo (servidor).")
    while True:
        try:
            run()
        except Exception as error:
            log.info("Error: %s", error)
        time.sleep(1800)


def test(url):
    playwright = browser()
    chromium = playwright.chromium.launch(headless=True)
    page = chromium.new_page()
    print("Abriendo", url, "…")
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    page.wait_for_timeout(8000)
    results = page.evaluate(READ_JS)
    chromium.close()
    playwright.stop()
    if not results:
        print("Aún no hay resultados en la página (o no se han podido leer).")
    for r in results:
        who = "Gana " + r["winner"] if r["winner"] else ("Empate" if r["outcome"] == "draw" else "Sin resultado")
        print(f"- {who} · {r['red']} vs {r['blue']} · {r['method']} R{r['round']} {r['time']}")
    print(f"{len(results)} combate(s) con resultado. Modo prueba: no se ha enviado nada.")


def install():
    print("Instalando lo necesario (puede tardar unos minutos la primera vez)…")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", "playwright"])
    subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
    script = Path(__file__).resolve()
    if os.name == "nt":
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        runner = str(pythonw if pythonw.exists() else sys.executable)
        subprocess.check_call(["schtasks", "/Create", "/F", "/SC", "ONLOGON", "/RL", "LIMITED", "/TN", TASK,
                               "/TR", f'"{runner}" "{script}" --siempre'])
        (HERE / "Arrancar robot UFCinfo.bat").write_text(
            f'@echo off\r\ntitle Robot UFCinfo\r\ncd /d "{HERE}"\r\n"{sys.executable}" "{script}"\r\npause\r\n', encoding="utf-8")
        subprocess.Popen([runner, str(script), "--siempre"], cwd=HERE, creationflags=0x00000008 | 0x00000200)
        print("Listo: el robot arranca con Windows y ya está en marcha en segundo plano.")
    else:
        print("Instalado. Para dejarlo siempre en marcha en este equipo: python ufcinfo_robot.py --siempre")
    print("Para ver qué hace: python ufcinfo_robot.py --estado")


def uninstall():
    if os.name == "nt":
        subprocess.call(["schtasks", "/Delete", "/F", "/TN", TASK])
        subprocess.call(["wmic", "process", "where",
                         f"CommandLine like '%%{Path(__file__).name}%%' and not CommandLine like '%%--desinstalar%%'", "call", "terminate"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("El robot ya no arranca con Windows y se ha parado.")


def status():
    path = HERE / "ufcinfo_robot.log"
    lines = path.read_text(encoding="utf-8").splitlines()[-25:] if path.exists() else []
    print("\n".join(lines) if lines else "El robot todavía no ha escrito nada en su registro.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--instalar"]:
        install()
    elif args[:1] == ["--desinstalar"]:
        uninstall()
    elif args[:1] == ["--siempre"]:
        forever()
    elif args[:1] == ["--estado"]:
        status()
    elif args[:1] == ["--prueba"]:
        test(args[1] if len(args) > 1 else "https://www.ufc.com/events")
    else:
        run()
'''


def robot_pc_script(origin, key):
    return (PC_TEMPLATE.replace("__ORIGIN_JSON__", json.dumps(origin)).replace("__KEY_JSON__", json.dumps(key))
            .replace("__READ_JS__", "r'''" + READ_JS + "'''"))
