#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual native Test Hand on a distinct 16:9 translated emulator viewport."""
import argparse,io,pathlib,time,subprocess
from PIL import Image,ImageOps,ImageChops
import android_runtime_smoke as smoke
p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--apk",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True)
a=p.parse_args();adb=smoke.ADB(a.serial,False);a.out.mkdir(parents=True,exist_ok=True)
assert adb.text("getprop","ro.build.version.sdk")=="36" and adb.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in adb.text("getprop","ro.product.cpu.abilist")
adb.shell("settings","put","secure","immersive_mode_confirmations","confirmed");adb.install(a.apk);adb.launch()
def snap(label):
    raw=a.out/(label+"-raw.png");raw.write_bytes(adb.run("exec-out","screencap","-p").stdout)
    im=Image.open(raw).convert("RGB");assert im.size==(1920,1080),im.size
    norm=im.resize((1024,640),Image.Resampling.NEAREST);norm.save(a.out/(label+"-canonical.png"));return norm
def log():return adb.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
def tap(x,y,label,prev,wait=3):
    adb.shell("input","tap",str(round(x*1920/1024)),str(round(y*1080/640)))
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
    r,g,b=menu.getpixel((350,258))
    if b>r+40 and b>g+40:menu=tap(562,367,"01b-changelog-dismissed",menu)
    deck=tap(510,385,"02-deck-editor",menu,5)
    assert magenta(deck)>20000
    print("Native deck colored grid",magenta(deck))
    hand=tap(250,110,"03-test-hand-entry",deck,5)
    end=time.monotonic()+60;stable=0
    while time.monotonic()<end:
        hand=snap("04-test-hand-board")
        spans=hand_runs(hand);mine=lp_ocr(hand,(450,5,510,35));opp=lp_ocr(hand,(810,5,870,35))
        stable=stable+1 if len(spans)==5 and mine.count("8000")>=2 and opp.count("8000")>=2 else 0
        if stable>=2:break
        time.sleep(1)
    print("Actual 1920x1080 raw / canonical five-card spans",spans,"mine",mine,"opp",opp,"stable",stable)
    assert stable>=2,"Expected five distinct authored card faces and both LP8000 not observed"
    assert adb.text("pidof",smoke.PKG)
    print("PASS actual native Test Hand on 1920x1080 landscape translated viewport")
finally:
    (a.out/"viewport-runtime.log").write_text(log());adb.debug_snapshot("viewport-final")
