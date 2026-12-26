# SPDX-License-Identifier: AGPL-3.0-or-later
import pathlib,hashlib,subprocess,collections,json,re,argparse
p=argparse.ArgumentParser();p.add_argument('repo',type=pathlib.Path);p.add_argument('fixture',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('snapshots',nargs='+');a=p.parse_args()
repo=a.repo;fixture=a.fixture;snapshots=a.snapshots
a.output.mkdir(parents=True,exist_ok=False)
files={}
for p in fixture.rglob('*.lua'):
 data=p.read_bytes();githash=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
 q=p.relative_to(fixture).as_posix()
 files[q]=(p.name,githash)
assert files
bykey=collections.defaultdict(list)
for path,key in files.items():bykey[key].append(path)
matched={}
stats={}
for sha in snapshots:
 matches=set()
 output=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','-z',sha])
 for row in output.split(b'\0'):
  if not row:continue
  meta,path=row.split(b'\t',1);typ=meta.split();name=path.decode().rsplit('/',1)[-1]
  if typ[1]!=b'blob' or not name.endswith('.lua'):continue
  for f in bykey.get((name,typ[2].decode()),[]):
   matches.add(f);matched.setdefault(f,(sha,path.decode(),'snapshot'))
 stats[sha]=len(matches)
print('snapshot exact bytes+basename',stats,'union',len(matched),flush=True)
# History records new exact Git object hashes and the introducing commit without fetching file bodies.
proc=subprocess.Popen(['git','-C',str(repo),'log','--format=commit:%H','--raw','--no-abbrev','--no-renames','--all','--','*.lua'],stdout=subprocess.PIPE,text=True,encoding='utf-8',errors='replace')
commit=None;rows=0
for l in proc.stdout:
 l=l.rstrip('\n')
 if l.startswith('commit:'):commit=l[7:];continue
 if not l.startswith(':') or '\t' not in l or not commit:continue
 meta,path=l.split('\t',1);parts=meta.split()
 if len(parts)!=5 or parts[4].startswith('D'):continue
 name=path.rsplit('/',1)[-1]; key=(name,parts[3]);rows+=1
 for f in bykey.get(key,[]):matched.setdefault(f,(commit,path,'history'))
assert proc.wait()==0
counts=collections.Counter((('expansion' if f.startswith('expansions/') else 'base'),'matched' if f in matched else 'unmatched') for f in files)
report={'total':len(files),'snapshot_matches':stats,'history_rows':rows,'exact_git_blob_basename_matches':len(matched),'unmatched':len(files)-len(matched),'groups':{k[0]+'_'+k[1]:v for k,v in counts.items()}}
private=a.output/'private-script-provenance.json'
private.write_text(json.dumps({'summary':report,'matches':matched},sort_keys=True))
summary=a.output/'script-provenance-summary.json'
summary.write_text(json.dumps(report,sort_keys=True)+'\n')
print(json.dumps(report,sort_keys=True));print('aggregate sha256',hashlib.sha256(summary.read_bytes()).hexdigest())
