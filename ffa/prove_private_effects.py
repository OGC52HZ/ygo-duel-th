#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Create private actual printed-card host evidence. No card IDs embedded in source.
Run against an already built pinned Linux JNI library/classes in a private workspace.
"""
import argparse
from pathlib import Path
import json, subprocess, sqlite3, tempfile
import build_private_pack as b

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("cards","stock","domain","jni","classes","out"):
        p.add_argument("--"+name,required=True,type=Path)
    for name in ("draw","equip","target","global","trap"):
        p.add_argument("--"+name,required=True,type=int)
    a=p.parse_args();b.pin(a.stock,b.SCRIPTS);b.pin(a.domain,b.DOMAIN)
    ids=[a.draw,a.equip,a.target,a.__dict__["global"],a.trap]
    scenarios=list(b.SCENARIO_TYPES)
    # Dict insertion order is not a test contract; explicitly bind expected sequence.
    scenarios=["SELF_DRAW_V1","SELF_EQUIP_ATK_V1","TARGET_OPPONENT_SELECTION_CHAIN_V1","GLOBAL_ALL_PLAYERS_FIELD_V1","REMOTE_CHAIN_DRAW_V1"]
    if len(set(ids))!=5:raise ValueError("Five distinct canonical proof IDs required")
    review,overrides=b.source_policy(a.domain)
    with b.read_only(a.cards) as db:
        b.columns(db,"datas",b.DATAS);b.columns(db,"texts",b.TEXTS)
        names={c:n for c,n in db.execute("SELECT id,name FROM texts")}
        rows={r[0]:r for r in db.execute("SELECT "+",".join(b.DATAS)+" FROM datas ORDER BY id")}
    effects={};scripts=b.stock_helpers(a.stock);normal=[];seen=set()
    for code,scenario in zip(ids,scenarios):
        row=rows.get(code)
        if not row or row[2]!=0 or row[1] not in (1,2,3) or row[4]!=b.SCENARIO_TYPES[scenario] or code in review or code in overrides or code not in names:
            raise ValueError("Effect candidate not compatible with proof scenario")
        raw=b.blob(a.stock,b.SCRIPTS,f"official/c{code}.lua")
        scripts[f"script/c{code}.lua"]=raw
        effects[code]={"id":code,"scenario":scenario,"mechanics_sha256":b.mechanics_hash(row),"stock_sha256":b.hash_bytes(raw),"seats":[3,4]}
    for row in rows.values():
        name=names.get(row[0])
        if b.classify(row,review,overrides)=="eligible_normal" and row[4]==17 and row[7]==4 and row[5]>0 and isinstance(name,str) and name.strip() and name.casefold() not in seen:
            normal.append(row);seen.add(name.casefold())
        if len(normal)==60:break
    if len(normal)<60:raise ValueError("Insufficient distinct legal normal fixture cards")
    if a.out.exists():raise FileExistsError("Evidence output already exists")
    a.out.mkdir(parents=True)
    fixture=a.out/"fixture";fixture.mkdir();(fixture/"scripts").mkdir()
    try:
        for path,raw in sorted(scripts.items()):(fixture/"scripts"/Path(path).name).write_bytes(raw)
        selected=normal+[rows[i] for i in ids]
        (fixture/"cards.tsv").write_text("\n".join("\t".join(str(x) for x in (r[0],*r[2:10])) for r in selected)+"\n",encoding="utf-8")
        (fixture/"normals.tsv").write_text("\n".join(str(r[0]) for r in normal)+"\n",encoding="utf-8")
        # Proof requires one success line per scenario per seat count, exit zero,
        # exact pinned stock script data and mechanics hashes. No automatic rule expansion.
        cmd=["java","-Djava.library.path="+str(a.jni.resolve()),"-cp",str(a.classes.resolve()),"io.github.edo9300.edopro.ffa.FfaActualEffectTest",str(fixture.resolve()),*map(str,ids)]
        run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (a.out/"actual-effects.log").write_bytes(run.stdout)
        print(run.stdout.decode("utf-8",errors="replace"))
        if run.returncode!=0:raise RuntimeError("Actual native scenario failed; no proof created")
        expected=["self-draw","self-modification","global all-player field effect","single-opponent targeted selection","remote seat chained draw/selection"]
        lines=run.stdout.decode("utf-8").splitlines()
        for n in (3,4):
            for name in expected:
                msg=f"PASS actual {name} {n} seats"
                if lines.count(msg)!=1:raise RuntimeError("Missing or duplicated native scenario: "+msg)
        report={"kind":"DMGX_FFA_ACTUAL_PROOF_V1","pins":{"core":b.CORE,"domain":b.DOMAIN,"lua":b.LUA,"scripts":b.SCRIPTS},"platform":"LINUX_NATIVE_JNI_HOST","log_sha256":b.hash_bytes(run.stdout),"jni_sha256":b.hash_bytes((a.jni/"libdmgx_ffa.so").read_bytes()),"harness_class_sha256":b.hash_bytes((a.classes/"io/github/edo9300/edopro/ffa/FfaActualEffectTest.class").read_bytes()),"entries":[effects[i] for i in ids],"android_tested":False,"full_rules_tested":False}
        (a.out/"PRIVATE_EFFECT_PROOF.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    finally:
        # Fixture intentionally kept private with results for reproducibility.
        pass

if __name__=="__main__":main()
