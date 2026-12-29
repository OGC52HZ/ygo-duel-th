#!/usr/bin/env bash
set -euo pipefail
[[ ${GTO_ANDROID_SDK_TERMS_ACCEPTED:-} == yes ]] || { echo "SDK terms must be accepted by the owner before using this local-only recipe" >&2; exit 2; }
[[ $# == 1 ]] || { echo "usage: $0 <new-toolchain-dir>" >&2; exit 2; }
[[ ! -e "$1" ]] || { echo "Refusing existing toolchain directory" >&2; exit 2; }
mkdir -p "$1"
cd "$1"
mkdir -p downloads home sdk/{platforms,build-tools,ndk}
fetch() {
 local url="$1" dest="$2" expected="$3" alg="$4"
 curl -fLsS --retry 2 --connect-timeout 20 --max-time 1200 "$url" -o "downloads/$dest"
 echo "$expected  downloads/$dest" | "$alg" -c -
}
fetch https://dl.google.com/android/repository/android-ndk-r28c-linux.zip ndk.zip dfb20d396df28ca02a8c708314b814a4d961dc9074f9a161932746f815aa552f sha256sum &
p1=$!
fetch https://builds.dotnet.microsoft.com/dotnet/Sdk/10.0.405/dotnet-sdk-10.0.405-linux-x64.tar.gz dotnet.tar.gz 04194d97c08e371b9a91fa0617ad23dc6b228d3f7c776201c01af1433d569f95f3f30c88c6617c3bbc70f54eb8b4c4333a8b02bdb3ec80fb684dce54e2a37da5 sha512sum &
p2=$!
fetch 'https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.21.1%2B2/OpenJDK17U-jdk_x64_linux_hotspot_17.0.21.1_2.tar.gz' temurin.tar.gz 0b0ac5eab6db6abaec68c9913bcddb31321e5da411c45073d520d9c125e6f7b4 sha256sum &
p3=$!
fetch https://dl.google.com/android/repository/platform-36_r02.zip platform.zip 37607369a28c5b640b3a7998868d45898ebcb777565a0e85f9acf36f29631d2e sha256sum
fetch https://dl.google.com/android/repository/build-tools_r36_linux.zip buildtools.zip 5d9ac77fb6ff43d9da518a337b4fcf8f9097113df531d99ccefe80ef7ce8250b sha256sum
fetch https://dl.google.com/android/repository/platform-tools_r37.0.3-linux.zip platformtools.zip 214548146cadb2ca3508143d8a1d4be4c59de5bb837253e3ede89ed74cf450d1 sha256sum
fetch https://github.com/Kitware/CMake/releases/download/v3.31.6/cmake-3.31.6-linux-x86_64.tar.gz cmake.tar.gz 5a1133ff103c71eb5120e2cc3de922733e7d8a26a98ae716397e8676adb367bf sha256sum
fetch https://github.com/ninja-build/ninja/releases/download/v1.13.2/ninja-linux.zip ninja.zip 5749cbc4e668273514150a80e387a957f933c6ed3f5f11e03fb30955e2bbead6 sha256sum
wait "$p1"; wait "$p2"; wait "$p3"
mkdir -p stage/build-tools dotnet jdk17 cmake-3.31.6 ninja-1.13.2
unzip -q downloads/ndk.zip -d sdk/ndk
mv sdk/ndk/android-ndk-r28c sdk/ndk/28.2.13676358
unzip -q downloads/platform.zip -d sdk/platforms
unzip -q downloads/buildtools.zip -d stage/build-tools
mv stage/build-tools/android-16 sdk/build-tools/36.0.0
unzip -q downloads/platformtools.zip -d sdk
tar -xzf downloads/dotnet.tar.gz -C dotnet
tar -xzf downloads/temurin.tar.gz -C jdk17 --strip-components=1
tar -xzf downloads/cmake.tar.gz -C cmake-3.31.6 --strip-components=1
unzip -q downloads/ninja.zip -d ninja-1.13.2
grep -Fx 'Pkg.Revision = 28.2.13676358' sdk/ndk/28.2.13676358/source.properties
test -f sdk/platforms/android-36/android.jar
# Use the freshly extracted pinned JDK even on a clean host with no system Java.
export JAVA_HOME="$PWD/jdk17"
export PATH="$JAVA_HOME/bin:$PATH"
sdk/build-tools/36.0.0/apksigner version
jdk17/bin/javac -version
dotnet/dotnet --list-sdks
cmake-3.31.6/bin/cmake --version
ninja-1.13.2/ninja --version
echo 'PASS exact official SDK/development tools restored'
