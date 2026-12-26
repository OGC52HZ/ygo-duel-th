#!/usr/bin/env python3
"""Repack a verified modern code-only base with local private assets. Internal QA only; no network or publishing."""
import argparse, hashlib, json, pathlib, re, struct, zipfile
P=pathlib.Path
SIG=re.compile(r'^META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))$',re.I)
NATIVE={'libEDOProClient.so','libassetcopier.so','libocgcore.so','libopenal.so','libdmgx_ffa.so','libwindbotaot.so','libe_sqlite3.so','libdmgx_wb_bridge.so'}
MEDIA=('.mp3','.wav','.ogg','.flac','.m4a','.aac','.opus','.wma','.mid','.midi','.mp4','.mkv','.webm','.aiff','.aif','.ape','.caf','.amr')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(name):
 p=pathlib.PurePosixPath(name)
 if not name or p.is_absolute() or '..' in p.parts or '\\' in name or p.as_posix()!=name:raise ValueError(name)
def write(z,name,data,compress=zipfile.ZIP_DEFLATED):
 safe(name)
 z.writestr(name,data,compress_type=compress)
def check_manifest(data):
 for base,ix,fl in [('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt')]:
  p='assets/'+base+'/'
  dir_lines=data['assets/'+ix].decode('utf8').splitlines()
  file_lines=data['assets/'+fl].decode('utf8').splitlines()
  assert len(dir_lines)==len(set(dir_lines)) and len(file_lines)==len(set(file_lines))
  for n in dir_lines+file_lines:safe(n)
  dirs=set(dir_lines)
  listed=set(file_lines)-dirs
  actual={n[len(p):] for n in data if n.startswith(p)}
  assert actual==listed,(base,len(actual),len(listed),list(actual-listed)[:5],list(listed-actual)[:5])
  assert {str(P(n).parent).replace('\\','/') for n in actual if '/' in n}<=dirs
  assert p+'libocgcorev8.so' in data
