#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare fully synthetic normal-only fixtures, no real card IDs or texts."""
import argparse
from pathlib import Path
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",required=True,type=Path);a=p.parse_args()
    if a.out.exists():raise FileExistsError(a.out)
    a.out.mkdir(parents=True);rows=[]
    for i in range(180):
        rows.append((900000000+i,0,0,17,1200+100*(i%9),1000+100*(i%5),4,1,1,3))
    (a.out/"cards.tsv").write_text("\n".join("\t".join(str(x) for x in r) for r in rows)+"\n",encoding="utf-8")
    for i in range(4):
        ids=[r[0] for r in rows[45*i:45*(i+1)]]
        (a.out/f"seat{i}.ydk").write_text("#created by synthetic host fixture\n#main\n"+"\n".join(map(str,ids[:40]))+"\n#extra\n!side\n"+"\n".join(map(str,ids[40:]))+"\n",encoding="utf-8")
    print("Prepared 4 synthetic 40-main/5-side fixtures")
if __name__=="__main__":main()
