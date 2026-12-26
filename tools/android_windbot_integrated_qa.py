# SPDX-License-Identifier: AGPL-3.0-or-later
"""Isolated experimental full EDOPro AOT bridge integration on disposable Android.
Only generated normal-card fixtures; no external game server, protected assets, or OCR.
"""
import argparse, hashlib, io, json, pathlib, re, sqlite3, struct, tempfile, time, zipfile
from copy import copy
from PIL import Image, ImageChops
import android_runtime_smoke as smoke
LIBS={"libEDOProClient.so","libocgcore.so","libassetcopier.so","libdmgx_ffa.so",
      "libwindbotaot.so","libe_sqlite3.so","libdmgx_wb_bridge.so"}
AOT="fb4e67c8ff22210e1451722820b8e55454cdf8df5593a988347727befecb8a6a"
SQLITE="a578840c80adc0f319f05bef43f798ebe0b38bcb3e9526f925f700e16f5b1d9b"
IDS=list(range(900000000,900000180))
def card_db():
    with tempfile.TemporaryDirectory() as t:
        p=pathlib.Path(t)/"synthetic.cdb"
        with sqlite3.connect(p) as db:
            db.execute("CREATE TABLE datas(id INTEGER PRIMARY KEY,ot INTEGER,alias INTEGER,setcode INTEGER,type INTEGER,atk INTEGER,def INTEGER,level INTEGER,race INTEGER,attribute INTEGER,category INTEGER)")
            db.execute("CREATE TABLE texts(id INTEGER PRIMARY KEY,name TEXT,desc TEXT,"+",".join(f"str{i} TEXT" for i in range(1,17))+")")
            for i,code in enumerate(IDS):
                db.execute("INSERT INTO datas VALUES(?,?,?,?,?,?,?,?,?,?,?)",(code,3,0,0,17,1200+100*(i%9),1000,4,1,1,0))
                db.execute("INSERT INTO texts VALUES("+",".join("?"*19)+")",(code,f"QA CARD {i:03}","Locally authored synthetic normal fixture.",*[""]*16))
            assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        return p.read_bytes()
def deck(ids):
    return ("#generated synthetic QA\n#main\n"+"\n".join(map(str,ids[:40]))+"\n#extra\n!side\n"+"\n".join(map(str,ids[40:45]))+"\n").encode()
