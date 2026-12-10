from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment

src=Path('WP1_pilot_scored_review.xlsx')
out=Path('WP1_pilot_staff_lanes_review.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src, keep_links=False)
s=w['Zieltabelle']; e=w['Field evidence']; scores=w['Pilot score']
updates={
 ('station12','# Mitarbeiter'):('10 (Durchschnitt 2024)','low','https://www.validatis.de/unternehmen/sachverstaendigenbuero-brettner-gmbh-e0d2b0eb-5c87-4c2f-9ccd-9b234c70f2bf/','Historical research reports 2024 company-wide average of 10; secondary source, primary report not read, not independently rechecked or a current station total.'),
 ('station13','# Mitarbeiter'):('22 (Durchschnitt 2024)','low','https://www.validatis.de/unternehmen/sachverstaendigenbuero-hertel-gmbh-c178ec7a-fb84-4339-8b87-bf9edfd00aa2/','Historical research reports 2024 company-wide average of 22; secondary source, primary report not read, not independently rechecked or a current station total.'),
 ('station5','# Gassen'):('2 (Öffnungen; KI-Regel-Schätzung)','low','https://s39c0f8a7e588db87.jimcontent.com/download/version/1749316065/module/8251684354/name/2025SCCProgrammheftInternet.pdf#page=48','Historical research reports two vehicle-sized openings in a 2025 advertisement. The image was not independently rechecked in this pass; openings are treated as estimated lanes under the pilot rule, not proof of inspection lanes or a total.')}
lookup={str(s.cell(1,i).value):i for i in range(1,23)}
for row in e.iter_rows(min_row=2):
 station,_,field=[row[i].value for i in range(3)]
 if (station,field) not in updates: continue
 value,confidence,url,note=updates[(station,field)]
 row[3].value=value; row[4].value=url; row[5].value='partial / historical'; row[6].value=confidence; row[7].value=note; row[8].value=25
 idx=int(station.replace('station',''))+1
 col=lookup[field]; s.cell(idx,col,value); s.cell(idx,col+1,confidence)
 sourcecol=lookup['Quelle Mitarbeiter' if field=='# Mitarbeiter' else 'Quelle Gassen']
 s.cell(idx,sourcecol,url); s.cell(idx,col).comment=Comment(note,'Pilot research')
for row in scores.iter_rows(min_row=2):
 station=row[0].value
 pts=[e.cell(i,9).value or 0 for i in range(2,e.max_row+1) if e.cell(i,1).value==station]
 assert len(pts)==10
 row[2].value=round(sum(pts)/750*100,1)
w['Methodology'].append(['Staff and lanes update','Two dated 2024 company-wide averages are added from historical notes, not independently rechecked. Bad Abbach has two vehicle-sized openings reported in historical notes, counted as low-confidence lane estimate under the pilot rule, not confirmed lanes. Confidence is provisional. Existing score method unchanged; client scoring formula not established.'])
w['Methodology'].cell(w['Methodology'].max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out)
t=load_workbook(out,keep_links=False); assert t['Zieltabelle'].max_row==15 and t['Field evidence'].max_row==141
assert all(c.data_type!='f' for sh in t for row in sh for c in row)
print(out, 'updates', len(updates))
