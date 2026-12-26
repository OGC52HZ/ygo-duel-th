#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Release preflight. Checks an independently reviewed entry-level rights ledger against exact package bytes.
Does not determine copyright ownership or grant rights. No input content is printed.
"""
import argparse,hashlib,json,pathlib,zipfile
p=argparse.ArgumentParser();p.add_argument("apk",type=pathlib.Path);p.add_argument("ledger",type=pathlib.Path)
a=p.parse_args();ledger=json.loads(a.ledger.read_text())
def require(ok,message):
    if not ok: raise SystemExit("HOLD RELEASE: "+message)
require(ledger.get("schema")==1,"unsupported or missing ledger")
package_sha=hashlib.file_digest(a.apk.open("rb"),"sha256").hexdigest()
require(ledger.get("apk_sha256")==package_sha,"ledger does not cover exact APK")
require(ledger.get("review_state")=="approved","rights review not approved")
require(ledger.get("original_gx_music") is False,"original GX music prohibited")
require(ledger.get("official_edopro_icon") is False,"official-only EDOPro icon prohibited")
require(ledger.get("unverified_asset_count")==0,"unverified assets remain")
for k in ("corresponding_source_review","third_party_notices_review","relink_obligations_review","unofficial_brand_review"):
    require(ledger.get(k)=="approved",k+" not approved")
records=ledger.get("entries",{})
require(isinstance(records,dict),"entry ledger absent")
accepted={"original-authored","redistributable-license","written-permission","generated-build-metadata"}
with zipfile.ZipFile(a.apk) as z:
    require(z.testzip() is None,"package CRC failed")
    names=z.namelist(); require(len(names)==len(set(names)),"duplicate package entries")
    files={n for n in names if not n.endswith("/")}
    require(set(records)==files,"entry ledger missing or contains extra files")
    for n in sorted(files):
        r=records[n]
        require(isinstance(r,dict),"missing entry record")
        require(r.get("rights") in accepted and r.get("review")=="approved","unreviewed entry")
        require(r.get("sha256")==hashlib.sha256(z.read(n)).hexdigest(),"entry hash mismatch")
        require(isinstance(r.get("evidence_ref"),str) and bool(r["evidence_ref"].strip()),"missing evidence reference")
        require(r.get("distribution_permission")=="redistribution","not authorized for redistribution")
        require(r.get("restricted_original") is False,"restricted original content")
        if r["rights"]=="generated-build-metadata":
            require(n.startswith("META-INF/") or n in ("AndroidManifest.xml","resources.arsc") or (n.startswith("classes") and n.endswith(".dex")),"metadata classification on non-build asset")
print("PASS entry-level completeness and reviewed-ledger consistency:",len(files),"files; legal clearance and signature remain separate")
