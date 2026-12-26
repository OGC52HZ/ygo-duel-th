# Native rule preset regression — observed Linux host evidence

2026-12-26, Linux x86_64, Debian GCC 14.2.0, actual original OCGCore API 11.0. Public pinned sources only, deterministic generated Normal-only card rows, no network room, no private pack or APK. Fresh core, Lua, client checkouts verified clean after run.

## Reproduction
Pins: core 9a0c558c2d686542f7914a6d529fd7aa57746aed; Lua 6e22fedb74cf0c9b6656e9fce8b7331db847c605; client a56b9bbb4b28ead5b69f2faf0040d35f9314982a. Standard generated fixture and existing pinned core build, then new harness:
```sh
python3 standard_qa/prepare_synthetic_fixture.py --out fixture
bash standard_qa/run_host.sh core client fixture out
bash standard_qa/run_rule_presets_host.sh core client fixture out rule-out
timeout 90s rule-out/rule_presets_smoke rule-out/generated | sha256sum
```
Use fresh named output dirs. The runner regenerates and byte-compares five fixture files and executes only the generated input. It checks exact Git commits and the original standard build output exists; the original core build is the prescribed prerequisite. Tests drive actual OCG_CreateDuel, OCG_DuelNewCard, OCG_StartDuel, OCG_DuelProcess, OCG_DuelSetResponse and native field/hand queries. Exit nonzero on rejected commands, unsupported prompts, message truncation, callback failures, unexpected win or missed completion. No original sources patched. Compile of the prerequisite baseline completed under 300 seconds and all previously covered parser/tag/relay tests passed again.

## Controlled variables and assertions
* Independent variables: original client-selected mode flags/preset; starting hand and deck size follow original pinned menu_handler.cpp 966–1035 (Speed 20 and hand 4, Rush 40 and hand 4, other modes 40 and hand 5); mode-specific number of Normal Summons attempted.
* Controls: same deterministic seeds 1,2,3,4; LP8000, draw1; same synthetic catalogue and deck ordering, pseudo-shuffle, native API, two sides and response logic. Start and draw phase observations precede summons. Turn 2 player enters Battle and chooses Main2 when actually offered; otherwise chooses End.
* Dependent variables: first main hand count, actual field Normal Summons, availability of repeated normal summon, third-turn hand count, actual phase event occurrence and battle exit availability. In Rush, two summons leave three cards; third turn draws to five, whereas ordinary case draws one after consuming one.
* Confounders/limits: this isolates native flags in scripted harness, not UI/default serialization, deck legality, zones/extra monster zones, historical trigger/effect nuances, TCG chain ordering, actual private effect cards, format-specific DB, complete Rush rules, network, Android or physical ARM64.

## Actual stdout
```
PASS MR1 first_hand=6 normal_summons=1 turn3_hand=6 standby=1,1,1 main2=1 actual_field=1
PASS MR2 first_hand=6 normal_summons=1 turn3_hand=6 standby=1,1,1 main2=1 actual_field=1
PASS MR3 first_hand=5 normal_summons=1 turn3_hand=5 standby=1,1,1 main2=1 actual_field=1
PASS MR4 first_hand=5 normal_summons=1 turn3_hand=5 standby=1,1,1 main2=1 actual_field=1
PASS MR5 first_hand=5 normal_summons=1 turn3_hand=5 standby=1,1,1 main2=1 actual_field=1
PASS GOAT first_hand=6 normal_summons=1 turn3_hand=6 standby=1,1,1 main2=1 actual_field=1
PASS Speed first_hand=4 normal_summons=1 turn3_hand=4 standby=1,1,1 main2=0 actual_field=1
PASS Rush first_hand=5 normal_summons=2 turn3_hand=5 standby=0,0,0 main2=0 actual_field=2
PASS 8 original native mode presets (synthetic gameplay; no client UI, effect cards or Android)
```
A second execution reproduced the entire stdout SHA-256 exactly.

## SHA-256 observed
```
847ca3e81ac4e9e5b427824e29421db5f81fc706a8fc5f4b19b302c2986c631f rule_presets_smoke.cpp
95af9f4256eb93f201dd40a605946430010e176376c5fc2ce89a76801f70018a run_rule_presets_host.sh
e720a1a72e24a0e05fc0d4e4dd9b4fdc834b84951d9f03aca863f8b81e820a54 libocgcore.so
370a0541b1ecffdc3a3f7d68323a4312e68cea91d38ea6fd67195ea080d2870b rule_presets_smoke executable
668da10407ed09be1c0fcc7a6b2f44ef49ada8e7e73dc229e7d9e96821956d2f rule-presets.log (both executions)
f6efd3ca3c6b0bb64d1dc6fa8773167b8acb4cea38496ef88f4641c471de31ad standard-team-smoke.log
bb59a0009b3c8f43a9f57dab8641d7dc1cc719f96b2893a58bb97af1d551d1f6 generated/cards.tsv
6b9cab347f1c16c89d5a9fe8ea1a2fa5df0073cc4a5cbc00d143af3c5db51bf3 generated/seat0.ydk
24e048d21a463593d5e3e866a3bfe78c51c145c580f786a63660cfebb01aeac2 generated/seat1.ydk
1112c290b9fa91dddf7d249398fc5d3526737a069d4de56cef4ecdb5e1e21abc generated/seat2.ydk
f9bfea34950b2d9e01b0f49cb876f5dfe3f95fb0360716fafa11a9bbba4e3c96 generated/seat3.ydk
```
Only source/tests/evidence committed; no binary, APK, or fixture/database from the user. This is new evidence for the native core portion of the first two rows in docs/V27_NORMAL_EDOPRO_SOURCE_PARITY.md, not a change to the outstanding acceptance gates. No additional cost or public game connection.
