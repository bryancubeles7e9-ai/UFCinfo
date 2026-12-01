import {growLabBars} from './interface-motion.js';
import { legendBadge } from "./fighter-legacy.js";
import { getLocale } from "./i18n.js";
import { directoryFighters, directoryFighterById, directoryFighterByName } from "./fighter-directory.js";
import { fullName } from "./data.js";
import { fighterInfo } from "./fighter-info-data.js";
import { stanceNames } from "./fighter-details.js";
import { $, escapeHTML as esc, formatDate, formatLocation } from "./utils.js";
import { formatHeight, formatLength, formatWeight } from "./units.js";
import { thumbSrcAttributes } from './photo-thumb.js';

const numbers = { format: value => new Intl.NumberFormat(getLocale(), { maximumFractionDigits: 2 }).format(value) };
const missing = "No indicado";
const numeric = (value, unit = "") => typeof value === "number" && Number.isFinite(value) ? numbers.format(value) + unit : missing;
const date = (value) => value && Number.isFinite(Date.parse(value)) ? formatDate(value) : missing;
const infoFor = (fighter) => fighter.info || fighterInfo[fighter.id] || {};
function belts(fighter) {
  if (!Array.isArray(fighter.championships)) return "No documentado en esta ficha";
  if (!fighter.championships.length) return "Sin títulos absolutos o BMF registrados";
  return fighter.championships.map(b => b.name + (b.status === "current" ? " (actual)" : " (anterior)")).join(" · ");
}

export function comparisonGroups(red, blue) {
  const r = infoFor(red), b = infoFor(blue);
  const fact = (label, key) => ({ label, red: red[key] || missing, blue: blue[key] || missing });
  const number = (label, key, unit = "", percentage = false) => ({
    label, red: numeric(r[key], unit), blue: numeric(b[key], unit),
    redPercent: percentage && typeof r[key] === "number" ? r[key] : null,
    bluePercent: percentage && typeof b[key] === "number" ? b[key] : null,
  });
  return [
    { title: "Perfil y datos físicos", rows: [
      fact("División", "division"), fact("Récord · victorias–derrotas–empates", "record"), fact("Apodo", "nickname"),
      number("Edad en la consulta", "age", " años"),
      { label: "Altura", red: formatHeight(red.heightCm, missing), blue: formatHeight(blue.heightCm, missing) },
      { label: "Alcance de brazos", red: formatLength(red.reachCm, missing), blue: formatLength(blue.reachCm, missing) },
      { label: "Alcance de pierna", red: formatLength(r.legReachCm, missing), blue: formatLength(b.legReachCm, missing) },
      { label: "Peso del perfil", red: formatWeight(r.weightKg, missing), blue: formatWeight(b.weightKg, missing) },
      { label: "Lugar de nacimiento", red: red.birthplace ? formatLocation(red.birthplace) : missing, blue: blue.birthplace ? formatLocation(blue.birthplace) : missing },
    ] },
    { title: "Formación y trayectoria", rows: [
      fact("Estilo indicado por UFC", "officialStyle"),
      { label: "Equipo / gimnasio", red: r.gym || missing, blue: b.gym || missing },
      { label: "Debut en UFC", red: date(r.debut), blue: date(b.debut) },
      { label: "Guardia registrada", red: stanceNames[red.stance]?.label || missing, blue: stanceNames[blue.stance]?.label || missing },
      fact("Base / formación marcial", "martialBase"),
      { label: "Cinturones UFC absolutos y BMF", red: belts(red), blue: belts(blue) },
    ] },
    { title: "Golpeo", rows: [
      number("Golpes significativos conectados / min", "strikesLanded"),
      number("Golpes significativos recibidos / min", "strikesAbsorbed"),
      number("Precisión de golpeo", "strikingAccuracy", " %", true),
      number("Defensa de golpeo", "strikingDefense", " %", true),
      number("Knockdowns / 15 min", "knockdownAverage"),
    ] },
    { title: "Derribos y sumisiones", rows: [
      number("Derribos / 15 min", "takedownAverage"),
      number("Precisión de derribos", "takedownAccuracy", " %", true),
      number("Defensa de derribos", "takedownDefense", " %", true),
      number("Intentos de sumisión / 15 min", "submissionAverage"),
    ] },
    { title: "Finalizaciones", rows: [
      number("Victorias por KO / TKO", "koWins"), number("Victorias por sumisión", "submissionWins"),
      number("Finalizaciones en el primer asalto", "firstRoundFinishes"),
    ] },
  ];
}

