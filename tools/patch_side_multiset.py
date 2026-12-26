#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Require exact old/new side-deck card multisets in pinned original DeckManager."""
import argparse
import hashlib
import subprocess
from pathlib import Path

PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
BASE="80034e77b93ece12eeb59ae638abe39108e367c3162206c0fe81f2b64e0a308c"
FIXED="bcd127e0a12501bd20ab2c4f268bdc9f57d7b685b0ce55244b9b4f26e3137b6b"
EXTRACT_BASE="85af20d0da61fa4261c289acfda9dbc8936547877820f59db987feb4198f85a3"
EXTRACT_FIXED="00b8394f118e9e3965f02eda08d06c32026d0dc40aa12ba13471e86793481721"
OLD=b"if(!std::equal(pcount.begin(), pcount.end(), ncount.begin()))"
NEW=b"if(pcount != ncount)"

def patch_file(path,base,fixed):
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest==fixed:
        print("Side deck exact multiset fix already applied",fixed)
        return
    if digest!=base or raw.count(OLD)!=1:
        raise ValueError("Unexpected original DeckManager SHA or anchor; refusing patch")
    patched=raw.replace(OLD,NEW,1)
    if hashlib.sha256(patched).hexdigest()!=fixed:
        raise ValueError("Unexpected patched SHA")
    path.write_bytes(patched)
    print("Side deck exact multiset fix",fixed)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout",nargs="?",type=Path)
    parser.add_argument("--test-copy",type=Path,help="exact extracted host test methods only")
    args=parser.parse_args()
    if (args.checkout is None)==(args.test_copy is None):
        parser.error("Specify exactly one pinned checkout or test copy")
    if args.test_copy:
        patch_file(args.test_copy,EXTRACT_BASE,EXTRACT_FIXED)
        return
    root=args.checkout.resolve()
    if (root/"deps/edopro/gframe/deck_manager.cpp").is_file():
        root=root/"deps/edopro"
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise ValueError("Original EDOPro pin mismatch")
    patch_file(root/"gframe/deck_manager.cpp",BASE,FIXED)

if __name__=="__main__":
    main()

