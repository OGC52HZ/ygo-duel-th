#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual native Test Hand at controlled 16:9 and 20:9 translated emulator viewports."""
import argparse,io,pathlib,time,subprocess,re
from PIL import Image,ImageOps,ImageChops
import android_runtime_smoke as smoke
p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--apk",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True);p.add_argument("--width",type=int,choices=(1920,2400),default=1920)
a=p.parse_args();width=a.width;dx=(width-1920)//2;scale=width/1920
left,right=0,width;content_bounds=None
adb=smoke.ADB(a.serial,False);a.out.mkdir(parents=True,exist_ok=True)
assert adb.text("getprop","ro.build.version.sdk")=="36" and adb.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in adb.text("getprop","ro.product.cpu.abilist")
adb.shell("settings","put","secure","immersive_mode_confirmations","confirmed");adb.install(a.apk);adb.launch()
def snap(label):
    raw=a.out/(label+"-raw.png");raw.write_bytes(adb.run("exec-out","screencap","-p").stdout)
    im=Image.open(raw).convert("RGB");assert im.size==(width,1080),im.size
    global left,right,content_bounds,scale
    if label=="01-menu":
        # Raw screenshot retained. Derive the actual activity surface from the authored
        # background and confirm any side letterbox with black pixels, never stretch bars.
        rows=[]
        for y in (100,200,300,800,900):
            xs=[x for x in range(width) if all(abs(v-t)<=3 for v,t in zip(im.getpixel((x,y)),(76,158,114)))]
            assert xs,("Native background absent",y)
            rows.append((min(xs),max(xs)+1))
        assert len(set(rows))==1,rows
        left,right=rows[0];assert left==width-right and right-left>=1920,(left,right)
        for y in (100,200,300,800,900):
            assert all(im.getpixel((x,y))==(0,0,0) for x in (*range(left),*range(right,width))),("Unexpected side pixels",y)
        content_bounds=(left,0,right,1080);scale=(right-left)/1920
        print("Actual activity content bounds",content_bounds,"display",im.size)
    assert content_bounds is not None
    norm=im.crop(content_bounds).resize((1024,640),Image.Resampling.NEAREST);norm.save(a.out/(label+"-canonical.png"));return norm
def log():return adb.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
def raw_frame(label):return Image.open(a.out/(label+"-raw.png")).convert("RGB")
def raw_ocr(frame,box,psm=7):
    c=frame.crop(box);c=c.resize((c.width*4,c.height*4));b=io.BytesIO();c.save(b,format="PNG")
    return subprocess.run(["tesseract","stdin","stdout","--psm",str(psm)],input=b.getvalue(),capture_output=True,check=True).stdout.decode("utf8","replace").strip().upper()
def tap(x,y,label,prev,wait=3):
    adb.shell("input","tap",str(x),str(y))
    time.sleep(wait);im=snap(label)
    assert sum(max(c)>16 for c in ImageChops.difference(prev,im).getdata())>1000,("Native UI transition not observed",label)
    return im
def is_magenta(p):return p[0]>200 and p[1]<65 and p[2]>135
def magenta(im):return sum(is_magenta(p) for p in im.getdata())
def hand_runs(im):
    c=im.crop((410,490,900,620));counts=[sum(is_magenta(c.getpixel((x,y))) for y in range(c.height)) for x in range(c.width)]
    spans=[];start=None
    for i,n in enumerate(counts+[0]):
        if n>30 and start is None:start=i
        elif n<=30 and start is not None:
            if i-start>25:spans.append((start+410,i+410))
            start=None
    return spans
def lp_ocr(im,box):
    c=im.crop(box);m=Image.new("L",c.size)
    m.putdata([0 if r>180 and g>180 and b<100 else 255 for r,g,b in c.getdata()])
    bb=ImageOps.invert(m).getbbox()
    if bb is None:return []
    m=ImageOps.expand(m.crop(bb),border=5,fill=255)
    reads=[]
    for scale in (4,5,7):
        z=m.resize((m.width*scale,m.height*scale));b=io.BytesIO();z.save(b,format="PNG")
        r=subprocess.run(["tesseract","stdin","stdout","--psm","8","-c","tessedit_char_whitelist=0123456789"],input=b.getvalue(),capture_output=True,check=True)
        reads.append(r.stdout.decode("utf8","replace").strip())
    return reads
try:
    adb.wait_file("files/assets_copied",seconds=90)
    end=time.monotonic()+60
    while time.monotonic()<end:
        if all(mark in log() for mark in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
        time.sleep(1)
    else:raise AssertionError("Actual native initialization absent")
    assert adb.native_launch_observed();time.sleep(8);adb.dismiss_immersive_intro()
    menu=snap("01-menu")
    assert sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())>200000
    raw=raw_frame("01-menu")
    # ResizeWin centers the fixed-size dialog, not a stretched canonical box.
    query=raw_ocr(raw,(785+dx,518,1010+dx,550))
    print("Raw changelog text",query)
    if "CHANGELOG" in query:
        no=raw_ocr(raw,(986+dx,576,1033+dx,600));assert "NO" in no,no
        menu=tap(1010+dx,587,"01b-changelog-dismissed",menu)
        raw=raw_frame("01b-changelog-dismissed")
    deck_box=(922+dx,598,989+dx,618)
    deck_label=[raw_ocr(raw,deck_box,m) for m in (7,8)];print("Raw deck label",deck_box,deck_label)
    assert all(re.sub(r"\s+","",x)=="QADECK" for x in deck_label),deck_label
    deck=tap(955+dx,607,"02-deck-editor",menu,5)
    assert magenta(deck)>20000
    print("Native deck colored grid",magenta(deck))
    rawdeck=raw_frame("02-deck-editor")
    # Actual 1920x1080 native frame: button (384,151)-(553,219);
    # the wide blank gradient defeats OCR. Isolate only the observed label.
    predicted=left+round(468*scale);center=None
    # Native controls can be fixed-pixel or proportional. Search only this local
    # neighborhood and click exclusively after two exact label recognitions.
    for delta in (0,-10,10,-20,20,-30,30,-40,40,-50,50,-60,60,-70,70,-80,80):
        candidate=predicted+delta;label_box=(candidate-51,175,candidate+53,194)
        reads=[raw_ocr(rawdeck,label_box,mode) for mode in (7,8)]
        print("Observed raw Test Hand label",label_box,reads)
        if all(re.sub(r"\s+","",r)=="QASTRING1297" for r in reads):
            center=candidate;break
    assert center is not None,"Native Test Hand label not observed"
    hand=tap(center,185,"03-test-hand-entry",deck,5)
    end=time.monotonic()+60;stable=0
    while time.monotonic()<end:
        hand=snap("04-test-hand-board")
        spans=hand_runs(hand);rawhand=raw_frame("04-test-hand-board");mine=lp_ocr(rawhand,(left+round(844*scale),8,left+round(957*scale),60));opp=lp_ocr(rawhand,(left+round(1518*scale),8,left+round(1632*scale),60))
        stable=stable+1 if len(spans)==5 and mine.count("8000")>=2 and opp.count("8000")>=2 else 0
        if stable>=2:break
        time.sleep(1)
    print(f"Actual {width}x1080 raw / canonical five-card spans",spans,"mine",mine,"opp",opp,"stable",stable)
    assert stable>=2,"Expected five distinct authored card faces and both LP8000 not observed"
    assert adb.text("pidof",smoke.PKG)
    print(f"PASS actual native Test Hand on {width}x1080 landscape translated display; content {content_bounds}")
finally:
    (a.out/"viewport-runtime.log").write_text(log());adb.debug_snapshot("viewport-final")
