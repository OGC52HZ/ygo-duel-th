#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Normal LAN room interoperability: actual Android native host, independent local QA peer.
Only disposable API36 emulator, authored card IDs and runner loopback ADB forward.
Not an Internet duel, physical device, or release acceptance test.
"""
import argparse, hashlib, pathlib, re, struct, subprocess, sys, time
from PIL import Image, ImageChops, ImageOps
import android_runtime_smoke as smoke
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"standard_qa"))
from room_host_probe import Test, join, draw_codes

def run(serial,out):
    out.mkdir(parents=True,exist_ok=True);a=smoke.ADB(serial,False)
    assert a.text("getprop","sys.boot_completed")=="1" and a.text("getprop","ro.build.version.sdk")=="36"
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert a.text("getconf","PAGE_SIZE")=="16384"
    assert "arm64-v8a" in a.text("getprop","ro.product.cpu.abilist")
    assert a.exists("files/assets_copied")
    def snap(label):
        p=out/(label+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        im=Image.open(p).convert("RGB");assert im.size==(1024,640);return im
    def delta(before,after,box=None):
        if box:before,after=before.crop(box),after.crop(box)
        return sum(max(c)>16 for c in ImageChops.difference(before,after).getdata())
    def tap(x,y,label,prev,wait=2,minimum=1000):
        a.shell("input","tap",str(x),str(y));time.sleep(wait)
        img=snap(label)
        assert delta(prev,img)>minimum,"Native transition missing: "+label
        return img
    def wait_delta(before,label,box,minimum=120,seconds=20):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            img=snap(label)
            if delta(before,img,box)>minimum:return img
            time.sleep(1)
        raise AssertionError("Native peer seat did not visibly change: "+label)
    t=Test();forwarded=False
    try:
        a.launch();assert a.native_launch_observed();time.sleep(5)
        menu=snap("lan-peer-menu")
        green=sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in menu.getdata())
        assert green>200000,"Expected authored native UI missing"
        r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:menu=tap(562,367,"lan-peer-dismiss-changelog",menu)
        lan=tap(510,280,"lan-peer-lan",menu)
        host=tap(735,137,"lan-peer-create",lan)
        room=tap(635,505,"lan-peer-empty-room",host)
        # The validated AOT native LAN run used the same default 7911.
        # ADB forwards only a dedicated runner localhost port, no remote service.
        a.run("forward","--no-rebind","tcp:17911","tcp:7911");forwarded=True
        peer=t.add("QAREMOTE");peer.send(0x12,join())
        t.until(lambda:peer.messages(0x12) and peer.messages(0x13),"actual Android native room accepted second player")
        assert peer.messages(0x13)[-1][0]==1,"Expected second participant, not spectator"
        seat=(310,221,510,240)
        joined=wait_delta(room,"lan-peer-joined",seat)
        print("PASS independent local peer accepted as seat1; native UI second seat changed",delta(room,joined,seat),flush=True)
        observer=t.add("QAOBSERVER");observer.send(0x12,join())
        t.until(lambda:observer.messages(0x13),"actual third connection observer")
        assert observer.messages(0x13)[-1][0]==7,"Third connection not assigned observer"
        snap("lan-peer-observer-joined")
        print("PASS third independent connection has actual observer seat",flush=True)
        # Exact authored DB has 900000000..900000179. Use the second QA deck's
        # existing distinct 40 main/5 side ID set, with conventional ready actions.
        ids=list(range(900000090,900000135))
        peer.send(2,struct.pack("<"+"I"*(2+len(ids)),40,5,*ids));peer.send(0x22)
        t.until(lambda:any(m and m[0]==0x19 for m in peer.messages(0x21)),"remote deck accepted and seat1 ready")
        ready=tap(490,312,"lan-peer-host-ready",snap("lan-peer-remote-ready"),minimum=100)
        t.until(lambda:any(m and m[0]==0x09 for m in peer.messages(0x21)),"native Android host ready observed by peer")
        rps=tap(555,412,"lan-peer-rps",ready)
        t.until(lambda:peer.messages(0x15) and peer.messages(3),"actual remote RPS prompt")
        peer.send(3,b"\x02")
        # Same native source and coordinates previously measured in real AOT
        # duel: host scissors (3) beats peer rock (2), host selects first.
        first=tap(767,527,"lan-peer-host-rps-choice",rps,wait=4)
        duel=tap(665,312,"lan-peer-duel",first,wait=4)
        t.until(lambda:peer.games(4) and len(draw_codes(peer))>=5,"actual native core started duel and drew peer hand",30)
        assert sum(c!=0 for c in draw_codes(peer))>=5
        t.until(lambda:observer.games(4) and len(draw_codes(observer))>=10,"observer actual initial concealed draws",20)
        assert not any(draw_codes(observer)) and not observer.games(11)
        print("PASS actual observer initial draw IDs concealed and no active-player prompt",flush=True)
        snap("lan-peer-started")
        print("PASS actual Android-hosted native LAN room, two independent clients, valid decks, RPS and native start/draw",flush=True)
        # Host selected second in the observed native turn-choice dialog.
        # The independent runner peer gets the actual first-turn idle prompt.
        t.until(lambda:peer.games(11),"peer first-turn native idle prompt",30)
        first_idle=len(peer.games(11))
        peer_side=peer.games(4)[-1][1]&1
        turns_before=len(peer.games(40))
        chain_cursor=0
        def service_optional_chain():
            nonlocal chain_cursor
            prompts=peer.games(16)
            while chain_cursor<len(prompts):
                msg=prompts[chain_cursor];chain_cursor+=1
                assert len(msg)>=16 and msg[3]==0,"Unexpected forced chain in normal-only QA"
                assert struct.unpack_from("<I",msg,12)[0]==0,"Unexpected activatable card in normal-only QA"
                peer.send(1,struct.pack("<i",-1))
                print("Handled actual empty optional chain prompt",chain_cursor,flush=True)
        def with_chains(condition):
            service_optional_chain()
            return condition()
        peer.send(1,struct.pack("<i",7)) # ordinary End Phase, no effect on other players
        t.until(lambda:with_chains(lambda:len(peer.games(40))>turns_before),"peer End Phase led to next native turn",30)
        # Same synthetic viewport and EP button mask independently validated by
        # the preceding production-equivalent native AI duel. Wait for the
        # actual host hand and stable interactable EP button, not just a delay.
        end=time.monotonic()+45;stable=0
        while time.monotonic()<end:
            t.pump(.05);service_optional_chain()
            img=snap("lan-peer-host-turn2")
            ep=hashlib.sha256(img.crop((803,313,847,327)).tobytes()).hexdigest()
            hand=sum(r>200 and g<65 and b>135 for r,g,b in img.crop((410,495,900,610)).getdata())
            stable=stable+1 if ep=="597e707e344065244aa3afd32d1a1354558baaf5d38ac7dc58f79d425a0a1353" and hand>=38000 else 0
            if stable>=2:break
            time.sleep(1)
        else:
            print("Last native peer message types",[(hex(t),len(m)) for t,m in peer.history[-25:]],"EP hash",ep,"hand pixels",hand,flush=True)
            raise AssertionError("Host second-turn native End Phase not visibly ready")
        print("PASS remote End Phase reached active Android host turn, hand pixels",hand,flush=True)
        a.shell("input","tap","825","320")
        t.until(lambda:with_chains(lambda:len(peer.games(11))>first_idle),"native host End Phase returned idle prompt to peer",30)
        snap("lan-peer-turn3")
        # Legitimate participant surrender ends the authored Single Duel.
        peer.send(0x14)
        t.until(lambda:peer.games(5),"actual native duel result",15)
        result=peer.games(5)[-1];assert len(result)>=2 and result[1]==1-peer_side,result.hex()
        t.until(lambda:observer.games(5),"observer actual native duel result",15)
        assert observer.games(5)[-1][1]==result[1] and not any(draw_codes(observer)) and not observer.games(11)
        print("PASS observer receives exact same winner; all observed hidden draws concealed",flush=True)
        time.sleep(3);result_screen=snap("lan-peer-result")
        assert a.text("pidof",smoke.PKG)
        print("PASS two-way native turn progression and legitimate peer surrender, winner side",result[1],flush=True)
        # Actual previous run shows the native replay-save prompt at the
        # canonical 510,200..818,320 rectangle. Confirm its rendered blue bar
        # and white filename field before clicking the observed save button.
        rr,gg,bb=result_screen.getpixel((520,208))
        fr,fg,fb=result_screen.getpixel((540,258))
        assert bb>rr+20 and bb>gg+20 and min(fr,fg,fb)>210,"Actual replay save dialog not observed"
        work=a.read("files/working_dir").decode().strip()
        assert work in (f"/storage/emulated/0/Android/data/{smoke.PKG}/files/EDOPro",
                        f"/data/user/0/{smoke.PKG}/files/EDOPro",f"/data/data/{smoke.PKG}/files/EDOPro")
        replaydir=work+"/replay";access=None
        for mode in [("run-as",smoke.PKG),()]:
            probe=a.shell(*mode,"ls","-1",replaydir,check=False)
            if probe.returncode==0:access=mode;break
        assert access is not None,"No permitted access to disposable synthetic replay directory"
        def replays():
            return {n for n in a.shell(*access,"ls","-1",replaydir).stdout.decode().splitlines() if re.fullmatch(r"[A-Za-z0-9 _.-]+\.yrp[xX]?",n)}
        before=replays()
        a.shell("input","tap","615","292")
        deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            new=replays()-before
            if new:break
            time.sleep(1)
        assert len(new)==1,"Expected one new native replay file"
        n=next(iter(new));data=a.shell(*access,"cat",replaydir+"/"+n).stdout
        assert len(data)>32 and data[:4] in (b"yrp1",b"yrpX"),"Replay header or size invalid"
        snap("lan-peer-replay-saved")
        print("PASS actual replay save file",n,"bytes",len(data),"SHA256",hashlib.sha256(data).hexdigest(),flush=True)
        # Reopen the actual saved LAN replay after a cold native relaunch.
        # No copied/generated substitute replay; do not pick an ambiguous entry.
        t.close()
        a.run("forward","--remove","tcp:17911",check=False);forwarded=False
        a.launch();assert a.native_launch_observed();time.sleep(7)
        main=snap("lan-peer-replay-restart-menu")
        green=sum(abs(r-76)<=3 and abs(g-158)<=3 and abs(b-114)<=3 for r,g,b in main.getdata())
        assert green>200000,"Native menu not visible after replay save/relaunch"
        rr,gg,bb=main.getpixel((350,258))
        if bb>rr+40 and bb>gg+40:main=tap(562,367,"lan-peer-replay-dismiss-changelog",main)
        names=replays()
        print("Replay directory after relaunch",sorted(names),flush=True)
        assert n in names and names-{n}<={"_LastReplay.yrp","_LastReplay.yrpX"},"Unexpected replay files beyond native autosave and explicit recording"
        assert a.shell(*access,"cat",replaydir+"/"+n).stdout==data,"Replay bytes changed after relaunch"
        # Previously verified original native replay list/selection/load coordinates.
        listing=tap(510,350,"lan-peer-replay-native-list",main,wait=3)
        # The original source game.cpp pins replay list to (230,130) and
        # item height 18. Explicit timestamp and two automatic LastReplay
        # files coexist. OCR each actual native row before selecting; never
        # assume an alphabetical order or silently use an autosave.
        expected="".join(c for c in n if c.isdigit())
        assert len(expected)==14
        matches=[]
        for row in range(8):
            y=130+18*row
            bg=listing.getpixel((557,y+9))
            crop=listing.crop((234,y+1,560,y+17))
            mask=Image.new("L",crop.size)
            mask.putdata([0 if max(abs(c[j]-bg[j]) for j in range(3))>45 else 255 for c in crop.getdata()])
            mask=ImageOps.expand(mask.resize((978,48),Image.Resampling.LANCZOS),border=18,fill=255)
            file=out/f"lan-peer-replay-row{row}-ocr.png";mask.save(file)
            result=subprocess.run(["tesseract",str(file),"stdout","--psm","7","-c","tessedit_char_whitelist=0123456789-"],capture_output=True,text=True,check=True)
            digits="".join(c for c in result.stdout if c.isdigit())
            print("Observed actual replay row",row,repr(digits),flush=True)
            if digits==expected:matches.append(row)
        assert len(matches)==1,"Exact timestamped saved replay row not uniquely observed"
        selected=tap(330,139+18*matches[0],"lan-peer-replay-native-selection",listing,wait=2)
        a.shell("input","tap","740","467")
        deadline=time.monotonic()+40;seen=set()
        turn_hashes={
            "53221e02ba807c89e574dcc3e647db225dc0ca5e161b21141d79615dbe8a8294":1,
            "faf076a52017d2f9de69289b76c0ffebdfaca40792ab0821fd45b61e01e28999":2,
            "afeecdb90b3fd4f92d72ed8be64a586304a41ce6d518b9c5bff5650c7ee77519":3}
        while time.monotonic()<deadline:
            board=snap("lan-peer-replay-playback")
            lp=hashlib.sha256(bytes(r>180 and g>180 and b<100 for r,g,b in board.crop((456,12,505,29)).getdata())).hexdigest()
            turn=hashlib.sha256(bytes(r<65 and g>125 and b>130 and b>r+50 for r,g,b in board.crop((640,15,680,61)).getdata())).hexdigest()
            if lp=="5c1c75412919f3f48714ea02a5ccfcb981eb38d3d50b0989382433eaf3435086" and turn in turn_hashes:
                num=turn_hashes[turn]
                if num not in seen:
                    seen.add(num);board.save(out/f"lan-peer-replay-turn{num}.png")
                    print("Observed actual saved replay turn",num,flush=True)
                if len(seen)>=2 and 3 in seen:break
            time.sleep(.15)
        assert len(seen)>=2 and 3 in seen,"Native replay playback did not show recorded turn progression: "+str(seen)
        assert a.shell(*access,"cat",replaydir+"/"+n).stdout==data and a.text("pidof",smoke.PKG)
        print("PASS exact native LAN replay reopened and rendered recorded turns",sorted(seen),"SHA256",hashlib.sha256(data).hexdigest(),flush=True)
        print("NOT external internet, physical devices, complete competitive gameplay, or full card data",flush=True)
    finally:
        t.close()
        if forwarded:a.run("forward","--remove","tcp:17911",check=False)
        a.debug_snapshot("native-lan-peer")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",type=pathlib.Path,required=True);x=p.parse_args()
    run(x.serial,x.out)
