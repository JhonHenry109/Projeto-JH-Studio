(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatDate, formatDateTime, formatBytes, withBusy, showFormError, openDialog, closeDialog, confirmAction, projectUrl, plural, shortHash } = window.JH;

  const readOnly = document.body.dataset.archived === '1';
  const state = { versions: [], files: [], selected: new Set() };
  const byId = function (id) { return document.getElementById(id); };
  const dialog = byId('version-dialog');
  const form = byId('version-form');

  async function loadFiles() {
    try {
      const data = await JH.api(projectUrl('/files'));
      state.files = data.files;
    } catch (error) {
      state.files = [];
      toast('Não foi possível carregar os arquivos: ' + error.message, 'error');
    }
  }

  function updateCount() {
    byId('version-file-count').textContent = state.selected.size + ' ' + plural(state.selected.size, 'selecionado', 'selecionados');
  }

  function renderFileChecklist() {
    const box = byId('version-files-list');
    const term = byId('version-file-search').value.trim().toLowerCase();
    const filtered = state.files.filter(function (file) {
      return !term || file.rel_path.toLowerCase().includes(term) || file.name.toLowerCase().includes(term);
    });
    box.replaceChildren();
    if (!state.files.length) {
      box.appendChild(h('div', { class: 'check-list-empty', text: 'Nenhum arquivo inventariado neste projeto. A versão pode ser registrada sem arquivos.' }));
    } else if (!filtered.length) {
      box.appendChild(h('div', { class: 'check-list-empty', text: 'Nenhum arquivo corresponde ao filtro.' }));
    } else {
      filtered.slice(0, 400).forEach(function (file) {
        const checkbox = h('input', { type: 'checkbox', checked: state.selected.has(file.id), 'aria-label': 'Incluir ' + file.rel_path });
        checkbox.addEventListener('change', function () {
          if (checkbox.checked) state.selected.add(file.id);
          else state.selected.delete(file.id);
          updateCount();
        });
        const notes = [labels.category[file.category] || file.category, file.sha256 ? 'hash disponível' : 'sem hash'];
        if (!file.available) notes.push('ausente');
        box.appendChild(h('label', { class: 'check-item' }, checkbox,
          h('span', { class: 'check-text' }, file.rel_path, h('span', { class: 'check-note', text: notes.join(' · ') }))
        ));
      });
      if (filtered.length > 400) box.appendChild(h('div', { class: 'check-list-empty', text: 'Mostrando 400 de ' + filtered.length + ' arquivos. Refine a busca.' }));
    }
    updateCount();
  }

  function renderVersions() {
    const loading = byId('versions-loading');
    const empty = byId('versions-empty');
    const list = byId('versions-list');
    loading.hidden = true;
    list.replaceChildren();
    if (!state.versions.length) {
      list.hidden = true;
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('version')),
        h('h2', { text: 'Nenhuma versão registrada' }),
        h('p', { text: 'Registre a primeira versão para fixar um marco com descrição, arquivos associados e hashes disponíveis.' }),
        h('button', { class: 'btn btn-primary', type: 'button', disabled: readOnly, onClick: openNewVersion }, 'Registrar primeira versão')
      );
      return;
    }
    empty.hidden = true;
    list.hidden = false;
    state.versions.forEach(function (version) {
      const fileList = h('ul', { class: 'file-link-list' });
      if (version.files.length) {
        version.files.forEach(function (file) {
          fileList.appendChild(h('li', {},
            h('span', { class: 'break', text: file.rel_path }),
            file.sha256 ? h('span', { class: 'hash-chip', title: file.sha256, text: shortHash(file.sha256) }) : badge('Sem hash', 'yellow'),
            file.size_bytes !== null && file.size_bytes !== undefined ? h('span', { class: 'small muted', text: formatBytes(file.size_bytes) }) : null
          ));
        });
      } else {
        fileList.appendChild(h('li', { class: 'muted', text: 'Nenhum arquivo associado a esta versão.' }));
      }
      const body = h('div', { class: 'version-body' },
        h('div', { class: 'details-block' }, h('span', { class: 'label', text: 'Descrição' }), h('p', { text: version.description || 'Não informada.' })),
        h('div', { class: 'details-block' }, h('span', { class: 'label', text: 'Alterações' }), h('p', { text: version.changes || 'Não informadas.' })),
        version.notes ? h('div', { class: 'details-block' }, h('span', { class: 'label', text: 'Observações' }), h('p', { text: version.notes })) : null,
        h('div', { class: 'details-block mb-0' },
          h('span', { class: 'label', text: 'Arquivos e hashes registrados (' + version.file_count + ' arquivo(s), ' + version.hashed_count + ' com hash)' }),
          fileList
        )
      );
      const details = h('details', { class: 'version-item' },
        h('summary', { class: 'version-summary' },
          h('div', { class: 'v-main' },
            h('div', { class: 'v-title' }, h('span', { text: version.name }), badge(labels.versionStatus[version.status] || version.status, toneFor(version.status)), badge(version.file_count + ' ' + plural(version.file_count, 'arquivo', 'arquivos'), 'gray'), version.hashed_count ? badge(version.hashed_count + ' com hash', 'blue') : badge('Sem hashes', 'yellow')),
            h('div', { class: 'v-meta', text: 'Data da versão: ' + formatDate(version.version_date) + ' · Registrada em ' + formatDateTime(version.created_at) })
          )
        ),
        body
      );
      list.appendChild(details);
    });
  }

  async function loadVersions() {
    byId('versions-loading').hidden = false;
    try {
      const data = await JH.api(projectUrl('/versions'));
      state.versions = data.versions;
      renderVersions();
    } catch (error) {
      byId('versions-loading').hidden = true;
      byId('versions-empty').hidden = false;
      byId('versions-empty').replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar as versões' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: loadVersions }, 'Tentar novamente')
      );
    }
  }

  function openNewVersion() {
    if (readOnly) return;
    form.reset();
    showFormError(form, '');
    state.selected = new Set();
    const today = new Date();
    const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    byId('version-date').value = localToday;
    byId('version-status').value = 'rascunho';
    byId('version-file-search').value = '';
    renderFileChecklist();
    openDialog(dialog, '#version-name');
  }

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (readOnly) return;
    showFormError(form, '');
    const payload = {
      name: byId('version-name').value.trim(),
      version_date: byId('version-date').value || null,
      status: byId('version-status').value,
      description: byId('version-description').value,
      changes: byId('version-changes').value,
      notes: byId('version-notes').value,
      file_ids: Array.from(state.selected)
    };
    const submit = byId('version-submit');
    await withBusy(submit, async function () {
      try {
        const version = await JH.api(projectUrl('/versions'), { method: 'POST', body: payload });
        closeDialog(dialog);
        toast('Versão "' + version.name + '" registrada com ' + version.file_count + ' ' + plural(version.file_count, 'arquivo', 'arquivos') + '.', 'success');
        await loadVersions();
      } catch (error) {
        showFormError(form, error.message);
        form.querySelector('.dialog-body').scrollTop = 0;
      }
    }, 'Registrando...');
  });

  byId('btn-new-version').addEventListener('click', openNewVersion);
  byId('version-file-search').addEventListener('input', renderFileChecklist);

  document.addEventListener('DOMContentLoaded', async function () {
    if (readOnly) byId('btn-new-version').disabled = true;
    await Promise.all([loadFiles(), loadVersions()]);
  });
})();
