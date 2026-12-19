"""Offline Wordle rules and screenshot recognition."""
from __future__ import annotations
from dataclasses import dataclass, field
from collections import Counter, defaultdict
from pathlib import Path
import json, sys, math
import cv2
import numpy as np
from PIL import Image
import asyncio, io, re

try:
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.storage.streams import InMemoryRandomAccessStream, DataWriter
    from winrt.windows.graphics.imaging import BitmapDecoder
except ImportError:
    OcrEngine = None

COLORS = {0: '#7d7d7d', 1: '#c7b967', 2: '#7fa36f', -1: '#ffffff'}
LABELS = {0: '灰', 1: '黄', 2: '绿', -1: '空'}

def resource(name):
    return Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'data' / name

def feedback(guess, answer):
    """Allocate greens first, then yellows left to right; duplicates are bounded."""
    marks = [0] * len(guess)
    remaining = Counter()
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a: marks[i] = 2
        else: remaining[a] += 1
    for i, g in enumerate(guess):
        if marks[i] != 2 and remaining[g] > 0:
            marks[i] = 1; remaining[g] -= 1
    return marks

class Solver:
    def __init__(self):
        self.words = json.loads(resource('words.json').read_text(encoding='utf-8'))
        self.custom = {}

    def import_words(self, path):
        text = Path(path).read_text(encoding='utf-8-sig')
        import re
        entries = {w.upper() for w in re.split(r'[\s,;]+', text) if w.isascii() and w.isalpha() and 5 <= len(w) <= 10}
        for w in entries: self.custom[w] = 3.0
        return len(entries)

    def solve(self, length, rows, common=False):
        pool = dict(self.words.get(str(length), [])); pool.update({w:s for w,s in self.custom.items() if len(w)==length})
        # Fast positional/count filter, followed by exact simulation for complete rows.
        fixed = {}; forbidden = defaultdict(set); minimum = Counter(); maximum = {}
        for word, marks in rows:
            present = Counter(c for c,m in zip(word,marks) if m in (1,2))
            grey = {c for c,m in zip(word,marks) if m == 0}
            for c,n in present.items(): minimum[c] = max(minimum[c],n)
            for c in grey:
                if -1 not in marks:
                    maximum[c] = min(maximum.get(c,100), present[c])
                elif c not in present:
                    # Unknown cells might hold a non-grey copy: defer their upper bound.
                    pass
            for i,(c,m) in enumerate(zip(word,marks)):
                if m == 2:
                    if i in fixed and fixed[i] != c: return []
                    fixed[i] = c
                elif m in (0,1): forbidden[i].add(c)
        found = []
        for word, score in pool.items():
            if common and score < 3.0: continue
            if any(word[i] != c for i,c in fixed.items()): continue
            if any(word[i] in cs for i,cs in forbidden.items()): continue
            counts = Counter(word)
            if any(counts[c]<n for c,n in minimum.items()): continue
            if any(counts[c]>n for c,n in maximum.items()): continue
            if not all(all(m < 0 or m == f for m,f in zip(marks,feedback(guess,word))) for guess,marks in rows): continue
            found.append((word,score))
        # Frequency is a heuristic prior, not a calibrated probability of the game's answer.
        return sorted(found,key=lambda x:(-x[1],x[0]))

@dataclass
class Tile:
    box: tuple
    letter: str = ''
    mark: int = -1
    confidence: float = 1.0
    alternatives: list = field(default_factory=list)

@dataclass
class Board:
    rows: list
    length: int
    box: tuple
    warnings: list = field(default_factory=list)

def normalize(mask):
    ys,xs = np.where(mask > 0)
    if not len(xs): return np.zeros((40,32),np.float32)
    cropped = mask[ys.min():ys.max()+1,xs.min():xs.max()+1].astype(np.float32)
    scale = min(28/cropped.shape[1],36/cropped.shape[0])
    width,height = max(1,round(cropped.shape[1]*scale)),max(1,round(cropped.shape[0]*scale))
    cropped=cv2.resize(cropped,(width,height),interpolation=cv2.INTER_AREA)
    result=np.zeros((40,32),np.float32)
    x,y=(32-width)//2,(40-height)//2
    result[y:y+height,x:x+width]=cropped
    return result

