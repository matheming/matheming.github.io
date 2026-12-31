(() => {
  const brand = document.querySelector('.brand');
  if (!brand) return;

  const home = brand.querySelector('.brand-home');
  const trigger = brand.querySelector('.jw-trigger');
  const note = brand.querySelector('#jw-note');
  const people = [
    ['John Watson', 'F1', 'race'],
    ['Jonathan Wheatley', 'F1', 'race'],
    ['John Wishart', 'statistician', 'stats'],
    ['Jeffrey Wooldridge', 'econometrician', 'econ'],
    ['Jackson Wang', 'singer', 'music']
  ];
  let remaining = [];
  let last;

  function showNext() {
    if (!remaining.length) remaining = people.slice();
    // Draw without replacement, including across the end of each round.
    const choices = remaining.filter(person => person !== last);
    last = choices[Math.floor(Math.random() * choices.length)];
    remaining.splice(remaining.indexOf(last), 1);
    const [name, field, icon] = last;
    note.querySelector('.jw-person span').textContent = name;
    note.querySelector('small').textContent = '(' + field + ')';
    for (const symbol of note.querySelectorAll('svg > *')) {
      symbol.style.display = symbol.id === 'jw-' + icon ? '' : 'none';
    }
    note.hidden = false;
    trigger.setAttribute('aria-expanded', 'true');
  }

  function hide() {
    note.hidden = true;
    trigger.setAttribute('aria-expanded', 'false');
  }

  brand.classList.add('jw-ready');
  home.setAttribute('aria-describedby', note.id);
  trigger.setAttribute('aria-describedby', note.id);
  brand.addEventListener('pointerenter', event => {
    if (event.pointerType === 'mouse' && note.hidden) showNext();
  });
  brand.addEventListener('pointerleave', event => {
    if (event.pointerType === 'mouse') hide();
  });
  home.addEventListener('focus', () => {
    if (home.matches(':focus-visible') && note.hidden) showNext();
  });
  trigger.addEventListener('click', showNext);
  brand.addEventListener('focusout', event => {
    if (!brand.contains(event.relatedTarget)) hide();
  });
  document.addEventListener('pointerdown', event => {
    if (!note.hidden && !brand.contains(event.target)) hide();
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') hide();
  });
})();
