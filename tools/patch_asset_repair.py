#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""V27 asset repair policy. Apply AFTER diagnostics/startup/storage; reversible source-only."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import shutil

POLICY=r'''package io.github.edo9300.edopro;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.util.Locale;

/** Decide whether to copy the packaged defaults, independently of legacy update assets. */
final class AssetCopyPolicy {
    enum Mode { FIRST, WARM, REPAIR, UPGRADE, RECOVERY }

    static boolean requiredReady(File base) {
        return new File(base,"config").isDirectory()
            && new File(base,"script").isDirectory()
            && new File(base,"config/system.conf").isFile();
    }

    static Mode mode(File marker, File base, int current) {
        if (!marker.exists()) return Mode.FIRST;
        if (!marker.isFile()) return Mode.RECOVERY;
        try (BufferedReader reader = new BufferedReader(new FileReader(marker))) {
            int previous = Integer.parseInt(reader.readLine());
            if (reader.readLine() != null) return Mode.RECOVERY;
            if (previous == current) return requiredReady(base) ? Mode.WARM : Mode.REPAIR;
            if (previous >= 0 && previous < current) return Mode.UPGRADE;
        } catch (Exception ignored) {}
        return Mode.RECOVERY;
    }

    static boolean preserveExisting(Mode mode) {
        return mode == Mode.REPAIR || mode == Mode.UPGRADE || mode == Mode.RECOVERY;
    }

    /**
     * Invalidate a previous checkpoint before a repair/update can partially copy.
     * A failed copy then cannot warm-skip merely because required dirs were recreated.
     * The pending marker is deliberately not a successful version and preserves user
     * files on a subsequent recovery. On a clean install, leave the marker absent.
     */
    static void markPending(File marker, Mode mode) throws IOException {
        if (mode == Mode.FIRST) return;
        if (mode == Mode.WARM) throw new IllegalArgumentException("warm copy requested");
        try (FileWriter writer = new FileWriter(marker)) {
            writer.write("pending");
        }
    }

    /** A missing packaged user file must still be restored. Directories are never treated as files. */
    static boolean keepExisting(boolean preserve, String relativePath, File destination) {
        if (!preserve || !destination.isFile()) return false;
        String path=relativePath.toLowerCase(Locale.ROOT);
        return path.equals("config/system.conf")
                || path.equals("config/user_configs.json")
                || path.startsWith("deck/") || path.startsWith("replay/");
    }
}
'''

