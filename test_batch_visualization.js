'use strict';
const assert = require('assert').strict;
const vm = require('vm');
const fs = require('fs');
const path = require('path');

(async () => {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, {
      value: '', textContent: '', innerHTML: '', checked: false, listeners: {},
      addEventListener(type, callback) { this.listeners[type] = callback; },
      replaceChildren() { this.cleared = (this.cleared || 0) + 1; },
      querySelector() { return null; }, querySelectorAll() { return []; }, classList: { add() {}, remove() {} }
    });
    return elements.get(id);
  }
  let resolveBatch;
  const pendingBatch = new Promise(resolve => { resolveBatch = resolve; });
  const station = id => ({ id, name: id, org: '', address: '', kind: 'fictional', routes: [], claims: [], count_fields: [], evidence: [] });
  const fetch = async (url) => ({ ok: true, json: async () => {
    if (url === '/api/stations') return [station('a'), station('b')];
    if (url === '/api/routes/batch') return pendingBatch;
    return [];
  } });
  class FormData { get(name) { return name === 'mode' ? 'mock' : null; } getAll() { return ['business']; } }
  let maps = 0;
  const context = vm.createContext({ document: { getElementById: element }, fetch, FormData, renderPilotMap() { maps++; }, setTimeout, clearTimeout, URL, window: {} });
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8'), context);
  await new Promise(resolve => setImmediate(resolve));
  const submit = element('batch-form').listeners.submit({ preventDefault() {}, currentTarget: {} });
  element('station-list').listeners.click({ target: { closest() { return { dataset: { station: 'b' } }; } } });
  const cleared = element('pilot-map').cleared;
  resolveBatch({ station_id: 'a', batch_id: 'old', mode: 'mock', results: [] });
  await submit;
  assert.equal(maps, 0);
  assert.ok(cleared >= 2);
  assert.equal(element('batch-result').textContent, '');
  vm.runInContext(`batchResult = {station_id:'b', batch_id:'legacy', mode:'mock', results:[{business_id:'old',route:{seconds:1,distance_meters:1,provider:'mock'}}]}; showBatch()`, context);
  assert.equal(maps, 0);
  assert.ok(element('batch-result').innerHTML.includes('older comparison'));
  vm.runInContext(`batchResult = {station_id:'b', batch_id:'new', mode:'mock', results:[{business_id:'old',route:{seconds:1,distance_meters:1,provider:'mock',origin:{lat:49,lng:12},destination:{lat:49.1,lng:12.1}}}]}; showBatch()`, context);
  assert.equal(maps, 1);
  // Browser events clear currentTarget after dispatch, before awaited work finishes.
  let reset = false;
  const event = {preventDefault() {}, currentTarget: {reset() { reset = true; }}};
  const companySubmit = element('company-form').listeners.submit(event);
  event.currentTarget = null;
  await companySubmit;
  assert.equal(reset, true);
  assert.equal(element('company-create-result').textContent, '');
})().catch(err => { console.error(err); process.exitCode = 1; });
