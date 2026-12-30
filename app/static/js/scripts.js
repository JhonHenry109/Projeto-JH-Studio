(function () {
  'use strict';
  const { h, icon, toast, formatBytes, formatDateTime, confirmAction, withBusy, showFormError, projectId, projectUrl, pageUrl, plural } = window.JH;

  const readOnly = document.body.dataset.archived === '1';
  const state = { scripts: [], currentId: null };
  const byId = function (id) { return document.getElementById(id); };
  const form = byId('script-form');

  function renderList() {
    const list = byId('scripts-list');
    const loading = byId('scripts-loading');
    loading.hidden = true;
    list.replaceChildren();
    byId('scripts-count').textContent = state.scripts.length
      ? state.scripts.length + ' ' + plural(state.scripts.length, 'material importado', 'materiais importados')
      : 'Nenhum material importado';
    if (!state.scripts.length) {
      list.appendChild(h('div', { class: 'inline-empty' }, 'Importe um roteiro ou legenda acima para começar.'));
      return;
    }
    state.scripts.forEach(function (script) {
      const openBtn = h('button', {
        class: 'script-list-item' + (script.id === state.currentId ? ' active' : ''), type: 'button',
        'aria-current': script.id === state.currentId ? 'true' : null,
        onClick: function () { openScript(script.id); }
      },
        h('span', { class: 'item-body' },
          h('span', { class: 'item-title', text: script.filename }),
          h('span', { class: 'item-meta', text: script.kind.toUpperCase() + ' · ' + script.blocks.length + ' ' + plural(script.blocks.length, 'bloco', 'blocos') + ' · ' + formatBytes(script.size_bytes) + ' · ' + formatDateTime(script.created_at) })
        )
      );
      const delBtn = h('button', {
        class: 'icon-btn danger', type: 'button', title: 'Excluir material', 'aria-label': 'Excluir material ' + script.filename, disabled: readOnly,
        onClick: function () { deleteScript(script); }
      }, icon('trash'));
      list.appendChild(h('div', { class: 'script-row' }, openBtn, delBtn));
    });
  }

  async function openScript(id) {
    state.currentId = id;
    renderList();
    const detailCard = byId('script-detail-card');
    const emptyCard = byId('script-detail-empty');
    emptyCard.hidden = true;
    detailCard.hidden = false;
    const body = byId('script-detail');
    body.replaceChildren(h('div', { class: 'loading-state' }, h('span', { class: 'spinner', 'aria-hidden': 'true' }), h('span', { text: 'Abrindo material...' })));
    try {
      const script = await JH.api(projectUrl('/scripts/' + id));
      if (state.currentId !== id) return;
      byId('script-detail-title').textContent = script.filename;
      byId('script-detail-meta').textContent = script.kind.toUpperCase() + ' · ' + script.blocks.length + ' ' + plural(script.blocks.length, 'bloco', 'blocos') + ' · ' + formatBytes(script.size_bytes) + ' · importado em ' + formatDateTime(script.created_at);
      const find=byId('find-block');
      find.value='';
      find.oninput=()=>renderBlocks(script);
      renderBlocks(script);
    } catch (error) {
      body.replaceChildren(h('div', { class: 'inline-empty', text: error.message }));
      toast(error.message, 'error');
    }
  }

  function renderBlocks(script) {
    const body = byId('script-detail');
    body.replaceChildren();
    if (!script.blocks.length) {
      body.appendChild(h('div', { class: 'inline-empty', text: 'Nenhum bloco de referência neste material.' }));
      return;
    }
    if (script.kind === 'srt') {
      body.appendChild(h('p', { class: 'small muted', text: 'Blocos de legenda com tempos. Use um bloco como referência para preencher o formulário de cena.' }));
    } else {
      body.appendChild(h('p', { class: 'small muted', text: 'Parágrafos do roteiro. Arquivos TXT/MD não têm tempos; informe início e fim ao cadastrar a cena.' }));
    }
    const term=byId('find-block').value.trim().toLocaleLowerCase();
    const filtered=script.blocks.filter(b=>[b.index,b.text,b.start_label].join(' ').toLocaleLowerCase().includes(term));
    if (!filtered.length) {
      body.append(h('p',{class:'inline-empty',text:'Nenhum trecho corresponde à busca.'}));
      return;
    }
    const rows=JH.paginate(body,filtered,state,()=>renderBlocks(script),script.id+':'+term,50);
    rows.forEach(function (block) {
      const useBtn = h('button', {
        class: 'btn btn-secondary btn-sm', type: 'button', disabled: readOnly,
        title: readOnly ? 'Restaure o projeto para criar cenas.' : 'Abrir o formulário de cena com este trecho',
        onClick: function () { useAsReference(script, block); }
      }, icon('plus', 'icon icon-sm'), 'Usar como referência');
      const head = h('div', { class: 'script-block-head' },
        h('div', { class: 'inline' },
          h('span', { class: 'block-index', text: String(block.index) }),
          block.start_label ? h('span', { class: 'script-block-time', text: block.start_label + ' → ' + block.end_label }) : h('span', { class: 'small muted', text: 'Sem marcação de tempo' })
        ),
        useBtn
      );
      body.appendChild(h('article', { class: 'script-block' }, head, h('p', { class: 'script-block-text', text: block.text || '(bloco sem texto)' })));
    });
  }

  function useAsReference(script, block) {
    const reference = {
      project_id: projectId(),
      filename: script.filename,
      title: block.title || ('Trecho ' + block.index + ' — ' + script.filename),
      text: block.text || '',
      start_seconds: block.start_seconds,
      end_seconds: block.end_seconds
    };
    try {
      sessionStorage.setItem('jh_scene_reference', JSON.stringify(reference));
    } catch (error) {
      toast('Não foi possível guardar a referência no navegador: ' + error.message, 'error');
      return;
    }
    window.location.href = pageUrl('/cenas?nova=1');
  }

  async function deleteScript(script) {
    const ok = await confirmAction({
      title: 'Excluir material importado?',
      message: 'O material "' + script.filename + '" será removido do projeto. Cenas já cadastradas não são alteradas.',
      confirmLabel: 'Excluir material',
      danger: true
    });
    if (!ok) return;
    try {
      await JH.api(projectUrl('/scripts/' + script.id), { method: 'DELETE' });
      toast('Material "' + script.filename + '" excluído.', 'success');
      if (state.currentId === script.id) state.currentId = null;
      await loadScripts();
    } catch (error) { toast(error.message, 'error'); }
  }

  async function loadScripts() {
    byId('scripts-loading').hidden = false;
    byId('scripts-list').replaceChildren();
    try {
      const data = await JH.api(projectUrl('/scripts'));
      state.scripts = data.scripts;
      if (state.currentId && !state.scripts.some(function (item) { return item.id === state.currentId; })) state.currentId = null;
      if (!state.currentId && state.scripts.length) state.currentId = state.scripts[0].id;
      renderList();
      if (state.currentId) {
        await openScript(state.currentId);
      } else {
        byId('script-detail-card').hidden = true;
        byId('script-detail-empty').hidden = false;
      }
    } catch (error) {
      byId('scripts-loading').hidden = true;
      byId('scripts-count').textContent = 'Erro ao carregar';
      byId('scripts-list').replaceChildren(h('div', { class: 'inline-empty' },
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary btn-sm', type: 'button', onClick: loadScripts }, 'Tentar novamente')
      ));
      toast(error.message, 'error');
    }
  }

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (readOnly) return;
    showFormError(form, '');
    const input = byId('script-file');
    if (!input.files || !input.files[0]) {
      showFormError(form, 'Selecione um arquivo .srt, .txt ou .md para importar.');
      return;
    }
    const formData = new FormData();
    formData.append('file', input.files[0]);
    const submit = byId('script-submit');
    await withBusy(submit, async function () {
      try {
        const script = await JH.api(projectUrl('/scripts/import'), { method: 'POST', body: formData });
        form.reset();
        state.currentId = script.id;
        toast('Material "' + script.filename + '" importado com ' + script.blocks.length + ' ' + plural(script.blocks.length, 'bloco', 'blocos') + '.', 'success');
        await loadScripts();
      } catch (error) {
        showFormError(form, error.message);
      }
    }, 'Importando...');
  });

  document.addEventListener('DOMContentLoaded', function () {
    if (readOnly) {
      byId('script-submit').disabled = true;
      byId('script-file').disabled = true;
    }
    loadScripts();
  });
})();
