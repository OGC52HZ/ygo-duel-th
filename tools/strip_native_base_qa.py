#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Create an unsigned *internal QA* code-only APK with non-runtime debug sections removed.

Do not modify the source APK, game assets, or native loadable code/data. This is
a measured candidate, not Android runtime or release certification.
"""
import argparse, copy, hashlib, json, pathlib, re, struct, subprocess, tempfile, zipfile
P=pathlib.Path
NATIVE={"libEDOProClient.so","libassetcopier.so","libocgcore.so","libopenal.so","libdmgx_ffa.so","libwindbotaot.so","libe_sqlite3.so","libdmgx_wb_bridge.so"}
SIG=re.compile(r"^META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))$",re.I)
SECTION_METADATA=set(range(40,48))|set(range(58,64))
def sha(b):return hashlib.sha256(b).hexdigest()
def program_headers(b):
    assert b[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",b,18)[0]==183
    off=struct.unpack_from("<Q",b,32)[0];size,count=struct.unpack_from("<HH",b,54)
    assert size==56 and count>0 and off+size*count<=len(b)
    ph=[struct.unpack_from("<IIQQQQQQ",b,off+i*size) for i in range(count)]
    loads=[x for x in ph if x[0]==1]
    relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552]
    assert loads and all(x[-1]>=16384 for x in loads)
    assert relro and all(x%16384==0 for x in relro)
    return ph
def verify_unchanged_runtime(a,b):
    pa=program_headers(a);pb=program_headers(b)
    assert pa==pb,"Program headers changed"
    delta=[]
    for x in pa:
        if x[0]!=1:continue
        off=x[2];size=x[5]
        assert off+size<=len(a) and off+size<=len(b)
        aa=a[off:off+size];bb=b[off:off+size]
        if aa!=bb:
            delta.extend(off+i for i,(u,v) in enumerate(zip(aa,bb)) if u!=v)
    # ELF64 section table offset/size/count/index are non-runtime metadata.
    assert set(delta)<=SECTION_METADATA,("Loadable code/data changed",delta[:20])
    return sorted(set(delta))
def main():
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument("--base",type=P,required=True)
    q.add_argument("--out",type=P,required=True)
    q.add_argument("--report",type=P,required=True)
    q.add_argument("--llvm-strip",type=P,required=True)
    x=q.parse_args()
    assert x.base.resolve()!=x.out.resolve() and "NOT_FINAL" in x.out.name and not x.out.exists() and not x.report.exists()
    rows={}
    with zipfile.ZipFile(x.base) as zi:
        assert zi.testzip() is None and len(zi.namelist())==len(set(zi.namelist()))
        assert not any(n.startswith(("assets/defaults/","assets/update/")) and not n.endswith("/") for n in zi.namelist()),"Not a code-only base"
        names={P(n).name:n for n in zi.namelist() if n.startswith("lib/") and not n.endswith("/")}
        assert set(names)==NATIVE and all(v=="lib/arm64-v8a/"+k for k,v in names.items())
        with tempfile.TemporaryDirectory(dir=x.out.parent) as td:
            staged={}
            for lib,n in names.items():
                a=zi.read(n);p=P(td)/lib;p.write_bytes(a)
                subprocess.run([str(x.llvm_strip),"--strip-debug",str(p)],check=True)
                b=p.read_bytes()
                delta=verify_unchanged_runtime(a,b)
                assert len(b)<=len(a)
                rows[lib]={"before_size":len(a),"after_size":len(b),"before_sha":sha(a),"after_sha":sha(b),"load_bytes_changed_only_section_metadata":delta}
                staged[n]=b
            t=x.out.with_name(x.out.name+".building");assert not t.exists()
            try:
                with zipfile.ZipFile(t,"w") as zo:
                    for f in zi.infolist():
                        if SIG.match(f.filename):continue
                        zo.writestr(copy.copy(f),staged[f.filename] if f.filename in staged else zi.read(f.filename))
                with zipfile.ZipFile(t) as zo:
                    assert zo.testzip() is None
                    for f in zi.infolist():
                        if SIG.match(f.filename):continue
                        assert zo.read(f.filename)==(staged[f.filename] if f.filename in staged else zi.read(f.filename))
                        assert zo.getinfo(f.filename).compress_type==f.compress_type
                t.rename(x.out)
            finally:
                if t.exists():t.unlink()
    x.report.write_text(json.dumps({"status":"UNSIGNED_INTERNAL_STRIP_QA_ONLY","base_sha256":sha(x.base.read_bytes()),"candidate_sha256":sha(x.out.read_bytes()),"libraries":rows,"total_uncompressed_saved":sum(r["before_size"]-r["after_size"] for r in rows.values()),"runtime_verified":False},indent=2)+"\n")
    print("PASS structural strip-only candidate (unsigned, NOT final)",x.out.stat().st_size)
if __name__=="__main__":
    main()
