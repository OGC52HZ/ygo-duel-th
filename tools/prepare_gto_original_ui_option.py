#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private QA option: credit-exact stock UI or independently drawn geometry only.
Never publishes source archive, user card data, media, or a signed APK.
"""
import argparse, collections, hashlib, io, json, pathlib, re, zipfile
from PIL import Image,ImageDraw,ImageFont
from copy import copy

P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(("blob %d\0"%len(b)).encode()+b).hexdigest()
def image_path(n):
    return n.lower().endswith((".png",".jpg",".jpeg",".bmp")) and ("/textures/" in n or "/skin/" in n)
def palette(n):
    k=n.lower()
    if "solar" in k:return ((32,22,16),(77,48,26),(226,165,73),(252,225,170))
    if "neon" in k:return ((12,23,41),(22,47,77),(48,219,214),(201,250,244))
    if "purple" in k or "indigo" in k:return ((32,24,50),(62,44,84),(167,139,234),(230,219,251))
    return ((17,31,34),(33,61,63),(91,174,154),(221,232,216))
def encode(img,n):
    buf=io.BytesIO()
    if n.lower().endswith((".jpg",".jpeg")):img.convert("RGB").save(buf,format="JPEG",quality=90,subsampling=0,optimize=False)
    elif n.lower().endswith(".bmp"):img.convert("RGB").save(buf,format="BMP")
    else:img.save(buf,format="PNG",compress_level=6)
    return buf.getvalue()
def dimensions(n,b):
    try:
        im=Image.open(io.BytesIO(b));im.load();return im.size
    except Exception:
        if n=="assets/defaults/skin/Purple - Obsessed/TabControl.png":return (128,128)
        if n=="assets/defaults/skin/Purple - Obsessed/sunkenpane.png":return (128,60)
        raise
def panel(size,pal,kind):
    w,h=size;base,mid,acc,txt=pal
    tag=kind.lower()
    disabled="disabled" in tag;pressed="pressed" in tag
    if disabled:base,mid,acc=(34,37,42),(60,65,70),(94,102,110)
    if pressed:base,mid=mid,base
    ramp=Image.new("RGB",(1,h));ramp.putdata([tuple(round(base[c]+(mid[c]-base[c])*i/max(1,h-1)) for c in range(3)) for i in range(h)])
    im=ramp.resize(size).convert("RGBA");d=ImageDraw.Draw(im)
    border=max(1,min(w,h)//24)
    d.rectangle((0,0,w-1,h-1),outline=acc+(255,),width=border)
    if min(w,h)>10:d.line((border,border,w-border-1,border),fill=txt+(160,),width=max(1,border//2))
    return im
def surface(size,pal,name,logo):
    w,h=size;base,mid,acc,txt=pal
    ramp=Image.new("RGB",(1,h));ramp.putdata([tuple(round(base[c]+(mid[c]-base[c])*i/max(1,h-1)) for c in range(3)) for i in range(h)])
    im=ramp.resize(size).convert("RGBA");d=ImageDraw.Draw(im)
    step=max(24,min(w,h)//9);accent=tuple((base[i]*3+acc[i])//4 for i in range(3))
    for x in range(-h,w+h,step):
        d.line((x,0,x+h,h),fill=accent+(255,),width=max(1,step//32))
    gap=max(5,min(w,h)//30)
    d.rounded_rectangle((gap,gap,w-gap-1,h-gap-1),radius=max(3,gap),outline=acc+(255,),width=max(1,gap//5))
    if name.startswith("cover") or name=="unknown.jpg":
        sz=int(min(w,h)*.56);mark=logo.resize((sz,sz),Image.Resampling.LANCZOS)
        im.alpha_composite(mark,((w-sz)//2,(h-sz)//2))
    else:
        # Keep broad quiet central region behind original GUI elements.
        radius=max(10,min(w,h)//4)
        d.ellipse((w//2-radius,h//2-radius,w//2+radius,h//2+radius),outline=acc+(255,),width=max(1,gap//6))
    return im
def semantic(size,pal,name):
    w,h=size;base,mid,acc,txt=pal
    if name.startswith("checkbox_"):
        im=Image.new("RGBA",size,(0,0,0,0));d=ImageDraw.Draw(im);q=max(1,w//8)
        d.rounded_rectangle((q,q,w-q-1,h-q-1),radius=q,fill=base+(255,),outline=acc+(255,),width=q)
        d.line([(w*.25,h*.52),(w*.43,h*.70),(w*.76,h*.28)],fill=txt+(255,),width=max(1,w//8),joint="curve")
        return im
    im=panel(size,pal,name);d=ImageDraw.Draw(im)
    if name in ("f1.jpg","f2.jpg","f3.jpg"):
        # Original geometric visual vocabulary; mapping independently checked:
        # f1 scissors, f2 rock, f3 paper. Never copy stock hand artwork.
        q=min(w,h);cx=w//2;cy=int(h*.43);line=max(3,q//17)
        if name=="f1.jpg":
            d.line((cx-q*.2,cy-q*.26,cx+q*.2,cy+q*.26),fill=txt,width=line)
            d.line((cx+q*.2,cy-q*.26,cx-q*.2,cy+q*.26),fill=txt,width=line)
            for off in (-1,1):d.ellipse((cx+off*q*.19-q*.075,cy+q*.21-q*.075,cx+off*q*.19+q*.075,cy+q*.21+q*.075),outline=acc,width=line)
        elif name=="f2.jpg":
            d.polygon([(cx-q*.27,cy+q*.2),(cx-q*.34,cy-q*.05),(cx-q*.12,cy-q*.3),(cx+q*.18,cy-q*.24),(cx+q*.31,cy+q*.04),(cx+q*.16,cy+q*.25)],fill=acc,outline=txt,width=line)
        else:
            d.rounded_rectangle((cx-q*.24,cy-q*.31,cx+q*.24,cy+q*.31),radius=q//16,fill=acc,outline=txt,width=line)
            for i in range(3):d.line((cx-q*.12,cy-q*.12+i*q*.12,cx+q*.13,cy-q*.12+i*q*.12),fill=base,width=2)
        label={"f1.jpg":"SCISSORS","f2.jpg":"ROCK","f3.jpg":"PAPER"}[name]
        font=ImageFont.load_default();b=d.textbbox((0,0),label,font=font);d.text(((w-(b[2]-b[0]))//2,h-22),label,fill=txt,font=font)
    elif name=="lock.png":
        im=Image.new("RGBA",size,(0,0,0,0));d=ImageDraw.Draw(im);q=min(w,h);cx=w//2;cy=h//2
        d.arc((cx-q*.23,cy-q*.40,cx+q*.23,cy+q*.08),180,360,fill=acc,width=max(2,q//13))
        for side in (-1,1):d.line((cx+side*q*.21,cy-q*.16,cx+side*q*.21,cy+q*.02),fill=acc,width=max(2,q//13))
        d.rounded_rectangle((cx-q*.31,cy-q*.05,cx+q*.31,cy+q*.37),radius=q//14,fill=base,outline=acc,width=max(2,q//25))
        d.ellipse((cx-q*.04,cy+q*.09,cx+q*.04,cy+q*.17),fill=txt)
    return im

def main():
    p=argparse.ArgumentParser()
    for k in ("base","delta","logo","credit-index","out-base","out-delta","report"):p.add_argument("--"+k,type=P,required=True)
    a=p.parse_args()
    assert "QA_ONLY" in a.out_base.name and "QA_ONLY" in a.out_delta.name
    assert not a.out_base.exists() and not a.out_delta.exists()
    assert sha(a.base.read_bytes())=="c8848bfd271d97659e50a02ea41b7c5e1cfa611cf63085daed2a953e2cbb1035"
    assert sha(a.delta.read_bytes())=="ed3a0581c8b9a59d335a2b9bde8718447cd85408626a9487452615c20bf889f1"
    assert sha(a.logo.read_bytes())=="986d9deea99b1132e9587bfa71702ebb951fd554d8f958041e2a186ff132f054"
    assert sha(a.credit_index.read_bytes())=="1a8c6cbebc3b1113a83da44ede59f3d601736a21b787cbcf31e07800a634c521"
    index=json.loads(a.credit_index.read_text());assert len(index)==35
    known={x["blob"]:x for x in index};stock={}
    with zipfile.ZipFile(a.logo) as l:logo=Image.open(io.BytesIO(l.read("GTO_DUEL_App_Icon.png"))).convert("RGBA")
    groups=collections.Counter();records=[];cache={}
    with zipfile.ZipFile(a.base) as zi:
        assert zi.testzip() is None
        names=zi.namelist();assert len(names)==len(set(names))
        for x in index:
            b=zi.read("assets/defaults/textures/"+x["name"]);assert blob(b)==x["blob"];stock[x["name"]]=b
        replacements={}
        for n in names:
            if not image_path(n):continue
            old=zi.read(n);name=P(n).name
            if blob(old) in known:kind="exact_credited_retained";new=old
            elif name in stock and (name.startswith("field") or not name.startswith(("bg","cover"))):
                kind="exact_credited_stock_fallback";new=stock[name]
            else:
                kind="original_geometry"
                size=dimensions(n,old);pal=palette(n);key=(name,size,pal)
                if key in cache:new=cache[key]
                else:
                    if name=="AppIcon.png":im=logo.resize(size,Image.Resampling.LANCZOS)
                    elif name.startswith(("bg","cover")) or name=="unknown.jpg":im=surface(size,pal,name,logo)
                    elif name.startswith("checkbox_") or name in ("f1.jpg","f2.jpg","f3.jpg","lock.png","lpf3.png"):im=semantic(size,pal,name)
                    else:
                        assert "/skin/" in n,name
                        im=panel(size,pal,name)
                    new=encode(im,n);cache[key]=new
            groups[kind]+=1;records.append({"path":n,"category":kind,"sha256":sha(new)})
            if new!=old:replacements[n]=new
        assert sum(groups.values())==351
        for n in ("assets/defaults/DMGX_ASSET_NOTICES.txt","assets/update/DMGX_ASSET_NOTICES.txt"):
            replacements[n]=zi.read(n)+b"\nGTO PRIVATE QA OPTION: original geometry and individually verified credited stock fallbacks replace unverified UI textures. Historical credits above are retained; do not infer full redistribution permission.\n"
        # Correct two known legacy XML syntax errors without changing active settings.
        import xml.etree.ElementTree as ET
        for n in ("assets/defaults/skin/Indigo/skin.xml","assets/defaults/skin/Purple - Obsessed/skin.xml"):
            raw=zi.read(n)
            if "Indigo/" in n:
                fixed,count=re.subn(rb"(<!--[^\n]*?)<!--([^\n]*?)-->\s*-->",rb"\1\2-->",raw)
            else:
                fixed,count=re.subn(rb'(")([A-Za-z_:][\w:.-]*=)',rb'\1 \2',raw)
            assert count==1,n
            ET.fromstring(fixed);replacements[n]=fixed
        with zipfile.ZipFile(a.out_base,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zo:
            for member in zi.infolist():zo.writestr(copy(member),replacements.get(member.filename,zi.read(member.filename)))
        with zipfile.ZipFile(a.out_base) as zo:
            assert zo.testzip() is None and zo.namelist()==names
            for n in names:
                assert zo.read(n)==replacements.get(n,zi.read(n))
                if image_path(n):Image.open(io.BytesIO(zo.read(n))).load()
                if n.endswith("/skin.xml"):ET.fromstring(zo.read(n))
    with zipfile.ZipFile(a.delta) as zi,zipfile.ZipFile(a.out_delta,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zo:
        excluded=[n for n in zi.namelist() if n.startswith("pics/") and not n.endswith("/")]
        assert len(excluded)==4225
        excluded_set=set(excluded)
        for member in zi.infolist():
            if member.filename not in excluded_set:zo.writestr(copy(member),zi.read(member.filename))
    with zipfile.ZipFile(a.delta) as zi,zipfile.ZipFile(a.out_delta) as zo:
        assert zo.testzip() is None and set(zo.namelist())==set(zi.namelist())-set(excluded)
        assert all(zo.read(n)==zi.read(n) for n in zo.namelist())
    report={"qa_only":True,"groups":dict(groups),"total_images":351,"excluded_unverified_pics":len(excluded),
      "base_sha256":sha(a.out_base.read_bytes()),"delta_sha256":sha(a.out_delta.read_bytes()),"replaced_entries":len(replacements),
      "assets":records,"warning":"Not full redistribution clearance. Other private data, voice, audio, code obligations and runtime still require review."}
    a.report.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="assets"},indent=2))
if __name__=="__main__":main()
