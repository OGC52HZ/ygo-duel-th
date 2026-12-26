# DMGX DUEL V27 — Release acceptance gates

**Status: NOT RELEASE READY.** This is a recovery-branch QA record, not an APK release or a certification of all Android devices.

Checked 2026-12-26. Recovery branch only; `main` is unchanged.

## Evidence already obtained

| Area | Evidence | Scope / limitations |
| --- | --- | --- |
| Android ARM64 code compilation | [CI build](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51806155830) | Java-only repair builds; private resource packaging and device behavior are separate gates. |
| Asset copy and repair | [API 36 targeted regression](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51806552289) | Synthetic payload; covers initial install, warm run, missing directory/config recovery, upgrade, failed repair and successful retry. Existing user data preserved. |
| Large asset extraction | [API 36 scale regression](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51804561609) | Synthetic payload, 36,000 generated files; install and copy completed. Config-preservation fix subsequently tested in repair regression above. |
| Picture import | [API 34/36 SAF validation](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51799932626) | Generated images, actual document picker on test emulator, safe ZIP validation and rollback tested. Does not establish rights to distribute third-party artwork. |
| Thai locale text review | 25,217/25,217 records and 52,733 populated Thai fields matched review evidence | Text audit only, preserving original English names; source-version placeholders and pinned-runtime discrepancies remain separately documented. No private locale data is committed. |
| Thai font and theme loading | [API 36 native GUI test](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/51808242430) | Synthetic Thai labels and distinct generated backgrounds. Sampled native main/deck labels legible; full production menu, all effect strings and actual production skins remain unverified. |

## Release gates — all required, no implied pass

- [x] SDK target and ABI packaging inspected: minimum API 28, ARM64; no broad storage permission.
- [x] Internal testing build signature, ZIP/manifest and native ELF segment alignment inspected. Latest private QA package includes the reviewed locale with narrowly scoped, version-specific runtime text adjustments; not a published release.
- [x] Original EDOPro startup and native UI demonstrated with synthetic test data on selected translated Android emulator APIs.
- [ ] Install, cold start, warm start and recovery against the exact final signed APK on physical Android ARM64 devices. API 28, 29 and 33 are not covered by the current translated emulator tests; physical 16 KiB page-size compatibility remains unverified.
- [x] Private Thai locale text review and exact evidence coverage for 25,217 records complete; original IDs and English names preserved.
- [ ] Validate the final APK's complete authorized assets, Thai menu, runtime prompts/effects, actual themes and audio. The locale text audit does not establish all card behaviors on Android. Rights must be documented; no copyrighted soundtrack or unverified assets may be committed.
- [ ] Recheck online and LAN 1v1, team modes, AI, Test Hand, Replay, Spectator and YDK import/export on that exact release. Linux native-engine tests and synthetic Android tests are valuable but not substitutes.
- [ ] Full three-/four-player free-for-all with complete supported-card semantics and actual match completion: current experimental subset is not a full implementation.
- [ ] Player reconnection and recovery after interrupted active duels.
- [ ] Prior-install migration: compare the old and final APK application IDs, version codes, signature certificates and storage locations. A successful same-signer synthetic upgrade does not demonstrate an upgrade from a previously distributed APK. If identities differ, validate clean side-by-side install and reversible export/import of user-created decks, replays and settings using authorized user-selected files; do not uninstall or clear the existing application. If identities match but signing certificates differ, do not attempt to overwrite it. Document the difference and only advertise in-place upgrading when actually verified.
- [ ] Final release signing, SHA-256, checksums, reproducible source/build instructions, and exact final acceptance report. Do not distribute a known-incomplete QA build as final.

The release decision must be based on the same signed artifact that passed acceptance, not on an independently built fixture, source compilation alone, or extrapolation from partial card/feature tests. Record the device/API/ABI, artifact digest, test inputs, outcome and evidence for each acceptance run. Change one test variable at a time; distinguish emulator/physical behavior, network conditions, data version and resource payload.

### APK migration preflight (read-only)

Run `python tools/apk_identity_preflight.py --self-test` for synthetic identity-policy checks. For actual APK comparison, use:

~~~sh
python tools/apk_identity_preflight.py --build-tools "$ANDROID_SDK_ROOT/build-tools/36.0.0" --old /path/to/old.apk --new /path/to/new.apk
~~~

The tool uses local SDK `aapt` and `apksigner`, calculates both artifact digests, and outputs only identity and policy classification. `--require-upgrade` exits nonzero unless the new version is a higher-version same-ID same-certificate candidate. Keep private APKs and results local. A candidate classification is not proof of installability or user-data preservation; signing lineage is not certified by this tool. Distinct IDs require side-by-side migration rather than in-place upgrade. Retain the old installation and verify selected deck/replay files after transfer.
