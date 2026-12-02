const envelopeStage = document.getElementById('envelopeStage');
const invitationContent = document.getElementById('invitationContent');
const openInvitation = document.getElementById('openInvitation');
const puzzleIntro = document.getElementById('puzzleIntro');
const photoPuzzle = document.getElementById('photoPuzzle');

if (envelopeStage && invitationContent && openInvitation) {
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hasPuzzle = Boolean(puzzleIntro && photoPuzzle);
  const puzzleBoard = document.getElementById('puzzleBoard');
  const puzzleStatus = document.getElementById('puzzleStatus');
  const continueButton = document.getElementById('continueInvitation');
  const imageUrl = photoPuzzle?.dataset.imageUrl;
  const solvedBoard = [1, 2, 3, 4, 5, 6, 7, 8, 0];
  let board = solvedBoard.slice();
  let moves = 0;

  if (hasPuzzle && imageUrl) {
    const puzzleImage = new Image();
    puzzleImage.addEventListener('load', () => {
      puzzleBoard.style.setProperty('--puzzle-ratio', `${puzzleImage.naturalWidth} / ${puzzleImage.naturalHeight}`);
    });
    puzzleImage.src = imageUrl;
  }

  envelopeStage.hidden = false;
  invitationContent.hidden = true;

  function showInvitation() {
    envelopeStage.hidden = true;
    if (puzzleIntro) puzzleIntro.hidden = true;
    if (photoPuzzle) photoPuzzle.hidden = true;
    invitationContent.hidden = false;
    invitationContent.classList.remove('experience-arrive');
    requestAnimationFrame(() => invitationContent.classList.add('experience-arrive'));
    const heading = invitationContent.querySelector('.title');
    heading?.setAttribute('tabindex', '-1');
    heading?.focus({ preventScroll: true });
    invitationContent.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'start' });
  }

  function adjacentIndexes(index) {
    const row = Math.floor(index / 3);
    const column = index % 3;
    return [index - 3, index + 3, index - 1, index + 1].filter(next => {
      if (next < 0 || next >= 9) return false;
      return Math.abs(Math.floor(next / 3) - row) + Math.abs((next % 3) - column) === 1;
    });
  }

  function isSolved() {
    return board.every((tile, index) => tile === solvedBoard[index]);
  }

  function renderBoard() {
    puzzleBoard.replaceChildren();
    board.forEach((value, index) => {
      const tile = document.createElement('button');
      tile.type = 'button';
      tile.className = 'puzzle-tile';

      if (value === 0) {
        tile.classList.add('is-empty');
        tile.disabled = true;
        tile.setAttribute('aria-label', 'Empty space');
      } else {
        const sourceIndex = value - 1;
        const blankIndex = board.indexOf(0);
        const canMove = adjacentIndexes(blankIndex).includes(index);
        tile.classList.toggle('can-move', canMove);
        tile.style.backgroundImage = `url("${imageUrl}")`;
        tile.style.backgroundPosition = `${(sourceIndex % 3) * 50}% ${Math.floor(sourceIndex / 3) * 50}%`;
        tile.setAttribute('aria-label', `Photo tile ${value}${canMove ? ', move to empty space' : ''}`);
        tile.addEventListener('click', () => moveTile(index));
      }

      puzzleBoard.append(tile);
    });
  }

  function moveTile(index) {
    const blankIndex = board.indexOf(0);
    if (!adjacentIndexes(blankIndex).includes(index)) return;

    [board[index], board[blankIndex]] = [board[blankIndex], board[index]];
    moves += 1;
    renderBoard();

    if (isSolved()) {
      puzzleStatus.textContent = `Beautifully done! You restored the photo in ${moves} moves.`;
      continueButton.hidden = false;
      puzzleBoard.classList.add('is-solved');
      continueButton.focus();
    } else {
      puzzleStatus.textContent = `${moves} ${moves === 1 ? 'move' : 'moves'}. Keep going, or skip to the invitation.`;
    }
  }

  function shuffleBoard() {
    do {
      board = solvedBoard.slice();
      let blankIndex = board.indexOf(0);
      let previousIndex = -1;

      for (let step = 0; step < 80; step += 1) {
        const options = adjacentIndexes(blankIndex).filter(index => index !== previousIndex);
        const nextIndex = options[Math.floor(Math.random() * options.length)];
        [board[blankIndex], board[nextIndex]] = [board[nextIndex], board[blankIndex]];
        previousIndex = blankIndex;
        blankIndex = nextIndex;
      }
    } while (isSolved());

    moves = 0;
    continueButton.hidden = true;
    puzzleBoard.classList.remove('is-solved');
    puzzleStatus.textContent = 'Photo shuffled. Tap a neighboring tile to begin.';
    renderBoard();
  }

  openInvitation.addEventListener('click', () => {
    openInvitation.disabled = true;
    envelopeStage.classList.add('is-opening');
    window.setTimeout(() => {
      envelopeStage.hidden = true;
      if (hasPuzzle) {
        puzzleIntro.hidden = false;
        puzzleIntro.querySelector('h1').focus();
      } else {
        showInvitation();
      }
    }, reducedMotion ? 0 : 850);
  });

  if (hasPuzzle) {
    document.getElementById('startPuzzle').addEventListener('click', () => {
      puzzleIntro.hidden = true;
      photoPuzzle.hidden = false;
      shuffleBoard();
      puzzleBoard.querySelector('button:not(:disabled)')?.focus();
    });
    document.getElementById('shufflePuzzle').addEventListener('click', shuffleBoard);
    document.getElementById('skipPuzzleIntro').addEventListener('click', showInvitation);
    document.getElementById('skipPuzzle').addEventListener('click', showInvitation);
    continueButton.addEventListener('click', showInvitation);
  }
}
