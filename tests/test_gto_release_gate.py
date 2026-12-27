#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit regression for acceptance logic; never creates a real release ledger or APK."""
import copy,io,pathlib,sqlite3,sys,unittest,zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import verify_gto_release_gate as gate

class ReleaseGateTest(unittest.TestCase):
    @staticmethod
    def sample_ledger():
        digest="a"*64
        ledger={"schema":1,"apk_sha256":digest,"review_state":"approved","known_blocking_defects":[],"release_signer_sha256":"b"*64,
                "cases":{k:{"result":"pass","apk_sha256":digest,"evidence_ref":"UNREAL_UNIT_TEST_ONLY","environment":"translated_arm64_emulator"} for k in gate.REQUIRED}}
        for k in gate.REQUIRED_ANDROID:ledger["cases"][k]["api"]=int(k.rsplit("_",1)[1])
        ledger["cases"]["physical_arm64_install_and_play"]["environment"]="physical_arm64"
        return ledger,digest
    def test_runtime(self):
        ledger,digest=self.sample_ledger()
        self.assertTrue(gate.validate_ledger(ledger,digest))
        for key,kind in (("real_effect_gameplay","reviewed_static"),("real_effect_gameplay","local_host"),
                         ("native_core_api","reviewed_static"),("card_effect_registration","reviewed_static"),
                         ("physical_arm64_install_and_play","translated_arm64_emulator")):
            with self.subTest(key=key,kind=kind):
                variant=copy.deepcopy(ledger);variant["cases"][key]["environment"]=kind
                with self.assertRaises(ValueError):gate.validate_ledger(variant,digest)
    def test_arm64_only(self):
        gate.validate_native_abi("native-code: 'arm64-v8a' ")
        for wrong in ("native-code: 'arm64-v8a' 'x86_64'","native-code: 'x86_64'",""):
            with self.subTest(wrong=wrong),self.assertRaises(ValueError):gate.validate_native_abi(wrong)
    def test_packaged_components_and_resource_manifest(self):
        prefix="assets/defaults/"
        native={"lib/arm64-v8a/"+n:b"synthetic-placeholder-not-ELF" for n in gate.REQUIRED_NATIVE_COMPONENTS}
        copyfiles={n:b"unit-test-only" for n in gate.REQUIRED_COPY_FILES}
        dirs={"config","script","expansions","config/languages/Thai"}
        rows=sorted(dirs|set(copyfiles))
        entries={**native,**{prefix+n:v for n,v in copyfiles.items()},
                 "assets/index.txt":("\n".join(sorted(dirs))+"\n").encode(),
                 "assets/filelist.txt":("\n".join(rows)+"\n").encode(),
                 "assets/update/config/strings.conf":b"unit-test-only",
                 "assets/update/config/languages/Thai/strings.conf":b"unit-test-only"}
        def validate(e):
            f=io.BytesIO()
            with zipfile.ZipFile(f,"w") as z:
                for n,v in e.items():z.writestr(n,v)
            with zipfile.ZipFile(f) as z:
                gate.validate_native_components(z)
                gate.validate_resource_manifest(z)
        validate(entries)
        for name in list(native)+[prefix+"script/utility.lua","assets/filelist.txt","assets/update/config/languages/Thai/strings.conf"]:
            with self.subTest(missing=name),self.assertRaises(ValueError):
                v=dict(entries);del v[name];validate(v)
        for name,data in (("lib/arm64-v8a/libocgcore.so",b""),
                          (prefix+"config/system.conf",b""),
                          ("lib/x86_64/libocgcore.so",b"unit-test-only"),
                          (prefix+"script/undeclared.lua",b"unit-test-only"),
                          ("assets/filelist.txt",entries["assets/filelist.txt"]+b"script/utility.lua\n"),
                          ("assets/index.txt",entries["assets/index.txt"]+b"script\n"),
                          ("assets/update/config/languages/Thai/strings.conf",b"different")):
            with self.subTest(modified=name),self.assertRaises(ValueError):
                v=dict(entries);v[name]=data;validate(v)
    def test_locale_exact_rows(self):
        db=sqlite3.connect(":memory:")
        try:
            db.execute("create table texts (id integer,name text,desc text,"+",".join("str%d text"%i for i in range(1,17))+")")
            db.executemany("insert into texts(id,name,desc,str16) values (?,?,?,?)",((i,"QA Name "+str(i),"ข้อความทดสอบ","QA") for i in range(1,25218)))
            db.commit();normal=db.serialize()
            def check_pair(a,b):
                f=io.BytesIO()
                with zipfile.ZipFile(f,"w") as z:
                    for variant,data in (("defaults",a),("update",b)):
                        if data is not None:z.writestr(f"assets/{variant}/config/languages/Thai/cardsTH.cdb",data)
                with zipfile.ZipFile(f) as z:gate.validate_locale_variants(z)
            check_pair(normal,normal)
            for sql in ("update texts set str16='BAD' where id=1","update texts set name='' where id=1",
                        "update texts set id=2 where id=1","delete from texts where id=1"):
                with self.subTest(sql=sql):
                    db.deserialize(normal);db.execute(sql);db.commit()
                    with self.assertRaises(ValueError):check_pair(normal,db.serialize())
            with self.assertRaises(ValueError):check_pair(normal,None)
        finally:db.close()

if __name__=="__main__":unittest.main()
