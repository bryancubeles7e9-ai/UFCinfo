import {confirmationIcon, animatePickChoice} from './action-feedback.js';
import { recentForm, formChips } from './recent-form.js';
import {revealPickResults, highlightRankRow, whenVisible} from './showcase-motion.js';
import {countFigures} from './profile-figures.js';
import {nextPickEvent, closingTime, isClosed, pickKey, picksFor, readPicks, pickResult, pickSummary, selection, pickMethods, pickPoints, resultMethod, countdownText} from './pickem-model.js';
import {directoryFighterByName} from './fighter-directory.js';
import {escapeHTML as esc, boutDivisionLabel} from './utils.js';
import {getLocale} from './i18n.js';
import {countryLabel, countryFlag} from './fighter-country.js';
import {renderBoutTime} from './bout-schedule.js';
import {accountRequest} from './account.js';
import {followedBoutFighters, followedBoutBadge} from './following.js';
import { thumbSrcAttributes } from './photo-thumb.js';

export function initializePickem({getFavoriteIds = () => []} = {}) {
  const root = document.querySelector('#pickem-content');
  let storage;
  try { storage = window.localStorage; } catch {}
  let local = readPicks(storage), events = [], state = null, selected = '', draft = {}, dirty = false;
  let busy = false, generation = 0, message = '', scope = 'all', page = 1, ranking = null, rankingError = false;
  let serverOffset = 0, rankGeneration = 0, draftRevision = 0, confirmedAt = null;
  let revealedResults = '', findingMe = false;
  const now = () => Date.now() + serverOffset;
  const date = value => new Date(value).toLocaleString(getLocale(), {dateStyle:'medium', timeStyle:'short'});
  function current() {
    return state?.events.find(item => item.event.id === selected) || null;
  }
  function eventData() { return current()?.event || nextPickEvent(events); }
  function closed() {
    const item = current();
    return item ? item.event.id !== state.nextEventId || item.closed || now() >= item.closesAt : !eventData() || isClosed(eventData());
  }
  function useState(next, mergeGuest = true) {
    confirmedAt = null;
    const wasNext = selected === state?.nextEventId;
    state = next; serverOffset = next.serverTime - Date.now();
    if (!selected || (wasNext && selected !== next.nextEventId) || !next.events.some(item => item.event.id === selected)) {
      selected = next.nextEventId || next.events.find(item => item.joined)?.event.id || '';
    }
    const item = current();
    draft = item ? picksFor(item.event, item.picks) : {}; draftRevision = item?.revision || 0; dirty = false;
    // Picks made as a guest in this browser join the account automatically (the account's own picks win).
    if (mergeGuest && next.authenticated && item && !closed()) {
      const guest = picksFor(item.event, local[item.event.id]);
      const added = Object.keys(guest).filter(key => !(key in draft));
      if (added.length) { draft = {...guest, ...draft}; dirty = true; message = 'Hemos añadido los picks que hiciste sin cuenta. Guárdalos para que cuenten.'; return true; }
    }
    return false;
  }
  function pastEvent() {
    const archived = state?.events.map(item => item.event) || [];
    return [...archived, ...events].filter(e => e.status === 'completed' && Date.parse(e.date) < now())
      .sort((a,b) => Date.parse(b.date) - Date.parse(a.date))[0] || null;
  }
  function personalRanking() {
    if (!state?.authenticated || !ranking || rankingError) return '';
    const me = ranking.me;
    if (!me) return '<div class="pickem-personal"><h3>Tu clasificación</h3><p>Tu posición aparecerá cuando participes en esta clasificación.</p></div>';
    return `<div class="pickem-personal"><h3>Tu clasificación</h3><p translate="no">${esc(me.alias)}</p>
      <dl class="pickem-personal-stats"><div><dt>Posición</dt><dd>${me.position === null ? '—' : '#' + me.position}</dd></div><div><dt>Puntos</dt><dd>${me.score === null ? '—' : me.score.toLocaleString(getLocale())}</dd></div><div><dt>Aciertos</dt><dd>${me.correct} / ${me.total}</dd></div><div><dt>Veladas</dt><dd>${me.played}</dd></div></dl>
      ${me.score === null ? '<p class="data-note">Tus resultados están pendientes. La posición se asignará al finalizar la velada.</p>' : ''}
      ${me.pending ? `<p><span>Veladas pendientes</span>: ${me.pending}</p>` : ''}
      ${ranking.myPage && ranking.myPage !== page ? '<button class="outline-button small" id="pickem-find-me">Ver mi posición en la tabla</button>' : ''}</div>`;
  }
  function countdown(event, item) {
    const remaining = countdownText(item?.closesAt || closingTime(event), now());
    return `<div class="pickem-countdown"><span id="pickem-countdown-label">${closed() || !remaining ? 'Pronósticos cerrados' : 'Tiempo para el cierre'}</span>${!closed() && remaining ? `<output id="pickem-countdown" class="${closingSoon(event,item) ? 'is-closing' : ''}" role="timer" aria-live="off" aria-labelledby="pickem-countdown-label" translate="no">${remaining}</output>` : ''}</div>`;
  }
  function closingSoon(event, item) {
    return (item?.closesAt || closingTime(event)) - now() <= 60000;
  }
  function tickCountdown() {
    const timer = root.querySelector('#pickem-countdown');
    if (!timer || !eventData()) return;
    const remaining = countdownText(current()?.closesAt || closingTime(eventData()), now());
    if (closed() || !remaining) { render(); return; }
    timer.textContent = remaining;
    timer.classList.toggle('is-closing', closingSoon(eventData(), current()));
  }
  function board() {
    return `<section class="panel pickem-ranking"><h2>Ranking Pick’em</h2><p>Victoria general: 100 puntos. Ganador y método exactos: 350 puntos. El ranking suma los puntos de las veladas finalizadas.</p>
    <label>Clasificación <select id="pickem-scope"><option value="all" ${scope==='all'?'selected':''}>Histórica</option>${eventData()?`<option value="event" ${scope==='event'?'selected':''}>Esta velada</option>`:''}${pastEvent()?`<option value="past" ${scope==='past'?'selected':''}>Velada pasada</option>`:''}</select></label>
    ${personalRanking()}
    ${rankingError ? '<p role="status">No se pudo cargar el ranking.</p>' : !ranking ? '<p>Cargando ranking…</p>' : `<div class="pickem-table" tabindex="0" role="region" aria-label="Clasificación de Pick’em"><table><thead><tr><th>Posición</th><th>Nombre de usuario</th><th>Puntos</th><th>Veladas</th><th>Aciertos</th><th>Pendientes</th></tr></thead><tbody>${ranking.rows.map(r=>`<tr class="${r.isYou?'is-you':''}"><td>${r.position ?? '—'}</td><td><span translate="no">${esc(r.alias)}</span>${r.isYou?' <span class="pickem-you">Tú</span>':''}</td><td>${r.score === null ? '—' : r.score.toLocaleString(getLocale(),{maximumFractionDigits:2})}</td><td>${r.played}</td><td>${r.correct} / ${r.total}</td><td>${r.pending}</td></tr>`).join('') || '<tr><td colspan="6">Todavía no hay participantes.</td></tr>'}</tbody></table></div><div class="pickem-pagination"><button class="outline-button small" data-rank-page="-1" ${page<=1?'disabled':''}>Anterior</button><span>${page} / ${Math.max(1,Math.ceil(ranking.total/50))}</span><button class="outline-button small" data-rank-page="1" ${page*50>=ranking.total?'disabled':''}>Siguiente</button></div>`}</section>`;
  }
  function results(event, item) {
    if (!item?.joined || !item.closed) return '';
    const counts = pickSummary(event, item.picks);
    return `<section class="panel pickem-results" aria-labelledby="pickem-results-title"><h2 id="pickem-results-title">Resumen de tus resultados</h2>
      <p><strong>${item.result.void ? 'Velada anulada' : item.result.final ? 'Puntuación final' : 'Puntuación provisional'}</strong></p>
      <dl class="pickem-result-stats"><div><dt>Puntos</dt><dd>${item.result.score}</dd></div><div><dt>Aciertos</dt><dd>${counts.correct}</dd></div><div><dt>Fallos</dt><dd>${counts.wrong}</dd></div><div><dt>Sin elegir</dt><dd>${counts.unpicked}</dd></div><div><dt>Resultados pendientes</dt><dd>${counts.pending}</dd></div><div><dt>Empates y anulados</dt><dd>${counts.void}</dd></div></dl>
      ${!item.result.final && !item.result.void ? '<p class="data-note">El resumen se actualizará cuando se confirmen los resultados. Los puntos se incorporan al ranking al finalizar la velada.</p>' : ''}</section>`;
  }
  function resultBorder(bout, item) {
    if (!item?.joined || !item.closed) return '';
    const status = pickResult(bout, item.picks);
    if (resultMethod(bout.method) === 'other' || status === 'void') return 'has-result result-neutral';
    if (status === 'correct') return 'has-result result-correct';
    if (status === 'wrong' || status === 'unpicked') return 'has-result result-wrong';
    return '';
  }
  function boutResult(bout, item) {
    if (!item?.joined || !item.closed) return '';
    const status = pickResult(bout, item.picks);
    const labels = {correct:'Pick acertado', wrong:'Pick fallado', unpicked:'Sin elegir', pending:'Resultado pendiente', void:'Resultado neutral'};
    return `<p class="pickem-bout-result is-${status}"><strong>${labels[status]}</strong> · ${status==='pending'?'—':pickPoints(bout,item.picks)} <span>puntos</span>${status==='void'?`<br><span>${esc(bout.outcome || 'Combate anulado')}</span>`:''}${!['pending','void'].includes(status)?`<br><span>Ganador</span>: <span translate="no">${esc(bout.winner)}</span>${bout.method?` · <span translate="no">${esc(bout.method)}</span>`:''}`:''}</p>`;
  }
  // Hidden Pick'em does not redraw (feeds and the clock would do it often); it draws when shown.
  let pendingRender = false;
  function render() {
    document.dispatchEvent?.(new Event('ufcinfo:pickem-changed'));   // The home page shows a summary (see summary()).
    if (root.closest?.('[hidden]')) { pendingRender = true; return; }
    pendingRender = false;
    const event = eventData(), item = current();
    if (!event) { root.innerHTML = `<div class="panel"><h2>Próxima cartelera pendiente</h2></div>${board()}`; return; }
    const authenticated = !!state?.authenticated;
    const picks = authenticated ? picksFor(event, draft) : picksFor(event, local[event.id]);
    const locked = closed(), count = Object.keys(picks).length;
    const favoriteIds = getFavoriteIds();
    const options = state?.events.filter(r => r.joined || r.event.id === state.nextEventId) || [];
    root.innerHTML = `<p class="data-note">Elige un luchador y una de sus cuatro opciones por combate. Inicia sesión y guarda antes del cierre.</p>${options.length ? `<label class="pickem-event-picker"><span>Velada</span> <select id="pickem-event">${options.map(r=>`<option value="${esc(r.event.id)}" ${r.event.id===selected?'selected':''}>${esc(r.event.title)} · ${esc(date(r.event.date))}</option>`).join('')}</select></label>` : ''}
      <div class="panel pickem-summary"><div><p class="eyebrow">TUS PRONÓSTICOS UFC</p><h2 translate="no">${esc(event.title)}</h2><p translate="no">${esc(date(event.date))}</p><p class="data-note">Hora local · inicio de la principal</p></div><div class="pickem-progress"><strong>${count} / ${event.bouts.filter(b=>!b._void).length}</strong><span>Pronósticos elegidos</span><progress max="${Math.max(1,event.bouts.length)}" value="${count}" aria-label="Pronósticos elegidos"></progress></div></div>
      <p><strong>100 o 350 puntos por acierto</strong> · Victoria general: 100 puntos si gana tu luchador. KO/TKO, sumisión o decisión: 350 puntos solo si aciertas ganador y método; no se suman a los 100. Si fallas el método, son 0 puntos. Empates, no contest y cancelaciones son neutrales: ni acierto ni error.</p>
      <p class="data-note">El cierre usa el primer bloque oficial disponible; sin horarios completos, cuatro horas antes de la principal. Lo controla el servidor.</p>
      <p><strong>${locked ? 'Pronósticos cerrados' : 'Puedes cambiar tus elecciones hasta el cierre'}</strong> · <time translate="no">${esc(date(item?.closesAt || closingTime(event)))}</time></p>
      ${countdown(event,item)}
      ${results(event,item)}
      <div class="panel pickem-save">
      ${authenticated ? `<p>Los pronósticos guardados participan en el ranking con tu nombre de usuario.</p><p><span>Nombre de usuario</span>: <strong translate="no">${esc(state.alias || "")}</strong></p>
      <button class="button small" id="pickem-save" ${locked || busy || !count || !dirty ? 'disabled' : ''}>${busy?'Guardando…':'Guardar pronósticos'}</button>
` : '<p>Modo invitado: tus picks son locales y no puntúan. Inicia sesión para participar en el ranking.</p><button class="button small" id="pickem-login">Iniciar sesión</button>'}
      <p id="pickem-save-status" role="status" class="${confirmedAt !== null && !dirty ? 'is-confirmed' : ''}">${confirmedAt !== null && !dirty ? confirmationIcon(Date.now() - confirmedAt) : ''}<span>${esc(message || (dirty ? 'Cambios sin guardar' : authenticated ? (item?.joined ? 'Pronósticos guardados en tu cuenta' : 'Elige tus ganadores y guarda para participar') : 'Guardado local en este navegador'))}</span></p>
      ${authenticated ? `<button type="button" class="text-link pickem-refresh" id="pickem-refresh" ${busy?'disabled':''}>Volver a cargar lo guardado en tu cuenta</button>` : ''}</div>
      <div class="pickem-grid">${event.bouts.map((bout,i)=>`<fieldset class="pickem-bout ${resultBorder(bout,item)}${followedBoutFighters(bout,favoriteIds).length ? ' is-followed' : ''}"><legend>${esc({'main':'Principal','prelims':'Preliminares','early-prelims':'Preliminares previas'}[bout.section]||'Combate')} · ${esc(boutDivisionLabel(bout.division))}</legend>${followedBoutBadge(bout,favoriteIds)}${bout._void?'<p>Combate anulado</p>':renderBoutTime(event,bout)}<div class="pickem-options">${[bout.red,bout.blue].map((name,side)=>{
        const fighter=directoryFighterByName(name), chosen=selection(picks[pickKey(bout)],bout);
        const labels={general:'Victoria sin especificar',ko:'KO/TKO',submission:'Sumisión',decision:'Decisión'};
        return `<div class="pickem-choice pickem-fighter ${chosen?.winner===name?'is-picked':''}"><img ${thumbSrcAttributes(fighter?.image||'assets/images/fighter-placeholder.svg')} alt="" loading="lazy" decoding="async" width="140" height="150"><span translate="no">${esc(name)}</span>${fighter && countryLabel(fighter,getLocale()) ? `<small class="pickem-fighter-country" translate="no"><span aria-hidden="true">${countryFlag(fighter)}</span> ${esc(countryLabel(fighter,getLocale()))}</small>` : ""}<small class="pickem-fighter-info"><span>Récord</span>: <span translate="no">${esc(fighter?.record || "—")}</span></small>${fighter ? formChips(recentForm(fighter,{before:event.date}),{compact:true}) : ""}<div class="pickem-methods" role="group" aria-label="${esc(name)}">${pickMethods.map(method=>{
          const active=chosen?.winner===name && chosen.method===method;
          return `<button type="button" class="pickem-method ${active?'is-picked':''}" data-pick-bout="${i}" data-pick-side="${side}" data-pick-method="${method}" aria-pressed="${active}" ${locked||busy||bout._void?'disabled':''}><span>${labels[method]}</span><small>${method==='general'?100:350} <span>puntos</span></small></button>`;
        }).join('')}</div></div>`;
      }).join('')}</div>${boutResult(bout,item)}</fieldset>`).join('')}</div>${board()}`;
    revealResults(event, item);
  }
  // Results play once per event and score while Pick’em is on screen; later re-renders stay still.
  function revealResults(event = eventData(), item = current()) {
    const section = root.querySelector('.pickem-results');
    if (!section || root.closest('[hidden]')) return;
    const key = `${event.id}|${item.result.score}`;
    if (key === revealedResults) return;
    revealedResults = key;
    whenVisible(section.querySelector('.pickem-result-stats'), () => countFigures(section.querySelectorAll('.pickem-result-stats dd'), {duration:1100}));
    const scored = event.bouts.map((bout, index) => ({bout, card: root.querySelectorAll('.pickem-bout')[index]}))
      .filter(({card}) => card?.classList.contains('has-result'));
    revealPickResults(scored.map(({card}) => card), scored.map(({bout}) => pickResult(bout, item.picks) === 'correct' ? pickPoints(bout, item.picks) : 0));
  }
  async function loadRanking() {
    const ticket=++rankGeneration;
    try {
      const data=await accountRequest(`pickem/ranking?scope=${encodeURIComponent(scope==='past'?pastEvent()?.id||'all':scope==='event'?eventData()?.id||'all':scope)}&page=${page}`);
      if(ticket!==rankGeneration)return;
      ranking=data; rankingError=false;
    } catch { if(ticket!==rankGeneration)return; rankingError=true; }
    render();
    if (findingMe) { findingMe=false; highlightRankRow(root.querySelector('.pickem-table tr.is-you')); }
  }
  async function refresh(discard = false) {
    if (busy) return;
    confirmedAt = null;
    const ticket=++generation;
    try {
      const data=await accountRequest('pickem/state');
      if(ticket!==generation)return;
      // Preserve unsaved edits until explicitly saved or the event is changed.
      if(!discard && dirty && state?.authenticated && data.authenticated) {
        state=data; serverOffset=data.serverTime-Date.now();
      } else if (useState(data, !discard)) { render(); await loadRanking(); return; }
      message='';
    } catch { if(ticket!==generation)return; message='No se pudo comprobar la cuenta o la cartelera. Reintenta antes de guardar.'; }
    render(); await loadRanking();
  }
  root.addEventListener('error',e=>{if(e.target.tagName==='IMG'&&!e.target.dataset.fallback){e.target.dataset.fallback='true';e.target.src='assets/images/fighter-placeholder.svg';}},true);
  root.addEventListener('change',e=>{
    if(e.target.id==='pickem-event'){confirmedAt=null;selected=e.target.value;draft=picksFor(current().event,current().picks);draftRevision=current().revision;dirty=false;message='';render();if(scope==='event'){page=1;loadRanking();}}
    if(e.target.id==='pickem-scope'){scope=e.target.value;page=1;ranking=null;render();loadRanking();}
  });
  root.addEventListener('click',async e=>{
    if(e.target.closest('#pickem-login')){document.querySelector('#account-open').click();return;}
    if(e.target.closest('#pickem-refresh')){await refresh(true);return;}
    if(e.target.closest('#pickem-find-me') && ranking?.myPage){page=ranking.myPage;findingMe=true;await loadRanking();return;}
    const pager=e.target.closest('[data-rank-page]');
    if(pager){page+=Number(pager.dataset.rankPage);await loadRanking();return;}
    const event=eventData(); if(!event||busy)return;
    if(e.target.closest('#pickem-save')) {
      if(closed()) {render();return;}
      confirmedAt=null;busy=true;message='Guardando…';render();const ticket=++generation;
      try {
        const session=await accountRequest('auth/session');
        if(ticket!==generation)return;
        if(!session.user)throw Error('Inicia sesión para guardar tus pronósticos.');
        const data=await accountRequest('me/pickem',{method:'PUT',csrf:session.csrf,body:{eventId:event.id,picks:picksFor(event,draft),revision:draftRevision}});
        if(ticket!==generation)return;
        if(local[event.id]){delete local[event.id];try{storage.setItem('ufcinfo-pickem-v1',JSON.stringify(local));}catch{}}useState(data);confirmedAt=Date.now();message='Pronósticos guardados en tu cuenta';
      } catch(error){if(ticket!==generation)return;message=error.status ? error.message : 'No se ha confirmado el guardado. Actualiza los datos y vuelve a intentarlo.';}
      finally{busy=false;render();}
      await loadRanking();return;
    }
    const button=e.target.closest('[data-pick-bout]');if(!button)return;
    if(closed()){render();return;}
    const bout=event.bouts[Number(button.dataset.pickBout)];if(!bout||bout._void)return;
    const winner=Number(button.dataset.pickSide)===0?bout.red:bout.blue;
    const method=button.dataset.pickMethod;if(!pickMethods.includes(method))return;
    confirmedAt=null;
    const value={winner,method};
    if(state?.authenticated){draft={...picksFor(event,draft),[pickKey(bout)]:value};dirty=true;message='Cambios sin guardar';}
    else {local[event.id]={...picksFor(event,local[event.id]),[pickKey(bout)]:value};try{storage.setItem('ufcinfo-pickem-v1',JSON.stringify(local));message='Guardado local en este navegador';}catch{message='No se ha podido guardar. Tus elecciones se perderán al cerrar esta página.';}}
    const i=button.dataset.pickBout,side=button.dataset.pickSide;render();
    const chosen = root.querySelector(`[data-pick-bout="${i}"][data-pick-side="${side}"][data-pick-method="${method}"]`);
    chosen?.focus({preventScroll:true});
    animatePickChoice(chosen);
  });
  document.addEventListener('ufcinfo:language-changed',render);
  document.addEventListener('ufcinfo:account-changed',()=>{confirmedAt=null;generation++;rankGeneration++;ranking=null;rankingError=false;page=1;state=null;draft={};dirty=false;message='';render();refresh();});
  window.addEventListener('storage',e=>{if(e.key==='ufcinfo-pickem-v1'||e.key===null){local=readPicks(storage);render();}});
  setInterval(tickCountdown,1000);
  document.addEventListener('visibilitychange',tickCountdown);
  // State of the next event's picks and the points of the last one played, for the home page.
  function summary() {
    const nextItem = state?.events.find(item => item.event.id === state.nextEventId) || null;
    const event = nextItem?.event || nextPickEvent(events);
    let last = null;
    if (state?.authenticated) {
      const played = state.events.filter(item => item.event.status === 'completed' && Object.keys(picksFor(item.event, item.picks)).length)
        .sort((a, b) => Date.parse(b.event.date) - Date.parse(a.event.date))[0];
      if (played) {
        const picks = picksFor(played.event, played.picks), counts = pickSummary(played.event, picks);
        last = {event: played.event, points: played.event.bouts.reduce((sum, bout) => sum + pickPoints(bout, picks), 0), correct: counts.correct, pending: counts.pending};
      }
    }
    if (!event) return {event: null, last};
    const saved = state?.authenticated ? (selected === event.id ? draft : nextItem?.picks) : local[event.id];
    const closesAt = nextItem?.closesAt || closingTime(event);
    return {event, last, picks: Object.keys(picksFor(event, saved)).length, total: event.bouts.filter(bout => !bout._void).length,
      closesAt, closed: nextItem ? Boolean(nextItem.closed) || now() >= closesAt : isClosed(event, now()),
      authenticated: Boolean(state?.authenticated), unsaved: dirty && selected === event.id};
  }
  return {render, summary, update(next){events=next;render();refresh();}, animate(){if(pendingRender)render();revealedResults='';revealResults();}};
}