TEST=r'''package io.github.edo9300.edopro;

import java.io.File;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;

public final class AssetCopyPolicyTest {
    static int assertions;
    static void yes(boolean b,String what){assertions++;if(!b)throw new AssertionError(what);}
    static void put(File f,String data)throws Exception{
        f.getParentFile().mkdirs();Files.write(f.toPath(),data.getBytes(StandardCharsets.UTF_8));
    }
    static File f(File base,String path){return new File(base,path);}
    public static void main(String[] args)throws Exception{
        File base=new File(args[0],"base"),mark=new File(args[0],"assets_copied");
        yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.FIRST,"first");
        yes(!AssetCopyPolicy.preserveExisting(AssetCopyPolicy.Mode.FIRST),"first full defaults");
        yes(!AssetCopyPolicy.requiredReady(base),"not ready");
        AssetCopyPolicy.markPending(mark,AssetCopyPolicy.Mode.FIRST);yes(!mark.exists(),"first failure leaves marker absent");
        put(mark,"27");yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.REPAIR,"missing dirs");
        f(base,"script").mkdirs();f(base,"config").mkdirs();
        yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.REPAIR,"missing system.conf");
        put(f(base,"config/system.conf"),"user configuration");
        yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.WARM,"valid warm");
        yes(AssetCopyPolicy.requiredReady(base),"ready");
        Files.delete(f(base,"script").toPath());
        yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.REPAIR,"missing script");
        AssetCopyPolicy.markPending(mark,AssetCopyPolicy.Mode.REPAIR);
        f(base,"script").mkdirs();
        yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.RECOVERY,"failed repair cannot warm skip after directories recreated");
        put(mark,"26");yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.UPGRADE,"real version update");
        AssetCopyPolicy.markPending(mark,AssetCopyPolicy.Mode.UPGRADE);yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.RECOVERY,"failed update recovery");
        put(mark,"27\ninvalid");yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.RECOVERY,"multiline invalid checkpoint");
        put(mark,"invalid");yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.RECOVERY,"broken checkpoint");
        put(mark,"28");yes(AssetCopyPolicy.mode(mark,base,27)==AssetCopyPolicy.Mode.RECOVERY,"future marker");
        for(AssetCopyPolicy.Mode mode: new AssetCopyPolicy.Mode[]{AssetCopyPolicy.Mode.REPAIR,AssetCopyPolicy.Mode.UPGRADE,AssetCopyPolicy.Mode.RECOVERY}){
            boolean preserve=AssetCopyPolicy.preserveExisting(mode);yes(preserve,"preserve "+mode);
            for(String path:new String[]{"config/system.conf","config/user_configs.json","deck/user.ydk","deck/group/other.ydk","replay/last.yrpX","Replay/other.yrp"}){
                File dest=f(base,path);put(dest,"existing user bytes");
                yes(AssetCopyPolicy.keepExisting(preserve,path,dest),"preserve "+path);
                yes(!AssetCopyPolicy.keepExisting(false,path,dest),"first copy path "+path);
                Files.delete(dest.toPath());
                yes(!AssetCopyPolicy.keepExisting(preserve,path,dest),"restore missing "+path);
            }
            for(String path:new String[]{"script/init.lua","config/configs.json","config/strings.conf","deck_backup/foo.ydk","replaybackup/r.yrp","cards.cdb","textures/bg.png","config/system.conf.backup"}){
                File dest=f(base,path);put(dest,"immutable old bytes");
                yes(!AssetCopyPolicy.keepExisting(preserve,path,dest),"refresh "+path);
            }
            File wrong=f(base,"deck/dir.ydk");wrong.mkdirs();
            yes(!AssetCopyPolicy.keepExisting(preserve,"deck/dir.ydk",wrong),"wrong type must not be silently skipped");
        }
        System.out.println("PASS "+assertions+" asset-copy policy assertions (host Java, not Android)");
    }
}
'''

OLD_PROMPT='''public void copyAssetsPrompt(final String working_dir) {
		changelog = false;
		var marker = new File(getFilesDir(), "assets_copied");
		var base = new File(working_dir);
		if (marker.isFile() && new File(base, "config").isDirectory() && new File(base, "script").isDirectory()) {
			try (var reader = new BufferedReader(new FileReader(marker))) {
				if (Integer.parseInt(reader.readLine()) == BuildConfig.VERSION_CODE) { StartupDiagnostics.note(StartupTrace.Event.CHECKPOINT_CURRENT); next(); return; }
			} catch (Exception ignored) {}
		}
		StartupDiagnostics.note(StartupTrace.Event.COPY_REQUESTED);
		copyCertificate();
		copyAssets(working_dir, false);
	}'''
NEW_PROMPT='''public void copyAssetsPrompt(final String working_dir) {
		changelog = false;
		var marker = new File(getFilesDir(), "assets_copied");
		var base = new File(working_dir);
		AssetCopyPolicy.Mode mode = AssetCopyPolicy.mode(marker, base, BuildConfig.VERSION_CODE);
		if (mode == AssetCopyPolicy.Mode.WARM) {
			StartupDiagnostics.note(StartupTrace.Event.CHECKPOINT_CURRENT);
			next(); return;
		}
		try {
			AssetCopyPolicy.markPending(marker, mode);
		} catch (Exception ignored) {
			StartupDiagnostics.note(StartupTrace.Event.CHECKPOINT_WRITE_FAILED);
			StartupDiagnostics.failure(this, "ไม่สามารถเตรียมสถานะการคัดลอกไฟล์", base);
			return;
		}
		StartupDiagnostics.note(StartupTrace.Event.COPY_REQUESTED);
		copyCertificate();
		// V27 is a complete defaults bundle, not the upstream sparse update payload.
		// For existing checkpoints, refresh immutable packaged files but retain existing user files.
		copyAssets(working_dir, false, AssetCopyPolicy.preserveExisting(mode));
	}'''

