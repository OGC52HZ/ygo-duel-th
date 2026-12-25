# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual Android local SAF picture import, synthetic fixtures only; disposable AVD."""
import argparse, hashlib, io, pathlib, re, time, zipfile
from copy import copy
from PIL import Image
import android_runtime_smoke as smoke
import android_gameplay_qa as game

PKG=smoke.PKG
ACTION="io.github.edo9300.edopro.intent.action.IMPORT_PICTURES"
ACTIVITY=PKG+"/io.github.edo9300.edopro.PictureImportActivity"
NEW="900000039.png"; OLD="900000000.png"
ORIGINAL=smoke.solid_png(177,254,(238,22,187))
NEWPNG=smoke.solid_png(177,254,(10,200,240))
OVERWRITE=smoke.solid_png(177,254,(230,90,20))

def prepare(base,sha,out):
    game.BASE=sha
    out.mkdir(parents=True,exist_ok=True)
    staged=out/"staged-unsigned.apk"
    final=out/"fixture-unsigned.apk"
    game.prepare(base,staged)
    with zipfile.ZipFile(staged) as src,zipfile.ZipFile(final,"w") as dst:
        for info in src.infolist():
            if info.filename=="assets/defaults/pics/"+NEW:continue
            data=src.read(info)
            if info.filename=="assets/filelist.txt":
                data=data.replace(("pics/"+NEW+"\n").encode(),b"")
            dst.writestr(copy(info),data)
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(final) as z:
        assert z.testzip() is None and z.read("AndroidManifest.xml")==a.read("AndroidManifest.xml")
        assert all(z.read(n)==a.read(n) and z.getinfo(n).compress_type==a.getinfo(n).compress_type for n in a.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so"))
        assert z.read("assets/defaults/pics/"+OLD)==ORIGINAL and "assets/defaults/pics/"+NEW not in z.namelist()
    staged.unlink()
    with zipfile.ZipFile(out/"DMGX-QA-VALID.zip","w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("pics/"+OLD,OVERWRITE);z.writestr("pics/"+NEW,NEWPNG)
    with zipfile.ZipFile(out/"DMGX-QA-INVALID.zip","w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("pics/900000040.png",NEWPNG)
        z.writestr("../config/qa_fixture.txt",b"not authorized fixture content")
    print("PASS synthetic valid ZIP includes an existing ID and missing ID; invalid fixture has disallowed path")

def file_probe(a,mode):
    args=("am","instrument","-w","-e","mode",mode,
          "-e","oldsha",hashlib.sha256(ORIGINAL).hexdigest(),"-e","newsha",hashlib.sha256(NEWPNG).hexdigest(),
          "io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.PictureProbe")
    out=a.shell(*args,timeout=90).stdout.decode("utf8","replace")
    print("PROBE",mode,out.replace("\n"," | ")[:1500])
    assert "INSTRUMENTATION_RESULT: result=PASS" in out and "INSTRUMENTATION_RESULT: mode="+mode in out

def open_shortcut(a):
    # Explicit exact intent from compiled static shortcut; Android starts the
    # actual exported activity rather than invoking import logic directly.
    a.shell("am","force-stop",PKG)
    out=a.text("am","start","-W","-a",ACTION,"-n",ACTIVITY)
    assert re.search(r"(?i)status:\s+ok",out),out
    a.find_text("นำเข้ารูปการ์ดจาก ZIP")
    a.click("เลือกไฟล์ ZIP")
    # Verify the real Android system document picker is the top activity.
    end=time.monotonic()+15
    while time.monotonic()<end:
        if "documentsui" in a.text("dumpsys","activity","activities").lower():break
        time.sleep(1)
    else:raise AssertionError("Android DocumentsUI not observed")

def pick_local(a,name,out):
    try:a.find_text(name,8)
    except AssertionError:
        root=a.dump_ui()
        opts=[n for n in root.iter("node") if any(v in (n.get("content-desc") or "") for v in ("Show roots","Open navigation drawer","Show root"))]
        if opts:
            values=list(map(int,re.findall(r"\d+",opts[0].get("bounds",""))));assert len(values)==4
            x,y=(values[0]+values[2])//2,(values[1]+values[3])//2
            a.shell("input","tap",str(x),str(y))
            a.click("Downloads")
        else:
            # If downloads location is already open, file scanning can be delayed.
            print("Document picker roots control not exposed; waiting for exact fixture name")
        a.find_text(name,30)
    (out/(name+"-picker.png")).write_bytes(a.run("exec-out","screencap","-p").stdout)
    a.click(name)

def screenshot(a,out,name):
    p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
    return Image.open(p).convert("RGB")

def runtime(serial,api,apk,instrument,fixtures,out):
    out.mkdir(parents=True,exist_ok=True)
    a=smoke.ADB(serial,True)
    assert a.text("getprop","sys.boot_completed")=="1"
    assert int(a.text("getprop","ro.build.version.sdk"))==api
    abi=a.text("getprop","ro.product.cpu.abilist")
    assert "x86_64" in abi and "arm64-v8a" in abi
    assert "package:"+PKG not in a.text("pm","list","packages",PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    a.install(apk);a.launch();a.wait_file("files/assets_copied")
    shortcut=a.text("dumpsys","shortcut")
    lines=[l.strip() for l in shortcut.splitlines() if "dmgx_picture_import" in l]
    (out/"registered-static-shortcut.txt").write_text("\n".join(lines))
    print("PASS Android shortcut service registration observed" if lines else "UNVERIFIED Android shortcut service registration; explicit compiled intent tested separately")
    assert a.native_launch_observed()
    a.install_instrumentation(instrument);file_probe(a,"before")
    for name in ("DMGX-QA-VALID.zip","DMGX-QA-INVALID.zip"):
        dest="/sdcard/Download/"+name
        a.run("push",str(fixtures/name),dest);assert a.shell("test","-f",dest,check=False).returncode==0
        # On disposable AVD trigger the ordinary local media index update.
        a.shell("am","broadcast","-a","android.intent.action.MEDIA_SCANNER_SCAN_FILE","-d","file://"+dest,check=False)
    open_shortcut(a);pick_local(a,"DMGX-QA-VALID.zip",out)
    a.find_text("นำเข้าแล้ว 1 รูป",90);a.find_text("รูปเดิมที่ข้าม 1",15)
    screenshot(a,out,"valid-result");a.click("ปิด");file_probe(a,"after")
    print("PASS actual Android SAF selected valid local ZIP, one new and one skipped, app-context exact bytes")
    open_shortcut(a);pick_local(a,"DMGX-QA-INVALID.zip",out)
    a.find_text("นำเข้าไม่สำเร็จ",90);screenshot(a,out,"invalid-result");a.click("ปิด");file_probe(a,"after")
    print("PASS actual Android rejected invalid ZIP, original/new imported files intact, no partial commit")
    # Native search check: screen image from actual native menu, then exact
    # button location established from the pinned 1280x720 QA menu screenshots.
    a.launch();time.sleep(30)
    im=screenshot(a,out,"native-menu")
    if im.width<im.height:
        a.shell("wm","size",f"{im.height}x{im.width}");time.sleep(10);im=screenshot(a,out,"native-menu")
    assert im.size==(1280,720),f"Native menu viewport {im.size}"
    # Require the synthetic green menu background and gray deck button before
    # clicking; never click an unknown screen/real data.
    r,g,b=im.getpixel((1000,300));assert 20<r<110 and 115<g<190 and 90<b<170
    r,g,b=im.getpixel((520,415));assert max(r,g,b)-min(r,g,b)<12 and 90<r<245
    a.shell("input","tap","637","425");time.sleep(20)
    im=screenshot(a,out,"native-deck-imported")
    cyan=sum(r<60 and g>150 and b>180 for r,g,b in im.getdata())
    magenta=sum(r>200 and g<65 and b>135 for r,g,b in im.getdata())
    print("Native screen synthetic magenta pixels",magenta,"cyan imported pixels",cyan)
    assert magenta>5000 and cyan>500, "Native deck image search unverified"
    print("PASS native deck displayed original synthetic magenta and imported cyan card image after restart")
    
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    pr=sp.add_parser("prepare");pr.add_argument("base",type=pathlib.Path);pr.add_argument("--sha",required=True);pr.add_argument("--out",type=pathlib.Path,required=True)
    run=sp.add_parser("run");run.add_argument("--serial",required=True);run.add_argument("--api",type=int,required=True);run.add_argument("--apk",type=pathlib.Path,required=True);run.add_argument("--instrument",type=pathlib.Path,required=True);run.add_argument("--fixtures",type=pathlib.Path,required=True);run.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.sha,a.out)
    else:runtime(a.serial,a.api,a.apk,a.instrument,a.fixtures,a.out)
if __name__=="__main__":main()
