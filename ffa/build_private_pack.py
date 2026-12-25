#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local-only source-pinned, fail-closed NORMAL_ONLY_V1 FFA pack builder.
Never uploads, downloads or modifies source checkouts; outputs a new private folder.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile

CORE="efc21aa433b88cd35b7c37db4072a35c58d9d435"
DOMAIN="1e6940f98bc866483bb5dc6dabf7648849ac97e8"
LUA="75ea9ccbea7c4886f30da147fb67b693b2624c26"
SCRIPTS="5caccbf54d7d27b5208bef3b7bf49936eafc203c"
PROFILE="NORMAL_ONLY_V1"
TESTED_PROFILE="TESTED_EFFECTS_V1"
TESTED_PROFILE_V2="TESTED_EFFECTS_V2"
TESTED_PROFILE_V3="TESTED_EFFECTS_V3"
TESTED_PROFILE_V4="TESTED_EFFECTS_V4"
SCENARIO_TYPES={"SELF_DRAW_V1":2,"SELF_EQUIP_ATK_V1":262146,"TARGET_OPPONENT_SELECTION_CHAIN_V1":65538,"GLOBAL_ALL_PLAYERS_FIELD_V1":2,"REMOTE_CHAIN_DRAW_V1":4}
ADDITIONAL_TYPES={"NORMAL_SUMMON_SEARCH_V2":33,"FLIP_TARGET_DESTROY_V2":2097185,"GY_REVIVAL_V2":2,
                  "BATTLE_ATK_MODIFIER_V2":65538,"COUNTER_CHAIN_NEGATE_V2":1048580,"OPPONENT_CONDITION_SUMMON_V2":33,
                  "TRIBUTE_TARGET_DESTROY_V2":33,"FUSION_SPELL_V2":2,"FUSION_NORMAL_BOSS_V2":65,
                  "SYNCHRO_NORMAL_BOSS_V2":8193,"XYZ_NORMAL_BOSS_V2":8388609,"LINK_NORMAL_BOSS_V2":67108865}
SCENARIO_TYPES_V2={**SCENARIO_TYPES,**ADDITIONAL_TYPES}
V3_ADDITIONAL_TYPES={"FACE_DOWN_TARGET_V3":65538,"REMOTE_CHAIN_BOUNCE_V3":4,"BATTLE_BANISH_V3":33,
    "ALL_SEAT_CONTINUOUS_BATTLE_V3":131076,"BATTLE_PROTECTION_TARGET_SELF_DESTRUCT_V3":33,"DISCARD_REMOTE_NEGATE_V3":1048580,
    "ATTACKING_SEAT_DESTRUCTION_V3":4,"ATTACK_NEGATE_DAMAGE_V3":4,"TEMP_CONTROL_RETURN_V3":2,"DISCARD_SPECIAL_SUMMON_V3":33}
SCENARIO_TYPES_V3={**SCENARIO_TYPES_V2,**V3_ADDITIONAL_TYPES}
V4_ADDITIONAL_TYPES={"POSITION_AND_TRIBUTE_CONTROL_V4":65538,"CONTINUOUS_LINK_REVIVAL_V4":131076,
    "ATK_GRAVE_SEARCH_V4":33,"DEF_GRAVE_SEARCH_V4":33,"WARRIOR_DECK_SEARCH_V4":2,"ADDITIONAL_NORMAL_LIMIT_V4":2,
    "GLOBAL_ST_DESTROY_V4":2,"GLOBAL_ST_RETURN_V4":2,"GLOBAL_STAT_SWAP_V4":2,"DRAGON_TARGET_PROTECTION_V4":33,
    "BATTLE_DAMAGE_PROTECTION_V4":4,"ATTACK_NEGATE_END_V4":1048580,"ATTACKER_TARGET_DESTROY_V4":4,
    "GLOBAL_SUMMON_DESTROY_V4":4,"SUMMON_DESTROY_BANISH_V4":4,"SUMMON_TARGET_DESTROY_V4":4,
    "BATTLE_RECRUIT_V4":33,"DISCARD_GY_RECOVERY_V4":2,"WARRIOR_GY_RECOVERY_V4":2,"CROSS_OPPONENT_MULTI_BOUNCE_V4":2097185}
