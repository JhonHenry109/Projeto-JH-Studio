(function () {
  'use strict';
  const { h, icon, toast, labels, badge, formatDuration, formatDate, formatDateTime, formatBytes, withBusy, showFormError, openDialog, closeDialog, confirmAction, projectUrl, plural } = window.JH;

  const readOnly = document.body.dataset.archived === '1';
  const state = { project: null, files: [], displayedIds: [], selected: new Set(), jobRunning: false, jobId: null, jobTimer: null, loadTicket: 0 };
  const byId = function (id) { return document.getElementById(id); };
  const folderDialog = byId('folder-dialog');
  const folderForm = byId('folder-form');

  function setFfprobeBanner(available) {
    const note = byId('ffprobe-note');
    const text = byId('ffprobe-note-text');
    note.className = 'banner ' + (available ? 'banner-info' : 'banner-warning');
    note.replaceChildren(icon(available ? 'info' : 'alert'), text);
    if (available) {
      text.replaceChildren(h('strong', { text: 'FFprobe disponível. ' }), document.createTextNode('Duração, resolução, FPS, codecs e presença de áudio são medidos em vídeos, áudios e imagens quando o inventário é atualizado. Se o FFprobe falhar em um arquivo, o inventário básico continua válido.'));
    } else {
      text.replaceChildren(h('strong', { text: 'FFprobe indisponível. ' }), document.createTextNode('O inventário básico continua funcionando (nome, categoria, tamanho, data e hash), mas os metadados de mídia e a verificação de FPS ficam como Não verificado.'));
    }
  }

  function syncButtons() {
    const busy = readOnly || state.jobRunning;
    byId('btn-scan').disabled = busy;
    byId('btn-folder').disabled = busy;
    byId('btn-hash-missing').disabled = busy;
    byId('btn-hash-selected').disabled = busy || state.selected.size === 0;
    byId('btn-hash-selected').title = state.selected.size === 0 ? 'Selecione arquivos na tabela primeiro.' : '';
    const allCb = byId('files-select-all');
    if (allCb) {
      allCb.disabled = readOnly || state.displayedIds.length === 0;
      byId('hash-selected-count').textContent = state.selected.size + ' ' + plural(state.selected.size, 'selecionado', 'selecionados');
    }
  }

  function syncSelectionUI() {
    const allCb = byId('files-select-all');
    const displayed = state.displayedIds;
    const selectedDisplayed = displayed.filter(function (id) { return state.selected.has(id); }).length;
    if (allCb) {
      allCb.checked = displayed.length > 0 && selectedDisplayed === displayed.length;
      allCb.indeterminate = selectedDisplayed > 0 && selectedDisplayed < displayed.length;
    }
    syncButtons();
  }

  function renderSetup() {
    const setup = byId('files-setup');
    setup.replaceChildren(
      h('span', { class: 'empty-icon' }, icon('folder')),
      h('h2', { text: 'Defina a pasta autorizada do projeto' }),
      h('p', { text: 'O inventário só acessa uma pasta que você escolher explicitamente. Informe um caminho absoluto existente. Nenhum arquivo será modificado ou executado.' }),
      h('button', { class: 'btn btn-primary', type: 'button', disabled: readOnly, onClick: openFolderDialog }, 'Definir pasta')
    );
  }

  function renderFolderState() {
    const hasFolder = Boolean(state.project && state.project.folder_path);
    byId('files-setup').hidden = hasFolder;
    byId('files-main').hidden = !hasFolder;
    if (hasFolder) {
      byId('files-folder-path').textContent = state.project.folder_path;
    } else {
      renderSetup();
    }
  }

  function openFolderDialog() {
    if (readOnly) return;
    showFormError(folderForm, '');
    byId('folder-input').value = state.project && state.project.folder_path ? state.project.folder_path : '';
    openDialog(folderDialog, '#folder-input');
  }

  function setResult(tone, iconName, strongText, text, extraItems) {
    const box = byId('inventory-result');
    box.hidden = false;
    box.className = 'banner section-gap banner-' + tone;
    const content = h('div', {}, h('strong', { text: strongText }), document.createTextNode(' ' + (text || '')));
    if (extraItems && extraItems.length) {
      const list = h('ul', { class: 'details-list mt-6' });
      extraItems.slice(0, 6).forEach(function (item) { list.appendChild(h('li', { text: item })); });
      if (extraItems.length > 6) list.appendChild(h('li', { text: '… e mais ' + (extraItems.length - 6) + ' item(ns).' }));
      content.appendChild(list);
    }
    box.replaceChildren(icon(iconName), content);
  }

  const cancel=byId('cancel-job');
  cancel.onclick=async () => {
    cancel.disabled=true;
    try {
      await JH.API.post(projectUrl('/inventory/cancel'),{job_id:state.jobId});
    } catch (error) {toast(error.message,'warning');}
  };
  function renderJob(job) {
    cancel.hidden=!job.can_cancel;
    cancel.disabled=!job.can_cancel;
    const card = byId('inventory-job');
    card.hidden = false;
    const running = job.state === 'queued' || job.state === 'running';
    const titles = { inventory_scan: 'Atualizando inventário', inventory_hash: 'Registrando hashes SHA-256' };
    byId('job-title').textContent = titles[job.kind] || 'Operação em andamento';
    const spinner = byId('job-spinner');
    spinner.hidden = !running;
    const badgeEl = byId('job-badge');
    if (job.state === 'done') { badgeEl.textContent = 'Concluída'; badgeEl.className = 'badge badge-green'; }
    else if (job.state === 'error') { badgeEl.textContent = 'Falhou'; badgeEl.className = 'badge badge-red'; }
    else { badgeEl.textContent = 'Em andamento'; badgeEl.className = 'badge badge-blue'; }
    if (job.state==='cancelled') {badgeEl.textContent='Cancelada';badgeEl.className='badge badge-gray';}
    const bar=byId('job-bar');
    bar.hidden=!job.total || !running;
    if (job.total) bar.value=Math.max(0,Math.min(100,job.percent));
    const counts = job.total ? ' · ' + job.processed + ' de ' + job.total : '';
    byId('job-message').textContent = (job.message || '') + counts;
  }

  function finishJob(job) {
    if (job.state==='cancelled') {
      toast(job.message,'info');
      return;
    }
    if (job.state === 'error') {
      setResult('danger', 'alert', 'Operação não concluída.', job.error || 'A operação falhou sem detalhes.');
      toast(job.error || 'A operação falhou.', 'error');
      return;
    }
    const result = job.result || {};
    if (job.kind === 'inventory_scan') {
      const hasIssues = result.hash_errors > 0 || result.unreadable_dirs > 0;
      const text = result.scanned + ' ' + plural(result.scanned, 'arquivo analisado', 'arquivos analisados') + ': ' +
        result.added + ' ' + plural(result.added, 'novo', 'novos') + ', ' +
        result.modified + ' ' + plural(result.modified, 'modificado', 'modificados') + ', ' +
        result.missing + ' ' + plural(result.missing, 'ausente', 'ausentes') + ', ' +
        result.unchanged + ' sem alteração.' +
        (result.skipped_links ? ' Links simbólicos ignorados: ' + result.skipped_links + '.' : '') +
        (result.skipped_depth ? ' Itens profundos ignorados: ' + result.skipped_depth + '.' : '') +
        (result.hashes_calculated ? ' Hashes calculados: ' + result.hashes_calculated + '.' : '') +
        (result.ffprobe_available ? '' : ' FFprobe indisponível: metadados de mídia não foram lidos.');
      setResult(hasIssues ? 'warning' : 'success', hasIssues ? 'alert' : 'check', 'Inventário atualizado.', text);
      toast('Inventário atualizado: ' + result.added + ' novo(s), ' + result.modified + ' modificado(s), ' + result.missing + ' ausente(s).', 'success');
      loadFiles();
    } else if (job.kind === 'inventory_hash') {
      const issues = [];
      if (result.missing) issues.push(result.missing + ' ' + plural(result.missing, 'arquivo ausente', 'arquivos ausentes') + ' não pôde receber hash.');
      (result.errors || []).forEach(function (message) { issues.push(message); });
      const ok = result.hashed > 0 && !result.missing && !(result.errors || []).length;
      setResult(ok ? 'success' : 'warning', ok ? 'check' : 'alert', 'Hashes SHA-256 processados.',
        result.hashed + ' de ' + result.selected + ' ' + plural(result.selected, 'arquivo selecionado recebeu', 'arquivos selecionados receberam') + ' hash.' +
        (result.selected === 0 ? ' Nenhum arquivo pendente.' : ''), issues);
      toast(result.hashed + ' hash(es) registrado(s).', ok ? 'success' : 'warning');
      loadFiles();
    } else {
      setResult('success', 'check', 'Operação concluída.', '');
      loadFiles();
    }
  }

  async function pollJob(jobId) {
    window.clearTimeout(state.jobTimer);
    try {
      const data = await JH.api(projectUrl('/inventory/status'));
      const job = data.job;
      if (!job) {
        state.jobRunning = false;
        syncButtons();
        throw new Error('O estado da operação não está mais disponível. Atualize a página.');
      }
      renderJob(job);
      if (job.state === 'queued' || job.state === 'running') {
        state.jobTimer = window.setTimeout(function () { pollJob(jobId); }, 600);
      } else {
        state.jobRunning = false;
        state.jobId = null;
        syncButtons();
        finishJob(job);
      }
    } catch (error) {
      state.jobRunning = false;
      state.jobId = null;
      syncButtons();
      toast(error.message, 'error');
    }
  }

  async function startJob(kind, payload) {
    if (state.jobRunning || readOnly) return;
    byId('inventory-result').hidden = true;
    state.jobRunning = true;
    syncButtons();
    try {
      const url = kind === 'inventory_scan' ? projectUrl('/inventory/scan') : projectUrl('/inventory/hash');
      const data = await JH.api(url, { method: 'POST', body: payload || {} });
      state.jobId = data.job.id;
      renderJob(data.job);
      pollJob(data.job.id);
    } catch (error) {
      state.jobRunning = false;
      syncButtons();
      toast(error.message, 'error');
    }
  }

  async function resumeJobIfRunning() {
    try {
      const data = await JH.api(projectUrl('/inventory/status'));
      const job = data.job;
      if (job && (job.state === 'queued' || job.state === 'running')) {
        state.jobRunning = true;
        state.jobId = job.id;
        syncButtons();
        renderJob(job);
        pollJob(job.id);
      }
    } catch (error) { /* sem operação ativa */ }
  }

  function mediaCell(file) {
    if (!file.available || !['video', 'audio', 'image'].includes(file.category)) return h('span', { class: 'muted', text: '—' });
    const parts = [];
    if (file.width && file.height) parts.push(file.width + '×' + file.height);
    if (file.fps) parts.push(Number(file.fps).toLocaleString('pt-BR', { maximumFractionDigits: 3 }) + ' fps');
    if (file.duration_seconds) parts.push(formatDuration(file.duration_seconds));
    if (file.video_codec) parts.push(file.video_codec);
    if (file.category === 'video' && file.has_audio != null) parts.push(file.has_audio ? 'áudio' + (file.audio_codec ? ' ' + file.audio_codec : '') : 'sem áudio');
    else if (file.category === 'audio') parts.push(file.has_audio === false ? 'sem detecção de áudio' : (file.audio_codec || 'áudio'));
    if (!parts.length) {
      return h('span', { class: 'small muted', text: file.media_checked_at ? 'Sem metadados de mídia' : 'Não inspecionado' });
    }
    return h('span', { class: 'small muted-soft', text: parts.join(' · ') });
  }

  async function probeFile(file, button) {
    button.disabled = true;
    try {
      const result = await JH.api(projectUrl('/files/' + file.id + '/probe'), { method: 'POST', body: {} });
      toast(result.mensagem || 'Inspeção concluída.', result.inspecionado ? 'success' : 'info');
      await loadFiles();
    } catch (error) {
      button.disabled = readOnly;
      toast(error.message, 'error');
    }
  }

  function renderFiles() {
    const files = state.files;
    const tableCard = byId('files-table-card');
    const empty = byId('files-empty');
    const activeFilters = byId('files-q').value.trim() || byId('files-category').value || byId('files-availability').value;
    byId('files-count').textContent = files.length + ' ' + plural(files.length, 'arquivo', 'arquivos') + ' no filtro';
    if (!files.length) {
      tableCard.hidden = true;
      state.displayedIds = [];
      empty.hidden = false;
      if (activeFilters) {
        empty.replaceChildren(
          h('span', { class: 'empty-icon' }, icon('search')),
          h('h2', { text: 'Nenhum arquivo corresponde aos filtros' }),
          h('p', { text: 'Ajuste a busca, a categoria ou a disponibilidade.' }),
          h('button', { class: 'btn btn-secondary', type: 'button', onClick: clearFileFilters }, 'Limpar filtros')
        );
      } else {
        empty.replaceChildren(
          h('span', { class: 'empty-icon' }, icon('files')),
          h('h2', { text: 'Nenhum arquivo inventariado' }),
          h('p', { text: 'Clique em "Atualizar inventário" para analisar a pasta autorizada. Nenhum hash é calculado nessa etapa, a menos que você use os botões de hash.' }),
          h('button', { class: 'btn btn-primary', type: 'button', disabled: readOnly || state.jobRunning, onClick: function () { startJob('inventory_scan', { calculate_hashes: false }); } }, icon('refresh', 'icon icon-sm'), 'Atualizar inventário')
        );
      }
      syncSelectionUI();
      return;
    }
    empty.hidden = true;
    tableCard.hidden = false;
    const key=['q','category','availability'].map(k=>byId('files-'+k).value).join('|');
    const shown=JH.paginate(tableCard,files,state,renderFiles,key,60);
    state.displayedIds = shown.map(function (file) { return file.id; });
    const tbody = byId('files-tbody');
    tbody.replaceChildren();
    shown.forEach(function (file) {
      const checkbox = h('input', { type: 'checkbox', checked: state.selected.has(file.id), disabled: readOnly, 'aria-label': 'Selecionar ' + file.rel_path });
      checkbox.addEventListener('change', function () {
        if (checkbox.checked) state.selected.add(file.id);
        else state.selected.delete(file.id);
        syncSelectionUI();
      });
      const available = file.available
        ? badge('Disponível', 'green')
        : badge('Ausente', 'red');
      const hashCell = file.sha256
        ? h('div', {}, h('span', { class: 'hash-chip', title: file.sha256, text: window.JH.shortHash(file.sha256) }), h('div', { class: 'cell-sub', text: 'Registrado em ' + formatDateTime(file.hash_recorded_at) }))
        : badge('Sem hash', 'yellow');
      const mediaAvailable = ['video', 'audio', 'image'].includes(file.category);
      const probeBtn = h('button', {
        class: 'icon-btn', type: 'button', title: mediaAvailable ? 'Inspecionar mídia com FFprobe' : 'Este tipo de arquivo não tem metadados de mídia',
        'aria-label': 'Inspecionar ' + file.rel_path, disabled: readOnly || state.jobRunning || !mediaAvailable,
        onClick: function () { probeFile(file, probeBtn); }
      }, icon('refresh'));
      const row = h('tr', { class: file.available ? '' : 'row-muted' },
        h('td', { class: 'col-check' }, checkbox),
        h('td', {}, h('div', { class: 'cell-main', text: file.name }), h('div', { class: 'cell-sub mono break', text: file.rel_path })),
        h('td', {},h('span',{class:'kind '+file.category},icon(({video:'render',image:'scenes',script:'doc',subtitle:'doc',document:'doc',audio:'play',blender:'version'})[file.category] || 'files','icon icon-sm'),labels.category[file.category] || file.category)),
        h('td', { class: 'nowrap', text: formatBytes(file.size_bytes) }),
        h('td', { class: 'nowrap', text: formatDateTime(file.modified_at) }),
        h('td', {}, available),
        h('td', {}, hashCell),
        h('td', {}, mediaCell(file)),
        h('td', { class: 'actions' }, probeBtn)
      );
      tbody.appendChild(row);
    });
    const footer = byId('files-footer');
    if (files.length > shown.length) {
      footer.textContent = 'A seleção permanece entre páginas e filtros. A caixa no cabeçalho seleciona somente esta página.';
    } else {
      footer.textContent = 'Arquivos ordenados por caminho relativo. Selecionar arquivos não altera o disco.';
    }
    syncSelectionUI();
  }

  async function loadFiles() {
    const ticket = ++state.loadTicket;
    const loading = byId('files-loading');
    loading.hidden = false;
    byId('files-table-card').hidden = true;
    byId('files-empty').hidden = true;
    const params = new URLSearchParams();
    const q = byId('files-q').value.trim();
    if (q) params.set('q', q);
    if (byId('files-category').value) params.set('category', byId('files-category').value);
    if (byId('files-availability').value) params.set('availability', byId('files-availability').value);
    try {
      const data = await JH.api(projectUrl('/files' + (params.toString() ? '?' + params.toString() : '')));
      if (ticket !== state.loadTicket) return;
      loading.hidden = true;
      state.files = data.files;
      setFfprobeBanner(Boolean(data.ffprobe_disponivel));
      renderFiles();
    } catch (error) {
      if (ticket !== state.loadTicket) return;
      loading.hidden = true;
      const empty = byId('files-empty');
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar os arquivos' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: loadFiles }, 'Tentar novamente')
      );
    }
  }

  function clearFileFilters() {
    byId('files-q').value = '';
    byId('files-category').value = '';
    byId('files-availability').value = '';
    loadFiles();
  }

  let filterTimer = null;
  byId('files-q').addEventListener('input', function () {
    window.clearTimeout(filterTimer);
    filterTimer = window.setTimeout(loadFiles, 260);
  });
  ['files-category', 'files-availability'].forEach(function (id) { byId(id).addEventListener('change', loadFiles); });
  byId('btn-clear-file-filters').addEventListener('click', clearFileFilters);

  byId('files-select-all').addEventListener('change', function (event) {
    const checked = event.currentTarget.checked;
    state.displayedIds.forEach(function (id) {
      if (checked) state.selected.add(id);
      else state.selected.delete(id);
    });
    Array.from(byId('files-tbody').querySelectorAll('input[type="checkbox"]')).forEach(function (box) { box.checked = checked; });
    syncSelectionUI();
  });

  byId('btn-scan').addEventListener('click', function () {
    startJob('inventory_scan', { calculate_hashes: false });
  });
  byId('btn-hash-missing').addEventListener('click', function () {
    startJob('inventory_hash', { only_missing: true });
  });
  byId('btn-hash-selected').addEventListener('click', function () {
    if (!state.selected.size) return;
    startJob('inventory_hash', { file_ids: Array.from(state.selected) });
  });

  folderForm.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (readOnly) return;
    showFormError(folderForm, '');
    const value = byId('folder-input').value.trim();
    if (!value) {
      showFormError(folderForm, 'Informe o caminho absoluto de uma pasta existente.');
      return;
    }
    const submit = byId('folder-submit');
    await withBusy(submit, async function () {
      try {
        const project = await JH.api(projectUrl(''), { method: 'PUT', body: { folder_path: value } });
        state.project = project;
        closeDialog(folderDialog);
        toast('Pasta autorizada atualizada.', 'success');
        renderFolderState();
        byId('inventory-result').hidden = true;
        await loadFiles();
        await resumeJobIfRunning();
      } catch (error) {
        showFormError(folderForm, error.message);
      }
    }, 'Salvando...');
  });

  async function init() {
    const cut = new URLSearchParams(location.search).get('corte');
    if (cut && /^corte-[A-Z0-9_-]{1,20}-[a-f0-9]{10}\.mp4$/.test(cut)) byId('files-q').value = cut;
    try {
      const results = await Promise.all([
        JH.api(projectUrl('')),
        JH.api('/api/health').catch(function () { return null; })
      ]);
      state.project = results[0];
      if (results[1]) setFfprobeBanner(Boolean(results[1].ffprobe_disponivel));
      byId('files-loading').hidden = true;
      renderFolderState();
      if (state.project.folder_path) {
        await loadFiles();
        await resumeJobIfRunning();
      }
    } catch (error) {
      byId('files-loading').hidden = true;
      const setup = byId('files-setup');
      setup.hidden = false;
      setup.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível abrir o inventário' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: function () { window.location.reload(); } }, 'Tentar novamente')
      );
      toast(error.message, 'error');
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
