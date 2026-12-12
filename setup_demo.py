"""Create an original, generic demonstration template and synthetic data.

No school document, logo, artwork, or real pupil data is needed.
Existing local template/configuration are never overwritten.
"""
import json, subprocess, sys
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from report_engine.prepare_template import BIO, NARRATIVES, GROUP_ROWS, GROUP_TABLE, token
ROOT=Path(__file__).resolve().parent
MASTER=ROOT/'report_templates/master_template.docx'
DEFAULTS=ROOT/'examples/defaults.json'

def create_demo():
    if MASTER.exists() != DEFAULTS.exists():
        raise RuntimeError('Template atau konfigurasi lokal tidak lengkap. Pulihkan pasangan file sebelum lanjut.')
    if not MASTER.exists():
        d=Document()
        sec=d.sections[0]
        sec.page_width=Cm(21); sec.page_height=Cm(29.7)
        sec.top_margin=sec.bottom_margin=Cm(1.8)
        sec.left_margin=sec.right_margin=Cm(1.8)
        style=d.styles['Normal']; style.font.name='Calibri'; style.font.size=Pt(10)
        style.paragraph_format.space_after=Pt(4)
        for _ in range(61): d.add_paragraph()
        p=d.paragraphs
        def setp(i,text,heading=False,new=False):
            p[i].text=text
            if new: p[i].paragraph_format.page_break_before=True
            if heading:
                p[i].runs[0].bold=True; p[i].runs[0].font.size=Pt(15); p[i].runs[0].font.color.rgb=RGBColor.from_string('315C4A')
        def table(i,rows,cols):
            t=d.add_table(rows=rows,cols=cols); t.style='Table Grid'; p[i]._p.addnext(t._tbl); return t
        def cell(t,i,j,v): t.cell(i,j).text=v
        setp(0,'RAPOR TK | TEMPLATE DEMO',True)
        setp(1,token('school')); setp(2,'Laporan perkembangan anak')
        for i,k in [(3,'full_name'),(4,'classroom'),(5,'cover_period')]: setp(i,token(k))
        setp(7,'DATA DIRI ANAK',True,True)
        t=table(7,15,5)
        labels=['Nama lengkap','Nama panggilan','NISN / NIS','Jenis kelamin','Lahir','Agama','Anak / saudara','Ayah','Ibu','Kontak','Pekerjaan ayah','Pekerjaan ibu','Alamat','Kelas','Guru']
        for i,k in enumerate(BIO): cell(t,i,0,str(i+1)); cell(t,i,1,labels[i]); cell(t,i,3,token(k))
        photo=t.cell(0,4).add_table(rows=1,cols=1); photo.cell(0,0).text='Pas Foto'
        t=table(8,2,1); t.cell(0,0).text='Identitas sekolah'
        inner=t.cell(1,0).add_table(rows=3,cols=3)
        for i,k in enumerate(['school','school_address','principal']): cell(inner,i,0,['Sekolah','Alamat','Kepala sekolah'][i]); cell(inner,i,2,token(k))
        setp(10,'PENGANTAR',True,True)
        setp(11,token('period_long')+' | '+token('full_name')+' | '+token('school'))
        t=table(12,9,2)
        for row in t.rows:
            for c in row.cells: c.text=' '
        t=table(13,2,2); cell(t,0,0,'BSB / BSH'); cell(t,0,1,'MB / BB'); cell(t,1,0,'Capaian'); cell(t,1,1,'Perlu latihan')
        t=table(14,1,2)
        for i,v in enumerate([token('issue_date'),'Kepala sekolah',' ',token('principal')]):
            if i==0: t.cell(0,1).text=v
            else: t.cell(0,1).add_paragraph(v)
        setp(17,'NARASI PERKEMBANGAN',True,True)
        t=table(18,2,4)
        for i,j,k in [(0,1,'full_name'),(0,3,'semester_label'),(1,1,'classroom'),(1,3,'year')]: cell(t,i,j,token(k))
        names=['Aqidah dan ibadah','Adab dan akhlak','Kemandirian','Privasi dan keselamatan','Sosial emosional','Motorik','Literasi','Matematika','Sains','Seni']
        for (i,k),label in zip(NARRATIVES.items(),names): setp(i-1,label,True); setp(i,token('narrative_'+k))
        setp(45,token('assessment_title'),True,True)
        group_names={'religion':'Agama','identity':'Jati diri','steam':'Literasi dan eksplorasi','surah':'Surat','hadith':'Hadits','prayer':'Doa'}
        defaults={'themes':[f'Tema contoh {i}' for i in range(1,19)],'groups':{}}
        for g,(a,b) in GROUP_ROWS.items(): defaults['groups'][g]=[f'{group_names[g]} - indikator demo {i+1}' for i in range(b-a)]
        t=table(45,20,6)
        for j,v in enumerate(['No','Indikator','BSB','BSH','MB','BB']): cell(t,0,j,v)
        for g in ('religion','identity','steam'):
            a,b=GROUP_ROWS[g]; cell(t,a-1,1,group_names[g])
            for i in range(a,b):
                for j in range(6): cell(t,i,j,' ')
                cell(t,i,1,defaults['groups'][g][i-a])
        setp(46,token('assessment_note'))
        setp(48,token('memorization_title'),True,True)
        # Insert each table after a distinct paragraph to preserve table order.
        for pos,g in zip((48,49,50),('surah','hadith','prayer')):
            a,b=GROUP_ROWS[g]; t=table(pos,b,6)
            for j,v in enumerate(['No',group_names[g],'BSB','BSH','MB','BB']): cell(t,0,j,v)
            for i in range(a,b):
                for j in range(6): cell(t,i,j,' ')
                cell(t,i,1,defaults['groups'][g][i-a])
        setp(49,token('memorization_note'))
        setp(51,'MEMBACA, KEHADIRAN DAN PERTUMBUHAN',True,True)
        t=table(51,4,5)
        for j,v in enumerate(['No','Bacaan','Metode','Kemajuan','Capaian']): cell(t,1,j,v)
        for i,k in [(2,'quran'),(3,'reading')]:
            cell(t,i,1,k)
            for j,suffix in [(2,'method'),(3,'progress'),(4,'grade')]: cell(t,i,j,token(k+'_'+suffix))
        t=table(52,4,6)
        for j,k in enumerate(['sick','permission','absent','weight','height','head']): cell(t,1,j,['Sakit','Izin','Alpa','BB','TB','LK'][j]); cell(t,2,j,token(k))
        cell(t,3,0,token('growth_note'))
        t=table(53,2,1); cell(t,0,0,'Catatan perkembangan'); cell(t,1,0,token('general_note'))
        t=table(54,2,1); cell(t,0,0,'Saran di rumah'); t.cell(1,0).paragraphs[0].style='List Bullet'; t.cell(1,0).paragraphs[0].add_run(' ')
        setp(56,'REFLEKSI DAN PENGESAHAN',True,True)
        t=table(56,3,1)
        for i,v in enumerate(['Perkembangan anak','Hal yang perlu dilatih','Dukungan di rumah']): cell(t,i,0,v+'\n\n')
        t=table(57,2,2)
        for i,v in enumerate([token('issue_date'),'Wali kelas',' ',token('teacher')]):
            if i==0: t.cell(0,1).text=v
            else: t.cell(0,1).add_paragraph(v)
        for i,v in enumerate([' ','Mengetahui',token('school'),' ',token('principal')]):
            if i==0: t.cell(1,0).text=v
            else: t.cell(1,0).add_paragraph(v)
        MASTER.parent.mkdir(exist_ok=True); DEFAULTS.parent.mkdir(exist_ok=True)
        assert len(d.tables)==16 and len(d.paragraphs)==61
        d.save(MASTER); DEFAULTS.write_text(json.dumps(defaults,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Template demo generik dibuat.')
    else: print('Template dan konfigurasi lokal sudah ada; dipertahankan.')
    examples=ROOT/'examples'
    if not all((examples/n).exists() for n in ('ahmad.json','maryam.json','foto_sintetis.png')):
        subprocess.run([sys.executable,str(examples/'make_examples.py')],check=True)
    print('Siap. Jalankan Jalankan_Rapor.bat.')

if __name__=='__main__': create_demo()
