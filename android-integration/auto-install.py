#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Run after startup-recovery.py, before APK compilation. The public build
# contains no private data; the user-owned ZIP is added to assets privately
# after the unsigned code APK is fetched, zipaligned, and re-signed.
from pathlib import Path
import sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(".")
p=root/"src/main/java/io.github.edo9300.edopro/MainActivity.java"
s=p.read_text()
def replace(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a))
 s=s.replace(a,b,1)
replace('    private AlertDialog labStartDialog;','''    private AlertDialog labStartDialog;
    private boolean initialPackAttempted=false;
    private static final String INITIAL_PACK="dmgx_initial_data.zip";

    private boolean hasInitialPack() {
        try {
            for(String name:getAssets().list("")) if(INITIAL_PACK.equals(name)) return true;
        } catch(IOException e) { Log.e("DMGXSetup","Asset listing failed",e); }
        return false;
    }

    // The only executable content copied is our APK's own pinned core,
    // never a native library supplied by the private data archive.
    private void installBundledCore(File stage) throws IOException {
        File core=new File(stage,"libocgcorev8.so");
        if(core.exists()) throw new IOException("Unexpected native file in import stage");
        try(java.io.InputStream in=getAssets().open("defaults/libocgcorev8.so");
            java.io.FileOutputStream out=new java.io.FileOutputStream(core)) {
            byte[] header=new byte[4];
            int n=0;
            while(n<header.length) {
                int count=in.read(header,n,header.length-n);
                if(count<0) throw new IOException("Missing APK core header");
                n+=count;
            }
            if(header[0]!=0x7f || header[1]!='E' || header[2]!='L' || header[3]!='F')
                throw new IOException("Invalid APK core");
            out.write(header);
            byte[] buffer=new byte[65536];
            while((n=in.read(buffer))!=-1) out.write(buffer,0,n);
            if(core.length()<65536) throw new IOException("Truncated APK core");
            out.getFD().sync();
        }
    }

    private void recordAssetsVersion() throws IOException {
        java.io.File marker=new java.io.File(getFilesDir(),"assets_copied");
        try(java.io.FileOutputStream out=new java.io.FileOutputStream(marker)) {
            out.write(Integer.toString(BuildConfig.VERSION_CODE).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            out.getFD().sync();
        }
    }''')
replace('''        AlertDialog.Builder dialog = new AlertDialog.Builder(this).setTitle("DM + GX DUEL — รุ่นทดสอบเสียง")''','''        // An existing private game tree is never automatically replaced.
        // First-run only: install the bundled private data without picker,
        // permission prompts, or any writes to /storage/emulated/0/EDOPro.
        if(!loaded && !initialPackAttempted && hasInitialPack()) {
            initialPackAttempted=true;
            importLabZip(null,IMPORT_GAME_ZIP);
            return;
        }
        AlertDialog.Builder dialog = new AlertDialog.Builder(this).setTitle("DM + GX DUEL — รุ่นติดตั้งอัตโนมัติ")''')
replace('''            dialog.setPositiveButton("นำเข้า EDOPro ZIP", (d,w) -> openLabZip(IMPORT_GAME_ZIP));
            dialog.setNeutralButton("ตรวจปัญหา", (d,w) -> showStartupDiagnostics());''','''            dialog.setPositiveButton(hasInitialPack()?"ติดตั้งข้อมูลอีกครั้ง":"นำเข้า EDOPro ZIP", (d,w) -> {
                if(hasInitialPack()) {
                    initialPackAttempted=true;
                    importLabZip(null,IMPORT_GAME_ZIP);
                } else openLabZip(IMPORT_GAME_ZIP);
            });
            dialog.setNeutralButton("ตรวจปัญหา", (d,w) -> showStartupDiagnostics());''')
