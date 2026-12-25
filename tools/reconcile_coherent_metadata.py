#!/usr/bin/env python3
"""Version-align private DB rows using exact/normalized reference and proven script profile.
Staging only. Rejects ambiguous data and changes to battle stats/type/race/attribute/level
without separate review; no private inputs or card content embedded in this tool.
"""
import argparse,collections,hashlib,json,pathlib,re,sqlite3,unicodedata,zipfile

def sha(b):return hashlib.sha256(b).hexdigest()
def rowhash(r):return sha(json.dumps(r,ensure_ascii=False,separators=(',',':')).encode())
def norm(r):return tuple(unicodedata.normalize('NFC',re.sub(r'\s+',' ',v.strip())) if isinstance(v,str) else v for v in r)
def load(z,n):
 c=sqlite3.connect(':memory:');c.deserialize(z.read(n));assert c.execute('pragma integrity_check').fetchone()==('ok',);return c
def index_scripts(z,prefix):
 out=collections.defaultdict(list)
 for n in z.namelist():
  if n.startswith(prefix) and n.endswith('.lua'):
   out[pathlib.PurePosixPath(n).name].append((n,sha(z.read(n))))
 return out
def run(a):
 b=zipfile.ZipFile(a.base);u=zipfile.ZipFile(a.user);d=zipfile.ZipFile(a.delta)
 ids=set(json.loads(pathlib.Path(a.candidates).read_text()))
 ref={r[0]:r for r in sqlite3.connect('file:'+str(pathlib.Path(a.reference).resolve())+'?mode=ro',uri=True).execute('select * from texts') if r[0] in ids}
 qa={}
 for q in pathlib.Path(a.qa).glob('all_staged_*.json'):
  p=json.loads(q.read_text());assert p['complete'];qa.update({r['id']:r['baseline']['status'] for r in p['rows']})
 assert len(qa)==25217
 dbs={};old={};origdata={};origtext={};candidate=collections.defaultdict(list);other_data={}
 for n in b.namelist():
  if n.startswith('assets/defaults/expansions/') and n.endswith('.cdb'):
   c=load(b,n);dbs[n]=c
   dd={r[0]:r for r in c.execute('select * from datas')};tt={r[0]:r for r in c.execute('select * from texts')}
   assert dd.keys()==tt.keys();origdata[n]=dd;origtext[n]=tt
   for i,row in dd.items():
    if i in ids:assert i not in old;old[i]=(n,row,tt[i])
    other_data[i]=row
 for n in d.namelist():
  if n.startswith('expansions/') and n.endswith('.cdb'):
   c=load(d,n)
   for row in c.execute('select * from datas'):
    assert row[0] not in other_data;other_data[row[0]]=row
   c.close()
 for n in u.namelist():
  if not n.endswith('.cdb') or not ('/expansions/' in n or '/repositories/' in n):continue
  c=load(u,n);t={r[0]:r for r in c.execute('select * from texts') if r[0] in ids}
  for row in c.execute('select * from datas'):
   i=row[0]
   if i in t and i in ref and norm(t[i])==norm(ref[i]):candidate[i].append((n,row,t[i]==ref[i]))
  c.close()
 bs=index_scripts(b,'assets/defaults/script/');ds=index_scripts(d,'script/');us=index_scripts(u,'EDOPro/repositories/delta-bagooska/script/')
 rows=[];changes=collections.defaultdict(set)
 def defer(i,reason,**kw):rows.append(dict(id=i,status=reason,**kw))
 for i in sorted(ids):
  n,od,ot=old[i]
  c=candidate[i];exact=[v for v in c if v[2]]
  if exact:c=exact
  unique={v[1] for v in c}
  if len(unique)!=1:defer(i,'defer_ambiguous_source',count=len(unique));continue
  nd=next(iter(unique));columns=[j for j in range(1,11) if nd[j]!=od[j]]
  # Restrict to metadata-vs-version adjustments. Preserve battle/type/level values for explicit review.
  if not set(columns)<={1,2,3,10}:
   defer(i,'defer_battle_metadata',changed_columns=columns);continue
  if qa.get(i) not in ('init_pass','catalog_not_playable'):
   defer(i,'defer_previous_init_fail');continue
  # Existing and new exact-source script profile must be present (strict artwork alias rule).
  alias=nd[2];code=alias if alias and 0<abs(alias-i)<10 else i;name=f'c{code}.lua'
  active=ds.get(name) or bs.get(name)
  if active:
   hashes={h for _,h in active}
   if len(hashes)!=1:defer(i,'defer_ambiguous_script',script=name);continue
   if us[name] and hashes!={h for _,h in us[name]}:
    defer(i,'defer_source_script_hash',script=name);continue
  elif nd[4] and not(nd[4]&0x4000) and not((nd[4]&0x10) and not(nd[4]&0x1000000)) and not(nd[1]&4096):
   defer(i,'defer_script_missing',script=name);continue
  # Alias referencing absent or self-inconsistent ID is unsafe.
  if alias and alias not in other_data:
   defer(i,'defer_alias_target_missing',alias=alias);continue
  en=ref[i];cdb=dbs[n]
  if nd!=od:cdb.execute('update datas set ot=?,alias=?,setcode=?,type=?,atk=?,def=?,level=?,race=?,attribute=?,category=? where id=?',(*nd[1:],i))
  if en!=ot:cdb.execute('update texts set name=?,desc=?,'+','.join(f'str{j}=?' for j in range(1,17))+' where id=?',(*en[1:],i))
  if en!=ot or nd!=od:changes[n].add(i)
  rows.append(dict(id=i,status='staged',metadata_columns=columns,source_members=[v[0] for v in c],old_data=rowhash(od),new_data=rowhash(nd),old_text=rowhash(ot),new_text=rowhash(en),script=name,script_sha=next(iter({h for _,h in (active or [])}),None)))
 outmembers={}
 for n,c in dbs.items():
  c.commit();assert c.execute('pragma integrity_check').fetchone()==('ok',)
  tt={r[0]:r for r in c.execute('select * from texts')};dd={r[0]:r for r in c.execute('select * from datas')}
  assert tt.keys()==origtext[n].keys()==dd.keys()==origdata[n].keys()
  assert {i for i in tt if tt[i]!=origtext[n][i] or dd[i]!=origdata[n][i]}==changes[n]
  assert all(tt[i]==ref[i] for i in changes[n])
  assert all(dd[i][4:10]==origdata[n][i][4:10] for i in dd)
  if changes[n]:outmembers[n]=c.serialize()
 out=pathlib.Path(a.out);assert not out.exists()
 with zipfile.ZipFile(out,'w') as z:
  for zi in b.infolist():z.writestr(zi,outmembers.get(zi.filename,b.read(zi.filename)))
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None and z.namelist()==b.namelist()
  for zi in z.infolist():
   if zi.filename not in outmembers:assert zi.CRC==b.getinfo(zi.filename).CRC
 p={'summary':{'candidate_count':len(ids),'statuses':dict(collections.Counter(r['status'] for r in rows)),'modified_rows':sum(map(len,changes.values())),'changed_metadata':sum(1 for r in rows if r['status']=='staged' and r['metadata_columns']),'output_sha256':sha(out.read_bytes()),'runtime_scope':'Staging only, requires actual post-stage initialization regression, rule effects not validated.'},'rows':rows}
 pathlib.Path(a.report).write_text(json.dumps(p,indent=2));print(json.dumps(p['summary'],indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for name in ['base','user','delta','reference','qa','candidates','out','report']:p.add_argument('--'+name,required=True)
 run(p.parse_args())
