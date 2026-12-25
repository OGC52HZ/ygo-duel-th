from pathlib import Path
import sys

root = Path(sys.argv[1])
java = root / "src/main/java/io.github.edo9300.edopro"

def edit(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if s.count(old) != 1:
            raise RuntimeError(f"Unexpected source: {path}: {old}")
        s = s.replace(old, new, 1)
    path.write_text(s, encoding="utf-8")

edit(root/"build.gradle", [
    ("minSdkVersion 16", "minSdkVersion 28"),
    ("versionCode 21", "versionCode 27"),
    ('versionName "41.0.2"', 'versionName "27.0"'),
    ('applicationId "io.github.edo9300.edopro"', 'applicationId "io.github.ogc52hz.dmgxduel"'),
    ("abiFilters 'armeabi-v7a', 'arm64-v8a', 'x86'", "abiFilters 'arm64-v8a'")])
edit(root/"jni/Application.mk", [
    ("APP_ABI := armeabi-v7a arm64-v8a x86 #x86_64", "APP_ABI := arm64-v8a"),
    ("APP_PLATFORM := android-16", "APP_PLATFORM := android-28")])
edit(root/"deps/copy-assets/Android.mk", [
    ("LOCAL_LDLIBS := -llog -landroid", "LOCAL_LDLIBS := -llog -landroid\nLOCAL_LDFLAGS += -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384")])

edit(java/"AssetCopy.java", [
    ("BuildFolderList();\n\t\t\tBuildFileList();", "try {\n\t\t\t\tBuildFolderList();\n\t\t\t\tBuildFileList();\n\t\t\t} catch (RuntimeException e) { return e.toString(); }\n\t\t\tif (m_filenames.isEmpty()) return \"Missing or empty asset manifest\";"),
    ('else\n\t\t\t\t\tLog.e("AssetCopy", "Copying file: " + m_tocopy.get(i));', 'else\n\t\t\t\t\treturn "Failed to copy: " + filename;'),
    ('setResult(Activity.RESULT_CANCELED, returnIntent);','returnIntent.putExtra("error", result);\n\t\t\tsetResult(result.isEmpty() ? Activity.RESULT_OK : Activity.RESULT_CANCELED, returnIntent);'),
    ('m_ProgressBar.setMax(m_tocopy.size());', 'runOnUiThread(() -> m_ProgressBar.setMax(m_tocopy.size()));')])
edit(java/"MainActivity.java", [
    ("case COPY_ASSETS: {", "case COPY_ASSETS: {\n\t\t\t\tif (resultCode != Activity.RESULT_OK) {\n\t\t\t\t\tnew android.app.AlertDialog.Builder(this).setMessage(\"เตรียมข้อมูลเกมไม่สำเร็จ: \" + (data == null ? \"\" : data.getStringExtra(\"error\"))).setPositiveButton(\"ปิด\", (d,w) -> finish()).setCancelable(false).show();\n\t\t\t\t\treturn;\n\t\t\t\t}"),
    ('var wr = new FileWriter(file);\n\t\t\t\t\t\twr.write("" + BuildConfig.VERSION_CODE);\n\t\t\t\t\t\twr.flush();', 'try (var wr = new FileWriter(file)) {\n\t\t\t\t\t\t\twr.write("" + BuildConfig.VERSION_CODE);\n\t\t\t\t\t\t}')])

# Native copier must handle a missing asset before fopen/AAsset_read.
edit(root/"deps/copy-assets/copy.c", [
    ("free(source_asset);\n\tFILE* out = fopen(out_filename, \"wb\");",
     "free(source_asset);\n\tif(!asset) { LOGE(\"missing APK asset for %s\\\\n\", out_filename); free(out_filename); return JNI_FALSE; }\n\tFILE* out = fopen(out_filename, \"wb\");"),
    ("on_error:\n\tfclose(out);", "on_error:\n\tif(nread < 0) ret = JNI_FALSE;\n\tif(fclose(out) != 0) ret = JNI_FALSE;")])
