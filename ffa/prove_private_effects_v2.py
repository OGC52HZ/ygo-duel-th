#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private V2 evidence runner: exact tested cards and dependencies, no IDs embedded."""
import argparse
from pathlib import Path
import json,subprocess
import build_private_pack as b

FLAGS=["draw","equip","target","global","trap","search","flip","revival","battle","negate","condition","tribute","fusion_spell","fusion_boss","synchro_boss","xyz_boss","link_boss"]
MATERIALS=["search_target","fusion_a","fusion_b","tuner","non_tuner","normal4"]
HARNESSES=["FfaActualEffectTest","FfaAdditionalEffectTest","FfaExtraDeckTest"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("cards","stock","domain","jni","classes","out"):p.add_argument("--"+name,required=True,type=Path)
    for name in FLAGS+MATERIALS:p.add_argument("--"+name.replace("_","-"),required=True,type=int)
    a=p.parse_args();vals=vars(a);b.pin(a.stock,b.SCRIPTS);b.pin(a.domain,b.DOMAIN)
    ids=[vals[x] for x in FLAGS];scenarios=list(b.SCENARIO_TYPES_V2)
    if len(ids)!=len(set(ids)) or len(ids)!=len(scenarios):raise ValueError("Distinct tested IDs required")
    review,overrides=b.source_policy(a.domain)
    with b.read_only(a.cards) as db:
        b.columns(db,"datas",b.DATAS);b.columns(db,"texts",b.TEXTS)
        names={c:n for c,n in db.execute("SELECT id,name FROM texts")}
        rows={r[0]:r for r in db.execute("SELECT "+",".join(b.DATAS)+" FROM datas ORDER BY id")}
    effects={};scripts=b.stock_helpers(a.stock);normal=[];seen=set()
    for code,scenario in zip(ids,scenarios):
        row=rows.get(code)
        if not row or row[2]!=0 or row[1] not in (1,2,3) or row[4]!=b.SCENARIO_TYPES_V2[scenario] or code in review or code in overrides or code not in names:
            raise ValueError("Effect not eligible for exact scenario")
        raw=b.blob(a.stock,b.SCRIPTS,f"official/c{code}.lua");scripts[f"script/c{code}.lua"]=raw
        effects[code]={"id":code,"scenario":scenario,"mechanics_sha256":b.mechanics_hash(row),"stock_sha256":b.hash_bytes(raw),"seats":[3,4],"dependencies":[]}
    for row in rows.values():
        name=names.get(row[0])
        if b.classify(row,review,overrides)=="eligible_normal" and row[4]==17 and row[7]==4 and row[5]>0 and isinstance(name,str) and name.strip() and name.casefold() not in seen:
            normal.append(row);seen.add(name.casefold())
        if len(normal)==60:break
    if len(normal)<60:raise ValueError("Insufficient normal fixture cards")
    mats=[vals[m] for m in MATERIALS]
    for code in mats:
        if code not in rows or b.classify(rows[code],review,overrides)!="eligible_normal" or code not in names:
            raise ValueError("Invalid proof material")
    first_normal=normal[0][0]
    dependencies={
        "search":[a.search_target],
        "fusion_spell":[a.fusion_boss,a.fusion_a,a.fusion_b],
        "fusion_boss":[a.fusion_spell,a.fusion_a,a.fusion_b],
        "synchro_boss":[a.tuner,a.non_tuner],
        "xyz_boss":[a.normal4,first_normal],
        "link_boss":[a.normal4,first_normal],
    }
    for key,deps in dependencies.items():
        if len(set(deps))!=len(deps):raise ValueError("Duplicate proof materials")
        effects[vals[key]]["dependencies"]=[{"id":i,"mechanics_sha256":b.mechanics_hash(rows[i])} for i in deps]
    if a.out.exists():raise FileExistsError("Evidence output already exists")
    a.out.mkdir(parents=True);fixture=a.out/"fixture";fixture.mkdir();(fixture/"scripts").mkdir()
    for path,raw in sorted(scripts.items()):(fixture/"scripts"/Path(path).name).write_bytes(raw)
    all_ids=list(dict.fromkeys([r[0] for r in normal]+ids+mats))
    (fixture/"cards.tsv").write_text("\n".join("\t".join(str(x) for x in (rows[i][0],*rows[i][2:10])) for i in all_ids)+"\n",encoding="utf-8")
    (fixture/"normals.tsv").write_text("\n".join(str(r[0]) for r in normal)+"\n",encoding="utf-8")
    groups=[
      [a.draw,a.equip,a.target,vals["global"],a.trap],
      [a.search,a.search_target,a.flip,a.revival,vals["global"],a.battle,a.negate,a.draw,a.condition,a.tribute],
      [a.fusion_spell,a.fusion_boss,a.fusion_a,a.fusion_b,a.synchro_boss,a.tuner,a.non_tuner,a.xyz_boss,a.link_boss,a.normal4],
    ]
    logs=[];hashes={}
    for harness,group in zip(HARNESSES,groups):
        hashes[harness]=b.hash_bytes((a.classes/f"io/github/edo9300/edopro/ffa/{harness}.class").read_bytes())
        cmd=["java","-Djava.library.path="+str(a.jni.resolve()),"-cp",str(a.classes.resolve()),"io.github.edo9300.edopro.ffa."+harness,str(fixture.resolve()),*map(str,group)]
        run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        logs.append(run.stdout);(a.out/"actual-effects.log").write_bytes(b"".join(logs))
        print(run.stdout.decode("utf-8",errors="replace"))
        if run.returncode!=0:raise RuntimeError("Native scenario failed; no proof created")
    log=b"".join(logs);lines=log.decode("utf-8").splitlines()
    if any(lines.count(f"PASS actual {name} {n} seats")!=1 for n in (3,4) for name in b.V2_MARKERS):
        raise RuntimeError("Missing or duplicated native scenario")
    report={"kind":"DMGX_FFA_ACTUAL_PROOF_V2","pins":{"core":b.CORE,"domain":b.DOMAIN,"lua":b.LUA,"scripts":b.SCRIPTS},"platform":"LINUX_NATIVE_JNI_HOST","log_sha256":b.hash_bytes(log),"jni_sha256":b.hash_bytes((a.jni/"libdmgx_ffa.so").read_bytes()),"harness_class_sha256":b.hash_bytes(json.dumps(hashes,sort_keys=True).encode("utf-8")),"harness_classes":hashes,"entries":[effects[i] for i in ids],"android_tested":False,"full_rules_tested":False}
    (a.out/"PRIVATE_EFFECT_PROOF.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":main()
