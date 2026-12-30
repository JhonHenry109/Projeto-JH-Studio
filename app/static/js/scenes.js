(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatDuration, formatPercent, confirmAction, withBusy, showFormError, openDialog, closeDialog, statusSelect, plural, projectId, projectUrl, pageUrl } = window.JH;

  const readOnly = document.body.dataset.archived === '1';
  const state = { scenes: [], files: [], sequences: [], selectedFiles: new Set(), loadTicket: 0 };
  const byId = function (id) { return document.getElementById(id); };
  const dialog = byId('scene-dialog');
  const form = byId('scene-form');

  function fillChapterControls() {
    const filter = byId('filter-chapter');
    const current = filter.value;
    filter.replaceChildren(h('option', { value: '' }, 'Todos'));
    const datalist = byId('chapter-options');
    datalist.replaceChildren();
    state.sequences.forEach(function (seq) {
      filter.appendChild(h('option', { value: seq.name }, seq.name + ' (' + seq.scene_count + ')'));
      datalist.appendChild(h('option', { value: seq.name }));
    });
    if (Array.from(filter.options).some(function (option) { return option.value === current; })) filter.value = current;
  }

  function renderSequences() {
    const box = byId('sequences-list');
    const saveBtn = byId('btn-save-sequences');
    saveBtn.disabled = readOnly || state.sequences.length === 0;
    if (!state.sequences.length) {
      box.replaceChildren(h('div', { class: 'inline-empty', text: 'As sequências aparecem aqui quando você cadastra uma cena com capítulo.' }));
      return;
    }
    box.replaceChildren();
    state.sequences.forEach(function (seq) {
      const continuous = h('input', { type: 'checkbox', checked: seq.continuous, disabled: readOnly, 'data-field': 'continuous' });
      const overlaps = h('input', { type: 'checkbox', checked: seq.allow_overlaps, disabled: readOnly || !seq.continuous, 'data-field': 'overlaps' });
      continuous.addEventListener('change', function () {
        overlaps.disabled = !continuous.checked || readOnly;
        if (!continuous.checked) overlaps.checked = false;
      });
      box.appendChild(h('div', { class: 'sequence-row', dataset: { name: seq.name } },
        h('div', { class: 'sequence-name' }, seq.name, h('small', { text: seq.scene_count + ' ' + plural(seq.scene_count, 'cena cadastrada', 'cenas cadastradas') })),
        h('label', { class: 'switch-row' }, continuous, h('span', { text: 'Cobertura contínua' })),
        h('label', { class: 'switch-row' }, overlaps, h('span', { text: 'Permitir sobreposições' }))
      ));
    });
  }

  async function loadSequences() {
    const data = await JH.api(projectUrl('/sequences'));
    state.sequences = data.sequences;
    fillChapterControls();
    renderSequences();
  }

  function renderFileChecklist() {
    const box = byId('scene-files-list');
    const term = byId('scene-file-search').value.trim().toLowerCase();
    const filtered = state.files.filter(function (file) {
      return !term || file.rel_path.toLowerCase().includes(term) || file.name.toLowerCase().includes(term);
    });
    box.replaceChildren();
    if (!state.files.length) {
      box.appendChild(h('div', { class: 'check-list-empty' }, 'Você pode salvar sem arquivos. Depois, abra ',
        h('a', { href: pageUrl('/arquivos') }, 'Arquivos'), ' e clique em Atualizar inventário. Volte aqui para escolher os arquivos da cena.'));
    } else if (!filtered.length) {
      box.appendChild(h('div', { class: 'check-list-empty', text: 'Nenhum arquivo corresponde ao filtro.' }));
    } else {
      const page=state.filePage || (state.filePage={});
      JH.paginate(box,filtered,page,renderFileChecklist,term,80).forEach(function (file) {
        const checkbox = h('input', { type: 'checkbox', checked: state.selectedFiles.has(file.id), disabled: readOnly, 'aria-label': 'Associar ' + file.rel_path });
        checkbox.addEventListener('change', function () {
          if (checkbox.checked) state.selectedFiles.add(file.id);
          else state.selectedFiles.delete(file.id);
          updateFileCount();
        });
        const notes = [labels.category[file.category] || file.category];
        if (!file.available) notes.push('ausente no último inventário');
        notes.push(file.sha256 ? 'hash registrado' : 'sem hash');
        box.appendChild(h('label', { class: 'check-item' }, checkbox,
          h('span', { class: 'check-text' }, file.rel_path, h('span', { class: 'check-note', text: notes.join(' · ') }))
        ));
      });
      box.scrollTop=0;
    }
    updateFileCount();
  }

  function updateFileCount() {
    byId('scene-file-count').textContent = state.selectedFiles.size + ' ' + plural(state.selectedFiles.size, 'selecionado', 'selecionados');
  }

  function updateDurationPreview() {
    const start = Number(byId('scene-start').value);
    const end = Number(byId('scene-end').value);
    const box = byId('scene-duration-preview');
    if (byId('scene-start').value === '' || byId('scene-end').value === '' || !Number.isFinite(start) || !Number.isFinite(end)) {
      box.textContent = 'Informe início e fim para ver a duração calculada.';
      return;
    }
    if (start < 0 || end <= start) {
      box.textContent = 'Intervalo inválido: o início deve ser maior ou igual a zero e o fim deve ser maior que o início.';
      return;
    }
    box.textContent = 'Duração calculada: ' + formatDuration(end - start) + ' (' + (end - start).toLocaleString('pt-BR', { maximumFractionDigits: 3 }) + ' s).';
  }

  let dialogRequest = 0;
  async function openSceneDialog(scene, reference) {
    const request = ++dialogRequest;
    if (!state.filesReady) {
      await loadFiles();
      if (request!==dialogRequest || !state.filesReady) return;
    }
    let timeline = null;
    if (!scene) {
      try {
        timeline = (await JH.api(projectUrl('/scenes'))).scenes;
      } catch (error) {
        toast('Sem sugestão automática. Preencha o código e os tempos da cena.', 'info');
      }
      if (request !== dialogRequest) return;
    }
    form.reset();
    showFormError(form, '');
    state.selectedFiles = new Set(scene && scene.file_ids ? scene.file_ids : []);
    byId('scene-id').value = scene ? scene.id : '';
    byId('scene-dialog-title').textContent = scene ? 'Editar cena ' + scene.code : 'Nova cena';
    byId('scene-submit').textContent = scene ? 'Salvar alterações' : 'Salvar cena';
    byId('scene-delete-btn').hidden = !scene || readOnly;
    byId('scene-file-search').value = '';
    if (scene) {
      byId('scene-code').value = scene.code || '';
      byId('scene-title').value = scene.title || '';
      byId('scene-status').value = scene.status || 'planejada';
      byId('scene-chapter').value = scene.chapter || '';
      byId('scene-technique').value = scene.technique || '';
      byId('scene-start').value = scene.start_seconds;
      byId('scene-end').value = scene.end_seconds;
      byId('scene-description').value = scene.description || '';
      byId('scene-excerpt').value = scene.narrative_excerpt || '';
      byId('scene-notes').value = scene.notes || '';
    } else if (reference) {
      byId('scene-status').value = 'planejada';
      byId('scene-title').value = (reference.title || '').slice(0, 160);
      if (reference.start_seconds !== null && reference.start_seconds !== undefined) byId('scene-start').value = reference.start_seconds;
      if (reference.end_seconds !== null && reference.end_seconds !== undefined) byId('scene-end').value = reference.end_seconds;
      byId('scene-excerpt').value = reference.text || '';
      byId('scene-notes').value = reference.filename ? 'Referência importada de ' + reference.filename + '. Ajuste o identificador, o capítulo e os tempos antes de salvar.' : '';
    } else {
      byId('scene-status').value = 'planejada';
    }
    if (readOnly) {
      Array.from(form.querySelectorAll('input, select, textarea, #scene-submit')).forEach(function (control) { control.disabled = true; });
    }
    updateDurationPreview();
    renderFileChecklist();
    if (timeline) {
      const used = new Set(timeline.map(item => item.code.toUpperCase()));
      let number = 1;
      while (used.has('C' + String(number).padStart(2, '0'))) number++;
      byId('scene-code').value = 'C' + String(number).padStart(2, '0');
      if (!reference) {
        byId('scene-start').value = timeline.reduce((end, item) => Math.max(end, Number(item.end_seconds) || 0), 0);
        updateDurationPreview();
      }
    }
    byId('new-scene-help').hidden = Boolean(scene);
    openDialog(dialog, timeline ? '#scene-title' : '#scene-code');
    if (reference) toast('Trecho carregado como referência. Revise os campos e salve para cadastrar a cena.', 'info');
  }

  async function loadFiles() {
    try {
      const data = await JH.api(projectUrl('/files'));
      state.files = data.files;
      state.filesReady = true;
    } catch (error) {
      state.files = [];
      toast('Não foi possível carregar os arquivos do inventário: ' + error.message, 'error');
    }
  }

  let chosen=Number(location.hash.match(/^#cena-(\d+)$/)?.[1]);
  const paging={};
  if (location.hash==='#bloqueadas') byId('filter-status').value='bloqueada';

  window.addEventListener('hashchange',()=>{
    chosen=Number(location.hash.match(/^#cena-(\d+)$/)?.[1]);
    paging.query=null;
    byId('filter-status').value=location.hash==='#bloqueadas' ? 'bloqueada' : '';
    byId('filter-q').value='';
    byId('filter-chapter').value='';
    loadScenes();
  });

  function timeline(items) {
    const container=byId('timeline');
    container.hidden=!items.length;
    if (!items.length) return;
    const sorted=items.slice().sort((a,b)=>a.start_seconds-b.start_seconds);
    const track=h('div',{class:'cuts',role:'group','aria-label':'Cenas em ordem de início'});
    const info=h('div',{class:'inspector','aria-live':'polite'});
    let selected=null;
    function select(i,focus) {
      const scene=sorted[i];
      if (!scene) return;
      chosen=scene.id;
      const button=track.children[i];
      selected?.setAttribute('aria-pressed','false');
      if (selected) selected.tabIndex=-1;
      selected=button;
      button.tabIndex=0;
      button.setAttribute('aria-pressed','true');
      if (focus) button.focus({preventScroll:true});
      track.scrollLeft=Math.max(0,button.offsetLeft-track.clientWidth/2+button.offsetWidth/2);
      const desc=h('div',{class:'scene-ref'},
        h('strong',{text:scene.code+' · '+scene.title}),
        h('span',{text:[scene.chapter,scene.technique,scene.file_count+' arq.'].filter(Boolean).join(' / ')}));
      info.replaceChildren(desc,badge(labels.sceneStatus[scene.status],toneFor(scene.status)),
        h('span',{class:'mono',text:formatDuration(scene.start_seconds)+' → '+formatDuration(scene.end_seconds)}),
        h('button',{class:'btn btn-secondary btn-sm',type:'button',onClick:()=>editScene(chosen)},readOnly?'Consultar':'Abrir ficha'));
      if (!readOnly) info.append(h('button', {class:'btn btn-primary btn-sm', type:'button',
        onClick:()=>JH.openCut(scene)},icon('cut'),'Cortar vídeo'));
      container.querySelectorAll('.clip').forEach(x=>x.classList.toggle('chosen',x===button));
    }
    for (const [i,scene] of sorted.entries()) {
      track.append(h('button',{class:'clip '+scene.status,type:'button','aria-pressed':'false',tabindex:'-1',
        title:scene.title,'aria-label':scene.code+' '+scene.title+', '+labels.sceneStatus[scene.status],
        onClick:()=>select(i,true),onKeydown:ev=>{
          const target={ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:sorted.length-1}[ev.key];
          if (Number.isInteger(target)) {ev.preventDefault();select(target,true);}
        }},h('b',{text:scene.code}),h('span',{text:formatDuration(scene.duration_seconds)})));
    }
    container.replaceChildren(h('div',{class:'cut-head'},h('h2',{text:'Linha do tempo'}),
      h('span',{class:'muted small',text:'Ordem de início · duração por cena · página atual'})),track,info);
    select(Math.max(0,sorted.findIndex(s=>s.id===chosen)),false);
  }

  function renderScenes() {
    const tbody = byId('scenes-tbody');
    const card = byId('scenes-table-card');
    const empty = byId('scenes-empty');
    const loading = byId('scenes-loading');
    loading.hidden = true;
    tbody.replaceChildren();
    const scenes = state.scenes;
    byId('timeline').hidden=true;
    const filtered = byId('filter-q').value.trim() || byId('filter-status').value || byId('filter-chapter').value;
    if (!scenes.length) {
      card.hidden = true;
      empty.hidden = false;
      if (filtered) {
        empty.replaceChildren(
          h('span', { class: 'empty-icon' }, icon('search')),
          h('h2', { text: 'Nenhuma cena corresponde aos filtros' }),
          h('p', { text: 'Ajuste a pesquisa, o estado ou o capítulo para encontrar a cena desejada.' }),
          h('button', { class: 'btn btn-secondary', type: 'button', onClick: clearFilters }, 'Limpar filtros')
        );
      } else {
        empty.replaceChildren(
          h('span', { class: 'empty-icon' }, icon('scenes')),
          h('h2', { text: 'Nenhuma cena cadastrada' }),
          h('p', { text: 'Crie a primeira cena ou importe um roteiro/SRT como referência. A importação não cria cenas automaticamente.' }),
          h('button', { class: 'btn btn-primary', type: 'button', disabled: readOnly, onClick: function () { openSceneDialog(null, null); } }, 'Criar primeira cena')
        );
      }
      return;
    }
    empty.hidden = true;
    card.hidden = false;
    const query=['q','chapter','status','sort','order'].map(x=>byId('filter-'+x).value).join('|');
    if (!paging.query && chosen) {
      paging.query=query;
      paging.page=Math.floor(Math.max(0,scenes.findIndex(s=>s.id===chosen))/60);
    }
    const shown=JH.paginate(card,scenes,paging,renderScenes,query);
    timeline(shown);
    shown.forEach(function (scene) {
      const select = statusSelect(scene.status, Object.keys(labels.sceneStatus), labels.sceneStatus, { 'aria-label': 'Alterar estado da cena ' + scene.code });
      select.disabled = readOnly;
      select.addEventListener('change', async function () {
        const previous = scene.status;
        select.disabled = true;
        try {
          await JH.api(projectUrl('/scenes/' + scene.id + '/status'), { method: 'PATCH', body: { status: select.value } });
          toast('Cena ' + scene.code + ' alterada para ' + labels.sceneStatus[select.value] + '.', 'success');
          await loadScenes();
        } catch (error) {
          select.value = previous;
          select.className = 'status-select status-' + previous;
          select.disabled = readOnly;
          toast(error.message, 'error');
        }
      });
      const editBtn = h('button', { class: 'icon-btn', type: 'button', title: 'Editar cena', 'aria-label': 'Editar cena ' + scene.code, disabled: readOnly, onClick: function () { editScene(scene.id); } }, icon('edit'));
      const cutBtn = h('button', {class: 'icon-btn', type: 'button', title: 'Cortar vídeo',
        'aria-label': 'Cortar vídeo da cena ' + scene.code, disabled: readOnly,
        onClick: () => JH.openCut(scene)}, icon('cut'));
      const delBtn = h('button', { class: 'icon-btn danger', type: 'button', title: 'Excluir cena', 'aria-label': 'Excluir cena ' + scene.code, disabled: readOnly, onClick: function () { deleteScene(scene); } }, icon('trash'));
      const desc = (scene.description || '').trim();
      const sub = [scene.technique, desc ? desc.slice(0, 100) + (desc.length > 100 ? '…' : '') : ''].filter(Boolean).join(' · ');
      const row = h('tr', {},
        h('td', { class: 'nowrap' }, badge(scene.code, 'blue')),
        h('td', {}, h('div', { class: 'cell-main', text: scene.title }), sub ? h('div', { class: 'cell-sub', text: sub }) : null),
        h('td', { class: 'break', text: scene.chapter }),
        h('td', { class: 'nowrap' }, h('div', { class: 'cell-main', text: formatDuration(scene.start_seconds) + ' → ' + formatDuration(scene.end_seconds) }), h('div', { class: 'cell-sub', text: scene.start_seconds + ' s → ' + scene.end_seconds + ' s' })),
        h('td', { class: 'nowrap', text: formatDuration(scene.duration_seconds) }),
        h('td', {}, select),
        h('td', { class: 'nowrap' }, scene.file_count ? h('span', { class: 'small', text: scene.file_count + ' ' + plural(scene.file_count, 'arquivo', 'arquivos') }) : badge('Nenhum', 'gray')),
        h('td', { class: 'actions' }, h('div', { class: 'row-actions' }, cutBtn, editBtn, delBtn))
      );
      tbody.appendChild(row);
    });
    const done = scenes.filter(function (scene) { return scene.status === 'concluida'; }).length;
    byId('scenes-footer').textContent = (shown.length===scenes.length ? 'Exibindo ' : 'Resultado total · ') + scenes.length + ' ' + plural(scenes.length, 'cena', 'cenas') + ' · ' + done + ' ' + plural(done, 'concluída', 'concluídas') + ' · ' + formatPercent(scenes.length ? Math.round(done / scenes.length * 1000) / 10 : null) + ' do resultado filtrado.';
  }

  async function loadScenes() {
    const ticket = ++state.loadTicket;
    const loading = byId('scenes-loading');
    const card = byId('scenes-table-card');
    const empty = byId('scenes-empty');
    loading.hidden = false;
    card.hidden = true;
    byId('timeline').hidden=true;
    empty.hidden = true;
    const params = new URLSearchParams();
    const q = byId('filter-q').value.trim();
    if (q) params.set('q', q);
    if (byId('filter-status').value) params.set('status', byId('filter-status').value);
    if (byId('filter-chapter').value) params.set('chapter', byId('filter-chapter').value);
    params.set('sort', byId('filter-sort').value);
    params.set('order', byId('filter-order').value);
    try {
      const data = await JH.api(projectUrl('/scenes?' + params.toString()));
      if (ticket !== state.loadTicket) return;
      state.scenes = data.scenes;
      renderScenes();
    } catch (error) {
      if (ticket !== state.loadTicket) return;
      loading.hidden = true;
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar as cenas' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: loadScenes }, 'Tentar novamente')
      );
    }
  }

  function clearFilters() {
    byId('filter-q').value = '';
    byId('filter-status').value = '';
    byId('filter-chapter').value = '';
    byId('filter-sort').value = 'start';
    byId('filter-order').value = 'asc';
    loadScenes();
  }

  async function editScene(sceneId) {
    try {
      const scene = await JH.api(projectUrl('/scenes/' + sceneId));
      chosen=scene.id;
      openSceneDialog(scene, null);
    } catch (error) { toast(error.message, 'error'); }
  }

  async function deleteScene(scene) {
    const ok = await confirmAction({
      title: 'Excluir cena ' + scene.code + '?',
      message: 'A cena "' + scene.title + '" e suas associações serão removidas. Os arquivos do inventário não são apagados do disco nem do banco.',
      confirmLabel: 'Excluir cena',
      danger: true
    });
    if (!ok) return;
    try {
      await JH.api(projectUrl('/scenes/' + scene.id), { method: 'DELETE' });
      if (dialog.open) closeDialog(dialog);
      toast('Cena ' + scene.code + ' excluída.', 'success');
      await loadSequences();
      await loadScenes();
    } catch (error) { toast(error.message, 'error'); }
  }

  function readFiltersAndLoad() {
    // capítulos recém-criados podem não existir no filtro; o valor vazio continua válido.
    loadScenes();
  }

  let debounceTimer = null;
  byId('filter-q').addEventListener('input', function () {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(readFiltersAndLoad, 260);
  });
  ['filter-status', 'filter-chapter', 'filter-sort', 'filter-order'].forEach(function (id) {
    byId(id).addEventListener('change', readFiltersAndLoad);
  });
  byId('btn-clear-filters').addEventListener('click', clearFilters);

  byId('btn-new-scene').addEventListener('click', function () {
    if (!readOnly) openSceneDialog(null, null);
  });
  if (readOnly) {
    byId('btn-new-scene').disabled = true;
    byId('btn-new-scene').title = 'Restaure o projeto para criar cenas.';
  }

  byId('scene-file-search').addEventListener('input', renderFileChecklist);
  byId('scene-start').addEventListener('input', updateDurationPreview);
  byId('scene-end').addEventListener('input', updateDurationPreview);
  byId('scene-delete-btn').addEventListener('click', function () {
    const id = Number(byId('scene-id').value);
    const scene = state.scenes.find(function (item) { return item.id === id; });
    if (scene) deleteScene(scene);
  });

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (readOnly) return;
    showFormError(form, '');
    const id = byId('scene-id').value;
    const payload = {
      code: byId('scene-code').value.trim(),
      title: byId('scene-title').value,
      status: byId('scene-status').value,
      chapter: byId('scene-chapter').value,
      technique: byId('scene-technique').value,
      start_seconds: byId('scene-start').value === '' ? null : Number(byId('scene-start').value),
      end_seconds: byId('scene-end').value === '' ? null : Number(byId('scene-end').value),
      description: byId('scene-description').value,
      narrative_excerpt: byId('scene-excerpt').value,
      notes: byId('scene-notes').value,
      file_ids: Array.from(state.selectedFiles)
    };
    const submit = byId('scene-submit');
    await withBusy(submit, async function () {
      try {
        const saved = id
          ? await JH.api(projectUrl('/scenes/' + id), { method: 'PUT', body: payload })
          : await JH.api(projectUrl('/scenes'), { method: 'POST', body: payload });
        closeDialog(dialog);
        toast(id ? 'Cena ' + saved.code + ' atualizada.' : 'Cena ' + saved.code + ' criada.', 'success');
        await loadSequences();
        await loadScenes();
      } catch (error) {
        showFormError(form, error.message);
        const bodyEl = form.querySelector('.dialog-body');
        if (bodyEl) bodyEl.scrollTop = 0;
      }
    }, id ? 'Salvando...' : 'Criando...');
  });

  byId('btn-save-sequences').addEventListener('click', async function (event) {
    const btn = event.currentTarget;
    const rows = Array.from(byId('sequences-list').querySelectorAll('.sequence-row'));
    if (!rows.length) return;
    const sequences = rows.map(function (row) {
      const continuous = row.querySelector('[data-field="continuous"]').checked;
      const overlaps = row.querySelector('[data-field="overlaps"]').checked;
      return { name: row.dataset.name, continuous: continuous, allow_overlaps: continuous && overlaps };
    });
    await withBusy(btn, async function () {
      try {
        await JH.api(projectUrl('/sequences'), { method: 'PUT', body: { sequences: sequences } });
        toast('Configuração de cobertura salva.', 'success');
        await loadSequences();
      } catch (error) { toast(error.message, 'error'); }
    }, 'Salvando...');
  });

  document.addEventListener('jh-cut-saved', async () => {
    state.filesReady = false;
    await loadScenes();
  });

  document.addEventListener('DOMContentLoaded', async function () {
    let pendingReference = null;
    try {
      const raw = sessionStorage.getItem('jh_scene_reference');
      if (raw) {
        sessionStorage.removeItem('jh_scene_reference');
        const parsed = JSON.parse(raw);
        if (parsed && Number(parsed.project_id) === projectId()) pendingReference = parsed;
      }
    } catch (error) { pendingReference = null; }
    try {
      await loadSequences();
    } catch (error) {
      toast(error.message, 'error');
    }
    await loadScenes();
    if (pendingReference && !readOnly) openSceneDialog(null, pendingReference);
  });
})();
