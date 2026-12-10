/* Standalone research review. The host supplies window.researchCaseAdapters.
 * Methods receive host-defined positional arguments and return promises. See the integration report for
 * the normalized case shape. No network requests are made by this module. */
(function () {
  'use strict';

  function renderResearchCase(container, station) {
    if (typeof container === 'string') container = document.querySelector(container);
    if (!container || !container.replaceChildren) throw new Error('A workspace container is required');
    const adapters = window.researchCaseAdapters || {};
    const stationId = station && (station.station_id != null ? station.station_id : station.id);
    let data = { sources: [], findings: [] };
    let busy = false;
    let destroyed = false;
    const root = document.createElement('div');
    root.className = 'research-workspace';
    container.replaceChildren(root);

    function node(tag, text, className) {
      const el = document.createElement(tag);
      if (text != null) el.textContent = String(text);
      if (className) el.className = className;
      return el;
    }
    function add(parent, tag, text, className) {
      const el = node(tag, text, className); parent.appendChild(el); return el;
    }
    function field(parent, label, type, required) {
      const wrap = add(parent, 'label', null, 'research-field');
      add(wrap, 'span', label);
      const input = document.createElement(type === 'textarea' ? 'textarea' : 'input');
      if (type !== 'textarea') input.type = type;
      input.required = !!required; wrap.appendChild(input); return input;
    }
    function button(parent, label, handler, secondary) {
      const b = add(parent, 'button', label, secondary ? 'research-button secondary' : 'research-button');
      b.type = 'button'; b.disabled = busy; b.addEventListener('click', handler); return b;
    }
    function message(text, error) {
      const el = root.querySelector('.research-message');
      if (el) { el.textContent = text; el.className = 'research-message' + (error ? ' error' : ''); }
    }
    async function perform(method, args, success) {
      if (busy || destroyed) return;
      if (typeof adapters[method] !== 'function') { message('This action is not configured by the host.', true); return; }
      busy = true; root.setAttribute('aria-busy', 'true');
      root.querySelectorAll('button').forEach(b => { b.disabled = true; });
      try {
        const result = await adapters[method](...args);
        if (destroyed) return;
        if (success) await success(result);
      } catch (err) { if (!destroyed) message(err && err.message ? err.message : 'The action failed. Try again.', true); }
      finally { busy = false; if (!destroyed) { root.removeAttribute('aria-busy'); root.querySelectorAll('button').forEach(b => { b.disabled = false; }); } }
    }
    async function refresh() {
      if (typeof adapters.load !== 'function') { message('Research access is not configured by the host.', true); return; }
      await perform('load', [station], result => { data = result || {}; draw(); });
    }
    async function reloadAfter(text) {
      if (typeof adapters.load !== 'function') { message(text + ' Refresh the case to see changes.'); return; }
      data = await adapters.load(station) || {};
      if (!destroyed) { draw(); message(text); }
    }
    function draw() {
      if (destroyed) return;
      root.replaceChildren();
      const header = add(root, 'header', null, 'research-header');
      add(header, 'h2', 'Research case');
      add(header, 'p', station && (station.name || station.station_name) || (stationId != null ? 'Station ' + stationId : 'No station selected'));
      add(root, 'p', 'Source text and findings require human review. A citation shows where a claim came from; it does not establish that the claim is true. Case decisions do not change the station profile automatically. After adding a source, the station identity is locked to protect its evidence.', 'research-intro');
      const status = add(root, 'p', '', 'research-message'); status.setAttribute('role', 'status'); status.setAttribute('aria-live', 'polite');
      if (stationId == null) { message('Select a station to start a research case.', true); return; }
      const layout = add(root, 'div', null, 'research-layout');
      const left = add(layout, 'section', null, 'research-panel');
      add(left, 'h3', 'Add a source');
      add(left, 'p', 'Paste text you have permission to use. Do not include Maps imagery or content. Saving a source does not analyze it. Saved source text remains in the local database and has no in-app deletion or retention policy; do not add personal or sensitive material requiring deletion.');
      const form = add(left, 'form');
      const url = field(form, 'Source URL', 'url', true);
      const kind = field(form, 'Source provider or type', 'text', true);
      const observed = field(form, 'Date observed', 'date', true);
      const text = field(form, 'Source text', 'textarea', true); text.rows = 7;
      const permissionLabel = add(form, 'label', null, 'research-check');
      const permission = document.createElement('input'); permission.type = 'checkbox'; permission.required = true; permissionLabel.appendChild(permission);
      permissionLabel.appendChild(document.createTextNode(' I confirm I have permission to use this text.'));
      const save = add(form, 'button', 'Save source', 'research-button'); save.type = 'submit'; save.disabled = busy;
      form.addEventListener('submit', e => {
        e.preventDefault(); if (!form.reportValidity()) return;
        if (text.value.length > 30000) { message('Source text exceeds 30,000 characters. Shorten it before saving.', true); return; }
        perform('addSource', [station, { source_ref: url.value.trim(), snapshot: text.value, provider: kind.value.trim(), observed_date: observed.value, permission_confirmed: true }], () => reloadAfter('Source saved.'));
      });
      if (typeof adapters.fetchSource === 'function') {
        add(left, 'p', 'Optional: fetch source text using the host’s existing fetch service. Check the text and permission before saving.', 'research-hint');
        const fetchLabel = add(left, 'label', null, 'research-check');
        const fetchConsent = document.createElement('input'); fetchConsent.type = 'checkbox'; fetchLabel.appendChild(fetchConsent);
        fetchLabel.appendChild(document.createTextNode(' I confirm that the host may fetch this URL now.'));
        button(left, 'Fetch text from URL', () => {
          if (!url.value || !url.checkValidity()) { message('Enter a valid source URL first.', true); return; }
          if (!fetchConsent.checked) { message('Confirm the fetch before requesting the URL.', true); return; }
          fetchConsent.checked = false;
          perform('fetchSource', [station, url.value.trim()], result => {
            text.value = typeof result === 'string' ? result : (result && result.text) || '';
            const finalUrl = result && typeof result === 'object' && (result.final_url || result.finalUrl);
            if (finalUrl) { url.value = finalUrl; message('Text fetched. The source URL is the final fetched URL. Review text and permission before saving.'); }
            else message('Text fetched, but the final URL was not supplied; redirects cannot be verified. Check the source URL before saving.', true);
            if (text.value.length > 30000) message('Fetched text exceeds 30,000 characters. Shorten it before saving and verify the final URL.', true);
          });
        }, true);
      }
      const sources = Array.isArray(data.sources) ? data.sources : [];
      add(left, 'h3', 'Saved sources');
      if (!sources.length) add(left, 'p', 'No sources yet. Paste source text above.', 'research-empty');
      sources.forEach(source => {
        const item = add(left, 'article', null, 'research-source');
        add(item, 'h4', source.title || source.source_ref || source.url || ('Source ' + source.id));
        if (source.source_type || source.provider || source.observed_date) add(item, 'p', [source.source_type && 'Source: ' + source.source_type, source.provider && 'Added: ' + source.provider, source.observed_date && 'Observed: ' + source.observed_date].filter(Boolean).join(' · '), 'research-meta');
        const details = add(item, 'details'); add(details, 'summary', 'View source text');
        add(details, 'pre', source.snapshot || source.text || 'No text available.');
        const analyze = add(item, 'form', null, 'research-analysis');
        const providerLabel = add(analyze, 'label', null, 'research-field');
        add(providerLabel, 'span', 'Analysis provider');
        const provider = document.createElement('select'); provider.required = true; providerLabel.appendChild(provider);
        [['', 'Select a provider'], ['openrouter', 'OpenRouter'], ['omnirouter', 'OmniRouter']].forEach(pair => {
          const option = add(provider, 'option', pair[1]); option.value = pair[0];
        });
        add(analyze, 'p', 'The full source text will be sent to the selected external service and its configured model provider. The actual model and downstream provider are determined by the host configuration; verify them before consenting.', 'research-hint');
        const consentLabel = add(analyze, 'label', null, 'research-check');
        const consent = document.createElement('input'); consent.type = 'checkbox'; consent.required = true; consentLabel.appendChild(consent);
        consentLabel.appendChild(document.createTextNode(' I consent to sending this source text to the named external provider for analysis.'));
        const run = add(analyze, 'button', 'Analyze source', 'research-button secondary'); run.type = 'submit'; run.disabled = busy;
        analyze.addEventListener('submit', e => {
          e.preventDefault(); if (!analyze.reportValidity()) return;
          perform('analyze', [station, source.id, provider.value.trim(), true], () => reloadAfter('Analysis complete. Review the findings.'));
        });
      });
      const right = add(layout, 'section', null, 'research-panel');
      add(right, 'h3', 'Findings for review');
      const findings = Array.isArray(data.findings) ? data.findings : [];
      if (!findings.length) add(right, 'p', 'No findings yet. Add and analyze a source to propose findings.', 'research-empty');
      const values = new Map();
      findings.forEach(f => { const k = String(f.field || ''); if (!values.has(k)) values.set(k, new Set()); values.get(k).add(String(f.value)); });
      findings.forEach(f => {
        const item = add(right, 'article', null, 'research-finding');
        const top = add(item, 'div', null, 'research-finding-heading');
        add(top, 'h4', (f.field || 'Finding') + ': ' + (f.value == null ? 'Unknown' : f.value));
        const decisions = Array.isArray(f.decisions) ? f.decisions : [];
        const latest = decisions.length ? decisions[decisions.length - 1] : null;
        add(top, 'span', latest ? latest.decision : (f.decision || 'Needs review'), 'research-badge');
        if ((values.get(String(f.field || '')) || new Set()).size > 1) add(item, 'p', 'Conflicting values reported for this field. Review the evidence for each.', 'research-conflict');
        const source = sources.find(s => String(s.id) === String(f.source_id));
        add(item, 'p', 'Source: ' + (source ? (source.title || source.source_ref || source.url || source.id) : (f.source_id || 'Not supplied')), 'research-meta');
        if (f.scope || f.ai_provider || f.ai_model || f.provider || f.model) add(item, 'p', [f.scope && 'Scope: ' + f.scope, (f.ai_provider || f.provider) && 'Provider: ' + (f.ai_provider || f.provider), (f.ai_model || f.model) && 'Model: ' + (f.ai_model || f.model)].filter(Boolean).join(' — '), 'research-meta');
        if (f.quote) add(item, 'blockquote', f.quote); else add(item, 'p', 'No quotation supplied.', 'research-meta');
        if (decisions.length) {
          const history = add(item, 'details'); add(history, 'summary', 'Decision history');
          decisions.forEach(d => add(history, 'p', [d.decision, d.reviewer, d.note, d.created_at].filter(Boolean).join(' — ')));
        }
        const review = add(item, 'form', null, 'research-review');
        const reviewer = field(review, 'Reviewer name', 'text', true);
        const note = field(review, 'Review note (optional; describe corrections here)', 'textarea', false); note.rows = 2;
        const controls = add(review, 'div', null, 'research-controls');
        ['approved', 'rejected'].forEach(decision => button(controls, decision === 'approved' ? 'Approve finding' : 'Reject finding', () => {
          if (!review.reportValidity()) return;
          perform('decide', [station, f.id, decision, reviewer.value.trim(), note.value], () => reloadAfter('Decision saved.'));
        }, decision === 'rejected'));
      });
    }
    draw();
    if (stationId != null) refresh();
    return { refresh, destroy() { destroyed = true; root.remove(); } };
  }
  window.renderResearchCase = renderResearchCase;
}());
