/* The page's engine: the same rules as the Python package, using the browser's
   own time zone database through Intl.

   A meeting is a moment. Every zone is rendered from that moment, never by
   adding hours to a clock reading, because a local day is 23, 24 or 25 hours
   long depending on the date and the zone. Nothing is uploaded: all of this runs
   in the page. */
'use strict';

const MINUTE = 60000;
const HOUR = 3600000;
const DAY = 86400000;

const formatters = new Map();

function formatter(zone) {
  let made = formatters.get(zone);
  if (!made) {
    made = new Intl.DateTimeFormat('en-US', {
      timeZone: zone, hourCycle: 'h23', year: 'numeric', month: '2-digit',
      day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit',
    });
    formatters.set(zone, made);
  }
  return made;
}

/* The clock reading in that zone at that instant. */
function localParts(ms, zone) {
  const out = {};
  formatter(zone).formatToParts(new Date(ms)).forEach((part) => {
    if (part.type !== 'literal') out[part.type] = Number(part.value);
  });
  return out;
}

function wallMs(parts) {
  return Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second || 0);
}

/* How far that zone's clock is from UTC at that instant, in minutes. */
function offsetMinutes(ms, zone) {
  return Math.round((wallMs(localParts(ms, zone)) - ms) / MINUTE);
}

function pad(value) { return String(value).padStart(2, '0'); }

function clockOffset(minutes) {
  const sign = minutes < 0 ? '-' : '+';
  const size = Math.abs(minutes);
  return sign + pad(Math.floor(size / 60)) + ':' + pad(size % 60);
}

function sameWall(a, b) {
  return a.year === b.year && a.month === b.month && a.day === b.day
    && a.hour === b.hour && a.minute === b.minute;
}

/* The instant a clock reading in a zone refers to, and whether that reading
   happens twice or never. */
function planLocal(zone, year, month, day, hour, minute) {
  const want = { year, month, day, hour, minute, second: 0 };
  const guess = wallMs(want);
  let ms = guess - offsetMinutes(guess, zone) * MINUTE;
  for (let round = 0; round < 3; round += 1) {
    ms = guess - offsetMinutes(ms, zone) * MINUTE;
  }
  const before = localParts(ms - HOUR, zone);
  const after = localParts(ms + HOUR, zone);
  if (sameWall(before, want)) return { ms: ms - HOUR, kind: 'ambiguous' };
  if (sameWall(after, want)) return { ms, kind: 'ambiguous' };
  if (!sameWall(localParts(ms, zone), want)) return { ms: null, kind: 'gap' };
  return { ms, kind: 'normal' };
}

function nextDay(year, month, day) {
  const next = new Date(Date.UTC(year, month - 1, day + 1));
  return { year: next.getUTCFullYear(), month: next.getUTCMonth() + 1, day: next.getUTCDate() };
}

/* The first instant whose local date is that day.

   Midnight cannot be used directly: in a zone that changes the clocks at
   midnight, that reading does not exist. Noon always exists, so the search walks
   back from noon to the first minute of the local date. */
function dayStartMs(zone, year, month, day) {
  const noon = planLocal(zone, year, month, day, 12, 0);
  if (noon.ms === null) return null;
  const wanted = Date.UTC(year, month - 1, day);
  let good = noon.ms;
  let bad = noon.ms - DAY;
  while (good - bad > MINUTE) {
    const middle = bad + Math.floor((good - bad) / 2);
    const parts = localParts(middle, zone);
    if (Date.UTC(parts.year, parts.month - 1, parts.day) === wanted) good = middle;
    else bad = middle;
  }
  return good;
}

/* How long that local day really is, in hours. */
function dayLengthHours(zone, year, month, day) {
  const next = nextDay(year, month, day);
  const start = dayStartMs(zone, year, month, day);
  const end = dayStartMs(zone, next.year, next.month, next.day);
  if (start === null || end === null) return null;
  const minutes = Math.round((end - start) / MINUTE);
  return Math.round((minutes / 60) * 100) / 100;
}

