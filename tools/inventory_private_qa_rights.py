#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Create a local pending provenance inventory from exact QA-stage inputs.
This is not an APK rights approval ledger. Never distributes, grants or infers rights.
"""
import argparse,collections,hashlib,json,pathlib,re,zipfile
P=pathlib.Path
MKEYS={'assets/index.txt','assets/indexu.txt','assets/filelist.txt','assets/filelistu.txt'}
EXCLUDED=('.so','.dll','.dylib','.exe','.jar','.dex','.apk','.aar','.mp3','.wav','.ogg','.flac','.m4a','.aac','.opus','.wma','.mid','.midi','.mp4','.mkv','.webm','.aiff','.aif','.ape','.caf','.amr')
FONTS={
 '645cf03578458c478709fb140ddb5cf0887f33faae28c7df12f029693b54bae1':'OFL Noto JP candidate',
 'bf606b68f3e5427a7fb07be4c358ea689b4d53dc733dd5a6d1d6a17dc8e7015d':'OFL Noto JP notice',
 '8242bd1e55368b27e32455260754cf9aa58f3ad7ea80664b66c21f1b09910d6c':'OFL Noto Math candidate',
 '075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125':'OFL Noto Math notice',
 'b69953e421b7e20ac633214ea248c80f154e7f575beb97886ea00f419e69c939':'Primary font identity only'}
def digest(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def names(z):
 n=[i.filename for i in z.infolist() if not i.is_dir()]
 assert len(n)==len(set(n))
 for p in n:
  t=pathlib.PurePosixPath(p)
  assert p and not t.is_absolute() and '..' not in t.parts and '\\' not in p and t.as_posix()==p
 return n
def kind(n):
 if n in MKEYS:return 'generated_asset_manifest'
 r=n.split('/',2)[-1]
 if r.startswith('pics/'):return 'card_reference_tile'
 if r.endswith('.lua'):return 'lua_script'
 if r.endswith('.cdb'):return 'card_database'
 if r.lower().endswith(('.ttf','.otf','.ttc','.woff','.woff2')):return 'font'
 if r.lower().endswith(('.png','.jpg','.jpeg','.bmp','.webp','.gif','.svg','.ico')):return 'ui_graphic'
 if r.lower().endswith('.ydk'):return 'deck_list'
 if any(x in r.rsplit('/',1)[-1].lower() for x in ('license','licence','notice','credit','copying')):return 'notice'
 if r.startswith('config/') or r.lower().endswith(('.conf','.xml','.ini','.json','.txt')):return 'configuration_or_text'
 return 'other'
def main():
 if not __debug__:raise SystemExit('validation must remain enabled')
 p=argparse.ArgumentParser()
 for k in ('stage','base','delta','locale','texture-evidence','out'):p.add_argument('--'+k,type=P,required=True)
 a=p.parse_args()
 assert a.out.name.endswith('_PENDING.json') and not a.out.exists()
 tex={}
 for h,lic in re.findall(r'\|\s*`([0-9a-f]{40})`\s*\|\s*(AGPLv3\+|GPLv2)\s*\|',a.texture_evidence.read_text()):
  assert h not in tex or tex[h]==lic
  tex[h]=lic
 assert len(tex)>0
 inp={name:{'sha256':filehash(path)} for name,path in [('base',a.base),('delta',a.delta),('locale',a.locale)]}
 counts=collections.Counter();oc=collections.Counter();ev=collections.Counter();entries={}
 with zipfile.ZipFile(a.base) as b,zipfile.ZipFile(a.delta) as d,zipfile.ZipFile(a.locale) as l,zipfile.ZipFile(a.stage) as s:
  zips={'base':b,'delta':d,'locale':l}
  candidate={}
  for n in names(b):
   if n in MKEYS or n=='BUILD_INPUT_REPORT.json':continue
   assert n.startswith(('assets/defaults/','assets/update/'))
   if not n.lower().endswith(EXCLUDED):candidate[n]=('base',n)
  for n in names(d):
   dest='expansions/'+n if n.startswith('script/') else n
   if not dest.startswith(('expansions/','config/','pics/')) or n.lower().endswith(EXCLUDED):continue
   for v in (('defaults',) if n.startswith('pics/') else ('defaults','update')):
    candidate['assets/'+v+'/'+dest]=('delta',n)
  for n in ('config/languages/Thai/cardsTH.cdb','config/languages/Thai/strings.conf'):
   for v in ('defaults','update'):candidate['assets/'+v+'/'+n]=('locale',n)
  actual=set(names(s))
  assert actual==set(candidate)|MKEYS
  for n in sorted(actual):
   data=s.read(n);h=digest(data);assert not data.startswith(b'\x7fELF') and not n.lower().endswith(EXCLUDED)
   cat=kind(n);counts[cat]+=1;refs=[]
   if n in MKEYS:
    origin='generated_asset_manifest';src=None
   else:
    origin,src=candidate[n]
    assert data==zips[origin].read(src),('source identity mismatch',origin)
   oc[origin]+=1
   if cat=='ui_graphic':
    blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    if blob in tex:refs.append('Exact credited stock texture '+tex[blob]);ev['credited_stock_texture_exact']+=1
   if h in FONTS:
    refs.append(FONTS[h]);ev['font_or_notice_exact_identity']+=1
   if cat=='lua_script':
    refs.append('Prior category-level Lua lineage audit; individual match not established here')
   # Source identity or aggregate evidence does not establish legal permission.
   entries[n]={'sha256':h,'bytes':len(data),'category':cat,'source_kind':origin,'source_member':src,'candidate_evidence':refs,'review':'pending','rights':'unverified','distribution_permission':'not-reviewed'}
 summary={'state':'PENDING_NOT_RELEASE_NOT_APK','stage_sha256':filehash(a.stage),'input_archives':inp,'entries_total':len(entries),'approved_entries':0,'unverified_entries':len(entries),'category_counts':dict(sorted(counts.items())),'origin_counts':dict(sorted(oc.items())),'exact_prior_evidence_counts':dict(sorted(ev.items()))}
 result={'inventory_schema':1,'summary':summary,'entries':entries}
 a.out.write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n',encoding='utf-8')
 print(json.dumps(dict(summary,inventory_sha256=filehash(a.out)),indent=2,sort_keys=True))
if __name__=='__main__':main()
