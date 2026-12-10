'use strict';
const $ = id => document.getElementById(id);
$('workspace-tabs').querySelectorAll('.tab').forEach(button => button.addEventListener('click', () => {
  $('workspace-tabs').querySelectorAll('.tab').forEach(tab => {
    const active = tab === button;
    tab.classList.toggle('active', active);
    if (active) tab.setAttribute('aria-current', 'page'); else tab.removeAttribute('aria-current');
    $('view-' + tab.dataset.view).hidden = !active;
  });
}));
const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let stations = [], selected = null, within15 = false, historicalVersion = 0;
const safeLink = (url, label = 'Source') => { try { const u = new URL(url); if (!['http:', 'https:'].includes(u.protocol)) return esc(url || 'No source URL'); return `<a href="${esc(u.href)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>`; } catch { return esc(url || 'No source URL'); } };
const metadataLabels = {url:'Source URL', note:'Note', field:'Field', value:'Value', previous_value:'Previous value', additional_check:'Additional check', sheet:'Sheet', address:'Address', area:'Area', distance_km:'Distance', coordinates:'Coordinates (latitude, longitude)', company_group:'Company group', label:'Label', authority:'Authority', supports_location:'Supports location'};
function metadataLabel(key) {
  return metadataLabels[key] || (/^[A-Za-z0-9_]+$/.test(key) ? key.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase()) : key);
}
function renderObject(value, key = '') {
  if (value == null || value === '') return '<span>Not provided</span>';
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  if (key === 'coordinates' && Array.isArray(value) && value.length === 2 && value.every(v => typeof v === 'number' && Number.isFinite(v))) return esc(value.join(', '));
  if (key === 'distance_km' && typeof value === 'number' && Number.isFinite(value)) return `${esc(value)} km`;
  if (Array.isArray(value)) return `<ul class="metadata-list">${value.map(v => `<li>${renderObject(v)}</li>`).join('')}</ul>`;
  if (typeof value === 'object') return `<dl class="metadata-grid">${Object.entries(value).map(([k,v]) => `<div><dt>${esc(metadataLabel(k))}</dt><dd>${renderObject(v, k)}</dd></div>`).join('')}</dl>`;
  if (typeof value === 'string' && (key === 'url' || /^https?:\/\//i.test(value))) return safeLink(value, value);
  return esc(value);
}
const historicalLabels = {
  'Организация, с которой работает станция': 'Partner inspection organization',
  'Название компании, которая управляет станцией': 'Operating company',
  'Как оформлена компания': 'Company legal form',
  'Сколько у компании мест проведения техосмотра': 'Company inspection locations',
  'Адрес выбранной станции': 'Selected station address',
  'Адреса других найденных мест компании': 'Other company locations found',
  'Проводит ли техосмотр': 'Vehicle inspections',
  'Оценивает ли ущерб автомобиля': 'Vehicle damage assessment',
  'Оценивает ли стоимость автомобиля': 'Vehicle valuation',
  'Проводит ли экспертизы для суда': 'Court expertise',
  'Сколько сотрудников в компании': 'Company employees',
  'Сколько линий проверки на выбранной станции': 'Inspection lanes at this station'
};
function historicalResearchMarkup(data) {
  const record = data.record || {}, rows = Array.isArray(record.rows) ? record.rows : [];
  const sources = data.field_sources || {};
  const used = new Set(rows.map(row => row.field));
  const remainingSources = Object.fromEntries(Object.entries(sources).filter(([key]) => !used.has(key)));
  const recordExtras = Object.fromEntries(Object.entries(record).filter(([key]) => key !== 'rows'));
  const keyFields = new Set(['Организация, с которой работает станция', 'Название компании, которая управляет станцией', 'Проводит ли техосмотр', 'Оценивает ли ущерб автомобиля', 'Оценивает ли стоимость автомобиля', 'Проводит ли экспертизы для суда']);
  const rowMarkup = rows.filter(row => row.field !== 'Проводит ли экспертизы для суда').map(row => {
    const value = row.value;
    const translated = value === 'Да' ? 'Yes' : value === 'Неизвестно' ? 'Unknown' : null;
    const special = keyFields.has(row.field);
    const details = Object.fromEntries(Object.entries(row).filter(([key]) => !['field', 'value'].includes(key)));
    const source = sources[row.field];
    return `<div class="historical-field${special ? ' historical-field-key' : ''}"><div class="historical-field-label">${esc(historicalLabels[row.field] || row.field)}</div><div class="historical-field-content"><div class="historical-value">${translated ? esc(translated) : `<span class="historical-original-label">Original</span> ${renderObject(value)}`}</div><details class="historical-details"><summary>Original notes and field sources</summary><div class="historical-notes"><div><strong>Original field and value</strong>${renderObject({field: row.field, value})}</div>${Object.keys(details).length ? `<div><strong>Original notes and references</strong>${renderObject(details)}</div>` : ''}${source !== undefined ? `<div><strong>Corresponding field source</strong>${renderObject(source)}</div>` : '<p>No corresponding field source provided.</p>'}</div></details></div></div>`;
  }).join('');
  return `<div class="research-heading"><div><p class="research-overline">Source record · November 2026</p><h3>Location research</h3><p>Historical findings for this location, with original evidence.</p></div><span class="research-status">Needs review</span></div><div class="historical-warning"><strong>Historical sources require verification.</strong> Research and references are from November 2026, not current approvals. Check source rights and freshness before sharing. SGA combines damage or valuation, not necessarily both; the GGA proxy covers court expertise, not all forensics or reconstruction. Original notes are in Russian.</div><div class="historical-fields">${rowMarkup || '<p>No historical fields provided.</p>'}</div><details class="historical-details historical-extra"><summary>Public source notes</summary>${renderObject(data.public_source)}</details><details class="historical-details historical-extra"><summary>Additional original record information</summary>${renderObject(recordExtras)}${Object.keys(remainingSources).length ? `<h4>Other field sources</h4>${renderObject(remainingSources)}` : ''}</details>`;
}
function routeMarkup(data) {
  if (!data.target) return '<p>No historical route research is available for this station. This does not mean there are no nearby locations.</p>';
  const routes = (data.routes || []).filter(r => !within15 || (typeof r.seconds === 'number' && r.seconds <= 900));
  return `<div class="proximity-notice"><strong>Historical road-route estimates.</strong> No live traffic or verified entrances. Results are limited and do not establish customer relationships.</div><p>Target: ${esc(data.target || 'Not specified')}</p>${routes.length ? routes.map(r => `<div class="historical-route"><strong>${esc(r.target)}</strong> · ${esc((r.station || {}).name)}<br>${esc((r.station || {}).address)}<br>Target → site · ${typeof r.seconds === 'number' ? esc((r.seconds / 60).toFixed(1)) + ' min (' + esc(r.seconds) + ' seconds)' : 'Time unknown'} · ${typeof r.km === 'number' ? esc(r.km.toFixed(1)) + ' km' : 'Distance unknown'}<br><small>Origin: ${esc((r.origin || {}).lat)}, ${esc((r.origin || {}).lon)}; destination: ${esc((r.destination || {}).lat)}, ${esc((r.destination || {}).lon)}</small><br><small>Station status: ${esc(r.station_status)} · ${esc((r.evidence || {}).date)} · ${esc((r.evidence || {}).model)} · ${safeLink((r.evidence || {}).station_url, 'Station source')} · ${safeLink((r.evidence || {}).route_url, 'Route source')}</small></div>`).join('') : '<p class="empty">No routes match this selection.</p>'}`;
}
async function loadHistorical(id, version) {
  const detail = $('historical-research'), proximity = $('historical-proximity');
  const [research, routes] = await Promise.allSettled([request(`/api/historical/${encodeURIComponent(id)}`), request(`/api/historical-routes/${encodeURIComponent(id)}`)]);
  if (version !== historicalVersion || selected !== id) return;
  if (research.status === 'fulfilled') {
    const data = research.value;
    detail.innerHTML = historicalResearchMarkup(data);
  } else detail.textContent = 'Historical research unavailable; please retry by selecting the station again.';
  const html = routes.status === 'fulfilled' ? routeMarkup(routes.value) : '<p>Historical routes unavailable.</p>';
  proximity.innerHTML = html;
}
async function request(path, data) {
  const response = await fetch(path, data ? {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)} : {});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed (${response.status})`);
  return result;
}
function notify(message) { $('toast').textContent = message; $('toast').classList.add('visible'); clearTimeout(notify.timer); notify.timer = setTimeout(() => $('toast').classList.remove('visible'), 4000); }
async function load() {
  try { stations = await request('/api/stations'); stations.sort((a,b) => (a.kind === 'historical' ? 0 : 1) - (b.kind === 'historical' ? 0 : 1) || (a.kind === 'historical' && b.kind === 'historical' ? a.id.localeCompare(b.id) : 0)); if (!stations.some(s => s.id === selected)) selectStation(stations.length ? stations[0].id : null); renderList(); renderDetail(); }
  catch { $('detail').innerHTML = '<p class="empty">Cannot reach the local server. Start it with <code>python3 server.py</code> and open http://127.0.0.1:8765.</p>'; }
}
function renderList() {
  const q = $('search').value.trim().toLowerCase();
  const items = stations.filter(s => `${s.name} ${s.org} ${s.address}`.toLowerCase().includes(q));
  $('station-count').textContent = `${items.length} shown`;
  $('station-list').innerHTML = items.length ? items.map(s => `<button class="station ${s.id === selected ? 'selected' : ''}" type="button" data-station="${esc(s.id)}" aria-pressed="${s.id === selected}"><span class="station-icon">⌖</span><span class="station-text"><strong>${esc(s.name)}</strong><small>${esc(s.org)} · ${s.kind === 'historical' ? 'Historical · needs review' : s.kind === 'real' ? 'Manually sourced' : s.kind === 'imported' ? 'Imported' : s.kind === 'candidate' ? 'Unverified candidate' : 'Fictional'}</small><span>${esc(s.address)}</span></span><span class="chevron">›</span></button>`).join('') : '<p class="empty">No matching stations.</p>';
  if (typeof window.renderStationOverview === 'function') window.renderStationOverview($('station-overview-map'), items, selected, id => {
    selectStation(id); renderList(); renderDetail(); loadMatches();
    const list = $('station-list');
    const item = Array.from(list.querySelectorAll('[data-station]')).find(node => node.dataset.station === id);
    if (item) {
      const box = list.getBoundingClientRect(), row = item.getBoundingClientRect();
      if (row.top < box.top) list.scrollTop += row.top - box.top;
      else if (row.bottom > box.bottom) list.scrollTop += row.bottom - box.bottom;
    }
  });
}
function photoControl(placeId) {
  return `<section class="places-photo"><h3>Location photos</h3><p>Google Places imagery may not depict the correct location. Verify the match before relying on it.</p><div class="places-photo-result" aria-live="polite">${placeId ? 'Loading photos…' : 'No Google Places match is available for this station.'}</div></section>`;
}
async function loadPlacesPhoto(section, place) {
  if (!section || !place || !place.provider_id) return;
  const output = section.querySelector('.places-photo-result');
  const observationStatus = text => ['signage', 'inspection_equipment'].forEach(field => {
    const node = section.parentElement.querySelector(`[data-photo-observation="${field}"]`);
    if (node) node.textContent = text;
  });
  output.textContent = 'Loading photos…';
  try {
    const data = await request('/api/places/photos', {place_id:place.provider_id, confirmed:true});
    if (!section.isConnected) return;
    const photos = Array.isArray(data.photos) ? data.photos : [];
    if (!photos.length) { observationStatus('AI: No photos available'); output.textContent = 'No displayable photos were returned for this place.'; const laneProposal = section.parentElement.querySelector('.lane-ai-proposal'); if (laneProposal) laneProposal.textContent = 'AI: No photos available'; return; }
    const displayed = [];
    output.innerHTML = photos.map(photo => {
      const maps = mapsSource({uri:photo.google_maps_uri, title:'View photo on Google Maps'});
      let url; try { url = new URL(photo.url); } catch { return ''; }
      if (url.protocol !== 'https:' || !/^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.googleusercontent\.com$/i.test(url.hostname) || !maps) return '';
      displayed.push(photo.url);
      const authors = Array.isArray(photo.attributions) ? photo.attributions : [];
      const credits = authors.filter(a => a && a.display_name).map(a => a.uri ? safeLink(a.uri, a.display_name) : esc(a.display_name)).join(', ');
      return `<figure><img src="${esc(url.href)}" alt="Google Places photo of ${esc(place.name || 'location')}" referrerpolicy="no-referrer"><figcaption>Google Maps · ${maps}${credits ? ` · Photo: ${credits}` : ''}</figcaption></figure>`;
    }).join('') || 'No displayable photos were returned for this place.';
    if (!displayed.length) { observationStatus('AI: No photos available'); const laneProposal = section.parentElement.querySelector('.lane-ai-proposal'); if (laneProposal) laneProposal.textContent = 'AI: No photos available'; return; }
    const assessment = document.createElement('p');
    assessment.setAttribute('aria-live', 'polite');
    assessment.textContent = 'Automatically analyzing displayed photos for visible station features…';
    output.appendChild(assessment);
    try {
      const result = await request('/api/places/photo-analysis', {place_id:place.provider_id, urls:displayed});
      if (!section.isConnected || !assessment.isConnected) return;
      const count = Number.isInteger(result.visible_lanes) ? String(result.visible_lanes) : 'Unknown';
      const bays = Number.isInteger(result.visible_vehicle_bay_openings) ? result.visible_vehicle_bay_openings : null;
      assessment.textContent = `Unverified visual proposal — visible inspection lanes: ${count}.${bays !== null ? ` Vehicle-bay openings: ${bays} (possible lane entrances, not confirmed lanes).` : ''} Not a station total. ${result.explanation}`;
      const laneProposal = section.parentElement.querySelector('.lane-ai-proposal');
      if (laneProposal) {
        if (Number.isInteger(result.visible_lanes)) {
          laneProposal.textContent = `AI: ${count} visible · unverified; not a total`;
        } else if (bays !== null) {
          const laneValue = laneProposal.parentElement.querySelector('strong');
          if (laneValue && laneValue.textContent.trim() === 'Unknown') laneValue.textContent = String(bays);
          laneProposal.textContent = `AI estimate: ${bays} vehicle-sized openings treated as lanes · needs review`;
        }
        else laneProposal.textContent = 'AI: Unable to determine from photos';
      }
      for (const field of ['signage', 'inspection_equipment']) {
        const proposal = section.parentElement.querySelector(`[data-photo-observation="${field}"]`);
        if (proposal) proposal.textContent = typeof result[field] === 'string' && result[field].trim() ? `AI: ${result[field]} · unverified` : 'AI: Unknown from photos';
      }
    } catch (err) {
      if (section.isConnected && assessment.isConnected) {
        assessment.textContent = `Photo analysis unavailable: ${err.message}`;
        observationStatus('AI: Analysis unavailable');
        const laneProposal = section.parentElement.querySelector('.lane-ai-proposal');
        if (laneProposal) laneProposal.textContent = 'AI: Analysis unavailable';
      }
    }
  } catch (err) {
    if (section.isConnected) { observationStatus('AI: Photos unavailable'); output.textContent = `Photo unavailable: ${err.message}`; const laneProposal = section.parentElement.querySelector('.lane-ai-proposal'); if (laneProposal) laneProposal.textContent = 'AI: Photos unavailable'; }
  }
}
function renderDetail() {
  const s = stations.find(x => x.id === selected); if (!s) return;
  const nearby = s.routes.filter(n => !within15 || n.minutes <= 15);
  $('detail').innerHTML = `<div class="detail-head"><div><div class="detail-kicker"><span class="pill">${s.kind === 'historical' ? 'Historical pilot · needs review' : s.kind === 'real' ? 'Real source · manual fixture' : s.kind === 'imported' ? 'Imported station' : s.kind === 'candidate' ? 'Unverified candidate' : 'Fictional station'}</span><span>${esc(s.org)}</span></div><h2>${esc(s.name)}</h2><p>⌖ &nbsp;${esc(s.address)}</p></div>${s.kind === 'real' ? '<button class="button" id="extract" type="button">Preview mock extraction</button>' : ''}</div>
  <div class="detail-body">${photoControl((s.discovery_provenance || {}).provider_id, true)}<div class="section-line"><div><h3>Company profile</h3><p>${s.kind === 'historical' ? 'Historical research; verify before use.' : s.kind === 'real' ? 'Manually researched; not live extraction.' : s.kind === 'imported' ? 'Imported record; verify before use.' : s.kind === 'candidate' ? 'Unverified candidate; review all details.' : 'Fictional example.'}</p></div><span class="review-label">${s.claims.filter(c => c.status === 'approved').length} / ${s.claims.length} approved</span></div><div class="facts"><div><span>Locations</span><strong>See Research → company matching</strong></div><div><span>Legacy station employees</span><strong>${esc((s.count_fields.find(c => c.field === 'employees') || {}).value == null ? 'Unknown' : s.count_fields.find(c => c.field === 'employees').value)}</strong></div><div><span>Inspection lanes</span><strong>${esc((s.count_fields.find(c => c.field === 'lanes') || {}).value == null ? 'Unknown' : s.count_fields.find(c => c.field === 'lanes').value)}</strong><small class="lane-ai-proposal" aria-live="polite">${(s.discovery_provenance || {}).provider_id ? 'AI: Awaiting photo analysis' : 'AI: No matched photos'}</small></div><div><span>Visible signage</span><strong data-photo-observation="signage" aria-live="polite">${(s.discovery_provenance || {}).provider_id ? 'AI: Awaiting photo analysis' : 'AI: No matched photos'}</strong></div><div><span>Visible inspection equipment</span><strong data-photo-observation="inspection_equipment" aria-live="polite">${(s.discovery_provenance || {}).provider_id ? 'AI: Awaiting photo analysis' : 'AI: No matched photos'}</strong></div></div>
  <details class="station-review"><summary><span><strong>Review station and counts</strong><small>Classification, review status and inspection lanes</small></span><span class="review-disclosure" aria-hidden="true">+</span></summary><div class="review-content"><div class="review-grid"><form id="whitespot-form" class="review-card"><h3>Target classification</h3><p>Use the CRM Whitespot class when available.</p><label>Classification<select name="classification">${['','A','B','C'].map(v => `<option value="${v}" ${v === (s.whitespot_classification || '') ? 'selected' : ''}>${v || 'Unknown'}</option>`).join('')}</select></label><button class="button" type="submit">Save classification</button></form><form id="station-edit" class="review-card"><h3>Station review</h3><p>${s.kind === 'historical' ? 'Historical identity is locked to preserve its evidence.' : 'Review the station before using its details.'}</p>${s.kind === 'historical' ? `<input type="hidden" name="name" value="${esc(s.name)}"><input type="hidden" name="org" value="${esc(s.org)}"><input type="hidden" name="address" value="${esc(s.address)}">` : `<label>Name<input name="name" value="${esc(s.name)}" required></label><label>Organization<input name="org" value="${esc(s.org)}" required></label><label>Address<input name="address" value="${esc(s.address)}" required></label><small>Changing identity resets review; changing address also clears coordinates.</small>`}<label>Review status<select name="review_status">${['needs review','approved','rejected'].map(v => `<option ${v===s.review_status?'selected':''}>${v}</option>`).join('')}</select></label><button class="button" type="submit">Save review</button></form></div>${(() => { const c = s.count_fields.find(x => x.field === 'lanes') || {}; return `<form class="count-form review-card lane-review" data-field="lanes"><div><h3>Inspection lanes</h3><p>Record the number at this location and the evidence supporting it.</p></div><div class="lane-fields"><label>Number of lanes<input type="number" min="0" step="1" name="value" placeholder="Unknown" value="${esc(c.value == null ? '' : c.value)}"></label><label>Review status<select name="status">${['needs review','approved','rejected'].map(v => `<option ${v===(c.status || 'needs review')?'selected':''}>${v}</option>`).join('')}</select></label><label>Evidence<input name="evidence" value="${esc(c.evidence || '')}" placeholder="What supports this count?"></label><label>Source URL or reference<input name="source" value="${esc(c.source || '')}" placeholder="Link or source reference"></label></div><button class="button" type="submit">Save lane count</button></form>`; })()}<p class="review-hint">Employee counts are recorded at company level in Research → Company matching.</p></div></details>
  <div class="section-line"><div><h3>Services & evidence</h3><p>Review each claim. Changes are saved locally.</p></div></div><div class="services">${s.claims.map(c => `<details><summary><span><strong>${esc(c.field)}</strong><small>${esc((s.kind === 'historical' ? {PTI:'Vehicle inspections',SGA:'Damage or valuation (combined)',GGA:'Court expertise (historical proxy)'} : {PTI:'Vehicle inspections',SGA:'Damage / valuation',GGA:'Forensics / reconstruction'})[c.field])}</small></span><span class="claim ${c.value.toLowerCase()}">${esc(c.value)} · ${esc(c.status)}</span><span class="expand">+</span></summary><div class="evidence"><span>Original proposal: ${esc(c.proposed)}</span><p>${esc(c.evidence)}</p>${s.evidence.filter(x => x.field === c.field).map(x => `<p>Historical evidence for ${esc(x.value)}: ${esc(x.source_ref)} · ${esc(x.quote)} (${esc(x.observed_date)})</p>`).join('')}${c.source ? `${safeLink(c.source, 'View source (external website)')}<br><small>Source checked ${esc(c.checked)}; not fetched by this app.</small>` : '<small>No source attached to the current claim.</small>'}<form class="claim-form" data-field="${esc(c.field)}"><label>Value <select name="value">${['Yes','No','Unknown'].map(v => `<option ${v===c.value?'selected':''}>${v}</option>`).join('')}</select></label><label>Review <select name="status">${['needs review','approved','rejected'].map(v => `<option ${v===c.status?'selected':''}>${v}</option>`).join('')}</select></label><button class="button" type="submit">Save claim</button></form></div></details>`).join('')}</div><div id="fixture-preview"></div>
  </div>`;
  $('example-proximity').innerHTML = `<div class="proximity-head"><div><p class="eyebrow">Proximity analysis</p><h3>What’s nearby?</h3><p>Synthetic nearby businesses and mock route values.</p></div><label class="toggle-label"><input id="filter" type="checkbox" ${within15 ? 'checked' : ''}><span>Within 15 min</span></label></div><div class="proximity-notice"><strong>Mock routing only.</strong> All nearby businesses, distances and times are invented. No route is calculated.</div><div class="nearby-table"><div class="table-head"><span>Nearby example</span><span>Drive time</span><span>Road distance</span></div>${nearby.length ? nearby.map(n => `<div class="table-row"><span><strong>${esc(n.name)}</strong><small>${esc(n.category)}</small></span><span><strong>${n.minutes} min</strong></span><span>${Number(n.distance).toFixed(1)} km</span></div>`).join('') : '<p class="empty">No examples match this filter.</p>'}</div><div class="route-foot">Mock results are not estimates from Google or another routing provider.</div>`;
  const version = ++historicalVersion;
  if (s.kind === 'historical') {
    $('detail').insertAdjacentHTML('beforeend', '<section id="historical-research" class="historical-panel">Loading historical research…</section>');
    $('example-proximity').innerHTML = `<div class="proximity-head"><div><p class="eyebrow">Proximity analysis</p><h3>Historical road routes</h3></div><label class="toggle-label"><input id="filter" type="checkbox" ${within15 ? 'checked' : ''}><span>Within 15 min</span></label></div><div id="historical-proximity">Loading historical routes…</div>`;
    loadHistorical(s.id, version);
  }
  if (s.id === '2feace40c33b4ba5b9098893c4ad697e' && s.kind === 'candidate') {
    $('example-proximity').innerHTML = `<div class="proximity-head"><h3>Saved review routes</h3><label class="toggle-label"><input id="filter" type="checkbox" ${within15 ? 'checked' : ''}><span>Within 15 min</span></label></div><div id="schaller-proximity">Loading saved routes…</div>`;
    request('/api/schaller-review-routes').then(data => {
      if (version !== historicalVersion || selected !== s.id) return;
      const routes = data.routes.filter(r => !within15 || r.seconds <= 900);
      $('schaller-proximity').innerHTML = `<div class="proximity-notice"><strong>Historical review estimates, not live routes.</strong> OSRM driving estimates exclude traffic; entrances are unverified. Limited sample; nearby businesses are OSM candidates, not established customers. Site route check dates were not retained.</div>${routes.length ? routes.map(r => `<div class="historical-route"><strong>${esc(r.name)}</strong> · ${esc(r.type)}<br>${esc(r.address)}<br>Candidate → destination · ${esc((r.seconds / 60).toFixed(1))} min (${esc(r.seconds)} seconds) · ${esc(r.distance.toFixed(2))} km<br><small>${esc(r.method)} · ${esc(r.limitations)} · ${r.checked ? 'Checked ' + esc(r.checked) : 'Check date unknown'}${r.source ? ' · ' + safeLink(r.source, 'OSM source') : ''}</small></div>`).join('') : '<p class="empty">No routes match this filter.</p>'}`;
    }).catch(() => { if (version === historicalVersion && selected === s.id) $('schaller-proximity').textContent = 'Saved review routes unavailable or candidate address changed.'; });
  }
  const photoSection = $('detail').querySelector('.places-photo');
  const providerId = (s.discovery_provenance || {}).provider_id;
  if (photoSection && providerId) loadPlacesPhoto(photoSection, {name:s.name, address:s.address, provider_id:providerId});
  $('whitespot-form').addEventListener('submit', async e => { e.preventDefault(); try { await request('/api/whitespot', {station_id:s.id, classification:new FormData(e.currentTarget).get('classification') || null}); await load(); notify('Classification saved.'); } catch (err) { notify(err.message); } });
  $('station-edit').addEventListener('submit', async e => { e.preventDefault(); const d = new FormData(e.currentTarget); try { await request('/api/stations/edit', {station_id:s.id, name:d.get('name'), org:d.get('org'), address:d.get('address'), review_status:d.get('review_status')}); await load(); notify('Station saved. Identity changes reset review.'); } catch (err) { notify(err.message); } });
  $('detail').querySelectorAll('.count-form').forEach(form => form.addEventListener('submit', async e => { e.preventDefault(); const d = new FormData(form), raw = d.get('value'); try { await request('/api/count-field', {station_id:s.id, field:form.dataset.field, value:raw === '' ? null : Number(raw), evidence:d.get('evidence'), source:d.get('source'), status:d.get('status')}); await load(); notify('Count saved.'); } catch (err) { notify(err.message); } }));
  $('filter').addEventListener('change', e => { within15 = e.target.checked; renderDetail(); });
  $('detail').querySelectorAll('.claim-form').forEach(form => form.addEventListener('submit', async e => {
    e.preventDefault(); const data = new FormData(form);
    try { await request('/api/claim', {station:s.id, field:form.dataset.field, value:data.get('value'), status:data.get('status')}); await load(); notify('Claim saved. A changed value is reset to needs review.'); }
    catch { notify('Could not save claim. Check the local server.'); }
  }));
  if ($('extract')) $('extract').addEventListener('click', async () => {
    try { const result = await request('/api/extract-fixture', {}); $('fixture-preview').innerHTML = `<div class="proximity-notice"><strong>Mock extraction preview — no AI or website request.</strong> This fixed fixture does not change saved decisions.<ul>${result.claims.map(c => `<li>${esc(c.field)}: ${esc(c.value)} — ${esc(c.evidence)}</li>`).join('')}</ul></div>`; }
    catch { notify('Mock extraction failed.'); }
  });
}
function selectStation(id) {
  if (selected === id) return;
  selected = id;
  batchVersion++;
  batchResult = null;
  $('batch-result').textContent = '';
  $('pilot-map').replaceChildren();
}
$('station-list').addEventListener('click', e => { const b = e.target.closest('[data-station]'); if (!b) return; selectStation(b.dataset.station); renderList(); renderDetail(); loadMatches(); });
$('search').addEventListener('input', renderList);
$('export').addEventListener('click', () => { if (confirm('Export may include fictional, historical and unverified records. Historical research and route estimates require review and may not be included in this export. Continue?')) window.location.href = '/api/export.csv'; });
const pageQueue = [];
function showPages() { $('page-list').innerHTML = pageQueue.map((p,i) => `<p>${esc(p.url)} — ${esc(p.status)} <button type="button" class="button page-fetch" data-index="${i}">Fetch</button> <button type="button" class="button page-use" data-index="${i}" ${p.text ? '' : 'disabled'}>Load for analysis</button> <button type="button" class="button page-remove" data-index="${i}">Remove</button></p>`).join(''); }
$('page-add').addEventListener('click', () => { const url=$('page-url').value.trim(); try { const u=new URL(url); if(u.protocol !== 'https:') throw Error(); if(pageQueue.length >= 5) return notify('Maximum five pages.'); if(pageQueue.some(p=>p.url===u.href)) return notify('Page already added.'); pageQueue.push({url:u.href,status:'not fetched',text:''}); $('page-url').value=''; showPages(); } catch { notify('Enter a valid HTTPS URL.'); } });
$('page-list').addEventListener('click', async e => { const b=e.target.closest('button'); if(!b) return; const i=Number(b.dataset.index), page=pageQueue[i]; if(b.classList.contains('page-remove')) { pageQueue.splice(i,1); showPages(); return; } if(b.classList.contains('page-use')) { $('extract-form').elements.source.value=page.finalUrl; $('extract-form').elements.text.value=page.text; notify('Page loaded; review before analysis.'); return; } if(b.classList.contains('page-fetch')) { b.disabled=true; page.status='fetching'; try { const r=await request('/api/collect',{url:page.url}); page.finalUrl=r.url; page.text=r.text; page.status=r.text.length>30000?'too long for analysis; shorten explicitly':'fetched '+new Date().toISOString(); } catch(err) { page.status=err.message; } showPages(); } });
$('collect-form').addEventListener('submit', async e => {
  e.preventDefault(); const url = new FormData(e.currentTarget).get('url');
  const out = $('collect-result'); out.textContent = 'Fetching…';
  try { const result = await request('/api/collect', {url}); $('extract-form').elements.source.value = result.url; $('extract-form').elements.text.value = result.text; out.textContent = result.text.length > 30000 ? 'Page loaded; exceeds the analysis limit. Shorten text explicitly before sending.' : 'Page loaded into the analysis form; review it before sending.'; }
  catch (err) { out.textContent = err.message; }
});
$('discover-form').addEventListener('submit', async e => {
  e.preventDefault(); const data = new FormData(e.currentTarget), out = $('discover-result');
  try { const result = await request('/api/discover-links', {url:data.get('url'), html:data.get('html')}); out.innerHTML = result.candidates.length ? result.candidates.map(url => `<p><a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(url)}</a></p>`).join('') : 'No candidate links found.'; }
  catch (err) { out.textContent = err.message; }
});
$('geocode-form').addEventListener('submit', async e => {
  e.preventDefault(); const address = new FormData(e.currentTarget).get('address'), out = $('geocode-result');
  out.textContent = 'Searching…';
  try { const result = await request('/api/geocode', {address}); out.innerHTML = result.results.map((r,i) => `<p>${esc(r.address)} — ${esc(r.lat)}, ${esc(r.lng)} <button class="button save-geocode" data-index="${i}" type="button">Save to selected station</button></p>`).join(''); out._results = result.results; }
  catch (err) { out.textContent = err.message; }
});
$('geocode-result').addEventListener('click', async e => { const b = e.target.closest('.save-geocode'); if (!b) return; const r = $('geocode-result')._results[Number(b.dataset.index)]; if (!confirm('Save these coordinates to the currently selected station? Verify the address first.')) return; try { await request('/api/geocode/save', {station_id:selected, lat:r.lat, lng:r.lng, provider:'Google Geocoding', address:r.address}); await load(); notify('Coordinates saved.'); } catch (err) { notify(err.message); } });
$('source-file').addEventListener('change', async e => {
  const file = e.target.files[0]; if (!file) return;
  if (file.size > 1000000) { notify('Source file exceeds 1 MB.'); return; }
  const raw = await file.text();
  $('extract-form').elements.source.value = '';
  if (/\.html?$/i.test(file.name)) { const doc = new DOMParser().parseFromString(raw, 'text/html'); doc.querySelectorAll('script,style,noscript,iframe').forEach(node => node.remove()); $('extract-form').elements.text.value = doc.body.textContent.replace(/\s+/g, ' ').trim(); }
  else $('extract-form').elements.text.value = raw;
  if ($('extract-form').elements.text.value.length > 30000) notify('Source exceeds 30,000 characters; shorten it explicitly before analysis.');
  else notify('Source loaded locally; review text before sending.');
});
let proposed = null;
$('extract-form').addEventListener('submit', async e => {
  e.preventDefault(); const form = e.currentTarget, data = new FormData(form), station = selected, button = form.querySelector('button[type="submit"]');
  if (button.disabled) return;
  const target = $('extract-result'); target.textContent = 'Analyzing…'; proposed = null; button.disabled = true;
  try {
    const text = data.get('text'), source = data.get('source'), provider = data.get('provider');
    const result = await request('/api/extract', {text, provider}); proposed = {claims: result.claims, text, source, station, provider};
    const record = stations.find(s => s.id === station);
    target.innerHTML = `<p>${esc(provider)} proposals for ${esc(record ? record.name : station)}. Review before saving; reviewed claims are protected.</p>${result.claims.map((c,i) => `<p><strong>${esc(c.field)}: ${esc(c.value)}</strong> ${esc(c.evidence)} ${esc(c.warning || '')} <button type="button" class="button save-proposal" data-index="${i}">Save proposal</button></p>`).join('')}`;
  } catch (err) { target.textContent = err.message; } finally { button.disabled = false; }
});
$('extract-result').addEventListener('click', async e => {
  const b = e.target.closest('.save-proposal'); if (!b || !proposed) return;
  const c = proposed.claims[Number(b.dataset.index)];
  try { await request('/api/save-proposal', {station:proposed.station, field:c.field, value:c.value, evidence:c.evidence, source:proposed.source, source_text:proposed.text, provider:proposed.provider}); await load(); b.disabled = true; notify('Proposal saved for review.'); }
  catch (err) { notify(err.message); }
});
$('route-form').addEventListener('submit', async e => {
  e.preventDefault(); const d = new FormData(e.currentTarget), out = $('route-result'); out.textContent = 'Calculating…';
  try { const r = await request('/api/route', {origin:{lat:Number(d.get('olat')),lng:Number(d.get('olng'))},destination:{lat:Number(d.get('dlat')),lng:Number(d.get('dlng'))}}); out.textContent = `${(r.seconds/60).toFixed(1)} min · ${(r.distance_meters/1000).toFixed(1)} km · ${r.provider} · ${r.routing_preference} · ${r.calculated_at}`; }
  catch (err) { out.textContent = err.message; }
});
let businesses = [], batchResult = null, batchVersion = 0;
async function loadBusinesses() {
  try { businesses = await request('/api/businesses'); $('business-list').innerHTML = businesses.length ? businesses.map(b => `<label class="business-option"><input type="checkbox" name="business" value="${esc(b.id)}"> ${esc(b.name)} — ${esc(b.category)} (${esc(b.address)})</label>`).join('') : '<p>Import businesses to begin.</p>'; }
  catch (err) { $('business-list').textContent = err.message; }
}
let importPreview = null, importVersion = 0;
function invalidateImport() { importVersion++; importPreview = null; $('import-commit').disabled = true; }
$('import-form').addEventListener('input', invalidateImport);
$('import-form').addEventListener('change', invalidateImport);
$('import-form').addEventListener('submit', async e => {
  e.preventDefault(); invalidateImport(); const version = importVersion, data = new FormData(e.currentTarget), output = $('import-result'); output.textContent = 'Preparing preview…';
  try {
    const file = data.get('file'); if (file.size > 300000) throw new Error('File exceeds the 300 KB demo limit.');
    const columns = JSON.parse(data.get('columns')), constants = JSON.parse(data.get('constants') || '{}');
    if (!columns || Array.isArray(columns) || typeof columns !== 'object' || !constants || Array.isArray(constants) || typeof constants !== 'object') throw new Error('Column map and constants must be JSON objects.');
    const payload = {type:data.get('type'), columns, constants};
    if (/\.xlsx$/i.test(file.name)) { const bytes = new Uint8Array(await file.arrayBuffer()); let binary = ''; for (const byte of bytes) binary += String.fromCharCode(byte); payload.xlsx = btoa(binary); } else payload.csv = (await file.text()).replace(/^﻿/, '');
    const result = await request('/api/import/preview', payload); if (version !== importVersion) return;
    output.innerHTML = `<p>Source headers: ${esc(result.headers.join(', '))}</p><h3>Mapped rows (${result.rows.length})</h3><div style="overflow-x:auto"><table><thead><tr>${(result.rows.length ? Object.keys(result.rows[0]) : []).map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${result.rows.map(row => `<tr>${Object.values(row).map(v => `<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div><h3>Validation errors (${result.errors.length})</h3>${result.errors.length ? `<ul>${result.errors.map(x => `<li>Row ${esc(x.row == null ? '—' : x.row)}, ${esc(x.field || 'general')}: ${esc(x.message)}</li>`).join('')}</ul>` : '<p>No validation errors.</p>'}`;
    if (result.csv != null && !result.errors.length) { const candidate = {type:payload.type, csv:result.csv}; if (new TextEncoder().encode(JSON.stringify(candidate)).length > 450000) { output.insertAdjacentHTML('beforeend', '<p>Mapped import exceeds the server request limit. Split it into smaller files and preview each separately.</p>'); } else { importPreview = candidate; $('import-commit').disabled = false; } }
  } catch (err) { if (version === importVersion) output.textContent = err.message; }
});
$('import-commit').addEventListener('click', async () => { if (!importPreview) return; const payload = importPreview; invalidateImport(); try { const result = await request('/api/import', payload); $('import-result').textContent = `Imported ${result.imported} ${result.type}.`; await load(); await loadBusinesses(); await loadMatches(); } catch (err) { $('import-result').textContent = err.message; } });
function showBatch() {
  if (!batchResult) return;
  const snapshot = r => r.route || r;
  const complete = batchResult.results.length > 0 && batchResult.results.every(r => snapshot(r).origin && snapshot(r).destination);
  if (complete) {
    const station = stations.find(s => s.id === batchResult.station_id) || {id:batchResult.station_id, name:batchResult.station_id};
    const origin = snapshot(batchResult.results[0]).origin;
    const points = batchResult.results.map(r => ({...(businesses.find(b => b.id === r.business_id) || {id:r.business_id, name:r.business_id}), ...snapshot(r).destination}));
    renderPilotMap($('pilot-map'), {...station, coordinates:origin}, points, batchResult);
  } else $('pilot-map').replaceChildren();
  const rows = batchResult.results.filter(r => !r.route || !$('batch-filter').checked || r.route.seconds <= 900);
  $('batch-result').innerHTML = `<p>${batchResult.mode === 'mock' ? 'Offline illustration: straight-line distance at an assumed 30 km/h, NOT road travel time.' : 'Google Routes: driving, traffic unaware.'}</p>${complete ? '<p>Map uses saved route endpoint coordinates.</p>' : '<p>Map unavailable: this older comparison does not contain saved endpoint coordinates.</p>'}<p><a href="/api/routes/batch/${encodeURIComponent(batchResult.batch_id)}/export.csv">Export this comparison</a></p>${rows.length ? `<div class="table-scroll"><table class="results-table"><thead><tr><th scope="col">Business</th><th scope="col">Result</th></tr></thead><tbody>${rows.map(r => { const b = businesses.find(x => x.id === r.business_id); return `<tr><th scope="row">${esc(b ? b.name : r.business_id)}</th><td>${r.route ? `${esc((r.route.seconds/60).toFixed(1))} min, ${esc((r.route.distance_meters/1000).toFixed(1))} km — ${esc(r.route.provider)}` : esc(r.error)}</td></tr>`; }).join('')}</tbody></table></div>` : '<p>No results match the filter.</p>'}`;
}
$('batch-form').addEventListener('submit', async e => {
  e.preventDefault(); const d = new FormData(e.currentTarget), ids = d.getAll('business'), mode = d.get('mode');
  const version = ++batchVersion, station = selected;
  batchResult = null; $('pilot-map').replaceChildren();
  $('batch-result').textContent = 'Calculating…';
  try { const result = await request('/api/routes/batch', {station_id:station, business_ids:ids, mode}); if (version === batchVersion) { batchResult = result; showBatch(); } await loadHistory(); }
  catch (err) { if (version === batchVersion) $('batch-result').textContent = err.message; }
});
$('batch-filter').addEventListener('change', showBatch);
async function loadHistory() {
  try { const history = await request('/api/routes/history'); $('route-history').innerHTML = history.length ? `<div class="table-scroll"><table class="results-table"><thead><tr><th scope="col">Station</th><th scope="col">Mode</th><th scope="col">Created</th><th scope="col">Action</th></tr></thead><tbody>${history.map(x => `<tr><th scope="row">${esc(x.station_name)}</th><td>${esc(x.mode)}</td><td>${esc(x.created_at)}</td><td><button class="button open-batch" data-id="${esc(x.id)}" type="button" aria-label="Open comparison for ${esc(x.station_name)} from ${esc(x.created_at)}">Open</button></td></tr>`).join('')}</tbody></table></div>` : '<p>No saved comparisons.</p>'; } catch { $('route-history').textContent = 'Could not load comparison history.'; }
}
$('route-history').addEventListener('click', async e => { const button = e.target.closest('.open-batch'); if (!button) return; const version = ++batchVersion; try { const result = await request(`/api/routes/batch/${encodeURIComponent(button.dataset.id)}`); if (version !== batchVersion) return; selectStation(result.station_id); batchResult = result; renderList(); renderDetail(); showBatch(); loadMatches(); } catch (err) { if (version === batchVersion) notify(err.message); } });
let searchCandidates = [], candidatePage = 0, candidateSummary = '', savedCandidates = new Set(), candidateReviews = new Map(), searchVersion = 0, searchOrganization = '';
const CANDIDATES_PER_PAGE = 5;
function websiteMarkup(data) {
  if (!data || typeof data !== 'object') return '<section class="candidate-website"><h3>Website research</h3><p>Unknown — no website research result returned.</p></section>';
  const display = value => value == null || value === '' ? 'Unknown' : typeof value === 'object' ? JSON.stringify(value) : String(value);
  const findings = Array.isArray(data.findings) ? data.findings.filter(f => f && typeof f === 'object') : [];
  let source = esc(display(data.source_url));
  try { const url = new URL(data.source_url); if (url.protocol === 'https:' || url.protocol === 'http:') source = `<a href="${esc(data.source_url)}" target="_blank" rel="noopener noreferrer">${esc(data.source_url)}</a>`; } catch { /* Show unlinked references as text. */ }
  return `<section class="candidate-website"><h3>Website research · needs human review</h3><p>Provider: ${esc(display(data.provider))} · Model: ${esc(display(data.model))}</p>${data.status ? `<p>Status: ${esc(display(data.status))}</p>` : ''}${data.error ? `<p role="alert">${esc(data.error)}</p>` : ''}${data.warning ? `<p class="candidate-profile-warning">${esc(display(data.warning))}</p>` : ''}${Array.isArray(data.sources) && data.sources.length ? `<details><summary>Sources checked (${data.sources.length})</summary><ul>${data.sources.map(s => `<li>${safeLink(s.url, s.url)} · observed ${esc(display(s.observed_date))}</li>`).join('')}</ul></details>` : `<p>Source: ${source}</p>`}${findings.length ? `<dl>${findings.map(f => `<div class="candidate-profile-row"><dt>${esc(display(f.field))}</dt><dd><strong>${esc(display(f.kind))}: ${esc(f.kind === 'unknown' ? 'Unknown' : display(f.value))}</strong><p>Quote: ${esc(display(f.quote))}</p><p>Source: ${f.source_url ? safeLink(f.source_url, f.source_url) : 'Unknown'} · observed: ${esc(display(f.observed_date))}</p><p>Scope: ${esc(display(f.scope))}</p></dd></div>`).join('')}</dl>` : '<p>No website findings returned; details remain unknown.</p>'}</section>`;
}
function mapsSource(source) {
  if (!source || typeof source.uri !== 'string') return '';
  try {
    const u = new URL(source.uri), host = u.hostname.toLowerCase();
    if (u.protocol !== 'https:' || !(host === 'maps.google.com' || host === 'www.google.com' || host === 'google.com' || host === 'maps.app.goo.gl' || host === 'goo.gl')) return '';
    return `<a href="${esc(u.href)}" target="_blank" rel="noopener noreferrer">${esc(source.title || 'Google Maps')}</a>`;
  } catch { return ''; }
}
function reviewMarkup(review) {
  if (!review) return '';
  if (review.loading) return '<div class="candidate-review" role="status">Reviewing with Google Places and the gateway model…</div>';
  if (review.error) return `<div class="candidate-review" role="alert">Review failed: ${esc(review.error)}</div>`;
  const data = review.result || {}, place = data.place && typeof data.place === 'object' ? data.place : {};
  const fields = (Array.isArray(data.profile) ? data.profile : data.profile && typeof data.profile === 'object' ? Object.entries(data.profile).map(([field, item]) => ({...(item && typeof item === 'object' ? item : {}), field})) : []).filter(f => f && typeof f === 'object');
  const mapsLink = mapsSource({uri:place.google_maps_uri, title:'View on Google Maps'});
  const text = value => {
    if (Array.isArray(value)) return value.map(text).filter(Boolean).join('; ');
    if (value && typeof value === 'object') return Object.entries(value).map(([key, val]) => `${key.replace(/_/g, ' ')}: ${text(val)}`).join('; ');
    return value == null ? '' : String(value);
  };
  const sourceMarkup = source => {
    if (!source) return '';
    const uri = typeof source === 'string' ? source : (source.url || source.uri || '');
    const title = typeof source === 'object' ? (source.title || source.name || uri) : source;
    try {
      const url = new URL(uri);
      if (url.protocol === 'https:' || url.protocol === 'http:') return `<a href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">${esc(title)}</a>`;
    } catch { /* A source may be a plain reference rather than a URL. */ }
    return esc(typeof source === 'object' ? (title || text(source)) : source);
  };
  const groups = [['Place details', ['name', 'address', 'location', 'website', 'phone', 'opening_hours', 'business_status', 'types']], ['Organization', ['network', 'operator', 'affiliation', 'organization']], ['Services', ['pti', 'sga', 'gga', 'services']], ['Capacity', ['employees', 'lanes']], ['Other details', []]];
  const grouped = groups.map(([heading, keys]) => {
    const items = fields.filter(f => keys.includes(String(f.field || '').toLowerCase()) || (heading === 'Other details' && !groups.slice(0, -1).some(([, known]) => known.includes(String(f.field || '').toLowerCase()))));
    if (!items.length) return '';
    return `<section class="candidate-profile-group"><h4>${heading}</h4><dl>${items.map(f => {
      const label = f.label || String(f.field || 'Field').replace(/_/g, ' ');
      const value = text(f.value), found = f.status === 'found' && value !== '';
      const evidence = text(f.evidence), source = sourceMarkup(f.source);
      return `<div class="candidate-profile-row"><dt>${esc(label)}</dt><dd>${found ? `<strong>${esc(value)}</strong>${evidence ? `<p><span>Evidence:</span> ${esc(evidence)}</p>` : ''}${source ? `<p><span>Source:</span> ${source}</p>` : ''}` : '<span class="candidate-profile-unknown">Unknown</span>'}</dd></div>`;
    }).join('')}</dl></section>`;
  }).join('');
  return `<div class="candidate-review"><h3>Research profile</h3><p>Research results are not verified. Check the evidence and sources before using them. Adding a candidate does not verify it.</p>${data.warning ? `<p class="candidate-profile-warning">${esc(data.warning)}</p>` : ''}<div class="candidate-place"><strong>Google Places</strong>${place.name ? `<p>${esc(place.name)}</p>` : ''}${place.address ? `<p>${esc(place.address)}</p>` : ''}${mapsLink ? `<p>${mapsLink}</p>` : ''}<small>Place information provided by Google Maps.</small></div>${fields.length ? grouped : '<p>No research profile returned.</p>'}${websiteMarkup(data.enrichment)}</div>`;
}
function renderCandidates() {
  const out = $('station-search-results'), total = searchCandidates.length;
  if (!total) { out.innerHTML = `${candidateSummary}<p>No candidates returned.</p>`; return; }
  const pages = Math.ceil(total / CANDIDATES_PER_PAGE);
  candidatePage = Math.max(0, Math.min(candidatePage, pages - 1));
  const start = candidatePage * CANDIDATES_PER_PAGE;
  out.innerHTML = `${candidateSummary}<p class="candidate-count">Showing ${start + 1}–${Math.min(start + CANDIDATES_PER_PAGE, total)} of ${total} candidates</p><ul class="candidate-list">${searchCandidates.slice(start, start + CANDIDATES_PER_PAGE).map((c, offset) => { const i = start + offset; return `<li class="candidate-item" data-index="${i}"><div><strong>${esc(c.name)}</strong><p class="candidate-address">${esc(c.address)}</p><p class="candidate-meta">${esc(c.geographic_status)} · ${c.distance_km == null ? 'distance unknown' : esc(c.distance_km.toFixed(1)) + ' km straight-line'} · affiliation unverified</p>${c.provider_id ? `<p class="candidate-meta">Google Place ID: <code>${esc(c.provider_id)}</code></p>` : ''}</div><div class="candidate-actions">${c.provider_id ? `<a href="https://www.google.com/maps/search/?api=1&amp;query=${encodeURIComponent(c.name || c.address || 'place')}&amp;query_place_id=${encodeURIComponent(c.provider_id)}" target="_blank" rel="noopener noreferrer">Manual inspection: Google Maps / Street View (external)</a><small>Street View imagery may not be available.</small> ` : ''}${c.website && /^https:\/\//i.test(c.website) ? `<a href="${esc(c.website)}" target="_blank" rel="noopener noreferrer">Website</a>` : ''} <button class="button candidate-save" data-index="${i}" type="button" ${savedCandidates.has(i) || (candidateReviews.get(i) && candidateReviews.get(i).loading) ? 'disabled' : ''}>${savedCandidates.has(i) ? 'Added' : (candidateReviews.get(i) && candidateReviews.get(i).loading ? 'Reviewing…' : 'Review candidate')}</button> ${savedCandidates.has(i) ? '' : `<button class="button candidate-add" type="button" ${(candidateReviews.get(i) || {}).adding ? 'disabled' : ''}>${(candidateReviews.get(i) || {}).adding ? 'Adding…' : 'Add unverified'}</button>`}</div>${savedCandidates.has(i) ? '' : reviewMarkup(candidateReviews.get(i))}</li>`; }).join('')}</ul><nav class="candidate-pagination" aria-label="Candidate pages"><button type="button" class="button candidate-page" data-page="${candidatePage - 1}" ${candidatePage === 0 ? 'disabled' : ''}>Previous</button><span>Page ${candidatePage + 1} of ${pages}</span><button type="button" class="button candidate-page" data-page="${candidatePage + 1}" ${candidatePage === pages - 1 ? 'disabled' : ''}>Next</button></nav>`;
}
$('station-search').addEventListener('submit', async e => {
  e.preventDefault(); const form = e.currentTarget, d = new FormData(form), out = $('station-search-results'), button = form.querySelector('button[type="submit"]');
  if (button.disabled) return;
  ++searchVersion; candidateReviews = new Map(); out.textContent = 'Searching…'; button.disabled = true;
  try { const result = await request('/api/discovery/search', {organization:d.get('organization'), region:d.get('region'), center_lat:Number(d.get('center_lat')), center_lng:Number(d.get('center_lng')), radius_km:Number(d.get('radius_km'))}); searchCandidates = result.candidates; searchOrganization = String(d.get('organization')); candidatePage = 0; savedCandidates = new Set(); candidateSummary = `<p>Center ${esc(result.center_lat)}, ${esc(result.center_lng)}; radius ${esc(result.radius_km)} km straight-line. Inside: ${esc(result.counts.inside)}; outside: ${esc(result.counts.outside)}; unknown: ${esc(result.counts.unknown)}. Search is not exhaustive; affiliation is unverified.</p>`; renderCandidates(); }
  catch (err) { out.textContent = err.message; } finally { button.disabled = false; }
});
$('station-search-results').addEventListener('click', async e => {
  const pageButton = e.target.closest('.candidate-page');
  if (pageButton) { candidatePage = Number(pageButton.dataset.page); renderCandidates(); return; }
  const reviewButton = e.target.closest('.candidate-save'), addButton = e.target.closest('.candidate-add');
  if ((!reviewButton && !addButton) || (reviewButton && reviewButton.disabled) || (addButton && addButton.disabled)) return;
  const item = e.target.closest('.candidate-item'), index = Number(item.dataset.index), candidatesAtClick = searchCandidates, version = searchVersion, c = candidatesAtClick[index];
  if (!c) return;
  if (reviewButton) {
    if (candidateReviews.get(index) && (candidateReviews.get(index).loading || candidateReviews.get(index).adding)) return;
    const state = {loading:true}; candidateReviews.set(index, state); renderCandidates();
    try {
      const result = await request('/api/discovery/ai-review', {candidate:{...c, query_organization:searchOrganization}, consent:true, terms_confirmed:true});
      if (version !== searchVersion || searchCandidates !== candidatesAtClick || candidateReviews.get(index) !== state) return;
      candidateReviews.set(index, {result}); renderCandidates();
    } catch (err) {
      if (version !== searchVersion || searchCandidates !== candidatesAtClick || candidateReviews.get(index) !== state) return;
      candidateReviews.set(index, {error:err.message}); renderCandidates();
    }
    return;
  }
  if (candidateReviews.get(index) && (candidateReviews.get(index).adding || candidateReviews.get(index).loading)) return;
  if (!confirm('Add this unverified candidate? Confirm you have checked Google Places terms and may store this data. Organization affiliation remains unknown.')) return;
  if (!candidateReviews.has(index)) candidateReviews.set(index, {});
  candidateReviews.get(index).adding = true;
  addButton.disabled = true;
  try {
    const result = await request('/api/discovery/add', {name:c.name, address:c.address, organization:'Unknown', source:'', provider_id:c.provider_id || '', query_organization:c.query_organization || '', website:c.website || '', lat:c.geographic_status === 'unknown' ? null : c.lat, lng:c.geographic_status === 'unknown' ? null : c.lng});
    if (version !== searchVersion || searchCandidates !== candidatesAtClick) return;
    savedCandidates.add(index); renderCandidates(); selectStation(result.id); await load(); await loadMatches(); notify('Unverified station added.');
  } catch (err) { if (version === searchVersion && searchCandidates === candidatesAtClick) { const review = candidateReviews.get(index); if (review) review.adding = false; renderCandidates(); notify(err.message); } }

});
async function loadMatches() {
  const out = $('company-matches'); if (!selected) return;
  try {
    const companies = await request('/api/companies');
    out.innerHTML = `<p>Selected station: ${esc((stations.find(s => s.id === selected) || {}).name || selected)}</p>` + (companies.length ? companies.map(c => { const link = c.stations.find(s => s.id === selected), count = c.employee_count || {}; return `<div class="company-entry"><strong>${esc(c.name)}</strong> · ${esc(c.linked_station_count)} linked location(s)<form class="company-count" data-id="${esc(c.id)}"><h3>Company employees</h3><label>Count (blank = unknown)<input name="value" type="number" min="0" step="1" value="${esc(count.value == null ? '' : count.value)}"></label><label>Evidence<input name="evidence" value="${esc(count.evidence || '')}"></label><label>Source URL or reference<input name="source" value="${esc(count.source || '')}"></label><label>Status<select name="status">${['needs review','approved','rejected'].map(v => `<option ${v === (count.status || 'needs review') ? 'selected' : ''}>${v}</option>`).join('')}</select></label><button class="button" type="submit">Save company count</button></form>${link ? `<p>Linked. Evidence: ${esc(link.evidence_source)} ${esc(link.evidence_note)} <button type="button" class="button unlink-company" data-id="${esc(c.id)}">Unlink</button></p><form class="link-company" data-id="${esc(c.id)}"><label>Update evidence<input name="evidence" value="${esc(link.evidence_note)}" required></label><button class="button" type="submit">Update evidence</button></form>` : `<form class="link-company" data-id="${esc(c.id)}"><label>Evidence source or note<input name="evidence" maxlength="2000" required></label><button class="button" type="submit">Confirm company link</button></form>`}</div>`; }).join('') : '<p>No operating companies yet. Add one above.</p>');
  } catch (err) { out.textContent = err.message; }
}
$('company-form').addEventListener('submit', async e => { e.preventDefault(); const form = e.currentTarget; $('company-create-result').textContent = ''; try { const d = new FormData(form); await request('/api/companies', {name:d.get('name')}); form.reset(); await loadMatches(); notify('Company added.'); } catch (err) { $('company-create-result').textContent = err.message; } });
$('company-matches').addEventListener('click', async e => { const b = e.target.closest('.unlink-company'); if (!b) return; if (!confirm('Unlink this company from the station? The history will be retained.')) return; try { await request('/api/station-company-links/unlink', {station_id:selected, company_id:b.dataset.id}); await loadMatches(); notify('Company unlinked; history retained.'); } catch (err) { notify(err.message); } });
$('company-matches').addEventListener('submit', async e => { const form = e.target.closest('.company-count'); if (!form) return; e.preventDefault(); const d = new FormData(form), raw = d.get('value'); try { await request('/api/company-employee-count', {company_id:form.dataset.id, value:raw === '' ? null : Number(raw), evidence:d.get('evidence'), source:d.get('source'), status:d.get('status')}); await loadMatches(); notify('Company count saved.'); } catch (err) { notify(err.message); } });
$('company-matches').addEventListener('submit', async e => { const form = e.target.closest('.link-company'); if (!form) return; e.preventDefault(); if (!confirm('Confirm this station belongs to the selected operating company based on the supplied evidence?')) return; try { await request('/api/station-company-links', {station_id:selected, company_id:form.dataset.id, reviewed:true, evidence_note:new FormData(form).get('evidence'), evidence_source:''}); await loadMatches(); notify('Company relationship saved.'); } catch (err) { notify(err.message); } });
Promise.all([load(), loadBusinesses(), loadHistory()]).then(loadMatches);
