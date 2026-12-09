"""Prepare a bounded, high-contrast view of photographed written work."""
from io import BytesIO
from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
import re
import unicodedata

from PIL import Image, ImageChops, ImageFilter, ImageOps


def locate_answer_box(raw, no, answer, numbers):
    """Locate legacy answer text on its original page when no saved OCR box exists."""
    return locate_answer_boxes(raw, {no:answer}, numbers).get(no)


def locate_answer_boxes(raw, answers, numbers):
    from .homework_exam_vision import _windows_words

    def compact(text):
        return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()

    if not any(answers.values()):
        return {}
    with Image.open(BytesIO(raw)) as image:
        width, height = image.size
        try:
            with TemporaryDirectory() as folder:
                lines = _windows_words(image, Path(folder), 1.5)
        except (OSError, ValueError, KeyError, TimeoutExpired):
            return {}

    numbered = re.compile(r"^(?:第(\d{1,3})题|([1-9]\d{0,2})[.、)．](?!\d))")
    blocks = {}
    ambiguous = set()
    group = None
    for line in sorted((words for words in lines if words), key=lambda words: min(w[2] for w in words)):
        text = compact("".join(w[0] for w in line))
        marker = numbered.match(text)
        if marker:
            group = int(marker[1] or marker[2])
            if group in blocks:
                ambiguous.add(group)
            if group not in numbers:
                group = None
            text = text[marker.end():]
        if group in answers:
            blocks.setdefault(group, []).append((text, line))

    found = {}
    for no, block in blocks.items():
        expected = compact(answers[no])
        if not expected or no in ambiguous:
            continue
        combined, words = "", []
        for text, line in block:
            combined += text
            words.extend(line)
            if combined == expected:
                left = max(0, min(w[1] for w in words) - 8)
                top = max(0, min(w[2] for w in words) - 8)
                right = min(width, max(w[1] + w[3] for w in words) + 8)
                bottom = min(height, max(w[2] + w[4] for w in words) + 8)
                found[no] = [round(1000*x/n) for x,n in ((left,width),(top,height),(right,width),(bottom,height))]
                break
            if not expected.startswith(combined):
                break
    return found


def _marks(mask):
    # Compact components retain handwriting but discard borders and ruled lines.
    w,h=mask.size
    padded=ImageOps.expand(mask,border=1,fill=0)
    pixels=bytearray(padded.tobytes())
    stride=w+2
    offset=0
    boxes=[]
    while (seed:=pixels.find(b"\xff",offset))!=-1:
        offset=seed+1
        todo=[seed]
        pixels[seed]=0
        left=right=seed%stride-1
        top=bottom=seed//stride-1
        area=0
        while todo:
            pos=todo.pop()
            y,x=divmod(pos,stride)
            left,right=min(left,x-1),max(right,x-1)
            top,bottom=min(top,y-1),max(bottom,y-1)
            area+=1
            for adjacent in (pos-1,pos+1,pos-stride,pos+stride,pos-stride-1,pos-stride+1,pos+stride-1,pos+stride+1):
                if pixels[adjacent]:
                    pixels[adjacent]=0
                    todo.append(adjacent)
        bw,bh=right-left+1,bottom-top+1
        if (area>=12 and min(bw,bh)>=3 and max(bw,bh)<min(w,h)*.25 and
                max(bw,bh)<min(bw,bh)*12 and w*.05<left<right<w*.97 and h*.035<top<bottom<h*.965):
            boxes.append((left,top,right+1,bottom+1))
    return boxes


def _stripes(gray):
    # Long ruled lines change the mean luminance of whole rows or columns.
    values=list(gray.resize((1,gray.height),Image.Resampling.BOX).getdata())
    edges=sorted((abs(a-b) for a,b in zip(values,values[2:])),reverse=True)
    return sum(edges[:max(5,len(edges)//16)])


def focused_page(image, *, header_only=False):
    gray=ImageOps.grayscale(image)
    gray.thumbnail((1400,1600))
    w,h=gray.size
    shade=gray.filter(ImageFilter.GaussianBlur(max(5,min(w,h)/100)))
    ink=ImageChops.subtract(shade,gray).point(lambda x:255 if x>42 else 0)
    # Exclude the photograph border but retain a guard margin around the ink.
    ix,iy=max(1,w//40),max(1,h//40)
    boxes=_marks(ink)
    pad=max(15,min(w,h)//25)
    box=(0,0,w,h)
    if boxes:
        box=(max(0,min(b[0] for b in boxes)-pad),max(0,min(b[1] for b in boxes)-pad),
             min(w,max(b[2] for b in boxes)+pad),min(h,max(b[3] for b in boxes)+pad))
    orient=gray.crop((ix,iy,w-ix,h-iy))
    vertical=_stripes(orient.transpose(Image.Transpose.TRANSPOSE))
    horizontal=_stripes(orient)
    focused=gray.crop(box)
    if w>h and boxes and (vertical>horizontal*1.25 or box[2]-box[0]>(box[3]-box[1])*1.4):
        # In a sideways ruled notebook, the first answer column usually lies
        # near one edge. Leave ambiguous pages to the vision model.
        ys=sorted((b[1]+b[3])/(2*h) for b in boxes)
        y=ys[len(ys)//2]
        if y>.53:focused=focused.transpose(Image.Transpose.ROTATE_270)
        elif y<.47:focused=focused.transpose(Image.Transpose.ROTATE_90)
    if header_only:
        focused=focused.crop((0,0,focused.width,max(1,round(focused.height*.28))))
    focused=ImageOps.autocontrast(focused,cutoff=(1,1))
    focused.thumbnail((850,1100))
    out=BytesIO()
    focused.save(out,'JPEG',quality=90)
    return out.getvalue()
