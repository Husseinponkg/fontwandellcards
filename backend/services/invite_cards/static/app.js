const form = document.getElementById('f');
const card = document.getElementById('card');
const authWarning = document.getElementById('auth-warning');
const authError = document.getElementById('auth-error');
let authToken = sessionStorage.getItem('fontsmartcards_token') || '';
const params = new URLSearchParams(window.location.search);
if (!authToken) authToken = params.get('token') || '';
let mapTimer;

function formatDate(value) {
  if (!value) return '';
  const date = new Date(value + 'T00:00');
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' });
}

function syncMap(data) {
  const query = [data.get('venue'), data.get('address')].map(v => (v || '').trim()).filter(Boolean).join(', ');
  card.querySelectorAll('[data-map-location]').forEach(section => {
    section.hidden = !query;
  });
  card.querySelectorAll('[data-map-frame]').forEach(frame => {
    if (query) frame.src = `https://maps.google.com/maps?q=${encodeURIComponent(query)}&output=embed`;
    else frame.removeAttribute('src');
  });
  card.querySelectorAll('[data-map-link]').forEach(link => {
    if (query) {
      link.href = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
      link.hidden = false;
    } else {
      link.hidden = true;
      link.removeAttribute('href');
    }
  });
}

function syncCard() {
  if (!form || !card) return;
  const data = new FormData(form);
  card.querySelectorAll('[data-f]').forEach(element => {
    const key = element.dataset.f;
    let value = data.get(key) || '';
    if (key === 'date' || key === 'deadline') value = formatDate(value);
    if (key === 'title' && !value) value = 'Your celebration';
    if (key === 'headline' && !value) value = 'You are invited';
    if (key === 'message_footer' && !value) value = '';
    element.textContent = value;
    const row = element.closest('[data-row]');
    if (row) row.hidden = !value;
  });

  const kind = data.get('kind') || 'invitation';
  const contribution = card.querySelector('.modern-contribution');
  if (contribution) contribution.hidden = kind !== 'contribution';
  const contributionFields = form.querySelector('.contribution-fields');
  if (contributionFields) contributionFields.hidden = kind !== 'contribution';

  const palette = data.get('theme') || 'ivory';
  card.className = card.className
    .replace(/\bpalette-[^\s]+\b/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  card.classList.add(`palette-${palette}`);

  const frame = data.get('bg_image') || '';
  if (frame) {
    card.classList.add('has-frame');
    card.style.setProperty('--frame-image', `url("/cards/styles/${encodeURIComponent(frame)}")`);
  } else {
    card.classList.remove('has-frame');
    card.style.removeProperty('--frame-image');
  }

  const venue = form.elements.venue;
  const date = form.elements.date;
  if (venue) venue.required = kind !== 'contribution';
  if (date) date.required = kind !== 'contribution';

  const countdown = card.querySelector('[data-event-countdown]');
  if (countdown) {
    countdown.dataset.date = data.get('date') || '';
    countdown.dataset.time = data.get('time') || '';
    countdown.hidden = !data.get('date');
    if (window.refreshCardCountdowns) window.refreshCardCountdowns(countdown);
  }

  syncMap(data);
}

function previewPhoto(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = event => {
    card.querySelectorAll('[data-couple-image]').forEach(image => {
      image.hidden = false;
      image.removeAttribute('hidden');
      image.src = event.target.result;
      image.style.display = 'block';
    });
    card.querySelectorAll('[data-photo-placeholder]').forEach(element => {
      element.hidden = true;
    });
  };
  reader.readAsDataURL(file);
}

if (form) {
  form.addEventListener('input', event => {
    syncCard();
    if (event.target.name === 'venue' || event.target.name === 'address') {
      clearTimeout(mapTimer);
      mapTimer = setTimeout(syncCard, 350);
    }
  });

  form.addEventListener('change', event => {
    if (event.target.name === 'couple_image') previewPhoto(event.target.files[0]);
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    authWarning.hidden = Boolean(authToken);
    if (!authToken) {
      authWarning.textContent = 'You are not signed in through a tenant dashboard. The card will not appear in tenant RSVP reports.';
    }

    authError.hidden = true;
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
      });
      if (response.redirected) {
        window.location.assign(response.url);
        return;
      }
      const contentType = response.headers.get('content-type') || '';
      if (contentType.includes('text/html')) {
        document.open();
        document.write(await response.text());
        document.close();
        return;
      }
      if (response.ok) {
        window.location.assign(response.url);
        return;
      }
      const body = await response.text();
      let message = body;
      try { message = JSON.parse(body).detail || body; } catch {}
      throw new Error(message || `Card creation failed (${response.status}).`);
    } catch (error) {
      authError.textContent = error.message || 'Card creation failed.';
      authError.hidden = false;
    } finally {
      button.disabled = false;
    }
  });

  syncCard();
}
