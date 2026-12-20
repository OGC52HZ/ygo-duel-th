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
p.write_text(s)
g=root/"build.gradle"
b=g.read_text()
assert b.count("versionCode 22")==1
g.write_text(b.replace("versionCode 22","versionCode 23").replace("41.0.2-lab-startup22","41.0.2-lab-auto23"))
print("DMGX first launch auto setup prepared; no shared storage access")
