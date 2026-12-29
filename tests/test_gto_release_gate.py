#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Unit regression for acceptance logic; never creates a real release ledger or APK."""
import copy,io,pathlib,sqlite3,struct,sys,unittest,zipfile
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
    def test_package_display(self):
        package="package: name='io.github.ogc52hz.dmgxduel' versionCode='27'"
        label="application-label:'GTO DUEL V27'"
        gate.validate_package_display(package+"\n"+label+"\napplication-label-th:'GTO DUEL V27'")
        for bad in (
            package+"\napplication-label:'DMGX DUEL V27'",
            package+"\napplication-label:'GTO DUEL'",
            package+"\napplication-label:'GTO DUEL V270'",
            package+"\napplication-label:'GTO DUEL V27' extra",
            package+"\napplication-label-th:'GTO DUEL V27'",
            package.replace("dmgxduel'","dmgxduel.other'")+"\n"+label,
            package+"\n"+package+"\n"+label,
            package+"\n"+label+"\napplication-label:'Other'",
            "unrelated "+package+"\n"+label,
            package+"\nunrelated "+label,
        ):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                gate.validate_package_display(bad)
    def test_arm64_only(self):
        gate.validate_native_abi("native-code: 'arm64-v8a' ")
        for wrong in ("native-code: 'arm64-v8a' 'x86_64'","native-code: 'x86_64'",""):
            with self.subTest(wrong=wrong),self.assertRaises(ValueError):gate.validate_native_abi(wrong)
    @staticmethod
    def synthetic_elf():
        # Artificial header-only structure; not valid executable code or a real release library.
        b=bytearray(256)
        b[:7]=b"\x7fELF\x02\x01\x01"
        struct.pack_into("<HHI",b,16,3,183,1)
        struct.pack_into("<Q",b,32,64)
        struct.pack_into("<HHH",b,52,64,56,2)
        struct.pack_into("<IIQQQQQQ",b,64,1,5,0,0,0,len(b),len(b),16384)
        struct.pack_into("<IIQQQQQQ",b,120,0x6474e552,4,0,0,0,0,16384,1)
        return bytes(b)
    def test_native_elf_false_passes(self):
        valid=self.synthetic_elf()
        gate.validate_elf64_arm64(valid,"synthetic-header")
        with self.assertRaises(ValueError):gate.validate_elf64_arm64(b"not an ELF","unit")
        for label,offset,fmt,value in (
            ("class32",4,"<B",1),("big endian",5,"<B",2),("wrong machine",18,"<H",62),
            ("not dynamic",16,"<H",2),("header overflow",32,"<Q",900),("program entry size",54,"<H",48),
            ("bad alignment",112,"<Q",4096),("non-power-of-two alignment",112,"<Q",24576),
            ("noncongruent",80,"<Q",1),("filesz overflow",96,"<Q",500),
            ("non-executable",68,"<I",4),("RELRO end",160,"<Q",16383)):
            with self.subTest(label=label),self.assertRaises(ValueError):
                b=bytearray(valid);struct.pack_into(fmt,b,offset,value)
                gate.validate_elf64_arm64(bytes(b),"unit")
    def test_packaged_components_and_resource_manifest(self):
        prefix="assets/defaults/"
        native={"lib/arm64-v8a/"+n:self.synthetic_elf() for n in gate.REQUIRED_NATIVE_COMPONENTS}
        copyfiles={n:b"unit-test-only" for n in gate.REQUIRED_COPY_FILES}
        dirs={"config","script","expansions","config/languages","config/languages/Thai"}
        update_dirs=dirs-{"script","expansions"}
        update_files={n:copyfiles[n] for n in ("config/strings.conf","config/languages/Thai/strings.conf","config/languages/Thai/cardsTH.cdb")}
        rows=sorted(dirs|set(copyfiles))
        entries={**native,**{prefix+n:v for n,v in copyfiles.items()},
                 "assets/index.txt":("\n".join(sorted(dirs))+"\n").encode(),
                 "assets/filelist.txt":("\n".join(rows)+"\n").encode(),
                 "assets/indexu.txt":("\n".join(sorted(update_dirs))+"\n").encode(),
                 "assets/filelistu.txt":("\n".join(sorted(update_dirs|set(update_files)))+"\n").encode(),
                 **{"assets/update/"+n:v for n,v in update_files.items()}}
        def validate(e):
            f=io.BytesIO()
            with zipfile.ZipFile(f,"w") as z:
                for n,v in e.items():z.writestr(n,v)
            with zipfile.ZipFile(f) as z:
                gate.validate_native_components(z)
                gate.validate_resource_manifest(z)
        validate(entries)
        for name in list(native)+[prefix+"script/utility.lua","assets/filelist.txt","assets/update/config/languages/Thai/strings.conf","assets/indexu.txt","assets/filelistu.txt","assets/update/config/languages/Thai/cardsTH.cdb"]:
            with self.subTest(missing=name),self.assertRaises(ValueError):
                v=dict(entries);del v[name];validate(v)
        for name,data in (("lib/arm64-v8a/libocgcore.so",b""),
                          (prefix+"config/system.conf",b""),
                          ("lib/x86_64/libocgcore.so",b"unit-test-only"),
                          (prefix+"script/undeclared.lua",b"unit-test-only"),
                          ("assets/filelist.txt",entries["assets/filelist.txt"]+b"script/utility.lua\n"),
                          ("assets/index.txt",entries["assets/index.txt"]+b"script\n"),
                          ("assets/update/config/languages/Thai/strings.conf",b"different"),
                          ("assets/update/config/extra.txt",b"undeclared"),
                          ("assets/filelistu.txt",entries["assets/filelistu.txt"]+b"config/strings.conf\n"),
                          ("assets/indexu.txt",entries["assets/indexu.txt"].replace(b"config/languages\n",b"")),
                          ("assets/index.txt",entries["assets/index.txt"].replace(b"config/languages\n",b"")),
                          ("lib/arm64-v8a/extra.so",b"invalid ELF")):
            with self.subTest(modified=name),self.assertRaises(ValueError):
                v=dict(entries);v[name]=data;validate(v)
    def test_manifest_paths(self):
        gate.validate_relative_path("config/languages/Thai/strings.conf")
        for name in ("","/config","config//strings.conf","config/./strings.conf","config/../strings.conf","config\\strings.conf"):
            with self.subTest(name=name),self.assertRaises(ValueError):
                gate.validate_relative_path(name)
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
