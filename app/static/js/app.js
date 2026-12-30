/* JH Studio — utilitários compartilhados. Sem frameworks e sem HTML dinâmico não seguro. */
(function () {
  'use strict';

  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const CSRF = csrfMeta ? csrfMeta.content : '';
  const body = document.body;

  class ApiError extends Error {
    constructor(message, status, code) {
      super(message);
      this.name = 'ApiError';
      this.status = status || 0;
      this.code = code || '';
    }
  }

  async function api(url, options) {
    const opts = Object.assign({}, options || {});
    opts.headers = new Headers(opts.headers || {});
    const method = (opts.method || 'GET').toUpperCase();
    if (opts.body !== undefined && opts.body !== null && !(opts.body instanceof FormData) && typeof opts.body !== 'string') {
      opts.headers.set('Content-Type', 'application/json');
      opts.body = JSON.stringify(opts.body);
    }
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
      opts.headers.set('X-CSRF-Token', CSRF);
    }
    let response;
    try {
      response = await fetch(url, opts);
    } catch (error) {
      throw new ApiError('Não foi possível conectar ao servidor local. Verifique se ele ainda está em execução.', 0, 'sem_conexao');
    }
    const text = await response.text();
    let data = null;
    if (text) {
      try { data = JSON.parse(text); } catch (error) { data = null; }
    }
    if (!response.ok) {
      const message = data && data.erro ? data.erro : 'Não foi possível concluir a operação (HTTP ' + response.status + ').';
      throw new ApiError(message, response.status, data && data.codigo ? data.codigo : '');
    }
    return data;
  }

  function svgIcon(name, className) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', className || 'icon');
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    use.setAttribute('href', '#i-' + name);
    svg.appendChild(use);
    return svg;
  }

  function appendChild(node, child) {
    if (child === null || child === undefined || child === false) return;
    if (Array.isArray(child)) {
      child.forEach(function (item) { appendChild(node, item); });
      return;
    }
    if (child instanceof Node) {
      node.appendChild(child);
    } else {
      node.appendChild(document.createTextNode(String(child)));
    }
  }

  /* Cria elementos com textContent. Nunca use innerHTML com dados da API. */
  function h(tag, props) {
    const node = document.createElement(tag);
    if (props) {
      Object.keys(props).forEach(function (key) {
        const value = props[key];
        if (value === null || value === undefined || value === false) return;
        if (key === 'class') node.className = value;
        else if (key === 'text') node.textContent = value;
        else if (key === 'dataset') Object.assign(node.dataset, value);
        else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2).toLowerCase(), value);
        else if (key === 'value') node.value = value;
        else if (key === 'checked' || key === 'disabled' || key === 'selected' || key === 'hidden' || key === 'required' || key === 'multiple' || key === 'readOnly') node[key] = Boolean(value);
        else node.setAttribute(key, value === true ? '' : String(value));
      });
    }
    for (let i = 2; i < arguments.length; i += 1) appendChild(node, arguments[i]);
    return node;
  }

  const LABELS = {
    projectStatus: { planejamento: 'Planejamento', pre_producao: 'Pré-produção', producao: 'Produção', pos_producao: 'Pós-produção', concluido: 'Concluído', pausado: 'Pausado' },
    sceneStatus: { planejada: 'Planejada', em_producao: 'Em produção', em_revisao: 'Em revisão', concluida: 'Concluída', bloqueada: 'Bloqueada' },
    versionStatus: { rascunho: 'Rascunho', em_revisao: 'Em revisão', aprovada: 'Aprovada', publicada: 'Publicada' },
    renderStatus: { planejada: 'Planejada', em_andamento: 'Em andamento', concluida: 'Concluída', falhou: 'Falhou', cancelada: 'Cancelada' },
    inspection: { aprovado: 'Aprovado', divergente: 'Divergente', ausente: 'Arquivo ausente', nao_verificado: 'Não verificado' },
    validation: { aprovado: 'Aprovado', aviso: 'Aviso', erro: 'Erro', nao_verificado: 'Não verificado' },
    checkState: { verificado: 'Verificado', sem_dados: 'Sem dados', nao_verificado: 'Não verificado' },
    category: { video: 'Vídeo', audio: 'Áudio', image: 'Imagem', document: 'Documento', subtitle: 'Legenda', script: 'Roteiro', blender: 'Blender', code: 'Script/Código', other: 'Outro' },
    severity: { erro: 'Erro', aviso: 'Aviso' },
    verification: { integro: 'Íntegro', parcial: 'Parcial', falha: 'Falha de integridade', sem_arquivos: 'Sem arquivos' },
    verificationFile: { integro: 'Íntegro', alterado: 'Alterado', ausente: 'Ausente', sem_hash: 'Sem hash', caminho_invalido: 'Caminho inválido', sem_pasta: 'Pasta indisponível' },
    mediaCategory: { video: 'Vídeo', audio: 'Áudio', image: 'Imagem' }
  };

  const TONES = {
    planejamento: 'gray', pre_producao: 'blue', producao: 'blue', pos_producao: 'purple', concluido: 'green', pausado: 'yellow',
    planejada: 'gray', em_producao: 'blue', em_revisao: 'purple', concluida: 'green', bloqueada: 'red',
    rascunho: 'gray', aprovada: 'green', publicada: 'blue',
    em_andamento: 'blue', falhou: 'red', cancelada: 'gray',
    aprovado: 'green', aviso: 'yellow', erro: 'red', nao_verificado: 'gray',
    verificado: 'green', sem_dados: 'gray',
    divergente: 'yellow', ausente: 'red', alterado: 'red', sem_hash: 'yellow', integro: 'green', parcial: 'yellow', falha: 'red', sem_arquivos: 'gray'
  };

  function toneFor(key) { return TONES[key] || 'gray'; }

  function badge(text, tone) {
    return h('span', { class: 'badge badge-' + (tone || 'gray') }, text);
  }

  function statusSelect(current, options, labels, attrs) {
    const select = h('select', Object.assign({ class: 'status-select status-' + current, 'aria-label': 'Alterar estado' }, attrs || {}));
    options.forEach(function (key) { select.appendChild(h('option', { value: key }, labels[key] || key)); });
    select.value = current;
    return select;
  }

  function plural(count, singular, pluralText) {
    return count === 1 ? singular : (pluralText || singular + 's');
  }

  function formatDuration(seconds) {
    if (seconds === null || seconds === undefined || seconds === '') return '—';
    const value = Number(seconds);
    if (!Number.isFinite(value)) return '—';
    const negative = value < 0;
    const total = Math.floor(Math.abs(value));
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const secs = total % 60;
    const pad = function (n) { return String(n).padStart(2, '0'); };
    const text = hours > 0 ? pad(hours) + ':' + pad(minutes) + ':' + pad(secs) : pad(minutes) + ':' + pad(secs);
    return negative ? '-' + text : text;
  }

  function formatSeconds(seconds) {
    if (seconds === null || seconds === undefined || seconds === '') return '—';
    const value = Number(seconds);
    if (!Number.isFinite(value)) return '—';
    return value.toLocaleString('pt-BR', { maximumFractionDigits: 2 }) + ' s';
  }

  function formatBytes(bytes) {
    if (bytes === null || bytes === undefined) return '—';
    let value = Number(bytes);
    if (!Number.isFinite(value)) return '—';
    const units = ['B', 'KB', 'MB', 'GB', 'TB'];
    let index = 0;
    while (Math.abs(value) >= 1024 && index < units.length - 1) { value /= 1024; index += 1; }
    return (index === 0 ? Math.round(value) : value.toLocaleString('pt-BR', { maximumFractionDigits: 1 })) + ' ' + units[index];
  }

  function formatPercent(value) {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return 'Não disponível';
    return Number(value).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + '%';
  }

  function parseDateSafe(value) {
    if (!value) return null;
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      const parts = value.split('-').map(Number);
      return new Date(parts[0], parts[1] - 1, parts[2]);
    }
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  function formatDate(value) {
    if (!value) return '—';
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      const parts = value.split('-');
      return parts[2] + '/' + parts[1] + '/' + parts[0];
    }
    const date = parseDateSafe(value);
    return date ? date.toLocaleDateString('pt-BR') : '—';
  }

  function formatDateTime(value) {
    if (!value) return '—';
    const date = parseDateSafe(value);
    if (!date) return '—';
    return date.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  function toLocalInput(iso) {
    const date = parseDateSafe(iso);
    if (!date) return '';
    const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
    return local.toISOString().slice(0, 16);
  }

  function fromLocalInput(value) {
    if (!value) return null;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? null : date.toISOString();
  }

  function shortHash(hash) {
    if (!hash) return '';
    return hash.length > 14 ? hash.slice(0, 12) + '…' : hash;
  }

  function setLoading(container, text) {
    container.replaceChildren(h('div', { class: 'loading-state', role: 'status' }, h('span', { class: 'spinner', 'aria-hidden': 'true' }), h('span', { text: text || 'Carregando...' })));
  }

  function emptyState(opts) {
    const wrapper = h('div', { class: 'empty-state' });
    if (opts.icon) wrapper.appendChild(h('span', { class: 'empty-icon' }, svgIcon(opts.icon)));
    wrapper.appendChild(h('h2', { text: opts.title || 'Nada por aqui' }));
    if (opts.text) wrapper.appendChild(h('p', { text: opts.text }));
    if (opts.action) wrapper.appendChild(opts.action);
    return wrapper;
  }

  function showFormError(form, message) {
    const box = form.querySelector('.form-error');
    if (!box) { toast(message, 'error'); return; }
    if (!message) { box.hidden = true; box.textContent = ''; return; }
    box.textContent = message;
    box.hidden = false;
  }

  function openDialog(dialog, focusSelector) {
    if (!dialog) return;
    if (!dialog.open) dialog.showModal();
    const target = focusSelector ? dialog.querySelector(focusSelector) : dialog.querySelector('input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button');
    if (target) {
      try { target.focus(); } catch (e) { /* ignore */ }
    }
  }

  function closeDialog(dialog) {
    if (dialog && dialog.open) dialog.close();
  }

  let toastCounter = 0;
  function toast(message, type, timeout) {
    const region = document.getElementById('toast-region');
    if (!region) return;
    const kind = type || 'info';
    const iconName = kind === 'success' ? 'check' : (kind === 'error' ? 'alert' : (kind === 'warning' ? 'alert' : 'info'));
    toastCounter += 1;
    const id = 'toast-' + toastCounter;
    const closeBtn = h('button', { class: 'toast-close', type: 'button', 'aria-label': 'Fechar aviso', text: '×' });
    const node = h('div', { class: 'toast ' + kind, id: id, role: kind === 'error' ? 'alert' : 'status' }, svgIcon(iconName), h('div', { class: 'toast-text', text: message }), closeBtn);
    function remove() { if (node.parentNode) node.parentNode.removeChild(node); }
    closeBtn.addEventListener('click', remove);
    region.appendChild(node);
    while (region.children.length > 4) region.removeChild(region.firstElementChild);
    if (timeout !== 0) window.setTimeout(remove, timeout || (kind === 'error' ? 7500 : 4800));
  }

  function confirmAction(opts) {
    const options = Object.assign({ title: 'Confirmar operação', message: '', confirmLabel: 'Confirmar', danger: true }, opts || {});
    const dialog = document.getElementById('confirm-dialog');
    if (!dialog) return Promise.resolve(window.confirm(options.message));
    const titleEl = document.getElementById('confirm-title');
    const msgEl = document.getElementById('confirm-message');
    const okBtn = document.getElementById('confirm-ok');
    const cancelBtn = document.getElementById('confirm-cancel');
    titleEl.textContent = options.title;
    msgEl.textContent = options.message;
    okBtn.textContent = options.confirmLabel;
    okBtn.className = 'btn ' + (options.danger ? 'btn-danger' : 'btn-primary');
    cancelBtn.textContent = options.cancelLabel || 'Cancelar';
    dialog.returnValue = '';
    return new Promise(function (resolve) {
      function onClose() {
        dialog.removeEventListener('close', onClose);
        resolve(dialog.returnValue === 'confirm');
      }
      dialog.addEventListener('close', onClose);
      dialog.showModal();
      cancelBtn.focus();
    });
  }

  async function withBusy(button, task, busyText) {
    if (!button) return task();
    const original = Array.from(button.childNodes).map(function (node) { return node.cloneNode(true); });
    const wasDisabled = button.disabled;
    button.disabled = true;
    button.replaceChildren(h('span', { class: 'spinner', 'aria-hidden': 'true' }), document.createTextNode(busyText || 'Processando...'));
    try {
      return await task();
    } finally {
      button.disabled = wasDisabled;
      button.replaceChildren.apply(button, original);
    }
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (error) { /* tenta alternativa */ }
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', 'readonly');
    area.className = 'clipboard-helper';
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (error) { ok = false; }
    document.body.removeChild(area);
    return ok;
  }

  function projectId() {
    const raw = body.dataset.projectId;
    return raw ? Number(raw) : null;
  }

  function projectUrl(suffix) {
    return '/api/projects/' + projectId() + (suffix || '');
  }

  function pageUrl(suffix) {
    return '/projetos/' + projectId() + (suffix || '');
  }

  /* Menu lateral em telas pequenas */
  function setupSidebar() {
    const sidebar = document.getElementById('sidebar');
    const toggle = document.getElementById('menu-toggle');
    const backdrop = document.getElementById('sidebar-backdrop');
    if (!sidebar || !toggle) return;
    function setOpen(open) {
      sidebar.classList.toggle('open', open);
      body.classList.toggle('sidebar-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Fechar menu' : 'Abrir menu');
      if (backdrop) backdrop.hidden = !open;
    }
    toggle.addEventListener('click', function () { setOpen(!sidebar.classList.contains('open')); });
    if (backdrop) backdrop.addEventListener('click', function () { setOpen(false); });
    sidebar.addEventListener('click', function (event) { if (event.target.closest('a') && window.innerWidth <= 960) setOpen(false); });
    document.addEventListener('keydown', function (event) { if (event.key === 'Escape' && sidebar.classList.contains('open')) setOpen(false); });
    window.addEventListener('resize', function () { if (window.innerWidth > 960 && sidebar.classList.contains('open')) setOpen(false); });
  }

  function setupActiveProjectSelect() {
    const select = document.getElementById('active-project-select');
    if (!select) return;
    select.addEventListener('change', async function () {
      const id = Number(select.value);
      const previous = body.dataset.projectId;
      try {
        await api('/api/active-project', { method: 'POST', body: { project_id: id } });
        const match = window.location.pathname.match(/^\/projetos\/\d+\/(.+)$/);
        if (match) window.location.href = '/projetos/' + id + '/' + match[1];
        else window.location.reload();
      } catch (error) {
        toast(error.message, 'error');
        if (previous) select.value = previous;
      }
    });
  }

  function setupGlobalControls() {
    document.addEventListener('click', function (event) {
      const closer = event.target.closest('[data-close-dialog]');
      if (closer) {
        const dialog = closer.closest('dialog');
        closeDialog(dialog);
      }
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupSidebar();
    setupActiveProjectSelect();
    setupGlobalControls();
  });

  // Mantém o conjunto filtrado inteiro na memória e só monta as linhas visíveis.
  function paginate(container, rows, group, draw, key, size=60) {
    let page = group.query===key ? (group.page || 0) : 0;
    const last=Math.max(0,Math.ceil(rows.length/size)-1);
    group.page=page=Math.min(page,last);
    group.query=key;
    let nav=container.querySelector(':scope > .pager');
    if (!nav) {
      nav=h('nav',{class:'pager','aria-label':'Páginas da lista'});
      container.prepend(nav);
    }
    nav.hidden=last===0;
    const go=dest=>{
      group.page=dest;
      draw();
      nav.scrollIntoView({block:'nearest'});
      (nav.querySelector('button:not(:disabled)') || nav).focus({preventScroll:true});
    };
    nav.replaceChildren(
      h('button',{type:'button',class:'btn btn-secondary btn-sm',disabled:!page,onClick:()=>go(page-1)},'Anterior'),
      h('span',{'aria-live':'polite',text:(1+page*size)+'–'+Math.min(rows.length,(page+1)*size)+' de '+rows.length}),
      h('button',{type:'button',class:'btn btn-secondary btn-sm',disabled:page===last,onClick:()=>go(page+1)},'Próxima')
    );
    return rows.slice(page*size,(page+1)*size);
  }

  window.JH = {
    paginate,
    API: {
      csrf: CSRF,
      async get(url) { return api(url); },
      async post(url, payload) { return api(url, { method: 'POST', body: payload === undefined ? {} : payload }); },
      async put(url, payload) { return api(url, { method: 'PUT', body: payload }); },
      async patch(url, payload) { return api(url, { method: 'PATCH', body: payload }); },
      async delete(url) { return api(url, { method: 'DELETE' }); }
    },
    ApiError: ApiError,
    api: api,
    h: h,
    icon: svgIcon,
    labels: LABELS,
    toneFor: toneFor,
    badge: badge,
    statusSelect: statusSelect,
    plural: plural,
    formatDuration: formatDuration,
    formatSeconds: formatSeconds,
    formatBytes: formatBytes,
    formatPercent: formatPercent,
    formatDate: formatDate,
    formatDateTime: formatDateTime,
    toLocalInput: toLocalInput,
    fromLocalInput: fromLocalInput,
    shortHash: shortHash,
    setLoading: setLoading,
    emptyState: emptyState,
    showFormError: showFormError,
    openDialog: openDialog,
    closeDialog: closeDialog,
    toast: toast,
    confirmAction: confirmAction,
    withBusy: withBusy,
    copyText: copyText,
    projectId: projectId,
    projectUrl: projectUrl,
    pageUrl: pageUrl
  };
})();