def check_elf(name,b):
 assert b[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",b,18)[0]==183,name
 off=struct.unpack_from("<Q",b,32)[0];size,count=struct.unpack_from("<HH",b,54)
 ph=[struct.unpack_from("<IIQQQQQQ",b,off+i*size) for i in range(count)]
 loads=[seg[-1] for seg in ph if seg[0]==1]
 relro=[seg[3]+seg[6] for seg in ph if seg[0]==0x6474e552]
 assert loads and all(v>=16384 for v in loads),name
 assert relro and all(v%16384==0 for v in relro),(name,relro)

def check_audio(asset,manifest):
 # Explicit exact allowlist only. Any new media is rejected, not silently accepted.
 assert manifest.get("version")==1 and isinstance(manifest.get("files"),dict)
 allowed=manifest["files"]
 assert allowed
 for rel,v in allowed.items():
  safe(rel);assert rel.startswith("sound/") and rel.lower().endswith(MEDIA)
  assert re.fullmatch(r"[0-9a-f]{64}",v["sha256"])
  assert v["source_kind"] in ("original_generated_bgm","user_audio_normalized_pcm","prior_private_phase_voice_checkpoint")
  if "sound/BGM/" in rel or rel.lower().endswith(".mp3"):
   assert v["source_kind"]=="original_generated_bgm",rel
 expected={"assets/"+variant+"/"+rel for variant in ("defaults","update") for rel in allowed}
 actual={n for n in asset if n.lower().endswith(MEDIA)}
 assert expected==actual,("unapproved or missing media",sorted(actual-expected),sorted(expected-actual))
 for variant in ("defaults","update"):
  for rel,v in allowed.items():
   data=asset["assets/"+variant+"/"+rel]
   assert len(data)==v["bytes"] and hashlib.sha256(data).hexdigest()==v["sha256"],rel
 assert all(asset["assets/defaults/"+rel]==asset["assets/update/"+rel] for rel in allowed)

def main():
 if not __debug__:raise SystemExit("Do not run with Python -O; validation must be enabled")
 a=argparse.ArgumentParser()
 for k in ("base","assets","native-manifest","audio-manifest","out","thai-db","delta"):
  a.add_argument("--"+k,type=P,required=True)
 a.add_argument("--ffa-pack",type=P);a.add_argument("--ffa-profile",choices=("TESTED_EFFECTS_V2","TESTED_EFFECTS_V3","TESTED_EFFECTS_V4"))
 a.add_argument("--test-only",action="store_true",required=True)
 x=a.parse_args()
 if not x.test_only or not any(t in x.out.name for t in ("NOT_FINAL","INTERNAL_QA")):
  raise SystemExit("Internal QA only. Use explicit NOT_FINAL or INTERNAL_QA filename.")
 if bool(x.ffa_pack)!=bool(x.ffa_profile):raise SystemExit("FFA pack and profile must be supplied together")
 temp=x.out.with_name(x.out.name+'.building')
 if x.out.exists() or temp.exists() or x.out.with_suffix(".report.json").exists():raise SystemExit("Refuse to overwrite an existing output")
 manifest=json.loads(x.native_manifest.read_text())
 assert manifest.get("status")=="internal_qa", "A separately verified internal base manifest is required"
 assert manifest.get("base_sha256")==sha(x.base)
 assert isinstance(manifest.get("native_libraries"),dict) and set(manifest["native_libraries"])==NATIVE
 audio_manifest=json.loads(x.audio_manifest.read_text())
 with zipfile.ZipFile(x.assets) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
  asset={}
  for n in z.namelist():
   if n.endswith("/") or not n.startswith("assets/"):continue
   safe(n)
   assert n.startswith(("assets/defaults/","assets/update/")) or n in ("assets/index.txt","assets/filelist.txt","assets/indexu.txt","assets/filelistu.txt"),n
   asset[n]=z.read(n)
 with zipfile.ZipFile(x.base) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
  assert not any(n.startswith(("assets/defaults/","assets/update/")) and not n.endswith("/") for n in z.namelist())
  assert not any("mono" in n.lower() or "assets/assemblies/" in n or n.lower().endswith(MEDIA) or n.endswith(".cdb") for n in z.namelist())
  native={n:z.read(n) for n in z.namelist() if n.startswith("lib/arm64-v8a/") and not n.endswith("/")}
  assert len(native)==len(NATIVE) and set(P(n).name for n in native)==NATIVE
  assert all(n.startswith("lib/arm64-v8a/") for n in z.namelist() if n.startswith("lib/") and not n.endswith("/"))
  for n,d in native.items():
   safe(n);check_elf(n,d)
   assert z.getinfo(n).compress_type==zipfile.ZIP_DEFLATED,n
   assert hashlib.sha256(d).hexdigest()==manifest["native_libraries"][P(n).name],n
 # Use the core compiled beside the client, not the old extracted .so.
 for v in ('defaults','update'):asset['assets/'+v+'/libocgcorev8.so']=native['lib/arm64-v8a/libocgcore.so']
 if x.thai_db:
  import sqlite3
  with sqlite3.connect('file:'+str(x.thai_db.resolve())+'?mode=ro',uri=True) as c:
   assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
   assert c.execute('select count(*) from texts').fetchone()[0]==25217
  for v,fl in [('defaults','filelist.txt'),('update','filelistu.txt')]:
   name='config/languages/Thai/cardsTH.cdb'
   asset['assets/'+v+'/'+name]=x.thai_db.read_bytes()
   paths=set(asset['assets/'+fl].decode().splitlines());paths.add(name)
   asset['assets/'+fl]=('\n'.join(sorted(paths))+'\n').encode()
 if x.delta:
  import sqlite3
  with zipfile.ZipFile(x.delta) as dz:
   assert dz.testzip() is None and len(dz.namelist())==len(set(dz.namelist()))
   for n in dz.namelist():
    if n.endswith('/'):continue
    safe(n)
    if n.startswith('script/'):
     dest='expansions/'+n
    elif n.startswith(('expansions/','config/','pics/')):
     dest=n
    else:continue
    for v in (('defaults',) if n.startswith('pics/') else ('defaults','update')):
     asset['assets/'+v+'/'+dest]=dz.read(n)
  for v,ix,fl in [('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt')]:
   prefix='assets/'+v+'/'
   files=sorted(n[len(prefix):] for n in asset if n.startswith(prefix))
   dirs=set(asset['assets/'+ix].decode().splitlines())
   for f in files:
    parent=P(f).parent
    while parent!=P('.'):
     dirs.add(parent.as_posix());parent=parent.parent
   asset['assets/'+ix]=('\n'.join(sorted(dirs))+'\n').encode()
   asset['assets/'+fl]=('\n'.join(sorted(dirs|set(files)))+'\n').encode()
  data_ids=set()
  for n,b in asset.items():
   if n.startswith('assets/defaults/expansions/') and n.endswith('.cdb'):
    with sqlite3.connect(':memory:') as c:
     c.deserialize(b)
     assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
     ids={r[0] for r in c.execute('select id from datas')}
     if n.endswith('/DMGX_V27_OFFLINE_DELTA.cdb'): assert len(ids)<=2550
     assert not data_ids&ids,(n,'duplicate active card ID')
     data_ids |= ids
  retired=set();unmapped=set()
  archive_path='assets/defaults/config/dmgx-retired/archived_prerelease.cdb'
  if archive_path in asset:
   with sqlite3.connect(':memory:') as c:
    c.deserialize(asset[archive_path]);assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
    retired={r[0] for r in c.execute('select id from datas')}
    assert retired=={r[0] for r in c.execute('select id from texts')}
   assert not data_ids&retired
   m=json.loads(asset['assets/defaults/config/mappings.json'])['mappings']
   assert len(m)==len(retired) and {a for a,b in m}==retired and all(b in data_ids for a,b in m)
   for p in ('config/dmgx-retired/archived_prerelease.cdb','config/mappings.json'):
    assert asset['assets/defaults/'+p]==asset['assets/update/'+p]
  unsupported_path='assets/defaults/config/dmgx-retired/unsupported_prerelease.cdb'
  if unsupported_path in asset:
   if not x.test_only:raise SystemExit('Unmapped retired IDs require an explicit reviewed release decision; not final')
   with sqlite3.connect(':memory:') as c:
    c.deserialize(asset[unsupported_path]);assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
    unmapped={r[0] for r in c.execute('select id from datas')};assert unmapped=={r[0] for r in c.execute('select id from texts')}
   assert not (unmapped&(data_ids|retired))
   status=json.loads(asset['assets/defaults/config/dmgx-retired/unsupported_manifest.json'])
   assert set(status['unsupported'])==unmapped and status['auto_redirect'] is False
   for p in ('config/dmgx-retired/unsupported_prerelease.cdb','config/dmgx-retired/unsupported_manifest.json'):
    assert asset['assets/defaults/'+p]==asset['assets/update/'+p]
  assert len(data_ids|retired|unmapped)==25217
  if x.thai_db:
   with sqlite3.connect('file:'+str(x.thai_db.resolve())+'?mode=ro',uri=True) as c: assert data_ids|retired|unmapped=={r[0] for r in c.execute('select id from texts')}
 if x.ffa_pack:
  if not x.test_only:raise SystemExit('Experimental FFA pack is restricted to internal QA until full Android and compatibility release evidence')
  import sqlite3
  with zipfile.ZipFile(x.ffa_pack) as z:
   assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
   fp='ffa-private/'
   manifest=z.read(fp+'ffa-pack.tsv')
   rows=[line.split('\t') for line in manifest.decode('utf-8').splitlines()]
   assert rows[0]==['DMGX_FFA_PACK_V1']
   assert [r for r in rows if r[0]=='profile']==[['profile',x.ffa_profile]]
   files={r[1]:r[2] for r in rows if r[0]=='file' and len(r)==3}
   assert len(files)==sum(r[0]=='file' for r in rows)
   assert 'cards.cdb' in files and 'script/constant.lua' in files and 'script/utility.lua' in files
   all_cards=[r for r in rows if r[0]=='card']; effects=[r for r in rows if r[0]=='effect']
   for name,digest in files.items():
    safe(name);assert name=='cards.cdb' or name.startswith('script/')
    assert hashlib.sha256(z.read(fp+name)).hexdigest()==digest
   with sqlite3.connect(':memory:') as c:
    c.deserialize(z.read(fp+'cards.cdb'));assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
    ids={str(r[0]) for r in c.execute('select id from datas')};assert ids=={r[1] for r in all_cards}
    assert len(ids)==len(all_cards) and len(effects)>0
   names=[fp+'ffa-pack.tsv']+[fp+n for n in files]+[n for n in z.namelist() if n.startswith(fp+'deck/') and n.endswith('.ydk')]
   assert len(names)==len(set(names)) and any(n.endswith('.ydk') for n in names)
   for n in names:
    safe(n)
    for v in ('defaults','update'):asset['assets/'+v+'/'+n]=z.read(n)
  for v,ix,fl in [('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt')]:
   prefix='assets/'+v+'/'
   files=sorted(n[len(prefix):] for n in asset if n.startswith(prefix))
   dirs=set(asset['assets/'+ix].decode().splitlines())
   for f in files:
    parent=P(f).parent
    while parent!=P('.'):
     dirs.add(parent.as_posix());parent=parent.parent
   asset['assets/'+ix]=('\n'.join(sorted(dirs))+'\n').encode()
   asset['assets/'+fl]=('\n'.join(sorted(dirs|set(files)))+'\n').encode()
 # The separately verified runtime Thai locale must win over any older delta locale.
 thai=x.thai_db.read_bytes()
 for variant in ("defaults","update"):
  name="assets/"+variant+"/config/languages/Thai/cardsTH.cdb"
  assert name in asset
  asset[name]=thai
 check_manifest(asset)
 check_audio(asset,audio_manifest)
 with zipfile.ZipFile(x.base) as base:
  assert base.testzip() is None
  assert len(base.namelist())==len(set(base.namelist()))
  assert not any(n.startswith(('assets/defaults/','assets/update/')) and not n.endswith('/') for n in base.namelist())
  assert not any(n.lower().endswith(MEDIA) or 'mono' in n.lower() or 'assets/assemblies/' in n for n in base.namelist())
  if x.ffa_pack:assert 'lib/arm64-v8a/libdmgx_ffa.so' in base.namelist()
  assert all(n.startswith('lib/arm64-v8a/') for n in base.namelist() if n.startswith('lib/') and not n.endswith('/'))
  # Preserve compiled manifest and native extraction semantics; use all eight
  # same compiled base libraries without substitutions or legacy Mono restoration.
  native_names={n for n in base.namelist() if n.startswith('lib/arm64-v8a/') and not n.endswith('/')}
  base_native_compression={n:base.getinfo(n).compress_type for n in native_names}
  manifest_bytes=base.read('AndroidManifest.xml')
  assert set(native)==native_names
  for n,d in native.items():
   assert base.read(n)==d,('native input does not match compiled base',n)
  with zipfile.ZipFile(temp,'w',allowZip64=False) as out:
   for info in base.infolist():
    n=info.filename
    if info.is_dir() or SIG.fullmatch(n) or n in asset or n in native:continue
    safe(n);out.writestr(info,base.read(info))
   for n,d in sorted(asset.items()):write(out,n,d,zipfile.ZIP_STORED if n.endswith(('.so','.dll','.config')) else zipfile.ZIP_DEFLATED)
   for n,d in native.items():write(out,n,d,base_native_compression[n])
 with zipfile.ZipFile(temp) as z:
  assert z.testzip() is None
  assert len(z.namelist())==len(set(z.namelist()))
  assert z.read('AndroidManifest.xml')==manifest_bytes
  assert {n:z.getinfo(n).compress_type for n in native_names}==base_native_compression
  for n,d in native.items():assert z.read(n)==d
  for n,d in asset.items():assert z.read(n)==d
  assert all(n in z.namelist() for n in ['AndroidManifest.xml','classes.dex','resources.arsc'])
 temp.replace(x.out)
 result={'test_only':x.test_only,'thai_db_included':bool(x.thai_db),'base_sha256':sha(x.base),'assets_sha256':sha(x.assets),'native_manifest_sha256':sha(x.native_manifest),'audio_manifest_sha256':sha(x.audio_manifest),'delta_sha256':sha(x.delta) if x.delta else None,'unsigned_sha256':sha(x.out),'bytes':x.out.stat().st_size,'assets_files':len(asset),'native_preserved':list(native),'gx_original_included':False,'ffa_experimental_pack':bool(x.ffa_pack),'ffa_profile':x.ffa_profile,'test_status':'archive integrity only, requires zipalign/signature/device test'}
 x.out.with_suffix('.report.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()

