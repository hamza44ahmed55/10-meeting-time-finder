/* The page's engine has to agree with the Python package, day for day.
   Run with:  node tests/test_zonetimes_js.js */
'use strict';

const assert = require('assert');
const path = require('path');

const zoneTimes = require(path.join(__dirname, '..', 'docs', 'zonetimes.js'));
const expected = require(path.join(__dirname, 'expected-cases.json'));

let checks = 0;
function is(actual, want, message) {
  assert.deepStrictEqual(actual, want, message);
  checks += 1;
}

/* 2026-07-15T07:00:00+00:00 and 2026-07-15T07:00:00.000Z are the same moment. */
function iso(ms) { return ms === null ? null : new Date(ms).toISOString().slice(0, 16); }
function fromIso(text) { return text === null ? null : text.slice(0, 16); }

expected.transitions.forEach((item) => {
  const [year, month, day] = item.day.split('-').map(Number);
  const label = `${item.zone} ${item.day}`;
  is(zoneTimes.dayLengthHours(item.zone, year, month, day), item.hours, `${label}: day length`);
  const change = zoneTimes.transitionOn(item.zone, year, month, day);
  if (item.transition === null) {
    is(change, null, `${label}: no clock change`);
    return;
  }
  is(change.forward, item.transition.forward, `${label}: direction`);
  is(change.minutes, item.transition.minutes, `${label}: how far the clock moves`);
  is(change.before, item.transition.before, `${label}: the minute before`);
  is(change.after, item.transition.after, `${label}: the minute after`);
});

expected.meetings.forEach((item) => {
  const [date, clock] = item.when.split(' ');
  const [year, month, day] = date.split('-').map(Number);
  const [hour, minute] = clock.split(':').map(Number);
  const plan = zoneTimes.planLocal(item.zone, year, month, day, hour, minute);
  const label = `${item.when} ${item.zone}`;
  is(iso(plan.ms), fromIso(item.utc), `${label}: the moment`);
  const reference = Date.UTC(year, month - 1, day);
  item.zones.forEach((want) => {
    const view = zoneTimes.view(plan.ms, want.zone, reference, { start: 0, end: 24, duration: 60 });
    const parts = view.local;
    const local = `${parts.year}-${String(parts.month).padStart(2, '0')}-${String(parts.day).padStart(2, '0')} `
      + `${String(parts.hour).padStart(2, '0')}:${String(parts.minute).padStart(2, '0')}`;
    is(local, want.local, `${label} seen in ${want.zone}: their clock`);
    is(view.offsetText, want.offset, `${label} seen in ${want.zone}: offset`);
    is(view.dayDelta, want.day_delta, `${label} seen in ${want.zone}: which day`);
    is(view.dayHours, want.day_hours, `${label} seen in ${want.zone}: day length`);
    is(view.transition === null ? null : view.transition.forward, want.transition,
       `${label} seen in ${want.zone}: clock change`);
  });
});

expected.readings.forEach((item) => {
  const [date, clock] = item.when.split(' ');
  const [year, month, day] = date.split('-').map(Number);
  const [hour, minute] = clock.split(':').map(Number);
  const plan = zoneTimes.planLocal(item.zone, year, month, day, hour, minute);
  const label = `${item.when} ${item.zone}`;
  is(plan.kind, item.kind, `${label}: does that reading exist`);
  is(iso(plan.ms), fromIso(item.utc), `${label}: which instant`);
});

expected.finders.forEach((item) => {
  const [year, month, day] = item.start.split('-').map(Number);
  const windows = item.windows.map((text) => {
    const [zone, hours] = text.split('=');
    const [start, end] = hours.split('-').map(Number);
    return { zone, start, end, weekdaysOnly: true };
  });
  const slots = zoneTimes.findSlots({ year, month, day }, windows, item.duration, { limit: item.limit });
  is(slots.map(iso), item.slots.map(fromIso), `${item.start}: the slots that fit`);
});

/* The rules on their own, without a fixture in the way. */
is(zoneTimes.clockOffset(180), '+03:00', 'an offset is written with a sign');
is(zoneTimes.clockOffset(-240), '-04:00', 'a negative offset keeps its sign');
is(zoneTimes.clockOffset(330), '+05:30', 'half-hour zones are real');

const impossible = zoneTimes.findSlots({ year: 2026, month: 7, day: 15 },
  [{ zone: 'Africa/Cairo', start: 9, end: 10 }, { zone: 'America/New_York', start: 9, end: 10 }],
  60, { limit: 1 });
is(impossible, [], 'two windows that cannot overlap produce nothing');

console.log(`browser engine: ${checks} checks passed`);
