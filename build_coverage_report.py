from collections import Counter, defaultdict
from pathlib import Path
import csv
from openpyxl import load_workbook

src = Path('WP1_pilot_scored_review.xlsx')
out = Path('WP1_coverage_14_stations.csv')
notes = Path('WP1_coverage_14_methodology.txt')
if out.exists() or notes.exists():
    raise FileExistsError('Coverage output already exists; refusing to overwrite.')
w = load_workbook(src, data_only=True, keep_links=False)
rows = list(w['Field evidence'].values)[1:]
assert len(rows) == 140
stations = {r[0] for r in rows}
assert len(stations) == 14 and len({(r[0],r[2]) for r in rows}) == 140
fields = defaultdict(list)
for row in rows:
    fields[row[2]].append(row)
assert len(fields) == 10 and all(len(v) == 14 for v in fields.values())
with out.open('w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['Target field','Filled N','Total M','Filled %','Unknown N','High confidence','Medium confidence','Low confidence','Unknown confidence','Source URL present','Source URL unavailable'])
    for field, entries in fields.items():
        is_filled = lambda value: str(value or '').strip().lower() not in ('', 'unbekannt', 'unknown', 'неизвестно')
        filled = sum(is_filled(r[3]) for r in entries)
        levels = Counter(r[6] for r in entries)
        present = sum(str(r[4] or '').strip().lower() not in ('', 'not available', 'unbekannt') for r in entries)
        writer.writerow([field,filled,len(entries),round(100*filled/len(entries),1),len(entries)-filled,levels['high'],levels['medium'],levels['low'],levels['unknown'],present,len(entries)-present])
notes.write_text('WP1 coverage report — 14 station records\n\nSource: WP1_pilot_scored_review.xlsx, Field evidence sheet. Includes 13 historical addresses and one unverified Schaller candidate; addresses are not necessarily distinct companies. Ten substantive template fields, 14 records per field.\n\nFilled means the displayed value is not blank or unknown; partial findings, estimates and minima count as filled, not as verified. Unknown is not a negative answer. Confidence labels are provisional transformations of historical evidence statuses, not calibrated probabilities or new independent verification. Source-present means a URL is listed, including for unknown values; it does not establish support, access or current validity. Source availability is not the same as accuracy. SGA combines damage or valuation; GGA is a narrower historical proxy. Locations and lane estimates may be minima rather than totals. Schaller affiliation remains unknown.\n\nCoverage is not extraction accuracy or market coverage. Historical evidence dates primarily to 21–22 November 2026. Time/cost per station and source-category breakdown are not established by this report. Review source rights and personal information before sharing.\n', encoding='utf-8')
print(out, notes)
