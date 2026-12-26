# Native actual Extra Deck summoning mechanics (2026-12-26)
Original pinned OCGCore, authorized local numeric/Lua data, safe Lua, fixed MR5, seed, 8000 LP and 5-card opening hand. Two distinct legal pre-seeded on-field materials and one actual Extra Deck monster in each isolated puzzle-like setup. This is controlled initial state, not a claim of playing the preceding duel. In Fusion case one actual Normal Spell in opening hand and use its legal advertised activation; other cases use the legal advertised special-summon action. Choose only matching advertised available cards/materials, legal field positions, optional chain pass. Actual original special-summoned event, one field monster, Extra count zero and actual field query overlay/Grave counts verified.

| Case | Materials | Actual overlay | Grave | Extra | Legal choices |
|---|---|---:|---:|---:|---:|
| Fusion | 2 specifically required monsters + Spell | 0 | 3 | 0 | 11 |
| Synchro | legal Lv2 Tuner + Lv4 non-Tuner | 0 | 2 | 0 | 9 |
| Xyz | 2 Level 4 monsters | 2 | 0 | 0 | 9 |
| Link | 2 legal Normal Monsters | 0 | 2 | 0 | 8 |

Each passed twice with identical summary, zero errors and no missing required scripts; explicitly selected two materials in all four. Aggregate SHA-256 5424caaeeb2ae9c38f040ec2b2a6bf99a4f499890f7cc4a30b9bf5c377b4ce24; harness SHA-256 4f8124f9afa3b6e8d50df3a889625c6b81ffbca840209299260b0e35bbc402f3. Generic source standard_qa/private_extra_gameplay_smoke.cpp takes private scenario IDs locally. No protected art/text/scripts or actual scenario IDs published. Pendulum not tested here; every summon restriction/interaction, complete duel and Android runtime not proven.
