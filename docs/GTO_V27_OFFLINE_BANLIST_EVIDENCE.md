# GTO DUEL V27 local banlist availability and runtime test

## Actual private data gap
The exact original base and delta ZIPs contain **zero** local lflist or banlist files. Effective private config has no auto-update repos. Pinned original DeckManager loads expansions/lflist.conf, lflist.conf and lflists/ folder, then always inserts N/A hash 0. Thus the current offline private stage does not include selectable stock lists beyond N/A. This is a resource gap, not a confirmed native failure. Original saved list hash is not among the eight current source lists; fresh QA sets hash 0 explicitly so the user's 8000 LP no-banlist preference remains the default. No user file/settings changed.

## Private source-list candidate, not rights approval
Authorized existing config names the official public ProjectIgnis/LFLists source. Exact pin [4a209ee32d32bae9237d1d078b91c6e5b9b3ec08](https://github.com/ProjectIgnis/LFLists/tree/4a209ee32d32bae9237d1d078b91c6e5b9b3ec08) (2026-12-21) has eight list files and .gitattributes, **no explicit license/README in this tree**. Kept files locally for private QA only, not placed in public GitHub or approved package. No official list contents, private card IDs or database bytes published. Candidate archive 148,009 bytes SHA-256 `ba4e7e3fce35796e990fc39abb679c19f90c7ac6fc75252c85e03618df41ca96`, exact source bytes and CRC verified. Generic source-only audit `tools/audit_private_offline_banlists.py`; actual 25,156 active mechanical IDs across eight nonoverlapping CDBs, 47 archived, 14 unsupported.

| Source list | Distinct restrictions/allowed IDs | Match active | Outside this private catalog | Original list hash |
|---|---:|---:|---:|---:|
| TCG | 259 | 259 | 0 | 390338427 |
| GOAT | 1704 | 1704 | 0 | 1839124933 |
| OCG | 203 | 203 | 0 | 2339040474 |
| Rush prerelease | 3703 | 3689 | 14 | 2423504369 |
| Rush | 3668 | 3667 | 1 | 2876385816 |
| Speed | 1512 | 1511 | 1 | 1655153069 |
| Traditional | 259 | 259 | 0 | 1328109994 |
| Worlds | 307 | 307 | 0 | 2815979962 |

Exact pinned original LoadLFListSingle source function from client deck_manager.cpp blob `09245d1cac17035902ad6ba3a4559360db203640` compiled in local C++17 host-only minimal harness (ASCII list labels, file stream stub), eight actual lists all passed, unique counts, whitelist flags and uint32 list hashes agree with independent calculation. Source duplicates retained; no alteration to actual lists or database. Absent newer source IDs are not silently added or presented as playable cards. This is bounded source-loader proof, not Android/full duel behavior, or rights approval.

## Targeted real Android runtime fixture pending
Source `tools/android_gto_banlist_runtime_qa.py` and workflow `.github/workflows/gto-v27-banlist-runtime.yml` use only synthetic data: same authored host deck with one authored forbidden card, a generic QA LIMIT list and the original N/A choice. Require actual native UI N/A selected by default, ready state accepted; independently restart local synthetic app, select actual QA LIMIT list, require exact same deck's forbidden card rejection from native host UI. No official list, private data, real server or private APK distributed. Prior actual screenshot crops independently read N/A and QA40; local fixture mock rewrite and Python/YAML/Bash syntax passed. CI runtime still pending. All rights and physical/full-release gates remain HOLD.


## Actual 2026-12-27 runtime observation and detector correction

[Run 52146960745](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52146960745) built, signed and installed the authored synthetic APK, SHA-256 `daeeccd271b35fcb19685e9bc756bd26c845a8abda55569be05f3b7fc094a3d3`, on API 36 translated ARM64/16 KiB. All eight same-run native components matched the fixture, signer v3 verified. Actual archived screenshots independently reviewed: `03-control-ready.png` shows N/A, QA40, QA UNREADY and the checked ready box; `06-restricted-selected.png` shows QA LIMIT; `08-restricted-rejection.png` shows same QA40 with **QA FORBIDDEN QA CARD 000**, ready unchecked. Thus manually observed native UI behavior agrees with the two test conditions. However, CI concluded FAILURE because whole-window OCR misread initial QA as OA; no automated pass is claimed. Artifact 17991327860, 533463 bytes, SHA-256 `b7541e129f074142b08e666ca3f930b431556ac50325427d800818592b25a98c`, independently downloaded and ZIP CRC verified.

Recalibrated exact one-line crop (419,294,598,318), same original OCR helper with psm7. Independently replayed archived raw screenshot: returns exactly QAFORBIDDENQACARD000 for rejection; pre-rejection room, N/A-ready and settings screenshots all do not return that string. No relaxed spelling or alternate result accepted. Updated source commit `26e979994c0b0dbcbbf663dd5dfacb160a2d35f8`. Automated retest pending. No rights clearance, official list runtime, private game, or physical Android claim.


## Successful automated repeat (2026-12-27 UTC)

[Run 52149897815](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52149897815), job 161258134085, concluded success. Exact synthetic fixture SHA-256 `e015e8c1b9812b0ffe525d577b9d3ef748100125f96693de9d2b78cf3921ac94`, v3 signature verified and all eight native components matched the same-run source-built binaries. Native client SHA remained `69b0e83dfe486e03c70426476bb381ffa00b627dac76718e302efef1c99145e5`. API 36, translated ARM64, 16 KiB. N/A control accepted QA40; selecting authored QA LIMIT refused the same deck with exact QA FORBIDDEN QA CARD 000 message. Independently downloaded artifact 17992323669 (533215 bytes), SHA-256 `787805a9d6d04382c0b108c4ce07b49f92b2a923ef96c6115b8224ee97b51359`, ZIP integrity passed, three actual screenshots independently visually confirmed control ready, selection, rejection. This closes the bounded synthetic native banlist GUI/enforcement gate, not the official offline-list distribution, full private catalog, external server or physical Android gates.
