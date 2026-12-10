from pathlib import Path
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment
src=Path('WP1_pilot_services_v2.xlsx'); out=Path('WP1_pilot_gga_research.xlsx')
if out.exists(): raise FileExistsError(out)
w=load_workbook(src,keep_links=False); s=w['Zieltabelle']; e=w['Field evidence']
url='https://hertel-sv.de/ihr-partner-fuer-beweisgutachten-hertel-sv/'
note=('Operator states: Für mögliche gerichtliche Auseinandersetzungen stellen wir den momentanen Gesamtzustand von Fahrzeugen aller Arten fest. Company-level evidence assessments for potential disputes; does not explicitly establish court appointment, court-commissioned reports or accident reconstruction. Operator imprint matches Wörth address. GGA classification remains unknown pending definition/review. Checked 10 December 2026.')
s.cell(14,7,'unbekannt'); s.cell(14,19,url); s.cell(14,7).comment=Comment(note,'Pilot research')
r=[r for r in e.iter_rows(min_row=2) if r[0].value=='station13' and r[2].value=='GGA']; assert len(r)==1
r=r[0]; r[3].value='unbekannt'; r[4].value=url; r[5].value='partial: court-related evidence assessments'; r[6].value='unknown'; r[7].value=note; r[8].value=0
m=w['Methodology']; m.append(['Hertel GGA lead','Hertel offers evidence assessments for possible court disputes. This is a relevant lead but not explicit court-commissioned reports, forensic investigation or accident reconstruction; GGA remains unknown pending client definition.']); m.cell(m.max_row,2).alignment=Alignment(wrap_text=True,vertical='top')
w.save(out)
t=load_workbook(out,keep_links=False); assert t['Zieltabelle'].cell(14,7).value=='unbekannt'; assert all(c.data_type!='f' for sh in t for row in sh for c in row)
print(out)
