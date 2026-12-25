#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Narrow V27 replay codec fix, pinned original EDOPro source only."""
import argparse,hashlib,subprocess
from pathlib import Path
PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
BASE="006413b8a7b2ce5d614a24b9e5d60134250b995c6313389e86da4d8d910e16fd"
FIXED="a21e4e4a8ef2b9fa7978a7437ddb6d9f1c39a39afbaf17b470cb350016053699"
OLD=b"\tif(length) {\n\t\tdata.resize(length);\n\t\tmemcpy(data.data(), &replay_data[data_position], length);\n\t\tdata_position += length;\n\t}"
NEW=b"\tdata.resize(length);\n\tif(length) {\n\t\tmemcpy(data.data(), &replay_data[data_position], length);\n\t\tdata_position += length;\n\t}"
def patch_file(path):
    raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest()
    if h==FIXED:print("Replay pinned zero-length fix already applied",h);return
    if h!=BASE or raw.count(OLD)!=1:raise ValueError("Unexpected original replay.cpp SHA or anchor; refusing patch")
    # The reused vector was not cleared for zero-length packets (e.g. MSG_SUMMONED).
    # Move resize ahead of length check; all non-empty reads unchanged.
    updated=raw.replace(OLD,NEW,1)
    if hashlib.sha256(updated).hexdigest()!=FIXED:raise ValueError("Unexpected patched SHA")
    path.write_bytes(updated);print("Replay pinned zero-length payload fix",FIXED)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("checkout",nargs="?",type=Path);p.add_argument("--test-copy",type=Path)
    a=p.parse_args()
    if (a.checkout is None)==(a.test_copy is None):p.error("Specify exactly one pinned checkout or test copy")
    if a.test_copy is not None:patch_file(a.test_copy);return
    root=a.checkout.resolve()
    if (root/"deps/edopro/gframe/replay.cpp").is_file():root=root/"deps/edopro"
    actual=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()
    if actual!=PIN:raise ValueError("Original EDOPro pin mismatch")
    patch_file(root/"gframe/replay.cpp")
if __name__=="__main__":main()
