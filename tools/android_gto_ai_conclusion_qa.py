#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Original native local AI duel conclusion with authored normal-card data; no remote multiplayer."""
import argparse, hashlib, pathlib, tempfile, time, zipfile, subprocess, io
from copy import copy
from PIL import Image,ImageChops,ImageOps
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"prior.apk";modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            key="assets/defaults/config/system.conf";conf=zi.read(key)
            assert conf.count(b"startLP = 8000")==1
            conf=conf.replace(b"startLP = 8000",b"startLP = 2500")
            labels="assets/defaults/config/strings.conf";lines=zi.read(labels).decode().splitlines()
            for prefix,value in (("!system 1701 ","QA VICTORY"),("!system 1702 ","QA DEFEAT")):
                assert sum(x.startswith(prefix) for x in lines)==1
                lines=[prefix+value if x.startswith(prefix) else x for x in lines]
            edits={key:conf,labels:("\n".join(lines)+"\n").encode()}
            with zipfile.ZipFile(out,"w") as zo:
                for m in zi.infolist():zo.writestr(copy(m),edits.get(m.filename,zi.read(m)))
            with zipfile.ZipFile(out) as zo:
                assert zo.testzip() is None and zi.namelist()==zo.namelist()
                assert all(zi.read(n)==zo.read(n) for n in zi.namelist() if n not in edits)
    print("PASS bounded local-AI custom LP2500 fixture and two outcome QA labels; original application defaults unchanged")
def yellow_lp(img,box):
    crop=img.crop(box);mask=Image.new("L",crop.size)
    mask.putdata([0 if r>180 and g>180 and b<100 else 255 for r,g,b in crop.getdata()])
    bb=ImageOps.invert(mask).getbbox()
    if not bb:return ""
    mask=ImageOps.expand(mask.crop(bb),border=10 if bb[2]-bb[0]>15 else 5,fill=255);mask=mask.resize((mask.width*5,mask.height*5))
    stream=io.BytesIO();mask.save(stream,format="PNG")
    r=subprocess.run(["tesseract","stdin","stdout","--psm","10","-c","tessedit_char_whitelist=0123456789"],input=stream.getvalue(),capture_output=True,check=True)
    return r.stdout.decode("utf8","replace").strip()
def host_lp(img):return yellow_lp(img,(450,8,510,32))
def opponent_lp(img):return yellow_lp(img,(810,8,870,32))
def host_bar(img):return sum(b>140 and g>90 and r<80 and b>g for r,g,b in img.crop((330,10,627,29)).getdata())
def defeat_banner(img):
    # Isolate actual large white glyphs from adjacent reason panel.
    crop=img.crop((520,302,800,349))
    mask=Image.new("L",crop.size)
    mask.putdata([0 if min(r,g,b)>215 and max(r,g,b)-min(r,g,b)<30 else 255 for r,g,b in crop.getdata()])
    bb=ImageOps.invert(mask).getbbox()
    if not bb:return ""
    mask=ImageOps.expand(mask.crop(bb),border=12,fill=255);mask=mask.resize((mask.width*3,mask.height*3))
    buf=io.BytesIO();mask.save(buf,format="PNG")
    r=subprocess.run(["tesseract","stdin","stdout","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ "],input=buf.getvalue(),capture_output=True,check=True)
    return r.stdout.decode("utf8","replace").strip()
def banner_pixels(img):
    return sum(min(r,g,b)>215 and max(r,g,b)-min(r,g,b)<30 for r,g,b in img.crop((520,302,800,349)).getdata())