def once(s,old,new,label):
    if s.count(old)!=1:raise ValueError(f"Unexpected pinned anchor {label}: {s.count(old)}")
    return s.replace(old,new,1)

def patch(root):
    java=root/"src/main/java/io.github.edo9300.edopro"
    main=java/"MainActivity.java";asset=java/"AssetCopy.java";policy=java/"AssetCopyPolicy.java"
    if policy.exists():raise FileExistsError("asset policy already installed")
    m=once(main.read_text(encoding="utf8"),OLD_PROMPT,NEW_PROMPT,"diagnostics/storage prompt")
    m=once(m,"public void copyAssets(String working_dir, boolean isUpdate) {",
        "public void copyAssets(String working_dir, boolean isUpdate) {\n\t\tcopyAssets(working_dir, isUpdate, isUpdate);\n\t}\n\n\tprivate void copyAssets(String working_dir, boolean isUpdate, boolean preserveUserAssets) {","copy overload")
    m=once(m,'params.putBoolean("isUpdate", isUpdate);',
        'params.putBoolean("isUpdate", isUpdate);\n\t\tparams.putBoolean("preserveUserAssets", preserveUserAssets);',"intent flag")
    a=asset.read_text(encoding="utf8")
    a=once(a,"private boolean isUpdate;","private boolean isUpdate;\n\tprivate boolean preserveUserAssets;","copy policy field")
    a=once(a,"boolean _isUpdate = false;","boolean _isUpdate = false;\n\t\tboolean _preserveUserAssets = false;","copy policy default")
    a=once(a,'_isUpdate = b.getBoolean("isUpdate");',
        '_isUpdate = b.getBoolean("isUpdate");\n\t\t\t_preserveUserAssets = b.getBoolean("preserveUserAssets");',"read policy")
    a=once(a,"isUpdate = _isUpdate;","isUpdate = _isUpdate;\n\t\t\tpreserveUserAssets = _preserveUserAssets;","copy task policy")
    a=once(a,"\t\t\t\tif (isUpdate)\n\t\t\t\t\tfileDelete(FlashPath);",
        "\t\t\t\tif (AssetCopyPolicy.keepExisting(preserveUserAssets, current_path, new java.io.File(FlashPath))) continue;\n\t\t\t\tif (isUpdate)\n\t\t\t\t\tfileDelete(FlashPath);","skip existing user file")
    a=once(a,'\t\t\treturn "";\n\t\t}', '\t\t\tif (!isUpdate && !AssetCopyPolicy.requiredReady(new java.io.File(workingDir))) return "Required game files are missing";\n\t\t\treturn "";\n\t\t}',"require repaired config/script before success")
    for p,s in ((main,m),(asset,a),(policy,POLICY)):p.write_text(s,encoding="utf8")
    print("PASS installed explicit first/warm/repair/upgrade/recovery policy; restore missing user files and preserve existing on recovery")

def selftest():
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)
        (p/"AssetCopyPolicy.java").write_text(POLICY,encoding="utf8")
        (p/"AssetCopyPolicyTest.java").write_text(TEST,encoding="utf8")
        compiler=["javac","--release","17"] if shutil.which("javac") else ["java","-m","jdk.compiler/com.sun.tools.javac.Main","-source","17","-target","17"]
        subprocess.run(compiler+["-d",str(p),str(p/"AssetCopyPolicy.java"),str(p/"AssetCopyPolicyTest.java")],check=True)
        subprocess.run(["java","-cp",str(p),"io.github.edo9300.edopro.AssetCopyPolicyTest",str(p)],check=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("upstream",nargs="?",type=Path);p.add_argument("--self-test",action="store_true");a=p.parse_args()
    if a.self_test:selftest()
    if a.upstream:patch(a.upstream)
    if not a.self_test and not a.upstream:p.error("choose --self-test or upstream")
if __name__=="__main__":main()
