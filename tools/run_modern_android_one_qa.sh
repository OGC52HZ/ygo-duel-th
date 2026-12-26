#!/usr/bin/env bash
# One bounded original UI test on an existing free GitHub runner.
# Script file, NOT bash -s/heredoc: external SDK/adb processes cannot consume
# the remaining script from stdin. Parent additionally requires real evidence.
set -euo pipefail
api=$1;out=$2;image=$3;avd=$4;sdk=$5;fixture=$6
[[ "$api" =~ ^(30|31|32|34|35|36)$ ]]
test -f "$fixture"
mkdir -p "$out"
yes | timeout 240 "$sdk/sdkmanager" --install "$image" || test -f "$ANDROID_HOME/system-images/android-$api/google_apis/x86_64/system.img"
echo no | timeout 90 "$sdk/avdmanager" create avd --force --name "$avd" --device pixel --package "$image" --path "$ANDROID_AVD_HOME/$avd.avd"
grep -E '^hw.lcd.(width|height|density)' "$ANDROID_AVD_HOME/$avd.avd/config.ini" | tee "$out/avd-display.txt"
grep -q '^hw.lcd.width=1080$' "$out/avd-display.txt"
grep -q '^hw.lcd.height=1920$' "$out/avd-display.txt"
test -f "$ANDROID_AVD_HOME/$avd.ini"
"$ANDROID_HOME/emulator/emulator" -avd "$avd" -port 5554 -memory 4096 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -accel on -camera-back none -camera-front none </dev/null > "$RUNNER_TEMP/emulator-$api.log" 2>&1 &
emu_pid=$!
trap 'if [ "${DMGX_QA_SOUND_NONE:-0}" = 1 ]; then timeout 8 adb -s emulator-5554 shell run-as io.github.ogc52hz.dmgxduel cat /storage/emulated/0/Android/data/io.github.ogc52hz.dmgxduel/files/EDOPro/config/system.conf 2>/dev/null | grep -Ei "^sound_backend[[:space:]]*=[[:space:]]*none[[:space:]]*$" > "$out/sound-backend-control.txt" || true; fi; grep -E "^ERROR |^FATAL |Boot completed" "$RUNNER_TEMP/emulator-$api.log" | tail -40 > "$out/emulator-status.txt" || true; timeout 8 adb -s emulator-5554 emu kill >/dev/null 2>&1 || true; kill "$emu_pid" 2>/dev/null || true; sleep 2; kill -KILL "$emu_pid" 2>/dev/null || true; wait "$emu_pid" 2>/dev/null || true' EXIT
sleep 5
kill -0 "$emu_pid"
timeout 240 adb -s emulator-5554 wait-for-device </dev/null
ready=0
for i in $(seq 1 120); do
  if [ "$(timeout 6 adb -s emulator-5554 shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ]; then ready=1; break; fi
  sleep 2
done
test "$ready" = 1
adb -s emulator-5554 shell input keyevent 82
adb -s emulator-5554 shell wm dismiss-keyguard || true
adb -s emulator-5554 shell wm size 1024x640
adb -s emulator-5554 shell wm density 160
{ adb -s emulator-5554 shell wm size; adb -s emulator-5554 shell wm density; } | tee "$out/wm-display.txt"
{
 adb -s emulator-5554 shell getprop ro.build.version.sdk
 adb -s emulator-5554 shell getprop ro.product.cpu.abilist
 adb -s emulator-5554 shell getconf PAGE_SIZE
 adb -s emulator-5554 shell getprop ro.build.fingerprint
 echo 'Translated ARM64, NOT physical phone'
} | tee "$out/boot.txt"
test "$(adb -s emulator-5554 shell getprop ro.build.version.sdk | tr -d '\r')" = "$api"
test "$(adb -s emulator-5554 shell getconf PAGE_SIZE | tr -d '\r')" = 4096
abi="$(adb -s emulator-5554 shell getprop ro.product.cpu.abilist | tr -d '\r')"
grep -qw arm64-v8a <<< "${abi//,/ }"
timeout 300 /usr/bin/python3 -u tools/android_windbot_modern_qa.py run --serial emulator-5554 --api "$api" --page 4096 --apk "$fixture" --out "$out" </dev/null 2>&1 | tee "$out/runtime.txt"
if [ "${DMGX_QA_SOUND_NONE:-0}" = 1 ]; then
  timeout 8 adb -s emulator-5554 shell run-as io.github.ogc52hz.dmgxduel cat /storage/emulated/0/Android/data/io.github.ogc52hz.dmgxduel/files/EDOPro/config/system.conf 2>/dev/null | grep -Ei '^sound_backend[[:space:]]*=[[:space:]]*none[[:space:]]*
echo "Verified actual evidence for API$api"
 > "$out/sound-backend-control.txt"
  test -s "$out/sound-backend-control.txt"
fi
python3 tools/check_modern_android_matrix_evidence.py "$api" "$out"
echo "Verified actual evidence for API$api"
