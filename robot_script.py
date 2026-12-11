"""The live results robot: a Tampermonkey script for the UFC.com page of a card, served with the administrator's
robot key inside (server.py, «Instalar robot» in Tu cuenta).

On UFC.com, during the card, the results are filled in by the page's own scripts; the robot reads them there every
15 seconds, with the same marks the importer uses on finished pages (winner corner «outcome--win», draw, no contest,
method, round and time), and sends what changed to CageInfo. It starts in test mode: it only shows what it reads in a
small box, until «Activar envío» is pressed there.
"""
import json

TEMPLATE = r"""// ==UserScript==
// @name         CageInfo · Robot de resultados en directo
// @namespace    __ORIGIN__
// @version      1.1
// @description  Lee los resultados de la velada en UFC.com y los envía a CageInfo mientras tienes la pestaña abierta.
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
    title.textContent = 'Robot CageInfo · ' + (active ? 'ENVIANDO' : 'modo prueba');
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
        if (response.status === 200) { lastSent = payload; draw(results, 'Enviado a CageInfo a las ' + new Date().toLocaleTimeString() + '.'); }
        else { let message = 'Error ' + response.status; try { message = JSON.parse(response.responseText).error || message; } catch (e) {} draw(results, message); }
      },
      onerror: () => draw(results, 'No se pudo conectar con CageInfo; se reintenta.')});
  }
  tick();
  setInterval(tick, 15000);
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

# Version of the PC robot: a running robot whose number is lower downloads the new one (with its own key) and restarts.
ROBOT_PC_VERSION = 8

PC_TEMPLATE = r'''#!/usr/bin/env python3
"""Robot de resultados en directo de CageInfo para tu PC (Windows) o un servidor.

Trabaja en segundo plano, sin ventanas. Cada 5 minutos avisa a CageInfo de que está encendido y mira si hay velada.
Unas horas antes de una velada comprueba que puede leer su página de UFC.com. Durante la velada la abre en un navegador
oculto, lee los resultados cada 15 segundos y envía los cambios. Se actualiza solo cuando hay una versión nueva (nunca
durante una velada). En «Tu cuenta» de CageInfo ves cada robot: si está encendido, qué hace y cómo fue su comprobación.

Uso (en una ventana de «Símbolo del sistema» o PowerShell, dentro de la carpeta de este archivo):
  python ufcinfo_robot.py --instalar      instala lo necesario y lo deja arrancando con Windows (y lo arranca ya)
  python ufcinfo_robot.py --prueba URL    abre una página de velada de UFC.com y muestra lo que lee, sin enviar nada
  python ufcinfo_robot.py --estado        muestra las últimas líneas de su registro (ufcinfo_robot.log)
  python ufcinfo_robot.py --desinstalar   deja de arrancar con Windows y lo para
  python ufcinfo_robot.py                 lo arranca sin instalar nada (por ejemplo, en un servidor)

En «Tu cuenta» cada robot aparece con el nombre de su equipo. Para otro nombre, crea junto a este archivo
«ufcinfo_robot_nombre.txt» con el nombre dentro.

