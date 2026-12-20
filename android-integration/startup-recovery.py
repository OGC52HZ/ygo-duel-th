#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Run after the pinned Android isolation/import/FFA patches, before building.
from pathlib import Path
import sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
def replace(p,old,new):
    path=root/p
    data=path.read_text()
    assert data.count(old)==1, (p,old[:90],data.count(old))
    path.write_text(data.replace(old,new,1))
manifest="src/main/AndroidManifest.xml"
main="src/main/java/io.github.edo9300.edopro/MainActivity.java"
engine="src/main/java/io.github.edo9300.edopro/EpNativeActivity.java"
# Mono's AAR has a startup ContentProvider. Do not start that runtime in the
# Java launcher, importer or FFA process. Preserve it in the legacy native
# engine's own process, where both JNI and WindBot receiver methods run.
replace(manifest,'android:name=".EpNativeActivity"','android:name=".EpNativeActivity"\n\t\t\tandroid:process=":legacy_duel"')
replace(manifest,'\t\t<provider\n\t\t\tandroid:name=".GenericFileProvider"', '''        <provider android:name="mono.embeddinator.AndroidRuntimeProvider"
            android:authorities="${applicationId}.mono.embeddinator.AndroidRuntimeProvider.__mono_init__"
            android:exported="false"
            android:initOrder="2147483647"
            android:process=":legacy_duel"
            tools:node="merge" />
\t\t<provider
\t\t\tandroid:name=".GenericFileProvider"''')
# Recovery after activity recreation: never strand a restored launcher on a
# black empty window. The picker and import result paths still own their data.
replace(main,"    private boolean importing = false;","    private boolean importing = false;\n    private AlertDialog labStartDialog;")
replace(main,"        if(savedInstanceState == null) showLabStart();","        showLabStart();")
replace(main,"    private void showLabStart() {","    private void showLabStart() {\n        if(isFinishing() || isDestroyed() || importing) return;\n        if(labStartDialog!=null && labStartDialog.isShowing()) labStartDialog.dismiss();")
replace(main,'new String[]{"ชุดเสียง ZIP","เมนู/การ์ดภาษาไทย ZIP","นำเข้า/ส่งออกเด็คและรีเพลย์"}','new String[]{"ชุดเสียง ZIP","เมนู/การ์ดภาษาไทย ZIP","นำเข้า/ส่งออกเด็คและรีเพลย์","ตรวจปัญหาการเปิดแอป"}')
replace(main,"                    else startActivityForResult(new Intent(this,GameFilesActivity.class),84);","                    else if(b==2) startActivityForResult(new Intent(this,GameFilesActivity.class),84);\n                    else showStartupDiagnostics();")
replace(main,'''        } else dialog.setPositiveButton("นำเข้า EDOPro ZIP", (d,w) -> openLabZip(IMPORT_GAME_ZIP));
        dialog.show();
    }''','''        } else {
            dialog.setPositiveButton("นำเข้า EDOPro ZIP", (d,w) -> openLabZip(IMPORT_GAME_ZIP));
            dialog.setNeutralButton("ตรวจปัญหา", (d,w) -> showStartupDiagnostics());
        }
        labStartDialog=dialog.show();
    }

    // No network, no access to other apps' logs. The user can choose to
    // copy only this application's Android exit records to report a crash.
    private void showStartupDiagnostics() {
        StringBuilder report=new StringBuilder("DMGX startup recovery v22\\n");
        report.append("Android ").append(Build.VERSION.RELEASE)
            .append(" / SDK ").append(Build.VERSION.SDK_INT)
            .append(" / ").append(Build.MODEL).append('\\n');
        try {
            report.append("Page bytes: ").append(android.system.Os.sysconf(android.system.OsConstants._SC_PAGESIZE)).append('\\n');
        } catch(Exception e) { report.append("Page size unknown\\n"); }
        if(Build.VERSION.SDK_INT>=30) {
            try {
                android.app.ActivityManager manager=getSystemService(android.app.ActivityManager.class);
                for(android.app.ApplicationExitInfo exit:manager.getHistoricalProcessExitReasons(null,0,6)) {
                    report.append(new java.util.Date(exit.getTimestamp())).append(' ')
                        .append(exit.getProcessName()).append(" reason=").append(exit.getReason())
                        .append(" status=").append(exit.getStatus()).append('\\n');
                    String description=exit.getDescription();
                    if(description!=null) report.append(description.substring(0,Math.min(description.length(),400))).append('\\n');
                }
            } catch(Exception e) { report.append("Exit history unavailable: ").append(e.getClass().getSimpleName()); }
        }
        final String result=report.toString();
        new AlertDialog.Builder(this).setTitle("บันทึกการเปิดแอป").setMessage(result)
            .setPositiveButton("กลับ",(d,w)->showLabStart())
            .setNeutralButton("คัดลอก",(d,w)->{
                android.content.ClipboardManager clipboard=(android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);
                if(clipboard!=null) clipboard.setPrimaryClip(android.content.ClipData.newPlainText("DMGX startup",result));
                showLabStart();
            }).setOnCancelListener(d->showLabStart()).show();
    }''')
