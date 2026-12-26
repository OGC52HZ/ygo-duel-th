#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
import contextlib,io,pathlib,struct,tempfile,zipfile,zlib,xml.etree.ElementTree as ET
import patch_dmgx_icon as m
checks=0
def check(v):
    global checks
    assert v;checks+=1
def inspect(b,w,h):
    check(m.dims(b)==(w,h)); off=8; data=b""
    while off<len(b):
        n=struct.unpack(">I",b[off:off+4])[0]; tag=b[off+4:off+8];d=b[off+8:off+8+n]
        check(zlib.crc32(tag+d)&0xffffffff==struct.unpack(">I",b[off+8+n:off+12+n])[0])
        if tag==b"IDAT":data+=d
        off+=12+n
    raw=zlib.decompress(data);check(len(raw)==h*(1+w*4));return raw
with tempfile.TemporaryDirectory() as t:
    root=pathlib.Path(t);res=root/"src/main/res";res.mkdir(parents=True)
    (root/"src/main/AndroidManifest.xml").write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:icon="@mipmap/ic_launcher" android:roundIcon="@mipmap/ic_launcher_round"/></manifest>')
    old={}
    for d,w in m.DENSITIES.items():
        p=res/f"mipmap-{d}";p.mkdir()
        for n in m.LAYERS:
            q=p/(n+".png");b=("synthetic old "+str(q)).encode();q.write_bytes(b);old[q]=b
    p=res/"mipmap-anydpi-v26";p.mkdir()
    for n in ("ic_launcher","ic_launcher_round"):
        q=p/(n+".xml");q.write_text('<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android"/>');old[q]=q.read_bytes()
    with contextlib.redirect_stdout(io.StringIO()):m.apply(root)
    for d,w in m.DENSITIES.items():
        p=res/f"mipmap-{d}"
        for n in ("ic_launcher","ic_launcher_round"):
            b=(p/(n+".png")).read_bytes();check(b not in old.values());inspect(b,w,w)
        for mode in ("foreground","background"):
            check(not (p/f"ic_launcher_{mode}.png").exists())
            b=(p/f"dmgx_launcher_{mode}.png").read_bytes();s=w*9//4
            raw=inspect(b,s,s);check(raw[4]==(0 if mode=="foreground" else 255))
    for n in ("ic_launcher","ic_launcher_round"):
        x=ET.parse(p.parent/"mipmap-anydpi-v26"/(n+".xml")).getroot()
        check(x.find("foreground").get(m.NS+"drawable")=="@mipmap/dmgx_launcher_foreground")
        check(x.find("background").get(m.NS+"drawable")=="@mipmap/dmgx_launcher_background")
    check((root/"src/main/assets/licenses/DMGX-Original-Icon.txt").is_file())
    inp=root/"old.zip";out=root/"new.zip";base=m.png(64,64,"background")
    names=["assets/defaults/textures/AppIcon.png","assets/defaults/skin/test/textures/AppIcon.png","assets/update/skin/test/textures/AppIcon.png"]
    with zipfile.ZipFile(inp,"w") as z:
        for n in names:z.writestr(n,base)
        z.writestr("assets/defaults/textures/bg.png",b"unchanged");z.writestr("assets/filelist.txt","textures/AppIcon.png\n")
    with contextlib.redirect_stdout(io.StringIO()):m.private_base(inp,out)
    with zipfile.ZipFile(out) as z:
        for n in names:check(z.read(n)!=base);inspect(z.read(n),64,64)
        check(z.read("assets/defaults/textures/bg.png")==b"unchanged")
        check(b"DMGX-Original-Icon.txt" in z.read("assets/filelist.txt"))
        check(z.read("assets/defaults/DMGX-Original-Icon.txt")==m.AUTHORED_NOTICE.encode())
    check(m.png(48,48,"legacy")==m.png(48,48,"legacy"))
print(f"PASS {checks} original launcher icon assertions")
