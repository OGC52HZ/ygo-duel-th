# SPDX-License-Identifier: AGPL-3.0-or-later
"""Opt-in local V27 failure diagnostics. Run AFTER patch_startup.py / patch_storage.py.
This script does not alter the manifest, assets, original successful UI, or network.
Usage: python3 tools/patch_diagnostics.py upstream --source-revision <40-hex-public-source-SHA>
Test: python3 tools/patch_diagnostics.py --self-test (Java 11+ source launcher).
Trace is fixed codes only, process-local and bounded; share requires preview + user action.
A native abort before the existing failure dialog cannot be surfaced by this patch;
use Android device-side logs for that case. Native core version is not measured.
"""
import argparse
import re
from pathlib import Path
import subprocess
import tempfile

TRACE = r'''package io.github.edo9300.edopro;
import java.util.ArrayDeque;

final class StartupTrace {
    enum Event {
        STARTUP, STORAGE_READY, STORAGE_FAILED, CHECKPOINT_CURRENT, COPY_REQUESTED,
        ASSET_LOADER_OK, ASSET_LOADER_FAILED, ASSET_COPY_OK, ASSET_COPY_FAILED,
        CHECKPOINT_WRITTEN, CHECKPOINT_WRITE_FAILED,
        WINDBOT_INIT_OK, WINDBOT_INIT_FAILED, NATIVE_LAUNCH_REQUESTED,
        NATIVE_LIBRARY_STATIC_LOAD_OK, NATIVE_CREATE_RETURNED, NATIVE_ERROR_DIALOG
    }
    private static final int MAX = 24;
    private final ArrayDeque<Event> events = new ArrayDeque<>();
    synchronized void clear() { events.clear(); }
    synchronized void note(Event event) {
        if (event == null) return;
        if (events.size() == MAX) events.removeFirst();
        events.addLast(event);
    }
    synchronized String report() {
        StringBuilder text = new StringBuilder();
        for (Event event : events) text.append("stage=").append(event.name()).append('\n');
        return text.toString();
    }
    static String safeAbi(String abi) {
        if ("arm64-v8a".equals(abi) || "armeabi-v7a".equals(abi) ||
            "armeabi".equals(abi) || "x86".equals(abi) || "x86_64".equals(abi) ||
            "riscv64".equals(abi)) return abi;
        return "unknown";
    }
    static String marker(String value, int build) {
        if (value == null || !value.matches("[0-9]{1,10}")) return "invalid";
        try { return Integer.parseInt(value) == build ? "current" : "different"; }
        catch (NumberFormatException ignored) { return "invalid"; }
    }
}
'''

