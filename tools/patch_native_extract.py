# SPDX-License-Identifier: AGPL-3.0-or-later
"""Legacy WindBot Mono runtime needs extracted Android native libraries.
Observed on real API35 translated AVD: native loader opened monosgen from
base.apk!/lib, then old monodroid required the filesystem nativeLibraryDir
and exited before MainActivity with "cannot find libmonosgen-2.0.so".
Use supported AGP packaging DSL; preserve all existing native ELF alignment.
No storage permission granted. No provider removal or managed assembly changes.
"""
import pathlib
import sys

root=pathlib.Path(sys.argv[1])
p=root/"build.gradle"
s=p.read_text(encoding="utf-8")
old="android {\n"
new="""android {
    // The bundled legacy Mono/Embeddinator runtime opens .so files from
    // ApplicationInfo.nativeLibraryDir rather than only the APK ZIP path.
    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
    }
"""
if s.count(old)!=1 or "useLegacyPackaging" in s:
    raise ValueError("Unexpected or already modified Gradle source")
p.write_text(s.replace(old,new,1),encoding="utf-8")
print("Configured legacy native extraction via official AGP packaging DSL; no manifest permission changes")
