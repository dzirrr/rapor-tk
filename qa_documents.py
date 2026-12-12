"""Render all pages of representative reports and check layout/text geometry."""
import json, sys
from pathlib import Path
import fitz
from PIL import Image,ImageOps,ImageDraw

qa=Path(sys.argv[1]); source=qa/'exports'
files=sorted(source.glob('runs/*/*.pdf'))
if not files: raise SystemExit('No PDF files found')
chosen=[files[0]]+([files[-1]] if len(files)>1 else [])
summary=[]
for i,file in enumerate(chosen):
    target=qa/('visual_'+str(i+1)); target.mkdir(exist_ok=True)
    thumbs=[]
    with fitz.open(file) as pdf:
        pages=[]
        for j,page in enumerate(pdf):
            pix=page.get_pixmap(matrix=fitz.Matrix(1.6,1.6),alpha=False)
            pic=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
            pic.save(target/f'page_{j+1:02}.png')
            thumb=ImageOps.contain(pic,(300,425))
            canvas=Image.new('RGB',(320,452),'#e0e0e0'); canvas.paste(thumb,((320-thumb.width)//2,8)); ImageDraw.Draw(canvas).text((12,432),f'Page {j+1}',fill='black'); thumbs.append(canvas)
            boxes=[fitz.Rect(x[:4]) for x in page.get_text('words')]
            outside=[list(b) for b in boxes if b.x0 < -1 or b.y0 < -1 or b.x1 > page.rect.width+1 or b.y1 > page.rect.height+1]
            pages.append({'page':j+1,'words':len(boxes),'outside':len(outside)})
    sheet=Image.new('RGB',(4*320,((len(thumbs)+3)//4)*452),'white')
    for j,t in enumerate(thumbs): sheet.paste(t,((j%4)*320,(j//4)*452))
    sheet.save(target/'montage.png')
    summary.append({'file':file.name,'pages':pages,'images':str(target)})
(qa/'visual_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False))
