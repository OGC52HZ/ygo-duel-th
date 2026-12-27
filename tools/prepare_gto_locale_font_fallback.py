#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private fresh-install QA asset option; exact OFL font fallback and full cmap audit.
No game text/font binaries/asset archive published; does not alter installed user config.
"""
import argparse, collections, hashlib, io, json, pathlib, re, sqlite3, zipfile
from copy import copy
from fontTools.ttLib import TTFont
P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
def cmap(b):return set(TTFont(io.BytesIO(b)).getBestCmap())
def main():
    p=argparse.ArgumentParser()
    for k in ("base","locale","math-font","math-license","out","report"):p.add_argument("--"+k,type=P,required=True)
    a=p.parse_args()
    assert "QA_ONLY" in a.out.name and not a.out.exists()
    assert sha(a.base.read_bytes())=="60aa75a294294810c2e040792bf05ef12b25f9eddbda1c602a1d1003efc60153"
    assert sha(a.locale.read_bytes())=="d6bd699c97f1d0ffe1492c2147d2652e3c68621ccfddb0f2451abc213efadfca"
    math=a.math_font.read_bytes();license=a.math_license.read_bytes()
    assert sha(math)=="8242bd1e55368b27e32455260754cf9aa58f3ad7ea80664b66c21f1b09910d6c"
    assert sha(license)=="075f91382875da1c4b491f1facf2586f55448705133264d98ce15cab6211b125"
    with zipfile.ZipFile(a.base) as zi:
        assert zi.testzip() is None
        prim=zi.read("assets/defaults/fonts/DMGX-Thai-Latin.ttf")
        jp=zi.read("assets/defaults/fonts/NotoSansJP-Regular.otf")
        jp_notice=zi.read("assets/defaults/fonts/NotoSansJP-Regular-OFL.txt")
        assert sha(prim)=="b69953e421b7e20ac633214ea248c80f154e7f575beb97886ea00f419e69c939"
        assert sha(jp)=="645cf03578458c478709fb140ddb5cf0887f33faae28c7df12f029693b54bae1"
        assert sha(jp_notice)=="bf606b68f3e5427a7fb07be4c358ea689b4d53dc733dd5a6d1d6a17dc8e7015d"
        c1,c2,c3=map(cmap,(prim,jp,math))
        assert 0x2217 not in c1|c2 and 0x2217 in c3
        with sqlite3.connect(f"file:{a.locale.resolve()}?mode=ro",uri=True) as db:
            assert db.execute("pragma integrity_check").fetchone()==("ok",)
            rows=list(db.execute("select * from texts order by id"))
        assert len(rows)==25217
        menu=zi.read("assets/defaults/config/languages/Thai/strings.conf").decode("utf8")
        assert menu==zi.read("assets/update/config/languages/Thai/strings.conf").decode("utf8")
        metrics={}
        for kind,vals in (("names",[r[1] for r in rows]),("effect_and_prompt",[v for r in rows for v in r[2:] if v]),("menu",menu.splitlines())):
            missing1=collections.Counter();missing2=collections.Counter();missing3=collections.Counter();affected=0;count=0
            for v in vals:
                count+=1
                points=[ord(ch) for ch in v if not ch.isspace() and ord(ch) not in c1]
                if points:affected+=1;missing1.update(points)
                missing2.update(cp for cp in points if cp not in c2)
                missing3.update(cp for cp in points if cp not in c2 and cp not in c3)
            assert not missing3,(kind,missing3)
            metrics[kind]={"fields":count,"fields_requiring_fallback":affected,
                "primary_distinct_missing":len(missing1),"primary_missing_occurrences":sum(missing1.values()),
                "primary_plus_jp_missing":{f"U+{cp:04X}":n for cp,n in missing2.items()},
                "all_fonts_missing":len(missing3)}
        changes={}
        key="assets/defaults/config/system.conf";conf=zi.read(key)
        assert not re.search(rb"(?m)^fallbackFonts\s*=",conf)
        assert conf.count(b"textfont = fonts/DMGX-Thai-Latin.ttf 12")==1
        changes[key]=conf.rstrip(b"\r\n")+b'\nfallbackFonts = "fonts/NotoSansJP-Regular.otf 12" "fonts/NotoSansMath-Regular.ttf 12" "bundled 12"\n'
        add={}
        for variant in ("defaults","update"):
            prefix=f"assets/{variant}/"
            add[prefix+"fonts/NotoSansMath-Regular.ttf"]=math
            add[prefix+"fonts/NotoSansMath-Regular-OFL.txt"]=license
            if variant=="update":
                add[prefix+"fonts/NotoSansJP-Regular.otf"]=jp
                add[prefix+"fonts/NotoSansJP-Regular-OFL.txt"]=jp_notice
            notice=prefix+"DMGX_ASSET_NOTICES.txt"
            changes[notice]=zi.read(notice)+b"\nGTO PRIVATE QA: fresh defaults include exact OFL Noto Sans JP and Noto Sans Math font fallback; associated OFL notices accompany both. NotoSansMath-Regular.ttf is unmodified from the same pinned Debian fonts-noto-core_20201225-2_all.deb. Existing installed configs are not overwritten.\n"
            filelist="assets/filelist.txt" if variant=="defaults" else "assets/filelistu.txt"
            paths=zi.read(filelist).decode().splitlines()
            for n in add:
                if n.startswith(prefix):paths.append(n[len(prefix):])
            assert len(paths)==len(set(paths))
            changes[filelist]=("\n".join(sorted(paths))+"\n").encode()
        assert not set(add)&set(zi.namelist())
        with zipfile.ZipFile(a.out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zo:
            for m in zi.infolist():zo.writestr(copy(m),changes.get(m.filename,zi.read(m.filename)))
            for n,b in sorted(add.items()):zo.writestr(zipfile.ZipInfo(n,date_time=(2026,12,27,0,0,0)),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        with zipfile.ZipFile(a.out) as zo:
            assert zo.testzip() is None and set(zo.namelist())==set(zi.namelist())|set(add)
            assert all(zo.read(n)==changes.get(n,zi.read(n)) for n in zi.namelist())
            assert all(zo.read(n)==b for n,b in add.items())
            for variant,ix,fl in (("defaults","index.txt","filelist.txt"),("update","indexu.txt","filelistu.txt")):
                prefix=f"assets/{variant}/";dirs=set(zo.read("assets/"+ix).decode().splitlines())
                files=set(zo.read("assets/"+fl).decode().splitlines())-dirs
                actual={n[len(prefix):] for n in zo.namelist() if n.startswith(prefix) and not n.endswith("/")}
                assert actual==files,(variant,len(actual),len(files))
    report={"qa_only":True,"fresh_install_default_only":True,"input_sha256":sha(a.base.read_bytes()),"output_sha256":sha(a.out.read_bytes()),
        "metrics":metrics,"added_files":len(add),"modified_files":len(changes),"unchanged_input_files":len(zi.namelist())-len(changes),
        "math_source_sha256":sha(math),"math_license_sha256":sha(license),"not_runtime_proof":True}
    a.report.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
