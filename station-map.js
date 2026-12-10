/* OpenStreetMap tiles are loaded directly by the browser; no external map scripts. */
(function () {
  'use strict';
  var states = new WeakMap(), TILE = 256, MAX_LAT = 85.05112878;
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function number(value) {
    return value == null || typeof value === 'boolean' || String(value).trim() === '' ? NaN : Number(value);
  }
  function point(station) {
    if (!station) return null;
    var p = station.coordinates || station, lat = number(p.lat), lng = number(p.lng);
    if (!Number.isFinite(lat) || !Number.isFinite(lng) || Math.abs(lat) > MAX_LAT || Math.abs(lng) > 180) return null;
    var sin = Math.sin(lat * Math.PI / 180);
    return { lat: lat, lng: lng, x: (lng + 180) / 360, y: (1 - Math.log((1 + sin) / (1 - sin)) / (2 * Math.PI)) / 2 };
  }
  function size(state) {
    return { w: state.canvas.clientWidth || 800, h: state.canvas.clientHeight || 400 };
  }
  function fit(state) {
    var pts = state.points, dims = size(state);
    if (!pts.length) { state.x = 0.5; state.y = 0.5; state.z = 2; return; }
    // Find the shortest longitudinal interval, including across the antimeridian.
    var xs = pts.map(function (p) { return p.location.x % 1; }).sort(function (a, b) { return a - b; });
    var gap = -1, start = xs[0];
    xs.forEach(function (x, i) {
      var next = i + 1 < xs.length ? xs[i + 1] : xs[0] + 1;
      if (next - x > gap) { gap = next - x; start = next % 1; }
    });
    var minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    pts.forEach(function (p) {
      var x = p.location.x % 1; if (x < start) x += 1;
      minX = Math.min(minX, x); maxX = Math.max(maxX, x);
      minY = Math.min(minY, p.location.y); maxY = Math.max(maxY, p.location.y);
    });
    state.x = (minX + maxX) / 2; state.y = (minY + maxY) / 2;
    var zoomX = Math.log2(Math.max(1, dims.w - 80) / (TILE * Math.max(maxX - minX, 0.000001)));
    var zoomY = Math.log2(Math.max(1, dims.h - 80) / (TILE * Math.max(maxY - minY, 0.000001)));
    state.z = Math.max(1, Math.min(12, Math.floor(Math.min(zoomX, zoomY))));
  }
  function draw(state) {
    var dims = size(state), world = TILE * Math.pow(2, state.z), count = Math.pow(2, state.z);
    var left = state.x * world - dims.w / 2, top = state.y * world - dims.h / 2;
    state.tiles.replaceChildren(); state.markers.replaceChildren();
    var firstX = Math.floor(left / TILE), lastX = Math.floor((left + dims.w) / TILE);
    var firstY = Math.max(0, Math.floor(top / TILE)), lastY = Math.min(count - 1, Math.floor((top + dims.h) / TILE));
    for (var y = firstY; y <= lastY; y++) for (var x = firstX; x <= lastX; x++) {
      var img = el('img', 'station-overview__tile');
      img.alt = ''; img.draggable = false;
      img.style.left = (x * TILE - left) + 'px'; img.style.top = (y * TILE - top) + 'px';
      img.addEventListener('error', function () { state.failure.hidden = false; });
      img.src = 'https://tile.openstreetmap.org/' + state.z + '/' + ((x % count + count) % count) + '/' + y + '.png';
      state.tiles.appendChild(img);
    }
    state.points.forEach(function (item) {
      var location = item.location, selected = item.station.id === state.selected;
      var x = location.x + Math.round(state.x - location.x);
      var px = x * world - left, py = location.y * world - top;
      if (px < -24 || px > dims.w + 24 || py < -24 || py > dims.h + 24) return;
      var name = item.station.name || String(item.station.id == null ? 'Unnamed station' : item.station.id);
      var marker = el('button', 'station-overview__marker' + (selected ? ' is-selected' : ''), selected ? '✓' : '');
      marker.type = 'button'; marker.style.left = px + 'px'; marker.style.top = py + 'px';
      marker.title = name + ' · ' + location.lat + ', ' + location.lng;
      marker.setAttribute('aria-label', marker.title); marker.setAttribute('aria-pressed', selected ? 'true' : 'false');
      marker.addEventListener('click', function () { if (typeof state.onSelect === 'function') state.onSelect(item.station.id); });
      state.markers.appendChild(marker);
    });
    state.zoomIn.disabled = state.z >= 19; state.zoomOut.disabled = state.z <= 1;
  }
  function create(element) {
    var state = { element: element }, root = el('section', 'station-overview');
    state.root = root; root.setAttribute('aria-label', 'Station geographic overview');
    var heading = el('div', 'station-overview__heading');
    heading.append(el('strong', '', 'Station overview'), el('span', '', 'OpenStreetMap · north up'));
    state.summary = el('p', 'station-overview__summary');
    state.canvas = el('div', 'station-overview__canvas');
    state.canvas.setAttribute('aria-label', 'Station map. Drag to pan; use zoom buttons or the station list.');
    state.tiles = el('div', 'station-overview__tiles'); state.markers = el('div', 'station-overview__markers');
    var controls = el('div', 'station-overview__controls');
    state.zoomIn = el('button', '', '+'); state.zoomOut = el('button', '', '−');
    state.zoomIn.type = state.zoomOut.type = 'button';
    state.zoomIn.setAttribute('aria-label', 'Zoom in'); state.zoomOut.setAttribute('aria-label', 'Zoom out');
    state.zoomIn.addEventListener('click', function () { if (state.z < 19) { state.z++; draw(state); } });
    state.zoomOut.addEventListener('click', function () { if (state.z > 1) { state.z--; draw(state); } });
    controls.append(state.zoomIn, state.zoomOut);
    state.failure = el('p', 'station-overview__failure', 'Some map tiles could not be loaded. Station markers and the list remain available.'); state.failure.hidden = true;
    var attribution = el('div', 'station-overview__attribution');
    var link = el('a', '', '© OpenStreetMap contributors'); link.href = 'https://www.openstreetmap.org/copyright'; link.target = '_blank'; link.rel = 'noopener noreferrer'; attribution.appendChild(link);
    state.canvas.append(state.tiles, state.markers, controls, attribution);
    var note = el('p', 'station-overview__note', 'Map images are requested from OpenStreetMap, which receives your IP address and the map viewport (tile coordinates). Use the station list to select overlapping locations. ✓ marks the selection.');
    var details = el('details', 'station-overview__list-details');
    details.appendChild(el('summary', 'station-overview__list-title', 'Show plotted stations and coordinates'));
    state.list = el('ol', 'station-overview__list'); details.appendChild(state.list);
    root.append(heading, state.summary, state.canvas, state.failure, note, details); element.replaceChildren(root);
    var drag = null;
    state.canvas.addEventListener('pointerdown', function (event) {
      if (event.button !== 0 || event.target.closest('button, a')) return;
      drag = { x: event.clientX, y: event.clientY, cx: state.x, cy: state.y, id: event.pointerId };
      state.canvas.setPointerCapture(event.pointerId); state.canvas.classList.add('is-dragging');
    });
    state.canvas.addEventListener('pointermove', function (event) {
      if (!drag || event.pointerId !== drag.id) return;
      var world = TILE * Math.pow(2, state.z);
      state.x = drag.cx - (event.clientX - drag.x) / world;
      state.y = Math.max(0, Math.min(1, drag.cy - (event.clientY - drag.y) / world)); draw(state);
    });
    function end(event) { if (drag && event.pointerId === drag.id) { drag = null; state.canvas.classList.remove('is-dragging'); } }
    state.canvas.addEventListener('pointerup', end); state.canvas.addEventListener('pointercancel', end); state.canvas.addEventListener('lostpointercapture', end);
    if (typeof ResizeObserver !== 'undefined') {
      state.observer = new ResizeObserver(function () { if (state.root.isConnected) draw(state); else state.observer.disconnect(); });
      state.observer.observe(state.canvas);
    }
    return state;
  }
  // Stations: {id, name, coordinates: {lat, lng}}; the caller owns selection.
  window.renderStationOverview = function (element, stations, selectedId, onSelect) {
    if (!element || typeof element.replaceChildren !== 'function') throw new TypeError('A station overview container is required.');
    var records = Array.isArray(stations) ? stations : [], points = [];
    records.forEach(function (station) { var location = point(station); if (location) points.push({ station: station, location: location }); });
    var signature = JSON.stringify(points.map(function (p) { return [p.station.id, p.location.lat, p.location.lng]; }));
    var state = states.get(element);
    if (!state || state.root.parentNode !== element) { if (state && state.observer) state.observer.disconnect(); state = create(element); states.set(element, state); }
    var previousSelection = state.selected;
    state.points = points; state.selected = selectedId; state.onSelect = onSelect;
    state.summary.textContent = points.length + ' station' + (points.length === 1 ? '' : 's') + ' plotted · ' + (records.length - points.length) + ' missing or invalid coordinates (including latitudes outside the Web Mercator range).';
    if (state.signature !== signature) { state.signature = signature; fit(state); }
    if (previousSelection !== undefined && previousSelection !== selectedId) {
      var selectedPoint = points.find(function (item) { return item.station.id === selectedId; });
      if (selectedPoint) { state.x = selectedPoint.location.x + Math.round(state.x - selectedPoint.location.x); state.y = selectedPoint.location.y; }
    }
    state.list.replaceChildren();
    points.forEach(function (item) {
      var station = item.station, selected = station.id === selectedId;
      var name = station.name || String(station.id == null ? 'Unnamed station' : station.id);
      var li = el('li'), button = el('button', 'station-overview__list-button' + (selected ? ' is-selected' : ''), name);
      button.type = 'button'; button.setAttribute('aria-pressed', selected ? 'true' : 'false');
      button.addEventListener('click', function () { if (typeof state.onSelect === 'function') state.onSelect(station.id); });
      li.append(button, el('span', 'station-overview__coordinates', item.location.lat + ', ' + item.location.lng)); state.list.appendChild(li);
    });
    draw(state);
  };
}());