/* The clock change on that local day, found to the minute, or null. */
function transitionOn(zone, year, month, day) {
  const next = nextDay(year, month, day);
  const start = dayStartMs(zone, year, month, day);
  const end = dayStartMs(zone, next.year, next.month, next.day);
  if (start === null || end === null) return null;
  let low = start - MINUTE;
  let high = start;
  if (offsetMinutes(low, zone) === offsetMinutes(high, zone)) {
    low = start;
    high = end;
    if (offsetMinutes(low, zone) === offsetMinutes(high, zone)) return null;
  }
  while (high - low > MINUTE) {
    const middle = low + Math.floor((high - low) / 2);
    if (offsetMinutes(middle, zone) === offsetMinutes(low, zone)) low = middle;
    else high = middle;
  }
  const at = Math.floor(high / MINUTE) * MINUTE;
  const after = localParts(at, zone);
  // The jump belongs to the day its new local time falls on, so the day before a
  // midnight change does not report it as its own.
  if (after.year !== year || after.month !== month || after.day !== day) return null;
  const before = localParts(at - MINUTE, zone);
  const shift = Math.abs(offsetMinutes(at, zone) - offsetMinutes(at - MINUTE, zone));
  return {
    at,
    forward: offsetMinutes(at, zone) > offsetMinutes(at - MINUTE, zone),
    minutes: shift,
    before: pad(before.hour) + ':' + pad(before.minute),
    after: pad(after.hour) + ':' + pad(after.minute),
  };
}

/* Everything the page shows for one zone, at one moment. */
function view(ms, zone, referenceDay, window) {
  const parts = localParts(ms, zone);
  const endParts = localParts(ms + (window ? window.duration * MINUTE : 0), zone);
  const offset = offsetMinutes(ms, zone);
  const reference = referenceDay;
  const localDay = Date.UTC(parts.year, parts.month - 1, parts.day);
  const dayDelta = Math.round((localDay - reference) / DAY);
  let inside = null;
  if (window) {
    const startMinutes = parts.hour * 60 + parts.minute;
    const endMinutes = endParts.hour * 60 + endParts.minute;
    const sameDay = endParts.day === parts.day && endParts.month === parts.month;
    inside = startMinutes >= window.start * 60 && sameDay && endMinutes <= window.end * 60;
  }
  return {
    zone,
    local: parts,
    offset,
    offsetText: clockOffset(offset),
    dayDelta,
    dayHours: dayLengthHours(zone, parts.year, parts.month, parts.day),
    transition: transitionOn(zone, parts.year, parts.month, parts.day),
    inWindow: inside,
  };
}

/* The earliest moments that fall inside every zone's working window. */
function findSlots(startDay, windows, durationMinutes, options) {
  const settings = options || {};
  const step = (settings.stepMinutes || 15) * MINUTE;
  const days = settings.days || 14;
  const limit = settings.limit || 3;
  // The day the search starts on is the first window's own day, so a window that
  // opens before that zone's UTC offset is still searched.
  const reference = windows.length ? windows[0].zone : 'UTC';
  const from = dayStartMs(reference, startDay.year, startDay.month, startDay.day);
  const until = from + days * DAY;
  const found = [];
  let at = from;
  while (at < until && found.length < limit) {
    const fits = windows.every((window) => {
      const parts = localParts(at, window.zone);
      const end = localParts(at + durationMinutes * MINUTE, window.zone);
      const weekday = new Date(Date.UTC(parts.year, parts.month - 1, parts.day)).getUTCDay();
      if (window.weekdaysOnly && (weekday === 0 || weekday === 6)) return false;
      const startsInside = parts.hour * 60 + parts.minute >= window.start * 60;
      const endsSameDay = end.day === parts.day && end.month === parts.month;
      const endsInside = end.hour * 60 + end.minute <= window.end * 60;
      return startsInside && endsSameDay && endsInside;
    });
    if (fits) {
      found.push(at);
      at += durationMinutes * MINUTE;
    } else {
      at += step;
    }
  }
  return found;
}

const zoneTimes = { localParts, offsetMinutes, clockOffset, planLocal, dayLengthHours,
  transitionOn, view, findSlots, pad };

if (typeof module !== 'undefined' && module.exports) module.exports = zoneTimes;
