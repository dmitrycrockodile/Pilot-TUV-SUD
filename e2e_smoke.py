"""Exercise the running local app using isolated synthetic records only."""
import csv, io, json, urllib.request, urllib.error, zipfile
BASE='http://127.0.0.1:18765'
def call(path, body=None):
    req=urllib.request.Request(BASE+path, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type':'application/json'} if body is not None else {})
    with urllib.request.urlopen(req) as r:
        raw=r.read()
        return json.loads(raw) if 'application/json' in r.headers.get('Content-Type','') else raw

def main():
    assert len(call('/api/stations')) >= 4
    station='test-e2e-station'; business='test-e2e-business'
    call('/api/import', {'type':'stations','csv':'id,name,org,address,lat,lng\n'+station+',Example Station,Example Org,Example Address,49.01,12.01\n'})
    call('/api/import', {'type':'businesses','csv':'id,name,category,address,lat,lng\n'+business+',Example Workshop,workshop,Example Address,49.02,12.02\n'})
    company=call('/api/companies', {'name':'Synthetic E2E Company'})
    call('/api/station-company-links', {'station_id':station,'company_id':company['id'],'reviewed':True,'evidence_note':'Synthetic test','evidence_source':''})
    call('/api/claim', {'station':station,'field':'PTI','value':'Yes','status':'approved'})
    call('/api/count-field', {'station_id':station,'field':'lanes','value':2,'status':'needs review','source':'','evidence':'Synthetic test'})
    run=call('/api/routes/batch', {'station_id':station,'business_ids':[business],'mode':'mock'})
    assert run['results'][0]['route']['provider']=='Mock offline estimate'
    stored=call('/api/routes/batch/'+run['batch_id']); assert stored['station_id']==station
    with zipfile.ZipFile(io.BytesIO(call('/api/linked-export.zip'))) as z:
        assert station in z.read('stations.csv').decode('utf8')
        assert business in z.read('nearby_businesses.csv').decode('utf8')
        assert station in z.read('count_fields.csv').decode('utf8')
    for path,body in [('/api/extract',{'text':'test'}),('/api/route',{'origin':{'lat':49,'lng':12},'destination':{'lat':49.1,'lng':12.1}})]:
        try: call(path,body); raise AssertionError('Expected unconfigured provider failure')
        except urllib.error.HTTPError as e: assert e.code==503
    print('PASS: import, company link, claim, count, mock route, persistence, linked export, missing credentials')
if __name__=='__main__': main()
