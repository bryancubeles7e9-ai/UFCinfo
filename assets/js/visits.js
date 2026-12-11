// Anonymous page views for the owner's panel (/api/visit): the section, the kind of device, whether it is the
// installed app and, on arrival, the site it came from. No cookie, no identifier and nothing stored in the browser.
let last = null;
let entry = true;

export function visitPayload(view, {first, referrer, host, coarse, small, standalone}) {
  let ref = null;
  if (first && referrer) {
    try { const from = new URL(referrer).hostname; if (from && from !== host) ref = from; } catch {}
  }
  return {view, entry: first, device: coarse && small ? 'mobile' : 'desktop', app: Boolean(standalone), ref};
}

export function countVisit(view) {
  if (view === last || typeof fetch !== 'function' || navigator.webdriver) return;
  last = view;
  const body = visitPayload(view, {
    first: entry, referrer: document.referrer, host: location.hostname,
    coarse: matchMedia('(pointer: coarse)').matches, small: Math.min(screen.width, screen.height) <= 820,
    standalone: matchMedia('(display-mode: standalone)').matches || navigator.standalone === true,
  });
  entry = false;
  fetch('/api/visit', {method: 'POST', credentials: 'same-origin', keepalive: true,
    headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}).catch(() => {});
}