SCENARIO_TYPES_V4={**SCENARIO_TYPES_V3,**V4_ADDITIONAL_TYPES}
V1_MARKERS=["self-draw","self-modification","global all-player field effect","single-opponent targeted selection","remote seat chained draw/selection"]
V2_MARKERS=V1_MARKERS+["normal summon search","flip nonadjacent destruction","nonadjacent GY revival","battle modifier/expiry","nonadjacent counter-chain negate","nonadjacent opponent summon condition","tribute cost/nonadjacent target","Fusion summon/materials","Synchro summon/materials","Xyz summon/materials","Link summon/materials"]
V3_MARKERS=V2_MARKERS+["nonadjacent face-down target","remote chain returns target to hand","battle-trigger banish both target cards","all-seat continuous battle restriction and removal","battle protection and target self-destruction","discard cost and remote spell negation","attacking-seat battle destruction","attack negate and attacking-seat damage","temporary nonadjacent control and return","discard-cost special summon"]
V4_MARKERS=V3_MARKERS+["both position and tribute-control modes","continuous linked revival and destruction","ATK-limited field-to-GY search","DEF-limited field-to-GY search","warrior deck search","additional normal summon limit","all-seat spell-trap destruction","all-seat spell-trap return","all-seat ATK-DEF swap and expiry","cross-seat Dragon target protection","battle damage and destruction protection","attack negate and end battle","targeted attacking monster destruction","global summon-trigger destruction","summon-trigger destruction and banish","summon-trigger targeted destruction","battle-destroyed recruiter special summon","discard and monster GY recovery","warrior GY recovery","two distinct opponent targets return to hand"]
EXTRA_TYPES={65,8193,8388609,67108865}
DOMAIN_BASE="packages/duel-server/domain-core"
RULES="packages/duel-server/src/banlists/multiplayer.ts"
DATAS=("id","ot","alias","setcode","type","atk","def","level","race","attribute","category")
TEXTS=("id","name","desc",*(f"str{i}" for i in range(1,17)))

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.PIPE)

def pin(root, expected):
    actual=git(root,"rev-parse","HEAD").decode().strip()
    if actual!=expected:
        raise ValueError(f"Source pin mismatch: expected {expected}, got {actual}")
    # Read immutable Git objects, never the potentially modified working tree.
    return actual

def blob(root, revision, path):
    return git(root,"show",f"{revision}:{path}")

def hash_bytes(data):
    return sha256(data).hexdigest()

def read_only(path):
    return sqlite3.connect(Path(path).resolve(strict=True).as_uri()+"?mode=ro&immutable=1",uri=True)

def columns(conn, table, expected):
    actual=tuple(r[1] for r in conn.execute(f"PRAGMA table_info({table})"))
    if not set(expected).issubset(actual):
        raise ValueError(f"Incompatible {table} schema")

def source_policy(domain_root):
    raw=blob(domain_root,DOMAIN,RULES).decode("utf-8")
    if not all(s in raw for s in ("MULTIPLAYER_FORBIDDEN","CARD_RULE_DRAFTS","CARD_RULE_PROOF")):
        raise ValueError("Unexpected upstream multiplayer policy")
    # Deliberately defer ALL upstream mentioned card rule/ban entries in v1,
    # including previously proven ones. No reliance on prose or name matching.
    review={int(x) for x in re.findall(r"\bcode\s*:\s*(\d+)\b",raw)}
    manifest=json.loads(blob(domain_root,DOMAIN,DOMAIN_BASE+"/multi-scripts/MANIFEST.json"))
    if manifest.get("version")!=1 or not isinstance(manifest.get("cards"),list):
        raise ValueError("Incompatible upstream overlay manifest")
    overrides={}
    for entry in manifest["cards"]:
        code=entry["code"]
        if type(code)!=int or code<=0 or entry["file"]!=f"c{code}.lua" or not re.fullmatch("[0-9a-f]{64}",entry["stockSha256"]) or code in overrides:
            raise ValueError("Invalid overlay manifest row")
        overrides[code]=entry["stockSha256"]
    if not review or not overrides:
        raise ValueError("Missing multiplayer policy or overlays")
    return review,overrides

