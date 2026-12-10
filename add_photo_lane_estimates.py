from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment

src = Path('WP1_pilot_staff_lanes_v2.xlsx')
out = Path('WP1_pilot_photo_lanes_review.xlsx')
if out.exists(): raise FileExistsError(out)
w = load_workbook(src, keep_links=False)
s = w['Zieltabelle']; e = w['Field evidence']; scores = w['Pilot score']
updates = {
 'station10': ('https://kues-schierling.de/wordpress/wp-content/uploads/2024/03/pruefstelle-aem-schierling-ertl-mally-1200x800px.jpg', 'https://kues-schierling.de/anfahrt/'),
 'station11': ('https://ib-obermeier.de/wordpress/wp-content/uploads/2019/07/kues-pruefstelle-abensberg-1024x640.jpg', 'https://ib-obermeier.de/unsere-pruefstelle/'),
}
for station, (url, page) in updates.items():
    index = int(station.removeprefix('station')) + 1
    note = ('Two vehicle-sized doors visible in operator station photo, inspected 2026-12-10. '
            'Under pilot rule treated as estimated lanes; closed doors do not establish equipment or total. '
            'Photo date unknown. Source page: ' + page)
    s.cell(index, 10, '2 (sichtbare Tore; Schätzung)')
    s.cell(index, 11, 'low')
    s.cell(index, 21, url)
    s.cell(index, 10).comment = Comment(note, 'Pilot review')
    matches = [row for row in e.iter_rows(min_row=2) if row[0].value == station and row[2].value == '# Gassen']
    assert len(matches) == 1
    r = matches[0]
    r[3].value = '2 (sichtbare Tore; Schätzung)'; r[4].value = url
    r[5].value = 'visual estimate'; r[6].value = 'low'; r[7].value = note; r[8].value = 25
for row in scores.iter_rows(min_row=2):
    station = row[0].value
    if station not in updates: continue
    points = [e.cell(i, 9).value or 0 for i in range(2, e.max_row + 1) if e.cell(i, 1).value == station]
    assert len(points) == 10
    row[2].value = round(sum(points) / 750 * 100, 1)
m = w['Methodology']
m.append(['Photo lane estimates', 'AEM Schierling and Obermeier Abensberg each show two vehicle-sized closed doors in operator photos inspected 10 December 2026. These are low-confidence estimated lanes under the pilot rule, not confirmed inspection lanes or facility totals. Photo dates are unknown.'])
m.cell(m.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
w.save(out)
check = load_workbook(out, keep_links=False)
assert check['Zieltabelle'].max_row == 15 and check['Field evidence'].max_row == 141
assert all(c.data_type != 'f' for sh in check for row in sh for c in row)
print(out)
