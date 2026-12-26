#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check the native public OCG C API against the exact pinned header, not a stub."""
import argparse,hashlib,pathlib,re,subprocess
p=argparse.ArgumentParser()
p.add_argument("header",type=pathlib.Path);p.add_argument("library",type=pathlib.Path)
p.add_argument("--nm",default="nm");p.add_argument("--consumer",type=pathlib.Path)
a=p.parse_args()
expected_digest="7201b3c36888df2820e44de9ad7006e4dd71a2f079b178ce1f37389bb75c3125"
assert hashlib.sha256(a.header.read_bytes()).hexdigest()==expected_digest,"Core header identity differs"
expected=set(re.findall(r"^OCGAPI\s+[\w*]+\s+(OCG_\w+)\(",a.header.read_text(),re.M))
assert len(expected)==13
def symbols(path,mode):
    lines=subprocess.check_output([a.nm,"-D",mode,str(path)],text=True).splitlines()
    return {line.split()[-1] for line in lines if line.split() and line.split()[-1].startswith("OCG_")}
actual=symbols(a.library,"--defined-only")
assert actual==expected,("API export mismatch",sorted(expected-actual),sorted(actual-expected))
if a.consumer: assert symbols(a.consumer,"--undefined-only")==expected
print("PASS original pinned OCG C ABI exports=13/13","and consumer imports=13/13" if a.consumer else "symbol inventory only, runtime not inferred")
