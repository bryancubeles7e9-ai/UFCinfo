// «Añadir al calendario»: a Google Calendar link and an .ics file (Apple Calendar, Outlook) for a card, from the
// first block to about three hours after the main card starts. Times are UTC; each calendar shows them locally.
const hour = 3600000;
const stamp = time => new Date(time).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '');

export function calendarEvent(event, starts, pageUrl) {
  // A card without announced bouts has no block times: from four hours before the main card.
  const main = Date.parse(event.date);
  const times = Object.values(starts || {}).filter(Number.isFinite);
  const begin = times.length ? Math.min(...times) : main - 4 * hour;
  const end = main + 3 * hour;
  return {title: `${event.title}: ${event.subtitle}`, begin, end, location: event.location || '',
    details: `Cartelera, horarios y resultados: ${pageUrl}`, url: pageUrl, id: event.id};
}

export function googleCalendarUrl(item) {
  const params = new URLSearchParams({action: 'TEMPLATE', text: item.title, dates: `${stamp(item.begin)}/${stamp(item.end)}`,
    details: item.details, location: item.location});
  return `https://calendar.google.com/calendar/render?${params}`;
}

// iCalendar text (RFC 5545): commas, semicolons and backslashes escaped, lines ended with CRLF.
export function icsText(item, now = Date.now()) {
  const text = value => String(value).replace(/[\\,;]/g, c => `\\${c}`).replace(/\n/g, '\\n');
  return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//CageInfo//Carteleras//ES', 'CALSCALE:GREGORIAN', 'BEGIN:VEVENT',
    `UID:${item.id}@ufcinfo`, `DTSTAMP:${stamp(now)}`, `DTSTART:${stamp(item.begin)}`, `DTEND:${stamp(item.end)}`,
    `SUMMARY:${text(item.title)}`, `LOCATION:${text(item.location)}`, `DESCRIPTION:${text(item.details)}`, `URL:${item.url}`,
    'END:VEVENT', 'END:VCALENDAR', ''].join('\r\n');
}
