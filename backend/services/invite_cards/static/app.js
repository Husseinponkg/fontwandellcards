const form = document.getElementById('f');
const authWarning = document.getElementById('auth-warning');
const authError = document.getElementById('auth-error');
const card = document.getElementById('card');
const photoInput = form.elements.couple_image;
const photoFigures = card.querySelectorAll('[data-couple-photo]');
const photoImages = card.querySelectorAll('[data-couple-image]');
const mapLocations = card.querySelectorAll('[data-map-location]');
const mapFrames = card.querySelectorAll('[data-map-frame]');
const mapLinks = card.querySelectorAll('[data-map-link]');
const sendoffLayout = card.querySelector('.sendoff-layout');
const standardLayout = card.querySelector('.standard-layout');
const photoPlaceholders = card.querySelectorAll('[data-photo-placeholder]');
let previewPhotoUrl;
let mapTimer;
let authToken = sessionStorage.getItem('fontsmartcards_token') || '';

const fmt = v => {
  if (!v) return '';
  const d = new Date(v + 'T00:00');
  return isNaN(d) ? v : d.toLocaleDateString('en-GB',
    { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
};

function sync() {
  const d = new FormData(form);
  card.querySelectorAll('[data-f]').forEach(el => {
    const key = el.dataset.f;
    let v = d.get(key) || '';
    if (key === 'date' || key === 'deadline') v = fmt(v);
    if (key === 'title' && !v) v = 'Your event title';
    if (key === 'headline' && d.get('theme') !== 'sendoff' && v === 'Umekaribishwa') v = 'You are invited to';
    if (key === 'headline' && d.get('theme') === 'sendoff' && (v === 'You are invited to' || v === 'Umekaribishwa')) v = 'Send-off invitation';
    el.textContent = v;
    const row = el.closest('[data-row]');
    if (row) row.hidden = !v;
  });
  const contacts = card.querySelector('.sendoff-rsvp span');
  if (contacts) {
    contacts.textContent = (d.get('rsvp') || '').split(/[;,\n]+/).map(value => value.trim()).filter(Boolean).join('\n');
  }
  const theme = d.get('theme');
  card.className = 'card theme-' + theme;
  const sendoff = theme === 'sendoff';
  sendoffLayout.hidden = !sendoff;
  const specialThemes = ['poster','elegant','floral','sendoff2','sendoff3','sendoff-4'];
  standardLayout.hidden = sendoff || specialThemes.includes(theme);
  ['poster','elegant','floral','sendoff2','sendoff3'].forEach(name => {
    const el = card.querySelector('.' + name + '-layout');
    if (el) el.hidden = theme !== name;
  });
  const s4 = card.querySelector('.sendoff4-layout');
  if (s4) s4.hidden = theme !== 'sendoff-4';
  const give = d.get('kind') === 'contribution';
  card.querySelectorAll('.give').forEach(section => { section.hidden = !give; });
  form.querySelector('.only-give').hidden = !give;
  const sendoff4 = theme === 'sendoff-4';
  const eventFields = form.querySelector('#event-fields');
  if (eventFields) {
    eventFields.querySelectorAll('[data-field]').forEach(el => {
      const key = el.dataset.field;
      const show = sendoff4 ? key === 'image' : true;
      el.hidden = !show;
      el.querySelectorAll('input,textarea,select').forEach(input => {
        if (input.name === 'couple_image') return;
        if (show) {
          if (input.dataset.wasRequired === '1') input.required = true;
        } else {
          if (input.required) input.dataset.wasRequired = '1';
          input.required = false;
        }
      });
    });
  }
  const vEl = form.elements.venue;
  const dEl = form.elements.date;
  const tEl = form.elements.title;
  if (vEl) vEl.required = !give && !sendoff4;
  if (dEl) dEl.required = !give && !sendoff4;
  if (tEl) tEl.required = !sendoff4;
  const countdowns = card.querySelectorAll('[data-event-countdown]');
  countdowns.forEach(countdown => {
    countdown.dataset.date = d.get('date') || '';
    countdown.dataset.time = d.get('time') || '';
    if (typeof window.refreshCardCountdowns === 'function') window.refreshCardCountdowns(countdown);
  });
}

function applyPhotoPreview(src) {
  photoImages.forEach(image => {
    const fig = image.closest('[data-couple-photo]');
    image.onload = () => {
      image.style.display = 'block';
      image.style.visibility = 'visible';
      image.style.opacity = '1';
      if (fig) { fig.hidden = false; fig.style.display = 'block'; }
    };
    image.removeAttribute('hidden');
    image.src = src;
    image.style.display = 'block';
    image.style.visibility = 'visible';
    image.style.opacity = '1';
    if (fig) {
      fig.hidden = false;
      fig.style.display = 'block';
      fig.style.backgroundImage = `url("${src}")`;
      fig.style.backgroundSize = 'cover';
      fig.style.backgroundPosition = 'center top';
    }
  });
  photoFigures.forEach(figure => { figure.hidden = false; figure.style.display = 'block'; });
  photoPlaceholders.forEach(el => { el.hidden = true; el.style.display = 'none'; });
  document.querySelectorAll('.sendoff4-photo-side-full').forEach(el => {
    el.style.backgroundImage = `url("${src}")`;
    el.style.backgroundSize = 'cover';
    el.style.backgroundPosition = 'center top';
  });
}

function clearPhotoPreview() {
  let hasSavedPhoto = false;
  photoImages.forEach((image) => {
    const fig = image.closest('[data-couple-photo]');
    if (image.dataset.savedSrc) {
      image.src = image.dataset.savedSrc;
      image.style.display = 'block';
      image.style.visibility = 'visible';
      image.style.opacity = '1';
      if (fig) { fig.hidden = false; fig.style.display = 'block'; fig.style.backgroundImage = ''; hasSavedPhoto = true; }
    } else {
      image.removeAttribute('src');
      image.style.display = 'none';
      if (fig) { fig.hidden = true; fig.style.display = 'none'; fig.style.backgroundImage = ''; }
    }
  });
  photoPlaceholders.forEach(el => { el.hidden = hasSavedPhoto; el.style.display = hasSavedPhoto ? 'none' : ''; });
  document.querySelectorAll('.sendoff4-photo-side-full').forEach(el => { if (!hasSavedPhoto) el.style.backgroundImage = ''; });
}

function syncPhoto() {
  const file = photoInput && photoInput.files && photoInput.files[0];
  if (file) {
    const reader = new FileReader();
    reader.onload = e => { applyPhotoPreview(e.target.result); };
    reader.readAsDataURL(file);
  } else {
    clearPhotoPreview();
  }
}

function syncMap() {
  const query = [form.elements.venue.value, form.elements.address.value]
    .map(value => value.trim())
    .filter(Boolean)
    .join(', ');

  if (!query) {
    mapLocations.forEach(location => { location.hidden = true; });
    mapFrames.forEach(frame => { frame.removeAttribute('src'); });
    mapLinks.forEach(link => {
      link.removeAttribute('href');
      link.hidden = true;
    });
    return;
  }

  const encoded = encodeURIComponent(query);
  mapLocations.forEach(location => { location.hidden = false; });
  mapFrames.forEach(frame => {
    frame.title = `Map to ${query}`;
    frame.src = `https://maps.google.com/maps?q=${encoded}&output=embed`;
  });
  mapLinks.forEach(link => {
    link.href = `https://www.google.com/maps/search/?api=1&query=${encoded}`;
    link.hidden = false;
  });
}

window.addEventListener('message', event => {
  if (event.source !== window.parent || event.origin !== window.location.origin) return;
  if (event.data?.type === 'fontsmartcards:auth' && typeof event.data.token === 'string') {
    authToken = event.data.token;
    authWarning.hidden = true;
  }
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (!authToken) {
    authWarning.textContent = 'You are not signed in through a tenant dashboard. This card will not appear in tenant RSVP reports.';
    authWarning.hidden = false;
  } else {
    authWarning.hidden = true;
  }

  authError.hidden = true;
  const submitButton = form.querySelector('button[type="submit"]');
  submitButton.disabled = true;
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

    const body = await response.text();
    let message = body;
    try {
      const payload = JSON.parse(body);
      message = payload.detail || body;
    } catch {
      message = body || `Card creation failed (${response.status}).`;
    }
    throw new Error(message);
  } catch (error) {
    authError.textContent = error.message || 'Card creation failed. Please try again.';
    authError.hidden = false;
  } finally {
    submitButton.disabled = false;
  }
});

form.addEventListener('input', event => {
  sync();
  if (event.target.name === 'venue' || event.target.name === 'address') {
    clearTimeout(mapTimer);
    mapTimer = setTimeout(syncMap, 400);
  }
});
if (photoInput) {
  photoInput.addEventListener('change', () => { syncPhoto(); });
  photoInput.addEventListener('input', () => { syncPhoto(); });
}
window.addEventListener('beforeunload', () => {
  if (previewPhotoUrl) URL.revokeObjectURL(previewPhotoUrl);
});
form.querySelectorAll('[required]').forEach(i=>{ if(!i.dataset.wasRequired) i.dataset.wasRequired='1'; });
try { sync(); } catch (e) { console.error('sync error', e); }
try { syncPhoto(); } catch (e) { console.error('syncPhoto error', e); }
try { syncMap(); } catch (e) { console.error('syncMap error', e); }
