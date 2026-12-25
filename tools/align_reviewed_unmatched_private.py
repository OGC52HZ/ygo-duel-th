#!/usr/bin/env python3
"""Apply individually reviewed source display-text corrections, fail closed on provenance.
Review manifest is supplied privately and not bundled with source code.
"""
import argparse,copy,collections,hashlib,json,pathlib,sqlite3,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def rh(row):return sha(json.dumps(row[1:],ensure_ascii=False,separators=(',',':')).encode())
def db(z,n):
 c=sqlite3.connect(':memory:');c.deserialize(z.read(n));assert c.execute('pragma integrity_check').fetchone()==('ok',);return c
def scripts(z,p):
 s=collections.defaultdict(set)
 for n in z.namelist():
  if n.startswith(p) and n.endswith('.lua'):s[pathlib.PurePosixPath(n).name].add(sha(z.read(n)))
 return s
def main(a):
 b=zipfile.ZipFile(a.base);d=zipfile.ZipFile(a.delta)
 review=json.loads(pathlib.Path(a.review).read_text());ids={r['id'] for r in review};assert len(ids)==len(review)
 refs={r[0]:r for r in sqlite3.connect('file:'+str(pathlib.Path(a.reference).resolve())+'?mode=ro',uri=True).execute('select * from texts') if r[0] in ids}
 qa={}
 for p in pathlib.Path(a.qa).glob('mapped_init_[0-9].json'):
  j=json.loads(p.read_text());assert j['complete'];qa.update({r['id']:r['baseline']['status'] for r in j['rows']})
 assert len(qa)==25170
 s1=scripts(b,'assets/defaults/script/');s2=scripts(d,'script/')
 records={};connections={};changed=collections.defaultdict(set)
 for stage,z,prefix in [('B',b,'assets/defaults/expansions/'),('D',d,'expansions/')]:
  for n in z.namelist():
   if not n.startswith(prefix) or not n.endswith('.cdb'):continue
   c=db(z,n);connections[stage,n]=c
   tt={r[0]:r for r in c.execute('select * from texts')}
   for row in c.execute('select * from datas'):
    if row[0] in ids:assert row[0] not in records;records[row[0]]=stage,n,row,tt[row[0]]
 audit=[]
 for rr in review:
  i=rr['id'];stage,n,row,txt=records[i];en=refs[i]
  if stage!=rr['stage'] or rh(row)!=rr['data_hash'] or rh(txt)!=rr['current_text_hash'] or rh(en)!=rr['pinned_text_hash']:
   audit.append(dict(id=i,status='defer_provenance_mismatch'));continue
  if rr['category']=='token_metadata':
   if not row[4]&0x4000:raise ValueError('not a token')
  elif qa[i]!='init_pass':
   audit.append(dict(id=i,status='defer_init_failed'));continue
  else:
   name=f'c{i}.lua';active=s2.get(name) or s1.get(name)
   # Actual direct script and exact reviewed user hashes, not arbitrary version.
   hashes={h for _,h in rr['user_scripts']}|{h for _,h in rr['direct']}
   if rr['category']=='script_missing_delta_required':
    hashes={h for p,h in rr['user_scripts'] if '/repositories/delta-bagooska/' in p}
   if not active or len(active)!=1 or not active<=hashes:
    audit.append(dict(id=i,status='defer_script_provenance_mismatch'));continue
  c=connections[stage,n]
  c.execute('update texts set name=?,desc=?,'+','.join(f'str{j}=?' for j in range(1,17))+' where id=?',(*en[1:],i))
  changed[stage,n].add(i);audit.append(dict(id=i,status='aligned',category=rr['category'],data_hash=rh(row),source_hash=rh(en)))
 replacements={}
 for key,c in connections.items():
  c.commit();assert c.execute('pragma integrity_check').fetchone()==('ok',)
  if changed[key]:replacements[key]=c.serialize()
 for stage,z,out in [('B',b,a.out_base),('D',d,a.out_delta)]:
  assert not pathlib.Path(out).exists()
  with zipfile.ZipFile(out,'w') as w:
   for zi in z.infolist():w.writestr(copy.copy(zi),replacements.get((stage,zi.filename),z.read(zi.filename)))
  with zipfile.ZipFile(out) as w:
   assert w.testzip() is None and w.namelist()==z.namelist()
   for zi in w.infolist():
    if (stage,zi.filename) not in replacements:assert zi.CRC==z.getinfo(zi.filename).CRC
    else:
     old=db(z,zi.filename);new=db(w,zi.filename)
     assert old.execute('select * from datas order by id').fetchall()==new.execute('select * from datas order by id').fetchall()
     o={x[0]:x for x in old.execute('select * from texts')};v={x[0]:x for x in new.execute('select * from texts')}
     assert o.keys()==v.keys() and {i for i in o if o[i]!=v[i]}==changed[stage,zi.filename]
     assert all(v[i]==refs[i] for i in changed[stage,zi.filename])
 report={'summary':{'statuses':dict(collections.Counter(r['status'] for r in audit)),'base_sha256':sha(pathlib.Path(a.out_base).read_bytes()),'delta_sha256':sha(pathlib.Path(a.out_delta).read_bytes()),'scope':'Text only, independently reviewed source provenance; no new runtime or device claim'},'rows':audit}
 pathlib.Path(a.report).write_text(json.dumps(report,indent=2));print(json.dumps(report['summary'],indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for s in ('base','delta','reference','review','qa','out-base','out-delta','report'):p.add_argument('--'+s,required=True)
 main(p.parse_args())
