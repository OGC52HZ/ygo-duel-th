# SPDX-License-Identifier: AGPL-3.0-or-later
"""Optional source-only module installation AFTER V27 startup + storage patches."""
from pathlib import Path
import shutil
import subprocess
import sys

root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
assert subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()=="36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5"
java=root/"src/main/java/io.github.edo9300.edopro"
main=java/"MainActivity.java"
manifest=root/"src/main/AndroidManifest.xml"
s=main.read_text(encoding="utf-8")
m=manifest.read_text(encoding="utf-8")
assert "new File(getFilesDir(), \"EDOPro\")" in s, "Apply V27 scoped storage patch before optional FFA"
old="\tpublic void next() {"
new="""\tpublic void next() {
        File ffaPack = new File(working_directory, "ffa-private/ffa-pack.tsv");
        if (!ffaPack.isFile()) { launchOriginalV27(); return; }
        new android.app.AlertDialog.Builder(this)
            .setTitle("DMGX DUEL V27")
            .setItems(new String[]{"EDOPro ปกติ", "FFA 3/4 คน — ทดลอง (การ์ดที่ตรวจแล้ว)"}, (dialog, selected) -> {
                if (selected == 0) launchOriginalV27();
                else startActivityForResult(new Intent(this, io.github.edo9300.edopro.ffa.FfaRoomActivity.class), 84);
            })
            .setOnCancelListener(dialog -> launchOriginalV27()).show();
    }

    private void launchOriginalV27() {"""
assert s.count(old)==1
s=s.replace(old,new,1)
old="\tprotected void onActivityResult(int requestCode, int resultCode, Intent data) {"
assert s.count(old)==1
s=s.replace(old,old+"\n        if(requestCode==84){next();return;}",1)
old='\t\t<activity\n\t\t\tandroid:name=".AssetCopy"'
assert m.count(old)==1
m=m.replace(old,'''        <activity android:name="io.github.edo9300.edopro.ffa.FfaRoomActivity"
            android:exported="false"
            android:configChanges="orientation|keyboardHidden|screenSize"
            android:screenOrientation="sensorLandscape"
            android:theme="@style/AppTheme" />
'''+old,1)
dest=java/"ffa"
dest.mkdir(exist_ok=False)
for name in ("NativeFfa","FfaPrompt","FfaLan","FfaCueCatalog","FfaPack"):
    shutil.copy2(here/"java/io/github/edo9300/edopro/ffa"/(name+".java"),dest)
for source in (here/"android").glob("*.java"):
    shutil.copy2(source,dest)
main.write_text(s,encoding="utf-8")
manifest.write_text(m,encoding="utf-8")
print("Installed opt-in FFA source; original launch unchanged when private pack absent")
