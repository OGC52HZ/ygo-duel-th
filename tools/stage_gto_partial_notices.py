#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage verified *partial* source notice material from local exact checkout files.
Never treat resulting archive as release rights clearance. No network access.
"""
import argparse, hashlib, json, pathlib, re, zipfile
P=pathlib.PurePosixPath
def digest(data):return hashlib.sha256(data).hexdigest()
def safe_path(s):
    p=P(s)
    if not isinstance(s,str) or not s or p.is_absolute() or any(x in ("",".","..") for x in s.split("/")) or "\\" in s:
        raise ValueError("not a safe relative notice path")
    return p
def stage(index,root,maven,out):
    raw=index.read_bytes()
    manifest=json.loads(raw);entries=manifest["entries"]
    if not isinstance(entries,list) or not entries:raise ValueError("empty notice index")
    root=root.resolve(strict=True)
    names={};seen=set()
    for item in entries:
        repo=item["repository"];rev=item["revision"];name=item["path"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo) or not re.fullmatch(r"[0-9a-f]{40}",rev):raise ValueError("invalid repository or revision")
        rel=safe_path(f"{repo}/{rev}/{name}")
        source=(root/pathlib.Path(*rel.parts)).resolve(strict=True)
        if root not in source.parents or not source.is_file():raise ValueError("notice outside exact source root")
        key=rel.as_posix();target="public-source-notices/"+key
        if target in seen:raise ValueError("duplicate notice path")
        seen.add(target);b=source.read_bytes()
        git=hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
        if git!=item["git_blob_sha1"] or digest(b)!=item["sha256"]:raise ValueError("source identity mismatch: "+key)
        names[target]=b
    maven_raw=maven.read_bytes();md=json.loads(maven_raw)
    if md.get("status")!="PUBLIC_MAVEN_METADATA_ONLY_NOT_RELEASE_CLEARANCE":raise ValueError("unexpected Maven metadata scope")
    names["metadata/pinned-source-notice-index.json"]=raw
    names["metadata/androidx-maven-notice-index.json"]=maven_raw
    report={"status":"PARTIAL_NOTICE_STAGING_NOT_RELEASE_CLEARANCE","source_count":len(entries),
            "maven_coordinates":len(md["rows"]),"members":[{"path":k,"sha256":digest(v),"size":len(v)} for k,v in sorted(names.items())]}
    names["metadata/staging-report.json"]=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    if out.exists():raise FileExistsError("refusing to overwrite any existing archive")
    with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for k,v in sorted(names.items()):
            meta=zipfile.ZipInfo(k,(1980,1,1,0,0,0));meta.compress_type=zipfile.ZIP_DEFLATED;meta.external_attr=0o100644<<16
            z.writestr(meta,v,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(out) as z:
        if z.testzip() is not None or len(z.namelist())!=len(names) or any(z.read(k)!=v for k,v in names.items()):raise AssertionError("staged notice archive invalid")
    return {"status":report["status"],"sources":len(entries),"maven_coordinates":len(md["rows"]),"members":len(names),"sha256":digest(out.read_bytes()),"size":out.stat().st_size}
def main():
    p=argparse.ArgumentParser();p.add_argument("index",type=pathlib.Path);p.add_argument("root",type=pathlib.Path);p.add_argument("maven",type=pathlib.Path);p.add_argument("out",type=pathlib.Path)
    a=p.parse_args();print(json.dumps(stage(a.index,a.root,a.maven,a.out),sort_keys=True))
if __name__=="__main__":main()
