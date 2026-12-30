(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatDuration, formatBytes, formatPercent, formatDate, formatDateTime, plural } = window.JH;

  const STATUS_COLORS = { concluida: 'green', em_producao: '', em_revisao: 'purple', bloqueada: 'red', planejada: 'gray' };
  const CATEGORY_COLORS = ['', 'green', 'purple', 'yellow', 'gray', 'red', ''];

  function byId(id) { return document.getElementById(id); }

  function setProgress(barId, percent) {
    const bar = byId(barId);
    if (!bar) return;
    const value = percent === null || percent === undefined ? 0 : Math.max(0, Math.min(100, Number(percent)));
    bar.value = value;
  }

  function renderCharts(data) {
    const statusBox = byId('status-chart');
    const statuses = data.cenas_por_estado || [];
    const maxStatus = Math.max(1, ...statuses.map(function (item) { return item.total; }));
    if (!statuses.some(function (item) { return item.total > 0; })) {
      statusBox.replaceChildren(h('div', { class: 'inline-empty', text: 'Nenhuma cena cadastrada neste projeto.' }));
    } else {
      const list = h('div', { class: 'chart-list' });
      statuses.forEach(function (item) {
        const bar = h('progress', { class: 'progress-native chart-progress ' + (STATUS_COLORS[item.status] || ''), max: '100', value: String(item.total / maxStatus * 100), 'aria-label': item.label });
        list.appendChild(h('div', { class: 'chart-row' },
          h('span', { class: 'chart-name', title: item.label, text: item.label }),
          bar,
          h('span', { class: 'chart-count', text: String(item.total) })
        ));
      });
      statusBox.replaceChildren(list);
    }

    const categoryBox = byId('category-chart');
    const categories = data.arquivos_por_categoria || [];
    if (!categories.length) {
      categoryBox.replaceChildren(h('div', { class: 'inline-empty', text: 'Nenhum arquivo disponível no inventário. Configure a pasta e atualize o inventário.' }));
    } else {
      const maxCategory = Math.max(1, ...categories.map(function (item) { return item.total; }));
      const list = h('div', { class: 'chart-list' });
      categories.forEach(function (item, index) {
        const bar = h('progress', { class: 'progress-native chart-progress ' + CATEGORY_COLORS[index % CATEGORY_COLORS.length], max: '100', value: String(item.total / maxCategory * 100), 'aria-label': item.label });
        list.appendChild(h('div', { class: 'chart-row' },
          h('span', { class: 'chart-name', title: item.label, text: item.label }),
          bar,
          h('span', { class: 'chart-count', text: String(item.total) })
        ));
      });
      categoryBox.replaceChildren(list);
    }
  }

  function renderAlerts(data) {
    const box = byId('dashboard-alerts');
    const alerts = data.indicadores.alertas;
    const sub = byId('alerts-sub');
    if (alerts.id === null) {
      sub.textContent = 'Nenhuma validação executada para este projeto.';
      box.replaceChildren(h('div', { class: 'empty-inline' },
        h('p', { text: 'O estado do projeto ainda é Não verificado. Execute a validação para gerar os alertas reais.' }),
        h('a', { class: 'btn btn-secondary btn-sm', href: JH.pageUrl('/validacao') }, 'Executar validação')
      ));
      return;
    }
    sub.textContent = 'Executada em ' + formatDateTime(alerts.ran_at) + ' · ' + alerts.errors + ' erro(s) e ' + alerts.warnings + ' aviso(s).';
    if (!alerts.issues.length) {
      box.replaceChildren(h('div', { class: 'banner banner-success mb-0' }, icon('check'),
        h('div', {}, h('strong', { text: 'Nenhum alerta na última validação.' }), ' As regras executadas não encontraram erros nem avisos.')
      ));
      return;
    }
    const list = h('div', { class: 'issue-list' });
    alerts.issues.forEach(function (issue) {
      list.appendChild(h('article', { class: 'issue sev-' + issue.severity },
        h('div', { class: 'issue-head' },
          h('div', { class: 'issue-title' }, badge(labels.severity[issue.severity] || issue.severity, toneFor(issue.severity)), h('span', { text: issue.title })),
          issue.entity_label ? h('span', { class: 'small muted break', text: issue.entity_label }) : null
        ),
        h('p', { class: 'issue-desc mb-0', text: issue.description })
      ));
    });
    if (alerts.issues_total > alerts.issues.length) {
      list.appendChild(h('p', { class: 'small muted mb-0' },
        'Mostrando ' + alerts.issues.length + ' de ' + alerts.issues_total + ' ocorrências. ',
        h('a', { href: JH.pageUrl('/validacao') }, 'Ver todas')
      ));
    }
    box.replaceChildren(list);
  }

  const ACTIVITY_ICONS = {
    projeto: 'folder', cena: 'scenes', roteiro: 'doc', inventario: 'files', hash: 'hash',
    versao: 'version', checkpoint: 'flag', renderizacao: 'render', validacao: 'validation', demonstracao: 'info', sequencia: 'scenes'
  };

  function renderActivities(data) {
    const box = byId('dashboard-activities');
    if (!data.atividades.length) {
      box.replaceChildren(h('div', { class: 'inline-empty', text: 'Nenhuma atividade registrada para este projeto ainda.' }));
      return;
    }
    const list = h('ul', { class: 'activity-list' });
    data.atividades.forEach(function (activity) {
      list.appendChild(h('li', { class: 'activity-item' },
        h('span', { class: 'activity-icon' }, icon(ACTIVITY_ICONS[activity.kind] || 'info', 'icon icon-sm')),
        h('div', { class: 'activity-body' },
          h('div', { class: 'activity-message', text: activity.message }),
          h('div', { class: 'activity-time', text: formatDateTime(activity.created_at) })
        )
      ));
    });
    box.replaceChildren(list);
  }

  function production(ind, ctx) {
    const missing = ind.arquivos_registros - ind.arquivos_inventariados;
    const r = ind.renderizacoes;
    const summary = ind.alertas;
    const tracks = [
      ['Roteiro','doc','roteiros',ctx.roteiros + (ctx.roteiros===1?' material':' materiais')],
      ['Cenas','scenes','cenas',ind.cenas_concluidas + ' de ' + ind.cenas_total + ' prontas'],
      ['Arquivos','files','arquivos',missing ? missing + (missing === 1 ? ' ausente' : ' ausentes') : ind.arquivos_inventariados + ' disponíveis',missing],
      ['Versões','version','versoes',ctx.versoes + ' registradas'],
      ['Renderização','render','renderizacoes',r.total ? (r.por_estado.concluida || 0) + ' de ' + r.total + ' concluídas' : 'Sem registros',r.por_estado.falhou],
      ['Entrega','report','relatorios','Gerar relatório']
    ];
    document.querySelector('.pipeline').replaceChildren(...tracks.map(([title,svg,url,note,warn]) =>
      h('a',{href:JH.pageUrl('/'+url),class:warn ? 'attention' : ''},
        icon(svg),h('strong',{text:title}),h('span',{text:note}))));
    const scene=ctx.cena;
    const file=ctx.arquivo;
    const check=summary.id ? (summary.errors + ' erros · ' + summary.warnings + ' avisos') : 'Executar validação';
    const jump=(heading,text,sub,target) => h('a',{href:JH.pageUrl(target)},
      h('span',{class:'eyebrow',text:heading}),h('strong',{text}),h('span',{text:sub}));
    document.querySelector('.resume').replaceChildren(
      jump('Última atualização de cena',scene ? scene.code + ' · ' + scene.title : 'Criar primeira cena',
        scene ? labels.sceneStatus[scene.status] + ' · ' + formatDateTime(scene.updated_at) : 'Abrir cenas',
        scene ? '/cenas#cena-'+scene.id : '/cenas'),
      jump('Mais recente no inventário',file?.name || 'Ver arquivos',file ? formatDateTime(file.modified_at) : 'Sem data de modificação','/arquivos'),
      jump('Validação registrada', check, summary.id ? formatDateTime(summary.ran_at) : 'Verificar a integridade','/validacao'),
      jump('Próxima revisão',ctx.bloqueios ? ctx.bloqueios + (ctx.bloqueios===1?' cena bloqueada':' cenas bloqueadas') : 'Conferir versões',
        ctx.bloqueios ? 'Ver impedimentos' : 'Revisar alterações',ctx.bloqueios ? '/cenas#bloqueadas' : '/versoes')
    );
  }

  function render(data) {
    byId('dashboard-loading').hidden = true;
    if (!data.projeto_ativo) {
      const empty = byId('dashboard-empty');
      empty.hidden = false;
      const archived = data.totais.projetos_arquivados;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('dashboard')),
        h('h2', { text: archived ? 'Nenhum projeto ativo no momento' : 'Comece pelo primeiro projeto' }),
        h('p', { text: archived
          ? 'Existem ' + archived + ' projeto(s) arquivado(s). Restaure um projeto em Projetos ou crie um novo para ver os indicadores.'
          : 'Crie um projeto, defina uma pasta autorizada e cadastre cenas. Você também pode carregar o projeto demonstrativo em Projetos.' }),
        h('a', { class: 'btn btn-primary', href: '/projetos' }, 'Ir para Projetos')
      );
      return;
    }
    byId('dashboard-content').hidden = false;
    const project = data.projeto_ativo;
    const ind = data.indicadores;
    byId('link-scenes').href = JH.pageUrl('/cenas');
    byId('link-files').href = JH.pageUrl('/arquivos');
    byId('link-validation').href = JH.pageUrl('/validacao');

    const heroMeta = h('div', { class: 'hero-meta' },
      badge(project.estado_label, toneFor(project.estado)),
      project.demonstracao ? badge('Dados fictícios de demonstração', 'purple') : null,
      badge(project.fps ? project.fps + ' fps' : 'FPS não informado', 'gray'),
      badge('Planejado: ' + (project.duracao_planejada_segundos ? formatDuration(project.duracao_planejada_segundos) : 'não informado'), 'gray')
    );
    const hero = byId('project-hero');
    hero.replaceChildren(
      h('div', { class: 'min-w-0' },
        heroMeta,
        h('h2', { text: project.nome }),
        h('p', { text: project.descricao || 'Projeto sem descrição cadastrada.' })
      ),
      h('a', { class: 'btn btn-primary', href: JH.pageUrl('/cenas') }, 'Abrir projeto', icon('play', 'icon icon-sm')),
      h('a',{class:'manage',href:'/projetos'}, 'Gerenciar projetos')
    );

    byId('m-projects').textContent = String(data.totais.projetos_ativos);
    byId('m-projects-sub').textContent = data.totais.projetos_arquivados
      ? data.totais.projetos_arquivados + ' ' + plural(data.totais.projetos_arquivados, 'arquivado', 'arquivados')
      : 'Nenhum projeto arquivado';

    byId('m-scenes').textContent = ind.cenas_concluidas + ' / ' + ind.cenas_total;
    byId('m-scenes-sub').textContent = ind.cenas_total
      ? ind.cenas_concluidas + ' ' + plural(ind.cenas_concluidas, 'concluída', 'concluídas') + ' de ' + ind.cenas_total + ' ' + plural(ind.cenas_total, 'cena', 'cenas')
      : 'Nenhuma cena cadastrada';

    byId('m-progress-count').textContent = formatPercent(ind.progresso_cenas_percent);
    byId('m-progress-count-sub').textContent = ind.cenas_total
      ? ind.cenas_concluidas + ' de ' + ind.cenas_total + ' ' + plural(ind.cenas_total, 'cena concluída', 'cenas concluídas')
      : 'Cadastre cenas para calcular';
    setProgress('m-progress-count-bar', ind.progresso_cenas_percent);

    byId('m-progress-time').textContent = formatPercent(ind.progresso_temporal_percent);
    let timeSub;
    if (ind.progresso_temporal_percent === null) {
      timeSub = project.duracao_planejada_segundos ? 'Sem cenas com intervalo válido' : 'Duração planejada não informada';
    } else {
      timeSub = formatDuration(ind.tempo_coberto_segundos) + ' cobertos de ' + formatDuration(project.duracao_planejada_segundos);
    }
    byId('m-progress-time-sub').textContent = timeSub;
    setProgress('m-progress-time-bar', ind.progresso_temporal_percent);

    byId('m-files').textContent = String(ind.arquivos_inventariados);
    byId('m-files-sub').textContent = ind.arquivos_registros
      ? ind.arquivos_registros + ' ' + plural(ind.arquivos_registros, 'registro', 'registros') + ' · ' + ind.arquivos_com_hash + ' com hash'
      : 'Nenhum arquivo inventariado';

    byId('m-storage').textContent = ind.arquivos_inventariados ? formatBytes(ind.armazenamento_bytes) : '—';
    byId('m-storage-sub').textContent = ind.arquivos_inventariados
      ? 'Soma dos arquivos disponíveis no inventário'
      : 'Sem arquivos disponíveis para somar';

    byId('m-version').textContent = ind.ultima_versao ? ind.ultima_versao.nome : 'Nenhuma versão';
    byId('m-version-sub').textContent = ind.ultima_versao
      ? formatDate(ind.ultima_versao.data) + ' · ' + ind.ultima_versao.file_count + ' ' + plural(ind.ultima_versao.file_count, 'arquivo', 'arquivos') + ' · ' + (labels.versionStatus[ind.ultima_versao.status] || ind.ultima_versao.status)
      : 'Registre uma versão para acompanhar marcos';

    byId('m-checkpoint').textContent = ind.ultimo_checkpoint ? ind.ultimo_checkpoint.nome : 'Nenhum checkpoint';
    byId('m-checkpoint-sub').textContent = ind.ultimo_checkpoint
      ? formatDateTime(ind.ultimo_checkpoint.criado_em) + ' · ' + ind.ultimo_checkpoint.file_count + ' no manifesto'
      : 'Crie um checkpoint a partir de uma versão';

    production(ind, data.retomada);
    renderCharts(data);
    renderAlerts(data);
    renderActivities(data);
  }

  async function init() {
    try {
      const data = await JH.api('/api/dashboard');
      render(data);
    } catch (error) {
      byId('dashboard-loading').hidden = true;
      const box = byId('dashboard-error');
      box.hidden = false;
      box.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível abrir a visão geral' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: function () { window.location.reload(); } }, 'Tentar novamente')
      );
      toast(error.message, 'error');
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
