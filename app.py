"""Local-only web foundation; no cloud, no AI."""
import csv, io, os, secrets, sqlite3, uuid
from pathlib import Path
from datetime import date
from flask import Flask, abort, flash, g, redirect, render_template, request, send_file, session, url_for
from openpyxl import Workbook, load_workbook

ROOT=Path(__file__).resolve().parent
FIELDS=[('full_name','Nama lengkap'),('nickname','Nama panggilan'),('nis','NIS'),('nisn','NISN'),('gender','Jenis kelamin'),('birth_place','Tempat lahir'),('birth_date','Tanggal lahir (YYYY-MM-DD)'),('religion','Agama'),('birth_order','Anak ke-'),('siblings','Jumlah saudara'),('father','Nama ayah'),('mother','Nama ibu'),('father_job','Pekerjaan ayah'),('mother_job','Pekerjaan ibu'),('contact','Nomor kontak'),('address','Alamat orang tua/wali')]
KEYS=[k for k,_ in FIELDS]
DEFAULTS={'school':'TK Contoh','school_address':'Alamat sekolah (isi sesuai kebutuhan)','principal':'','teacher':'','classroom':'TK B','year':'2026/2027','semester':'1','city':'Bandung','issue_date':'2026-12-16'}
SETTING_LABELS={'school':'Nama sekolah','school_address':'Alamat sekolah','principal':'Kepala sekolah','teacher':'Wali kelas','classroom':'Kelompok / kelas','year':'Tahun ajaran','semester':'Semester','city':'Kota penerbitan','issue_date':'Tanggal rapor'}

