#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(realpath "$1")"; mkdir -p "$root"; cd "$root"
git clone --no-checkout https://github.com/edo9300/edopro.git client
git -C client checkout --detach a56b9bbb4b28ead5b69f2faf0040d35f9314982a
git -C client submodule update --init --recursive
test "$(git -C client/ocgcore rev-parse HEAD)" = 9a0c558c2d686542f7914a6d529fd7aa57746aed
test "$(git -C client/ocgcore/lua/src rev-parse HEAD)" = 6e22fedb74cf0c9b6656e9fce8b7331db847c605
curl --fail --location --retry 3 --output deps.7z https://github.com/edo9300/edopro-vcpkg-cache/releases/download/20261220/installed_x64-linux.7z
echo '880e7eb845204c5147fab76ca0685513f8b8a17ee608efe1b85a64dbc4c2952a  deps.7z' | sha256sum -c -
curl --fail --location --retry 3 --output premake.tar.gz https://github.com/premake/premake-core/releases/download/v5.0.0-beta2/premake-5.0.0-beta2-linux.tar.gz
echo '4186b8fd66b55df935280f55663c6e46fd568799d89b7ff6a3cfb20d58ff6224  premake.tar.gz' | sha256sum -c -
mkdir vcpkg
7z x -y -ovcpkg deps.7z > deps-extract.log
tar xf premake.tar.gz
python3 "$here/../tools/patch_replay.py" client
python3 "$here/prepare_synthetic_fixture.py" --out "$root/fixture"
python3 "$here/room_host_setup.py" --client "$root/client" --fixture "$root/fixture" --room "$root/room"
cd client
../premake5 gmake2 --architecture=x64 --no-direct3d --no-core=true --vcpkg-root="$root/vcpkg" --no-joystick=true | tee ../premake.log
make -Cbuild -j2 config=release_x64 ygoprodll ocgcoreshared > ../build.log 2>&1 || { tail -100 ../build.log; exit 5; }
find bin -name 'libocgcore.so' -type f -print
corelib="$(find bin -name 'libocgcore.so' -type f -print -quit)"
test -n "$corelib"; cp "$corelib" "$root/room/"
sha256sum bin/x64/release/ygoprodll "$root/room/libocgcore.so" | tee ../native-baseline-sha256.log
cd "$root"
python3 "$here/room_host_probe.py" --binary "$root/client/bin/x64/release/ygoprodll" --room "$root/room" --fixture "$root/fixture" --mode baseline | tee room-baseline.log
python3 "$here/../tools/patch_surrender_guard.py" client
python3 "$here/../tools/patch_surrender_guard.py" client
make -Cclient/build -j2 config=release_x64 ygoprodll > surrender-fixed-build.log 2>&1 || { tail -100 surrender-fixed-build.log; exit 6; }
sha256sum client/bin/x64/release/ygoprodll room/libocgcore.so | tee native-fixed-sha256.log
python3 "$here/room_host_probe.py" --binary "$root/client/bin/x64/release/ygoprodll" --room "$root/room" --fixture "$root/fixture" --mode fixed | tee room-fixed.log
python3 "$here/room_host_team.py" --binary "$root/client/bin/x64/release/ygoprodll" --room "$root/room" --fixture "$root/fixture" | tee room-team.log
python3 "$here/room_host_disconnect.py" --binary "$root/client/bin/x64/release/ygoprodll" --room "$root/room" --fixture "$root/fixture" | tee room-disconnect.log
git init windbot
git -C windbot remote add origin https://github.com/ProjectIgnis/windbot.git
git -C windbot fetch --depth 1 origin bffe6b62679c8b2fafea8f59740e03a132517da4
git -C windbot checkout --detach FETCH_HEAD
test "$(git -C windbot rev-parse HEAD)" = bffe6b62679c8b2fafea8f59740e03a132517da4
dotnet --version
dotnet build windbot/net8/WindBot.csproj -c Release -p:PublishAot=false --output "$root/windbot-host-bin" > windbot-build.log 2>&1 || { tail -100 windbot-build.log; exit 7; }
sha256sum windbot-host-bin/WindBot.dll | tee windbot-sha256.log
python3 "$here/room_host_windbot.py" --binary "$root/client/bin/x64/release/ygoprodll" --room "$root/room" --fixture "$root/fixture" --windbot-dll "$root/windbot-host-bin/WindBot.dll" --windbot-assets "$root/windbot" | tee room-windbot.log
