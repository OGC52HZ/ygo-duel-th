#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extract exactly the pinned original EDOPro YDK text parser for host testing."""
import argparse,hashlib,subprocess
from pathlib import Path

PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
SOURCE="gframe/deck_manager.cpp"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    actual=subprocess.check_output(["git","-C",str(a.client),"rev-parse","HEAD"],text=True).strip()
    if actual!=PIN:raise ValueError("Client pin mismatch")
    raw=subprocess.check_output(["git","-C",str(a.client),"show",f"{PIN}:{SOURCE}"])
    s=raw.decode("utf-8")
    start=s.index("static bool LoadCardList(")
    end=s.index("\nbool DeckManager::LoadDeckFromFile(",start)
    fn=s[start:end]
    if fn.count("static bool LoadCardList")!=1 or "std::stoul(str)" not in fn or "return true;" not in fn:raise ValueError("Unexpected pinned parser")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text("// Extracted exactly from pinned AGPL EDOPro source for host testing; original function unmodified.\n"+fn+"\n",encoding="utf-8")
    print("Client",actual,"deck_manager.cpp sha256",hashlib.sha256(raw).hexdigest(),"parser sha256",hashlib.sha256(fn.encode()).hexdigest())
if __name__=="__main__":main()