def create_app(db_path=None):
    app=Flask(__name__)
    app.config.update(DATABASE=str(db_path or ROOT/'database/rapor.db'),SECRET_KEY=secrets.token_hex(32),MAX_CONTENT_LENGTH=4*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',TRUSTED_HOSTS=['127.0.0.1','localhost'])
    def db():
        if 'db' not in g:
            g.db=sqlite3.connect(app.config['DATABASE'],timeout=10); g.db.row_factory=sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
        return g.db
    @app.teardown_appcontext
    def close(_):
        conn=g.pop('db',None)
        if conn is not None: conn.close()
    with app.app_context():
        Path(app.config['DATABASE']).parent.mkdir(parents=True,exist_ok=True)
        conn=db()
        cols=', '.join(k+" TEXT NOT NULL DEFAULT ''" for k in KEYS)
        conn.executescript("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS students (id TEXT PRIMARY KEY, "+cols+", archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)), UNIQUE(nis));")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS unique_nisn ON students(nisn) WHERE nisn <> ''")
        conn.executemany('INSERT OR IGNORE INTO settings VALUES (?,?)',DEFAULTS.items()); conn.commit()
    def settings():
        return dict(db().execute('SELECT key,value FROM settings').fetchall())
    @app.before_request
    def protect():
        if request.remote_addr not in ('127.0.0.1','::1'): abort(403)
        if request.method=='POST':
            token=session.get('csrf','')
            if not token or not secrets.compare_digest(token,request.form.get('csrf','')): abort(400,'Token formulir tidak valid. Muat ulang halaman.')
    @app.context_processor
    def context():
        if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
        return dict(csrf=session['csrf'],cfg=settings())
    @app.after_request
    def headers(resp):
        resp.headers['Cache-Control']='no-store'; resp.headers['X-Content-Type-Options']='nosniff'; resp.headers.setdefault('X-Frame-Options','DENY')
        return resp
    @app.get('/')
    def home():
        from report_forms import payload
        import json
        cfg=settings()
        total=db().execute('SELECT COUNT(*) FROM students WHERE archived=0').fetchone()[0]
        ready=bool(cfg['teacher'] and cfg['principal'])
        complete=0
        for row in db().execute('SELECT s.*,r.data AS draft_data FROM students s JOIN report_drafts r ON r.student_id=s.id WHERE s.archived=0 AND r.year=? AND r.semester=?',(cfg['year'],cfg['semester'])):
            try: payload(row,cfg,json.loads(row['draft_data'])); complete+=1
            except (ValueError,KeyError): pass
        return render_template('dashboard.html',total=total,ready=ready,complete=complete)
    @app.route('/settings',methods=['GET','POST'])
    def settings_page():
        values=settings()
        if request.method=='POST':
            values={k:request.form.get(k,'').strip() for k in DEFAULTS}
            try:
                for k in DEFAULTS:
                    if not values[k]: raise ValueError(SETTING_LABELS[k]+' wajib diisi.')
                if values['semester'] not in ('1','2'): raise ValueError('Semester tidak valid.')
                a,b=map(int,values['year'].split('/'))
                if b!=a+1 or len(values['year'])!=9: raise ValueError('Tahun ajaran harus YYYY/YYYY berurutan.')
                date.fromisoformat(values['issue_date'])
            except ValueError as e: flash(str(e),'danger')
            else:
                with db(): db().executemany('UPDATE settings SET value=? WHERE key=?',[(v,k) for k,v in values.items()])
                flash('Pengaturan tersimpan.','success'); return redirect(url_for('settings_page'))
        return render_template('settings.html',values=values,labels=SETTING_LABELS)
    def clean(raw):
        v={k:str(raw.get(k,'') if raw.get(k) is not None else '').strip() for k in KEYS}
        for k in ('full_name','nickname','nis'):
            if not v[k]: raise ValueError(dict(FIELDS)[k]+' wajib diisi.')
        if v['gender'] and v['gender'] not in ('Laki-laki','Perempuan'): raise ValueError('Jenis kelamin tidak valid.')
        if v['birth_date'] and date.fromisoformat(v['birth_date'])>date.today(): raise ValueError('Tanggal lahir tidak boleh di masa depan.')
        for k,low in [('birth_order',1),('siblings',0)]:
            if v[k] and (not v[k].isdigit() or int(v[k])<low): raise ValueError(dict(FIELDS)[k]+' tidak valid.')
        if v['nisn'] and (not v['nisn'].isascii() or not v['nisn'].isdigit() or len(v['nisn'])!=10): raise ValueError('NISN harus 10 digit atau kosong.')
        return v
    def insert(v):
        db().execute('INSERT INTO students (id,'+','.join(KEYS)+') VALUES ('+','.join('?' for _ in range(len(KEYS)+1))+')',[str(uuid.uuid4())]+[v[k] for k in KEYS])
    @app.get('/students')
    def students():
        archived=request.args.get('archived')=='1'; q=request.args.get('q','').strip()
        rows=db().execute('SELECT * FROM students WHERE archived=? AND (full_name LIKE ? OR nis LIKE ?) ORDER BY full_name',(int(archived),'%'+q+'%','%'+q+'%')).fetchall()
        return render_template('students.html',rows=rows,q=q,archived=archived)
    @app.route('/students/new',methods=['GET','POST'])
    @app.route('/students/<sid>/edit',methods=['GET','POST'])
    def student_form(sid=None):
        row=db().execute('SELECT * FROM students WHERE id=?',(sid,)).fetchone() if sid else None
        if sid and row is None: abort(404)
        values=dict(row) if row else {'religion':'Islam'}
        if request.method=='POST':
            values=dict(request.form)
            try:
                v=clean(values)
                with db():
                    if sid: db().execute('UPDATE students SET '+','.join(k+'=?' for k in KEYS)+' WHERE id=?',[v[k] for k in KEYS]+[sid])
                    else: insert(v)
            except (ValueError,sqlite3.IntegrityError) as e: flash('NIS atau NISN sudah terdaftar.' if isinstance(e,sqlite3.IntegrityError) else str(e),'danger')
            else: flash('Data siswa tersimpan.','success'); return redirect(url_for('students'))
        return render_template('student_form.html',fields=FIELDS,values=values,sid=sid)
    @app.post('/students/<sid>/archive')
    def archive(sid):
        with db():
            if not db().execute('UPDATE students SET archived=1-archived WHERE id=?',(sid,)).rowcount: abort(404)
        flash('Status siswa diperbarui.','success'); return redirect(url_for('students'))
    @app.get('/students/template.xlsx')
    def excel_template():
        w=Workbook(); s=w.active; s.title='Data Siswa'; s.append(KEYS); s.freeze_panes='A2'
        for col in s.columns:
            s.column_dimensions[col[0].column_letter].width=23
        for row in s.iter_rows(min_row=2,max_row=101,max_col=len(KEYS)):
            for c in row: c.number_format='@'
        stream=io.BytesIO(); w.save(stream); stream.seek(0)
        return send_file(stream,download_name='Template_Data_Siswa.xlsx',as_attachment=True)
    @app.route('/students/import',methods=['GET','POST'])
    def import_students():
        errors=[]; preview=[]; committed=False
        if request.method=='POST':
            f=request.files.get('file')
            try:
                if not f or not f.filename: raise ValueError('Pilih file Excel atau CSV.')
                ext=Path(f.filename).suffix.lower()
                if ext=='.xlsx':
                    w=load_workbook(f.stream,read_only=True,data_only=True)
                    try: rows=list(w.active.iter_rows(max_row=min(w.active.max_row or 1002,1002),max_col=min(w.active.max_column or len(KEYS),50),values_only=True))
                    finally: w.close()
                elif ext=='.csv': rows=list(csv.reader(io.StringIO(f.read().decode('utf-8-sig'))))
                else: raise ValueError('Gunakan .xlsx atau .csv.')
                if not rows: raise ValueError('File kosong.')
                if len(rows)>1001: raise ValueError('Maksimal 1000 baris per impor.')
                header=[str(x or '').strip() for x in rows[0]]
                if not all(k in header for k in ('full_name','nickname','nis')): raise ValueError('Kolom full_name, nickname, nis wajib tersedia. Gunakan template.')
                if len(set(x for x in header if x))!=len([x for x in header if x]): raise ValueError('Nama kolom ganda.')
                existing_nis={r[0] for r in db().execute('SELECT nis FROM students')}
                existing_nisn={r[0] for r in db().execute("SELECT nisn FROM students WHERE nisn<>''")}
                for i,row in enumerate(rows[1:],2):
                    if not any(x is not None and str(x).strip() for x in row): continue
                    raw=dict(zip(header,row))
                    try:
                        if hasattr(raw.get('birth_date'),'date'): raw['birth_date']=raw['birth_date'].date().isoformat()
                        if any(isinstance(raw.get(k),(int,float)) for k in ('nis','nisn','contact')): raise ValueError('NIS, NISN, kontak harus berformat teks untuk menjaga nol awal.')
                        v=clean(raw)
                        if v['nis'] in existing_nis or (v['nisn'] and v['nisn'] in existing_nisn): raise ValueError('NIS/NISN duplikat; perbarui melalui Data Siswa.')
                        existing_nis.add(v['nis'])
                        if v['nisn']: existing_nisn.add(v['nisn'])
                        preview.append(v)
                    except ValueError as e: errors.append(f'Baris {i}: {e}')
                if not preview and not errors: errors.append('Tidak ada data siswa.')
                if not errors and request.form.get('action')=='commit':
                    with db():
                        for v in preview: insert(v)
                    committed=True; flash(f'{len(preview)} siswa berhasil diimpor.','success'); return redirect(url_for('students'))
            except (ValueError,UnicodeError,sqlite3.IntegrityError) as e: errors.append(str(e))
            except Exception: errors.append('File tidak dapat dibaca. Periksa format Excel/CSV.')
        return render_template('import.html',errors=errors,preview=preview)
    @app.get('/backup')
    def backup_page():
        return render_template('backup.html',project=str(ROOT))
    from report_forms import register
    register(app,db,settings)
    from report_exports import register as register_exports
    register_exports(app,db,settings)
    return app

if __name__=='__main__':
    from waitress import serve
    print('Rapor TK: http://127.0.0.1:8765',flush=True)
    serve(create_app(),host='127.0.0.1',port=8765,threads=4,channel_timeout=1800)
