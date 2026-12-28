#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Local-only internal QA code base. Does not install SDK, accept agreements,
# sign production, upload, copy a private asset pack, or modify the original repo.
set -euo pipefail
[[ $# == 2 ]] || { echo "usage: $0 <new-disposable-work-directory> <expected-project-commit>" >&2; exit 2; }
source_root="$(cd "$(dirname "$0")/.." && pwd)"
work="$(realpath -m "$1")"
expected="$2"
[[ "$expected" =~ ^[0-9a-f]{40}$ ]]
[[ ! -e "$work" ]] || { echo "Refusing existing build directory" >&2; exit 2; }
: "${ANDROID_HOME:?Set an already-authorized installed Android SDK path}"
: "${JAVA_HOME:?Set installed free JDK 17 path}"
: "${DOTNET_ROOT:?Set installed free .NET SDK path}"
export PATH="$JAVA_HOME/bin:$DOTNET_ROOT:$ANDROID_HOME/platform-tools:$PATH"
export OS_NAME=linux USE_BUNDLED_FONT=1
for c in git curl python3 g++ make cmake ninja ffmpeg unzip tar dpkg-deb sha256sum javac java dotnet; do
  command -v "$c" >/dev/null || { echo "Missing prerequisite: $c" >&2; exit 2; }
done
test -f "$ANDROID_HOME/platforms/android-36/android.jar"
test -x "$ANDROID_HOME/build-tools/36.0.0/apksigner"
test -x "$ANDROID_HOME/build-tools/36.0.0/zipalign"
ndk="$ANDROID_HOME/ndk/28.2.13676358"
test -x "$ndk/ndk-build"
grep -Fx 'Pkg.Revision = 28.2.13676358' "$ndk/source.properties"
javac -version 2>&1 | grep -E '^javac 17\.'
dotnet --list-sdks | grep -E '^10\.0\.405 '
python3 - <<'PY'
import fontTools
assert fontTools.__version__=='4.61.1'
PY
test "$(git -C "$source_root" rev-parse HEAD)" = "$expected"
git -C "$source_root" diff --quiet
git -C "$source_root" diff --cached --quiet
mkdir -p "$work"
export RUNNER_TEMP="$work/tmp" GRADLE_USER_HOME="$work/gradle-user-home"
mkdir -p "$RUNNER_TEMP" "$GRADLE_USER_HOME"
git clone --quiet --local --no-hardlinks "$source_root" "$work/project"
cd "$work/project"
git checkout --detach "$expected"
mkdir -p qa-evidence
# All work occurs in this disposable source copy; no private runtime pack.
fetch_pin() {
  local repo="$1" rev="$2" dest="$3"
  shift 3
  mkdir -p "$dest"
  test -z "$(ls -A "$dest")"
  git -C "$dest" init -q
  git -C "$dest" remote add origin "https://github.com/$repo.git"
  if [[ $# -gt 0 ]]; then
    git -C "$dest" config remote.origin.promisor true
    git -C "$dest" config remote.origin.partialclonefilter blob:none
    git -C "$dest" sparse-checkout set --no-cone "$@"
    git -C "$dest" fetch --depth 1 --filter=blob:none origin "$rev"
  else
    git -C "$dest" fetch --depth 1 origin "$rev"
  fi
  git -C "$dest" checkout --detach FETCH_HEAD
  test "$(git -C "$dest" rev-parse HEAD)" = "$rev"
  echo "Pinned $repo $rev" | tee -a qa-evidence/local-source-pins.txt
}
fetch_pin edo9300/edopro-android 36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5 upstream \
 '/LICENSE' '/COPYING' '/.gitmodules' '/jni/' '/deps/' '/build.gradle' '/settings.gradle' '/gradle.properties' '/gradlew' '/gradle/' '/src/main/AndroidManifest.xml' '/src/main/java/' '/src/main/res/' '!/src/main/res/raw/'
fetch_pin edo9300/edopro a56b9bbb4b28ead5b69f2faf0040d35f9314982a upstream/deps/edopro \
 '/LICENSE' '/COPYING' '/.gitmodules' '/gframe/' '/notices/' '/ocgcore'
fetch_pin edo9300/ygopro-core 9a0c558c2d686542f7914a6d529fd7aa57746aed upstream/deps/edopro/ocgcore
git -C upstream/deps/edopro/ocgcore submodule update --init --recursive --depth 1
test "$(git -C upstream/deps/edopro/ocgcore/lua/src rev-parse HEAD)" = 6e22fedb74cf0c9b6656e9fce8b7331db847c605
fetch_pin kcat/openal-soft f5e0eef34db3a3ab94b61a2f99f84f078ba947e7 deps-openal
fetch_pin xiph/ogg bada45718453ac27b56773ae663f7e65112f6a6e deps-ogg
fetch_pin xiph/vorbis d22c3ab5f633460abc2532feee60ca0892134cbf deps-vorbis
fetch_pin xiph/flac f764434a39e8a8715d5871bb263189e5a7298280 deps-flac
fetch_pin edo9300/irrlicht1-8-4 2d34ef898e59f5c0165b4bd13bd26d5c4e8756b5 deps-irr \
 '/LICENSE' '/COPYING' '/include/' '/source/Irrlicht/'
fetch_pin ProjectIgnis/windbot bffe6b62679c8b2fafea8f59740e03a132517da4 windbot
fetch_pin DuelingDomain/dueling-domain-engine 1e6940f98bc866483bb5dc6dabf7648849ac97e8 candidate \
 '/packages/duel-server/domain-core/patches/'
fetch_pin edo9300/ygopro-core efc21aa433b88cd35b7c37db4072a35c58d9d435 candidate-core
fetch_pin lua/lua 75ea9ccbea7c4886f30da147fb67b693b2624c26 candidate-lua
fetch_pin freetype/freetype fbbcf50367403a6316a013b51690071198962920 deps-ft
fetch_pin libevent/libevent 4c908dde58ef780eeefcc9df4db3063ca62ea862 deps-event

bash qa/openal_android/build.sh deps-openal "$ANDROID_HOME" "$RUNNER_TEMP/openal-qa" 2>&1 | tee qa-evidence/openal-build.log
python3 "$GTO_LOCAL_PINS" sfaudio
bash qa/sfaudio_android/build-local-QA-only.sh upstream upstream/deps/edopro deps-ogg deps-vorbis deps-flac "$RUNNER_TEMP/openal-qa" "$ANDROID_HOME" "$RUNNER_TEMP/sfaudio-qa" 2>&1 | tee qa-evidence/sfaudio-build.log
bash qa/irr_android/build.sh deps-irr "$ANDROID_HOME" "$RUNNER_TEMP/irr-qa" 2>&1 | tee qa-evidence/irr-build.log
bash qa/sqlite_android/build.sh "$ANDROID_HOME" "$RUNNER_TEMP/sqlite-qa" 2>&1 | tee qa-evidence/sqlite-build.log
python3 "$GTO_LOCAL_PINS" source
python3 tools/patch_source_dependency_wiring_LOCAL_QA.py upstream "$RUNNER_TEMP/sfaudio-qa" "$RUNNER_TEMP/irr-qa" "$RUNNER_TEMP/sqlite-qa"
python3 tests/test_ftevent_source_wiring.py
bash qa/ft_event_android/build.sh deps-ft deps-event "$ANDROID_HOME" "$RUNNER_TEMP/ftevent-qa" 2>&1 | tee qa-evidence/ftevent-build.log
python3 "$GTO_LOCAL_PINS" ftevent
python3 tools/patch_ftevent_source_wiring_LOCAL_QA.py upstream deps-ft deps-event "$RUNNER_TEMP/ftevent-qa"
mkdir -p upstream/src/main/assets/licenses/source-built-ftevent
cp -a "$RUNNER_TEMP/ftevent-qa/assets/licenses/." upstream/src/main/assets/licenses/source-built-ftevent/
python3 tests/test_windbot_deck_aliases.py --windbot windbot --client upstream/deps/edopro
python3 tools/patch_windbot_deck_aliases.py upstream
python3 tools/patch_client_looper.py upstream
g++ -std=c++17 -O2 -I upstream/deps/edopro/gframe tests/test_bufferio_utf16.cpp -o "$RUNNER_TEMP/bufferio-original"
"$RUNNER_TEMP/bufferio-original" > qa-evidence/bufferio-original.log
python3 tools/patch_client_utf16_traits.py upstream
g++ -std=c++17 -O2 -DDMGX_NEW_TRAITS -I upstream/deps/edopro/gframe tests/test_bufferio_utf16.cpp -o "$RUNNER_TEMP/bufferio-patched"
"$RUNNER_TEMP/bufferio-patched" > qa-evidence/bufferio-patched.log
cmp qa-evidence/bufferio-original.log qa-evidence/bufferio-patched.log
for patch in patch_side_multiset patch_startup patch_storage patch_native_extract patch_voice patch_replay patch_surrender_guard; do
  python3 "tools/$patch.py" upstream
done
python3 ffa/install-module.py upstream
python3 tools/patch_diagnostics.py upstream --source-revision "$expected"
python3 tools/patch_picture_import.py upstream
python3 tools/patch_asset_repair.py upstream
python3 tools/patch_gto_native_branding.py upstream
mkdir -p "$RUNNER_TEMP/noto-deb" qa-evidence/font upstream/src/main/assets/defaults upstream/src/main/assets/update
touch upstream/src/main/assets/{index.txt,filelist.txt,indexu.txt,filelistu.txt}
curl --fail --retry 2 --location https://deb.debian.org/debian/pool/main/f/fonts-noto/fonts-noto-core_20201225-2_all.deb -o "$RUNNER_TEMP/noto.deb"
echo "97978d09b68445fcf85342b106cd2e812d7813e3d5626f9884a5f344c3a55973  $RUNNER_TEMP/noto.deb" | sha256sum -c -
dpkg-deb --fsys-tarfile "$RUNNER_TEMP/noto.deb" | tar -x -C "$RUNNER_TEMP/noto-deb" ./usr/share/fonts/truetype/noto/NotoSans-Regular.ttf ./usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf ./usr/share/doc/fonts-noto-core/copyright
python3 tools/patch_bundled_thai_font.py upstream "$RUNNER_TEMP/noto-deb" qa-evidence/font
python3 tools/patch_gto_branding.py upstream
python3 tools/patch_gto_android_icon.py upstream
git -C upstream diff --check
git -C upstream/deps/edopro diff --check
(cd upstream && "$ndk/ndk-build" -j2 APP_ABI=arm64-v8a APP_PLATFORM=android-28 APP_STL=c++_static APP_OPTIM=release APP_STRIP_MODE=none APP_LDFLAGS='-Wl,-z,max-page-size=16384,-z,common-page-size=16384') 2>&1 | tee qa-evidence/native-client-build.log
python3 "$GTO_LOCAL_PINS" modern
bash tools/build_modern_aot_base_LOCAL_QA.sh upstream windbot candidate candidate-core candidate-lua 2>&1 | tee qa-evidence/aot-base-build.log
apk="$PWD/upstream/build/outputs/apk/debug/EDOPro-debug.apk"
test -f "$apk"
sha256sum "$apk" | tee qa-evidence/local-base-sha.txt
echo "Local code-only signed-debug base for PRIVATE QA, not release. No private resources merged, no device test."
echo "Code base: $apk"
echo "Same-run native directory: $PWD/upstream/libs/arm64-v8a"
