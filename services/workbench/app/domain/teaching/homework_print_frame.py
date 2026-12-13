"""Read only the fixed print regions of a single-column, question-anchored PDF."""
import base64, io, json
from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw

def extract(db, account, detail):
    row=db.query_one("SELECT name,source,questions FROM homework_exam_imports WHERE school=? AND owner=? AND id=?",(*account,detail['id']))
    if not row or Path(row['name']).suffix.lower() not in ('.pdf','.docx'):return
    items=json.loads(row['questions'])
    if len(items)!=len(detail['questions']) or not items:return
    frames=[]
    with pymupdf.open(stream=row['source'],filetype='pdf') as doc:
        if len(doc)>20:return
        last=-1
        for n,p in enumerate(doc,1):
            if not 1.36<p.rect.height/p.rect.width<1.47:return
            qs=[]
            for i,item in enumerate(items):
                src=item.get('sources') or []
                if len(src)!=1:return
                if src[0]['page']!=n:continue
                x,y,_,end=src[0]['box']
                if i!=last+1 or not 0<=x<350 or not 0<=y<end<=1000 or (qs and y<=qs[-1][1]):return
                q=detail['questions'][i]
                qs.append((i,y,end,x,(q['type'],bool(q.get('optional')))))
                last=i
            if not qs:return
            pix=p.get_pixmap(matrix=pymupdf.Matrix(1588/p.rect.width,1588/p.rect.width),colorspace=pymupdf.csGRAY)
            im=Image.frombytes("L",(pix.width,pix.height),pix.samples)
            w,h=im.size
            ink=im.point(lambda v:255 if v<155 else 0)
            # Long, almost vertical strokes at the outside margins delimit the binding strips.
            stripe=ink.resize((100,1),Image.Resampling.BOX)
            peaks=[i for i in range(100) if stripe.getpixel((i,0))>18]
            l=max([i for i in peaks if i<min(t[3] for t in qs)/10-1]+[-2])+2
            r=min([i for i in peaks if i>84]+[102])-1
            l=max(0,l);r=min(100,r)
            a,b=int(l*w/100),int(r*w/100)
            rows=list(ink.crop((a,0,b,h)).resize((1,h),Image.Resampling.BOX).getdata())
            def cut(t):
                j=int(t*h/1000)
                return min(range(max(0,j-11),min(h,j+12)),key=lambda k:(rows[k],abs(k-j)))
            # Clear question bodies; only retain gaps between unlike question groups.
            out=Image.new('L',im.size,255)
            def keep(box):
                out.paste(im.crop(box),box[:2])
            if a:keep((0,0,a,h))
            if b<w:keep((b,0,w,h))
            if n==1 or qs[0][4]!=items_prev:
                keep((a,0,b,cut(qs[0][1])))
            if qs[-1][2]>835 and qs[-1][2]<970:keep((a,cut(qs[-1][2]),b,h))
            items_prev=qs[-1][4]
            regions=[];first=0
            for j,t in enumerate(qs):
                if j+1<len(qs) and t[4]==qs[j+1][4]:continue
                if j+1<len(qs) and qs[j+1][1]-t[2]>8:keep((a,cut(t[2]),b,cut(qs[j+1][1])))
                start=qs[first];x=max(l*10+6,min(v[3] for v in qs[first:j+1])+6)
                right=min(910,r*10-13)
                if t[2]-start[1]<19 or right-x<490:return
                regions.append(dict(start=start[0],count=j-first+1,x=x,y=start[1],width=right-x,height=t[2]-start[1]))
                first=j+1
            buf=io.BytesIO();out.save(buf,'PNG',optimize=False)
            frames.append(dict(png=base64.b64encode(buf.getvalue()).decode('ascii'),regions=regions))
    if last==len(items)-1 and sum(len(f["png"]) for f in frames)<6500000:return frames

