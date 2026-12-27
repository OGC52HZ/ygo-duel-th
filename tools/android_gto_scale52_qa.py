#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""52,000 inert files in three realistically large flat directories, disposable AVD only."""
import argparse, hashlib, pathlib, tempfile, time, zipfile
from copy import copy
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern

COUNTS=(25500,21000,5500)
GROUPS=("reference","script_like","expansion_like")
BYTES=3328
def entry(g,j):return f"qa_resources/{GROUPS[g]}/resource{j:05d}.bin"
def payload(g,j):
    seed=f"GTO-QA-SCALE52-V1:{g}:{j}:".encode("ascii")
    return b"".join(hashlib.sha256(seed+str(k).encode("ascii")).digest() for k in range(BYTES//32))
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"base.apk";modern.prepare(base,prior,native)
        dirs={"qa_resources"}|{f"qa_resources/{g}" for g in GROUPS}
        paths=[entry(g,j) for g,c in enumerate(COUNTS) for j in range(c)]
        assert len(paths)==len(set(paths))==52000
        data_hash=hashlib.sha256()
        with zipfile.ZipFile(prior) as zi,zipfile.ZipFile(out,"w") as zo:
            for m in zi.infolist():
                n=m.filename;b=zi.read(n)
                if n in ("assets/index.txt","assets/filelist.txt"):
                    prev=b.decode().splitlines();prev.extend(dirs)
                    if n=="assets/filelist.txt":prev.extend(paths)
                    assert len(prev)==len(set(prev));b=("\n".join(sorted(prev))+"\n").encode()
                zo.writestr(copy(m),b)
            for g,c in enumerate(COUNTS):
                for j in range(c):
                    n=entry(g,j);b=payload(g,j);assert len(b)==BYTES
                    data_hash.update(n.encode()+b"\0"+b)
                    zo.writestr("assets/defaults/"+n,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=3)
        with zipfile.ZipFile(prior) as zi,zipfile.ZipFile(out) as zo:
            assert zo.testzip() is None
            assert all(zi.read(n)==zo.read(n) and zi.getinfo(n).compress_type==zo.getinfo(n).compress_type
                        for n in zi.namelist() if n.startswith("lib/arm64-v8a/") or n=="AndroidManifest.xml")
            assert set(zo.namelist())-set(zi.namelist())=={"assets/defaults/"+n for n in paths}
    print("PASS 52000 inert files, payload bytes",sum(COUNTS)*BYTES,"counts",COUNTS,"ordered path/byte digest",data_hash.hexdigest())
def runtime(serial,apk,instrument,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","ro.build.version.sdk")=="36" and a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    t=time.monotonic();a.install(apk);print("Install seconds",round(time.monotonic()-t,2));a.install_instrumentation(instrument)
    def log():return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def launch(label):
        t=time.monotonic();a.launch();a.wait_file("files/assets_copied",seconds=800)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            l=log()
            if all(x in l for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(2)
        else:raise AssertionError("Actual native initialisation not observed")
        assert a.native_launch_observed();print(label,"copy/native init seconds",round(time.monotonic()-t,2))
        time.sleep(8);a.dismiss_immersive_intro()
        (out/(label+".png")).write_bytes(a.run("exec-out","screencap","-p").stdout)
        (out/(label+".log")).write_text(log())
    def probe(mode):
        t=time.monotonic()
        r=a.shell("am","instrument","-w","-e","mode",mode,
            "io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.Scale52Probe",timeout=300)
        s=r.stdout.decode("utf8","replace");print("PROBE",mode,s.replace("\n"," | ")[:2500],round(time.monotonic()-t,2),"seconds")
        assert "INSTRUMENTATION_RESULT: result=PASS" in s and "INSTRUMENTATION_RESULT: mode="+mode in s
    try:
        launch("first");probe("verify_first");probe("warm_write")
        launch("warm");probe("verify_warm")
        print("PASS actual 52000-path first and warm AssetCopy, all counts/bytes and 300 sample payloads, app-owned change preserved")
    finally:a.debug_snapshot("scale52-final")
def main():
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="mode",required=True)
    q=s.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=s.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",required=True,type=pathlib.Path);q.add_argument("--instrument",required=True,type=pathlib.Path);q.add_argument("--out",required=True,type=pathlib.Path)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    else:runtime(a.serial,a.apk,a.instrument,a.out)
if __name__=="__main__":main()
