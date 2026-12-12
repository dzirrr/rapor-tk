"""Real browser audit using Edge/Playwright and a separate local database."""
import json, sqlite3, tempfile, threading, uuid
from contextlib import closing
from pathlib import Path
from app import create_app,DEFAULTS
from waitress import create_server
from playwright.sync_api import sync_playwright
from report_forms import GRADE_FIELDS,NARRATIVE_LABELS
ROOT=Path(__file__).resolve().parent
qa=ROOT/'output/qa'/('browser_'+uuid.uuid4().hex[:8]); qa.mkdir(parents=True)
app=create_app(qa/'qa.db'); app.config['EXPORT_ROOT']=qa/'exports'
server=create_server(app,host='127.0.0.1',port=0,threads=4)
threading.Thread(target=server.run,daemon=True).start()
base=f'http://127.0.0.1:{server.effective_port}'
print('Browser QA:',qa,base,flush=True)
results=[]; errors=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
    page=browser.new_page(viewport={'width':1366,'height':900})
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(base)
    assert page.locator('h1').count()==1
    page.screenshot(path=qa/'01_dashboard.png')
    page.get_by_role('link',name='Pengaturan',exact=True).first.click()
    page.locator('#teacher').fill('Guru QA')
    page.locator('#principal').fill('Kepala QA')
    page.get_by_role('button',name='Simpan pengaturan').click()
    assert page.get_by_text('Pengaturan tersimpan.').is_visible()
    page.get_by_role('link',name='Data Siswa',exact=True).first.click()
    page.get_by_role('link',name='Tambah siswa').click()
    for k,v in dict(full_name='Siswa Browser QA',nickname='QA',nis='0001',birth_place='Bandung',birth_date='2021-05-10',religion='Islam',birth_order='1',siblings='0',address='Alamat fiktif').items(): page.locator('#'+k).fill(v)
    page.locator('#gender').select_option('Perempuan')
    page.get_by_role('button',name='Simpan data siswa').click()
    assert page.get_by_text('Siswa Browser QA').is_visible()
    page.screenshot(path=qa/'02_students.png')
    page.get_by_role('link',name='Pengisian Rapor',exact=True).click()
    page.get_by_role('link',name='Isi rapor').click()
    page.locator('#grade_religion_0').select_option('BSB')
    page.wait_for_function("document.querySelector('#save-status').textContent.startsWith('Tersimpan:')")
    page.reload()
    assert page.locator('#grade_religion_0').input_value()=='BSB'
    page.locator('#grade_religion_1').focus()
    page.keyboard.press('2')
    assert page.locator('#grade_religion_1').input_value()=='BSH'
    page.wait_for_function("document.querySelector('#save-status').textContent.startsWith('Tersimpan:')")
    page.screenshot(path=qa/'03_assessment.png')
    # Fill the rest via browser controls without triggering multiple autosaves.
    data={k:'BSH' for k in GRADE_FIELDS}
    data.update({'narrative_'+k:'Narasi contoh untuk audit browser.' for k in NARRATIVE_LABELS})
    data.update(quran_method='Utsmani',quran_volume='1',quran_page='13',quran_grade='BSH',reading_method='Montessori',reading_volume='1',reading_page='13',reading_grade='BSH',sick='0',permission='0',absent='0',weight='15,7',height='103',head='47',growth_note='Keterangan contoh.',general_note='Catatan contoh.',recommendations='Saran pertama.\nSaran kedua.')
    page.evaluate("""d=>{for(const [k,v] of Object.entries(d))document.querySelector('[name="'+k+'"]').value=v;document.querySelector('#report-form').dispatchEvent(new Event('input',{bubbles:true}));}""",data)
    page.get_by_role('button',name='Simpan draf').click()
    page.wait_for_function("document.querySelector('#ready').textContent==='Lengkap'")
    page.get_by_role('link',name='Generate Rapor',exact=True).click()
    assert page.get_by_text('Lengkap',exact=True).is_visible()
    page.locator('#select-all').check()
    assert page.locator('#selection-count').inner_text()=='1 siswa dipilih'
    page.screenshot(path=qa/'04_generate.png')
    page.locator('#format').select_option('word')
    page.locator('#zip').uncheck()
    page.get_by_role('button',name='Generate rapor terpilih').click()
    page.wait_for_url('**/generate/result/*')
    assert page.get_by_role('link',name='Word',exact=True).is_visible()
    with page.expect_download() as info: page.get_by_role('link',name='Word',exact=True).click()
    assert info.value.suggested_filename.endswith('.docx')
    page.screenshot(path=qa/'05_export.png')
    page.goto(base+'/backup'); assert page.get_by_text('Backup_Data.bat',exact=True).is_visible()
    page.screenshot(path=qa/'06_backup.png')
    # Test responsive page widths and local asset loading.
    for width in [1366,768,390]:
        page.set_viewport_size({'width':width,'height':850})
        for path in ['/','/students','/settings','/reports','/generate','/backup']:
            page.goto(base+path)
            dims=page.evaluate("()=>({scroll:document.documentElement.scrollWidth,viewport:innerWidth})")
            results.append(dict(width=width,path=path,overflow=dims['scroll']>dims['viewport']+2))
            if width==390 and path=='/generate': page.screenshot(path=qa/'07_mobile_generate.png',full_page=True)
    browser.close()
summary={'browser':'Microsoft Edge headless','checks':results,'page_errors':errors,'flow':'settings > create pupil > autosave > reload > keyboard > complete > select > Word download > backup guide'}
(qa/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False),flush=True)
assert not errors
assert not any(x['overflow'] for x in results)
