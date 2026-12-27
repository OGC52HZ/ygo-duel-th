#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private QA overlay; targeted generic phrasing repairs without exporting card text."""
import argparse, hashlib, json, pathlib, re, sqlite3
p=argparse.ArgumentParser()
p.add_argument("--input",type=pathlib.Path,required=True)
p.add_argument("--output",type=pathlib.Path,required=True)
p.add_argument("--report",type=pathlib.Path,required=True)
a=p.parse_args()
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
assert sha(a.input)=="ca52a03a08a4d262bb04c882a0d806e2958b20972b46bab77e21843ac3343c9e"
assert "QA_ONLY" in a.output.name and not a.output.exists()
def rows(c):return list(c.execute("select * from texts order by id"))
rules={}
for i in (8192327,25643346,35817848,45742626,50690129,59281822,92652813):
    rules[i,2]=[(' of "', 'ของ "')]
rules[35817848,2]+=[("During the เมนเฟส","ในเมนเฟส"),("During your เมนเฟส","ในเมนเฟสของคุณ")]
rules[59281822,2]+=[("ได้เทิร์นละครั้ง\n","ได้เทิร์นละครั้งเท่านั้น\n")]
rules[92652813,2]+=[("(your choice)","(โดยคุณเป็นผู้เลือก)")]
rules[88225269,2]=[("มอนสเตอร์ปกติ or 1","มอนสเตอร์ปกติ หรือ 1"),('การ์ด 3 "','การ์ด "'),('" cards จาก','" 3 ใบจาก'),('" monsters ทั้งหมด','" ที่เป็นมอนสเตอร์ทั้งหมด'),('จากบนมือ','จากมือ'),('ในรูปแบบป้องกัน','ในท่าป้องกัน')]
rules[73090586,5]=[('"Draw 1 card"','"จั่วการ์ด 1 ใบ"')]
with sqlite3.connect(f"file:{a.input.resolve()}?mode=ro",uri=True) as c:
    assert c.execute("pragma integrity_check").fetchone()==("ok",)
    before=rows(c)
lookup={r[0]:r for r in before}
assert len(before)==len(lookup)==25217
changes={}
for (i,k), pairs in sorted(rules.items()):
    old=lookup[i][k];new=old
    for src,dst in pairs:
        assert new.count(src)==1,(i,k,src)
        new=new.replace(src,dst)
    assert old!=new
    # Preserve every quoted card-name reference; the one generic quoted effect is the intentional exception.
    if (i,k)!=(73090586,5):
        assert re.findall(r'"([^"]*)"',old)==re.findall(r'"([^"]*)"',new)
    assert re.findall(r'\d+',old)==re.findall(r'\d+',new)
    changes[i,k]=new
a.output.write_bytes(a.input.read_bytes())
with sqlite3.connect(a.output) as c:
    for (i,k),value in sorted(changes.items()):
        field="desc" if k==2 else "str"+str(k-2)
        c.execute(f"update texts set {field}=? where id=?",(value,i))
    c.commit()
    assert c.execute("pragma integrity_check").fetchone()==("ok",)
    after=rows(c)
assert len(after)==len(before)
assert all(r[:2]==s[:2] and all(s[k]==changes.get((r[0],k),r[k]) for k in range(2,19)) for r,s in zip(before,after))
report={"qa_only":True,"rows":len(after),"fields_modified":len(changes),"unchanged_non_name_fields":len(after)*17-len(changes),
        "all_ids_names_unchanged":True,"input_sha256":sha(a.input),"output_sha256":sha(a.output),
        "integrity":"ok","no_card_data_exported":True}
a.report.write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
