#!/usr/bin/env python3
"""Fail closed if any translated Android UI matrix evidence is missing."""
import pathlib,sys
api=sys.argv[1];p=pathlib.Path(sys.argv[2])
assert api in ("30","31","32","34","35","36")
b=(p/"boot.txt").read_text().splitlines()
assert len(b)>=5 and b[0].strip()==api and "arm64-v8a" in b[1].split(",") and b[2].strip()=="4096" and b[3].strip() and "NOT physical phone" in b[-1],b
s=(p/"runtime.txt").read_text()
for marker in (
    "PASS Android package installed, primaryCpuAbi=arm64-v8a",
    "PASS actual integrated original MainActivity AssetCopy",
    "PASS observed original native AI seat filled",
    "PASS exact visual masks 11-turn2-8000-one-bot-monster",
    "PASS exact visual masks 12-turn4-5500-two-bot-monsters",
    "PASS PRODUCTION-EQUIVALENT original native UI local bot duel",
):
    assert marker in s,("missing runtime evidence",api,marker)
for n in ("11-turn2-8000-one-bot-monster.png","12-turn4-5500-two-bot-monsters.png"):
    b=(p/n).read_bytes()
    assert b.startswith(b"\x89PNG\r\n\x1a\n") and len(b)>1024,(api,n,len(b))
print("PASS actual boot, installed arm64, runtime and screenshot evidence for API"+api)
