const form = document.getElementById('f');
const card = document.getElementById('card');
const photoInput = form.elements.couple_image;
const photoFigure = card.querySelector('[data-couple-photo]');
const photoImage = card.querySelector('[data-couple-image]');
const mapLocation = card.querySelector('[data-map-location]');
const mapFrame = card.querySelector('[data-map-frame]');
const mapLink = card.querySelector('[data-map-link]');
let previewPhotoUrl;
let mapTimer;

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
    el.textContent = v;
    const row = el.closest('[data-row]');
    if (row) row.hidden = !v;
  });
  card.className = 'card theme-' + d.get('theme');
  const give = d.get('kind') === 'contribution';
  card.querySelector('.give').hidden = !give;
  form.querySelector('.only-give').hidden = !give;
  form.elements.venue.required = !give;
  form.elements.date.required = !give;
  const countdown = card.querySelector('[data-event-countdown]');
  countdown.dataset.date = d.get('date') || '';
  countdown.dataset.time = d.get('time') || '';
  window.refreshCardCountdowns(countdown);
}

function syncPhoto() {
  if (previewPhotoUrl) {
    URL.revokeObjectURL(previewPhotoUrl);
    previewPhotoUrl = undefined;
  }
  const file = photoInput.files[0];
  if (file) {
    previewPhotoUrl = URL.createObjectURL(file);
    photoImage.src = previewPhotoUrl;
    photoFigure.hidden = false;
  } else if (photoImage.dataset.savedSrc) {
    photoImage.src = photoImage.dataset.savedSrc;
    photoFigure.hidden = false;
  } else {
    photoImage.removeAttribute('src');
    photoFigure.hidden = true;
  }
}

function syncMap() {
  const query = [form.elements.venue.value, form.elements.address.value]
    .map(value => value.trim())
    .filter(Boolean)
    .join(', ');

  mapLocation.hidden = !query;
  if (!query) {
    mapFrame.removeAttribute('src');
    mapLink.removeAttribute('href');
    mapLink.hidden = true;
    return;
  }

  const encoded = encodeURIComponent(query);
  mapFrame.title = `Map to ${query}`;
  mapFrame.src = `https://maps.google.com/maps?q=${encoded}&output=embed`;
  mapLink.href = `https://www.google.com/maps/search/?api=1&query=${encoded}`;
  mapLink.hidden = false;
}

form.addEventListener('input', event => {
  sync();
  if (event.target.name === 'venue' || event.target.name === 'address') {
    clearTimeout(mapTimer);
    mapTimer = setTimeout(syncMap, 400);
  }
});
photoInput.addEventListener('change', syncPhoto);
window.addEventListener('beforeunload', () => {
  if (previewPhotoUrl) URL.revokeObjectURL(previewPhotoUrl);
});
sync();
syncMap();
