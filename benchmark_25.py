"""Cold-cache benchmark through actual Flask routes; isolated synthetic database."""
import csv, io, json, os, sqlite3, statistics, time, uuid, zipfile
from contextlib import closing
from pathlib import Path
from app import create_app, DEFAULTS
from report_forms import GRADE_FIELDS,NARRATIVE_LABELS
from pypdf import PdfReader
from docx import Document

ROOT=Path(__file__).resolve().parent
out=ROOT/'output'/'qa'/('benchmark_'+uuid.uuid4().hex[:10]); out.mkdir(parents=True)
print('QA folder:',out,flush=True)
app=create_app(out/'qa.db'); app.config['EXPORT_ROOT']=out/'exports'
client=app.test_client(); client.get('/')
with client.session_transaction() as s: csrf=s['csrf']
cfg={**DEFAULTS,'teacher':'Guru Fiktif QA','principal':'Kepala Fiktif QA'}
assert client.post('/settings',data={'csrf':csrf,**cfg}).status_code==302
headers=['full_name','nickname','nis','gender','birth_place','birth_date','religion','birth_order','siblings','address']
stream=io.StringIO(); w=csv.writer(stream); w.writerow(headers)
for i in range(1,26):
    w.writerow([f'Siswa QA {i:03}',f'QA{i:03}',f'QA{i:04}','Perempuan' if i%2 else 'Laki-laki','Bandung','2021-05-10','Islam','1','0','Alamat fiktif untuk QA'])
r=client.post('/students/import',data={'csrf':csrf,'action':'commit','file':(io.BytesIO(stream.getvalue().encode()),'synthetic.csv')})
assert r.status_code==302
with closing(sqlite3.connect(out/'qa.db')) as db: students=db.execute('SELECT id,full_name FROM students ORDER BY full_name').fetchall()
assert len(students)==25
for i,(sid,name) in enumerate(students,1):
    data={k:['BSB','BSH','MB','BB'][(i+j)%4] for j,k in enumerate(sorted(GRADE_FIELDS))}
    data['grade_surah_0']='BD'
    data.update({'narrative_'+k:f'{name} berlatih mengenali bentuk dan huruf \u0631 serta \u0632. '+('Ananda berlatih dengan pendampingan guru. '* (10 if i==25 else 1)) for k in NARRATIVE_LABELS})
    data.update(quran_method='Utsmani',quran_volume='1',quran_page='13',quran_grade='BSH',reading_method='Montessori',reading_volume='1',reading_page='13',reading_grade='BSH',sick=str(i%3),permission='0',absent='0',weight='15,7',height='103',head='47',growth_note='Keterangan sintetis.',general_note='Catatan sintetis.',recommendations='Saran pertama.\nSaran kedua.')
    r=client.post('/reports/'+sid,data={'csrf':csrf,'year':cfg['year'],'semester':cfg['semester'],'revision':'0',**data},headers={'X-Requested-With':'XMLHttpRequest'})
    assert r.json['ready'],r.json
print('25 draft ready; cold batch start',flush=True)
# Instrument timing per student without replacing rendering.
import report_exports
original=report_exports.render_cached; timings=[]
def measured(*args,**kwargs):
    t=time.perf_counter()
    try: return original(*args,**kwargs)
    finally:
        timings.append(time.perf_counter()-t); print(f'Render {len(timings)}/25: {timings[-1]:.2f}s',flush=True)
report_exports.render_cached=measured
t=time.perf_counter()
response=client.post('/generate/export',data={'csrf':csrf,'year':cfg['year'],'semester':cfg['semester'],'student_ids':[s[0] for s in students],'format':'both','zip':'1'})
elapsed=time.perf_counter()-t
assert response.status_code==302 and '/result/' in response.location,response.location
job=response.location.split('/')[-1]; folder=out/'exports/runs'/job
m=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
issues=[]; pages=[]; counts=[]
for i,s in enumerate(m['success'],1):
    name=s['name']; doc=next(folder/f for f in s['files'] if f.endswith('.docx')); pdf=next(folder/f for f in s['files'] if f.endswith('.pdf'))
    d=Document(doc); body=' '.join(x.text for x in d.paragraphs)
    if name not in body: issues.append(name+': missing DOCX name')
    if '{{' in body or '}}' in body: issues.append(name+': placeholder')
    if len(d.tables)!=16: issues.append(name+': table count')
    with pdf.open('rb') as f:
        p=PdfReader(f); text=' '.join(x.extract_text() or '' for x in p.pages); pages.append(len(p.pages))
        if name not in text: issues.append(name+': missing PDF name')
        if any(other!=name and other in text for _,other in students): issues.append(name+': foreign name')
        if not all((x.extract_text() or '').strip() for x in p.pages): issues.append(name+': blank page')
    counts.append({'name':name,'pages':pages[-1],'docx_bytes':doc.stat().st_size,'pdf_bytes':pdf.stat().st_size})
with zipfile.ZipFile(folder/m['zip']) as z: zip_ok=z.testzip() is None and len(z.namelist())==50
summary={'success':len(m['success']),'failures':len(m['failures']),'seconds':round(elapsed,2),'mean_seconds':round(statistics.mean(timings),2),'median_seconds':round(statistics.median(timings),2),'min_seconds':round(min(timings),2),'max_seconds':round(max(timings),2),'pages':pages,'zip_ok':zip_ok,'zip_bytes':(folder/m['zip']).stat().st_size,'issues':issues,'files':counts,'folder':str(folder),'timings':timings}
(out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in summary.items() if k not in ('files','timings')},ensure_ascii=False),flush=True)
assert len(m['success'])==25 and not m['failures'] and zip_ok and not issues
