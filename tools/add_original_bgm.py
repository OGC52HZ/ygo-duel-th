#!/usr/bin/env python3
"""Add original, private instrumental stems to an audited no-stock base ZIP.
Never modifies installed user files or uploads anything."""
import argparse,hashlib,json,pathlib,zipfile
p=argparse.ArgumentParser()
p.add_argument('base',type=pathlib.Path);p.add_argument('music',type=pathlib.Path);p.add_argument('output',type=pathlib.Path)
a=p.parse_args()
assert not a.output.exists()
def sha(b):return hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(a.base) as z:
 assert z.testzip() is None
 assert len(z.namelist())==len(set(z.namelist()))
 d={n:z.read(n) for n in z.namelist() if not n.endswith('/')}
old=d.copy()
assert not any(n.lower().endswith(('.mp3','.ogg','.flac','.wav')) and '/sound/bgm/' in n.lower() for n in d)
with zipfile.ZipFile(a.music) as z:
 assert z.testzip() is None
 qa=json.loads(z.read('decode_qa.json'))
 assert len(qa)==5
 for row in qa:
  n=row['file'];kind=n.removeprefix('DMGX_Original_').removesuffix('.mp3')
  assert kind in {'menu','deck','duel','advantage','disadvantage'}
  b=z.read(n);assert sha(b)==row['sha256'] and len(b)==row['bytes']
  for prefix in ('defaults','update'):
   d['assets/'+prefix+'/sound/BGM/'+kind+'/'+n]=b
 notice=z.read('README.txt')
 for prefix in ('defaults','update'):d['assets/'+prefix+'/sound/DMGX_ORIGINAL_BGM_NOTICE.txt']=notice
for prefix,ix,fl in [('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt')]:
 base='assets/'+prefix+'/'
 files={n[len(base):] for n in d if n.startswith(base)}
 dirs=set(d['assets/'+ix].decode().splitlines())
 for f in files:
  q=pathlib.PurePosixPath(f).parent
  while q!=pathlib.PurePosixPath('.'):
   dirs.add(q.as_posix());q=q.parent
 d['assets/'+ix]=('\n'.join(sorted(dirs))+'\n').encode()
 d['assets/'+fl]=('\n'.join(sorted(dirs|files))+'\n').encode()
 assert files==set(d['assets/'+fl].decode().splitlines())-dirs
assert set(old)<=set(d)
assert {n for n in old if old[n]!=d[n]}<={'assets/index.txt','assets/indexu.txt','assets/filelist.txt','assets/filelistu.txt'}
with zipfile.ZipFile(a.output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in sorted(d.items()):z.writestr(n,b)
with zipfile.ZipFile(a.output) as z:
 assert z.testzip() is None and set(z.namelist())==set(d)
 assert all(z.read(n)==b for n,b in d.items())
 print(json.dumps({'base_sha256':sha(a.base.read_bytes()),'original_input_sha256':sha(a.music.read_bytes()),'output_sha256':sha(a.output.read_bytes()),'bytes':a.output.stat().st_size,'added':sorted(set(d)-set(old)),'retained_unchanged':sum(old[n]==d[n] for n in old),'note':'private assets; actual Android playback not verified'},indent=2))
