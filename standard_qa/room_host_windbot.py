#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual official managed WindBot peer against actual original synthetic room host."""
import argparse,struct,subprocess,time
from pathlib import Path
from room_host_probe import Test,create,ydk
def main():
 p=argparse.ArgumentParser();p.add_argument("--binary",type=Path,required=True);p.add_argument("--room",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);p.add_argument("--windbot-dll",type=Path,required=True);p.add_argument("--windbot-assets",type=Path,required=True);a=p.parse_args()
 serverlog=a.room/"server-windbot.log";botlog=a.room/"windbot.log"
 with serverlog.open("w+") as sl,botlog.open("w+") as bl:
  server=subprocess.Popen([str(a.binary),"-C",str(a.room),"-r"],stdout=sl,stderr=subprocess.STDOUT)
  bot=None;t=Test()
  try:
   for _ in range(250):
    sl.seek(0)
    if "QA READY actual original NetServer" in sl.read():break
    if server.poll() is not None:raise RuntimeError("server exited")
    time.sleep(.1)
   else:raise RuntimeError("server readiness")
   host=t.add("QAHostWindBot");host.send(0x11,create())
   t.until(lambda:host.messages(0x12) and host.messages(0x13),"create WindBot room")
   assert host.messages(0x13)[-1][0]==0x10
   bot=subprocess.Popen(["dotnet",str(a.windbot_dll),"Host=127.0.0.1","Port=17911","Version=720937","Name=QAWindBot","Deck=MokeyMokey","DeckFile="+str(a.fixture/"seat2.ydk"),"DbPath="+str(a.room/"cards.cdb"),"AssetPath="+str(a.windbot_assets),"Chat=false","Hand=1","Debug=true"],cwd=a.room,stdout=bl,stderr=subprocess.STDOUT)
   t.until(lambda:any(m[0]==0x19 for m in host.messages(0x21)),"actual managed bot join, upload and ready",30)
   assert bot.poll() is None
   host.send(2,ydk(a.fixture/"seat0.ydk"));host.send(0x22)
   t.until(lambda:any(m[0]==9 for m in host.messages(0x21)),"host ready")
   host.send(0x25);t.until(lambda:host.messages(3),"real RPS prompt")
   host.send(3,b"\x02");t.until(lambda:host.messages(4),"actual bot RPS response")
   host.send(4,b"\x01");t.until(lambda:host.games(4) and host.games(11),"host native first turn")
   seen=len(host.games(16))
   host.send(1,struct.pack("<i",7))
   def respond_optional():
    nonlocal seen
    prompts=host.games(16)
    while seen<len(prompts):
     prompt=prompts[seen];seen+=1
     assert len(prompt)>3 and prompt[3]==0,"unexpected forced chain"
     host.send(1,struct.pack("<i",-1))
    return True
   t.until(lambda:respond_optional() and any(900000090<=struct.unpack_from("<I",m,1)[0]<900000130 for m in host.games(60) if len(m)>=5) and host.games(61),"real WindBot makes native Normal Summon",30)
   t.until(lambda:respond_optional() and len(host.games(11))>=2,"actual WindBot completes turn and host gets next main",30)
   assert bot.poll() is None
   assert host.games(110) and any(len(m)==6 and m[1]==0 and struct.unpack_from("<I",m,2)[0]==1200 for m in host.games(91)), "bot direct attack/damage not verified"
   host.send(0x14);t.until(lambda:host.games(5),"legitimate host surrender after real bot action")
   print("PASS actual official WindBot managed process joined, uploaded synthetic deck, ready, RPS, Normal Summon, direct attack causing 1200 LP damage and completed turn; original native host received next prompt. NOT Android AI or every executor.",flush=True)
  finally:
   t.close()
   for proc in (bot,server):
    if proc and proc.poll() is None:
     proc.terminate()
     try:proc.wait(timeout=5)
     except subprocess.TimeoutExpired:proc.kill();proc.wait()
   for l in (sl,bl):l.seek(0);print(l.read())
if __name__=="__main__":main()