ANDROID = r'''package io.github.edo9300.edopro;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Build;
import android.system.Os;
import android.system.OsConstants;
import android.widget.Toast;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;

/** A small in-memory, fixed-enum trace, never logcat nor raw error messages. */
final class StartupDiagnostics {
    private static final StartupTrace trace = new StartupTrace();
    static void begin() { trace.clear(); note(StartupTrace.Event.STARTUP); }
    static void note(StartupTrace.Event event) { trace.note(event); }

    static File gameDirectory(Activity activity) {
        try {
            File dir = activity.getExternalFilesDir("EDOPro");
            return dir != null ? dir : new File(activity.getFilesDir(), "EDOPro");
        } catch (RuntimeException ignored) { return null; }
    }
    private static String directory(File dir) {
        if (dir == null) return "unknown";
        try { return !dir.isDirectory() ? "missing" : dir.canWrite() ? "present_writable" : "present_readonly"; }
        catch (RuntimeException ignored) { return "unknown"; }
    }
    private static String marker(Activity activity) {
        try {
            File file = new File(activity.getFilesDir(), "assets_copied");
            if (!file.isFile()) return "missing";
            // At most 12 bytes from the app's own marker; never output its content.
            byte[] bytes = new byte[12];
            int n;
            try (FileInputStream input = new FileInputStream(file)) {
                n = input.read(bytes);
                if (n == bytes.length || input.read() != -1) return "invalid";
            }
            return n <= 0 ? "invalid" : StartupTrace.marker(new String(bytes, 0, n, StandardCharsets.US_ASCII).trim(), BuildConfig.VERSION_CODE);
        } catch (Exception ignored) { return "unreadable"; }
    }
    private static String pageSize() {
        try {
            long size = Os.sysconf(OsConstants._SC_PAGESIZE);
            return size > 0 && size <= 1048576 ? Long.toString(size) : "unknown";
        } catch (Exception | LinkageError ignored) { return "unknown"; }
    }
    static String report(Activity activity, File dir) {
        StringBuilder out = new StringBuilder("DMGX V27 STARTUP DIAGNOSTICS v1\n");
        out.append("version=").append(BuildConfig.VERSION_NAME).append('\n');
        out.append("version_code=").append(BuildConfig.VERSION_CODE).append('\n');
        out.append("public_source_revision=__V27_PUBLIC_SOURCE_REVISION__\n");
        out.append("api=").append(Build.VERSION.SDK_INT).append('\n');
        out.append("device_supported_abis=");
        String[] abis = Build.SUPPORTED_ABIS;
        if (abis != null) for (int i=0; i<Math.min(abis.length,8); i++) {
            if (i>0) out.append(',');
            out.append(StartupTrace.safeAbi(abis[i]));
        }
        out.append('\n').append("process_64bit=").append(android.os.Process.is64Bit()).append('\n');
        out.append("page_size_bytes=").append(pageSize()).append('\n');
        out.append("game_directory=").append(directory(dir)).append('\n');
        out.append("config_directory=").append(directory(dir == null ? null : new File(dir,"config"))).append('\n');
        out.append("script_directory=").append(directory(dir == null ? null : new File(dir,"script"))).append('\n');
        out.append("asset_checkpoint=").append(marker(activity)).append('\n');
        out.append("core_version_runtime=not_observed\n");
        out.append("trace_scope=this_process_only; stages_are_not_gameplay_proof\n");
        out.append(trace.report());
        return out.toString();
    }

    // Only called by an existing failure dialog. The report is shown before sharing.
    private static void preview(Activity activity, File dir) {
        final String text = report(activity, dir);
        new AlertDialog.Builder(activity)
            .setTitle("รายงานตรวจสอบการเริ่มเกม")
            .setMessage(text)
            .setPositiveButton("แชร์รายงาน", (dialog, id) -> {
                Intent send = new Intent(Intent.ACTION_SEND);
                send.setType("text/plain");
                send.putExtra(Intent.EXTRA_TEXT, text);
                try { activity.startActivity(Intent.createChooser(send, "แชร์รายงานตรวจสอบ")); }
                catch (ActivityNotFoundException | SecurityException ignored) {
                    Toast.makeText(activity, "ไม่พบแอปสำหรับแชร์รายงาน", Toast.LENGTH_LONG).show();
                }
            })
            .setNegativeButton("กลับ", null).show();
    }

    // Replacing the button's usual listener keeps the original failure dialog open.
    static void attach(Activity activity, AlertDialog.Builder builder, File dir) {
        AlertDialog alert = builder.setNeutralButton("รายงานตรวจสอบ", null).create();
        alert.setOnShowListener(d -> alert.getButton(AlertDialog.BUTTON_NEUTRAL)
            .setOnClickListener(v -> preview(activity, dir)));
        alert.show();
    }
    static void failure(Activity activity, String message, File dir) {
        attach(activity, new AlertDialog.Builder(activity).setMessage(message)
            .setPositiveButton("ปิด", (d,w) -> activity.finish()).setCancelable(false), dir);
    }
}
'''

