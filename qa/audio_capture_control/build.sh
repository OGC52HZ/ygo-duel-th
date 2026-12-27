#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$1"; key="$2"
bt="$ANDROID_HOME/build-tools/36.0.0"; jar="$ANDROID_HOME/platforms/android-36/android.jar"
mkdir -p "$out/classes" "$out/dex"
javac -source 8 -target 8 -bootclasspath "$jar" -d "$out/classes" "$here/MainActivity.java"
"$bt/d8" --lib "$jar" --min-api 28 --output "$out/dex" "$out/classes/io/github/ogc52hz/audiocaptureqa/"*.class
"$bt/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -F "$out/unsigned.apk"
(cd "$out/dex" && zip -q "$out/unsigned.apk" classes.dex)
"$bt/zipalign" -f 4 "$out/unsigned.apk" "$out/aligned.apk"
"$bt/apksigner" sign --ks "$key" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$out/control.apk" "$out/aligned.apk"
"$bt/apksigner" verify --verbose "$out/control.apk"
"$bt/zipalign" -c 4 "$out/control.apk"
