#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Create private standard two-team Normal-only host fixtures from canonical CDB.
No copyrighted card text or images copied; only mechanical fields and YDK IDs.
"""
import argparse,sqlite3
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cards",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    if a.out.exists():raise FileExistsError(a.out)
    a.out.mkdir(parents=True)
    db=sqlite3.connect(a.cards.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    rows=db.execute("SELECT id,alias,setcode,type,atk,def,level,attribute,race,ot FROM datas WHERE alias=0 AND ot IN(1,2,3) AND type=17 AND level=4 AND atk>=1000 ORDER BY id").fetchall()
    if len(rows)<180:raise RuntimeError("Insufficient distinct canonical normal monsters")
    # 4 physical duelists, 40 main+5 side each, all IDs unique across fixtures.
    rows=rows[:180]
    (a.out/"cards.tsv").write_text("\n".join("\t".join(str(x) for x in r) for r in rows)+"\n",encoding="utf-8")
    for i in range(4):
        ids=[r[0] for r in rows[45*i:45*(i+1)]]
        (a.out/f"seat{i}.ydk").write_text("#created by private host fixture\n#main\n"+"\n".join(map(str,ids[:40]))+"\n#extra\n!side\n"+"\n".join(map(str,ids[40:]))+"\n",encoding="utf-8")
    db.close()
    print("Prepared 4 distinct private Normal-only 40-main/5-side fixtures; no effects or UI test claims")
if __name__=="__main__":main()
