(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatDuration, formatSeconds, formatDateTime, toLocalInput, fromLocalInput, confirmAction, withBusy, showFormError, openDialog, closeDialog, statusSelect, projectUrl, plural } = window.JH;

  const readOnly = document.body.dataset.archived === '1';
  const state = { renders: [], scenes: [] };
  const byId = function (id) { return document.getElementById(id); };
  const dialog = byId('render-dialog');
  const form = byId('render-form');

  async function loadScenes() {
    try {
      const data = await JH.api(projectUrl('/scenes'));
      state.scenes = data.scenes;
      const select = byId('render-scene');
      const current = select.value;
      select.replaceChildren(h('option', { value: '' }, 'Sem cena (projeto)'));
      state.scenes.forEach(function (scene) {
        select.appendChild(h('option', { value: String(scene.id) }, scene.code + ' — ' + scene.title));
      });
      if (Array.from(select.options).some(function (option) { return option.value === current; })) select.value = current;
    } catch (error) {
      state.scenes = [];
      toast('Não foi possível carregar as cenas: ' + error.message, 'error');
    }
  }

  function inspectionCell(render) {
    const tone = toneFor(render.inspection_status);
    const message = render.inspection_message || 'Ainda não inspecionado.';
    const inspectedAt = render.inspected_at ? formatDateTime(render.inspected_at) : null;
    return h('td', {},
      badge(render.inspection_label || labels.inspection[render.inspection_status] || render.inspection_status, tone),
      h('div', { class: 'cell-sub', title: message, text: message.length > 92 ? message.slice(0, 92) + '…' : message }),
      inspectedAt ? h('div', { class: 'cell-sub', text: 'Inspecionado em ' + inspectedAt }) : null
    );
  }

  const filter=byId('render-filter');
  for (const [value,text] of Object.entries(labels.renderStatus)) filter.append(h('option',{value,text}));
  filter.onchange=renderRenders;
  function renderRenders() {
    const rows=state.renders;
    byId('render-states').hidden=!rows.length;
    byId('renders-loading').hidden = true;
    const card = byId('renders-card');
    const empty = byId('renders-empty');
    const tbody = byId('renders-tbody');
    tbody.replaceChildren();
    if (!state.renders.length) {
      card.hidden = true;
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('render')),
        h('h2', { text: 'Nenhuma renderização registrada' }),
        h('p', { text: 'Registre uma renderização planejada, em andamento, concluída, falhou ou cancelada. O estado é sempre informado por você.' }),
        h('button', { class: 'btn btn-primary', type: 'button', disabled: readOnly, onClick: function () { openRenderDialog(null); } }, 'Registrar primeira renderização')
      );
      return;
    }
    empty.hidden = true;
    card.hidden = false;
    const visible=rows.filter(row=>!filter.value || row.status===filter.value);
    const counts=Object.keys(labels.renderStatus).map(key=>{
      const n=rows.filter(row=>row.status===key).length;
      return n ? h('span',{class:'roll '+key},h('b',{text:String(n)}),labels.renderStatus[key]) : null;
    });
    byId('render-stats').replaceChildren(...counts.filter(Boolean));
    if (!visible.length) tbody.append(h('tr',{},h('td',{colspan:8,text:'Nenhum registro neste estado. Selecione Todos para voltar.'})));
    JH.paginate(card,visible,state,renderRenders,filter.value).forEach(function (render) {
      const select = statusSelect(render.status, Object.keys(labels.renderStatus), labels.renderStatus, { 'aria-label': 'Alterar estado da renderização de ' + (render.scene_code || 'projeto') });
      select.disabled = readOnly;
      select.addEventListener('change', async function () {
        const previous = render.status;
        select.disabled = true;
        try {
          await JH.api(projectUrl('/renders/' + render.id + '/status'), { method: 'PATCH', body: { status: select.value } });
          toast('Estado da renderização alterado para ' + labels.renderStatus[select.value] + '.', 'success');
          await loadRenders();
        } catch (error) {
          select.value = previous;
          select.className = 'status-select status-' + previous;
          select.disabled = readOnly;
          toast(error.message, 'error');
        }
      });
      const inspectBtn = h('button', {
        class: 'icon-btn', type: 'button', title: 'Reinspecionar arquivo de saída com FFprobe', 'aria-label': 'Reinspecionar renderização de ' + (render.scene_code || 'projeto'),
        disabled: readOnly, onClick: function () { inspectRender(render, inspectBtn); }
      }, icon('refresh'));
      const editBtn = h('button', { class: 'icon-btn', type: 'button', title: 'Editar renderização', 'aria-label': 'Editar renderização de ' + (render.scene_code || 'projeto'), disabled: readOnly, onClick: function () { openRenderDialog(render); } }, icon('edit'));
      const delBtn = h('button', { class: 'icon-btn danger', type: 'button', title: 'Excluir registro', 'aria-label': 'Excluir renderização de ' + (render.scene_code || 'projeto'), disabled: readOnly, onClick: function () { deleteRender(render); } }, icon('trash'));

      let periodText = '—';
      if (render.started_at && render.finished_at) periodText = formatDateTime(render.started_at) + ' → ' + formatDateTime(render.finished_at);
      else if (render.started_at) periodText = 'Início: ' + formatDateTime(render.started_at);
      else if (render.finished_at) periodText = 'Conclusão: ' + formatDateTime(render.finished_at);

      const reported = render.reported_duration_seconds === null || render.reported_duration_seconds === undefined
        ? '—'
        : formatDuration(render.reported_duration_seconds) + ' (' + formatSeconds(render.reported_duration_seconds) + ')';

      const row = h('tr', {class:'render-row '+render.status},
        h('td', {}, render.scene_code
          ? h('div', {}, badge(render.scene_code, 'blue'), h('div', { class: 'cell-sub', text: render.scene_title || '' }))
          : h('span', { class: 'small muted', text: 'Sem cena' })),
        h('td', {}, render.output_rel_path ? h('span', { class: 'mono break', text: render.output_rel_path }) : h('span', { class: 'small muted', text: 'Não informado' })),
        h('td', { class: 'break', text: render.tool || '—' }),
        h('td', { class: 'small', text: periodText }),
        h('td', {}, select),
        h('td', { class: 'nowrap' }, h('span', { class: 'small', text: reported })),
        inspectionCell(render),
        h('td', { class: 'actions' }, h('div', { class: 'row-actions' }, inspectBtn, editBtn, delBtn))
      );
      tbody.appendChild(row);
    });
  }

  async function loadRenders() {
    byId('renders-loading').hidden = false;
    try {
      const data = await JH.api(projectUrl('/renders'));
      state.renders = data.renders;
      renderRenders();
    } catch (error) {
      byId('renders-loading').hidden = true;
      const empty = byId('renders-empty');
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar as renderizações' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: loadRenders }, 'Tentar novamente')
      );
    }
  }

  function fillRenderForm(render) {
    byId('render-id').value = render ? render.id : '';
    byId('render-dialog-title').textContent = render ? 'Editar renderização' : 'Nova renderização';
    byId('render-submit').textContent = render ? 'Salvar alterações' : 'Salvar renderização';
    byId('render-scene').value = render && render.scene_id ? String(render.scene_id) : '';
    byId('render-output').value = render ? render.output_rel_path || '' : '';
    byId('render-tool').value = render ? render.tool || '' : '';
    byId('render-status').value = render ? render.status : 'planejada';
    byId('render-started').value = render ? toLocalInput(render.started_at) : '';
    byId('render-finished').value = render ? toLocalInput(render.finished_at) : '';
    byId('render-duration').value = render && render.reported_duration_seconds !== null && render.reported_duration_seconds !== undefined ? render.reported_duration_seconds : '';
    byId('render-notes').value = render ? render.notes || '' : '';
  }

  function openRenderDialog(render) {
    if (readOnly) return;
    form.reset();
    showFormError(form, '');
    fillRenderForm(render);
    openDialog(dialog, '#render-scene');
  }

  async function inspectionToast(render) {
    const tone = render.inspection_status === 'aprovado' ? 'success' : (render.inspection_status === 'nao_verificado' ? 'info' : 'warning');
    toast('Inspeção: ' + (render.inspection_label || render.inspection_status) + '. ' + (render.inspection_message || ''), tone);
  }

  async function inspectRender(render, button) {
    await withBusy(button, async function () {
      try {
        const updated = await JH.api(projectUrl('/renders/' + render.id + '/inspect'), { method: 'POST', body: {} });
        await inspectionToast(updated);
        await loadRenders();
      } catch (error) { toast(error.message, 'error'); }
    }, '');
  }

  async function deleteRender(render) {
    const ok = await confirmAction({
      title: 'Excluir registro de renderização?',
      message: 'O registro de ' + (render.scene_code || 'projeto') + ' será removido. O arquivo de saída e os demais dados não são alterados.',
      confirmLabel: 'Excluir registro',
      danger: true
    });
    if (!ok) return;
    try {
      await JH.api(projectUrl('/renders/' + render.id), { method: 'DELETE' });
      toast('Registro de renderização excluído.', 'success');
      await loadRenders();
    } catch (error) { toast(error.message, 'error'); }
  }

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (readOnly) return;
    showFormError(form, '');
    const id = byId('render-id').value;
    const payload = {
      scene_id: byId('render-scene').value ? Number(byId('render-scene').value) : null,
      output_rel_path: byId('render-output').value.trim(),
      tool: byId('render-tool').value,
      status: byId('render-status').value,
      started_at: fromLocalInput(byId('render-started').value),
      finished_at: fromLocalInput(byId('render-finished').value),
      reported_duration_seconds: byId('render-duration').value === '' ? null : Number(byId('render-duration').value),
      notes: byId('render-notes').value
    };
    const submit = byId('render-submit');
    await withBusy(submit, async function () {
      try {
        const saved = id
          ? await JH.api(projectUrl('/renders/' + id), { method: 'PUT', body: payload })
          : await JH.api(projectUrl('/renders'), { method: 'POST', body: payload });
        closeDialog(dialog);
        const tone = saved.inspection_status === 'aprovado' ? 'success' : (saved.inspection_status === 'nao_verificado' ? 'info' : 'warning');
        toast((id ? 'Renderização atualizada. ' : 'Renderização registrada. ') + 'Inspeção: ' + (saved.inspection_label || saved.inspection_status) + '. ' + (saved.inspection_message || ''), tone);
        await loadRenders();
      } catch (error) {
        showFormError(form, error.message);
        form.querySelector('.dialog-body').scrollTop = 0;
      }
    }, id ? 'Salvando...' : 'Registrando...');
  });

  byId('btn-new-render').addEventListener('click', function () { openRenderDialog(null); });

  document.addEventListener('DOMContentLoaded', async function () {
    if (readOnly) byId('btn-new-render').disabled = true;
    await Promise.all([loadScenes(), loadRenders()]);
  });
})();