def edit(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Unexpected pinned source anchor: " + old[:100])
    return text.replace(old, new, 1)

def note(event):
    return "StartupDiagnostics.note(StartupTrace.Event." + event + ");"

def transform(main, asset, native):
    # Only the V27 patched source is supported. Fail atomically before writing.
    main = edit(main, 'getWorkingDirectory();\n\t}\n\n\tprotected void checkPermission()',
        'StartupDiagnostics.begin();\n\t\tgetWorkingDirectory();\n\t}\n\n\tprotected void checkPermission()')
    main = edit(main, 'new AlertDialog.Builder(this).setMessage("ไม่สามารถสร้างโฟลเดอร์เกม").setPositiveButton("ปิด", (d,w) -> finish()).setCancelable(false).show();',
        note("STORAGE_FAILED") + '\n\t\t\tStartupDiagnostics.failure(this, "ไม่สามารถสร้างโฟลเดอร์เกม", path);')
    main = edit(main, 'data_directory = null;\n\t\tsetWorkingDir(path.getAbsolutePath());',
        note("STORAGE_READY") + '\n\t\tdata_directory = null;\n\t\tsetWorkingDir(path.getAbsolutePath());')
    main = edit(main, 'if (Integer.parseInt(reader.readLine()) == BuildConfig.VERSION_CODE) { next(); return; }',
        'if (Integer.parseInt(reader.readLine()) == BuildConfig.VERSION_CODE) { ' + note("CHECKPOINT_CURRENT") + ' next(); return; }')
    main = edit(main, 'copyCertificate();\n\t\tcopyAssets(working_dir, false);',
        note("COPY_REQUESTED") + '\n\t\tcopyCertificate();\n\t\tcopyAssets(working_dir, false);')
    main = edit(main, 'new android.app.AlertDialog.Builder(this).setMessage("เตรียมข้อมูลเกมไม่สำเร็จ: " + (data == null ? "" : data.getStringExtra("error"))).setPositiveButton("ปิด", (d,w) -> finish()).setCancelable(false).show();',
        note("ASSET_COPY_FAILED") + '\n\t\t\t\t\tStartupDiagnostics.failure(this, "เตรียมข้อมูลเกมไม่สำเร็จ: " + (data == null ? "" : data.getStringExtra("error")), StartupDiagnostics.gameDirectory(this));')
    main = edit(main, '\t\t\t\ttry {\n\t\t\t\t\tvar file = new File(getFilesDir(), "assets_copied");',
        '\t\t\t\t' + note("ASSET_COPY_OK") + '\n\t\t\t\ttry {\n\t\t\t\t\tvar file = new File(getFilesDir(), "assets_copied");')
    main = edit(main, 'wr.write("" + BuildConfig.VERSION_CODE);\n\t\t\t\t\t\t}', 'wr.write("" + BuildConfig.VERSION_CODE);\n\t\t\t\t\t\t}\n\t\t\t\t\t\t' + note("CHECKPOINT_WRITTEN"))
    main = edit(main, 'Log.e("EDOPro", "error when creating assets_copied file: " + e.getMessage());',
        note("CHECKPOINT_WRITE_FAILED") + '\n\t\t\t\t\tLog.e("EDOPro", "error when creating assets_copied file: " + e.getMessage());')
    main = edit(main, 'WindBot.initAndroid(working_directory + "/WindBot");',
        'WindBot.initAndroid(working_directory + "/WindBot");\n\t\t\t\t' + note("WINDBOT_INIT_OK"))
    main = edit(main, '} catch (Exception e) {\n\t\t\t\tuse_windbot = false;',
        '} catch (Exception e) {\n\t\t\t\t' + note("WINDBOT_INIT_FAILED") + '\n\t\t\t\tuse_windbot = false;')
    main = edit(main, 'intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_CLEAR_TASK);\n\t\tstartActivity(intent);',
        'intent.setFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_CLEAR_TASK);\n\t\t' + note("NATIVE_LAUNCH_REQUESTED") + '\n\t\tstartActivity(intent);')

    asset = edit(asset, 'static {\n\t\tSystem.loadLibrary("assetcopier");\n\t}',
        'private static final boolean ASSET_LOADER_OK;\n\tstatic {\n\t\tboolean loaded;\n\t\ttry { System.loadLibrary("assetcopier"); loaded = true; }\n\t\tcatch (LinkageError | SecurityException ignored) { loaded = false; }\n\t\tASSET_LOADER_OK = loaded;\n\t}')
    asset = edit(asset, 'super.onCreate(savedInstanceState);\n\t\tgetWindow()',
        'super.onCreate(savedInstanceState);\n\t\tif (!ASSET_LOADER_OK) {\n\t\t\t' + note("ASSET_LOADER_FAILED") +
        '\n\t\t\tsetResult(Activity.RESULT_CANCELED, new Intent().putExtra("error", "Asset copier load failed"));\n\t\t\tfinish(); return;\n\t\t}\n\t\t' + note("ASSET_LOADER_OK") + '\n\t\tgetWindow()')

    native = edit(native, '\t\tsuper.onCreate(savedInstanceState);\n\t\tfinal var ex',
        '\t\t' + note("NATIVE_LIBRARY_STATIC_LOAD_OK") + '\n\t\tsuper.onCreate(savedInstanceState);\n\t\t' + note("NATIVE_CREATE_RETURNED") + '\n\t\tfinal var ex')
    old = 'new AlertDialog.Builder(EpNativeActivity.this)\n\t\t\t\t\t\t\t.setTitle(message_context)\n\t\t\t\t\t\t\t.setMessage(message)\n\t\t\t\t\t\t\t.setPositiveButton("OK", (dialog, id) -> errorDialogReturn())\n\t\t\t\t\t\t\t.setCancelable(false)\n\t\t\t\t\t\t\t.show();'
    new = note("NATIVE_ERROR_DIALOG") + '\n\t\t\t\t\tStartupDiagnostics.attach(EpNativeActivity.this, new AlertDialog.Builder(EpNativeActivity.this)\n\t\t\t\t\t\t\t.setTitle(message_context)\n\t\t\t\t\t\t\t.setMessage(message)\n\t\t\t\t\t\t\t.setPositiveButton("OK", (dialog, id) -> errorDialogReturn())\n\t\t\t\t\t\t\t.setCancelable(false), StartupDiagnostics.gameDirectory(EpNativeActivity.this));'
    native = edit(native, old, new)
    return main, asset, native

def apply(root, source_revision):
    if not re.fullmatch(r"[0-9a-f]{40}", source_revision or ""):
        raise ValueError("Provide the exact public recovery source commit SHA")
    java = root / "src/main/java/io.github.edo9300.edopro"
    paths = [java / name for name in ("MainActivity.java", "AssetCopy.java", "EpNativeActivity.java")]
    extras = [java / name for name in ("StartupTrace.java", "StartupDiagnostics.java")]
    if any(p.exists() for p in extras):
        raise FileExistsError("Diagnostics already installed")
    values = transform(*(p.read_text(encoding="utf-8") for p in paths))
    # Validate all source anchors and destination preconditions before any edit.
    for p, text in zip(paths + extras, values + (TRACE, ANDROID.replace("__V27_PUBLIC_SOURCE_REVISION__", source_revision))):
        p.write_text(text, encoding="utf-8")
    print("Installed local failure-only diagnostics (no manifest change)")

def self_test():
    test = r'''package io.github.edo9300.edopro;
class StartupTraceTest {
    public static void main(String[] args) {
        StartupTrace trace = new StartupTrace();
        trace.note(StartupTrace.Event.STARTUP);
        for(int i=0;i<24;i++) trace.note(StartupTrace.Event.ASSET_COPY_FAILED);
        String report = trace.report();
        if(report.contains("STARTUP") || report.split("\n").length!=24) throw new AssertionError("bounded trace");
        trace.clear();
        if(!trace.report().isEmpty()) throw new AssertionError("clear");
        if(!"arm64-v8a".equals(StartupTrace.safeAbi("arm64-v8a")) ||
            !"unknown".equals(StartupTrace.safeAbi("private/path\nserial")) ||
            !"unknown".equals(StartupTrace.safeAbi(null))) throw new AssertionError("ABI allowlist");
        if(!"current".equals(StartupTrace.marker("27",27)) ||
            !"different".equals(StartupTrace.marker("26",27)) ||
            !"invalid".equals(StartupTrace.marker("27\nsecret",27)) ||
            !"invalid".equals(StartupTrace.marker("9999999999",27)) ||
            !"invalid".equals(StartupTrace.marker(null,27))) throw new AssertionError("marker allowlist");
        System.out.println("PASS diagnostics enum ring, ABI allowlist, checkpoint marker and clearing");
    }
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        source = ("import java.util.ArrayDeque;\n" +
                  test.replace("package io.github.edo9300.edopro;\n", "", 1) +
                  TRACE.replace("package io.github.edo9300.edopro;\nimport java.util.ArrayDeque;\n", "", 1))
        (p / "StartupTraceTest.java").write_text(source, encoding="utf-8")
        subprocess.run(["java", str(p/"StartupTraceTest.java")], check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", nargs="?", type=Path)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--source-revision", help="exact public recovery commit SHA (not a device identifier)")
    args = parser.parse_args()
    if args.self_test: self_test()
    if args.upstream: apply(args.upstream, args.source_revision)
    if not args.self_test and not args.upstream: parser.error("provide upstream or --self-test")
