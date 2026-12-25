# SPDX-License-Identifier: AGPL-3.0-or-later
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import build_private_pack as b

def card(code,typ=17,scope=3,alias=0):
    return (code,scope,alias,0,typ,1000,1000,4,1,1,0)
def txt(code,name):
    return (code,name,"synthetic fixture",*("" for _ in range(16)))

class Tests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(b.classify(card(100),set(),{}),"eligible_normal")
        self.assertEqual(b.classify(card(100,0x1011),set(),{}),"eligible_normal")
        self.assertEqual(b.classify(card(100,alias=101),set(),{}),"noncanonical_alias")
        self.assertEqual(b.classify(card(100,scope=257),set(),{}),"non_ocg_tcg_scope")
        self.assertEqual(b.classify(card(100,0x1000011),set(),{}),"unsupported_type_v1")
        self.assertEqual(b.classify(card(100,33),set(),{}),"unsupported_type_v1")
        self.assertEqual(b.classify(card(100),{100},{}),"upstream_multiplayer_rule_or_override_deferred")
        self.assertEqual(b.classify(card(100),set(),{100:"hash"}),"upstream_multiplayer_rule_or_override_deferred")
    def test_deck(self):
        names={i:f"Normal {i}" for i in range(100,140)}
        deck="#main\n"+"\n".join(map(str,names))+"\n#extra\n!side\n"
        self.assertEqual(len(b.deck_validate(deck,names)["main"]),40)
        with self.assertRaises(ValueError):b.deck_validate(deck+"100\n100\n100\n",names)
        with self.assertRaises(ValueError):b.deck_validate(deck.replace("139","500"),names)
        with self.assertRaises(ValueError):b.deck_validate(deck.replace("#extra\n","#extra\n100\n"),names)
        # Different passcodes with same name count against same limit.
        other={**names,500:names[100]}
        with self.assertRaises(ValueError):b.deck_validate(deck+"500\n500\n500\n",other)
    def test_pin_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git","init","-q",d],check=True)
            subprocess.run(["git","-C",d,"-c","user.name=fixture","-c","user.email=fixture@example.invalid","commit","--allow-empty","-qm","fixture"],check=True)
            actual=b.git(d,"rev-parse","HEAD").decode().strip()
            self.assertEqual(b.pin(d,actual),actual)
            with self.assertRaises(ValueError):b.pin(d,b.SCRIPTS)
    def test_effect_stock_hash(self):
        data=b"-- synthetic"
        with patch.object(b,"blob",return_value=data):
            r=b.effect_audit(100,"s","d",set(),{100:"0"*64})
            self.assertEqual(r["status"],"stock_hash_mismatch")
            self.assertFalse(r["overlay_stock_match"])
            r=b.effect_audit(100,"s","d",set(),{100:hashlib.sha256(data).hexdigest()})
            self.assertTrue(r["overlay_stock_match"])
            self.assertEqual(r["status"],"upstream_rule_or_overlay_deferred")
            self.assertEqual(b.effect_audit(100,"s","d",set(),{})["status"],"requires_scanner_semantic_review_and_live_3_4_seat_test")
    def test_proof_gate(self):
        raw=b"-- fixture"
        rows={100+i:card(100+i,typ=typ) for i,typ in enumerate(b.SCENARIO_TYPES.values())}
        entries=[{"id":code,"scenario":scenario,"mechanics_sha256":b.mechanics_hash(rows[code]),"stock_sha256":hashlib.sha256(raw).hexdigest(),"seats":[3,4]} for code,scenario in zip(rows,b.SCENARIO_TYPES)]
        expected=["self-draw","self-modification","global all-player field effect","single-opponent targeted selection","remote seat chained draw/selection"]
        log=("\n".join(f"PASS actual {name} {n} seats" for n in (3,4) for name in expected)+"\n").encode()
        report={"kind":"DMGX_FFA_ACTUAL_PROOF_V1","pins":{"core":b.CORE,"domain":b.DOMAIN,"lua":b.LUA,"scripts":b.SCRIPTS},"platform":"LINUX_NATIVE_JNI_HOST","log_sha256":hashlib.sha256(log).hexdigest(),"jni_sha256":"1"*64,"harness_class_sha256":"2"*64,"entries":entries}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"proof.json"
            logpath=p.with_name("actual-effects.log");logpath.write_bytes(log)
            def save():p.write_text(json.dumps(report))
            save()
            with patch.object(b,"blob",return_value=raw):
                proofs,scripts=b.validate_proof(p,rows,"s",set(),{})
                self.assertEqual(proofs[100][0],"SELF_DRAW_V1");self.assertEqual(scripts["script/c100.lua"],raw)
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",{100},{})
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{100:"x"})
                with self.assertRaises(ValueError):b.validate_proof(p,{**rows,100:card(100,typ=2,alias=101)},"s",set(),{})
                changed=list(rows[100]);changed[5]=7
                with self.assertRaises(ValueError):b.validate_proof(p,{**rows,100:tuple(changed)},"s",set(),{})
                logpath.write_bytes(b"wrong");
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{})
                logpath.write_bytes(log)
                entries[0]["seats"]=[3];save()
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{})
                entries[0]["seats"]=[3,4];entries[0]["stock_sha256"]="0"*64;save()
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{})
    def test_v2_proof_and_deck_dependencies(self):
        raw=b"-- fixture"
        rows={100+i:card(100+i,typ=typ) for i,typ in enumerate(b.SCENARIO_TYPES_V2.values())}
        for n in range(200,205):rows[n]=card(n)
        by_scenario=dict(zip(b.SCENARIO_TYPES_V2,range(100,117)))
        def level(row,l):r=list(row);r[7]=l;return tuple(r)
        rows[203]=level(card(203,typ=4113),3);rows[204]=level(card(204),3)
        rows[by_scenario["SYNCHRO_NORMAL_BOSS_V2"]]=level(rows[by_scenario["SYNCHRO_NORMAL_BOSS_V2"]],6)
        rows[by_scenario["LINK_NORMAL_BOSS_V2"]]=level(rows[by_scenario["LINK_NORMAL_BOSS_V2"]],2)
        dep_ids={"NORMAL_SUMMON_SEARCH_V2":[200],"FUSION_SPELL_V2":[by_scenario["FUSION_NORMAL_BOSS_V2"],200,201],"FUSION_NORMAL_BOSS_V2":[by_scenario["FUSION_SPELL_V2"],200,201],"SYNCHRO_NORMAL_BOSS_V2":[203,204],"XYZ_NORMAL_BOSS_V2":[200,201],"LINK_NORMAL_BOSS_V2":[200,201]}
        entries=[{"id":code,"scenario":scenario,"mechanics_sha256":b.mechanics_hash(rows[code]),"stock_sha256":hashlib.sha256(raw).hexdigest(),"seats":[3,4],"dependencies":[{"id":d,"mechanics_sha256":b.mechanics_hash(rows[d])} for d in dep_ids.get(scenario,[])]} for code,scenario in zip(range(100,117),b.SCENARIO_TYPES_V2)]
        log=("\n".join(f"PASS actual {name} {n} seats" for n in (3,4) for name in b.V2_MARKERS)+"\n").encode()
        report={"kind":"DMGX_FFA_ACTUAL_PROOF_V2","pins":{"core":b.CORE,"domain":b.DOMAIN,"lua":b.LUA,"scripts":b.SCRIPTS},"platform":"LINUX_NATIVE_JNI_HOST","log_sha256":hashlib.sha256(log).hexdigest(),"jni_sha256":"1"*64,"harness_class_sha256":"2"*64,"entries":entries}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"proof.json";p.with_name("actual-effects.log").write_bytes(log);p.write_text(json.dumps(report))
            with patch.object(b,"blob",return_value=raw):
                proofs,scripts=b.validate_proof(p,rows,"s",set(),{})
                self.assertEqual(len(proofs),17)
                self.assertTrue(any(v[3]!="-" for v in proofs.values()))
                entry=next(e for e in entries if e["dependencies"])
                entry["dependencies"][0]["mechanics_sha256"]="0"*64;p.write_text(json.dumps(report))
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{})
        # V3 requires the complete V2+new scenario manifest, not a diagnostic proof.
        for i,(sc,typ) in enumerate(b.V3_ADDITIONAL_TYPES.items(),117):
            rows[i]=card(i,typ=typ)
            entries.append({"id":i,"scenario":sc,"mechanics_sha256":b.mechanics_hash(rows[i]),"stock_sha256":hashlib.sha256(raw).hexdigest(),"seats":[3,4],"dependencies":[]})
        # Restore the intentionally corrupted V2 dependent hash before extension.
        for e in entries:
            for d in e["dependencies"]:d["mechanics_sha256"]=b.mechanics_hash(rows[d["id"]])
        log3=("\n".join(f"PASS actual {name} {n} seats" for n in (3,4) for name in b.V3_MARKERS)+"\n").encode()
        report3={**report,"kind":"DMGX_FFA_ACTUAL_PROOF_V3","entries":entries,"log_sha256":hashlib.sha256(log3).hexdigest()}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"proof.json";p.with_name("actual-effects.log").write_bytes(log3);p.write_text(json.dumps(report3))
            with patch.object(b,"blob",return_value=raw):
                proofs,scripts=b.validate_proof(p,rows,"s",set(),{})
                self.assertEqual(len(proofs),27)
                self.assertTrue(any(v[0].endswith("_V3") for v in proofs.values()))
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",{117},{})
                entries[-1]["scenario"]="ONE_OPPONENT_DIAGNOSTIC_V3";p.write_text(json.dumps(report3))
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{})
        # V4 retains exact V3 proof and adds twenty evidence-bound scenario IDs.
        entries[-1]["scenario"]=list(b.V3_ADDITIONAL_TYPES)[-1]
        rows[205]=card(205);r=list(rows[205]);r[5]=1000;r[6]=1000;r[8]=1;r[9]=32;rows[205]=tuple(r)
        dep_scenarios={"ATK_GRAVE_SEARCH_V4","DEF_GRAVE_SEARCH_V4","WARRIOR_DECK_SEARCH_V4","BATTLE_RECRUIT_V4","DISCARD_GY_RECOVERY_V4","WARRIOR_GY_RECOVERY_V4"}
        for i,(sc,typ) in enumerate(b.V4_ADDITIONAL_TYPES.items(),127):
            rows[i]=card(i,typ=typ)
            entries.append({"id":i,"scenario":sc,"mechanics_sha256":b.mechanics_hash(rows[i]),"stock_sha256":hashlib.sha256(raw).hexdigest(),"seats":[3,4],"dependencies":[{"id":205,"mechanics_sha256":b.mechanics_hash(rows[205])}] if sc in dep_scenarios else []})
        log4=("\n".join(f"PASS actual {name} {n} seats" for n in (3,4) for name in b.V4_MARKERS)+"\n").encode()
        roles=["search_target1","search_target2","dragon","attacker","recruit_target","global","mst","draw","moon"]
        ctx=[{"role":role,"id":205,"mechanics_sha256":b.mechanics_hash(rows[205])} for role in roles]
        report4={**report,"kind":"DMGX_FFA_ACTUAL_PROOF_V4","entries":entries,"log_sha256":hashlib.sha256(log4).hexdigest(),"fixture_context":ctx}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"proof.json";p.with_name("actual-effects.log").write_bytes(log4);p.write_text(json.dumps(report4))
            with patch.object(b,"blob",return_value=raw):
                proofs,scripts=b.validate_proof(p,rows,"s",set(),{})
                self.assertEqual(len(proofs),47)
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",{127},{})
                ctx[0]["mechanics_sha256"]="0"*64;p.write_text(json.dumps(report4))
                with self.assertRaises(ValueError):b.validate_proof(p,rows,"s",set(),{})
        main={i:f"normal {i}" for i in range(300,341)}
        extra=500;allowed={**main,extra:"extra fixture"}
        types={**{i:17 for i in main},extra:8193}
        deck="#main\n"+"\n".join(map(str,range(300,340)))+"\n#extra\n500\n!side\n"
        self.assertEqual(b.deck_validate(deck,allowed,types,{extra:[300,301]})["extra"],[500])
        with self.assertRaises(ValueError):b.deck_validate(deck,allowed,types,{extra:[300,340]})
        with self.assertRaises(ValueError):b.deck_validate(deck.replace("#extra\n500","#extra\n300"),allowed,types,{})
    def test_private_output(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); db=root/"input.cdb"
            b.create_db(db,[card(100),card(101,33),card(102,alias=100),card(103),card(104)],
                        [txt(100,"Normal A"),txt(101,"Effect"),txt(102,"Alias"),txt(103,"Pending"),txt(104,"Override")])
            before=db.read_bytes()
            args=argparse.Namespace(stock=root,domain=root,cards=db,thai=None,decks=None,out=root/"ffa-private",audit_effect=[])
            with patch.object(b,"pin"),patch.object(b,"source_policy",return_value=({103},{104:"0"*64})),patch.object(b,"stock_helpers",return_value={"script/constant.lua":b"-- fixture","script/utility.lua":b"-- fixture"}):
                b.build(args)
                with self.assertRaises(FileExistsError):b.build(args)
            self.assertEqual(db.read_bytes(),before)
            conn=b.read_only(args.out/"cards.cdb")
            self.assertEqual(conn.execute("SELECT id FROM datas").fetchall(),[(100,)])
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone(),("ok",));conn.close()
            manifest=(args.out/"ffa-pack.tsv").read_text()
            self.assertIn("card\t100\n",manifest)
            self.assertNotIn("card\t101",manifest)
            self.assertIn(hashlib.sha256((args.out/"cards.cdb").read_bytes()).hexdigest(),manifest)
            report=json.loads((args.out/"PRIVATE_FFA_AUDIT.json").read_text())
            self.assertFalse(report["actual_duel_tested"])
if __name__=="__main__":unittest.main()
