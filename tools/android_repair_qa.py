# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual small synthetic Android first/warm/repair/missing config/upgrade/failure QA."""
import argparse, hashlib, pathlib, time, zipfile
from copy import copy
import android_runtime_smoke as smoke
import android_gameplay_qa as game

DECK_MISSING=b"# synthetic packaged deck fixture\n#main\n900000000\n#extra\n!side\n"
REPLAY=b"DMGX_QA_PACKAGED_REPLAY_INERT\n"
USER_SYSTEM=b"\n# DMGX_QA_USER_SYSTEM_SENTINEL\n"
def prepare(base,sha,out):
    game.BASE=sha;out.mkdir(parents=True,exist_ok=True)
    staged=out/"staged.apk";valid=out/"valid-unsigned.apk";bad=out/"failed-unsigned.apk"
    game.prepare(base,staged)
    added={"deck/QA-missing.ydk":DECK_MISSING,"replay/QA-replay.yrp":REPLAY}
    with zipfile.ZipFile(staged) as a,zipfile.ZipFile(valid,"w") as z:
        for info in a.infolist():
            n=info.filename;b=a.read(info)
            if n=="assets/filelist.txt":b+=b"".join((p+"\n").encode() for p in sorted(added))
            z.writestr(copy(info),b)
        for p,b in added.items():z.writestr("assets/defaults/"+p,b)
    with zipfile.ZipFile(valid) as a,zipfile.ZipFile(bad,"w") as z:
        for info in a.infolist():
            n=info.filename;b=a.read(info)
            if n=="assets/filelist.txt":b+=b"zz_qa_absent_asset.bin\n"
            z.writestr(copy(info),b)
    for p in (valid,bad):
        with zipfile.ZipFile(base) as a,zipfile.ZipFile(p) as z:
            assert z.testzip() is None and z.read("AndroidManifest.xml")==a.read("AndroidManifest.xml")
            assert all(z.read(n)==a.read(n) and z.getinfo(n).compress_type==a.getinfo(n).compress_type for n in a.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so"))
            assert "config/system.conf" in z.read("assets/filelist.txt").decode().splitlines()
    staged.unlink()
    print("PASS valid and intentionally absent-last-asset synthetic fixtures; exact native bytes/extraction")

def probe(a,mode,systemsha,editedsha):
    r=a.shell("am","instrument","-w","-e","mode",mode,"-e","systemsha",systemsha,"-e","editedsha",editedsha,
        "io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.RepairProbe",timeout=90)
    txt=r.stdout.decode("utf8","replace");print("PROBE",mode,txt.replace("\n"," | ")[:1500])
    assert "INSTRUMENTATION_RESULT: result=PASS" in txt and "INSTRUMENTATION_RESULT: mode="+mode in txt
def checkpoint(a):
    end=time.monotonic()+120
    while time.monotonic()<end:
        if a.exists("files/assets_copied") and a.read("files/assets_copied").strip()==b"27":break
        time.sleep(1)
    else:raise AssertionError("Successful checkpoint not observed")
    assert a.native_launch_observed(),"Native launch not observed after checkpoint"
def shot(a,out,label):
    (out/(label+".png")).write_bytes(a.run("exec-out","screencap","-p").stdout)
def replace(a,apk):
    a.shell("am","force-stop",smoke.PKG)
    assert "Success" in a.run("install","-r","--no-streaming",str(apk),timeout=180).stdout.decode("utf8","replace")
def runtime(serial,api,valid,bad,instrument,out):
    out.mkdir(parents=True,exist_ok=True);a=smoke.ADB(serial,True)
    assert a.text("getprop","sys.boot_completed")=="1" and int(a.text("getprop","ro.build.version.sdk"))==api
    abi=a.text("getprop","ro.product.cpu.abilist");assert "x86_64" in abi and "arm64-v8a" in abi
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    with zipfile.ZipFile(valid) as z:default=z.read("assets/defaults/config/system.conf")
    systemsha=hashlib.sha256(default).hexdigest();editedsha=hashlib.sha256(default+USER_SYSTEM).hexdigest()
    def p(mode):probe(a,mode,systemsha,editedsha)
    try:
        a.install(bad);a.launch();a.find_text("เตรียมข้อมูลเกมไม่สำเร็จ",90)
        assert not a.exists("files/assets_copied"),"Failed first copy wrote checkpoint"
        shot(a,out,"failed-first");print("PASS actual failed first copy left marker absent")
        a.shell("am","force-stop",smoke.PKG);assert "Success" in a.run("uninstall",smoke.PKG).stdout.decode()
        a.install(valid);a.install_instrumentation(instrument);a.launch();checkpoint(a);time.sleep(8)
        p("verify_first");print("PASS clean first copy installed original packaged config/deck/replay/script")
        p("edit_existing");a.launch();checkpoint(a);p("verify_warm")
        print("PASS current valid marker warm boot preserves existing settings/deck/replay and nonmanifest data")
        p("remove_script");a.launch();checkpoint(a);p("verify_repair");print("PASS missing script directory repair restores missing deck/script, preserves user-editable settings/deck/replay")
        p("remove_system");a.launch();checkpoint(a);p("verify_missing_system");print("PASS missing system.conf with both required dirs present repaired, existing deck/replay preserved")
        p("simulate_upgrade");a.launch();checkpoint(a);p("verify_repair");print("PASS older checkpoint triggers full V27 defaults refresh while preserving existing user edits")
        p("remove_script");replace(a,bad);a.launch();a.find_text("เตรียมข้อมูลเกมไม่สำเร็จ",90)
        assert a.read("files/assets_copied").strip()==b"pending","Failed repair left successful checkpoint"
        shot(a,out,"failed-repair");p("verify_failed_repair");print("PASS failed same-version repair recreated dirs but left pending (not success) and kept user files")
        replace(a,valid);a.launch();checkpoint(a);time.sleep(8);p("verify_repair");shot(a,out,"recovery-native")
        print("PASS retry recovered from pending marker without overwriting existing user-editable or nonmanifest files")
    except Exception:
        a.debug_snapshot("repair policy failure")
        shot(a,out,"unexpected-failure")
        raise
def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest="mode",required=True)
    prep=sub.add_parser("prepare");prep.add_argument("base",type=pathlib.Path);prep.add_argument("--sha",required=True);prep.add_argument("--out",type=pathlib.Path,required=True)
    run=sub.add_parser("run");run.add_argument("--serial",required=True);run.add_argument("--api",type=int,required=True);run.add_argument("--valid",type=pathlib.Path,required=True);run.add_argument("--bad",type=pathlib.Path,required=True);run.add_argument("--instrument",type=pathlib.Path,required=True);run.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.sha,a.out)
    else:runtime(a.serial,a.api,a.valid,a.bad,a.instrument,a.out)
if __name__=="__main__":main()
