#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Combine private no-art delta and original reference tiles for internal QA only."""
import argparse, hashlib, json, pathlib, sqlite3, zipfile
from copy import copy
P=pathlib.Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser()
for n in ("delta","tiles","locale","out","report"):p.add_argument("--"+n,type=P,required=True)
a=p.parse_args()
assert "QA_ONLY" in a.out.name and not a.out.exists()
assert sha(a.delta)=="71576b2866e23c827cb1296d15c2b74dd2c6677719a11e111ab3b4cdaacdfe1e"
assert sha(a.tiles)=="0fda786d68ec0120c8f58a5b3d965efd6e5757534697383361d1b9c5cf9f9add"
assert sha(a.locale)=="d6bd699c97f1d0ffe1492c2147d2652e3c68621ccfddb0f2451abc213efadfca"
with sqlite3.connect(f"file:{a.locale.resolve()}?mode=ro",uri=True) as db:
    ids={r[0] for r in db.execute("select id from texts")}
assert len(ids)==25217
with zipfile.ZipFile(a.delta) as d,zipfile.ZipFile(a.tiles) as t:
    assert d.testzip() is None and t.testzip() is None
    assert not any(n.startswith("pics/") for n in d.namelist())
    assert set(t.namelist())=={f"pics/{i}.png" for i in ids}
    assert not (set(d.namelist())&set(t.namelist()))
    with zipfile.ZipFile(a.out,"w") as z:
        for src in (d,t):
            for m in src.infolist():z.writestr(copy(m),src.read(m))
    with zipfile.ZipFile(a.out) as z:
        assert z.testzip() is None and len(set(z.namelist()))==len(z.namelist())
        assert set(z.namelist())==set(d.namelist())|set(t.namelist())
        assert all(z.read(n)==src.read(n) for src in (d,t) for n in src.namelist())
        report={"qa_only":True,"delta_entries_unchanged":len(d.namelist()),"original_reference_tiles":len(t.namelist()),
                "merged_entries":len(z.namelist()),"bytes":a.out.stat().st_size,"sha256":sha(a.out),"retains_unverified_original_art":False,
                "not_release":True}
a.report.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
