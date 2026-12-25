# SPDX-License-Identifier: AGPL-3.0-or-later
"""Real Android emulator startup smoke for the assetless V27 CI APK.
Only run on a newly created disposable GitHub-hosted test AVD, never a user device.
The only added assets are synthetic fixture text. Not a gameplay/runtime-release test.
"""
import argparse
from copy import copy
import hashlib
import pathlib
import re
import shlex
import subprocess
import struct
import zlib
import time
import xml.etree.ElementTree as ET
import zipfile

PKG = "io.github.ogc52hz.dmgxduel"
MAIN = PKG + "/io.github.edo9300.edopro.MainActivity"
PUBLIC_SOURCE = "cfc6c03e48e3377a4c4d78385d10125a4eb47a16"
BASE_SHA = "875a9464921e647a8b1a753ca0141bc77d00860a000ea5444e3c1babfab1bc77"
CONFIG = b"DMGX_SYNTHETIC_CONFIG_V1\n"
SCRIPT = b"DMGX_SYNTHETIC_SCRIPT_V1\n"
SENTINEL = b"DMGX_TEST_WARM_SKIP\n"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def solid_png(width,height,rgb):
    """Original inert QA texture: no card art, likeness, game image or audio."""
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    row=b"\0"+bytes(rgb)*width
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(row*height,9))+chunk(b"IEND",b"")


def native_menu_assets():
    # Required names identified in pinned public ImageManager::Initial. All
    # pixels and text are synthetic, with no actual cards, scripts or online URLs.
    names=("cover","unknown","act","attack","chain","negated","number","lp","lpf","mask",
           "equip","target","chaintarget","lim","ot","f1","f2","f3","bg",
           "field2","field-transparent2","field3","field-transparent3","field","field-transparent",
           "field4","field-transparent4","fieldSP2","field-transparentSP2","fieldSP3",
           "field-transparentSP3","fieldSP","field-transparentSP","fieldSP4","field-transparentSP4","settings")
    out={}
    for i,name in enumerate(names):
        w,h=(1024,640) if name=="bg" else (177,254) if name in ("cover","unknown") else (320,256) if name=="number" else (254,254) if name=="mask" else (89,128) if name in ("f1","f2","f3") else (128,128)
        out["textures/"+name+".png"]=solid_png(w,h,(40+(i*7)%90,60+(i*11)%100,80+(i*13)%100))
    labels={2042:"QA ONLINE (do not open)",1200:"QA LAN",1201:"QA SINGLE",1202:"QA REPLAY",
            1204:"QA DECK",1210:"QA EXIT",2040:"QA VERSION"}
    out["config/strings.conf"]="".join("!system %d %s\n"%(i,labels.get(i,"QA STRING "+str(i))) for i in range(1,4001)).encode()
    out["config/system.conf"]=b'textfont = bundled 12\nnumfont = bundled\nfallbackFonts = "bundled 12"\nenable_music = 0\nenable_sound = 0\ndiscordIntegration = 0\n'
    out["config/configs.json"]=b'{"repos":[],"urls":[],"servers":[]}\n'
    out["config/user_configs.json"]=b'{"repos":[],"urls":[],"servers":[]}\n'
    return out