Puedes copiar este mismo archivo a varios equipos: todos envían a la vez y, si uno se cae, siguen los demás.
Lleva dentro la clave del robot: no lo compartas con quien no te fíes. Si se filtra, descarga otro desde «Tu cuenta»
(la clave anterior deja de valer en todos los equipos).
"""
import hashlib
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen

VERSION = __VERSION__
ORIGIN = __ORIGIN_JSON__
KEY = __KEY_JSON__
UFC = "https://www.ufc.com/event/"
TASK = "UFCinfo Robot"   # Nombre de la tarea de Windows: no cambia, para que --desinstalar encuentre las instaladas.
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
FILE = Path(__file__).resolve()
HERE = FILE.parent
READ_JS = __READ_JS__
# Combates de la cartelera que se ven en la página (con los dos nombres): la comprobación previa.
CARD_JS = r"""() => [...document.querySelectorAll('.c-listing-fight')].filter(fight =>
  fight.querySelector('.c-listing-fight__corner-name--red') && fight.querySelector('.c-listing-fight__corner-name--blue')).length"""
READ_EVERY = 15          # segundos entre lecturas durante la velada
CHECK_AHEAD = 8          # horas antes de la velada en que empieza a comprobar su página (cada 2 horas)

log = logging.getLogger("ufcinfo-robot")
log.setLevel(logging.INFO)
_handler = RotatingFileHandler(HERE / "ufcinfo_robot.log", maxBytes=500_000, backupCount=2, encoding="utf-8")
_handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%Y-%m-%d %H:%M:%S"))
log.addHandler(_handler)


def robot_name():
    try:
        custom = (HERE / "ufcinfo_robot_nombre.txt").read_text(encoding="utf-8").strip()
    except OSError:
        custom = ""
    return (custom or socket.gethostname() or "PC")[:40]


NAME = robot_name()
# Qué ordenador es (no cambia al copiar la carpeta): si dos equipos usan el mismo nombre, CageInfo los muestra por separado.
COMPUTER = (socket.gethostname() or "PC")[:30]
MACHINE = hashlib.sha256(f"{socket.gethostname()}|{uuid.getnode()}".encode()).hexdigest()[:16]
STARTED = time.time()
LAST = {"latency": None, "chromium": None}   # Lo que tardó el último aviso a CageInfo (ms) y la versión de Chromium.


def system_name():
    """Sistema del equipo, por ejemplo «Ubuntu 24.04.1 LTS» o «Windows 11»."""
    try:
        for row in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if row.startswith("PRETTY_NAME="):
                return row.split("=", 1)[1].strip().strip('"')[:60]
    except OSError:
        pass
    return f"{platform.system()} {platform.release()}".strip()[:60]


def memory():
    """(MB libres, MB totales) de memoria, si el sistema lo dice (en Linux)."""
    try:
        info = dict(row.split(":", 1) for row in Path("/proc/meminfo").read_text().splitlines() if ":" in row)
        return int(info["MemAvailable"].split()[0]) // 1024, int(info["MemTotal"].split()[0]) // 1024
    except (OSError, KeyError, ValueError):
        return None, None


def system_info():
    """Lo que «Tus robots» muestra de este equipo. Nada de claves, cuentas ni direcciones."""
    try:
        from importlib.metadata import version
        playwright_version = version("playwright")
    except Exception:
        playwright_version = None
    try:
        disk = shutil.disk_usage(HERE)
        disk_free, disk_total = disk.free // 2**20, disk.total // 2**20
    except OSError:
        disk_free = disk_total = None
    try:
        host_up = int(float(Path("/proc/uptime").read_text().split()[0]))
    except (OSError, ValueError, IndexError):
        host_up = None
    free, total = memory()
    service = "systemd" if os.environ.get("INVOCATION_ID") else ("windows" if os.name == "nt" else None)
    try:
        load = round(os.getloadavg()[0] * 100)   # Carga media del último minuto, en centésimas (solo Linux/macOS).
    except (AttributeError, OSError):
        load = None
    return {"cpus": os.cpu_count(), "load": load, "latency": LAST["latency"], "chromium": LAST["chromium"],
            "os": system_name(), "python": platform.python_version(), "playwright": playwright_version,
            "memFree": free, "memTotal": total, "diskFree": disk_free, "diskTotal": disk_total,
            "uptime": int(time.time() - STARTED), "hostUptime": host_up, "service": service}


def log_tail(lines=15):
    """Las últimas líneas del registro, para verlas en «Tus robots» sin entrar al equipo."""
    try:
        return [row[:200] for row in (HERE / "ufcinfo_robot.log").read_text(encoding="utf-8").splitlines()[-lines:]]
    except OSError:
        return []


class KeyRejected(Exception):
    """CageInfo no acepta la clave de este robot (se ha descargado otro robot para PC después)."""


_key_warned = 0.0


def key_rejected():
    global _key_warned
    if time.time() - _key_warned > 3600:   # Como mucho una vez por hora en el registro.
        _key_warned = time.time()
        log.info("LA CLAVE DE ESTE ROBOT YA NO VALE: se ha descargado otro robot para PC desde «Tu cuenta». "
                 "Pon aquí ese archivo nuevo (el mismo en todos tus equipos) y ejecuta: python ufcinfo_robot.py --instalar")


def call(path, body=None):
    data = json.dumps({**body, "robot": NAME, "machine": MACHINE, "computer": COMPUTER}).encode() if body is not None else None
    request = Request(ORIGIN + path, data=data, method="POST" if data else "GET",
                      headers={"Content-Type": "application/json", "X-UFCinfo-Robot": KEY, "User-Agent": "UFCinfo robot"})
    try:
        with urlopen(request, timeout=30) as response:
            return response.read()
    except HTTPError as error:
        if error.code == 401:
            raise KeyRejected() from None
        raise


def get_json(url):
    with urlopen(Request(url, headers={"User-Agent": "UFCinfo robot"}), timeout=30) as response:
        return json.load(response)


def heartbeat(state, detail=None, event=None, check=None):
    """Avisa a CageInfo de que este robot está encendido y de lo que hace. Devuelve la respuesta de CageInfo: la última
    versión del robot y si han pedido «Comprobar ahora» en Tus robots ({} si no ha podido avisar)."""
    body = {"version": VERSION, "state": state, "detail": detail, "event": event, "system": system_info(), "log": log_tail()}
    if check is not None:
        body["check"] = check
    try:
        sent = time.time()
        answer = json.loads(call("/api/robot/heartbeat", body))
        LAST["latency"] = round((time.time() - sent) * 1000)
        return answer if isinstance(answer, dict) else {}
    except KeyRejected:
        key_rejected()
    except Exception as error:
        log.info("No se pudo avisar a CageInfo (%s).", error)
    return {}


def send(event_id, results):
    return json.loads(call("/api/robot/live-results", {"event": event_id, "results": results}))


def window(event):
    """Ventana del día de una velada: desde 3 h antes de su primer bloque hasta 7 h después de la cartelera principal."""
    main = datetime.fromisoformat(event["date"].replace("Z", "+00:00"))
    schedule = event.get("sectionSchedule") or {}
    starts = [datetime.fromisoformat(v.replace("Z", "+00:00")) for v in (schedule.get("starts") or {}).values()
              if schedule.get("eventDate") == event["date"]] or [main - timedelta(hours=4)]
    return min(starts) - timedelta(hours=3), main + timedelta(hours=7)


def upcoming_events():
    """Las veladas oficiales que aún no han terminado su día (una pasada sin marcar como terminada no cuenta)."""
    feed = get_json(ORIGIN + "/assets/data/ufc-events.json")
    now = datetime.now(timezone.utc)
    return [e for e in sorted(feed.get("events", []), key=lambda e: e["date"])
            if e.get("type") == "official" and e.get("status") not in ("completed", "cancelled", "postponed") and window(e)[1] >= now]


def live_event(events=None, now=None):
    """La velada que está ahora en su ventana del día, o None."""
    now = now or datetime.now(timezone.utc)
    events = upcoming_events() if events is None else events
    return next((e for e in events if window(e)[0] <= now <= window(e)[1]), None)


def coming_soon(events, now=None):
    """La próxima velada si su ventana empieza en las próximas CHECK_AHEAD horas (para comprobar su página)."""
    now = now or datetime.now(timezone.utc)
    return next((e for e in events if now < window(e)[0] <= now + timedelta(hours=CHECK_AHEAD)), None)


def describe(event):
    when = datetime.fromisoformat(event["date"].replace("Z", "+00:00")).astimezone()
    return f"{event.get('title', '')} · {event.get('subtitle', '')} ({when:%d/%m %H:%M})"


def browser():
    from playwright.sync_api import sync_playwright
    return sync_playwright().start()


def check_card(event):
    """Unas horas antes: abre la página de la velada en UFC.com y comprueba que se ven sus combates."""
    try:
        playwright = browser()
        try:
            chromium = playwright.chromium.launch(headless=True)
            LAST["chromium"] = chromium.version
            try:
                page = chromium.new_page()
                started = time.time()
                page.goto(UFC + event["id"], wait_until="domcontentloaded", timeout=90_000)
                loaded = time.time() - started
                page.wait_for_timeout(8000)
                count = page.evaluate(CARD_JS)
            finally:
                chromium.close()
        finally:
            playwright.stop()
    except Exception as error:
        result = {"ok": False, "detail": f"No se pudo abrir UFC.com ({(str(error).splitlines() or [type(error).__name__])[0][:120]})"}
    else:
        expected = len(event.get("bouts") or [])
        result = ({"ok": True, "detail": f"Página de UFC.com leída: {count} de {expected} combates", "seconds": round(loaded, 1)} if count else
                  {"ok": False, "detail": "La página de UFC.com no muestra combates (puede haber cambiado o bloquear este equipo)"})
    log.info("Comprobación previa de %s: %s", event["id"], result["detail"])
    return result


def follow(event):
    """Sigue una velada hasta que termina (o sale de su ventana): lee cada 15 s y envía los cambios."""
    playwright = browser()
    chromium = playwright.chromium.launch(headless=True)
    page = chromium.new_page()
    url = UFC + event["id"]
    log.info("Velada en curso: %s. Abriendo %s", describe(event), url)
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    last, opened, checked, beat = None, time.time(), time.time(), 0.0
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
                except KeyRejected:
                    key_rejected()
                except Exception as error:
                    log.info("No se pudo enviar (%s); se reintenta.", error)
            if time.time() - beat > 60:   # Cada minuto, «sigo aquí» con lo que ve.
                beat = time.time()
                shown = page.evaluate(CARD_JS)
                heartbeat("siguiendo" if shown else "problema",
                          f"{len(results)} de {total} resultados leídos" if shown else "La página de UFC.com no muestra combates",
                          event["id"])
            if total and len(results) >= total:
                log.info("Todos los combates tienen resultado: fin de la velada.")
                return
            if time.time() - checked > 300:
                checked = time.time()
                current = live_event()
                if not current or current["id"] != event["id"]:
                    log.info("La velada ha salido de su ventana del día.")
                    return
            time.sleep(READ_EVERY)
    finally:
        chromium.close()
        playwright.stop()


def update(latest):
    """Si CageInfo tiene una versión más nueva, la descarga (con la misma clave), comprueba que arranca y sustituye este
    archivo; guarda el anterior como ufcinfo_robot.anterior. Devuelve True si hay que reiniciar."""
    if not isinstance(latest, int) or latest <= VERSION or os.environ.get("UFCINFO_ROBOT_NO_UPDATE"):
        return False
    log.info("Hay una versión nueva del robot (%d → %d). Actualizando…", VERSION, latest)
    fresh = FILE.with_suffix(".nuevo")
    try:
        code = call("/api/robot/update").decode("utf-8")
        compile(code, str(FILE), "exec")
        fresh.write_text(code, encoding="utf-8")
        check = subprocess.run([sys.executable, str(fresh), "--comprobar-version", str(latest)], cwd=HERE, timeout=120,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if check.returncode != 0:
            raise RuntimeError("la versión nueva no arranca bien")
        shutil.copy2(FILE, FILE.with_suffix(".anterior"))
        os.replace(fresh, FILE)
    except KeyRejected:
        key_rejected()
        return False
    except Exception as error:
        log.info("No se pudo actualizar (%s). Sigue funcionando la versión %d.", error, VERSION)
        fresh.unlink(missing_ok=True)
        return False
    log.info("Actualizado a la versión %d. Reiniciando el robot…", latest)
    return True


def restart():
    args = [sys.executable, str(FILE)] + sys.argv[1:]
    if os.name == "nt":
        subprocess.Popen(args, cwd=HERE, creationflags=0x00000008 | 0x00000200)
        sys.exit(0)
    os.execv(sys.executable, args)


def run():
    log.info("Robot en marcha · %s · versión %d.", NAME, VERSION)
    checked = {}   # velada → hora de su última comprobación previa
    while True:
        pause = 300
        try:
            events = upcoming_events()
            event = live_event(events)
            if event:
                follow(event)
                pause = 60
            else:
                soon = coming_soon(events)
                check = None
                if soon and time.time() - checked.get(soon["id"], 0) > 2 * 3600:
                    checked[soon["id"]] = time.time()
                    check = check_card(soon)
                following = soon or (events[0] if events else None)
                waiting = "Próxima velada: " + describe(following) if following else "No hay veladas anunciadas"
                answer = heartbeat("esperando", waiting, following["id"] if following else None, check)
                if answer.get("checkNow") and following:
                    # «Comprobar ahora» en Tus robots: comprueba ya la página de la próxima velada y lo cuenta.
                    log.info("Han pedido comprobar ahora la página de %s.", describe(following))
                    checked[following["id"]] = time.time()
                    answer = heartbeat("esperando", waiting, following["id"], check_card(following))
                if update(answer.get("version")):
                    restart()
                if answer.get("restart"):
                    # «Reiniciar» en Tus robots (nunca durante una velada: entonces espera a que termine).
                    log.info("Han pedido reiniciar el robot desde CageInfo. Reiniciando…")
                    restart()
        except Exception as error:
            reason = (str(error).splitlines() or [type(error).__name__])[0][:150]
            log.info("Error: %s. Nuevo intento en 1 minuto.", reason)
            heartbeat("error", reason)
            pause = 60
        time.sleep(pause)


def test(url):
    playwright = browser()
    chromium = playwright.chromium.launch(headless=True)
    page = chromium.new_page()
    print("Abriendo", url, "…")
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    page.wait_for_timeout(8000)
    shown = page.evaluate(CARD_JS)
    results = page.evaluate(READ_JS)
    chromium.close()
    playwright.stop()
    print(f"Combates que se ven en la página: {shown}.")
    if not results:
        print("Aún no hay resultados en la página (o no se han podido leer).")
    for r in results:
        who = "Gana " + r["winner"] if r["winner"] else ("Empate" if r["outcome"] == "draw" else "Sin resultado")
        print(f"- {who} · {r['red']} vs {r['blue']} · {r['method']} R{r['round']} {r['time']}")
    print(f"{len(results)} combate(s) con resultado. Modo prueba: no se ha enviado nada.")


def stop_others():
    """Para los robots de este archivo que estén en marcha en este equipo (menos este mismo proceso)."""
    script = (f"Get-CimInstance Win32_Process | Where-Object {{ $_.Name -like 'python*' -and $_.ProcessId -ne {os.getpid()} "
              f"-and $_.CommandLine -like '*{FILE.name}*' }} | Invoke-CimMethod -MethodName Terminate")
    subprocess.call(["powershell", "-NoProfile", "-Command", script], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def install():
    print("Instalando lo necesario (puede tardar unos minutos la primera vez)…")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", "playwright"])
    subprocess.check_call([sys.executable, "-m", "playwright", "install", "chromium"])
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else sys.executable)
    if os.name == "nt":
        stop_others()   # Si ya estaba en marcha (por ejemplo, una versión anterior), se para antes de arrancar este.
        # Arranque con Windows en «Inicio» del propio usuario (como Spotify o Discord): no pide administrador.
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, TASK, 0, winreg.REG_SZ, f'"{runner}" "{FILE}"')
        subprocess.call(["schtasks", "/Delete", "/F", "/TN", TASK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen([runner, str(FILE)], cwd=HERE, creationflags=0x00000008 | 0x00000200)
        print(f"Listo: el robot «{NAME}» arranca con Windows y ya está en marcha en segundo plano.")
    else:
        print(f"Instalado. En este sistema arráncalo con: python ufcinfo_robot.py & (aparecerá como «{NAME}»)")
    print("Para ver qué hace: python ufcinfo_robot.py --estado, o en «Tu cuenta» de CageInfo.")


def uninstall():
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, TASK)
        except OSError:
            pass
        subprocess.call(["schtasks", "/Delete", "/F", "/TN", TASK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stop_others()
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
    elif args[:1] == ["--estado"]:
        status()
    elif args[:1] == ["--prueba"]:
        test(args[1] if len(args) > 1 else "https://www.ufc.com/events")
    elif args[:1] == ["--version"]:
        print(VERSION)
    elif args[:1] == ["--comprobar-version"]:   # Lo usa la actualización: la versión nueva arranca y es la esperada.
        sys.exit(0 if args[1:2] == [str(VERSION)] else 3)
    else:
        run()
'''


def robot_pc_script(origin, key):
    return (PC_TEMPLATE.replace("__ORIGIN_JSON__", json.dumps(origin)).replace("__KEY_JSON__", json.dumps(key))
            .replace("__VERSION__", str(ROBOT_PC_VERSION)).replace("__READ_JS__", "r'''" + READ_JS + "'''"))
