# DM + GX — Optional Thai voice dispatcher (experimental)
Pinned Android shell: `36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5`.
Pinned Android client's actual gitlink: `a56b9bbb4b28ead5b69f2faf0040d35f9314982a`.
This patch changes only the event/audio pathway of the legacy 2-player/team client. It does not implement FFA, new graphics, stories, or card translation. No original assets, user data, voices, or card databases are embedded or uploaded.

## File convention
Add optional audio files to the **test client's own working directory**: `sound/voice/<event>.wav`, and optionally `sound/voice/self/<event>.wav` or `sound/voice/opponent/<event>.wav`. The supported extensions follow the existing installed sound backend. Side-specific clip takes priority over generic. Generic clips should be neutral. Existing card-specific chant files take priority for summon, attack, and activation; missing files preserve stock SFX. Untouched client has no loader for these event names.
See VOICE_EVENT_MAP.csv: 177 distinct addressable filenames based on 91 cue labels (not 177 independent core messages). The old requested list of 138 individual events is not available here for exact matching. The map is a new implementation using actual source message constants.
No files are created/deleted in existing EDOPro data.

## Build/test
`python3 generate_voice_patch.py /path/to/pinned-client /tmp/voice` generates the patch and list. `git apply --check voice-events.patch` from the pinned client verifies context. CI attempts an isolated arm64 APK with the same legacy native core. The isolated package is not a final install and does not include user data. Runtime sound and UI on Android require device testing. FFA JNI remains a separate test target.
