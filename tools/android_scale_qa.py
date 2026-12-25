# SPDX-License-Identifier: AGPL-3.0-or-later
"""Disposable translated Android scale QA; generated non-card binary resources."""
import argparse, hashlib, pathlib, re, time, zipfile
from copy import copy
import android_runtime_smoke as smoke

BASE_SHA="4cf736f3a75e490a6d7b2900e6d39a06d9f0f9aca786fbabbf48cf8316873e55"
GROUPS=36
PER_GROUP=1000
BYTES=7168
ROOTS=("script","pics","textures","deck","expansions","qa_resources")
def root(g):
    return ROOTS[g%len(ROOTS)] + "/QAData%02d"%g
def entry(g,j):
    return root(g)+"/resource%04d.bin"%j
def payload(g,j):
    # Independent Java probe reconstructs sample payload with exact SHA-256 input.
    seed=f"DMGX-QA-SCALE-V1:{g}:{j}:".encode("ascii")
    return b"".join(hashlib.sha256(seed+str(k).encode("ascii")).digest() for k in range(BYTES//32))
def prepare(base,out):
    assert smoke.sha(base)==BASE_SHA
    assets=smoke.native_menu_assets()
    assets["config/qa_fixture.txt"]=smoke.CONFIG
    assets["script/qa_fixture.txt"]=smoke.SCRIPT
    assets["config/system.conf"]+=b"\ndpi_scale = 1\n"
    dirs={"config","script","textures","skin","deck","replay","expansions","fonts","pics","sound","qa_resources"}
    dirs.update(root(g) for g in range(GROUPS))
    for p in assets:
        d=pathlib.PurePosixPath(p).parent
        while str(d)!=".":dirs.add(str(d));d=d.parent
    generated=[entry(g,j) for g in range(GROUPS) for j in range(PER_GROUP)]
    paths=sorted(dirs)+sorted(list(assets)+generated)
    assert len(set(paths))==len(paths) and len(set(p.casefold() for p in paths))==len(paths)
    filelist="".join(x+"\n" for x in paths).encode()
    index="".join(x+"\n" for x in sorted(dirs)).encode()
    data_hash=hashlib.sha256()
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
        zo.writestr("assets/index.txt",index)
        zo.writestr("assets/filelist.txt",filelist)
        zo.writestr("assets/indexu.txt","");zo.writestr("assets/filelistu.txt","")
        for p,b in assets.items():zo.writestr("assets/defaults/"+p,b)
        for g in range(GROUPS):
            for j in range(PER_GROUP):
                path=entry(g,j);b=payload(g,j)
                assert len(b)==BYTES
                data_hash.update(path.encode()+b"\0"+b)
                zo.writestr("assets/defaults/"+path,b)
        assert len(generated)==36000
    with zipfile.ZipFile(base) as zi,zipfile.ZipFile(out) as z:
        assert z.testzip() is None and z.read("AndroidManifest.xml")==zi.read("AndroidManifest.xml")
        assert all(z.read(n)==zi.read(n) and z.getinfo(n).compress_type==zi.getinfo(n).compress_type for n in libs)
        assert len([p for p in z.namelist() if p.endswith(".bin") and "/QAData" in p])==36000
        assert z.read("assets/filelist.txt")==filelist and z.read("assets/index.txt")==index
    print("PASS exact 36000 generated paths; non-card payload bytes", GROUPS*PER_GROUP*BYTES)
    print("Manifest paths",len(paths),"dirs",len(dirs),"filelist_sha256",hashlib.sha256(filelist).hexdigest())
    print("Generated ordered path+byte digest",data_hash.hexdigest(),"APK unsigned bytes",out.stat().st_size)
    print("PASS ZIP CRC, exact original nine native bytes and extraction manifest; no user assets")

def probe(a,mode):
    r=a.shell("am","instrument","-w","-e","mode",mode,
              "io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.ScaleProbe",timeout=300)
    result=r.stdout.decode("utf8","replace")
    print("PROBE",mode,result.replace("\n"," | ")[:2000])
    assert "INSTRUMENTATION_RESULT: result=PASS" in result and "INSTRUMENTATION_RESULT: mode="+mode in result
def wait_native(a,seconds=600):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        current=a.text("dumpsys","activity","activities")
        if any(smoke.PKG in line and "EpNativeActivity" in line for line in current.splitlines()):return
        time.sleep(3)
    raise AssertionError("Native activity was not observed before bounded copy deadline")
def screenshot(a,out,label):
    data=a.run("exec-out","screencap","-p").stdout
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    (out/(label+".png")).write_bytes(data)
def runtime(serial,api,apk,instrument,out):
    a=smoke.ADB(serial,True);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1"
    assert int(a.text("getprop","ro.build.version.sdk"))==api
    abi=a.text("getprop","ro.product.cpu.abilist")
    assert "x86_64" in abi and "arm64-v8a" in abi
    print("Actual translated AVD API",api,"ABI",abi,"page",a.text("getconf","PAGESIZE"))
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    t=time.monotonic();a.install(apk);print("APK install seconds",round(time.monotonic()-t,2))
    a.install_instrumentation(instrument)
    try:
        t=time.monotonic();a.launch();a.wait_file("files/assets_copied",seconds=600)
        first=time.monotonic()-t
        assert a.read("files/assets_copied").strip()==b"27"
        wait_native(a)
        print("PASS first actual scale AssetCopy checkpoint seconds",round(first,2))
        time.sleep(25);screenshot(a,out,"first-native")
        t=time.monotonic();probe(a,"verify_first");print("Independent 36000 file count/size + 252 sample byte hashes seconds",round(time.monotonic()-t,2))
        probe(a,"warm_write")
        t=time.monotonic();a.launch()
        wait_native(a)
        print("Warm native launch attempt seconds",round(time.monotonic()-t,2))
        time.sleep(20);screenshot(a,out,"warm-native")
        probe(a,"verify_warm")
        print("PASS scale warm startup existing sentinel and all expected paths/samples preserved")
        probe(a,"remove_script")
        t=time.monotonic();a.launch();a.wait_file("files/assets_copied",seconds=600)
        # Marker might pre-exist during repair. Native launch occurs only after copy.
        # Poll actual file via same-signed target-context verify only after native started.
        wait_native(a)
        print("Repair native launch attempt seconds",round(time.monotonic()-t,2))
        time.sleep(25);screenshot(a,out,"repair-native")
        probe(a,"verify_repair")
        print("PASS missing required script directory repaired at scale; nonmanifest user sentinel preserved")
    except Exception:
        a.debug_snapshot("scale asset copy/runtime")
        screenshot(a,out,"failure")
        raise
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    prep=sp.add_parser("prepare");prep.add_argument("base",type=pathlib.Path);prep.add_argument("out",type=pathlib.Path)
    run=sp.add_parser("run");run.add_argument("--serial",required=True);run.add_argument("--api",required=True,type=int);run.add_argument("--apk",required=True,type=pathlib.Path);run.add_argument("--instrument",type=pathlib.Path,required=True);run.add_argument("--out",required=True,type=pathlib.Path)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out)
    else:runtime(a.serial,a.api,a.apk,a.instrument,a.out)
if __name__=="__main__":main()
