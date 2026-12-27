#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual native theme selector with independently authored geometry, no private data."""
import argparse, csv, hashlib, io, pathlib, re, subprocess, tempfile, time, zipfile
from copy import copy
from PIL import Image
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
from prepare_gto_original_ui_option import surface, palette, encode

THEMES=("QAClassic","QANeonTech","QASolarMetal")
RGB_DIGESTS={
 "QANeonTech":"66fe0cf234b72d71571e033c75df9b14ff414944e83b1b7dedabb5cf50436757",
 "QASolarMetal":"e31ac98e3895a31dfc3558ea4cd612c65b6df3953c49ce16a9faa1969b3e8c33",
}
LABELS={1273:"SETTINGS",2088:"CLIENT",2064:"THEME",2065:"DEFAULT",2067:"LANGUAGE",2066:"RELOAD",1204:"QA DECK"}
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"stage.apk";modern.prepare(base,prior,native)
        add={}
        for theme in THEMES:
            if theme=="QAClassic":
                img=Image.new("RGB",(1920,1080),(76,158,114))
            else:
                img=surface((1920,1080),palette(theme),"bg.png",Image.new("RGBA",(1,1)))
                rgb=img.convert("RGB")
                assert hashlib.sha256(rgb.tobytes()).hexdigest()==RGB_DIGESTS[theme],"Geometry pixels differ from audited private candidate"
            content=encode(img,"bg.png")
            for tex in ("bg.png","bg_menu.png","bg_deck.png"):add[f"skin/{theme}/textures/{tex}"]=content
            add[f"skin/{theme}/skin.xml"]=b'<?xml version="1.0" encoding="UTF-8"?><Skin><Properties><Fallback skin="EGST_WINDOWS_CLASSIC"/></Properties></Skin>'
        with zipfile.ZipFile(prior) as zi,zipfile.ZipFile(out,"w") as zo:
            for m in zi.infolist():
                n=m.filename;b=zi.read(n)
                if n=="assets/defaults/config/strings.conf":
                    lines=b.decode().splitlines()
                    for i,v in LABELS.items():
                        pre=f"!system {i} ";assert sum(x.startswith(pre) for x in lines)==1
                        lines=[pre+v if x.startswith(pre) else x for x in lines]
                    b=("\n".join(lines)+"\n").encode()
                elif n=="assets/defaults/config/system.conf":
                    assert not re.search(rb"(?m)^skin\s*=",b);b+=b"skin = QAClassic\n"
                elif n in ("assets/index.txt","assets/filelist.txt"):
                    paths=b.decode().splitlines()
                    for theme in THEMES:paths.extend((f"skin/{theme}",f"skin/{theme}/textures"))
                    if n.endswith("filelist.txt"):paths.extend(add)
                    assert len(paths)==len(set(paths));b=("\n".join(sorted(paths))+"\n").encode()
                zo.writestr(copy(m),b)
            for n,b in sorted(add.items()):zo.writestr("assets/defaults/"+n,b)
        with zipfile.ZipFile(prior) as zi,zipfile.ZipFile(out) as zo:
            assert zo.testzip() is None
            assert all(zi.read(n)==zo.read(n) for n in zi.namelist() if n.startswith("lib/arm64-v8a/") or n=="AndroidManifest.xml")
            assert set(zo.namelist())-set(zi.namelist())=={"assets/defaults/"+n for n in add}
    print("PASS generated exact Neon/Solar original-geometry RGB candidates and synthetic Classic; no private assets or APK published")

def genre(img,theme):
    pix=list(img.crop((12,90,145,560)).getdata())
    if theme=="QAClassic":hit=lambda r,g,b:abs(r-76)<8 and abs(g-158)<8 and abs(b-114)<8
    elif theme=="QANeonTech":hit=lambda r,g,b:b>r+15 and b>g+5 and r<70
    else:hit=lambda r,g,b:r>g+10 and g>b+8 and b<80
    return sum(hit(*p) for p in pix)/len(pix)

def locate(img,word,box,psm="11"):
    x0,y0,x1,y1=box;crop=img.crop(box);crop=crop.resize((crop.width*3,crop.height*3))
    b=io.BytesIO();crop.save(b,format="PNG")
    t=subprocess.run(["tesseract","stdin","stdout","--psm",psm,"tsv"],input=b.getvalue(),capture_output=True,check=True)
    rows=list(csv.DictReader(io.StringIO(t.stdout.decode("utf8","replace")),delimiter="\t"))
    matches=[]
    for row in rows:
        raw=row.get("text","").strip().upper()
        if raw==word.upper():
            matches.append((x0+(int(row["left"])+int(row["width"])//2)//3,y0+(int(row["top"])+int(row["height"])//2)//3))
    assert len(matches)==1,("Exact native label not uniquely visible",word,matches)
    return matches[0]

def run(serial,apk,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","ro.build.version.sdk")=="36" and a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed");a.install(apk);a.launch()
    def snap(label):
        p=out/(label+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        im=Image.open(p).convert("RGB");assert im.size==(1024,640);return im
    def tap(x,y,label,wait=2):
        a.shell("input","tap",str(x),str(y));time.sleep(wait);return snap(label)
    def log():
        return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def verify(theme,label):
        end=time.monotonic()+25;stable=0
        while time.monotonic()<end:
            im=snap(label);f=genre(im,theme);other=[genre(im,t) for t in THEMES if t!=theme]
            ok=f>.70 and max(other)<.10
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(1)
        print(label,theme,f,other,"stable",stable)
        assert stable>=2,"Actual distinct native theme background not observed"
        return im
    def switch(current,target,label):
        # Settings may remain open across a native skin reload. Locate the actual selected name.
        im=snap(label+"-before")
        try:x,y=locate(im,current,(175,78,850,520))
        except AssertionError:
            im=tap(15,625,label+"-settings");x,y=locate(im,current,(175,78,850,520))
        print("Native selected theme",current,x,y)
        dialog=tap(x,y,label+"-dialog",wait=1)
        # Android displays its own centered white list for native combo selection.
        assert sum(r>245 and g>245 and b>245 for r,g,b in dialog.crop((330,180,690,460)).getdata())>35000,"Android theme selector not observed"
        x,y=locate(dialog,target,(200,100,825,540),"6")
        tap(x,y,label+"-selection",wait=3)
        verify(target,label+"-render")
    try:
        a.wait_file("files/assets_copied",seconds=90)
        stop=time.monotonic()+60
        while time.monotonic()<stop:
            if all(x in log() for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("Actual native initialisation not observed")
        assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
        menu=snap("01-menu");r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:tap(562,367,"01-changelog-dismissed")
        verify("QAClassic","01-classic")
        switch("QAClassic","QANeonTech","02-neon")
        switch("QANeonTech","QASolarMetal","03-solar")
        switch("QASolarMetal","QAClassic","04-classic")
        assert a.text("pidof",smoke.PKG)
        print("PASS native current-skin UI changes Classic -> Neon original geometry -> Solar original geometry -> Classic; synthetic data only")
    finally:
        (out/"theme-geometry-runtime.log").write_text(log());a.debug_snapshot("theme-geometry-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
