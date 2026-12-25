#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Install optional local-only ZIP picture shortcut into pinned Android source.
No media, network endpoints, permissions, or changes to the regular launcher.
Run after storage/startup/diagnostics; before NDK/Gradle build.
"""
from pathlib import Path
import sys

SHORTCUT = '''    <shortcut
        android:shortcutId="dmgx_picture_import"
        android:enabled="true"
        android:icon="@mipmap/ic_launcher_round"
        android:shortcutShortLabel="@string/dmgx_picture_import_short"
        android:shortcutLongLabel="@string/dmgx_picture_import_long">
        <intent
            android:action="io.github.edo9300.edopro.intent.action.IMPORT_PICTURES"
            android:targetPackage="io.github.ogc52hz.dmgxduel"
            android:targetClass="io.github.edo9300.edopro.PictureImportActivity" />
    </shortcut>
'''
STRINGS = '''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="dmgx_picture_import_short">นำเข้ารูปการ์ด ZIP</string>
    <string name="dmgx_picture_import_long">นำเข้ารูปการ์ด EDOPro จาก ZIP ในเครื่อง</string>
</resources>
'''
ACTIVITY = '''\t\t<activity
\t\t\tandroid:name=".PictureImportActivity"
\t\t\tandroid:exported="true"
\t\t\tandroid:excludeFromRecents="true"
\t\t\tandroid:launchMode="singleTop"
\t\t\tandroid:configChanges="orientation|keyboardHidden|navigation|screenSize"
\t\t\tandroid:screenOrientation="sensorLandscape"
\t\t\tandroid:theme="@style/AppTheme" />

'''
NATIVE = '''\tpic_dirs.push_back(EPRO_TEXT("./pics/"));
\t// Optional local import sets are added only after the original picture locations.
\t// User data is never replaced. Only complete UUID-named sets are visible after restart.
\tconst epro::path_stringview dm_import_base = EPRO_TEXT("./pics/dmgx-imported/");
\tfor(auto& folder : Utils::FindSubfolders(dm_import_base, 1)) {
\t\tconst epro::path_stringview view(folder);
\t\tif(view.size() != dm_import_base.size() + 37 || view.substr(0, dm_import_base.size()) != dm_import_base
\t\t\t|| view.back() != EPRO_TEXT('/')) continue;
\t\tconst auto name = view.substr(dm_import_base.size(), 36);
\t\tbool valid = true;
\t\tfor(size_t i = 0; i < name.size(); ++i) {
\t\t\tconst auto ch = name[i];
\t\t\tif(i == 8 || i == 13 || i == 18 || i == 23) valid = valid && ch == EPRO_TEXT('-');
\t\t\telse valid = valid && ((ch >= EPRO_TEXT('0') && ch <= EPRO_TEXT('9')) || (ch >= EPRO_TEXT('a') && ch <= EPRO_TEXT('f')));
\t\t}
\t\tif(valid && Utils::FileExists(epro::format(EPRO_TEXT("{}{}"), folder, EPRO_TEXT(".dmgx-complete"))))
\t\t\tpic_dirs.push_back(std::move(folder));
\t}'''
def once(s,old,new,label):
    if s.count(old)!=1:raise ValueError(f"Unexpected pinned anchor {label}: {s.count(old)}")
    return s.replace(old,new,1)

def main():
    if len(sys.argv)!=2:raise SystemExit("Usage: patch_picture_import.py upstream")
    root=Path(sys.argv[1])
    # Java namespace stays original; static shortcut intent targetPackage is the actual app ID.
    build=(root/"build.gradle").read_text(encoding="utf8")
    if build.count('applicationId "io.github.ogc52hz.dmgxduel"')!=1:
        raise ValueError("Expected patched DMGX applicationId; run patch_startup.py first")
    src=root/"src/main"
    java=src/"java/io.github.edo9300.edopro"
    native=root/"deps/edopro/gframe/game.cpp"
    manifest=src/"AndroidManifest.xml"
    base_short=src/"res/xml/shortcuts.xml";v30_short=src/"res/xml-v30/shortcuts.xml"
    dest=[java/"PictureZipImport.java",java/"PictureImportActivity.java",src/"res/values/dmgx_picture_import.xml"]
    if any(p.exists() for p in dest):raise FileExistsError("picture import already installed")
    helper=Path(__file__).resolve().parent/"picture_import"
    m=once(manifest.read_text(encoding="utf8"),'\t\t<activity\n\t\t\tandroid:name=".MainActivity"',
           ACTIVITY+'\t\t<activity\n\t\t\tandroid:name=".MainActivity"',"manifest MainActivity")
    x=once(base_short.read_text(encoding="utf8"),"<shortcuts/>",
           '<shortcuts xmlns:android="http://schemas.android.com/apk/res/android">\n'+SHORTCUT+'</shortcuts>',
           "base shortcuts")
    # Upstream's file-management static shortcut also used the old package.
    # Preserve its original action and extras while repairing package resolution.
    old_file_short=v30_short.read_text(encoding="utf8")
    old_file_short=once(old_file_short,'android:targetPackage="io.github.edo9300.edopro"',
                        'android:targetPackage="io.github.ogc52hz.dmgxduel"\n            android:targetClass="io.github.edo9300.edopro.MainActivity"',
                        "original file-management shortcut package")
    y=once(old_file_short,"</shortcuts>",SHORTCUT+"</shortcuts>","API30 shortcut")
    import xml.etree.ElementTree as ET
    android="{http://schemas.android.com/apk/res/android}"
    for xml,expected in ((x,{"dmgx_picture_import":"io.github.edo9300.edopro.PictureImportActivity"}),
                         (y,{"file":"io.github.edo9300.edopro.MainActivity",
                             "dmgx_picture_import":"io.github.edo9300.edopro.PictureImportActivity"})):
        actual={}
        for shortcut in ET.fromstring(xml).findall("shortcut"):
            intent=shortcut.find("intent")
            assert intent.get(android+"targetPackage")=="io.github.ogc52hz.dmgxduel"
            actual[shortcut.get(android+"shortcutId")]=intent.get(android+"targetClass")
        assert actual==expected,(actual,expected)

    g=once(native.read_text(encoding="utf8"),'\tpic_dirs.push_back(EPRO_TEXT("./pics/"));',NATIVE,"native pics search")
    values={manifest:m,base_short:x,v30_short:y,native:g,
        dest[0]:(helper/"PictureZipImport.java").read_text(encoding="utf8"),
        dest[1]:(helper/"PictureImportActivity.java").read_text(encoding="utf8"),dest[2]:STRINGS}
    # All anchors and source files checked before writing.
    for p,s in values.items():p.write_text(s,encoding="utf8")
    print("Installed optional DMGX local picture import shortcut; no media/network permissions")
if __name__=="__main__":main()
