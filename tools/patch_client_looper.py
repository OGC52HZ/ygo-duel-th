#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pinned EDOPro Android error-dialog event loop migration for NDK r28."""
import argparse
import hashlib
import subprocess
from pathlib import Path

PIN="a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
OLD_SHA="f464772758fce28409cbfe5d3f34ef21389ee80f2b52c1f30f27087f7ec64e67"
NEW_SHA="f7d3528763d973d160187a8981f220cfd3c772701fef8f4454939cf8e7f3090c"
OLD=b"""\t//keep parsing events so that the activity is drawn properly
\tint Events = 0;
\tandroid_poll_source* source = 0;
\twhile(!error_dialog_returned &&
\t\t  ALooper_pollAll(-1, nullptr, &Events, (void**)&source) >= 0 &&
\t\t  app_global->destroyRequested == 0) {
\t\tif(source != NULL)
\t\t\tsource->process(app_global, source);
\t}"""
NEW=b"""\t// Keep parsing events so that the activity is drawn properly. PollOnce
\t// can return on a callback or wake; re-check both exit flags every time.
\t// The Java dialog callback sets the atomic flag without waking the looper,
\t// so use a bounded wait rather than block forever.
\twhile(!error_dialog_returned && app_global->destroyRequested == 0) {
\t\tint Events = 0;
\t\tandroid_poll_source* source = nullptr;
\t\tconst int result = ALooper_pollOnce(100, nullptr, &Events, (void**)&source);
\t\tif(result == ALOOPER_POLL_ERROR)
\t\t\tbreak;
\t\tif(result >= 0 && source && app_global->destroyRequested == 0)
\t\t\tsource->process(app_global, source);
\t}"""

def patch_file(path):
    b=path.read_bytes()
    sha=hashlib.sha256(b).hexdigest()
    if sha==NEW_SHA:
        print("Pinned Android client pollOnce already applied",sha)
        return
    if sha!=OLD_SHA or b.count(OLD)!=1:
        raise ValueError("Unexpected client source SHA or exact loop anchor")
    b=b.replace(OLD,NEW,1)
    if hashlib.sha256(b).hexdigest()!=NEW_SHA:
        raise ValueError("Unexpected post-patch SHA")
    path.write_bytes(b)
    print("Pinned Android client pollOnce migration",NEW_SHA)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout",nargs="?",type=Path)
    p.add_argument("--test-copy",type=Path)
    a=p.parse_args()
    if (a.checkout is None)==(a.test_copy is None):
        p.error("Specify one checkout or test copy")
    if a.test_copy:
        patch_file(a.test_copy)
        return
    root=a.checkout.resolve()
    if (root/"deps/edopro/gframe/Android/porting_android.cpp").is_file():
        root=root/"deps/edopro"
    if subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()!=PIN:
        raise ValueError("Pinned client revision mismatch")
    patch_file(root/"gframe/Android/porting_android.cpp")

if __name__=="__main__":
    main()
