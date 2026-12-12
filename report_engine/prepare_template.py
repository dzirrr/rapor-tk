"""Prepare a master from the specific December 2026 reference; never overwrite it."""
import argparse, json
from pathlib import Path
from docx import Document
from zipfile import ZipFile
from lxml import etree

NARRATIVES = dict(zip([21,23,25,29,31,33,37,39,41,43], ['aqidah','adab','syukur','jinsiyyah','sosial','motorik','literasi','matematika','sains','seni']))
BIO = ['full_name','nickname','student_numbers','gender','birth','religion','siblings','father','mother','contact','father_job','mother_job','address','classroom','teacher']
GROUP_ROWS = {'religion':(2,7),'identity':(8,14),'steam':(15,20),'surah':(1,14),'hadith':(1,7),'prayer':(1,11)}
GROUP_TABLE = {'religion':6,'identity':6,'steam':6,'surah':7,'hadith':8,'prayer':9}

def put(p,text):
    if p.runs:
        p.runs[0].text=str(text)
        for r in p.runs[1:]: r.text=''
    else: p.add_run(str(text))

def token(key): return '{{ '+key+' }}'
def replace_cell(c,key): put(c.paragraphs[0],token(key))

def reference_markers():
    path=Path(__file__).resolve().parents[1]/'private/reference_markers.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else []

def prepare(source, dest, config):
    source,dest,config=map(Path,(source,dest,config))
    if source.resolve()==dest.resolve(): raise ValueError('Dokumen asli tidak boleh ditimpa')
    d=Document(source); p=d.paragraphs; t=d.tables
    if len(p)!=61 or len(t)!=16 or p[7].text!='DATA DIRI ANAK' or len(t[6].rows)!=20 or len(t[0].rows)!=15:
        raise ValueError('Format sumber bukan referensi Desember 2026 yang didukung')
    defaults={'themes':[t[2].cell(i,j).text.split('. ',1)[1] for j in range(2) for i in range(9)], 'groups':{}}
    for group,(a,b) in GROUP_ROWS.items():
        defaults['groups'][group]=[t[GROUP_TABLE[group]].cell(i,1).text for i in range(a,b)]
    for i,key in [(3,'full_name'),(4,'classroom'),(5,'cover_period'),(45,'assessment_title'),(48,'memorization_title'),(49,'memorization_note')]: put(p[i],token(key))
    p[11].runs[1].text=p[11].runs[1].text.replace('Semester 1 (Ganjil) Tahun Ajaran 2026/2027',token('period_long'))
    p[11].runs[2].text=token('full_name')
    p[11].runs[3].text=p[11].runs[3].text.replace(t[1].cell(1,0).tables[0].cell(0,2).text,token('school'))
    put(p[46],token('assessment_note'))
    for i,key in NARRATIVES.items(): put(p[i],token('narrative_'+key))
    for i,key in enumerate(BIO): replace_cell(t[0].cell(i,3),key)
    for i,key in enumerate(['school','school_address','principal']): replace_cell(t[1].cell(1,0).tables[0].cell(i,2),key)
    for i,j,key in [(0,1,'full_name'),(0,3,'semester_label'),(1,1,'classroom'),(1,3,'year')]: replace_cell(t[5].cell(i,j),key)
    for i in range(9):
        for j in range(2): put(t[2].cell(i,j).paragraphs[0],'')
    for group,(a,b) in GROUP_ROWS.items():
        for i in range(a,b):
            for j in range(2,6): put(t[GROUP_TABLE[group]].cell(i,j).paragraphs[0],'')
    for i,key in [(2,'quran'),(3,'reading')]:
        for j,suffix in [(2,'method'),(3,'progress'),(4,'grade')]: replace_cell(t[10].cell(i,j),key+'_'+suffix)
    for j,key in enumerate(['sick','permission','absent','weight','height','head']): replace_cell(t[11].cell(2,j),key)
    put(t[11].cell(3,0).paragraphs[0],'Keterangan pertumbuhan: '+token('growth_note'))
    put(t[12].cell(1,0).paragraphs[0],token('general_note'))
    for para in t[13].cell(1,0).paragraphs: put(para,'')
    for i,key in [(0,'issue_date'),(3,'principal')]: put(t[4].cell(0,1).paragraphs[i],token(key))
    for i,key in [(0,'issue_date'),(3,'teacher')]: put(t[15].cell(0,1).paragraphs[i],token(key))
    put(t[15].cell(1,0).paragraphs[2],'Kepala Sekolah '+token('school')+',')
    put(t[15].cell(1,0).paragraphs[4],token('principal'))
    d.core_properties.author=''; d.core_properties.last_modified_by=''; d.core_properties.title='Master rapor TK'; d.core_properties.subject=''; d.core_properties.comments=''; d.core_properties.keywords=''
    dest.parent.mkdir(parents=True,exist_ok=True); d.save(dest)
    config.write_text(json.dumps(defaults,ensure_ascii=False,indent=2),encoding='utf-8')
    with ZipFile(dest) as z:
        for n in z.namelist():
            if n.endswith('.xml'):
                text=' '.join(etree.fromstring(z.read(n)).itertext()).casefold()
                for sensitive in reference_markers():
                    if sensitive in text: raise ValueError(f'Identitas contoh masih tersisa pada {n}')
    return defaults

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('source'); p.add_argument('--output',default='report_templates/master_template.docx'); p.add_argument('--config',default='examples/defaults.json'); a=p.parse_args(); prepare(a.source,a.output,a.config)
