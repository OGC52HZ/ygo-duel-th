#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Private QA only: complete system ID fallback using supplied source and preserve format tokens."""
import argparse,collections,hashlib,json,pathlib,re,zipfile
from copy import copy
P=pathlib.Path
def sha(b):return hashlib.sha256(b).hexdigest()
FMT=re.compile(r'(?<!\{)\{[^{}]*\}(?!\})|%(?:\d+\$)?[-+#0 .\d*]*[hlLjzt]*[diuoxXfFeEgGaAcspn%]')
def parse(data):
    d={};duplicates=[];bad=[]
    for line in data.decode("utf-8-sig").splitlines():
        s=line.strip()
        if not s.startswith("!"):continue
        a=s.split(None,2)
        if len(a)<3:bad.append(s);continue
        key=tuple(a[:2])
        if key in d:duplicates.append(key)
        d[key]=a[2]
    return d,duplicates,bad
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--base",type=P,required=True);p.add_argument("--out",type=P,required=True);p.add_argument("--report",type=P,required=True)
    a=p.parse_args()
    assert "QA_ONLY" in a.out.name and not a.out.exists()
    assert sha(a.base.read_bytes())=="21df3df8ab54e90d54ef17b2a1892c7b4f9855d7658724e082ae56dcd4bf1d6a"
    with zipfile.ZipFile(a.base) as zi:
        assert zi.testzip() is None
        en_path="assets/defaults/config/strings.conf"
        keys=["assets/"+v+"/config/languages/Thai/strings.conf" for v in ("defaults","update")]
        en,dups,bad=parse(zi.read(en_path));raw=zi.read(keys[0]);tha,td,tb=parse(raw)
        assert raw==zi.read(keys[1]) and not td and not tb
        missing={k for k in en.keys()-tha.keys() if k[0]=="!system"}
        assert len(missing)==36
        assert len([k for k in en if k[0]=="!system"])==834
        assert len([k for k in tha if k[0]=="!system"])==798
        mismatch={k for k in en.keys()&tha.keys() if FMT.findall(en[k])!=FMT.findall(tha[k])}
        assert mismatch=={("!system","204")}
        # Generic interface labels authored locally; names, technical identifiers,
        # counter, victory and English archetype fallback remain unchanged.
        insert={
         ("!system","204"):'นำเคาน์เตอร์ออก %d อัน ("%ls")',
         ("!system","1073"):"เอ็กซีส (Xyz)",
         ("!system","1200"):"เล่นผ่าน LAN / AI",
         ("!system","1381"):"จำนวนเกมต่อแมตช์",
         ("!system","1912"):"เลเจนด์ (Legend)",
         ("!system","2065"):"คลาสสิก (EDOPro)",
        }
        terminology_occurrences=0
        for k,v in tha.items():
            corrected=insert.get(k,v)
            if "เอฟเฟกต์" in corrected:
                terminology_occurrences+=corrected.count("เอฟเฟกต์")
                insert[k]=corrected.replace("เอฟเฟกต์","เอฟเฟ็ค")
        assert terminology_occurrences==104
        lines=raw.decode("utf-8-sig").splitlines()
        for (kind,i),v in insert.items():
            pat=re.compile(r"^\s*"+re.escape(kind)+r"\s+"+re.escape(i)+r"\s+")
            assert sum(bool(pat.match(x)) for x in lines)==1
            lines=[kind+" "+i+" "+v if pat.match(x) else x for x in lines]
        lines+=["","## GTO private QA: explicit original identifiers from supplied default strings"]
        lines+=[" ".join(k)+" "+en[k] for k in sorted(missing,key=lambda k:int(k[1]))]
        new=("\n".join(lines)+"\n").encode("utf8")
        after,ad,ab=parse(new)
        assert not ad and not ab and set(after)==set(tha)|missing
        assert all(after[k]==insert.get(k,tha[k]) for k in tha)
        assert all(after[k]==en[k] for k in missing)
        assert not any(FMT.findall(en[k])!=FMT.findall(after[k]) for k in en.keys()&after.keys())
        assert {k for k in en.keys()-after.keys()}=={k for k in en if k[0]=="!setname"}
        with zipfile.ZipFile(a.out,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zo:
            for m in zi.infolist():zo.writestr(copy(m),new if m.filename in keys else zi.read(m))
        with zipfile.ZipFile(a.out) as zo:
            assert zo.testzip() is None and zo.namelist()==zi.namelist()
            assert all(zo.read(n)==zi.read(n) for n in zi.namelist() if n not in keys)
            assert all(zo.read(k)==new for k in keys)
    report={"qa_only":True,"system_before":798,"system_after":834,"explicit_original_fallback_added":36,"modified_thai_labels":len(insert),"terminology_occurrences":terminology_occurrences,
      "placeholder_mismatches_before":len(mismatch),"placeholder_mismatches_after":0,"english_archetype_fallback_preserved":760,
      "counter_keys":sum(k[0]=="!counter" for k in after),"victory_keys":sum(k[0]=="!victory" for k in after),
      "new_locale_sha256":sha(new),"output_sha256":sha(a.out.read_bytes()),"not_runtime_proof":True}
    a.report.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
