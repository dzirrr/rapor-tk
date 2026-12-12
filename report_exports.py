"""Local preview and export: current saved data, no external service."""
import hashlib, json, re, shutil, tempfile, threading, uuid, zipfile
from pathlib import Path
from datetime import datetime
from flask import abort, flash, redirect, render_template, request, send_file, url_for, current_app
from pypdf import PdfReader
from report_forms import payload
from report_engine.generator import generate, convert_pdf

ROOT=Path(__file__).resolve().parent
FORMATS={'word':('docx',),'pdf':('pdf',),'both':('docx','pdf')}
KEY=re.compile(r'[a-f0-9]{64}')
JOB=re.compile(r'[a-f0-9]{32}')
LOCK=threading.Lock()

def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')

def check_pdf(path):
    with Path(path).open('rb') as f:
        pdf=PdfReader(f,strict=False)
        if pdf.is_encrypted or not len(pdf.pages): raise ValueError('PDF tidak valid.')
        return len(pdf.pages)

def check_word(path):
    with zipfile.ZipFile(path) as z:
        if 'word/document.xml' not in z.namelist() or z.testzip() is not None: raise ValueError('Word tidak valid.')

def render_cached(root,template,data,sid,need_pdf):
    fingerprint=hashlib.sha256(canonical({'student':sid,'data':data,'template':hashlib.sha256(template.read_bytes()).hexdigest(),'engine':hashlib.sha256((ROOT/'report_engine/generator.py').read_bytes()).hexdigest(),'schema':1})).hexdigest()
    folder=root/'cache'/fingerprint
    folder.mkdir(parents=True,exist_ok=True)
    doc=folder/'report.docx'; pdf=folder/'report.pdf'
    if doc.exists():
        try: check_word(doc)
        except Exception: doc.unlink(); pdf.unlink(missing_ok=True)
    if not doc.exists():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            candidate=generate(template,data,Path(tmp)/'report.docx')
            check_word(candidate); Path(candidate).replace(doc)
    pages=None
    if need_pdf:
        if pdf.exists():
            try: pages=check_pdf(pdf)
            except Exception: pdf.unlink()
        if pages is None:
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                candidate=convert_pdf(doc,Path(tmp))
                pages=check_pdf(candidate); Path(candidate).replace(pdf)
    return fingerprint,doc,pdf,pages

def file_stem(student,cfg):
    name=re.sub(r'[^\w-]+','_',student['full_name']).strip('_')[:60] or 'Siswa'
    return f"Rapor_{name}_{student['id'][:8]}_{cfg['year'].replace('/','-')}_S{cfg['semester']}"