replace('''        final boolean voiceOnly=mode==IMPORT_VOICE_ZIP, localeOnly=mode==IMPORT_THAI_ZIP;
        if(importing) return;''','''        final boolean voiceOnly=mode==IMPORT_VOICE_ZIP, localeOnly=mode==IMPORT_THAI_ZIP;
        final boolean bundled=uri==null && mode==IMPORT_GAME_ZIP;
        if(importing || (uri==null && !bundled)) return;''')
replace('''        progress.setMessage(voiceOnly ? "กำลังตรวจสอบและคัดลอกเสียง..." : "กำลังตรวจสอบและคัดลอกข้อมูลเกม...");''','''        progress.setMessage(bundled?"กำลังสร้างโฟลเดอร์และติดตั้งข้อมูลเกมครั้งแรก กรุณารอสักครู่":
            (voiceOnly ? "กำลังตรวจสอบและคัดลอกเสียง..." : "กำลังตรวจสอบและคัดลอกข้อมูลเกม..."));''')
replace('''                stage = new File(getFilesDir(),"import-"+java.util.UUID.randomUUID());''','''                if(bundled && getFilesDir().getUsableSpace()<350L*1024*1024)
                    throw new IOException("กรุณาเพิ่มพื้นที่ว่างอย่างน้อย 350 MB สำหรับข้อมูลเกม");
                stage = new File(getFilesDir(),"import-"+java.util.UUID.randomUUID());''')
replace('''                try(java.io.InputStream in = getContentResolver().openInputStream(uri)){''','''                try(java.io.InputStream in = bundled?getAssets().open(INITIAL_PACK):getContentResolver().openInputStream(uri)){''')
replace('''                    SnapshotConfig.freeze(stage);
                    installStagedTree(stage,root);
                    File marker = new File(getFilesDir(),"assets_copied");
                    if(marker.exists()&&!marker.delete())throw new IOException("Cannot reset test package asset marker");''','''                    SnapshotConfig.freeze(stage);
                    installBundledCore(stage);
                    installStagedTree(stage,root);
                    stage=null;
                    recordAssetsVersion();''')
replace('''                    if(voiceOnly||localeOnly) showLabStart();
                    else {
                        working_directory=root.getPath(); data_directory=null;
                        copyCertificate();
                        // Install the bundled, tested legacy native core regardless of the input ZIP.
                        copyAssets(working_directory,false);
                    }''','''                    if(!voiceOnly&&!localeOnly) {
                        working_directory=root.getPath(); data_directory=null;
                        copyCertificate();
                    }
                    // Setup completed; display menu rather than starting native
                    // gameplay immediately. The user can test FFA or legacy.
                    showLabStart();''')
replace('DMGX startup recovery v22','DMGX self-contained setup v23')

# Boot straight into the preserved ordinary client. Keep the separate FFA and
# data manager accessible by the Android launcher shortcut (no extra front screen).
replace('''        showLabStart();
    }

    // SAF hands us a read-only stream.''','''        dispatchLaunch();
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if(!importing) {
            parameter=new ArrayList<>();
            dispatchLaunch();
        }
    }

    private boolean isLoaded(File root) {
        return new File(root,"config").isDirectory() &&
            (new File(root,"expansions/cards.cdb").isFile() || new File(root,"cards.cdb").isFile());
    }

    private void dispatchLaunch() {
        if(isFinishing() || isDestroyed() || importing) return;
        if(labStartDialog!=null && labStartDialog.isShowing()) labStartDialog.dismiss();
        File root=new File(getFilesDir(),"multiplayer_lab");
        if(hasInitialPack() && !initialPackAttempted &&
           (!isLoaded(root)||!new File(getFilesDir(),"dmgx_bundle_v24_installed").isFile())) {
            initialPackAttempted=true;
            importLabZip(null,IMPORT_GAME_ZIP);
            return;
        }
        if(!isLoaded(root)) {showLabStart();return;}
        String action=getIntent()==null?null:getIntent().getAction();
        if("org.dmgx.duel.multiplayerlab.intent.action.FFA".equals(action)) {
            startActivityForResult(new Intent(this,io.github.edo9300.edopro.ffa.FfaRoomActivity.class),84);
        } else if("org.dmgx.duel.multiplayerlab.intent.action.MANAGE_WORKDIR".equals(action)) {
            showLabStart();
        } else {
            getWorkingDirectory();
        }
    }

    // SAF hands us a read-only stream.''')
