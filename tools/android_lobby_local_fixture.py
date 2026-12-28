# SPDX-License-Identifier: AGPL-3.0-or-later
"""Original native online lobby display via a runner-owned local HTTP fixture only.
No external matchmaking/duel connection or private resources.
"""
import argparse, json, pathlib, shlex, subprocess, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image, ImageOps
import android_runtime_smoke as smoke

PORT=18480
ROOMS=("OPENROOM","LOCKROOM","LIVEROOM")
def room(i, note, locked=False, started=False):
    return dict(roomid=i,roomname=note,roomnotes=note,needpass=locked,
                istart="start" if started else "wait",roommode=0,team1=1,team2=1,
                best_of=1,duel_flag=0,forbidden_types=0,extra_rules=0,start_lp=8000,
                start_hand=5,draw_count=1,time_limit=180,rule=0,no_check=True,
                no_shuffle=False,banlist_hash=0,main_min=40,main_max=60,
                extra_min=0,extra_max=15,side_min=0,side_max=15,
                users=[dict(name="QAPLAYER")])

def run(serial,out):
    out.mkdir(parents=True,exist_ok=True);a=smoke.ADB(serial,False)
    assert a.text("getprop","sys.boot_completed")=="1"
    assert a.text("getprop","ro.kernel.qemu")=="1" or a.text("getprop","ro.boot.qemu")=="1"
    assert a.text("getconf","PAGE_SIZE")=="16384"
    work=a.read("files/working_dir").decode().strip()
    assert work in (f"/storage/emulated/0/Android/data/{smoke.PKG}/files/EDOPro",
                    f"/data/user/0/{smoke.PKG}/files/EDOPro",f"/data/data/{smoke.PKG}/files/EDOPro")
    access=None
    for mode in [("run-as",smoke.PKG),()]:
        probe=a.shell(*mode,"cat",work+"/config/strings.conf",check=False)
        if probe.returncode==0 and b"QA LAN" in probe.stdout:access=mode;break
    assert access is not None,"No permitted debug access to synthetic test config"
    def read(file):return a.shell(*access,"cat",file).stdout
    def write(file,data):
        a.shell(*access,"sh","-c",f"printf %s {shlex.quote(data)} > {shlex.quote(file)}")
        assert read(file)==data.encode()
    cfg=work+"/config/user_configs.json";system=work+"/config/system.conf"
    assert json.loads(read(work+"/config/configs.json")).get("servers")==[]
    old=json.loads(read(cfg))
    assert old.get("servers")==[] and all(r.get("repo_name")=="GTO QA Transport" for r in old.get("repos",[]))
    a.shell("am","force-stop",smoke.PKG)
    # On this disposable app only, replace prior locally authored repository
    # configuration with a single local server fixture, no externally routed endpoint.
    write(cfg,json.dumps({"repos":[],"urls":[],"servers":[{"name":"GTOQASERVER",
        "address":"127.0.0.1","roomaddress":"127.0.0.1","roomlistport":PORT,
        "duelport":18481,"roomlistprotocol":"http"}]})+"\n")
    raw=read(system).decode()
    write(system,raw+"\nlastServer = GTOQASERVER\nnoClientUpdates = 1\n")
    requests=[]
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!="/api/getrooms":
                self.send_error(404);return
            data=json.dumps({"rooms":[room(1,ROOMS[0]),room(2,ROOMS[1],locked=True),room(3,ROOMS[2],started=True)]}).encode()
            requests.append((self.path,len(data)))
            self.send_response(200);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)
        def log_message(self,fmt,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def snap(name):
        p=out/(name+".png");p.write_bytes(a.run("exec-out","screencap","-p").stdout)
        img=Image.open(p).convert("RGB");assert img.size==(1024,640)
        return img
    def ocr(img,name):
        crop=img.crop((1,115,1023,550)).convert("L")
        crop=ImageOps.autocontrast(crop).resize((3066,1305),Image.Resampling.LANCZOS)
        p=out/(name+"-ocr.png");crop.save(p)
        texts=[]
        for seg in ("6","11"):
            r=subprocess.run(["tesseract",str(p),"stdout","--psm",seg],capture_output=True,text=True,check=True)
            texts.append(r.stdout)
        data="\n".join(texts).upper()
        (out/(name+"-ocr.txt")).write_text(data)
        return "".join(c for c in data if c.isalnum())
    def wait_rooms(label,expected,seconds=18):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            text=ocr(snap(label),label)
            observed={x for x in ROOMS if x in text}
            if observed==set(expected):
                print("PASS actual native room list",label,sorted(observed),flush=True)
                return
            time.sleep(1)
        raise AssertionError(f"{label}: expected {expected}, observed {observed}, OCR={text[:320]}")
    try:
        a.run("reverse",f"tcp:{PORT}",f"tcp:{PORT}")
        a.launch();assert a.native_launch_observed();time.sleep(5)
        menu=snap("lobby-menu")
        r,g,b=menu.getpixel((350,258))
        if b>r+40 and b>g+40:
            a.shell("input","tap","562","367");time.sleep(2)
        a.shell("input","tap","510","245");time.sleep(2)
        snap("lobby-before-refresh")
        a.shell("input","tap","512","587")
        deadline=time.monotonic()+20
        while not requests and time.monotonic()<deadline:time.sleep(1)
        assert requests,"No actual native request to local authored room API"
        print("PASS local room endpoint",requests,flush=True)
        wait_rooms("lobby-open-only",[ROOMS[0]])
        a.shell("input","tap","653","67")
        wait_rooms("lobby-show-locked",[ROOMS[0],ROOMS[1]])
        a.shell("input","tap","653","97")
        wait_rooms("lobby-show-active",ROOMS)
        a.shell("input","tap","653","67")
        wait_rooms("lobby-hide-locked",[ROOMS[0],ROOMS[2]])
        assert a.text("pidof",smoke.PKG)
        print("PASS actual native lobby refresh and locked/active filters from local synthetic HTTP; no join/duel/external service")
    finally:
        (out/"lobby-server-requests.json").write_text(json.dumps(requests)+"\n")
        a.run("reverse","--remove",f"tcp:{PORT}",check=False)
        server.shutdown();server.server_close()
        a.debug_snapshot("native-lobby-fixture")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--serial",required=True);p.add_argument("--out",type=pathlib.Path,required=True);args=p.parse_args()
    run(args.serial,args.out)
