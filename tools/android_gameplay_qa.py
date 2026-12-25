# SPDX-License-Identifier: AGPL-3.0-or-later
"""Disposable Android UI QA with synthetic normal cards only. NOT full release."""
import argparse, csv, io, math, pathlib, re, sqlite3, struct, subprocess, tempfile, time, wave, zipfile
from copy import copy
from PIL import Image, ImageOps
import android_runtime_smoke as smoke

BASE="c2eabff4ed25e5b4c7cf09bb38c393618728ec451b5d09f9bfa3e6a8da5e202a"
IDS=list(range(900000000,900000040))
LABELS={2042:"QAONLINE",1200:"QALAN",1201:"QASINGLE",1202:"QAREPLAY",1204:"QADECK",1210:"QAEXIT",
        1297:"QAHAND",1306:"QABACK",1224:"QACREATE",1211:"QAOK",1212:"QACANCEL",1218:"QAREADY",
        1215:"QASTART",2050:"QABOT",1151:"QASUMMON",1153:"QASET",2064:"QASKIN",2065:"QACLASSIC",
        2066:"QARELOAD",2088:"QACLIENT",1273:"QASETTINGS",1301:"QADECKNAME",1350:"QALEAVE"}
def card_db():
    with tempfile.TemporaryDirectory() as t:
        p=pathlib.Path(t)/"synthetic.cdb"
        db=sqlite3.connect(p)
        db.execute("CREATE TABLE datas(id INTEGER PRIMARY KEY,ot INTEGER,alias INTEGER,setcode INTEGER,type INTEGER,atk INTEGER,def INTEGER,level INTEGER,race INTEGER,attribute INTEGER,category INTEGER)")
        db.execute("CREATE TABLE texts(id INTEGER PRIMARY KEY,name TEXT,desc TEXT,"+",".join(f"str{i} TEXT" for i in range(1,17))+")")
        for i,code in enumerate(IDS):
            db.execute("INSERT INTO datas VALUES(?,?,?,?,?,?,?,?,?,?,?)",(code,3,0,0,17,1200+i,1000,4,1,1,0))
            db.execute("INSERT INTO texts VALUES("+",".join("?"*19)+")",(code,f"QACARD{i:02}","Synthetic normal fixture.",*[""]*16))
        db.commit()
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert db.execute("SELECT count(*) FROM datas JOIN texts USING(id)").fetchone()[0]==40
        db.close()
        return p.read_bytes()

def tone():
    # Non-musical 440Hz calibration signal for audio-track routing only.
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setparams((1,2,22050,0,"NONE","not compressed"))
        w.writeframes(b"".join(struct.pack("<h",int(1000*math.sin(2*math.pi*440*i/22050))) for i in range(22050*4)))
    return out.getvalue()

