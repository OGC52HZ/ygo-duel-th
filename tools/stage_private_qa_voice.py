#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Internal QA only: add explicitly assigned user-source speech to a data-only stage.

No rights clearance, APK signing, distribution, media generation, or native code.
Rebuild exact AssetCopy manifests and independently hash every unchanged member.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import wave
import zipfile

EVENTS={f'sound/{n}.wav' for n in (
    'turn_mine','opponent_turn','phase_dp','phase_sp','phase_m1','phase_bp',
    'phase_m2','phase_ep','voice_win','voice_lose')}
VARIANTS=(('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt'))
MANIFESTS={'assets/'+n for _,i,f in VARIANTS for n in (i,f)}
MEDIA=('.so','.dll','.dylib','.exe','.jar','.dex','.apk','.aar','.mp3','.wav','.ogg','.flac','.m4a','.aac','.opus','.wma','.mid','.midi','.mp4','.mkv','.webm','.aiff','.aif','.ape','.caf','.amr')

def hashfile(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def digest(b):return hashlib.sha256(b).hexdigest()

def safe(n):
    p=PurePosixPath(n)
    assert n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and p.as_posix()==n

def inventory(z):
    files=[i.filename for i in z.infolist() if not i.is_dir()]
    assert len(files)==len(set(files)) and z.testzip() is None
    for n in files:safe(n)
    return set(files)

def manifest(z,variant,index,filelist,extra=()):
    prefix='assets/'+variant+'/'
    actual={n[len(prefix):] for n in z.namelist() if not n.endswith('/') and n.startswith(prefix)}
    d=set(z.read('assets/'+index).decode().splitlines())
    f=set(z.read('assets/'+filelist).decode().splitlines())
    assert not actual&d and f==actual|d
    actual|=set(extra)
    for n in actual:
        parent=PurePosixPath(n).parent
        while parent!=PurePosixPath('.'):
            d.add(parent.as_posix());parent=parent.parent
    for n in actual|d:safe(n)
    assert not actual&d
    return actual,d

def wave_info(b):
    with wave.open(io.BytesIO(b)) as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,44100,'NONE')
        frames=w.getnframes()
        assert frames>0 and frames<=44100*10
        pcm=w.readframes(frames);assert len(pcm)==frames*2 and any(pcm)
    return {'bytes':len(b),'sha256':digest(b),'frames':frames}

def stage(data,voice,out):
    with zipfile.ZipFile(data) as d,zipfile.ZipFile(voice) as v:
        dn=inventory(d);vn=inventory(v)
        assert vn==EVENTS and MANIFESTS<=dn
        assert all(not n.lower().endswith(MEDIA) for n in dn)
        assert all(n in MANIFESTS or n.startswith(('assets/defaults/','assets/update/')) for n in dn)
        voice_bytes={n:v.read(n) for n in sorted(vn)}
        vi={n:wave_info(b) for n,b in voice_bytes.items()}
        additions={};stats={}
        for variant,index,filelist in VARIANTS:
            files,dirs=manifest(d,variant,index,filelist,EVENTS)
            p='assets/'+variant+'/'
            for n,b in voice_bytes.items():additions[p+n]=b
            additions['assets/'+index]=('\n'.join(sorted(dirs))+'\n').encode()
            additions['assets/'+filelist]=('\n'.join(sorted(files|dirs))+'\n').encode()
            stats[variant]={'files':len(files),'directories':len(dirs),'voice_files':len(EVENTS)}
        assert (set(additions)&dn)==MANIFESTS
        all_names=dn|set(additions)
        unchanged={}
        with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for n in sorted(all_names):
                b=additions[n] if n in additions else d.read(n)
                assert not b.startswith(b'\x7fELF')
                if n not in additions:unchanged[n]=digest(b)
                i=zipfile.ZipInfo(n,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16
                z.writestr(i,b,compresslevel=6)
        with zipfile.ZipFile(out) as z:
            assert inventory(z)==all_names
            assert all(digest(z.read(n))==h for n,h in unchanged.items())
            assert all(z.read(n)==b for n,b in additions.items())
            expected_audio={'assets/'+variant+'/'+n for variant,_,_ in VARIANTS for n in EVENTS}
            assert {n for n in all_names if n.lower().endswith(MEDIA)}==expected_audio
            for variant,index,filelist in VARIANTS:
                files,dirs=manifest(z,variant,index,filelist)
                assert len(files)==stats[variant]['files'] and len(dirs)==stats[variant]['directories']
                stats[variant]['bytes']=sum(z.getinfo('assets/'+variant+'/'+n).file_size for n in files)
    return {'scope':'PRIVATE_QA_DATA_VOICE_ONLY_NOT_APK_NOT_RELEASE',
            'entries':len(all_names),'unchanged_members_verified':len(unchanged),
            'manifest_replacements':len(MANIFESTS),'voice_occurrences':len(expected_audio),
            'voice_candidates':vi,'variants':stats,'approved_entries':0}

def main():
    if not __debug__:raise SystemExit('Validation must remain enabled')
    p=argparse.ArgumentParser()
    for k in ('data','voice','out','report'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('data-sha','voice-sha'):p.add_argument('--'+k,required=True)
    a=p.parse_args()
    assert 'QA_DATA_VOICE_ONLY' in a.out.name and a.out.suffix=='.zip' and not a.out.exists()
    assert not a.report.exists()
    assert hashfile(a.data)==a.data_sha and hashfile(a.voice)==a.voice_sha
    result=stage(a.data,a.voice,a.out)
    result.update(data_sha256=a.data_sha,voice_sha256=a.voice_sha,
                  output_sha256=hashfile(a.out),archive_bytes=a.out.stat().st_size)
    a.report.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='voice_candidates'},indent=2,sort_keys=True))
if __name__=='__main__':main()
