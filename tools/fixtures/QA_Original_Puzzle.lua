-- Original synthetic single-mode fixture; no external data.
Debug.ReloadFieldBegin(0x01 | 0x02 | 0x40, 5)
Debug.SetPlayerInfo(0, 8000, 0, 1)
Debug.SetPlayerInfo(1, 1000, 0, 1)
Debug.AddCard(900000000, 0, 0, 0x04, 2, 0x01, true)
Debug.AddCard(900000090, 1, 1, 0x04, 2, 0x04, true)
for i=1,5 do
    Debug.AddCard(900000000+i, 0, 0, 0x01, 0, 0x08)
    Debug.AddCard(900000090+i, 1, 1, 0x01, 0, 0x08)
end
Debug.ReloadFieldEnd()
