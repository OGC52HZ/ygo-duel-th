#!/usr/bin/env python3
"""Private-source alignment only; no card contents included in this tool.
Updates English display texts iff independently verified against source and
script identity (or a normal non-Pendulum card). Never changes datas, scripts,
Thai locale, ID coverage, or user originals. Candidate list is a private QA input.
"""
import argparse, collections, hashlib, json, pathlib, re, sqlite3, unicodedata, zipfile

def sha(b): return hashlib.sha256(b).hexdigest()
def digest_row(r): return sha(json.dumps(r,ensure_ascii=False,separators=(',',':')).encode())
def norm(r): return tuple(unicodedata.normalize('NFC',re.sub(r'\s+',' ',v.strip())) if isinstance(v,str) else v for v in r)
def db(z,n):
 c=sqlite3.connect(':memory:');c.deserialize(z.read(n))
 assert c.execute('pragma integrity_check').fetchone()==('ok',),n
 return c
def script_index(z):
 result=collections.defaultdict(list)
 for n in z.namelist():
  m=re.search(r'(?:^|/)c(\d+)\.lua$',n)
  if m: result[int(m[1])].append(n)
 return result
def hs(z,paths):return {sha(z.read(n)) for n in paths}
def run(args):
 b=zipfile.ZipFile(args.base);u=zipfile.ZipFile(args.user)
 ids=json.loads(pathlib.Path(args.candidates).read_text())
 assert isinstance(ids,list) and all(type(x) is int and x>0 for x in ids) and len(ids)==len(set(ids))
 ids=set(ids)
 r=sqlite3.connect('file:'+str(pathlib.Path(args.reference).resolve())+'?mode=ro',uri=True)
 ref={i[0]:i for i in r.execute('select * from texts') if i[0] in ids}
 base={}; dbs={}; orig_data={}; orig_text={}; user=collections.defaultdict(list)
 for n in b.namelist():
  if not(n.startswith('assets/defaults/expansions/') and n.endswith('.cdb')):continue
  c=db(b,n);dbs[n]=c
  t={x[0]:x for x in c.execute('select * from texts')}
  d={x[0]:x for x in c.execute('select * from datas')}
  assert set(t)==set(d),n
  orig_data[n]=d;orig_text[n]=t
  for i in d:
   if i in ids:
    assert i not in base,i
    base[i]=(n,d[i],t[i])
 for n in u.namelist():
  if not n.endswith('.cdb') or not ('/expansions/' in n or '/repositories/' in n):continue
  c=db(u,n);t={x[0]:x for x in c.execute('select * from texts') if x[0] in ids}
  for d in c.execute('select * from datas'):
   if d[0] in t:user[d[0]].append((n,d,t[d[0]]))
  c.close()
 bs=script_index(b);us=script_index(u)
 report=[];modified=collections.defaultdict(set)
 for i in sorted(ids):
  n,d,t=base[i];en=ref.get(i)
  evidence={}
  if not en:
   report.append({'id':i,'status':'defer_missing_reference'});continue
  matches=[(p,dd,tt) for p,dd,tt in user[i] if dd==d and tt==en]
  is_normalized=norm(t)==norm(en)
  if not matches and not is_normalized:
   report.append({'id':i,'status':'defer_no_exact_source'});continue
  if not matches:
   matches=[(p,dd,tt) for p,dd,tt in user[i] if dd==d and norm(tt)==norm(en)]
  if not matches:
   report.append({'id':i,'status':'defer_no_normalized_source'});continue
  # Direct script, strict artwork alias (actual core rule), or plain normal non-Pendulum.
  # Check all user copies; do not silently adopt a differing script.
  if bs[i]:
   bh=hs(b,bs[i]);uh=hs(u,us[i])
   if len(bh)!=1 or uh!=bh:
    report.append({'id':i,'status':'defer_direct_script_version','base':sorted(bh),'user':sorted(uh)});continue
   method='same_direct_script';evidence['script_sha256']=next(iter(bh))
  elif us[i]:
   report.append({'id':i,'status':'defer_user_new_direct_script'});continue
  elif d[2] and 0<abs(d[2]-i)<10 and bs[d[2]]:
   bh=hs(b,bs[d[2]]);uh=hs(u,us[d[2]])
   if len(bh)!=1 or uh!=bh:
    report.append({'id':i,'status':'defer_alias_script_version','alias':d[2]});continue
   method='same_strict_alias_script';evidence.update(alias=d[2],script_sha256=next(iter(bh)))
  elif (d[4]&0x10) and not (d[4]&0x1000000):
   method='normal_nonpendulum'
  else:
   report.append({'id':i,'status':'defer_script_missing'});continue
  if t==en:
   report.append({'id':i,'status':'unchanged_already_exact'});continue
  cols=['name','desc']+['str%d'%j for j in range(1,17)]
  dbs[n].execute('update texts set '+','.join(f'"{x}"=?' for x in cols)+' where id=?',(*en[1:],i))
  modified[n].add(i)
  report.append(dict(id=i,status='aligned_text_only',source_members=[m[0] for m in matches],base_member=n,method=method,normalization_only=is_normalized,data_sha256=digest_row(d),old_text_sha256=digest_row(t),new_text_sha256=digest_row(en),**evidence))
 changed={};all_ids=set()
 for n,c in dbs.items():
  c.commit()
  assert c.execute('pragma integrity_check').fetchone()==('ok',)
  d={x[0]:x for x in c.execute('select * from datas')};t={x[0]:x for x in c.execute('select * from texts')}
  assert d==orig_data[n] and set(t)==set(orig_text[n])
  assert not(all_ids & set(d)),n
  all_ids.update(d)
  diff={i for i in t if t[i]!=orig_text[n][i]}
  assert diff==modified[n]
  assert all(t[i]==ref[i] for i in diff)
  if diff:changed[n]=c.serialize()
 out=pathlib.Path(args.out)
 assert out.resolve()!=pathlib.Path(args.base).resolve() and out.resolve()!=pathlib.Path(args.user).resolve()
 with zipfile.ZipFile(out,'w') as z:
  for zi in b.infolist(): z.writestr(zi,changed.get(zi.filename,b.read(zi.filename)))
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None
  assert z.namelist()==b.namelist()
  for i in z.infolist():
   if i.filename not in changed:assert i.CRC==b.getinfo(i.filename).CRC,i.filename
  for n in changed:
   c=db(z,n)
   assert {x[0]:x for x in c.execute('select * from datas')}==orig_data[n]
   assert {x[0] for x in c.execute('select * from texts')}==set(orig_text[n])
 summary={'candidate_count':len(ids),'base_card_count':len(all_ids),'statuses':dict(collections.Counter(x['status'] for x in report)),'aligned_methods':dict(collections.Counter(x['method'] for x in report if x['status']=='aligned_text_only')),'changed_members':{n:len(v) for n,v in modified.items() if v},'source_archive_sha256':sha(pathlib.Path(args.base).read_bytes()),'output_archive_sha256':sha(out.read_bytes()),'runtime_tested':False,'notes':'Source-text alignment only. Does not certify actual effects or Android. No metadata or scripts changed. Other candidates and prerelease IDs remain unresolved.'}
 pathlib.Path(args.report).write_text(json.dumps({'summary':summary,'rows':report},ensure_ascii=False,indent=2))
 print(json.dumps(summary,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for a in ['base','user','reference','candidates','out','report']:p.add_argument('--'+a,required=True)
 run(p.parse_args())
