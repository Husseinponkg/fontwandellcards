const form = document.getElementById('f');
const card = document.getElementById('card');
const photoInput = form.elements.couple_image;
const photoFigures = card.querySelectorAll('[data-couple-photo]');
const photoImages = card.querySelectorAll('[data-couple-image]');
const mapLocations = card.querySelectorAll('[data-map-location]');
const mapFrames = card.querySelectorAll('[data-map-frame]');
const mapLinks = card.querySelectorAll('[data-map-link]');
const sendoffLayout = card.querySelector('.sendoff-layout');
const standardLayout = card.querySelector('.standard-layout');
const sendoffPhotoHint = card.querySelector('.sendoff-photo-hint');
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
    if (key === 'headline' && d.get('theme') === 'sendoff' && v === 'You are invited to') v = 'Mwaliko wa';
    el.textContent = v;
    const row = el.closest('[data-row]');
    if (row) row.hidden = !v;
  });
  const contacts = card.querySelector('.sendoff-rsvp span');
  if (contacts) {
    contacts.textContent = (d.get('rsvp') || '').split(/[;,\n]+/).map(value => value.trim()).filter(Boolean).join('\n');
  }
  card.className = 'card theme-' + d.get('theme');
  const sendoff = d.get('theme') === 'sendoff';
  sendoffLayout.hidden = !sendoff;
  standardLayout.hidden = sendoff;
  const give = d.get('kind') === 'contribution';
  card.querySelectorAll('.give').forEach(section => { section.hidden = !give; });
  form.querySelector('.only-give').hidden = !give;
  form.elements.venue.required = !give;
  form.elements.date.required = !give;
  card.querySelectorAll('[data-event-countdown]').forEach(countdown => {
    countdown.dataset.date = d.get('date') || '';
    countdown.dataset.time = d.get('time') || '';
    window.refreshCardCountdowns(countdown);
  });
}

function syncPhoto() {
  if (previewPhotoUrl) {
    URL.revokeObjectURL(previewPhotoUrl);
    previewPhotoUrl = undefined;
  }
  const file = photoInput.files[0];
  if (file) {
    previewPhotoUrl = URL.createObjectURL(file);
    photoImages.forEach(image => { image.src = previewPhotoUrl; });
    photoFigures.forEach(figure => { figure.hidden = false; });
    if (sendoffPhotoHint) sendoffPhotoHint.hidden = true;
  } else {
    let hasSavedPhoto = false;
    photoImages.forEach((image, index) => {
      if (image.dataset.savedSrc) {
        image.src = image.dataset.savedSrc;
        photoFigures[index].hidden = false;
        hasSavedPhoto = true;
      } else {
        image.removeAttribute('src');
        photoFigures[index].hidden = true;
      }
    });
    if (sendoffPhotoHint) sendoffPhotoHint.hidden = hasSavedPhoto;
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
