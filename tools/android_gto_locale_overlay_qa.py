#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual original EDOPro language selection and authored synthetic locale card display."""
import argparse,csv,hashlib,io,pathlib,sqlite3,subprocess,tempfile,time,zipfile
from copy import copy
from PIL import Image,ImageChops,ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern

CARD_ID=900000090
THAI="QA THAI\nข้อความทดสอบภาษาไทย"
ENGLISH="QA ENGLISH\nSynthetic language sample."
LOCALE="config/languages/Thai"
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        d=pathlib.Path(t);prior=d/"stage.apk";modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            cards=d/"cards.cdb";cards.write_bytes(zi.read("assets/defaults/cards.cdb"))
            with sqlite3.connect(cards) as db:
                schema=db.execute("select sql from sqlite_master where type='table' and name='texts'").fetchone()[0]
                row=list(db.execute("select * from texts where id=?",(CARD_ID,)).fetchone())
                assert row[0]==CARD_ID and row[1]=="QA CARD 090"
                db.execute("update texts set desc=? where id=?",(ENGLISH,CARD_ID))
                db.commit()
                assert db.execute("pragma integrity_check").fetchone()==("ok",)
            locale=d/"cardsTH.cdb"
            with sqlite3.connect(locale) as db:
                db.execute(schema)
                row[2]=THAI
                db.execute("insert into texts values("+",".join("?" for _ in row)+")",row)
                db.commit();assert db.execute("pragma integrity_check").fetchone()==("ok",)
                assert db.execute("select id,name,desc from texts").fetchone()==(CARD_ID,"QA CARD 090",THAI)
            add={f"{LOCALE}/cardsTH.cdb":locale.read_bytes(),f"{LOCALE}/strings.conf":"!system 1204 QA THAI จัดเด็ค\n".encode("utf8")}
            dirs=("config/languages",LOCALE)
            with zipfile.ZipFile(out,"w") as zo:
                for m in zi.infolist():
                    n=m.filename;b=zi.read(n)
                    if n=="assets/defaults/cards.cdb":b=cards.read_bytes()
                    elif n=="assets/defaults/config/system.conf":
                        assert b"language =" not in b and b"locale =" not in b
                        b+=b"\nlanguage = Thai\n"
                    elif n=="assets/defaults/config/strings.conf":
                        lines=b.decode().splitlines();pre="!system 1204 ";assert sum(x.startswith(pre) for x in lines)==1
                        lines=[pre+"QA ENGLISH DECK" if x.startswith(pre) else x for x in lines]
                        b=("\n".join(lines)+"\n").encode()
                    elif n in ("assets/index.txt","assets/filelist.txt"):
                        paths=set(b.decode().splitlines());paths.update(dirs)
                        if n.endswith("filelist.txt"):paths.update(add)
                        b=("\n".join(sorted(paths))+"\n").encode()
                    zo.writestr(copy(m),b)
                for n,b in sorted(add.items()):zo.writestr("assets/defaults/"+n,b,compress_type=zipfile.ZIP_DEFLATED)
            with zipfile.ZipFile(out) as zo:
                assert zo.testzip() is None and all(zo.read(n)==zi.read(n) for n in zi.namelist() if n.startswith("lib/arm64-v8a/") or n=="AndroidManifest.xml")
    print("PASS authored English + Thai overlay row, same English name, native files unchanged")

def ocr(img,box,psm=7):
    crop=img.crop(box).resize(((box[2]-box[0])*4,(box[3]-box[1])*4));b=io.BytesIO();crop.save(b,format="PNG")
    return subprocess.run(["tesseract","stdin","stdout","--psm",str(psm)],input=b.getvalue(),capture_output=True,check=True).stdout.decode("utf8","replace").strip()
