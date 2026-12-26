# Original DeckManager validation + Side Deck multiset regression

2026-12-26, Debian GCC 14.2.0, Linux x86_64, pinned original EDOPro client a56b9bbb4b28ead5b69f2faf0040d35f9314982a and core constants 9a0c558c2d686542f7914a6d529fd7aa57746aed. No private card data, APK, public game server or external room. Authored synthetic IDs and mechanics only. This is an actual compiled exact-source **method-level host** gate, not an executed full match, full graphical client, native Android or physical phone.

## Why this gate
Original GenericDuel::UpdateDeck calls DeckManager::LoadSide after a round, marks ready only if it returns true, otherwise emits SIDEERROR (pinned generic_duel.cpp 407–439). The original DeckManager LoadSide checks Main, Extra, Skills/Legends, then compares the old and proposed card-code count maps. Actual test finds a distinct additional high-sorting Side entry was accepted; the exact original comparison only examined the original range. Therefore the actual method could report success without equal card pools. The narrow correction compares complete maps, preserving exact lawful swaps and rejecting extra entries. No special gameplay rules changed, no broad file edits, no upstream modification. The old-to-new *complete* source file difference is one line. The method is used by original client as written; server packet flow, a Best-of-3 match and UI were not executed. This does not claim all invalid side buffers/packets are handled.

Source tool: `tools/patch_side_multiset.py`. Apply to separately pinned original upstream client checkout, or Android checkout containing deps/edopro. Whole source original SHA-256 80034e77b93ece12eeb59ae638abe39108e367c3162206c0fe81f2b64e0a308c, patched bcd127e0a12501bd20ab2c4f268bdc9f57d7b685b0ce55244b9b4f26e3137b6b. Exact pre- and post-hash checks, single anchor, idempotent. Actual local file patch invoked twice, inspected one-line git diff and restored original. Not yet integrated into or compiled in Android release candidate.

## Reproduction
```sh
bash standard_qa/run_deck_validation_host.sh /path/to/pinned-core /path/to/pinned-client /tmp/new-side-output
```
Run needs only Linux C++17 compiler, Python, Git, no additional third-party downloads. Extractor reads original files from pinned Git object and verifies six SHA-256 values, emits exact original CardDataC, LFList, Deck, DeckSizes/DeckError, GetDummyOrMappedCardData, ClearDummies, CheckCards, CheckDeckContent, TypeCount/CountLegends, CheckDeckSize, LoadDeckFromBuffer, LoadDeck, LoadSide, size operators. Test-only shim supplies CardData lookup via synthetic in-memory rows, no real app database/locale/mapping, and minimal DeckManager declarations. Original method bodies are compiled unchanged for baseline, then only one exact comparison fixed in extracted methods. This is not equivalent to compiling the full DeckManager translation unit with production dependencies. The complete full-file patch is also separately checked.

Observed prerequisites for full actual server build: GitHub public pinned dependency-cache asset installed_x64-linux.7z was listed at 38,671,423 bytes; this cloud did not have 7z/7zz/py7zr or X11/GL/libevent dev headers. Normal free local unprivileged apt-get download of libx11-dev, libgl-dev, libxrandr-dev, libxcursor-dev, libxxf86vm-dev and p7zip-full returned exit 100, package names unavailable. The fallback intentionally isolates methods rather than claiming genuine complete TCP matches. Full original room build remains separately reproducible on a prepared environment with existing standard_qa/run_room_host.sh.

## Experimental design
* Independent: exact original source vs one-line fix; submitted same-pool, changed-pool, changed-extra-size, expanded side; separate content/size/pool checks.
* Dependent: original method return/error type, exact post-call Deck pile vectors. For invalid inputs, verify no state mutation.
* Controls: same compiler, generated fixture (40 Main, two Extra, five Side, legal synthetic Normal/Fusion/Link), same method call, fixed mode flags, exact source extracts. Both runs check identical 23 assertions.
* Confounders/limits: DataManager mapping/dummy behavior mocked only as stated; no complete YDK/YDKE UI, actual banlist parser, live database, native core battle progression, real network updates or Best-of-3 match; no claim of complete game integrity or all possible input patterns.

Actual control passes in both runs: original Main/Extra/Side assignment, legal 40/2/5 content/size, short Main/oversized Extra/Side errors, forbidden Link type, OCG/TCG allowed mismatch, unofficial scope, canonical alias copy cap across piles, banlist/whitelist, legend and skill count, Rush ritual Extra enabled and ordinary ritual Extra rejected; legal same-pool Main/Side swap+reordering with exact result; invalid same-count card replacement and changed Extra count rejected with no mutation. Baseline intentionally demonstrates known failure; runner fails if behavior isn't exactly observed. Fixed case rejects expansion while preserving old deck.

