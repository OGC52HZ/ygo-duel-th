#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Original DMGX geometric launcher/branding. No source art, fonts, network or dependencies."""
import argparse, hashlib, json, math, pathlib, re, struct, tempfile, zipfile, zlib
from xml.etree import ElementTree as ET
P = pathlib.Path
DENSITIES = {"mdpi":48,"hdpi":72,"xhdpi":96,"xxhdpi":144,"xxxhdpi":192}
LAYERS = ("ic_launcher","ic_launcher_round","ic_launcher_background","ic_launcher_foreground")
NS = "{http://schemas.android.com/apk/res/android}"
# Independently drawn geometric five-by-seven letterforms, not a font asset.
LETTERS = {
 "D":("11110","10001","10001","10001","10001","10001","11110"),
 "M":("10001","11011","10101","10101","10001","10001","10001"),
 "G":("01111","10000","10000","10111","10001","10001","01110"),
 "X":("10001","10001","01010","00100","01010","10001","10001"),
}
NAVY=(13,26,41,255); TEAL=(48,225,200,255); COPPER=(245,170,91,255); LIGHT=(241,249,250,255)
CLEAR=(0,0,0,0)
AUTHORED_NOTICE = """DMGX geometric launcher and icon artwork: independently authored for DMGX DUEL V27.
The project may use, reproduce, modify and redistribute this artwork and its generator
under AGPL-3.0-or-later; no original EDOPro, Konami, Yu-Gi-Oh! or GX logo or artwork
was used as an input. This permission applies only to the new original icon.
"""
def sha(b):return hashlib.sha256(b).hexdigest()
def glyph(x,y,c,ox,oy,step):
    xx=int(math.floor((x-ox)/step));yy=int(math.floor((y-oy)/step))
    return 0<=xx<5 and 0<=yy<7 and LETTERS[c][yy][xx]=="1"
def foreground(x,y):
    # Centered in adaptive icon's safe zone with no artwork in outer 20%.
    r=abs(x-.5)+abs(y-.5)
    if .315<r<.345:return TEAL
    if .285<r<.301:return COPPER
    if r<=.303:
        if any(glyph(x,y,c,ox,oy,.021) for c,ox,oy in
            (("D",.38,.316),("M",.515,.316),("G",.38,.51),("X",.515,.51))):return LIGHT
        return (18,44,57,255)
    return CLEAR
def pixel(x,y,mode):
    if mode=="foreground":return foreground(x,y)
    # Opaque adaptive background; no restricted raster input.
    if mode=="round" and (x-.5)**2+(y-.5)**2>.475**2:return CLEAR
    if mode=="legacy" and (abs(x-.5)>.45 and abs(y-.5)>.45 and
        (abs(x-.5)-.45)**2+(abs(y-.5)-.45)**2>.05**2):return CLEAR
    u=int(13+18*(1-y));v=int(26+20*(1-y));w=int(41+20*(1-y))
    bg=(u,v,w,255)
    if mode=="background":return bg
    f=foreground(.5+(x-.5)*.83,.5+(y-.5)*.83)
    return f if f[3] else bg
def chunk(tag,b):
    return struct.pack(">I",len(b))+tag+b+struct.pack(">I",zlib.crc32(tag+b)&0xffffffff)
def png(w,h,mode):
    if not (1<=w<=2048 and 1<=h<=2048):raise ValueError("unsafe/icon dimensions")
    # Fixed 2x supersampling; alpha-aware interpolation, deterministic PNG.
    raw=bytearray()
    for j in range(h):
        raw.append(0)
        for i in range(w):
            s=[pixel((i+a)/w,(j+b)/h,mode) for a in (.25,.75) for b in (.25,.75)]
            a=sum(p[3] for p in s)
            raw.extend([round(sum(p[k]*p[3] for p in s)/a) if a else 0 for k in range(3)]+[round(a/4)])
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b"")
def dims(b):
    if len(b)<33 or b[:8]!=b"\x89PNG\r\n\x1a\n" or b[12:16]!=b"IHDR":raise ValueError("expected PNG")
    return struct.unpack(">II",b[16:24])
