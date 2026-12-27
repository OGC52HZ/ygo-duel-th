#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inventory actual ordinary compilation link inputs. No binaries or raw maps leave CI.

Source correspondence, copyright clearance and runtime behavior are NOT inferred.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

RECORD = re.compile(r"([^\s():]+?\.a)\(([^()\r\n]{1,512})\)")
LIBS = {
    "EDOProClient": ("libEDOProClient.so", "decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07"),
    "ocgcore": ("libocgcore.so", "f9c6531967a207332e976954dafb582731c4c9e77d9a9df974f12402a9d63060"),
    "AssetCopier": ("libassetcopier.so", "b528231e4ae48c663a108c0b3927a34dcead426a66c9047c196e4df483b14ed4"),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_map(path, why):
    found = {}
    def add(line, kind):
        if ".a(" not in line:
            return
        for archive, member in RECORD.findall(line):
            found.setdefault((archive, member), set()).add(kind)
    for line in path.open(encoding="utf-8"):
        add(line, "map")
    with why.open(encoding="utf-8") as lines:
        header = next(lines).rstrip("\r\n").split("\t")
        assert header == ["reference", "extracted", "symbol"], header
        for line in lines:
            parts = line.rstrip("\r\n").split("\t")
            assert len(parts) == 3, "malformed linker extraction row"
            add(parts[1], "extracted")
    return found

def inventory(found, roots, cwd, ar):
    def origin(p):
        p = p.resolve()
        for label, root in roots:
            if p.is_relative_to(root):
                return label + "/" + p.relative_to(root).as_posix()
        return None
    groups = {}
    unresolved = []
    for (archive, member), evidence in sorted(found.items()):
        p = Path(archive)
        p = (p if p.is_absolute() else cwd / p).resolve()
        ident = origin(p)
        if ident is None or not p.is_file():
            unresolved.append({"archive": Path(archive).name, "member": Path(member).name,
                               "evidence": sorted(evidence), "reason": "archive-not-in-build-roots-or-missing"})
            continue
        if ident not in groups:
            data = p.read_bytes()
            assert data[:8] in (b"!<arch>\n", b"!<thin>\n"), p.name
            names = subprocess.check_output([str(ar), "t", str(p)], text=True).splitlines()
            groups[ident] = ({"origin": ident, "size": len(data), "sha256": sha(data),
                              "thin": data[:8] == b"!<thin>\n", "members": {}}, names)
        group, names = groups[ident]
        exact = [name for name in names if name == member]
        if not exact:
            exact = [name for name in names if Path(name).name == Path(member).name]
        if len(exact) != 1:
            unresolved.append({"archive": ident, "member": Path(member).name,
                               "evidence": sorted(evidence), "reason": "member-ambiguous-or-missing"})
            continue
        name = exact[0]
        if name in group["members"]:
            group["members"][name]["evidence"] = sorted(set(group["members"][name]["evidence"]) | evidence)
            continue
        if group["thin"]:
            q = Path(name)
            q = (q if q.is_absolute() else p.parent / q).resolve()
            member_origin = origin(q)
            if member_origin is None or not q.is_file():
                unresolved.append({"archive": ident, "member": Path(name).name,
                                   "evidence": sorted(evidence), "reason": "thin-member-not-in-build-roots-or-missing"})
                continue
            b = q.read_bytes()
        else:
            b = subprocess.check_output([str(ar), "p", str(p), name])
            member_origin = Path(name).name
        fmt = "ELF" if b.startswith(b"\x7fELF") else "LLVM-bitcode" if b.startswith((b"BC\xc0\xde", b"\xde\xc0\x17\x0b")) else "other"
        group["members"][name] = {"member": Path(name).name, "origin": member_origin,
                                  "size": len(b), "sha256": sha(b), "format": fmt, "evidence": sorted(evidence)}
    out = []
    for ident in sorted(groups):
        g = groups[ident][0]
        g["members"] = sorted(g["members"].values(), key=lambda m: (m["origin"], m["sha256"]))
        out.append(g)
    return out, unresolved

def main():
    p = argparse.ArgumentParser()
    for arg in ("source", "ndk", "temp", "maps", "output"):
        p.add_argument("--"+arg, type=Path, required=True)
    a = p.parse_args()
    src, ndk, temp, maps = (v.resolve() for v in (a.source, a.ndk, a.temp, a.maps))
    ar = ndk / "toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-ar"
    roots = [("source", src), ("ndk", ndk), ("build", temp)]
    result = {"scope": "actual integrated link inputs; metadata only, no copyright approval or runtime claim", "libraries": []}
    for module, (libname, expected) in LIBS.items():
        mapfile, why = maps/(module+".map"), maps/(module+".why.tsv")
        assert mapfile.is_file() and mapfile.stat().st_size and why.is_file(), module
        found = read_map(mapfile, why)
        archives, unresolved = inventory(found, roots, src, ar)
        lib = src/"libs/arm64-v8a"/libname
        b = lib.read_bytes()
        actual = sha(b)
        record = {"library": libname, "size": len(b), "sha256": actual,
                  "previous_fixture_sha256": expected, "same_previous_fixture": actual == expected,
                  "map_bytes": mapfile.stat().st_size, "map_sha256": sha(mapfile.read_bytes()),
                  "extraction_bytes": why.stat().st_size, "extraction_sha256": sha(why.read_bytes()),
                  "archives": archives, "unresolved": unresolved}
        if module in ("EDOProClient", "ocgcore"):
            assert archives and any(g["members"] for g in archives), module
        result["libraries"].append(record)
        print(libname, "previous identity", actual == expected,
              "archives", len(archives), "members", sum(len(g["members"]) for g in archives),
              "unresolved", len(unresolved))
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    if any(not r["same_previous_fixture"] or r["unresolved"] for r in result["libraries"]):
        print("REVIEW REQUIRED: different fixture or unresolved archive input; no parity claim")
    print("Metadata capture complete; no APK or native executable distributed")

if __name__ == "__main__":
    main()
