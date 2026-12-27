#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private QA only: independently drawn reference tiles from supplied local data.
No card illustrations, copied frames, logos, network data, or copyrighted music.
No release approval is implied. Keep the private result off public GitHub.
"""
import argparse, collections, hashlib, io, json, pathlib, re, sqlite3, zipfile
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
P=pathlib.Path
BASE_SHA="c8848bfd271d97659e50a02ea41b7c5e1cfa611cf63085daed2a953e2cbb1035"
DELTA_SHA="ed3a0581c8b9a59d335a2b9bde8718447cd85408626a9487452615c20bf889f1"
LOCALE_SHA="d6bd699c97f1d0ffe1492c2147d2652e3c68621ccfddb0f2451abc213efadfca"
def sha(b):return hashlib.sha256(b).hexdigest()
def category(t):
    for mask,label,color in (
      (0x8000000,"SKILL",(75,96,148)),(0x4000000,"LINK",(55,126,167)),
      (0x1000000,"PENDULUM",(44,132,124)),(0x800000,"XYZ",(112,100,163)),
      (0x2000,"SYNCHRO",(120,150,169)),(0x40,"FUSION",(147,83,170)),
      (0x80,"RITUAL",(62,110,196)),(0x4000,"TOKEN",(126,130,130)),
      (0x4,"TRAP",(186,82,137)),(0x2,"SPELL",(42,160,137)),
      (0x20,"EFFECT",(195,130,60)),(0x10,"NORMAL",(189,160,86)),
      (0x1,"MONSTER",(95,132,147))):
        if t&mask:return label,color
    return "REFERENCE",(119,135,152)
def wrap(d,text,f,maxw):
    # Break even a single unbroken long token, keeping all source name characters.
    lines=[];line=""
    for word in text.split():
        pending=word
        if line and d.textlength(line+" "+pending,font=f)<=maxw:
            line+=" "+pending;continue
        if line:lines.append(line);line=""
        while d.textlength(pending,font=f)>maxw:
            k=1
            while k<len(pending) and d.textlength(pending[:k+1],font=f)<=maxw:k+=1
            lines.append(pending[:k]);pending=pending[k:]
        line=pending
    if line:lines.append(line)
    return lines
def tile(code,name,record,status,fonts):
    t,atk,defense,level,attribute=record
    label,color=category(t)
    im=Image.new("RGB",(177,254),(14,23,33));d=ImageDraw.Draw(im)
    # Original bold geometric interface tile, not an imitation of a trading card frame.
    d.rectangle((0,0,176,7),fill=color)
    d.rectangle((0,247,176,253),fill=color)
    d.rounded_rectangle((9,15,167,40),radius=5,fill=(26,40,52),outline=color,width=2)
    d.text((16,20),label,font=fonts[13],fill=(233,241,246))
    d.text((160,20),("R" if status!="active" else "G"),font=fonts[13],fill=color,anchor="ra")
    digest=hashlib.sha256(str(code).encode()).digest()
    # Unique abstract modular marker; no monster or original illustration.
    x0,y0,step=48,49,13
    for j in range(30):
        x=x0+(j%6)*step;y=y0+(j//6)*step
        bit=(digest[j//8]>>(j%8))&1
        d.rounded_rectangle((x,y,x+10,y+10),radius=2,fill=color if bit else (36,51,64))
    d.line((13,121,163,121),fill=color,width=2)
    display=" ".join(str(name).split())
    assert display
    for pt in (15,14,13,12,11,10,9,8):
        ff=fonts[pt];lines=wrap(d,display,ff,153)
        line_h=pt+2
        if len(lines)*line_h<=85:break
    else:raise AssertionError(("Name does not fit",code,len(display)))
    assert "".join("".join(lines).split())=="".join(display.split())
    y=128
    for line in lines:
        d.text((88,y),line,font=ff,fill=(239,245,248),anchor="ma")
        y+=line_h
    if status!="active":
        footer="ARCHIVED" if status=="archived" else "UNSUPPORTED"
    elif t&1:
        def num(n):return str(n) if n>=0 else "?"
        if t&0x4000000:footer=f"ATK {num(atk)}  LINK {level&255}"
        elif t&0x800000:footer=f"ATK {num(atk)} DEF {num(defense)}"
        else:footer=f"ATK {num(atk)} DEF {num(defense)}"
    else:footer="REFERENCE TILE"
    d.text((88,218),footer,font=fonts[11],fill=color,anchor="ma")
    d.text((88,234),str(code),font=fonts[10],fill=(152,176,192),anchor="ma")
    # Indexed color reduces all-card offline storage cost; no lossy source artwork.
    out=io.BytesIO();im.quantize(colors=48,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE).save(out,format="PNG",compress_level=8,optimize=False)
    return out.getvalue(),label,len(lines)
def main():
    p=argparse.ArgumentParser()
    for n in ("base","delta","locale","out","report"):p.add_argument("--"+n,type=P,required=True)
    p.add_argument("--sample",type=int,default=0)
    a=p.parse_args()
    assert "QA_ONLY" in a.out.name and not a.out.exists()
    assert sha(a.base.read_bytes())==BASE_SHA and sha(a.delta.read_bytes())==DELTA_SHA and sha(a.locale.read_bytes())==LOCALE_SHA
    records={};fontbytes=None;fallbackbytes=None
    for file in (a.base,a.delta):
        with zipfile.ZipFile(file) as z:
            assert z.testzip() is None
            if file==a.base:
                fontbytes=z.read("assets/defaults/fonts/DMGX-Thai-Latin.ttf")
                fallbackbytes=z.read("assets/defaults/fonts/NotoSansJP-Regular.otf")
            for name in sorted(z.namelist()):
                if not name.endswith(".cdb"):continue
                with sqlite3.connect(":memory:") as db:
                    db.deserialize(z.read(name))
                    assert db.execute("pragma integrity_check").fetchone()==("ok",)
                    rs=list(db.execute("select id,type,atk,def,level,attribute from datas order by id"))
                    status="archived" if name.endswith("/archived_prerelease.cdb") else "unsupported" if name.endswith("/unsupported_prerelease.cdb") else "active"
                    for r in rs:
                        assert r[0] not in records
                        records[r[0]]=(r[1:],status)
    with sqlite3.connect(f"file:{a.locale.resolve()}?mode=ro",uri=True) as db:
        assert db.execute("pragma integrity_check").fetchone()==("ok",)
        names=dict(db.execute("select id,name from texts order by id"))
    assert set(records)==set(names) and len(names)==25217
    statuses=collections.Counter(status for rec,status in records.values())
    assert statuses=={"active":25156,"archived":47,"unsupported":14}
    fonts={i:ImageFont.truetype(io.BytesIO(fontbytes),i) for i in range(8,16)}
    fallback={i:ImageFont.truetype(io.BytesIO(fallbackbytes),i) for i in range(8,16)}
    primary_cmap=set(TTFont(io.BytesIO(fontbytes)).getBestCmap())
    fallback_cmap=set(TTFont(io.BytesIO(fallbackbytes)).getBestCmap())
    needs_fallback={i for i,n in names.items() if any(not ch.isspace() and ord(ch) not in primary_cmap for ch in n)}
    assert len(needs_fallback)==54
    assert all(all(ch.isspace() or ord(ch) in fallback_cmap for ch in names[i]) for i in needs_fallback)
    ids=sorted(names)
    if a.sample:
        assert 3<=a.sample<=60
        # Representative distinct categories plus longest names and archived/unsupported.
        picks=[];seen=set()
        for i in ids:
            label,_=category(records[i][0][0]);key=(records[i][1],label)
            if key not in seen and len(picks)<a.sample-3:seen.add(key);picks.append(i)
        picks.extend(i for i in sorted(needs_fallback)[:2] if i not in picks)
        picks.extend(i for i in sorted(ids,key=lambda x:(-len(names[x]),x)) if i not in picks)
        ids=sorted(picks[:a.sample])
    counter=collections.Counter();sum_bytes=0;max_lines=0;allhash=hashlib.sha256()
    with zipfile.ZipFile(a.out,"w",compression=zipfile.ZIP_STORED) as z:
        for i in ids:
            rec,status=records[i]
            b,kind,lines=tile(i,names[i],rec,status,fallback if i in needs_fallback else fonts)
            n=f"pics/{i}.png";info=zipfile.ZipInfo(n,date_time=(2026,12,27,0,0,0))
            z.writestr(info,b);counter[kind]+=1;max_lines=max(max_lines,lines);sum_bytes+=len(b)
            allhash.update(n.encode()+b"\0"+hashlib.sha256(b).digest())
    with zipfile.ZipFile(a.out) as z:
        assert z.testzip() is None and set(z.namelist())=={f"pics/{i}.png" for i in ids}
        for n in z.namelist():
            with Image.open(io.BytesIO(z.read(n))) as im:
                assert im.size==(177,254) and im.mode=="P";im.load()
    report={"qa_only":True,"sample":bool(a.sample),"tiles":len(ids),"status_totals_in_source":dict(statuses),"categories":dict(counter),
     "width":177,"height":254,"max_name_lines":max_lines,"png_bytes":sum_bytes,"zip_bytes":a.out.stat().st_size,"zip_sha256":sha(a.out.read_bytes()),
     "aggregate_path_bytes_hash":allhash.hexdigest(),"font_sha256":sha(fontbytes),"fallback_font_sha256":sha(fallbackbytes),"names_using_fallback":len(set(ids)&needs_fallback),"licensed_artwork_copied":False,"no_public_card_data":True,
     "warning":"Only original text reference tiles from supplied private database. Not official card illustrations, not release approval, not a playable APK."}
    a.report.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
