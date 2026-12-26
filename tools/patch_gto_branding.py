#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""User-visible GTO DUEL identity only; keep protocol version and package upgrade identity."""
from pathlib import Path
from xml.etree import ElementTree as ET
import argparse,re,json,hashlib
p=argparse.ArgumentParser();p.add_argument("android_root",type=Path);a=p.parse_args();root=a.android_root
changes={}
def stage(path,old,new):
    text=changes.get(path,path.read_text())
    if text.count(old)!=1:raise SystemExit("Unexpected pinned branding anchor: "+str(path.name))
    changes[path]=text.replace(old,new,1)
manifest=root/"src/main/AndroidManifest.xml"
config=root/"deps/edopro/gframe/config.h"
strings=root/"src/main/res/values/strings.xml"
stage(manifest,'android:label="${project}"','android:label="GTO DUEL"')
text=config.read_text()
pattern=r'^#define EDOPRO_VERSION_STRING L"Project Ignis: EDOPro \| ".*$'
matches=re.findall(pattern,text,re.M)
if len(matches)!=1:raise SystemExit("Unexpected original native title")
stage(config,matches[0],'#define EDOPRO_VERSION_STRING L"GTO DUEL | V27"')
stage(strings,"Project Ignis: EDOPro can","GTO DUEL can")
assert re.search(r'^#define CLIENT_VERSION .*$',text,re.M).group()==re.search(r'^#define CLIENT_VERSION .*$',changes[config],re.M).group()
for key in ("EDOPRO_VERSION_MAJOR","EDOPRO_VERSION_MINOR","EDOPRO_VERSION_PATCH"):
    pattern=r'^#define '+key+r' .*?$'
    assert re.search(pattern,text,re.M).group()==re.search(pattern,changes[config],re.M).group()
ET.fromstring(changes[manifest]);ET.fromstring(changes[strings])
report={}
for path,data in changes.items():
    report[str(path.relative_to(root))]={"before":hashlib.sha256(path.read_bytes()).hexdigest(),"after":hashlib.sha256(data.encode()).hexdigest()}
for path,data in changes.items():path.write_text(data)
print(json.dumps({"status":"GTO_BRANDING_STAGED_NOT_RUNTIME_VERIFIED","package_and_protocol_identity":"unchanged","files":report},indent=2))
