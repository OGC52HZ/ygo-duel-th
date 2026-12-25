from pathlib import Path
import sys
root = Path(sys.argv[1])
java = root / "src/main/java/io.github.edo9300.edopro"
def edit(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old,new in pairs:
        if s.count(old) != 1:
            raise RuntimeError(f"Unexpected source: {path}: {old}")
        s = s.replace(old,new,1)
    path.write_text(s,encoding="utf-8")
edit(root/"build.gradle", [
    ("minSdkVersion 16","minSdkVersion 28"),
    ("versionCode 21","versionCode 27"),
    ('versionName "41.0.2"','versionName "27.0"'),
    ("abiFilters 'armeabi-v7a', 'arm64-v8a', 'x86'","abiFilters 'arm64-v8a'")])
edit(java/"AssetCopy.java", [
    ("BuildFolderList();\n\t\t\tBuildFileList();","try {\n\t\t\tBuildFolderList();\n\t\t\tBuildFileList();\n\t\t\t} catch (RuntimeException e) { return e.toString(); }\n\t\t\tif (!isUpdate && m_filenames.isEmpty()) return \"Missing asset manifest\";"),
    ('else\n\t\t\t\t\tLog.e("AssetCopy", "Copying file: " + m_tocopy.get(i));','else\n\t\t\t\t\treturn "Failed to copy: " + filename;'),
    ('setResult(Activity.RESULT_CANCELED, returnIntent);','returnIntent.putExtra("error", result);\n\t\t\tsetResult(result.isEmpty() ? Activity.RESULT_OK : Activity.RESULT_CANCELED, returnIntent);'),
    ('e.printStackTrace();','throw new IllegalStateException(e);') ] if False else [
    ("BuildFolderList();\n\t\t\tBuildFileList();","try {\n\t\t\tBuildFolderList();\n\t\t\tBuildFileList();\n\t\t\t} catch (RuntimeException e) { return e.toString(); }\n\t\t\tif (!isUpdate && m_filenames.isEmpty()) return \"Missing asset manifest\";"),
    ('else\n\t\t\t\t\tLog.e("AssetCopy", "Copying file: " + m_tocopy.get(i));','else\n\t\t\t\t\treturn "Failed to copy: " + filename;'),
    ('setResult(Activity.RESULT_CANCELED, returnIntent);','returnIntent.putExtra("error", result);\n\t\t\tsetResult(result.isEmpty() ? Activity.RESULT_OK : Activity.RESULT_CANCELED, returnIntent);')])
edit(java/"MainActivity.java", [
    ("case COPY_ASSETS: {","case COPY_ASSETS: {\n\t\t\t\tif (resultCode != Activity.RESULT_OK) {\n\t\t\t\t\tnew android.app.AlertDialog.Builder(this).setMessage(\"เตรียมข้อมูลเกมไม่สำเร็จ: \" + (data == null ? \"\" : data.getStringExtra(\"error\"))).setPositiveButton(\"ปิด\", (d,w) -> finish()).setCancelable(false).show();\n\t\t\t\t\treturn;\n\t\t\t\t}")])
