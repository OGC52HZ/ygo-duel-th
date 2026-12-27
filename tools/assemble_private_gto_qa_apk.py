#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Assemble an UNSIGNED, private GTO resource QA APK from exact same-run code and QA assets.

Never signs, installs, publishes, accepts legal agreements, or grants rights.
Require the known pending private provenance ledger; output cannot be release-named.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sqlite3
import struct
import wave
import zipfile
from copy import copy

NATIVE={'libEDOProClient.so','libocgcore.so','libassetcopier.so','libdmgx_ffa.so',
        'libwindbotaot.so','libe_sqlite3.so','libdmgx_wb_bridge.so','libopenal.so'}
MANIFESTS={'assets/index.txt','assets/indexu.txt','assets/filelist.txt','assets/filelistu.txt'}
VARIANTS=(('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt'))
VOICE={f'sound/{name}.wav' for name in ('turn_mine','opponent_turn','phase_dp','phase_sp',
       'phase_m1','phase_bp','phase_m2','phase_ep','voice_win','voice_lose')}
MEDIA=('.mp3','.wav','.ogg','.flac','.m4a','.aac','.opus','.wma','.mid','.midi',
       '.mp4','.mkv','.webm','.aiff','.aif','.ape','.caf','.amr','.so','.dll','.dylib','.exe','.jar','.dex','.apk','.aar')
REQUIRED={'AndroidManifest.xml','classes.dex','resources.arsc'}
DEFAULT_ANCHORS={'config/system.conf','config/strings.conf','config/languages/Thai/strings.conf',
 'config/languages/Thai/cardsTH.cdb','expansions/cards.cdb','script/constant.lua',
 'script/utility.lua','script/cards_specific_functions.lua','script/proc_normal.lua','WindBot/bots.json'}

def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def safe(name):
    p=PurePosixPath(name.rstrip('/'))
    assert name and not p.is_absolute() and '..' not in p.parts and '\\' not in name
    assert p.as_posix()==name.rstrip('/'),name
def files(z):
    names=z.namelist()
    assert len(names)==len(set(names)) and z.testzip() is None
    for name in names:safe(name)
    return {n for n in names if not n.endswith('/')}
def asset_payload(n):
    return n in MANIFESTS or n.startswith(('assets/defaults/','assets/update/'))
def signature_file(n):
    return n.upper().startswith('META-INF/') and n.upper().endswith(('.SF','.RSA','.DSA','.EC','MANIFEST.MF'))
def elf64_arm64(b):
    assert len(b)>=64 and b[:6]==b'\x7fELF\x02\x01'
    assert struct.unpack_from('<H',b,18)[0]==183
    assert struct.unpack_from('<H',b,16)[0]==3
    off=struct.unpack_from('<Q',b,32)[0];size,count=struct.unpack_from('<HH',b,54)
    assert size>=56 and off+size*count<=len(b)
    ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(count)]
    load=[r for r in ph if r[0]==1];relro=[r[3]+r[6] for r in ph if r[0]==0x6474e552]
    assert load and all(r[-1]>=16384 and r[2]%r[-1]==r[3]%r[-1] for r in load)
    assert relro and all(v%16384==0 for v in relro)
    return {'sha256':sha(b),'bytes':len(b),'load_align':[r[-1] for r in load],'relro_end':relro}
