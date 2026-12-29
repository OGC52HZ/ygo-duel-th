#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Controlled 1v2 and 2v2 original native Android room start and active-seat rotation with distinct local peers.
Only disposable translated emulator and authored fixture, not free-for-all or public service.
"""
import argparse, hashlib, pathlib, re, shlex, struct, subprocess, sys, time
from PIL import Image, ImageChops, ImageOps
import android_runtime_smoke as smoke
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"standard_qa"))
from room_host_probe import Test, HostInfo, join

def run(serial,out):
    out.mkdir(parents=True,exist_ok=True);a=smoke.ADB(serial,False)
    assert a.text("getprop","sys.boot_completed")=="1" and a.text("getprop","ro.build.version.sdk")=="36"
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert a.text("getconf","PAGE_SIZE")=="16384" and "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    assert a.exists("files/assets_copied")
    work=a.read("files/working_dir").decode().strip()
    assert work in (f"/storage/emulated/0/Android/data/{smoke.PKG}/files/EDOPro",
                    f"/data/user/0/{smoke.PKG}/files/EDOPro",f"/data/data/{smoke.PKG}/files/EDOPro")
    access=None
    for mode in [("run-as",smoke.PKG),()]:
        probe=a.shell(*mode,"cat",work+"/config/strings.conf",check=False)
        if probe.returncode==0 and b"QA LAN" in probe.stdout:access=mode;break
    assert access is not None,"No permitted debug access to authored QA config"
    config=work+"/config/system.conf"
    original=a.shell(*access,"cat",config).stdout.decode()
    assert "QAPlayer" in original
    def write_config(data):
        a.shell(*access,"sh","-c",f"printf %s {shlex.quote(data)} > {shlex.quote(config)}")
        assert a.shell(*access,"cat",config).stdout.decode()==data
    def scenario(n1,n2,best_of=1,score='2-0'):
        label=f"native-match-{score}" if best_of==3 else f"native-team-{n1}v{n2}"
        def snap(stage):
            p=out/f"{label}-{stage}.png";p.write_bytes(a.run("exec-out","screencap","-p").stdout)
            im=Image.open(p).convert("RGB");assert im.size==(1024,640);return im
        def tap(x,y,stage,prev,wait=2,minimum=1000):
            a.shell("input","tap",str(x),str(y));time.sleep(wait);img=snap(stage)
            assert sum(max(c)>16 for c in ImageChops.difference(prev,img).getdata())>minimum,"Native team UI transition missing "+stage
            return img
        a.shell("am","force-stop",smoke.PKG)
        # These are pinned game_config.inl's native editable defaults, not a
        # patch to engine logic or production config. Other QA settings preserved.
        filtered=re.sub(r"(?m)^\s*(team1count|team2count|bestOf)\s*=.*$","",original)
        write_config(filtered+f"\nteam1count = {n1}\nteam2count = {n2}\nbestOf = {best_of}\n")
        t=Test();forwarded=False
        try:
            a.launch();assert a.native_launch_observed();time.sleep(6)
            menu=snap("menu")
            assert sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())>200000
            r,g,b=menu.getpixel((350,258))
            if b>r+40 and b>g+40:menu=tap(562,367,"dismiss-changelog",menu)
            lan=tap(510,280,"lan",menu)
            create=tap(735,137,"create",lan)
            room=tap(635,505,"empty-room",create)
            a.run("forward","--no-rebind","tcp:17911","tcp:7911");forwarded=True
            peers={}
            for index in range(1,n1+n2):
                p=t.add(f"QATEAM{index}");p.send(0x12,join())
                t.until(lambda:p.messages(0x12) and p.messages(0x13),"actual native team join")
                info=HostInfo.from_buffer_copy(p.messages(0x12)[-1])
                assert (info.team1,info.team2,info.best_of,info.start_lp)==(n1,n2,best_of,8000),"Wrong actual native team configuration"
                seat=p.messages(0x13)[-1][0]&15
                assert seat==index and seat not in peers,"Unexpected native seat assignment"
                peers[seat]=p
            snap("all-peer-seats")
            print("PASS actual native team join",n1,n2,"peer seats",sorted(peers),flush=True)
            for seat,p in peers.items():
                ids=list(range(900000000+45*seat,900000000+45*(seat+1)))
                p.send(2,struct.pack("<"+"I"*(2+len(ids)),40,5,*ids));p.send(0x22)
            first=peers[1]
            t.until(lambda:all(any(m and m[0]==((i<<4)|9) for m in first.messages(0x21)) for i in peers),
                    "all separate native team peers ready")
            ready=tap(490,312,"host-ready",snap("peers-ready"),minimum=100)
            t.until(lambda:any(m and m[0]==9 for m in first.messages(0x21)),"host team ready received by peer")
            rps=tap(555,412,"rps",ready)
            opponent=peers[n1]
            t.until(lambda:all(p.messages(0x15) for p in peers.values()) and opponent.messages(3),"actual native team start/RPS leader")
            opponent.send(3,b"\x02")
            choice=tap(767,527,"host-rps-choice",rps,wait=4)
            started=tap(665,312,"team-start",choice,wait=4)
            t.until(lambda:all(p.games(4) for p in peers.values()),"actual native core starts all separate team clients",30)
            t.until(lambda:any(p.games(11) for p in peers.values()),"actual first active peer gets native idle prompt",30)
            active=[i for i,p in peers.items() if p.games(11)]
            initial_idle=snap("team-first-idle")
            assert len(active)==1 and active[0]>=n1 and a.text("pidof",smoke.PKG)
            print("PASS Android native team",n1,n2,"all seats Ready/RPS/core start; first active peer",active[0],flush=True)
            if best_of==3:
                # Match round loser uses standard side-deck submission; Android
                # host confirms its unchanged deck through the native Side OK.
                p=peers[1]
                own_side=p.games(4)[-1][1]&1
                p.send(0x14)
                t.until(lambda:p.games(5) and p.messages(7),"first match result and actual change-side packet",30)
                assert p.games(5)[-1][1]==1-own_side
                print("PASS native match first round result and side transition",flush=True)
                def wait_side(stage):
                    # The local host may receive the actual per-round replay prompt.
                    # Accept only the known blue bar + white field at the native
                    # save dialog; otherwise look for the native Side OK title.
                    deadline=time.monotonic()+45;replay_saved=False
                    while time.monotonic()<deadline:
                        t.pump(.05);img=snap(f"{stage}-side-screen")
                        rr,gg,bb=img.getpixel((520,208))
                        fr,fg,fb=img.getpixel((540,258))
                        if not replay_saved and bb>rr+20 and bb>gg+20 and min(fr,fg,fb)>210:
                            a.shell("input","tap","615","292");replay_saved=True;time.sleep(2);continue
                        # Actual first-run screenshot showed the exact label;
                        # broad gradient crop dropped its final digit. Mask the
                        # calibrated text area from that observed framebuffer.
                        crop=img.convert("L").crop((609,49,719,70)).resize((880,168),Image.Resampling.LANCZOS)
                        crop=ImageOps.expand(crop.point(lambda v:0 if v<100 else 255),border=20,fill=255)
                        path=out/f"{label}-{stage}-side-button-ocr.png";crop.save(path)
                        ocr=subprocess.run(["tesseract",str(path),"stdout","--psm","7","-c","tessedit_char_whitelist=0123456789"],capture_output=True,text=True,check=True).stdout
                        if ocr.strip()=="1334":
                            magenta=lambda box:sum(r>200 and g<65 and b>135 for r,g,b in img.crop(box).getdata())
                            assert magenta((310,159,799,438))==112640 and magenta((310,560,799,632))==14080 and magenta((310,462,799,534))==0,"Native Side Deck visible authored 40 main / 5 side / 0 extra mask differs"
                            break
                        time.sleep(.8)
                    else:
                        raise AssertionError("Native Side OK label not observed: "+repr(ocr))
                    print("Observed native Side OK label",repr(ocr.strip()),flush=True)
                wait_side('round1')
                # Exact same authored 45-card pool, switch one main and side card.
                ids=list(range(900000045,900000090));ids[0],ids[40]=ids[40],ids[0]
                choices=len(p.messages(4));ready_before=len(p.messages(0x15))
                p.send(2,struct.pack("<"+"I"*(2+len(ids)),40,5,*ids))
                t.until(lambda:len(p.messages(0x15))>ready_before,"peer side submission accepted")
                assert len(p.messages(4))==choices,"Turn-choice before native host side confirmation"
                a.shell("input","tap","665","60")
                t.until(lambda:len(p.messages(4))>choices,"native Side OK confirmed; preceding loser gets turn choice",30)
                snap("after-host-side-ready")
                idle_before=len(p.games(11));p.send(4,bytes([1]))
                t.until(lambda:len(p.games(4))==2 and len(p.games(11))>idle_before,"actual second match duel starts",30)
                snap("second-duel")
                side=p.games(4)[-1][1]&1
                if score=="2-1":
                    # Confirm actual visible surrender button and native hand
                    # after second round starts, then act through Android UI.
                    deadline=time.monotonic()+20
                    while time.monotonic()<deadline:
                        t.pump(.05);board=snap("round2-host-surrender-ready")
                        if board.crop((205,5,295,80)).tobytes()==initial_idle.crop((205,5,295,80)).tobytes() and sum(r>200 and g<65 and b>135 for r,g,b in board.crop((410,495,900,610)).getdata())>=32000:
                            break
                        time.sleep(.5)
                    else:raise AssertionError("Actual native surrender control / hand not ready")
                    a.shell("input","tap","250","42")
                    t.until(lambda:len(p.games(5))==2 and len(p.messages(7))==2,"actual Android surrender produces second round loss and second side transition",30)
                    assert p.games(5)[-1][1]==side and not p.messages(0xf1)
                    print("PASS actual Android host surrendered round two; peer won and deciding third round required",flush=True)
                    wait_side('round2')
                    # Peer restores its own original legal pool; Android side
                    # confirmation must now give the preceding loser (host) choice.
                    ids=list(range(900000045,900000090));choices=len(p.messages(4));ready_before=len(p.messages(0x15))
                    p.send(2,struct.pack("<"+"I"*(2+len(ids)),40,5,*ids))
                    t.until(lambda:len(p.messages(0x15))>ready_before,"second peer side accepted")
                    assert len(p.messages(4))==choices
                    a.shell("input","tap","665","60")
                    deadline=time.monotonic()+25
                    while time.monotonic()<deadline:
                        t.pump(.05);screen=snap("round3-host-choice")
                        # Same native turn-choice dialog as the actual initial RPS.
                        if screen.crop((551,241,779,340)).tobytes()==choice.crop((551,241,779,340)).tobytes():break
                        time.sleep(.5)
                    else:raise AssertionError("Actual host third-round turn-choice dialog not observed")
                    assert len(p.messages(4))==choices,"Peer should not receive host choice"
                    idle_before=len(p.games(11));a.shell("input","tap","665","312")
                    t.until(lambda:len(p.games(4))==3 and len(p.games(11))>idle_before,"actual deciding third duel starts with active peer",30)
                    snap("third-duel")
                    side=p.games(4)[-1][1]&1
                    p.send(0x14)
                    t.until(lambda:len(p.games(5))==3 and p.messages(0xf1),"native deciding match round and rematch state",30)
                    assert p.games(5)[-1][1]==1-side and len(p.messages(7))==2 and a.text("pidof",smoke.PKG)
                    time.sleep(2);snap("final-match-result")
                    print("PASS actual Android native Best-of-three 2-1; two Side OK confirmations, host legitimate round-two surrender, native host chooses round-three order, three starts/results and final rematch state",flush=True)
                    return
                p.send(0x14)
                t.until(lambda:len(p.games(5))==2 and p.messages(0xf1),"native match ends after second win",30)
                assert p.games(5)[-1][1]==1-side and len(p.messages(7))==1 and a.text("pidof",smoke.PKG)
                time.sleep(2);snap("final-match-result")
                print("PASS actual Android native best-of-three 2-0; native Side OK, peer legal same-pool exchange, two actual starts/results and final rematch state",flush=True)
                return

            # Extend startup evidence to actual rotation through every seat.
            # Peer inputs are conventional local normal-duel End Phase actions.
            # Host inputs go through its native UI, with interactability checked.
            cursors={i:0 for i in peers};chains={i:0 for i in peers}
            visits=[];host_turns=set();last_turn=0
            deadline=time.monotonic()+105
            while time.monotonic()<deadline:
                t.pump(.05)
                for i,p in peers.items():
                    prompts=p.games(16)
                    while chains[i]<len(prompts):
                        msg=prompts[chains[i]];chains[i]+=1
                        assert len(msg)>=16 and msg[3]==0 and struct.unpack_from("<I",msg,12)[0]==0,"Unexpected nonempty/forced chain in normal-only fixture"
                        p.send(1,struct.pack("<i",-1))
                turns=len(first.games(40))
                if turns>last_turn:
                    new=[i for i,p in peers.items() if len(p.games(11))>cursors[i]]
                    assert len(new)<=1,"More than one active idle prompt in a team duel"
                    if new:
                        i=new[0];p=peers[i];cursors[i]+=1
                        visits.append(i);last_turn=turns
                        snap(f"turn-{turns}-peer-{i}")
                        print("Observed actual team turn",turns,"peer seat",i,flush=True)
                        if set(visits)==set(range(n1+n2)):
                            # The active conventional peer ends this disposable duel.
                            p.send(0x14)
                            t.until(lambda:all(q.games(5) for q in peers.values()),"all team peers receive legitimate duel result",15)
                            winners={q.games(5)[-1][1] for q in peers.values()}
                            assert len(winners)==1 and a.text("pidof",smoke.PKG)
                            snap("team-result")
                            print("PASS actual Android team rotation",n1,n2,visits,"winner",next(iter(winners)),flush=True)
                            break
                        p.send(1,struct.pack("<i",7))
                    else:
                        img=snap("team-current")
                        ep=hashlib.sha256(img.crop((803,313,847,327)).tobytes()).hexdigest()
                        hand=sum(r>200 and g<65 and b>135 for r,g,b in img.crop((410,495,900,610)).getdata())
                        if ep=="597e707e344065244aa3afd32d1a1354558baaf5d38ac7dc58f79d425a0a1353" and hand>=38000:
                            assert turns not in host_turns
                            host_turns.add(turns);visits.append(0);last_turn=turns
                            img.save(out/f"{label}-turn-{turns}-host.png")
                            print("Observed actual team turn",turns,"native host seat 0, hand pixels",hand,flush=True)
                            a.shell("input","tap","825","320")
                time.sleep(.2)
            else:
                raise AssertionError("Team turn rotation deadline: "+repr((visits,last_turn,len(first.games(40)),cursors,chains)))

        finally:
            t.close()
            if forwarded:a.run("forward","--remove","tcp:17911",check=False)
            a.debug_snapshot(label)
            a.shell("am","force-stop",smoke.PKG)
    try:
        scenario(1,2)
        scenario(2,2)
        scenario(1,1,3)
        scenario(1,1,3,'2-1')
    finally:
        a.shell("am","force-stop",smoke.PKG);write_config(original)
    print("NOT FFA, complete competitive team gameplay, external internet, physical devices, or full database",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",type=pathlib.Path,required=True);x=p.parse_args()
    run(x.serial,x.out)
