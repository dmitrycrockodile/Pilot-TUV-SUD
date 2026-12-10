import csv
from collections import Counter
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

output = Path('WP2_15_minute_review.xlsx')
if output.exists():
    raise FileExistsError(f'Refusing to overwrite {output}')

def read(path, encoding='utf-8-sig'):
    with open(path, encoding=encoding, newline='') as f:
        return list(csv.DictReader(f))

rows = []
def add(target, address, name, category, seconds, km, checked, source, note):
    seconds = float(seconds); km = float(km)
    if not (0 <= seconds <= 900 and km >= 0):
        return
    rows.append([target, address, name, category, round(seconds / 60, 2), round(km, 2), seconds, checked, 'OSRM driving; no live traffic', source or 'Not available', note])

historical = read('wp2_historical_review/routes.csv')
for r in historical:
    if r['origin_label'] in ('HAS4', 'Brettner', 'Hertel') and r['within_15_minutes_inclusive'] == 'yes':
        add(r['origin_label'], r['origin_address_as_reported'], r['destination_name'], 'Public TÜV SÜD site candidate', r['duration_seconds_original'], r['distance_km_original'], r['route_date'], r['site_source_url'], 'Historical site candidate; identity and entrances require review.')

ids = {'historical-pilot-01':'HAS4', 'historical-pilot-12':'Brettner', 'historical-pilot-13':'Hertel'}
osm = read('wp2_osm_review/routes.csv')
for ident, label in ids.items():
    matches = [r for r in osm if r['target_id'] == ident and r['within_15_min'] == 'yes']
    # One closest road-route example per category to keep the review concise.
    for category in ('car_repair', 'car'):
        candidates = [r for r in matches if r['osm_category'] == category]
        if candidates:
            r = min(candidates, key=lambda x: float(x['driving_seconds']))
            add(label, r['target_address'], r['candidate_name'], 'Workshop candidate' if category == 'car_repair' else 'Dealer candidate', r['driving_seconds'], float(r['driving_metres'])/1000, r['checked_utc'], r['osm_url'], 'OSM candidate; status and customer relationship unverified.')

for r in read('wp2_historical_review/schaller_routes.csv', 'utf-8'):
    add('Schaller', 'Carl-Maria-von-Weber-Straße 2, 93053 Regensburg', r['destination'] + ' — ' + r['address'], 'Public TÜV SÜD site candidate', r['duration_seconds'], r['distance_km'], 'Not retained', '', 'Routing timestamp and raw response not retained; unverified entrances.')
for r in read('wp2_historical_review/schaller_business_routes.csv', 'utf-8'):
    add('Schaller', r['origin_address'], r['candidate'], r['category'].capitalize() + ' candidate', r['duration_seconds'], float(r['distance_metres'])/1000, r['route_checked_utc'], r['source'], 'Historical OSM candidate; identity and customer relationship unverified.')

assert len({r[0] for r in rows}) == 4 and all(r[6] <= 900 for r in rows)
w = Workbook(); s = w.active; s.title = 'Routes under 15 min'
s.append(['Target','Target address','Destination','Category','Minutes (rounded)','Road km (rounded)','Original seconds','Route date / UTC','Routing method','Source URL','Limitations'])
for row in rows: s.append(row)
s.freeze_panes = 'C2'; s.auto_filter.ref = s.dimensions
for c in s[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='174F88'); c.alignment=Alignment(wrap_text=True,vertical='center')
s.row_dimensions[1].height=32
for i,width in enumerate((18,48,44,28,20,20,20,28,33,65,78),1): s.column_dimensions[get_column_letter(i)].width=width
for row in s.iter_rows(min_row=2):
    for c in row: c.alignment=Alignment(vertical='top',wrap_text=True)
m=w.create_sheet('Read me')
notes=[('Scope','Four target locations: HAS4, Brettner, Hertel and Schaller. Only sampled routes whose original duration is <=900 seconds are shown. Empty categories are not evidence that no locations exist.'),('Selection','Historical site candidates: all <=15 min among nine sampled public TÜV SÜD sites. Workshop/dealer sample: fastest road route per category among up to two nearest named OSM candidates selected by straight-line distance within 10 km. Schaller: two previously sampled sites and four previously selected business candidates. Not comprehensive.'),('Dates','Historical TÜV SÜD site routes: 21 November 2026. OSM business routes: 10 December 2026, using an OSM snapshot. Schaller business routes: 10 December 2026 from a 21 November OSM extract. Schaller site route timestamp and raw response were not retained.'),('Routing','OSRM road-model estimates, target to destination, without live traffic; coordinates are not verified vehicle entrances. Rounded minutes are for display; filtering uses original seconds.'),('Identity','TÜV SÜD sites are public comparison candidates; workshops and dealers are OSM candidates. No customer relationships or current business status were verified. Schaller is an unverified candidate with unknown network affiliation.'),('Rights','© OpenStreetMap contributors, ODbL 1.0: https://www.openstreetmap.org/copyright. Review attribution, ODbL and other source rights before distribution.'),('Inputs','wp2_historical_review/routes.csv, schaller_routes.csv, schaller_business_routes.csv; wp2_osm_review/routes.csv. Source links and notes in the accompanying review files may provide further context.')]
for key,text in notes: m.append([key,text])
m.column_dimensions['A'].width=20; m.column_dimensions['B'].width=110
for row in m:
    row[0].font=Font(bold=True,color='174F88')
    row[1].alignment=Alignment(wrap_text=True,vertical='top')
    m.row_dimensions[row[0].row].height=60
w.save(output)
t=load_workbook(output, data_only=False); assert t['Routes under 15 min'].max_row == len(rows)+1 and all(c.data_type != 'f' for sh in t for row in sh for c in row)
print('Saved', output, 'routes',len(rows),'by target',dict(Counter(r[0] for r in rows)))
