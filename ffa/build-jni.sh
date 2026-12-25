#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
domain="$(realpath "$1")"; core="$(realpath "$2")"; lua="$(realpath "$3")"; out="$(realpath -m "$4")"
mkdir -p "$out"/{core,lua,classes}
test "$(git -C "$domain" rev-parse HEAD)" = 1e6940f98bc866483bb5dc6dabf7648849ac97e8
test "$(git -C "$core" rev-parse HEAD)" = efc21aa433b88cd35b7c37db4072a35c58d9d435
test "$(git -C "$lua" rev-parse HEAD)" = 75ea9ccbea7c4886f30da147fb67b693b2624c26
mapfile -t patches < <(find "$domain/packages/duel-server/domain-core/patches" -maxdepth 1 -name '[0-9][0-9][0-9][0-9]-*.patch' | LC_ALL=C sort)
git -C "$core" -c user.name="DMGX build" -c user.email="test@example.invalid" -c core.hooksPath=/dev/null -c commit.gpgsign=false am --quiet "${patches[@]}"
cxx="${CXX:-g++}"; export cxx core lua out
lua_files=(lapi lauxlib lbaselib lcode lcorolib lctype ldblib ldebug ldo ldump lfunc lgc linit liolib llex lmathlib lmem loadlib lobject lopcodes loslib lparser lstate lstring lstrlib ltable ltablib ltm lundump lutf8lib lvm lzio)
printf '%s\n' "${lua_files[@]}" | xargs -P3 -I'{}' bash -c '"$cxx" -std=c++17 -O1 -fPIC -fvisibility=hidden -I"$lua" -x c++ -c "$lua/$1.c" -o "$out/lua/$1.o"' _ '{}'
sources=(card duel effect field interpreter libcard libdebug libduel libeffect libgroup ocgapi operations playerop processor processor_visit scriptlib)
printf '%s\n' "${sources[@]}" | xargs -P3 -I'{}' bash -c '"$cxx" -std=c++17 -O1 -fPIC -fvisibility=hidden -fno-rtti -I"$core" -I"$lua" -c "$core/$1.cpp" -o "$out/core/$1.o"' _ '{}'
if [[ "${ANDROID_BUILD:-0}" == 1 ]]; then
  # Compiler is NDK target clang++; NDK sysroot supplies jni.h.
  "$cxx" -std=c++17 -O1 -shared -fPIC -fvisibility=hidden -I"$core" "$root/native/ffa_jni.cpp" "$out/core/"*.o "$out/lua/"*.o -static-libstdc++ -Wl,-z,max-page-size=16384 -Wl,-z,common-page-size=16384 -Wl,--exclude-libs,ALL -ldl -lm -o "$out/libdmgx_ffa.so"
  file "$out/libdmgx_ffa.so"
else
  "$cxx" -std=c++17 -O1 -shared -fPIC -fvisibility=hidden -I"$core" -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" "$root/native/ffa_jni.cpp" "$out/core/"*.o "$out/lua/"*.o -Wl,-Bsymbolic -ldl -lm -o "$out/libdmgx_ffa.so"
  javac -encoding UTF-8 -d "$out/classes" $(find "$root/java" -name '*.java')
  java -cp "$out/classes" io.github.edo9300.edopro.ffa.FfaPackTest
  java -Djava.library.path="$out" -cp "$out/classes" io.github.edo9300.edopro.ffa.FfaBridgeTest
  java -Djava.library.path="$out" -cp "$out/classes" io.github.edo9300.edopro.ffa.FfaPromptTest
  java -Djava.library.path="$out" -cp "$out/classes" io.github.edo9300.edopro.ffa.FfaWinTest
  keytool -genkeypair -alias dmgx -keyalg RSA -keysize 2048 -validity 2 -dname "CN=DMGX CI Room" -storetype PKCS12 -keystore "$out/ci-room.p12" -storepass dmgx-ci-only -keypass dmgx-ci-only -noprompt
  java -Djava.library.path="$out" -cp "$out/classes" io.github.edo9300.edopro.ffa.FfaLanTest "$out/ci-room.p12"
fi

