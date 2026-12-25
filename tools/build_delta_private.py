#!/usr/bin/env python3
"""Create private offline supplemental CDB from the owner's archive, not a final playable claim."""
import argparse, sqlite3, zipfile, pathlib, re, csv, collections, hashlib, json
P=pathlib.Path
a=argparse.ArgumentParser();a.add_argument('--archive',type=P,required=True);a.add_argument('--original-assets',type=P,required=True);a.add_argument('--reference',type=P,required=True);a.add_argument('--thai',type=P,required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args()
x.out.mkdir(parents=True,exist_ok=False)
base=set();base_data={};base_text={}
for p in (x.original_assets/'assets/defaults').rglob('*.cdb'):
 with sqlite3.connect('file:'+str(p.resolve())+'?mode=ro',uri=True) as c:
  try:
   for d in c.execute('select * from datas'):base.add(d[0]);base_data[d[0]]=d
   for d in c.execute('select * from texts'):base_text[d[0]]=d
  except sqlite3.Error:pass
with sqlite3.connect(x.thai) as c:ids={r[0] for r in c.execute('select id from texts')}
with sqlite3.connect(x.reference) as c:
 ref={r[0]:r for r in c.execute('select * from texts')};prov=dict(c.execute('select * from provenance'))
missing=ids-base;assert len(ids)==25217 and len(missing)==2550
candidates=collections.defaultdict(list);all_data=dict(base_data)
with zipfile.ZipFile(x.archive) as z:
 assert z.testzip() is None
 names=z.namelist();script_candidates=collections.defaultdict(list)
 for name in names:
  m=re.search(r'/c(\d+)\.lua$',name)
  if m:script_candidates[int(m.group(1))].append(name)
 for n in [n for n in names if n.endswith('.cdb')]:
  with sqlite3.connect(':memory:') as c:
   c.deserialize(z.read(n))
   try:
    ts={t[0]:t for t in c.execute('select * from texts')}
    for row in c.execute('select * from datas'):
     all_data[row[0]]=row
     if row[0] in missing:candidates[row[0]].append((n,row,ts.get(row[0])))
   except sqlite3.Error:pass
 rows=[];missing_scripts=[];scripts_added=[];counts=collections.Counter()
 out=x.out/'expansions';out.mkdir()
 with sqlite3.connect(out/'DMGX_V27_OFFLINE_DELTA.cdb') as c:
  schema=sqlite3.connect(x.original_assets/'assets/defaults/expansions/cards.cdb')
  for sql, in schema.execute("select sql from sqlite_master where type='table'"):c.execute(sql)
  schema.close()
  for i in sorted(missing):
   cand=candidates[i]; assert cand
   en=ref.get(i)
   exact=[v for v in cand if v[2]==en and en is not None]
   same=[v for v in cand if v[2] and en and v[2][1]==en[1]]
   src=prov.get(i,'').replace('audit/en/','')
   if exact:
    sel=next((v for v in exact if v[0]==src),exact[0]); status='exact_reference_text'
   elif same and len({v[1] for v in same})==1:
    sel=next((v for v in same if v[0]==src),same[0]);status='same_name_unique_datas_review_needed'
   elif len({v[1] for v in cand})==1:
    sel=next((v for v in cand if v[0]==src),cand[0]);status='unique_datas_source_name_review_needed'
   else:raise RuntimeError(('ambiguous data',i))
   name,d,t=sel
   counts[status]+=1
   # Use the real source text (do not overwrite with stale English if mismatch).
   c.execute('INSERT INTO datas VALUES ('+','.join('?'*len(d))+')',d)
   assert t is not None and len(t)==19
   c.execute('INSERT INTO texts VALUES ('+','.join('?'*len(t))+')',t)
   # Add only necessary card script files from the user archive; no arbitrary global helper overwrite.
   alias=d[2]
   # Match pinned OCGCore interpreter.cpp: use alias iff absolute difference <10.
   script_id=alias if alias and abs(alias-i)<10 else i
   choices=script_candidates.get(script_id,[])
   path=sorted(choices,key=lambda n:(not n.startswith('EDOPro/repositories/delta-bagooska/'),n))[0] if choices else None
   if path:
    rel='script/'+path.split('/script/',1)[1]
    assert '..' not in P(rel).parts
    dst=x.out/rel;dst.parent.mkdir(parents=True,exist_ok=True)
    # A delta script is required if missing in the original base; copy if necessary.
    original=x.original_assets/'assets/defaults'/rel
    raw=z.read(path)
    if not original.exists():
     if dst.exists():assert dst.read_bytes()==raw
     else:dst.write_bytes(raw);scripts_added.append(rel)
    script_status='direct_or_alias_present'
   elif not (d[4]&0x10) or (d[4]&0x1000000):
    script_status='script_unresolved';missing_scripts.append((i,t[1],d[2],hex(d[4])))
   else:script_status='non_effect_no_script_found'
   rows.append((i, name, t[1], en[1] if en else '', status,script_status, path or ''))
  assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
  assert c.execute('select count(*) from datas').fetchone()[0]==len(missing)
  assert {v[0] for v in c.execute('select id from datas')}==missing
  assert {v[0] for v in c.execute('select id from texts')}==missing
  c.commit()
with (x.out/'source_and_script_audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['id','source','loaded_name','reference_name','metadata_status','script_status','script_source']);w.writerows(rows)
with (x.out/'unresolved_scripts.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['id','name','alias','type']);w.writerows(missing_scripts)
common=ids&base
base_diff=sum(base_text.get(i)!=ref.get(i) for i in common)
report={'status':'PRIVATE_QA_INPUT_NOT_FINAL','base_ids':len(base),'locale_ids':len(ids),'supplemental_ids':len(missing),'combined_coverage':len(base|missing),'exact_data_sources':dict(counts),'scripts_added':len(scripts_added),'effect_script_unresolved':len(missing_scripts),'base_text_rows_differ_from_pinned_reference':base_diff,'user_archive_sha256':hashlib.sha256(x.archive.read_bytes()).hexdigest(),'note':'Data coverage is NOT effect coverage. Source mismatch and absent scripts remain open. No copyrighted assets published.'}
(x.out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False))
print(json.dumps(report,indent=2))
