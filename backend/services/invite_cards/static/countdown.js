(() => {
  const dayMilliseconds = 86_400_000;
  const formatters = new Map();
  const pad = value => String(value).padStart(2, '0');

  function dateParts(date) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
    if (!match) return null;

    const parts = match.slice(1).map(Number);
    const check = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    if (check.getUTCFullYear() !== parts[0] || check.getUTCMonth() !== parts[1] - 1 ||
        check.getUTCDate() !== parts[2]) return null;
    return parts;
  }

  function timeParts(time) {
    const trimmed = time.trim();
    if (!trimmed) return null;

    const swahili = /^(?:saa\s*)?(1[0-2]|[1-9])(?::([0-5]\d))?\s*,?\s*(alfajiri|asubuhi|mchana|jioni|usiku)$/i.exec(trimmed);
    if (swahili) {
      const localHour = Number(swahili[1]);
      const period = swahili[3].toLowerCase();
      const isAfternoon = period === 'mchana' || period === 'jioni' ||
        (period === 'usiku' && localHour < 6);
      const hour = (localHour + 6) % 12 + (isAfternoon ? 12 : 0);
      return [hour, Number(swahili[2] || 0), 0];
    }

    const twelveHour = /^(\d{1,2})(?::([0-5]\d))?\s*(AM|PM)$/i.exec(trimmed);
    if (twelveHour) {
      let hours = Number(twelveHour[1]);
      if (hours < 1 || hours > 12) return null;
      hours = (hours % 12) + (twelveHour[3].toUpperCase() === 'PM' ? 12 : 0);
      return [hours, Number(twelveHour[2] || 0), 0];
    }

    const twentyFourHour = /^([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$/.exec(trimmed);
    if (!twentyFourHour) return null;
    return [Number(twentyFourHour[1]), Number(twentyFourHour[2]), Number(twentyFourHour[3] || 0)];
  }

  function getFormatter(timeZone) {
    if (!formatters.has(timeZone)) {
      formatters.set(timeZone, new Intl.DateTimeFormat('en-US', {
        timeZone,
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hourCycle: 'h23',
      }));
    }
    return formatters.get(timeZone);
  }

  function partsAt(instant, timeZone) {
    return Object.fromEntries(getFormatter(timeZone).formatToParts(instant)
      .filter(part => part.type !== 'literal')
      .map(part => [part.type, Number(part.value)]));
  }

  function zonedInstant(date, time, timeZone) {
    const wallClock = Date.UTC(date[0], date[1] - 1, date[2], time[0], time[1], time[2]);
    let instant = wallClock;
    for (let attempt = 0; attempt < 3; attempt += 1) {
      const local = partsAt(new Date(instant), timeZone);
      const representedAsUtc = Date.UTC(
        local.year, local.month - 1, local.day, local.hour, local.minute, local.second,
      );
      instant = wallClock - (representedAsUtc - instant);
    }
    return new Date(instant);
  }

  function writeUnits(element, days, hours, minutes, seconds) {
    element.querySelector('[data-count-days]').textContent = String(days).padStart(2, '0');
    element.querySelector('[data-count-hours]').textContent = pad(hours);
    element.querySelector('[data-count-minutes]').textContent = pad(minutes);
    element.querySelector('[data-count-seconds]').textContent = pad(seconds);
  }

  function renderCountdown(element, now = new Date()) {
    const date = dateParts(element.dataset.date || '');
    if (!date) {
      element.hidden = true;
      return;
    }
    element.hidden = false;

    const timeValue = element.dataset.time || '';
    const time = timeParts(timeValue);
    const timeZone = element.dataset.timezone || 'Africa/Dar_es_Salaam';
    const message = element.querySelector('[data-countdown-message]');
    const swahili = element.dataset.language === 'sw';

    if (!time) {
      const currentDate = partsAt(now, timeZone);
      const currentDay = Date.UTC(currentDate.year, currentDate.month - 1, currentDate.day);
      const eventDay = Date.UTC(date[0], date[1] - 1, date[2]);
      const daysRemaining = Math.round((eventDay - currentDay) / dayMilliseconds);
      writeUnits(element, Math.max(daysRemaining, 0), 0, 0, 0);

      if (daysRemaining < 0) {
        message.textContent = swahili ? 'Siku ya sherehe imepita.' : 'This celebration date has passed.';
      } else if (daysRemaining === 0) {
        message.textContent = timeValue.trim()
          ? (swahili ? 'Weka muda sahihi wa tukio.' : 'Enter a time such as 4:00 PM for an exact countdown.')
          : (swahili ? 'Ni siku ya sherehe!' : "It's celebration day!");
      } else {
        message.textContent = timeValue.trim()
          ? (swahili ? 'Weka muda sahihi, mfano Saa 12:00 jioni.' : 'Enter a valid time such as 4:00 PM for an exact countdown.')
          : (swahili ? 'Weka muda wa tukio ili kuona saa na dakika zilizosalia.' : 'Add an event time to see the hours and minutes remaining.');
      }
      return;
    }

    const target = zonedInstant(date, time, timeZone);
    const remaining = target.getTime() - now.getTime();
    if (remaining <= 0) {
      writeUnits(element, 0, 0, 0, 0);
      message.textContent = swahili ? 'Sherehe imeanza.' : 'The celebration has begun.';
      return;
    }

    const totalSeconds = Math.floor(remaining / 1000);
    const days = Math.floor(totalSeconds / 86_400);
    const hours = Math.floor((totalSeconds % 86_400) / 3_600);
    const minutes = Math.floor((totalSeconds % 3_600) / 60);
    const seconds = totalSeconds % 60;
    writeUnits(element, days, hours, minutes, seconds);
    message.textContent = swahili ? 'Muda uliosalia hadi sherehe.' : 'Time remaining until the celebration.';
  }

  function refreshCountdowns(root = document) {
    if (root.nodeType === 1 && root.matches('[data-event-countdown]')) renderCountdown(root);
    root.querySelectorAll('[data-event-countdown]').forEach(element => renderCountdown(element));
  }

  window.refreshCardCountdowns = refreshCountdowns;
  refreshCountdowns();
  window.setInterval(() => refreshCountdowns(), 1000);
})();
