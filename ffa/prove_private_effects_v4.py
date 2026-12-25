#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private V4 native proof extension. Explicit caller-selected IDs; no private material in source."""
import argparse
from pathlib import Path
import json,subprocess
import build_private_pack as b

FLAGS=["enemy","call","sangan","witch","rota","double","heavy","trunade","swap","lord","waboku","negate_attack","sakuretsu","torrential","bottomless","trap_hole","recruit","reincarnate","warrior_return","penguin"]
MATERIALS=["search_target1","search_target2","dragon","attacker","recruit_target"]
HARNESSES=["FfaActualEffectTest","FfaAdditionalEffectTest","FfaExtraDeckTest","FfaThirdEffectTest"]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("cards","stock","domain","jni","classes","out","v3_proof"):
        p.add_argument("--"+name.replace("_","-"),required=True,type=Path)
    for name in FLAGS+MATERIALS:p.add_argument("--"+name.replace("_","-"),required=True,type=int)
    a=p.parse_args();vals=vars(a);b.pin(a.stock,b.SCRIPTS);b.pin(a.domain,b.DOMAIN)
    ids=[vals[x] for x in FLAGS];scenarios=list(b.V4_ADDITIONAL_TYPES)
    if len(ids)!=len(set(ids)) or len(ids)!=len(scenarios):raise ValueError("Twenty distinct V4 IDs required")
    review,overrides=b.source_policy(a.domain)
    with b.read_only(a.cards) as db:
        b.columns(db,"datas",b.DATAS);b.columns(db,"texts",b.TEXTS)
        names={c:n for c,n in db.execute("SELECT id,name FROM texts")}
        rows={r[0]:r for r in db.execute("SELECT "+",".join(b.DATAS)+" FROM datas ORDER BY id")}
    prior=json.loads(a.v3_proof.read_text(encoding="utf-8"))
    if prior.get("kind")!="DMGX_FFA_ACTUAL_PROOF_V3":raise ValueError("V3 actual native proof required")
    prior_proofs,prior_scripts=b.validate_proof(a.v3_proof,rows,a.stock,review,overrides)
    native=b.hash_bytes((a.jni/"libdmgx_ffa.so").read_bytes())
    hashes={h:b.hash_bytes((a.classes/f"io/github/edo9300/edopro/ffa/{h}.class").read_bytes()) for h in HARNESSES}
    if prior.get("jni_sha256")!=native or prior.get("harness_classes")!=hashes:
        raise ValueError("V3 must be rerun against current library and harness classes")
    if set(ids)&set(prior_proofs):raise ValueError("V4 IDs overlap prior proof")
    effects={e["id"]:e for e in prior["entries"]};scripts=b.stock_helpers(a.stock);scripts.update(prior_scripts)
    for code,scenario in zip(ids,scenarios):
        row=rows.get(code)
        if not row or row[2]!=0 or row[1] not in (1,2,3) or row[4]!=b.SCENARIO_TYPES_V4[scenario] or code in review or code in overrides or code not in names:
            raise ValueError("Effect not eligible for exact V4 scenario")
        raw=b.blob(a.stock,b.SCRIPTS,f"official/c{code}.lua");scripts[f"script/c{code}.lua"]=raw
        effects[code]={"id":code,"scenario":scenario,"mechanics_sha256":b.mechanics_hash(row),"stock_sha256":b.hash_bytes(raw),"seats":[3,4],"dependencies":[]}
    normal=[];seen=set()
    for row in rows.values():
        name=names.get(row[0])
        if b.classify(row,review,overrides)=="eligible_normal" and row[4]==17 and row[7]==4 and row[5]>0 and isinstance(name,str) and name.strip() and name.casefold() not in seen:
            normal.append(row);seen.add(name.casefold())
        if len(normal)==60:break
    if len(normal)<60:raise ValueError("Insufficient normal fixture cards")
    mats=[vals[k] for k in MATERIALS]
    for i in mats:
        if i not in rows or b.classify(rows[i],review,overrides)!="eligible_normal" or i not in names:raise ValueError("V4 normal context not eligible")
    dependency={"sangan":a.search_target1,"witch":a.search_target2,"rota":a.search_target2,"recruit":a.recruit_target,"reincarnate":a.attacker,"warrior_return":a.attacker}
    for role,dep in dependency.items():effects[vals[role]]["dependencies"]=[{"id":dep,"mechanics_sha256":b.mechanics_hash(rows[dep])}]
    helper={e["scenario"]:i for i,e in effects.items()}
    context={k:vals[k] for k in MATERIALS}
    context.update({"global":helper["GLOBAL_ALL_PLAYERS_FIELD_V1"],"mst":helper["TARGET_OPPONENT_SELECTION_CHAIN_V1"],"draw":helper["SELF_DRAW_V1"],"moon":helper["FACE_DOWN_TARGET_V3"]})
    fixture_context=[{"role":k,"id":i,"mechanics_sha256":b.mechanics_hash(rows[i])} for k,i in context.items()]
    deps=[d["id"] for e in effects.values() for d in e["dependencies"]]
    if a.out.exists():raise FileExistsError("Evidence output already exists")
    a.out.mkdir(parents=True);fixture=a.out/"fixture";fixture.mkdir();(fixture/"scripts").mkdir()
    for path,raw in sorted(scripts.items()):(fixture/"scripts"/Path(path).name).write_bytes(raw)
    all_ids=list(dict.fromkeys([r[0] for r in normal]+list(effects)+deps+mats))
    (fixture/"cards.tsv").write_text("\n".join("\t".join(str(x) for x in (rows[i][0],*rows[i][2:10])) for i in all_ids)+"\n",encoding="utf-8")
    (fixture/"normals.tsv").write_text("\n".join(str(r[0]) for r in normal)+"\n",encoding="utf-8")
    harness="FfaFourthEffectTest"
    hashes[harness]=b.hash_bytes((a.classes/f"io/github/edo9300/edopro/ffa/{harness}.class").read_bytes())
    group=ids+mats+[context[k] for k in ("global","mst","draw","moon")]
    cmd=["java","-Djava.library.path="+str(a.jni.resolve()),"-cp",str(a.classes.resolve()),"io.github.edo9300.edopro.ffa."+harness,str(fixture.resolve()),*map(str,group)]
    run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    log=a.v3_proof.with_name("actual-effects.log").read_bytes()+run.stdout
    (a.out/"actual-effects.log").write_bytes(log);print(run.stdout.decode("utf-8",errors="replace"))
    if run.returncode!=0:raise RuntimeError("Actual V4 scenario failed; no proof")
    lines=log.decode("utf-8").splitlines()
    if any(lines.count(f"PASS actual {name} {n} seats")!=1 for n in (3,4) for name in b.V4_MARKERS) or any("FAIL" in l or "Exception" in l for l in lines):
        raise RuntimeError("Incomplete or failed actual proof")
    report={"kind":"DMGX_FFA_ACTUAL_PROOF_V4","pins":{"core":b.CORE,"domain":b.DOMAIN,"lua":b.LUA,"scripts":b.SCRIPTS},"platform":"LINUX_NATIVE_JNI_HOST",
        "log_sha256":b.hash_bytes(log),"jni_sha256":native,"harness_class_sha256":b.hash_bytes(json.dumps(hashes,sort_keys=True).encode("utf-8")),
        "harness_classes":hashes,"entries":list(effects.values()),"fixture_context":fixture_context,"android_tested":False,"full_rules_tested":False}
    (a.out/"PRIVATE_EFFECT_PROOF.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":main()
