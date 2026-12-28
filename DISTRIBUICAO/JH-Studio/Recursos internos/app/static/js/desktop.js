(() => {
  const splash = document.querySelector('.jh-launch');
  if (splash) {
    const skip = () => {
      splash.remove();
      document.removeEventListener('keydown', onKey);
      document.querySelector('.jh-find')?.focus({preventScroll:true});
    };
    const onKey = e => {
      if (['Escape','Enter',' '].includes(e.key)) { e.preventDefault(); skip(); }
    };
    const url = new URL(location.href);
    url.searchParams.delete('abertura');
    history.replaceState(history.state,'',url);
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) splash.remove();
    else {
      splash.addEventListener('click', skip);
      document.addEventListener('keydown',onKey);
      splash.addEventListener('animationend', e => { if (e.animationName==='jh-away') skip(); });
      setTimeout(() => { if (splash.isConnected) skip(); },2400);
    }
  }
  const open = document.querySelector('.jh-find');
  const dialog = document.querySelector('.jh-go');
  const query = dialog.querySelector('input');
  const results = dialog.querySelector('section');
  const norm = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
  function draw() {
    results.replaceChildren();
    const term = norm(query.value);
    for (const item of document.querySelectorAll('.sidebar .nav-link,.sidebar .nav-item')) {
      const label = item.querySelector('.nav-icon + span')?.textContent || item.textContent.trim();
      if (!norm(label).includes(term)) continue;
      const button = document.createElement('button');
      button.type='button';
      button.textContent=label;
      button.addEventListener('click', () => {
        dialog.close();
        const target = item.dataset.section ? document.querySelector('.nav-item[data-section="'+item.dataset.section+'"]') : item;
        target?.click();
      });
      results.append(button);
    }
    if (!results.childElementCount) results.textContent='Nenhuma seção encontrada.';
  }
  function show() {
    if (document.querySelector('dialog[open], [role="dialog"]:not([hidden])')?.getClientRects().length) return;
    query.value=''; draw(); dialog.showModal(); query.focus();
  }
  open.addEventListener('click', show);
  dialog.querySelector('header button').addEventListener('click', () => dialog.close());
  query.addEventListener('input', draw);
  dialog.addEventListener('keydown', e => {
    const list = [query, ...results.querySelectorAll('button')];
    const i = list.indexOf(e.target);
    if (e.key==='Enter' && e.target===query) { e.preventDefault(); list[1]?.click(); }
    if (e.key==='ArrowDown'||e.key==='ArrowUp') {
      e.preventDefault();
      list[(i+(e.key==='ArrowDown'?1:-1)+list.length)%list.length].focus();
    }
  });
  document.addEventListener('keydown', e => {
    if (e.ctrlKey && e.key.toLowerCase()==='k') { e.preventDefault(); show(); }
  });
})();
