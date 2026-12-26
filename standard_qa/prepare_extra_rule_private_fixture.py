#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare a local-only Extra Rule QA fixture from an authorized private APK.
Never commit or publish the fixture: it contains private numeric game data
and the user's packaged Lua scripts. No network, art, text, audio or deck-file parser.
"""
import argparse,hashlib,pathlib,sqlite3,zipfile
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--apk",type=pathlib.Path,required=True)
p.add_argument("--expected-sha256",required=True)
p.add_argument("--out",type=pathlib.Path,required=True)
a=p.parse_args()
assert hashlib.file_digest(a.apk.open("rb"),"sha256").hexdigest()==a.expected_sha256
assert not a.out.exists()
a.out.mkdir(parents=True)
prefix="assets/defaults/";rows={};counts={}
with zipfile.ZipFile(a.apk) as z:
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
    for n in z.namelist():
        if n.startswith(prefix+"expansions/") and n.endswith(".cdb"):
            with sqlite3.connect(":memory:") as c:
                c.deserialize(z.read(n))
                assert c.execute("pragma integrity_check").fetchone()==("ok",)
                for r in c.execute("select id,alias,setcode,type,atk,def,level,attribute,race,ot from datas"):
                    assert r[0] not in rows;rows[r[0]]=r
    assert len(rows)==25156,"This bounded fixture expects the current private catalog identity"
    for pre in ("expansions/script/","script/"):
        count=0
        for n in z.namelist():
            if n.startswith(prefix+pre) and n.endswith(".lua"):
                rel=pathlib.PurePosixPath(n[len(prefix):])
                assert not rel.is_absolute() and ".." not in rel.parts and "\\" not in n
                target=a.out/rel
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(z.read(n));count+=1
        counts[pre]=count
    assert prefix+"init.lua" not in z.namelist()
    assert not any(n.startswith(prefix) and n.endswith(".zip") for n in z.namelist())
(a.out/"cards.tsv").write_text("\n".join("\t".join(str(x) for x in rows[k]) for k in sorted(rows))+"\n")
ids=[k for k,r in sorted(rows.items()) if r[1]==0 and r[3]==17 and r[6]==4 and r[4]>=1000 and r[9] in (1,2,3)]
assert len(ids)>=80
(a.out/"normal_ids.txt").write_text("\n".join(map(str,ids[:80]))+"\n")
print("LOCAL-ONLY authorized private numeric data/scripts, cards",len(rows),"script counts",counts,"Normal control IDs",80)
