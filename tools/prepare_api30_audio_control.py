#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Synthetic control only: change original sound_backend to NONE, keep native bytes and every other entry identical."""
import argparse,hashlib,re,zipfile
from copy import copy
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("base",type=Path);p.add_argument("out",type=Path)
a=p.parse_args(); assert a.base!=a.out and not a.out.exists()
key="assets/defaults/config/system.conf"
with zipfile.ZipFile(a.base) as z,zipfile.ZipFile(a.out,"w") as o:
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
    assert key in z.namelist()
    assert not any("ffa-private/" in n or n.lower().endswith((".mp3",".wav",".ogg",".flac")) for n in z.namelist())
    for info in z.infolist():
        data=z.read(info.filename)
        if info.filename==key:
            lines=data.decode().splitlines()
            # Preserve all config settings except the original supported enum.
            lines=[line for line in lines if not re.match(r"^\s*sound_backend\s*=",line,re.I)]
            data=("\n".join(lines)+"\nsound_backend = NONE\n").encode()
        o.writestr(copy(info),data)
with zipfile.ZipFile(a.base) as z,zipfile.ZipFile(a.out) as o:
    assert o.testzip() is None and o.namelist()==z.namelist()
    changed=[n for n in z.namelist() if z.read(n)!=o.read(n)]
    assert changed==[key]
    assert o.read(key).decode().count("sound_backend = NONE")==1
    print("PASS one synthetic config entry changed, exact native bytes unchanged",hashlib.sha256(o.read(key)).hexdigest())
