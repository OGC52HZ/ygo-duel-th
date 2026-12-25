# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual native Thai glyph + synthetic theme rendering gate, disposable translated AVD."""
import argparse, hashlib, io, pathlib, re, time, zipfile
from copy import copy
from PIL import Image
import android_runtime_smoke as smoke
import android_gameplay_qa as game

BASE_SHA="3075fb717f58042e6a1e48dbef28528b2af7d4b6b01a00a5773caa52af3a4ead"
THEMES={
    "QAClassic":(40,76,110),
    "QANeonTech":(18,136,126),
    "QASolarMetal":(178,104,29),
}
# Authored generic Thai QA labels only; not a translation of the private game strings.
LABELS={
    2042:"เล่นออนไลน์ (ทดสอบ)",1200:"เล่นกับเพื่อน",1201:"เล่นคนเดียว",
    1202:"ดูรีเพลย์",1204:"จัดเด็ค",1210:"ออกจากเกม",
    2045:"ข้อมูลเกม",1970:"เอฟเฟ็ค",2040:"สแตนด์บายเฟส",
    1297:"ทดสอบมือ",1375:"ตั้งค่าทดสอบมือ",1306:"กลับ",1301:"เด็ค",
    1302:"บันทึก",1303:"บันทึกเป็น",1304:"ล้างเด็ค",1305:"เรียงเด็ค",
    1307:"สับเด็ค",1308:"ลบเด็ค",1273:"ตั้งค่า",2088:"ตั้งค่าเกม",
}
def prepare(base,out):
    game.BASE=BASE_SHA;out.mkdir(parents=True,exist_ok=True)
    staged=out/"stage.apk";final=out/"fixture-unsigned.apk"
    game.prepare(base,staged)
    add={}
    for name,rgb in THEMES.items():
        add[f"skin/{name}/skin.xml"]=b'<?xml version="1.0" encoding="UTF-8"?><Skin><Properties><Fallback skin="EGST_WINDOWS_CLASSIC"/></Properties></Skin>'
        add[f"skin/{name}/textures/bg.png"]=smoke.solid_png(1024,640,rgb)
    olddirs=("skin/QAAmber","skin/QACyan")
    with zipfile.ZipFile(staged) as a,zipfile.ZipFile(final,"w") as z:
        for info in a.infolist():
            p=info.filename;data=a.read(info)
            if any(p.startswith("assets/defaults/"+d+"/") for d in olddirs):continue
            if p=="assets/defaults/config/strings.conf":
                data="".join(f"!system {i} {LABELS.get(i,'QA '+str(i))}\n" for i in range(1,4001)).encode("utf8")
            if p=="assets/defaults/config/system.conf":
                text=data.decode("utf8")
                assert text.count("textfont = bundled 12")==1
                text=text.replace("textfont = bundled 12","textfont = bundled 16")
                text+="\nskin = QAClassic\n"
                data=text.encode("utf8")
            if p in ("assets/index.txt","assets/filelist.txt"):
                paths=[x for x in data.decode().splitlines() if not any(x==d or x.startswith(d+"/") for d in olddirs)]
                for theme in THEMES:
                    paths.extend((f"skin/{theme}",f"skin/{theme}/textures"))
                if p.endswith("filelist.txt"):paths.extend(add)
                assert len(paths)==len(set(paths))
                data="".join(x+"\n" for x in sorted(paths)).encode()
            z.writestr(copy(info),data)
        for p,b in add.items():z.writestr("assets/defaults/"+p,b)
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(final) as z:
        assert z.testzip() is None and z.read("AndroidManifest.xml")==a.read("AndroidManifest.xml")
        assert all(z.read(n)==a.read(n) and z.getinfo(n).compress_type==a.getinfo(n).compress_type for n in a.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so"))
        assert hashlib.sha256(z.read("assets/licenses/DMGX-Thai-Latin-LICENSE.txt")).hexdigest()=="075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125"
        assert "ตั้งค่า" in z.read("assets/defaults/config/strings.conf").decode("utf8")
    staged.unlink()
    print("PASS generated authored Thai labels + three distinct original synthetic backgrounds, exact prior native bytes and OFL license")

def sha(b):return hashlib.sha256(b).hexdigest()
def probe(a,mode,oldsha,newsha,old,new):
    r=a.shell("am","instrument","-w","-e","mode",mode,"-e","oldsha",oldsha,"-e","newsha",newsha,"-e","oldtheme",old,"-e","newtheme",new,
        "io.github.ogc52hz.dmgxqa.instrument/io.github.ogc52hz.dmgxqa.instrument.ThaiThemeProbe",timeout=90)
    s=r.stdout.decode("utf8","replace");print("PROBE",mode,s.replace("\n"," | ")[:1000])
    assert "INSTRUMENTATION_RESULT: result=PASS" in s and "INSTRUMENTATION_RESULT: mode="+mode in s
def screenshot(a,out,name):
    p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
    return Image.open(p).convert("RGB")
def color_fraction(img,rgb):
    # Independently sample outside centered native menu; no OCR or guessing.
    hits=total=0
    for y in range(50,img.height-35,10):
        for x in list(range(20,int(img.width*.30),12))+list(range(int(img.width*.70),img.width-20,12)):
            total+=1
            pixel=img.getpixel((x,y))
            if all(abs(p-c)<=10 for p,c in zip(pixel,rgb)):hits+=1
    return hits/max(1,total)
def runtime(serial,api,apk,instrument,out):
    out.mkdir(parents=True,exist_ok=True);a=smoke.ADB(serial,True)
    assert a.text("getprop","sys.boot_completed")=="1" and int(a.text("getprop","ro.build.version.sdk"))==api
    abi=a.text("getprop","ro.product.cpu.abilist");assert "x86_64" in abi and "arm64-v8a" in abi
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    with zipfile.ZipFile(apk) as z:original=z.read("assets/defaults/config/system.conf")
    assert original.count(b"skin = QAClassic\n")==1
    expected={t:sha(original.replace(b"skin = QAClassic\n",("skin = "+t+"\n").encode())) for t in THEMES}
    a.install(apk);a.install_instrumentation(instrument);a.launch();a.wait_file("files/assets_copied")
    assert a.read("files/assets_copied").strip()==b"27" and a.native_launch_observed()
    time.sleep(10);probe(a,"seed",expected["QAClassic"],expected["QAClassic"],"QAClassic","QAClassic")
    errors=[]
    last="QAClassic"
    for index,(theme,rgb) in enumerate(THEMES.items()):
        if index:probe(a,"switch",expected[last],expected[theme],last,theme)
        a.launch();assert a.native_launch_observed();time.sleep(20)
        im=screenshot(a,out,theme)
        if im.width<im.height:
            a.shell("wm","size",f"{im.height}x{im.width}");time.sleep(10);im=screenshot(a,out,theme)
        assert im.size==(1280,720),f"unexpected native viewport {im.size}"
        frac=color_fraction(im,rgb);print("Native theme expected RGB",theme,rgb,"fraction",round(frac,4))
        if frac<.30:errors.append(theme+" actual native pixels differ")
        else:print("PASS actual native synthetic background",theme)
        # This verification also ends the previous native activity; no OCR.
        probe(a,"verify",expected[theme],expected[theme],theme,theme)
        last=theme
    # Observe a Thai native deck UI with additional test labels. Known synthetic
    # menu coordinates at this actual viewport from pinned prior successful QA.
    if not errors:
        a.launch();assert a.native_launch_observed();time.sleep(20)
        im=screenshot(a,out,"Thai-main-before-deck")
        assert im.size==(1280,720) and color_fraction(im,THEMES[last])>.30
        r,g,b=im.getpixel((520,415));assert max(r,g,b)-min(r,g,b)<15 and 80<r<245,"deck button not visibly present at expected location"
        a.shell("input","tap","637","425");time.sleep(15)
        im=screenshot(a,out,"Thai-native-deck")
        pink=sum(r>200 and g<65 and b>135 for r,g,b in im.getdata())
        assert pink>5000,"synthetic deck UI not observed"
        print("PASS actual native synthetic deck UI pixels; Thai glyph appearance requires visual review")
    else:raise AssertionError("Theme pixel gates differed: "+", ".join(errors))
    print("PASS synthetic theme config preservation and actual native pixels; not actual user skins or gameplay")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    prep=sp.add_parser("prepare");prep.add_argument("base",type=pathlib.Path);prep.add_argument("--out",type=pathlib.Path,required=True)
    run=sp.add_parser("run");run.add_argument("--serial",required=True);run.add_argument("--api",type=int,required=True);run.add_argument("--apk",type=pathlib.Path,required=True);run.add_argument("--instrument",type=pathlib.Path,required=True);run.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out)
    else:runtime(a.serial,a.api,a.apk,a.instrument,a.out)
if __name__=="__main__":main()
