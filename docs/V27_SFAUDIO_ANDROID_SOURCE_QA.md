# Source-built Android sfAudio + codec regression PASS — not full game release

2026-12-26, [run 51945572541](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51945572541), both jobs completed success. Standard free public runner; no APK, binary archive, private data, protected music, or game resource published. Android API34 4096-byte and API36 16384-byte translated ARM64 guests with actual primaryCpuAbi=arm64-v8a; not physical phones.

## Exact source candidates

- Android sfAudio + fmt source subset `36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5`, client gframe headers `a56b9bbb4b28ead5b69f2faf0040d35f9314982a` — 83 exact input Git blobs verified each build; 17 sfAudio / 1 fmt translation units.
- OpenAL Soft 1.20.1 `f5e0eef34db3a3ab94b61a2f99f84f078ba947e7`, shared ARM64 reproducibly matching [prior verified source build](V27_OPENAL_ANDROID_SOURCE_QA.md).
- Xiph Ogg v1.3.4 `bada45718453ac27b56773ae663f7e65112f6a6e` chosen candidate, not proof of unknown old archive version. Vorbis v1.3.6 `d22c3ab5f633460abc2532feee60ca0892134cbf`, FLAC 1.3.3 `f764434a39e8a8715d5871bb263189e5a7298280`, matching observed old component version. FLAC official tag's CMake project has stale metadata 1.3.2; corrected version string only against configure.ac tag verification. All static codec sources pinned; no legacy codec archives consumed.
- NDK28.2.13676358, API28 ARM64, static C++ runtime, `-include cstdint` as required by verified sfAudio source build; shared `libopenal.so`; explicit 16 KiB LOAD alignment and page-aligned RELRO. Test package has only generated test fixtures and applicable candidate source notices, not a real game.

## Observed hashes — two independent builds matched

```
e92827abef534ad9abd8310da4ec7421392068d2d8a5fc6a6f927dbb51aa07c9  libsfaudio.a
0f7994241e4d109d29ebffc397df0103317f99258b6ecde88162739630c0000a  libfmt.a
ea5644b457a19c20d45e396ebc346ca634b9fd94992dc31b5b53e6f620ab8925  libogg.a
7ead94bc949b30475cca8e2668284db135db0732349a740eb56577b67cb65854  libvorbis.a
a7aebdb4fcf14bbcc92992b2aef07fbd0f4b423267bdef31b336d477b87acc87  libvorbisfile.a
5662b76c1141577f4502b65a4371f5a35c241ff705e3508194639feeb84b472e  libFLAC.a
43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8  libopenal.so
a5a4cc09c8f936c90d3588469663620c0ba9c6336635317032691b9880be5aab  libdmgx_sfaudio_qa.so (test only)
```

## Actual native runtime

Each case used original sfAudio file decoder and playback classes, guest environment verified before first OpenAL call. Four formats opened, decoded exactly 44,100 mono 44.1kHz samples; WAV/FLAC all PCM values and seek content exact, Ogg/MP3 nonzero energy and seek/read validated. WAV/FLAC energy 329280000000 each; Ogg 330816459402; MP3 299466461718. Lossy formats not required to match every PCM sample. Actual buffered Sound and threaded Music play/pause/resume/stop plus advancing cursor. Independent Java persistent PASS and native logs checked.

| Guest | Forced/observed backend | Buffered advancing µs | Stream advancing µs | Result |
| --- | --- | ---: | ---: | --- |
| API34, 4KiB | null / No Output | 60000 | 120000 | PASS |
| API34, 4KiB | opensl / OpenSL | 60000 | 140000 | PASS |
| API36, 16KiB | null / No Output | 60000 | 140000 | PASS |
| API36, 16KiB | opensl / OpenSL | 100000 | 100000 | PASS |

Text-only artifact 17911276818 (API34), 17911950388 (API36). Test APK SHA API34 `427767518d89c9f61d22627fc214795dfc2f1e058ff83ae005fc4127817a421b`, API36 `28d108777d126fe584f70aecc882ea17dac43d8f93026ccec9045dbab1b592f2`, disposable signatures, no distribution.

Independent variables: format, forced driver and API/page mode. Controls: one independently generated non-musical one-second pulse, exact source/build hashes, test conditions and private fixture paths. Dependent: sample metadata/count/PCM, energy, seek, actual backend name and playback state/cursor. Confounders: lossy encoders, host virtual audio and translation, thread timing; no acoustic output measured.

## Integration hold

Use this as a reproducible replacement-source candidate, not proof of historical archive byte equivalence, all game sound routing/Thai voice, acoustic phone audio or legal release. Full client needs matching C++ toolchain, new dependency wiring and all native tests, retain source/relink/notice obligations and review historical codec security. User-provided voice/theme files stay private; no authentic GX music. Full game/Android physical/data rights gates remain.
