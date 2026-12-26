# V27 normal EDOPro source parity and outstanding acceptance gates

Scope: original two-team EDOPro client, not the separate experimental independent-seat FFA feature. This is a source review and test inventory, **not** a feature-complete certificate or an APK. No private cards/audio/art/scripts/decks were used or published. No public duel, repository update, or external connection was initiated.

## References and reproducibility

Official [Project Ignis homepage](https://projectignis.github.io/index.html) and [FAQ](https://projectignis.github.io/faq.html) describe the baseline; FAQ describes normal EDOPro, not the custom V27 build. Source refs:
* Android wrapper: [36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5](https://github.com/edo9300/edopro-android/tree/36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5)
* Original client: [a56b9bbb4b28ead5b69f2faf0040d35f9314982a](https://github.com/edo9300/edopro/tree/a56b9bbb4b28ead5b69f2faf0040d35f9314982a)
* Native OCGCore: [9a0c558c2d686542f7914a6d529fd7aa57746aed](https://github.com/edo9300/ygopro-core/tree/9a0c558c2d686542f7914a6d529fd7aa57746aed); Lua gitlink 6e22fedb74cf0c9b6656e9fce8b7331db847c605.
* WindBot Ignite bffe6b62679c8b2fafea8f59740e03a132517da4. Migration/runtime evidence separately in docs/android16k-runtime-diagnosis.md and docs/windbot-aot-migration.md. Review upstream dependency licensing in docs/upstream-native-license-audit.md before any redistribution.

Line references below are for the pinned client gframe/ files unless otherwise indicated. Fetch exact revision, not a moving master branch. Twenty exact source anchors were independently checked via GitHub contents reads in this audit (20/20 found); anchor presence is not functional test execution. Existing regression instructions and limitations are in standard_qa/README.md. No new APK or Linux binary compiled in this audit: fresh executor lacked previous binaries and full original client build dependencies; existing synthetic core/room harnesses are reproducible, but repeating their already-covered tests would not establish the new UI/format gates.

## Original feature mapping and test checklist

| Feature | Pinned source wiring | Evidence today | Outstanding acceptance |
|---|---|---|---|
| Master Rules 1–5, TCG/OCG quirks | game.cpp 1189–1304, 3104–3216; menu_handler.cpp 842–849,905–958 sets duel flags and TCG SEGOC nonpublic bit; duelclient.cpp 223–267 serializes flags; generic_duel.cpp 598–602 passes to OCG_CreateDuel. Core ocgapi_constants.h 382–428 defines presets. | Source wiring and actual bounded host Native Core preset tests MR1–5 passed; see [eight-profile evidence](V27_NATIVE_RULE_PRESETS_EVIDENCE.md). | Select all presets in native host UI; verify LP/start hand, zones, pendulum/link, first-turn draws, phase restrictions, and controlled simultaneous trigger case with known legal choices; no inference that every jurisdiction's rulings are implemented. |
| Speed, Rush, GOAT, Custom, pool and deck constraints | menu_handler.cpp 966–1035 applies distinct size/hand presets; game.cpp 3104–3216 and duelclient.cpp 223–267 preserve selected flags/types and content/size checks. deck_manager.cpp 204–255 legality. | Actual bounded host Native Core GOAT, Speed and Rush profiles passed; full mode-specific DB/scripts and Custom are not verified. | Test legal/illegal pool, Rush draw-to-five, Speed phase/zone rules, GOAT historical behavior, customized toggles and contradictory rules through Android/native UI. Verify actual data and scripts match selected format; no blanket tournament legality. |
| Extra Rules | game.cpp 3104–3216 UI mutually-exclusive options; generic_duel.cpp 616–647 injects actual rule card IDs (see below). | Actual bounded offline Native Core initialization passed 13/13 special rule scripts plus Normal control on authorized private data; separate controlled legal responses reached turn 1 Main Phase in every Extra Rule; see below. | Native Android room selection, later decisions, complete mode-specific rule behavior, real card interactions and multi-device UI remain untested. |
| Single / match Best of 3 | duelclient.cpp 244 serializes best_of; generic_duel.cpp 373–430 validates decks, 745–775 computes ceil(best_of/2), emits STOC_CHANGE_SIDE, resets round; deck_manager.cpp 393–434 checks side multiset/count; duelclient.cpp 627–684 side UI. | Actual original local host Best-of-3 matches 2–0 and 2–1 passed with Side Deck correction; [CI run 51943328337](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51943328337). | Repeat with original Android UI, actual legal private decks, legal/rejected side swaps and winner/round display. |
| Tag / relay 1–4 seats | netserver.cpp 352–376 clamps each of two teams to 1–3; generic_duel.cpp 454,567,668,1099–1124,1232+ rotates physical seats, masks hidden draws, starts next tag or relay player; core processor.cpp handles relay and tag. | Existing standard_qa core actual tag/relay completions (1v1,1v2,2v2), original local TCP 1v2/2v2 non-relay prompt rotation, surrender guard and observers. | Actual Android multiple-device/team UI; full relay socket-level progression, identity/LP transitions, paused/inactive response rejection. This is two sides, NOT independent 3/4-player FFA. |
| Test Hand / puzzle | deck_con.cpp 173–208 offers mode, no-shuffle and empty opponent; single_mode.cpp 89–164 creates actual native core with mirrored/empty opponent or script. | Original core harness drives five-card hand, Normal Summon and first-turn Battle with both setups; not graphical Test Hand. | Enter via actual deck editor, native prompt, cancel legal pre-commit choices, end/return to editor, replay save; arbitrary private cards untested. |
| Deck editor search / formats | deck_con.cpp 1040–1135 code/name/desc/archetype/wildcard/Boolean search; 1191–1215 hidden/token gating; game.cpp 3458–3487 OCG, TCG, prerelease, Speed, Rush, Legend, alternative/anime/custom where allowed. deck_manager.cpp 35–100 lflist, 204–255 legality. | Source only for full search/filter/banlist. Existing synthetic picture import/deck pixel test is not search correctness. | Exact-ID, English name, Thai locale effect query, OR/AND/NOT, attribute/race/stat filters, alternate/tokens toggle; correct legal count/code/banlist/copies and list version. |
| YDK/YDKE / deck I/O | deck_con.cpp 129–155 File/clipboard import, YDKE/Omega paths, exports; deck_manager.cpp 272–324,436–483,538; Android clipboard bridge COSAndroidOperator.cpp and porting_android.cpp, EpNativeActivity.java 353–400. | Original text parser extracted at exact pin and roundtrips in standard_qa; complete saving/UI/DataManager and YDKE roundtrip not proven. | User-accessible local import/save/export, overwrite behavior, Main/Extra/Side exact IDs, malformed rejection, old ID alias handling only when supported by mapping. |
| AI / WindBot | game.cpp 2492–2540 bots metadata, windbot_panel.cpp 22–45 filtering and 95–135 actual parameters/launch; FAQ Q22 constraints. | Original Linux host actual WindBot native 1200 LP damage; later NativeAOT synthetic local AI actual game progression on seven translated ARM64 Android configurations (API30,31,32,34,35,36 4KiB and API36 16KiB); runs 51926396759 and 51925410921. | Private final exact binary on physical ARM64, real deck and supported executor coverage; no MR1/2 AI guarantee, arbitrary deck does not imply strategic AI. |
| Replay YRP/YRPX | generic_duel.cpp 575–595,1318–1321 recording; replay_mode.cpp 28–213 new stream playback controls; old_replay_mode.cpp 9–108 native-response replay. | Original host exact writer/reader roundtrip of 159 responses/359 frames; corrected zero-byte packet stale data via tools/patch_replay.py; old determinism and malformed-header checks. | Real Android save/reopen, playback, seek/pause/step/restart/perspective, older incompatible YRP expected rejection. Result-stream YRPX is not proof all old YRP versions replay identically. |
| Spectator / network | GenericDuel private draw masking, netserver.cpp actual TCP dispatch; server_lobby.cpp 168–258 fetches configured room list, 275–303 join; duelclient.cpp LAN path. | Original local host observer before and after duel start, concealed draws, rejected observer response/surrender, active socket loss handling. | Two genuine physical devices on local LAN including discovery, observer perspective and hidden state; separately authorized compatible public/private configured server and WAN connection test. No active duel resume baseline: dropped active duelist loses; fresh lobby join or observer catch-up is not reconnect. |
| Settings / language / skins | game.cpp 1658–1681,2338–2440,3532–3538 loads skin and current locale, 4026–4065 locale DB/strings; data_manager.cpp 195–219,355–361 text overlay; event_handler.cpp 1868–1872,2136–2148 skin/language, Android gesture 2413. | Source wired; translated API36 synthetic startup/repair, Thai glyphs and three authored synthetic themes were observed. Some narrow labels still need layout checks; this is not proof all private Thai strings or three final skins. | Inspect actual Thai shapes/combining marks, English names intact, three real permitted theme choices across screen states, restart/warm/repair preservation. Distinguish authored test colors from final skin assets. |
| Repositories, database, script and banlist updates | game.cpp 2621–2795 repo status, progress, ready data/script/locale/banlist/core loading; repo_manager.cpp 77–102 libgit2 init,157+ JSON repos parser. FAQ Q19 updates. | Source only; synthetic runtime configs deliberately empty repos/servers. | Use isolated local permitted test repo with known hash and local server only, verify status/download/error/no silent overwrite and correct legal list version; do not enable any unapproved external update/source/art retrieval. APK updater is compile-time conditional, not an unconditional normal Android guarantee. |
| Discord Rich Presence | discord_wrapper.cpp conditional DISCORD_APP_ID; pinned Android jni/Android.mk does not enable it. FAQ Q6 desktop feature. | Not applicable as bundled Android baseline. | Do not classify a desktop-only integration as missing normal Android feature, or silently add third-party authentication/telemetry. |

Rules preset detail (source values, not normative recommendations): MR1–5 main 40–60 / extra 0–15 / side 0–15 and hand 5; Speed 20–30 / 0–6 / 0–6 and hand 4; Rush 40–60 / 0–15 / 0–15 and hand 4; GOAT 40–60 / 0–999 / 0–15 and hand 5, TCG checkbox. Custom and no-check options intentionally permit other behavior; preserve original presets. Default LP 8000/hand 5/draw 1 are host settings, not every variant's default.

Extra Rule dependency IDs (exact original source dispatch, not verified inclusion or legality): Sealed 511005092, Booster 511005093, Concentration 511004322, Boss 95000000, Battle City 511004014, Duelist Kingdom 511002621, Dimension 511600002, Turbo 110000000, Rule of the Day 777777777, Command 95200000, Deck Master 153999999, Destiny Draw 511004000, Action 151999999.


### Extra Rule private input presence preflight (2026-12-26)

Read-only inventory of the authorized private base, staged delta and completed locale, with no script or database contents published. Exact script files are present for all 13 source dispatch IDs; all have an `initial_effect` entry. Twelve rule IDs have active metadata and locale rows, matching the baseline's twelve active rows. The **Rule of the Day ID 777777777** has a script and no row in the baseline APK, its authorized extracted data or the staged active DB/locale; it must not be invented or added simply to inflate the 25,217-card catalog. This matches the original behavior: the pinned client packages rule codes with location zero, native `OCG_DuelNewCard` creates a card, zero-initializes missing metadata in `duel::read_card`, explicitly assigns the code in `duel::new_card`, then the interpreter loads the code script and invokes its entry function. See pinned [client source](https://github.com/edo9300/edopro/blob/a56b9bbb4b28ead5b69f2faf0040d35f9314982a/gframe/generic_duel.cpp), [data reader](https://github.com/edo9300/edopro/blob/a56b9bbb4b28ead5b69f2faf0040d35f9314982a/gframe/data_manager.cpp), [core new card](https://github.com/edo9300/ygopro-core/blob/9a0c558c2d686542f7914a6d529fd7aa57746aed/duel.cpp), [interpreter](https://github.com/edo9300/ygopro-core/blob/9a0c558c2d686542f7914a6d529fd7aa57746aed/interpreter.cpp).

Seven rule scripts have an offline expansion override, and six use the base candidate; original `Game::FindScript` and `Game::PopulateResourcesDirectories` search expansion scripts before base scripts when no update repo overrides. Exact input/override identity was checked locally. Presence, file hashes, and an entry function do not prove that script dependencies, auxiliary rule behavior, rules prompts, or final package data work: full mode-specific runtime scenarios remain unverified; bounded core initialization evidence follows. Do not change data solely to satisfy a naive requirement for 13 metadata rows; verify behavior against the matching original source/version.

## Re-run bounded synthetic verification

Use fresh exact detached checkouts of core+Lua and client above, verify commit SHAs before work. Do not use proprietary card data or artwork; synthetic fixtures contain Normal-only rows and no public servers.
```sh
python3 standard_qa/prepare_synthetic_fixture.py --out /tmp/v27-fixture
bash standard_qa/run_host.sh /path/to/core /path/to/client /tmp/v27-fixture /tmp/v27-standard
bash standard_qa/run_modes_host.sh /path/to/core /path/to/client /tmp/v27-fixture /tmp/v27-standard /tmp/v27-modes
```
Linux C++17/GCC and libevent runtime required. First script compiles pinned core + Lua; second compiles replay, original protocol components and hand-test fixtures. Each output must be new; logs/hashes retained. See README for documented source-extraction/test-only shims. These do not run actual graphical client, broader mode-specific effect scripts, public network or Android.

For full original room gate, standard_qa/run_room_host.sh uses exact dependency archive and builds original client headless with QA-only initialization; standard_qa/room_host_team.py and room_host_disconnect.py add real localhost sockets. These are earlier actual local host results, not green CI: original room workflow run 51787982718 failed; do not describe the host suite as passed in that CI run. Reproduce only with available, verified dependencies and bounded local network; no external game service.

## Acceptance discipline

Independent variable: selected mode/rule, seats, input deck, connection loss condition, API/page size or UI locale/theme (vary one at a time). Dependent variables: observed native response/frame/state, correct legality/selected constraints, winner/turn/LP/seat, exact data hashes, copy persistence, screenshot and logs. Controls: pinned binary/core, deterministic seed and synthetic fixture/expected script, fixed deck/banlist except when intentionally varied, same viewport and peer protocol. Confounders: translated vs physical ABI, card/script database mismatch, old alias IDs, network timing and OS permissions, AI trimming/executor support, unavailable asset redistribution rights. A source hook, extracted shim, host runtime, translated Android emulator, physical ARM64 device, and complete private final APK are distinct evidence categories.

Current physical Android 9–16 and complete private build gates remain open. This document does not authorize APK publication, private data transfer, license bypass, public network tests, or new paid services. Update each row only on actual observed evidence.

## Actual local private Extra Rule initialization, 2026-12-26

Pinned original native Core and Lua compiled on Linux, no networking or deck parser. Fixture from the authorized private package only: actual 25,156 active numeric card rows; 20,949 base + 5,103 expansion Lua files with original expansion-first directory precedence; 80 distinct ordinary Normal monsters for two controlled 40-card decks. No private text, artwork, audio, script contents, card lists or APK uploaded. Fixed seed (1,2,3,4), MR5, 8000 LP, starting five cards, no shuffle, one rule card injected at location zero as original source. **Safe Lua libraries explicitly disabled unsafe libraries** (`enableUnsafeLibraries=0`), unlike original client configuration; this is a controlled local initialization probe and that is a confounder, not production UI/runtime certification.

First strict run reached a native awaiting prompt in all 14 cases, loaded every selected exact rule script, with no retry, no native error logs, no unexpected card data missing. An overly strict zero-missing-script criterion initially marked every case unverified. Inspection established that the exact same 81 requests were absent in the Normal control and every special case: 80 actual ordinary Normal monsters with no effect script and the null `c0.lua` request, all optional in this fixture. No mode-specific additional missing names and no errors from an existing script. An independent second execution verified the precise set (any other absent/failed script is still a failure), correct script-only metadata exception, and reproduced every numeric state from the first run. **Actual bounded first-prompt initialization: 13/13 Extra Rules + 1/1 Normal control passed.** This does not answer any special prompt or prove the completed rule.

| Mode | First observed native prompt code | Turn count | Frames before prompt | Hand sizes (P1/P2) |
|---|---:|---:|---:|---|
| Normal MR5 control | 11 | 1 | 8 | 5/5 |
| Sealed | 13 | 0 | 2 | 0/0 |
| Booster | 15 | 0 | 4 | 0/0 |
| Concentration | 13 | 1 | 7 | 5/5 |
| Boss | 16 | 1 | 49 | 0/5 |
| Battle City | 13 | 1 | 5 | 5/5 |
| Duelist Kingdom | 13 | 1 | 5 | 5/5 |
| Dimension | 13 | 1 | 5 | 5/5 |
| Turbo | 13 | 1 | 5 | 5/5 |
| Rule of the Day | 15 | 1 | 6 | 5/5 |
| Command | 13 | 1 | 5 | 5/5 |
| Deck Master | 13 | 1 | 5 | 5/5 |
| Destiny Draw | 13 | 0 | 1 | 0/0 |
| Action | 13 | 1 | 5 | 5/5 |

Each selected original rule script loaded once; Rule of the Day's deliberately script-only ID produced one expected absent metadata lookup, matching the observed original design. Linux libocgcore SHA-256 `39a4c09ff91765fcec1a6d4e0db09c8f5b80c38a6843d028123b20d51b2b24ba`; harness binary SHA-256 `509cdb3f94d0832181073590ab9e54ca2d123e96e24eefa1d0b2e0f0bb1904cb`; summary SHA-256 `44bd589a528b50c9bf4c153e5a5e54d45b4e026799d070f591a142e455d4d708`. Private detailed logs retained locally, no script or fixture in the public repository.

Reproduction only with an owner-authorized local private APK:
```sh
python3 standard_qa/prepare_extra_rule_private_fixture.py --apk /path/to/authorized-private.apk --expected-sha256 ACTUAL_VERIFIED_HASH --out /path/to/new-private-fixture
bash standard_qa/run_extra_rule_private_host.sh /path/to/exact-pinned-core /path/to/new-private-fixture /path/to/new-private-output
```
Source-only harness commits `9fdd549c519ca6a30f3bb16861e916f7f16d38f9`, `bcfd4cd884ecb6c462fb55599c6cd93114cd3b56`, `d8949b3964cb51691fbed97a3ba837435324add7`. Do not run untrusted scripts with unsafe libraries enabled; the private fixture and results stay local. Independent variable rule ID, dependent first awaiting prompt/frame/hand counts and exact script load; fixed core/Lua/seed/decks/presets, confounders actual production unsafe-library setting, private final device, broader logical outcomes and legal assets. Full gameplay, special prompt choices and native UI on Android remain required.

### Follow-up: actual valid selections until first Main Phase, all 13 rules

The independent first-response test chose one valid response using the actual native prompt (YES/NO, card selection, or chain) with 13/13 Extra Rules accepted and a subsequent native prompt, zero retries, malformed packets or error logs. The next bounded legal-selection test initially reached first Main Phase for 10/13; Booster still requested draft choices at the 32-choice limit, Turbo requested standard rock-paper-scissors and Action requested an actual eligible field selection. These were test-harness coverage limits, not demonstrated game defects. The expanded bounded test only selected valid engine-presented choices: added the required draft budget only for Booster, legal two-player RPS choices, normal option/position/number choices when presented, and for Action only the observed exact Action Field predicate matched against an existing active mechanical card record. No guessed invalid responses, no external peer and no unsafe scripts.

Actual second full run enforced turn 1, phase `PHASE_MAIN1` (4), native `MSG_SELECT_IDLECMD` (11), awaiting valid game command, zero core errors/retries/malformed packets/failed script loads/unexpected missing data, and no missing effect script beyond expected optional ordinary Normal/null requests. **13/13 reached the first Main Phase; 147 legal selections accepted across these cases.** A separately repeated execution with tightened explicit phase/turn check produced byte-identical summary SHA-256 `3c764c97070ab544e9f59175892416c98593450acbb99fef733d3ae1c83781dc`. Linux host harness SHA-256 `92853953a3527a6f9bed7ec02609687b8031f89f8fee6cfe84f1c3e7eb9c60e0`.

| Mode | Legal pre-Main selections observed |
|---|---:|
| Sealed | 13 |
| Booster | 90 |
| Concentration | 4 |
| Boss | 2 |
| Battle City | 4 |
| Duelist Kingdom | 2 |
| Dimension | 2 |
| Turbo | 8 |
| Rule of the Day | 2 |
| Command | 2 |
| Deck Master | 6 |
| Destiny Draw | 6 |
| Action | 6 |

The underlying Core/actual private data and script precedence remained identical to the first-prompt probe; safe Lua libraries only. The source-only runner now separately executes the three gates: 13 initializations + Normal control, 13 first legal responses, 13 first Main Phase transitions. Commits `ae6aa5c6047b11d4faa2d85ed2ccf129860a55a1`, `899956c29660d03d5aa9f82662ab9d54164d34ab`. Results evidence is private, only aggregate counts and hashes published. Do not claim victory, all later rule interactions, all card effects, real Android room UI, or production/physical gameplay. Those gates are still open.
