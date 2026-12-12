"""Offline proof of concept. JSON input, one document per pupil."""
import argparse, copy, io, json, re, shutil, subprocess, tempfile, zipfile
from pathlib import Path
from docx import Document
from docx.table import _Row
from docx.shared import Cm
from docx.oxml.ns import qn
from PIL import Image, ImageOps
from .prepare_template import put, BIO, NARRATIVES, GROUP_ROWS, GROUP_TABLE

GRADES=('BSB','BSH','MB','BB'); GROUPS=tuple(GROUP_ROWS)
TOKEN=re.compile(r'\{\{\s*([a-z_]+)\s*\}\}')

def required_text(v,key):
    if not isinstance(v,str) or not v.strip(): raise ValueError(f'{key}: wajib berupa teks terisi')
    if '{{' in v or '}}' in v or '{%' in v or '%}' in v: raise ValueError(f'{key}: penanda template tidak diizinkan')
    return v

def validate(data):
    c=data['fields']
    keys=set(BIO)|{'school','school_address','principal','year','semester_label','cover_period','period_long','assessment_title','assessment_note','memorization_title','memorization_note','issue_date','quran_method','quran_progress','quran_grade','reading_method','reading_progress','reading_grade','growth_note','general_note'}|{'narrative_'+k for k in NARRATIVES.values()}
    for k in keys: required_text(c.get(k),k)
    for k in ['quran_grade','reading_grade']:
        if c[k] not in GRADES: raise ValueError(f'{k}: capaian tidak valid')
    for k in ['sick','permission','absent']:
        if type(c.get(k)) is not int or c[k]<0: raise ValueError(f'{k}: bilangan bulat nonnegatif wajib')
    for k in ['weight','height','head']:
        v=c.get(k)
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not (0<v<1000): raise ValueError(f'{k}: angka positif wajib')
    for g in GROUPS:
        rows=data['groups'][g]
        if not rows: raise ValueError(f'{g}: daftar kosong')
        seen=set()
        for row in rows:
            name=required_text(row.get('name'),g)
            if name.casefold() in seen: raise ValueError(f'{g}: indikator ganda')
            seen.add(name.casefold())
            allowed=GRADES+ (('BD',) if g in ('surah','hadith','prayer') else ())
            if row.get('grade') not in allowed: raise ValueError(f'{g}: {name}: capaian belum diisi atau tidak sah')
    for k in ['themes','recommendations']:
        if not data[k]: raise ValueError(f'{k}: minimal satu item')
        for x in data[k]: required_text(x,k)
    return c

def row_replace(table,a,b,rows,start=1):
    prototype=copy.deepcopy(table.rows[a]._tr)
    anchor=table.rows[a]._tr
    mark_run=table.rows[a].cells[2].paragraphs[0].runs[0]
    mark_style=copy.deepcopy(mark_run._r.rPr)
    for i,item in enumerate(rows,start):
        el=copy.deepcopy(prototype); anchor.addprevious(el); row=_Row(el,table)
        for j,value in enumerate([str(i),item['name']]+['✓' if item['grade']==g else ' ' for g in GRADES]):
            para=row.cells[j].paragraphs[0]; put(para,value)
            if j>=2:
                if mark_style is not None and para.runs:
                    rp=para.runs[0]._r.rPr
                    if rp is not None: para.runs[0]._r.remove(rp)
                    para.runs[0]._r.insert(0,copy.deepcopy(mark_style))
    for _ in range(b-a):
        el=table.rows[a+len(rows)]._tr; el.getparent().remove(el)

def all_paragraphs(d):
    from docx.text.paragraph import Paragraph
    for el in d.element.body.iter(qn('w:p')): yield Paragraph(el,d)

def fill_python(d,context):
    for p in all_paragraphs(d):
        for r in p.runs:
            if TOKEN.search(r.text): r.text=TOKEN.sub(lambda m:str(context[m.group(1)]),r.text)

