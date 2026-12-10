import csv
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

output = Path('WP1_coverage_14_stations.xlsx')
if output.exists():
    raise FileExistsError(f'Refusing to overwrite {output}')
with Path('WP1_coverage_14_stations.csv').open(encoding='utf-8-sig', newline='') as f:
    rows = list(csv.reader(f))
assert len(rows) == 11
w = Workbook()
s = w.active
s.title = 'Coverage'
for row in rows:
    s.append(row)
for row in s.iter_rows(min_row=2):
    for c in row[1:]:
        c.value = float(c.value) if '.' in c.value else int(c.value)
s.freeze_panes = 'B2'
s.auto_filter.ref = s.dimensions
for c in s[1]:
    c.font = Font(bold=True, color='FFFFFF')
    c.fill = PatternFill('solid', fgColor='174F88')
    c.alignment = Alignment(wrap_text=True, vertical='center')
s.row_dimensions[1].height = 32
s.column_dimensions['A'].width = 30
for i in range(2, s.max_column + 1):
    s.column_dimensions[get_column_letter(i)].width = 20
m = w.create_sheet('Methodology')
for i, line in enumerate(Path('WP1_coverage_14_methodology.txt').read_text(encoding='utf-8').splitlines(), 1):
    m.cell(i, 1, line)
    m.cell(i, 1).alignment = Alignment(wrap_text=True, vertical='top')
    if len(line) > 100: m.row_dimensions[i].height = 90
m.column_dimensions['A'].width = 100
m['A1'].font = Font(bold=True, size=14, color='174F88')
w.save(output)
test = load_workbook(output, data_only=False)
assert test['Coverage'].max_row == 11 and test['Coverage'].max_column == 11
assert test['Methodology']['A1'].value
assert all(c.data_type != 'f' for sh in test for row in sh for c in row)
print(output)
