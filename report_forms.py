"""Semester report drafts, separate from permanent pupil biodata."""
import json, re
from datetime import datetime
from pathlib import Path
from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from report_engine.generator import validate, GRADES
from report_engine.prepare_template import NARRATIVES

ROOT=Path(__file__).resolve().parent
DEFAULTS=json.loads((ROOT/'examples/defaults.json').read_text(encoding='utf-8'))
GROUP_LABELS={'religion':'Nilai Agama dan Budi Pekerti','identity':'Jati Diri','steam':'Literasi, Matematika, Sains, Teknologi, Rekayasa dan Seni','surah':'Surat Al-Qur’an','hadith':'Hadits','prayer':'Doa Harian'}
NARRATIVE_LABELS=dict(zip(NARRATIVES.values(),['Aqidah dan Ibadah','Adab dan Akhlak','Rasa Syukur dan Kemandirian','Tarbiyah Jinsiyyah','Sosial-Emosional','Fisik Motorik','Dasar Literasi','Dasar Matematika','Dasar Sains, Teknologi, dan Rekayasa','Dasar Seni']))
EXTRAS={'quran_method':'Metode Al-Qur’an','quran_volume':'Jilid Al-Qur’an','quran_page':'Halaman Al-Qur’an','quran_note':'Keterangan membaca Al-Qur’an','quran_grade':'Capaian Al-Qur’an','reading_method':'Metode membaca permulaan','reading_volume':'Jilid membaca permulaan','reading_page':'Halaman membaca permulaan','reading_note':'Keterangan membaca permulaan','reading_grade':'Capaian membaca permulaan','sick':'Sakit (hari)','permission':'Izin (hari)','absent':'Tanpa keterangan (hari)','weight':'Berat badan (kg)','height':'Tinggi badan (cm)','head':'Lingkar kepala (cm)','growth_note':'Keterangan pertumbuhan','general_note':'Catatan perkembangan Ananda','recommendations':'Rekomendasi stimulasi di rumah (satu poin per baris)'}
GRADE_KEYS={'quran_grade','reading_grade'}
NUM_INT={'sick','permission','absent'}
NUM_DEC={'weight','height','head'}
TEXT_KEYS=set(EXTRAS)|{'narrative_'+k for k in NARRATIVE_LABELS}
GRADE_FIELDS={f'grade_{g}_{i}':g for g,items in DEFAULTS['groups'].items() for i in range(len(items))}
ALL_KEYS=TEXT_KEYS|set(GRADE_FIELDS)

def initial():
    return {'quran_method':'Utsmani','reading_method':'Montessori'}

def normalize(raw):
    """Blank is permitted in a draft, but invalid nonblank inputs are rejected."""
    result={}
    for k in ALL_KEYS:
        v=raw.get(k,'')
        if not isinstance(v,str): raise ValueError('Format isian tidak valid.')
        v=v.strip()
        if len(v)>20000: raise ValueError('Isian terlalu panjang.')
        if any(s in v for s in ('{{','}}','{%','%}')): raise ValueError('Penanda template tidak diizinkan.')
        if k in GRADE_FIELDS:
            allowed=GRADES+(('BD',) if GRADE_FIELDS[k] in ('surah','hadith','prayer') else ())
            if v and v not in allowed: raise ValueError('Capaian tidak valid.')
        elif k in GRADE_KEYS and v and v not in GRADES: raise ValueError('Capaian membaca tidak valid.')
        elif k in NUM_INT and v:
            if not re.fullmatch(r'[0-9]+',v) or int(v)>366: raise ValueError(EXTRAS[k]+': masukkan 0–366.')
            v=str(int(v))
        elif k in NUM_DEC and v:
            try: n=float(v.replace(',','.'))
            except ValueError: raise ValueError(EXTRAS[k]+': masukkan angka.')
            if not 0<n<1000: raise ValueError(EXTRAS[k]+': angka harus positif.')
            v=format(n,'g')
        result[k]=v
    return result

def progress(data):
    required=(set(GRADE_FIELDS)|TEXT_KEYS)-{'quran_note','reading_note'}
    done=sum(bool(str(data.get(k,'')).strip()) for k in required)
    return done,len(required)

