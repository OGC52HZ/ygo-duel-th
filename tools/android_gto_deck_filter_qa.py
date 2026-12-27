#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded original native deck type/ATK filter UI with 180 authored synthetic cards only."""
import argparse, pathlib, time, subprocess, io, tempfile, zipfile, csv, re
from copy import copy
from PIL import Image, ImageChops, ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern

def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"prior.apk";modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            key="assets/defaults/config/strings.conf"
            labels={1310:"ALL",1312:"MON",1313:"SPELL",1314:"TRAP",1077:"SKILL",1327:"SEARCH",1304:"CLEAR"}
            lines=zi.read(key).decode().splitlines()
            for i,v in labels.items():
                prefix=f"!system {i} "
                assert sum(x.startswith(prefix) for x in lines)==1
                lines=[prefix+v if x.startswith(prefix) else x for x in lines]
            new=("\n".join(lines)+"\n").encode()
            with zipfile.ZipFile(out,"w") as zo:
                for member in zi.infolist():
                    zo.writestr(copy(member),new if member.filename==key else zi.read(member))
            with zipfile.ZipFile(out) as zo:
                assert zo.testzip() is None and zi.namelist()==zo.namelist()
                assert all(zi.read(n)==zo.read(n) for n in zi.namelist() if n!=key)
                assert zo.read(key)==new
    print("PASS seven authored short filter labels; all other fixture bytes unchanged")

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

def locate_dropdown_label(img,word):
    # Crop only visible native combo list. Scale without changing source pixels.
    x0,y0,x1,y1=240,194,780,445
    # Android presents a centered system selection dialog, not an inline native list.
    assert sum(r>245 and g>245 and b>245 for r,g,b in img.crop((350,200,750,440)).getdata())>90000,"Centered Android selector not observed"
    crop=img.crop((x0,y0,x1,y1));crop=crop.resize((crop.width*3,crop.height*3))
    b=io.BytesIO();crop.save(b,format="PNG")
    q=subprocess.run(["tesseract","stdin","stdout","--psm","6","tsv"],input=b.getvalue(),capture_output=True,check=True)
    matches=[]
    for row in csv.DictReader(io.StringIO(q.stdout.decode("utf8","replace")),delimiter="\t"):
        if row.get("text","").strip().upper()==word:
            matches.append((x0+(int(row["left"])+int(row["width"])//2)//3,y0+(int(row["top"])+int(row["height"])//2)//3))
    assert len(matches)==1,("Native dropdown option not uniquely observed",word,matches)
    return matches[0]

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
    def verify(label,expected,category,attack=None):
        end=time.monotonic()+20;stable=0
        while time.monotonic()<end:
            img=snap(label)
            vals=result_masks(img)
            selected=ocr(img,(670,13,708,30)).upper()
            keyword=ocr(img,(870,80,1000,100)).upper().replace(" ","")
            atk=ocr(img,(871,34,949,53)).strip() if attack is not None else None
            correct=(vals==(2816,0,0,0) if expected else vals==(0,0,0,0))
            if correct and category in selected and "QACARD008" in keyword and (attack is None or "".join(re.findall(r"\d",atk))==str(attack)) and color_mask(img,grid,"magenta")==112640:stable+=1
            else:stable=0
            if stable>=2:break
            time.sleep(1)
        print(label,"type",repr(selected),"ATK",repr(atk),"result masks",vals,"stable",stable)
        assert stable>=2,"Native type/ATK filter result not observed"
        return img
    def select_type(word,label):
        img=tap(718,21,label+"-dropdown",wait=1)
        x,y=locate_dropdown_label(img,word)
        print("Observed native dropdown option",word,x,y)
        tap(x,y,label+"-selected",wait=1)
    def set_attack(value,label):
        tap(915,43,label+"-focus",wait=1)
        a.shell("input","text",str(value))
        a.shell("input","keyevent","KEYCODE_ENTER")
        time.sleep(1)
        tap(968,115,label+"-submitted",wait=1)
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
        select_type("SPELL","04-spell")
        verify("04-spell-zero",False,"SPELL")
        select_type("MON","05-monster")
        verify("05-monster-one",True,"MON")
        set_attack(1900,"06-atk-1900")
        verify("06-atk-1900-zero",False,"MON",1900)
        # Native COMBOBOX_MAINTYPE clears ATK/DEF/Level fields on every type change.
        select_type("SPELL","07-reset-spell")
        verify("07-reset-spell-zero",False,"SPELL")
        select_type("MON","07-reset-monster")
        reset=verify("07-reset-monster-one",True,"MON")
        reset_atk=ocr(reset,(871,34,949,53)).strip()
        print("Native reset ATK field",repr(reset_atk))
        assert not re.findall(r"\d",reset_atk),"Former ATK value not cleared before next controlled test"
        set_attack(2000,"08-atk-2000")
        verify("08-atk-2000-one",True,"MON",2000)
        assert a.text("pidof",smoke.PKG)
        print("PASS actual native deck filters: keyword constant, Spell excludes, Monster includes, ATK1900 excludes, ATK2000 includes; main deck unchanged")
    finally:
        (out/"deck-filter-runtime.log").write_text(log());a.debug_snapshot("deck-filter-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()

