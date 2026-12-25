from pathlib import Path
import sys
p=Path(sys.argv[1])/"src/main/java/io.github.edo9300.edopro/MainActivity.java"
s=p.read_text()
def replace(old,new):
    global s
    if s.count(old)!=1:
        raise RuntimeError("Unexpected source: "+old)
    s=s.replace(old,new,1)
replace("Build.VERSION.SDK_INT > Build.VERSION_CODES.Q","Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q")
replace('path = new File(getExternalFilesDir("EDOPro").getPath());','File external = getExternalFilesDir("EDOPro");\n\t\t\tpath = external != null ? external : new File(getFilesDir(), "EDOPro");')
replace('if (resultCode == Activity.RESULT_CANCELED) {\n\t\t\t\t\tbreak;\n\t\t\t\t}\n\n\t\t\t\tvar uri = data.getData();','if (resultCode != Activity.RESULT_OK || data == null || data.getData() == null) {\n\t\t\t\t\tgetDefaultPath();\n\t\t\t\t\tbreak;\n\t\t\t\t}\n\n\t\t\t\tvar uri = data.getData();')
p.write_text(s)
