#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Install the original GTO launcher candidate using exact generated PNG layers.
No original EDOPro icon survives; package/manifest resource references are preserved."""
import argparse,base64,hashlib,json,pathlib,zlib,struct
import patch_dmgx_icon as common
P=pathlib.Path
root=P(__file__).resolve().parents[1]/"branding/gto-v27/android"
records={}
for density,w in common.DENSITIES.items():
    rows=json.loads((root/(density+".json")).read_text())
    if set(rows)!={"legacy","round","background","foreground"}:raise ValueError("unexpected layer set")
    for mode,r in rows.items():
        expected=w*9//4 if mode in ("background","foreground") else w
        if r["size"]!=expected:raise ValueError("bad manifest dimensions")
        b=base64.b64decode(r["png_base64"],validate=True)
        if hashlib.sha256(b).hexdigest()!=r["sha256"] or common.dims(b)!=(expected,expected):raise ValueError("layer identity mismatch")
        pos=8;ended=False
        while pos+12<=len(b):
            n=struct.unpack(">I",b[pos:pos+4])[0];tag=b[pos+4:pos+8];end=pos+8+n
            if end+4>len(b) or (zlib.crc32(b[pos+4:end])&0xffffffff)!=struct.unpack(">I",b[end:end+4])[0]:raise ValueError("invalid PNG CRC")
            pos=end+4
            if tag==b"IEND":ended=True;break
        if not ended or pos!=len(b):raise ValueError("invalid PNG end")
        records[(expected,mode)]=b
def png(w,h,mode):
    if w!=h or (w,mode) not in records:raise ValueError("unapproved GTO launcher geometry")
    return records[(w,mode)]
common.png=png
common.AUTHORED_NOTICE="""Original GTO DUEL geometric crest and launcher, independently generated from the new GTO artwork; no EDOPro or Konami icon assets used.
The launcher art may be used, modified and redistributed with GTO DUEL under AGPL-3.0-or-later.
Only the associated full wordmark uses outlined Space Grotesk typography (SIL OFL notice in branding/gto-v27).
This notice does not assert trademark clearance of the name.
"""
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("android_root",type=P);a=p.parse_args();common.apply(a.android_root)
