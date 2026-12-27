#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline private data-stage QA only. No APK, media, native binary or upload."""
import argparse,hashlib,io,json,pathlib,re,sqlite3,zipfile
P=pathlib.Path
EXCLUDED=('.so','.dll','.dylib','.exe','.jar','.dex','.apk','.aar','.mp3','.wav','.ogg','.flac','.m4a','.aac','.opus','.wma','.mid','.midi','.mp4','.mkv','.webm','.aiff','.aif','.ape','.caf','.amr')
MKEYS=('assets/index.txt','assets/indexu.txt','assets/filelist.txt','assets/filelistu.txt')
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(n):
 p=pathlib.PurePosixPath(n)
 if not n or p.is_absolute() or '..' in p.parts or '\\' in n or p.as_posix()!=n:raise ValueError('invalid asset path')
def load(path):
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
  out={}
  for i in z.infolist():
   if i.is_dir():continue
   safe(i.filename);out[i.filename]=z.read(i)
 return out
def db_ids(data,tables):
 with sqlite3.connect(':memory:') as c:
  c.deserialize(data);assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
  ids=[]
  for table in tables:
   assert table in ('datas','texts')
   v={r[0] for r in c.execute('select id from '+table)}
   assert len(v)==c.execute('select count(*) from '+table).fetchone()[0]
   ids.append(v)
  assert all(v==ids[0] for v in ids)
  return ids[0]
def stage(base,delta,locale):
 a={};excluded=[]
 for n,data in base.items():
  if n in MKEYS or n=="BUILD_INPUT_REPORT.json":continue
  assert n.startswith(('assets/defaults/','assets/update/'))
  if n.lower().endswith(EXCLUDED) or data.startswith(b'\x7fELF'):excluded.append(n);continue
  a[n]=data
 for n,data in delta.items():
  if n.lower().endswith(EXCLUDED) or data.startswith(b'\x7fELF'):excluded.append(n);continue
  dest='expansions/'+n if n.startswith('script/') else n
  if not dest.startswith(('expansions/','config/','pics/')):continue
  for v in (('defaults',) if n.startswith('pics/') else ('defaults','update')):
   a['assets/'+v+'/'+dest]=data
 for n in ('config/languages/Thai/cardsTH.cdb','config/languages/Thai/strings.conf'):
  for v in ('defaults','update'):a['assets/'+v+'/'+n]=locale[n]
 assert all(not n.lower().endswith(EXCLUDED) and not b.startswith(b'\x7fELF') for n,b in a.items())
 stats={}
 for v,ix,fl in [('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt')]:
  pre='assets/'+v+'/'
  files={n[len(pre):] for n in a if n.startswith(pre)}
  dirs=set()
  for n in files:
   parent=pathlib.PurePosixPath(n).parent
   while parent!=pathlib.PurePosixPath('.'):
    dirs.add(parent.as_posix());parent=parent.parent
  # Preserve declared empty directories (e.g. user-owned deck/replay paths).
  dirs|=set(base['assets/'+ix].decode().splitlines())
  for n in files|dirs:safe(n)
  assert not files&dirs
  a['assets/'+ix]=('\n'.join(sorted(dirs))+'\n').encode()
  a['assets/'+fl]=('\n'.join(sorted(dirs|files))+'\n').encode()
  stats[v]={'files':len(files),'directories':len(dirs),'bytes':sum(len(a[pre+n]) for n in files)}
 pre='assets/defaults/'
 active=set()
 for n,b in a.items():
  if n.startswith(pre+'expansions/') and n.endswith('.cdb'):
   ids=db_ids(b,('datas','texts'));assert not active&ids;active|=ids
 archived=db_ids(a[pre+'config/dmgx-retired/archived_prerelease.cdb'],('datas','texts'))
 unsupported=db_ids(a[pre+'config/dmgx-retired/unsupported_prerelease.cdb'],('datas','texts'))
 assert not (active&archived or active&unsupported or archived&unsupported)
 thai=db_ids(a[pre+'config/languages/Thai/cardsTH.cdb'],('texts',))
 assert (len(active),len(archived),len(unsupported),len(thai))==(25156,47,14,25217)
 assert active|archived|unsupported==thai
 pics={int(m.group(1)) for n in a if (m:=re.fullmatch(r'assets/defaults/pics/(\d+)\.png',n))}
 assert pics==thai
 for n in ('config/languages/Thai/cardsTH.cdb','config/languages/Thai/strings.conf'):
  assert a[pre+n]==a['assets/update/'+n]==locale[n]
 stats.update(active=len(active),archived=len(archived),unsupported=len(unsupported),thai=len(thai),reference_tiles=len(pics),excluded_files=len(excluded))
 return a,stats
def main():
 if not __debug__:raise SystemExit("Validation must remain enabled")
 ap=argparse.ArgumentParser()
 for k in ('base','delta','locale','out'):ap.add_argument('--'+k,type=P,required=True)
 x=ap.parse_args()
 assert 'QA_DATA_ONLY' in x.out.name and x.out.suffix=='.zip' and not x.out.exists()
 assert all(p.is_file() for p in (x.base,x.delta,x.locale))
 base,delta,loc=[load(p) for p in (x.base,x.delta,x.locale)]
 a,stats=stage(base,delta,loc)
 with zipfile.ZipFile(x.out,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for n,b in sorted(a.items()):
   i=zipfile.ZipInfo(n,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16;z.writestr(i,b,compresslevel=6)
 with zipfile.ZipFile(x.out) as z:
  assert z.testzip() is None and set(z.namelist())==set(a)
  assert all(sha(z.read(n))==sha(b) for n,b in a.items())
 stats.update(status='PRIVATE_QA_DATA_ONLY_NOT_APK_NOT_RELEASE',sha256=sha(x.out.read_bytes()),archive_bytes=x.out.stat().st_size,inputs={k:sha(p.read_bytes()) for k,p in [('base',x.base),('delta',x.delta),('locale',x.locale)]})
 print(json.dumps(stats,indent=2,sort_keys=True))
if __name__=='__main__':main()
