from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment
src=Path('WP1_pilot_gga_research.xlsx'); out=Path('WP1_pilot_gga_reconstruction.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src,keep_links=False); s=w['Zieltabelle']; e=w['Field evidence']; scores=w['Pilot score']
url='https://hertel-sv.de/kfz-sachverstaendiger-mwd/'
note=('Company recruitment page identifies Sachverständigenbüro Hertel GmbH and lists Beweisgutachten, Unfallrekonstruktion among company service areas. Checked 10 December 2026. Supports company-level accident reconstruction; does not establish court appointment or provision at the specific inspection station. Medium confidence.')
s.cell(14,7,'Ja (Firma; Unfallrekonstruktion)'); s.cell(14,19,url); s.cell(14,7).comment=Comment(note,'Pilot research')
rows=[r for r in e.iter_rows(min_row=2) if r[0].value=='station13' and r[2].value=='GGA']; assert len(rows)==1
r=rows[0]; r[3].value='Ja (Firma; Unfallrekonstruktion)'; r[4].value=url; r[5].value='company-level reconstruction; station scope unverified'; r[6].value='medium'; r[7].value=note; r[8].value=50
for row in scores.iter_rows(min_row=2):
 if row[0].value=='station13':
  pts=[e.cell(i,9).value or 0 for i in range(2,e.max_row+1) if e.cell(i,1).value=='station13']; assert len(pts)==10; row[2].value=round(sum(pts)/750*100,1)
m=w['Methodology']; m.append(['Hertel GGA update','Hertel company recruitment page lists Unfallrekonstruktion among its service areas. This supports GGA as accident reconstruction at company scope, not a claim of court appointment or delivery at the Wörth inspection lane. The prior Beweisgutachten observation remains contextual.']); m.cell(m.max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out); v=load_workbook(out,keep_links=False); assert v['Zieltabelle'].cell(14,7).value.startswith('Ja'); assert all(c.data_type!='f' for sh in v for row in sh for c in row); print(out)
