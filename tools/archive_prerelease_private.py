#!/usr/bin/env python3
"""Move reviewed retired prerelease IDs into a private non-playable archive.
Preserves original rows and locale entries; uses existing EDOPro offline mapping fallback.
Does NOT create scripts or approve any card identities. Private review and native-init evidence
must be supplied and independent device/deck/effect tests remain necessary.
"""
import argparse,collections,hashlib,json,pathlib,re,sqlite3,unicodedata,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def norm(s):return unicodedata.normalize('NFC',re.sub(r'\s+',' ',s.strip()))
def db(z,n):
 c=sqlite3.connect(':memory:');c.deserialize(z.read(n));assert c.execute('pragma integrity_check').fetchone()==('ok',);return c
def run(a):
 b=zipfile.ZipFile(a.base);d=zipfile.ZipFile(a.delta)
 assert d.testzip() is None and b.testzip() is None
 approved=json.loads(pathlib.Path(a.approved).read_text())
 pairs={v['old']:v['new'] for v in approved};assert len(pairs)==len(approved) and len(set(pairs.values()))==len(pairs) and not(set(pairs)&set(pairs.values()))
 assert all(v['review'] in ('exact_text','semantic_review') and type(v['old']) is int and type(v['new']) is int for v in approved)
 all_data={};all_text={};delta_name='expansions/DMGX_V27_OFFLINE_DELTA.cdb'
 delta=db(d,delta_name)
 for z,prefix in [(b,'assets/defaults/expansions/'),(d,'expansions/')]:
  for n in z.namelist():
   if n.startswith(prefix) and n.endswith('.cdb'):
    c=db(z,n);dd={r[0]:r for r in c.execute('select * from datas')};tt={r[0]:r for r in c.execute('select * from texts')};assert dd.keys()==tt.keys()
    assert not(set(dd)&set(all_data));all_data.update(dd);all_text.update(tt);c.close()
 assert len(all_data)==25217
 delta_ids={r[0] for r in delta.execute('select id from datas')}
 assert set(pairs)<=delta_ids and set(pairs.values())<=set(all_data)
 assert not any(v[2] in pairs for v in all_data.values()),'live alias points to old passcode'
 refs={r[0]:r for r in sqlite3.connect('file:'+str(pathlib.Path(a.reference).resolve())+'?mode=ro',uri=True).execute('select * from texts')}
 th={r[0]:r for r in sqlite3.connect('file:'+str(pathlib.Path(a.thai).resolve())+'?mode=ro',uri=True).execute('select * from texts')}
 assert th.keys()==all_data.keys()
 # Reject references to retired IDs in actual bundled source (conservative literal scan).
 rx=re.compile(rb'(?<!\d)('+b'|'.join(str(i).encode() for i in pairs)+rb')(?!\d)')
 scripts={}
 for z,prefix in [(b,'assets/defaults/script/'),(d,'script/')]:
  for n in z.namelist():
   if n.startswith(prefix) and n.endswith('.lua'):scripts[n[len(prefix):]]=z.read(n)
 found=collections.defaultdict(list)
 for n,v in scripts.items():
  for old in set(rx.findall(v)):found[int(old)].append(n)
 assert not found,dict(found)
 runtime={}
 for q in pathlib.Path(a.qa).glob('all_staged_*.json'):
  j=json.loads(q.read_text());assert j['complete'];runtime.update({r['id']:r['baseline']['status'] for r in j['rows']})
 assert runtime.keys()==all_data.keys()
 # Archive exact old rows under config; never scan archive as gameplay CDB.
 archive=sqlite3.connect(':memory:')
 for name in ['datas','texts']:
  schema=delta.execute("select sql from sqlite_master where type='table' and name=?",(name,)).fetchone()[0];archive.execute(schema)
 rec=[]
 for v in approved:
  old,new=v['old'],v['new'];od,nd=all_data[old],all_data[new]
  assert od[1]&256 and nd[1] in (1,2,3) and od[2:]==nd[2:] and (not nd[2] or (nd[2] in all_data and nd[2] not in pairs and abs(nd[2]-new)>=10)),(old,new,'metadata')
  assert runtime[old]=='init_fail' and runtime[new]=='init_pass',(old,new,'runtime')
  assert norm(all_text[new][1])==norm(refs[new][1]) and norm(all_text[new][2])==norm(refs[new][2]),(old,new,'canonical source')
  if v['review']=='exact_text':
   assert norm(refs[old][1])==norm(refs[new][1]) and norm(refs[old][2])==norm(refs[new][2]),(old,new,'exact source')
  assert any(pathlib.PurePosixPath(p).name==f'c{new}.lua' for p in scripts),(old,new,'canonical script missing')
  assert not any(pathlib.PurePosixPath(p).name==f'c{old}.lua' for p in scripts),(old,new,'old script unexpectedly present')
  for table,row in [('datas',od),('texts',all_text[old])]:
   archive.execute(f'insert into {table} values ('+','.join(['?']*len(row))+')',row)
   delta.execute(f'delete from {table} where id=?',(old,))
  rec.append(dict(old=old,new=new,review=v['review'],old_row_sha=sha(json.dumps([od,all_text[old]],ensure_ascii=False).encode()),canonical_row_sha=sha(json.dumps([nd,all_text[new]],ensure_ascii=False).encode()),old_raw_text_matches_reference=norm(all_text[old][2])==norm(refs[old][2])))
 delta.commit();archive.commit()
 for c in (delta,archive):assert c.execute('pragma integrity_check').fetchone()==('ok',)
 assert {r[0] for r in delta.execute('select id from datas')}==delta_ids-set(pairs)
 assert {r[0] for r in archive.execute('select id from datas')}==set(pairs)
 assert {r[0] for r in archive.execute('select id from texts')}==set(pairs)
 assert {r[0]:r for r in archive.execute('select * from datas')}=={i:all_data[i] for i in pairs}
 assert {r[0]:r for r in archive.execute('select * from texts')}=={i:all_text[i] for i in pairs}
 archive_name='config/dmgx-retired/archived_prerelease.cdb';map_name='config/mappings.json'
 assert archive_name not in d.namelist() and map_name not in d.namelist()
 output=pathlib.Path(a.out);assert not output.exists()
 with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
  for zi in d.infolist():
   z.writestr(zi,delta.serialize() if zi.filename==delta_name else d.read(zi.filename))
  z.writestr(archive_name,archive.serialize())
  z.writestr(map_name,json.dumps({'mappings':sorted([list(x) for x in pairs.items()])},indent=2))
 with zipfile.ZipFile(output) as z:
  assert z.testzip() is None
  assert json.loads(z.read(map_name))['mappings']==sorted([list(x) for x in pairs.items()])
 report={'summary':{'total_catalog_ids':len(all_data),'active_gameplay_data_ids':len(all_data)-len(pairs),'retired_mapped_ids':len(pairs),'previous_visible_missing_scripts':61,'remaining_visible_missing_scripts':61-len(pairs),'output_sha256':sha(output.read_bytes()),'scope':'Private candidate migration; archived exact original rows; actual native EDOPro deck import and card effects/Android remain untested.'},'rows':rec}
 pathlib.Path(a.report).write_text(json.dumps(report,indent=2));print(json.dumps(report['summary'],indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for name in ['base','delta','approved','reference','thai','qa','out','report']:p.add_argument('--'+name,required=True)
 run(p.parse_args())
