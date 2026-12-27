#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fresh-install A/B native glyph QA with 20 generic Unicode codepoints, no private card text."""
import argparse, hashlib, io, pathlib, re, tempfile, time, zipfile
from copy import copy
from PIL import Image, ImageChops
import android_runtime_smoke as smoke
import android_windbot_modern_qa as modern
LABELS={2042:"★ ☆ ● ○ ∞",1200:"↑ ← ↓ → ∗",1201:"━ ・ ＋ － −",1202:"獣 戦 士 「 」",1204:"จัดเด็ค",1210:"ออกจากเกม"}
FONT_HASHES={
 "NotoSansJP-Regular.otf":"645cf03578458c478709fb140ddb5cf0887f33faae28c7df12f029693b54bae1",
 "NotoSansJP-Regular-OFL.txt":"bf606b68f3e5427a7fb07be4c358ea689b4d53dc733dd5a6d1d6a17dc8e7015d",
 "NotoSansMath-Regular.ttf":"8242bd1e55368b27e32455260754cf9aa58f3ad7ea80664b66c21f1b09910d6c",
 "NotoSansMath-Regular-OFL.txt":"075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125"}
def sha(b):return hashlib.sha256(b).hexdigest()
def prepare(base,out,native,fontdir):
    out.mkdir(parents=True,exist_ok=True)
    fontfiles={f"fonts/{name}":(fontdir/name).read_bytes() for name in FONT_HASHES}
    assert all(sha(data)==FONT_HASHES[path.split("/")[1]] for path,data in fontfiles.items())
    with tempfile.TemporaryDirectory() as t:
        prior=pathlib.Path(t)/"stage.apk";modern.prepare(base,prior,native)
        with zipfile.ZipFile(prior) as zi:
            for mode in ("primary-only","fallback"):
                nout=out/(mode+"-unsigned.apk")
                with zipfile.ZipFile(nout,"w") as zo:
                    for m in zi.infolist():
                        n=m.filename;b=zi.read(n)
                        if n=="assets/defaults/config/strings.conf":
                            lines=b.decode().splitlines()
                            for k,v in LABELS.items():
                                pre=f"!system {k} ";assert sum(x.startswith(pre) for x in lines)==1
                                lines=[pre+v if x.startswith(pre) else x for x in lines]
                            b=("\n".join(lines)+"\n").encode()
                        elif n=="assets/defaults/config/system.conf":
                            assert b.count(b"textfont = bundled 12")==1 and b.count(b'fallbackFonts = "bundled 12"')==1
                            b=b.replace(b"textfont = bundled 12",b"textfont = bundled 20")
                            cfg=b'fallbackFonts = "fonts/NotoSansJP-Regular.otf 20" "fonts/NotoSansMath-Regular.ttf 20" "bundled 20"' if mode=="fallback" else b'fallbackFonts = "bundled 20"'
                            b=b.replace(b'fallbackFonts = "bundled 12"',cfg)
                        elif n=="assets/filelist.txt" and mode=="fallback":
                            paths=b.decode().splitlines()+list(fontfiles)
                            assert len(paths)==len(set(paths));b=("\n".join(sorted(paths))+"\n").encode()
                        zo.writestr(copy(m),b)
                    if mode=="fallback":
                        for n,b in fontfiles.items():zo.writestr("assets/defaults/"+n,b)
                with zipfile.ZipFile(nout) as zo:
                    assert zo.testzip() is None
                    assert all(zi.read(n)==zo.read(n) for n in zi.namelist() if n.startswith("lib/arm64-v8a/") or n=="AndroidManifest.xml")
        with zipfile.ZipFile(out/"primary-only-unsigned.apk") as a,zipfile.ZipFile(out/"fallback-unsigned.apk") as b:
            assert set(b.namelist())-set(a.namelist())=={"assets/defaults/"+n for n in fontfiles}
            assert all(a.read(n)==b.read(n) for n in a.namelist() if n not in ("assets/defaults/config/system.conf","assets/filelist.txt"))
            assert a.read("assets/defaults/config/strings.conf")==b.read("assets/defaults/config/strings.conf")
    print("PASS controlled fixture pair: same native libraries and labels, only fallback fonts and manifest/config differ")
def run(serial,dir,out):
    a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
    assert a.text("getprop","ro.build.version.sdk")=="36" and a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    a.shell("settings","put","secure","immersive_mode_confirmations","confirmed")
    assert "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
    def snap(name):
        p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        im=Image.open(p).convert("RGB");assert im.size==(1024,640);return im
    def log():
        return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
    captures=[]
    try:
        for mode in ("primary-only","fallback"):
            a.install(dir/(mode+".apk"));a.launch();a.wait_file("files/assets_copied",seconds=90)
            limit=time.monotonic()+60
            while time.monotonic()<limit:
                l=log()
                if all(x in l for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
                time.sleep(1)
            else:raise AssertionError("Native init not observed")
            assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
            im=snap(mode+"-initial");r,g,b=im.getpixel((350,258))
            if b>r+40 and b>g+40:a.shell("input","tap","562","367");time.sleep(3)
            im=snap(mode+"-menu");time.sleep(1);im2=snap(mode+"-stable")
            assert sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in im.getdata())>200000
            box=(381,230,639,435)
            assert ImageChops.difference(im.crop(box),im2.crop(box)).getbbox() is None
            captures.append(im2);(out/(mode+"-runtime.log")).write_text(log())
            if mode=="primary-only":
                # A fresh install rather than upgrade is essential; only this disposable emulator.
                q=a.run("uninstall",smoke.PKG).stdout.decode("utf8","replace")
                assert "Success" in q and "package:"+smoke.PKG not in a.text("pm","list","packages",smoke.PKG).splitlines()
        rows=[]
        for i in range(6):
            box=(395,231+35*i,625,259+35*i)
            diff=ImageChops.difference(captures[0].crop(box),captures[1].crop(box))
            count=sum(max(c)>16 for c in diff.getdata());rows.append(count)
        print("Observed native per-row glyph pixel differences",rows)
        assert all(n>100 for n in rows[:4]),"Expected four fallback-dependent symbol rows to change"
        assert all(n==0 for n in rows[4:]),"Independent Thai control labels should remain identical"
        print("PASS native fallback-dependent symbol row changes with unchanged Thai controls; individual glyph shapes require independent screenshot review")
    finally:
        (out/"font-fallback-final.log").write_text(log());a.debug_snapshot("font-fallback-final")
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path);q.add_argument("fontdir",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--dir",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native,a.fontdir)
    else:run(a.serial,a.dir,a.out)
if __name__=="__main__":main()
