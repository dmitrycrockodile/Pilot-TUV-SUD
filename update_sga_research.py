from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment

src=Path('WP1_pilot_photo_lanes_review.xlsx'); out=Path('WP1_pilot_services_review.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src,keep_links=False); s=w['Zieltabelle']; e=w['Field evidence']; scores=w['Pilot score']
findings={
 'station1':('https://www.holdeineplakette.de/schaden-und-bewertung/schadengutachten','Operator describes assessing damage extent and repair costs; page lists Regensburg, but specific station scope is not established.'),
 'station2':('https://ib-hofbauer.de/gutachten/kfz-schadengutachten/','Operator explicitly offers vehicle damage reports; company-level service, not confirmed at this station.'),
 'station5':('https://ib-hofbauer.de/gutachten/wertgutachten-kfz-bewertungen/','Operator offers vehicle valuations; the service page lists the Bad Abbach address but does not expressly establish where the service is delivered.'),
 'station6':('https://ib-hofbauer.de/gutachten/kfz-schadengutachten/','Operator explicitly offers vehicle damage reports; company-level service, not confirmed at this station.'),
 'station9':('https://www.stegh-ingenieurbuero.de/dienstleistungen','Operator describes Unfallgutachten for vehicles; company-level service, not confirmed at this inspection location.'),
 'station13':('https://hertel-sv.de/schadengutachten/','Operator describes reports for evidence preservation and damage determination; company-level service, not confirmed at this inspection location.')}
for station,(url,note) in findings.items():
 idx=int(station.removeprefix('station'))+1
 s.cell(idx,6,'Ja (Firma; Standort unbestätigt)'); s.cell(idx,18,url)
 s.cell(idx,6).comment=Comment('Checked 10 December 2026. '+note,'Pilot review')
 matching=[r for r in e.iter_rows(min_row=2) if r[0].value==station and r[2].value=='SGA']; assert len(matching)==1
 r=matching[0]; r[3].value='Ja (Firma; Standort unbestätigt)'; r[4].value=url; r[5].value='company-level source; location unverified'; r[6].value='medium'; r[7].value='Checked 10 December 2026. '+note; r[8].value=50
for row in scores.iter_rows(min_row=2):
 station=row[0].value
 if station in findings:
  points=[e.cell(i,9).value or 0 for i in range(2,e.max_row+1) if e.cell(i,1).value==station]; assert len(points)==10; row[2].value=round(sum(points)/750*100,1)
m=w['Methodology']; m.append(['SGA/GGA research, 10 December 2026','SGA company-level findings are marked Ja with station scope unconfirmed; absence of a service from a page does not mean No. GGA remains unknown without explicit court-related, forensic or reconstruction evidence. Existing historical Ja values not independently checked in this pass are preserved and retain their notes. Scores remain provisional.']); m.cell(m.max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out)
t=load_workbook(out,keep_links=False); assert t['Zieltabelle'].max_row==15 and t['Field evidence'].max_row==141
assert all(c.data_type!='f' for sh in t for row in sh for c in row)
print(out)