def classify(row, review, overrides):
    code,ot,alias,_,typ,*_=row
    if type(code)!=int or not 0<code<=2147483647:
        return "invalid_id"
    if code in review or code in overrides:
        return "upstream_multiplayer_rule_or_override_deferred"
    if alias!=0:
        return "noncanonical_alias"
    if ot not in (1,2,3):
        return "non_ocg_tcg_scope"
    if typ not in (0x11,0x1011):
        return "unsupported_type_v1"
    return "eligible_normal"

def create_db(path, rows, texts, locale=False):
    conn=sqlite3.connect(path)
    try:
        if not locale:
            conn.execute("CREATE TABLE datas (id INTEGER PRIMARY KEY,ot INTEGER,alias INTEGER,setcode INTEGER,type INTEGER,atk INTEGER,def INTEGER,level INTEGER,race INTEGER,attribute INTEGER,category INTEGER)")
            conn.executemany("INSERT INTO datas VALUES ("+",".join("?" for _ in DATAS)+")",rows)
        conn.execute("CREATE TABLE texts (id INTEGER PRIMARY KEY,name TEXT,desc TEXT,"+",".join(f"str{i} TEXT" for i in range(1,17))+")")
        conn.executemany("INSERT INTO texts VALUES ("+",".join("?" for _ in TEXTS)+")",texts)
        conn.commit()
        if conn.execute("PRAGMA integrity_check").fetchone()!=("ok",):
            raise ValueError("SQLite output integrity check failed")
    finally:
        conn.close()

def deck_validate(text, allowed_names, allowed_types=None, dependencies=None):
    allowed_types=allowed_types or {};dependencies=dependencies or {}
    piles={"main":[],"extra":[],"side":[]}
    section=None
    for raw in text.splitlines():
        line=raw.strip().lstrip("\ufeff")
        if line in ("#main","#extra","!side"):
            section={"#main":"main","#extra":"extra","!side":"side"}[line]
        elif line and not line.startswith(("#","!")):
            if section is None or not re.fullmatch("[1-9][0-9]{0,9}",line):
                raise ValueError("Invalid YDK")
            code=int(line)
            if code not in allowed_names:
                raise ValueError("Unsupported or non-canonical card ID")
            piles[section].append(code)
    if not 40<=len(piles["main"])<=60 or len(piles["extra"])>15 or len(piles["side"])>15:
        raise ValueError("Deck size invalid")
    if any(allowed_types.get(i) in EXTRA_TYPES for i in piles["main"]) or any(allowed_types.get(i) not in EXTRA_TYPES for i in piles["extra"]):
        raise ValueError("Invalid Main/Extra card location")
    active=set(piles["main"]+piles["extra"])
    for code in active:
        if not set(dependencies.get(code,())).issubset(active):
            raise ValueError("Missing tested scenario deck dependency")
    counts=Counter(allowed_names[code].casefold() for cards in piles.values() for code in cards)
    if any(n>3 for n in counts.values()):
        raise ValueError("Copy limit exceeded")
    return piles

def stock_helpers(root):
    paths=git(root,"ls-tree","-z","--name-only",SCRIPTS).decode("utf-8").split("\0")
    result={}
    for path in paths:
        if re.fullmatch("[A-Za-z0-9_+.-]+[.]lua",path):
            # Only pinned top-level shared helpers, no card overlays in v1.
            if re.fullmatch(r"c\d+[.]lua",path):
                raise ValueError("Unexpected root card script")
            result["script/"+path]=blob(root,SCRIPTS,path)
    # Pinned utility.lua explicitly loads this shared helper from the
    # unofficial directory; preserve the upstream lookup name, not card scripts.
    result["script/proc_unofficial.lua"]=blob(root,SCRIPTS,"unofficial/proc_unofficial.lua")
    if not {"script/constant.lua","script/utility.lua"}.issubset(result):
        raise ValueError("Pinned helper scripts unavailable")
    return result

