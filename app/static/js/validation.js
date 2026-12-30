(function () {
  'use strict';
  const { h, icon, toast, labels, badge, toneFor, formatDateTime, withBusy, projectUrl, plural } = window.JH;

  const ISSUE_CATEGORY_LABELS = {
    arquivos: 'Arquivos', hashes: 'Hashes', duplicatas: 'Duplicatas', cenas: 'Cenas',
    checkpoints: 'Checkpoints', midia: 'Mídia', projeto: 'Projeto'
  };
  const state = { latest: null, history: [], severity: 'all', running: false };
  const byId = function (id) { return document.getElementById(id); };

  function statusTone(status) { return toneFor(status); }

  function renderHero(validation) {
    const summary = validation.summary;
    const hero = byId('validation-hero');
    const iconName = validation.status === 'erro' || validation.status === 'aviso' ? 'alert' : (validation.status === 'aprovado' ? 'check' : 'info');
    const statusBox = h('div', { class: 'validation-status ' + validation.status },
      h('span', { class: 'status-icon' }, icon(iconName)),
      h('div', {},
        h('h2', { text: 'Resultado: ' + (validation.status_label || labels.validation[validation.status] || validation.status) }),
        h('p', { text: 'Executada em ' + formatDateTime(validation.ran_at) + ' · ' + summary.checks_verified + ' de ' + summary.checks_total + ' ' + plural(summary.checks_total, 'verificação executada', 'verificações executadas') + (summary.checks_without_data ? ' · ' + summary.checks_without_data + ' sem dados' : '') + (summary.checks_not_verified ? ' · ' + summary.checks_not_verified + ' não verificada(s)' : '') })
      )
    );
    const stats = h('div', { class: 'validation-stats' },
      h('div', { class: 'v-stat' }, h('small', { text: 'Erros' }), h('strong', { text: String(summary.errors) })),
      h('div', { class: 'v-stat' }, h('small', { text: 'Avisos' }), h('strong', { text: String(summary.warnings) })),
      h('div', { class: 'v-stat' }, h('small', { text: 'Verificadas' }), h('strong', { text: summary.checks_verified + ' / ' + summary.checks_total })),
      h('div', { class: 'v-stat' }, h('small', { text: 'Cenas / Arquivos' }), h('strong', { text: summary.scenes + ' / ' + summary.files }))
    );
    hero.replaceChildren(statusBox, stats);
  }

  const rules={
    arquivos_ausentes:['missing_file','project_folder_unavailable'], hashes:['file_hash_mismatch'],
    duplicatas:['duplicate_files'], intervalos:['invalid_scene_interval'],
    sobreposicoes_lacunas:['scene_overlap','sequence_gap'], duracao_prevista:['scene_beyond_planned'],
    cenas_concluidas:['completed_scene_without_files'], checkpoints:['checkpoint_missing_file'], midia:['media_fps_mismatch']
  };
  function renderChecks(validation) {
    search.value='';
    state.category=null;
    const grid = byId('validation-checks');
    grid.replaceChildren();
    byId('validation-checks-count').textContent = validation.checks.length + ' ' + plural(validation.checks.length, 'regra avaliada', 'regras avaliadas');
    validation.checks.forEach(function (check) {
      const findingsTone = check.findings > 0 ? (check.key === 'midia' || check.key === 'duplicatas' || check.key === 'sobreposicoes_lacunas' ? 'yellow' : 'red') : 'gray';
      const findingText = check.state === 'verificado'
        ? (check.findings ? check.findings + ' ' + plural(check.findings, 'ocorrência', 'ocorrências') : 'Sem ocorrências')
        : (check.state === 'nao_verificado' ? 'Não foi possível verificar' : 'Dados insuficientes');
      grid.appendChild(h('article', { class: 'check-card' },
        h('div', { class: 'check-card-top' },
          h('strong', { text: check.label }),
          badge(check.state_label || labels.checkState[check.state] || check.state, toneFor(check.state))
        ),
        h('p', { text: check.note || '' }),
        h('div', { class: 'inline mt-2' },
          check.findings > 0 ? h('button',{class:'filter-check',type:'button',
            onClick:()=>{
              state.category=check.key;
              state.severity='all';
              byId('validation-severity-filter').value='all';
              search.value='';
              renderIssues();
              byId('reset-rule').focus();
              byId('validation-issues-sub').scrollIntoView({block:'start'});
            }},badge(findingText,findingsTone),' →') : h('span', { class: 'small muted', text: findingText }),
          check.state === 'verificado' && check.findings === 0 ? badge('OK', 'green') : null
        )
      ));
    });
  }

  function issueCard(issue) {
    const rawLabel = ISSUE_CATEGORY_LABELS[issue.category] || issue.category;
    const path=({scene:'/cenas#cena-'+Number(issue.entity_id),file:'/arquivos',checkpoint:'/checkpoints',
      render:'/renderizacoes',version:'/versoes'})[issue.entity_type];
    return h('article', { class: 'issue sev-' + issue.severity },
      h('div', { class: 'issue-head' },
        h('div', { class: 'issue-title' },
          badge(labels.severity[issue.severity] || issue.severity, toneFor(issue.severity)),
          h('span', { text: issue.title }),
          badge(rawLabel, 'gray')
        ),
        issue.rule_code ? h('span', { class: 'code-inline', text: issue.rule_code }) : null
      ),
      issue.entity_label ? h('div', { class: 'issue-entity' }, 'Entidade afetada: ', h('strong', { text: issue.entity_label })) : null,
      h('p', { class: 'issue-desc', text: issue.description }),
      issue.suggested_action ? h('p', { class: 'issue-action' }, h('strong', { text: 'Ação corretiva sugerida: ' }), issue.suggested_action) : null,
      path ? h('a',{class:'jump-origin',href:JH.pageUrl(path),text:'Abrir '+({scene:'cena',file:'arquivos',checkpoint:'checkpoints',render:'renderizações',version:'versões'})[issue.entity_type]+' →'}) : null,
      issue.evidence ? h('pre', { class: 'evidence', 'aria-label': 'Evidência da ocorrência', text: issue.evidence }) : null
    );
  }

  const search=byId('find-issue');
  const reset=h('button',{type:'button',id:'reset-rule',class:'btn btn-secondary btn-sm',hidden:true,
    onClick:()=>{state.category=null;search.value='';renderIssues();search.focus();}},'Limpar regra ×');
  search.before(reset);
  search.oninput=renderIssues;
  function renderIssues() {
    const validation = state.latest;
    reset.hidden=!state.category;
    if (!validation) return;
    const box = byId('validation-issues');
    const sub = byId('validation-issues-sub');
    const all = validation.issues || [];
    const errors = all.filter(function (item) { return item.severity === 'erro'; }).length;
    const warnings = all.filter(function (item) { return item.severity === 'aviso'; }).length;
    sub.textContent = all.length
      ? all.length + ' ' + plural(all.length, 'ocorrência', 'ocorrências') + ': ' + errors + ' ' + plural(errors, 'erro', 'erros') + ' e ' + warnings + ' ' + plural(warnings, 'aviso', 'avisos') + '. Nenhuma correção é aplicada automaticamente.'
      : 'Nenhuma ocorrência registrada nesta execução.';
    const summary = validation.summary || {};
    if (!all.length && (!summary.checks_verified || (!summary.files && !summary.scenes && !summary.checkpoints))) {
      sub.textContent = 'Sem verificações concluídas.';
      box.replaceChildren(h('div', { class: 'banner' }, h('strong', { text: 'Ainda não há dados suficientes.' }),
        ' Crie uma cena ou atualize o inventário em Arquivos. Depois execute a validação novamente. Confira abaixo o que ficou pendente.'));
      return;
    }
    if (!all.length) {
      box.replaceChildren(h('div', { class: 'banner banner-success mb-0' }, icon('check'),
        h('div', {}, h('strong', { text: 'Sem problemas nas verificações concluídas (' + summary.checks_verified + ' de ' + summary.checks_total + ').' }), ' As verificações executadas não encontraram problemas nas regras atuais.')
      ));
      return;
    }
    reset.hidden=!state.category;
    if (state.category) reset.textContent=(validation.checks.find(c=>c.key===state.category)?.label || 'Regra')+' ×';
    const term=search.value.trim().toLocaleLowerCase();
    const filtered=all.filter(item=>(!state.category || rules[state.category]?.includes(item.rule_code)) && (state.severity==='all'||item.severity===state.severity) &&
      [item.title,item.description,item.entity_label,item.rule_code,item.suggested_action].join(' ').toLocaleLowerCase().includes(term));
    if (!filtered.length) {
      box.replaceChildren(h('div', { class: 'empty-inline', text: 'Nenhuma ocorrência corresponde aos filtros.' }));
      return;
    }
    const list = h('div', { class: 'issue-list' });
    JH.paginate(list,filtered,state,renderIssues,state.severity+term,50).forEach(function (issue) { list.appendChild(issueCard(issue)); });
    box.replaceChildren(list);
  }

  function renderHistory() {
    const tbody = byId('validation-history-tbody');
    tbody.replaceChildren();
    const history = state.history || [];
    if (!history.length) {
      tbody.appendChild(h('tr', {}, h('td', { colspan: '6', class: 'muted', text: 'Nenhuma execução registrada.' })));
      return;
    }
    history.forEach(function (item) {
      const summary = item.summary || {};
      const isCurrent = state.latest && item.id === state.latest.id;
      const viewBtn = h('button', {
        class: 'btn btn-ghost btn-sm', type: 'button', onClick: function () { viewValidation(item.id); },
        disabled: isCurrent, title: isCurrent ? 'Esta é a execução exibida.' : 'Ver ocorrências desta execução'
      }, icon('eye', 'icon icon-sm'), isCurrent ? 'Exibida' : 'Ver');
      tbody.appendChild(h('tr', {},
        h('td', { class: 'nowrap' }, formatDateTime(item.ran_at), isCurrent ? h('span', { class: 'cell-sub', text: 'Execução exibida' }) : null),
        h('td', {}, badge(item.status_label || labels.validation[item.status] || item.status, statusTone(item.status))),
        h('td', { text: String(summary.errors !== undefined ? summary.errors : '—') }),
        h('td', { text: String(summary.warnings !== undefined ? summary.warnings : '—') }),
        h('td', { text: (summary.checks_verified !== undefined ? summary.checks_verified : (item.checks_total || 0)) + ' de ' + (summary.checks_total !== undefined ? summary.checks_total : (item.checks_total || 0)) }),
        h('td', { class: 'actions' }, viewBtn)
      ));
    });
  }

  function renderLatest() {
    const validation = state.latest;
    byId('validation-loading').hidden = true;
    if (!validation) {
      byId('validation-content').hidden = true;
      const empty = byId('validation-empty');
      empty.hidden = false;
      const action = h('button', { class: 'btn btn-primary', type: 'button', onClick: runValidation }, icon('play', 'icon icon-sm'), 'Executar primeira validação');
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('validation')),
        h('h2', { text: 'Nenhuma validação executada' }),
        h('p', { text: 'Execute o motor de regras para verificar arquivos ausentes, hashes, duplicatas, intervalos, cobertura contínua, checkpoints, cenas concluídas e mídia.' }),
        action
      );
      return;
    }
    byId('validation-empty').hidden = true;
    byId('validation-content').hidden = false;
    renderHero(validation);
    renderChecks(validation);
    renderIssues();
    renderHistory();
  }

  async function loadHistory() {
    try {
      const data = await JH.api(projectUrl('/validations'));
      state.history = data.validations || [];
      renderHistory();
    } catch (error) { toast('Não foi possível carregar o histórico: ' + error.message, 'error'); }
  }

  async function viewValidation(id) {
    try {
      const validation = await JH.api(projectUrl('/validations/' + id));
      state.latest = validation;
      state.severity = 'all';
      byId('validation-severity-filter').value = 'all';
      renderLatest();
      byId('validation-content').scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (error) { toast(error.message, 'error'); }
  }

  async function runValidation() {
    if (state.running) return;
    state.running = true;
    const headerBtn = byId('btn-run-validation');
    headerBtn.disabled = true;
    const original = Array.from(headerBtn.childNodes).map(function (node) { return node.cloneNode(true); });
    headerBtn.replaceChildren(h('span', { class: 'spinner', 'aria-hidden': 'true' }), document.createTextNode('Validando...'));
    const emptyBtn = byId('validation-empty').querySelector('button');
    if (emptyBtn) emptyBtn.disabled = true;
    try {
      const validation = await JH.api(projectUrl('/validations/run'), { method: 'POST', body: {} });
      state.latest = validation;
      state.severity = 'all';
      byId('validation-severity-filter').value = 'all';
      renderLatest();
      const tone = validation.status === 'aprovado' ? 'success' : (validation.status === 'erro' ? 'error' : (validation.status === 'aviso' ? 'warning' : 'info'));
      toast('Validação concluída: ' + validation.status_label + ' (' + validation.summary.errors + ' erro(s), ' + validation.summary.warnings + ' aviso(s)).', tone);
      await loadHistory();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      state.running = false;
      headerBtn.disabled = false;
      headerBtn.replaceChildren.apply(headerBtn, original);
      const currentEmptyBtn = byId('validation-empty').querySelector('button');
      if (currentEmptyBtn) currentEmptyBtn.disabled = false;
      renderLatest();
    }
  }

  async function init() {
    try {
      const results = await Promise.all([
        JH.api(projectUrl('/validations/latest')),
        JH.api(projectUrl('/validations'))
      ]);
      state.latest = results[0].validation;
      state.history = results[1].validations || [];
      renderLatest();
    } catch (error) {
      byId('validation-loading').hidden = true;
      const empty = byId('validation-empty');
      empty.hidden = false;
      empty.replaceChildren(
        h('span', { class: 'empty-icon' }, icon('alert')),
        h('h2', { text: 'Não foi possível carregar as validações' }),
        h('p', { text: error.message }),
        h('button', { class: 'btn btn-secondary', type: 'button', onClick: function () { window.location.reload(); } }, 'Tentar novamente')
      );
      toast(error.message, 'error');
    }
  }

  byId('btn-run-validation').addEventListener('click', runValidation);
  byId('validation-severity-filter').addEventListener('change', function (event) {
    state.severity = event.currentTarget.value;
    renderIssues();
  });

  document.addEventListener('DOMContentLoaded', init);
})();
