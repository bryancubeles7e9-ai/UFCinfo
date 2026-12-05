import {revealResultMotion, transitionCatalog, initializeFilterIndicators} from './interface-motion.js';
import {confirmationIcon, confirmCopy, resetCopyConfirmation, highlightSection} from './action-feedback.js';
import {enterEventBouts, pulseSharedBout, transitionEventList, revealBoutWinner} from './event-motion.js';
import {boutShareKey, boutShareUrl, parseBoutLink, resolveBoutLink} from './bout-links.js';
import {parseSharePath, fighterIdFromSlug, fighterPath, eventPath, pathSlug, shareUrl, shareLink} from './share-paths.js';
import {renderHomeHero} from './home-hero.js';
import { previousVisit, recordVisit, followedFocus, followedFightCard, makeItYours, sinceLastVisit, pickemPanel, fightOfTheDay, getReady } from "./home-feed.js";
import {initializeClientErrors, initializeRestartNotice, registerUpdatingPage, initializeOfflineNotice } from './client-errors.js';
initializeClientErrors();
initializeRestartNotice();
initializeOfflineNotice();
registerUpdatingPage();
import {countProfileFigures} from './profile-figures.js';
import {enterHomeHero, tickCountdown} from './showcase-motion.js';
import { initializePickem } from './pickem.js';
import { renderBoutTime, scheduleExplanation } from './bout-schedule.js';
import { compactFighterRow, fighterProfile, renderFighterHistory, renderFighterVideos, videoEventLink } from './fighter-presentation.js';
import { loadVideoBouts, videoBoutsLoaded, videoOnlyEvents, videoOnlyEvent } from './video-bouts.js';
import { redrawKeepingImages } from './keep-images.js';
import { liveState, liveEvent, blockStarts, inLiveWindow } from './live-event.js';
import { liveBarHTML, blockScheduleHTML, eventToolsHTML } from './live-ui.js';
import { calendarEvent, icsText } from './calendar-links.js';
import { isAwaitingResults, visibleOfficialEvents } from './event-visibility.js';
import { isLegend, legendBadge, renderLegacyDetails } from "./fighter-legacy.js";
import { createCatalogPagination } from "./catalog-pagination.js";
import { initializeDataHealth } from "./data-health.js";
import { applyFighterPhotos, refreshFighterPhotos } from "./fighter-photos-feed.js";
import { matchesChampionship } from "./fighter-championships.js";
import { countryBadge, countryLabel } from "./fighter-country.js";
import { initializeRumors } from "./rumors.js";
import { initializeMobileNavigation } from "./mobile-navigation.js";
import { initializeMobileFilters } from "./mobile-filters.js";
import { getLocale, getLanguage, initializeLanguage, translate } from "./i18n.js";
import { initializeUnits } from "./units.js";
import { initializeHeaderFit } from "./header-fit.js";
import { loadFightHistory, historyReady, recentForm, formChips, isUfcDebut, debutTag } from "./recent-form.js";
import { boutVideoBlock, eventVideoFlag, loadFightVideos, fightVideosLoaded, playerHTML, videosFor, watchPlayerErrors, markVideoFailed, unavailableHTML } from "./fight-videos.js";
import { spoilersEnabled, setSpoilersEnabled, revealResult, resultHidden, hiddenResult } from "./spoilers.js";
import { initializeAccount } from "./account.js";
import { eventCalendar } from "./calendar.js";
import { followingActivity, followingFighterCard, followingBoutCard, resolvePinnedBout, boutPinKey, followedBoutFighters, followedBoutBadge } from "./following.js";
import { additionalFighters, directoryFighters, directoryFighterById, directoryFighterByName, fighterNameLink, normalizeFighterName } from "./fighter-directory.js";
import { refreshFighterRecords } from "./fighter-records-feed.js";
import { renderExtendedFighterInfo, renderFighterConsultation } from "./fighter-info.js";
import { eventsFeed, refreshEvents, archiveSeasons, loadEventArchive, archiveLoaded, archivedEvents, archivedEvent } from "./events-feed.js";
import {
  fighters,
  fullName,
  initials,
  styleNames,
} from "./data.js";
import { createStore, validateState } from "./store.js";
import {
  $,
  escapeHTML as esc,
  formatDate,
  formatTime,
  countdown,
  toast,
  formatLocation,
  boutDivisionLabel,
} from "./utils.js";
import { legendsHallHeader, legendCard, sortLegends, filterLegends, dailyLegends } from "./legends-hall.js";
import { initializeLab } from "./lab.js";
import { initializeRankings, rankingCategories } from "./rankings.js";
import {
  stanceNames,
  hasCurrentBelt,
  championshipBadge,
  compactCombatInfo,
  renderCombatDetails,
  renderStanceDetails,
  matchesStance,
  renderChampionships,
} from "./fighter-details.js";

import { compactMartialInfo, renderMartialDetails, martialDetails } from "./fighter-martial.js";

const store = createStore();
let account = null;
let eventFeedReady = false, pendingBoutLink = null, pendingSharedEvent = null;
// False until the first paint (see the start-up below): updates arriving before it are already part of that paint.
let firstPaint = false;
// The address bar shows the shareable address of the open profile or card, and returns to / when it closes.
// Each fighter's recent form going into this bout (results before the event only).
// A fighter with no UFC bout before this card (2018–2020 included) shows «DEBUT UFC» in that place instead, on
// upcoming and finished cards alike.
function boutFormRow(event, bout) {
  if (!historyReady()) return "";
  const side = name => {
    const fighter = directoryFighterByName(name);
    const form = recentForm(fighter || {id: "", first: name, last: ""}, {before: event.date});
    return form.length ? formChips(form, {compact: true}) : isUfcDebut(fighter, {before: event.date}) ? debutTag() : "";
  };
  const red = side(bout.red), blue = side(bout.blue);
  if (!red && !blue) return "";
  return `<div class="bout-form"><div>${red}</div><div>${blue}</div></div>`;
}
// While a profile or card is open the address is clean (no "#luchadores"); the view's hash returns on close.
const viewHashPattern = /^#(inicio|eventos|luchadores|rankings|laboratorio|pickem|rumores|guardados)$/;
let savedViewHash = '';
let openTitle = null;
const viewTitles = { eventos: "Carteleras", luchadores: "Luchadores", rankings: "Rankings", laboratorio: "Fight Lab", pickem: "Pick’em", guardados: "Mi esquina", rumores: "Rumores" };
function updateTitle(view = document.querySelector("[data-view]:not([hidden])")?.dataset.view || "inicio") {
  document.title = openTitle ? `${openTitle} — UFCinfo` : view === "inicio" ? translate("UFCinfo — Carteleras UFC, luchadores y rankings MMA") : `${translate(viewTitles[view] || "Inicio")} — UFCinfo`;
}
function syncSharePath(path, title) {
  openTitle = title || null;
  updateTitle();
  const viewHash = viewHashPattern.test(location.hash);
  if (location.pathname === path && !viewHash) return;
  if (viewHash) savedViewHash = location.hash;
  history.replaceState(history.state, '', path + (viewHash ? '' : location.hash));
}
function resetSharePath() {
  if ($("#fighter-dialog").open || $("#event-dialog").open) return;
  openTitle = null;
  updateTitle();
  if (location.pathname !== '/') history.replaceState(history.state, '', '/' + (location.hash || savedViewHash));
  savedViewHash = '';
}
const shareButton = (path, title, label) => `<button type="button" class="outline-button small share-page-button" data-share-path="${esc(path)}" data-share-title="${esc(title)}"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M16 6l-4-4-4 4M12 2v14"/></svg><span>${label}</span></button>`;
function openPendingSharedEvent() {
  if (!pendingSharedEvent || !eventFeedReady) return;
  const slug = pendingSharedEvent;
  pendingSharedEvent = null;
  const event = eventsFeed.events.find(e => e.type === 'official' && pathSlug(e.id) === slug && !['cancelled', 'postponed'].includes(e.status));
  if (event) { showOfficialEvent(event.id); return; }
  // Not in the current season: look in the archive of past seasons.
  loadEventArchive().then(() => {
    const archived = archiveSeasons.flatMap(year => archivedEvents(year)).find(e => pathSlug(e.id) === slug);
    if (archived) showOfficialEvent(archived.id);
    else { resetSharePath(); toast('La velada compartida no está disponible en los datos actuales.'); }
  });
}
let catalogView = 'compact';
try { catalogView = localStorage.getItem('ufcinfo-catalog-view') === 'cards' ? 'cards' : 'compact'; } catch {}
const rankings = initializeRankings();
// null = the current season; a year = that past season from the archive.
let eventSeason = null;
let eventFilter = "upcoming",
  eventKindFilter = "all",
  onlyFollowingEvents = false,
  onlyFavorites = false,
  confirmAction = null;
