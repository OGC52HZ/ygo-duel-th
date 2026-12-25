#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
if command -v javac >/dev/null 2>&1; then
    javac --release 17 -d "$out" "$root/tools/picture_import/PictureZipImport.java" "$root/tests/PictureZipImportTest.java"
else
    java -m jdk.compiler/com.sun.tools.javac.Main -source 17 -target 17 -d "$out" "$root/tools/picture_import/PictureZipImport.java" "$root/tests/PictureZipImportTest.java"
fi
java -cp "$out" io.github.edo9300.edopro.PictureZipImportTest
