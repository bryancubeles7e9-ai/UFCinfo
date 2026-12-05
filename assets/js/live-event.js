// Live mode: on event day, which bout is on now and which is next, and when each block starts. It is built on the
// estimated windows of bout-schedule.js and the results as they arrive; it never reveals a winner (only who is
// fighting). Before the first block it counts down to it.
import { estimateBoutWindow } from './bout-schedule.js';

const minute = 60000, hour = 60 * minute;
export const SECTIONS = ['early-prelims', 'prelims', 'main'];

// Official start of each block when UFC publishes it, else the usual offsets before the main card.
export function blockStarts(event) {
  const main = Date.parse(event.date);
  if (!Number.isFinite(main)) return {};
  const schedule = event.sectionSchedule;
  const official = schedule?.eventDate === event.date && schedule?.source === event.source ? schedule.starts || {} : {};
  const present = new Set((event.bouts || []).map(b => b.section || 'main'));
  const starts = {};
  for (const [section, offset] of [['early-prelims', 4 * hour], ['prelims', 2 * hour], ['main', 0]]) {
    if (!present.has(section)) continue;
    const time = Date.parse(official[section]);
    starts[section] = Number.isFinite(time) && time <= main && time >= main - 12 * hour ? time : main - offset;
  }
  return starts;
}

// Bouts in the order they are fought: each block from its last listed bout to its first (headliner last).
export function runningOrder(event) {
  const active = b => !b._void && !['cancelled', 'canceled'].includes(b.status);
  return SECTIONS.flatMap(section => (event.bouts || []).filter(b => (b.section || 'main') === section && active(b)).reverse());
}

const finished = bout => Boolean(bout.winner || bout.outcome || bout.method);

// The live state of an event at «now», or null outside event day (three hours before the first block until the
// results are in, seven hours after the main card at most).
export function liveState(event, now = Date.now()) {
  if (!event || event.type !== 'official' || event.status === 'completed' || ['cancelled', 'postponed'].includes(event.status)) return null;
  const starts = blockStarts(event);
  const first = Math.min(...Object.values(starts));
  const main = Date.parse(event.date);
  if (!Number.isFinite(first) || now < first - 3 * hour || now > main + 7 * hour) return null;
  const order = runningOrder(event);
  // Bouts are fought one after another: one with a result means every earlier one is over too (even unmarked).
  const lastDone = order.map(finished).lastIndexOf(true);
  const pending = order.slice(lastDone + 1).filter(b => !finished(b));
  if (!order.length || !pending.length) return null;
  if (now < first) return {phase: 'before', starts, startsIn: first - now, current: null, next: pending[0], remaining: pending.length, order};
  // On now: results arrive with some delay, so the estimated times also move it on. It is the later of the first
  // bout without a result and the last pending bout whose estimated start (the centre of its window) has passed.
  const started = b => { const w = estimateBoutWindow(event, b); return Boolean(w) && Date.parse(w.estimate) <= now; };
  const byTime = pending.filter(started).pop();
  const current = byTime && order.indexOf(byTime) > order.indexOf(pending[0]) ? byTime : pending[0];
  const next = pending[pending.indexOf(current) + 1] || null;
  const headliner = order[order.length - 1];
  return {phase: 'live', starts, current, next, order, remaining: pending.length,
    untilHeadliner: Math.max(0, order.indexOf(headliner) - order.indexOf(current))};
}

// Event day for a card not yet completed (from three hours before its first block to seven after the main card):
// the live panel stays open over this whole window, also once the last result is in, to correct it.
export function inLiveWindow(event, now = Date.now()) {
  if (!event || event.type !== 'official' || ['completed', 'cancelled', 'postponed'].includes(event.status)) return false;
  const first = Math.min(...Object.values(blockStarts(event))), main = Date.parse(event.date);
  return Number.isFinite(first) && now >= first - 3 * hour && now <= main + 7 * hour;
}

// The event the live bar follows: the official card whose live window contains now (the earliest if two overlap).
export function liveEvent(events, now = Date.now()) {
  return events.filter(e => liveState(e, now)).sort((a, b) => Date.parse(a.date) - Date.parse(b.date))[0] || null;
}

export function formatCountdown(ms) {
  const total = Math.max(0, Math.round(ms / minute));
  const h = Math.floor(total / 60), m = total % 60;
  return h ? `${h} h ${String(m).padStart(2, '0')} min` : `${m} min`;
}
