#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare synthetic original UI fixture from independently verified strip-only code base."""
import argparse,hashlib,json,pathlib,zipfile
from android_windbot_modern_qa import prepare, STRIPPED_OPENAL
P=pathlib.Path
BEFORE={
 "libEDOProClient.so":"9b76be07f766ae37f89ce787edf56c4ea8f6555c22cd2be20e44dc1c42e1e13c",
 "libassetcopier.so":"b528231e4ae48c663a108c0b3927a34dcead426a66c9047c196e4df483b14ed4",
 "libdmgx_ffa.so":"c2fa1b0a3547993e55c6afa976bc134ecf3198ae57b871103c5bd1d42c8187da",
 "libdmgx_wb_bridge.so":"4fc1e41735b7aa079d4f7c711a4d762bbd65ba9653beef1e5d9ed94dcb07c3fd",
 "libe_sqlite3.so":"a578840c80adc0f319f05bef43f798ebe0b38bcb3e9526f925f700e16f5b1d9b",
 "libocgcore.so":"f9c6531967a207332e976954dafb582731c4c9e77d9a9df974f12402a9d63060",
 "libopenal.so":"43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8",
 "libwindbotaot.so":"46a7e4da2916fa42959cf76bcab11b019d6c889f1664a270724aeee9129140f5"
}
AFTER={
 "libEDOProClient.so":"4927b93a904350c867b31b231f1a9ac1369ffeb0337d0b9aca2e96fccbe9391d",
 "libassetcopier.so":"284de2ecb3dc352705310d530a25748ffb5be58605ec703e4338f944694d6e8a",
 "libdmgx_ffa.so":"29a66047980d71086a0fcf12f7b017cf984f2c7bfcf54823afe55fa9ebd68e88",
 "libdmgx_wb_bridge.so":"1048896d513a2c07d3c22d078e95f2d484f85a6449633dcaf5839c0b4c865583",
 "libe_sqlite3.so":BEFORE["libe_sqlite3.so"],
 "libocgcore.so":"e8b82f6de55c5d746b8284eb7b913dfc06ccf2ebd8cb2052683c30b50787988d",
 "libopenal.so":STRIPPED_OPENAL,
 "libwindbotaot.so":BEFORE["libwindbotaot.so"]
}
def sha(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("original",type=P);p.add_argument("stripped",type=P);p.add_argument("report",type=P)
p.add_argument("out",type=P);p.add_argument("native_dir",type=P)
a=p.parse_args();r=json.loads(a.report.read_text())
assert r["status"]=="UNSIGNED_INTERNAL_STRIP_QA_ONLY"
assert r["base_sha256"]==sha(a.original.read_bytes()) and r["candidate_sha256"]==sha(a.stripped.read_bytes())
assert {k:v["before_sha"] for k,v in r["libraries"].items()}==BEFORE
assert {k:v["after_sha"] for k,v in r["libraries"].items()}==AFTER
assert all(set(v["load_bytes_changed_only_section_metadata"]) <= (set(range(40,48))|set(range(58,64))) for v in r["libraries"].values())
a.native_dir.mkdir(parents=True,exist_ok=False)
with zipfile.ZipFile(a.stripped) as z:
    assert z.testzip() is None
    for lib,digest in AFTER.items():
        b=z.read("lib/arm64-v8a/"+lib);assert sha(b)==digest
        (a.native_dir/lib).write_bytes(b)
prepare(a.stripped,a.out,a.native_dir,expected_openal=STRIPPED_OPENAL)
print("PASS independently checked original and strip-only native identities; actual Android runtime still required")
