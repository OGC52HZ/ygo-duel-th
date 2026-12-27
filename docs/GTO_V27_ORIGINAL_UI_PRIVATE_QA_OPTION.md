# GTO V27 — separate original UI private QA option

2026-12-27 ICT. Recovered exact authorized private R9 base `c8848bfd271d97659e50a02ea41b7c5e1cfa611cf63085daed2a953e2cbb1035`, R5 delta `ed3a0581c8b9a59d335a2b9bde8718447cd85408626a9487452615c20bf889f1`, original GTO logo pack `986d9deea99b1132e9587bfa71702ebb951fd554d8f958041e2a186ff132f054`, and preserved delivered Thai text ZIP `7c7ca57f69dc8b2a45e57e65ac57d266300a722d2a5c6a01efdc32e75425adca`. No source originals modified.

All 351 UI texture/skin picture paths have an exact documented source or independently authored geometry in this separate QA option:
- 53 path occurrences retained byte-for-byte from the independently verified, explicitly credited public stock blobs.
- 116 unverified custom overrides replaced by byte-exact credited stock fallback matching the functional filename/field layout. Existing AGPL/GPL credits are retained; compliance and compatibility obligations are not silently waived.
- 182 path occurrences are original GTO geometric artwork or widgets, using the already delivered original GTO icon, newly authored surfaces, original abstract rock/paper/scissors (correct f1/f2/f3 mapping), lock and checkbox glyphs; original missing-art placeholder. Neon Tech/Solar Metal remain distinct color themes; Classic retains credited stock where verified. No original icon, anime/card images, or unverified art is reconstructed.
- Two malformed legacy skin XML errors repaired narrowly; 16/16 XML strict parse, 351/351 image decode. Exactly 302 base entries changed (298 image paths, two notice annotations, two XML), 21,303 other entries byte-identical. All archive CRCs passed. Independently verified each new artwork hash against the report; each original-geometry output hash differs from all old UI image hashes; each exact-source output matches official indexed blob.
- Delta: 4,225 unverified picture entries omitted, 5,112 unrelated entries unchanged. The 72 pre-existing audio file paths are unchanged and still subject to separate rights review; no new music was added. Text/card database and native binaries remain separately gated.

Private output SHA-256:
- Base QA `60aa75a294294810c2e040792bf05ef12b25f9eddbda1c602a1d1003efc60153`
- Delta QA `71576b2866e23c827cb1296d15c2b74dd2c6677719a11e111ab3b4cdaacdfe1e`
- Report `74c1d4f5043ce5fe07056dced31ab1ded0b246816e830f917c0245569da1ce4d`

Independent repeat produced byte-identical base, delta and report (Pillow 13.0.0). Source-only generator `tools/prepare_gto_original_ui_option.py` commit 210181c041630472f43ac5f78223d0d0494205d7 SHA-256 `5df073ca35f5df80ddbeb417da27e690b9d8675289f701c393c41fd19d030284`. Public credited blob index `docs/GTO_V27_CREDITED_TEXTURE_SOURCE_INDEX.json` commit 2112fb6fa1af2234a4837e2a1b02ed353075cdaa SHA-256 `1a8c6cbebc3b1113a83da44ede59f3d601736a21b787cbcf31e07800a634c521`; both remote byte identities verified. No private media, scripts, images, or APK uploaded to GitHub.

This is a conservative alternate QA asset set, not a final visual approval, native UI runtime validation, full license clearance, or a release. Card pictures are intentionally absent; permitted user-supplied licensed art can be imported through the existing local importer. Remaining database/voice/dependency rights, full gameplay, signing and physical-device checks remain required.