def effect_audit(code, stock_root, domain_root, review, overrides):
    """Private planning evidence only; no card becomes eligible from this report."""
    result={"id":code,"status":"not_enabled","rule_review":code in review,"overlay":code in overrides}
    try:
        raw=blob(stock_root,SCRIPTS,f"official/c{code}.lua")
    except subprocess.CalledProcessError:
        result["status"]="missing_pinned_stock_script";return result
    actual=hash_bytes(raw);result["stock_sha256"]=actual
    if code in overrides:
        result["overlay_stock_match"]=actual==overrides[code]
        if result["overlay_stock_match"]:
            try:
                result["overlay_sha256"]=hash_bytes(blob(domain_root,DOMAIN,DOMAIN_BASE+f"/multi-scripts/c{code}.lua"))
            except subprocess.CalledProcessError:
                result["status"]="missing_pinned_override";return result
        else:
            result["status"]="stock_hash_mismatch";return result
    result["status"]="upstream_rule_or_overlay_deferred" if code in review or code in overrides else "requires_scanner_semantic_review_and_live_3_4_seat_test"
    return result

def mechanics_hash(row):
    return hash_bytes("\t".join(str(x) for x in (row[0],*row[2:10],row[1])).encode("utf-8"))

def validate_proof(path,rows,stock,review,overrides):
    if path is None:return {},{}
    report=json.loads(path.read_text(encoding="utf-8"))
    kind=report.get("kind")
    if kind not in ("DMGX_FFA_ACTUAL_PROOF_V1","DMGX_FFA_ACTUAL_PROOF_V2","DMGX_FFA_ACTUAL_PROOF_V3","DMGX_FFA_ACTUAL_PROOF_V4") or report.get("pins")!={"core":CORE,"domain":DOMAIN,"lua":LUA,"scripts":SCRIPTS} or report.get("platform")!="LINUX_NATIVE_JNI_HOST" or not re.fullmatch("[0-9a-f]{64}",report.get("log_sha256","")):
        raise ValueError("Proof report kind/source mismatch")
    if not all(re.fullmatch("[0-9a-f]{64}",report.get(k,"")) for k in ("jni_sha256","harness_class_sha256")):
        raise ValueError("Missing native or harness fingerprint")
    log=path.with_name("actual-effects.log").read_bytes()
    if hash_bytes(log)!=report["log_sha256"]:raise ValueError("Actual proof log hash mismatch")
    lines=log.decode("utf-8").splitlines()
    expected=V4_MARKERS if kind.endswith("V4") else V3_MARKERS if kind.endswith("V3") else V2_MARKERS if kind.endswith("V2") else V1_MARKERS
    scenario_types=SCENARIO_TYPES_V4 if kind.endswith("V4") else SCENARIO_TYPES_V3 if kind.endswith("V3") else SCENARIO_TYPES_V2 if kind.endswith("V2") else SCENARIO_TYPES
    if any(lines.count(f"PASS actual {name} {n} seats")!=1 for n in (3,4) for name in expected) or any("FAIL" in l or "Exception" in l for l in lines):
        raise ValueError("Missing, duplicated or failing actual scenario")
    entries=report.get("entries")
    if not isinstance(entries,list) or len(entries)!=len(scenario_types) or {e.get("scenario") for e in entries}!=set(scenario_types):raise ValueError("Incomplete actual host proof entries")
    proofs={};scripts={}
    for e in entries:
        code=e.get("id");scenario=e.get("scenario")
        row=rows.get(code)
        if type(code)!=int or code in proofs or not row or row[1] not in (1,2,3) or row[2]!=0 or scenario_types.get(scenario)!=row[4] or code in review or code in overrides:
            raise ValueError("Unsupported, noncanonical, or upstream-deferred proof card")
        if e.get("seats")!=[3,4] or e.get("mechanics_sha256")!=mechanics_hash(row):
            raise ValueError("Proof seat coverage or mechanics mismatch")
        raw=blob(stock,SCRIPTS,f"official/c{code}.lua")
        h=hash_bytes(raw)
        if e.get("stock_sha256")!=h:raise ValueError("Proof stock script mismatch")
        if kind.endswith(("V2","V3","V4")):
            dependencies=e.get("dependencies")
            if not isinstance(dependencies,list):raise ValueError("Missing tested scenario dependencies")
            dep_ids=[]
            for dep in dependencies:
                dep_id=dep.get("id");dep_row=rows.get(dep_id)
                if type(dep_id)!=int or dep_id==code or dep_id in dep_ids or dep_row is None or dep.get("mechanics_sha256")!=mechanics_hash(dep_row):
                    raise ValueError("Tested dependency mechanics mismatch")
                dep_ids.append(dep_id)
            min_deps={"NORMAL_SUMMON_SEARCH_V2":1,"FUSION_SPELL_V2":3,"FUSION_NORMAL_BOSS_V2":3,"SYNCHRO_NORMAL_BOSS_V2":2,"XYZ_NORMAL_BOSS_V2":2,"LINK_NORMAL_BOSS_V2":2,"ATK_GRAVE_SEARCH_V4":1,"DEF_GRAVE_SEARCH_V4":1,"WARRIOR_DECK_SEARCH_V4":1,"BATTLE_RECRUIT_V4":1,"DISCARD_GY_RECOVERY_V4":1,"WARRIOR_GY_RECOVERY_V4":1}
            if len(dep_ids)!=min_deps.get(scenario,0):raise ValueError("Incomplete tested scenario dependencies")
            proofs[code]=(scenario,e["mechanics_sha256"],h,",".join(map(str,sorted(dep_ids))) if dep_ids else "-")
        else:proofs[code]=(scenario,e["mechanics_sha256"],h)
        scripts[f"script/c{code}.lua"]=raw
    if kind.endswith(("V2","V3","V4")):
        for code,proof in proofs.items():
            deps=[] if proof[3]=="-" else list(map(int,proof[3].split(",")))
            for dep in deps:
                if dep not in proofs and classify(rows[dep],review,overrides)!="eligible_normal":raise ValueError("Unsupported tested dependency")
            scenario=proof[0];types=[rows[d][4] for d in deps]
            if scenario=="NORMAL_SUMMON_SEARCH_V2" and types!=[17]:raise ValueError("Search fixture dependency must be Normal")
            if scenario in ("FUSION_SPELL_V2","FUSION_NORMAL_BOSS_V2"):
                counterpart="FUSION_NORMAL_BOSS_V2" if scenario=="FUSION_SPELL_V2" else "FUSION_SPELL_V2"
                partner=[d for d in deps if d in proofs and proofs[d][0]==counterpart]
                if len(partner)!=1 or sum(t==17 for t in types)!=2:raise ValueError("Fusion proof dependency roles mismatch")
                other=set(map(int,proofs[partner[0]][3].split(",")))
                if other!={code,*[d for d in deps if d!=partner[0]]}:raise ValueError("Fusion proof dependencies not reciprocal")
            if scenario=="SYNCHRO_NORMAL_BOSS_V2":
                if sorted(types)!=[17,4113] or sum(rows[d][7]&255 for d in deps)!=(rows[code][7]&255):raise ValueError("Synchro fixture material roles mismatch")
            if scenario=="XYZ_NORMAL_BOSS_V2":
                if types!=[17,17] or any((rows[d][7]&255)!=(rows[code][7]&255) for d in deps):raise ValueError("Xyz fixture material ranks mismatch")
            if scenario=="LINK_NORMAL_BOSS_V2" and (types!=[17,17] or (rows[code][7]&255)!=2):raise ValueError("Link fixture material roles mismatch")
            if scenario in ("ATK_GRAVE_SEARCH_V4","DEF_GRAVE_SEARCH_V4","WARRIOR_DECK_SEARCH_V4","BATTLE_RECRUIT_V4","DISCARD_GY_RECOVERY_V4","WARRIOR_GY_RECOVERY_V4"):
                if types!=[17]:raise ValueError("Tested V4 search/recovery dependency must be Normal")
                dep=rows[deps[0]]
                if scenario=="ATK_GRAVE_SEARCH_V4" and dep[5]>1500:raise ValueError("ATK search fixture role mismatch")
                if scenario=="DEF_GRAVE_SEARCH_V4" and dep[6]>1500:raise ValueError("DEF search fixture role mismatch")
                if scenario=="WARRIOR_DECK_SEARCH_V4" and (dep[8]!=1 or (dep[7]&255)>4):raise ValueError("Warrior deck search fixture role mismatch")
                if scenario=="WARRIOR_GY_RECOVERY_V4" and dep[8]!=1:raise ValueError("Warrior GY fixture role mismatch")
                if scenario=="BATTLE_RECRUIT_V4" and (dep[9]!=32 or dep[5]>1500):raise ValueError("DARK recruiter fixture role mismatch")
    if kind.endswith("V4"):
        contexts=report.get("fixture_context")
        roles={"search_target1","search_target2","dragon","attacker","recruit_target","global","mst","draw","moon"}
        if not isinstance(contexts,list) or len(contexts)!=len(roles) or {e.get("role") for e in contexts}!=roles:raise ValueError("V4 fixture context missing")
        for e in contexts:
            row=rows.get(e.get("id"))
            if row is None or e.get("mechanics_sha256")!=mechanics_hash(row):raise ValueError("V4 context mechanics mismatch")
    return proofs,scripts