function summary(fighter, corner) {
  const info = infoFor(fighter);
  return `<article class="lab-fighter ${corner}"><div class="lab-fighter-photo"><img ${thumbSrcAttributes(fighter.image)} alt="${esc(fullName(fighter))}, fotografía oficial UFC" width="460" height="700" loading="lazy" decoding="async"></div><div><p class="eyebrow">${corner === "red" ? "ESQUINA ROJA" : "ESQUINA AZUL"}</p><h2>${esc(fullName(fighter))}</h2>${legendBadge(fighter)}<p>${esc(fighter.division)} · <span class="lab-record">${esc(fighter.record)}</span></p><button class="text-link" data-profile="${esc(fighter.id)}">Abrir ficha completa ›</button><p class="data-note">Perfil: ${esc(date(fighter.consulted))}<br>Estadísticas: ${esc(date(info.consulted))}${fighter.detailsConsulted ? `<br>Guardia y cinturones: ${esc(date(fighter.detailsConsulted))}` : ""}</p><a class="text-link" href="${esc(fighter.source)}" target="_blank" rel="noopener noreferrer">Fuente: UFC ›</a>${fighter.stanceSource ? `<a class="text-link lab-stance-source" href="${esc(fighter.stanceSource)}" target="_blank" rel="noopener noreferrer">Guardia: UFC Stats ›</a>` : ""}</div></article>`;
}

export function renderComparison(red, blue) {
  const cell = (text, percent, corner) => `<td class="lab-value ${corner}">${esc(text)}${percent === null || percent === undefined ? "" : `<div class="lab-percent" aria-hidden="true"><span style="width:${Math.max(0, Math.min(100, percent))}%"></span></div>`}</td>`;
  return comparisonGroups(red, blue).map(group => `<table class="lab-table"><caption>${esc(group.title)}</caption><thead><tr><th scope="col">Dato / estadística</th><th scope="col">${esc(fullName(red))}</th><th scope="col">${esc(fullName(blue))}</th></tr></thead><tbody>${group.rows.map(row => `<tr><th scope="row">${esc(row.label)}</th>${cell(row.red, row.redPercent, "red")}${cell(row.blue, row.bluePercent, "blue")}</tr>`).join("")}</tbody></table>`).join("");
}

export function nextMainEventPair(events, now = Date.now()) {
  const event = events.filter(e => e.type === 'official' && ['announced', 'scheduled'].includes(e.status) && Date.parse(e.date) >= now)
    .sort((a,b) => Date.parse(a.date) - Date.parse(b.date))[0];
  const bout = event?.bouts?.find(b => !b.section || b.section === 'main');
  const red = bout && directoryFighterByName(bout.red), blue = bout && directoryFighterByName(bout.blue);
  return red && blue && red.id !== blue.id ? {red:red.id, blue:blue.id} : null;
}

export function initializeLab() {
  let manualSelection = false;
  const options = [...directoryFighters].sort((a, b) => fullName(a).localeCompare(fullName(b), "es"))
    .map(f => `<option value="${esc(f.id)}">${esc(fullName(f))} · ${esc(f.division)}</option>`).join("");
  $("#red-fighter").innerHTML = '<option value="">—</option>' + options;
  $("#blue-fighter").innerHTML = '<option value="">—</option>' + options;
  $("#red-fighter").value = "";
  $("#blue-fighter").value = "";
  function draw(animate = false) {
    const red = directoryFighterById($("#red-fighter").value), blue = directoryFighterById($("#blue-fighter").value);
    const invalid = !red || !blue || red.id === blue.id;
    $("#comparison-status").textContent = invalid ? "Selecciona dos luchadores distintos para comparar." : fullName(red) + " frente a " + fullName(blue);
    $("#lab-fighter-summaries").innerHTML = invalid ? "" : summary(red, "red") + summary(blue, "blue");
    $("#comparison-tables").innerHTML = invalid ? "" : renderComparison(red, blue);
    $("#comparison-notes").hidden = invalid;
    if (animate && !invalid) growLabBars($("#comparison-tables"));
  }
  for (const selector of ["#red-fighter", "#blue-fighter"]) $(selector).addEventListener("change", () => { manualSelection = true; draw(true); });
  $("#swap-fighters").addEventListener("click", () => {
    manualSelection = true;
    const old = $("#red-fighter").value;
    $("#red-fighter").value = $("#blue-fighter").value;
    $("#blue-fighter").value = old;
    draw(true);
  });
  document.addEventListener("ufcinfo:language-changed", () => draw());
  draw();
  const compare = (red, blue) => {
    if (!directoryFighterById(red) || !directoryFighterById(blue)) return;
    manualSelection = true;
    $("#red-fighter").value = red;
    $("#blue-fighter").value = blue;
    draw(true);
  };
  const updateDefault = (events, now = Date.now()) => {
    if (manualSelection) { draw(); return; }
    const pair = nextMainEventPair(events, now);
    $("#red-fighter").value = pair?.red || "";
    $("#blue-fighter").value = pair?.blue || "";
    draw();
  };
  return { compare, updateDefault, animate: () => growLabBars($("#comparison-tables")), load: ({ red, blue }) => compare(red, blue) };
}