def prepare(base,out,prior):
    assets=smoke.native_menu_assets()
    labels={2042:"QA ONLINE (do not open)",1200:"QA LAN",1201:"QA SINGLE",1202:"QA REPLAY",1204:"QA DECK",1210:"QA EXIT",1224:"QA CREATE",1211:"QA OK",1212:"QA CANCEL",1213:"YES",1214:"NO",1451:"QA SHOW CHANGELOG?",560:"QA QUERY",1218:"QA READY",1215:"QA START",2050:"QA AI",2051:"QA AI SETUP",2052:"QA BOT ROCK",2053:"QA MUTE",2054:"QA ADD BOT",1250:"QA HOST",100:"QA FIRST",101:"QA SECOND"}
    assets["config/strings.conf"]="".join(f"!system {i} {labels.get(i,'QA STRING '+str(i))}\n" for i in range(1,4001)).encode()
    assets["config/system.conf"]+=b'\ndpi_scale = 1\nlastdeck = QA40\nnickname = QAPlayer\nlastallowedcards = 3\nbotThrowRock = 1\nbotMute = 1\nnoClientUpdates = 1\nnoShuffleDeck = 1\nstartLP = 8000\nstartHand = 5\ndrawCount = 1\n'
    assets["cards.cdb"]=card_db()
    assets["deck/QA40.ydk"]=deck(IDS[:45])
    assets["WindBot/bots.json"]=json.dumps([{"name":"QA Bot","deck":"MokeyMokey","difficulty":0,"masterRules":[1,2,3,4,5]}]).encode()
    assets["WindBot/Decks/AI_MokeyMokey.ydk"]=deck(IDS[90:135])
    dialog={k:[""] for k in ("welcome","deckerror","duelstart","newturn","endturn","directattack","attack","ondirectattack","activate","summon","setmonster","chaining","surrender","custom")}
    dialog["facedownmonstername"]="Synthetic"
    assets["WindBot/Dialogs/default.json"]=json.dumps(dialog).encode()
    assets["script/constant.lua"]=b"-- Synthetic normal-only fixture\n"
    assets["script/utility.lua"]=b"-- Synthetic normal-only fixture\n"
    assets["config/qa_fixture.txt"]=smoke.CONFIG;assets["script/qa_fixture.txt"]=smoke.SCRIPT
    for code in IDS:assets[f"pics/{code}.png"]=smoke.solid_png(177,254,(238,22,187) if code<900000090 else (22,238,187))
    dirs={"config","script","textures","skin","deck","replay","expansions","fonts","pics","sound","WindBot"}
    for path in assets:
        p=pathlib.PurePosixPath(path).parent
        while str(p)!=".":dirs.add(str(p));p=p.parent
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(prior) as old,zipfile.ZipFile(out,"w") as zo:
        assert zi.testzip() is None
        libs={n.rsplit("/",1)[-1]:n for n in zi.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so")}
        assert set(libs)==LIBS
        assert not any("mono" in n.lower() or "assets/assemblies/" in n for n in zi.namelist())
        for lib,n in libs.items():
            assert zi.getinfo(n).compress_type==zipfile.ZIP_DEFLATED
            if lib in ("libEDOProClient.so","libocgcore.so","libassetcopier.so","libdmgx_ffa.so"):assert zi.read(n)==old.read(n)
        assert hashlib.sha256(zi.read(libs["libwindbotaot.so"])).hexdigest()==AOT
        assert hashlib.sha256(zi.read(libs["libe_sqlite3.so"])).hexdigest()==SQLITE
        assert not any("ffa-private/" in n or n.endswith(".cdb") for n in zi.namelist())
        for info in zi.infolist():
            n=info.filename
            if n in ("assets/index.txt","assets/filelist.txt","assets/indexu.txt","assets/filelistu.txt") or n.startswith(("assets/defaults/","assets/update/")):continue
            if n.upper().startswith("META-INF/") and n.upper().endswith((".SF",".RSA",".DSA",".EC","MANIFEST.MF")):continue
            zo.writestr(copy(info),zi.read(n))
        zo.writestr("assets/index.txt","".join(n+"\n" for n in sorted(dirs)))
        zo.writestr("assets/filelist.txt","".join(n+"\n" for n in sorted(dirs)+sorted(assets)))
        zo.writestr("assets/indexu.txt","");zo.writestr("assets/filelistu.txt","")
        for n,b in assets.items():zo.writestr("assets/defaults/"+n,b)
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(out) as z:
        assert z.testzip() is None and z.read("AndroidManifest.xml")==zi.read("AndroidManifest.xml")
        assert all(z.read(n)==zi.read(n) and z.getinfo(n).compress_type==zi.getinfo(n).compress_type for n in libs.values())
    print("PASS synthetic original native assets, 180 normal records, two YDKs, single actual executor config; unchanged original four native libraries")
def run(serial,page,apk,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and a.text("getprop","ro.build.version.sdk")=="36"
    assert a.text("getconf","PAGE_SIZE")==str(page)
    assert "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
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
        wait_log("AOT_QA_LOCAL_TCP_OK port=7911",25)
        wait_log("AOT_RUN_DISPATCH_OK",25)
        wait_log("Deck found, loading AI_MokeyMokey",25)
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
        # Actual managed bot Normal Summon and synthetic deck/field rendering.
        l=wait_log("from Hand move to MonsterZone",40)
        # Original Debug=true test-only logs actual two main phases (bot first,
        # then host). Real prior final screenshots on both pages visibly showed
        # turn2, 8000/8000, cyan opponent monster and magenta host six-card hand.
        l=wait_log("(Go to Main1)",40,count=2)
        board=snap("11-bot-summon-and-host-turn")
        count=sum(g>190 and r<70 and b>130 for r,g,b in board.crop((620,220,715,295)).getdata())
        hand=sum(r>200 and g<65 and b>135 for r,g,b in board.crop((410,495,900,610)).getdata())
        assert count>300 and hand>10000,"No cyan opponent field monster/magenta host hand in actual duel"
        assert a.text("pidof",smoke.PKG)
        print("PASS original native UI LAN/create/AI add/ready/start/RPS/duel, actual managed bot summon and completed first turn; cyan field pixels",count,"host hand",hand)
        # Pinned wPhase parent x480,y310 and btnEP x320..370,y0..20;
        # prior visually verified host turn2 rightmost phase button.
        # End host's empty turn, let actual bot play Battle Phase.
        # Prior actual 16KiB screenshot11 proved standby animation still
        # hid EP (0/616 neutral pixels), while later screenshot12 had
        # the full gray EP button (616/616). Wait for that exact UI
        # readiness condition, never blindly tap/assume phase change.
        visible=False
        for attempt in range(12):
            ep=snap("11b-host-end-phase-button-ready")
            pixels=list(ep.crop((803,313,847,327)).getdata())
            neutral=sum(max(c)-min(c)<10 and 40<sum(c)/3<240 for c in pixels)
            if neutral>=550:visible=True;break
            time.sleep(1)
        assert visible,"Original host End Phase button not visibly ready"
        print("PASS original rightmost End Phase button visible",neutral,"/",len(pixels))
        tap(825,320,"12-host-end-turn",ep,wait=2,minimum=100)
        wait_log("(Go to End)",25,count=2)
        wait_log("(Go to Draw)",25,count=3)
        l=wait_log("direct attack!!",45)
        l=wait_log("1 got damage , LifePoint left = ",45)
        vals=[int(x) for x in re.findall(r"1 got damage , LifePoint left = ([0-9]+)",l)]
        assert vals and min(vals)<8000,"Actual bot LP damage not verified"
        wait_log("(Go to Main1)",45,count=4)
        after=snap("13-bot-damage-and-next-turn")
        assert a.text("pidof",smoke.PKG)
        (out/"managed-bot.txt").write_text(log())
        print("PASS integrated original local AI duel: actual managed bot direct attack, host LP values",vals,"and next host main phase. No real/private card or physical claim.")
    finally:
        (out/"integrated-aot-log.txt").write_text(log())
        a.debug_snapshot("integrated-aot-final")
        try:snap("final")
        except Exception:pass
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("prior",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--page",type=int,required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.prior)
    else:run(a.serial,a.page,a.apk,a.out)
if __name__=="__main__":main()
