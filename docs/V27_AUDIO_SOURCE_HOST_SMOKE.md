# V27 audio source provenance and host smoke (2026-12-26)

## Scope and correction

The audit in [upstream-native-license-audit.md](upstream-native-license-audit.md) recorded a missing exact sfAudio fork / source-build provenance. The pinned Android repository itself contains its modified sfAudio source, not only headers and static libraries. The Android source and the pinned client source are distinct; do not indiscriminately substitute the desktop client audio subset.

* Verified **83** specific source/header/recipe Git blobs against direct fetches at Android pin `36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5` and client pin `a56b9bbb4b28ead5b69f2faf0040d35f9314982a`: 64 Android sfAudio paths (including Android.mk and external headers), 17 Android fmt paths, and two client gframe threading headers. [Manifest](../qa/audio_source_host/pinned-audio-inputs.tsv).
* Of the 39 common C/C++ source/header paths in the two sfAudio trees (excluding the .inl), 27 match and 12 differ. The Android archive is the correct baseline for this investigation.
* Android ARM64 `libsfaudio.a` Git blob `836614ed01c9c629c0825c8c172ba30c44d3c06c`, SHA-256 `77c2edc68aab585cb41ea1ba310b4b7fd7fabf2cf33f77e63bd1c57e4c45bf1b`: all 17 object basenames correspond to that pinned Android source set (the minimp3 implementation is used, mpg123 source is not a member). Android ARM64 `libfmt.a` Git blob `e38997cf272a337a8651c1ff9d4392d3791f6b23`, SHA-256 `3874bd20308a04b986a1c160de7f8624631173f5e93ed495656e3bc9907a7d6d`: one member, format.o, matching pinned format.cc. Member names and exact source blobs establish a plausible source reconstruction path, not byte-for-byte binary build proof.
* Both pinned Android recipes currently use PREBUILT_STATIC_LIBRARY. Exact r21d flags / modifications for the shipped object binaries remain unproven.

## Reproducible actual host result

Run `bash qa/audio_source_host/run_host_audio_smoke.sh /path/to/pinned-android /path/to/pinned-client` on a Linux host with g++, Python, FFmpeg, Git and installed runtime libraries OpenAL, FLAC, Ogg, Vorbis/Vorbisfile. The script rejects missing or changed source blobs and generates an independent non-musical calibration pulse. No song, artwork, users' game assets, APK, or upstream static archive is uploaded or distributed by this test.

Observed Linux x86_64, GCC 14.2.0, FFmpeg 7.1.6:
- Baseline build initially failed on two missing relative gframe headers and the host's missing implicit fixed-width integer declarations. Verified both gframe headers against the pinned client and explicitly used compiler option `-include cstdint`. No changes to upstream source bytes.
- 17/17 sfAudio translation units and 1/1 fmt source compiled to host objects; linked to locally installed shared OpenAL/FLAC/Ogg/Vorbis/Vorbisfile libraries (not the ARM64 archive).
- WAV and FLAC: exact 44,100 decoded signed-16 samples match the generated PCM, seek/read verified; Ogg and MP3: open, full decode, 44,100 samples, 44.1kHz mono, nonzero energy, and seek/read verified.
- sfAudio buffered play/pause/resume/stop and threaded stream play/pause/resume/stop pass with the OpenAL null output sink; fmt formatting check passes. Null output deliberately does not certify actual speaker volume or Android audio.
- Observed energies: WAV and FLAC 329280000000 each; Ogg 330816459402; MP3 299466434753. Lossy formats are not expected to be byte-identical to source PCM.

Independent variable: file format / buffered vs streamed operation. Outcomes: actual decoded sample count, PCM agreement for lossless, nonzero energy, seek results, and playback-state transitions. Controls: identical generated input pattern, fixed sample rate, channel count, pinned source, build flags, host and null backend. Confounders: host library versions, lossy encoder delay and compression, timing/thread scheduling, and different Android ABI/toolchain/audio stack.

## Remaining release hold

This resolves a source discovery gap and provides a passing reproducible host regression of those sources. It does **not** establish the exact corresponding source and build options of the old ARM64 archive, rebuild or relink the actual client, satisfy LGPL static OpenAL requirements, prove compatibility of all playable media, nor replace Android ARM64 4/16KiB device/AVD tests. Keep the license hold for all unproven native libraries and the full APK. Next source-built audio path must pin OpenAL/FLAC/Ogg/Vorbis source and toolchain, retain all applicable licenses/notices and source/relink materials, compile on Android, and rerun full game audio and startup tests.