def run(serial,api,page,apk,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and int(a.text("getprop","ro.build.version.sdk"))==api
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert a.text("getconf","PAGE_SIZE")==str(page)
    abi=a.text("getprop","ro.product.cpu.abilist")
    if "arm64-v8a" not in abi:raise AssertionError("AVD_UNSUPPORTED_ARM64_TRANSLATION "+abi)
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    a.install(apk);a.launch()
    def log():
        return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def snap(name):
        p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        img=Image.open(p).convert("RGB")
        assert img.size==(1024,640),f"Expected exact pinned canonical native viewport, got {img.size}"
        return img
    def wait_log(marker,seconds=25,count=1):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            l=log()
            if l.count(marker)>=count:return l
            time.sleep(1)
        raise AssertionError("Expected runtime marker missing: "+marker)
    def tap(x,y,label,prev,wait=2,minimum=1000):
        # Coordinates are exact centers from pinned gframe/game.cpp canonical 1024x640
        # layout, no OCR and no guessed clicks after a failed observed transition.
        a.shell("input","tap",str(x),str(y));time.sleep(wait)
        cur=snap(label)
        diff=ImageChops.difference(prev,cur)
        assert diff.getbbox() is not None and sum(max(c)>16 for c in diff.getdata())>minimum, "No substantial actual screen change: "+label
        print("Observed screen transition",label, x,y)
        return cur
    try:
        a.wait_file("files/assets_copied",seconds=90)
        wait_log("AOT_LIBRARY_LOAD_OK page="+str(page),30)
        wait_log("AOT_INIT_OK",30)
        wait_log("AOT_DB_OK count=180",30)
        assert a.native_launch_observed()
        time.sleep(8);a.dismiss_immersive_intro()
        menu=snap("01-menu")
        assert a.text("pidof",smoke.PKG)
        # Exact authored green background was visually measured RGB(76,158,114)
        # on both real prior rendered native menus. A black ANR system modal
        # (observed on later 4K run) cannot satisfy this gate.
        green=sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())
        assert green>200000,"Original rendered native menu missing (possible Android ANR)"
        try:
            nodes=a.dump_ui()
            assert not any("isn't responding" in n.get("text","").lower() or "is not responding" in n.get("text","").lower() for n in nodes.iter("node")),"Android ANR dialog"
        except RuntimeError:pass
        print("PASS actual integrated original MainActivity AssetCopy, AOT init+DB180, native Activity and rendered 1024x640 menu")
        # First-run native changelog query was visually observed in exact prior
        # synthetic screenshot: source string1451, title560, centered 350x140,
        # option No centered at (562,367). Only dismiss when the measured
        # blue title-bar signature is present, then assert changed rendering.
        r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:
            menu=tap(562,367,"01b-changelog-dismissed",menu)
            r,g,b=menu.getpixel((350,258))
            assert not (b>r+40 and b>g+40),"Observed changelog did not dismiss"
        # Pinned native main-menu labels, coordinates relative to canonical layout.
        lan=tap(510,280,"02-lan",menu)
        host=tap(735,137,"03-create",lan)
        # Windowed tab control origin 320,100; first tab host-confirm x=315,y=377.
        room=tap(635,505,"04-host-room",host)
        bot=tap(490,162,"05-ai-panel",room)
        # Add Bot is asynchronous: exact observed button center, one tap only.
        # Prior real log showed dispatch, so require actual empty seat -> occupied
        # ROI transition independently instead of arbitrary whole-screen diff.
        a.shell("input","tap","855","392")
        wait_log("AOT_RUN_DISPATCH_OK",25)
        seat=(310,221,510,240)
        before=bot.crop(seat)
        joined=False
        for attempt in range(15):
            time.sleep(2);added=snap("06-add-bot")
            changed=sum(max(c)>16 for c in ImageChops.difference(before,added.crop(seat)).getdata())
            if changed>120:joined=True;break
        assert joined,"No actual rendered second-seat transition after local AI dispatch"
        print("PASS observed original native AI seat filled",changed)
        ready=tap(490,312,"07-ready",added,minimum=100)
        rps=tap(555,412,"08-rps",ready)
        # Source GenericDuel::HandResult: 3 beats 2. Actual native prior
        # parameters Hand=2 for checked QA BOT ROCK.
        l=log();assert '"Hand":"2"' in l,"Unexpected actual bot RPS hand configuration"
        first_second=tap(767,527,"09-rps-choice",rps,wait=5)
        duel=tap(665,312,"10-duel",first_second,wait=5)
        # No test-only managed Debug flag, stdout pipe or TCP warmup.
        # Independent visual signatures are from the two actual, visually
        # inspected API36 4KiB and 16KiB green diagnostic runs. Exact same
        # masks on both; no OCR and no copying prior images into the APK.
        def mask(img,region,predicate):
            return hashlib.sha256(bytes(predicate(*c) for c in img.crop(region).getdata())).hexdigest()
        def lp(img):
            return mask(img,(456,12,505,29),lambda r,g,b:r>180 and g>180 and b<100)
        def turn(img):
            return mask(img,(640,15,680,61),lambda r,g,b:r<65 and g>125 and b>130 and b>r+50)
        lp8000="5c1c75412919f3f48714ea02a5ccfcb981eb38d3d50b0989382433eaf3435086"
        lp5500="5631f4038a5ea87f1b393a15610e581726662317c44a01e9bda97a3d7a89bd4a"
        turn2="faf076a52017d2f9de69289b76c0ffebdfaca40792ab0821fd45b61e01e28999"
        turn4="a2dd494f17d8df8004470f3cdebef687ff26ac450d885ad09a1f64d32a68099a"
        def field(img,region):
            return sum(g>190 and r<70 and b>130 for r,g,b in img.crop(region).getdata())
        def hosthand(img):
            return sum(r>200 and g<65 and b>135 for r,g,b in img.crop((410,495,900,610)).getdata())
        def ep_pixels(img):
            return sum(max(c)-min(c)<10 and 40<sum(c)/3<240 for c in img.crop((803,313,847,327)).getdata())
        end=time.monotonic()+60;stable=0
        while time.monotonic()<end:
            board=snap("11-turn2-custom-lp2500")
            f1=field(board,(620,220,715,295));f2=field(board,(706,220,775,295))
            hand=hosthand(board);ep=ep_pixels(board)
            ep_hash=hashlib.sha256(board.crop((803,313,847,327)).tobytes()).hexdigest()
            h,o=host_lp(board),opponent_lp(board)
            ready=h=="2500" and o=="2500" and turn(board)==turn2 and f1>300 and f2<100 and hand>=38000 and ep>=550 and ep_hash=="597e707e344065244aa3afd32d1a1354558baaf5d38ac7dc58f79d425a0a1353"
            stable=stable+1 if ready else 0
            if stable>=2:break
            time.sleep(1)
        print("Native initial custom LP",h,o,"turn2",turn(board)==turn2,"field",f1,f2,"ready frames",stable)
        assert stable>=2,"Actual LP2500 room and host main phase not observed"
        a.shell("input","tap","825","320")
        # Capture actual local AI attack resolution; no injected response, result or fake opponent action.
        end=time.monotonic()+55;defeats=[];k=0;candidate_frames=[]
        # No OCR in capture loop: retain consecutive actual animation frames.
        while time.monotonic()<end:
            cap=snap(f"12-resolution-{k:03d}")
            if host_bar(cap)==0 and banner_pixels(cap)>1000:
                candidate_frames.append((k,cap))
                if len(candidate_frames)>=3:break
            k+=1;time.sleep(.12)
            if len(candidate_frames)>=2 and k-candidate_frames[-1][0]>4:break
        for k,cap in candidate_frames:
            hp=host_lp(cap);banner=defeat_banner(cap)
            print("Observed native outcome candidate",k,repr(banner),"host LP",repr(hp),"bar",host_bar(cap),"white pixels",banner_pixels(cap))
            if banner=="QA DEFEAT" and hp=="0" and host_bar(cap)==0:defeats.append(k)
        assert len(defeats)>1 and defeats[-1]==defeats[-2]+1,"Native defeat banner and zero LP not observed in consecutive frames"
        print("PASS actual original native local AI duel concludes by battle damage, host LP2500 to 0; no surrender, custom test setting only")
    finally:
        (out/"local-ai-conclusion.log").write_text(log());a.debug_snapshot("local-ai-conclusion-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--api",type=int,required=True);q.add_argument("--page",type=int,required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:run(a.serial,a.api,a.page,a.apk,a.out)
if __name__=="__main__":main()

