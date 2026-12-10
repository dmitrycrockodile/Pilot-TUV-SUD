from collections import Counter, defaultdict
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

source = Path('WP1_pilot_gga_brettner_review.xlsx')
output = Path('WP1_coverage_latest_review.xlsx')
if output.exists():
    raise FileExistsError(f'Refusing to overwrite {output}')
w = load_workbook(source, data_only=True, keep_links=False)
rows = list(w['Field evidence'].values)[1:]
assert len(rows) == 140 and len({r[0] for r in rows}) == 14
assert len({(r[0], r[2]) for r in rows}) == 140
fields = defaultdict(list)
for row in rows:
    fields[row[2]].append(row)
assert len(fields) == 10 and all(len(v) == 14 for v in fields.values())
report = Workbook()
s = report.active
s.title = 'Coverage'
s.append(['Target field', 'Filled N', 'Total M', 'Filled %', 'Unknown N', 'High confidence', 'Medium confidence', 'Low confidence', 'Unknown confidence', 'Source URL present', 'Source URL unavailable'])
for field, entries in fields.items():
    filled = sum(str(r[3] or '').strip().lower() not in ('', 'unbekannt', 'unknown', 'неизвестно') for r in entries)
    levels = Counter(r[6] for r in entries)
    present = sum(str(r[4] or '').strip().lower() not in ('', 'not available', 'unbekannt') for r in entries)
    s.append([field, filled, 14, round(100 * filled / 14, 1), 14 - filled, levels['high'], levels['medium'], levels['low'], levels['unknown'], present, 14 - present])
s.freeze_panes = 'B2'
s.auto_filter.ref = s.dimensions
s.row_dimensions[1].height = 32
s.column_dimensions['A'].width = 30
for i in range(2, 12): s.column_dimensions[get_column_letter(i)].width = 20
for cell in s[1]:
    cell.font = Font(bold=True, color='FFFFFF')
    cell.fill = PatternFill('solid', fgColor='174F88')
    cell.alignment = Alignment(wrap_text=True, vertical='center')
m = report.create_sheet('Methodology')
notes = [
    ('Scope', 'Calculated directly from WP1_pilot_gga_brettner_review.xlsx, Field evidence. Fourteen address records: 13 historical stations and one unverified Schaller candidate. Ten substantive fields per record.'),
    ('Filled definition', 'A displayed value other than blank or unknown counts as filled. Partial findings, historical figures, minima and estimates count as filled; this does not mean the value is verified, current or a complete total.'),
    ('Employee figures', 'The three filled employee fields are reported 2024 company-wide averages from secondary sources; the HAS4 figure relies on a search extract and the underlying primary reports were not read. They are not current station headcounts.'),
    ('Lane figures', 'Six lane fields include reported minima and low-confidence visual estimates. Vehicle-sized openings are treated as estimated lanes under the pilot rule; openings are not confirmed inspection lanes or facility totals.'),
    ('Service scope', 'SGA includes company-level service findings where station delivery is unconfirmed. GGA includes company-level accident reconstruction evidence for Hertel and Brettner; neither establishes court appointment or station-level delivery.'),
    ('Confidence and sources', 'Confidence is an indicative assessment, not a calibrated probability. Source URL present means a reference is listed, including for unknown values; it does not establish support, access or current validity.'),
    ('Limitations', 'Coverage is not extraction accuracy or market coverage. Dates and evidence limitations are in the source workbook. Time/cost per station and source-category breakdown are not established here. Review source rights and personal information before sharing.')]
for key, value in notes:
    m.append([key, value])
    m.cell(m.max_row, 1).font = Font(bold=True, color='174F88')
    m.cell(m.max_row, 2).alignment = Alignment(wrap_text=True, vertical='top')
    m.row_dimensions[m.max_row].height = 65
m.column_dimensions['A'].width = 24
m.column_dimensions['B'].width = 110
report.save(output)
check = load_workbook(output, data_only=False)
assert check['Coverage'].max_row == 11
assert all(c.data_type != 'f' for sh in check for row in sh for c in row)
print('Saved', output)
for row in list(check['Coverage'].values)[1:]:
    if row[0] in ('# Mitarbeiter', '# Gassen'):
        print(row[0], row[1], '/', row[2])
