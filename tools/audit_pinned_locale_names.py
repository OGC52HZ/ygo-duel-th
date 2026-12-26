#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Offline audit/optional exact pinned-name overlay, no public card data output."""
import argparse, collections, hashlib, json, pathlib, sqlite3, zipfile
p=argparse.ArgumentParser()
p.add_argument("--base",type=pathlib.Path,required=True);p.add_argument("--delta",type=pathlib.Path,required=True)
p.add_argument("--thai",type=pathlib.Path,required=True);p.add_argument("--report",type=pathlib.Path,required=True)
p.add_argument("--qa-overlay",type=pathlib.Path)
p.add_argument("--align-quoted-aliases",action="store_true")
a=p.parse_args()
def sha(b):return hashlib.sha256(b).hexdigest()
def read_cdb(b):
    with sqlite3.connect(":memory:") as c:
        c.deserialize(b);assert c.execute("pragma integrity_check").fetchone()==("ok",)
        tables={x[0] for x in c.execute("select name from sqlite_master where type='table'")}
        rows=list(c.execute("select * from texts order by id"))
        datas={r[0] for r in c.execute("select id from datas")} if "datas" in tables else None
        return rows,datas
with zipfile.ZipFile(a.thai) as z:
    assert z.testzip() is None
    b=z.read("EDOPro/config/languages/Thai/cardsTH.cdb")
    rows,datas=read_cdb(b);assert datas is None
th={r[0]:r for r in rows};assert len(th)==len(rows)==25217
active,retired={},{};files=[];mechanical_text={}
for path in [a.base,a.delta]:
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for n in sorted(z.namelist()):
            if not n.endswith(".cdb"):continue
            text,ids=read_cdb(z.read(n));assert ids=={r[0] for r in text}
            assert not ((set(active)|set(retired))&ids)
            dest=retired if "/dmgx-retired/" in n else active
            dest.update({r[0]:r[1] for r in text})
            mechanical_text.update({r[0]:r for r in text})
            files.append({"records":len(ids),"retired":dest is retired,"name_differences":sum(th[r[0]][1]!=r[1] for r in text)})
names=active|retired
assert len(active)==25156 and len(retired)==61 and set(names)==set(th)
diff={i:(th[i][1],v) for i,v in names.items() if th[i][1]!=v}
aliases={old for old,new in diff.values()}
refs={(r[0],k) for r in rows for k,v in enumerate(r[2:],2) if v and any(old in v for old in aliases)}
changes={}
if a.align_quoted_aliases:
    pairs=collections.defaultdict(set)
    for old,new in diff.values():pairs[old].add(new)
    for i,k in sorted(refs):
        original=th[i][k]; pinned=mechanical_text[i][k] or ""; result=original
        for old,alternatives in sorted(pairs.items()):
            marker='"'+old+'"'
            if marker not in result or len(alternatives)!=1:continue
            new=next(iter(alternatives)); fixed='"'+new+'"'
            if result.count(marker)==pinned.count(fixed)>0:result=result.replace(marker,fixed)
        if result!=original:changes[i,k]=result
report={"active":len(active),"retired":len(retired),"locale_ids":len(th),"unaccounted":0,
 "names_equal":len(th)-len(diff),"name_differences":len(diff),"active_name_differences":len(set(diff)&set(active)),
 "retired_name_differences":len(set(diff)&set(retired)),"distinct_name_pairs":len(set(diff.values())),
 "fields_containing_previous_alias":len(refs),"affected_records":len({i for i,k in refs}),
 "source_locale_sha256":sha(b),"mechanical_files":files,"qa_only":True}
if a.qa_overlay:
    assert "QA_ONLY" in a.qa_overlay.name and not a.qa_overlay.exists()
    a.qa_overlay.write_bytes(b)
    with sqlite3.connect(a.qa_overlay) as c:
        c.executemany("update texts set name=? where id=?",((v[1],i) for i,v in sorted(diff.items())))
        for (i,k),v in sorted(changes.items()):
            field="desc" if k==2 else "str"+str(k-2)
            c.execute(f"update texts set {field}=? where id=?",(v,i))
        c.commit()
        assert c.execute("pragma integrity_check").fetchone()==("ok",)
        actual=list(c.execute("select * from texts order by id"))
    assert len(actual)==len(rows)
    assert all(a[0]==r[0] and a[1]==names[r[0]] and all(a[k]==changes.get((r[0],k),r[k]) for k in range(2,19)) for a,r in zip(actual,rows))
    report["qa_overlay_sha256"]=sha(a.qa_overlay.read_bytes())
    report["qa_overlay_names_equal"]=len(actual)
    report["qa_overlay_non_name_fields_unchanged"]=len(rows)*17-len(changes)
    report["qa_overlay_exact_quoted_reference_fields_changed"]=len(changes)
    report["qa_overlay_remaining_alias_review_fields"]=sum(any(old in changes.get((i,k),th[i][k]) for old in aliases) for i,k in refs)
a.report.write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
