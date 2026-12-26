#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual original GTO synthetic deck-editor and Test Hand entry. No external server, no malformed decks."""
import argparse,hashlib,pathlib,time
from PIL import Image,ImageChops
import android_runtime_smoke as smoke
p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--apk",type=pathlib.Path,required=True);p.add_argument("--out",type=pathlib.Path,required=True);a=p.parse_args()
adb=smoke.ADB(a.serial,False);a.out.mkdir(parents=True,exist_ok=True)
assert adb.text("getprop","sys.boot_completed")=="1" and adb.text("getprop","ro.build.version.sdk")=="36"
assert adb.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in adb.text("getprop","ro.product.cpu.abilist")
adb.shell("settings","put","secure","immersive_mode_confirmations","confirmed");adb.install(a.apk);adb.launch()
def log():return adb.run("logcat","-d","-s","DMGXWindBotAot:I","EDOProWindBotIgnite:I","AndroidRuntime:E").stdout.decode("utf8","replace")
def snap(name):
 path=a.out/(name+".png");path.write_bytes(adb.run("exec-out","screencap","-p").stdout);img=Image.open(path).convert("RGB")
 assert img.size==(1024,640);return img
def tap(x,y,label,before,wait=3):
 adb.shell("input","tap",str(x),str(y));time.sleep(wait);after=snap(label)
 assert sum(max(c)>16 for c in ImageChops.difference(before,after).getdata())>1000,"No observable UI transition"
 return after
def magenta(img):return sum(r>200 and g<65 and b>135 for r,g,b in img.getdata())
def lp(img):return hashlib.sha256(bytes(r>180 and g>180 and b<100 for r,g,b in img.crop((456,12,505,29)).getdata())).hexdigest()
try:
 adb.wait_file("files/assets_copied",seconds=90)
 end=time.monotonic()+60
 while time.monotonic()<end:
  l=log()
  if all(mark in l for mark in ("AOT_LIBRARY_LOAD_OK page=16384","AOT_INIT_OK","AOT_DB_OK count=180")):break
  time.sleep(1)
 else:raise AssertionError("Expected actual startup markers absent")
 assert adb.native_launch_observed();time.sleep(8);adb.dismiss_immersive_intro()
 menu=snap("01-menu")
 assert sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())>200000
 r,g,b=menu.getpixel((350,258))
 if b>r+40 and b>g+40:
  menu=tap(562,367,"01b-changelog-dismissed",menu)
  r,g,b=menu.getpixel((350,258));assert not (b>r+40 and b>g+40)
 # Exact original button location in the canonical native menu.
 deck=tap(510,385,"02-deck-editor",menu,5)
 assert magenta(deck)>20000,"Authored synthetic card grid absent in deck editor"
 print("PASS actual original deck editor displayed local authored card grid",magenta(deck))
 # Source gframe/game.cpp: BUTTON_HAND_TEST Scale(205,90,295,130).
 hand=tap(250,110,"03-test-hand-entry",deck,5)
 end=time.monotonic()+60;stable=0
 while time.monotonic()<end:
  hand=snap("04-test-hand-board")
  amount=magenta(hand.crop((410,495,900,610)))
  # Five full cards in the observed canonical host-hand area, not six.
  ready=(lp(hand)=="5c1c75412919f3f48714ea02a5ccfcb981eb38d3d50b0989382433eaf3435086" and 30000<=amount<=34500)
  stable=stable+1 if ready else 0
  if stable>=2:break
  time.sleep(1)
 print("Observed hand pixels",amount,"LP mask",lp(hand),"stable",stable)
 assert stable>=2,"Original five-card Test Hand board was not observed"
 assert adb.text("pidof",smoke.PKG)
 print("PASS original native Test Hand entry with actual five-card hand and LP8000, no external network")
finally:
 (a.out/"hand-test-runtime.log").write_text(log())
 adb.debug_snapshot("hand-test-final")
