#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual native fallback-font A/B. Only authored glyph samples and public OFL fonts."""
import argparse,hashlib,io,pathlib,re,sqlite3,subprocess,tempfile,time,zipfile
from copy import copy
from PIL import Image,ImageChops,ImageOps
import android_gto_locale_overlay_qa as locale
import android_runtime_smoke as smoke
P=pathlib.Path
DESC="QA THAI\nข้อความทดสอบภาษาไทย\nQA JP 日本語\nQA MATH ∗"
FONTS={
 "NotoSansJP-Regular.otf":"645cf03578458c478709fb140ddb5cf0887f33faae28c7df12f029693b54bae1",
 "NotoSansJP-Regular-OFL.txt":"bf606b68f3e5427a7fb07be4c358ea689b4d53dc733dd5a6d1d6a17dc8e7015d",
 "NotoSansMath-Regular.ttf":"8242bd1e55368b27e32455260754cf9aa58f3ad7ea80664b66c21f1b09910d6c",
 "NotoSansMath-Regular-OFL.txt":"075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125"}
DB="assets/defaults/config/languages/Thai/cardsTH.cdb"
CONF="assets/defaults/config/system.conf"
def prepare(base,native,fonts,primary_cpp,out_a,out_b):
 from fontTools.ttLib import TTFont
 # Confirm exact generated embedded primary bytes and selected cmap differences.
 cpp=primary_cpp.read_text()
 primary=bytes(int(x) for x in re.findall(r"\d+",cpp.split("= {",1)[1].split("};",1)[0]))[:-1]
 assert hashlib.sha256(primary).hexdigest()=="b69953e421b7e20ac633214ea248c80f154e7f575beb97886ea00f419e69c939"
 font_data={n:(fonts/n).read_bytes() for n in FONTS}
 assert all(hashlib.sha256(b).hexdigest()==FONTS[n] for n,b in font_data.items())
 maps=[TTFont(io.BytesIO(b)).getBestCmap() for b in (primary,font_data["NotoSansJP-Regular.otf"],font_data["NotoSansMath-Regular.ttf"])]
 assert all(ord(c) not in maps[0] and ord(c) in maps[1] for c in "日本語")
 assert ord("∗") not in maps[0] and ord("∗") not in maps[1] and ord("∗") in maps[2]
 print("PASS exact OFL font hashes and primary/JP/Math cmap controls")
 with tempfile.TemporaryDirectory() as t:
  p=P(t);stage=p/"locale.apk";locale.prepare(base,stage,native)
  with zipfile.ZipFile(stage) as zi:
   dbp=p/"locale.cdb";dbp.write_bytes(zi.read(DB))
   with sqlite3.connect(dbp) as db:
    db.execute("update texts set desc=? where id=?",(DESC,locale.CARD_ID))
    db.commit()
    assert db.execute("select name,desc from texts").fetchone()==("QA CARD 090",DESC)
    assert db.execute("pragma integrity_check").fetchone()==("ok",)
   common={DB:dbp.read_bytes()}
   conf=zi.read(CONF).decode("utf8")
   conf="\n".join(x for x in conf.splitlines() if not re.match(r"^\s*(textfont|fallbackFonts)\s*=",x))
   conf+="\ntextfont = bundled 12\n"
   additions={"fonts/"+n:b for n,b in font_data.items()}
   for ix in ("assets/index.txt","assets/filelist.txt"):
    paths=set(zi.read(ix).decode().splitlines());paths.add("fonts")
    if ix.endswith("filelist.txt"):paths.update(additions)
    common[ix]=("\n".join(sorted(paths))+"\n").encode()
   assert not any("assets/defaults/"+n in zi.namelist() for n in additions)
   for out,fb in [(out_a,'"bundled 12"'),(out_b,'"fonts/NotoSansJP-Regular.otf 12" "fonts/NotoSansMath-Regular.ttf 12" "bundled 12"')]:
    with zipfile.ZipFile(out,"x") as zo:
     for m in zi.infolist():
      n=m.filename;b=common.get(n,zi.read(n))
      if n==CONF:b=(conf+"fallbackFonts = "+fb+"\n").encode()
      zo.writestr(copy(m),b)
     for n,b in additions.items():zo.writestr("assets/defaults/"+n,b,compress_type=zipfile.ZIP_DEFLATED)
  with zipfile.ZipFile(out_a) as a, zipfile.ZipFile(out_b) as b:
   assert a.testzip() is None and b.testzip() is None and set(a.namelist())==set(b.namelist())
   assert [n for n in a.namelist() if a.read(n)!=b.read(n)]==[CONF]
   print("PASS paired authored fixtures differ only in exact fallbackFonts preference")
