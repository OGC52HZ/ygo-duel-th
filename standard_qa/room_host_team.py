#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual patched original two-team room server 1v2/2v2 with four distinct TCP peers."""
import argparse,struct,subprocess,time
from pathlib import Path
from room_host_probe import Test,Create,create,join,ydk,draw_codes
def run(fixture,n1,n2):
 t=Test()
 try:
  host=t.add("TeamQA0")
  room=Create.from_buffer_copy(create());room.info.team1=n1;room.info.team2=n2
  host.send(0x11,bytes(room));t.until(lambda:host.messages(0x12) and host.messages(0x13),"create team room")
  assert host.messages(0x13)[-1][0]==0x10
  seats={0:host}
  for i in range(1,n1+n2):
   p=t.add(f"TeamQA{i}");p.send(0x12,join())
   t.until(lambda:p.messages(0x12) and p.messages(0x13),"join team")
   pos=p.messages(0x13)[-1][0]&15
   assert pos<n1+n2 and pos not in seats
   seats[pos]=p
  observer=t.add("TeamQAObserver");observer.send(0x12,join())
  t.until(lambda:observer.messages(0x13),"overflow observer")
  assert observer.messages(0x13)[-1][0]==7
  for index,p in seats.items():p.send(2,ydk(fixture/f"seat{index}.ydk"));p.send(0x22)
  t.until(lambda:all(any(m[0]==(i<<4)|9 for m in host.messages(0x21)) for i in seats),"all distinct team seats decks ready")
  host.send(0x25);t.until(lambda:all(p.messages(0x15) for p in (*seats.values(),observer)) and seats[0].messages(3) and seats[n1].messages(3),"team RPS start")
  seats[0].send(3,b"\x02");seats[n1].send(3,b"\x01")
  t.until(lambda:host.messages(4),"team RPS winner")
  host.send(4,b"\x01")
  t.until(lambda:all(p.games(4) for p in (*seats.values(),observer)),"all team native starts")
  seen_idle={i:0 for i in seats};seen_chain={i:0 for i in seats};visits=[]
  def visit():
   for i,p in seats.items():
    chains=p.games(16)
    while seen_chain[i]<len(chains):
     msg=chains[seen_chain[i]];seen_chain[i]+=1
     assert len(msg)>3 and msg[3]==0,"forced chain"
     p.send(1,struct.pack("<i",-1))
   for i,p in seats.items():
    idle=p.games(11)
    if seen_idle[i]<len(idle):
     msg=idle[seen_idle[i]];seen_idle[i]+=1
     assert msg[1]==(0 if i<n1 else 1),(i,msg[:4].hex())
     visits.append(i)
     assert not observer.games(11)
     if len(set(visits))<len(seats):
      assert len(visits)<10,"not all seats rotating"
      p.send(1,struct.pack("<i",7))
     else:return True
   return False
  t.until(visit,"all physical seats get actual native main prompt",30)
  t.pump(.3);oc=draw_codes(observer);assert oc and not any(oc)
  observer.send(0x14);t.pump(.35);assert not host.games(5),"observer invalid surrender"
  seats[visits[-1]].send(0x14);t.until(lambda:all(p.games(5) for p in seats.values()),"legitimate team member surrender")
  print(f"PASS actual original {n1}v{n2} TCP room with {len(seats)} distinct duelist sockets: validated decks, team RPS/start, all physical seats received legal main prompts {visits}, concealed observer draw IDs, observer surrender denied, participant surrender accepted.",flush=True)
 finally:t.close()
def main():
 p=argparse.ArgumentParser();p.add_argument("--binary",type=Path,required=True);p.add_argument("--room",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);a=p.parse_args()
 for n1,n2 in ((1,2),(2,2)):
  with (a.room/f"server-team-{n1}v{n2}.log").open("w+") as log:
   proc=subprocess.Popen([str(a.binary),"-C",str(a.room),"-r"],stdout=log,stderr=subprocess.STDOUT)
   try:
    for _ in range(250):
     log.seek(0)
     if "QA READY actual original NetServer" in log.read():break
     if proc.poll() is not None:raise RuntimeError(f"server exited {proc.returncode}")
     time.sleep(.1)
    else:raise RuntimeError("server readiness")
    run(a.fixture,n1,n2)
   finally:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    log.seek(0);print(log.read())
  time.sleep(.6)
if __name__=="__main__":main()
