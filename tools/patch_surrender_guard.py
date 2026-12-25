#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned original EDOPro room participant surrender membership guard."""
import argparse,hashlib,subprocess
from pathlib import Path
PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
BASE="d5aa29b0a4b9afcb20354f5a3632f28924f1a1d137627f91fd7119ebae29e068"
FIXED="e3ab852a5e19bf3c5ec440167509942a4f39a32e7a9acc1a5e460771a809292f"
OLD=b"\t/*if((players.home.size() + players.opposing.size()) != 2 || (players.home.front() != dp && players.opposing.front() != dp) || !pduel)\n\t\treturn;*/"
NEW=b"\t// Only participants actually seated in this duel may surrender.\n\tif(!dp || dp->game != this || dp->type >= (players.home_size + players.opposing_size)\n\t   || GetAtPos(dp->type).player != dp)\n\t\treturn;"
def patch(path):
 data=path.read_bytes();h=hashlib.sha256(data).hexdigest()
 if h==FIXED:print("Pinned surrender membership guard already applied",h);return
 if h!=BASE or data.count(OLD)!=1:raise ValueError("Unexpected pinned source hash or anchor")
 data=data.replace(OLD,NEW,1)
 if hashlib.sha256(data).hexdigest()!=FIXED:raise ValueError("Unexpected patched source hash")
 path.write_bytes(data);print("Pinned surrender membership guard",FIXED)
def main():
 p=argparse.ArgumentParser();p.add_argument("checkout",nargs="?",type=Path);p.add_argument("--test-copy",type=Path);a=p.parse_args()
 if (a.checkout is None)==(a.test_copy is None):p.error("Specify exactly one checkout or test-copy")
 if a.test_copy:patch(a.test_copy);return
 root=a.checkout.resolve()
 if (root/"deps/edopro/gframe/generic_duel.cpp").is_file():root=root/"deps/edopro"
 if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:raise ValueError("Original EDOPro pin mismatch")
 patch(root/"gframe/generic_duel.cpp")
if __name__=="__main__":main()