def generate(template,data,dest,engine='docxtpl',photo_base=None):
    c=dict(validate(data)); dest=Path(dest); dest.parent.mkdir(parents=True,exist_ok=True)
    for k,unit in [('weight','kg'),('height','cm'),('head','cm')]: c[k]=f'{c[k]:g}'.replace('.',',')+' '+unit
    d=Document(template); t=d.tables
    offsets={'religion':1,'identity':1+len(data['groups']['religion']),'steam':1+len(data['groups']['religion'])+len(data['groups']['identity'])}
    for g in reversed(GROUPS):
        a,b=GROUP_ROWS[g]; row_replace(t[GROUP_TABLE[g]],a,b,data['groups'][g],offsets.get(g,1))
    from math import ceil
    theme=t[2]; proto=copy.deepcopy(theme.rows[0]._tr); half=ceil(len(data['themes'])/2)
    for r in list(theme.rows): r._tr.getparent().remove(r._tr)
    for i in range(half):
        el=copy.deepcopy(proto); theme._tbl.append(el); r=_Row(el,theme)
        for j,k in enumerate([i,i+half]): put(r.cells[j].paragraphs[0],f'{k+1}. {data["themes"][k]}' if k<len(data['themes']) else '')
    rec=t[13].cell(1,0); original=copy.deepcopy(rec.paragraphs[0]._p)
    for p in rec.paragraphs: p._p.getparent().remove(p._p)
    from docx.text.paragraph import Paragraph
    for text in data['recommendations']:
        el=copy.deepcopy(original); rec._tc.append(el); put(Paragraph(el,rec),text)
    if data.get('photo'):
        photo=Path(data['photo']); photo=(Path(photo_base or '.')/photo).resolve()
        with Image.open(photo) as im:
            im=ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(300,400)); bio=io.BytesIO(); im.save(bio,format='PNG'); bio.seek(0)
        cell=t[0].cell(0,4).tables[0].cell(0,0)
        for p in cell.paragraphs: put(p,'')
        cell.paragraphs[0].add_run().add_picture(bio,width=Cm(2.5),height=Cm(10/3))
    if engine=='docxtpl':
        from docxtpl import DocxTemplate
        from jinja2 import StrictUndefined
        from jinja2.sandbox import SandboxedEnvironment
        stream=io.BytesIO(); d.save(stream); stream.seek(0)
        tpl=DocxTemplate(stream); tpl.render(c,jinja_env=SandboxedEnvironment(undefined=StrictUndefined,autoescape=True),autoescape=True); tpl.save(dest)
    elif engine=='python-docx':
        fill_python(d,c); d.save(dest)
    else: raise ValueError('Mesin tidak dikenal')
    result=Document(dest)
    if any(TOKEN.search(p.text) for p in all_paragraphs(result)): raise ValueError('Placeholder tersisa')
    return dest

def convert_pdf(docx,output,soffice=None):
    docx=Path(docx).resolve(); output=Path(output).resolve(); output.mkdir(parents=True,exist_ok=True)
    candidates=[soffice,shutil.which('soffice'),shutil.which('libreoffice'),r'C:\Program Files\LibreOffice\program\soffice.exe']
    exe=next((str(x) for x in candidates if x and Path(x).is_file()),None)
    if not exe: raise RuntimeError('LibreOffice tidak ditemukan. Instal LibreOffice atau gunakan --soffice.')
    with tempfile.TemporaryDirectory() as temp:
        p=subprocess.run([exe,'-env:UserInstallation='+Path(temp).resolve().as_uri(),'--headless','--convert-to','pdf','--outdir',temp,str(docx)],capture_output=True,text=True,timeout=120)
        pdf=Path(temp)/(docx.stem+'.pdf')
        if p.returncode or not pdf.is_file() or pdf.stat().st_size<100: raise RuntimeError('Konversi PDF gagal: '+p.stderr+' '+p.stdout)
        dest=output/pdf.name; shutil.copy2(pdf,dest); return dest

def main():
    p=argparse.ArgumentParser(); p.add_argument('inputs',nargs='+'); p.add_argument('--template',default='report_templates/master_template.docx'); p.add_argument('--out',default='output'); p.add_argument('--engine',choices=['docxtpl','python-docx'],default='docxtpl'); p.add_argument('--soffice'); p.add_argument('--no-pdf',action='store_true'); a=p.parse_args(); out=Path(a.out); out.mkdir(parents=True,exist_ok=True); files=[]; failures=[]
    for i,src in enumerate(a.inputs,1):
        try:
            data=json.loads(Path(src).read_text(encoding='utf-8')); name=re.sub(r'[^\w-]+','_',data['fields']['full_name']).strip('_')[:70]; doc=generate(a.template,data,out/f'Rapor_{i:03}_{name}.docx',a.engine,Path(src).parent); files.append(doc)
            if not a.no_pdf: files.append(convert_pdf(doc,out,a.soffice))
            print('OK:',doc.name)
        except Exception as e: failures.append((src,str(e))); print('GAGAL:',src,str(e))
    if files:
        with zipfile.ZipFile(out/'Rapor_batch.zip','w',zipfile.ZIP_DEFLATED) as z:
            for f in files: z.write(f,f.name)
    if failures: raise SystemExit(1)
if __name__=='__main__': main()