def payload(student,cfg,data):
    """Build engine-compatible data; not an export route yet."""
    s=dict(student); c=dict(cfg); d=data
    missing=[]
    for k in ('full_name','nickname','nis','gender','birth_place','birth_date','religion','birth_order','siblings','address'):
        if not s.get(k): missing.append(k)
    for k in ('school','school_address','principal','teacher','classroom','year','semester','city','issue_date'):
        if not c.get(k): missing.append(k)
    if missing: raise ValueError('Data siswa atau pengaturan belum lengkap: '+', '.join(missing))
    if progress(d)[0]!=progress(d)[1]: raise ValueError('Pengisian rapor belum lengkap.')
    months='Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember'.split()
    def fmt_date(v):
        x=datetime.strptime(v,'%Y-%m-%d'); return f'{x.day} {months[x.month-1]} {x.year}'
    sem=c['semester']; semlabel=f"{sem} ({'Ganjil' if sem=='1' else 'Genap'})"
    fields=dict(full_name=s['full_name'],nickname=s['nickname'],student_numbers=f"{s.get('nisn') or '–'} / {s['nis']}",gender=s['gender'],birth=s['birth_place']+', '+fmt_date(s['birth_date']),religion=s['religion'],siblings=f"{s['birth_order']} (jumlah saudara: {s['siblings']})",classroom=c['classroom'],teacher=c['teacher'],school=c['school'],school_address=c['school_address'],principal=c['principal'],year=c['year'],semester_label=semlabel,cover_period=f"Semester {sem} · Tahun Ajaran {c['year']}",period_long=f"Semester {semlabel} Tahun Ajaran {c['year']}",assessment_title=s['full_name'].upper()+f' · CAPAIAN AKHIR SEMESTER {sem}',assessment_note='Capaian akhir merupakan penilaian yang ditetapkan oleh guru.',memorization_title=f'SURAT, HADITS, DAN DOA · SEMESTER {sem}',memorization_note=f'Baris yang tidak dicentang belum dinilai pada Semester {sem}.',issue_date=c['city']+', '+fmt_date(c['issue_date']))
    for k in ('father','mother','father_job','mother_job','contact','address'): fields[k]=s.get(k) or '–'
    for k in NUM_INT: fields[k]=int(d[k])
    for k in NUM_DEC: fields[k]=float(d[k])
    for k in ('growth_note','general_note'): fields[k]=d[k]
    for k in NARRATIVE_LABELS: fields['narrative_'+k]=d['narrative_'+k]
    for k in ('quran','reading'):
        fields[k+'_method']=d[k+'_method']; fields[k+'_grade']=d[k+'_grade']
        fields[k+'_progress']=f"Jilid {d[k+'_volume']}, halaman {d[k+'_page']}"+(f" ({d[k+'_note']})" if d.get(k+'_note') else '')
    out={'fields':fields,'groups':{g:[{'name':name,'grade':d[f'grade_{g}_{i}']} for i,name in enumerate(items)] for g,items in DEFAULTS['groups'].items()},'themes':DEFAULTS['themes'],'recommendations':[x.strip() for x in d['recommendations'].splitlines() if x.strip()]}
    validate(out)
    return out

def register(app,db,settings):
    with app.app_context():
        db().execute("""CREATE TABLE IF NOT EXISTS report_drafts (
          student_id TEXT NOT NULL REFERENCES students(id), year TEXT NOT NULL,
          semester TEXT NOT NULL CHECK(semester IN ('1','2')), data TEXT NOT NULL,
          revision INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL,
          PRIMARY KEY(student_id,year,semester))"""); db().commit()
    def load(sid,cfg):
        row=db().execute('SELECT * FROM report_drafts WHERE student_id=? AND year=? AND semester=?',(sid,cfg['year'],cfg['semester'])).fetchone()
        return (json.loads(row['data']),row['revision'],row['updated_at']) if row else (initial(),0,'')
    @app.get('/reports')
    def reports():
        cfg=settings()
        students=db().execute('SELECT * FROM students WHERE archived=0 ORDER BY full_name').fetchall()
        entries=[]
        for s in students:
            data,rev,stamp=load(s['id'],cfg); done,total=progress(data)
            try: payload(s,cfg,data); ready=True
            except (ValueError,KeyError): ready=False
            entries.append(dict(student=s,done=done,total=total,ready=ready,updated=stamp,revision=rev))
        return render_template('reports.html',entries=entries)
    @app.route('/reports/<sid>',methods=['GET','POST'])
    def report_form(sid):
        cfg=settings(); s=db().execute('SELECT * FROM students WHERE id=? AND archived=0',(sid,)).fetchone()
        if s is None: abort(404)
        data,rev,stamp=load(sid,cfg)
        if request.method=='POST':
            ajax=request.headers.get('X-Requested-With')=='XMLHttpRequest'
            try:
                if request.form.get('year')!=cfg['year'] or request.form.get('semester')!=cfg['semester']: raise ValueError('Semester berubah. Muat ulang halaman.')
                expected=int(request.form.get('revision','-1')); new=normalize(request.form)
                now=datetime.now().isoformat(timespec='seconds')
                with db():
                    if expected==0:
                        cur=db().execute('INSERT OR IGNORE INTO report_drafts VALUES (?,?,?,?,?,?)',(sid,cfg['year'],cfg['semester'],json.dumps(new,ensure_ascii=False),1,now))
                    else:
                        cur=db().execute('UPDATE report_drafts SET data=?,revision=revision+1,updated_at=? WHERE student_id=? AND year=? AND semester=? AND revision=?',(json.dumps(new,ensure_ascii=False),now,sid,cfg['year'],cfg['semester'],expected))
                    if cur.rowcount!=1: raise ValueError('Draf telah berubah pada tab lain. Salin perubahan Anda, lalu muat ulang.')
                if ajax:
                    done,total=progress(new)
                    try: payload(s,cfg,new); ready=True
                    except (ValueError,KeyError): ready=False
                    return jsonify(ok=True,revision=expected+1,updated=now,done=done,total=total,ready=ready)
                flash('Draf rapor tersimpan.','success'); return redirect(url_for('report_form',sid=sid))
            except (ValueError,TypeError) as e:
                if ajax: return jsonify(ok=False,error=str(e)),409
                flash(str(e),'danger'); data={k:request.form.get(k,'') for k in ALL_KEYS}
                try: rev=int(request.form.get('revision','-1'))
                except ValueError: rev=-1
        done,total=progress(data)
        try: payload(s,cfg,data); ready=True; issue=''
        except (ValueError,KeyError) as e: ready=False; issue=str(e)
        others=db().execute('SELECT id,full_name FROM students WHERE archived=0 ORDER BY full_name,id').fetchall()
        ids=[x['id'] for x in others]; i=ids.index(sid)
        return render_template('report_form.html',student=s,data=data,revision=rev,updated=stamp,done=done,total=total,ready=ready,issue=issue,groups=DEFAULTS['groups'],group_labels=GROUP_LABELS,narrative_labels=NARRATIVE_LABELS,extras=EXTRAS,grades=GRADES,prev=ids[i-1] if i else None,next_id=ids[i+1] if i+1<len(ids) else None)