class Recognizer:
    def __init__(self):
        templates=np.load(resource('templates.npz'))
        self.shapes=templates['shapes'].astype(np.float32)
        self.letters=templates['letters']
        self.sizes=(self.shapes*self.shapes).sum(axis=(1,2))
        self.ocr_note = ''
        self.lexicon = json.loads(resource('words.json').read_text(encoding='utf-8'))

    def refine_dictionary(self, tiles):
        changed = False
        for row in tiles:
            if not all(t.letter for t in row): continue
            word=''.join(t.letter for t in row)
            pool=self.lexicon.get(str(len(row)),[])
            if any(w==word for w,s in pool): continue
            choices=[]
            for t in row:
                choices.append({c:s for c,s in t.alternatives if s>=max(.66,t.alternatives[0][1]-.065)})
            candidates=[]
            for w,freq in pool:
                if all(c in cs for c,cs in zip(w,choices)):
                    score=sum(math.log(cs[c]+1e-6) for c,cs in zip(w,choices))
                    candidates.append((score,w))
            candidates.sort(reverse=True)
            if candidates and (len(candidates)==1 or candidates[0][0]-candidates[1][0]>.06):
                for t,c in zip(row,candidates[0][1]):
                    if t.letter!=c:
                        t.letter=c; t.confidence=.74; changed=True
        if changed:
            self.ocr_note += ' 已用词库辅助校正相似字母，请核对橙色方格。'

    async def refine(self, tiles, rgb):
        if OcrEngine is None:
            self.ocr_note = 'Windows 文字识别不可用，已使用内置字形识别。请核对字母。'
            return
        engine = OcrEngine.try_create_from_language(Language('en-US'))
        if engine is None:
            self.ocr_note = '本机没有英语 OCR 语言包，已使用内置字形识别。请核对字母。'
            return
        for row in tiles:
            if not all(t.letter for t in row): continue
            strip = Image.new('RGB', (len(row)*70+40, 110), 'white')
            for j,t in enumerate(row):
                x,y,w,h = t.box
                p = max(2, round(min(w,h)*.14))
                crop = rgb[y+p:y+h-p,x+p:x+w-p]
                light = np.mean(crop,axis=2)
                # Colored Wordle cells normally use white glyphs.
                mask = (light>210).astype(np.uint8)
                if mask.mean()>.75: mask = (light<130).astype(np.uint8)
                ys,xs = np.where(mask)
                if not len(xs): continue
                glyph = Image.fromarray(255-mask[ys.min():ys.max()+1,xs.min():xs.max()+1]*255).convert('RGB')
                scale = min(48/glyph.width,62/glyph.height)
                glyph = glyph.resize((max(1,round(glyph.width*scale)),max(1,round(glyph.height*scale))),Image.Resampling.NEAREST)
                strip.paste(glyph,(20+j*70+(70-glyph.width)//2,(110-glyph.height)//2))
            encoded=io.BytesIO(); strip.save(encoded,format='PNG')
            stream=InMemoryRandomAccessStream()
            writer=DataWriter(stream)
            writer.write_bytes(encoded.getvalue())
            await writer.store_async(); await writer.flush_async()
            writer.detach_stream(); stream.seek(0)
            decoder=await BitmapDecoder.create_async(stream)
            bitmap=await decoder.get_software_bitmap_async()
            result=await engine.recognize_async(bitmap)
            word=re.sub('[^A-Z]','',result.text.upper())
            bitmap.close(); stream.close()
            if len(word)!=len(row): continue
            for t,c in zip(row,word):
                similarities=dict(t.alternatives)
                # Accept only OCR letters supported by the independent glyph matcher.
                if c==t.letter: t.confidence=max(t.confidence,.92)
                elif c in similarities and similarities[c]>=t.confidence-.10:
                    t.letter=c; t.confidence=max(similarities[c],.83)

    def glyph(self, crop):
        h,w=crop.shape[:2]; pad=max(2,round(min(h,w)*.14))
        inside=crop[pad:h-pad,pad:w-pad,:3]
        pixels=inside.reshape(-1,3)
        quant=(pixels//12).astype(np.int32)
        keys=quant[:,0]*484+quant[:,1]*22+quant[:,2]
        values,counts=np.unique(keys,return_counts=True)
        key=values[counts.argmax()]
        bg=np.median(pixels[keys==key],axis=0)
        lum=np.mean(inside,axis=2)
        if np.mean(bg)>215: mask=(lum<150).astype(np.uint8)
        else:
            diff=np.linalg.norm(inside.astype(float)-bg,axis=2)
            mask=((lum>190)&(diff>45)).astype(np.uint8)
            # Dark lettering used by some custom themes.
            if mask.sum()<3: mask=((lum<95)&(diff>50)).astype(np.uint8)
        if mask.sum()<3: return '',-1,1.0,[]
        # Remove isolated compression noise without destroying serif details.
        n,labels,stats,_=cv2.connectedComponentsWithStats(mask,8)
        if n>1:
            keep=[i for i in range(1,n) if stats[i,cv2.CC_STAT_AREA]>=max(2,mask.sum()*.025)]
            mask=np.isin(labels,keep).astype(np.uint8)
        shape=normalize(mask)
        dot=(self.shapes*shape).sum(axis=(1,2))
        dice=2*dot/(self.sizes+(shape*shape).sum()+1e-6)
        best={}
        for i,s in enumerate(dice):
            c=str(self.letters[i]); best[c]=max(best.get(c,0),float(s))
        choices=sorted(best.items(),key=lambda x:-x[1])
        r,g,b=bg
        if np.mean(bg)>215 and max(bg)-min(bg)<25: mark=-1
        elif g>r*1.07 and g>b*1.08: mark=2
        elif r>b*1.18 and g>b*1.12 and abs(r-g)<max(75,r*.38): mark=1
        elif max(bg)-min(bg)<60: mark=0
        else: mark=-1
        confidence=choices[0][1]
        return choices[0][0],mark,confidence,choices[:3]

    def read(self, image, length=None):
        image=image.convert('RGB')
        if image.width>3000 or image.height>3000:
            image.thumbnail((3000,3000),Image.Resampling.LANCZOS)
        rgb=np.asarray(image)
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        edge=cv2.Canny(gray,30,95)
        contours,_=cv2.findContours(edge,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        boxes=[]
        for c in contours:
            x,y,w,h=cv2.boundingRect(c)
            if min(w,h)<14 or max(w,h)>450 or not .76<w/h<1.30: continue
            if cv2.contourArea(c)<w*h*.69: continue
            poly=cv2.approxPolyDP(c,.035*cv2.arcLength(c,True),True)
            if len(poly)>8: continue
            boxes.append((x,y,w,h))
        # Collapse inner/outer borders and nearly identical contour boxes.
        clean=[]
        for box in sorted(boxes,key=lambda b:-b[2]*b[3]):
            x,y,w,h=box
            if any(abs(x+w/2-(a+c/2))<w*.14 and abs(y+h/2-(b+d/2))<h*.14 and .72<c/w<1.4 for a,b,c,d in clean): continue
            clean.append(box)
        if len(clean)<5: raise ValueError('没有找到完整棋盘。请裁剪到棋盘区域，保留每个方格的边框。')
        # Width/height clusters keep square icons and other page furniture separate.
        clusters=[]
        for box in sorted(clean,key=lambda b:b[2]):
            for group in clusters:
                med=np.median([b[2] for b in group]); mh=np.median([b[3] for b in group])
                if abs(box[2]-med)<med*.22 and abs(box[3]-mh)<mh*.22:
                    group.append(box); break
            else: clusters.append([box])
        possible=[]
        for cluster in clusters:
            rows=[]; med=float(np.median([b[3] for b in cluster]))
            for box in sorted(cluster,key=lambda b:b[1]+b[3]/2):
                cy=box[1]+box[3]/2
                if rows and abs(cy-np.mean([b[1]+b[3]/2 for b in rows[-1]]))<med*.35: rows[-1].append(box)
                else: rows.append([box])
            runs=[]
            for row in rows:
                parts=[[]]
                for box in sorted(row):
                    if parts[-1] and box[0]-parts[-1][-1][0]>med*2.3: parts.append([])
                    parts[-1].append(box)
                for part in parts:
                    if 5<=len(part)<=10 and (length is None or len(part)==length):
                        xs=[b[0]+b[2]/2 for b in part]; gaps=np.diff(xs)
                        if len(gaps) and gaps.std()<gaps.mean()*.16: runs.append(part)
            boards=[]
            for row in sorted(runs,key=lambda r:r[0][1]):
                for group in boards:
                    first=group[0]
                    if len(row)==len(first) and abs(row[0][0]-first[0][0])<med*.3 and abs(row[-1][0]-first[-1][0])<med*.3 and row[0][1]-group[-1][0][1]<med*2.3:
                        group.append(row); break
                else: boards.append([row])
            for group in boards:
                tiles=[[Tile(b,*self.glyph(rgb[b[1]:b[1]+b[3],b[0]:b[0]+b[2]])) for b in row] for row in group]
                filled=sum(any(t.letter for t in row) for row in tiles)
                full=sum(all(t.letter for t in row) for row in tiles)
                if filled:
                    score=full*15+len(group)*2+sum(t.confidence for row in tiles for t in row if t.letter)/len(tiles[0])
                    possible.append((score,tiles))
        if not possible: raise ValueError('没有找到已填写的 5–10 列棋盘。可选择“手动录入”，或裁剪图片后重试。')
        tiles=max(possible,key=lambda p:p[0])[1]
        self.ocr_note = ''
        try: asyncio.run(self.refine(tiles,rgb))
        except Exception:
            self.ocr_note = 'Windows 文字识别未完成，已使用内置字形识别。请核对字母。'
        self.refine_dictionary(tiles)
        xs=[t.box[0] for row in tiles for t in row]; ys=[t.box[1] for row in tiles for t in row]
        xmax=max(t.box[0]+t.box[2] for row in tiles for t in row); ymax=max(t.box[1]+t.box[3] for row in tiles for t in row)
        warning=[]
        if self.ocr_note: warning.append(self.ocr_note)
        active=[]
        for i,row in enumerate(tiles):
            if not any(t.letter for t in row): continue
            active.append(row)
            if not all(t.letter for t in row): warning.append(f'第 {i+1} 行未填满，请补全字母或删除该行。')
            for j,t in enumerate(row):
                if t.letter and t.confidence<.76: warning.append(f'第 {i+1} 行第 {j+1} 格字母识别较弱，请核对。')
                if t.letter and t.mark<0: warning.append(f'第 {i+1} 行第 {j+1} 格颜色无法确认，请点击方格设置。')
        return Board(active,len(tiles[0]),(min(xs),min(ys),xmax,ymax),warning)
