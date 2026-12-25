#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual original patched TCP host: lobby seat rejoin, spectator catch-up, active disconnect.
Independent synthetic fixtures only. No authenticated player resumption capability implied."""
import argparse,socket,struct,subprocess,time
from pathlib import Path
from room_host_probe import Test,create,join,ydk,draw_codes
def drop(p):
 p.s.shutdown(socket.SHUT_RDWR);p.s.close();p.closed=True
def watch(p,n):
 return any(len(m)==2 and struct.unpack("<H",m)[0]==n for m in p.messages(0x22))
def role(p):return p.messages(0x13)[-1][0]&15
def start(t,a,b,fixture):
 for p,index in ((a,0),(b,2)):
  p.send(2,ydk(fixture/f"seat{index}.ydk"));p.send(0x22)
 t.until(lambda:any(m[0]==9 for m in a.messages(0x21)) and any(m[0]==0x19 for m in a.messages(0x21)),"both ready")
 a.send(0x25)
 t.until(lambda:a.messages(3) and b.messages(3),"actual RPS")
 a.send(3,b"\x02");b.send(3,b"\x01")
 t.until(lambda:a.messages(4),"RPS winner")
 a.send(4,b"\x01")
 t.until(lambda:a.games(4) and b.games(4) and a.games(11),"active native turn")
def join_room(t,label,r):
 p=t.add(label);p.send(0x12,join());t.until(lambda:p.messages(0x12) and p.messages(0x13),"join room")
 assert role(p)==r
 return p
def lobby_and_active(fixture,depart):
 t=Test()
 try:
  a=t.add("QAHost");a.send(0x11,create());t.until(lambda:a.messages(0x12) and a.messages(0x13),"create");assert role(a)==0
  b=join_room(t,"QADuelist",1)
  b.send(2,ydk(fixture/"seat2.ydk"));b.send(0x22)
  t.until(lambda:any(m[0]==0x19 for m in a.messages(0x21)),"first peer ready")
  drop(b)
  t.until(lambda:any(m[0]==0x1b for m in a.messages(0x21)),"lobby disconnect frees seat")
  b=join_room(t,"QADuelist",1)
  # Original fresh lobby join must not recover old seat's ready/deck state.
  a.send(2,ydk(fixture/"seat0.ydk"));a.send(0x22)
  t.until(lambda:any(m[0]==9 for m in a.messages(0x21)),"host ready")
  a.send(0x25);t.pump(.3);assert not a.messages(0x15),"rejoined seat kept stale readiness"
  print("PASS actual lobby TCP disconnect released previously ready seat; same-name fresh connection joined free seat but old ready state was not retained",flush=True)
  obs=join_room(t,"QAWatching",7)
  t.until(lambda:watch(a,1),"initial observer count")
  start(t,a,b,fixture)
  t.until(lambda:obs.games(4) and len(draw_codes(obs))>=10,"native observer start")
  assert not any(draw_codes(obs))
  # observer departure must not end duel, and a fresh same-name join gets full public catch-up.
  start_count=len(a.messages(0x22))
  drop(obs)
  t.until(lambda:len(a.messages(0x22))>start_count and watch(a,0),"observer disconnected")
  assert not a.games(5) and not b.games(5)
  obs=join_room(t,"QAWatching",7)
  t.until(lambda:obs.messages(0x15) and obs.messages(0xf0) and obs.games(4),"observer fresh active catch-up")
  t.pump(.25)
  assert obs.messages(0xf0)[0]==b"\x01" and obs.messages(0xf0)[-1]==b"\x00"
  assert len(draw_codes(obs))>=10 and not any(draw_codes(obs)) and not obs.games(11)
  assert not a.games(5) and not b.games(5)
  print("PASS actual spectator disconnect did not end duel; same-name fresh spectator got public catch-up, hidden draws concealed",flush=True)
  # Same name is display text, not session identity. Connecting while original player remains is spectator only.
  impostor=join_room(t,"QADuelist",7)
  t.until(lambda:impostor.messages(0xf0),"same-name duplicate observer")
  assert not impostor.games(11)
  print("PASS actual duplicate display name does not recover or take occupied duel seat",flush=True)
  drop(impostor)
  assert not a.games(5) and not b.games(5)
  leaver,survivor,expected=(b,a,0) if depart=="opponent" else (a,b,1)
  drop(leaver)
  t.until(lambda:survivor.games(5),"disconnect loss native win packet")
  win=survivor.games(5)[-1]
  assert win==bytes([5,expected,4]),win.hex()
  t.until(lambda:survivor.messages(0x16) and survivor.closed,"duel end and TCP server closed")
  # Same-room listener is stopped, and no resume handshake or session token exists.
  for i in range(20):
   try:
    s=socket.create_connection(("127.0.0.1",17911),timeout=.2)
   except OSError:break
   else:s.close();time.sleep(.1)
  else:raise AssertionError("room listener still running after active disconnect")
  print(f"PASS actual active {depart} disconnect ends duel with opponent winner={expected}, reason=4, STOC_DUEL_END and listener closure; active reconnection NOT available by design",flush=True)
 finally:t.close()
def main():
 p=argparse.ArgumentParser();p.add_argument("--binary",type=Path,required=True);p.add_argument("--room",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True);a=p.parse_args()
 for who in ("opponent","host"):
  with (a.room/f"server-disconnect-{who}.log").open("w+") as log:
   proc=subprocess.Popen([str(a.binary),"-C",str(a.room),"-r"],stdout=log,stderr=subprocess.STDOUT)
   try:
    for _ in range(250):
     log.seek(0)
     if "QA READY actual original NetServer" in log.read():break
     if proc.poll() is not None:raise RuntimeError(f"server exited {proc.returncode}")
     time.sleep(.1)
    else:raise RuntimeError("server readiness")
    lobby_and_active(a.fixture,who)
   finally:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
    log.seek(0);print(log.read())
  time.sleep(.6)
if __name__=="__main__":main()
