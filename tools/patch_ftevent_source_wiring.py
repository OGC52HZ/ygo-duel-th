#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage observed source-built FreeType/libevent components for original Android client.
Only a disposable pinned source checkout. Verify exact component bytes, the
legacy archive blob and pinned source header trees before changing staging.
Full client compile and Android UI/runtime acceptance are distinct gates.
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess

ANDROID="36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5"
FT="fbbcf50367403a6316a013b51690071198962920"
EVENT="4c908dde58ef780eeefcc9df4db3063ca62ea862"

DEPS=(
    ("libft2.a","freetype","dd5656b68d887d9d8feae5127bb1ff0a631e460e",
     "0b024d61f2ed8ca0f2f72c7057bde8eceb6d17eb8a6aa79797750d501297ae48"),
    ("libevent_core.a","libevent","3d1ac477db8ab7839e0d1eb5f91031c08f09768e",
     "66c90e0e522e20326f0b91dcdb72453e8a8d51d1327ec5685a4dccaaf931d0a4"),
    ("libevent_pthreads.a","libevent","ab2a9649c298cac0f3856ba6d1871af6f37237fe",
     "d774d7b0c535210ad9570377c48f834f8521007685c782995139a91c2546c8fb"),
)
EXPORT_OLD="LOCAL_EXPORT_C_INCLUDES := $(LOCAL_PATH)/include"
EXPORT_NEW="LOCAL_EXPORT_C_INCLUDES := $(LOCAL_PATH)/source-candidate/include"

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def git(root,*cmd):
    return subprocess.check_output(["git","-C",str(root),*cmd],text=True).strip()

def source_pin(root,want):
    if git(root,"rev-parse","HEAD")!=want:
        raise ValueError(f"Unexpected source checkout: {root}")
    if git(root,"diff","--name-only") or git(root,"diff","--cached","--name-only"):
        raise ValueError(f"Modified pinned source checkout: {root}")

def headers(source,generated):
    """Match the isolated QA's -I generated then source search order."""
    result={}
    for base in (source,generated):
        if not base.is_dir():
            raise ValueError(f"Missing include tree: {base}")
        for p in sorted(base.rglob("*")):
            if p.is_symlink():
                raise ValueError(f"Unexpected include symlink: {p}")
            if p.is_file() and p.suffix in (".h",".inl"):
                result[p.relative_to(base)]=p
    if not result:
        raise ValueError("Empty include tree")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("upstream",type=Path)
    p.add_argument("ft_source",type=Path)
    p.add_argument("event_source",type=Path)
    p.add_argument("candidate",type=Path)
    a=p.parse_args()
    root=a.upstream.resolve();ft=a.ft_source.resolve()
    event=a.event_source.resolve();candidate=a.candidate.resolve()
    if git(root,"rev-parse","HEAD")!=ANDROID:
        raise ValueError("Unexpected original Android checkout")
    source_pin(ft,FT);source_pin(event,EVENT)
    plans=[]
    for name,group,legacy,digest in DEPS:
        src=candidate/"static"/name
        dst=root/"deps"/group/"lib"/"arm64-v8a"/name
        if not src.is_file() or sha(src)!=digest:
            raise ValueError(f"Unexpected source-built bytes: {name}")
        if not dst.is_file() or git(root,"hash-object",str(dst))!=legacy:
            raise ValueError(f"Legacy archive does not match pinned blob: {name}")
        plans.append((src,dst,digest))
    mappings={
        "freetype":headers(ft/"include",candidate/"ft-build"/"include"),
        "libevent":headers(event/"include",candidate/"event-build"/"include"),
    }
    required={
        "freetype":("ft2build.h","freetype/freetype.h","freetype/config/ftconfig.h"),
        "libevent":("event2/event.h","event2/thread.h","event2/event-config.h"),
    }
    mkplans=[]
    for group,files in mappings.items():
        if not all(Path(k) in files for k in required[group]):
            raise ValueError(f"Missing candidate header in {group}")
        stage=root/"deps"/group/"source-candidate"/"include"
        if stage.exists():
            raise ValueError(f"Expected fresh source candidate directory: {stage}")
        mk=root/"deps"/group/"Android.mk";s=mk.read_text()
        if s.count(EXPORT_OLD)!=1 or EXPORT_NEW in s:
            raise ValueError(f"Unexpected export anchor: {group}")
        mkplans.append((mk,s.replace(EXPORT_OLD,EXPORT_NEW,1),stage,files))
    # Verify all inputs first. Only this disposable checkout is written.
    for src,dst,digest in plans:
        shutil.copyfile(src,dst)
        if sha(dst)!=digest:
            raise ValueError(f"Copy verification failed: {dst}")
        print("Verified archive",dst.relative_to(root),digest)
    for mk,s,stage,files in mkplans:
        manifest=hashlib.sha256()
        for rel,src in sorted(files.items()):
            dst=stage/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dst)
            digest=sha(src)
            if sha(dst)!=digest:
                raise ValueError(f"Header copy verification failed: {dst}")
            manifest.update((str(rel)+" "+digest+"\n").encode())
        mk.write_text(s)
        print("Verified candidate header tree",stage.relative_to(root),len(files),manifest.hexdigest())
    print("PASS source-built font/event archives and matching generated headers; original client compile/runtime still required")

if __name__=="__main__":
    main()