def build(args):
    pin(args.stock,SCRIPTS);pin(args.domain,DOMAIN)
    review,overrides=source_policy(args.domain)
    helpers=stock_helpers(args.stock)
    if args.out.exists():
        raise FileExistsError("Output already exists; will not modify it")
    with read_only(args.cards) as conn:
        columns(conn,"datas",DATAS);columns(conn,"texts",TEXTS)
        ds=conn.execute("SELECT "+",".join(DATAS)+" FROM datas ORDER BY id").fetchall()
        names={r[0]:r for r in conn.execute("SELECT "+",".join(TEXTS)+" FROM texts ORDER BY id")}
    proofs,effect_scripts=validate_proof(getattr(args,"effects_proof",None),{r[0]:r for r in ds},args.stock,review,overrides)
    profile=TESTED_PROFILE_V4 if proofs and any(p[0].endswith("_V4") for p in proofs.values()) else TESTED_PROFILE_V3 if proofs and any(p[0].endswith("_V3") for p in proofs.values()) else TESTED_PROFILE_V2 if proofs and any(len(p)==4 for p in proofs.values()) else TESTED_PROFILE if proofs else PROFILE
    helpers.update(effect_scripts)
    count=Counter();allowed=[];en=[]
    for row in ds:
        status="eligible_tested_effect" if row[0] in proofs else classify(row,review,overrides)
        info=names.get(row[0])
        if status in ("eligible_normal","eligible_tested_effect") and (not info or not isinstance(info[1],str) or not info[1].strip()):
            status="missing_english_name"
        count[status]+=1
        if status in ("eligible_normal","eligible_tested_effect"):
            allowed.append(row);en.append(info)
    if not allowed:
        raise ValueError("No eligible Normal monsters")
    allowed_names={r[0]:r[1] for r in en}
    if not set(proofs).issubset(allowed_names):raise ValueError("Missing English name on proven card")
    for proof in proofs.values():
        if len(proof)==4 and proof[3]!="-" and not set(map(int,proof[3].split(","))).issubset(allowed_names):raise ValueError("Missing eligible tested dependency")
    private_report={"profile":profile,"pins":{"core":CORE,"domain":DOMAIN,"lua":LUA,"scripts":SCRIPTS},
                    "counts":dict(count),"upstream_review_count":len(review),"upstream_overlay_count":len(overrides),
                    "effect_audit":[effect_audit(code,args.stock,args.domain,review,overrides) for code in args.audit_effect],
                    "decks_accepted":[],"decks_rejected":[],"actual_duel_tested":bool(proofs),
                    "tested_effect_count":len(proofs),"effect_proofs":{str(k):list(v) for k,v in proofs.items()},
                    "android_tested":False,"full_card_rules_tested":False}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent,prefix=".ffa-private-stage-") as td:
        stage=Path(td)/"ffa-private";stage.mkdir()
        create_db(stage/"cards.cdb",allowed,en)
        files=["cards.cdb"]
        for path,raw in sorted(helpers.items()):
            p=stage/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw);files.append(path)
        if args.thai is not None:
            with read_only(args.thai) as db:
                columns(db,"texts",TEXTS)
                thai=[r for r in db.execute("SELECT "+",".join(TEXTS)+" FROM texts ORDER BY id") if r[0] in allowed_names and r[1]==allowed_names[r[0]]]
            target="config/languages/Thai/cardsTH.cdb"
            (stage/target).parent.mkdir(parents=True,exist_ok=True)
            create_db(stage/target,[],thai,locale=True);files.append(target)
            private_report["thai_exact_name_rows"]=len(thai)
        if args.decks is not None:
            dest=stage/"deck";dest.mkdir()
            for p in sorted(args.decks.glob("*.ydk")):
                try:
                    if p.is_symlink() or not p.is_file() or p.stat().st_size>1024*1024:
                        raise ValueError("Unsafe deck path/size")
                    data=p.read_text(encoding="utf-8-sig");deck_validate(data,allowed_names,{r[0]:r[4] for r in allowed},{k:tuple(map(int,v[3].split(","))) for k,v in proofs.items() if len(v)==4 and v[3]!="-"} )
                    (dest/p.name).write_text(data,encoding="utf-8")
                    private_report["decks_accepted"].append(p.name)
                except (ValueError,UnicodeError) as e:
                    private_report["decks_rejected"].append({"file":p.name,"reason":str(e)})
        lines=["DMGX_FFA_PACK_V1",f"core\t{CORE}",f"domain\t{DOMAIN}",f"lua\t{LUA}",f"scripts\t{SCRIPTS}",f"profile\t{profile}"]
        lines.extend(f"file\t{p}\t{hash_bytes((stage/p).read_bytes())}" for p in sorted(files))
        lines.extend(f"card\t{code}" for code in sorted(allowed_names))
        if proofs:lines.append("proof-report\t"+hash_bytes(args.effects_proof.read_bytes()))
        lines.extend(f"effect\t{code}\t"+"\t".join(proofs[code][:3])+"\t3,4"+("\t"+proofs[code][3] if len(proofs[code])==4 else "") for code in sorted(proofs))
        (stage/"ffa-pack.tsv").write_text("\n".join(lines)+"\n",encoding="utf-8")
        (stage/"PRIVATE_FFA_AUDIT.json").write_text(json.dumps(private_report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        if args.out.exists():raise FileExistsError("Output appeared during build")
        stage.rename(args.out)
    print("Built private experimental data pack; no Android/game-wide test claimed")
    print(json.dumps({"eligible":len(allowed_names),"counts":dict(count)},sort_keys=True))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cards",required=True,type=Path,help="Canonical gameplay CDB, not retired-ID Thai catalogue")
    p.add_argument("--thai",type=Path)
    p.add_argument("--decks",type=Path)
    p.add_argument("--stock",required=True,type=Path,help="Pinned CardScripts Git checkout")
    p.add_argument("--domain",required=True,type=Path,help="Pinned DuelingDomain Git checkout")
    p.add_argument("--out",required=True,type=Path,help="New private ffa-private folder")
    p.add_argument("--effects-proof",type=Path,help="Private actual host proof generated by test harness; strict stock hash and mechanics binding")
    p.add_argument("--audit-effect",type=int,action="append",default=[],help="Private source/hash audit only; never enable effect")
    build(p.parse_args())

if __name__=="__main__": main()
