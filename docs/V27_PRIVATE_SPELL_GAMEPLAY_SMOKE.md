# Actual original Core spell resolution smoke — 2026-12-26
Authorized restored local mechanical fixture, pinned native host Core and Lua. Independent variable: the selected actual Normal Spell in the top position of the same fixed-seed 40-card starting deck versus a Normal Monster control. Controls MR5, 8000 LP each, 5-card opening hands, fixed other cards, no shuffling, safe Lua only. No deck file reader, network, bot, malformed request, private script export, or copyrighted artwork. At the actual original turn-one Main Phase idle prompt, only choose the advertised spell activation, legal Spell Zone placement and optional chain pass. Observe actual chain solved, draw messages, hand/deck/grave counts and both LP through original field query. All 8 cases passed, no error or unexpected script requests. Source standard_qa/private_spell_gameplay_smoke.cpp; scenario input privately held, not shipped. Repeated generic source run produced identical summary SHA-256 184b2fc6e833d5a179fe085c199816c087c52d85f9d9b5951153f06610ac12dd. ELF SHA-256 25c4241068befa1488023fa33089d91433e5b8785ee7a7e904b98233b12ec665.

| Observed outcome | Host hand | Host deck | Host grave | Opponent hand/deck | LP host/opponent |
|---|---:|---:|---:|---|---|
| No activation control | 5 | 35 | 0 | 5/35 | 8000/8000 |
| Draw two | 6 | 33 | 1 | 5/35 | 8000/8000 |
| Draw one + opponent gain | 5 | 34 | 1 | 5/35 | 8000/9000 |
| Small opponent damage | 4 | 35 | 1 | 5/35 | 8000/7800 |
| Larger opponent damage | 4 | 35 | 1 | 5/35 | 8000/7200 |
| Host LP gain | 4 | 35 | 1 | 5/35 | 9000/8000 |
| Reciprocal damage and gain | 4 | 35 | 1 | 5/35 | 8500/7500 |
| Both players draw | 5 | 34 | 1 | 6/34 | 8000/8000 |

Seven actual spell activations resolved a chain each. The both-players-draw result does not test its later damage-prevention behavior. This is representative effect gameplay, not every effect/timing, full duel, physical Android, or release signoff. No actual scenario card IDs/texts or Lua scripts were published.