const pickem = initializePickem({getFavoriteIds: () => store.state.favorites});
pickem.update(eventsFeed.events);
const lab = initializeLab();
lab.updateDefault(eventsFeed.events);
const rumors = initializeRumors();
function persist() {
  const saved = store.save();
  $("#storage-status").textContent = saved
    ? "● Guardado local"
    : "○ Sin guardado: exporta tus datos";
  account?.notifyLocalChange();
  if (!saved)
    toast("El navegador no permite guardar. Puedes exportar tus datos.");
}
function portrait(fighter, size = "") {
  return `<div class="fighter-portrait ${size} ${fighter.photoCredit === "ESPN" ? "neutral-headshot" : ""}" style="--fighter-color:${isLegend(fighter) ? "#8b6cbb" : fighter.color || "#d75032"}"><div class="portrait-grid"></div>${countryBadge(fighter, getLocale())}<span class="portrait-initials" aria-hidden="true">${esc(initials(fighter))}</span><img class="fighter-photo" src="${esc(fighter.image || "assets/images/fighter-placeholder.svg")}" alt="${esc(fullName(fighter))}, fotografía de ${esc(fighter.photoCredit || "UFC")}" loading="${size === "large" ? "eager" : "lazy"}" decoding="async" width="460" height="700"><span class="portrait-label">${fighter.image ? `FOTOGRAFÍA: ${esc(fighter.photoCredit || "UFC")}` : "FOTOGRAFÍA PENDIENTE"}</span></div>`;
}
function followButton(fighter, compact = false) {
  const following = store.state.favorites.includes(fighter.id);
  return `<button class="${compact ? `favorite-button ${following ? "selected" : ""}` : "outline-button small"}" data-favorite="${esc(fighter.id)}" aria-pressed="${following}" aria-label="${following ? "Dejar de seguir a" : "Seguir a"} ${esc(fullName(fighter))}">${compact ? following ? "♥" : "♡" : following ? "✓ Siguiendo · Dejar de seguir" : "♡ Seguir luchador"}</button>`;
}
// Follow/unfollow feels instant: every heart of that fighter changes in place at once and the celebration starts on
// the same buttons; the rest of the page is redrawn only after the animation (and the catalogue being looked at is
// not redrawn at all, unless it shows only followed fighters), so nothing flickers or closes.
let followRender = 0;
function syncFollowButtons(id, following) {
  const name = fullName(directoryFighterById(id));
  for (const button of document.querySelectorAll("[data-favorite]")) {
    if (button.dataset.favorite !== id) continue;
    button.setAttribute("aria-pressed", String(following));
    button.setAttribute("aria-label", `${following ? "Dejar de seguir a" : "Seguir a"} ${name}`);
    if (button.classList.contains("favorite-button")) {
      button.classList.toggle("selected", following);
      button.textContent = following ? "♥" : "♡";
    } else button.textContent = following ? "✓ Siguiendo · Dejar de seguir" : "♡ Seguir luchador";
  }
}
function followChanged(id, following, fromDialog = false) {
  persist();
  syncFollowButtons(id, following);
  if (following) animateFollow(id, fromDialog);
  clearTimeout(followRender);
  followRender = setTimeout(() => { followRender = 0; renderAll({keepCatalog: true}); }, following ? 900 : 200);
}
function animateFollow(id, fromDialog = false) {
  if (!window.matchMedia("(prefers-reduced-motion: no-preference)").matches) return;
  const scope = fromDialog ? $("#fighter-dialog") : document.querySelector(".view:not([hidden])");
  if (!scope) return;
  const buttons = [...scope.querySelectorAll("[data-favorite]")].filter(button => button.dataset.favorite === id);
  for (const button of buttons) {
    button.classList.add("follow-celebrate");
    const card = button.closest(".fighter-card, .fighter-row, .followed-fighter, .fighter-profile-hero, .profile-copy");
    if (window.matchMedia("(min-width: 701px)").matches) card?.classList.add("follow-card-celebrate");
    window.setTimeout(() => {
      button.classList.remove("follow-celebrate");
      card?.classList.remove("follow-card-celebrate");
    }, 900);
  }
}
function additionalFighterCard(fighter) {
  return `<article class="fighter-card ${isLegend(fighter) ? "fighter-legend" : ""}">${portrait(fighter)}${followButton(fighter, true)}<div class="fighter-card-body"><div class="fighter-card-meta"><span>${esc(countryLabel(fighter, getLocale()) || "País no documentado")}</span></div>${legendBadge(fighter)}${championshipBadge(fighter)}<button class="fighter-name" data-profile="${esc(fighter.id)}">${fighter.last ? `${esc(fighter.first)}<strong>${esc(fighter.last)}</strong>` : `<strong>${esc(fighter.first)}</strong>`}</button><p class="fighter-division">${esc(fighter.division)}</p><p class="mobile-card-record"><span>RÉCORD · V-D-E</span><strong>${esc(fighter.record || "—")}</strong></p><p>${esc(fighter.nickname || fighter.officialStyle || "Trayectoria y estadísticas oficiales")}</p><dl class="card-combat-info"><div><dt>GUARDIA</dt><dd>${esc(stanceNames[fighter.stance]?.short || "No indicada")}</dd></div>${compactMartialInfo(fighter)}<div><dt>RÉCORD · V-D-E</dt><dd>${esc(fighter.record)}</dd></div><div><dt>EQUIPO / GIMNASIO</dt><dd>${esc(fighter.info.gym || "No indicado")}</dd></div></dl><div class="fighter-card-footer"><span>EXPLORAR PERFIL</span><button class="icon-button" data-profile="${esc(fighter.id)}" aria-label="Ver ficha de ${esc(fullName(fighter))}"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m9 5 7 7-7 7"/></svg></button></div></div></article>`;
}
function fighterCard(fighter) {
  const favorite = store.state.favorites.includes(fighter.id);
  return `<article class="fighter-card ${isLegend(fighter) ? "fighter-legend" : ""}">${portrait(fighter)}<button class="favorite-button ${favorite ? "selected" : ""}" data-favorite="${fighter.id}" aria-label="${favorite ? "Dejar de seguir a" : "Seguir a"}: ${esc(fullName(fighter))}" aria-pressed="${favorite}">${favorite ? "♥" : "♡"}</button><div class="fighter-card-body"><div class="fighter-card-meta"><span>${esc(fighter.country)}</span><span>${styleNames[fighter.style]}</span></div>${legendBadge(fighter)}${championshipBadge(fighter)}<button class="fighter-name" data-profile="${fighter.id}">${fighter.last ? `${esc(fighter.first)}<strong>${esc(fighter.last)}</strong>` : `<strong>${esc(fighter.first)}</strong>`}</button><p class="fighter-division">${esc(fighter.division)}</p><p class="mobile-card-record"><span>RÉCORD · V-D-E</span><strong>${esc(fighter.record || "—")}</strong></p>${compactCombatInfo(fighter)}<p>${esc(fighter.tagline)}</p><div class="fighter-card-footer"><span>EXPLORAR PERFIL</span><button class="icon-button" data-profile="${fighter.id}" aria-label="Ver ficha de ${esc(fullName(fighter))}"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m9 5 7 7-7 7"/></svg></button></div></div></article>`;
}
function isUpcomingEvent(event) {
  return event.type === "official" && (event.status || "completed") !== "completed";
}
function availableOfficialEvents() {
  return visibleOfficialEvents(eventsFeed.events);
}
function eventKindLabel(event) {
  return event.eventKind === "special" ? "UFC EVENTO ESPECIAL" : event.eventKind === "fight-night" ? "UFC FIGHT NIGHT" : "UFC NUMERADO";
}
function eventStatus(event) {
  if (isAwaitingResults(event)) return "RESULTADOS PENDIENTES";
  if (event.status === "live") return '<span class="live-dot" aria-hidden="true"></span>EN CURSO';
  return { announced: "ANUNCIADO", scheduled: "PROGRAMADO", completed: "FINALIZADO" }[event.status || "completed"];
}
function eventPoster(event, featured = false) {
  return `<figure class="event-poster">${event.poster ? `<img class="poster-backdrop" src="${esc(event.poster)}" alt="" aria-hidden="true" loading="${featured ? "eager" : "lazy"}" decoding="async">` : ""}<img class="event-poster-image" src="${esc(event.poster || "assets/images/event-poster-pending.svg")}" alt="${esc(event.poster ? event.posterAlt || `Imagen promocional oficial de ${event.title}` : `Póster pendiente de publicación: ${event.title}`)}" width="768" height="512" loading="${featured ? "eager" : "lazy"}" decoding="async"><figcaption>${event.poster ? "IMAGEN PROMOCIONAL: UFC" : "PÓSTER OFICIAL PENDIENTE"}</figcaption></figure>`;
}
function feedNote() {
  const date = new Date(eventsFeed.synchronizedAt).toLocaleString(getLocale(), { dateStyle: "medium", timeStyle: "short" });
  return `Fuente: ${eventsFeed.source} · Última ${eventsFeed.automatic ? "sincronización" : "consulta"}: ${date} · ${eventsFeed.unavailable ? "Últimos datos disponibles; no se pudo comprobar una actualización." : eventsFeed.automatic ? "Actualización programada a las 08:00 y 14:00 (hora peninsular)." : "Copia inicial; pendiente de activar la sincronización."}`;
}
function renderEventFeedStatus() {
  $("#event-feed-status").textContent = `${feedNote()} Fechas y horas en tu zona local. Eventos numerados, Fight Night y especiales: próximos anunciados y finalizados de este año. Cartelera principal y preliminares disponibles.`;
  $("#event-feed-source").href = eventsFeed.sourceUrl;
  $("#event-feed-source").textContent = `Fuente: ${eventsFeed.source} ›`;
}
// Only mark the winner once the result is on screen, so spoiler-free mode stays spoiler-free.
function winnerSide(event, bout) {
  if (isUpcomingEvent(event) || isAwaitingResults(event) || !bout.winner || resultHidden(boutPinKey(event, bout))) return '';
  return bout.winner === bout.red ? 'red' : bout.winner === bout.blue ? 'blue' : '';
}
function officialResult(bout, key) {
  if (resultHidden(key)) return hiddenResult(key);
  const details = [bout.method, bout.round ? `R${bout.round}` : "", bout.time].filter(Boolean).map(esc).join(" · ");
  if (bout.winner) return `Ganador: <strong>${esc(bout.winner)}</strong>${details ? ` · ${details}` : ""}`;
  if (bout.outcome) return `${esc(bout.outcome)}${details ? ` · ${details}` : ""}`;
  return "Resultado aún no disponible. Consulta el evento oficial.";
}
function officialEventCard(event, featured = false) {
  const upcoming = isUpcomingEvent(event);
  return `<article class="event-card official-event-card ${featured ? "featured" : ""}" data-event-card="${esc(event.id)}"><div class="event-info"><span class="badge orange event-type-badge">${eventKindLabel(event)} · ${eventStatus(event)}</span><p class="eyebrow">CARTELERA · ${event.bouts.length ? `${event.bouts.length} COMBATES${upcoming ? " ANUNCIADOS" : ""}` : "PENDIENTE DE ANUNCIO"}</p><h3 translate="no">${esc(event.title)}</h3><p>${esc(event.subtitle)}</p>${upcoming ? "" : eventVideoFlag(event)}<div class="event-location" translate="no">${esc(formatLocation(event.location))}</div><div class="event-date">${formatDate(event.date)} · ${formatTime(event.date)} <small>hora local · inicio de la principal</small></div>${upcoming ? `<div class="countdown" data-official-countdown="${esc(event.date)}"></div>` : ""}<button class="button small" data-official-event="${esc(event.id)}">${upcoming ? "Ver combates anunciados" : "Ver cartelera y resultados"} ›</button><p class="event-official-link"><a class="text-link" href="${esc(event.source)}" target="_blank" rel="noopener noreferrer">Evento oficial UFC ›</a></p>${upcoming ? '<p class="data-note">Cartelera anunciada; los combates y horarios pueden cambiar.</p>' : ""}</div>${eventPoster(event, featured)}</article>`;
}
// A card of the current season or, once loaded, of an archived one.
function findOfficialEvent(id) {
  return eventsFeed.events.find(e => e.type === 'official' && e.id === id && !['cancelled', 'postponed'].includes(e.status)) || archivedEvent(id);
}
function showOfficialEvent(id, focusBoutKey = undefined) {
  const event = findOfficialEvent(id);
  if (!event) return;
  applyLiveResults(event);
  if (!isUpcomingEvent(event) && !fightVideosLoaded()) loadFightVideos().then(() => decorateBoutVideos(event));
  const upcoming = isUpcomingEvent(event);
  const sections = [['main', 'Principal'], ['prelims', 'Preliminares'], ['early-prelims', 'Previas']]
    .filter(([section]) => event.bouts.some(b => (b.section || 'main') === section));
  const sectionNav = sections.length ? `<nav class="event-section-nav" aria-label="Bloques de la cartelera">${sections.map(([section, label]) => `<button type="button" data-event-section="${section}" aria-controls="event-section-${section}-${event.bouts.findIndex(b => (b.section || 'main') === section)}">${label}</button>`).join('')}</nav>` : '';
  const detail = $("#event-detail");
  const entering = !$("#event-dialog").open || detail.dataset.officialEventId !== id;
  const sharedKey = focusBoutKey !== undefined ? focusBoutKey || '' : (detail.dataset.officialEventId === id ? detail.dataset.sharedBoutKey || '' : '');
  const missingSharedBout = focusBoutKey === null || (focusBoutKey === undefined && detail.dataset.officialEventId === id && detail.dataset.sharedBoutMissing === 'true');
  detail.dataset.sharedBoutMissing = String(missingSharedBout);
  detail.dataset.sharedBoutKey = sharedKey;
  detail.dataset.officialEventId = id;
  detail.innerHTML = `<p class="eyebrow">${eventKindLabel(event)} · ${eventStatus(event)}</p><h2 class="event-dialog-title" translate="no">${esc(event.title)} · ${esc(event.subtitle)}</h2><p class="muted"><span translate="no">${esc(formatLocation(event.location))}</span> · ${formatDate(event.date)} · ${formatTime(event.date)} (hora local)</p>${missingSharedBout ? '<p class="bout-share-notice" role="status">La pelea compartida ya no está en esta cartelera.</p>' : ''}<p class="data-note">${upcoming ? "Combates anunciados; pueden cambiar antes del evento." : "Cartelera principal y preliminares disponibles."} ${esc(feedNote())}</p>${upcoming ? `<details class="bout-schedule-note"><summary>Horas por pelea orientativas · ¿Cómo las calculamos?</summary><p class="data-note">${scheduleExplanation}</p></details>` : ""}${sectionNav}<div class="bout-list">${event.bouts.length ? event.bouts.map((b,i) => `${i === 0 || (b.section || 'main') !== (event.bouts[i-1].section || 'main') ? `<h3 class="bout-section-heading" id="event-section-${esc(b.section || 'main')}-${i}" tabindex="-1">${({'main':'Cartelera principal','prelims':'Preliminares','early-prelims':'Preliminares previas'})[b.section || 'main']}</h3>` : ''}<article class="bout${followedBoutFighters(b, store.state.favorites).length ? ' is-followed' : ''}${boutShareKey(b) === sharedKey ? ' is-shared' : ''}" id="event-bout-${i}" tabindex="-1">${followedBoutBadge(b, store.state.favorites)}<div class="bout-heading"><span>${(b.section || "main") === "main" && i === 0 ? "COMBATE ESTELAR" : (b.section || "main") === "main" && i === 1 ? "COMBATE COESTELAR" : `COMBATE ${i+1}`}</span><span>${esc(boutDivisionLabel(b.division))}</span></div><div class="official-bout-names"${winnerSide(event, b) ? ` data-winner-side="${winnerSide(event, b)}"` : ''}>${fighterNameLink(b.red, "bout-fighter-name")}<span>VS</span>${fighterNameLink(b.blue, "bout-fighter-name")}</div>${boutFormRow(event, b)}${renderBoutTime(event, b)}<p class="official-result" data-result-key="${esc(boutPinKey(event,b))}">${(upcoming && b.liveResult) ? officialResult(b, boutPinKey(event, b)) : isAwaitingResults(event) ? "Resultados pendientes de actualización" : upcoming ? "Combate anunciado · Sin resultado" : officialResult(b, boutPinKey(event, b))}</p>${!upcoming ? boutVideoBlock(event.id, b, i) : ""}<div class="bout-share-actions"><span class="bout-share-status" role="status" aria-live="polite"></span><button type="button" class="text-link bout-share-button" data-share-bout="${esc(boutShareKey(b))}" aria-label="Compartir combate: ${esc(b.red)} vs ${esc(b.blue)}"><svg class="share-link-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="m10 13 4-4M8 16l-2 2a4.2 4.2 0 0 1-6-6l5-5a4.2 4.2 0 0 1 6 0M16 8l2-2a4.2 4.2 0 0 1 6 6l-5 5a4.2 4.2 0 0 1-6 0" transform="translate(1 0) scale(.9)"/></svg>${confirmationIcon()}<span>Compartir combate</span></button></div><label class="bout-share-fallback" hidden><span>Enlace del combate</span><input type="text" readonly value="${esc(boutShareUrl(event,b))}"></label></article>`).join("") : empty("La cartelera principal todavía no se ha anunciado.")}</div><a class="button small" href="${esc(event.source)}" target="_blank" rel="noopener noreferrer">Cartelera oficial UFC ›</a>`;
  detail.querySelector('.event-dialog-title')?.insertAdjacentHTML('afterend', `<div class="share-page-row">${shareButton(eventPath(event), `${event.title}: ${event.subtitle}`, 'Compartir cartelera')}</div>`);
  // Upcoming or live card: block start times, where to watch it and add it to a calendar.
  if (upcoming) detail.querySelector('.share-page-row')?.insertAdjacentHTML('afterend', blockScheduleHTML(event) + eventToolsHTML(event, shareUrl(eventPath(event)), liveState(event)?.phase === 'live'));
  const live = markLiveBouts(event);
  renderLiveAdmin(event);
  if (liveAdmin === null && inLiveWindow(event)) loadLiveAdmin();
  if (!$("#event-dialog").open) $("#event-dialog").showModal();
  syncSharePath(eventPath(event), `${event.title}: ${event.subtitle}`);
  if (entering) enterEventBouts(detail, Boolean(focusBoutKey));
  // During the event the card opens on the bout that is on now.
  if (entering && !focusBoutKey && live?.phase === 'live') requestAnimationFrame(() => {
    const target = detail.querySelector('.bout.is-live-now');
    target?.scrollIntoView({block: 'center', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
  });
  if (focusBoutKey) requestAnimationFrame(() => {
    if (!$("#event-dialog").open || detail.dataset.officialEventId !== id) return;
    const target = detail.querySelector('.bout.is-shared');
    target?.focus({preventScroll:true});
    target?.scrollIntoView({block:'start', behavior:window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
    pulseSharedBout(target, $("#event-dialog"));
  });
}
// Marks on the open card the bout on now («EN CURSO») and the next one; returns the live state.
function markLiveBouts(event) {
  const detail = $("#event-detail");
  const state = liveState(event);
  detail.querySelectorAll('.bout.is-live-now, .bout.is-live-next').forEach(el => el.classList.remove('is-live-now', 'is-live-next'));
  detail.querySelectorAll('.bout-live-badge').forEach(el => el.remove());
  if (state?.phase !== 'live') return state;
  const label = {es: ['EN CURSO', 'SIGUIENTE'], en: ['ON NOW', 'NEXT'], ca: ['EN CURS', 'SEGÜENT']}[getLanguage()] || ['EN CURSO', 'SIGUIENTE'];
  for (const [bout, cls, text] of [[state.current, 'is-live-now', label[0]], [state.next, 'is-live-next', label[1]]]) {
    const article = bout && document.getElementById(`event-bout-${event.bouts.indexOf(bout)}`);
    if (!article) continue;
    article.classList.add(cls);
    article.querySelector('.bout-heading')?.insertAdjacentHTML('afterbegin', `<span class="bout-live-badge" translate="no">${text}</span>`);
  }
  return state;
}
// Results while the card is being fought (/api/live-results, read from UFC.com by the server every two minutes):
// kept here and laid onto the card's bouts each time it is drawn, since the feed refresh replaces those objects.
const liveResults = new Map();
const pairKey = (red, blue) => [red, blue].map(name => directoryFighterByName(name)?.id || String(name).toLowerCase()).sort().join('|');
function applyLiveResults(event) {
  const results = event && liveResults.get(event.id);
  if (!results || event.status === "completed") return event;
  const byPair = new Map(results.map(r => [pairKey(r.red, r.blue), r]));
  for (const bout of event.bouts) {
    // A result laid on earlier is replaced (a correction) or removed (cleared in the live panel).
    if (bout.liveResult) Object.assign(bout, {winner: null, outcome: null, method: "", round: "", time: "", liveResult: false, liveSource: null});
    const result = byPair.get(pairKey(bout.red, bout.blue));
    if (result && !bout.winner && !bout.outcome) Object.assign(bout, {winner: result.winner, outcome: result.outcome, method: result.method || "", round: result.round || "", time: result.time || "", liveResult: true, liveSource: result.source});
  }
  return event;
}
// New live results (from the regular check or from the live panel): lay them on and redraw what shows them.
function useLiveResults(event, results) {
  const previous = JSON.stringify(liveResults.get(event.id) || []);
  liveResults.set(event.id, results);
  if (JSON.stringify(results) === previous) return;
  applyLiveResults(event);
  liveBarHtml = null;   // Redraw (or hide) the bar whatever it showed.
  renderLiveBar();
  if ($("#event-dialog").open && $("#event-detail").dataset.officialEventId === event.id) {
    event.bouts.forEach((bout, index) => {
      const paragraph = document.querySelector(`#event-bout-${index} .official-result`);
      if (paragraph) paragraph.innerHTML = bout.liveResult ? officialResult(bout, boutPinKey(event, bout)) : "Combate anunciado · Sin resultado";
    });
    markLiveBouts(event);
    renderLiveAdmin(event);
  }
}
let livePolling = false;
async function pollLiveResults() {
  const event = liveEvent(availableOfficialEvents());
  if (!event || livePolling || document.hidden) return;
  livePolling = true;
  try {
    const response = await fetch(`/api/live-results?event=${encodeURIComponent(event.id)}`, {cache: "no-store"});
    if (!response.ok) return;
    const data = await response.json();
    if (data?.event === event.id && Array.isArray(data.results)) useLiveResults(event, data.results);
  } catch { /* Next try in half a minute. */ } finally { livePolling = false; }
}
setInterval(pollLiveResults, 30000);
// Live panel (accounts in LIVE_ADMINS, set in Render): mark each bout's result as it ends; every visitor gets it
// with their next check (half a minute at most).
let liveAdmin = null;
async function loadLiveAdmin() {
  try {
    const response = await fetch("/api/auth/session", {cache: "no-store", credentials: "same-origin"});
    const data = response.ok ? await response.json() : null;
    liveAdmin = data?.user?.liveAdmin ? {csrf: data.csrf} : false;   // false: checked, not an administrator.
  } catch { liveAdmin = null; }
  const id = $("#event-detail").dataset.officialEventId;
  const event = id && findOfficialEvent(id);
  if ($("#event-dialog").open && event) renderLiveAdmin(event);
}
document.addEventListener("ufcinfo:account-changed", loadLiveAdmin);
const ADMIN_METHODS = ["KO/TKO", "Sumisión", "Decisión unánime", "Decisión dividida", "Decisión mayoritaria", "Descalificación", "Otro"];
function renderLiveAdmin(event) {
  document.querySelectorAll("#event-detail .live-admin").forEach(el => el.remove());
  if (!liveAdmin || !inLiveWindow(event)) return;
  event.bouts.forEach((bout, index) => {
    const article = document.getElementById(`event-bout-${index}`);
    if (!article) return;
    const marked = bout.liveResult && bout.liveSource === "manual";
    const options = (values, chosen, empty) => `<option value="">${empty}</option>` + values.map(v => `<option${String(v) === String(chosen) ? " selected" : ""}>${esc(v)}</option>`).join("");
    article.querySelector(".official-result")?.insertAdjacentHTML("afterend", `<div class="live-admin" data-admin-bout="${index}" translate="no">` +
      `<p class="live-admin-title">Panel en directo${marked ? ` · <strong>marcado</strong>` : ""}</p>` +
      `<div class="live-admin-row"><select data-admin-method aria-label="Método">${options(ADMIN_METHODS, marked ? bout.method : "", "Método")}</select>` +
      `<select data-admin-round aria-label="Asalto">${options([1, 2, 3, 4, 5], marked ? bout.round : "", "Asalto")}</select></div>` +
      `<div class="live-admin-row"><button type="button" data-admin-result="red">Gana ${esc(bout.red)}</button><button type="button" data-admin-result="blue">Gana ${esc(bout.blue)}</button></div>` +
      `<div class="live-admin-row"><button type="button" data-admin-result="draw">Empate</button><button type="button" data-admin-result="nc">Sin resultado</button>` +
      `${marked ? `<button type="button" class="text-link" data-admin-result="clear">Quitar</button>` : ""}</div><p class="live-admin-status" role="status"></p></div>`);
  });
}
document.addEventListener("click", async event => {
  const button = event.target.closest("[data-admin-result]");
  if (!button || !liveAdmin) return;
  const panel = button.closest(".live-admin"), card = findOfficialEvent($("#event-detail").dataset.officialEventId);
  const bout = card?.bouts[Number(panel.dataset.adminBout)];
  if (!bout) return;
  const status = panel.querySelector(".live-admin-status");
  status.textContent = "Guardando…";
  panel.querySelectorAll("button").forEach(b => { b.disabled = true; });
  try {
    const response = await fetch("/api/admin/live-result", {method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-Octagon-CSRF": liveAdmin.csrf},
      body: JSON.stringify({event: card.id, red: bout.red, blue: bout.blue, result: button.dataset.adminResult,
        method: panel.querySelector("[data-admin-method]").value || null, round: panel.querySelector("[data-admin-round]").value || null})});
    const data = await response.json().catch(() => null);
    if (!response.ok) throw new Error(data?.error || "No se pudo guardar.");
    useLiveResults(card, data.results);
    toast(button.dataset.adminResult === "clear" ? "Resultado quitado." : "Resultado guardado: ya lo ven todos.");
  } catch (error) {
    status.textContent = error.message;
    panel.querySelectorAll("button").forEach(b => { b.disabled = false; });
  }
});
document.addEventListener("visibilitychange", () => { if (!document.hidden) pollLiveResults(); });
// The bar on Inicio during event day; refreshed every half minute, only when its text changes.
let liveBarHtml = '';
function renderLiveBar() {
  const bar = $("#live-bar");
  if (!bar) return;
  const event = applyLiveResults(liveEvent(availableOfficialEvents()));
  const html = event ? liveBarHTML(event, liveState(event)) : '';
  if (html === liveBarHtml) return;
  liveBarHtml = html;
  bar.innerHTML = html;
  bar.hidden = !html;
}
setInterval(() => {
  renderLiveBar();
  const id = $("#event-detail").dataset.officialEventId;
  if ($("#event-dialog").open && id) { const event = findOfficialEvent(id); if (event && isUpcomingEvent(event)) markLiveBouts(event); }
}, 30000);
// «Apple Calendar / Outlook»: the card as an .ics file.
document.addEventListener("click", event => {
  const button = event.target.closest("[data-ics-event]");
  if (!button) return;
  const card = findOfficialEvent(button.dataset.icsEvent);
  if (!card) return;
  const blob = new Blob([icsText(calendarEvent(card, blockStarts(card), shareUrl(eventPath(card))))], {type: 'text/calendar'});
  const link = Object.assign(document.createElement('a'), {href: URL.createObjectURL(blob), download: `${card.id}.ics`});
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});
// The list of fight videos arrives after a finished card is first opened: add the buttons to that card.
function decorateBoutVideos(event) {
  if (!$("#event-dialog").open || $("#event-detail").dataset.officialEventId !== event.id) return;
  event.bouts.forEach((bout, index) => {
    const article = document.getElementById(`event-bout-${index}`);
    if (!article || article.querySelector(".bout-video")) return;
    article.querySelector(".official-result")?.insertAdjacentHTML("afterend", boutVideoBlock(event.id, bout, index));
  });
}
function openPendingBoutLink() {
  if (!pendingBoutLink || !eventFeedReady) return;
  const link = pendingBoutLink;
  pendingBoutLink = null;
  const {event, bout} = resolveBoutLink(eventsFeed.events, link);
  if (!event) { if ($("#event-dialog").open) $("#event-dialog").close(); toast('La velada compartida no está disponible en los datos actuales.'); return; }
  showOfficialEvent(event.id, bout ? boutShareKey(bout) : null);
}
async function copyBoutLink(button) {
  resetCopyConfirmation(button);
  const id = $("#event-detail").dataset.officialEventId;
  const {event, bout} = resolveBoutLink(eventsFeed.events, {eventId:id, boutKey:button.dataset.shareBout});
  if (!bout) { toast('La pelea compartida ya no está en esta cartelera.'); return; }
  const url = boutShareUrl(event,bout);
  const status = button.closest('.bout').querySelector('.bout-share-status');
  try {
    await navigator.clipboard.writeText(url);
    status.textContent = 'Enlace del combate copiado';
    confirmCopy(button);
  } catch {
    const field = button.closest('.bout').querySelector('.bout-share-fallback');
    if (!field.isConnected) { toast('No se ha podido copiar el enlace. Vuelve a intentarlo.'); return; }
    field.hidden = false;
    const input = field.querySelector('input');
    input.value = url;
    input.focus({preventScroll:true}); input.select();
    status.textContent = 'Copia el enlace que aparece debajo del combate.';
  }
}
function renderOverview() {
  renderLiveBar();
  if (!liveResults.size) pollLiveResults();
  $("#home-legends").innerHTML = dailyLegends(directoryFighters.filter(isLegend)).map(f => legendCard(f, followButton(f, true))).join("");
  const official = availableOfficialEvents();
  const future = official.filter(e => isUpcomingEvent(e) && !isAwaitingResults(e)).sort((a,b)=>Date.parse(a.date)-Date.parse(b.date));
  const later = future.slice(1,3);
  const latestCompleted = official.filter(e=>!isUpcomingEvent(e)).sort((a,b)=>Date.parse(b.date)-Date.parse(a.date))[0];
  const highlights = later.length ? later : latestCompleted ? [latestCompleted] : future.slice(0,1);
  $("#featured-event-label").textContent = later.length ? "PRÓXIMAS VELADAS" : latestCompleted ? "ÚLTIMO EVENTO UFC" : "PRÓXIMO EVENTO UFC";
  $("#featured-event-title").textContent = later.length ? "Lo que viene." : latestCompleted ? "Así terminó la noche." : "La próxima noche de combate.";
  $("#featured-event").classList.toggle('home-upcoming-grid',highlights.length>1);
  $("#featured-event").innerHTML = highlights.length
    ? highlights.map(event=>officialEventCard(event,highlights.length===1)).join('')
    : empty("No hay eventos UFC disponibles.");
  $("#featured-fighters").innerHTML = fighters
    .slice(0, 3)
    .map(fighterCard)
    .join("");
  renderHomeFeed();
}
// «Para ti»: the home blocks that follow each visitor (see home-feed.js). The video list and the archived seasons load
// once the page is idle; until then the blocks that need them wait.
const homeVisit = previousVisit();
let homeMediaRequested = false, homeFeedFrame = 0;
function upcomingHomeEvents() {
  return availableOfficialEvents().filter(e => isUpcomingEvent(e) && !isAwaitingResults(e))
    .sort((a, b) => (a.status === "live" ? -1 : 0) - (b.status === "live" ? -1 : 0) || Date.parse(a.date) - Date.parse(b.date));
}
function homeCandidates(upcoming) {
  const names = [...rankingCategories.filter(c => !c.id.startsWith("p4p")).map(c => c.champion).filter(Boolean),
    ...(upcoming[0]?.bouts.slice(0, 3).flatMap(b => [b.red, b.blue]) || [])];
  return [...new Map(names.map(directoryFighterByName).filter(f => f && !isLegend(f)).map(f => [f.id, f])).values()].slice(0, 12);
}
// Puts these blocks in the box, replacing only those whose markup changed: the others stay as they are, so their photos
// do not flash and a countdown or animation in them is not restarted.
function patchBlocks(box, blocks) {
  const old = [...box.children];
  const next = blocks.filter(Boolean).map(html => {
    const kept = old.find(el => el.blockSource === html);
    if (kept) { old.splice(old.indexOf(kept), 1); return kept; }
    const template = document.createElement("template");
    template.innerHTML = html.trim();
    const el = template.content.childElementCount === 1 ? template.content.firstElementChild : document.createElement("div");
    if (el.parentNode !== template.content) { el.style.display = "contents"; el.append(template.content); }
    el.blockSource = html;
    return el;
  });
  for (const el of old) el.remove();
  next.forEach((el, i) => { if (box.children[i] !== el) box.insertBefore(el, box.children[i] || null); });
}
function renderHomeFeed() {
  const box = $("#home-for-you");
  if (!box || box.querySelector(".bout-video-player:not([hidden])")) return;   // Never interrupt a video that is playing.
  // The video blocks also draw on the 2018–2020 fights kept only for their videos (classics in «Pelea del día»).
  const favorites = store.state.favorites, upcoming = upcomingHomeEvents(), events = videoEvents();
  const media = fightVideosLoaded() && archiveLoaded() && videoBoutsLoaded();
  const daily = media ? fightOfTheDay({events, favorites, nextEvent: upcoming[0]}) : {html: "", item: null};
  patchBlocks(box, [
    followedFightCard(followedFocus(favorites, upcoming)),
    favorites.length ? "" : makeItYours({candidates: homeCandidates(upcoming), followButton: f => followButton(f, true)}),
    favorites.length || homeVisit ? sinceLastVisit({previous: homeVisit, events, upcoming, favorites}) : "",
    pickemPanel(pickem.summary()),
    // Until the videos and past seasons arrive, a placeholder keeps the room of the fight of the day.
    media ? daily.html : '<div class="home-block home-block-placeholder sk" aria-hidden="true"></div>',
    media ? getReady({events, nextEvent: upcoming[0], skip: daily.item}) : "",
  ]);
  recordVisit(availableOfficialEvents().map(e => e.id));
  updateCountdowns();
  if (!media && !homeMediaRequested) {
    homeMediaRequested = true;
    const load = () => Promise.all([fightVideosLoaded() || loadFightVideos(), archiveLoaded() || loadEventArchive(), videoBoutsLoaded() || loadVideoBouts()]).then(renderHomeFeed);
    if (window.requestIdleCallback) requestIdleCallback(load, {timeout: 2500}); else setTimeout(load, 800);
  }
}
document.addEventListener("ufcinfo:pickem-changed", () => {
  if (!firstPaint) return;
  cancelAnimationFrame(homeFeedFrame);
  homeFeedFrame = requestAnimationFrame(renderHomeFeed);
});
const catalogPagination = createCatalogPagination(24);
let legendWingFilter = 'all';
function renderFighters() {
  const query = $("#fighter-search").value.toLocaleLowerCase("es").trim(),
    style = $("#style-filter").value,
    division = $("#division-filter").value,
    stance = $("#stance-filter").value,
    belts = $("#championship-filter").value;
  let list = fighters.filter(
    (f) =>
      `${fullName(f)} ${f.country} ${f.nickname} ${f.division} ${f.officialStyle} ${f.martialBase} ${stanceNames[f.stance]?.short || ""} ${styleNames[f.style]}`
        .toLocaleLowerCase("es")
        .includes(query) &&
      (style === "all" || f.style === style) &&
      (division === "all" || f.division === division) &&
      matchesStance(f, stance) &&
      matchesChampionship(f, belts) &&
      (!onlyFavorites || store.state.favorites.includes(f.id)),
  );
  if (style === "all") {
    list.push(...additionalFighters.filter((f) =>
      normalizeFighterName(`${fullName(f)} ${f.aliases.join(" ")} ${f.nickname} ${f.division} ${f.birthplace || ""} ${f.officialStyle || ""} ${martialDetails(f).label} ${f.info.gym || ""} ${stanceNames[f.stance]?.short || ""}`).includes(normalizeFighterName(query)) &&
      (division === "all" || f.division === division) && matchesChampionship(f, belts) && matchesStance(f, stance) && (!onlyFavorites || store.state.favorites.includes(f.id))));
  }
  if ($("#fighter-sort").value === "name")
    list.sort((a, b) => fullName(a).localeCompare(fullName(b), "es"));
  // Legends collection: gallery with Hall of Fame photos and wing filters.
  const legendsView = belts === 'legend';
  $("#legends-hall").hidden = !legendsView;
  if (legendsView) {
    if ($("#fighter-sort").value === "featured") list = sortLegends(list);
    $("#legends-hall").innerHTML = legendsHallHeader(list, legendWingFilter);
    list = filterLegends(list, legendWingFilter);
  }
  const page = catalogPagination.select(list, [query, style, division, stance, belts, $("#fighter-sort").value, onlyFavorites, legendWingFilter]);
  const language = getLocale().slice(0, 2);
  const words = {es: ['Mostrando', 'de', 'luchadores', 'Cargar más'], en: ['Showing', 'of', 'fighters', 'Load more'], ca: ['Mostrant', 'de', 'lluitadors', 'Carrega’n més']}[language] || ['Mostrando', 'de', 'luchadores', 'Cargar más'];
  const count = `${words[0]} ${page.shown} ${words[1]} ${page.total} ${words[2]}`;
  $("#fighter-results-count").textContent = count;
  $("#fighter-load-more").hidden = !page.hasMore;
  $("#fighter-load-more").textContent = words[3];
  $("#fighter-load-more").setAttribute('aria-label', `${words[3]} · ${count}`);
  document.querySelectorAll('[data-catalog-view]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.catalogView === catalogView)));
  document.querySelectorAll('[data-fighter-scope]').forEach(button => {
    const active = onlyFavorites ? 'following' : ['current', 'legend'].includes(belts) ? belts : belts === 'all' ? 'all' : '';
    button.setAttribute('aria-pressed', String(button.dataset.fighterScope === active));
  });
  $("#fighter-list").className = legendsView ? 'legends-grid' : catalogView === 'compact' ? 'fighter-directory-list' : 'fighter-grid';
  $("#fighter-list").innerHTML = list.length
    ? page.items.map((f) => legendsView ? legendCard(f, followButton(f, true)) : catalogView === 'compact' ? compactFighterRow(f, followButton(f, true)) : f.supplemental ? additionalFighterCard(f) : fighterCard(f)).join("")
    : empty("Ningún luchador coincide. Prueba otros filtros.");
}
let homeHeroHtml = '';
function renderHomeBanner() {
  const upcoming = upcomingHomeEvents();
  const event = upcoming[0];
  const banner = $("#home-event-banner");
  const html = renderHomeHero(event, {note:feedNote()});
  if (html === homeHeroHtml) return; // Identical re-renders would cut the entrance short.
  homeHeroHtml = html;
  const entering = banner.getAnimations?.({subtree:true}).length > 0;
  banner.innerHTML = html;
  // Play the entrance for a new main event (or resume one cut by this render), not on periodic refreshes.
  const heroKey = event ? `${event.id}|${event.poster || ''}` : '';
  if (entering || banner.dataset.heroKey !== heroKey) enterHomeHero(banner);
  banner.dataset.heroKey = heroKey;
}
function renderEvents({animate = false} = {}) {
  renderHomeBanner();
  renderEventFeedStatus();
  const query = $("#event-search").value.toLocaleLowerCase("es").trim();
  $("#event-following-only").setAttribute("aria-pressed", String(onlyFollowingEvents));
  renderSeasonButtons();
  const archived = eventSeason !== null;
  document.querySelector(".event-status-buttons").hidden = archived;   // A past season has only finished cards.
  if (archived && !archiveLoaded()) {
    $("#event-list").innerHTML = empty("Cargando la temporada…");
    loadEventArchive().then(ok => { if (eventSeason !== null) ok ? renderEvents() : ($("#event-list").innerHTML = empty("No se pudo cargar la temporada. Inténtalo de nuevo.")); });
    return;
  }
  const list = (archived ? archivedEvents(eventSeason) : availableOfficialEvents())
    .filter(e => !onlyFollowingEvents || e.bouts.some(b => followedBoutFighters(b, store.state.favorites).length))
    .filter(e => eventKindFilter === "all" || (e.type === "official" && (e.eventKind || "numbered") === eventKindFilter))
    .filter(
      (e) =>
        (archived || eventFilter === "all" || (eventFilter === "upcoming" && isUpcomingEvent(e)) || (eventFilter === "completed" && (!isUpcomingEvent(e) || isAwaitingResults(e)))) &&
        `${e.title} ${e.subtitle || ""} ${e.location} ${e.type === "official" ? e.bouts.map(b => `${b.red} ${b.blue}`).join(" ") : ""}`.toLocaleLowerCase("es").includes(query),
    )
    .sort((a, b) => {
      const au = isUpcomingEvent(a), bu = isUpcomingEvent(b);
      if (au !== bu) return au ? -1 : 1;
      return au ? Date.parse(a.date) - Date.parse(b.date) : Date.parse(b.date) - Date.parse(a.date);
    });
  transitionEventList($("#event-list"), () => {
    $("#event-list").innerHTML = list.length
    ? list.map((e) => officialEventCard(e)).join("")
    : onlyFollowingEvents && !store.state.favorites.length
      ? empty("Tu esquina está vacía. Añade un luchador para seguir sus próximos combates.", '<a class="outline-button small" href="#luchadores">Explorar luchadores</a>')
      : empty(onlyFollowingEvents ? "Ninguna velada coincide con tus luchadores seguidos y los filtros actuales." : "No hay carteleras con estos filtros. Prueba otra selección.");
    updateCountdowns();
    if (!fightVideosLoaded() && list.some(e => !isUpcomingEvent(e))) loadFightVideos().then(decorateEventCards);
  }, animate);
}
// The video list arrives after the cards: mark the finished ones that have full fights.
function decorateEventCards() {
  document.querySelectorAll("[data-event-card]").forEach(card => {
    const event = findOfficialEvent(card.dataset.eventCard);
    if (!event || isUpcomingEvent(event) || card.querySelector(".event-video-flag")) return;
    card.querySelector(".event-info h3 + p")?.insertAdjacentHTML("afterend", eventVideoFlag(event));
  });
}
function renderSeasonButtons() {
  const seasons = [null, ...archiveSeasons.filter(year => year < eventsFeed.year)];
  $("#event-season").innerHTML = seasons.map(year => `<button type="button" data-event-season="${year ?? "current"}" aria-pressed="${year === eventSeason}"${year === eventSeason ? ' class="active"' : ""} translate="no">${year ?? eventsFeed.year}</button>`).join("");
}
function empty(text, action = '') {
  return `<div class="empty-state"><span>◇</span><p>${esc(text)}</p>${action}</div>`;
}
function renderSaved() {
  const activity = followingActivity(store.state.favorites, availableOfficialEvents());
  const pinnedKey = store.state.pinnedBout;
  const pinned = resolvePinnedBout(pinnedKey, eventsFeed.events);
  $("#following-pinned-panel").hidden = !pinnedKey;
  $("#following-pinned").innerHTML = pinned
    ? followingBoutCard(pinned, pinned.event.status === "completed", pinnedKey)
    : pinnedKey ? '<p class="data-note">Este combate ya no está en la cartelera disponible.</p><button class="text-link" data-unpin-bout>Quitar fijado</button>' : "";
  $("#saved-count").textContent = activity.fighters.length;
  $("#following-count").textContent = activity.fighters.length;
  $("#following-bouts-count").textContent = activity.upcoming.length;
  $("#following-events-count").textContent = activity.upcomingEvents;
  $("#following-feed-status").textContent = `${feedNote()} Carteleras de eventos numerados, Fight Night y especiales disponibles. Fechas y horas en tu zona local.`;
  $("#saved-fighters").innerHTML = activity.fighters.length ? activity.fighters.map(f => followingFighterCard(f, activity, rankingCategories)).join("") : empty("Tu esquina está vacía. Añade un luchador para seguir sus próximos combates.");
  $("#following-upcoming").innerHTML = activity.upcoming.length ? activity.upcoming.map(item => followingBoutCard(item, false, pinnedKey)).join("") : empty(activity.fighters.length ? "Tus luchadores no tienen próximos combates anunciados en las carteleras disponibles." : "Sigue a tus luchadores favoritos para crear tu agenda de combates.");
  $("#following-recent").innerHTML = activity.recent.length ? activity.recent.slice(0, 6).map(item => followingBoutCard(item, true, pinnedKey)).join("") : empty(activity.fighters.length ? "No hay combates recientes de tus luchadores en el historial disponible." : "Aquí verás los resultados disponibles de los luchadores que sigues.");
  renderFollowingVideos();
  const select = $("#follow-fighter"), selected = select.value;
  const options = directoryFighters.filter(f => !store.state.favorites.includes(f.id)).sort((a, b) => fullName(a).localeCompare(fullName(b), "es"));
  select.innerHTML = options.length ? options.map(f => `<option value="${esc(f.id)}">${esc(fullName(f))} · ${esc(f.division)}</option>`).join("") : '<option value="">Ya sigues a todos los luchadores</option>';
  if (options.some(f => f.id === selected)) select.value = selected;
  select.disabled = $("#follow-selected").disabled = !options.length;
}
// «Vídeos de tus luchadores»: full fights of the followed fighters, every season UFCinfo has, newest first.
// The archive and the video list load the first time «Mi esquina» is shown with someone followed.
let followingVideosExpanded = false;
function renderFollowingVideos({force = false} = {}) {
  const panel = $("#following-videos-panel"), box = $("#following-videos");
  if (!store.state.favorites.length) { panel.hidden = true; return; }
  panel.hidden = false;
  if (!fightVideosLoaded() || !archiveLoaded() || !videoBoutsLoaded()) {
    box.innerHTML = '<p class="data-note">Cargando vídeos…</p>';
    Promise.all([fightVideosLoaded() || loadFightVideos(), archiveLoaded() || loadEventArchive(), videoBoutsLoaded() || loadVideoBouts()]).then(([videosOk, archiveOk]) => {
      if (videosOk && archiveOk) renderFollowingVideos();
      else box.innerHTML = '<p class="data-note">No se pudieron cargar los vídeos. Inténtalo más tarde.</p>';
    });
    return;
  }
  if (!force && box.querySelector(".bout-video-player:not([hidden])")) return;   // Data refreshes never interrupt a playing video.
  const items = followingActivity(store.state.favorites, videoEvents()).recent.filter(({event, bout}) => videosFor(event.id, bout).length);
  if (!items.length) { box.innerHTML = empty("Tus luchadores todavía no tienen peleas completas en los canales oficiales de UFC."); return; }
  const shown = followingVideosExpanded ? items : items.slice(0, 4);
  box.innerHTML = `<ol class="profile-history profile-videos following-video-list">${shown.map(({event, bout, index}) =>
    `<li><div><time datetime="${esc(event.date)}">${formatDate(event.date)}</time>${videoEventLink(event)}</div><div><strong translate="no">${esc(bout.red)} <span class="muted">vs</span> ${esc(bout.blue)}</strong>${boutVideoBlock(event.id, bout, index)}</div></li>`).join("")}</ol>` +
    (items.length > 4 ? `<button type="button" class="text-link following-videos-more" aria-expanded="${followingVideosExpanded}">${followingVideosExpanded ? "Ver menos" : `Ver los ${items.length} vídeos`}</button>` : "") +
    '<p class="data-note">Peleas completas de UFC y resúmenes de Eurosport España publicados en YouTube, detectados automáticamente.</p>';
}
document.addEventListener("click", event => {
  if (!event.target.closest(".following-videos-more")) return;
  followingVideosExpanded = !followingVideosExpanded;
  renderFollowingVideos({force: true});
});
function refreshSpoilerViews() {
  renderSaved();
  rumors.draw();
  // In a profile only the history shows results: redraw just that panel (the photo and the rest stay put).
  const fighter = $("#fighter-dialog").open && directoryFighterById($("#fighter-detail").dataset.fighterId);
  const history = $("#fighter-panel-history");
  if (fighter && history) history.innerHTML = `<h3 class="profile-section-title">Historial</h3>${renderFighterHistory(fighter, historyEvents())}`;
  const id = $("#event-detail").dataset.officialEventId;
  if ($("#event-dialog").open && id) showOfficialEvent(id);
}
$("#spoiler-button").addEventListener("click", () => {
  setSpoilersEnabled(!spoilersEnabled());
  $("#spoiler-button").textContent = spoilersEnabled() ? "Sin spoilers: ON" : "Sin spoilers: OFF";
  $("#spoiler-button").setAttribute("aria-pressed", String(spoilersEnabled()));
  refreshSpoilerViews();
});
// Hidden sections can wait: at startup they are drawn when the browser is idle,
// or straight away if the visitor opens one first (see navigate).
const deferredViews = new Map();
const currentView = () => document.querySelector("[data-view]:not([hidden])")?.dataset.view || location.hash.slice(1).split('?')[0] || "inicio";
function runDeferredView(view) {
  const work = deferredViews.get(view);
  if (!work) return;
  deferredViews.delete(view);
  work();
}
function whenIdle(view, work) {
  deferredViews.set(view, work);
  const run = () => runDeferredView(view);
  if (window.requestIdleCallback) requestIdleCallback(run, {timeout: 2000}); else setTimeout(run, 300);
}
// Sections the visitor is not looking at are redrawn when the browser is idle, or as soon as they are opened.
function applyTheme() {
  document.body.classList.toggle("light", store.state.theme === "light");
  try { localStorage.setItem("ufcinfo-theme", store.state.theme); } catch { /* Other pages fall back to the system theme. */ }
}
function renderAll({deferHidden = true, keepCatalog = false} = {}) {
  applyTheme();
  renderOverview();
  renderEvents();
  for (const [view, work] of [["luchadores", renderFighters], ["guardados", renderSaved], ["pickem", () => pickem.render()]]) {
    if (deferHidden && currentView() !== view) whenIdle(view, work);
    // After a follow, the catalogue on screen already shows the new hearts: redraw it when it is next opened.
    else if (keepCatalog && view === "luchadores" && !onlyFavorites) deferredViews.set(view, work);
    else { deferredViews.delete(view); work(); }
  }
  const officialId = $("#event-detail").dataset.officialEventId;
  if ($("#event-dialog").open && officialId) showOfficialEvent(officialId);
}
function showProfile(id, {animate = false} = {}) {
  const fighter = directoryFighterById(id);
  if (!fighter) return;
  const detail = $("#fighter-detail");
  const active = detail.dataset.fighterId === id ? detail.dataset.section || 'summary' : 'summary';
  detail.dataset.fighterId = id;
  detail.dataset.section = active;
  detail.innerHTML = fighterProfile(fighter, {follow: followButton(fighter) + shareButton(fighterPath(fighter), fullName(fighter), 'Compartir ficha'), events: historyEvents(), videoEvents: videoEvents(), active});
  if (active === 'history' || active === 'videos') completeProfilePanels(active);
  if (!$("#fighter-dialog").open) $("#fighter-dialog").showModal();
  syncSharePath(fighterPath(fighter), fullName(fighter));
  if (animate) countProfileFigures(detail); // Data refreshes re-render silently.
}
// Current season plus the archived ones once they have loaded.
// For the videos: the cards UFCinfo has plus the older fights kept only for their videos (video-bouts.js).
function videoEvents() {
  return [...historyEvents(), ...videoOnlyEvents()];
}
function historyEvents() {
  return archiveLoaded() ? [...eventsFeed.events, ...archiveSeasons.flatMap(year => archivedEvents(year))] : eventsFeed.events;
}
// The archive (and, for «Vídeos», the video list) loads the first time those tabs are opened; then they are redrawn.
function completeProfilePanels(section) {
  const pending = [];
  if (!archiveLoaded()) pending.push(loadEventArchive());
  if (section === 'videos' && !fightVideosLoaded()) pending.push(loadFightVideos());
  if (section === 'videos' && !videoBoutsLoaded()) pending.push(loadVideoBouts());
  if (!pending.length) return;
  Promise.all(pending).then(() => {
    const detail = $("#fighter-detail"), fighter = directoryFighterById(detail.dataset.fighterId);
    if (!fighter || !$("#fighter-dialog").open) return;
    const history = $("#fighter-panel-history"), videos = $("#fighter-panel-videos .profile-videos-body");
    if (history) history.innerHTML = `<h3 class="profile-section-title">Historial</h3>${renderFighterHistory(fighter, historyEvents())}`;
    if (videos && !videos.querySelector(".bout-video-player:not([hidden])")) videos.innerHTML = renderFighterVideos(fighter, videoEvents());
  });
}
function updateCountdowns() {
  document.querySelectorAll("[data-official-countdown]").forEach(element => {
    const time = countdown(element.dataset.officialCountdown);
    element.innerHTML = time.ended ? "<span class='ended-label'>Evento en curso · Pendiente de actualización</span>" : `<span><span class="countdown-digits">${time.days}</span><small>DÍAS</small></span><b>:</b><span><span class="countdown-digits">${time.hours}</span><small>HORAS</small></span><b>:</b><span><span class="countdown-digits">${time.minutes}</span><small>MIN</small></span>`;
    if (!time.ended) tickCountdown(element, [time.days, time.hours, time.minutes]);
  });
}
function navigate() {
  let view = location.hash.slice(1).split('?')[0] || "inicio";
  if (
    ![
      "inicio",
      "eventos",
      "luchadores",
      "rankings",
      "laboratorio",
      "pickem",
      "guardados",
      "rumores",
    ].includes(view)
  )
    view = "inicio";
  runDeferredView(view);
  document
    .querySelectorAll("[data-view]")
    .forEach((section) => (section.hidden = section.dataset.view !== view));
  document.querySelectorAll("[data-nav]").forEach((link) => {
    link.classList.toggle("active", link.dataset.nav === view);
    if (link.dataset.nav === view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  updateTitle(view);
  window.scrollTo({ top: 0, behavior: "instant" });
  if (view === 'laboratorio') lab.animate();
  if (view === 'inicio') enterHomeHero($("#home-event-banner"));
  if (view === 'rankings') rankings.animate();
  if (view === 'pickem') pickem.animate();
  pendingBoutLink = parseBoutLink(location.hash);
  openPendingBoutLink();
}
function download(blob, filename) {
  const url = URL.createObjectURL(blob),
    link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function exportCalendar(id) {
  const event = availableOfficialEvents().find(e => e.id === id);
  if (!event) return;
  download(new Blob([eventCalendar(event)], { type: "text/calendar;charset=utf-8" }), `${event.id}.ics`);
  toast("Calendario descargado");
}
// A video that does not play on this device (YouTube reports an error): try the next version of the same kind; when
// none is left, say why and offer it on YouTube.
watchPlayerErrors((frame, code) => {
  const block = frame.closest(".bout-video");
  if (!block) return;
  const failedId = frame.dataset.videoId;
  const toggle = block.querySelector('.bout-video-button[aria-expanded="true"]');
  const summary = toggle?.dataset.videoKind === "summary";
  markVideoFailed(failedId);
  const card = findOfficialEvent(block.dataset.videoEvent) || videoOnlyEvent(block.dataset.videoEvent);
  const bout = card?.bouts[Number(block.dataset.boutVideo)];
  const next = bout && videosFor(card.id, bout).find(v => (v.kind === "summary") === summary);
  block.querySelector(".bout-video-player").innerHTML = next ? playerHTML(card.id, bout, next.id) : unavailableHTML(failedId, code);
  if (toggle && next) toggle.dataset.videoId = next.id;
});
document.addEventListener("click", (event) => {
  const videoButton = event.target.closest('.bout-video-button, .bout-video-languages [data-video-id]');
  if (videoButton) {
    const block = videoButton.closest('.bout-video');
    const card = findOfficialEvent(block.dataset.videoEvent) || videoOnlyEvent(block.dataset.videoEvent);
    const bout = card?.bouts[Number(block.dataset.boutVideo)];
    const player = block.querySelector('.bout-video-player');
    const toggles = [...block.querySelectorAll('.bout-video-button')];
    // A bar opens its video (or closes it if it was open); a language button inside the player switches version.
    const toggle = videoButton.classList.contains('bout-video-button') ? videoButton : toggles.find(t => t.getAttribute('aria-expanded') === 'true');
    const opening = videoButton !== toggle || toggle.getAttribute('aria-expanded') !== 'true';
    player.innerHTML = opening && bout ? playerHTML(card.id, bout, videoButton.dataset.videoId) : '';   // Closing stops the video.
    player.hidden = !opening;
    for (const t of toggles) t.setAttribute('aria-expanded', String(opening && t === toggle));
    return;
  }
  const shareButton = event.target.closest('#event-dialog [data-share-bout]');
  if (shareButton) { copyBoutLink(shareButton); return; }
  const sectionButton = event.target.closest("#event-dialog [data-event-section]");
  if (sectionButton) {
    const target = document.getElementById(sectionButton.getAttribute("aria-controls"));
    if (target && $("#event-dialog").contains(target)) {
      target.focus({preventScroll: true});
      target.scrollIntoView({block: "start", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth"});
      highlightSection(target, $("#event-dialog"));
    }
    return;
  }
  const reveal = event.target.closest("[data-reveal-result]");
  if (reveal) {
    const key = reveal.dataset.revealResult;
    const scope = reveal.closest('dialog') || reveal.closest('[data-view]') || document;
    const matches = () => [...scope.querySelectorAll('[data-result-key]')].filter(node => node.dataset.resultKey === key);
    const index = Math.max(0, matches().indexOf(reveal.closest('[data-result-key]')));
    revealResult(key);
    refreshSpoilerViews();
    revealResultMotion(matches()[index]);
    revealBoutWinner(matches()[index]?.closest('.bout'));
    return;
  }
  const pinButton = event.target.closest("[data-pin-bout], [data-unpin-bout]");
  if (pinButton) {
    const key = pinButton.dataset.pinBout;
    if (key && !resolvePinnedBout(key, eventsFeed.events)) return;
    store.state.pinnedBout = !key || store.state.pinnedBout === key ? null : key;
    persist();
    renderSaved();
    toast(store.state.pinnedBout ? "Combate fijado en tu esquina" : "Combate desfijado");
    return;
  }
  const officialButton = event.target.closest("[data-official-event]");
  if (officialButton) { showOfficialEvent(officialButton.dataset.officialEvent); return; }
  const favorite = event.target.closest("[data-favorite]");
  if (favorite) {
    const id = favorite.dataset.favorite;
    const fromDialog = Boolean(favorite.closest("#fighter-dialog"));
    if (!directoryFighterById(id)) return;
    const index = store.state.favorites.indexOf(id);
    if (index < 0) store.state.favorites.push(id);
    else store.state.favorites.splice(index, 1);
    followChanged(id, index < 0, fromDialog);
    toast(index < 0 ? "Siguiendo al luchador" : "Has dejado de seguir al luchador");
    return;
  }
  const profile = event.target.closest("[data-profile]");
  if (profile) {
    showProfile(profile.dataset.profile, {animate: true});
    return;
  }
  const comparison = event.target.closest("[data-compare]");
  if (comparison) {
    const [red, blue] = comparison.dataset.compare.split(",");
    lab.compare(red, blue);
    $("#event-dialog").close();
    location.hash = "laboratorio";
    return;
  }
  const calendar = event.target.closest("[data-save-event]");
  if (calendar) {
    exportCalendar(calendar.dataset.saveEvent);
    return;
  }
  const legendsLink = event.target.closest("[data-open-legends]");
  if (legendsLink) {
    // Opens Luchadores with the Legends collection selected.
    event.preventDefault();
    location.hash = "luchadores";
    document.querySelector('[data-fighter-scope="legend"]').click();
    return;
  }
  const share = event.target.closest("[data-share-path]");
  if (share) {
    shareLink({title: share.dataset.shareTitle, url: shareUrl(share.dataset.sharePath)}).then(result => {
      if (result === 'copied') { toast('Enlace copiado. Ya puedes pegarlo donde quieras.'); confirmCopy(share); }
      else if (result === 'failed') toast(`No se ha podido copiar. Enlace: ${shareUrl(share.dataset.sharePath)}`);
    });
    return;
  }
  const close = event.target.closest("[data-close]");
  if (close) close.closest("dialog").close();
});
for (const dialog of ["#fighter-dialog", "#event-dialog"]) $(dialog).addEventListener("close", resetSharePath);
$("#cancel-confirm").addEventListener("click", () => {
  $("#confirm-dialog").close();
  confirmAction = null;
});
$("#accept-confirm").addEventListener("click", () => {
  if (confirmAction) confirmAction();
  confirmAction = null;
  $("#confirm-dialog").close();
});
for (const selector of [
  "#fighter-search",
  "#style-filter",
  "#division-filter",
  "#stance-filter",
  "#championship-filter",
  "#fighter-sort",
])
  $(selector).addEventListener(
    selector === "#fighter-search" ? "input" : "change",
    renderFighters,
  );
document.querySelectorAll('[data-catalog-view]').forEach(button => button.addEventListener('click', () => {
  if (catalogView === button.dataset.catalogView) return;
  catalogView = button.dataset.catalogView;
  try { localStorage.setItem('ufcinfo-catalog-view', catalogView); } catch {}
  transitionCatalog($("#fighter-list"), renderFighters);
}));
document.querySelectorAll('[data-fighter-scope]').forEach(button => button.addEventListener('click', () => {
  const scope = button.dataset.fighterScope;
  onlyFavorites = scope === 'following';
  $("#favorites-only").setAttribute('aria-pressed', String(onlyFavorites));
  $("#championship-filter").value = ['current', 'legend'].includes(scope) ? scope : 'all';
  $("#championship-filter").dispatchEvent(new Event('change', {bubbles:true}));
}));
$("#legends-hall").addEventListener('click', event => {
  const button = event.target.closest('[data-legend-wing]');
  if (!button || button.dataset.legendWing === legendWingFilter) return;
  legendWingFilter = button.dataset.legendWing;
  transitionCatalog($("#fighter-list"), renderFighters);
});
$("#fighter-detail").addEventListener('click', event => {
  const button = event.target.closest('[data-profile-section]');
  if (!button) return;
  const section = button.dataset.profileSection;
  $("#fighter-detail").dataset.section = section;
  document.querySelectorAll('[data-profile-section]').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
  for (const name of ['summary', 'statistics', 'history', 'videos']) { const panel = $("#fighter-panel-" + name); if (panel) panel.hidden = name !== section; }
  if (section === 'statistics') countProfileFigures($("#fighter-panel-statistics"));
  if (section === 'history' || section === 'videos') completeProfilePanels(section);
});
$("#fighter-load-more").addEventListener("click", () => {
  const previousCount = $("#fighter-list").children.length;
  catalogPagination.more();
  renderFighters();
  // Move keyboard focus into the newly revealed results, including the final batch.
  $("#fighter-list").children[previousCount]?.querySelector('[data-profile]')?.focus({preventScroll:true});
});
$("#follow-selected").addEventListener("click", () => {
  const id = $("#follow-fighter").value;
  if (!directoryFighterById(id) || store.state.favorites.includes(id)) return;
  store.state.favorites.push(id);
  followChanged(id, true);
  toast("Luchador añadido a tu esquina");
});
$("#favorites-only").addEventListener("click", () => {
  onlyFavorites = !onlyFavorites;
  $("#favorites-only").setAttribute("aria-pressed", String(onlyFavorites));
  renderFighters();
});
$("#event-search").addEventListener("input", () => renderEvents({animate:true}));
document.querySelectorAll("[data-event-kind]").forEach(button => {
  button.addEventListener("click", () => {
    eventKindFilter = button.dataset.eventKind;
    document.querySelectorAll("[data-event-kind]").forEach(b => {
      b.classList.toggle("active", b === button);
      b.setAttribute("aria-pressed", String(b === button));
    });
    renderEvents({animate:true});
  });
});
$("#event-season").addEventListener("click", (event) => {
  const button = event.target.closest("[data-event-season]");
  if (!button) return;
  const season = button.dataset.eventSeason === "current" ? null : Number(button.dataset.eventSeason);
  if (season === eventSeason) return;
  eventSeason = season;
  renderEvents({animate: true});
});
document.querySelectorAll("[data-event-filter]").forEach((button) =>
  button.addEventListener("click", () => {
    eventFilter = button.dataset.eventFilter;
    document.querySelectorAll("[data-event-filter]").forEach((b) => {
      b.classList.toggle("active", b === button);
      b.setAttribute("aria-pressed", String(b === button));
    });
    renderEvents({animate:true});
  }),
);
$("#event-following-only").addEventListener("click", () => {
  onlyFollowingEvents = !onlyFollowingEvents;
  renderEvents({animate:true});
});
$("#theme-button").addEventListener("click", () => {
  store.state.theme = store.state.theme === "dark" ? "light" : "dark";
  persist();
  applyTheme();   // Only the colours change: nothing is redrawn and the page keeps its place.
});
$("#export-data").addEventListener("click", () => {
  download(
    new Blob([JSON.stringify(store.state, null, 2)], {
      type: "application/json",
    }),
    "ufcinfo-backup.json",
  );
  toast("Copia de tu esquina exportada");
});
$("#import-data").addEventListener("click", () => $("#import-file").click());
$("#import-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    if (file.size > 2000000) throw new Error("El archivo supera los 2 MB.");
    const data = JSON.parse(await file.text());
    if (!validateState(data))
      throw new Error("La copia no contiene datos válidos de UFCinfo.");
    $("#confirm-title").textContent = "¿Restaurar esta copia?";
    $("#confirm-dialog p").textContent =
      "Tu seguimiento y tus datos guardados se sustituirán por los de la copia.";
    $("#accept-confirm").textContent = "Restaurar";
    confirmAction = () => {
      store.replace(data);
      persist();
      renderAll();
      toast("Copia restaurada");
    };
    $("#confirm-dialog").showModal();
  } catch (error) {
    toast(
      error instanceof SyntaxError
        ? "El archivo no contiene JSON válido."
        : error.message,
    );
  } finally {
    event.target.value = "";
  }
});
$("#confirm-dialog").addEventListener("close", () => {
  $("#confirm-dialog p").textContent =
    "Esta acción lo quitará de tus datos guardados.";
  $("#accept-confirm").textContent = "Eliminar";
  confirmAction = null;
});
document.addEventListener("octagon:rankings-updated", () => {
  if (!firstPaint) return;
  applyFighterPhotos();
  renderAll();
  if ($("#fighter-dialog").open && $("#fighter-detail").dataset.fighterId) showProfile($("#fighter-detail").dataset.fighterId);
});
window.addEventListener("hashchange", navigate);
$("#current-date").textContent = new Date().toLocaleDateString(getLocale(), {
  day: "numeric",
  month: "long",
  year: "numeric",
});
document
  .querySelectorAll("[data-event-filter]")
  .forEach((button) =>
    button.setAttribute(
      "aria-pressed",
      String(button.dataset.eventFilter === eventFilter),
    ),
  );
$("#division-filter").innerHTML =
  '<option value="all">Todas las divisiones</option>' +
  [...new Set(directoryFighters.map((f) => f.division))]
    .sort((a, b) => a.localeCompare(b, "es"))
    .map(
      (division) =>
        `<option value="${esc(division)}">${esc(division)}</option>`,
    )
    .join("");
document.addEventListener(
  "error",
  (event) => {
    if (event.target.matches?.(".poster-backdrop")) {
      event.target.hidden = true;
      return;
    }
    if (event.target.matches?.(".event-poster-image")) {
      if (event.target.dataset.fallback) return;
      event.target.dataset.fallback = "true";
      const figure = event.target.closest("figure");
      const backdrop = figure?.querySelector(".poster-backdrop");
      if (backdrop) backdrop.hidden = true;
      event.target.src = "assets/images/event-poster-pending.svg";
      event.target.alt = "Imagen del póster no disponible";
      event.target.closest("figure").querySelector("figcaption").textContent = "PÓSTER NO DISPONIBLE";
      return;
    }
    // A thumbnail that is not there yet: show the full photo instead (see photo-thumb.js).
    const full = event.target.dataset?.full;
    if (full && event.target.getAttribute("src") !== full) { event.target.src = full; return; }
    if (event.target.matches?.('.fighter-row-identity img, .fighter-profile-photo img, .hero-fighter-photo')) {
      if (event.target.dataset.fallback) return;
      event.target.dataset.fallback = 'true';
      event.target.src = 'assets/images/fighter-placeholder.svg';
      return;
    }
    if (!event.target.matches?.(".fighter-photo")) return;
    event.target.hidden = true;
    const portrait = event.target.closest(".fighter-portrait");
    portrait.classList.add("photo-unavailable");
    portrait.querySelector(".portrait-label").textContent =
      "FOTO NO DISPONIBLE · VER PERFIL OFICIAL";
  },
  true,
);
// The first paint waits (2.5 s at most) for the published data, so the page never shows the copy bundled with the code
// and then swaps it a moment later (another event, other photos). Until then the page shows placeholders («booting»).
const firstFeeds = Promise.all([refreshEvents(), refreshFighterRecords(), refreshFighterPhotos()]);
const feedsInTime = await Promise.race([firstFeeds.then(() => true), new Promise(resolve => setTimeout(resolve, 2500, false))]);
let eventRevision = -1;
if (feedsInTime) {
  lab.updateDefault(eventsFeed.events);
  pickem.update(eventsFeed.events);
  eventRevision = eventsFeed.revision;
}
account = initializeAccount({store, onChange: renderAll});
firstPaint = true;
applyFighterPhotos();   // Rankings that arrived during the wait decide which photo (champion or not) each fighter shows.
renderAll({deferHidden: true});
// Arriving through a shared address: show its section, then open the profile or the card.
const sharedPath = parseSharePath(location.pathname);
let sharedFighterId = null;
if (sharedPath) {
  history.replaceState(history.state, '', location.pathname + ({fighter: '#luchadores', event: '#eventos', ranking: '#rankings'})[sharedPath.kind]);
  if (sharedPath.kind === 'fighter') sharedFighterId = fighterIdFromSlug(sharedPath.slug);
  else if (sharedPath.kind === 'event') pendingSharedEvent = sharedPath.slug;
}
navigate();
if (sharedPath?.kind === 'ranking') {
  // The rankings section has no dialog to keep the address in: show the category, then go back to /.
  document.dispatchEvent(new CustomEvent('ufcinfo:show-ranking', {detail: sharedPath.slug}));
  history.replaceState(history.state, '', '/#rankings');
}
if (sharedFighterId) showProfile(sharedFighterId, {animate: true});
else if (sharedPath?.kind === 'fighter') resetSharePath();
updateCountdowns();
persist();
setInterval(updateCountdowns, 1000);
document.documentElement.classList.remove("booting");

// Applies the events feed. The periodic checks (and coming back to the tab) redraw only when the published file changed.
function applyEventFeed() {
  eventFeedReady = true;
  if (eventsFeed.revision !== eventRevision) {
    eventRevision = eventsFeed.revision;
    lab.updateDefault(eventsFeed.events);
    pickem.update(eventsFeed.events);
    if ($("#fighter-dialog").open) showProfile($("#fighter-detail").dataset.fighterId);
    renderOverview();
    renderEvents();
    renderSaved();
    const officialId = $("#event-detail").dataset.officialEventId;
    if ($("#event-dialog").open && officialId) showOfficialEvent(officialId);
  }
  openPendingBoutLink();
  openPendingSharedEvent();
}
async function updateEventFeed() {
  await refreshEvents();
  applyEventFeed();
}
function fighterDataChanged() {
  renderAll();
  if ($("#fighter-dialog").open && $("#fighter-detail").dataset.fighterId) showProfile($("#fighter-detail").dataset.fighterId);
}
async function updateFighterRecords() {
  const results = await Promise.all([refreshFighterRecords(), refreshFighterPhotos()]);
  if (results.some(Boolean)) fighterDataChanged();
}
// Data that arrived after the first paint (slow connection) is applied as soon as it lands.
if (feedsInTime) applyEventFeed();
else firstFeeds.then(([, records, photos]) => { applyEventFeed(); if (records || photos) fighterDataChanged(); });
setInterval(updateFighterRecords, 300000);
setInterval(updateEventFeed, 300000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) updateEventFeed();
});

// Preserve navigation, selections, spoiler state and open dialogs when switching language.
document.addEventListener("ufcinfo:language-changed", () => {
  renderAll();
  updateTitle();
  updateCountdowns();
  $("#current-date").textContent = new Date().toLocaleDateString(getLocale(), {day:"numeric", month:"long", year:"numeric"});
  const officialId = $("#event-detail").dataset.officialEventId;
  if ($("#event-dialog").open) {
    if (officialId) showOfficialEvent(officialId);
  }
  if ($("#fighter-dialog").open && $("#fighter-detail").dataset.fighterId) showProfile($("#fighter-detail").dataset.fighterId);
});
initializeMobileNavigation();
initializeMobileFilters();
initializeLanguage();
initializeUnits();
initializeHeaderFit();
// Recent form arrives after the first view: then redraw (same path as a language change, which keeps open dialogs).
(window.requestIdleCallback || (fn => setTimeout(fn, 800)))(() => loadFightHistory().then(ready => { if (ready) redrawKeepingImages(); }));
initializeFilterIndicators();

initializeDataHealth();
