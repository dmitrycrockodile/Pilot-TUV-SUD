'use strict';
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(__dirname + '/app.js', 'utf8');
const esc = source.match(/const esc = .*;/)[0];
const functions = source.slice(source.indexOf('const safeLink ='), source.indexOf('function routeMarkup'));
const context = {URL};
vm.runInNewContext(esc + '\n' + functions + '\nthis.render = historicalResearchMarkup;', context);
const html = context.render({record: {sheet: 'sheet marker', rows: [
  {field: 'Проводит ли техосмотр', value: 'Да', note: '<script>bad</script>', url: 'javascript:alert(1)', previous_value: 'old marker'},
  {field: 'Оценивает ли стоимость автомобиля', value: 'Неизвестно'},
  {field: 'Проводит ли экспертизы для суда', value: 'Да'},
  {field: 'Сколько линий проверки на выбранной станции', value: 'Да — не подтверждено'}
]}, field_sources: {'Проводит ли техосмотр': {url: 'https://example.com/a', note: 'source marker'}, extra: 'unmatched marker'}, public_source: {note: 'public marker'}});
assert(html.includes('Vehicle inspections'));
assert(!html.includes('historical-field-label">Court expertise'));
assert(html.includes('>Yes</div>'));
assert(html.includes('>Unknown</div>'));
assert(html.includes('Да — не подтверждено'));
assert(html.includes('Original notes and field sources'));
for (const marker of ['old marker', 'source marker', 'unmatched marker', 'sheet marker', 'public marker']) assert(html.includes(marker));
assert(html.includes('&lt;script&gt;bad&lt;/script&gt;'));
assert(!html.includes('<script>'));
assert(!html.includes('href="javascript:'));
assert(html.includes('href="https://example.com/a" target="_blank" rel="noopener noreferrer"'));
console.log('Historical rendering regression tests passed.');