def prepare(base,out):
    assert smoke.sha(base)==BASE
    fixtures=smoke.native_menu_assets()
    fixtures["config/strings.conf"]="".join(f"!system {i} {LABELS.get(i,'QA'+str(i))}\n" for i in range(1,4001)).encode()
    fixtures["config/system.conf"] += b'\ndpi_scale = 1\nlastdeck = QA40\nnickname = QAPlayer\nenable_music = 1\nmusic_volume = 20\nsaveHandTest = 1\n'
    # Remove conflicting original setting, never connect to a public room.
    fixtures["config/system.conf"]=fixtures["config/system.conf"].replace(b'enable_music = 0\n',b'')
    fixtures["cards.cdb"]=card_db()
    fixtures["deck/QA40.ydk"]=("#created by synthetic QA\n#main\n"+"\n".join(map(str,IDS))+"\n#extra\n!side\n").encode()
    fixtures["script/constant.lua"]=b"-- Synthetic normal-only fixture\n"
    fixtures["script/utility.lua"]=b"-- Synthetic normal-only fixture\n"
    for code in IDS:
        fixtures[f"pics/{code}.png"]=smoke.solid_png(177,254,(238,22,187))
    for scene in ("menu","deck","duel"):
        fixtures[f"sound/BGM/{scene}/qa-signal.wav"]=tone()
    for name,color in (("QAAmber",(210,105,25)),("QACyan",(25,170,210))):
        fixtures[f"skin/{name}/skin.xml"]=b'<Skin><Properties><Fallback skin="EGST_WINDOWS_CLASSIC"/></Properties></Skin>'
        fixtures[f"skin/{name}/textures/bg.png"]=smoke.solid_png(1024,640,color)
    fixtures["config/qa_fixture.txt"]=smoke.CONFIG
    fixtures["script/qa_fixture.txt"]=smoke.SCRIPT
    dirs={"config","script","textures","skin","deck","replay","expansions","fonts","pics","sound"}
    for path in fixtures:
        p=pathlib.PurePosixPath(path).parent
        while str(p)!=".": dirs.add(str(p));p=p.parent
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(out,"w") as zo:
        assert zi.testzip() is None
        libs=[n for n in zi.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so")]
        assert len(libs)==9 and all(zi.getinfo(n).compress_type==zipfile.ZIP_DEFLATED for n in libs)
        assert not any(n.endswith(".cdb") or "ffa-private/" in n for n in zi.namelist())
        for info in zi.infolist():
            n=info.filename
            if n in ("assets/index.txt","assets/filelist.txt","assets/indexu.txt","assets/filelistu.txt") or n.startswith(("assets/defaults/","assets/update/")):continue
            if n.upper().startswith("META-INF/") and n.upper().endswith((".SF",".RSA",".DSA",".EC","MANIFEST.MF")):continue
            zo.writestr(copy(info),zi.read(n))
        zo.writestr("assets/index.txt","".join(n+"\n" for n in sorted(dirs)))
        zo.writestr("assets/filelist.txt","".join(n+"\n" for n in sorted(dirs)+sorted(fixtures)))
        zo.writestr("assets/indexu.txt","");zo.writestr("assets/filelistu.txt","")
        for n,b in fixtures.items():zo.writestr("assets/defaults/"+n,b)
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(out) as z:
        assert z.testzip() is None and z.read("AndroidManifest.xml")==zi.read("AndroidManifest.xml")
        assert all(z.read(n)==zi.read(n) and z.getinfo(n).compress_type==zi.getinfo(n).compress_type for n in libs)
    print("PASS generated 40 synthetic normal cards, YDK, calibration signal, two solid-color QA skins; exact native bytes/extraction preserved")

class Screen:
    def __init__(self,adb,out):self.a=adb;self.out=out
    def grab(self,name,may_dismiss=True):
        path=self.out/(name+".png")
        path.write_bytes(self.a.run("exec-out","screencap","-p").stdout)
        img=Image.open(path).convert("RGB")
        assert img.width>=1000 and img.height>=600 and img.width>img.height, f"Invalid landscape viewport {img.size}"
        # Upscale for OCR, coordinates mapped back to real pixels.
        scaled=img.resize((img.width*2,img.height*2))
        buf=io.BytesIO();scaled.save(buf,format="PNG")
        r=subprocess.run(["tesseract","stdin","stdout","--psm","11","tsv"],input=buf.getvalue(),capture_output=True,check=True)
        rows=list(csv.DictReader(io.StringIO(r.stdout.decode()),delimiter="\t"))
        words=[(re.sub("[^A-Z0-9]","",row["text"].upper()),(int(row["left"])+int(row["width"])//2)//2,(int(row["top"])+int(row["height"])//2)//2) for row in rows if row.get("text")]
        # Dismiss only the observed Android system immersive tutorial. On API34
        # its white-on-blue popup may evade whole-screen OCR: inspect inverted
        # upper central crop as a second, independent OCR pass.
        if may_dismiss:
            left,top,right,bottom=int(img.width*.25),0,int(img.width*.75),int(img.height*.45)
            crop=ImageOps.invert(img.crop((left,top,right,bottom)).convert("RGB")).resize(((right-left)*3,(bottom-top)*3))
            data=io.BytesIO();crop.save(data,format="PNG")
            res=subprocess.run(["tesseract","stdin","stdout","--psm","11","tsv"],input=data.getvalue(),capture_output=True,check=True)
            rr=list(csv.DictReader(io.StringIO(res.stdout.decode()),delimiter="\t"))
            cw=[(re.sub("[^A-Z0-9]","",row["text"].upper()),left+(int(row["left"])+int(row["width"])//2)//3,top+(int(row["top"])+int(row["height"])//2)//3) for row in rr if row.get("text")]
            for ww in (words,cw):
                joined=" ".join(w[0] for w in ww)
                if "VIEWING FULL SCREEN" in joined and "GOT IT" in joined:
                    x,y=next((x,y) for w,x,y in ww if w=="GOT")
                    (self.out/(name+"-android-overlay.png")).write_bytes(path.read_bytes())
                    self.a.shell("input","tap",str(x),str(y));time.sleep(2)
                    print("Dismissed observed Android first-run full-screen tutorial")
                    return self.grab(name,False)
        (self.out/(name+".txt")).write_text(" ".join(w[0] for w in words))
        print(name, img.size, "OCR", " ".join(w[0] for w in words)[:350])
        return img,words
    def wait(self,target,name,seconds=45):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            img,words=self.grab(name)
            for w,x,y in words:
                if w==target:return img,(x,y)
            time.sleep(2)
        raise AssertionError("Native OCR target missing: "+target)
    def click(self,target,name):
        _,xy=self.wait(target,name);self.a.shell("input","tap",str(xy[0]),str(xy[1]));time.sleep(2)
    def pink(self,img):
        return sum(r>200 and g<65 and b>135 for r,g,b in img.getdata())
    def pos(self,img):
        # Search synthetic pixels in lower hand area; no guessed real card art.
        points=[(x,y) for y in range(int(img.height*.76),img.height-5,3) for x in range(int(img.width*.29),img.width-5,3) if (lambda c:c[0]>200 and c[1]<65 and c[2]>135)(img.getpixel((x,y)))]
        assert len(points)>10,"No synthetic card pixels in player hand"
        x,y=points[len(points)//2];return x,y

def run(serial,api,apk,out):
    a=smoke.ADB(serial,True);s=Screen(a,out);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and int(a.text("getprop","ro.build.version.sdk"))==api
    assert "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist") and "x86_64" in a.text("getprop","ro.product.cpu.abilist")
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    # Disposable test AVD only: pre-confirm Android tutorial (not app/security permission).
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    assert a.text("settings","get","secure","immersive_mode_confirmations")=="confirmed"
    a.install(apk);a.launch();a.wait_file("files/assets_copied");assert a.native_launch_observed()
    time.sleep(35);a.dismiss_immersive_intro();a.launch();time.sleep(20);a.dismiss_immersive_intro()
    # AVDs differ in natural display orientation; correct measured portrait once.
    probe=Image.open(io.BytesIO(a.run("exec-out","screencap","-p").stdout))
    if probe.width<probe.height:
        a.shell("wm","size",f"{probe.height}x{probe.width}");time.sleep(10)
    errors=[]
    def stage(name,fn):
        try:fn();print("PASS "+name)
        except Exception as e:errors.append(name);print("FAIL "+name+": "+str(e));a.debug_snapshot(name)
    def menu():s.wait("QADECK","menu")
    stage("actual native menu OCR at landscape viewport",menu)
    def audio():
        pid=a.text("pidof",smoke.PKG).split()[0]
        # Playback configuration is runtime evidence, not an audible recording.
        outtext=a.text("dumpsys","audio")
        lines=[l for l in outtext.splitlines() if ("started" in l.lower() or "state:started" in l.lower()) and re.search(r"\b"+pid+r"\b",l)]
        (out/"audio-owned-active.txt").write_text("\n".join(lines))
        assert lines,"No app-owned started audio playback configuration"
    stage("app-owned active 440 Hz audio route (not listening verification)",audio)
    def hand():
        s.click("QADECK","deck-entry")
        img,_=s.wait("QAHAND","deck")
        assert s.pink(img)>500,"Synthetic deck card images absent"
        print("PASS native deck opens with synthetic YDK/card image pixels")
        s.click("QAHAND","hand-entry")
        img,_=s.wait("8000","hand")
        assert s.pink(img)>300,"No synthetic card pixels in Test Hand"
        print("PASS native Test Hand field 8000 LP and synthetic hand cards")
        x,y=s.pos(img);a.shell("input","tap",str(x),str(y));time.sleep(2)
        s.click("QASUMMON","summon-command")
        time.sleep(3);after,_=s.grab("summon-result")
        assert after.tobytes()!=img.tobytes(),"No visual state change after summon"
        # A changed image alone isn't conclusive; require a pink card in field
        # region above the player hand, then preserve evidence for visual review.
        region=after.crop((int(after.width*.3),int(after.height*.40),int(after.width*.95),int(after.height*.72)))
        assert s.pink(region)>200,"No synthetic card image observed in field after summon"
    stage("synthetic Hand Test and normal summon UI",hand)
    def lan():
        a.launch();time.sleep(20);a.dismiss_immersive_intro()
        s.click("QALAN","lan-entry");s.click("QACREATE","lan-room-list");s.click("QAOK","room-settings")
        s.wait("QAREADY","host-room")
        print("PASS original native local room created through GUI; no duel peer/AI proof")
    stage("original LAN local-host UI only",lan)
    def skin():
        a.launch();time.sleep(20);a.dismiss_immersive_intro()
        img,_=s.wait("QADECK","skin-menu")
        # Original bottom-left settings icon, not a coordinate in a user application.
        a.shell("input","tap",str(max(10,int(img.width*.015))),str(int(img.height*.972)));time.sleep(2)
        s.wait("QACLASSIC","settings")
        s.click("QACLASSIC","skin-combo")
        s.click("QAAMBER","skin-amber-select")
        time.sleep(3);amber,_=s.grab("skin-amber")
        assert sum(r>175 and 65<g<145 and b<60 for r,g,b in amber.getdata())>10000,"Amber fixture background not rendered"
        s.click("QAAMBER","skin-amber-combo")
        s.click("QACYAN","skin-cyan-select")
        time.sleep(3);cyan,_=s.grab("skin-cyan")
        assert sum(r<60 and 130<g<195 and b>175 for r,g,b in cyan.getdata())>10000,"Cyan fixture background not rendered"
    stage("actual native settings skin switch: two synthetic colors",skin)
    if errors:raise AssertionError("Independent failed/unverified gates: "+", ".join(errors))

def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    pr=sp.add_parser("prepare");pr.add_argument("base",type=pathlib.Path);pr.add_argument("out",type=pathlib.Path)
    r=sp.add_parser("run");r.add_argument("--serial",required=True);r.add_argument("--api",type=int,required=True);r.add_argument("--apk",type=pathlib.Path,required=True);r.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out)
    else:run(a.serial,a.api,a.apk,a.out)
if __name__=="__main__":main()