## Actual result
```
OBSERVED appended-new-ID accepted=1 side_after=6
PASS baseline 23 original method assertions; no full client/server or Android claim
OBSERVED appended-new-ID accepted=0 side_after=5
PASS fixed 23 original method assertions; no full client/server or Android claim
```
Baseline and fixed executions independently repeated, complete reproduction runner exit 0.

SHA-256:
```
42e02dda7622ed04a863707039cfa6e43411f7c3696b532b860b946e01753542 extract_deck_validation.py
b5ad659e33019271e6e26d79b2bbb03274c625b0b9024c91ea07e068a4d510b3 deck_validation_smoke.cpp
584d0cf01aa4a65b8d4e5042f41e15f47af7c40ea0aa5071dea94a2e9efe1783 run_deck_validation_host.sh
0e33c78e04e0802374948c977981727b394d77de3c178ce8a18e82b7ee09aaa3 patch_side_multiset.py
85af20d0da61fa4261c289acfda9dbc8936547877820f59db987feb4198f85a3 baseline/deck_methods.inc
00b8394f118e9e3965f02eda08d06c32026d0dc40aa12ba13471e86793481721 fixed/deck_methods.inc
afdb8f26f181252993f6460526964c8873cf8254cb5f7ce823994fa8ea131abb baseline.log
29d0e0c8de1a2a6d3a72e11c0985ea2727f19661c05da71f18e9b0e888f467e2 fixed.log
4dd7b45de91be25c1e4ebeb8e5551c9d667abb73e7e0970fba151f5d7ddec153 deck-baseline executable
2d9df1730ba17505d29ecf13b1d229b515300c86c9dede850882ef60945886e5 deck-fixed executable
```

No executable, APK, user card data or generated private input committed. Add Next gate: exact native build integration, two fresh original local TCP matches (2–0 and 2–1), actual side-ready and SIDEERROR packet assertions, player-order response and final result, then true Android device UI. No feature-complete claim.

## 2026-12-26 Android compile-only integration

Run [51942628944](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51942628944) of source-check workflow commit `55ef22fb65f3d2209df3ac6e4db8c6b9eef9a59d` passed both jobs. At actual pinned client checkout, the patch output and independent `sha256sum` gave `bcd127e0a12501bd20ab2c4f268bdc9f57d7b685b0ce55244b9b4f26e3137b6b`; NDK build log records `[arm64-v8a] Compile++ : EDOProClient <= deck_manager.cpp`, then linked and installed `libEDOProClient.so`. Gradle `BUILD SUCCESSFUL`, signed code-only APK inspection passed. The original DMGX launcher patch also ran before AAPT/Gradle. This verifies compilation/packaging, not startup/gameplay, new AOT runtime or full private resources. Old Mono/NDK21 compile-only target remains unsuitable as a final Android16 release. The general workflow now stores text evidence only, no APK. Actual controlled localhost Best-of-3 baseline/fixed CI [51943328337](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51943328337) is pending as of this checkpoint. Do not claim match pass until observed.


## 2026-12-26 actual original localhost match regression PASS

[GitHub Actions run 51943328337](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51943328337), job 160598645770, Ubuntu 22.04 standard free runner. Authored test `standard_qa/room_host_match.py` and runner `standard_qa/run_room_match_host.sh`; exact pinned original client/core/Lua compiled with original public dependency cache and existing replay/surrender fixes. Only Side Deck map comparison changes between red and green builds. Synthetic Normal-only 40 Main / 5 Side cards, localhost real EDOPro TCP server, two independent clients and observer, no public room or private data.

- Baseline observed invalid new high-sorting Side ID accepted, actual 2–0 match completed.
- Fixed built actual original native room rejected appended ID with SIDEERROR, left player unready; same-card-pool exchange accepted and side card appeared in actual second-round starting hand; previous loser alone received turn selection only after both valid side submissions.
- Fixed completed independent 2–0 (two rounds) and 2–1 (three rounds) matches, actual native winner messages validated per round, final rematch prompt/observer wait and rematch decline verified.
- Controlled surrender finishes isolate match coordination and siding, not naturally played full battles or all card effects. No Android, GUI, WAN, physical-device or full-card certification.

Observed exact SHA-256:
```
359d99a3f5fef7f1906a2412804816e7dd8853a668e776c39986a78092be2848  baseline ygoprodll
f9d2c4c26c38292ad03952efc58c277c844256c39b88d0f51440361fb77717dc  fixed ygoprodll
2590e6b6e8383cf271a16ea38023b347056b1a08773420337656793e6de9f136  same libocgcore.so
```
Only source/diagnostic logs published, no binary/game resource. Both complete match runs pass with patched native Linux host; Android AOT/full UI remains outstanding.