replace(main,"        if(requestCode==IMPORT_GAME_ZIP || requestCode==IMPORT_VOICE_ZIP || requestCode==IMPORT_THAI_ZIP) {","        if(requestCode==IMPORT_GAME_ZIP || requestCode==IMPORT_VOICE_ZIP || requestCode==IMPORT_THAI_ZIP) {\n            if(labStartDialog!=null && labStartDialog.isShowing()) labStartDialog.dismiss();")
# Never touch a Mono class in the Java launcher process.
p=root/main
data=p.read_text()
start=data.index("\t\tvar use_windbot = true;")
end=data.index("\t\t/*\n\t\t\tpass the working directory",start)
data=data[:start]+'\t\tvar use_windbot = true; // Initialized in the legacy process, not here.\n'+data[end:]
assert data.count('import libwindbot.windbot.WindBot;')==1
data=data.replace('import libwindbot.windbot.WindBot;\n','')
p.write_text(data)
replace(main,'intent.putExtra("USE_WINDBOT", use_windbot);','intent.putExtra("USE_WINDBOT", use_windbot);\n\t\tintent.putExtra("DMGX_PRIVATE_WORKDIR", working_directory);')
# JNI activity is internal and shares the legacy process with Mono. The
# relocated initialization retains the upstream AI option when available.
replace(engine,'''\t\tsuper.onCreate(savedInstanceState);
\t\tfinal var ex = Objects.requireNonNull(getIntent().getExtras());
\t\tuse_windbot = ex.getBoolean("USE_WINDBOT", true);''','''        final var ex = Objects.requireNonNull(getIntent().getExtras());
        boolean enableAI=ex.getBoolean("USE_WINDBOT", true);
        if(enableAI) {
            try {
                java.io.File allowed=new java.io.File(getFilesDir(),"multiplayer_lab").getCanonicalFile();
                String requested=ex.getString("DMGX_PRIVATE_WORKDIR");
                if(requested==null || !allowed.equals(new java.io.File(requested).getCanonicalFile()))
                    throw new java.io.IOException("Invalid private game path");
                WindBot.initAndroid(new java.io.File(allowed,"WindBot").getPath());
            } catch(Exception | LinkageError e) {
                enableAI=false;
                Log.e("DMGXLegacy","AI initialization unavailable",e);
            }
        }
        getIntent().putExtra("USE_WINDBOT",enableAI);
        super.onCreate(savedInstanceState);
        use_windbot=enableAI;''')
# Resolve Google's Android Gradle plugin from Google first so a Maven Central
# rate-limited lookup cannot make the correct repository unreachable.
p=root/"build.gradle";s=p.read_text();s=s.replace("\t\tmavenCentral()\n\t\tgoogle()","\t\tgoogle()\n\t\tmavenCentral()")
assert s.count("versionCode 21")==1
s=s.replace("versionCode 21","versionCode 22").replace('versionName "41.0.2"','versionName "41.0.2-lab-startup22"')
p.write_text(s)
print("DMGX startup isolation applied: launcher independent of Mono; legacy AI retained")
