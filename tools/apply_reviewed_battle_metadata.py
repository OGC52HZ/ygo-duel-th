#!/usr/bin/env python3
"""Apply individually reviewed private battle metadata version candidates.
Requires a private report with exact old/new columns/member, source text, script provenance.
No user card data is embedded. All outputs need effect/Android tests; source matches alone
and initialization are not gameplay certification.
"""
import argparse,collections,copy,hashlib,json,pathlib,sqlite3,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def db(z,n):
 c=sqlite3.connect(':memory:');c.deserialize(z.read(n));assert c.execute('pragma integrity_check').fetchone()==('ok',);return c
def scripts(z,prefix):
 x=collections.defaultdict(set)
 for n in z.namelist():
  if n.startswith(prefix) and n.endswith('.lua'):x[pathlib.PurePosixPath(n).name].add(sha(z.read(n)))
 return x
def run(a):
 b=zipfile.ZipFile(a.base);d=zipfile.ZipFile(a.delta);u=zipfile.ZipFile(a.user)
 review=json.loads(pathlib.Path(a.review).read_text())['rows']
 r=sqlite3.connect('file:'+str(pathlib.Path(a.reference).resolve())+'?mode=ro',uri=True)
 refs={x[0]:x for x in r.execute('select * from texts')}
 bs=scripts(b,'assets/defaults/script/');ds=scripts(d,'script/')
 base_db={};user_db={};changes=collections.defaultdict(set);audit=[]
 col=['id','ot','alias','setcode','type','atk','def','level','race','attribute','category']
 all_data={}
 for z,p in [(b,'assets/defaults/expansions/'),(d,'expansions/')]:
  for n in z.namelist():
   if n.startswith(p) and n.endswith('.cdb'):
    c=db(z,n)
    for rr in c.execute('select * from datas'):
     assert rr[0] not in all_data;all_data[rr[0]]=rr
    if z==b:base_db[n]=c
 for e in review:
  i=e['id'];category=e['category']
  if category.startswith('defer'):
   audit.append(dict(id=i,status='defer',category=category));continue
  assert e['pinned_match']
  old=base_db[e['old_member']]
  if e['new_member'] not in user_db:user_db[e['new_member']]=db(u,e['new_member'])
  new=user_db[e['new_member']]
  od=old.execute('select * from datas where id=?',(i,)).fetchone();nd=new.execute('select * from datas where id=?',(i,)).fetchone()
  en=new.execute('select * from texts where id=?',(i,)).fetchone()
  assert en==refs[i],(i,'reference text mismatch')
  changed={col[j]:[od[j],nd[j]] for j in range(1,len(col)) if od[j]!=nd[j]}
  assert changed==e['changed_fields'],(i,changed,e['changed_fields'])
  alias=nd[2]
  if alias and alias not in all_data:
   audit.append(dict(id=i,status='defer_alias_missing',alias=alias));continue
  code=alias if alias and 0<abs(alias-i)<10 else i;name=f'c{code}.lua'
  active=ds[name] or bs[name]
  # Exact script sources supplied in private review; token or normal rows need no script.
  expected={h for p,h in e.get('script_paths',[]) if pathlib.PurePosixPath(p).name==name}
  if active and (len(active)!=1 or not active<=expected):
   audit.append(dict(id=i,status='defer_script_hash',category=category));continue
  if not active and not(nd[4]&0x4000) and not((nd[4]&0x10) and not(nd[4]&0x1000000)) and nd[4] and not(nd[1]&4096):
   audit.append(dict(id=i,status='defer_missing_script',category=category));continue
  old.execute('update datas set '+','.join(f'"{q}"=?' for q in col[1:])+' where id=?',(*nd[1:],i))
  old.execute('update texts set name=?,desc=?,'+','.join(f'str{j}=?' for j in range(1,17))+' where id=?',(*en[1:],i))
  changes[e['old_member']].add(i)
  audit.append(dict(id=i,status='staged',category=category,fields=changed,source_member=e['new_member'],script_hash=next(iter(active),None)))
 replacements={}
 for n,c in base_db.items():
  c.commit();assert c.execute('pragma integrity_check').fetchone()==('ok',)
  if changes[n]:
   o=db(b,n);od={x[0]:x for x in o.execute('select * from datas')};nd={x[0]:x for x in c.execute('select * from datas')};ot={x[0]:x for x in o.execute('select * from texts')};nt={x[0]:x for x in c.execute('select * from texts')}
   assert od.keys()==nd.keys()==ot.keys()==nt.keys()
   assert {i for i in od if od[i]!=nd[i] or ot[i]!=nt[i]}==changes[n]
   replacements[n]=c.serialize()
 out=pathlib.Path(a.out);assert not out.exists()
 with zipfile.ZipFile(out,'w') as z:
  for zi in b.infolist():z.writestr(copy.copy(zi),replacements.get(zi.filename,b.read(zi.filename)))
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None and z.namelist()==b.namelist()
  for zi in z.infolist():
   if zi.filename not in replacements:assert zi.CRC==b.getinfo(zi.filename).CRC
 s={'candidate_count':len(review),'statuses':dict(collections.Counter(x['status'] for x in audit)),'output_sha256':sha(out.read_bytes()),'scope':'Candidate source version alignment; actual rules/init/Android still separate.'}
 pathlib.Path(a.report).write_text(json.dumps({'summary':s,'rows':audit},indent=2));print(json.dumps(s,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for s in ('base','delta','user','reference','review','out','report'):p.add_argument('--'+s,required=True)
 run(p.parse_args())
