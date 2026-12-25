#!/usr/bin/env python3
"""Repack a CI code-only EDOPro base with local private assets. No network or publishing."""
import argparse, hashlib, json, pathlib, re, struct, zipfile
P=pathlib.Path
SIG=re.compile(r'^META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))$',re.I)
NATIVE={'libEDOProClient.so','libassetcopier.so','libocgcore.so'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(name):
 p=P(name)
 if p.is_absolute() or '..' in p.parts or '\\' in name:raise ValueError(name)
def write(z,name,data,compress=zipfile.ZIP_DEFLATED):
 safe(name)
 z.writestr(name,data,compress_type=compress)
def check_manifest(data):
 for base,ix,fl in [('defaults','index.txt','filelist.txt'),('update','indexu.txt','filelistu.txt')]:
  p='assets/'+base+'/'
  dirs=set(data['assets/'+ix].decode('utf8').splitlines())
  listed=set(data['assets/'+fl].decode('utf8').splitlines())-dirs
  actual={n[len(p):] for n in data if n.startswith(p)}
  assert actual==listed,(base,len(actual),len(listed),list(actual-listed)[:5],list(listed-actual)[:5])
  assert {str(P(n).parent).replace('\\','/') for n in actual if '/' in n}<=dirs
  assert p+'libocgcorev8.so' in data
def main():
 a=argparse.ArgumentParser();a.add_argument('--base',type=P,required=True);a.add_argument('--assets',type=P,required=True);a.add_argument('--native',type=P,required=True);a.add_argument('--out',type=P,required=True);a.add_argument('--thai-db',type=P);a.add_argument('--delta',type=P);a.add_argument('--ffa-pack',type=P);a.add_argument('--ffa-profile',choices=('TESTED_EFFECTS_V2','TESTED_EFFECTS_V3','TESTED_EFFECTS_V4'));a.add_argument('--code-only-sha256');a.add_argument('--test-only',action='store_true')
 x=a.parse_args()
 if not x.test_only and not x.thai_db: raise SystemExit('Final build requires a separately verified Thai DB')
 if x.ffa_pack and (not x.ffa_profile or not x.code_only_sha256 or sha(x.base)!=x.code_only_sha256):raise SystemExit('FFA profile and verified compiled code-only base SHA-256 required')
 if not x.ffa_pack and (x.ffa_profile or x.code_only_sha256):raise SystemExit('FFA arguments require an FFA pack')
 if x.out.exists():raise SystemExit('Refuse to overwrite existing build')
 with zipfile.ZipFile(x.assets) as z:
  assert z.testzip() is None
  asset={n:z.read(n) for n in z.namelist() if n.startswith('assets/') and not n.endswith('/')}
 with zipfile.ZipFile(x.native) as z:
  assert z.testzip() is None
  native={n:z.read(n) for n in z.namelist() if n.startswith('lib/arm64-v8a/') and not n.endswith('/')}
 assert set(P(n).name for n in native)==NATIVE
 for name,d in native.items():
  assert d[:4]==b'\x7fELF' and d[4]==2 and struct.unpack('<H',d[18:20])[0]==183,name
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
   assert dz.testzip() is None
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
 check_manifest(asset)
 assert not any('Judais_Theme' in n or 'Duel_Academy.mp3' in n for n in asset)
 with zipfile.ZipFile(x.base) as base:
  assert base.testzip() is None
  assert len(base.namelist())==len(set(base.namelist()))
  assert not any(n.startswith(('assets/defaults/','assets/update/')) and not n.endswith('/') for n in base.namelist())
  assert not any(n.lower().endswith(('.mp3','.wav','.ogg','.flac')) for n in base.namelist())
  if x.ffa_pack:assert 'lib/arm64-v8a/libdmgx_ffa.so' in base.namelist()
  assert all(n.startswith('lib/arm64-v8a/') for n in base.namelist() if n.startswith('lib/') and not n.endswith('/'))
  # Preserve the compiled APK's install semantics. The legacy managed bot
  # requires installer extraction of its native runtime; the base controls this
  # in AndroidManifest.xml and its native entry compression. Never substitute
  # libraries from another build.
  native_names={n for n in base.namelist() if n.startswith('lib/arm64-v8a/') and not n.endswith('/')}
  base_native_compression={n:base.getinfo(n).compress_type for n in native_names}
  manifest_bytes=base.read('AndroidManifest.xml')
  assert set(native)<=native_names
  for n,d in native.items():
   assert base.read(n)==d,('native input does not match compiled base',n)
  with zipfile.ZipFile(x.out,'w',allowZip64=False) as out:
   for info in base.infolist():
    n=info.filename
    if info.is_dir() or SIG.fullmatch(n) or n in asset or n in native:continue
    safe(n);out.writestr(info,base.read(info))
   for n,d in sorted(asset.items()):write(out,n,d,zipfile.ZIP_STORED if n.endswith(('.so','.dll','.config')) else zipfile.ZIP_DEFLATED)
   for n,d in native.items():write(out,n,d,base_native_compression[n])
 with zipfile.ZipFile(x.out) as z:
  assert z.testzip() is None
  assert len(z.namelist())==len(set(z.namelist()))
  assert z.read('AndroidManifest.xml')==manifest_bytes
  assert {n:z.getinfo(n).compress_type for n in native_names}==base_native_compression
  for n,d in native.items():assert z.read(n)==d
  for n,d in asset.items():assert z.read(n)==d
  assert all(n in z.namelist() for n in ['AndroidManifest.xml','classes.dex','resources.arsc'])
 result={'test_only':x.test_only,'thai_db_included':bool(x.thai_db),'base_sha256':sha(x.base),'assets_sha256':sha(x.assets),'native_sha256':sha(x.native),'delta_sha256':sha(x.delta) if x.delta else None,'unsigned_sha256':sha(x.out),'bytes':x.out.stat().st_size,'assets_files':len(asset),'native_replaced':list(native),'gx_original_included':False,'ffa_experimental_pack':bool(x.ffa_pack),'ffa_profile':x.ffa_profile,'test_status':'archive integrity only, requires zipalign/signature/device test'}
 x.out.with_suffix('.report.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2))
if __name__=='__main__':main()

