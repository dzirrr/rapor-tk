"""Audit content, checklist, privacy and page geometry of actual benchmark files."""
import json, re, sqlite3, sys, zipfile
from contextlib import closing
from pathlib import Path
from lxml import etree
from docx import Document
import pymupdf
from report_engine.prepare_template import GROUP_ROWS,GROUP_TABLE,reference_markers
from report_engine.generator import GRADES
from report_forms import DEFAULTS
qa=Path(sys.argv[1]); folder=next((qa/'exports/runs').iterdir())
m=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
with closing(sqlite3.connect(qa/'qa.db')) as db:
    rows={n:json.loads(d) for n,d in db.execute('SELECT s.full_name,r.data FROM students s JOIN report_drafts r ON r.student_id=s.id')}
issues=[]; checklist=0; total_pages=0; glyphs=0; outside=0
for s in m['success']:
    name=s['name']; d=rows[name]; file=next(folder/f for f in s['files'] if f.endswith('.docx')); pdf=next(folder/f for f in s['files'] if f.endswith('.pdf'))
    doc=Document(file)
    for g,(a,b) in GROUP_ROWS.items():
        for i,row in enumerate(doc.tables[GROUP_TABLE[g]].rows[a:b]):
            got=[c.text.strip() for c in row.cells[2:6]]
            expected=['\u2713' if d[f'grade_{g}_{i}']==grade else '' for grade in GRADES]
            if got!=expected: issues.append(f'{name}: {g}/{i} checklist')
            if row.cells[1].text!=DEFAULTS['groups'][g][i]: issues.append(f'{name}: {g}/{i} indicator')
            checklist+=1
    with zipfile.ZipFile(file) as z:
        for part in z.namelist():
            if part.endswith('.xml'):
                t=' '.join(etree.fromstring(z.read(part)).itertext()).casefold()
                if re.search(r'\{\{\s*[a-z_]+\s*\}\}',t): issues.append(f'{name}: unresolved placeholder in {part}')
                if any(x in t for x in reference_markers()): issues.append(f'{name}: reference data in {part}')
                if any(other.casefold() in t for other in rows if other!=name): issues.append(f'{name}: foreign student in {part}')
    with pymupdf.open(pdf) as p:
        total_pages+=len(p)
        for page in p:
            text=page.get_text()
            glyphs+=text.count('\u2713')
            if '\ufffd' in text: issues.append(f'{name}: replacement character page {page.number+1}')
            if not text.strip(): issues.append(f'{name}: blank page')
            for w in page.get_text('words'):
                x0,y0,x1,y1=w[:4]
                if x0 < -1 or y0 < -1 or x1>page.rect.width+1 or y1>page.rect.height+1: outside+=1
summary={'documents':len(m['success']),'checklist_rows':checklist,'total_pages':total_pages,'pdf_checkmark_glyphs':glyphs,'outside_page_words':outside,'issues':issues}
(qa/'content_audit.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
assert not issues and not outside and checklist==1125 and glyphs==1100
