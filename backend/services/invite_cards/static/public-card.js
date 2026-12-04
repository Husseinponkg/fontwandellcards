const envelopeStage = document.getElementById('envelopeStage');
const invitationContent = document.getElementById('invitationContent');
const openInvitation = document.getElementById('openInvitation');

if (envelopeStage && invitationContent && openInvitation) {
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  envelopeStage.hidden = false;
  invitationContent.hidden = true;

  function showInvitation() {
    envelopeStage.hidden = true;
    invitationContent.hidden = false;
    invitationContent.classList.remove('experience-arrive');
    requestAnimationFrame(() => invitationContent.classList.add('experience-arrive'));
    const heading = invitationContent.querySelector('.title');
    heading?.setAttribute('tabindex', '-1');
    heading?.focus({ preventScroll: true });
    invitationContent.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
  }

  openInvitation.addEventListener('click', () => {
    openInvitation.disabled = true;
    envelopeStage.classList.add('is-opening');
    window.setTimeout(showInvitation, reducedMotion ? 0 : 850);
  });
}
