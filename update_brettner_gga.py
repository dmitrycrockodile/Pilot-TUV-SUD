from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment
src=Path('WP1_pilot_gga_reconstruction.xlsx'); out=Path('WP1_pilot_gga_brettner_review.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src,keep_links=False); s=w['Zieltabelle']; e=w['Field evidence']; scores=w['Pilot score']
url='https://www.brettner-sv.de/GT%C3%9C%20Partner/brettner-sv.de/Anzeige_PI_Brettner_05-2021.pdf'
imprint='https://brettner-sv.de/impressum'
note=('Recruitment flyer names Sachverständigenbüro Brettner GmbH, Effenricht 10, and lists “Erstellung von Gutachten, Unfallrekonstruktion und Schadensbewertung” among job activities. The company imprint identifies the same entity at Hohenfels and its contact at Dallackenried 15, Kallmünz. Flyer file indicates May 2021; current availability and delivery at the specific station are not independently confirmed. Company-level accident reconstruction supports GGA under pilot definition, not court appointment.')
s.cell(13,7,'Ja (Firma; Unfallrekonstruktion)'); s.cell(13,19,url+' | '+imprint); s.cell(13,7).comment=Comment(note,'Pilot research')
rows=[r for r in e.iter_rows(min_row=2) if r[0].value=='station12' and r[2].value=='GGA']; assert len(rows)==1
r=rows[0]; r[3].value='Ja (Firma; Unfallrekonstruktion)'; r[4].value=url+' | '+imprint; r[5].value='company-level historical recruitment evidence'; r[6].value='medium'; r[7].value=note; r[8].value=50
for row in scores.iter_rows(min_row=2):
 if row[0].value=='station12':
  points=[e.cell(i,9).value or 0 for i in range(2,e.max_row+1) if e.cell(i,1).value=='station12']; assert len(points)==10; row[2].value=round(sum(points)/750*100,1)
m=w['Methodology']; m.append(['Brettner GGA update','A visually inspected recruitment flyer lists Unfallrekonstruktion among duties for Sachverständigenbüro Brettner GmbH. Its imprint links the entity to Dallackenried 15, Kallmünz. This is dated company-level evidence, not a verified current station-level service or court appointment.']); m.cell(m.max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out)
t=load_workbook(out,keep_links=False); assert t['Zieltabelle'].cell(13,7).value.startswith('Ja'); assert all(c.data_type!='f' for sh in t for row in sh for c in row); print(out)
