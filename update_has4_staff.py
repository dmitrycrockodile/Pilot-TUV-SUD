from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment
src=Path('WP1_pilot_staff_lanes_review.xlsx'); out=Path('WP1_pilot_staff_lanes_v2.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src,keep_links=False); s=w['Zieltabelle']; e=w['Field evidence']; score=w['Pilot score']
url='https://www.validatis.de/unternehmen/has4-technologies-nuernberg-gmbh-24b746f7-833f-4bdf-9894-854014cffc7b/'
note='Search-result extract reports company-wide average 25 employees in 2024; secondary source page and original filing were not directly read. Historic figure, not current or station-specific. Low confidence; verify original accounts.'
s.cell(2,8,'25 (Durchschnitt 2024; Suchauszug)'); s.cell(2,9,'low'); s.cell(2,20,url); s.cell(2,8).comment=Comment(note,'Pilot review')
for row in e.iter_rows(min_row=2):
 if row[0].value=='station1' and row[2].value=='# Mitarbeiter':
  row[3].value='25 (Durchschnitt 2024; Suchauszug)'; row[4].value=url; row[5].value='unverified search extract'; row[6].value='low'; row[7].value=note; row[8].value=25
for row in score.iter_rows(min_row=2):
 if row[0].value=='station1':
  pts=[e.cell(i,9).value or 0 for i in range(2,e.max_row+1) if e.cell(i,1).value=='station1']; assert len(pts)==10; row[2].value=round(sum(pts)/750*100,1)
w['Methodology'].append(['HAS4 employees','25 is a 2024 company-wide average reported in a search extract of a secondary source. Neither the source page nor the primary filing was directly checked. This is not a current or station headcount; low-confidence provisional finding.'])
w['Methodology'].cell(w['Methodology'].max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out)
t=load_workbook(out,keep_links=False); assert t['Zieltabelle'].max_row==15 and t['Zieltabelle'].cell(2,8).value.startswith('25'); assert all(c.data_type!='f' for sh in t for row in sh for c in row)
print(out)
