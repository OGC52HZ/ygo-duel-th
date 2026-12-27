#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bounded offline native deck edit and persistence with authored synthetic cards only."""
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
            labels={1310:"ALL",1312:"MON",1313:"SPELL",1314:"TRAP",1077:"SKILL",1327:"SEARCH",1304:"CLEAR",1302:"SAVE",1335:"SAVED"}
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
    print("PASS nine authored short filter and save labels; all other fixture bytes unchanged")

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
    def tap(x,y,label,wait=2):
        a.shell("input","tap",str(x),str(y));time.sleep(wait);return snap(label)
    grid=(310,160,800,437)
    first=(807,160,856,231)
    def count_text(img):
        return ocr(img,(653,135,800,156)).upper()
    def verify_grid(label,expected):
        stop=time.monotonic()+25;stable=0
        while time.monotonic()<stop:
            img=snap(label);cyan=color_mask(img,grid,"cyan");mag=color_mask(img,grid,"magenta")
            count=count_text(img)
            n=re.search(r"MON\s*(4[01])\b",count)
            ok=n is not None and int(n.group(1))==expected and (cyan>1800 if expected==41 else cyan==0 and mag==112640)
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(1)
        print(label,repr(count),mag,cyan,"stable",stable)
        assert stable>=2,"Exact synthetic deck count and card identity not observed"
        return img
    def enter_editor(label):
        a.wait_file("files/assets_copied",seconds=90)
        end=time.monotonic()+60
        while time.monotonic()<end:
            l=log()
            if all(x in l for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("Actual native initialisation not observed")
        assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
        menu=snap(label+"-menu")
        assert sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())>200000
        r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:menu=tap(562,367,label+"-changelog-dismissed")
        img=tap(510,385,label+"-editor")
        assert "QA40" in ocr(img,(390,43,510,68)).upper().replace(" ",""),"Unexpected selected synthetic deck"
        return img
    def search_cyan():
        tap(901,115,"02-clear");tap(933,90,"02-focus",wait=1)
        a.shell("input","text","QA%sCARD%s090");a.shell("input","keyevent","KEYCODE_ENTER");time.sleep(1)
        a.shell("input","tap","968","115")
        stop=time.monotonic()+20;stable=0
        while time.monotonic()<stop:
            img=snap("02-cyan-result")
            title=ocr(img,(859,164,1000,185)).upper().replace(" ","")
            keyword=ocr(img,(870,80,1000,100)).upper().replace(" ","")
            ok="QACARD090" in title and "QACARD090" in keyword and color_mask(img,first,"cyan")>1800 and color_mask(img,grid,"cyan")==0
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(1)
        assert stable>=2,"Synthetic candidate not observed"
    def drag(x1,y1,x2,y2,label):
        a.shell("input","swipe",str(x1),str(y1),str(x2),str(y2),"1200")
        time.sleep(2);return snap(label)
    def save(label):
        img=snap(label+"-before")
        assert "SAVE" in ocr(img,(534,44,599,68)).upper(),"Native Save button not visible"
        a.shell("input","tap","566","55")
        end=time.monotonic()+3
        observed=False
        while time.monotonic()<end:
            img=snap(label+"-popup")
            # Original transient completion popup is brief; verify it if captured, but persistence below is decisive.
            if "SAVED" in ocr(img,(300,230,724,410)).upper():observed=True;break
        print(label,"completion popup OCR",observed)
        time.sleep(2)
    def cyan_center(img):
        p=img.crop(grid);mask=Image.new("L",p.size)
        mask.putdata([255 if g>190 and r<70 and b>130 else 0 for r,g,b in p.getdata()])
        box=mask.getbbox();assert box
        x1,y1,x2,y2=box
        assert 25<=x2-x1<=55 and 40<=y2-y1<=75,(box,"One cyan card required")
        return grid[0]+(x1+x2)//2,grid[1]+(y1+y2)//2
    try:
        enter_editor("01");verify_grid("01-forty",40)
        search_cyan()
        tap(830,190,"03-result-selected",wait=1)
        drag(830,190,330,190,"03-drag-in");verify_grid("03-forty-one",41)
        save("04-save-add");(out/"first-launch.log").write_text(log())
        a.launch();enter_editor("05-reopen");added=verify_grid("05-reopened-forty-one",41)
        sx,sy=cyan_center(added)
        tap(sx,sy,"06-main-card-selected",wait=1)
        drag(sx,sy,830,190,"06-drag-out");verify_grid("06-forty-restored",40)
        save("07-save-restore");(out/"second-launch.log").write_text(log())
        a.launch();enter_editor("08-reopen");verify_grid("08-reopened-forty",40)
        assert a.text("pidof",smoke.PKG)
        print("PASS native deck editor ordinary drag add 40->41, save/relaunch, remove 41->40, save/relaunch; synthetic app only")
    finally:
        (out/"deck-edit-runtime.log").write_text(log());a.debug_snapshot("deck-edit-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
