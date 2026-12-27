#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Original offline Single Mode; ordinary counter removal prompt using corrected Thai format."""
import argparse,csv,hashlib,io,pathlib,re,subprocess,tempfile,time,zipfile
from copy import copy
from PIL import Image,ImageChops,ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
PUZZLE=pathlib.Path(__file__).parent/"fixtures/QA_Original_Counter.lua"
PROMPT='นำเคาน์เตอร์ออก %d อัน ("%ls")'
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"prior.apk";modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            names=zi.namelist();assert len(names)==len(set(names))
            pp="puzzles/QA_Original_Counter.lua"
            assert "assets/defaults/"+pp not in names
            dirs=set(zi.read("assets/index.txt").decode().splitlines())
            files=set(zi.read("assets/filelist.txt").decode().splitlines())-dirs
            dirs.add("puzzles");files.add(pp)
            new={"assets/index.txt":"".join(x+"\n" for x in sorted(dirs)).encode(),
                "assets/filelist.txt":"".join(x+"\n" for x in sorted(dirs)+sorted(files)).encode()}
            key="assets/defaults/config/strings.conf";lines=zi.read(key).decode().splitlines()
            for i,v in {204:PROMPT,1150:"ACTIVATE",1701:"QA VICTORY",1702:"QA DEFEAT"}.items():
                pre=f"!system {i} ";assert sum(x.startswith(pre) for x in lines)==1
                lines=[pre+v if x.startswith(pre) else x for x in lines]
            assert not any(x.startswith("!counter ") for x in lines)
            lines+=["!counter 0x1 QA Counter","!counter 0x1001 QA Counter"]
            new[key]=("\n".join(lines)+"\n").encode()
            with zipfile.ZipFile(out,"w") as zo:
                for m in zi.infolist():zo.writestr(copy(m),new.get(m.filename,zi.read(m)))
                zo.writestr("assets/defaults/"+pp,PUZZLE.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
            with zipfile.ZipFile(out) as zo:
                assert zo.testzip() is None and all(zo.read(n)==zi.read(n) for n in names if n not in new)
    print("PASS one original counter-selection fixture and exact corrected generic Thai prompt; no private text/data")
def ocr(img,box,psm=7):
    crop=img.crop(box);crop=crop.resize((crop.width*4,crop.height*4));buf=io.BytesIO();crop.save(buf,format="PNG")
    r=subprocess.run(["tesseract","stdin","stdout","--psm",str(psm)],input=buf.getvalue(),capture_output=True,check=True)
    return r.stdout.decode("utf8","replace").strip()
def locate_word(img,word,box):
    x0,y0,x1,y1=box;crop=img.crop(box);crop=crop.resize((crop.width*3,crop.height*3));buf=io.BytesIO();crop.save(buf,format="PNG")
    r=subprocess.run(["tesseract","stdin","stdout","--psm","11","tsv"],input=buf.getvalue(),capture_output=True,check=True)
    matches=[]
    for row in csv.DictReader(io.StringIO(r.stdout.decode("utf8","replace")),delimiter="\t"):
        if row.get("text","").strip().upper()==word:
            matches.append((x0+(int(row["left"])+int(row["width"])//2)//3,y0+(int(row["top"])+int(row["height"])//2)//3))
    assert len(matches)==1,("unique ACTIVATE command not observed",matches)
    return matches[0]
def host_centers(img):
    # Locate the two visible authored magenta card faces, not hidden data or guessed clicks.
    x0,y0,x1,y1=(310,335,975,470);p=img.crop((x0,y0,x1,y1));cols=[]
    for x in range(p.width):
        ys=[y for y in range(p.height) if (lambda r,g,b:r>200 and g<65 and b>135)(*p.getpixel((x,y)))]
        cols.append(ys)
    spans=[];first=None
    for i,ys in enumerate(cols+[[]]):
        if len(ys)>12 and first is None:first=i
        elif len(ys)<=12 and first is not None:
            if i-first>16:spans.append((first,i))
            first=None
    assert len(spans)==2,("two visible host card faces required",spans)
    centers=[]
    for a,b in spans:
        x=(a+b-1)//2;y=cols[x];centers.append((x0+x,y0+(min(y)+max(y))//2))
    return centers
def opp_lp(img):
    crop=img.crop((810,8,870,32));m=Image.new("L",crop.size)
    m.putdata([0 if r>180 and g>180 and b<100 else 255 for r,g,b in crop.getdata()])
    bb=ImageOps.invert(m).getbbox()
    if not bb:return ""
    m=ImageOps.expand(m.crop(bb),border=5,fill=255);m=m.resize((m.width*5,m.height*5));buf=io.BytesIO();m.save(buf,format="PNG")
    r=subprocess.run(["tesseract","stdin","stdout","--psm","10","-c","tessedit_char_whitelist=0123456789"],input=buf.getvalue(),capture_output=True,check=True)
    return r.stdout.decode("utf8","replace").strip()
def opp_bar(img):return sum(b>140 and g>90 and r<80 and b>g for r,g,b in img.crop((690,10,990,29)).getdata())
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
    def hint(count,label):
        end=time.monotonic()+15;stable=0
        while time.monotonic()<end:
            im=snap(label);h=ocr(im,(495,58,825,94)).upper()
            # Thai OCR unavailable; English counter name and exact requested count are independent gates.
            ok="QA COUNTER" in h and str(count) in re.findall(r"\d+",h)
            stable=stable+1 if ok else 0
            if stable>=2:break
            time.sleep(.6)
        print("Observed native counter prompt",count,repr(h),"stable",stable)
        assert stable>=2,"Actual counter name/count prompt not observed"
    try:
        a.wait_file("files/assets_copied",seconds=90)
        stop=time.monotonic()+60
        while time.monotonic()<stop:
            if all(x in log() for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("Native init not observed")
        assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
        menu=snap("01-menu");r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:tap(562,367,"01-changelog-dismissed")
        tap(510,315,"02-single-list");tap(330,139,"03-puzzle-selected");tap(740,467,"04-puzzle-start")
        stop=time.monotonic()+40;stable=0
        while time.monotonic()<stop:
            board=snap("05-counter-board")
            try:centers=host_centers(board);valid=True
            except AssertionError:valid=False
            stable=stable+1 if valid and opp_lp(board)=="800" else 0
            if stable>=2:break
            time.sleep(1)
        assert stable>=2,"Original counter puzzle board not observed"
        print("Native two host card centers",centers)
        command=tap(*centers[0],"06-command",wait=1)
        # Actual retry frame 06 showed ACTIVATE; the large tooltip-overlapped OCR was a false negative.
        # Relative crop from the observed card center, binarize only the button's label not the tooltip.
        cx,cy=centers[0];box=(cx-2,cy-61,cx+61,cy-44)
        crop=command.crop(box).convert("L");seen=[]
        for cutoff in (70,90,115,130):
            m=ImageOps.expand(crop.point(lambda v:0 if v<cutoff else 255),border=5,fill=255)
            m=m.resize((m.width*5,m.height*5));b=io.BytesIO();m.save(b,format="PNG")
            res=subprocess.run(["tesseract","stdin","stdout","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ"],input=b.getvalue(),capture_output=True,check=True)
            seen.append(res.stdout.decode("utf8","replace").strip())
        print("Native activation button OCR",seen)
        assert seen.count("ACTIVATE")>=2,"Actual ACTIVATE not observed in tight label crop"
        x,y=(box[0]+box[2])//2,(box[1]+box[3])//2
        tap(x,y,"07-effect-choice",wait=1)
        hint(3,"08-counter-three")
        tap(*centers[0],"09-remove-one",wait=.5);hint(2,"09-counter-two")
        tap(*centers[0],"10-remove-two",wait=.5);hint(1,"10-counter-one")
        a.shell("input","tap",str(centers[1][0]),str(centers[1][1]))
        frames=[]
        for k in range(24):
            frames.append((k,snap(f"11-resolution-{k:02d}")));time.sleep(.08)
        v=[]
        for k,im in frames:
            # White victory text is drawn over a pale tooltip: isolate its bright glyphs.
            crop=im.crop((505,305,805,350));seen=[]
            for cutoff in (230,245):
                m=Image.new("L",crop.size)
                m.putdata([0 if min(px)>cutoff else 255 for px in crop.getdata()])
                m=ImageOps.expand(m,border=5,fill=255);m=m.resize((m.width*3,m.height*3))
                b=io.BytesIO();m.save(b,format="PNG")
                res=subprocess.run(["tesseract","stdin","stdout","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ "],input=b.getvalue(),capture_output=True,check=True)
                seen.append(res.stdout.decode("utf8","replace").strip())
            if seen.count("QA VICTORY")==2 and opp_lp(im)=="0" and opp_bar(im)==0:v.append(k)
        print("Exact victory OCR, LP zero, empty bar frames",v)
        assert any(k+1 in v for k in v),"Expected original native victory after three ordinary counter choices not observed"
        print("PASS actual counter prompts 3,2,1 and native victory after removing three counters; visually review Thai text")
    finally:
        (out/"counter-prompt-runtime.log").write_text(log());a.debug_snapshot("counter-prompt-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
