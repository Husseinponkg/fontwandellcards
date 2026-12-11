const form = document.getElementById('f');
const authWarning = document.getElementById('auth-warning');
const authError = document.getElementById('auth-error');
const card = document.getElementById('card');
const photoInput = form ? form.elements.couple_image : null;
const photoFigures = card ? card.querySelectorAll('[data-couple-photo]') : [];
const photoImages = card ? card.querySelectorAll('[data-couple-image]') : [];
const mapLocations = card ? card.querySelectorAll('[data-map-location]') : [];
const mapFrames = card ? card.querySelectorAll('[data-map-frame]') : [];
const mapLinks = card ? card.querySelectorAll('[data-map-link]') : [];
const photoPlaceholders = card ? card.querySelectorAll('[data-photo-placeholder]') : [];
let previewPhotoUrl;
let mapTimer;
let authToken = sessionStorage.getItem('fontsmartcards_token') || '';
const urlParams = new URLSearchParams(window.location.search);
if (!authToken) authToken = urlParams.get('token') || '';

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
    if (key === 'headline' && !v) v = 'You are invited';
    el.textContent = v;
    const row = el.closest('[data-row]');
    if (row) row.hidden = !v;
  });

  const theme = d.get('theme') || 'wine';
  card.className = 'invitation card bg-style-card theme-' + theme;
  const give = d.get('kind') === 'contribution';
  card.querySelectorAll('.give').forEach(section => { section.hidden = !give; });
  const onlyGive = form.querySelector('.only-give');
  if (onlyGive) onlyGive.hidden = !give;
  const hasPhoto = Array.from(photoImages || []).some(img => img.getAttribute('src'));
  card.classList.toggle('has-photo', hasPhoto);
  card.classList.toggle('no-photo', !hasPhoto);

  const vEl = form.elements.venue;
  const dEl = form.elements.date;
  const tEl = form.elements.title;
  if (vEl) vEl.required = !give;
  if (dEl) dEl.required = !give;
  if (tEl) tEl.required = true;

  const bg = d.get('bg_image') || '';
  if (bg) {
    card.classList.add('has-custom-bg');
    card.style.setProperty('--card-bg-image', `url("/cards/styles/${encodeURIComponent(bg)}")`);
  } else {
    card.classList.remove('has-custom-bg');
    card.style.removeProperty('--card-bg-image');
  }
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
      fig.style.backgroundImage = '';
    }
  });
  photoFigures.forEach(figure => { figure.hidden = false; figure.style.display = 'block'; });
  photoPlaceholders.forEach(el => { el.hidden = true; el.style.display = 'none'; });
  const bgLayer = card ? card.querySelector('[data-photo-bg]') : null;
  if (bgLayer) {
    bgLayer.hidden = false;
    bgLayer.style.display = 'block';
    bgLayer.style.backgroundImage = `url("${src}")`;
  }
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
      if (fig) { fig.hidden = false; fig.style.display = 'block'; hasSavedPhoto = true; }
    } else {
      image.removeAttribute('src');
      image.style.display = 'none';
      if (fig) { fig.hidden = true; fig.style.display = 'none'; }
    }
  });
  photoPlaceholders.forEach(el => { el.hidden = hasSavedPhoto; el.style.display = hasSavedPhoto ? 'none' : ''; });
  const bgLayer = card ? card.querySelector('[data-photo-bg]') : null;
  if (bgLayer) {
    if (hasSavedPhoto) {
      const saved = Array.from(photoImages).find(img => img.dataset.savedSrc);
      bgLayer.hidden = false;
      bgLayer.style.display = 'block';
      bgLayer.style.backgroundImage = saved ? `url("${saved.dataset.savedSrc}")` : '';
    } else {
      bgLayer.hidden = true;
      bgLayer.style.display = 'none';
      bgLayer.style.backgroundImage = '';
    }
  }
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
  if (event.source !== window.parent) return;
  if (event.data?.type === 'fontsmartcards:auth' && typeof event.data.token === 'string') {
    authToken = event.data.token;
    authWarning.hidden = true;
  }
});

if (form) form.addEventListener('submit', async event => {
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

if (form) form.addEventListener('input', event => {
  sync();
  if (event.target.name === 'venue' || event.target.name === 'address') {
    clearTimeout(mapTimer);
    mapTimer = setTimeout(syncMap, 400);
  }
});
if (photoInput && form) {
  photoInput.addEventListener('change', () => { syncPhoto(); });
  photoInput.addEventListener('input', () => { syncPhoto(); });
}
window.addEventListener('beforeunload', () => {
  if (previewPhotoUrl) URL.revokeObjectURL(previewPhotoUrl);
});
(form ? form.querySelectorAll('[required]') : []).forEach(i=>{ if(!i.dataset.wasRequired) i.dataset.wasRequired='1'; });
if (form && card) { try { sync(); } catch (e) { console.error('sync error', e); } }
if (form && card) { try { syncPhoto(); } catch (e) { console.error('syncPhoto error', e); } }
if (form && card) { try { syncMap(); } catch (e) { console.error('syncMap error', e); } }
