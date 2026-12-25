from pathlib import Path
import sys

root=Path(sys.argv[1])
p=root/"src/main/java/io.github.edo9300.edopro/MainActivity.java"
s=p.read_text(encoding="utf-8")

def replace(old,new):
    global s
    if s.count(old)!=1:
        raise RuntimeError("Unexpected source: "+old)
    s=s.replace(old,new,1)

def method(name, replacement):
    global s
    start=s.index(name)
    brace=s.index("{",start)
    depth=1
    end=brace+1
    # Pinned methods have no braces inside quoted text.
    while depth:
        if s[end]=="{": depth+=1
        elif s[end]=="}": depth-=1
        end+=1
    s=s[:start]+replacement+s[end:]

replace("Build.VERSION.SDK_INT > Build.VERSION_CODES.Q", "Build.VERSION.SDK_INT >= Build.VERSION_CODES.R")
replace("""if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
			if (wantsScopedStorage) {
				// we skip the permissions check as we need none
				getWorkingDirectory();
			} else {
				checkPermission();
			}
		} else {
			getWorkingDirectory();
		}""","getWorkingDirectory();")

# App-specific storage on all supported API levels: no general storage grant.
# Never reuse a legacy arbitrary path or erase the original EDOPro data.
method("public void getWorkingDirectory()", """public void getWorkingDirectory() {
		getDefaultPath();
	}""")
method("public void getDefaultPath()", """public void getDefaultPath() {
		File path = getExternalFilesDir("EDOPro");
		if (path == null) path = new File(getFilesDir(), "EDOPro");
		if ((!path.isDirectory() && !path.mkdirs()) || !path.canWrite()) {
			new AlertDialog.Builder(this).setMessage("ไม่สามารถสร้างโฟลเดอร์เกม").setPositiveButton("ปิด", (d,w) -> finish()).setCancelable(false).show();
			return;
		}
		data_directory = null;
		setWorkingDir(path.getAbsolutePath());
	}""")
# First install must copy assets; no skip path that marks empty assets as ready.
method("public void copyAssetsPrompt(final String working_dir)", """public void copyAssetsPrompt(final String working_dir) {
		changelog = false;
		var marker = new File(getFilesDir(), "assets_copied");
		var base = new File(working_dir);
		if (marker.isFile() && new File(base, "config").isDirectory() && new File(base, "script").isDirectory()) {
			try (var reader = new BufferedReader(new FileReader(marker))) {
				if (Integer.parseInt(reader.readLine()) == BuildConfig.VERSION_CODE) { next(); return; }
			} catch (Exception ignored) {}
		}
		copyCertificate();
		copyAssets(working_dir, false);
	}""")

p.write_text(s,encoding="utf-8")
manifest=root/"src/main/AndroidManifest.xml"
m=manifest.read_text(encoding="utf-8")
old='\t<uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" />\n'
if m.count(old)!=1: raise RuntimeError("permission manifest changed")
manifest.write_text(m.replace(old,""),encoding="utf-8")

# Dependency manifests can re-introduce READ_EXTERNAL_STORAGE. Use manifest
# merger remove markers rather than merely deleting the main manifest entry.
m=manifest.read_text(encoding="utf-8")
needle='\t<uses-permission android:name="android.permission.INTERNET" />'
assert m.count(needle)==1
remove_markers='\n'.join(
    '\t<uses-permission android:name="'+permission+'" tools:node="remove" />'
    for permission in ('android.permission.READ_EXTERNAL_STORAGE',
                       'android.permission.WRITE_EXTERNAL_STORAGE',
                       'android.permission.MANAGE_EXTERNAL_STORAGE')
)
m=m.replace(needle,needle+'\n'+remove_markers,1)
m=m.replace('\t\tandroid:preserveLegacyExternalStorage="true"\n','').replace('\t\tandroid:requestLegacyExternalStorage ="true"\n','')
manifest.write_text(m,encoding="utf-8")
# App cannot request broad storage permissions at startup or later.
s=p.read_text(encoding="utf-8")
old='new String[]{Manifest.permission.WRITE_EXTERNAL_STORAGE}'
assert s.count(old)==1
p.write_text(s.replace(old,'new String[]{}',1),encoding="utf-8")
# Set product display label while preserving rootProject.name and APK path.
gradle=root/"build.gradle"
g=gradle.read_text(encoding="utf-8")
old='manifestPlaceholders = [project: project.name]'
assert g.count(old)==1
gradle.write_text(g.replace(old,'manifestPlaceholders = [project: "DMGX DUEL V27"]',1),encoding="utf-8")
