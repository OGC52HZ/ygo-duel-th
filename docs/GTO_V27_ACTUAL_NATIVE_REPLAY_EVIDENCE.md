# GTO V27 actual original native Replay save and playback: PASS (synthetic)

[Run 51994497427, successful rerun job 160770919593](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51994497427). The first attempt failed during Maven dependency download (HTTP 429) before runtime; the ordinary retry succeeded. The tested GTO client is the same known native SHA-256 `decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07`, all eight native identities verified, Android 16 API36 translated ARM64 with 16 KiB pages. No physical device claim.

Observed actual native UI sequence, with only authored local synthetic content:
1. The original replay list is empty before playing.
2. Original Deck Editor shows a 40-card grid; Test Hand opens with five cards and LP8000, exact host hand pixel count 32064, stable two frames.
3. Native Test Hand exit opens the native replay save dialog; the player accepts the generated local filename.
4. The original Replay list now shows the timestamped `.yrpX` and two automatically generated LastReplay entries (`.yrp` and `.yrpX`); 1336 changed pixels in the replay-list ROI. The named timestamped YRPX entry is selected through the native UI, then loaded.
5. Original replay playback renders the recorded five-card opening hand and LP8000, pixel count 32064. The screenshot captures the opening animation, not proof of a completed game. Native process remains alive.

Evidence ZIP 17931269339, 439878 bytes, independently downloaded; SHA-256 `3232f51bc8f3f151bda396f75046d3c2f385e7795b3a345f6e331ebad974811f` matches GitHub digest, all ZIP CRCs passed. All 13 PNGs decoded at 1024×640. Visual review independently confirmed the empty list, native save dialog, newly populated list and actual playback board. No replay binary, private card assets or APK is distributed in this evidence.

Direct byte-level access to the application's external replay directory from the separate QA shell was unavailable. No storage permissions were broadened, no folder was created by QA, and no replay file hash is claimed. The UI test proves local native save/list/playback of the new timestamped YRPX; the automatically generated legacy YRP is listed but its playback has not yet been established. The full game, all replay modes and final private data/physical device still require verification. This is not release certification.
