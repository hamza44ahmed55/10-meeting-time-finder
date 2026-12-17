/* The page: one meeting, every zone, and the days that are not 24 hours long. */
(function () {
  'use strict';

  const ZONES = [
    'Africa/Cairo', 'Europe/London', 'Europe/Berlin', 'Europe/Istanbul',
    'America/New_York', 'America/Los_Angeles', 'Asia/Dubai', 'Asia/Riyadh',
    'Asia/Kolkata', 'Asia/Tokyo', 'Africa/Nairobi', 'UTC',
  ];

  const TEXT = {
    ar: {
      title: 'مواعيد الاجتماعات بين البلاد',
      lede: 'اكتب ميعادك، وشوف الساعة كام عند كل الناس اللي هتحضر.',
      lang: 'EN',
      whenHeading: 'ميعادك',
      date: 'التاريخ',
      time: 'الساعة',
      zone: 'انت فين؟',
      length: 'مدة الاجتماع (دقيقة)',
      others: 'مين كمان هيحضر؟',
      show: 'اعرض الميعاد',
      find: 'أقرب وقت ينفع الكل',
      example: 'جرّب يوم الساعة بتتغير فيه',
      privacy: 'كل الحساب في الصفحة. مفيش أي حاجة بتترفع.',
      resultHeading: 'الميعاد عند كل واحد',
      sameDay: 'نفس اليوم',
      tomorrow: 'بعد يوم',
      yesterday: 'قبل بيوم',
      hours: 'ساعة',
      dayLength: 'طول اليوم',
      forward: 'الساعة بتتقدم',
      back: 'الساعة بتتأخر',
      minutesShort: 'دقيقة',
      slot: 'اقتراح',
      noSlots: 'مفيش وقت ينفع الكل في أسبوعين.',
      gap: 'الساعة دي مش موجودة عندهم: الساعة بتتقدم',
      to: 'لـ',
      picked: 'الاقتراحات دي جوه ساعات العمل 9 لـ5 عند كل اللي مختارهم.',
      foot: 'الفكرة: الاجتماع لحظة واحدة، وكل بلد بتقراها بساعتها هي؛ واليوم مش دايمًا 24 ساعة.',
      assumed: 'الساعة دي بتحصل مرتين عندهم، خدنا الأولى.',
      emptyOthers: 'اختار بلد واحدة على الأقل.',
      pickDate: 'اختار التاريخ.',
    },
    en: {
      title: 'Meeting times across countries',
      lede: 'Type your time and see the clock in every country that has to be there.',
      lang: 'ع',
      whenHeading: 'Your time',
      date: 'Date',
      time: 'Time',
      zone: 'Where are you?',
      length: 'Meeting length (minutes)',
      others: 'Who else is coming?',
      show: 'Show the time',
      find: 'Earliest time that works',
      example: 'Try a day the clocks change',
      privacy: 'Everything is worked out in the page. Nothing is uploaded.',
      resultHeading: 'Their clocks',
      sameDay: 'same day',
      tomorrow: 'tomorrow',
      yesterday: 'yesterday',
      hours: 'hours',
      dayLength: 'day length',
      forward: 'clocks go forward',
      back: 'clocks go back',
      minutesShort: 'minutes',
      slot: 'Slot',
      noSlots: 'No time fits everyone in the next two weeks.',
      gap: 'That time does not exist there: the clocks go forward',
      to: 'to',
      picked: 'These slots are inside 9 to 5 for everyone you picked.',
      foot: 'The idea: a meeting is one moment, and every country reads it on its own clock; and a day is not always 24 hours.',
      assumed: 'That reading happens twice there; the first one was taken.',
      emptyOthers: 'Pick at least one country.',
      pickDate: 'Pick a date.',
    },
  };

  let lang = 'ar';
  let chosen = new Set(['Europe/London', 'America/New_York']);

  const el = (id) => document.getElementById(id);
  const t = () => TEXT[lang];
  const pad = (n) => String(n).padStart(2, '0');

  function setLang(next) {
    lang = next;
    document.documentElement.lang = lang === 'ar' ? 'ar' : 'en';
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.title = t().title;
    el('title').textContent = t().title;
    el('lede').textContent = t().lede;
    el('lang-button').textContent = t().lang;
    el('when-heading').textContent = t().whenHeading;
    el('date-label').textContent = t().date;
    el('time-label').textContent = t().time;
    el('zone-label').textContent = t().zone;
    el('length-label').textContent = t().length;
    el('others-label').textContent = t().others;
    el('show').textContent = t().show;
    el('find').textContent = t().find;
    el('example').textContent = t().example;
    el('privacy').textContent = t().privacy;
    el('result-heading').textContent = t().resultHeading;
    el('foot').textContent = t().foot;
    el('lang-button').setAttribute('aria-label', lang === 'ar' ? 'English' : 'العربية');
  }

  function fillZones() {
    const select = el('zone');
    select.textContent = '';
    ZONES.forEach((zone) => {
      const option = document.createElement('option');
      option.value = zone;
      option.textContent = zone;
      select.appendChild(option);
    });
    select.value = 'Africa/Cairo';
    const chips = el('others');
    chips.textContent = '';
    ZONES.filter((zone) => zone !== 'Africa/Cairo').forEach((zone) => {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'chip';
      chip.dataset.zone = zone;
      chip.textContent = zone;
      chip.setAttribute('aria-pressed', chosen.has(zone) ? 'true' : 'false');
      chip.addEventListener('click', () => {
        if (chosen.has(zone)) chosen.delete(zone);
        else chosen.add(zone);
        chip.setAttribute('aria-pressed', chosen.has(zone) ? 'true' : 'false');
      });
      chips.appendChild(chip);
    });
  }

  function syncChips() {
    Array.from(el('others').children).forEach((chip) => {
      chip.setAttribute('aria-pressed', chosen.has(chip.dataset.zone) ? 'true' : 'false');
    });
  }

  function dayWord(delta) {
    if (delta === 0) return t().sameDay;
    if (delta === 1) return t().tomorrow;
    if (delta === -1) return t().yesterday;
    return (delta > 0 ? '+' : '') + delta;
  }

  function badgeFor(delta) {
    const badge = document.createElement('span');
    badge.className = 'badge' + (delta > 0 ? ' tomorrow' : delta < 0 ? ' yesterday' : '');
    badge.textContent = dayWord(delta);
    return badge;
  }

  function showError(message) {
    const box = el('error');
    box.textContent = message;
    box.classList.remove('hidden');
  }

  function clearError() { el('error').classList.add('hidden'); }

  function readWhen() {
    const date = el('date').value;
    const time = el('time').value || '10:00';
    if (!date) throw new Error(t().pickDate);
    const bits = date.split('-').map(Number);
    const clock = time.split(':').map(Number);
    return { year: bits[0], month: bits[1], day: bits[2], hour: clock[0], minute: clock[1] };
  }

  function planOrExplain(when, zone) {
    const plan = zoneTimes.planLocal(zone, when.year, when.month, when.day, when.hour, when.minute);
    if (plan.kind === 'gap') {
      const change = zoneTimes.transitionOn(zone, when.year, when.month, when.day);
      const detail = change ? ` (${change.before} ${t().to} ${change.after})` : '';
      throw new Error(`${t().gap}${detail}`);
    }
    return plan;
  }

  function render(when, zone, duration, plan) {
    const rows = el('rows');
    rows.textContent = '';
    const reference = Date.UTC(when.year, when.month - 1, when.day);
    const zones = [zone].concat(ZONES.filter((name) => chosen.has(name) && name !== zone));
    zones.forEach((name) => {
      const view = zoneTimes.view(plan.ms, name, reference, { start: 0, end: 24, duration });
      const row = document.createElement('div');
      row.className = 'row';
      const title = document.createElement('div');
      title.className = 'zone';
      title.textContent = name;
      const clock = document.createElement('div');
      clock.className = 'clock';
      // The date and the time are numbers: isolated so an Arabic page cannot
      // reorder them into a reading nobody wrote.
      const stamp = document.createElement('span');
      stamp.dir = 'ltr';
      stamp.textContent = view.local.year + '-' + pad(view.local.month) + '-' + pad(view.local.day)
        + ' ' + pad(view.local.hour) + ':' + pad(view.local.minute);
      clock.appendChild(stamp);
      clock.appendChild(badgeFor(view.dayDelta));
      const meta = document.createElement('div');
      meta.className = 'meta';
      const offset = document.createElement('span');
      offset.dir = 'ltr';
      offset.textContent = view.offsetText;
      meta.appendChild(offset);
      const length = view.dayHours === null ? '' : ' · ' + t().dayLength + ' ' + view.dayHours + ' ' + t().hours;
      meta.appendChild(document.createTextNode(' · ' + duration + ' ' + t().minutesShort + length));
      row.appendChild(title);
      row.appendChild(clock);
      row.appendChild(meta);
      if (view.transition) {
        const warn = document.createElement('div');
        warn.className = 'warn';
        warn.textContent = (view.transition.forward ? t().forward : t().back) + ' '
          + view.transition.minutes + ' ' + t().minutesShort + ' ';
        // The jump itself is two clock readings and an arrow: isolated, or an
        // Arabic line reads it backwards and says the clock went the other way.
        const jump = document.createElement('span');
        jump.dir = 'ltr';
        jump.textContent = '(' + view.transition.before + ' → ' + view.transition.after + ')';
        warn.appendChild(jump);
        row.appendChild(warn);
      }
      rows.appendChild(row);
    });
    if (plan.kind === 'ambiguous') {
      const note = document.createElement('p');
      note.className = 'meta';
      note.textContent = t().assumed;
      rows.appendChild(note);
    }
    el('result-card').classList.remove('hidden');
  }

  function show() {
    clearError();
    try {
      const when = readWhen();
      const zone = el('zone').value;
      const duration = Number(el('length').value);
      const plan = planOrExplain(when, zone);
      el('slots').classList.add('hidden');
      render(when, zone, duration, plan);
    } catch (problem) {
      showError(problem.message);
    }
  }

  function findTimes() {
    clearError();
    try {
      const when = readWhen();
      const zone = el('zone').value;
      const duration = Number(el('length').value);
      const plan = planOrExplain(when, zone);
      render(when, zone, duration, plan);
      const names = [zone].concat(ZONES.filter((name) => chosen.has(name) && name !== zone));
      if (names.length < 2) throw new Error(t().emptyOthers);
      const windows = names.map((name) => ({ zone: name, start: 9, end: 17, weekdaysOnly: true }));
      const slots = zoneTimes.findSlots({ year: when.year, month: when.month, day: when.day },
        windows, duration, { limit: 3 });
      const box = el('slots');
      box.textContent = '';
      box.classList.remove('hidden');
      if (!slots.length) {
        const none = document.createElement('p');
        none.className = 'warn';
        none.textContent = t().noSlots;
        box.appendChild(none);
        return;
      }
      const heading = document.createElement('p');
      heading.className = 'meta';
      heading.textContent = t().picked;
      box.appendChild(heading);
      slots.forEach((ms, index) => {
        const card = document.createElement('div');
        card.className = 'slot';
        const title = document.createElement('h3');
        title.textContent = t().slot + ' ' + (index + 1);
        card.appendChild(title);
        windows.forEach((window) => {
          const parts = zoneTimes.localParts(ms, window.zone);
          const line = document.createElement('div');
          const name = document.createElement('span');
          name.textContent = window.zone;
          const clock = document.createElement('span');
          clock.dir = 'ltr';
          // The date is part of the answer: two slots can read the same clock
          // and still be different days, which is exactly how a call gets missed.
          clock.textContent = parts.year + '-' + pad(parts.month) + '-' + pad(parts.day)
            + ' ' + pad(parts.hour) + ':' + pad(parts.minute);
          line.appendChild(name);
          line.appendChild(clock);
          card.appendChild(line);
        });
        box.appendChild(card);
      });
    } catch (problem) {
      showError(problem.message);
    }
  }

  function today() {
    const parts = zoneTimes.localParts(Date.now(), 'Africa/Cairo');
    el('date').value = parts.year + '-' + pad(parts.month) + '-' + pad(parts.day);
  }

  function example() {
    // The morning the clocks go forward in New York: 02:30 does not exist there,
    // and that local day is 23 hours long.
    el('date').value = '2026-03-08';
    el('time').value = '12:00';
    el('zone').value = 'America/New_York';
    chosen = new Set(['Africa/Cairo', 'Europe/London']);
    syncChips();
    show();
  }

  el('lang-button').addEventListener('click', () => setLang(lang === 'ar' ? 'en' : 'ar'));
  el('show').addEventListener('click', show);
  el('find').addEventListener('click', findTimes);
  el('example').addEventListener('click', example);
  fillZones();
  setLang('ar');
  today();
  show();
}());
