import csv, collections, re, sys
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
root='/Users/dmitrijbermas/PhpstormProjects/Pilot-TUV-SUD'
template='/Users/dmitrijbermas/Desktop/Work/pilot-template.xlsx'
output=root+'/WP1_pilot_evidence_review.xlsx'
fields=['Организация, с которой работает станция','Название компании, которая управляет станцией','Сколько у компании мест проведения техосмотра','Адрес выбранной станции','Проводит ли техосмотр','Оценивает ли ущерб автомобиля','Оценивает ли стоимость автомобиля','Проводит ли экспертизы для суда','Сколько сотрудников в компании','Сколько линий проверки на выбранной станции','Как оформлена компания']
rows=list(csv.DictReader(open(root+'/WP1_client_review/WP1_review.csv',encoding='utf-8-sig',newline=''),delimiter=';'))
groups=collections.OrderedDict()
for r in rows: groups.setdefault(r['station_id'],{})[r['field']]=r
assert len(groups)==13 and len(rows)==156 and all(len(g)==12 for g in groups.values())
w=load_workbook(template,keep_links=False,keep_vba=False)
s=w['Zieltabelle']
n=w.create_sheet('Source notes')
n.append(['Station ID','Address','CSV field','CSV value','Source URLs','Status','Confidence / context','Historical value','Historical note','Historical URL','Historical field source URL','Historical field source note'])
e=w.create_sheet('Field evidence')
e.append(['Station ID','Address','Target field','Displayed value','Field source URL(s)','Evidence status','Confidence','Confidence basis / limitations'])
def safe(v):
 v=str(v or '')
 return "'"+v if v.lstrip().startswith(('=','+','-','@','\t','\r')) else v
def get(g,i): return g[fields[i]]
def basic(r): return 'unbekannt' if r['value'].lower().startswith('неизвестно') else r['value']
def yes(r): return 'Ja' if r['value'].startswith('Да') else 'unbekannt'
def url(*rs): return ' | '.join(dict.fromkeys(u.strip() for r in rs for u in r['source_urls'].split(' | ') if u.strip())) or 'unbekannt'
for idx,(station,g) in enumerate(groups.items(),2):
 a=[get(g,i) for i in range(11)]
 org=basic(a[0]).split(' — ')[0]
 name=basic(a[1]); name=name.split(' — ')[0]
 legal=basic(a[10]).split(' — ')[0]
 # Published or observed location counts are indicative, not verified company totals.
 found=re.search(r'\d+',a[2]['value']) if not a[2]['value'].lower().startswith('неизвестно') else None
 count=(found.group()+' (gefunden; unvollständig)') if found else 'unbekannt'
 dmg,val=yes(a[5]),yes(a[6]); sga='Ja' if 'Ja' in (dmg,val) else 'unbekannt'
 # Court-expertise is a proxy, not an asserted definition of GGA.
 lane='unbekannt'; lane_conf='unbekannt'
 if station=='station1': lane='1 (sichtbar; Minimum)'; lane_conf='low'
 if station=='station13': lane='2 (Minimum laut Website)'; lane_conf='medium'
 values=[org,name,count,basic(a[3]),yes(a[4]),sga,yes(a[7]),'unbekannt','unbekannt',lane,lane_conf,legal,url(a[0]),url(a[1]),url(a[2]),url(a[3]),url(a[4]),url(a[5],a[6]),url(a[7]),url(a[8]),url(a[9]),url(a[10])]
 assert len(values)==22
 for j,v in enumerate(values,1): s.cell(idx,j,safe(v))
 for j,rs in {1:[a[0]],2:[a[1]],3:[a[2]],4:[a[3]],5:[a[4]],6:[a[5],a[6]],7:[a[7]],8:[a[8]],9:[a[8]],10:[a[9]],11:[a[9]],12:[a[10]]}.items():
  s.cell(idx,j).comment=Comment('\n\n'.join('CSV: '+r['value']+'\nStatus: '+r['confirmation_status']+'\n'+r['confidence_note'] for r in rs),'Source CSV')
 target_fields={1:[a[0]],2:[a[1]],3:[a[2]],4:[a[3]],5:[a[4]],6:[a[5],a[6]],7:[a[7]],8:[a[8]],10:[a[9]],12:[a[10]]}
 for col,rs in target_fields.items():
  source=url(*rs)
  statuses=' / '.join(dict.fromkeys(r['confirmation_status'] for r in rs))
  # Existing historical status is evidence context, not a calibrated confidence score.
  confidence=values[8] if col==8 else values[10] if col==10 else 'not assessed'
  if str(values[col-1]).lower()=='unbekannt': confidence='unknown'
  context=' | '.join(r['field']+': '+r['confidence_note'] for r in rs)
  e.append([safe(station),safe(a[3]['value']),safe(s.cell(1,col).value),safe(values[col-1]),safe(source if source!='unbekannt' else 'not available'),safe(statuses),safe(confidence),safe(context)])
 for r in g.values(): n.append([safe(station),safe(r['address']),safe(r['field']),safe(r['value']),safe(r['source_urls']),safe(r['confirmation_status']),safe(r['confidence_note']),safe(r['historical_value']),safe(r['historical_note']),safe(r['historical_url']),safe(r['historical_field_source_url']),safe(r['historical_field_source_note'])])
m=w.create_sheet('Methodology')
for row in [('Purpose','Conservative mapping from WP1_review.csv; no new verification or external calls.'),('SGA','Proxy: Ja if either vehicle damage assessment or vehicle valuation is explicitly yes; otherwise unbekannt. Station-level scope and partial status remain in notes.'),('GGA','Court expertise is an imperfect proxy, not proof of the meaning of GGA; all values remain unbekannt where court expertise is unknown.'),('Unknowns','unbekannt means not established, not No. Found site counts and lane observations are qualified estimates or minima, not verified current totals. Lane confidence is an indicative review label, not a calibrated probability. Staff totals remain unknown.'),('Sources','URLs and original Russian field values, statuses and confidence notes are preserved on Source notes; URLs may document partial evidence, not the displayed unknown.'),('Time','Historical observations, including KÜS results dated 21.11.2026, are not a current re-verification. See comments and notes.')]: m.append(row)
for sheet in (n,e,m):
 sheet.freeze_panes='A2'
 for col in range(1,sheet.max_column+1): sheet.column_dimensions[get_column_letter(col)].width=35 if col<7 else 90
 for row in sheet:
  for c in row: c.alignment=Alignment(vertical='top',wrap_text=True)
s.freeze_panes='A2'
w.save(output)
t=load_workbook(output,keep_links=False)
assert t['Zieltabelle'].max_row==14 and t['Zieltabelle'].max_column==22 and t['Source notes'].max_row==157 and t['Field evidence'].max_row==131
assert all(c.data_type!='f' for sh in t for row in sh for c in row)
print(output); print('rows',len(groups),'columns',s.max_column,'notes',len(rows)); print('SGA',collections.Counter(s.cell(i,6).value for i in range(2,15))); print('GGA',collections.Counter(s.cell(i,7).value for i in range(2,15)))
