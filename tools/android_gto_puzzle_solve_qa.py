#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Original native Single Mode only, one authored synthetic one-turn puzzle. No external input or network."""
import argparse, hashlib, pathlib, tempfile, time, zipfile, subprocess
from copy import copy
from PIL import Image, ImageChops, ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
PUZZLE = pathlib.Path(__file__).parent / "fixtures/QA_Original_OneTurn.lua"
def prepare(base,out,native):
    # Build the same existing licensed-source QA fixture; add one authored puzzle before signing.
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"prior.apk"
        modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            names=zi.namelist(); assert len(names)==len(set(names))
            pp="puzzles/QA_Original_OneTurn.lua"
            assert "assets/defaults/"+pp not in names
            dirs=set(zi.read("assets/index.txt").decode().splitlines())
            entries=set(zi.read("assets/filelist.txt").decode().splitlines())
            files=entries-dirs
            dirs.add("puzzles"); files.add(pp)
            new={"assets/index.txt":"".join(x+"\n" for x in sorted(dirs)).encode(),
                 "assets/filelist.txt":"".join(x+"\n" for x in sorted(dirs)+sorted(files)).encode()}
            labels={"!system 1701 ":"QA VICTORY","!system 1702 ":"QA DEFEAT","!system 1157 ":"ATTACK"}
            key="assets/defaults/config/strings.conf"
            lines=zi.read(key).decode().splitlines()
            for prefix,value in labels.items():
                assert sum(x.startswith(prefix) for x in lines)==1
                lines=[prefix+value if x.startswith(prefix) else x for x in lines]
            new[key]=("\n".join(lines)+"\n").encode()
            with zipfile.ZipFile(out,"w") as zo:
                for member in zi.infolist():
                    zo.writestr(copy(member),new.get(member.filename,zi.read(member)))
                zo.writestr("assets/defaults/"+pp,PUZZLE.read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
            with zipfile.ZipFile(out) as zo:
                assert zo.testzip() is None
                for n in names:
                    if n not in new:assert zo.read(n)==zi.read(n)
                assert zo.read("assets/defaults/"+pp)==PUZZLE.read_bytes()
    print("PASS authored one-turn puzzle plus three QA text labels; all unrelated entries and native libraries unchanged")
def opponent_lp(img):
    # The native LP uses yellow glyphs on a green/blue bar. Isolate glyphs,
    # pad the ink bounding box, and constrain OCR to digits, including single 0.
    import io
    crop=img.convert("RGB").crop((810,8,870,32))
    mask=Image.new("L",crop.size)
    mask.putdata([0 if r>180 and g>180 and b<100 else 255 for r,g,b in crop.getdata()])
    bbox=ImageOps.invert(mask).getbbox()
    if not bbox:return ""
    mask=ImageOps.expand(mask.crop(bbox),border=5,fill=255)
    mask=mask.resize((mask.width*5,mask.height*5))
    b=io.BytesIO();mask.save(b,format="PNG")
    out=subprocess.run(["tesseract","stdin","stdout","--psm","10","-c","tessedit_char_whitelist=0123456789"],input=b.getvalue(),capture_output=True,check=True)
    return out.stdout.decode("utf8","replace").strip()

def opponent_bar(img):
    return sum(b>140 and g>90 and r<80 and b>g for r,g,b in img.convert("RGB").crop((690,10,990,29)).getdata())

def run(serial,apk,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and a.text("getprop","ro.build.version.sdk")=="36"
    assert a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed");a.install(apk);a.launch()
    def snap(name):
        p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        img=Image.open(p).convert("RGB");assert img.size==(1024,640);return img
    def ocr(img,box,psm=7):
        crop=img.crop(box).resize(((box[2]-box[0])*3,(box[3]-box[1])*3))
        import io
        b=io.BytesIO();crop.save(b,format="PNG")
        return subprocess.run(["tesseract","stdin","stdout","--psm",str(psm)],input=b.getvalue(),capture_output=True,check=True).stdout.decode("utf8","replace").strip()
    def log():
        return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def tap(x,y,label,prev,wait=3):
        a.shell("input","tap",str(x),str(y));time.sleep(wait);img=snap(label)
        assert sum(max(c)>16 for c in ImageChops.difference(prev,img).getdata())>1000,"Native UI transition not observed: "+label
        return img
    def magenta(img):return sum(r>200 and g<65 and b>135 for r,g,b in img.getdata())
    def cyan(img):return sum(g>190 and r<70 and b>130 for r,g,b in img.getdata())
    def lp(img):return hashlib.sha256(bytes(r>180 and g>180 and b<100 for r,g,b in img.crop((456,12,505,29)).getdata())).hexdigest()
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
        # Original Main menu BUTTON_SINGLE_MODE and single-play list.
        puzzle_list=tap(510,315,"02-native-single-list",menu)
        selection=tap(330,139,"03-native-puzzle-selected",puzzle_list)
        a.shell("input","tap","740","467")
        end=time.monotonic()+40;stable=0
        while time.monotonic()<end:
            board=snap("04-native-single-puzzle-board")
            host=magenta(board.crop((310,320,975,490)))
            opp=cyan(board.crop((310,120,975,305)))
            ready=host>300 and opp>300 and lp(board)=="5c1c75412919f3f48714ea02a5ccfcb981eb38d3d50b0989382433eaf3435086"
            stable=stable+1 if ready else 0
            if stable>=2:break
            time.sleep(1)
        print("Observed original puzzle board masks",host,opp,lp(board),"stable",stable)
        assert stable>=2,"Original Single Mode custom field setup not independently observed"
        assert a.text("pidof",smoke.PKG)
        print("PASS actual original Single Mode selected authored one-turn puzzle; host LP8000")
        time.sleep(3)
        board=snap("05-ready-main")
        opp_lp=opponent_lp(board)
        print("Initial opponent LP OCR",repr(opp_lp))
        assert opp_lp=="800" and opponent_bar(board)>100,"Opponent starting LP800 with remaining bar not observed"
        a.shell("input","tap","665","320");time.sleep(2)
        battle=snap("06-battle-phase")
        # One visible host monster, one legal attack target; menu geometry from pinned ShowMenu.
        command=tap(665,392,"07-native-attack-command",battle,wait=1)
        attack=ocr(command,(645,349,746,373))
        print("Native attack command OCR",repr(attack))
        assert "ATTACK" in attack.upper(),"Attack command not observed"
        a.shell("input","tap","690","361")
        time.sleep(1)
        targeting=snap("08-native-target")
        # Authored one-target puzzle. Select the visible opponent monster.
        assert cyan(targeting.crop((310,120,975,305)))>300,"Opponent target not visible"
        a.shell("input","tap","665","258")
        captures=[]
        for k in range(24):
            cap=snap(f"09-resolution-{k:02d}")
            captures.append((k,cap))
            time.sleep(.08)
        victories=[]
        for k,cap in captures:
            # Exact synthetic label is displayed by original native MSG_WIN for player 0 only.
            banner=ocr(cap,(390,282,955,382),psm=7)
            if "QA VICTORY" in banner.upper():
                opp_zero=opponent_lp(cap)
                if opp_zero=="0" and opponent_bar(cap)==0:victories.append(k)
                print("Victory frame",k,repr(banner),"oppLP",repr(opp_zero),"bar pixels",opponent_bar(cap))
        assert any(k+1 in victories for k in victories),"Native victory banner and zero LP not observed in two consecutive frames"
        print("PASS actual native Android Single Mode one-turn puzzle victory, opponent LP800 -> 0; frames",victories)
    finally:
        (out/"single-puzzle-runtime.log").write_text(log())
        a.debug_snapshot("single-puzzle-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.apk,a.out)
if __name__=="__main__":main()
