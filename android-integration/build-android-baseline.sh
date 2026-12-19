#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
android="$1"
cd "$android"
# Keep the uploaded Android revision and its own gitlink unless explicitly reported.
test "$(git rev-parse HEAD)" = 36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5
git submodule status --recursive
git apply --check "$here/android-isolation.patch"
git apply "$here/android-isolation.patch"
# The optional audio extension is isolated from core rules and network protocol.
# The patched source is exactly the gitlink used by the Android revision.
if [ "${DMGX_VOICE:-0}" = 1 ]; then
 test "$(git -C deps/edopro rev-parse HEAD)" = a56b9bbb4b28ead5b69f2faf0040d35f9314982a
 git -C deps/edopro apply --check "$here/../audio-integration/voice-events.patch"
 git -C deps/edopro apply "$here/../audio-integration/voice-events.patch"
 git apply --check "$here/importer/import-ui.patch"
 git apply "$here/importer/import-ui.patch"
 cp "$here/importer/ZipGameImport.java" "$here/importer/SnapshotConfig.java" "$here/importer/GameFileTransfer.java" "$here/importer/GameFilesActivity.java" src/main/java/io.github.edo9300.edopro/
 javac -encoding UTF-8 -d /tmp/dmgx-import-test "$here/importer/ZipGameImport.java" "$here/importer/GameFileTransfer.java" "$here/importer/ZipGameImportTest.java"
 java -cp /tmp/dmgx-import-test io.github.edo9300.edopro.ZipGameImportTest
fi
if [ "${DMGX_FFA:-0}" = 1 ]; then
 test "${DMGX_VOICE:-0}" = 1
 git apply --check "$here/ffa/android/ffa-ui.patch"
 git apply "$here/ffa/android/ffa-ui.patch"
 mkdir -p src/main/java/io.github.edo9300.edopro/ffa
 cp "$here/ffa/java/io/github/edo9300/edopro/ffa/"{NativeFfa,FfaPrompt,FfaLan,FfaCueCatalog}.java "$here/ffa/android/"*.java src/main/java/io.github.edo9300.edopro/ffa/
fi
artifact=DMGX-Compatibility-Preview-arm64
if [ "${DMGX_VOICE:-0}" = 1 ]; then artifact=DMGX-Voice-Preview-arm64; fi
if [ "${DMGX_FFA:-0}" = 1 ]; then artifact=DMGX-Direct-FFA-2D-Voice-Lab-arm64; fi
# Build one ABI for modern ARM64 Android phones first. Do not bundle user's assets.
python3 - <<'PY'
from pathlib import Path
import os
p=Path("build.gradle")
s=p.read_text().replace("abiFilters 'armeabi-v7a', 'arm64-v8a', 'x86'","abiFilters 'arm64-v8a'").replace('DM + GX Multiplayer Lab - BASELINE','DM + GX DUEL - Compatibility Preview')
if os.environ.get("DMGX_VOICE")=="1": s=s.replace("DM + GX DUEL - Compatibility Preview","DM + GX DUEL - Voice Preview")
if os.environ.get("DMGX_FFA")=="1": s=s.replace("DM + GX DUEL - Voice Preview","DM + GX DUEL - FFA 2D Direct Lab").replace("minSdkVersion 16","minSdkVersion 26")
p.write_text(s)
PY
if [ ! -d deps/edopro/ocgcore ] && [ -f deps/edopro/subprojects/ocgcore/Android.mk ]; then
 ln -s subprojects/ocgcore deps/edopro/ocgcore
fi
mkdir -p libs src/main/assets/defaults src/main/assets/update
# Public WindBot binary dependency, not the user's private archive.
curl --fail --retry 3 --location -o libs/libWindbot.aar https://github.com/ProjectIgnis/windbot/releases/download/20250412/libWindbot.aar
# Default license notice from the upstream repository.
cp COPYING src/main/assets/defaults/COPYING.txt
# Font dependency only (open font license). No card images, game skin or card texts bundled.
curl --fail --retry 3 --location -o NotoSansJP-Regular.otf https://raw.githubusercontent.com/ProjectIgnis/Distribution/master/fonts/NotoSansJP-Regular.otf
lua5.3 ci/bin2c.lua NotoSansJP-Regular.otf deps/edopro/gframe/CGUITTFont/bundled_font.cpp
printf 'sdk.dir=%s\n' "$ANDROID_HOME" > local.properties
printf '\norg.gradle.jvmargs=-Xmx4096M\n' >> gradle.properties
# NDK specified by source repository; keep original core API.
ndk="$ANDROID_HOME/ndk/21.4.7075529"
"$ndk/ndk-build" -j3 APP_ABI=arm64-v8a USE_BUNDLED_FONT=1 APP_OPTIM=debug
test -f libs/arm64-v8a/libEDOProClient.so
test -f libs/arm64-v8a/libocgcore.so
if [ "${DMGX_FFA:-0}" = 1 ]; then
 # Separate candidate library; the legacy engine above stays intact.
 ANDROID_BUILD=1 CXX="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android26-clang++" \
  bash "$here/ffa/build-jni.sh" "$here/../candidate" "$here/../candidate-core" "$here/../candidate-lua" /tmp/ffa-android
 install -m 644 /tmp/ffa-android/libdmgx_ffa.so libs/arm64-v8a/libdmgx_ffa.so
fi
cp libs/arm64-v8a/libocgcore.so src/main/assets/defaults/libocgcorev8.so
# Build indexes expected by asset-copy code; no shared or original data directory.
(cd src/main/assets/defaults; find . -mindepth 1 -type d -printf '%P\n' > ../index.txt; find . -mindepth 1 -printf '%P\n' > ../filelist.txt)
touch src/main/assets/{indexu.txt,filelistu.txt}
./gradlew --no-daemon assembleDebug
APK="$(find build/outputs/apk/debug -name '*.apk' -print -quit)"
test -s "$APK"
mkdir -p "$here/artifact"
cp "$APK" "$here/artifact/$artifact.apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify --verbose --print-certs "$here/artifact/$artifact.apk"
"$ANDROID_HOME/build-tools/36.0.0/aapt" dump badging "$here/artifact/$artifact.apk" | head -40
unzip -l "$here/artifact/$artifact.apk" | grep -E 'lib/arm64-v8a/|assets/defaults/'
sha256sum "$here/artifact/$artifact.apk"
