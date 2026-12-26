# SPDX-License-Identifier: AGPL-3.0-or-later
"""Modern native source build: isolated generated original-UI AOT fixture.
Require exact same-run native bytes, not the historical four-library snapshot.
"""
import argparse,hashlib,json,pathlib,zipfile
from copy import copy
import android_runtime_smoke as smoke
from android_windbot_integrated_qa import card_db,deck,IDS,SQLITE
from android_windbot_production_equiv_qa import run

LIBS={"libEDOProClient.so","libocgcore.so","libassetcopier.so","libdmgx_ffa.so",
      "libwindbotaot.so","libe_sqlite3.so","libdmgx_wb_bridge.so","libopenal.so"}
OPENAL="43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8"
STRIPPED_OPENAL="20f35d85115b70ee0f2447ef9f8db21dbd66152e0e6c9009dfd2ede04d56eb7b"

def prepare(base,out,native_dir,expected_openal=OPENAL):
    assert expected_openal in (OPENAL,STRIPPED_OPENAL), "Unsupported OpenAL identity"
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
    assert {p.name for p in native_dir.glob("*.so")}==LIBS, "Unexpected newly compiled native directory"
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(out,"w") as zo:
        assert zi.testzip() is None
        assert len(zi.namelist())==len(set(zi.namelist()))
        libs={n.rsplit("/",1)[-1]:n for n in zi.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so")}
        assert set(libs)==LIBS
        assert not any("mono" in n.lower() or "assets/assemblies/" in n for n in zi.namelist())
        for lib,n in libs.items():
            assert zi.getinfo(n).compress_type==zipfile.ZIP_DEFLATED
            assert zi.read(n)==(native_dir/lib).read_bytes(), ("Gradle changed freshly built native bytes",lib)
            print("Verified same-run native",lib,hashlib.sha256(zi.read(n)).hexdigest())
        aot_hash=(pathlib.Path(__file__).resolve().parents[1]/"qa-evidence/aot-rebuild-sha256.txt").read_text().strip()
        assert len(aot_hash)==64 and all(c in "0123456789abcdef" for c in aot_hash)
        assert hashlib.sha256(zi.read(libs["libwindbotaot.so"])).hexdigest()==aot_hash, "Does not match independently rebuilt current AOT candidate"
        assert hashlib.sha256(zi.read(libs["libe_sqlite3.so"])).hexdigest()==SQLITE
        assert hashlib.sha256(zi.read(libs["libopenal.so"])).hexdigest()==expected_openal
        assert not any("ffa-private/" in n or n.endswith(".cdb") or n.lower().endswith((".wav",".mp3",".ogg",".flac")) for n in zi.namelist())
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
    print("PASS synthetic original native assets, 180 normal records, two YDKs, single actual executor config; eight same-run rebuilt native libraries preserved")

def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native_dir",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--api",type=int,required=True);q.add_argument("--page",type=int,required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native_dir)
    else:run(a.serial,a.api,a.page,a.apk,a.out)
if __name__=="__main__":main()
