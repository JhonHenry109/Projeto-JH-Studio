(() => {
  const motionOK=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches &&
    !['economy','reduced'].includes(document.documentElement.dataset.motion);
  // O marcador de destino parte da posição anterior, sem bloquear a navegação.
  const selected=document.querySelector('.sidebar .nav-link.active');
  try {
    const prior=sessionStorage.getItem('jh-nav-y');
    sessionStorage.removeItem('jh-nav-y');
    if (selected && prior!==null && motionOK() && innerWidth>960 && selected.animate) {
      const dy=Number(prior)-selected.getBoundingClientRect().top;
      if (Number.isFinite(dy) && Math.abs(dy)<640 && dy) {
        selected.animate([{transform:'translateY('+dy+'px)'},{transform:'translateY(0)'}],
          {pseudoElement:'::before',duration:265,easing:'cubic-bezier(.18,.75,.28,1)'});
      }
    }
    document.querySelector('.sidebar')?.addEventListener('click',event=>{
      if (event.target.closest('a') && selected && motionOK()) {
        try {sessionStorage.setItem('jh-nav-y',String(selected.getBoundingClientRect().top));} catch { /* modo privado */ }
      }
    });
  } catch { /* sem armazenamento ou animação do marcador */ }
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
    if (['reduced','economy'].includes(document.documentElement.dataset.motion) || matchMedia('(prefers-reduced-motion: reduce)').matches) splash.remove();
    else {
      splash.addEventListener('click', skip);
      document.addEventListener('keydown',onKey);
      splash.addEventListener('animationend', e => { if (e.animationName==='jh-away') skip(); });
      setTimeout(() => { if (splash.isConnected) skip(); },820);
    }
  }
  const root = document.documentElement;
  const prefs = document.querySelector('#settings');
  const fold = document.querySelector('#fold');
  const showPrefs = document.querySelector('#preferences');
  const motion = document.querySelector('#motion');
  const density = document.querySelector('#density');
  const view = root.dataset;
  let saving = Promise.resolve();
  function apply() {
    motion.value = view.motion;
    density.value = view.density;
    fold.setAttribute('aria-expanded',String(view.rail === 'open'));
    fold.setAttribute('aria-label',view.rail === 'open' ? 'Recolher navegação' : 'Expandir navegação');
  }
  function change(values) {
    Object.assign(view,values);
    apply();
    prefs.setAttribute('aria-busy','true');
    saving = saving.then(() => JH.api('/api/preferences',{method:'PATCH',body:values,keepalive:true}))
      .catch(() => JH.toast('Preferências não salvas. Confira a permissão da pasta local.','error'))
      .finally(()=>prefs.removeAttribute('aria-busy'));
  }
  apply();
  const project = JH.projectId();
  if (project && Number(view.recent) !== project && document.body.dataset.archived !== '1') {
    change({project});
  }
  const toggle = () => change({rail:view.rail === 'folded' ? 'open' : 'folded'});
  fold.addEventListener('click',toggle);
  document.querySelectorAll('.sidebar .nav-link,.jh-find').forEach(a => {
    a.title = a.title || a.textContent.trim();
    a.setAttribute('aria-label',a.title);
  });
  showPrefs.addEventListener('click',() => JH.openDialog(prefs,'select'));
  motion.onchange = () => change({motion:motion.value});
  density.onchange = () => change({density:density.value});
  document.querySelector('#reset-view').onclick = () => change({motion:'balanced',density:'normal',rail:'open'});
  document.addEventListener('keydown',e => {
    if (e.ctrlKey && e.key.toLowerCase()==='b' && fold.offsetWidth && !document.querySelector('dialog[open]')) {
      e.preventDefault();
      toggle();
    }
  });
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
    query.value=''; draw(); JH.openDialog(dialog,'input');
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