def capture(serial,apk,out):
 a=smoke.ADB(serial,False);out.mkdir(parents=True,exist_ok=True)
 assert a.text("getprop","ro.build.version.sdk")=="36" and a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
 a.shell("settings","put","secure","immersive_mode_confirmations","confirmed");a.install(apk);a.launch()
 def snap(label):
  p=out/(label+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
  im=Image.open(p).convert("RGB");assert im.size==(1024,640);return im
 def tap(x,y,label,wait=2):
  a.shell("input","tap",str(x),str(y));time.sleep(wait);return snap(label)
 def log():return a.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
 try:
  a.wait_file("files/assets_copied",seconds=90)
  end=time.monotonic()+60
  while time.monotonic()<end:
   if all(x in log() for x in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
   time.sleep(1)
  else:raise AssertionError("Actual native initialization absent")
  assert a.native_launch_observed();time.sleep(8);a.dismiss_immersive_intro()
  im=snap("01-launch");r,g,b=im.getpixel((350,258))
  if b>r+40 and b>g+40:im=tap(562,367,"01-changelog-dismissed")
  end=time.monotonic()+25;stable=0
  while time.monotonic()<end:
   im=snap("01-thai-menu");crop=im.crop((440,373,582,395)).convert("L");seen=[]
   for threshold in (90,120,130):
    m=ImageOps.expand(crop.point(lambda v:0 if v<threshold else 255),border=5,fill=255)
    m=m.resize((m.width*5,m.height*5));buf=io.BytesIO();m.save(buf,format="PNG")
    seen.append(subprocess.run(["tesseract","stdin","stdout","--psm","7","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ "],input=buf.getvalue(),capture_output=True,check=True).stdout.decode().strip())
   stable=stable+1 if any("QA THAI" in x for x in seen) else 0
   if stable>=2:break
   time.sleep(1)
  assert stable>=2,seen
  tap(510,385,"02-editor");tap(901,115,"03-clear");tap(933,90,"04-focus",1)
  a.shell("input","text","QA%sCARD%s090");a.shell("input","keyevent","KEYCODE_ENTER");time.sleep(1)
  a.shell("input","tap","968","115")
  end=time.monotonic()+20;stable=0
  while time.monotonic()<end:
   im=snap("05-result")
   count=sum(g>190 and r<70 and b>130 for r,g,b in im.crop((807,160,856,231)).getdata())
   name=locale.ocr(im,(859,164,1000,185)).upper().replace(" ","")
   stable=stable+1 if count>1800 and "QACARD090" in name else 0
   if stable>=2:break
   time.sleep(1)
  assert stable>=2
  im=tap(830,190,"06-selected",2)
  assert "QACARD090" in locale.ocr(im,(12,314,288,345)).upper().replace(" ","")
  assert sum(g>190 and r<70 and b>130 for r,g,b in im.crop((5,5,192,266)).getdata())>20000
  desc=locale.ocr(im,(12,410,292,505),6).upper();print("Native desc OCR",repr(desc))
  assert "QA THAI" in desc
  im.crop((12,410,292,505)).resize((1120,380)).save(out/"06-desc-enlarged.png")
  assert a.text("pidof",smoke.PKG)
 finally:
  (out/"runtime.log").write_text(log());a.debug_snapshot("font-fallback")
def compare(out_a,out_b):
 a=Image.open(out_a/"06-selected.png").convert("RGB");b=Image.open(out_b/"06-selected.png").convert("RGB")
 assert a.size==b.size==(1024,640)
 assert a.crop((12,314,288,345)).tobytes()==b.crop((12,314,288,345)).tobytes()
 assert a.crop((5,5,192,266)).tobytes()==b.crop((5,5,192,266)).tobytes()
 d=ImageChops.difference(a.crop((12,410,292,505)),b.crop((12,410,292,505)))
 rows=[sum(max(d.getpixel((x,y)))>18 for x in range(d.width)) for y in range(d.height)]
 changed=sum(rows);print("Observed native description changed pixels",changed,"row counts",rows)
 assert changed>30,"No native fallback rendering difference observed"
 print("PASS bounded A/B native pixel difference; exact glyph shape requires independent screenshot review")
def main():
 p=argparse.ArgumentParser();s=p.add_subparsers(dest="mode",required=True)
 q=s.add_parser("prepare")
 for k in ("base","native","fonts","primary-cpp","out-a","out-b"):q.add_argument("--"+k,type=P,required=True)
 q=s.add_parser("capture");q.add_argument("--serial",required=True);q.add_argument("--apk",type=P,required=True);q.add_argument("--out",type=P,required=True)
 q=s.add_parser("compare");q.add_argument("--out-a",type=P,required=True);q.add_argument("--out-b",type=P,required=True)
 a=p.parse_args()
 if a.mode=="prepare":prepare(a.base,a.native,a.fonts,a.primary_cpp,a.out_a,a.out_b)
 elif a.mode=="capture":capture(a.serial,a.apk,a.out)
 else:compare(a.out_a,a.out_b)
if __name__=="__main__":main()