def validate_assets(z,ledger,stage_sha):
    actual=files(z)
    assert ledger.get('inventory_schema')==2
    summary=ledger['summary']
    assert summary['combined_stage_sha256']==stage_sha
    assert summary['state']=='PRIVATE_QA_DATA_VOICE_PENDING_NOT_APK_NOT_RELEASE'
    assert summary['approved_entries']==0 and summary['unverified_entries']==len(actual)
    assert summary['entries_total']==len(actual)
    assert set(ledger['entries'])==actual
    assert all(asset_payload(n) for n in actual) and MANIFESTS<=actual
    expected_voice={'assets/'+variant+'/'+n for variant,_,_ in VARIANTS for n in VOICE}
    assert {n for n in actual if n.lower().endswith(MEDIA)}==expected_voice
    for n,r in ledger['entries'].items():
        b=z.read(n); assert len(b)==r['bytes'] and sha(b)==r['sha256'] and not b.startswith(b'\x7fELF')
        assert r['review']=='pending' and r['rights']=='unverified' and r['distribution_permission']=='not-reviewed'
        if n in expected_voice:
            assert r['category']=='user_source_speech_candidate'
            with wave.open(io.BytesIO(b)) as w:
                assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,44100,'NONE')
                assert w.getnframes()>0
    assert all('assets/defaults/'+n in actual and z.getinfo('assets/defaults/'+n).file_size>0 for n in DEFAULT_ANCHORS)
    assert z.read('assets/defaults/config/languages/Thai/strings.conf')==z.read('assets/update/config/languages/Thai/strings.conf')
    variant_stats=[];db_hashes=[]
    for variant,index,filelist in VARIANTS:
        prefix='assets/'+variant+'/'
        f={n[len(prefix):] for n in actual if n.startswith(prefix)}
        dirs=z.read('assets/'+index).decode('utf-8').splitlines()
        allfiles=z.read('assets/'+filelist).decode('utf-8').splitlines()
        assert len(dirs)==len(set(dirs)) and len(allfiles)==len(set(allfiles))
        assert not f&set(dirs) and f|set(dirs)==set(allfiles)
        for n in f|set(dirs):safe(n)
        for n in f:
            parent=PurePosixPath(n).parent
            while str(parent)!='.':
                assert parent.as_posix() in dirs
                parent=parent.parent
        b=z.read(prefix+'config/languages/Thai/cardsTH.cdb')
        db_hashes.append(sha(b))
        with sqlite3.connect(':memory:') as db:
            db.deserialize(b)
            assert db.execute('pragma integrity_check').fetchone()==('ok',)
            cols={r[1] for r in db.execute('pragma table_info(texts)')}
            assert {'id','name','desc'}|{'str%d'%i for i in range(1,17)}<=cols
            assert db.execute('select count(*),count(distinct id) from texts').fetchone()==(25217,25217)
            assert db.execute('select count(*) from texts where id>0 and length(name)>0').fetchone()==(25217,)
        variant_stats.append({'variant':variant,'file_count':len(f),'dir_count':len(dirs),'thai_text_rows':25217})
    assert db_hashes[0]==db_hashes[1]
    return actual,variant_stats,db_hashes[0]
def assemble(base,stage,ledger,native,out,base_hash,stage_hash):
    assert filehash(base)==base_hash and filehash(stage)==stage_hash
    assert out.name.startswith('GTO_PRIVATE_QA_') and out.name.endswith('_UNSIGNED.apk') and not out.exists()
    assert {p.name for p in native.glob('*.so')}==NATIVE
    with zipfile.ZipFile(base) as b,zipfile.ZipFile(stage) as s:
        bn=files(b)
        assert REQUIRED<=bn
        native_names={f'lib/arm64-v8a/{name}' for name in NATIVE}
        assert {n for n in bn if n.startswith('lib/') and n.endswith('.so')}==native_names
        assert all(n.startswith('lib/arm64-v8a/') for n in bn if n.startswith('lib/'))
        assert not any(n.lower().endswith('.cdb') for n in bn)
        assert not any(n.startswith(('assets/defaults/','assets/update/')) for n in bn)
        assert not any(n.startswith('assets/') and n.lower().endswith(MEDIA) for n in bn)
        native_info={}
        for name in sorted(NATIVE):
            n=f'lib/arm64-v8a/{name}'; data=b.read(n)
            assert b.getinfo(n).compress_type==zipfile.ZIP_DEFLATED
            assert data==(native/name).read_bytes()
            native_info[name]=elf64_arm64(data)
        sn,variants,thai_hash=validate_assets(s,ledger,stage_hash)
        keep={n for n in bn if not asset_payload(n) and not signature_file(n)}
        assert not keep&sn
        with zipfile.ZipFile(out,'x') as z:
            for info in b.infolist():
                n=info.filename
                if n in keep:z.writestr(copy(info),b.read(n))
            for n in sorted(sn):
                info=s.getinfo(n)
                z.writestr(copy(info),s.read(n))
        with zipfile.ZipFile(out) as z:
            assert files(z)==keep|sn
            assert all(z.read(n)==b.read(n) and z.getinfo(n).compress_type==b.getinfo(n).compress_type for n in keep)
            assert all(z.read(n)==s.read(n) for n in sn)
            assert not any(signature_file(n) for n in z.namelist())
            assert {n for n in z.namelist() if n.endswith('.so')}==native_names
    return {'scope':'UNSIGNED_PRIVATE_QA_ASSEMBLY_NOT_RELEASE_NOT_INSTALL_TEST',
            'base_sha256':base_hash,'stage_sha256':stage_hash,'output_sha256':filehash(out),
            'output_bytes':out.stat().st_size,'exact_code_members':len(keep),
            'exact_asset_members':len(sn),'native':native_info,'variants':variants,'thai_db_sha256':thai_hash,
            'rights_approved':False,'signed':False,'device_runtime_test':False}
def main():
    if not __debug__:raise SystemExit('Validation must remain enabled')
    p=argparse.ArgumentParser()
    for k in ('base','stage','ledger','native','out','report'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('base-sha','stage-sha'):p.add_argument('--'+k,required=True)
    a=p.parse_args()
    assert not a.report.exists()
    r=assemble(a.base,a.stage,json.loads(a.ledger.read_text()),a.native,a.out,a.base_sha,a.stage_sha)
    a.report.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(json.dumps(r,sort_keys=True,indent=2))
if __name__=='__main__':main()
