#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add required empty root directories to the private QA defaults manifest.

No file payload is added. Never modifies originals or grants release rights.
"""
import argparse, hashlib, json, zipfile
from copy import copy
from pathlib import Path

ROOT_DIRS = {'config','deck','expansions','fonts','lflists','pics','puzzles',
             'replay','repositories','screenshots','script','skin','sound','textures','WindBot'}
INDEX = 'assets/index.txt'
FILELIST = 'assets/filelist.txt'
PREFIX = 'assets/defaults/'

def sha(b): return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

def complete(dirs, listing, actual):
    assert len(dirs)==len(set(dirs)) and len(listing)==len(set(listing))
    dirs=set(dirs); listing=set(listing)
    assert not dirs&actual and listing==dirs|actual
    missing=ROOT_DIRS-dirs
    assert not missing&actual
    updated=dirs|ROOT_DIRS
    return missing, ('\n'.join(sorted(updated))+'\n').encode(), ('\n'.join(sorted(updated|actual))+'\n').encode()

def run(stage, ledger, out, out_ledger, stage_sha, ledger_sha):
    assert filehash(stage)==stage_sha and filehash(ledger)==ledger_sha
    assert out.name.startswith('GTO_PRIVATE_QA_') and out.suffix=='.zip'
    assert out_ledger.name.endswith('_PENDING.json') and not out.exists() and not out_ledger.exists()
    data=json.loads(ledger.read_text()); s=data['summary']; entries=data['entries']
    assert data['inventory_schema']==2 and s['combined_stage_sha256']==stage_sha
    assert s['state']=='PRIVATE_QA_DATA_VOICE_PENDING_NOT_APK_NOT_RELEASE'
    assert s['approved_entries']==0 and s['entries_total']==s['unverified_entries']==len(entries)
    with zipfile.ZipFile(stage) as z:
        names=z.namelist()
        assert len(names)==len(set(names)) and set(names)==set(entries) and z.testzip() is None
        assert all(entries[n]['review']=='pending' and entries[n]['rights']=='unverified' for n in names)
        actual={n[len(PREFIX):] for n in names if n.startswith(PREFIX)}
        missing,i,f=complete(z.read(INDEX).decode().splitlines(),
                             z.read(FILELIST).decode().splitlines(),actual)
        replacements={INDEX:i,FILELIST:f}
        with zipfile.ZipFile(out,'x') as result:
            for member in z.infolist():
                n=member.filename; before=z.read(n)
                assert sha(before)==entries[n]['sha256'] and len(before)==entries[n]['bytes']
                after=replacements.get(n,before)
                result.writestr(copy(member),after,compresslevel=6)
                if n in replacements:
                    entries[n]['previous_layout_manifest_sha256']=entries[n]['sha256']
                    entries[n]['sha256']=sha(after); entries[n]['bytes']=len(after)
                    entries[n]['candidate_evidence']=['Deterministic private root-folder completion; no payload added']
        with zipfile.ZipFile(out) as result:
            assert result.testzip() is None and set(result.namelist())==set(names)
            assert all(sha(result.read(n))==entries[n]['sha256'] for n in names)
            assert all(result.read(n)==z.read(n) for n in names if n not in replacements)
            assert ROOT_DIRS<=set(result.read(INDEX).decode().splitlines())
            assert set(result.read(FILELIST).decode().splitlines())==set(result.read(INDEX).decode().splitlines())|actual
    s['previous_combined_stage_sha256']=stage_sha
    s['combined_stage_sha256']=filehash(out)
    s['layout_root_directories_added']=sorted(missing)
    s['previous_layout_ledger_sha256']=ledger_sha
    out_ledger.write_text(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps({'scope':'PRIVATE_QA_NOT_RELEASE','added_empty_directories':sorted(missing),
                      'unchanged_payload_entries':len(entries)-2,'total_entries':len(entries),
                      'output_sha256':s['combined_stage_sha256'],'ledger_sha256':filehash(out_ledger),
                      'approved_entries':0},indent=2))

def main():
    if not __debug__: raise SystemExit('Validation required')
    p=argparse.ArgumentParser()
    for x in ('stage','ledger','out','out-ledger'): p.add_argument('--'+x,type=Path,required=True)
    for x in ('stage-sha','ledger-sha'): p.add_argument('--'+x,required=True)
    a=p.parse_args(); run(a.stage,a.ledger,a.out,a.out_ledger,a.stage_sha,a.ledger_sha)

if __name__=='__main__': main()
