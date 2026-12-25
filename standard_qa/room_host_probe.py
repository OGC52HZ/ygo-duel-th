#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Independent synthetic TCP clients for the isolated actual pinned EDOPro NetServer.
No network destinations other than localhost. Not Android, WAN, GUI or WindBot."""
import argparse,ctypes as C,select,socket,struct,subprocess,time
from pathlib import Path
U8=C.c_uint8;U16=C.c_uint16;U32=C.c_uint32;I32=C.c_int32
class Version(C.Structure):
 _fields_=[("clientMajor",U8),("clientMinor",U8),("coreMajor",U8),("coreMinor",U8)]
class Sizes(C.Structure):
 _fields_=[("minimum",U16),("maximum",U16)]
class DeckSizes(C.Structure):
 _fields_=[("main",Sizes),("extra",Sizes),("side",Sizes)]
class HostInfo(C.Structure):
 _fields_=[("lflist",U32),("rule",U8),("mode",U8),("duel_rule",U8),("no_check_deck_content",U8),("no_shuffle_deck",U8),("start_lp",U32),("start_hand",U8),("draw_count",U8),("time_limit",U16),("duel_flag_high",U32),("handshake",U32),("version",Version),("team1",I32),("team2",I32),("best_of",I32),("duel_flag_low",U32),("forbiddentypes",U32),("extra_rules",U16),("sizes",DeckSizes)]
class Create(C.Structure):
 _fields_=[("info",HostInfo),("name",U16*20),("password",U16*20),("notes",C.c_char*200)]
class Join(C.Structure):
 _fields_=[("version",U16),("gameid",U32),("password",U16*20),("version2",Version)]
assert C.sizeof(HostInfo)==68 and C.sizeof(Create)==348 and C.sizeof(Join)==52
VERSION=Version(41,0,11,0)
def name(s):return s.encode("utf-16le").ljust(40,b"\0")
def create():
 msg=Create();info=msg.info
 info.rule=3;info.no_shuffle_deck=1;info.start_lp=8000;info.start_hand=5;info.draw_count=1;info.time_limit=0
 info.handshake=4043399681;info.version=VERSION;info.team1=1;info.team2=1;info.best_of=1
 info.duel_flag_low=0x2e800;info.sizes=DeckSizes(Sizes(40,60),Sizes(0,15),Sizes(0,15))
 msg.name[:]=[ord(c) for c in "Synthetic QA"]+[0]*8
 return bytes(msg)
def join():
 msg=Join();msg.version2=VERSION
 return bytes(msg)
def ydk(p):
 main=[];side=[];dst=main
 for line in p.read_text().splitlines():
  if line=="!side":dst=side
  elif line.startswith("#"):continue
  elif line.strip():dst.append(int(line))
 assert len(main)==40 and len(side)==5
 return struct.pack("<"+"I"*(2+len(main)+len(side)),len(main),len(side),*main,*side)
class Peer:
 def __init__(self,label):
  self.label=label;self.s=socket.create_connection(("127.0.0.1",17911),timeout=5);self.s.setblocking(False);self.buf=bytearray();self.history=[];self.closed=False
  self.send(0x10,name(label))
 def send(self,typ,payload=b""):
  self.s.sendall(struct.pack("<HB",1+len(payload),typ)+payload)
 def close(self):self.s.close()
 def messages(self,t):return [p for typ,p in self.history if typ==t]
 def games(self,typ):return [p for t,p in self.history if t==1 and p and p[0]==typ]
class Test:
 def __init__(self):self.peers=[]
 def add(self,label):
  p=Peer(label);self.peers.append(p);return p
 def pump(self,seconds=.2):
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   look={p.s:p for p in self.peers if not p.closed}
   if not look:time.sleep(.01);continue
   ready,_,_=select.select(list(look),[],[],max(0,end-time.monotonic()))
   for sock in ready:
    p=look[sock]
    data=sock.recv(65536)
    if not data:p.closed=True;continue
    p.buf.extend(data)
    while len(p.buf)>=2:
     size=struct.unpack_from("<H",p.buf)[0]
     if len(p.buf)<size+2:break
     b=bytes(p.buf[2:size+2]);del p.buf[:size+2]
     if b:p.history.append((b[0],b[1:]))
 def until(self,cond,label,seconds=12):
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   self.pump(.05)
   if cond():return
  detail=[(p.label,[(hex(t),x[:8].hex()) for t,x in p.history[-12:]]) for p in self.peers]
  raise AssertionError(f"timeout: {label}; {detail}")
 def close(self):
  for p in self.peers:p.close()
def draw_codes(p):
 result=[]
 for msg in p.games(90):
  if len(msg)<6:raise AssertionError("invalid draw")
  count=struct.unpack_from("<I",msg,2)[0]
  if len(msg)!=6+8*count:raise AssertionError(f"draw size {len(msg)} count {count}")
  result.extend(struct.unpack_from("<I",msg,6+i*8)[0] for i in range(count))
 return result
def test_room(fixture,mode,attacker):
 t=Test()
 try:
  a=t.add("QAHost");a.send(0x11,create())
  t.until(lambda:a.messages(0x12) and a.messages(0x13),"host create")
  assert a.messages(0x13)[-1][0]==0x10
  b=t.add("QAPlayer");b.send(0x12,join())
  t.until(lambda:b.messages(0x12) and b.messages(0x13),"second join")
  assert b.messages(0x13)[-1][0]==1
  observer=t.add("QAObserver");observer.send(0x12,join())
  t.until(lambda:observer.messages(0x12) and observer.messages(0x13),"observer join")
  assert observer.messages(0x13)[-1][0]==7
  assert a.messages(0x22) and struct.unpack("<H",a.messages(0x22)[-1])[0]==1
  print("PASS actual room host/create, second duelist and overflow observer role, watcher count",flush=True)
  for p,index in ((a,0),(b,2)):
   p.send(2,ydk(fixture/f"seat{index}.ydk"));p.send(0x22)
  t.until(lambda:any(m[0]==9 for m in a.messages(0x21)) and any(m[0]==0x19 for m in a.messages(0x21)),"both decks validated ready")
  a.send(0x25)
  t.until(lambda:all(p.messages(0x15) for p in (a,b,observer)) and a.messages(3) and b.messages(3),"start prompt")
  a.send(3,b"\x02");b.send(3,b"\x01")
  t.until(lambda:a.messages(4),"RPS winner chooses turn")
  a.send(4,b"\x01")
  t.until(lambda:all(p.games(4) for p in (a,b,observer)) and bool(a.games(11) or b.games(11)),"native duel startup/idle prompt")
  assert not observer.games(11)
  t.until(lambda:len(draw_codes(observer))>=10,"observer initial draws")
  ac,bc,oc=draw_codes(a),draw_codes(b),draw_codes(observer)
  assert sum(c!=0 for c in ac)>=5 and sum(c!=0 for c in bc)>=5 and oc and not any(oc), (ac,bc,oc)
  print("PASS actual validated decks and native RPS/start/draw/main prompt; observer draw IDs concealed",flush=True)
  active=a if a.games(11) else b
  opp=b if active==a else a
  observer.send(1,struct.pack("<i",7))
  t.pump(.35);assert not opp.games(11),"observer advanced active turn"
  seen_chain={p:len(p.games(16)) for p in (a,b)}
  active.send(1,struct.pack("<i",7))
  def advance():
   for peer in (a,b):
    prompts=peer.games(16)
    while seen_chain[peer]<len(prompts):
     prompt=prompts[seen_chain[peer]];seen_chain[peer]+=1
     assert len(prompt)>3 and prompt[3]==0,"unexpected forced chain on Normal-only fixture"
     peer.send(1,struct.pack("<i",-1))
   return bool(opp.games(11))
  t.until(advance,"actual active response progresses next turn")
  print("PASS observer response rejected, actual native active response progressed another player turn",flush=True)
  late=t.add("QALate");late.send(0x12,join())
  t.until(lambda:late.messages(0x12) and late.messages(0x13) and late.messages(0x15) and late.messages(0xf0),"late observer catchup")
  assert late.messages(0x13)[-1][0]==7 and not late.games(11)
  t.pump(.25)
  assert not any(draw_codes(late))
  print("PASS actual late observer role and catchup; hidden draw IDs concealed",flush=True)
  invalid=observer if attacker=="observer" else t.add("QAUnjoined")
  invalid.send(0x14)
  if mode=="baseline":
   t.until(lambda:a.games(5) and b.games(5),"expected baseline invalid surrender actually ends duel")
   print(f"OBSERVED BUG actual original room {attacker} invalid surrender ended duel: {a.games(5)[-1].hex()}",flush=True)
  else:
   t.pump(.4);assert not any(p.games(5) for p in (a,b,observer,late)),f"{attacker} surrendered"
   opp.send(0x14)
   t.until(lambda:a.games(5) and b.games(5),"legitimate surrender")
   print(f"PASS patched original room {attacker} cannot surrender, actual participant surrender succeeds",flush=True)
 finally:t.close()
def main():
 p=argparse.ArgumentParser();p.add_argument("--binary",type=Path,required=True);p.add_argument("--room",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);p.add_argument("--mode",choices=("baseline","fixed"),required=True);a=p.parse_args()
 for attacker in ("observer","unjoined"):
  logpath=a.room/f"server-{a.mode}-{attacker}.log"
  with logpath.open("w+") as log:
   proc=subprocess.Popen([str(a.binary),"-C",str(a.room),"-r"],stdout=log,stderr=subprocess.STDOUT)
   try:
    deadline=time.monotonic()+25
    while time.monotonic()<deadline:
     log.seek(0)
     if "QA READY actual original NetServer" in log.read():break
     if proc.poll() is not None:raise RuntimeError(f"server exited with {proc.returncode}")
     time.sleep(.1)
    else:raise RuntimeError("no server readiness")
    test_room(a.fixture,a.mode,attacker)
   finally:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    log.seek(0);print(log.read())
  time.sleep(.6)
if __name__=="__main__":main()
