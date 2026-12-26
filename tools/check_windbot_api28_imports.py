#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Static NDK API28 import audit of three experimental Bionic bridge libraries.
This is not Android installation, runtime or OS compatibility certification.
"""
import pathlib,re,subprocess,sys
def symbols(p,imports):
 out=subprocess.check_output(["readelf","--dyn-syms","--wide",str(p)],text=True)
 found=set()
 for line in out.splitlines():
  f=line.split()
  if len(f)<8 or not f[0].endswith(":"):continue
  # Required global imports only; weak unresolved symbols are ELF optional.
  if imports:
   if f[6]!="UND" or f[4]!="GLOBAL":continue
  elif f[6]=="UND" or f[4] not in ("GLOBAL","WEAK"):continue
  found.add(f[7].split("@")[0])
 return found
def main():
 libdir=pathlib.Path(sys.argv[1]);stub=pathlib.Path(sys.argv[2])
 problems=[]
 for name in ("libwindbotaot.so","libe_sqlite3.so","libdmgx_wb_bridge.so"):
  p=libdir/name
  d=subprocess.check_output(["readelf","-dW",str(p)],text=True)
  deps=re.findall(r"Shared library: \[([^]]+)\]",d)
  actual=symbols(p,True);available=set();missing_lib=[]
  for dep in deps:
   q=stub/dep
   if q.is_file():available|=symbols(q,False)
   elif (libdir/dep).is_file():available|=symbols(libdir/dep,False)
   else:missing_lib.append(dep)
  missing=sorted(actual-available)
  print(name,"DT_NEEDED",deps,"required_global_imports",len(actual),"missing_API28_NDK_stubs",missing_lib,"unresolved_names",missing)
  if missing_lib or missing:problems.append(name)
 if problems:
  print("LIMITATION static API28 import names not fully satisfied",problems)
 else:
  print("PASS static required global symbol NAMES available from NDK API28 dependency stubs (not symbol-version ABI, dlopen, Android startup or physical device proof)")
if __name__=="__main__":main()
