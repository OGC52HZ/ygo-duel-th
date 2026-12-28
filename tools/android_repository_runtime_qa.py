# SPDX-License-Identifier: AGPL-3.0-or-later
"""Real native repo manager launch/clone/update/offline test on disposable AVD.
All repository content is authored fixture data, app-scoped and local runner only.
No external repository, private resources, or user device.
"""
import argparse
import json
import pathlib
import shlex
import subprocess
import tempfile
import time
from PIL import Image
import android_runtime_smoke as smoke

PORT=19418
REPO="repositories/GTO_QA_Transport"
V1=b"GTO authored repository fixture version one\n"
V2=b"GTO authored repository fixture version two\n"

def git(*args,cwd):
    return subprocess.check_output(["git",*args],cwd=cwd,stderr=subprocess.STDOUT).decode().strip()

def run(serial,out):
    a=smoke.ADB(serial,False)
    out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","sys.boot_completed")=="1"
    assert a.text("getconf","PAGE_SIZE")=="16384"
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert a.text("pidof",smoke.PKG), "Prior synthetic UI fixture must be installed and running"
    work=a.read("files/working_dir").decode().strip()
    assert work in (f"/storage/emulated/0/Android/data/{smoke.PKG}/files/EDOPro",
                    f"/data/user/0/{smoke.PKG}/files/EDOPro",f"/data/data/{smoke.PKG}/files/EDOPro")
    path=work+"/"+REPO
    config=work+"/config/user_configs.json"
    # Android's external app-specific FUSE view can differ for adb shell
    # and run-as on disposable translated AVDs. Select only the ordinary
    # debug access mode that can read an actual known authored asset.
    modes=[("run-as",smoke.PKG), ()]
    access=None
    for mode in modes:
        probe=a.shell(*mode,"cat",work+"/config/strings.conf",check=False)
        print("fixture access probe",mode or ("adb shell",),"status",probe.returncode,
              "bytes",len(probe.stdout),"stderr",probe.stderr.decode("utf8","replace")[:160],flush=True)
        if probe.returncode==0 and b"QA LAN" in probe.stdout:
            access=mode
            break
    assert access is not None, "No permitted debug read of the synthetic scoped assets"
    def read(path):
        r=a.shell(*access,"cat",path,check=False)
        return r.stdout if r.returncode==0 else b""
    def ref():
        found=read(path+"/.git/refs/heads/main").decode().strip()
        if found:return found
        for line in read(path+"/.git/packed-refs").decode().splitlines():
            fields=line.split()
            if len(fields)==2 and fields[1]=="refs/heads/main":return fields[0]
        return ""
    def snapshot(label):
        p=out/(label+".png")
        p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        with Image.open(p) as im:
            assert im.size==(1024,640),im.size
            pixels=sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in im.convert("RGB").getdata())
        return pixels
    def wait_exact(label,body,oid,seconds=60):
        end=time.monotonic()+seconds
        count=0
        while time.monotonic()<end:
            payload=read(path+"/data/payload.txt")
            commit=ref()
            green=snapshot(label)
            ready=(payload==body and commit==oid and green>150000)
            count=count+1 if ready else 0
            if count>=2:
                assert a.text("pidof",smoke.PKG)
                print("PASS native repo manager",label,"HEAD",commit,"payload bytes",len(payload),"green native pixels",green,flush=True)
                return
            time.sleep(1)
        raise AssertionError(f"{label}: exact repository checkout and rendered menu absent; payload={payload!r}, HEAD={commit!r}, green={green}")
    def start():
        a.launch()
        assert a.native_launch_observed()
    a.shell("am","force-stop",smoke.PKG)
    # Only the existing synthetic fixture's empty test configuration is replaced.
    existing=read(config)
    probe=a.shell(*access,"ls","-l",config,check=False)
    print("synthetic user config bytes",len(existing),"ls status",probe.returncode,
          "stderr",probe.stderr.decode("utf8","replace")[:160],flush=True)
    if existing:
        old=json.loads(existing)
        assert old.get("repos")==[] and old.get("servers")==[]
    else:
        # Some fixture variants lack the optional user configuration. Seed
        # only if the independent default config proves empty and synthetic.
        assert a.shell(*access,"test","-e",config,check=False).returncode!=0
        print("Optional synthetic user config absent; seeding it, not claiming asset presence")
    packaged_config=read(work+"/config/configs.json")
    defaults=json.loads(packaged_config)
    assert defaults.get("repos")==[] and defaults.get("servers")==[]
    assert a.shell(*access,"test","-e",path,check=False).returncode!=0
    new={"repos":[{"url":f"git://127.0.0.1:{PORT}/origin.git",
                   "repo_path":REPO,"repo_name":"GTO QA Transport",
                   "data_path":"data","should_update":True}],"urls":[],"servers":[]}
    content=json.dumps(new,sort_keys=True)+"\n"
    a.shell(*access,"sh","-c",f"printf %s {shlex.quote(content)} > {shlex.quote(config)}")
    assert read(config)==content.encode()
    with tempfile.TemporaryDirectory(prefix="gto-repo-fixture-") as tmp:
        base=pathlib.Path(tmp)
        source=base/"source";source.mkdir()
        git("init","-b","main",cwd=source)
        git("config","user.name","Synthetic CI",cwd=source)
        git("config","user.email","synthetic@example.invalid",cwd=source)
        (source/"data").mkdir()
        (source/"data/payload.txt").write_bytes(V1)
        git("add","data/payload.txt",cwd=source)
        git("commit","-m","Synthetic repository one",cwd=source)
        first=git("rev-parse","HEAD",cwd=source)
        git("clone","--bare","source","origin.git",cwd=base)
        (out/"repository-expected.txt").write_text("initial "+first+"\n")
        with (out/"repository-daemon.log").open("w") as daemon_log:
            daemon=subprocess.Popen(["git","daemon","--verbose","--reuseaddr","--listen=127.0.0.1",
                f"--port={PORT}",f"--base-path={base}","--export-all",str(base/"origin.git")],
                stdout=daemon_log,stderr=subprocess.STDOUT)
            try:
                time.sleep(2)
                assert daemon.poll() is None,"local synthetic git daemon failed"
                a.run("reverse",f"tcp:{PORT}",f"tcp:{PORT}")
                start()
                wait_exact("repo-initial-clone",V1,first)
                a.shell("am","force-stop",smoke.PKG)
                (source/"data/payload.txt").write_bytes(V2)
                git("commit","-am","Synthetic repository two",cwd=source)
                second=git("rev-parse","HEAD",cwd=source)
                assert first!=second
                git("push",str(base/"origin.git"),"main",cwd=source)
                with (out/"repository-expected.txt").open("a") as f:f.write("updated "+second+"\n")
                start()
                wait_exact("repo-updated-fetch",V2,second)
                assert read(config)==content.encode(), "user config changed on restart"
                a.shell("am","force-stop",smoke.PKG)
                a.run("reverse","--remove",f"tcp:{PORT}")
                daemon.terminate();daemon.wait(timeout=10)
                previous=read(work+"/error.log")
                start()
                deadline=time.monotonic()+60
                while time.monotonic()<deadline:
                    current=read(work+"/error.log")
                    newlog=current[len(previous):] if current.startswith(previous) else current
                    if b"Warning occurred in repo git://127.0.0.1:" in newlog:
                        (out/"repository-offline-warning.txt").write_bytes(newlog)
                        break
                    time.sleep(1)
                else:raise AssertionError("Expected actual offline repository warning not recorded")
                wait_exact("repo-offline-cached",V2,second)
                assert read(config)==content.encode()
                print("PASS app-owned user config unchanged, offline retains cached updated data, native UI still renders")
                # Validate the updated asset-copy policy on this same disposable
                # fixture. No user device/files: these are authored config and
                # synthetic packaged data. Previously updated repo stays offline.
                script=work+"/script"
                script_hold=work+"/script_gto_qa_hold"
                immutable=work+"/config/configs.json"
                altered=json.dumps({**defaults,"gto_fixture_nonpackaged_marker":True})+"\n"
                def write_scoped(target,payload):
                    a.shell(*access,"sh","-c",f"printf %s {shlex.quote(payload)} > {shlex.quote(target)}")
                    assert read(target)==payload.encode()
                script_bytes=read(script+"/qa_fixture.txt")
                assert script_bytes, "Missing authored script sentinel"
                def wait_repair(label):
                    deadline=time.monotonic()+90
                    while time.monotonic()<deadline:
                        if (a.read("files/assets_copied").strip()==b"27"
                            and read(immutable)==packaged_config
                            and read(script+"/qa_fixture.txt")==script_bytes):
                            break
                        time.sleep(1)
                    else:raise AssertionError(label+": copy checkpoint or packaged asset bytes absent")
                    assert read(config)==content.encode(),label+": user repository config overwritten"
                    assert read(path+"/data/payload.txt")==V2 and ref()==second,label+": cached repository overwritten"
                    wait_exact(label,V2,second)
                    print("PASS",label,"checkpoint27 immutable defaults restored; user config and cached repo exact")
                # Trigger true UPGRADE with an older checkpoint and changed
                # immutable config, preserving the separate user config.
                a.shell("am","force-stop",smoke.PKG)
                write_scoped(immutable,altered)
                a.shell("run-as",smoke.PKG,"sh","-c","printf 26 > files/assets_copied")
                assert a.read("files/assets_copied").strip()==b"26"
                start()
                wait_repair("repo-upgrade-preservation")
                # Trigger true REPAIR: current checkpoint with missing required
                # script directory. Rename only the disposable fixture dir.
                a.shell("am","force-stop",smoke.PKG)
                assert a.shell(*access,"test","-e",script_hold,check=False).returncode!=0
                a.shell(*access,"mv",script,script_hold)
                assert a.shell(*access,"test","-d",script,check=False).returncode!=0
                write_scoped(immutable,altered)
                start()
                wait_repair("repo-repair-preservation")
                print("NOT SSH/HTTPS git connection, live service, private pack, physical phone, or release")
            finally:
                if daemon.poll() is None:
                    daemon.terminate();daemon.wait(timeout=10)
                a.run("reverse","--remove",f"tcp:{PORT}",check=False)
                a.debug_snapshot("native-repo-fixture")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",required=True,type=pathlib.Path)
    args=p.parse_args();run(args.serial,args.out)
