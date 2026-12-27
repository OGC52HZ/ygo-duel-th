#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual interrupted 52k AssetCopy on disposable translated Android. Synthetic assets only."""
import argparse,base64,hashlib,pathlib,shlex,tempfile,time,zipfile
from copy import copy
import android_runtime_smoke as smoke
import android_gto_scale52_qa as scale

REPLAY="replay/QA-recovery.yrp"
PACKAGED=b"GTO_INERT_SYNTHETIC_PACKAGED_REPLAY\n"
EDITED=b"GTO_INERT_SYNTHETIC_USER_REPLAY\n"
EXTRA=b"GTO_INERT_SYNTHETIC_NON_MANIFEST_USER_FILE\n"
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"stage.apk";scale.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi,zipfile.ZipFile(out,"w") as zo:
            assert "replay" in zi.read("assets/index.txt").decode().splitlines()
            assert "assets/defaults/"+REPLAY not in zi.namelist()
            for m in zi.infolist():
                n=m.filename;b=zi.read(n)
                if n=="assets/filelist.txt":
                    p=b.decode().splitlines();assert REPLAY not in p;p.append(REPLAY);b=("\n".join(sorted(p))+"\n").encode()
                zo.writestr(copy(m),b)
            zo.writestr("assets/defaults/"+REPLAY,PACKAGED)
        with zipfile.ZipFile(prior) as zi,zipfile.ZipFile(out) as zo:
            assert zo.testzip() is None
            assert all(zi.read(n)==zo.read(n) for n in zi.namelist() if n!="assets/filelist.txt")
    print("PASS 52k-scale candidate plus one inert synthetic packaged replay fixture")

def runtime(serial,apk,instrument,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1" and a.text("getprop","ro.build.version.sdk")=="36"
    assert a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    a.install(apk);a.install_instrumentation(instrument)
    def logs():return a.run("logcat","-d","-s","AssetCopy:I","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def marker():return a.read("files/assets_copied").strip() if a.exists("files/assets_copied") else b""
    def snap(label):
        b=a.run("exec-out","screencap","-p").stdout;assert b.startswith(b"\x89PNG\r\n\x1a\n");(out/(label+".png")).write_bytes(b)
    def wait_ready(label):
        end=time.monotonic()+800;start=time.monotonic()
        while time.monotonic()<end:
            if marker()==b"27" and all(s in logs() for s in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(1)
        else:raise AssertionError("valid marker and actual native initialization not observed")
        assert a.native_launch_observed()
        print(label,"valid marker+native",round(time.monotonic()-start,2),"seconds")
        time.sleep(5);a.dismiss_immersive_intro();snap(label);(out/(label+".log")).write_text(logs())
    def probe(label):
        r=a.shell("am","instrument","-w","-e","mode","verify_first","io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.Scale52Probe",timeout=300)
        s=r.stdout.decode("utf8","replace");print("PROBE",label,s.replace("\n"," | "))
        assert "INSTRUMENTATION_RESULT: result=PASS" in s and "INSTRUMENTATION_RESULT: sample_hashes=300" in s
    def put(path,data):
        cmd="printf %s "+shlex.quote(base64.b64encode(data).decode("ascii"))+" | base64 -d > "+shlex.quote(path)
        a.shell("run-as",smoke.PKG,"sh","-c",cmd);assert a.read(path)==data
    try:
        a.launch();wait_ready("first");probe("first")
        work=a.read("files/working_dir").decode("utf8").strip()
        assert work in (f"/storage/emulated/0/Android/data/{smoke.PKG}/files/EDOPro",f"/data/user/0/{smoke.PKG}/files/EDOPro",f"/data/data/{smoke.PKG}/files/EDOPro")
        root=lambda p:work+"/"+p
        a.shell("am","force-stop",smoke.PKG)
        system=root("config/system.conf");deck=root("deck/QA40.ydk");replay=root(REPLAY);extra=root("config/qa_recovery_user.txt")
        assert a.read(replay)==PACKAGED
        saved={system:a.read(system)+b"\n# GTO_QA_USER_SETTING\n",deck:a.read(deck)+b"\n# GTO_QA_USER_DECK\n",replay:EDITED,extra:EXTRA}
        for p,b in saved.items():put(p,b)
        late=root(scale.entry(1,scale.COUNTS[1]-1));early=root(scale.entry(0,0))
        assert a.read(late)==scale.payload(1,scale.COUNTS[1]-1) and a.read(early)==scale.payload(0,0)
        a.shell("run-as",smoke.PKG,"rm",late)
        put(early,b"X"*scale.BYTES)
        put("files/assets_copied",b"26")
        assert marker()==b"26" and not a.exists(late)
        a.launch()
        end=time.monotonic()+35
        while time.monotonic()<end:
            if marker()==b"pending" and not a.exists(late):break
            time.sleep(.4)
        else:raise AssertionError("did not observe pending incomplete copy")
        time.sleep(8)
        assert marker()==b"pending" and not a.exists(late),"copy completed before interruption; inconclusive"
        snap("interrupted-copy")
        assert marker()==b"pending" and not a.exists(late)
        a.shell("am","force-stop",smoke.PKG);time.sleep(1)
        assert marker()==b"pending" and not a.exists(late),"interrupted copy not observed"
        assert not a.shell("pidof",smoke.PKG,check=False).stdout.strip()
        for p,b in saved.items():assert a.read(p)==b,"synthetic user file changed before recovery"
        (out/"interrupted.log").write_text(logs())
        print("PASS actual interrupted synthetic upgrade refresh retained pending marker and absent late asset")
        a.launch();wait_ready("recovered");probe("recovered")
        assert a.read(late)==scale.payload(1,scale.COUNTS[1]-1) and a.read(early)==scale.payload(0,0)
        for p,b in saved.items():assert a.read(p)==b,"synthetic user file overwritten on recovery"
        print("PASS recovered exact missing and mutated immutable data, original config/deck/replay edits and nonmanifest file preserved")
        a.launch();wait_ready("warm-after-recovery");probe("warm-after-recovery")
        for p,b in saved.items():assert a.read(p)==b
        print("PASS post-recovery warm startup and all 52,000 paths, 173,056,000 bytes, 300 hashes per verification")
    finally:a.debug_snapshot("interrupted-scale-recovery-final")

def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="mode",required=True)
    q=s.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=s.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--instrument",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:runtime(a.serial,a.apk,a.instrument,a.out)
if __name__=="__main__":main()
