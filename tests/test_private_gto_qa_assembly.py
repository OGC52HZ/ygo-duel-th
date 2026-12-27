#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Assembler structural tests only. All native and Android entries are inert placeholders."""
import copy
import io
import json
from pathlib import Path, PurePosixPath
import sqlite3
import struct
import sys
import tempfile
import wave
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import assemble_private_gto_qa_apk as p

def placeholder_elf():
    # Header-only structural sample, deliberately NOT executable native code.
    b=bytearray(176)
    b[:6]=b'\x7fELF\x02\x01'
    struct.pack_into('<HH',b,16,3,183)
    struct.pack_into('<Q',b,32,64)
    struct.pack_into('<HH',b,54,56,2)
    struct.pack_into('<IIQQQQQQ',b,64,1,5,0,0,0,len(b),16384,16384)
    struct.pack_into('<IIQQQQQQ',b,120,0x6474e552,4,0,0,0,0,16384,1)
    return bytes(b)

def fixture(root):
    native=root/'native';native.mkdir()
    base=root/'base.zip'
    with zipfile.ZipFile(base,'w') as z:
        for n in p.REQUIRED:z.writestr(n,b'inert structural placeholder')
        z.writestr('META-INF/MANIFEST.MF',b'old signature metadata')
        z.writestr('assets/licenses/NOTICE.txt',b'generic test')
        for n in p.NATIVE:
            b=placeholder_elf();(native/n).write_bytes(b);z.writestr('lib/arm64-v8a/'+n,b,compress_type=zipfile.ZIP_DEFLATED)
    with sqlite3.connect(':memory:') as db:
        columns='id integer primary key,name text,desc text,'+','.join('str%d text'%i for i in range(1,17))
        db.execute('create table texts('+columns+')')
        db.executemany('insert into texts(id,name,desc) values(?,?,?)',((i,'Synthetic card '+str(i),'Authored QA') for i in range(1,25218)))
        db.commit();dbh=db.serialize()
    wb=io.BytesIO()
    with wave.open(wb,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(44100);w.writeframes(b'\x01\x00'*20)
    stage=root/'stage.zip'; entries={}
    with zipfile.ZipFile(stage,'w') as z:
        for variant,index,fl in p.VARIANTS:
            assets={n:b'generic structural fixture' for n in p.DEFAULT_ANCHORS}
            assets['config/languages/Thai/cardsTH.cdb']=dbh
            assets.update({n:wb.getvalue() for n in p.VOICE})
            dirs=set()
            for n in assets:
                parent=PurePosixPath(n).parent
                while str(parent)!='.':dirs.add(parent.as_posix());parent=parent.parent
            for n,b in assets.items():entries[f'assets/{variant}/{n}']=b
            entries['assets/'+index]=('\n'.join(sorted(dirs))+'\n').encode()
            entries['assets/'+fl]=('\n'.join(sorted(dirs|set(assets)))+'\n').encode()
        for n,b in entries.items():z.writestr(n,b)
    ledger={'inventory_schema':2,'summary':{'combined_stage_sha256':p.filehash(stage),'state':'PRIVATE_QA_DATA_VOICE_PENDING_NOT_APK_NOT_RELEASE','approved_entries':0,'unverified_entries':len(entries),'entries_total':len(entries)},'entries':{}}
    for n,b in entries.items():
        ledger['entries'][n]={'bytes':len(b),'sha256':p.sha(b),'review':'pending','rights':'unverified','distribution_permission':'not-reviewed','category':'user_source_speech_candidate' if n.endswith('.wav') else 'test'}
    return base,native,stage,ledger

def main():
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);base,native,stage,ledger=fixture(root);baseh=p.filehash(base);stageh=p.filehash(stage)
        out=root/'GTO_PRIVATE_QA_STRUCTURE_UNSIGNED.apk'
        result=p.assemble(base,stage,ledger,native,out,baseh,stageh)
        assert result['signed'] is False and result['rights_approved'] is False and result['device_runtime_test'] is False
        assert result['exact_asset_members']==len(ledger['entries'])
        with zipfile.ZipFile(out) as z:assert 'META-INF/MANIFEST.MF' not in z.namelist()
        print('PASS synthetic ZIP structure merge and exact byte preservation; no executable Android artifact')
        count=0
        def refuse(label,fn):
            nonlocal count
            try:fn()
            except AssertionError:count+=1
            else:raise AssertionError('accepted invalid '+label)
        def attempt(label,l=ledger,bs=baseh,ss=stageh,outname=None):
            return p.assemble(base,stage,l,native,root/(outname or 'GTO_PRIVATE_QA_'+label+'_UNSIGNED.apk'),bs,ss)
        refuse('wrong base hash',lambda:attempt('badhash',bs='0'*64))
        refuse('wrong stage hash',lambda:attempt('badstage',ss='0'*64))
        refuse('release filename',lambda:attempt('release',outname='GTO_DUEL_V27_THAI_FULL_ARM64.apk'))
        bad=copy.deepcopy(ledger);bad['summary']['approved_entries']=1
        refuse('fake rights approval',lambda:attempt('rights',bad))
        bad=copy.deepcopy(ledger);bad['entries'].pop(next(iter(bad['entries'])))
        refuse('incomplete pending ledger',lambda:attempt('ledger',bad))
        bad=copy.deepcopy(ledger);bad['entries'][next(iter(bad['entries']))]['sha256']='0'*64
        refuse('entry hash mismatch',lambda:attempt('member',bad))
        n=native/next(iter(p.NATIVE));b=n.read_bytes();n.write_bytes(b+b'X')
        refuse('different native inputs',lambda:attempt('native'))
        n.write_bytes(b)
        assert count==7
        print('PASS seven negative structural controls refused')
if __name__=='__main__':main()
