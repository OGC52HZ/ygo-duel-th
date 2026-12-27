-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Authored normal tribute summon puzzle. No official cards, art, or scripts.
Debug.ReloadFieldBegin(0x01 | 0x02 | 0x40, 5)
Debug.SetPlayerInfo(0, 8000, 0, 1)
Debug.SetPlayerInfo(1, 800, 0, 1)
Debug.AddCard(900000008, 0, 0, 0x04, 1, 0x01, true)
Debug.AddCard(900000009, 0, 0, 0x04, 3, 0x01, true)
Debug.AddCard(900000010, 0, 0, 0x02, 0, 0x01)
Debug.AddCard(900000090, 1, 1, 0x04, 2, 0x01, true)
for i=1,5 do
    Debug.AddCard(900000000+i, 0, 0, 0x01, 0, 0x08)
    Debug.AddCard(900000090+i, 1, 1, 0x01, 0, 0x08)
end
Debug.ReloadFieldEnd()
