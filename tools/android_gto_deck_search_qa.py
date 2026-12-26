#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded original native deck search UI with 180 authored synthetic cards only."""
import argparse, pathlib, time, subprocess, io
from PIL import Image, ImageChops, ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern

def prepare(base,out,native):
    modern.prepare(base,out,native)

def color_mask(img, box, which):
    crop=img.crop(box)
    if which=="magenta":
        return sum(r>200 and g<65 and b>135 for r,g,b in crop.getdata())
    return sum(g>190 and r<70 and b>130 for r,g,b in crop.getdata())

def ocr(img,box):
    crop=img.crop(box);crop=crop.resize((crop.width*4,crop.height*4))
    b=io.BytesIO();crop.save(b,format="PNG")
    result=subprocess.run(["tesseract","stdin","stdout","--psm","7"],input=b.getvalue(),capture_output=True,check=True)
    return result.stdout.decode("utf8","replace").strip()

def run(serial,apk,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and a.text("getprop","ro.build.version.sdk")=="36"
    assert a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed");a.install(apk);a.launch()
    def snap(name):
        p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        img=Image.open(p).convert("RGB");assert img.size==(1024,640);return img
    def log():
        return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def tap(x,y,label,prev=None,wait=2):
        a.shell("input","tap",str(x),str(y));time.sleep(wait);img=snap(label)
        if prev is not None:
            assert sum(max(c)>16 for c in ImageChops.difference(prev,img).getdata())>1000,"Native UI transition not observed: "+label
        return img
    grid=(310,160,800,437)
    first=(807,160,856,231)
    rest=(807,232,856,630)
    def result_masks(img):
        return tuple(color_mask(img,b,c) for b in (first,rest) for c in ("magenta","cyan"))
    def search(text,label,expected):
        # Clear through the original filter UI; then use ordinary native text input only.
        tap(901,115,label+"-clear")
        tap(933,90,label+"-focus",wait=1)
        a.shell("input","text",text.replace(" ","%s"))
        a.shell("input","keyevent","KEYCODE_ENTER")
        time.sleep(1)
        img=snap(label+"-typed")
        # Native GUI search button remains the ordinary entry point, after text entry.
        a.shell("input","tap","968","115")
        end=time.monotonic()+20;stable=0
        while time.monotonic()<end:
            img=snap(label+"-results")
            vals=result_masks(img)
            right=(vals[0]>1500 and vals[1]==vals[2]==vals[3]==0) if expected=="magenta" else (vals[1]>1500 and vals[0]==vals[2]==vals[3]==0) if expected=="cyan" else vals==(0,0,0,0)
            typed=ocr(img,(870,80,1000,100)).upper()
            if right and text.upper().replace(" ","") in typed.replace(" ","") and color_mask(img,grid,"magenta")==112640:stable+=1
            else:stable=0
            if stable>=2:break
            time.sleep(1)
        print(label,"keyword",repr(typed),"result masks",vals,"stable",stable)
        assert stable>=2,"Exact synthetic search result and matching keyword not observed"
        if expected!="none":
            result_name=ocr(img,(859,164,1000,185)).upper()
            print("Native result title",repr(result_name))
            assert text.upper().replace(" ","") in result_name.replace(" ",""),"Exact synthetic result title not observed"
        return img
    try:
        a.wait_file("files/assets_copied",seconds=90)
        end=time.monotonic()+60
        while time.monotonic()<end:
            l=log()
            if all(x in l for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("Actual native initialisation not observed")
        assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
        menu=snap("01-menu")
        assert sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())>200000
        r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:menu=tap(562,367,"01b-changelog-dismissed",menu)
        editor=tap(510,385,"02-native-deck-editor",menu)
        assert color_mask(editor,grid,"magenta")==112640
        search("QA CARD 008","03-name-008","magenta")
        search("QA CARD 090","04-name-090","cyan")
        search("QA CARD 999","05-name-999","none")
        assert a.text("pidof",smoke.PKG)
        print("PASS native deck editor keyword lookup 2 present exact names, one absent, original main deck visual mask unchanged")
    finally:
        (out/"deck-search-runtime.log").write_text(log());a.debug_snapshot("deck-search-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
