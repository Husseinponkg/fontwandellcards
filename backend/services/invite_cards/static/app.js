const form = document.getElementById('f');
const card = document.getElementById('card');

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
}
form.addEventListener('input', sync);
sync();
