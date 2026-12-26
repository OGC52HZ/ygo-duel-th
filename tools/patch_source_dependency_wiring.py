#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Wire previously verified source-built audio, Irrlicht and SQLite into disposable Android checkout."""
import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

PIN="36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5"
# All new digests were observed in actual separate Android component builds.
# Reject different bytes; investigate reproducibility rather than silently accepting.
DEPS=[
 ("audio","static/libsfaudio.a","deps/sfAudio/lib/arm64-v8a/libsfaudio.a","836614ed01c9c629c0825c8c172ba30c44d3c06c","e92827abef534ad9abd8310da4ec7421392068d2d8a5fc6a6f927dbb51aa07c9"),
 ("audio","static/libfmt.a","deps/fmt/lib/arm64-v8a/libfmt.a","e38997cf272a337a8651c1ff9d4392d3791f6b23","0f7994241e4d109d29ebffc397df0103317f99258b6ecde88162739630c0000a"),
 ("audio","prefix/lib/libogg.a","deps/sfAudio/lib/arm64-v8a/libogg.a","7ea8226c8b47d015183779834a2cb4b4673c74cd","ea5644b457a19c20d45e396ebc346ca634b9fd94992dc31b5b53e6f620ab8925"),
 ("audio","prefix/lib/libvorbis.a","deps/sfAudio/lib/arm64-v8a/libvorbis.a","663e6f8d9b2f1f2462c04a142a6c650eba8ce074","7ead94bc949b30475cca8e2668284db135db0732349a740eb56577b67cb65854"),
 ("audio","prefix/lib/libvorbisfile.a","deps/sfAudio/lib/arm64-v8a/libvorbisfile.a","5216ca1785e3d3f836ec42d29b5dfd7d778de9f9","a7aebdb4fcf14bbcc92992b2aef07fbd0f4b423267bdef31b336d477b87acc87"),
 ("audio","prefix/lib/libFLAC.a","deps/sfAudio/lib/arm64-v8a/libFLAC.a","6f5d1a7ef155996f4282e506f4addb3bd55b6e90","5662b76c1141577f4502b65a4371f5a35c241ff705e3508194639feeb84b472e"),
 ("audio","pkg/lib/arm64-v8a/libopenal.so","deps/sfAudio/lib/arm64-v8a/libopenal.so",None,"43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8"),
 ("irr","obj/local/arm64-v8a/libIrrlicht.a","deps/irrlicht/lib/arm64-v8a/libIrrlicht.a","dd739c9db1fe941431ad337ab1c3f0ee32404c4e","fc3e58945cc5e35e0c4ac8535d2028918a4fdb76a7b405349d8c9470b364b37f"),
 ("sqlite","libsqlite.a","deps/sqlite3/lib/arm64-v8a/libsqlite.a","e9c310ae4fea9b4ac4e7a7cbdd408ab2004ad9a8","3fcbac43e4544642cc5026cd559eefdcdfd6227a0fc799ed2462d54767cf406c"),
]

AUDIO_OLD="""LOCAL_MODULE := openal-soft
LOCAL_SRC_FILES := ./lib/$(TARGET_ARCH_ABI)/libopenal.a

include $(PREBUILT_STATIC_LIBRARY)"""
AUDIO_NEW="""LOCAL_MODULE := openal-soft
LOCAL_MODULE_FILENAME := libopenal
LOCAL_SRC_FILES := ./lib/$(TARGET_ARCH_ABI)/libopenal.so

include $(PREBUILT_SHARED_LIBRARY)"""
STATIC_OLD="LOCAL_STATIC_LIBRARIES := openal-soft ogg FLAC vorbisfile"
STATIC_NEW="LOCAL_STATIC_LIBRARIES := ogg FLAC vorbisfile\nLOCAL_SHARED_LIBRARIES := openal-soft"
CLIENT_OLD="LOCAL_SHARED_LIBRARIES := ocgcore\n"
CLIENT_NEW="LOCAL_SHARED_LIBRARIES := ocgcore openal-soft\n"

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def verify_patch(path,pairs):
    raw=path.read_text()
    out=raw
    for old,new in pairs:
        if out.count(old)==1:
            out=out.replace(old,new,1)
        elif out.count(new)!=1:
            raise ValueError(f"Unexpected source anchor: {path}")
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream",type=Path)
    p.add_argument("audio",type=Path)
    p.add_argument("irr",type=Path)
    p.add_argument("sqlite",type=Path)
    p.add_argument("--irr-bmp-integer",action="store_true",help="Accept only independently observed integer BMP candidate archive")
    a=p.parse_args();root=a.upstream.resolve()
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise ValueError("Android source pin mismatch")
    paths={k:getattr(a,k).resolve() for k in ("audio","irr","sqlite")}
    pending=[]
    # Validate every input and target before any write.
    for group,source_rel,target_rel,old_blob,expected in DEPS:
        if group=="irr" and a.irr_bmp_integer:
            expected="284b1b6595282a495b437566eed89b3323740edcd6a660f32d396264b6a6a5ee"
        src=paths[group]/source_rel;dst=root/target_rel
        if not src.is_file() or sha(src)!=expected:
            raise ValueError(f"Source-built binary digest mismatch: {group}/{source_rel}")
        if dst.exists():
            if sha(dst)==expected:
                print("Already verified",target_rel,expected)
                continue
            if old_blob is None:
                raise ValueError(f"Unexpected new shared library target: {target_rel}")
            blob=subprocess.check_output(["git","hash-object",str(dst)],text=True).strip()
            if blob!=old_blob:
                raise ValueError(f"Unexpected legacy archive blob: {target_rel}")
        elif old_blob is not None:
            raise ValueError(f"Missing legacy archive: {target_rel}")
        pending.append((src,dst,expected))
    audio_mk=root/"deps/sfAudio/Android.mk"
    client_mk=root/"jni/Android.mk"
    audio_new=verify_patch(audio_mk,[(AUDIO_OLD,AUDIO_NEW),(STATIC_OLD,STATIC_NEW)])
    client_new=verify_patch(client_mk,[(CLIENT_OLD,CLIENT_NEW)])
    # Only disposable checkout outputs are changed; repository legacy inputs are retained.
    for src,dst,expected in pending:
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dst)
        if sha(dst)!=expected:
            raise ValueError(f"Post-copy digest mismatch: {dst}")
        print("Wired",dst.relative_to(root),expected)
    audio_mk.write_text(audio_new)
    client_mk.write_text(client_new)
    print("PASS validated source replacement wiring; native compile required")

if __name__=="__main__":
    main()
