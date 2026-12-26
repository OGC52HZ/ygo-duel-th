#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual pinned EDOPro localhost Best-of-3 protocol regression, synthetic data only."""
import argparse
import struct
import subprocess
import time
from pathlib import Path
from room_host_probe import Create, Test, create, join, ydk, draw_codes

def match_create():
    packet=Create.from_buffer_copy(create())
    packet.info.best_of=3
    return bytes(packet)

def unpack_deck(data):
    n,m=struct.unpack_from("<II",data)
    cards=struct.unpack_from("<"+"I"*(n+m),data,8)
    assert len(data)==8+4*(n+m)
    return list(cards[:n]),list(cards[n:])

def pack_deck(main,side):
    return struct.pack("<"+"I"*(2+len(main)+len(side)),len(main),len(side),*main,*side)

def run_match(fixture,mode,score):
    t=Test()
    try:
        a=t.add("QAHost"); a.send(0x11,match_create())
        t.until(lambda:a.messages(0x12) and a.messages(0x13),"host created")
        assert a.messages(0x13)[-1][0]==0x10
        b=t.add("QAPlayer"); b.send(0x12,join())
        t.until(lambda:b.messages(0x12) and b.messages(0x13),"opponent joined")
        assert b.messages(0x13)[-1][0]==1
        o=t.add("QAObserver");o.send(0x12,join())
        t.until(lambda:o.messages(0x13),"observer joined")
        assert o.messages(0x13)[-1][0]==7
        originals={a:ydk(fixture/"seat0.ydk"),b:ydk(fixture/"seat2.ydk")}
        main, side=unpack_deck(originals[a])
        swapped_main,swapped_side=main[:],side[:]
        swapped_main[0],swapped_side[0]=swapped_side[0],swapped_main[0]
        legal_swap=pack_deck(swapped_main,swapped_side)
        appended=pack_deck(main,side+[900000179])
        assert 900000179 not in main+side
        for p in (a,b):
            p.send(2,originals[p]);p.send(0x22)
        t.until(lambda:any(m[0]==9 for m in a.messages(0x21)) and any(m[0]==0x19 for m in a.messages(0x21)),"both ready")
        a.send(0x25)
        t.until(lambda:all(p.messages(0x15) for p in (a,b,o)) and a.messages(3) and b.messages(3),"first duel hand prompt")
        a.send(3,b"\x02");b.send(3,b"\x01")
        t.until(lambda:a.messages(4),"RPS winner chooses turn")
        a.send(4,b"\x01")
        losers=[b,b] if score=="2-0" else [b,a,b]
        wins={a:0,b:0}
        # Match start counts are captured before waiting for each fresh MSG_START.
        start_target=1
        draw_before={p:0 for p in (a,b)}
        for index,loser in enumerate(losers):
            winner=b if loser is a else a
            t.until(lambda:all(len(p.games(4))>=start_target for p in (a,b,o)) and
                    (len(a.games(11))+len(b.games(11)))>=start_target,"actual new native round")
            t.until(lambda:all(len(draw_codes(p))>=draw_before[p]+5 for p in (a,b)),"actual initial draws")
            actual_sides={p:p.games(4)[-1][1]&1 for p in (a,b)}
            assert set(actual_sides.values())=={0,1}
            own_draw=draw_codes(a)[draw_before[a]:]
            if index==1 and mode=="fixed":
                assert side[0] in own_draw and main[0] not in own_draw, own_draw
                print("PASS legal Side exchange appears in second native starting hand",flush=True)
            draw_before={p:len(draw_codes(p)) for p in (a,b)}
            assert not o.games(11),"observer received active-player prompt"
            prev_win={p:len(p.games(5)) for p in (a,b,o)}
            side_before={p:len(p.messages(7)) for p in (a,b)}
            rematch_before={p:len(p.messages(0xf1)) for p in (a,b)}
            wait_side_before=len(o.messages(8));wait_rematch_before=len(o.messages(0xf2))
            loser.send(0x14)
            t.until(lambda:all(len(p.games(5))>prev_win[p] for p in (a,b,o)),"actual native surrender result")
            for p in (a,b,o):
                assert p.games(5)[-1][1]==actual_sides[winner],p.games(5)[-1].hex()
            wins[winner]+=1
            final=index==len(losers)-1
            if final:
                t.until(lambda:all(len(p.messages(0xf1))>rematch_before[p] for p in (a,b)) and
                        len(o.messages(0xf2))>wait_rematch_before,"actual final match rematch state")
                assert all(len(p.messages(7))==side_before[p] for p in (a,b)),"unexpected fourth/extra side round"
                assert wins[a]==2 and wins[b]==len(losers)-2
                print(f"PASS actual host Best-of-3 result={wins[a]}-{wins[b]} mode={mode} rounds={index+1}",flush=True)
                loser.send(0xf0,b"\x00")
                t.until(lambda:all(p.messages(0x16) or p.closed for p in (a,b,o)),"rematch decline closes match")
                break
            t.until(lambda:all(len(p.messages(7))>side_before[p] for p in (a,b)) and len(o.messages(8))>wait_side_before,
                    "actual Side Deck transition")
            tp_before={p:len(p.messages(4)) for p in (a,b)}
            ready_before={p:len(p.messages(0x15)) for p in (a,b)}
            if index==0:
                error_before=len(a.messages(2))
                a.send(2,appended)
                if mode=="baseline":
                    t.until(lambda:len(a.messages(0x15))>ready_before[a],"old unequal side pool accepted")
                    assert len(a.messages(2))==error_before
                    print("OBSERVED actual old room accepted invalid additional Side ID",flush=True)
                else:
                    t.until(lambda:len(a.messages(2))>error_before,"SIDEERROR for appended ID")
                    assert a.messages(2)[-1][0]==3 and len(a.messages(0x15))==ready_before[a]
                    assert all(len(p.messages(4))==tp_before[p] for p in (a,b))
                    print("PASS actual patched room rejects extra Side ID (SIDEERROR), keeps duelist unready",flush=True)
                    a.send(2,legal_swap)
                    t.until(lambda:len(a.messages(0x15))>ready_before[a],"valid same-pool side accepted")
            else:
                a.send(2,originals[a])
                t.until(lambda:len(a.messages(0x15))>ready_before[a],"restore original same-pool side")
            assert all(len(p.messages(4))==tp_before[p] for p in (a,b)),"turn choice before both side-ready"
            b.send(2,originals[b])
            t.until(lambda:len(b.messages(0x15))>ready_before[b] and len(loser.messages(4))>tp_before[loser],
                    "both side-ready; round loser gets turn choice")
            assert len(winner.messages(4))==tp_before[winner]
            print("PASS actual side-ready and only preceding round loser receives turn selection",flush=True)
            loser.send(4,b"\x01")
            start_target+=1
    finally:
        t.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--binary",type=Path,required=True)
    p.add_argument("--room",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True)
    p.add_argument("--mode",choices=("baseline","fixed"),required=True);x=p.parse_args()
    for score in (("2-0",) if x.mode=="baseline" else ("2-0","2-1")):
        log=x.room/f"server-match-{x.mode}-{score}.log"
        with log.open("w+") as f:
            proc=subprocess.Popen([str(x.binary),"-C",str(x.room),"-r"],stdout=f,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+25
                while time.monotonic()<deadline:
                    f.seek(0)
                    if "QA READY actual original NetServer" in f.read():break
                    if proc.poll() is not None:raise RuntimeError(f"server exited {proc.returncode}")
                    time.sleep(.1)
                else:raise RuntimeError("no server readiness")
                run_match(x.fixture,x.mode,score)
            finally:
                if proc.poll() is None:proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                f.seek(0);print(f.read(),flush=True)
        time.sleep(.75)
if __name__=="__main__":main()
