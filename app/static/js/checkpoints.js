(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatDate, formatDateTime, formatDuration, formatPercent, formatBytes, withBusy, showFormError, openDialog, closeDialog, projectUrl, pageUrl, plural, shortHash } = window.JH;

  const readOnly = document.body.dataset.archived === '1';
  const state = { files: [], versions: [], checkpoints: [], selected: new Set() };
  const byId = function (id) { return document.getElementById(id); };
  const dialog = byId('checkpoint-dialog');
  const form = byId('checkpoint-form');
  const detailDialog = byId('checkpoint-detail-dialog');

  async function loadFiles() {
    try {
      const data = await JH.api(projectUrl('/files'));
      state.files = data.files;
    } catch (error) {
      state.files = [];
      toast('Não foi possível carregar os arquivos: ' + error.message, 'error');
    }
  }

  async function loadVersions() {
    try {
      const data = await JH.api(projectUrl('/versions'));
      state.versions = data.versions;
      fillVersionSelect();
      syncNewButton();
    } catch (error) {
      state.versions = [];
      toast('Não foi possível carregar as versões: ' + error.message, 'error');
    }
  }

  function syncNewButton() {
    const btn = byId('btn-new-checkpoint');
    btn.disabled = readOnly || state.versions.length === 0;
    btn.title = state.versions.length ? '' : 'Crie uma versão antes de registrar um checkpoint.';
  }

  function fillVersionSelect() {
    const select = byId('checkpoint-version');
    select.replaceChildren(h('option', { value: '' }, 'Selecione...'));
    state.versions.forEach(function (version) {
      select.appendChild(h('option', { value: String(version.id) }, version.name + ' — ' + version.file_count + ' ' + plural(version.file_count, 'arquivo', 'arquivos') + ' · ' + formatDate(version.version_date)));
    });
  }

  function updateCount() {
    byId('checkpoint-file-count').textContent = state.selected.size + ' ' + plural(state.selected.size, 'selecionado', 'selecionados');
  }

  function renderFileChecklist() {
    const box = byId('checkpoint-files-list');
    const term = byId('checkpoint-file-search').value.trim().toLowerCase();
    const filtered = state.files.filter(function (file) {
      return !term || file.rel_path.toLowerCase().includes(term) || file.name.toLowerCase().includes(term);
    });
    box.replaceChildren();
    if (!state.files.length) {
      box.appendChild(h('div', { class: 'check-list-empty', text: 'Nenhum arquivo inventariado neste projeto. O checkpoint pode ser registrado com manifesto vazio, mas não terá arquivos para verificar.' }));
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

  function verificationBadge(checkpoint) {
    const verification = checkpoint.last_verification;
    if (!verification) return badge('Não verificado', 'gray');
    const label = verification.overall_label || labels.verification[verification.overall] || verification.overall;
    return badge(label, toneFor(verification.overall));
  }

  function renderCheckpoints() {
    byId('checkpoints-loading').hidden = true;
    const card = byId('checkpoints-card');
    const empty = byId('checkpoints-empty');
    const tbody = byId('checkpoints-tbody');
    tbody.replaceChildren();
    if (!state.checkpoints.length) {
      card.hidden = true;
      empty.hidden = false;
      if (!state.versions.length) {
        empty.replaceChildren(
          h('span', { class: 'empty-icon' }, icon('flag')),
          h('h2', { text: 'Crie uma versão antes do primeiro checkpoint' }),
          h('p', { text: 'Todo checkpoint fica vinculado a uma versão existente. Registre uma versão e volte aqui.' }),
          h('a', { class: 'btn btn-primary', href: pageUrl('/versoes') }, 'Ir para Versões')
        );
      } else {
        empty.replaceChildren(
          h('span', { class: 'empty-icon' }, icon('flag')),
          h('h2', { text: 'Nenhum checkpoint registrado' }),
          h('p', { text: 'Registre um checkpoint para guardar o estado das cenas, o progresso, o manifesto de arquivos e os hashes disponíveis.' }),
          h('button', { class: 'btn btn-primary', type: 'button', disabled: readOnly, onClick: openNewCheckpoint }, 'Criar primeiro checkpoint')
        );
      }
      return;
    }
    empty.hidden = true;
    card.hidden = false;
    state.checkpoints.forEach(function (checkpoint) {
      const progress = checkpoint.progress || {};
      const percent = progress.percent_by_scenes;
      const progressCell = h('td', {},
        h('div', { class: 'cell-main', text: formatPercent(percent) }),
        h('div', { class: 'cell-sub', text: (progress.completed_scenes || 0) + ' de ' + (progress.total_scenes || 0) + ' cenas concluídas' }),
        h('progress', { class: 'progress-native green progress-small', max: '100', value: String(Math.max(0, Math.min(100, percent || 0))), 'aria-label': 'Progresso por cenas do checkpoint' })
      );
      const verifyBtn = h('button', {
        class: 'btn btn-secondary btn-sm', type: 'button', disabled: readOnly, title: readOnly ? 'Restaure o projeto para verificar e gravar o resultado.' : 'Comparar arquivos atuais com o manifesto',
        onClick: function () { verifyCheckpoint(checkpoint, verifyBtn); }
      }, icon('validation', 'icon icon-sm'), 'Verificar');
      const detailBtn = h('button', {
        class: 'btn btn-ghost btn-sm', type: 'button', onClick: function () { openDetails(checkpoint); }
      }, icon('eye', 'icon icon-sm'), 'Detalhes');
      const v = checkpoint.last_verification;
      const verificationCell = h('td', {},
        verificationBadge(checkpoint),
        v ? h('div', { class: 'cell-sub', text: formatDateTime(v.verified_at) }) : h('div', { class: 'cell-sub', text: 'Use Verificar para comparar com o disco.' })
      );
      const row = h('tr', {},
        h('td', {}, h('div', { class: 'cell-main', text: checkpoint.name }), checkpoint.notes ? h('div', { class: 'cell-sub', text: checkpoint.notes.slice(0, 90) + (checkpoint.notes.length > 90 ? '…' : '') }) : null),
        h('td', { class: 'break', text: checkpoint.version_name }),
        h('td', { class: 'nowrap', text: formatDateTime(checkpoint.created_at) }),
        progressCell,
        h('td', { class: 'nowrap' }, h('div', { class: 'cell-main', text: checkpoint.file_count + ' ' + plural(checkpoint.file_count, 'arquivo', 'arquivos') }), h('div', { class: 'cell-sub', text: checkpoint.hashed_count + ' com hash' })),
        verificationCell,
        h('td', { class: 'actions' }, h('div', { class: 'row-actions' }, verifyBtn, detailBtn))
      );
      tbody.appendChild(row);
    });
  }

  async function loadCheckpoints() {
    byId('checkpoints-loading').hidden = false;
    try {
      const data = await JH.api(projectUrl('/checkpoints'));
      state.checkpoints = data.checkpoints;
      renderCheckpoints();
    } catch (error) {
      byId('checkpoints-loading').hidden = true;
      const empty = byId('checkpoints-empty');
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar os checkpoints' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: loadCheckpoints }, 'Tentar novamente')
      );
    }
  }

  function openNewCheckpoint() {
    if (readOnly || !state.versions.length) return;
    form.reset();
    showFormError(form, '');
    state.selected = new Set();
    byId('checkpoint-file-search').value = '';
    byId('checkpoint-version').value = '';
    byId('checkpoint-version-note').textContent = 'Selecione uma versão para carregar os arquivos associados a ela. Você poderá marcar ou desmarcar arquivos antes de salvar.';
    renderFileChecklist();
    openDialog(dialog, '#checkpoint-name');
  }

  async function verifyCheckpoint(checkpoint, button) {
    await withBusy(button, async function () {
      try {
        const result = await JH.api(projectUrl('/checkpoints/' + checkpoint.id + '/verify'), { method: 'POST', body: {} });
        const verification = result.verification;
        let tone = 'info';
        if (verification.overall === 'integro') tone = 'success';
        else if (verification.overall === 'falha') tone = 'error';
        else if (verification.overall === 'parcial') tone = 'warning';
        toast('Checkpoint "' + checkpoint.name + '" verificado: ' + verification.overall_label + '.', tone);
        await loadCheckpoints();
      } catch (error) { toast(error.message, 'error'); }
    }, 'Verificando...');
  }

  function renderVerification(verification) {
    if (!verification) {
      return h('div', { class: 'inline-empty', text: 'Este checkpoint ainda não foi verificado. Use o botão Verificar na lista para comparar o manifesto com os arquivos atuais.' });
    }
    const counts = verification.counts || {};
    const wrap = h('div', {});
    wrap.appendChild(h('div', { class: 'banner mb-10 ' + (verification.overall === 'integro' ? 'banner-success' : (verification.overall === 'falha' ? 'banner-danger' : 'banner-warning')) },
      icon(verification.overall === 'integro' ? 'check' : 'alert'),
      h('div', {},
        h('strong', { text: verification.overall_label + '. ' }),
        document.createTextNode('Verificado em ' + formatDateTime(verification.verified_at) + '. ' +
          (counts.integro || 0) + ' íntegro(s), ' + (counts.alterado || 0) + ' alterado(s), ' + (counts.ausente || 0) + ' ausente(s), ' + (counts.sem_hash || 0) + ' sem hash.'),
        h('div', { class: 'small checkpoint-note', text: verification.scope_note || '' })
      )
    ));
    const tableWrap = h('div', { class: 'table-wrap table-box' });
    const table = h('table', { class: 'data-table compact' },
      h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Arquivo do manifesto'), h('th', { scope: 'col' }, 'Status'), h('th', { scope: 'col' }, 'SHA-256 registrado'), h('th', { scope: 'col' }, 'SHA-256 atual'))),
      h('tbody', {})
    );
    const tbody = table.querySelector('tbody');
    (verification.files || []).forEach(function (item) {
      tbody.appendChild(h('tr', {},
        h('td', { class: 'mono break', text: item.rel_path }),
        h('td', {}, badge(labels.verificationFile[item.status] || item.status, toneFor(item.status))),
        h('td', {}, item.sha256_registrado ? h('span', { class: 'hash-chip', title: item.sha256_registrado, text: shortHash(item.sha256_registrado) }) : h('span', { class: 'small muted', text: '—' })),
        h('td', {}, item.sha256_atual ? h('span', { class: 'hash-chip', title: item.sha256_atual, text: shortHash(item.sha256_atual) }) : h('span', { class: 'small muted', text: '—' }))
      ));
    });
    tableWrap.appendChild(table);
    wrap.appendChild(tableWrap);
    return wrap;
  }

  async function openDetails(checkpoint) {
    const title = byId('checkpoint-detail-title');
    const body = byId('checkpoint-detail-body');
    title.textContent = checkpoint.name;
    body.replaceChildren(h('div', { class: 'loading-state' }, h('span', { class: 'spinner', 'aria-hidden': 'true' }), h('span', { text: 'Abrindo checkpoint...' })));
    openDialog(detailDialog);
    try {
      const detail = await JH.api(projectUrl('/checkpoints/' + checkpoint.id));
      const progress = detail.progress || {};
      const percent = progress.percent_by_scenes;
      title.textContent = detail.name;
      body.replaceChildren();
      body.appendChild(h('div', { class: 'hero-meta mb-14' },
        badge('Versão ' + detail.version_name, 'blue'),
        verificationBadge(detail),
        badge('Criado em ' + formatDateTime(detail.created_at), 'gray'),
        badge(detail.file_count + ' ' + plural(detail.file_count, 'arquivo', 'arquivos') + ' no manifesto', 'gray')
      ));
      if (detail.notes) body.appendChild(h('div', { class: 'details-block' }, h('h3', {}, 'Observações'), h('p', { text: detail.notes })));
      body.appendChild(h('div', { class: 'details-block' },
        h('h3', {}, 'Progresso registrado'),
        h('div', { class: 'progress-label' }, h('span', { text: (progress.completed_scenes || 0) + ' de ' + (progress.total_scenes || 0) + ' cenas concluídas' }), h('strong', { text: formatPercent(percent) })),
        h('progress', { class: 'progress-native green progress-box', max: '100', value: String(Math.max(0, Math.min(100, percent || 0))), 'aria-label': 'Progresso por cenas registrado no checkpoint' }),
        h('p', { class: 'small muted mt-7', text: 'Cobertura temporal registrada: ' + (progress.temporal_percent === null || progress.temporal_percent === undefined ? 'Não disponível' : formatPercent(progress.temporal_percent) + ' (' + formatDuration(progress.covered_seconds) + ' de ' + formatDuration(progress.planned_duration_seconds) + ')') })
      ));
      const pendingBox = h('div', { class: 'details-block' }, h('h3', {}, 'Pendências registradas no checkpoint'));
      if (detail.pending && detail.pending.length) {
        const ul = h('ul', { class: 'details-list' });
        detail.pending.forEach(function (item) { ul.appendChild(h('li', { text: item })); });
        pendingBox.appendChild(ul);
      } else {
        pendingBox.appendChild(h('p', { class: 'muted', text: 'Nenhuma pendência registrada.' }));
      }
      if (detail.pending?.length) {
        pendingBox.classList.add('follow-up');
        pendingBox.append(h('a',{class:'btn btn-secondary btn-sm',href:JH.pageUrl('/validacao')},'Conferir validação atual'));
      }
      body.appendChild(pendingBox);

      body.appendChild(h('div', { class: 'details-block' },
        h('h3', {}, 'Estado das cenas no momento do checkpoint'),
        (function () {
          if (!detail.scene_snapshot.length) return h('div', { class: 'inline-empty', text: 'Nenhuma cena existia quando este checkpoint foi criado.' });
          const wrap = h('div', { class: 'table-wrap table-box' });
          const table = h('table', { class: 'data-table compact' },
            h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Código'), h('th', { scope: 'col' }, 'Título'), h('th', { scope: 'col' }, 'Capítulo'), h('th', { scope: 'col' }, 'Intervalo'), h('th', { scope: 'col' }, 'Estado'), h('th', { scope: 'col' }, 'Arquivos'))),
            h('tbody', {})
          );
          const tbody = table.querySelector('tbody');
          detail.scene_snapshot.forEach(function (scene) {
            tbody.appendChild(h('tr', {},
              h('td', {}, badge(scene.code, 'blue')),
              h('td', { text: scene.title }),
              h('td', { class: 'break', text: scene.chapter }),
              h('td', { class: 'nowrap', text: formatDuration(scene.start_seconds) + ' → ' + formatDuration(scene.end_seconds) }),
              h('td', {}, badge(labels.sceneStatus[scene.status] || scene.status, toneFor(scene.status))),
              h('td', { text: String(scene.file_count) })
            ));
          });
          wrap.appendChild(table);
          return wrap;
        })()
      ));

      body.appendChild(h('div', { class: 'details-block' },
        h('h3', {}, 'Manifesto de arquivos'),
        (function () {
          if (!detail.files.length) return h('div', { class: 'inline-empty', text: 'Manifesto vazio.' });
          const wrap = h('div', { class: 'table-wrap table-box' });
          const table = h('table', { class: 'data-table compact' },
            h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Arquivo (caminho relativo)'), h('th', { scope: 'col' }, 'Tamanho'), h('th', { scope: 'col' }, 'Hash registrado no checkpoint'))),
            h('tbody', {})
          );
          const tbody = table.querySelector('tbody');
          detail.files.forEach(function (file) {
            tbody.appendChild(h('tr', {},
              h('td', { class: 'mono break', text: file.rel_path }),
              h('td', { class: 'nowrap', text: formatBytes(file.size_bytes) }),
              h('td', {}, file.sha256 ? h('span', { class: 'hash-chip', title: file.sha256, text: shortHash(file.sha256) }) : badge('Sem hash', 'yellow'))
            ));
          });
          wrap.appendChild(table);
          return wrap;
        })()
      ));

      body.appendChild(h('div', { class: 'details-block mb-0' },
        h('h3', {}, 'Última verificação de integridade'),
        renderVerification(detail.last_verification)
      ));
    } catch (error) {
      body.replaceChildren(h('div', { class: 'inline-empty' }, h('p', { text: error.message }), h('button', { class: 'btn btn-secondary btn-sm', type: 'button', onClick: function () { openDetails(checkpoint); } }, 'Tentar novamente')));
    }
  }

  byId('btn-new-checkpoint').addEventListener('click', openNewCheckpoint);
  byId('checkpoint-file-search').addEventListener('input', renderFileChecklist);
  byId('checkpoint-version').addEventListener('change', function () {
    const id = Number(byId('checkpoint-version').value);
    const version = state.versions.find(function (item) { return item.id === id; });
    const note = byId('checkpoint-version-note');
    if (!version) {
      state.selected = new Set();
      note.textContent = 'Selecione uma versão para carregar os arquivos associados a ela. Você poderá marcar ou desmarcar arquivos antes de salvar.';
    } else {
      state.selected = new Set(version.file_ids || []);
      note.textContent = version.file_count
        ? version.file_count + ' arquivo(s) da versão "' + version.name + '" foram marcados. Você pode ajustar a seleção. ' + version.hashed_count + ' têm hash registrado na versão.'
        : 'A versão "' + version.name + '" não tem arquivos associados. Marque manualmente os arquivos que devem entrar no manifesto.';
    }
    renderFileChecklist();
  });

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (readOnly) return;
    showFormError(form, '');
    const versionId = byId('checkpoint-version').value;
    if (!versionId) {
      showFormError(form, 'Selecione a versão correspondente ao checkpoint.');
      return;
    }
    const payload = {
      name: byId('checkpoint-name').value.trim(),
      version_id: Number(versionId),
      notes: byId('checkpoint-notes').value,
      file_ids: Array.from(state.selected)
    };
    const submit = byId('checkpoint-submit');
    await withBusy(submit, async function () {
      try {
        const checkpoint = await JH.api(projectUrl('/checkpoints'), { method: 'POST', body: payload });
        closeDialog(dialog);
        toast('Checkpoint "' + checkpoint.name + '" registrado com ' + checkpoint.file_count + ' ' + plural(checkpoint.file_count, 'arquivo', 'arquivos') + ' no manifesto.', 'success');
        await loadCheckpoints();
      } catch (error) {
        showFormError(form, error.message);
        form.querySelector('.dialog-body').scrollTop = 0;
      }
    }, 'Registrando...');
  });

  document.addEventListener('DOMContentLoaded', async function () {
    await Promise.all([loadFiles(), loadVersions()]);
    await loadCheckpoints();
  });
})();
