(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatPercent, formatDateTime, confirmAction, withBusy, showFormError, openDialog, closeDialog, formatDuration } = window.JH;

  const state = { demo: null };
  const byId = function (id) { return document.getElementById(id); };
  const dialog = byId('project-dialog');
  const form = byId('project-form');

  function renderDemoBar() {
    const bar = byId('demo-bar');
    const demo = state.demo;
    const loadBtn = byId('btn-load-demo');
    const removeBtn = byId('btn-remove-demo');
    if (!demo) { bar.hidden = true; return; }
    bar.hidden = false;
    bar.replaceChildren();
    const text = h('div', {});
    if (demo.loaded) {
      text.appendChild(h('strong', { text: 'Projeto demonstrativo carregado. ' }));
      text.appendChild(document.createTextNode('Os dados são fictícios e incluem alertas propositais. Você pode abrir, explorar e remover a demonstração sem afetar outros projetos.'));
      bar.appendChild(text);
      bar.appendChild(h('a', { class: 'btn btn-secondary btn-sm', href: '/projetos/' + demo.project_id + '/cenas' }, 'Abrir demonstração'));
    } else if (demo.files_available) {
      text.appendChild(h('strong', { text: 'Projeto demonstrativo disponível. ' }));
      text.appendChild(document.createTextNode('Carregue "A Última Sessão" para explorar todos os módulos com 16 cenas, versões, checkpoints, renderizações e alertas verificáveis.'));
      bar.appendChild(text);
    } else {
      text.appendChild(h('strong', { text: 'Arquivos demonstrativos ausentes. ' }));
      text.appendChild(document.createTextNode('Execute scripts/gerar_assets_demo.py para criá-los antes de carregar a demonstração.'));
      bar.appendChild(text);
    }
    loadBtn.hidden = demo.loaded || !demo.files_available;
    removeBtn.hidden = !demo.loaded;
  }

  async function refreshDemo() {
    state.demo = await JH.api('/api/demo');
    renderDemoBar();
  }

  function openProjectDialog(project) {
    form.reset();
    showFormError(form, '');
    byId('project-id').value = project ? project.id : '';
    byId('project-dialog-title').textContent = project ? 'Editar projeto' : 'Novo projeto';
    byId('project-submit').textContent = project ? 'Salvar alterações' : 'Criar projeto';
    if (project) {
      byId('project-name').value = project.name || '';
      byId('project-folder').value = project.folder_path || '';
      byId('project-description').value = project.description || '';
      byId('project-objectives').value = project.objectives || '';
      byId('project-status').value = project.status || 'planejamento';
      byId('project-fps').value = project.fps === null || project.fps === undefined ? '' : project.fps;
      byId('project-duration').value = project.planned_duration_seconds === null || project.planned_duration_seconds === undefined ? '' : project.planned_duration_seconds;
    } else {
      byId('project-status').value = 'planejamento';
    }
    openDialog(dialog, '#project-name');
  }

  async function archiveProject(project) {
    const ok = await confirmAction({
      title: 'Arquivar projeto?',
      message: 'O projeto "' + project.name + '" deixa de aparecer como ativo, mas seus dados e arquivos originais são preservados. Você poderá restaurá-lo depois.',
      confirmLabel: 'Arquivar projeto',
      danger: true
    });
    if (!ok) return;
    try {
      await JH.api('/api/projects/' + project.id + '/archive', { method: 'POST', body: {} });
      toast('Projeto arquivado. Nenhum arquivo original foi alterado.', 'success');
      await refreshDemo();
      await loadProjects();
    } catch (error) { toast(error.message, 'error'); }
  }

  async function restoreProject(project) {
    try {
      await JH.api('/api/projects/' + project.id + '/restore', { method: 'POST', body: {} });
      toast('Projeto restaurado e disponível novamente.', 'success');
      await refreshDemo();
      await loadProjects();
    } catch (error) { toast(error.message, 'error'); }
  }

  async function activateProject(project) {
    try {
      await JH.api('/api/active-project', { method: 'POST', body: { project_id: project.id } });
      toast('Projeto ativo alterado para "' + project.name + '".', 'success');
      window.location.reload();
    } catch (error) { toast(error.message, 'error'); }
  }

  function renderProjects(projects) {
    const grid = byId('projects-grid');
    const empty = byId('projects-empty');
    grid.replaceChildren();
    if (!projects.length) {
      grid.hidden = true;
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('folder')),
        h('h2', { text: byId('show-archived').checked ? 'Nenhum projeto cadastrado' : 'Nenhum projeto ativo' }),
        h('p', { text: 'Crie um projeto vazio ou carregue o projeto demonstrativo para explorar o JH Studio.' }),
        h('button', { class: 'btn btn-primary', type: 'button', onClick: function () { openProjectDialog(null); } }, 'Novo projeto')
      );
      return;
    }
    empty.hidden = true;
    grid.hidden = false;
    const activeId = JH.projectId();
    projects.slice().sort((a,b)=>Number(a.archived)-Number(b.archived) ||
      b.updated_at.localeCompare(a.updated_at)).forEach(function (project) {
      const percent = project.scene_count ? project.done_scene_count / project.scene_count * 100 : 0;
      const meta = h('div', { class: 'hero-meta mb-0' },
        badge(project.status_label || labels.projectStatus[project.status] || project.status, toneFor(project.status)),
        project.archived ? badge('Arquivado', 'gray') : null,
        project.demo_key ? badge('Demonstração', 'purple') : null,
        project.id === activeId && !project.archived ? badge('Projeto ativo', 'blue') : null
      );
      const actions = h('div', { class: 'project-card-foot' });
      if (!project.archived) {
        actions.appendChild(h('a', { class: 'btn btn-primary btn-sm', href: '/projetos/' + project.id + '/cenas' }, 'Abrir'));
        actions.appendChild(h('button', { class: 'btn btn-secondary btn-sm', type: 'button', onClick: function () { openProjectDialog(project); } }, 'Editar'));
        if (project.id !== activeId) {
          actions.appendChild(h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onClick: function () { activateProject(project); } }, 'Tornar ativo'));
        }
      } else {
        actions.appendChild(h('a', { class: 'btn btn-secondary btn-sm', href: '/projetos/' + project.id + '/cenas' }, 'Consultar'));
      }
      actions.appendChild(h('span', { class: 'spacer' }));
      if (project.archived) {
        actions.appendChild(h('button', { class: 'btn btn-secondary btn-sm', type: 'button', onClick: function () { restoreProject(project); } }, icon('refresh', 'icon icon-sm'), 'Restaurar'));
      } else {
        actions.appendChild(h('button', { class: 'btn btn-ghost btn-sm', type: 'button', 'aria-label': 'Arquivar ' + project.name, onClick: function () { archiveProject(project); } }, icon('archive', 'icon icon-sm'), 'Arquivar'));
      }

      const card = h('article', { class: 'project-card' + (project.archived ? ' archived' : '') },
        h('div', { class: 'project-card-top' },
          h('h2', { text: project.name }),
          meta
        ),
        h('p', { class: 'project-desc', text: project.description || 'Sem descrição cadastrada.' }),
        h('div', { class: 'project-folder', title: project.folder_path || 'Pasta não configurada' },
          project.folder_path ? project.folder_path : 'Pasta não configurada — abra Arquivos para definir.'
        ),
        h('div', { class: 'project-stats' },
          h('div', { class: 'project-stat' }, h('small', { text: 'Cenas' }), h('strong', { text: project.done_scene_count + ' / ' + project.scene_count + ' concluídas' })),
          h('div', { class: 'project-stat' }, h('small', { text: 'Arquivos' }), h('strong', { text: project.file_count + ' disponíveis' })),
          h('div', { class: 'project-stat' }, h('small', { text: 'Última versão' }), h('strong', { text: project.latest_version || 'Nenhuma' })),
          h('div', { class: 'project-stat' }, h('small', { text: 'FPS / Duração' }), h('strong', { text: (project.fps ? project.fps + ' fps' : '—') + ' · ' + formatDuration(project.planned_duration_seconds) }))
        ),
        h('progress', { class: 'progress-native green mini-progress', max: '100', value: String(percent), 'aria-label': 'Progresso por cenas: ' + formatPercent(project.scene_count ? Math.round(percent * 10) / 10 : null) }),
        h('div', { class: 'small muted', text: 'Progresso por cenas: ' + formatPercent(project.scene_count ? Math.round(percent * 10) / 10 : null) + ' · Atualizado em ' + formatDateTime(project.updated_at) }),
        actions
      );
      if (activeId===project.id) card.classList.add('current');
      card.dataset.search = [project.name,project.description,project.status_label].join(' ').toLocaleLowerCase();
      grid.appendChild(card);
    });
    filterProductions();
  }

  function filterProductions() {
    const term = byId('search-production').value.trim().toLocaleLowerCase();
    const cards = document.querySelectorAll('.project-card');
    let n=0;
    cards.forEach(card => {
      card.hidden = !card.dataset.search.includes(term);
      if (!card.hidden) n++;
    });
    byId('project-hits').textContent = cards.length ? (n ? n + ' de ' + cards.length : 'Sem resultados. Ajuste a busca.') : '';
  }
  byId('search-production').oninput = filterProductions;
  async function loadProjects() {
    const loading = byId('projects-loading');
    const errorBox = byId('projects-error');
    loading.hidden = false;
    errorBox.hidden = true;
    byId('projects-grid').hidden = true;
    byId('projects-empty').hidden = true;
    try {
      const include = byId('show-archived').checked ? '1' : '0';
      const data = await JH.api('/api/projects?include_archived=' + include);
      loading.hidden = true;
      renderProjects(data.projects);
    } catch (error) {
      loading.hidden = true;
      errorBox.hidden = false;
      errorBox.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar os projetos' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: loadProjects }, 'Tentar novamente')
      );
    }
  }

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    showFormError(form, '');
    const id = byId('project-id').value;
    const payload = {
      name: byId('project-name').value,
      folder_path: byId('project-folder').value.trim() || null,
      description: byId('project-description').value,
      objectives: byId('project-objectives').value,
      status: byId('project-status').value,
      fps: byId('project-fps').value === '' ? null : Number(byId('project-fps').value),
      planned_duration_seconds: byId('project-duration').value === '' ? null : Number(byId('project-duration').value)
    };
    const submit = byId('project-submit');
    await withBusy(submit, async function () {
      try {
        if (id) {
          await JH.api('/api/projects/' + id, { method: 'PUT', body: payload });
          toast('Projeto atualizado.', 'success');
        } else {
          const created = await JH.api('/api/projects', { method: 'POST', body: payload });
          await JH.api('/api/active-project', { method: 'POST', body: { project_id: created.id } });
          toast('Projeto criado e definido como ativo.', 'success');
        }
        closeDialog(dialog);
        await refreshDemo();
        await loadProjects();
      } catch (error) {
        showFormError(form, error.message);
      }
    }, id ? 'Salvando...' : 'Criando...');
  });

  byId('btn-new-project').addEventListener('click', function () { openProjectDialog(null); });

  byId('btn-load-demo').addEventListener('click', async function (event) {
    const btn = event.currentTarget;
    await withBusy(btn, async function () {
      try {
        const result = await JH.api('/api/demo/load', { method: 'POST', body: {} });
        toast('Projeto demonstrativo carregado com sucesso.', 'success');
        window.location.href = '/projetos/' + result.project_id + '/cenas';
      } catch (error) {
        toast(error.message, 'error');
      }
    }, 'Carregando...');
  });

  byId('btn-remove-demo').addEventListener('click', async function (event) {
    const btn = event.currentTarget;
    const ok = await confirmAction({
      title: 'Remover dados demonstrativos?',
      message: 'O projeto demonstrativo e seus registros serão apagados do banco. Os arquivos em demo/ e os demais projetos não são afetados.',
      confirmLabel: 'Remover demonstração',
      danger: true
    });
    if (!ok) return;
    await withBusy(btn, async function () {
      try {
        await JH.api('/api/demo', { method: 'DELETE' });
        toast('Dados demonstrativos removidos. Arquivos preservados.', 'success');
        await refreshDemo();
        await loadProjects();
      } catch (error) { toast(error.message, 'error'); }
    }, 'Removendo...');
  });

  byId('show-archived').addEventListener('change', loadProjects);

  document.addEventListener('DOMContentLoaded', async function () {
    try { await refreshDemo(); } catch (error) { toast(error.message, 'error'); }
    await loadProjects();
  });
})();