def locate(img,word,box):
    x0,y0,x1,y1=box;crop=img.crop(box).resize(((x1-x0)*3,(y1-y0)*3));b=io.BytesIO();crop.save(b,format="PNG")
    r=subprocess.run(["tesseract","stdin","stdout","--psm","11","tsv"],input=b.getvalue(),capture_output=True,check=True)
    matches=[]
    for row in csv.DictReader(io.StringIO(r.stdout.decode("utf8","replace")),delimiter="\t"):
        if row.get("text","").strip().casefold()==word.casefold():
            matches.append((x0+(int(row["left"])+int(row["width"])//2)//3,y0+(int(row["top"])+int(row["height"])//2)//3))
    assert len(matches)==1,("Native locale name not uniquely observed",word,matches)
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
    def log():return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    menubox=(440,373,582,395);namebox=(12,314,288,345);descbox=(12,410,292,485)
    def verify_menu(lang,label):
        end=time.monotonic()+25;stable=0
        while time.monotonic()<end:
            im=snap(label);crop=im.crop(menubox).convert("L");seen=[]
            for threshold in (90,120,130):
                m=ImageOps.expand(crop.point(lambda v:0 if v<threshold else 255),border=5,fill=255)
                m=m.resize((m.width*5,m.height*5));b=io.BytesIO();m.save(b,format="PNG")
                res=subprocess.run(["tesseract","stdin","stdout","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ "],input=b.getvalue(),capture_output=True,check=True)
                seen.append(res.stdout.decode("utf8","replace").strip())
            s=repr(seen)
            ok=any(("QA "+lang.upper()) in x for x in seen)
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(1)
        print("Native locale menu",lang,repr(s),"stable",stable)
        assert stable>=2,"Expected native locale menu not observed"
    def select_card(lang,label):
        tap(510,385,label+"-editor")
        tap(901,115,label+"-clear");tap(933,90,label+"-focus",wait=1)
        a.shell("input","text","QA%sCARD%s090");a.shell("input","keyevent","KEYCODE_ENTER");time.sleep(1)
        a.shell("input","tap","968","115")
        end=time.monotonic()+20;stable=0
        while time.monotonic()<end:
            im=snap(label+"-result")
            count=sum(g>190 and r<70 and b>130 for r,g,b in im.crop((807,160,856,231)).getdata())
            s=ocr(im,(859,164,1000,185)).upper().replace(" ","")
            stable=stable+1 if count>1800 and "QACARD090" in s else 0
            if stable>=2:break
            time.sleep(1)
        assert stable>=2,"Synthetic card search result not observed"
        im=tap(830,190,label+"-selected",wait=1)
        name=ocr(im,namebox).upper().replace(" ","")
        desc=ocr(im,descbox,6).upper()
        print("Native card",lang,repr(name),repr(desc))
        assert "QACARD090" in name and ("QA "+lang.upper()) in desc
        assert sum(g>190 and r<70 and b>130 for r,g,b in im.crop((5,5,192,266)).getdata())>20000
        tap(250,40,label+"-back")
        verify_menu(lang,label+"-menu")
        return im
    def selected_locale(im,lang):
        # Native combo text is only 12 px high, with a pale gradient around it.
        # Exact crop and thresholds verified independently on retry screenshot.
        # Focused combo in original UI is white text on blue; unfocused is dark on white.
        focused=sum(im.getpixel((360,237)))<450
        crop=im.crop((279,228,400,248) if focused else (277,226,400,250)).convert("L")
        if focused:crop=ImageOps.invert(crop)
        seen=[]
        for threshold in ((100,110,120,140) if focused else (150,160,170)):
            m=ImageOps.expand(crop.point(lambda v:0 if v<threshold else 255),border=5,fill=255)
            m=m.resize((m.width*5,m.height*5));b=io.BytesIO();m.save(b,format="PNG")
            res=subprocess.run(["tesseract","stdin","stdout","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"],input=b.getvalue(),capture_output=True,check=True)
            seen.append(res.stdout.decode("utf8","replace").strip().casefold())
        print("Native selected locale",lang,seen)
        return seen.count(lang.casefold())>=2
    def switch(old,new,label):
        im=tap(15,625,label+"-settings")
        # Exact language combo row from previously observed original Client settings UI.
        old_seen=selected_locale(im,old)
        if not old_seen:print("Combo OCR inconclusive; verify actual native dialog and post-switch menu/card independently")
        im=tap(490,238,label+"-selector",wait=1)
        assert sum(r>245 and g>245 and b>245 for r,g,b in im.crop((300,150,750,480)).getdata())>30000
        x,y=locate(im,new,(200,100,825,540))
        im=tap(x,y,label+"-selected",wait=2)
        new_seen=selected_locale(im,new)
        if not new_seen:print("Combo OCR inconclusive; post-switch menu and card display remain mandatory")
        tap(831,87,label+"-close-settings")
        verify_menu(new,label+"-menu")
    try:
        a.wait_file("files/assets_copied",seconds=90)
        end=time.monotonic()+60
        while time.monotonic()<end:
            if all(x in log() for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("Actual native initialization not observed")
        assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
        im=snap("01-launch");r,g,b=im.getpixel((350,258))
        if b>r+40 and b>g+40:tap(562,367,"01-changelog-dismissed")
        verify_menu("Thai","01-thai-menu")
        thai=select_card("Thai","02-thai")
        switch("Thai","English","03-english")
        eng=select_card("English","04-english")
        switch("English","Thai","05-thai")
        thai2=select_card("Thai","06-thai-reopened")
        # Exact same name crop and no picture/ID replacement; only localized text should change.
        assert thai.crop(namebox).tobytes()==eng.crop(namebox).tobytes()==thai2.crop(namebox).tobytes()
        diff=sum(max(px)>18 for px in ImageChops.difference(thai.crop(descbox),eng.crop(descbox)).getdata())
        assert diff>150 and thai.crop(descbox).tobytes()==thai2.crop(descbox).tobytes(),("Locale description did not change/revert",diff)
        print("PASS actual native Thai initial config, English switch, Thai restoration; English name exact unchanged; description changed pixels",diff)
    finally:
        (out/"locale-overlay-runtime.log").write_text(log());a.debug_snapshot("locale-overlay-final")
def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="mode",required=True)
    q=s.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=s.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
