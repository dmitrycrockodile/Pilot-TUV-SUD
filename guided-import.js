/* Optional progressive enhancement for #import-form. Load after app.js. */
(() => {
  function init() {
    const form = document.getElementById('import-form');
    if (!form || form.dataset.guidedImport === 'ready') return;
    const type = form.elements.namedItem('type');
    const columns = form.elements.namedItem('columns');
    const constants = form.elements.namedItem('constants');
    if (!type || !columns || !constants) return;
    const columnLabel = columns.closest('label');
    const constantLabel = constants.closest('label');
    if (!columnLabel || !constantLabel) return;

    const schemas = {
      stations: ['id', 'name', 'org', 'address', 'lat', 'lng'],
      businesses: ['id', 'name', 'category', 'address', 'lat', 'lng']
    };
    const titles = {id: 'ID', name: 'Name', org: 'Organization', category: 'Category', address: 'Address', lat: 'Latitude', lng: 'Longitude'};
    let initialColumns, initialConstants;
    try {
      initialColumns = JSON.parse(columns.value || '{}');
      initialConstants = JSON.parse(constants.value || '{}');
      const isMap = value => value && typeof value === 'object' && !Array.isArray(value) && Object.values(value).every(v => typeof v === 'string');
      if (!isMap(initialColumns) || !isMap(initialConstants) || Object.keys(initialColumns).some(k => k in initialConstants)) return;
      const known = new Set(Object.values(schemas).flat());
      if ([...Object.keys(initialColumns), ...Object.keys(initialConstants)].some(k => !known.has(k))) return;
    } catch (_) { return; }

    const state = Object.create(null);
    for (const [field, value] of Object.entries(initialColumns)) state[field] = {mode: 'column', value};
    for (const [field, value] of Object.entries(initialConstants)) state[field] = {mode: 'constant', value};
    const group = document.createElement('fieldset');
    const legend = document.createElement('legend');
    legend.textContent = 'Map import fields';
    group.appendChild(legend);
    const help = document.createElement('p');
    help.textContent = 'For each required field, enter the exact column header from the file, or select a constant to use the same value for every row. Headers are case-sensitive; check the first worksheet for XLSX files.';
    group.appendChild(help);
    const rows = document.createElement('div');
    group.appendChild(rows);
    columnLabel.before(group);
    columnLabel.hidden = true;
    constantLabel.hidden = true;
    // A hidden required textarea would prevent native form validation.
    columns.required = false;
    form.dataset.guidedImport = 'ready';

    function sync() {
      const mappedColumns = {}, mappedConstants = {};
      for (const field of schemas[type.value] || []) {
        const entry = state[field];
        if (!entry) continue;
        (entry.mode === 'constant' ? mappedConstants : mappedColumns)[field] = entry.value;
      }
      columns.value = JSON.stringify(mappedColumns);
      constants.value = JSON.stringify(mappedConstants);
    }
    function render() {
      rows.replaceChildren();
      for (const field of schemas[type.value] || []) {
        const entry = state[field] || (state[field] = {mode: 'column', value: ''});
        const row = document.createElement('div');
        const modeLabel = document.createElement('label');
        modeLabel.textContent = `${titles[field]}: use `;
        const mode = document.createElement('select');
        for (const [value, text] of [['column', 'Source column'], ['constant', 'Constant value']]) {
          const option = document.createElement('option');
          option.value = value; option.textContent = text; mode.appendChild(option);
        }
        mode.value = entry.mode;
        modeLabel.appendChild(mode);
        const valueLabel = document.createElement('label');
        const labelText = document.createElement('span');
        const input = document.createElement('input');
        input.type = 'text'; input.required = true; input.value = entry.value;
        const updateLabel = () => {
          labelText.textContent = `${titles[field]} ${mode.value === 'column' ? 'source header' : 'constant value'}`;
          input.placeholder = mode.value === 'column' ? 'Exact source header' : 'Value for every row';
        };
        updateLabel();
        valueLabel.append(labelText, input);
        mode.addEventListener('change', () => {
          entry.mode = mode.value;
          entry.value = '';
          input.value = '';
          updateLabel(); sync();
        });
        input.addEventListener('input', () => { entry.value = input.value; sync(); });
        row.append(modeLabel, valueLabel); rows.appendChild(row);
      }
      sync();
    }
    type.addEventListener('change', render);
    // The app invalidates its internal preview on these same bubbling events.
    // Also remove the displayed result so it cannot be mistaken for current data.
    const clearPreview = () => {
      const result = document.getElementById('import-result');
      if (result) result.textContent = '';
    };
    form.addEventListener('input', clearPreview);
    form.addEventListener('change', clearPreview);
    form.addEventListener('reset', () => {
      setTimeout(() => {
        for (const key of Object.keys(state)) delete state[key];
        for (const [field, value] of Object.entries(initialColumns)) state[field] = {mode: 'column', value};
        for (const [field, value] of Object.entries(initialConstants)) state[field] = {mode: 'constant', value};
        render(); clearPreview();
        type.dispatchEvent(new Event('change', {bubbles: true}));
      }, 0);
    });
    render();
    type.dispatchEvent(new Event('change', {bubbles: true}));
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once: true});
  else init();
})();
