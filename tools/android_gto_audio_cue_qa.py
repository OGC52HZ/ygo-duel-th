#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Non-musical calibration pulses for actual emulator output QA; no user audio or music."""
import argparse,array,hashlib,io,json,math,pathlib,struct,subprocess,sys,tempfile,wave,zipfile
from copy import copy
import android_gto_puzzle_solve_qa as puzzle

CUES={"turn_mine":713,"opponent_turn":941,"phase_dp":1187,"phase_sp":1423,"phase_m1":1681,
      "phase_bp":1949,"phase_m2":2237,"phase_ep":2683,"voice_win":3109,"voice_lose":3571,
      "attack":3907,"directattack":4211,"damage":4591}
DETECT={**CUES,"framework_control":4871}
def pulse(freq):
    sample_rate=44100;count=int(.32*sample_rate);fade=int(.012*sample_rate)
    data=array.array("h",(round(9000*min(1,i/fade,(count-1-i)/fade)*math.sin(2*math.pi*freq*i/sample_rate)) for i in range(count)))
    if sys.byteorder!="little":data.byteswap()
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(sample_rate);w.writeframes(data.tobytes())
    return buf.getvalue()
def prepare(base,out,native):
    with tempfile.TemporaryDirectory() as t:
        first=pathlib.Path(t)/"stage.apk";puzzle.prepare(base,first,native)
        add={f"sound/{k}.wav":pulse(f) for k,f in CUES.items()}
        with zipfile.ZipFile(first) as zi,zipfile.ZipFile(out,"w") as zo:
            assert not any("assets/defaults/"+k in zi.namelist() for k in add)
            for m in zi.infolist():
                n=m.filename;b=zi.read(n)
                if n=="assets/defaults/config/system.conf":
                    assert b.count(b"enable_sound = 0")==1 and b.count(b"enable_music = 0")==1
                    assert b"sound_volume" not in b and b"sound_backend" not in b
                    b=b.replace(b"enable_sound = 0",b"enable_sound = 1")+b"\nsound_volume = 100\nsound_backend = SFML\n"
                if n=="assets/filelist.txt":
                    paths=b.decode().splitlines()+list(add);assert len(paths)==len(set(paths))
                    b=("\n".join(sorted(paths))+"\n").encode()
                zo.writestr(copy(m),b)
            for n,b in sorted(add.items()):zo.writestr("assets/defaults/"+n,b)
        with zipfile.ZipFile(first) as zi,zipfile.ZipFile(out) as zo:
            assert zo.testzip() is None
            assert all(zi.read(n)==zo.read(n) for n in zi.namelist() if n not in ("assets/filelist.txt","assets/defaults/config/system.conf"))
            assert set(zo.namelist())-set(zi.namelist())=={"assets/defaults/"+k for k in add}
    print("PASS thirteen distinct non-musical calibration pulses including ordinary attack/damage controls; no music, private voice or original audio")
def spectral_ratio(samples,rate,freq):
    # Goertzel energy normalized by time-domain energy.
    n=len(samples);omega=2*math.pi*freq/rate;coeff=2*math.cos(omega);s1=s2=0.0
    energy=sum(float(x)*x for x in samples)
    if not energy:return 0.0,0.0
    for x in samples:
        s0=x+coeff*s1-s2;s2=s1;s1=s0
    power=s1*s1+s2*s2-coeff*s1*s2
    return power/(n*energy/2),math.sqrt(energy/n)
def analyze(file,report,required):
    with wave.open(str(file),"rb") as w:
        rate=w.getframerate();ch=w.getnchannels();width=w.getsampwidth();frames=w.getnframes()
        assert width==2 and ch in (1,2) and 16000<=rate<=96000
        raw=array.array("h",w.readframes(frames))
    if sys.byteorder!="little":raw.byteswap()
    sample=raw if ch==1 else array.array("h",((raw[i]+raw[i+1])//2 for i in range(0,len(raw),2)))
    win=rate//10;step=win//2;hits={k:[] for k in DETECT}
    max_rms=0
    for start in range(0,len(sample)-win+1,step):
        block=sample[start:start+win];energy=sum(float(x)*x for x in block);rms=math.sqrt(energy/len(block))
        max_rms=max(max_rms,rms)
        if rms<100:continue
        for name,f in DETECT.items():
            ratio,_=spectral_ratio(block,rate,f)
            if ratio>.15:hits[name].append(round(start/rate,3))
    # At least two nearby overlapping windows per detected pulse, not an isolated transient.
    verified={k:[tm for i,tm in enumerate(times[1:],1) if tm-times[i-1]<.08] for k,times in hits.items()}
    result={"qa_only":True,"sample_rate":rate,"channels":ch,"seconds":round(frames/rate,3),"max_rms":round(max_rms,2),
        "captured_sha256":hashlib.sha256(file.read_bytes()).hexdigest(),
        "verified_cue_windows":{k:len(v) for k,v in verified.items()},"first_verified_seconds":{k:v[0] for k,v in verified.items() if v},
        "required":required,"missing":[k for k in required if not verified[k]],
        "limits":"Synthetic calibration frequencies in emulator output, not actual Thai voice or physical speaker."}
    report.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    assert not result["missing"],"Expected actual synthetic sound output not observed"
def audit_fixture(serial,out):
    # Only inspect this disposable game's authored assets on the emulator.
    base="/sdcard/Android/data/io.github.ogc52hz.dmgxduel/files/EDOPro"
    def cmd(*args):
        return subprocess.run(["adb","-s",serial,"shell",*args],capture_output=True,text=True,timeout=25)
    result={}
    for k,f in CUES.items():
        got=cmd("sha256sum",f"{base}/sound/{k}.wav")
        want=hashlib.sha256(pulse(f)).hexdigest()
        actual=got.stdout.split()[0] if got.returncode==0 and got.stdout.split() else ""
        result[k]={"matches":actual==want,"expected":want,"observed":actual,"status":got.returncode}
    config=cmd("cat",f"{base}/config/system.conf")
    options=[line for line in config.stdout.splitlines() if line.split("=",1)[0].strip() in ("enable_sound","enable_music","sound_volume","sound_backend")]
    summary={"asset_matches":sum(v["matches"] for v in result.values()),"asset_total":len(result),"files":result,"effective_config_read":config.returncode==0,"audio_options":options}
    (out/"audio-copied-fixture.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
def main():
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="mode",required=True)
    q=sp.add_parser("prepare");q.add_argument("base",type=pathlib.Path);q.add_argument("out",type=pathlib.Path);q.add_argument("native",type=pathlib.Path)
    q=sp.add_parser("run");q.add_argument("--serial",required=True);q.add_argument("--apk",type=pathlib.Path,required=True);q.add_argument("--out",type=pathlib.Path,required=True)
    q=sp.add_parser("analyze");q.add_argument("capture",type=pathlib.Path);q.add_argument("report",type=pathlib.Path);q.add_argument("--required",nargs="+",choices=tuple(DETECT),default=["framework_control","phase_m1","phase_bp","voice_win","attack"])
    a=p.parse_args()
    if a.mode=="prepare":prepare(a.base,a.out,a.native)
    elif a.mode=="run":
        try:puzzle.run(a.serial,a.apk,a.out)
        finally:audit_fixture(a.serial,a.out)
    else:analyze(a.capture,a.report,a.required)
if __name__=="__main__":main()