def register(app,db,settings):
    def root():
        p=Path(current_app.config.get('EXPORT_ROOT',ROOT/'output/web'))
        p.mkdir(parents=True,exist_ok=True); return p
    def template():
        return Path(current_app.config.get('REPORT_TEMPLATE',ROOT/'report_templates/master_template.docx'))
    def entry(s,cfg):
        row=db().execute('SELECT data FROM report_drafts WHERE student_id=? AND year=? AND semester=?',(s['id'],cfg['year'],cfg['semester'])).fetchone()
        if not row: return {'student':s,'ready':False,'issue':'Rapor belum diisi.','payload':None}
        try: data=payload(s,cfg,json.loads(row['data']))
        except (ValueError,KeyError,TypeError) as e: return {'student':s,'ready':False,'issue':str(e),'payload':None}
        return {'student':s,'ready':True,'issue':'','payload':data}
    def entries(cfg):
        return [entry(s,cfg) for s in db().execute('SELECT * FROM students WHERE archived=0 ORDER BY full_name,id').fetchall()]
    def period_ok(cfg):
        return request.form.get('year')==cfg['year'] and request.form.get('semester')==cfg['semester']
    @app.get('/generate')
    def generate_page():
        cfg=settings()
        return render_template('generate.html',entries=entries(cfg))
    @app.post('/generate/preview/<sid>')
    def preview_report(sid):
        cfg=settings()
        if not period_ok(cfg):
            flash('Periode berubah. Muat ulang halaman.','danger'); return redirect(url_for('generate_page'))
        s=db().execute('SELECT * FROM students WHERE id=? AND archived=0',(sid,)).fetchone()
        if not s: abort(404)
        e=entry(s,cfg)
        if not e['ready']:
            flash(e['issue'],'danger'); return redirect(url_for('generate_page'))
        if not LOCK.acquire(blocking=False):
            flash('Mesin rapor sedang digunakan. Coba lagi setelah proses selesai.','warning'); return redirect(url_for('generate_page'))
        try:
            key,_,_,pages=render_cached(root(),template(),e['payload'],sid,True)
            return redirect(url_for('preview_view',key=key))
        except Exception:
            current_app.logger.warning('Preview generation failed',exc_info=False)
            flash('Pratinjau gagal. Periksa LibreOffice, template, dan ruang penyimpanan.','danger'); return redirect(url_for('generate_page'))
        finally: LOCK.release()
    @app.get('/generate/preview/view/<key>')
    def preview_view(key):
        if not KEY.fullmatch(key) or not (root()/'cache'/key/'report.pdf').is_file(): abort(404)
        return render_template('preview.html',key=key)
    @app.get('/generate/preview/pdf/<key>')
    def preview_pdf(key):
        if not KEY.fullmatch(key): abort(404)
        p=root()/'cache'/key/'report.pdf'
        if not p.is_file(): abort(404)
        response=send_file(p,mimetype='application/pdf',download_name='Pratinjau_Rapor.pdf',as_attachment=False)
        response.headers['X-Frame-Options']='SAMEORIGIN'
        return response
    @app.post('/generate/export')
    def export_reports():
        cfg=settings(); selected=list(dict.fromkeys(request.form.getlist('student_ids'))); fmt=request.form.get('format')
        if not period_ok(cfg) or fmt not in FORMATS or not selected or len(selected)>100:
            flash('Pilih siswa, format dan periode yang valid (maksimal 100 siswa).','danger'); return redirect(url_for('generate_page'))
        available={e['student']['id']:e for e in entries(cfg)}
        if any(sid not in available or not available[sid]['ready'] for sid in selected):
            flash('Sebagian siswa belum lengkap atau tidak aktif. Tidak ada ekspor dibuat.','danger'); return redirect(url_for('generate_page'))
        if not LOCK.acquire(blocking=False):
            flash('Mesin rapor sedang digunakan. Coba lagi.','warning'); return redirect(url_for('generate_page'))
        try:
            job=uuid.uuid4().hex; folder=root()/'runs'/job; folder.mkdir(parents=True)
            success=[]; failures=[]; files=[]
            for i,sid in enumerate(selected,1):
                e=available[sid]; s=e['student']; copied=[]
                try:
                    _,doc,pdf,pages=render_cached(root(),template(),e['payload'],sid,'pdf' in FORMATS[fmt])
                    stem=f'{i:03}_'+file_stem(s,cfg)
                    for ext in FORMATS[fmt]:
                        target=folder/(stem+'.'+ext)
                        shutil.copy2(doc if ext=='docx' else pdf,target); copied.append(target.name)
                    files.extend(copied); success.append({'name':s['full_name'],'files':copied,'pages':pages})
                except Exception:
                    for name in copied: (folder/name).unlink(missing_ok=True)
                    failures.append({'name':s['full_name'],'reason':'Pembuatan gagal. Periksa template, LibreOffice, dan penyimpanan.'})
            archive=None
            if files and (request.form.get('zip')=='1' or len(selected)>1):
                archive='Rapor_batch.zip'
                with zipfile.ZipFile(folder/archive,'w',zipfile.ZIP_DEFLATED) as z:
                    for name in files: z.write(folder/name,name)
                with zipfile.ZipFile(folder/archive) as z:
                    if z.testzip() is not None: raise RuntimeError('ZIP gagal diverifikasi.')
            manifest={'created':datetime.now().isoformat(timespec='seconds'),'year':cfg['year'],'semester':cfg['semester'],'classroom':cfg['classroom'],'success':success,'failures':failures,'files':files,'zip':archive}
            (folder/'manifest.json').write_bytes(canonical(manifest))
            return redirect(url_for('export_result',job=job))
        except Exception:
            current_app.logger.warning('Export failed',exc_info=False)
            flash('Ekspor gagal. Periksa ruang penyimpanan dan coba lagi.','danger'); return redirect(url_for('generate_page'))
        finally: LOCK.release()
    def manifest_for(job):
        if not JOB.fullmatch(job): abort(404)
        folder=root()/'runs'/job
        try: manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
        except (OSError,ValueError): abort(404)
        return folder,manifest
    @app.get('/generate/result/<job>')
    def export_result(job):
        folder,m=manifest_for(job)
        return render_template('export_result.html',job=job,m=m,folder=str(folder))
    @app.get('/generate/download/<job>/<filename>')
    def export_download(job,filename):
        folder,m=manifest_for(job)
        if filename not in m['files']+[m['zip']] or Path(filename).name!=filename: abort(404)
        p=folder/filename
        if not p.is_file(): abort(404)
        return send_file(p,as_attachment=True,download_name=filename)
