from collections import defaultdict
from copy import copy
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

source = Path('WP1_pilot_with_schaller_candidate.xlsx')
output = Path('WP1_pilot_scored_review.xlsx')
if output.exists():
    raise FileExistsError(f'Refusing to overwrite {output}')
w = load_workbook(source, keep_links=False)
e = w['Field evidence']
s = w['Zieltabelle']
assert e.max_row == 141 and s.max_row == 15
by_station = defaultdict(list)
for row in e.iter_rows(min_row=2):
    station, address, field, value, url, status, old_conf, context = [c.value for c in row[:8]]
    text = str(value or '').strip().lower()
    src = str(url or '').strip().lower() not in ('', 'not available', 'unbekannt')
    labels = str(status or '').lower()
    if text in ('', 'unbekannt', 'unknown', 'неизвестно'):
        confidence, points = 'unknown', 0
    elif str(old_conf).lower() in ('low', 'medium', 'high'):
        confidence = str(old_conf).lower()
        points = {'low': 25, 'medium': 50, 'high': 75}[confidence] if src else 0
    elif 'unverified' in labels:
        confidence, points = 'low', 25 if src else 0
    elif 'частично' in labels or ('подтверждено' in labels and 'неизвестно' in labels):
        confidence, points = 'medium', 50 if src else 0
    elif 'подтверждено' in labels:
        confidence, points = 'high', 75 if src else 0
    else:
        confidence, points = 'unknown', 0
    # Scores are provisional, source-backed evidence coverage, not truth probabilities.
    row[6].value = confidence
    row[7].value = str(context or '') + ' | Provisional confidence from historical evidence status; not independently re-verified.'
    e.cell(row[0].row, 9, points)
    by_station[station].append(points)
e.cell(1, 9, 'Evidence points (0–75)')
assert len(by_station) == 14 and all(len(v) == 10 for v in by_station.values())
score = w.create_sheet('Pilot score')
score.append(['Station ID', 'Address', 'Evidence score / 100', 'Fields scored', 'Meaning'])
for station, points in by_station.items():
    address = next(e.cell(i, 2).value for i in range(2, e.max_row + 1) if e.cell(i, 1).value == station)
    # 75 is the maximum available in this dated, not currently verified pilot.
    total = round(sum(points) / 750 * 100, 1)
    score.append([station, address, total, 10, 'Provisional source-backed evidence coverage; not accuracy'])
score.freeze_panes = 'A2'
score.auto_filter.ref = score.dimensions
for col, width in enumerate((22, 55, 23, 16, 65), 1): score.column_dimensions[get_column_letter(col)].width = width
for c in score[1]:
    c.font = Font(bold=True, color='FFFFFF')
    c.fill = PatternFill('solid', fgColor='174F88')
for row in score.iter_rows():
    for cell in row: cell.alignment = Alignment(vertical='top', wrap_text=True)
e.column_dimensions['I'].width = 23
m = w['Methodology']
m.append(['Pilot score (provisional)', 'Ten equally weighted substantive fields: organization, name, locations, address, PTI, SGA, GGA, employees, lanes, legal form. Historical confirmed with a source = high / 75 points; partial = medium / 50; unverified = low / 25; unknown or missing field source = 0. Existing lane confidence is retained. Combined SGA uses the more cautious partial category if one component is unknown. Divide sum by 750 and multiply by 100. Scores express evidence coverage under this proposed rule, not factual accuracy or probability. A source URL is not proof of a claim. Confidence is an indicative mapping of historical labels, not a new independent review.'])
m.cell(m.max_row,2).alignment = Alignment(vertical='top',wrap_text=True)
w.save(output)
check = load_workbook(output, data_only=False, keep_links=False)
assert check['Field evidence'].max_row == 141 and check['Pilot score'].max_row == 15
assert all(c.data_type != 'f' for sh in check for row in sh for c in row)
print('Saved', output, 'with', len(by_station), 'station scores')
