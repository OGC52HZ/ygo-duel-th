-- SPDX-License-Identifier: AGPL-3.0-or-later
-- Authored single-mode counter choice, using synthetic normal-card IDs only.
Debug.ReloadFieldBegin(0x01 | 0x02 | 0x40, 5)
Debug.SetPlayerInfo(0, 8000, 0, 1)
Debug.SetPlayerInfo(1, 800, 0, 1)
local a=Debug.AddCard(900000008, 0, 0, 0x04, 1, 0x01, true)
local b=Debug.AddCard(900000009, 0, 0, 0x04, 3, 0x01, true)
local counter=0x1001
Debug.PreAddCounter(a,counter,2)
Debug.PreAddCounter(b,counter,2)
for i=1,5 do
    Debug.AddCard(900000000+i, 0, 0, 0x01, 0, 0x08)
    Debug.AddCard(900000090+i, 1, 1, 0x01, 0, 0x08)
end
local e=Effect.CreateEffect(a)
e:SetType(0x40) -- EFFECT_TYPE_IGNITION from pinned OCGCore effect_constants.h
e:SetRange(0x04)
e:SetCost(function(e,tp,eg,ep,ev,re,r,rp,chk)
    if chk==0 then return Duel.IsCanRemoveCounter(tp,1,0,counter,3,0x80) end
    Duel.RemoveCounter(tp,1,0,counter,3,0x80)
end)
e:SetOperation(function(e,tp)
    Duel.Damage(1-tp,800,0x40)
end)
e:SetCountLimit(1)
a:RegisterEffect(e)
Debug.ReloadFieldEnd()