replace('''                if(bundled && getFilesDir().getUsableSpace()<350L*1024*1024)
                    throw new IOException("กรุณาเพิ่มพื้นที่ว่างอย่างน้อย 350 MB สำหรับข้อมูลเกม");''','''                if(bundled && getFilesDir().getUsableSpace()<700L*1024*1024)
                    throw new IOException("กรุณาเพิ่มพื้นที่ว่างอย่างน้อย 700 MB สำหรับข้อมูลเกม");''')
replace('''                    SnapshotConfig.freeze(stage);
                    installBundledCore(stage);''','''                    // The latest bundled snapshot is the source of truth. Keep
                    // old private deck/replay files that are missing in the new
                    // snapshot; installStagedTree retains the full prior tree.
                    if(root.isDirectory()) for(String folder:new String[]{"deck","replay"}) {
                        File prior=new File(root,folder), dest=new File(stage,folder);
                        if(prior.isDirectory()) {
                            if(!dest.isDirectory()&&!dest.mkdirs())throw new IOException("Cannot preserve "+folder);
                            ZipGameImport.mergeMissing(prior,dest);
                        }
                    }
                    SnapshotConfig.freeze(stage);
                    installBundledCore(stage);''')
replace('''                    recordAssetsVersion();
                }''','''                    recordAssetsVersion();
                    if(bundled) {
                        File marker=new File(getFilesDir(),"dmgx_bundle_v24_installed");
                        if(!marker.exists()&&!marker.createNewFile())throw new IOException("Cannot record bundle update");
                    }
                }''')
replace('''                    // Setup completed; display menu rather than starting native
                    // gameplay immediately. The user can test FFA or legacy.
                    showLabStart();''','''                    // The selected launch destination is opened automatically.
                    if(bundled) dispatchLaunch(); else showLabStart();''')
replace('DMGX self-contained setup v23','DMGX self-contained setup v24')
# Add distinct shortcuts to the existing launcher; no proprietary UI is copied.
shortcut=root/"src/main/res/xml/shortcuts.xml"
shortcut.write_text("""<?xml version="1.0" encoding="utf-8"?>
<shortcuts xmlns:android="http://schemas.android.com/apk/res/android">
 <shortcut android:shortcutId="dmgx_ffa" android:enabled="true" android:shortcutShortLabel="@string/dmgx_ffa_shortcut">
  <intent android:action="org.dmgx.duel.multiplayerlab.intent.action.FFA" android:targetPackage="org.dmgx.duel.multiplayerlab" android:targetClass="io.github.edo9300.edopro.MainActivity"/>
 </shortcut>
 <shortcut android:shortcutId="dmgx_data" android:enabled="true" android:shortcutShortLabel="@string/dmgx_data_shortcut">
  <intent android:action="org.dmgx.duel.multiplayerlab.intent.action.MANAGE_WORKDIR" android:targetPackage="org.dmgx.duel.multiplayerlab" android:targetClass="io.github.edo9300.edopro.MainActivity"/>
 </shortcut>
</shortcuts>
""")
(root/"src/main/res/values/dmgx_shortcut_strings.xml").write_text("""<?xml version="1.0" encoding="utf-8"?>
<resources>
 <string name="dmgx_ffa_shortcut">ดวล 3–4 คน</string>
 <string name="dmgx_data_shortcut">จัดการข้อมูล</string>
</resources>
""")

p.write_text(s)
g=root/"build.gradle"
b=g.read_text()
assert b.count("versionCode 22")==1
g.write_text(b.replace("versionCode 22","versionCode 24").replace("41.0.2-lab-startup22","41.0.2-lab-auto24"))
print("DMGX first launch auto setup prepared; no shared storage access")
