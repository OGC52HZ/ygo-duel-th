# GTO V27 — exact credited stock texture identity audit

2026-12-27 ICT. Official Project Ignis [Distribution texture credits](https://github.com/ProjectIgnis/Distribution/blob/master/textures/CREDITS.md) retrieved from the official repo; Git blob SHA-1 `cb3db1137a5dc577ede870e94351a5e698d7016f`. The private original stock credits file is byte-identical (1011 bytes, SHA-256 `bf2e2b2f7afb08a640120133c467e0db044824d0f0e9134da39a34510249f558`). The Distribution README directs users to per-folder license/credit rules; the separate [client LICENSE](https://github.com/edo9300/edopro/blob/master/LICENSE) reserves the app icon for official builds. The original icon is excluded in the private neutral QA candidate.

For 35 existing, explicitly credited non-icon stock texture paths, retrieved official blob identity from the public master branch at check time and independently recomputed the private bytes' Git-blob SHA-1. All 35/35 match exactly (25 AGPLv3-or-later credited, 10 GPLv2 credited). No music, card art, user assets, or official image bytes were added to this repository. Public source observations below identify the exact bytes; they do not certify derivative skin rights, final combined distribution compatibility, or license compliance.

| Public credited filename | Official/local exact blob SHA-1 | Credit |
|---|---|---|
| bg.png | `00940349e0501dfb249a9e4680376027c7fc327b` | AGPLv3+ |
| bg_deck.png | `32d319be04232d71d297a0e84ad314b7458dabf1` | AGPLv3+ |
| bg_menu.png | `32d319be04232d71d297a0e84ad314b7458dabf1` | AGPLv3+ |
| cover.png | `08064aab4970c7df9dd4a648350339b40be586f3` | AGPLv3+ |
| cover2.png | `e33f9051829c8297d0b5b6464f8e810f22cada38` | AGPLv3+ |
| field-transparent.png | `0f058052e7ee46a35f9eaf94d0e0886e49b87581` | AGPLv3+ |
| field-transparent2.png | `fc9d35075ffbbc6758922c72ef80310b44611d9f` | AGPLv3+ |
| field-transparent3.png | `70b7f3be6042635b66751c9edbcef592512fdf7c` | AGPLv3+ |
| field-transparent4.png | `d62bc6dc43b0a13eaa61fc9d4d79bbcb3b4131d7` | AGPLv3+ |
| field-transparentSP.png | `d890e7862f650a43ea4edcc70dbe185ceba0d32a` | AGPLv3+ |
| field-transparentSP2.png | `b940d4a1174cbded687cf2b4db851bc0b908aed2` | AGPLv3+ |
| field-transparentSP3.png | `012c5b9c6a6809a7a72de293e3ae9248b9825289` | AGPLv3+ |
| field-transparentSP4.png | `7303da6c2b3bd197a7d19f9d1a4703cd020ef101` | AGPLv3+ |
| field.png | `33edbbc0c9e099748a255ff9fbad1961ae58ffd3` | AGPLv3+ |
| field2.png | `43bf871efe8ebbb5ac299f4e8f9c67814b2b2e41` | AGPLv3+ |
| field3.png | `21f765f6e2d13f3a8369dc970f6aec6e9f9b1218` | AGPLv3+ |
| field4.png | `ba070d750d5e69cb3ea560b78140af3f92770475` | AGPLv3+ |
| fieldSP.png | `75a575b0a472b098deaed2fb38b130e6bc2f98cb` | AGPLv3+ |
| fieldSP2.png | `2d4452ebcfc9dfa58cb5cfc351465bace595de66` | AGPLv3+ |
| fieldSP3.png | `d4467d52fa802b41a556aafd72e74adadd12cdeb` | AGPLv3+ |
| fieldSP4.png | `1aad2919461a4612e6bd1479b020833e1573f28b` | AGPLv3+ |
| ot.png | `aaddb98849d9a816f7333372acd5d91b478ab746` | AGPLv3+ |
| settings.png | `8b49a5b3e63a23191974386af4122f74c95932c1` | AGPLv3+ |
| act.png | `7b0fabf72af19812b568be4e44711d4f5a5ee56f` | AGPLv3+ |
| lp.png | `6d659f908cca549722749aad61bb99eb3b9ff253` | AGPLv3+ |
| attack.png | `d408c7d7a30c36319bf8adf271fa9dafd365a635` | GPLv2 |
| chain.png | `60c38054a79b981ca54fa8c0e5223bd7f92f4f9f` | GPLv2 |
| chaintarget.png | `a53e90a43c346eabee4c13a16fbdd43bbfd5e7ce` | GPLv2 |
| equip.png | `03ddb33d27f96fe0515fa668dcb386f275fb1070` | GPLv2 |
| lim.png | `684b26fae2dbcee565c05ad42d9b85192da09d85` | GPLv2 |
| lpf.png | `fb5fa8a5b0b716c24549d61027550c60dd474e2a` | GPLv2 |
| mask.png | `13091677d13b9b8bd2ca1845cb38d8d1fd06e675` | GPLv2 |
| negated.png | `63ac9c3df58703aca64be56eb5516e43cedb55b4` | GPLv2 |
| number.png | `a70f1f45e4d001f5fef141d83375325d55acb5ae` | GPLv2 |
| target.png | `c7ace123200d978e9846a85312e544cf2bb7106a` | GPLv2 |

Applied to the separately repaired private QA archive SHA-256 `8efb5a9c5d08e2d4e426017052418f42e9909ea60ba90530228d584bf71c2a49` (351 stock/skin image paths):

- 53 path occurrences / 34 distinct blobs match the 35 explicitly credited official paths exactly, including byte-identical inherited skin copies.
- 12 paths / 6 distinct blobs are previously authored GTO neutral artwork or two original panel QA replacements.
- 286 paths / 104 distinct blobs remain rights-unestablished, including modified skins, unlisted names, and other credit-only files. Do not treat a generic license file or a visual resemblance as proof. The unverified `roombrowser/lock.png` has attribution but no specific license in the credits; private `f1.jpg`, `f2.jpg`, `f3.jpg` have extensions not identified in the official list; no inference of permission.

All images remain in private QA staging; final artwork approval and rights review remain open. The actual source code and public credited source identities are separate from the private card and voice data. No release authorization.
