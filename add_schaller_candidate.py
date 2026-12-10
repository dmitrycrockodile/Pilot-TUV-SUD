from copy import copy
from openpyxl import load_workbook
from openpyxl.comments import Comment

source = 'WP1_pilot_evidence_review.xlsx'
output = 'WP1_pilot_with_schaller_candidate.xlsx'
w = load_workbook(source, keep_links=False)
s = w['Zieltabelle']
assert s.max_row == 14 and s.max_column == 22
row = 15
for col in range(1, 23):
    s.cell(row, col)._style = copy(s.cell(14, col)._style)
values = ['unbekannt', 'Ingenieurbüro Wolfgang Schaller (unbestätigter Kandidat)', 'unbekannt', 'Carl-Maria-von-Weber-Straße 2, 93053 Regensburg', 'unbekannt', 'unbekannt', 'unbekannt', 'unbekannt', 'unbekannt', '1 (KI-Bildschätzung; Minimum)', 'low', 'unbekannt', 'unbekannt', 'https://www.schaller-re.de/', 'unbekannt', 'https://www.schaller-re.de/', 'unbekannt', 'unbekannt', 'unbekannt', 'unbekannt', 'https://maps.google.com/?cid=8185198446835273492', 'unbekannt']
for i, value in enumerate(values, 1):
    s.cell(row, i, value)
s.cell(row, 1).comment = Comment('Google search query is not evidence of network affiliation. Search snippet suggests former GTÜ and later TÜV SÜD; cited website returned 404 when checked. Current affiliation unknown.', 'Pilot review')
s.cell(row, 2).comment = Comment('Candidate reported in a search result; direct source page was unavailable. Identity and operating company need review.', 'Pilot review')
s.cell(row, 10).comment = Comment('10 December 2026: model reported one visible inspection lane in five Google photos. Image-based proposal; not independently verified, not total count. Google Place ID ChIJY7hgw1XBn0cRFA-yz56ql3E. Attribution and rights must be reviewed before sharing.', 'Pilot review')
e = w['Field evidence']
cols = [1,2,3,4,5,6,7,8,10,12]
for col in cols:
    v = values[col-1]
    url = values[{1:12,2:13,3:14,4:15,5:16,6:17,7:18,8:19,10:20,12:21}[col]]
    basis = 'Unverified candidate; reported source page returned 404. Do not infer network affiliation from a search query.'
    if col == 10:
        basis = 'AI image observation, 10 December 2026: one lane visibly identifiable in five Google photos. Unverified minimum, not station total; image-to-place identity and sharing rights require review.'
    confidence = 'low' if col == 10 else 'unknown' if v == 'unbekannt' else 'not assessed'
    e.append(['candidate-schaller', values[3], s.cell(1,col).value, v, 'not available' if url == 'unbekannt' else url, 'unverified', confidence, basis])
m = w['Methodology']
m.append(['Schaller candidate', 'Added at user request as a separate unverified candidate; outside the 13 historical targets and excluded from their historical coverage counts. Network unknown. Direct operator source returned 404. Google photo analysis is an unverified visual estimate, not a station total.'])
s.auto_filter.ref = 'A1:V15'
w.save(output)
v = load_workbook(output, keep_links=False)
assert v['Zieltabelle'].max_row == 15 and v['Field evidence'].max_row == 141
assert all(c.data_type != 'f' for sheet in v for row in sheet for c in row)
print(output)
