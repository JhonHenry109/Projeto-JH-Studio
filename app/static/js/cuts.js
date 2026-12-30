(() => {
  'use strict';
  const {h, projectUrl, pageUrl, API} = JH;
  const el = name => document.getElementById('cut-' + name);
  const dialog = el('dialog'), video = el('video'), source = el('source');
  const left = el('left'), right = el('right'), start = el('start'), end = el('end');
  const notice = el('notice'), save = el('export');
  const keep = dialog.querySelector('[value="keep"]');
  let scene, info, url, total = 0, generation = 0, saving = false, busy = false;
  let frame = 0, playing = false, skipped = false, timer;

  function clock(ms) {
    const two = n => String(n).padStart(2, '0');
    return two(Math.floor(ms / 60000)) + ':' + two(Math.floor(ms / 1000) % 60) +
      ',' + String(ms % 1000).padStart(3, '0');
  }
  const stamp = input => Math.round(input.valueAsNumber * 1000);
  const position = () => Math.min(total, Math.round(video.currentTime * 1000));
  function message(text) {
    el('feedback').textContent = text;
  }
  function showTime() {
    if (!total) return;
    el('current').textContent = clock(position());
    el('cursor').setAttribute('x', Math.min(997, 1000 * position() / total));
  }
  function draw() {
    if (!info) return;
    const a = stamp(start), b = stamp(end);
    const valid = a >= 0 && b <= total && b - a >= 100;
    const length = keep.checked ? b - a : total - (b - a);
    const changed = a !== 0 || b !== total;
    const ready = valid && changed && length >= 100;
    left.value = Number.isFinite(a) ? a : 0;
    right.value = Number.isFinite(b) ? b : total;
    left.setAttribute('aria-valuetext', clock(Number(left.value)));
    right.setAttribute('aria-valuetext', clock(Number(right.value)));
    el('rail').classList.toggle('removing', !keep.checked);
    el('selection').setAttribute('x', valid ? 1000 * a / total : 0);
    el('selection').setAttribute('width', valid ? 1000 * (b - a) / total : 0);
    el('duration').textContent = ready ? clock(length) : '—';
    el('hint').textContent = keep.checked ? 'A cópia inclui apenas a faixa violeta.' :
      'A parte em vermelho sai da cópia. Os trechos restantes ficam unidos.';
    el('warning').textContent = !changed ? 'Arraste as marcas ou use o instante do vídeo.' :
      !valid ? 'Confira a ordem das marcas e selecione pelo menos 0,1 s.' :
      !ready ? 'Deixe pelo menos 0,1 s na cópia.' : '';
    save.disabled = !ready || saving || Boolean(busy);
    save.textContent = busy ? 'Corte em andamento' : 'Salvar cópia MP4';
    el('play').disabled = !ready || video.hidden;
  }
  function stop() {
    playing = false;
    cancelAnimationFrame(frame);
    video.pause();
    el('play').textContent = 'Prévia do corte';
  }
  function seek(ms) {
    if (!video.hidden && Number.isFinite(ms)) video.currentTime = Math.max(0, Math.min(total, ms)) / 1000;
  }
  function tick() {
    if (!playing) return;
    showTime();
    const now = position(), a = stamp(start), b = stamp(end);
    if (keep.checked && now >= b) {
      stop();
      seek(b);
      return;
    }
    if (!keep.checked && !skipped && now >= a) {
      skipped = true;
      if (b === total) { stop(); return; }
      seek(b);
    }
    frame = requestAnimationFrame(tick);
  }
  el('play').onclick = async () => {
    if (playing) { stop(); return; }
    const a = stamp(start), b = stamp(end);
    skipped = a === 0;
    seek(keep.checked ? a : skipped ? b : Math.max(0, a - 3000));
    playing = true;
    el('play').textContent = 'Parar prévia';
    try {
      await video.play();
      if (playing) tick();
    } catch (error) {
      if (playing) { stop(); message('Não foi possível reproduzir a prévia neste formato.'); }
    }
  };
  video.ontimeupdate = showTime;
  video.onpause = () => { if (playing) stop(); };
  video.onended = stop;
  video.onerror = () => {
    if (!info || !video.hasAttribute('src')) return;
    stop();
    video.hidden = true;
    el('fallback').hidden = false;
    el('in').disabled = el('out').disabled = true;
    draw();
  };
  function mark(first, ms) {
    stop();
    const edge = first ? stamp(end) - 100 : stamp(start) + 100;
    const value = first ? Math.min(ms, edge) : Math.max(ms, edge);
    if (Number.isFinite(value) && value >= 0 && value <= total) {
      (first ? start : end).value = value / 1000;
      seek(value);
    }
    draw();
  }
  left.oninput = () => mark(true, Number(left.value));
  right.oninput = () => mark(false, Number(right.value));
  el('in').onclick = () => mark(true, position());
  el('out').onclick = () => mark(false, position());
  el('rail').onclick = event => {
    if (event.target.matches('input')) return;
    const rect = el('rail').querySelector('svg').getBoundingClientRect();
    stop();
    seek(Math.round(total * (event.clientX - rect.left) / rect.width));
  };
  dialog.onkeydown = event => {
    if (!info || video.hidden || event.ctrlKey || event.altKey || event.metaKey ||
        event.target.matches('input[type=number], select')) return;
    const key = event.key.toLowerCase();
    if (key === 'i' || key === 'o') {
      event.preventDefault();
      mark(key === 'i', position());
    }
  };
  for (const input of [start, end]) {
    input.oninput = () => { stop(); draw(); };
    input.onchange = () => seek(stamp(input));
  }
  for (const radio of dialog.querySelectorAll('[name="cut-mode"]')) {
    radio.onchange = () => { stop(); draw(); };
  }
  function reset() {
    stop();
    start.value = 0;
    end.value = total / 1000;
    seek(0);
    showTime();
    draw();
  }
  el('reset').onclick = reset;
  function release() {
    generation++;
    stop();
    total = 0;
    info = null;
    save.disabled = true;
    el('work').hidden = true;
    video.removeAttribute('src');
    video.load();
  }
  dialog.addEventListener('close', release);
  async function prepare() {
    release();
    if (!source.value) { message('Escolha um vídeo do projeto para começar.'); return; }
    const ticket = generation;
    source.disabled = true;
    message('Lendo duração e faixas do vídeo…');
    url = projectUrl('/scenes/' + scene.id + '/cuts/' + source.value);
    try {
      const loaded = await API.post(url + '/prepare');
      if (ticket !== generation || !dialog.open) return;
      info = loaded;
      total = info.duration_ms;
      message('');
      left.max = right.max = total;
      start.max = end.max = total / 1000;
      el('length').textContent = clock(total) + (info.has_audio ? ' · com áudio' : ' · sem áudio');
      el('work').hidden = false;
      el('fallback').hidden = true;
      video.hidden = false;
      el('in').disabled = el('out').disabled = false;
      video.src = url + '/preview';
      reset();
    } catch (error) {
      if (ticket === generation) message(error.message);
    } finally {
      if (ticket === generation) source.disabled = false;
    }
  }
  source.onchange = prepare;

  JH.openCut = async item => {
    release();
    scene = item;
    keep.checked = true;
    el('scene').textContent = item.code + ' · ' + item.title;
    el('sources').hidden = true;
    source.replaceChildren();
    source.disabled = false;
    message('Procurando vídeos no inventário…');
    JH.openDialog(dialog, '[data-close-dialog]');
    dialog.querySelector('.dialog-body').scrollTop = 0;
    const ticket = generation;
    try {
      const [detail, data] = await Promise.all([
        API.get(projectUrl('/scenes/' + item.id)), API.get(projectUrl('/files?category=video&availability=available'))
      ]);
      if (ticket !== generation || !dialog.open) return;
      if (!data.files.length) {
        el('feedback').replaceChildren('Nenhum vídeo disponível. Coloque o vídeo na pasta do projeto e ',
          h('a', {href:pageUrl('/arquivos')}, 'atualize o inventário em Arquivos'), '.');
        return;
      }
      const ids = new Set(detail.file_ids);
      const linked = h('optgroup', {label:'Vinculados à cena'});
      const others = h('optgroup', {label:'Outros vídeos do projeto'});
      for (const file of data.files) {
        (ids.has(file.id) ? linked : others).append(h('option', {value:file.id}, file.rel_path));
      }
      if (!linked.childElementCount) source.append(h('option', {value:''}, 'Escolha um vídeo do projeto'));
      else source.append(linked);
      if (others.childElementCount) source.append(others);
      const original = data.files.find(f => ids.has(f.id) && !f.rel_path.startsWith('Cortes JH/'));
      if (original) source.value = String(original.id);
      el('sources').hidden = false;
      await prepare();
      if (dialog.open) source.focus();
    } catch (error) {
      if (ticket === generation) message(error.message);
    }
  };

  function showJob(job, initial=false) {
    clearTimeout(timer);
    busy = job && ['queued','running'].includes(job.state);
    draw();
    if (!job || (initial && !busy)) return;
    notice.hidden = false;
    const text = h('span', {});
    notice.replaceChildren(text);
    if (busy) {
      text.textContent = job.message + ' Mantenha o Studio aberto.';
      const cancel = h('button', {class:'btn btn-secondary btn-sm', type:'button',
        disabled:!job.can_cancel}, 'Cancelar corte');
      cancel.onclick = async () => {
        cancel.disabled = true;
        try { await API.post(projectUrl('/cuts/cancel'), {job_id:job.id}); }
        catch (error) { JH.toast(error.message, 'error'); }
      };
      notice.append(cancel);
      timer = setTimeout(() => poll(false), 650);
      return;
    }
    if (job.state === 'done') {
      text.textContent = 'Cópia vinculada à cena · ' + job.result.rel_path;
      const name = job.result.rel_path.split('/').pop();
      notice.append(h('a', {href:pageUrl('/arquivos?corte=' + encodeURIComponent(name))}, 'Ver cópia'));
      document.dispatchEvent(new Event('jh-cut-saved'));
    } else {
      text.textContent = job.error || job.message;
      JH.toast(text.textContent, job.error ? 'error' : 'info');
    }
    notice.append(h('button', {class:'icon-btn', type:'button', 'aria-label':'Dispensar aviso',
      onClick:() => { notice.hidden = true; }}, JH.icon('close')));
  }
  async function poll(initial) {
    try {
      const {job} = await API.get(projectUrl('/cuts/status'));
      if (!initial || !saving) showJob(job, initial);
    } catch (error) {
      if (busy) {
        notice.textContent = 'Aguardando o estado do corte…';
        timer = setTimeout(() => poll(false), 2000);
      }
    }
  }
  save.onclick = async () => {
    if (save.disabled || !info) return;
    saving = true;
    save.disabled = source.disabled = true;
    stop();
    const ticket = generation;
    try {
      const {job} = await API.post(url, {mode:keep.checked ? 'keep' : 'remove',
        start_ms:stamp(start), end_ms:stamp(end), revision:info.revision});
      if (ticket === generation) JH.closeDialog(dialog);
      showJob(job);
      notice.scrollIntoView({block:'nearest'});
    } catch (error) {
      if (ticket === generation) message(error.message);
      else JH.toast(error.message, 'error');
    } finally {
      saving = false;
      source.disabled = false;
      draw();
    }
  };
  if (document.body.dataset.archived !== '1') poll(true);
})();
