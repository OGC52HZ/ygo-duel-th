#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local Android compatibility diagnosis for a known reported AArch64 SIMD conversion word.
Inventory executable segments only; no external target, no binary changes, no addresses published.
"""
import argparse,collections,pathlib,struct,subprocess
a=argparse.ArgumentParser();a.add_argument("libs",type=pathlib.Path);a.add_argument("--addr2line",required=True);x=a.parse_args()
word=b"\x01\xb8\xa1\x5e" # fcvtzs s1,s0, observed Android 11 translator undefined instruction
for p in sorted(x.libs.glob("*.so")):
 b=p.read_bytes()
 if len(b)<64 or b[:6]!=b"\x7fELF\x02\x01" or struct.unpack_from("<H",b,18)[0]!=183:raise SystemExit("Unexpected non-AArch64 library")
 phoff=struct.unpack_from("<Q",b,32)[0];ents,num=struct.unpack_from("<HH",b,54)
 if ents<56 or phoff+ents*num>len(b):raise SystemExit("Invalid program headers")
 matches=[]
 for i in range(num):
  kind,flags,off,vaddr,_,filesz,memsz,align=struct.unpack_from("<IIQQQQQQ",b,phoff+i*ents)
  if kind!=1 or not flags&1:continue
  if off+filesz>len(b):raise SystemExit("Invalid executable segment")
  start=off+((-vaddr)%4)
  matches += [vaddr+j-off for j in range(start,off+filesz-3,4) if b[j:j+4]==word]
 symbols=collections.Counter()
 if matches:
  r=subprocess.run([x.addr2line,"-f","-C","-e",str(p)],input="".join(hex(va)+"\n" for va in matches),capture_output=True,text=True,timeout=30)
  lines=r.stdout.splitlines()
  if r.returncode!=0 or len(lines)!=2*len(matches):symbols["unresolved"]=len(matches)
  else:symbols.update(lines[::2])
 print(p.name,"exact_instruction_count",len(matches),"function_counts",dict(symbols))
print("Static inventory only; association with the crashing PC is not proven.")
