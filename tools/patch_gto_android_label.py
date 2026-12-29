#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Change only Android application display label; preserve package ID, manifest and protocol."""
import argparse
from pathlib import Path
from xml.etree import ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
OLD = b'android:label="${project}"'
NEW = b'android:label="GTO DUEL V27"'

def patch(root):
    path = Path(root) / "src/main/AndroidManifest.xml"
    before = path.read_bytes()
    if before.count(OLD) != 1 or NEW in before:
        raise ValueError("Unexpected application label anchor; refuse unrelated manifest edits")
    old = ET.fromstring(before)
    app = old.find("application")
    if app is None or app.get(ANDROID+"label") != "${project}":
        raise ValueError("Expected exact application label")
    after = before.replace(OLD, NEW, 1)
    current = ET.fromstring(after)
    current.find("application").set(ANDROID+"label", "${project}")
    assert ET.tostring(old) == ET.tostring(current), "Unexpected non-label change"
    path.write_bytes(after)
    print("PASS Android launcher label source GTO DUEL V27 only; package and manifest stable")

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("upstream")
    patch(p.parse_args().upstream)
