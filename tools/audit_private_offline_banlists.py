#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local authorized-data banlist completeness review; no publication or release rights."""
import argparse,collections,hashlib,json,re,sqlite3,subprocess,zipfile
from pathlib import Path
PIN='4a209ee32d32bae9237d1d078b91c6e5b9b3ec08'
EXPECTED={'0TCG.lflist.conf','GOAT.lflist.conf','OCG.lflist.conf','Rush-Prerelease.lflist.conf',
          'Rush.lflist.conf','Speed.lflist.conf','Traditional.lflist.conf','World.lflist.conf'}

def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def db_ids(b):
    with sqlite3.connect(':memory:') as c:
        c.deserialize(b)
        assert c.execute('pragma integrity_check').fetchone()==('ok',)
        return {r[0] for r in c.execute('select id from datas')}
def actual_ids(base,delta):
    with zipfile.ZipFile(base) as b,zipfile.ZipFile(delta) as d:
        assert b.testzip() is None and d.testzip() is None
        assert not any('lflist' in n.lower() or 'banlist' in n.lower() for n in b.namelist()+d.namelist())
        files={n.removeprefix('assets/defaults/'):b.read(n) for n in b.namelist()
               if n.startswith('assets/defaults/expansions/') and n.endswith('.cdb')}
        for n in d.namelist():
            if n.startswith('expansions/') and n.endswith('.cdb'):files[n]=d.read(n)
        active=set()
        for data in files.values():
            ids=db_ids(data);assert not active&ids;active|=ids
        archived=db_ids(d.read('config/dmgx-retired/archived_prerelease.cdb'))
        unsupported=db_ids(d.read('config/dmgx-retired/unsupported_prerelease.cdb'))
        assert not (active&archived or active&unsupported or archived&unsupported)
        assert (len(active),len(archived),len(unsupported))==(25156,47,14)
        return active,archived,unsupported
def records(b):
    rows=[];head=[];whitelist=False;other=0
    for s in b.decode('utf-8-sig').splitlines():
        if not s or s.startswith('#'):continue
        if s.startswith('!'):head.append(s[1:]);continue
        if s.startswith('$whitelist'):whitelist=True;continue
        m=re.match(r'^(\d+) (-?\d+)(?:\s|$)',s)
        if m:rows.append(tuple(map(int,m.groups())))
        else:other+=1
    assert len(head)==1 and rows
    # Original DeckManager uses uint32 rotate/XOR on every source row, not
    # just distinct final entries. Preserve source duplicates and order.
    h=0x7dfcee6a
    for code,limit in rows:
        assert 0<code<=0xffffffff and -1<=limit<=3
        rot=lambda n: ((code<<n)|(code>>(32-n)))&0xffffffff
        h^=rot(18)^rot(27+limit)
    final=dict(rows)
    return rows,final,head[0],whitelist,other,h
def main():
    if not __debug__:raise SystemExit('Validation must remain enabled')
    p=argparse.ArgumentParser()
    for k in ('base','delta','source','out','report'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('base-sha','delta-sha'):p.add_argument('--'+k,required=True)
    a=p.parse_args()
    assert not a.out.exists() and 'QA_ONLY' in a.out.name and not a.report.exists()
    assert filehash(a.base)==a.base_sha and filehash(a.delta)==a.delta_sha
    assert subprocess.check_output(['git','-C',str(a.source),'rev-parse','HEAD'],text=True).strip()==PIN
    assert subprocess.check_output(['git','-C',str(a.source),'status','--short'],text=True).strip()==''
    tree=subprocess.check_output(['git','-C',str(a.source),'ls-tree','-r','--name-only',PIN],text=True).splitlines()
    assert set(tree)==EXPECTED|{'.gitattributes'}
    active,archived,unsupported=actual_ids(a.base,a.delta);meta=[];allhashes=set()
    with zipfile.ZipFile(a.out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(EXPECTED):
            b=(a.source/name).read_bytes();rows,final,label,white,other,h=records(b)
            assert h and h not in allhashes;allhashes.add(h)
            referenced=set(final);missing=referenced-active
            rec={'file':name,'label':label,'sha256':sha(b),'bytes':len(b),'rows':len(rows),
                 'distinct_ids':len(final),'duplicate_rows':len(rows)-len(final),'whitelist':white,
                 'ignored_nonrecords':other,'source_hash_uint32':h,'active_matches':len(referenced&active),
                 'archived':len(missing&archived),'unsupported':len(missing&unsupported),
                 'absent_from_private_catalog':len(missing-(archived|unsupported))}
            meta.append(rec)
            info=zipfile.ZipInfo('lflists/'+name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,b)
    with zipfile.ZipFile(a.out) as z:
        assert z.testzip() is None and set(z.namelist())=={'lflists/'+n for n in EXPECTED}
        assert all(z.read('lflists/'+n)==(a.source/n).read_bytes() for n in EXPECTED)
    summary={'scope':'PRIVATE_BANLIST_SOURCE_CANDIDATE_QA_ONLY','source_pin':PIN,
             'source_repository':'ProjectIgnis/LFLists','explicit_license_file_found':False,
             'rights_approved_entries':0,'active_catalog':len(active),
             'archive_bytes':a.out.stat().st_size,'archive_sha256':filehash(a.out),'files':meta}
    a.report.write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(json.dumps(summary,indent=2,sort_keys=True))
if __name__=='__main__':main()
