#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private QA script occurrence source-identity map; metadata only, no Lua execution.

Uses two authorized ZIPs and prior transformations that preserve Lua bytes.
Optional exact staged ZIP independently checks the projected script bytes.
No rights approval is inferred; private paths and per-file evidence stay local.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import zipfile

def filehash(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def identity(b):
    return {'sha256':hashlib.sha256(b).hexdigest(),
            'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),
            'bytes':len(b)}

def lua_names(z):
    names=[i.filename for i in z.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and z.testzip() is None
    for n in names:
        p=PurePosixPath(n)
        assert n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and p.as_posix()==n
    return sorted(n for n in names if n.endswith('.lua'))

def project(base, delta):
    result={}
    with zipfile.ZipFile(base) as b,zipfile.ZipFile(delta) as d:
        for n in lua_names(b):
            assert n.startswith(('assets/defaults/','assets/update/'))
            result[n]=dict(identity(b.read(n)),origin='base',source_member=n)
        for n in lua_names(d):
            dest='expansions/'+n if n.startswith('script/') else n
            if not dest.startswith(('expansions/','config/','pics/')):
                continue
            record=dict(identity(d.read(n)),origin='delta',source_member=n)
            for variant in ('defaults','update'):
                result['assets/'+variant+'/'+dest]=dict(record)
    return result

def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args])

def lineage(repo,snapshots,entries):
    keypaths=collections.defaultdict(list)
    for path,r in entries.items():
        keypaths[(PurePosixPath(path).name,r['git_blob'])].append(path)
    matched={}
    stats={}
    for rev in snapshots:
        assert git(repo,'cat-file','-t',rev).strip()==b'commit'
        paths=set()
        for row in git(repo,'ls-tree','-r','-z',rev).split(b'\0'):
            if not row:continue
            meta,p=row.split(b'\t',1); mode,typ,oid=meta.split();p=p.decode('utf-8')
            if typ!=b'blob' or not p.endswith('.lua'):continue
            for q in keypaths.get((PurePosixPath(p).name,oid.decode()),[]):
                paths.add(q); matched.setdefault(q,{'commit':rev,'source_path':p,'evidence':'snapshot'})
        stats[rev]=len(paths)
    both=len(matched)
    count=0; rev=None
    proc=subprocess.Popen(['git','-C',str(repo),'log','--format=commit:%H','--raw','--no-abbrev','--no-renames',*snapshots,'--','*.lua'],stdout=subprocess.PIPE,text=True,encoding='utf8',errors='strict')
    for raw in proc.stdout:
        line=raw.rstrip('\n')
        if line.startswith('commit:'):
            rev=line[7:]
            continue
        if not line.startswith(':') or '\t' not in line or rev is None:continue
        meta,p=line.split('\t',1); fields=meta.split()
        if len(fields)!=5 or fields[4].startswith('D'):continue
        count+=1
        for q in keypaths.get((PurePosixPath(p).name,fields[3]),[]):
            matched.setdefault(q,{'commit':rev,'source_path':p,'evidence':'history'})
    assert proc.wait()==0
    return matched,stats,both,count

def main():
    if not __debug__:raise SystemExit('Validation must remain enabled')
    p=argparse.ArgumentParser()
    for k in ('base','delta','repo','out'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('base-sha','delta-sha'):p.add_argument('--'+k,required=True)
    p.add_argument('--snapshot',action='append',required=True)
    p.add_argument('--stage',type=Path)
    a=p.parse_args()
    assert filehash(a.base)==a.base_sha and filehash(a.delta)==a.delta_sha
    entries=project(a.base,a.delta)
    assert entries
    stage_hash=None
    if a.stage:
        with zipfile.ZipFile(a.stage) as z:
            assert set(lua_names(z))==set(entries)
            for n,r in entries.items():
                assert identity(z.read(n))=={k:r[k] for k in ('sha256','git_blob','bytes')}
        stage_hash=filehash(a.stage)
    matched,stats,union,history=lineage(a.repo,a.snapshot,entries)
    count=collections.Counter()
    for n,r in entries.items():
        found=matched.get(n)
        r['source_lineage']=found
        r['rights']='pending-review'
        count[(r['origin'], 'matched' if found else 'unmatched')]+=1
    unique_all={r['sha256'] for r in entries.values()}
    unique_matched={r['sha256'] for r in entries.values() if r['source_lineage']}
    unique_unmatched={r['sha256'] for r in entries.values() if not r['source_lineage']}
    summary={'scope':'private QA script projection; no redistribution approval',
             'input_base_sha256':a.base_sha,'input_delta_sha256':a.delta_sha,
             'actual_stage_checked_sha256':stage_hash,'projected_occurrences':len(entries),
             'unique_content':len(unique_all),'snapshot_exact_occurrences':stats,
             'snapshot_union_occurrences':union,'history_records':history,
             'matched_occurrences':len(matched),'unmatched_occurrences':len(entries)-len(matched),
             'unique_matched_content':len(unique_matched),'unique_unmatched_content':len(unique_unmatched),
             'by_origin':{k[0]+'_'+k[1]:v for k,v in sorted(count.items())},
             'approved_for_distribution':0}
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'private-occurrence-lineage.json').write_text(json.dumps({'summary':summary,'entries':entries},sort_keys=True,separators=(',',':'))+'\n')
    s=a.out/'aggregate-summary.json'
    s.write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(s.read_text());print('aggregate SHA256',filehash(s))
if __name__=='__main__':main()
