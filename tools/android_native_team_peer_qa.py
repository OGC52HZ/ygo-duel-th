#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Controlled 1v2 and 2v2 original native Android room start with distinct local peers.
Only disposable translated emulator and authored fixture, not free-for-all or public service.
"""
import argparse, pathlib, re, shlex, struct, sys, time
from PIL import Image, ImageChops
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
    def scenario(n1,n2):
        label=f"native-team-{n1}v{n2}"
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
        write_config(filtered+f"\nteam1count = {n1}\nteam2count = {n2}\nbestOf = 1\n")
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
                assert (info.team1,info.team2,info.best_of,info.start_lp)==(n1,n2,1,8000),"Wrong actual native team configuration"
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
            snap("team-first-idle")
            assert len(active)==1 and active[0]>=n1 and a.text("pidof",smoke.PKG)
            print("PASS Android native team",n1,n2,"all seats Ready/RPS/core start; first active peer",active[0],flush=True)
        finally:
            t.close()
            if forwarded:a.run("forward","--remove","tcp:17911",check=False)
            a.debug_snapshot(label)
            a.shell("am","force-stop",smoke.PKG)
    try:
        scenario(1,2)
        scenario(2,2)
    finally:
        a.shell("am","force-stop",smoke.PKG);write_config(original)
    print("NOT FFA, complete team gameplay, external internet, physical devices, or full database",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",type=pathlib.Path,required=True);x=p.parse_args()
    run(x.serial,x.out)
