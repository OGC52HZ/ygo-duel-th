# V27 — Local original Extra Rule turn-two evidence (2026-12-26)

This is a bounded Linux host OCGCore test with an authorized local fixture, not an Android/gameplay release certification. The pinned Core revision is 9a0c558c2d686542f7914a6d529fd7aa57746aed and Lua revision is 6e22fedb74cf0c9b6656e9fce8b7331db847c605. Safe Lua libraries only (unsafe libraries disabled); no external network, no deck-file parser, no private DB or Lua contents are published.

The independent variable was the selected original Extra Rule. Fixed controls: MR5, 8000 LP, five starting cards, same 80 normal-monster fixture, fixed seed, same binary. Confounders: actual Android UI, local bot, full card-effect coverage and later gameplay remain untested by this harness.

| Test | Actual outcome |
|---|---|
| Normal + 13 Extra Rules first prompt | 14/14 |
| Valid initial response | 13/13 |
| Turn 1 Main Phase idle prompt | 13/13 |
| Turn 2 Main Phase idle prompt after legally selecting End Phase | 13/13 |
| Accepted legal choices in turn-two gate | 291 |
| Observed normal summons where attempted | 11/11 |
| Modes with no normal summon attempted | 2 |
| Unanticipated core error, retry, missing required data, script load failure | 0 |

For the turn-two test both runs produced exactly the same summary SHA-256: `84aaacc81afc388c8b0f16da59fa22cd9ffc4503a23b5f40c4085e3d0d598fc3`. Harness SHA-256: `cd3909b4fb6f930fc9ee4e6ee3fd8b954824c5fb3cc9e3b62323046195b2206c`. Core SHA-256: `39a4c09ff91765fcec1a6d4e0db09c8f5b80c38a6843d028123b20d51b2b24ba`.

The gate allows the pre-confirmed optional missing normal-card scripts and c0.lua only; Rule of Day remains script-only as in the original input. No full duel, per-effect verification, multiplayer parity, physical device or private APK runtime is inferred. Reproducibility sources: `standard_qa/extra_rule_init_private.cpp`, `standard_qa/run_extra_rule_private_host.sh`. Local logs/fixture remain private.
