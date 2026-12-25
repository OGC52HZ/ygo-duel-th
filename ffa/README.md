# Optional V27 FFA: experimental, NORMAL_ONLY_V1
Source-port of historical b3d5346b36e7004b039e65f75d759be5a4ac2aa1, AGPL-3.0-or-later, separately linked engine. Classic EDOPro unchanged. This is not the complete FFA feature or a device-tested build. No private pack, card data, Lua card scripts, images or audio in this directory.

## Pins
DuelingDomain/dueling-domain-engine 1e6940f98bc866483bb5dc6dabf7648849ac97e8; separate edo9300/ygopro-core efc21aa433b88cd35b7c37db4072a35c58d9d435; Lua 75ea9ccbea7c4886f30da147fb67b693b2624c26; stock ProjectIgnis/CardScripts 5caccbf54d7d27b5208bef3b7bf49936eafc203c. Keep original V27 engine and data intact. All upstream notices must accompany corresponding source; DuelingDomain and core are AGPL-3.0-or-later; Lua MIT.

To install after tools/patch_startup.py and tools/patch_storage.py, run python3 ffa/install-module.py <upstream checkout>. Run ffa/build-jni.sh against the three exact FFA source checkouts, separately from original ndk-build. For Android target use ANDROID_BUILD=1 CXX=<NDK>/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android28-clang++ and copy output libdmgx_ffa.so into upstream/libs/arm64-v8a/. Do not replace any original native library. Verify ELF needed libraries, exports, 16 KB ELF/ZIP alignment and APK signature. Host regression tests are synthetic, not Android.

## Private pack contract
The optional launcher appears only when app-specific EDOPro/ffa-private/ffa-pack.tsv exists. No pack is shipped here. The separate private root must contain cards.cdb, script/constant.lua, script/utility.lua, their pinned stock helper scripts and optionally config/languages/Thai/cardsTH.cdb, deck/*.ydk, pics and locally supplied sound. The private pack producer must derive canonical CDB and explicitly reviewed whitelist, independently verify source pins/hash from stock source; runtime checks integrity, not source provenance or adversarial signing. Exact UTF-8 TSV prefix (tab separator):
```
DMGX_FFA_PACK_V1
core	efc21aa433b88cd35b7c37db4072a35c58d9d435
domain	1e6940f98bc866483bb5dc6dabf7648849ac97e8
lua	75ea9ccbea7c4886f30da147fb67b693b2624c26
scripts	5caccbf54d7d27b5208bef3b7bf49936eafc203c
profile	NORMAL_ONLY_V1
```
Then sorted `file<TAB>relative-path<TAB>sha256-lowercase` entries for verified CDB and flat Lua filenames, and `card<TAB>integer-ID` entries. Unknown entries/duplicates, path traversal, hash mismatch, missing pins and unlisted scripts reject. This first profile accepts only whitelisted OCG/TCG non-Pendulum Normal monsters (no Effect/Spell/Trap or Extra Deck); rejects before starting. No implicit old passcode mapping. Real printed card/effect support requires a later profile revision, complete upstream 671 overlay and stock-hash review, explicit multiplayer bans, rules scanner and live test evidence before enablement. It must not load the separate Domain 1v1 Deck Master Zone Lua.

TLS protocol v4 binds shared pack manifest SHA256 to invite handshake, private per-seat certificate pin and secret. Local pass-and-play and direct Host/Join IP only; reachable LAN/hotspot or IP, no relay (NAT/firewall may block direct internet). Host selects all decks. No AI, Spectator, Replay, YDKE, sideboard-match, remote deck selection or all-effect production claim in this module. Classic EDOPro modes independent. Actual Android 9–16 install, lib loading/Keystore, real-card and multi-device tests remain mandatory. Optional source gate does not publish a playable APK.