def prepare(base, out, fixture=True, mono_root=False, expect_extracted=False, native_menu=False):
    """Repack the verified code-only APK with only two inert synthetic files."""
    assert sha(base) == BASE_SHA, "Unexpected CI artifact APK"
    with zipfile.ZipFile(base) as src, zipfile.ZipFile(out, "w") as dst:
        assert src.testzip() is None
        if expect_extracted:
            libs=[n for n in src.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so")]
            assert len(libs)==9 and all(src.getinfo(n).compress_type==zipfile.ZIP_DEFLATED for n in libs)
        assert not any("ffa-private/" in n or n.endswith(".cdb") or n.lower().endswith((".mp3",".wav",".ogg",".flac")) for n in src.namelist())
        for info in src.infolist():
            n = info.filename
            # Remove signatures and source's empty filelist; native .so compression
            # is retained. zipalign and signing occur afterward in the CI workflow.
            if n.upper().startswith("META-INF/") and n.upper().endswith((".SF",".RSA",".DSA",".EC","MANIFEST.MF")):
                continue
            if fixture and (n in ("assets/index.txt","assets/filelist.txt","assets/indexu.txt","assets/filelistu.txt") or n.startswith(("assets/defaults/","assets/update/"))):
                continue
            dst.writestr(copy(info), src.read(n))
        if fixture:
            # AssetCopy treats filelist entries that occur in index as directories.
            assets={"config/qa_fixture.txt":CONFIG,"script/qa_fixture.txt":SCRIPT}
            dirs={"config","script"}
            if native_menu:
                assets.update(native_menu_assets())
                dirs.update(("textures","skin","deck","replay","expansions","fonts"))
            dst.writestr("assets/index.txt","".join(n+"\n" for n in sorted(dirs)))
            dst.writestr("assets/filelist.txt","".join(n+"\n" for n in sorted(dirs)+sorted(assets)))
            dst.writestr("assets/indexu.txt","")
            dst.writestr("assets/filelistu.txt","")
            for name,data in assets.items(): dst.writestr("assets/defaults/"+name,data)
            if native_menu: print("Generated "+str(len(assets))+" synthetic native-UI fixtures; no artwork, card DB, audio or network URLs")
        if mono_root:
            source=[n for n in src.namelist() if n.startswith("assets/assemblies/") and not n.endswith("/")]
            assert len(source)==18 and not any(n.startswith("assemblies/") for n in src.namelist())
            for n in source:
                dst.writestr(n.removeprefix("assets/"),src.read(n),compress_type=zipfile.ZIP_STORED)
            print("PROBE duplicate 18 existing public managed assemblies at root assemblies/; no other managed code changes")
    if expect_extracted:
        with zipfile.ZipFile(base) as src, zipfile.ZipFile(out) as dst:
            assert src.read("AndroidManifest.xml")==dst.read("AndroidManifest.xml")
            for n in libs:
                assert dst.getinfo(n).compress_type==src.getinfo(n).compress_type and dst.read(n)==src.read(n)
            assert not any(n.startswith("assemblies/") for n in dst.namelist())
        print("PASS native compression, all nine exact bytes and binary manifest preserved; no duplicate assemblies")
    print("PASS exact code-only APK; synthetic fixture="+str(fixture)+"; not a playable APK")


class ADB:
    def __init__(self, serial, expect_extracted=False):
        if not re.fullmatch(r"emulator-[0-9]+", serial):
            raise ValueError("Only disposable emulator serial accepted")
        self.serial = serial
        self.expect_extracted=expect_extracted
        self.prefix = ["adb", "-s", serial]

    def run(self, *args, check=True, timeout=90):
        r = subprocess.run(self.prefix + list(args), capture_output=True, timeout=timeout)
        if check and r.returncode:
            raise RuntimeError("ADB command failed: " + args[0] + " / exit " + str(r.returncode) + " / " + (r.stderr or r.stdout).decode("utf-8","replace")[:240])
        return r

    def shell(self, *args, check=True, timeout=90):
        return self.run("shell", shlex.join(args), check=check, timeout=timeout)

    def text(self, *args):
        return self.shell(*args).stdout.decode("utf-8", "replace").strip()

    def exists(self, path):
        return self.shell("run-as",PKG,"test","-f",path,check=False).returncode == 0

    def read(self, path):
        return self.shell("run-as",PKG,"cat",path).stdout

    def install(self, apk):
        result = self.run("install","--no-streaming",str(apk),timeout=180).stdout.decode("utf-8","replace")
        assert "Success" in result, "ADB install did not report Success"
        details = self.text("dumpsys","package",PKG)
        assert re.search(r"primaryCpuAbi=arm64-v8a\b", details), "ARM64 package ABI not assigned"
        print("PASS Android package installed, primaryCpuAbi=arm64-v8a")
        if self.expect_extracted:
            apk_path=self.text("pm","path",PKG).splitlines()[0]
            assert apk_path.startswith("package:/data/app/") and apk_path.endswith("/base.apk")
            libdir=apk_path.removeprefix("package:").removesuffix("/base.apk")+"/lib/arm64"
            for name in ("libmonosgen-2.0.so","libmonodroid.so","libassetcopier.so","libEDOProClient.so"):
                assert self.shell("run-as",PKG,"test","-f",libdir+"/"+name,check=False).returncode==0, "Actual extracted native file missing: "+name
            print("PASS installed nativeLibraryDir contains required extracted .so including Mono")

    def install_instrumentation(self,apk):
        result=self.run("install","--no-streaming",str(apk),timeout=180).stdout.decode("utf-8","replace")
        assert "Success" in result,"Instrumentation APK install failed"
        print("PASS same-signed synthetic framework instrumentation installed")
    def instrument(self,mode):
        out=self.shell("am","instrument","-w","-e","mode",mode,
                       "io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.AssetProbe",
                       timeout=90).stdout.decode("utf-8","replace")
        assert "INSTRUMENTATION_RESULT: result=PASS" in out and "INSTRUMENTATION_RESULT: mode="+mode in out, "Instrumentation failed "+mode+": "+out[-1000:]
        print("PASS framework target-context instrumentation",mode)
    def launch(self):
        self.shell("am","force-stop",PKG)
        # All logs belong to a disposable fresh test emulator.
        self.run("logcat","-c")
        out = self.text("am","start","-W","-n",MAIN)
        assert re.search(r"(?i)status:\s+ok",out), "MainActivity start failed"
        print("PASS real MainActivity entry point launched")

    def dump_ui(self):
        self.shell("uiautomator","dump","/sdcard/dmgx_qa_ui.xml",timeout=30)
        xml = self.run("exec-out","cat","/sdcard/dmgx_qa_ui.xml",timeout=20).stdout
        return ET.fromstring(xml)

    def find_text(self, substring, seconds=60):
        end = time.monotonic()+seconds
        last_texts=[]
        last_error=""
        while time.monotonic()<end:
            try:
                root=self.dump_ui()
                last_texts=[n.get("text","")[:240] for n in root.iter("node") if n.get("text")]
                for n in root.iter("node"):
                    if substring in n.get("text",""):
                        return n
            except (RuntimeError,ET.ParseError,subprocess.TimeoutExpired) as e:
                last_error=str(e)[:200]
            time.sleep(2)
        print("Synthetic UI last texts:", repr(last_texts[:18]), "last dump error:",last_error)
        raise AssertionError("Expected synthetic UI text not observed: " + substring)

    def click(self, text):
        node=self.find_text(text)
        values=re.findall(r"\d+",node.attrib["bounds"])
        assert len(values)==4
        a,b,c,d=map(int,values)
        self.shell("input","tap",str((a+c)//2),str((b+d)//2))

    def dismiss_immersive_intro(self):
        # Only dismiss the standard first-time Android system UI tutorial on
        # this disposable emulator. Do not tap any game or external action.
        try:
            for n in self.dump_ui().iter("node"):
                if n.get("text","").casefold()=="got it" and n.get("package","")=="com.android.systemui":
                    a,b,c,d=map(int,re.findall(r"\d+",n.attrib["bounds"]))
                    self.shell("input","tap",str((a+c)//2),str((b+d)//2))
                    print("Dismissed first-time Android immersive system tutorial on synthetic AVD")
                    time.sleep(2)
                    return
        except (RuntimeError,ET.ParseError,subprocess.TimeoutExpired):
            pass
    def wait_file(self, path, seconds=90):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if self.exists(path):
                return
            time.sleep(1)
        raise AssertionError("Expected app-owned synthetic fixture/checkpoint missing")

    def debug_snapshot(self, label):
        # Only fresh ephemeral public-data test emulator; bound to selected tags
        # and the test package, no general device information collection.
        print("=== SYNTHETIC FAILURE SNAPSHOT", label, "===")
        p=self.shell("pidof",PKG,check=False).stdout.decode("utf-8","replace").strip()
        print("app_pid_present=",bool(p))
        print("asset_checkpoint_exists=",self.exists("files/assets_copied"))
        activities=self.shell("dumpsys","activity","activities",check=False).stdout.decode("utf-8","replace")
        for line in [l for l in activities.splitlines() if PKG in l or "topResumedActivity" in l or "mResumedActivity" in l][-15:]:
            print(line[:300])
        exit_info=self.shell("dumpsys","activity","exit-info",PKG,check=False).stdout.decode("utf-8","replace")
        for line in exit_info.splitlines()[-30:]: print("EXIT_INFO",line[:350])
        crash=self.run("logcat","-b","crash","-d",check=False).stdout.decode("utf-8","replace")
        for line in crash.splitlines()[-35:]: print("CRASH",line[:350])
        for pid in re.findall(r"pid=(\d+)",exit_info)[:4]:
            pidlog=self.run("logcat","-d","--pid="+pid,check=False).stdout.decode("utf-8","replace")
            for line in pidlog.splitlines()[-45:]: print("APP_PID_LOG",line[:350])
        logs=self.run("logcat","-d","-s","AndroidRuntime:E","AssetCopy:V","EDOPro:V","ActivityTaskManager:I","ActivityManager:I","libc:W","NativeBridge:V","Zygote:V","monodroid:V","monodroid-assembly:V","mono:V","mono-embeddinator:V",check=False).stdout.decode("utf-8","replace")
        for line in [l for l in logs.splitlines() if ("AndroidRuntime" in l or "AssetCopy" in l or "EDOPro" in l or PKG in l or "NativeBridge" in l or "Zygote" in l or "libc" in l or "mono" in l.lower())][-75:]:
            print(line[:350])
    def native_launch_observed(self):
        # This proves only the Android activity launch attempt, not native gameplay.
        # A deliberate absence of real game assets can result in a native error.
        end=time.monotonic()+30
        while time.monotonic()<end:
            logs=self.run("logcat","-d","-s","ActivityTaskManager:I","ActivityManager:I").stdout.decode("utf-8","replace")
            if any("START" in row and PKG in row and "EpNativeActivity" in row for row in logs.splitlines()):
                return True
            current=self.text("dumpsys","activity","activities")
            if any(PKG in row and "EpNativeActivity" in row for row in current.splitlines()):
                return True
            time.sleep(2)
        return False


def runtime(serial, api, empty, synthetic, original=None, expect_extracted=False, instrumentation=None, native_menu=None, evidence_dir=None):
    a=ADB(serial,expect_extracted)
    assert a.text("getprop","sys.boot_completed")=="1", "AVD not booted"
    assert int(a.text("getprop","ro.build.version.sdk"))==api
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1", "Not a disposable emulator"
    abi=a.text("getprop","ro.product.cpu.abilist")
    if "x86_64" not in abi or "arm64-v8a" not in abi:
        print(f"UNSUPPORTED_TRANSLATION this AVD reports {abi}; ARM64 APK not installed")
        raise RuntimeError("AVD does not advertise ARM64 translation; device coverage unavailable")
    page_result=a.shell("getconf","PAGESIZE",check=False)
    if page_result.returncode:
        page_result=a.shell("getconf","PAGE_SIZE",check=False)
    page=page_result.stdout.decode("utf-8","replace").strip()
    if not page.isdigit():page="unknown"
    print(f"ACTUAL Android API={api}, ABI={abi}, PAGE={page}; translated x86_64 emulator, NOT physical ARM64")
    assert sha(original or empty)==BASE_SHA
    if original:
        for p in (empty,synthetic):
            with zipfile.ZipFile(p) as z:
                assemblies=[n for n in z.namelist() if n.startswith("assets/assemblies/") and not n.endswith("/")]
                assert len(assemblies)==18
                assert all(z.read(n)==z.read(n.removeprefix("assets/")) and z.getinfo(n.removeprefix("assets/")).compress_type==zipfile.ZIP_STORED for n in assemblies)
        print("PASS experimental root assembly duplicate exact bytes and STORED entries")
    # Require fresh state. Never uninstall anything except the disposable fixture
    # package that this test itself installs.
    assert "package:"+PKG not in a.text("pm","list","packages",PKG).splitlines(), "Test package already installed"
    case_errors=[]
    try:
        a.install(empty)
        a.launch()
        a.find_text("เตรียมข้อมูลเกมไม่สำเร็จ")
        assert not a.exists("files/assets_copied"), "Failed copy wrote success marker"
        print("PASS missing manifest -> failure dialog; no success checkpoint")
        a.click("รายงานตรวจสอบ")
        node=a.find_text("DMGX V27 STARTUP DIAGNOSTICS v1")
        report=node.get("text","")
        for expected in ("version_code=27", f"api={api}",
                         "public_source_revision="+PUBLIC_SOURCE, "asset_checkpoint=missing",
                         "stage=STORAGE_READY", "stage=COPY_REQUESTED", "stage=ASSET_LOADER_OK",
                         "stage=ASSET_COPY_FAILED"):
            assert expected in report, "Diagnostic field missing: "+expected
        assert (f"page_size_bytes={page}" in report if page!="unknown" else re.search(r"page_size_bytes=[1-9]\d*",report)), "No observed runtime page size"
        assert "PRIVATE" not in report and "/data/" not in report and "/storage/" not in report
        print("PASS actual diagnostics preview fields; no paths, loader and copy failure stages")
        a.click("แชร์รายงาน")
        end=time.monotonic()+20
        while time.monotonic()<end:
            if re.search(r"(ChooserActivity|ResolverActivity)",a.text("dumpsys","activity","activities")):
                print("PASS Android share chooser opened; no recipient or send selected")
                break
            time.sleep(1)
        else:
            raise AssertionError("Android share chooser not observed")
        a.shell("input","keyevent","KEYCODE_BACK")
    except (AssertionError,RuntimeError,subprocess.TimeoutExpired) as e:
        print('FAIL empty-code-only case:',str(e))
        case_errors.append('empty-code-only')
        a.debug_snapshot('empty-code-only')
    finally:
        if 'package:'+PKG in a.text('pm','list','packages',PKG).splitlines():
            a.shell("am","force-stop",PKG)
            assert "Success" in a.run("uninstall",PKG).stdout.decode("utf-8","replace")

    # Success case uses a different ephemeral signed package generated from the
    # exact code-only APK plus inert files. No real card/game assets.
    try:
        a.install(synthetic)
        a.launch()
        a.wait_file("files/assets_copied")
        assert a.read("files/assets_copied").strip()==b"27"
        work=a.read("files/working_dir").decode("utf-8").strip()
        assert work in (f"/storage/emulated/0/Android/data/{PKG}/files/EDOPro",
                        f"/data/user/0/{PKG}/files/EDOPro",f"/data/data/{PKG}/files/EDOPro")
        config=work+"/config/qa_fixture.txt"
        script=work+"/script/qa_fixture.txt"
        assert a.native_launch_observed(), "NativeActivity launch attempt not observed"
        print("PASS original NativeActivity launch attempt (NOT gameplay)")
        if instrumentation:
            a.install_instrumentation(instrumentation)
            a.instrument("verify")
            print("PASS first install storage/AssetCopy byte-for-byte and checkpoint=27")
            a.instrument("warm_write")
            a.launch()
            assert a.native_launch_observed(), "Warm launch did not reach native activity"
            a.instrument("warm_verify")
            print("PASS warm checkpoint skips asset recopy")
            a.instrument("remove_script")
            a.launch()
            assert a.native_launch_observed(), "Repair launch did not reach native activity"
            a.instrument("verify")
            print("PASS missing script directory forces repair/recopy with existing checkpoint")
        else:
            assert a.read(config)==CONFIG and a.read(script)==SCRIPT
            print("PASS first install storage/AssetCopy byte-for-byte and checkpoint=27")
            a.shell("am","force-stop",PKG)
            cmd="printf %s " + shlex.quote(SENTINEL.decode()) + " > " + shlex.quote(config)
            a.shell("run-as",PKG,"sh","-c",cmd)
            assert a.read(config)==SENTINEL
            a.launch()
            assert a.native_launch_observed(), "Warm launch did not reach native activity"
            assert a.read(config)==SENTINEL, "Warm checkpoint unexpectedly recopied"
            assert a.read(script)==SCRIPT
            print("PASS warm checkpoint skips asset recopy")
            a.shell("am","force-stop",PKG)
            a.shell("run-as",PKG,"rm","-r",work+"/script")
            assert not a.exists(script)
            a.launch()
            a.wait_file(script)
            assert a.read(script)==SCRIPT and a.read(config)==CONFIG
            assert a.read("files/assets_copied").strip()==b"27"
            print("PASS missing script directory forces repair/recopy with existing checkpoint")
    except (AssertionError,RuntimeError,subprocess.TimeoutExpired) as e:
        print('FAIL synthetic copy case:',str(e))
        case_errors.append('synthetic-copy')
        a.debug_snapshot('synthetic-copy')
    if native_menu:
        try:
            a.shell("am","force-stop",PKG)
            if "package:"+PKG in a.text("pm","list","packages",PKG).splitlines():
                assert "Success" in a.run("uninstall",PKG).stdout.decode("utf-8","replace")
            a.install(native_menu)
            a.launch()
            a.wait_file("files/assets_copied")
            assert a.read("files/assets_copied").strip()==b"27"
            assert a.native_launch_observed(), "Synthetic menu didn't start native activity"
            time.sleep(60)
            assert a.shell("pidof",PKG,check=False).returncode==0, "Synthetic native activity process exited before 60s"
            activities=a.text("dumpsys","activity","activities")
            assert any(("topResumedActivity" in l or "mResumedActivity" in l) and PKG in l and "EpNativeActivity" in l for l in activities.splitlines()), "Native activity not top resumed"
            a.dismiss_immersive_intro()
            # Warm launch skips the startup changelog path and gives a second
            # view of the actual synthetic native menu after asset checkpoint.
            a.launch()
            assert a.native_launch_observed(), "Synthetic native warm launch not observed"
            time.sleep(20)
            a.dismiss_immersive_intro()
            assert a.shell("pidof",PKG,check=False).returncode==0, "Synthetic native warm process exited"
            activities=a.text("dumpsys","activity","activities")
            assert any(("topResumedActivity" in l or "mResumedActivity" in l) and PKG in l and "EpNativeActivity" in l for l in activities.splitlines()), "Native warm activity not top resumed"
            print("PASS synthetic native warm restart after checkpoint")
            # The synthetic proof image contains only locally generated textures,
            # QA labels and licensed code UI. It is not the actual game's artwork.
            png=a.run("exec-out","screencap","-p").stdout
            assert png.startswith(b"\x89PNG\r\n\x1a\n") and len(png)>1000
            if evidence_dir:
                evidence_dir.mkdir(exist_ok=True,parents=True)
                (evidence_dir/f"synthetic-native-screen-API{api}.png").write_bytes(png)
            print("PASS synthetic native activity remains top resumed 60s; screenshot captured, no full-game claim")
        except (AssertionError,RuntimeError,subprocess.TimeoutExpired) as e:
            print("FAIL synthetic native-stage case:",str(e))
            case_errors.append("native-stage")
            a.debug_snapshot("native-stage")
    if case_errors:
        raise AssertionError('Failed independent synthetic gates: '+','.join(case_errors))
    print("PASS synthetic startup/storage/asset copy/diagnostic gate only; NO release gameplay test")


def main():
    p=argparse.ArgumentParser()
    s=p.add_subparsers(dest="mode",required=True)
    prep=s.add_parser("prepare")
    prep.add_argument("base",type=pathlib.Path)
    prep.add_argument("out",type=pathlib.Path)
    prep.add_argument("--empty",action="store_true")
    prep.add_argument("--mono-root",action="store_true")
    prep.add_argument("--base-sha")
    prep.add_argument("--expect-extracted",action="store_true")
    prep.add_argument("--native-menu-fixture",action="store_true")
    run=s.add_parser("runtime")
    run.add_argument("--serial",required=True)
    run.add_argument("--api",type=int,required=True)
    run.add_argument("--empty",type=pathlib.Path,required=True)
    run.add_argument("--synthetic",type=pathlib.Path,required=True)
    run.add_argument("--original",type=pathlib.Path)
    run.add_argument("--base-sha")
    run.add_argument("--source-revision")
    run.add_argument("--expect-extracted",action="store_true")
    run.add_argument("--instrumentation",type=pathlib.Path)
    run.add_argument("--native-menu",type=pathlib.Path)
    run.add_argument("--evidence-dir",type=pathlib.Path)
    args=p.parse_args()
    global BASE_SHA, PUBLIC_SOURCE
    if args.base_sha:
        assert re.fullmatch(r"[0-9a-f]{64}",args.base_sha)
        BASE_SHA=args.base_sha
    if args.mode=="prepare": prepare(args.base,args.out,not args.empty,args.mono_root,args.expect_extracted,args.native_menu_fixture)
    else:
        if args.source_revision:
            assert re.fullmatch(r"[0-9a-f]{40}",args.source_revision)
            PUBLIC_SOURCE=args.source_revision
        runtime(args.serial,args.api,args.empty,args.synthetic,args.original,args.expect_extracted,args.instrumentation,args.native_menu,args.evidence_dir)


if __name__=="__main__":
    main()
