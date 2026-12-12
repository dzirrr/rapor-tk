"""Generate fictional test data only."""
import copy, json
from pathlib import Path
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parent
defaults=json.loads((ROOT/'defaults.json').read_text(encoding='utf-8'))
fields=dict(full_name='Ahmad Contoh',nickname='Ahmad',student_numbers='– / DEMO001',gender='Laki-laki',birth='Bandung, 10 Mei 2021',religion='Islam',siblings='1 (jumlah saudara: 1)',father='Ayah Contoh A',mother='Ibu Contoh A',contact='0800-000-000',father_job='–',mother_job='–',address='Alamat fiktif untuk pengujian, Bandung',classroom='TK B',teacher='Guru Contoh',school='TK Contoh',school_address='Alamat sekolah (contoh pengujian)',principal='Kepala Sekolah Contoh',year='2026/2027',semester_label='1 (Ganjil)',cover_period='Semester 1 · Tahun Ajaran 2026/2027',period_long='Semester 1 (Ganjil) Tahun Ajaran 2026/2027',assessment_title='AHMAD CONTOH · CAPAIAN AKHIR SEMESTER 1',assessment_note='Capaian akhir merupakan penilaian yang diinput dan ditetapkan oleh guru.',memorization_title='SURAT, HADITS, DAN DOA · SEMESTER 1',memorization_note='Baris yang tidak dicentang belum dinilai pada Semester 1.',issue_date='Bandung, 16 Desember 2026',quran_method='Utsmani',quran_progress='Jilid 1, halaman 15',quran_grade='BSH',reading_method='Montessori',reading_progress='Jilid 1, halaman 12',reading_grade='BSH',sick=2,permission=1,absent=0,weight=16.2,height=104,head=48,growth_note='Keterangan contoh untuk uji format.',general_note='Catatan sintetis: Ananda berpartisipasi dalam kegiatan kelas.')
narratives={'aqidah':'Ananda berlatih membaca doa sebelum belajar dan mengikuti halaqah.', 'adab':'Ananda berlatih mengucapkan salam dan meminta izin.', 'syukur':'Ananda membiasakan hamdalah dan merapikan perlengkapan belajar.', 'jinsiyyah':'Ananda belajar menjaga privasi tubuh dan meminta bantuan.', 'sosial':'Ananda berlatih menunggu giliran dan bekerja sama.', 'motorik':'Ananda berlatih menyusun balok, menempel bentuk, dan menuang air.', 'literasi':'Ananda berlatih membedakan huruf ر dan ز serta mengenal suku kata.', 'matematika':'Ananda berlatih menghitung benda konkret dan mengenali bentuk geometri.', 'sains':'Ananda berlatih mengamati tumbuhan dan perubahan benda.', 'seni':'Ananda berlatih membuat karya dengan warna, garis, dan bentuk.'}
fields.update({'narrative_'+k:v for k,v in narratives.items()})
grades=['BSB','BSH','MB','BB']
a={'fields':fields,'themes':defaults['themes'],'groups':{k:[{'name':n,'grade':grades[i%4]} for i,n in enumerate(names)] for k,names in defaults['groups'].items()},'recommendations':['Mendampingi Ananda membaca dan menghitung melalui permainan di rumah.','Melanjutkan muraja’ah surat, hadits, dan doa harian.','Membiasakan Ananda menyampaikan perasaannya.']}
a['groups']['surah'][-1]['grade']='BD'
b=copy.deepcopy(a)
b['fields'].update(full_name='Maryam Contoh',nickname='Maryam',student_numbers='– / DEMO002',gender='Perempuan',father='Ayah Contoh B',mother='Ibu Contoh B',assessment_title='MARYAM CONTOH · CAPAIAN AKHIR SEMESTER 1',sick=0,weight=17.1)
b['groups']['surah'].append({'name':'Surat uji tambahan','grade':'BD'})
b['themes'].append('Tema uji tambahan')
b['recommendations'].append('Contoh rekomendasi tambahan.')
b['photo']='foto_sintetis.png'
im=Image.new('RGB',(300,400),'#e6ebdf'); draw=ImageDraw.Draw(im); draw.ellipse((95,55,205,165),fill='#8fa184'); draw.rounded_rectangle((55,180,245,390),radius=45,fill='#8fa184'); im.save(ROOT/b['photo'])
for n,data in [('ahmad',a),('maryam',b)]:
    (ROOT/(n+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
