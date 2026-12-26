# GTO V27 — exact .NET runtime notice input audit (2026-12-27 ICT)

Recovery branch only. On run [52005300683](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52005300683), native client compilation reproduced `decd6388490b2f3ca73df8b1097bd86b28230642ca0db88ebf4389cafc6b2b07` and both independent AOT builds reproduced `46a7e4da2916fa42959cf76bcab11b019d6c889f1664a270724aeee9129140f5`. After verified SQLitePCLRaw and API28 import-name checks, four HTTP 503 responses occurred during the notice-retrieval portion of `tools/build_modern_aot_base.sh`. The log does not identify which of the three silent curl requests failed. No APK or Android puzzle test ran on attempt 1. A normal rerun was requested after more than 20 minutes; its result is pending.

Independent input check: retrieved the three exact tagged official GitHub file objects in base64, decoded locally, recomputed SHA-1 including the Git blob header and confirmed all three matched the official object IDs, and computed SHA-256 of the raw bytes. No notice text, private asset or binary was copied into this repository.

| Official tagged source | Bytes | Git blob SHA-1 | Raw SHA-256 |
|---|---:|---|---|
| [dotnet/runtime/LICENSE.TXT](https://github.com/dotnet/runtime/blob/v10.0.16/LICENSE.TXT) | 1116 | `984713a49622a96da110443c15477613bc12656b` | `cfc21f5e8bd655ae997eec916138b707b1d290b83272c02a95c9f821b8c87310` |
| [dotnet/runtime/THIRD-PARTY-NOTICES.TXT](https://github.com/dotnet/runtime/blob/v10.0.16/THIRD-PARTY-NOTICES.TXT) | 81685 | `349f4103573f6f48d7c5af2da43c3047fc3faa70` | `3f444ebe8821cd7f1ed6c574ac29fff8c5b13424da97f9b72894812b5c390d46` |
| [dotnet/efcore/LICENSE.txt](https://github.com/dotnet/efcore/blob/v10.0.16/LICENSE.txt) | 1115 | `a616ed188dfce68ee308f674350ad242d8588c2b` | `ae48df11a335dc1a615f4f938b69cba73bcf4485c4f97af49b38efb0f216353b` |

All three source byte identities are verified. The eventual packaged notice files should be checked against these exact byte hashes. This is supplemental to the existing pinned source notice index, not confirmation that all dependency notices, corresponding source, relinking obligations, artwork/database rights, or Android runtime tests have been satisfied. No release approval.
