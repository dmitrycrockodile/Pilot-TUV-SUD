/* Offline schematic only. Coordinates are never sent to a service. */
(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';

  function coordinates(record) {
    if (!record) return null;
    var point = record.coordinates || record;
    function number(value) {
      return value === null || value === undefined || String(value).trim() === '' ? NaN : Number(value);
    }
    var lat = number(point.lat), lng = number(point.lng);
    return Number.isFinite(lat) && Number.isFinite(lng) && Math.abs(lat) <= 90 && Math.abs(lng) <= 180
      ? { lat: lat, lng: lng } : null;
  }

  function svgNode(name, attrs) {
    var node = document.createElementNS(NS, name);
    Object.keys(attrs || {}).forEach(function (key) { node.setAttribute(key, attrs[key]); });
    return node;
  }

  // station.coordinates or station.lat/lng; businesses have lat/lng.
  // results may be an array or a batch response with a results array.
  window.renderPilotMap = function renderPilotMap(element, station, businesses, results) {
    if (!element || typeof element.replaceChildren !== 'function') throw new TypeError('A map container element is required.');
    var origin = coordinates(station);
    var list = Array.isArray(businesses) ? businesses : [];
    var resultList = Array.isArray(results) ? results : (results && Array.isArray(results.results) ? results.results : []);
    var resultById = new Map(resultList.map(function (result) { return [result.business_id, result]; }));
    var points = [];
    if (origin) points.push({ point: origin, record: station, station: true });
    list.forEach(function (business) {
      var point = coordinates(business);
      if (point) points.push({ point: point, record: business, result: resultById.get(business.id) });
    });

    var wrapper = document.createElement('div');
    wrapper.className = 'pilot-map';
    var heading = document.createElement('div');
    heading.className = 'pilot-map__heading';
    var title = document.createElement('strong');
    title.textContent = 'Relative locations';
    var caption = document.createElement('span');
    caption.textContent = 'Schematic only · no roads or travel-time contours';
    heading.append(title, caption);
    wrapper.appendChild(heading);

    if (!points.length) {
      var empty = document.createElement('p');
      empty.className = 'pilot-map__empty';
      empty.textContent = 'No valid coordinates available to display.';
      wrapper.appendChild(empty);
    } else {
      var svg = svgNode('svg', { viewBox: '0 0 800 400', role: 'img', 'aria-label': 'Schematic relative geographic positions. Refer to the accompanying table for details.' });
      svg.classList.add('pilot-map__canvas');
      var background = svgNode('rect', { x: 0, y: 0, width: 800, height: 400, class: 'pilot-map__background' });
      svg.appendChild(background);
      // Unwrap longitudes around the first point to avoid an artificial date-line span.
      var baseLng = points[0].point.lng;
      var meanLat = points.reduce(function (sum, item) { return sum + item.point.lat; }, 0) / points.length;
      var longitudeScale = Math.max(0.000001, Math.cos(meanLat * Math.PI / 180));
      points.forEach(function (item) {
        var delta = ((item.point.lng - baseLng + 540) % 360) - 180;
        item.x = delta * longitudeScale;
        item.y = item.point.lat;
      });
      var xs = points.map(function (item) { return item.x; });
      var ys = points.map(function (item) { return item.y; });
      var minX = Math.min.apply(null, xs), maxX = Math.max.apply(null, xs);
      var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
      var scale = Math.min((800 - 100) / (maxX - minX || 1e-9), (400 - 100) / (maxY - minY || 1e-9));
      var centerX = (minX + maxX) / 2, centerY = (minY + maxY) / 2;
      points.forEach(function (item) {
        var x = 400 + (item.x - centerX) * scale;
        var y = 200 - (item.y - centerY) * scale;
        var group = svgNode('g', { class: 'pilot-map__point ' + (item.station ? 'pilot-map__point--station' : 'pilot-map__point--business'), transform: 'translate(' + x + ' ' + y + ')' });
        var info = svgNode('title');
        var name = item.record.name || (item.station ? 'Station' : 'Business');
        info.textContent = name + (item.result && item.result.error ? ' — route unavailable' : '');
        group.appendChild(info);
        if (item.station) {
          group.appendChild(svgNode('path', { d: 'M 0 -11 L 11 0 L 0 11 L -11 0 Z' }));
        } else {
          group.appendChild(svgNode('circle', { r: 8 }));
        }
        svg.appendChild(group);
      });
      var north = svgNode('text', { x: 774, y: 28, 'text-anchor': 'middle', class: 'pilot-map__north' });
      north.textContent = 'N ↑';
      svg.appendChild(north);
      wrapper.appendChild(svg);
      var note = document.createElement('p');
      note.className = 'pilot-map__note';
      var missing = list.length - (points.length - (origin ? 1 : 0));
      note.textContent = (!origin ? 'Station coordinates unavailable. ' : '') + (missing ? missing + ' business location' + (missing === 1 ? '' : 's') + ' unavailable. ' : '') + 'Overlapping locations may hide one another.';
      wrapper.appendChild(note);
    }
    var legend = document.createElement('div');
    legend.className = 'pilot-map__legend';
    [['station', 'Station'], ['business', 'Business']].forEach(function (entry) {
      var label = document.createElement('span');
      var mark = document.createElement('i');
      mark.className = 'pilot-map__key pilot-map__key--' + entry[0];
      mark.setAttribute('aria-hidden', 'true');
      label.append(mark, document.createTextNode(entry[1]));
      legend.appendChild(label);
    });
    wrapper.appendChild(legend);
    element.replaceChildren(wrapper);
  };
}());
