#!/usr/bin/env python3
"""Build a private coherent repository script overlay, preserving data/config/assets.
No remote access or publication, no copyrighted inputs embedded in this source.
"""
import argparse,collections,hashlib,json,pathlib,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser()
 for x in ['delta','user','out','report']:p.add_argument('--'+x,required=True)
 a=p.parse_args();pfx='EDOPro/repositories/delta-bagooska/script/'
 d=zipfile.ZipFile(a.delta);u=zipfile.ZipFile(a.user)
 assert d.testzip() is None and u.testzip() is None
 src={};names=collections.defaultdict(set)
 for n in u.namelist():
  if n.startswith(pfx) and n.endswith('.lua'):
   path='script/'+n[len(pfx):]
   assert '..' not in pathlib.PurePosixPath(path).parts and '\\' not in path
   payload=u.read(n);assert path not in src
   src[path]=payload;names[pathlib.PurePosixPath(path).name].add(sha(payload))
 assert all(len(v)==1 for v in names.values())
 assert 'script/constant.lua' in src and 'script/utility.lua' in src
 out=pathlib.Path(a.out);assert not out.exists()
 old={};m={}
 for i in d.infolist():
  if i.is_dir():continue
  old[i.filename]=d.read(i.filename)
 m={**old,**src}
 unchanged={k for k in old if not k.startswith('script/')}
 assert all(m[k]==old[k] for k in unchanged)
 # App packer places script entries in expansions/script, ahead of stock scripts.
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in sorted(m.items()):z.writestr(n,b)
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
  assert all(z.read(k)==v for k,v in m.items())
 result={'overlay_files':len(src),'changed_existing_scripts':sum(n in old and old[n]!=v for n,v in src.items()),'new_scripts':sum(n not in old for n in src),'preserved_non_script_files':len(unchanged),'output_sha256':sha(out.read_bytes()),'input_sha256':sha(pathlib.Path(a.delta).read_bytes()),'user_sha256':sha(pathlib.Path(a.user).read_bytes()),'runtime_scope':'Private staging only; not APK or effect test.'}
 pathlib.Path(a.report).write_text(json.dumps({'summary':result,'scripts':{n:sha(v) for n,v in sorted(src.items())}},indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
