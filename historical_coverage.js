/* Historical pilot coverage is loaded only from this application's origin. */
export function renderHistoricalCoverage(element, data) {
  if (!element || typeof element.replaceChildren !== 'function') {
    throw new TypeError('Expected a DOM element');
  }
  if (!data || !Array.isArray(data.fields) || !Array.isArray(data.caveats) || !data.labels) {
    throw new TypeError('Expected historical coverage data');
  }

  const doc = element.ownerDocument;
  const make = (tag, text, className) => {
    const node = doc.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  };
  const section = make('section', undefined, 'historical-coverage');
  section.setAttribute('aria-label', 'Historical pilot coverage');
  section.append(make('h2', 'Historical pilot coverage'));
  section.append(make('p', data.scope, 'historical-coverage__scope'));
  section.append(make('p', 'Retrospective snapshot from 21–22 November 2026. Counts show the status of information for each field, not accuracy.', 'historical-coverage__intro'));

  const wrapper = make('div', undefined, 'historical-coverage__table-wrap');
  const table = make('table');
  const caption = make('caption', 'Information status by field (number of addresses)');
  table.append(caption);
  const head = make('thead');
  const header = make('tr');
  for (const label of ['Field', data.labels.yes, data.labels.partial, data.labels.unknown, data.labels.total]) {
    const th = make('th', label);
    th.scope = 'col';
    header.append(th);
  }
  head.append(header);
  table.append(head);
  const body = make('tbody');
  for (const field of data.fields) {
    const row = make('tr');
    const name = make('th', field.field);
    name.scope = 'row';
    row.append(name);
    for (const key of ['yes', 'partial', 'unknown', 'total']) row.append(make('td', String(field[key])));
    body.append(row);
  }
  table.append(body);
  wrapper.append(table);
  section.append(wrapper);

  const notes = make('div', undefined, 'historical-coverage__notes');
  notes.append(make('h3', 'How to read these results'));
  const list = make('ul');
  for (const caveat of data.caveats) list.append(make('li', caveat));
  notes.append(list);
  notes.append(make('p', `Source: ${data.source}`));
  section.append(notes);
  element.replaceChildren(section);
  return section;
}

const target = document.getElementById("historical-coverage");
if (target) {
  fetch(new URL("./historical_coverage.json", import.meta.url), { mode: "same-origin" })
    .then(response => {
      if (!response.ok) throw new Error("Coverage data unavailable");
      return response.json();
    })
    .then(data => renderHistoricalCoverage(target, data))
    .catch(() => {
      target.textContent = "Historical pilot coverage is unavailable. Please check that the local coverage assets are being served.";
    });
}
