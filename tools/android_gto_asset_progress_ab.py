#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare old and coalesced startup UI on the same disposable 52k-file synthetic AVD."""
import argparse,pathlib,re,time,zipfile
import android_runtime_smoke as smoke
import android_gto_scale52_qa as scale
def compare_fixtures(baseline,candidate):
    with zipfile.ZipFile(baseline) as a,zipfile.ZipFile(candidate) as b:
        assert a.testzip() is None and b.testzip() is None
        aset={n for n in a.namelist() if n.startswith(("assets/","lib/arm64-v8a/"))}
        bset={n for n in b.namelist() if n.startswith(("assets/","lib/arm64-v8a/"))}
        assert aset==bset
        for n in aset:
            assert a.read(n)==b.read(n),(n,"non-Java input differs")
        assert a.read("AndroidManifest.xml")==b.read("AndroidManifest.xml")
        dex={n for n in a.namelist() if re.fullmatch(r"classes[0-9]*\.dex",n)}
        assert dex=={n for n in b.namelist() if re.fullmatch(r"classes[0-9]*\.dex",n)}
        assert any(a.read(n)!=b.read(n) for n in dex),"Java candidate did not change"
    print("PASS exact identical assets/native/manifest, different Java candidate")
def runtime(serial,dir,instrument,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","ro.build.version.sdk")=="36" and a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    times={}
    def snap(p):
        b=a.run("exec-out","screencap","-p").stdout;assert b.startswith(b"\x89PNG\r\n\x1a\n");p.write_bytes(b)
    def log():return a.run("logcat","-d","-s","AssetCopy:I","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    def probe(mode,label):
        t=time.monotonic()
        r=a.shell("am","instrument","-w","-e","mode",mode,"io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.Scale52Probe",timeout=300)
        s=r.stdout.decode("utf8","replace");print("PROBE",label,mode,s.replace("\n"," | ")[:2500],round(time.monotonic()-t,2))
        assert "INSTRUMENTATION_RESULT: result=PASS" in s and "INSTRUMENTATION_RESULT: mode="+mode in s
    def launch(label,first):
        t=time.monotonic();a.launch()
        if first:
            # Identical observation schedule for both modes. Capture at first two fixed milestones if still copying.
            next_frame=10;end=t+800;frames=0
            while time.monotonic()<end and not a.exists("files/assets_copied"):
                if time.monotonic()-t>=next_frame and frames<2:
                    snap(out/f"{label}-copy-{next_frame}s.png");frames+=1;next_frame+=20
                time.sleep(1)
            assert a.exists("files/assets_copied"),"Asset copy checkpoint not written"
        else:a.wait_file("files/assets_copied",seconds=800)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            l=log()
            if all(x in l for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
            time.sleep(2)
        else:raise AssertionError("Actual native init not observed")
        assert a.native_launch_observed()
        elapsed=time.monotonic()-t
        print(label,"seconds",round(elapsed,2))
        time.sleep(8);a.dismiss_immersive_intro();snap(out/(label+"-menu.png"))
        l=log();(out/(label+".log")).write_text(l)
        if first and label=="candidate-first":
            m=re.search(r"GTO_COPY_PROGRESS files=(\d+) updates=(\d+) elapsedMs=(\d+)",l)
            assert m,"candidate progress summary missing"
            files,updates,millis=map(int,m.groups())
            assert files>=52000 and 2<=updates<files//10 and millis>0,(files,updates,millis)
            print("Candidate coalesced progress",files,updates,millis)
        return elapsed
    try:
        for mode in ("baseline","candidate"):
            t=time.monotonic();a.install(dir/(mode+".apk"));a.install_instrumentation(instrument)
            print(mode,"install seconds",round(time.monotonic()-t,2))
            times[mode]=launch(mode+"-first",True)
            probe("verify_first",mode);probe("warm_write",mode)
            launch(mode+"-warm",False);probe("verify_warm",mode)
            if mode=="baseline":
                # Only disposable synthetic packages; never installed on a user's phone.
                for pkg in ("io.github.ogc52hz.dmgxqa.instrument",smoke.PKG):
                    assert "Success" in a.run("uninstall",pkg).stdout.decode("utf8","replace")
                assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
        print("First startup A/B seconds",round(times["baseline"],2),round(times["candidate"],2),"ratio",round(times["candidate"]/times["baseline"],4),"(one emulator, order baseline then candidate; not physical device)")
        print("PASS both 52000-file cold/warm and exact sample checks; candidate bounded progress updates; inspect captured loading frames")
    finally:a.debug_snapshot("asset-progress-ab-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("compare");q.add_argument("baseline",type=pathlib.Path);q.add_argument("candidate",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--dir",type=pathlib.Path,required=True);q.add_argument("--instrument",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="compare":compare_fixtures(a.baseline,a.candidate)
    else:runtime(a.serial,a.dir,a.instrument,a.out)
if __name__=="__main__":main()
