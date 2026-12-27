#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline original native tribute summon and battle acceptance with authored records only."""
import argparse,io,pathlib,sqlite3,subprocess,tempfile,time,zipfile,re,hashlib
from copy import copy
from PIL import Image,ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
import android_gto_counter_prompt_qa as counter
import android_gto_puzzle_solve_qa as puzzle
PUZZLE=pathlib.Path(__file__).parent/"fixtures/QA_Original_Tribute.lua"
GOLD_ID=900000010

def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as tmp:
        d=pathlib.Path(tmp); prior=d/"prior.apk"; modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            dbpath=d/"cards.cdb"; dbpath.write_bytes(zi.read("assets/defaults/cards.cdb"))
            with sqlite3.connect(dbpath) as db:
                db.execute("update datas set atk=500 where id=900000008")
                db.execute("update datas set atk=700 where id=900000009")
                db.execute("update datas set level=6,atk=2600,def=1200 where id=?",(GOLD_ID,))
                db.execute("update texts set name='QA TRIBUTE SIX',desc='Authored level six normal monster.' where id=?",(GOLD_ID,))
                db.commit()
                assert db.execute("pragma integrity_check").fetchone()==("ok",)
                assert db.execute("select level,atk,def,type from datas where id=?",(GOLD_ID,)).fetchone()==(6,2600,1200,17)
                assert db.execute("select count(*) from datas").fetchone()==(180,)
            pp="puzzles/QA_Original_Tribute.lua"
            dirs=set(zi.read("assets/index.txt").decode().splitlines())
            files=set(zi.read("assets/filelist.txt").decode().splitlines())-dirs
            dirs.add("puzzles");files.add(pp)
            labels={500:"QA TRIBUTE",531:"QA TRIBUTE",1151:"SUMMON",1153:"SET",1157:"ATTACK",1701:"QA VICTORY",1702:"QA DEFEAT"}
            key="assets/defaults/config/strings.conf";lines=zi.read(key).decode().splitlines()
            for k,v in labels.items():
                prefix=f"!system {k} ";assert sum(x.startswith(prefix) for x in lines)==1
                lines=[prefix+v if x.startswith(prefix) else x for x in lines]
            config=zi.read("assets/defaults/config/system.conf")
            assert b"automonsterpos" not in config and b"randompos" not in config
            config+=b"\nautomonsterpos = 1\nrandompos = 0\n"
            new={"assets/index.txt":"".join(x+"\n" for x in sorted(dirs)).encode(),
                "assets/filelist.txt":"".join(x+"\n" for x in sorted(dirs)+sorted(files)).encode(),
                key:("\n".join(lines)+"\n").encode(),
                "assets/defaults/config/system.conf":config,
                "assets/defaults/cards.cdb":dbpath.read_bytes(),
                f"assets/defaults/pics/{GOLD_ID}.png":smoke.solid_png(177,254,(245,190,23))}
            assert all(k in zi.namelist() for k in new)
            with zipfile.ZipFile(out,"w") as zo:
                for m in zi.infolist():zo.writestr(copy(m),new.get(m.filename,zi.read(m)))
                zo.writestr("assets/defaults/"+pp,PUZZLE.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
            with zipfile.ZipFile(out) as zo:
                assert zo.testzip() is None and all(zo.read(n)==zi.read(n) for n in zi.namelist() if n not in new)
    print("PASS three synthetic normal monster records modified, one authored puzzle, private data absent; native bytes unchanged")

def rgbmask(im,box,kind):
    x0,y0,x1,y1=box
    if kind=="gold":pred=lambda r,g,b:r>210 and 120<g<225 and b<75
    elif kind=="magenta":pred=lambda r,g,b:r>200 and g<65 and b>135
    else:pred=lambda r,g,b:g>190 and r<70 and b>130
    crop=im.crop(box);m=Image.new("L",crop.size);m.putdata([255 if pred(*p) else 0 for p in crop.getdata()])
    count=m.histogram()[255];bb=m.getbbox()
    return count,None if bb is None else (x0+(bb[0]+bb[2])//2,y0+(bb[1]+bb[3])//2)

def ocr(im,box,psm=7):
    c=im.crop(box);c=c.resize((c.width*4,c.height*4));b=io.BytesIO();c.save(b,format="PNG")
    return subprocess.run(["tesseract","stdin","stdout","--psm",str(psm)],input=b.getvalue(),capture_output=True,check=True).stdout.decode("utf8","replace").strip()

def command(im,center,word):
    x,y=center;box=(max(0,x-23),max(0,y-88),min(1024,x+85),max(1,y-16))
    if word=="ATTACK":
        # The card tooltip overlaps the left side of the general command strip.
        # Actual 1024x640 frame shows the isolated native ATTACK button here.
        exact=(x-17,y-40,x+78,y-20)
        reads=[ocr(im,exact,mode).upper() for mode in (7,8,6)]
        if sum(word in re.findall(r"[A-Z]+",r) for r in reads)>=2:
            print("Observed isolated ATTACK button",exact,reads)
            return (exact[0]+exact[2])//2,(exact[1]+exact[3])//2
    try:return counter.locate_word(im,word,box)
    except AssertionError:
        # Command strip contains one or two short labels. Exact independent OCR before tap.
        text=ocr(im,box,6).upper()
        assert word in re.findall(r"[A-Z]+",text),("native command not observed",word,text,box)
        return x+25,y-51 if word=="SUMMON" else y-31

def calibrated_victory_frame(im):
    # Fixed 1024x640 authored fixture with the exact pinned native font/theme.
    # Native banner overlaps phase button; the broad general OCR missed it.
    # These exact binary glyph masks were independently checked against 3 visual
    # victory frames and the earlier verified zero-LP counter fixture.
    lp=bytes(int(r>180 and g>180 and b<100) for r,g,b in im.crop((810,8,870,32)).getdata())
    bar=sum(b>140 and g>90 and r<80 and b>g for r,g,b in im.crop((690,10,990,29)).getdata())
    banner=bytes(int(r>205 and g>205 and b>205 and max(r,g,b)-min(r,g,b)<30) for r,g,b in im.crop((518,302,805,348)).getdata())
    return (bar==0 and hashlib.sha256(lp).hexdigest()=="6dcf7fc18f84fb9227980481f571d3aa6d2ddf76d6fa37ce96c859ac7e8392aa"
            and hashlib.sha256(banner).hexdigest()=="3d496f5167711ccdd4681aa1f149fbf7c38315683f990dbec30c9179bc9d8d46")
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
    # Canonical actual hand excludes the far-right yellow deck count.
    hand=(410,495,900,610);field=(510,350,810,440);opp=(310,120,975,305)
    grave=(880,390,955,465);leftzone=(545,350,620,440);rightzone=(710,350,785,440)
    try:
        a.wait_file("files/assets_copied",seconds=90)
        end=time.monotonic()+60
        while time.monotonic()<end:
            if all(x in log() for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("Native init not observed")
        assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
        menu=snap("01-menu");r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:tap(562,367,"01-changelog-dismissed")
        tap(510,315,"02-single-list");tap(330,139,"03-puzzle-selected");tap(740,467,"04-puzzle-start")
        end=time.monotonic()+40;stable=0
        while time.monotonic()<end:
            im=snap("05-initial-tribute-field")
            h,center=rgbmask(im,hand,"gold")
            try:centers=counter.host_centers(im)
            except AssertionError:centers=[]
            m,_=rgbmask(im,field,"magenta");o,_=rgbmask(im,opp,"cyan")
            gy,_=rgbmask(im,grave,"magenta")
            ok=h>1500 and len(centers)==2 and o>300 and gy<100 and puzzle.opponent_lp(im)=="800"
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(1)
        assert stable>=2,("native tribute initial field and hand not observed",h,centers,o)
        print("Initial observed gold hand",h,center,"magenta field",m,centers)
        im=tap(*center,"06-summon-command",wait=1)
        x,y=command(im,center,"SUMMON");print("Observed SUMMON command",x,y)
        answer=tap(x,y,"07-tribute-prompt",wait=1)
        hint=ocr(answer,(495,58,825,94)).upper()
        print("Native tribute choice hint",repr(hint))
        assert "TRIBUTE" in hint or re.search(r"1\s*[-–]\s*1",hint),("Native tribute prompt not observed",hint)
        tap(*centers[0],"08-left-tribute-selected",wait=1)
        end=time.monotonic()+30;stable=0
        while time.monotonic()<end:
            im=snap("09-summoned-field")
            gh,_=rgbmask(im,hand,"gold");gf,gcenter=rgbmask(im,field,"gold")
            mf,_=rgbmask(im,field,"magenta")
            left,_=rgbmask(im,leftzone,"magenta");right,_=rgbmask(im,rightzone,"magenta");gy,_=rgbmask(im,grave,"magenta")
            ok=gf>500 and gh<200 and mf>300 and mf<m*.75 and left<100 and right>500 and gy>500 and puzzle.opponent_lp(im)=="800"
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(1)
        print("Native post-tribute field",gf,gcenter,"hand",gh,"remaining magenta",mf,"initial",m,"left/right/grave",left,right,gy)
        assert stable>=2,"Actual tribute material left field and new level-six monster not observed"
        battle=tap(665,320,"10-battle-phase")
        im=tap(*gcenter,"11-attack-command",wait=1)
        x,y=command(im,gcenter,"ATTACK")
        im=tap(x,y,"12-target",wait=1);n,ocenter=rgbmask(im,opp,"cyan")
        assert n>300 and ocenter
        a.shell("input","tap",str(ocenter[0]),str(ocenter[1]))
        frames=[]
        for k in range(24):
            frames.append((k,snap(f"13-resolution-{k:02d}")));time.sleep(.08)
        victories=[]
        for k,im in frames:
            if calibrated_victory_frame(im):
                victories.append(k);print("Native fixed-font exact victory/zero-LP mask frame",k)
            elif "QA VICTORY" in ocr(im,(390,282,955,382)).upper() and puzzle.opponent_lp(im)=="0" and puzzle.opponent_bar(im)==0:victories.append(k)
        assert any(k+1 in victories for k in victories),("Actual victory not observed",victories)
        print("PASS actual native tribute summon from hand with one of two selectable materials and battle victory; frames",victories)
    finally:
        (out/"tribute-prompt-runtime.log").write_text(log());a.debug_snapshot("tribute-prompt-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
