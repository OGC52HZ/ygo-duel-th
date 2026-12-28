# Repository config preservation — actual Android emulator result

[Run 52322198369](https://github.com/OGC52HZ/ygo-duel-th/actions/runs/52322198369), job 161819529477, source commit `c49808d6a6698ede45248cdce4ba543067d0b443` (includes `abb9ac3f30903a800c6bbea3d5f6a84d0b49128c`), SUCCESS. Evidence-only artifact 18061213657 independently downloaded: 686,096 bytes, SHA-256 `26ca07525713f4ab18914306732362f2823ef62b1e52ea5941a080aef6a95c83`, all ZIP members CRC passed. No APK or private resources published.

Control: same authored synthetic data and original native app, Android 16 translated ARM64 16 KiB. Condition under test: warm, upgrade (older version marker), and repair (missing required script directory with current marker). Previous host Java policy: 99 assertions passed; this run additionally exercised actual Android app startup and asset copying.

- Initial clone HEAD `0eadaa8ed86825937f4cf3d5b6fa94887dc47a8b`, exact 44-byte fixture v1.
- Updated fetch HEAD `f36719833f6fa74aa9257ad46272c62bdd3f9c44`, exact 44-byte fixture v2.
- Offline restart: actual connection-refused warning, updated HEAD/payload retained and app rendered native menu.
- Upgrade: checkpoint 26 -> 27, changed immutable default reverted to exact packaged bytes, script sentinel present, user_configs.json exact and cached v2 HEAD/payload exact. Rendered native menu 551,691 green pixels.
- Repair: renamed only disposable synthetic required script directory; current checkpoint 27 -> repair -> checkpoint 27, exact immutable defaults and script sentinel restored, user_configs.json and cached v2 exact. Rendered native menu 551,691 green pixels; final live PID and native activity focus.

Earlier original native UI/local AI fixture passed in same run. Normal user config retention is distinct from updating managed Git repository content. No claim about protected content, full private APK or real phone, external online connection, or exhaustive bug absence. Release remains HOLD.
