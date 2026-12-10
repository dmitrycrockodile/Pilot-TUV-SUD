from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment
src=Path('WP1_pilot_services_review.xlsx'); out=Path('WP1_pilot_services_v2.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src,keep_links=False); s=w['Zieltabelle']; e=w['Field evidence']; scores=w['Pilot score']
url='https://kfzgutachternetz.de/standorte/abensberg'
note=('Third-party directory names Ingenieurbüro Andreas Obermeier – Prüfstelle Abensberg and describes damage and valuation reports. Checked 10 December 2026. Directory evidence; exact street-address service scope is not independently established.')
s.cell(12,6,'Ja (Verzeichnis; Standort prüfen)'); s.cell(12,18,url); s.cell(12,6).comment=Comment(note,'Pilot review')
matches=[r for r in e.iter_rows(min_row=2) if r[0].value=='station11' and r[2].value=='SGA']; assert len(matches)==1
r=matches[0]; r[3].value='Ja (Verzeichnis; Standort prüfen)'; r[4].value=url; r[5].value='third-party directory; location scope unverified'; r[6].value='low'; r[7].value=note; r[8].value=25
for row in scores.iter_rows(min_row=2):
 if row[0].value=='station11':
  pts=[e.cell(i,9).value or 0 for i in range(2,e.max_row+1) if e.cell(i,1).value=='station11']; assert len(pts)==10; row[2].value=round(sum(pts)/750*100,1)
m=w['Methodology']; m.append(['SGA follow-up','Obermeier SGA is supported by a third-party directory checked 10 December 2026, not independently by operator page or exact street-location scope. GGA remains unknown where no explicit court/forensic/reconstruction service is established.']); m.cell(m.max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out)
t=load_workbook(out,keep_links=False); assert t['Zieltabelle'].max_row==15 and t['Field evidence'].max_row==141; assert all(c.data_type!='f' for sh in t for row in sh for c in row)
print(out)
