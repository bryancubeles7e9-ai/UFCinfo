// Owner's control panel (/admin). Reads /api/admin/overview, which only answers to SITE_OWNER's session.
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
const REFRESH_MS = 60_000;
let csrf = '';
let data = null;
let loadedAt = 0;

export function ago(seconds, now) {
  if (!seconds) return 'nunca';
  const diff = Math.max(0, now - seconds);
  if (diff < 60) return 'hace un momento';
  if (diff < 3600) return `hace ${Math.floor(diff / 60)} min`;
  if (diff < 86400) return `hace ${Math.floor(diff / 3600)} h`;
  const days = Math.floor(diff / 86400);
  return `hace ${days} día${days === 1 ? '' : 's'}`;
}

export function when(seconds) {
  if (!seconds) return '—';
  return new Date(seconds * 1000).toLocaleString('es-ES', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Madrid'});
}

const dot = kind => `<span class="dot ${kind}" aria-hidden="true"></span>`;
const tile = (value, label) => `<div class="tile"><b>${esc(value)}</b><span>${esc(label)}</span></div>`;

function alertsHTML(d) {
  if (!d.alerts.length) return '<strong>✓ Todo en orden</strong><p class="note">Datos al día, copias hechas y sin errores de visitantes en las últimas 24 horas.</p>';
  return `<strong>⚠ ${d.alerts.length === 1 ? 'Hay 1 cosa que mirar' : `Hay ${d.alerts.length} cosas que mirar`}</strong><ul>${d.alerts.map(a => `<li>${esc(a)}</li>`).join('')}</ul>`;
}

export function statusHTML(d) {
  const {jobs, server, backups} = d.status;
  const rows = jobs.map(j => {
    const kind = j.id === 'rumors' && j.status !== 'success' ? '' : j.failures >= 2 || j.late ? 'bad' : j.failures || j.pending ? 'warn' : 'ok';
    const extra = j.failures ? ` <span class="tag ${j.failures >= 2 ? 'bad' : 'warn'}">${j.failures} fallo${j.failures === 1 ? '' : 's'}</span>` :
      j.pending ? ` <span class="tag warn">${j.pending} pendiente${j.pending === 1 ? '' : 's'}</span>` : '';
    return `<tr><td>${dot(kind)}${esc(j.name)}${extra}</td><td class="num">${esc(ago(j.lastSuccess, d.now))}</td></tr>`;
  }).join('');
  const githubOld = !backups.github || d.now - backups.github > 50 * 3600;
  const local = backups.local.length
    ? `<table><tr><th>Día</th><th class="num">Tamaño</th></tr>${backups.local.map(b => `<tr><td>${esc(b.day)}</td><td class="num">${esc(b.sizeKB)} KB</td></tr>`).join('')}</table>`
    : '<p class="muted">Todavía no hay copias en el servidor.</p>';
  const disk = server.freeMB == null ? '—' : `${server.freeMB} MB libres de ${server.totalMB} MB`;
  return `<div class="grid">
    <div class="card"><h2>Datos de la web</h2>
      <table><tr><th>Actualización</th><th class="num">Última correcta</th></tr>${rows || '<tr><td colspan="2" class="muted">Sin datos.</td></tr>'}</table>
      <p class="note">Se actualizan a las 08:00 y 14:00 (Madrid) y después de cada velada.</p></div>
    <div class="card"><h2>Copias de seguridad</h2>
      <h3>GitHub (cifrada, 90 días)</h3>
      <p>${dot(githubOld ? 'bad' : 'ok')}Última copia: <strong>${esc(ago(backups.github, d.now))}</strong> <span class="muted">${esc(when(backups.github))}</span></p>
      <h3>En el servidor (7 días)</h3>${local}</div>
    <div class="card"><h2>Servidor</h2>
      <table>
        <tr><td>${dot(server.healthy ? 'ok' : 'bad')}Base de datos y disco</td><td class="num">${server.healthy ? 'Bien' : 'Problema'}</td></tr>
        <tr><td>En marcha desde</td><td class="num">${esc(when(server.startedAt))}</td></tr>
        <tr><td>Versión publicada</td><td class="num"><code>${esc(server.commit || '—')}</code></td></tr>
        <tr><td>Disco</td><td class="num">${esc(disk)}</td></tr>
        <tr><td>Base de datos</td><td class="num">${esc(server.databaseKB)} KB</td></tr>
      </table>
      <h3>Paradas del servidor (30 días)</h3>${(d.status.stops || []).length ? `<table>${d.status.stops.map(x =>
        `<tr><td>${dot(x.ended - x.started > 600 ? 'bad' : 'warn')}${esc(when(x.started))}</td><td class="num">${esc(Math.max(1, Math.round((x.ended - x.started) / 60)))} min</td></tr>`).join('')}</table>
        <p class="note">Las de 3 a 5 minutos suelen ser publicaciones de una versión nueva.</p>` : '<p class="muted">Ninguna.</p>'}
      ${d.followups.length ? `<h3>Revisiones tras las veladas</h3><table>${d.followups.map(f =>
        `<tr><td>${dot(f.ok ? 'ok' : 'bad')}${esc(f.event_id)} <span class="muted">(${f.check_no === 1 ? '1.ª' : '2.ª'})</span></td><td class="num">${f.ok ? 'Todo bien' : 'Faltaba algo'}</td></tr>`).join('')}</table>` : ''}
    </div></div>`;
}

const SECTION_NAMES = {inicio: 'Inicio', eventos: 'Carteleras', luchadores: 'Luchadores', rankings: 'Rankings',
  laboratorio: 'Fight Lab', pickem: "Pick'em", guardados: 'Tu esquina', rumores: 'Rumores'};

function dayLabel(day, long) {
  const date = new Date(day + 'T12:00:00Z');
  return date.toLocaleDateString('es-ES', long ? {weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC'} : {day: 'numeric', month: 'short', timeZone: 'UTC'});
}

export function visitsChart(daily) {
  const max = Math.max(1, ...daily.map(d => d.visitors));
  const peak = daily.reduce((best, d) => (d.visitors > best.visitors ? d : best), daily[0]);
  const bars = daily.map((d, i) => {
    const height = d.visitors ? Math.max(3, Math.round(d.visitors / max * 100)) : 0;
    const label = `${dayLabel(d.day, true)}: ${d.visitors} visitante${d.visitors === 1 ? '' : 's'}, ${d.views} página${d.views === 1 ? '' : 's'} vista${d.views === 1 ? '' : 's'}`;
    return `<div class="vbar${i === daily.length - 1 ? ' today' : ''}" tabindex="0" role="img" aria-label="${esc(label)}" data-tip="${esc(label)}">
      <span style="height:${height}%"></span></div>`;
  }).join('');
  return `<div class="vchart" aria-label="Visitantes por día, últimos 30 días">
      <div class="vchart-max"><span>${esc(max)}</span></div>
      <div class="vbars">${bars}</div>
      <div class="vaxis"><span>${esc(dayLabel(daily[0].day))}</span><span>Hoy</span></div>
    </div>
    ${peak.visitors ? `<p class="note">Día con más visitantes: ${esc(dayLabel(peak.day, true))} (${esc(peak.visitors)}).</p>` : ''}
    <details class="vtable"><summary>Ver los datos en tabla</summary><table><tr><th>Día</th><th class="num">Visitantes</th><th class="num">Páginas</th></tr>
      ${daily.slice().reverse().map(d => `<tr><td>${esc(dayLabel(d.day))}</td><td class="num">${esc(d.visitors)}</td><td class="num">${esc(d.views)}</td></tr>`).join('')}</table></details>`;
}

export function visitsHTML(d) {
  const v = d.visits;
  const list = (items, key, name) => items.length ? `<table>${items.map(x =>
    `<tr><td>${esc(name(x.name))}</td><td class="num">${esc(x[key])}</td></tr>`).join('')}</table>` : '<p class="muted">Todavía no hay datos.</p>';
  const people = v.devices.mobile + v.devices.desktop;
  const share = n => people ? Math.round(n / people * 100) + ' %' : '—';
  return `<div class="grid">
    <div class="card wide"><h2>Visitas</h2>
      <div class="tiles">${tile(v.today.visitors, 'visitantes hoy')}${tile(v.week.visitors, 'en 7 días')}${tile(v.month.visitors, 'en 30 días')}${tile(v.month.views, 'páginas vistas en 30 días')}</div>
      <h3>Visitantes por día</h3>${visitsChart(v.daily)}
      <p class="note">Sin cookies ni datos personales: un visitante se distingue solo dentro del mismo día, así que quien vuelve otro día cuenta otra vez. Tus propias visitas no cuentan.</p></div>
    <div class="card"><h2>Secciones</h2><p class="muted">Páginas vistas en 30 días.</p>${list(v.sections, 'views', n => SECTION_NAMES[n] || n)}</div>
    <div class="card"><h2>Dispositivos</h2>
      <table><tr><td>Móvil</td><td class="num">${esc(share(v.devices.mobile))}</td></tr><tr><td>Ordenador</td><td class="num">${esc(share(v.devices.desktop))}</td></tr>
      <tr><td>Con la aplicación instalada</td><td class="num">${esc(v.devices.app)}</td></tr></table>
      <h3>De dónde llegan</h3>${list(v.sources, 'visits', n => n)}
      <p class="note">Solo cuando vienen de otra web (Google, Instagram…). Quien escribe la dirección o usa un marcador no aparece.</p></div>
  </div>`;
}

export function robotsHTML(d) {
  const r = d.robots;
  const card = r.nextCard;
  const next = card ? `<p>${dot(card.warning ? 'bad' : 'ok')}Próxima velada: <strong>${esc(card.title)}</strong>, empieza ${esc(when(card.firstStart))}.
    ${card.warning ? '<strong>Ningún robot conectado.</strong>' : ''}</p>` : '<p class="muted">No hay ninguna velada próxima.</p>';
  const people = r.people.map(p => {
    const robots = p.robots.length ? p.robots.map(b => {
      const old = b.kind === 'pc' && b.version && b.version < r.latestVersion;
      return `<div class="robot">${dot(!b.keyCurrent ? 'bad' : b.online ? 'ok' : '')}<strong>${esc(b.name)}</strong>
        <span class="tag">${b.kind === 'pc' ? 'PC' : 'Navegador'}${b.version ? ' v' + esc(b.version) : ''}</span>
        ${old ? '<span class="tag warn">se actualizará solo</span>' : ''}
        ${!b.keyCurrent ? '<span class="tag bad">clave antigua</span>' : ''}
        <span class="muted">${b.online ? 'conectado' : esc(ago(b.lastSeen, d.now))}${b.state ? ' · ' + esc(b.state) : ''}</span></div>`;
    }).join('') : '<p class="muted">Ningún robot en los últimos 30 días.</p>';
    const rejected = p.rejected.map(x => `<div class="robot">${dot('bad')}<span>“${esc(x.name)}” intentó conectarse con una clave antigua ${esc(ago(x.lastSeen, d.now))}.</span></div>`).join('');
    return `<div class="person"><h3>${esc(p.username)}</h3>${robots}${rejected}</div>`;
  }).join('');
  return `<div class="grid">
    <div class="card"><h2>Robots de resultados</h2>${next}${people || '<p class="muted">No hay cuentas en LIVE_ADMINS.</p>'}
      <p class="note">Para descargar o instalar un robot, ve a «Mi cuenta» en la web. Descargar uno nuevo invalida la clave del anterior.</p></div>
    <div class="card"><h2>Avisos por correo</h2>
      <p>Te llega un correo si 3 horas antes de una velada no hay ningún robot conectado, y si después falta algún dato.</p>
      <div class="row"><button type="button" id="test-email">Enviarme un correo de prueba</button><span class="muted" id="test-email-status" role="status"></span></div></div>
  </div>`;
}

export function usersHTML(d) {
  const u = d.users, p = d.pickem;
  const recent = u.recent.length ? `<table>${u.recent.map(x => `<tr><td>${esc(x.username)}</td><td class="num">${esc(ago(x.createdAt, d.now))}</td></tr>`).join('')}</table>`
    : '<p class="muted">Se apuntan a partir de ahora (las cuentas anteriores no guardaban la fecha de alta).</p>';
  const next = p.next ? `<p><strong>${esc(p.next.title)}</strong><br><span class="muted">${p.next.closed ? 'Apuestas cerradas' : 'Se cierra ' + esc(when(p.next.closesAt))} · ${esc(p.next.bouts)} combates</span></p>
    <div class="tiles">${tile(p.next.entries, 'han apostado')}${tile(Math.max(0, u.total - p.next.entries), 'aún no')}</div>` : '<p class="muted">No hay ninguna velada abierta.</p>';
  const leaders = p.leaders.length ? `<table><tr><th>#</th><th>Jugador</th><th class="num">Puntos</th><th class="num hide-small">Aciertos</th></tr>${p.leaders.map(l =>
    `<tr><td>${esc(l.position ?? '—')}</td><td>${esc(l.alias)}</td><td class="num">${esc(l.score ?? '—')}</td><td class="num hide-small">${esc(l.correct)}/${esc(l.total)}</td></tr>`).join('')}</table>` : '<p class="muted">Todavía no hay apuestas puntuadas.</p>';
  return `<div class="grid">
    <div class="card"><h2>Usuarios</h2>
      <div class="tiles">${tile(u.total, 'cuentas')}${tile(u.new7, 'nuevas en 7 días')}${tile(u.verifiedEmail, 'con email confirmado')}${tile(u.signedIn, 'con sesión abierta')}</div>
      <h3>Últimas altas</h3>${recent}
      <p class="note">${esc(u.google)} con Google. No se muestran emails ni otros datos personales.</p></div>
    <div class="card"><h2>Pick'em</h2>
      <h3>Próxima velada</h3>${next}
      <h3>Clasificación general</h3>${leaders}
      <p class="note">${esc(p.players ?? 0)} jugadores · ${esc(p.entriesTotal ?? 0)} apuestas guardadas en total.</p></div>
  </div>`;
}

export function errorsHTML(d) {
  if (!d.errors.length) return '<div class="card"><h2>Errores de visitantes</h2><p>✓ Ningún error en los últimos 30 días.</p></div>';
  const items = d.errors.map(e => {
    const where = [e.source && `${e.source}${e.line ? ':' + e.line : ''}${e.column ? ':' + e.column : ''}`, e.view && `sección «${e.view}»`].filter(Boolean).join(' · ');
    return `<div class="error"><div class="row"><span class="tag ${d.now - e.lastSeen < 86400 ? 'bad' : ''}">${esc(e.count)} ${e.count === 1 ? 'vez' : 'veces'}</span>
      <code>${esc(e.message)}</code></div>
      <div class="meta">${where ? esc(where) + '<br>' : ''}Última: ${esc(ago(e.lastSeen, d.now))} · primera: ${esc(when(e.firstSeen))}${e.browser ? '<br>' + esc(e.browser) : ''}</div>
      <div class="row" style="margin-top:6px"><button type="button" data-clear="${esc(e.key)}">Marcar como resuelto</button></div></div>`;
  }).join('');
  return `<div class="card"><div class="row"><h2 style="margin:0">Errores de visitantes</h2><span class="spacer"></span><button type="button" data-clear="">Borrar todos</button></div>
    <p class="note">Fallos que han visto los visitantes en su navegador, agrupados. Se borran solos si no vuelven a pasar en 30 días.</p>${items}</div>`;
}

function render() {
  $('#gate').hidden = true;
  $('#panel').hidden = $('#tabs').hidden = false;
  const alerts = $('#alerts');
  alerts.className = 'alerts ' + (data.alerts.length ? 'bad' : 'good');
  alerts.innerHTML = alertsHTML(data);
  $('#tab-estado').innerHTML = statusHTML(data);
  $('#tab-robots').innerHTML = robotsHTML(data);
  $('#tab-usuarios').innerHTML = usersHTML(data);
  $('#tab-errores').innerHTML = errorsHTML(data);
  $('#tab-visitas').innerHTML = visitsHTML(data);
  const recent = data.errors.filter(e => data.now - e.lastSeen < 86400).length;
  const link = document.querySelector('[data-tab="errores"]');
  link.innerHTML = 'Errores' + (recent ? `<span class="count">${recent}</span>` : '');
  stamp();
}

function stamp() {
  if (loadedAt) $('#updated').textContent = 'Actualizado ' + ago(Math.floor(loadedAt / 1000), Math.floor(Date.now() / 1000));
}

function gate(message) {
  $('#panel').hidden = $('#tabs').hidden = true;
  $('#gate').hidden = false;
  $('#gate').innerHTML = message;
}

async function load() {
  $('#refresh').disabled = true;
  try {
    if (!csrf) {
      const session = await (await fetch('/api/auth/session', {credentials: 'same-origin', cache: 'no-store'})).json();
      if (!session.user) return gate('<h2>Panel</h2><p>Inicia sesión en la web con tu cuenta y vuelve a abrir esta página.</p><p><a class="button" href="/">Ir a la web</a></p>');
      csrf = session.csrf;
    }
    const response = await fetch('/api/admin/overview', {credentials: 'same-origin', cache: 'no-store'});
    if (response.status === 404 || response.status === 401) return gate('<h2>Panel</h2><p>Esta página no está disponible para tu cuenta.</p><p><a class="button" href="/">Volver a la web</a></p>');
    if (!response.ok) throw new Error(String(response.status));
    data = await response.json();
    loadedAt = Date.now();
    render();
  } catch {
    if (data) $('#updated').textContent = 'No se pudo actualizar; se muestran los últimos datos.';
    else gate('<h2>Panel</h2><p>No se pudo cargar. Inténtalo de nuevo en un momento.</p>');
  } finally {
    $('#refresh').disabled = false;
  }
}

function showTab(name) {
  const tab = ['estado', 'visitas', 'robots', 'usuarios', 'errores'].includes(name) ? name : 'estado';
  document.querySelectorAll('[data-section]').forEach(s => { s.hidden = s.dataset.section !== tab; });
  document.querySelectorAll('[data-tab]').forEach(a => {
    a.classList.toggle('active', a.dataset.tab === tab);
    if (a.dataset.tab === tab) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
}

async function post(path, body) {
  const response = await fetch(path, {method: 'POST', credentials: 'same-origin',
    headers: {'Content-Type': 'application/json', 'X-Octagon-CSRF': csrf}, body: JSON.stringify(body || {})});
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(answer.error || 'No se pudo completar.');
  return answer;
}

if (typeof document !== 'undefined' && document.getElementById('panel')) {
  window.addEventListener('hashchange', () => showTab(location.hash.slice(1)));
  showTab(location.hash.slice(1));
  $('#refresh').addEventListener('click', load);
  document.addEventListener('click', async event => {
    const clear = event.target.closest('[data-clear]');
    if (clear) {
      const all = !clear.dataset.clear;
      if (all && !window.confirm('¿Borrar todos los errores de la lista?')) return;
      clear.disabled = true;
      try { await post('/api/admin/errors/clear', all ? {} : {key: clear.dataset.clear}); await load(); }
      catch (error) { clear.disabled = false; window.alert(error.message); }
    }
    if (event.target.id === 'test-email') {
      const button = event.target, status = $('#test-email-status');
      button.disabled = true;
      try { const answer = await post('/api/robot/test-email'); status.textContent = `Enviado a ${answer.to}. Si no lo ves, mira en spam.`; }
      catch (error) { status.textContent = error.message; }
      setTimeout(() => { button.disabled = false; }, 60_000);
    }
  });
  setInterval(() => { if (document.visibilityState === 'visible') load(); }, REFRESH_MS);
  setInterval(stamp, 15_000);
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && Date.now() - loadedAt > REFRESH_MS) load(); });
  load();
}
