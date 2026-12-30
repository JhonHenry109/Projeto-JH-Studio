(function () {
  'use strict';
  const { h, icon, toast, withBusy, projectUrl, copyText, formatDateTime } = window.JH;

  const FORMATS = {
    md: { label: 'Markdown', copyLabel: 'Copiar Markdown', ext: '.md' },
    json: { label: 'JSON', copyLabel: 'Copiar JSON', ext: '.json' },
    context: { label: 'Contexto para IA', copyLabel: 'Copiar contexto para IA', ext: '.txt' }
  };
  const state = { format: 'md', includePaths: false, content: '', filename: '', loaded: false, loading: false, ticket: 0 };
  const byId = function (id) { return document.getElementById(id); };

  function previewUrl() {
    return projectUrl('/reports/preview?format=' + encodeURIComponent(state.format) + '&include_paths=' + (state.includePaths ? '1' : '0'));
  }

  function exportUrl() {
    return projectUrl('/reports/export?format=' + encodeURIComponent(state.format) + '&include_paths=' + (state.includePaths ? '1' : '0'));
  }

  function syncControls() {
    document.querySelectorAll('.tab-btn').forEach(function (button) {
      const active = button.dataset.format === state.format;
      button.setAttribute('aria-selected', active ? 'true' : 'false');
      button.tabIndex = active ? 0 : -1;
    });
    byId('btn-copy-label').textContent = FORMATS[state.format].copyLabel;
    const disabled = !state.loaded || state.loading || !state.content;
    byId('report-section').disabled = disabled;
    byId('btn-copy').disabled = disabled;
    byId('btn-download').disabled = disabled;
  }

  function showError(message) {
    const box = byId('report-error');
    box.hidden = false;
    box.replaceChildren(icon('alert'), h('div', {}, h('strong', { text: 'Não foi possível gerar o relatório. ' }), document.createTextNode(message)));
  }

  async function loadPreview(options) {
    const opts = options || {};
    const ticket = ++state.ticket;
    state.loading = true;
    state.loaded = false;
    syncControls();
    byId('report-error').hidden = true;
    byId('report-loading').hidden = false;
    byId('report-preview').hidden = true;
    byId('report-meta').textContent = 'Gerando ' + FORMATS[state.format].label.toLowerCase() + '...';
    try {
      const data = await JH.api(previewUrl());
      if (ticket !== state.ticket) return;
      state.content = data.content;
      state.filename = data.filename;
      state.loaded = true;
      state.loading = false;
      byId('report-loading').hidden = true;
      const preview = byId('report-preview');
      const nav=byId('report-section');
      const privacy=byId('report-privacy');
      privacy.textContent=state.includePaths ? 'Pasta local incluída. Revise antes de compartilhar.' : 'Pasta omitida. Revise nomes e anotações antes de compartilhar.';
      privacy.classList.toggle('sensitive',state.includePaths);
      nav.replaceChildren(h('option',{value:'0',text:'Início do documento'}));
      preview.replaceChildren();
      const chapters=[];
      let buffer=[];
      function flush() {
        if (!buffer.length) return;
        const section=h('span',{text:buffer.join('')});
        preview.append(section);
        chapters.push(section);
        buffer=[];
      }
      for (const line of data.content.split(/(?<=\n)/)) {
        if (buffer.length && /^(?:#{1,3} |  "[^"]+":|\d+[.)] |[A-ZÁÉÍÓÚÇÃ ]{6,}\s*$)/.test(line)) {
          flush();
          nav.append(h('option',{value:String(chapters.length),text:line.trim().slice(0,75)}));
        }
        buffer.push(line);
      }
      flush();
      nav.onchange=()=>{chapters[Number(nav.value)]?.scrollIntoView({block:'nearest'});preview.focus({preventScroll:true});};
      preview.scrollTop=0;
      preview.hidden = false;
      byId('report-meta').textContent = data.filename + ' · ' + FORMATS[state.format].label + ' · ' + data.content.length.toLocaleString('pt-BR') + ' caracteres · ' + (state.includePaths ? 'caminho local incluído' : 'caminho local omitido') + ' · gerado agora';
      syncControls();
      if (opts.scroll) byId('report-card').scrollIntoView({ block: 'start' });
      if (opts.announce) toast('Contexto para IA gerado. Use "Copiar contexto para IA" para levar o texto.', 'success');
    } catch (error) {
      if (ticket !== state.ticket) return;
      state.loading = false;
      state.loaded = false;
      state.content = '';
      byId('report-loading').hidden = true;
      byId('report-meta').textContent = 'Falha ao gerar a prévia.';
      showError(error.message);
      syncControls();
      toast(error.message, 'error');
    }
  }

  function selectFormat(format, shouldLoad) {
    if (!FORMATS[format]) return;
    state.format = format;
    syncControls();
    if (shouldLoad !== false) loadPreview();
  }

  document.querySelectorAll('.tab-btn').forEach(function (button) {
    button.addEventListener('click', function () { selectFormat(button.dataset.format, true); });
    button.addEventListener('keydown', function (event) {
      if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
      event.preventDefault();
      const tabs = Array.from(document.querySelectorAll('.tab-btn'));
      const index = tabs.indexOf(button);
      const next = tabs[(index + (event.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
      next.focus();
      selectFormat(next.dataset.format, true);
    });
  });

  byId('include-paths').addEventListener('change', function (event) {
    state.includePaths = event.currentTarget.checked;
    loadPreview();
  });

  byId('btn-refresh').addEventListener('click', async function (event) {
    const btn = event.currentTarget;
    await withBusy(btn, function () { return loadPreview(); }, 'Atualizando...');
  });

  byId('btn-copy').addEventListener('click', async function (event) {
    const btn = event.currentTarget;
    await withBusy(btn, async function () {
      if (!state.loaded) await loadPreview();
      if (!state.content) return;
      const ok = await copyText(state.content);
      if (ok) toast(FORMATS[state.format].copyLabel + ': texto copiado para a área de transferência.', 'success');
      else toast('O navegador não permitiu copiar automaticamente. Selecione o texto da prévia e copie manualmente.', 'warning');
    }, 'Copiando...');
  });

  byId('btn-download').addEventListener('click', function () {
    if (!state.loaded) return;
    const link = document.createElement('a');
    link.href = exportUrl();
    link.download = state.filename || ('relatorio' + FORMATS[state.format].ext);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    toast('Download iniciado: ' + (state.filename || ''), 'success');
  });

  byId('btn-generate-context').addEventListener('click', async function (event) {
    const btn = event.currentTarget;
    state.format = 'context';
    syncControls();
    await withBusy(btn, function () {
      return loadPreview({ scroll: true, announce: true });
    }, 'Gerando contexto...');
  });

  document.addEventListener('DOMContentLoaded', function () {
    syncControls();
    loadPreview();
  });
})();