XML='''<?xml version="1.0" encoding="utf-8"?>
<!-- Original DMGX layers; independently authored. -->
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@mipmap/dmgx_launcher_background"/>
    <foreground android:drawable="@mipmap/dmgx_launcher_foreground"/>
</adaptive-icon>
'''
def apply(root):
    res=root/"src/main/res"
    actual={p.relative_to(res).as_posix() for p in res.glob("mipmap*/ic_launcher*") if p.is_file()}
    expected={f"mipmap-{d}/{n}.png" for d in DENSITIES for n in LAYERS}|{
        "mipmap-anydpi-v26/ic_launcher.xml","mipmap-anydpi-v26/ic_launcher_round.xml"}
    if actual!=expected:raise ValueError(f"unexpected launcher set: {sorted(actual^expected)}")
    manifest=ET.parse(root/"src/main/AndroidManifest.xml").getroot().find("application")
    if manifest.get(NS+"icon")!="@mipmap/ic_launcher" or manifest.get(NS+"roundIcon")!="@mipmap/ic_launcher_round":
        raise ValueError("unexpected manifest icon references")
    for p in res.rglob("*.xml"):
        if p.relative_to(res).as_posix() in expected:continue
        if re.search(r"@mipmap/ic_launcher_(?:background|foreground)\b",p.read_text()):
            raise ValueError(f"unexpected external adaptive layer reference: {p}")
    old_sha={n:sha((res/n).read_bytes()) for n in expected}
    generated={}; removed=[]
    for d,w in DENSITIES.items():
        for n,mode in zip(LAYERS,("legacy","round","background","foreground")):
            original=f"mipmap-{d}/{n}.png"
            if mode in ("background","foreground"):
                dest=f"mipmap-{d}/dmgx_launcher_{mode}.png"
                if (res/dest).exists():raise ValueError("new layer already exists")
                removed.append(original);size=w*9//4
            else:dest=original;size=w
            generated[dest]=png(size,size,mode)
    for n in expected:
        if n.endswith(".xml"):generated[n]=XML.encode()
    if set(old_sha.values())&{sha(b) for b in generated.values()}:raise ValueError("original launcher bytes retained")
    # Only after full validation write original generated artwork; no manifest changes.
    for n,b in generated.items():(res/n).write_bytes(b)
    for n in removed:(res/n).unlink()
    notice=root/"src/main/assets/licenses/DMGX-Original-Icon.txt"
    notice.parent.mkdir(parents=True,exist_ok=True);notice.write_text(AUTHORED_NOTICE)
    if any((res/n).exists() for n in removed):raise RuntimeError("old layer left behind")
    print(json.dumps({"old":old_sha,"new":{n:sha(b) for n,b in generated.items()},"old_layers_removed":removed},indent=2))
def private_base(inp,out):
    if inp.resolve()==out.resolve() or out.exists() or inp.suffix.lower()!=".zip" or out.suffix.lower()!=".zip":
        raise ValueError("separate private staging ZIP only")
    pattern=re.compile(r"^assets/(?:defaults|update)/(?:textures|skin/[^/]+/textures)/AppIcon\.png$",re.I)
    with zipfile.ZipFile(inp) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or "AndroidManifest.xml" in names:raise ValueError("not unique staging ZIP")
        candidates=[n for n in names if n.lower().endswith("/appicon.png")]
        if not candidates or any(not pattern.fullmatch(n) for n in candidates):raise ValueError("unexpected AppIcon paths")
        changed={}
        for n in candidates:
            b=z.read(n);w,h=dims(b);new=png(w,h,"legacy")
            if sha(b)==sha(new):raise ValueError("already original; no need to repeat")
            changed[n]=new
        if set(sha(z.read(n)) for n in candidates)&set(sha(b) for b in changed.values()):raise ValueError("retained icon bytes")
        notices={f"assets/{prefix}/DMGX-Original-Icon.txt":AUTHORED_NOTICE.encode() for prefix in ("defaults","update")}
        if set(notices)&set(names):raise ValueError("notice already present")
        for listname in ("assets/filelist.txt","assets/filelistu.txt"):
            if listname in names:
                b=z.read(listname); newline=b"\r\n" if b"\r\n" in b else b"\n"
                lines=b.splitlines()
                if b"DMGX-Original-Icon.txt" not in lines:lines.append(b"DMGX-Original-Icon.txt")
                changed[listname]=newline.join(lines)+newline
        # Preserve every other entry's uncompressed bytes, metadata and original archive comment.
        with zipfile.ZipFile(out,"w") as zz:
            zz.comment=z.comment
            for info in z.infolist():zz.writestr(info,changed.get(info.filename,z.read(info.filename)))
            for n,b in notices.items():zz.writestr(n,b,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(inp) as z,zipfile.ZipFile(out) as zz:
        if zz.testzip() is not None:raise RuntimeError("ZIP CRC failure")
        for n in z.namelist():
            if sha(zz.read(n))!=sha(changed.get(n,z.read(n))):raise RuntimeError("unexpected changed member")
        for n,b in notices.items():
            if zz.read(n)!=b:raise RuntimeError("missing icon notice")
    print(json.dumps({"changed":{n:sha(b) for n,b in changed.items()},"unchanged":len(names)-len(changed)},indent=2))
if __name__=="__main__":
    a=argparse.ArgumentParser();sub=a.add_subparsers(dest="mode",required=True)
    s=sub.add_parser("android");s.add_argument("root",type=P)
    s=sub.add_parser("private-base");s.add_argument("input",type=P);s.add_argument("output",type=P)
    x=a.parse_args()
    if x.mode=="android":apply(x.root)
    else:private_base(x.input,x.output)
