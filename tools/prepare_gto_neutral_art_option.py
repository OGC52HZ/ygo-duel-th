#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepare a separate GTO neutral art QA option, not a release or authorization to redistribute.
No source archive overwritten; exact original input identities and replacements are checked.
"""
import argparse,hashlib,json,pathlib,zipfile,io,re
from PIL import Image
p=argparse.ArgumentParser();p.add_argument("base",type=pathlib.Path);p.add_argument("delta",type=pathlib.Path);p.add_argument("art",type=pathlib.Path);p.add_argument("icon",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args()
def sha(x):return hashlib.sha256(x).hexdigest()
def fsha(x):return hashlib.file_digest(x.open("rb"),"sha256").hexdigest()
assert fsha(a.base)=="c8848bfd271d97659e50a02ea41b7c5e1cfa611cf63085daed2a953e2cbb1035"
assert fsha(a.delta)=="ed3a0581c8b9a59d335a2b9bde8718447cd85408626a9487452615c20bf889f1"
assert not a.out.exists();a.out.mkdir(parents=True)
fallback={k:(a.art/(k+"-unknown.jpg")).read_bytes() for k in ("classic","neon-tech","solar-metal")}
for b in fallback.values():
 with Image.open(io.BytesIO(b)) as im:assert im.size==(177,254) and im.mode=="RGB";im.verify()
icon=a.icon.read_bytes()
with Image.open(io.BytesIO(icon)) as im:assert im.size==(1024,1024) and im.mode=="RGBA";im.verify()
base_out=a.out/"GTO_NEUTRAL_BASE_QA_ONLY.zip";delta_out=a.out/"GTO_NEUTRAL_DELTA_QA_ONLY.zip"
changes={}
pat=re.compile(r"^assets/(?:defaults|update)/(?:textures|skin/[^/]+/textures)/(?:AppIcon\.png|unknown\.jpg)$",re.I)
with zipfile.ZipFile(a.base) as z,zipfile.ZipFile(base_out,"w") as o:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
 for n in z.namelist():
  if n.lower().endswith(("/unknown.jpg","/appicon.png")):
   assert pat.fullmatch(n)
   k="neon-tech" if "Neon Tech" in n else "solar-metal" if "Solar Metal" in n else "classic"
   changes[n]=icon if n.lower().endswith("appicon.png") else fallback[k]
 assert len(changes)==10 and all(z.read(n)!=b for n,b in changes.items())
 for info in z.infolist():o.writestr(info,changes.get(info.filename,z.read(info.filename)))
with zipfile.ZipFile(a.base) as src,zipfile.ZipFile(base_out) as out:
 assert out.testzip() is None and src.namelist()==out.namelist()
 assert {n for n in src.namelist() if src.read(n)!=out.read(n)}==set(changes)
with zipfile.ZipFile(a.delta) as z,zipfile.ZipFile(delta_out,"w") as o:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
 removed=[n for n in z.namelist() if n.startswith("pics/")]
 assert len(removed)==4225
 for info in z.infolist():
  if info.filename not in removed:o.writestr(info,z.read(info.filename))
with zipfile.ZipFile(a.delta) as src,zipfile.ZipFile(delta_out) as out:
 assert out.testzip() is None and set(out.namelist())==set(src.namelist())-set(removed)
 assert all(src.read(n)==out.read(n) for n in out.namelist())
report={"status":"OPTION_PREPARED_NOT_RELEASE_APPROVED","base_replaced_image_paths":len(changes),"delta_excluded_unverified_pics":len(removed),"base_sha256":fsha(base_out),"delta_sha256":fsha(delta_out),"other_entries_unchanged":True,"remaining_rights_review":"all other assets/text/data/dependencies; not cleared","not_final":"no signed APK, no device or actual fallback gameplay test"}
(a.out/"qa-option-report.json").write_text(json.dumps(report,sort_keys=True)+"\n");print(json.dumps(report,sort_keys=True))
